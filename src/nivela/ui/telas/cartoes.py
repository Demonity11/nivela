"""Cartões: estudar (FSRS), lista com criar/editar/suspender/excluir/exportar, estatísticas."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout,
                               QGridLayout, QHBoxLayout, QHeaderView, QLineEdit, QPlainTextEdit, QStackedLayout,
                               QTableWidget, QTableWidgetItem, QTabWidget, QTextBrowser, QVBoxLayout, QWidget)

from ...domain import cloze, srs
from ...repo import conteudo as rt
from ...services import cartoes as sc
from ...tempo import br
from ..comum import Card, CartaoKpi, EstadoVazio, TelaBase, botao, confirmar, executar, info, rotulo


def _combo_assuntos(ctx, com_todos: bool, texto_todos: str = "Todos os cartões") -> QComboBox:
    cb = QComboBox()
    if com_todos:
        cb.addItem(texto_todos, (None, None))
    for d in rt.disciplinas(ctx.conn, ctx.concurso_id):
        cb.addItem(f"{d['sigla']} — {d['nome']} (disciplina inteira)", (d["id"], None))
    for a in rt.assuntos(ctx.conn, ctx.concurso_id):
        cb.addItem(f"   {a['codigo']} · {a['nome'] or ''}", (None, a["id"]))
    return cb


class DialogoNota(QDialog):
    def __init__(self, ctx, nota=None, assunto_id=None, parent=None):
        super().__init__(parent)
        self.ctx, self.nota = ctx, nota
        self.setWindowTitle("Editar cartão" if nota else "Novo cartão")
        self.resize(620, 480)
        form = QFormLayout(self)
        self.assunto = QComboBox()
        self.assunto.addItem("(sem assunto)", None)
        for a in rt.assuntos(ctx.conn, ctx.concurso_id):
            self.assunto.addItem(f"{a['codigo']} · {a['nome'] or ''}", a["id"])
        self.texto = QPlainTextEdit()
        self.texto.setPlaceholderText("Ex.: O IBGE foi fundado em {{c1::1936}}. Cada {{cN::...}} vira um cartão; "
                                      "dica opcional: {{c1::1936::ano}}")
        self.texto.textChanged.connect(self._previa)
        self.verso = QPlainTextEdit()
        self.verso.setFixedHeight(70)
        self.verso.setPlaceholderText("Verso extra (aparece depois de revelar): fonte, explicação…")
        self.tags = QLineEdit()
        self.tags.setPlaceholderText("palavras separadas por espaço")
        self.origem = QComboBox()
        for k, v in sc.ORIGENS.items():
            self.origem.addItem(v, k)
        self.info = rotulo("", "suave")
        b_cloze = botao("Transformar seleção em lacuna  (Ctrl+Shift+C)", None, None, self._lacuna)
        QShortcut(QKeySequence("Ctrl+Shift+C"), self).activated.connect(self._lacuna)
        form.addRow("Assunto", self.assunto)
        form.addRow("Texto *", self.texto)
        form.addRow("", b_cloze)
        form.addRow("", self.info)
        form.addRow("Verso extra", self.verso)
        form.addRow("Tags", self.tags)
        form.addRow("Origem", self.origem)
        botoes = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        botoes.button(QDialogButtonBox.Save).setText("Salvar")
        botoes.button(QDialogButtonBox.Cancel).setText("Cancelar")
        botoes.accepted.connect(self.salvar)
        botoes.rejected.connect(self.reject)
        form.addRow(botoes)
        alvo = nota["assunto_id"] if nota else assunto_id
        self.assunto.setCurrentIndex(max(self.assunto.findData(alvo), 0))
        if nota:
            self.texto.setPlainText(nota["texto"])
            self.verso.setPlainText(nota["verso"] or "")
            self.tags.setText(nota["tags"] or "")
            self.origem.setCurrentIndex(max(self.origem.findData(nota["origem"]), 0))
        self._previa()

    def _lacuna(self):
        cur = self.texto.textCursor()
        sel = cur.selectedText()
        if not sel:
            return
        n = max(cloze.numeros(self.texto.toPlainText()) or [0]) + 1
        cur.insertText(f"{{{{c{n}::{sel}}}}}")

    def _previa(self):
        n = len(cloze.numeros(self.texto.toPlainText()))
        self.info.setText(f"{n} cartão(ões) serão criados" if n else "Selecione um trecho e transforme em lacuna.")

    def salvar(self):
        conn, cid = self.ctx.conn, self.ctx.concurso_id
        args = (self.assunto.currentData(), self.texto.toPlainText(), self.verso.toPlainText(), self.tags.text())
        if self.nota:
            ok = executar(self, lambda: sc.editar_nota(conn, self.nota["id"], *args,
                                                        origem=self.origem.currentData()) or True)
        else:
            ok = executar(self, sc.criar_nota, conn, cid, *args, self.origem.currentData())
        if ok:
            self.accept()


class AbaEstudar(QWidget):
    def __init__(self, tela, parent=None):
        super().__init__(parent)
        self.tela, self.ctx = tela, tela.ctx
        self.atual = None
        self.revelado = False
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 12, 12, 12)
        topo = QHBoxLayout()
        self.filtro = QComboBox()
        self.filtro.currentIndexChanged.connect(lambda _: self.carregar())
        self.contador = rotulo("", "suave")
        topo.addWidget(self.filtro, 1)
        topo.addWidget(self.contador)
        lay.addLayout(topo)
        self.pilha = QStackedLayout()
        self.fim = EstadoVazio("Nada para estudar agora", "Sem cartões vencidos nesta seleção. Volte mais tarde, "
                               "crie cartões na aba Lista ou importe os que o tutor gerou.",
                               [("Importar cartões", lambda: self.ctx.navegar.emit("importar"))])
        self.pilha.addWidget(self.fim)
        area = QWidget()
        la = QVBoxLayout(area)
        self.assunto = rotulo("", "suave")
        la.addWidget(self.assunto)
        self.cartao = QTextBrowser()
        self.cartao.setOpenExternalLinks(True)
        la.addWidget(self.cartao, 1)
        self.b_revelar = botao("Mostrar resposta  (espaço)", "primario", None, self.revelar)
        la.addWidget(self.b_revelar)
        self.linha_av = QHBoxLayout()
        self.botoes_av = {}
        for nota, nome in srs.NOMES.items():
            b = botao(nome, "perigo" if nota == srs.ERREI else None, f"Atalho: {nota}",
                      lambda _=False, n=nota: self.avaliar(n))
            self.botoes_av[nota] = b
            self.linha_av.addWidget(b)
        la.addLayout(self.linha_av)
        self.pilha.addWidget(area)
        lay.addLayout(self.pilha, 1)
        # Atalhos só valem com o foco nesta aba (não roubam teclas de campos de texto em outras telas).
        self.setFocusPolicy(Qt.StrongFocus)
        self.cartao.setFocusPolicy(Qt.NoFocus)
        for tecla, acao in [(Qt.Key_Space, self.revelar)] + [
                (str(n), (lambda n=n: self.avaliar(n))) for n in srs.NOMES]:
            atalho = QShortcut(QKeySequence(tecla), self)
            atalho.setContext(Qt.WidgetWithChildrenShortcut)
            atalho.activated.connect(acao)

    def preencher_filtro(self):
        atual = self.filtro.currentData()
        self.filtro.blockSignals(True)
        self.filtro.clear()
        novo = _combo_assuntos(self.ctx, True, "Todos os cartões do concurso")
        for i in range(novo.count()):
            self.filtro.addItem(novo.itemText(i), novo.itemData(i))
        idx = self.filtro.findData(atual)
        self.filtro.setCurrentIndex(max(idx, 0))
        self.filtro.blockSignals(False)

    def carregar(self):
        disc, ass = self.filtro.currentData() or (None, None)
        self.fila = sc.fila_do_dia(self.ctx.conn, self.ctx.concurso_id, disc, ass)
        self.contador.setText(f"novos {self.fila.novos} · aprendendo {self.fila.aprendendo} · "
                              f"revisão {self.fila.revisao}")
        self.atual = sc.proximo(self.fila)
        self._mostrar()

    def _mostrar(self):
        self.revelado = False
        if self.atual is None:
            self.pilha.setCurrentIndex(0)
            return
        self.pilha.setCurrentIndex(1)
        c = self.atual
        self.assunto.setText(f"{c.codigo or 'sem assunto'} · {c.assunto or ''}  —  lacuna c{c.cloze_n}")
        self.cartao.setHtml(f"<div style='font-size:15pt; padding:12px'>{c.frente}</div>")
        self.b_revelar.setVisible(True)
        self.setFocus()
        for b in self.botoes_av.values():
            b.setVisible(False)

    def revelar(self):
        if self.atual is None or self.revelado or not self.isVisible():
            return
        self.revelado = True
        c = self.atual
        extra = f"<hr><div style='color:gray'>{c.verso_extra}</div>" if c.verso_extra else ""
        self.cartao.setHtml(f"<div style='font-size:15pt; padding:12px'>{c.resposta}</div>{extra}")
        self.b_revelar.setVisible(False)
        prev = srs.previsao(c.estado, sc._agora())
        for nota, b in self.botoes_av.items():
            b.setText(f"{srs.NOMES[nota]}  ·  {prev[nota]}   ({nota})")
            b.setVisible(True)

    def avaliar(self, nota: int):
        if self.atual is None or not self.revelado or not self.isVisible():
            return
        if executar(self, sc.avaliar, self.ctx.conn, self.atual.id, nota) is None:
            return
        self.carregar()
        self.tela.contagem_mudou()


class AbaLista(QWidget):
    COLS = ["Assunto", "Texto", "Cartões", "Próxima revisão", "Tags", "Origem", "Situação"]

    def __init__(self, tela, parent=None):
        super().__init__(parent)
        self.tela, self.ctx = tela, tela.ctx
        self.notas = []
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 12, 12, 12)
        barra = QHBoxLayout()
        barra.addWidget(botao("+ Novo cartão", "primario", "Ctrl+N", self.novo))
        self.b_editar = botao("Editar", None, None, self.editar)
        self.b_susp = botao("Suspender", None, "Tira da fila sem apagar o histórico", self.suspender)
        self.b_excluir = botao("Excluir", "perigo", "Exclui as notas selecionadas (faz um backup antes)",
                               self.excluir)
        self.b_todos = botao("Selecionar todos do filtro", None,
                             "Seleciona todas as notas listadas (Ctrl+A); Ctrl/Shift + clique escolhe várias",
                             lambda: self.tabela.selectAll())
        for b in (self.b_editar, self.b_susp, self.b_excluir, self.b_todos):
            barra.addWidget(b)
        self.l_sel = rotulo("", "suave")
        barra.addWidget(self.l_sel)
        barra.addStretch(1)
        barra.addWidget(botao("Exportar para o Anki…", None, "Arquivo .txt que o Anki importa sozinho",
                              self.exportar))
        lay.addLayout(barra)
        filtros = QHBoxLayout()
        self.filtro = QComboBox()
        self.filtro.currentIndexChanged.connect(lambda _: self.carregar())
        self.busca = QLineEdit()
        self.busca.setPlaceholderText("Buscar no texto, tags ou assunto…")
        self.busca.setClearButtonEnabled(True)
        self.busca.textChanged.connect(lambda _: self.carregar())
        filtros.addWidget(self.filtro)
        filtros.addWidget(self.busca, 1)
        lay.addLayout(filtros)
        self.tabela = QTableWidget(0, len(self.COLS))
        self.tabela.setHorizontalHeaderLabels(self.COLS)
        self.tabela.verticalHeader().hide()
        self.tabela.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tabela.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.tabela.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tabela.setAlternatingRowColors(True)
        h = self.tabela.horizontalHeader()
        h.setSectionResizeMode(QHeaderView.ResizeToContents)
        h.setSectionResizeMode(1, QHeaderView.Stretch)
        self.tabela.doubleClicked.connect(lambda _: self.editar())
        self.tabela.itemSelectionChanged.connect(self._botoes)
        lay.addWidget(self.tabela, 1)
        atalho = QShortcut(QKeySequence("Ctrl+N"), self)
        atalho.setContext(Qt.WidgetWithChildrenShortcut)
        atalho.activated.connect(self.novo)

    def preencher_filtro(self):
        atual = self.filtro.currentData()
        self.filtro.blockSignals(True)
        self.filtro.clear()
        novo = _combo_assuntos(self.ctx, True)
        for i in range(novo.count()):
            self.filtro.addItem(novo.itemText(i), novo.itemData(i))
        self.filtro.setCurrentIndex(max(self.filtro.findData(atual), 0))
        self.filtro.blockSignals(False)

    def carregar(self):
        disc, ass = self.filtro.currentData() or (None, None)
        self.notas = sc.listar_notas(self.ctx.conn, self.ctx.concurso_id, self.busca.text(), disc, ass)
        self.tabela.setRowCount(len(self.notas))
        for i, n in enumerate(self.notas):
            prox = "novo" if n["novos"] == n["n_cartoes"] else br(n["proxima"])
            vals = [f"{n['codigo'] or '—'} · {n['assunto_nome'] or ''}", cloze.texto_puro(n["texto"]),
                    str(n["n_cartoes"]), prox, n["tags"] or "", sc.ORIGENS.get(n["origem"], n["origem"]),
                    "suspenso" if n["suspensa"] else "ativo"]
            for j, v in enumerate(vals):
                it = QTableWidgetItem(v)
                if j == 1:
                    it.setToolTip(v)
                self.tabela.setItem(i, j, it)
        self._botoes()

    def _selecionadas(self):
        return [self.notas[i.row()] for i in self.tabela.selectionModel().selectedRows()]

    def _sel(self):
        """A nota selecionada, se houver exatamente uma (editar e suspender são de uma por vez)."""
        s = self._selecionadas()
        return s[0] if len(s) == 1 else None

    def _botoes(self):
        sel = self._selecionadas()
        n = sel[0] if len(sel) == 1 else None
        for b in (self.b_editar, self.b_susp):
            b.setEnabled(n is not None)
        self.b_excluir.setEnabled(bool(sel))
        self.b_excluir.setText(f"Excluir {len(sel)}" if len(sel) > 1 else "Excluir")
        self.b_todos.setEnabled(bool(self.notas))
        self.l_sel.setText(f"{len(sel)} de {len(self.notas)} selecionada(s)" if sel else f"{len(self.notas)} nota(s)")
        if n:
            self.b_susp.setText("Reativar" if n["suspensa"] else "Suspender")

    def novo(self):
        if not self.isVisible():
            return
        _, ass = self.filtro.currentData() or (None, None)
        if DialogoNota(self.ctx, None, ass, self).exec():
            self.tela.mudou()

    def editar(self):
        n = self._sel()
        if n and DialogoNota(self.ctx, n, None, self).exec():
            self.tela.mudou()

    def suspender(self):
        n = self._sel()
        if n:
            executar(self, sc.suspender, self.ctx.conn, n["id"], not n["suspensa"])
            self.tela.mudou()

    def excluir(self):
        sel = self._selecionadas()
        if not sel:
            return
        cartoes = sum(n["n_cartoes"] for n in sel)
        texto = (f"Excluir esta nota e seus {cartoes} cartão(ões), com o histórico de revisão?" if len(sel) == 1 else
                 f"Excluir {len(sel)} notas ({cartoes} cartões), com o histórico de revisão?")
        if not confirmar(self, "Excluir cartões", texto + "\n\nUm backup é feito antes; dá para voltar em "
                         "Exportar → Restaurar backup.", "Excluir", True):
            return
        from ...services.backup import backup_automatico
        if executar(self, backup_automatico, self.ctx.conn, self.ctx.pasta_backups, "antes-excluir-cartoes") is None:
            return
        executar(self, sc.excluir_notas, self.ctx.conn, [n["id"] for n in sel])
        self.tela.mudou()

    def exportar(self):
        disc, ass = self.filtro.currentData() or (None, None)
        nome = "Nivela cartoes.txt"
        caminho, _ = QFileDialog.getSaveFileName(self, "Exportar para o Anki", str(Path.home() / nome),
                                                 "Texto (*.txt)")
        if not caminho:
            return
        texto = executar(self, sc.exportar_anki, self.ctx.conn, self.ctx.concurso_id, disc, ass)
        if texto is not None and executar(self, Path(caminho).write_text, texto, encoding="utf-8") is not None:
            info(self, "Exportado", "No Anki: Arquivo → Importar e escolha este arquivo. Os baralhos são criados "
                                    "sozinhos.")


class AbaEstatisticas(QWidget):
    def __init__(self, tela, parent=None):
        super().__init__(parent)
        self.tela, self.ctx = tela, tela.ctx
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 12, 12, 12)
        g = QGridLayout()
        self.k = {nome: CartaoKpi(rot, dica) for nome, rot, dica in [
            ("novos", "Novos", "Ainda não estudados."),
            ("aprendendo", "Em aprendizado", "Em passos curtos, de minutos."),
            ("jovens", "Jovens", f"Em revisão, com estabilidade abaixo de {srs.MADURO_DIAS} dias."),
            ("maduros", "Maduros", f"Estabilidade de {srs.MADURO_DIAS} dias ou mais."),
            ("retencao", "Retenção (30 dias)", "Revisões acertadas (Difícil, Bom ou Fácil) ÷ revisões."),
        ]}
        for i, k in enumerate(self.k.values()):
            g.addWidget(k, 0, i)
        lay.addLayout(g)
        linha = QHBoxLayout()
        self.c_revs = Card("Revisões nos últimos 14 dias")
        self.t_revs = rotulo("", None, quebra=True)
        self.c_revs.corpo.addWidget(self.t_revs)
        self.c_prev = Card("Previsão: cartões que vencem nos próximos 7 dias")
        self.t_prev = rotulo("", None, quebra=True)
        self.c_prev.corpo.addWidget(self.t_prev)
        self.c_revs.corpo.addStretch(1)
        self.c_prev.corpo.addStretch(1)
        linha.addWidget(self.c_revs, 1)
        linha.addWidget(self.c_prev, 1)
        lay.addLayout(linha)
        lay.addStretch(1)

    def carregar(self):
        e = sc.estatisticas(self.ctx.conn, self.ctx.concurso_id)
        self.k["novos"].definir(str(e.novos), f"{e.notas} notas · {e.cartoes} cartões")
        self.k["aprendendo"].definir(str(e.aprendendo))
        self.k["jovens"].definir(str(e.jovens))
        self.k["maduros"].definir(str(e.maduros), f"{e.suspensos} suspensos" if e.suspensos else "")
        self.k["retencao"].definir("—" if e.retencao_30d is None else f"{e.retencao_30d:.0%}")
        self.t_revs.setText(_barras(e.revisoes_por_dia))
        self.t_prev.setText(_barras(e.previsao))
        self.t_revs.setTextFormat(Qt.RichText)
        self.t_prev.setTextFormat(Qt.RichText)


def _barras(serie: list[tuple[str, int]]) -> str:
    maior = max([n for _, n in serie] + [1])
    linhas = []
    for dia, n in serie:
        barra = "█" * round(12 * n / maior) if n else ""
        linhas.append(f"<tt>{br(dia)[:5]}</tt> <span style='color:#2563EB'>{barra}</span> {n}")
    return "<br>".join(linhas)


class TelaCartoes(TelaBase):
    titulo_tela = "Cartões"

    def __init__(self, ctx, parent=None):
        super().__init__(ctx, parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 20, 24, 24)
        lay.setSpacing(12)
        self.titulo = rotulo("Cartões", "titulo")
        lay.addWidget(self.titulo)
        self.vazio = EstadoVazio("Nenhum concurso ativo", "Cadastre ou importe um concurso primeiro.",
                                 [("Importar", lambda: ctx.navegar.emit("importar"))])
        lay.addWidget(self.vazio)
        self.abas = QTabWidget()
        self.estudar = AbaEstudar(self)
        self.lista = AbaLista(self)
        self.estat = AbaEstatisticas(self)
        self.abas.addTab(self.estudar, "Estudar")
        self.abas.addTab(self.lista, "Lista")
        self.abas.addTab(self.estat, "Estatísticas")
        self.abas.currentChanged.connect(lambda _: self.recarregar())
        lay.addWidget(self.abas, 1)

    def atualizar(self):
        tem = self.ctx.concurso_id is not None
        self.vazio.setVisible(not tem)
        self.abas.setVisible(tem)
        if not tem:
            return
        self.titulo.setText(f"Cartões · {self.ctx.concurso['nome']}")
        self.estudar.preencher_filtro()
        self.lista.preencher_filtro()
        self.estudar.carregar()
        self.lista.carregar()
        self.estat.carregar()

    def mudou(self):
        self.ctx.avisar_mudanca()

    def contagem_mudou(self):
        """Depois de avaliar um cartão: só o necessário, sem recarregar o app inteiro."""
        self.estat.carregar()
