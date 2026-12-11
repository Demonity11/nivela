"""Desempenho: questões feitas no geral, por disciplina e por assunto."""
from __future__ import annotations

from datetime import timedelta

from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QGridLayout, QHBoxLayout, QHeaderView, QLineEdit,
                               QTableWidget, QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget)

from ...services.estatisticas import calcular
from ...domain.pomodoro import formatar_horas
from ...tempo import br, hoje
from ..comum import CartaoKpi, EstadoVazio, TelaBase, rotulo

PERIODOS = [("Tudo", None), ("Últimos 7 dias", 7), ("Últimos 30 dias", 30)]


class Item(QTableWidgetItem):
    """Célula que ordena pelo valor numérico (ou pela data), não pelo texto."""

    def __init__(self, texto: str, valor=None):
        super().__init__(texto)
        self.setData(Qt.UserRole, valor if valor is not None else texto)
        if isinstance(valor, (int, float)):
            self.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)

    def __lt__(self, outro):
        a, b = self.data(Qt.UserRole), outro.data(Qt.UserRole)
        try:
            return (a is None, a) < (b is None, b)
        except TypeError:
            return str(a) < str(b)


def _n(x: float) -> str:
    return f"{x:.0f}" if abs(x - round(x)) < 0.05 else f"{x:.1f}".replace(".", ",")


def _pct(x: float | None) -> str:
    return "—" if x is None else f"{x:.0%}"


class TelaDesempenho(TelaBase):
    titulo_tela = "Desempenho"

    def __init__(self, ctx, parent=None):
        super().__init__(ctx, parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 20, 24, 24)
        lay.setSpacing(12)
        topo = QHBoxLayout()
        self.titulo = rotulo("Desempenho", "titulo")
        topo.addWidget(self.titulo, 1)
        self.periodo = QComboBox()
        for nome, dias in PERIODOS:
            self.periodo.addItem(nome, dias)
        self.periodo.currentIndexChanged.connect(lambda _: self.recarregar())
        topo.addWidget(self.periodo)
        lay.addLayout(topo)

        self.vazio = EstadoVazio("Sem questões ainda", "Importe as sessões do tutor para ver o desempenho.",
                                 [("Importar sessão", lambda: ctx.navegar.emit("importar:sessao"))])
        lay.addWidget(self.vazio)

        kpis = QGridLayout()
        kpis.setSpacing(12)
        self.k_q = CartaoKpi("Questões feitas")
        self.k_ac = CartaoKpi("Acerto", "Acertos ÷ questões, incluindo acertos com dúvida e no chute.")
        self.k_firme = CartaoKpi("Acerto firme", "Acertos sem dúvida e sem chute.")
        self.k_dias = CartaoKpi("Dias com questões")
        for i, k in enumerate((self.k_q, self.k_ac, self.k_firme, self.k_dias)):
            kpis.addWidget(k, 0, i)
        self.kpis = kpis
        lay.addLayout(kpis)

        self.abas = QTabWidget()
        self.t_disc = self._tabela(["Disciplina", "Nome", "Questões", "Acertos", "Acerto", "Firme",
                                    "Com dúvida", "No chute", "Última vez", "% do volume", "% da prova",
                                    "Tempo de foco", "% do tempo", "Erros A", "B", "C", "D"])
        self.t_disc.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.t_disc.setToolTip("% do volume: parte das suas questões que foi desta disciplina.\n"
                               "% da prova: parte das questões da prova que é desta disciplina.\n"
                               "Tempo de foco / % do tempo: medidos pelo Pomodoro (blocos com disciplina "
                               "ou assunto escolhido).\n"
                               "Erros (caderno): A não sabia · B desatenção/pegadinha · C interpretação · D cálculo")
        self.t_sem = self._tabela(["Semana", "Período", "Questões", "Acertos", "Acerto", "Firme",
                                   "Com dúvida", "No chute", "Último dia"])
        self.t_tipo = self._tabela(["Tipo", "Descrição", "Questões", "Acertos", "Acerto", "Firme",
                                    "Com dúvida", "No chute", "Última vez"])
        self.t_origem = self._tabela(["Origem", "Descrição", "Questões", "Acertos", "Acerto", "Firme",
                                      "Com dúvida", "No chute", "Última vez"])
        aba_ass = QVBoxLayout()
        filtros = QHBoxLayout()
        self.f_disc = QComboBox()
        self.f_disc.setMinimumWidth(240)
        self.f_disc.currentIndexChanged.connect(lambda _: self._filtrar())
        self.f_txt = QLineEdit()
        self.f_txt.setPlaceholderText("Filtrar por código ou nome…")
        self.f_txt.setClearButtonEnabled(True)
        self.f_txt.textChanged.connect(lambda _: self._filtrar())
        filtros.addWidget(self.f_disc)
        filtros.addWidget(self.f_txt, 1)
        self.t_ass = self._tabela(["Código", "Assunto", "Disc.", "Nível", "Questões", "Acertos", "Acerto",
                                   "Firme", "Com dúvida", "No chute", "Última vez"])
        w = QWidget()
        aba_ass.setContentsMargins(8, 8, 8, 8)
        aba_ass.addLayout(filtros)
        aba_ass.addWidget(self.t_ass, 1)
        w.setLayout(aba_ass)
        self.abas.addTab(w, "Por assunto")
        self.abas.addTab(self.t_disc, "Por disciplina")
        self.abas.addTab(self.t_sem, "Por semana")
        w2 = QWidget()
        l2 = QVBoxLayout(w2)
        l2.setContentsMargins(8, 8, 8, 8)
        l2.addWidget(rotulo("Primeiro contato × revisão: mostra se o conteúdo está fixando.", "suave"))
        l2.addWidget(self.t_tipo, 1)
        l2.addWidget(rotulo("Questões reais da banca × geradas: as geradas podem distorcer a média.", "suave"))
        l2.addWidget(self.t_origem, 1)
        self.abas.addTab(w2, "Revisão e origem")
        lay.addWidget(self.abas, 1)
        self.nota = rotulo("", "suave", quebra=True)
        lay.addWidget(self.nota)
        self._widgets = [self.abas, self.nota] + [kpis.itemAt(i).widget() for i in range(kpis.count())]

    def _tabela(self, colunas: list[str]) -> QTableWidget:
        t = QTableWidget(0, len(colunas))
        t.setHorizontalHeaderLabels(colunas)
        t.verticalHeader().hide()
        t.setEditTriggers(QAbstractItemView.NoEditTriggers)
        t.setSelectionBehavior(QAbstractItemView.SelectRows)
        t.setAlternatingRowColors(True)
        t.setSortingEnabled(True)
        h = t.horizontalHeader()
        h.setSortIndicator(-1, Qt.AscendingOrder)  # começa na ordem do edital; ordena ao clicar
        h.setSectionResizeMode(QHeaderView.ResizeToContents)
        h.setSectionResizeMode(1, QHeaderView.Stretch)
        return t

    def _cor_pct(self, item: Item, pct: float | None):
        if pct is None:
            return
        cn = self.ctx.tema.cores_nivel
        cor = cn[1] if pct < 0.5 else cn[2] if pct < 0.8 else cn[3]
        item.setBackground(QBrush(QColor(cor)))
        item.setForeground(QBrush(QColor(self.ctx.tema.texto_nivel)))

    def _preencher(self, tabela: QTableWidget, linhas: list[list]):
        tabela.setSortingEnabled(False)
        tabela.setRowCount(len(linhas))
        for i, linha in enumerate(linhas):
            for j, item in enumerate(linha):
                tabela.setItem(i, j, item)
        tabela.setSortingEnabled(True)

    def _celulas(self, l) -> list[Item]:
        pct = Item(_pct(l.pct), l.pct)
        self._cor_pct(pct, l.pct)
        return [Item(_n(l.questoes), l.questoes), Item(_n(l.acertos), l.acertos), pct,
                Item(_pct(l.pct_firme), l.pct_firme), Item(_n(l.duvida), l.duvida), Item(_n(l.chute), l.chute),
                Item(br(l.ultima), l.ultima.isoformat() if l.ultima else None)]

    def atualizar(self):
        cid = self.ctx.concurso_id
        dias = self.periodo.currentData()
        e = calcular(self.ctx.conn, cid, hoje() - timedelta(days=dias - 1) if dias else None) if cid else None
        tem = bool(e and e.geral.questoes)
        self.vazio.setVisible(not tem)
        for w in self._widgets:
            w.setVisible(tem)
        if not tem:
            return
        self.titulo.setText(f"Desempenho · {self.ctx.concurso['nome']}")
        g = e.geral
        self.k_q.definir(_n(g.questoes), f"{e.reais} reais · {e.geradas} geradas · {e.lotes} lotes")
        self.k_ac.definir(_pct(g.pct), f"{_n(g.acertos)} acertos")
        self.k_firme.definir(_pct(g.pct_firme), f"{_n(g.duvida)} com dúvida · {_n(g.chute)} no chute")
        horas = f" · {e.horas:g} h".replace(".", ",") if e.horas else ""
        self.k_dias.definir(str(e.dias), f"período: {self.periodo.currentText().lower()}{horas}")

        linhas_disc = []
        for l in e.por_disciplina:
            vol, prova = e.volume(l.chave), e.peso_na_prova.get(l.chave)
            erros = e.erros_por_tipo.get(l.chave, {})
            linhas_disc.append([Item(l.chave), Item(l.rotulo)] + self._celulas(l) + [
                Item(_pct(vol), vol), Item(_pct(prova), prova),
                Item(formatar_horas(e.minutos_foco.get(l.chave, 0.0)) if e.minutos_foco.get(l.chave) else "—",
                     e.minutos_foco.get(l.chave, 0.0)),
                Item(_pct(e.tempo(l.chave)), e.tempo(l.chave))]
                + [Item(str(erros.get(t, 0)), erros.get(t, 0)) for t in "ABCD"])
        self._preencher(self.t_disc, linhas_disc)
        self._preencher(self.t_sem, [[Item(br(l.chave), l.chave), Item(l.rotulo)] + self._celulas(l)
                                     for l in reversed(e.por_semana)])
        self._preencher(self.t_tipo, [[Item(l.chave), Item(l.rotulo)] + self._celulas(l) for l in e.por_tipo])
        self._preencher(self.t_origem, [[Item(l.chave), Item(l.rotulo)] + self._celulas(l)
                                        for l in e.por_origem])
        self._preencher(self.t_ass, [[Item(l.chave + (" ≈" if l.aproximado else "")), Item(l.rotulo),
                                      Item(l.disciplina), Item(str(l.nivel), l.nivel)] + self._celulas(l)
                                     for l in e.por_assunto])
        atual = self.f_disc.currentData()
        self.f_disc.blockSignals(True)
        self.f_disc.clear()
        self.f_disc.addItem("Todas as disciplinas", None)
        for l in e.por_disciplina:
            self.f_disc.addItem(f"{l.chave} — {l.rotulo}", l.chave)
        self.f_disc.setCurrentIndex(max(self.f_disc.findData(atual), 0))
        self.f_disc.blockSignals(False)
        self._filtrar()
        self.nota.setText("Acerto firme = acertos sem dúvida e sem chute: é o número mais parecido com a prova. "
                          "≈ = valor aproximado: o assunto apareceu em lote com vários assuntos sem a lista de "
                          "todas as respostas, e as questões foram divididas em partes iguais. Clique no título "
                          "de uma coluna para ordenar.")

    def _filtrar(self):
        disc = self.f_disc.currentData()
        txt = self.f_txt.text().strip().lower()
        for i in range(self.t_ass.rowCount()):
            cod, nome, d = (self.t_ass.item(i, c).text() for c in (0, 1, 2))
            ok = (disc is None or d == disc) and (not txt or txt in cod.lower() or txt in nome.lower())
            self.t_ass.setRowHidden(i, not ok)
