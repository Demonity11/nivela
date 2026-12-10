"""Edital e conteúdo: disciplinas e assuntos em árvore."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QColorDialog, QComboBox, QDialog,
                               QDialogButtonBox, QFormLayout, QHBoxLayout, QHeaderView, QLineEdit,
                               QPushButton, QSpinBox, QTreeWidget, QTreeWidgetItem, QVBoxLayout)

from ...domain.niveis import NOMES_NIVEL
from ...domain.prioridade import meta_do_assunto
from ...repo import conteudo as rt
from ...repo import estudo
from ...services import conteudo as sc
from ...tempo import br, hoje, iso
from ..comum import EstadoVazio, TelaBase, aviso, botao, confirmar, executar, rotulo
from ..widgets.campos import CampoData, NumeroOpcional


def _botoes_dialogo(dlg, salvar):
    b = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
    b.button(QDialogButtonBox.Save).setText("Salvar")
    b.button(QDialogButtonBox.Cancel).setText("Cancelar")
    b.accepted.connect(salvar)
    b.rejected.connect(dlg.reject)
    return b


class DialogoDisciplina(QDialog):
    def __init__(self, ctx, concurso_id, disc=None, parent=None):
        super().__init__(parent)
        self.ctx, self.cid, self.disc = ctx, concurso_id, disc
        self.setWindowTitle("Editar disciplina" if disc else "Nova disciplina")
        form = QFormLayout(self)
        self.sigla = QLineEdit()
        self.sigla.setPlaceholderText("LP, MAT, CT…")
        self.nome = QLineEdit()
        self.questoes = QSpinBox()
        self.questoes.setRange(0, 500)
        self.peso = NumeroOpcional(100, 2)
        self.peso.setRange(0, 100)
        self.peso.setValue(1)
        self.minimo = NumeroOpcional(500)
        self.cor = disc["cor"] if disc else None
        self.b_cor = QPushButton("Escolher cor…")
        self.b_cor.clicked.connect(self._escolher_cor)
        self._pintar()
        form.addRow("Sigla *", self.sigla)
        form.addRow("Nome *", self.nome)
        form.addRow("Questões na prova", self.questoes)
        form.addRow("Peso", self.peso)
        form.addRow("Mínimo na disciplina", self.minimo)
        form.addRow("Cor", self.b_cor)
        form.addRow(_botoes_dialogo(self, self.salvar))
        if disc:
            self.sigla.setText(disc["sigla"])
            self.nome.setText(disc["nome"])
            self.questoes.setValue(disc["n_questoes"] or 0)
            self.peso.setValue(disc["peso"] if disc["peso"] is not None else 1)
            self.minimo.definir(disc["minimo"])

    def _pintar(self):
        if self.cor:
            self.b_cor.setStyleSheet(f"background:{self.cor}; color:#111;")

    def _escolher_cor(self):
        c = QColorDialog.getColor(QColor(self.cor or "#3B82F6"), self, "Cor da disciplina")
        if c.isValid():
            self.cor = c.name()
            self._pintar()

    def salvar(self):
        campos = {"sigla": self.sigla.text(), "nome": self.nome.text().strip() or self.sigla.text().strip(),
                  "n_questoes": self.questoes.value(), "peso": self.peso.value(),
                  "minimo": self.minimo.valor()}
        if self.cor:
            campos["cor"] = self.cor
        if self.disc:
            ok = executar(self, lambda: sc.atualizar_disciplina(self.ctx.conn, self.disc["id"], campos) or True)
        else:
            ok = executar(self, sc.criar_disciplina, self.ctx.conn, self.cid, campos)
        if ok:
            self.accept()


class DialogoAssunto(QDialog):
    def __init__(self, ctx, concurso_id, assunto=None, disciplina_id=None, parent=None):
        super().__init__(parent)
        self.ctx, self.cid, self.assunto = ctx, concurso_id, assunto
        self.setWindowTitle(f"Assunto {assunto['codigo']}" if assunto else "Novo assunto")
        self.setMinimumWidth(460)
        form = QFormLayout(self)
        self.disc = QComboBox()
        for d in rt.disciplinas(ctx.conn, concurso_id):
            self.disc.addItem(f"{d['sigla']} — {d['nome']}", d["id"])
        self.codigo = QLineEdit()
        self.codigo.setPlaceholderText("Ex.: CT12")
        self.nome = QLineEdit()
        self.paginas = QLineEdit()
        self.paginas.setPlaceholderText("Ex.: 45–52")
        self.estrela = QCheckBox("★ Alta incidência (meta padrão 4)")
        self.meta = QSpinBox()
        self.meta.setRange(0, 4)
        self.meta.setSpecialValueText("Padrão")
        self.meta.setToolTip("Padrão = 3, ou 4 para assuntos ★")
        self.questoes = NumeroOpcional(500, 1, "Automático")
        self.questoes.setToolTip("Automático = divide as questões da disciplina entre os assuntos (★ vale 2).")
        self.lido = CampoData("lido em")
        self.nivel = QSpinBox()
        self.nivel.setRange(0, 4)
        self.nivel.setToolTip("\n".join(f"{k} = {v}" for k, v in NOMES_NIVEL.items()))
        self.motivo = QLineEdit()
        self.motivo.setPlaceholderText("Motivo do ajuste (aparece no histórico)")
        form.addRow("Disciplina *", self.disc)
        form.addRow("Código *", self.codigo)
        form.addRow("Nome", self.nome)
        form.addRow("Páginas", self.paginas)
        form.addRow("", self.estrela)
        form.addRow("Meta de nível", self.meta)
        form.addRow("Questões estimadas", self.questoes)
        form.addRow("Leitura", self.lido)
        form.addRow("Nível atual", self.nivel)
        form.addRow("", self.motivo)
        form.addRow(_botoes_dialogo(self, self.salvar))
        if disciplina_id:
            self.disc.setCurrentIndex(max(self.disc.findData(disciplina_id), 0))
        self._nivel_original = 0
        if assunto:
            self.disc.setCurrentIndex(max(self.disc.findData(assunto["disciplina_id"]), 0))
            self.codigo.setText(assunto["codigo"])
            self.nome.setText(assunto["nome"] or "")
            self.paginas.setText(assunto["paginas"] or "")
            self.estrela.setChecked(bool(assunto["estrela"]))
            self.meta.setValue(assunto["meta_nivel"] or 0)
            self.questoes.definir(assunto["questoes_estimadas"])
            if assunto["lido"]:
                self.lido.check.setChecked(True)
                if assunto["lido_em"]:
                    self.lido.definir(assunto["lido_em"])
            self._nivel_original = assunto["nivel_atual"]
            self.nivel.setValue(assunto["nivel_atual"])
            hist = estudo.historico_do_assunto(ctx.conn, assunto["id"])
            if hist:
                txt = "\n".join(f"{br(h['data'])}: {h['antes']}→{h['depois']} ({h['origem']}) {h['motivo'] or ''}"
                                for h in hist[-8:])
                self.nivel.setToolTip("Histórico recente:\n" + txt)
        self.motivo.setVisible(False)
        self.nivel.valueChanged.connect(lambda v: self.motivo.setVisible(v != self._nivel_original))

    def salvar(self):
        lido_em = self.lido.valor()
        campos = {"disciplina_id": self.disc.currentData(), "codigo": self.codigo.text(),
                  "nome": self.nome.text().strip(), "paginas": self.paginas.text().strip() or None,
                  "estrela": int(self.estrela.isChecked()), "meta_nivel": self.meta.value() or None,
                  "questoes_estimadas": self.questoes.valor(), "lido": int(lido_em is not None),
                  "lido_em": lido_em}
        conn = self.ctx.conn
        if self.assunto:
            aid = self.assunto["id"]
            if executar(self, lambda: sc.atualizar_assunto(conn, aid, campos) or True) is None:
                return
        else:
            aid = executar(self, sc.criar_assunto, conn, self.cid, campos)
            if aid is None:
                return
        if self.nivel.value() != self._nivel_original:
            if executar(self, lambda: sc.definir_nivel_manual(
                    conn, aid, self.nivel.value(), self.motivo.text().strip(), iso(hoje())) or True) is None:
                return
        self.accept()


class TelaConteudo(TelaBase):
    titulo_tela = "Edital e conteúdo"

    def __init__(self, ctx, parent=None):
        super().__init__(ctx, parent)
        self._selecionar_depois: int | None = None
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 20, 24, 24)
        lay.setSpacing(12)
        self.titulo = rotulo("Edital e conteúdo", "titulo")
        lay.addWidget(self.titulo)
        self.vazio = EstadoVazio("Nenhum concurso ativo", "Cadastre ou ative um concurso primeiro.",
                                 [("Ir para Concursos", lambda: ctx.navegar.emit("concursos"))])
        lay.addWidget(self.vazio)

        barra = QHBoxLayout()
        barra.addWidget(botao("+ Disciplina", "primario", ao_clicar=self.nova_disciplina))
        barra.addWidget(botao("+ Assunto", "primario", ao_clicar=self.novo_assunto))
        self.b_editar = botao("Editar", ao_clicar=self.editar)
        self.b_excluir = botao("Excluir", "perigo", ao_clicar=self.excluir)
        self.b_cima = botao("↑", dica="Mover para cima", ao_clicar=lambda: self.mover(True))
        self.b_baixo = botao("↓", dica="Mover para baixo", ao_clicar=lambda: self.mover(False))
        for b in (self.b_editar, self.b_excluir, self.b_cima, self.b_baixo):
            barra.addWidget(b)
        barra.addStretch(1)
        self.filtro = QLineEdit()
        self.filtro.setPlaceholderText("Filtrar por código ou nome…")
        self.filtro.setClearButtonEnabled(True)
        self.filtro.textChanged.connect(self._filtrar)
        self.filtro.setMaximumWidth(260)
        barra.addWidget(self.filtro)
        lay.addLayout(barra)
        self._barra_widgets = [barra.itemAt(i).widget() for i in range(barra.count()) if barra.itemAt(i).widget()]

        self.aviso = QHBoxLayout()
        self.txt_aviso = rotulo("", "aviso", quebra=True)
        self.b_aviso = botao("Importar edital", None, "Traz nomes, nº de questões, ★ e dados da prova",
                             lambda: ctx.navegar.emit("importar"))
        self.aviso.addWidget(self.txt_aviso, 1)
        self.aviso.addWidget(self.b_aviso)
        lay.addLayout(self.aviso)
        self.arvore = QTreeWidget()
        self.arvore.setColumnCount(8)
        self.arvore.setHeaderLabels(["Código", "Nome", "Nível", "Meta", "★", "Questões", "Páginas", "Lido"])
        self.arvore.setAlternatingRowColors(True)
        self.arvore.setSelectionMode(QAbstractItemView.SingleSelection)
        self.arvore.setUniformRowHeights(True)
        h = self.arvore.header()
        h.setSectionResizeMode(QHeaderView.ResizeToContents)
        h.setSectionResizeMode(1, QHeaderView.Stretch)
        self.arvore.itemDoubleClicked.connect(lambda *_: self.editar())
        self.arvore.itemSelectionChanged.connect(self._botoes)
        lay.addWidget(self.arvore, 1)
        self.resumo = rotulo("", "suave")
        lay.addWidget(self.resumo)
        ctx.tema.mudou.connect(lambda: self.isVisible() and self.recarregar())

    def selecionar_assunto(self, assunto_id: int):
        self._selecionar_depois = assunto_id
        if self.isVisible():
            self.recarregar()

    def atualizar(self):
        cid = self.ctx.concurso_id
        tem = cid is not None
        self.vazio.setVisible(not tem)
        self.arvore.setVisible(tem)
        for w in self._barra_widgets:
            w.setVisible(tem)
        if not tem:
            self.txt_aviso.setVisible(False)
            self.b_aviso.setVisible(False)
            return
        c = self.ctx.concurso
        self.titulo.setText(f"Edital e conteúdo · {c['nome']}")
        conn = self.ctx.conn
        abertos = {self.arvore.topLevelItem(i).data(0, Qt.UserRole + 1)
                   for i in range(self.arvore.topLevelItemCount()) if self.arvore.topLevelItem(i).isExpanded()}
        primeira_vez = self.arvore.topLevelItemCount() == 0
        self.arvore.clear()
        cores = self.ctx.tema.cores_nivel
        txt = QColor(self.ctx.tema.texto_nivel)
        por_disc: dict[int, list] = {}
        for a in rt.assuntos(conn, cid):
            por_disc.setdefault(a["disciplina_id"], []).append(a)
        alvo = None
        total = 0
        for d in rt.disciplinas(conn, cid):
            lista = por_disc.get(d["id"], [])
            total += len(lista)
            it = QTreeWidgetItem([d["sigla"], d["nome"], "", "", "", str(d["n_questoes"] or "—"), "",
                                  f"{sum(1 for a in lista if a['lido'])}/{len(lista)}"])
            it.setData(0, Qt.UserRole, ("disciplina", d["id"]))
            it.setData(0, Qt.UserRole + 1, d["id"])
            f = it.font(0)
            f.setBold(True)
            for col in range(8):
                it.setFont(col, f)
            if d["cor"]:
                it.setForeground(0, QBrush(QColor(d["cor"])))
            self.arvore.addTopLevelItem(it)
            for a in lista:
                meta = meta_do_assunto(a["meta_nivel"], bool(a["estrela"]))
                filho = QTreeWidgetItem([
                    a["codigo"], a["nome"] or "", str(a["nivel_atual"]), str(meta),
                    "★" if a["estrela"] else "",
                    "auto" if a["questoes_estimadas"] is None else f"{a['questoes_estimadas']:g}",
                    a["paginas"] or "", br(a["lido_em"]) if a["lido"] and a["lido_em"] else ("✓" if a["lido"] else "")])
                filho.setData(0, Qt.UserRole, ("assunto", a["id"]))
                filho.setBackground(2, QBrush(QColor(cores.get(a["nivel_atual"], cores[0]))))
                filho.setForeground(2, QBrush(txt))
                filho.setTextAlignment(2, Qt.AlignCenter)
                filho.setToolTip(2, NOMES_NIVEL.get(a["nivel_atual"], ""))
                it.addChild(filho)
                if a["id"] == self._selecionar_depois:
                    alvo = filho
            it.setExpanded(primeira_vez or d["id"] in abertos)
        if alvo:
            alvo.parent().setExpanded(True)
            self.arvore.setCurrentItem(alvo)
            self.arvore.scrollToItem(alvo)
            self._selecionar_depois = None
        self.resumo.setText(f"{self.arvore.topLevelItemCount()} disciplinas · {total} assuntos. "
                            "Dê dois cliques para editar.")
        sem_nome = sum(1 for lst in por_disc.values() for a in lst if not a["nome"])
        mostrar = bool(total) and sem_nome * 2 >= total
        self.txt_aviso.setText(f"⚠ {sem_nome} de {total} assuntos estão só com o código. Importe o edital do "
                               "tutor para preencher nomes, nº de questões e ★ de uma vez.")
        self.txt_aviso.setVisible(mostrar)
        self.b_aviso.setVisible(mostrar)
        self._filtrar(self.filtro.text())
        self._botoes()

    def _filtrar(self, texto: str):
        t = texto.strip().lower()
        for i in range(self.arvore.topLevelItemCount()):
            d = self.arvore.topLevelItem(i)
            algum = False
            for j in range(d.childCount()):
                f = d.child(j)
                ok = not t or t in f.text(0).lower() or t in f.text(1).lower()
                f.setHidden(not ok)
                algum |= ok
            d.setHidden(bool(t) and not algum and t not in d.text(0).lower())
            if t and algum:
                d.setExpanded(True)

    def _sel(self):
        it = self.arvore.currentItem()
        return (it.data(0, Qt.UserRole) if it else None), it

    def _botoes(self):
        (dado, _) = self._sel()
        for b in (self.b_editar, self.b_excluir, self.b_cima, self.b_baixo):
            b.setEnabled(dado is not None)

    def nova_disciplina(self):
        if DialogoDisciplina(self.ctx, self.ctx.concurso_id, None, self).exec():
            self.ctx.avisar_mudanca()

    def novo_assunto(self):
        if not rt.disciplinas(self.ctx.conn, self.ctx.concurso_id):
            aviso(self, "Falta a disciplina", "Cadastre uma disciplina primeiro (ex.: LP, MAT, CT).")
            return
        dado, _ = self._sel()
        disc_id = None
        if dado:
            disc_id = dado[1] if dado[0] == "disciplina" else rt.assunto(self.ctx.conn, dado[1])["disciplina_id"]
        if DialogoAssunto(self.ctx, self.ctx.concurso_id, None, disc_id, self).exec():
            self.ctx.avisar_mudanca()

    def editar(self):
        dado, _ = self._sel()
        if not dado:
            return
        conn = self.ctx.conn
        if dado[0] == "disciplina":
            d = conn.execute("SELECT * FROM disciplina WHERE id=?", (dado[1],)).fetchone()
            ok = DialogoDisciplina(self.ctx, self.ctx.concurso_id, d, self).exec()
        else:
            self._selecionar_depois = dado[1]
            ok = DialogoAssunto(self.ctx, self.ctx.concurso_id, rt.assunto(conn, dado[1]), None, self).exec()
        if ok:
            self.ctx.avisar_mudanca()

    def excluir(self):
        dado, it = self._sel()
        if not dado:
            return
        if dado[0] == "disciplina":
            msg = (f"Excluir a disciplina {it.text(0)} e seus {it.childCount()} assuntos, "
                   "com o histórico de níveis deles?")
        else:
            msg = f"Excluir o assunto {it.text(0)} e o histórico de níveis dele?"
        if not confirmar(self, "Excluir", msg + "\n\nUm backup automático é feito antes.", "Excluir", True):
            return
        from ...services.backup import backup_automatico
        executar(self, backup_automatico, self.ctx.conn, self.ctx.pasta_backups, "antes-excluir")
        if dado[0] == "disciplina":
            executar(self, rt.excluir_disciplina, self.ctx.conn, dado[1])
        else:
            executar(self, rt.excluir_assunto, self.ctx.conn, dado[1])
        self.ctx.avisar_mudanca()

    def mover(self, para_cima: bool):
        dado, _ = self._sel()
        if not dado:
            return
        if dado[0] == "assunto":
            self._selecionar_depois = dado[1]
        if executar(self, sc.mover, self.ctx.conn, dado[0], dado[1], para_cima):
            self.ctx.avisar_mudanca()
