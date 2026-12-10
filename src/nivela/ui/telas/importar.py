"""Importar: arquivo de sessão do dia e bloco de estado (estado inicial)."""
from __future__ import annotations

from html import escape
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (QCheckBox, QFileDialog, QHBoxLayout, QPlainTextEdit, QSplitter,
                               QTabWidget, QTextBrowser, QVBoxLayout, QWidget)

from ...domain.niveis import NOMES_NIVEL
from ...services import edital as sed
from ...services import estado as se
from ...services import importar_sessao as si
from ...services.backup import backup_automatico
from ...tempo import br, hoje
from ..comum import TelaBase, botao, confirmar, executar, fonte_mono, info, rotulo


def ler_arquivo_texto(caminho: str) -> str:
    dados = Path(caminho).read_bytes()
    for cod in ("utf-8-sig", "cp1252"):
        try:
            return dados.decode(cod)
        except UnicodeDecodeError:
            continue
    return dados.decode("utf-8", errors="replace")


class PainelImportacao(QWidget):
    """Entrada (arquivo/colar) à esquerda, prévia à direita."""

    def __init__(self, ctx, instrucao: str, filtro: str, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.filtro = filtro
        self.setAcceptDrops(True)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.addWidget(rotulo(instrucao, "suave", quebra=True))

        div = QSplitter(Qt.Horizontal)
        esq = QWidget()
        le = QVBoxLayout(esq)
        le.setContentsMargins(0, 0, 0, 0)
        linha = QHBoxLayout()
        linha.addWidget(botao("Abrir arquivo…", "primario", "Escolher o .txt salvo do chat", self.abrir_dialogo))
        linha.addWidget(botao("Colar do chat", None, "Cola o que estiver copiado", self.colar))
        linha.addStretch(1)
        le.addLayout(linha)
        self.entrada = QPlainTextEdit()
        self.entrada.setFont(fonte_mono())
        self.entrada.setPlaceholderText("Cole aqui o bloco, abra o arquivo ou arraste o .txt para esta tela.")
        le.addWidget(self.entrada, 1)
        self.b_analisar = botao("Analisar  →", None, "Valida e mostra a prévia. Nada é salvo ainda.", self.analisar)
        le.addWidget(self.b_analisar, 0, Qt.AlignRight)
        div.addWidget(esq)

        dir_ = QWidget()
        ld = QVBoxLayout(dir_)
        ld.setContentsMargins(0, 0, 0, 0)
        ld.addWidget(rotulo("Prévia das mudanças", "subtitulo"))
        self.previa_html = QTextBrowser()
        self.previa_html.setOpenExternalLinks(False)
        ld.addWidget(self.previa_html, 1)
        self.opcoes = QVBoxLayout()
        ld.addLayout(self.opcoes)
        linha2 = QHBoxLayout()
        linha2.addStretch(1)
        self.b_cancelar = botao("Limpar", None, None, self.limpar)
        self.b_importar = botao("Importar", "primario", "Grava tudo de uma vez (com backup antes).", self.importar)
        linha2.addWidget(self.b_cancelar)
        linha2.addWidget(self.b_importar)
        ld.addLayout(linha2)
        div.addWidget(dir_)
        div.setSizes([420, 560])
        lay.addWidget(div, 1)
        self.previa = None
        self.limpar()

    # --- entrada ---------------------------------------------------------------
    def abrir_dialogo(self):
        caminho, _ = QFileDialog.getOpenFileName(self, "Abrir arquivo", str(Path.home() / "Downloads"), self.filtro)
        if caminho:
            self.carregar(caminho)

    def carregar(self, caminho: str):
        texto = executar(self, ler_arquivo_texto, caminho)
        if texto is not None:
            self.entrada.setPlainText(texto)
            self.analisar()

    def colar(self):
        self.entrada.setPlainText(QGuiApplication.clipboard().text())
        self.analisar()

    def dragEnterEvent(self, ev):
        if ev.mimeData().hasUrls() or ev.mimeData().hasText():
            ev.acceptProposedAction()

    def dropEvent(self, ev):
        md = ev.mimeData()
        if md.hasUrls() and md.urls()[0].isLocalFile():
            self.carregar(md.urls()[0].toLocalFile())
        elif md.hasText():
            self.entrada.setPlainText(md.text())
            self.analisar()

    def limpar(self):
        self.previa = None
        self.previa_html.setHtml("<p style='color:gray'>A prévia aparece aqui depois de analisar.</p>")
        self._limpar_opcoes()
        self.b_importar.setEnabled(False)

    def _limpar_opcoes(self):
        while self.opcoes.count():
            w = self.opcoes.takeAt(0).widget()
            if w:
                w.deleteLater()

    def mostrar_erros(self, mensagens: list[str]):
        itens = "".join(f"<li>{escape(m)}</li>" for m in mensagens)
        self.previa_html.setHtml(f"<h3 style='color:#DC2626'>O arquivo tem problemas</h3><ul>{itens}</ul>"
                                 "<p>Corrija no chat (peça ao tutor para gerar de novo) ou edite o texto à esquerda "
                                 "e clique em Analisar.</p>")

    # --- sobrescritos ----------------------------------------------------------
    def analisar(self):
        raise NotImplementedError

    def importar(self):
        raise NotImplementedError


def _seta(antes: int, depois: int) -> str:
    if depois > antes:
        return "<span style='color:#15803D'>▲</span>"
    if depois < antes:
        return "<span style='color:#DC2626'>▼</span>"
    return "="


class ImportarSessao(PainelImportacao):
    def __init__(self, ctx, parent=None):
        super().__init__(ctx, "Arquivo que o tutor gera ao `parar` (=== SESSAO TUTOR v1 === … === FIM ===). "
                              "Reimportar o mesmo dia pergunta se deve substituir.",
                         "Sessão do tutor (*.txt *.json);;Todos os arquivos (*)", parent)
        self.criar_novos: QCheckBox | None = None

    def analisar(self):
        from ...formats.sessao import ErroFormato
        self.limpar()
        texto = self.entrada.toPlainText()
        if not texto.strip():
            return
        try:
            p = si.preparar(self.ctx.conn, texto, self.ctx.concurso_id)
        except ErroFormato as e:
            self.mostrar_erros(e.mensagens)
            return
        except si.ErroRegra as e:
            self.mostrar_erros([str(e)])
            return
        self.previa = p
        s = p.sessao
        h = [f"<h3>{escape(p.concurso_nome)} · {br(s.data)}"
             f"{' · dia leve' if s.tipo_dia == 'leve' else ''}</h3>"]
        if p.ja_importada:
            h.append("<p style='color:#B45309'><b>Esta sessão já foi importada.</b> "
                     "Importar de novo vai substituir a anterior.</p>")
        for a in p.avisos:
            h.append(f"<p style='color:#B45309'>⚠ {escape(a)}</p>")
        pct = f" ({p.total_acertos / p.total_questoes:.0%})" if p.total_questoes else ""
        h.append(f"<p>{len(s.lotes)} lote(s) · {p.total_questoes} questões · {p.total_acertos} acertos{pct}"
                 f"{f' · {s.horas_estudadas:g} h' if s.horas_estudadas is not None else ''}</p>")
        if p.mudancas:
            h.append("<h4>Níveis</h4><table cellspacing=0 cellpadding=3>")
            for m in p.mudancas:
                h.append(f"<tr><td>{_seta(m.antes_app, m.depois)}</td><td><b>{m.codigo}</b></td>"
                         f"<td>{m.antes_app} → {m.depois}</td><td style='color:gray'>{escape(m.motivo)}</td></tr>")
                for d in m.divergencias:
                    h.append(f"<tr><td></td><td colspan=3 style='color:#B45309'>⚠ {escape(d)} "
                             f"(regras sugerem {m.sugerido})</td></tr>")
            h.append("</table>")
            if p.tem_divergencias:
                h.append("<p style='color:gray'>Divergências são só avisos: o nível do tutor é o que vale. "
                         "Você pode ajustar depois em Edital e conteúdo.</p>")
        if s.lidos:
            h.append(f"<p><b>Lidos:</b> {escape(' '.join(s.lidos))}</p>")
        if s.erros:
            h.append("<h4>Erros novos</h4><ul>" + "".join(
                f"<li><b>{escape(e.assunto)}</b> [{e.tipo or '?'}] {escape(e.regra)}"
                f"{' · recorrente' if e.recorrente else ''}</li>" for e in s.erros) + "</ul>")
        if s.revisoes:
            h.append("<p><b>Revisões agendadas:</b> " + ", ".join(
                f"{r.assunto} em {br(r.data)}" for r in s.revisoes) + "</p>")
        if s.banco:
            n = sum(len(b.numeros) for b in s.banco)
            h.append(f"<p><b>Questões do banco usadas:</b> {n} "
                     f"({escape(', '.join(sorted({b.prova for b in s.banco})))})</p>")
        if s.simulados:
            h.append("<p><b>Simulados:</b> " + ", ".join(
                f"{br(x.data)}: {x.nota_total if x.nota_total is not None else '?'}" for x in s.simulados) + "</p>")
        if s.observacoes:
            h.append(f"<p><b>Observações:</b> {escape(s.observacoes)}</p>")
        self.previa_html.setHtml("".join(h))

        if p.assuntos_novos:
            self.criar_novos = QCheckBox(f"Criar os assuntos que não existem: {', '.join(p.assuntos_novos)}")
            self.criar_novos.setChecked(True)
            self.criar_novos.setToolTip("Desmarque para ignorar o que o arquivo diz sobre esses assuntos.")
            self.opcoes.addWidget(self.criar_novos)
        else:
            self.criar_novos = None
        self.b_importar.setText("Substituir sessão" if p.ja_importada else "Importar")
        self.b_importar.setEnabled(True)

    def importar(self):
        p = self.previa
        if p is None:
            return
        if p.ja_importada and not confirmar(
                self, "Substituir sessão", f"A sessão {p.sessao.id_sessao} já existe. Substituir pelos dados "
                                           "deste arquivo?", "Substituir"):
            return
        conn = self.ctx.conn
        executar(self, backup_automatico, conn, self.ctx.pasta_backups, "importacao")
        criar = self.criar_novos.isChecked() if self.criar_novos else True
        sid = executar(self, si.aplicar, conn, p, criar, p.ja_importada)
        if sid is None:
            return
        info(self, "Sessão importada", f"Sessão de {br(p.sessao.data)} importada.")
        self.entrada.clear()
        self.limpar()
        self.ctx.avisar_mudanca(concurso_trocou=p.concurso_id is None)
        self.ctx.navegar.emit("inicio")


class ImportarEstado(PainelImportacao):
    def __init__(self, ctx, parent=None):
        super().__init__(ctx, "Bloco de estado (=== ESTADO TUTOR … === … === FIM ===). Cria o concurso, as "
                              "disciplinas e os assuntos que faltarem e define níveis, lidos, revisões, erros "
                              "recorrentes e simulados.",
                         "Texto (*.txt);;Todos os arquivos (*)", parent)
        self.usar_ativo: QCheckBox | None = None

    def analisar(self):
        from ...formats.sessao import ErroFormato
        self.limpar()
        texto = self.entrada.toPlainText()
        if not texto.strip():
            return
        try:
            p = se.preparar_importacao(self.ctx.conn, texto)
        except ErroFormato as e:
            self.mostrar_erros(e.mensagens)
            return
        self._mostrar(p)
        ativo = self.ctx.concurso
        if p.concurso_id is None and ativo is not None:
            self.usar_ativo = QCheckBox(f"Importar no concurso ativo “{ativo['nome']}” em vez de criar outro")
            self.usar_ativo.toggled.connect(self._trocar_destino)
            self.opcoes.addWidget(self.usar_ativo)
        else:
            self.usar_ativo = None

    def _trocar_destino(self, usar: bool):
        texto = self.entrada.toPlainText()
        cid = self.ctx.concurso_id if usar else None
        p = executar(self, se.preparar_importacao, self.ctx.conn, texto, cid)
        if p:
            self._mostrar(p)

    def _mostrar(self, p):
        self.previa = p
        e = p.estado
        h = [f"<h3>{escape(p.concurso_nome)}</h3>"]
        for a in p.avisos:
            h.append(f"<p style='color:#B45309'>⚠ {escape(a)}</p>")
        cab = []
        if e.data:
            cab.append(f"estado de {br(e.data)}")
        if e.dias_restantes is not None:
            cab.append(f"{e.dias_restantes} dias para a prova")
        if e.meta is not None:
            cab.append(f"meta {e.meta:g}/{e.total or '?'}")
        h.append(f"<p>{' · '.join(cab)}</p>")
        if p.disciplinas_novas:
            h.append(f"<p><b>Disciplinas novas:</b> {', '.join(p.disciplinas_novas)} "
                     "<span style='color:gray'>(complete nome e nº de questões depois)</span></p>")
        if p.assuntos_novos:
            h.append(f"<p><b>Assuntos novos ({len(p.assuntos_novos)}):</b> {' '.join(p.assuntos_novos)}</p>")
        if p.mudancas:
            h.append("<h4>Níveis</h4><p>" + " &nbsp; ".join(
                f"{_seta(a, b)} <b>{c}</b> {a}→{b}" for c, a, b in p.mudancas) + "</p>")
        cont = {n: sum(1 for v in e.niveis.values() if v == n) for n in range(5)}
        h.append("<p style='color:gray'>" + " · ".join(
            f"{cont[n]} em {n} ({NOMES_NIVEL[n].lower()})" for n in range(5) if cont[n]) + "</p>")
        if e.lidos:
            h.append(f"<p><b>Lidos:</b> {' '.join(e.lidos)}</p>")
        if e.ultima_revisao:
            h.append("<p><b>Últimas revisões:</b> " + ", ".join(
                f"{c} {br(d)}" for c, d in e.ultima_revisao.items()) + "</p>")
        if e.erros_recorrentes:
            h.append("<p><b>Erros recorrentes:</b></p><ul>" + "".join(
                f"<li><b>{x.assunto}</b>: {escape(x.texto)}</li>" for x in e.erros_recorrentes) + "</ul>")
        if e.simulados:
            h.append("<p><b>Simulados:</b> " + ", ".join(
                f"{br(s.data)}: {s.total if s.total is not None else '?'}" for s in e.simulados) + "</p>")
        if e.observacoes:
            h.append(f"<p><b>Observações:</b> {escape(e.observacoes)}</p>")
        self.previa_html.setHtml("".join(h))
        self.b_importar.setEnabled(True)

    def importar(self):
        p = self.previa
        if p is None:
            return
        conn = self.ctx.conn
        executar(self, backup_automatico, conn, self.ctx.pasta_backups, "importacao-estado")
        cid = executar(self, se.aplicar_importacao, conn, p, hoje())
        if cid is None:
            return
        trocou = self.ctx.concurso_id != cid
        if trocou:
            from ...services.conteudo import ativar_concurso
            executar(self, ativar_concurso, conn, cid)
        info(self, "Estado importado", "Pronto. Confira as disciplinas novas em Edital e conteúdo "
                                       "(nome e nº de questões) para a prioridade ficar mais precisa.")
        self.entrada.clear()
        self.limpar()
        self.ctx.avisar_mudanca(concurso_trocou=True)
        self.ctx.navegar.emit("inicio")


class ImportarEdital(PainelImportacao):
    def __init__(self, ctx, parent=None):
        super().__init__(ctx, "Edital estruturado (=== EDITAL TUTOR v1 === … === FIM ===): dados do concurso, "
                              "disciplinas e assuntos com nome. Completa o que já existe e cria o que falta; "
                              "níveis e histórico não mudam.",
                         "Edital (*.txt *.json);;Todos os arquivos (*)", parent)
        self.usar_ativo: QCheckBox | None = None

    def analisar(self):
        from ...formats.sessao import ErroFormato
        self.limpar()
        texto = self.entrada.toPlainText()
        if not texto.strip():
            return
        try:
            p = sed.preparar(self.ctx.conn, texto)
        except ErroFormato as e:
            self.mostrar_erros(e.mensagens)
            return
        except sed.ErroRegra as e:
            self.mostrar_erros([str(e)])
            return
        self._mostrar(p)
        ativo = self.ctx.concurso
        if p.concurso_id is None and ativo is not None:
            self.usar_ativo = QCheckBox(f"Aplicar no concurso ativo “{ativo['nome']}” em vez de criar outro")
            self.usar_ativo.toggled.connect(self._trocar_destino)
            self.opcoes.addWidget(self.usar_ativo)

    def _trocar_destino(self, usar: bool):
        cid = self.ctx.concurso_id if usar else None
        p = executar(self, sed.preparar, self.ctx.conn, self.entrada.toPlainText(), cid)
        if p:
            self._mostrar(p)

    def _mostrar(self, p):
        self.previa = p
        e = p.edital
        h = [f"<h3>{escape(p.concurso_nome)}</h3>"]
        for a in p.avisos:
            h.append(f"<p style='color:#B45309'>⚠ {escape(a)}</p>")
        if p.sem_mudancas:
            h.append("<p>Nada muda: o app já tem esses dados.</p>")
        if p.campos:
            h.append("<h4>Dados do concurso</h4><table cellspacing=0 cellpadding=3>")
            for campo, antes, depois in p.campos:
                antes_txt = "—" if antes in (None, "") else escape(str(antes))
                h.append(f"<tr><td><b>{sed.NOMES_CAMPO.get(campo, campo)}</b></td>"
                         f"<td style='color:gray'>{antes_txt}</td><td>→ {escape(str(depois))}</td></tr>")
            h.append("</table>")
        if e.criterios is not None:
            h.append("<p><b>Desempate:</b> " + "; ".join(
                escape(d) + (f" ({s})" if s else "") for d, s in e.criterios) + "</p>")
        if e.datas:
            h.append("<p><b>Cronograma:</b> " + ", ".join(f"{escape(t)} {br(d)}" for t, d, _ in e.datas) + "</p>")
        h.append("<h4>Conteúdo</h4><ul>")
        for d in e.disciplinas:
            marca = " <i>(nova)</i>" if d.sigla in p.disciplinas_novas else (
                " <i>(atualizada)</i>" if d.sigla in p.disciplinas_alteradas else "")
            q = f" · {d.questoes} questões" if d.questoes is not None else ""
            h.append(f"<li><b>{d.sigla}</b> {escape(d.nome or '')}{q}{marca} · {len(d.assuntos)} assuntos</li>")
        h.append("</ul>")
        if p.assuntos_novos:
            h.append(f"<p><b>Assuntos novos ({len(p.assuntos_novos)}):</b> {' '.join(p.assuntos_novos)}</p>")
        if p.assuntos_alterados:
            h.append(f"<p><b>Assuntos atualizados ({len(p.assuntos_alterados)}):</b> "
                     f"{' '.join(p.assuntos_alterados)}</p>")
        if p.nomes_novos:
            h.append(f"<p style='color:gray'>{p.nomes_novos} assunto(s) passam a ter nome.</p>")
        self.previa_html.setHtml("".join(h))
        self.b_importar.setEnabled(not p.sem_mudancas)

    def importar(self):
        p = self.previa
        if p is None:
            return
        conn = self.ctx.conn
        executar(self, backup_automatico, conn, self.ctx.pasta_backups, "importacao-edital")
        cid = executar(self, sed.aplicar, conn, p)
        if cid is None:
            return
        if self.ctx.concurso_id != cid:
            from ...services.conteudo import ativar_concurso
            executar(self, ativar_concurso, conn, cid)
        info(self, "Edital importado", "Pronto. Confira em Edital e conteúdo.")
        self.entrada.clear()
        self.limpar()
        self.ctx.avisar_mudanca(concurso_trocou=True)
        self.ctx.navegar.emit("conteudo")


class TelaImportar(TelaBase):
    titulo_tela = "Importar"

    def __init__(self, ctx, parent=None):
        super().__init__(ctx, parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 20, 24, 24)
        lay.setSpacing(12)
        lay.addWidget(rotulo("Importar", "titulo"))
        self.abas = QTabWidget()
        self.sessao = ImportarSessao(ctx)
        self.estado = ImportarEstado(ctx)
        self.edital = ImportarEdital(ctx)
        self.abas.addTab(self.sessao, "Sessão do dia")
        self.abas.addTab(self.estado, "Bloco de estado")
        self.abas.addTab(self.edital, "Edital (dados e nomes)")
        lay.addWidget(self.abas, 1)

    def mostrar_aba(self, nome: str):
        self.abas.setCurrentWidget({"estado": self.estado, "edital": self.edital}.get(nome, self.sessao))
