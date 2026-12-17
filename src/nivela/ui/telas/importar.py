"""Importar: uma tela só, para qualquer combinação de blocos do tutor.

Edital, sessões e bloco de estado podem vir juntos (num arquivo, em vários arquivos ou
colados): a ordem e as regras estão em services/importacao_multipla.py.
"""
from __future__ import annotations

from html import escape
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (QCheckBox, QFileDialog, QHBoxLayout, QPlainTextEdit, QSplitter, QTextBrowser, QVBoxLayout,
                               QWidget)

from ...domain.niveis import NOMES_NIVEL
from ...formats.sessao import ErroFormato
from ...repo import concursos as rc
from ...services import edital as sed
from ...services import importacao_multipla as im
from ...services.backup import backup_automatico
from ...tempo import br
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
        caminhos, _ = QFileDialog.getOpenFileNames(self, "Abrir arquivo(s)", str(Path.home() / "Downloads"),
                                                   self.filtro)
        if caminhos:
            self.carregar(*caminhos)

    def carregar(self, *caminhos: str):
        textos = []
        for c in sorted(caminhos):
            t = executar(self, ler_arquivo_texto, c)
            if t is None:
                return
            textos.append(t)
        self.entrada.setPlainText("\n\n".join(textos))
        self.analisar()

    def colar(self):
        self.entrada.setPlainText(QGuiApplication.clipboard().text())
        self.analisar()

    def dragEnterEvent(self, ev):
        if ev.mimeData().hasUrls() or ev.mimeData().hasText():
            ev.acceptProposedAction()

    def dropEvent(self, ev):
        md = ev.mimeData()
        locais = [u.toLocalFile() for u in md.urls() if u.isLocalFile()] if md.hasUrls() else []
        if locais:
            self.carregar(*locais)
        elif md.hasText():
            self.entrada.setPlainText(md.text())
            self.analisar()

    def limpar(self):
        self.previa = None
        self._escolhas = {}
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

    # --- análise e importação -----------------------------------------------------
    def analisar(self):
        self.limpar()
        texto = self.entrada.toPlainText()
        if not texto.strip():
            return
        try:
            lote = im.previa(self.ctx.conn, texto, self.ctx.concurso_id)
        except ErroFormato as e:
            self.mostrar_erros(e.mensagens)
            return
        self.previa, self._texto = lote, texto
        self.previa_html.setHtml(html_lote(lote))
        self._escolhas = {}
        for item in lote.itens:          # divergência tutor × regras: o aluno escolhe qual nível vale
            if item.tipo != "sessao" or item.previa is None:
                continue
            for m in item.previa.mudancas:
                if m.divergencias and not m.calculado and m.sugerido != m.depois:
                    if not self._escolhas:
                        self.opcoes.addWidget(rotulo("Divergências: marque onde quer usar o nível calculado pelo "
                                                     "app (desmarcado = vale o do tutor).", "suave", quebra=True))
                    cb = QCheckBox(f"{item.previa.rotulo(m.codigo)}: usar o nível do app ({m.sugerido}) em vez "
                                   f"do tutor ({m.depois})")
                    self.opcoes.addWidget(cb)
                    self._escolhas[f"{item.previa.sessao.id_sessao}:{m.codigo}"] = cb
        n = len(lote.itens)
        self.b_importar.setText("Importar" if n == 1 else f"Importar tudo ({n})")
        self.b_importar.setEnabled(not lote.tem_erros and n > 0)

    def importar(self):
        lote = self.previa
        if lote is None:
            return
        if lote.substituicoes and not confirmar(
                self, "Substituir sessões", "Estas sessões já existem e serão substituídas pelos dados novos:\n"
                + "\n".join(lote.substituicoes), "Substituir e importar"):
            return
        conn = self.ctx.conn
        executar(self, backup_automatico, conn, self.ctx.pasta_backups, "importacao")
        usar_app = {k for k, cb in getattr(self, "_escolhas", {}).items() if cb.isChecked()}
        feito = executar(self, im.gravar, conn, self._texto, self.ctx.concurso_id, None, usar_app)
        if feito is None:
            return
        c = rc.por_nome(conn, feito.concurso_nome) if feito.concurso_nome else None
        if c and c["id"] != self.ctx.concurso_id:
            from ...services.conteudo import ativar_concurso
            executar(self, ativar_concurso, conn, c["id"])
        partes = [f"{i.rotulo}: {i.resumo}" for i in feito.itens]
        dica = ""
        if all(i.tipo == "estado" for i in feito.itens) and any(
                i.previa.assuntos_novos for i in feito.itens):
            dica = ("\n\nOs assuntos foram criados só com o código. Importe também o edital (EDITAL TUTOR v1) "
                    "para ter nomes, nº de questões por disciplina e ★.")
        info(self, "Importação concluída", "\n".join(partes) + dica)
        self.entrada.clear()
        self.limpar()
        self.ctx.avisar_mudanca(concurso_trocou=True)
        self.ctx.navegar.emit("inicio")


def _seta(antes: int, depois: int) -> str:
    if depois > antes:
        return "<span style='color:#15803D'>▲</span>"
    if depois < antes:
        return "<span style='color:#DC2626'>▼</span>"
    return "="


def html_sessao(p, cab: str = "h3") -> str:
    s = p.sessao
    h = [f"<{cab}>{escape(p.concurso_nome)} · {br(s.data)}"
         f"{' · dia leve' if s.tipo_dia == 'leve' else ''}</{cab}>"]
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
            h.append(f"<tr><td>{_seta(m.antes_app, m.depois)}</td><td><b>{escape(p.rotulo(m.codigo))}</b></td>"
                     f"<td>{m.antes_app} → {m.depois}</td><td style='color:gray'>{escape(m.motivo)}</td></tr>")
            for d in m.divergencias:
                h.append(f"<tr><td></td><td colspan=3 style='color:#B45309'>⚠ {escape(d)} "
                         f"(regras sugerem {m.sugerido})</td></tr>")
        h.append("</table>")
        if p.tem_divergencias:
            h.append("<p style='color:gray'>Nas divergências, vale o nível do tutor, a menos que você marque, "
                     "abaixo da prévia, para usar o nível do app. Dá para ajustar depois em Edital e conteúdo.</p>")
    if s.lidos:
        h.append(f"<p><b>Lidos:</b> {escape(' '.join(s.lidos))}</p>")
    if s.erros:
        h.append("<h4>Erros novos</h4><ul>" + "".join(
            f"<li><b>{escape(p.rotulo(e.assunto))}</b> [{e.tipo or '?'}] {escape(e.regra)}"
            f"{' · recorrente' if e.recorrente else ''}</li>" for e in s.erros) + "</ul>")
    if s.revisoes:
        h.append("<p><b>Revisões agendadas:</b> " + ", ".join(
            f"{escape(p.rotulo(r.assunto))} em {br(r.data)}" for r in s.revisoes) + "</p>")
    if s.banco:
        n = sum(len(b.numeros) for b in s.banco)
        h.append(f"<p><b>Questões do banco usadas:</b> {n} "
                 f"({escape(', '.join(sorted({b.prova for b in s.banco})))})</p>")
    if s.simulados:
        h.append("<p><b>Simulados:</b> " + ", ".join(
            f"{br(x.data)}: {x.nota_total if x.nota_total is not None else '?'}" for x in s.simulados) + "</p>")
    if s.observacoes:
        h.append(f"<p><b>Observações:</b> {escape(s.observacoes)}</p>")
    return "".join(h)


def html_edital(p, cab: str = "h3") -> str:
    e = p.edital
    h = [f"<{cab}>Edital · {escape(p.concurso_nome)}</{cab}>"]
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
    return "".join(h)


def html_estado(p, cab: str = "h3") -> str:
    e = p.estado
    h = [f"<{cab}>Bloco de estado · {escape(p.concurso_nome)}</{cab}>"]
    for a in p.avisos:
        h.append(f"<p style='color:#B45309'>⚠ {escape(a)}</p>")
    cab_ = []
    if e.data:
        cab_.append(f"estado de {br(e.data)}")
    if e.dias_restantes is not None:
        cab_.append(f"{e.dias_restantes} dias para a prova")
    if e.meta is not None:
        cab_.append(f"meta {e.meta:g}/{e.total or '?'}")
    h.append(f"<p>{' · '.join(cab_)}</p>")
    if p.assuntos_novos:
        h.append(f"<p style='color:#B45309'><b>{len(p.assuntos_novos)} assuntos serão criados só com o código</b> "
                 "(sem nome, sem nº de questões, sem ★). Para completar, importe também o edital.</p>")
    if p.mudancas:
        h.append("<h4>Níveis</h4><p>" + " &nbsp; ".join(
            f"{_seta(a, b)} <b>{c}</b> {a}→{b}" for c, a, b in p.mudancas) + "</p>")
    cont = {n: sum(1 for v in e.niveis.values() if v == n) for n in range(5)}
    h.append("<p style='color:gray'>" + " · ".join(
        f"{cont[n]} em {n} ({NOMES_NIVEL[n].lower()})" for n in range(5) if cont[n]) + "</p>")
    if e.lidos:
        h.append(f"<p><b>Lidos:</b> {' '.join(e.lidos)}</p>")
    if e.erros_recorrentes:
        h.append("<p><b>Erros recorrentes:</b></p><ul>" + "".join(
            f"<li><b>{x.assunto}</b>: {escape(x.texto)}</li>" for x in e.erros_recorrentes) + "</ul>")
    if e.observacoes:
        h.append(f"<p><b>Observações:</b> {escape(e.observacoes)}</p>")
    return "".join(h)


def html_cartoes(p, cab: str = "h3") -> str:
    h = [f"<{cab}>Cartões · {escape(p.concurso_nome)}</{cab}>"]
    if p.substituir:
        alcance = "de <b>todo o concurso</b>" if p.substituir == "tudo" else "dos <b>assuntos presentes no arquivo</b>"
        mantidas = p.iguais + p.atualizadas
        h.append(f"<p style='color:#B91C1C'><b>Substituição ({escape('#substituir:' + p.substituir)}):</b> serão "
                 f"<b>excluídas {p.excluir_notas} nota(s) antiga(s)</b> ({p.excluir_cartoes} cartões, com o histórico "
                 f"de revisão) {alcance}."
                 + (f" {mantidas} nota(s) idêntica(s) às do arquivo ficam, com o histórico." if mantidas else "")
                 + " Um backup é feito antes de importar.</p>")
    h.append(f"<p>{p.novas} nota(s) nova(s), que viram <b>{p.cartoes_novos} cartões</b> (um por lacuna); "
             f"{p.atualizadas} atualizada(s) (verso e tags; o histórico de revisão fica); {p.iguais} sem mudança.</p>")
    h.append("<table cellspacing=0 cellpadding=3>" + "".join(
        f"<tr><td><b>{escape(k)}</b></td><td>{v} nota(s)</td></tr>" for k, v in p.por_assunto.items()) + "</table>")
    if p.assuntos_novos:
        h.append(f"<p style='color:#B45309'>Assuntos que não existiam e serão criados: "
                 f"{escape(', '.join(p.assuntos_novos))}</p>")
    for a in p.avisos:
        h.append(f"<p style='color:#B45309'>⚠ {escape(a)}</p>")
    return "".join(h)


def html_lote(lote) -> str:
    """Resumo de todos os blocos no topo; detalhes de cada um embaixo."""
    h = ["<h3>O que vai entrar</h3><table cellspacing=0 cellpadding=4>"]
    for i in lote.itens:
        if i.erros:
            h.append(f"<tr><td style='color:#DC2626'>✗</td><td><b>{escape(i.rotulo)}</b></td>"
                     f"<td style='color:#DC2626'>com problemas</td></tr>")
        else:
            h.append(f"<tr><td style='color:#15803D'>✓</td><td><b>{escape(i.rotulo)}</b></td>"
                     f"<td>{escape(i.resumo)}</td></tr>")
    h.append("</table>")
    if len(lote.itens) > 1:
        h.append("<p style='color:gray'>Ordem: edital, sessões por data, estado e, por último, cartões. Tudo é "
                 "gravado de uma vez; se um bloco tiver erro, nada é gravado.</p>")
    for msg in lote.ignorados:
        h.append(f"<p style='color:gray'>ℹ {escape(msg)}</p>")
    if lote.substituicoes:
        h.append(f"<p style='color:#B45309'><b>Já importadas, serão substituídas:</b> "
                 f"{escape(', '.join(lote.substituicoes))}</p>")
    for item in lote.itens:
        h.append("<hr>")
        if item.erros:
            h.append(f"<h4 style='color:#DC2626'>{escape(item.rotulo)}: com problemas</h4><ul>"
                     + "".join(f"<li>{escape(m)}</li>" for m in item.erros[:20]) + "</ul>"
                     "<p>Peça ao tutor para gerar este bloco de novo, ou corrija o texto à esquerda e clique em "
                     "Analisar.</p>")
        elif item.tipo == "edital":
            h.append(html_edital(item.previa, "h4"))
        elif item.tipo == "sessao":
            h.append(html_sessao(item.previa, "h4"))
        elif item.tipo == "cartoes":
            h.append(html_cartoes(item.previa, "h4"))
        else:
            h.append(html_estado(item.previa, "h4"))
    return "".join(h)


class TelaImportar(TelaBase):
    titulo_tela = "Importar"

    def __init__(self, ctx, parent=None):
        super().__init__(ctx, parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 20, 24, 24)
        lay.setSpacing(12)
        lay.addWidget(rotulo("Importar", "titulo"))
        self.painel = PainelImportacao(
            ctx, "Abra, arraste ou cole o que o tutor gerou: edital, sessões, cartões e/ou bloco de estado, em qualquer "
                 "combinação, num arquivo ou em vários. O app reconhece cada bloco, mostra a prévia e grava tudo "
                 "de uma vez. Reimportar a mesma sessão substitui a anterior.",
            "Arquivos do tutor (*.txt *.json *.md);;Todos os arquivos (*)")
        lay.addWidget(self.painel, 1)

    def mostrar_aba(self, nome: str = ""):
        """Compatibilidade: antes havia uma aba por tipo; agora tudo entra pelo mesmo lugar."""
