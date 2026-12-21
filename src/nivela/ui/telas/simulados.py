"""Aba Simulados: agenda (criar, editar/remarcar, cancelar, marcar feito) e "Sugerir agenda" pelas fases."""
from __future__ import annotations

from PySide6.QtCore import QDate, Qt, QTime
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDateEdit, QDialog, QDialogButtonBox,
                               QFormLayout, QHBoxLayout, QHeaderView, QLineEdit, QSpinBox, QTableWidget,
                               QTableWidgetItem, QTimeEdit, QVBoxLayout)

from ... import tempo
from ...services import simulados as sag
from ..comum import Card, EstadoVazio, TelaBase, botao, confirmar, executar, rotulo

DIAS = ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"]
CORES = {"atrasado": "#DC2626", "feito": "#16A34A", "cancelado": "#9CA3AF"}


class DialogoSimulado(QDialog):
    def __init__(self, agendado: sag.Agendado | None = None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Remarcar simulado" if agendado else "Novo simulado")
        self.setMinimumWidth(420)
        f = QFormLayout(self)
        self.data = QDateEdit()
        self.data.setCalendarPopup(True)
        self.data.setDisplayFormat("dd/MM/yyyy")
        self.data.setDate(QDate(agendado.data if agendado else tempo.hoje()))
        self.usar_hora = QCheckBox("Com hora marcada")
        self.hora = QTimeEdit()
        self.hora.setDisplayFormat("HH:mm")
        h = (agendado.hora if agendado and agendado.hora else "13:00").split(":")
        self.hora.setTime(QTime(int(h[0]), int(h[1])))
        self.usar_hora.setChecked(bool(agendado and agendado.hora) or agendado is None)
        self.usar_hora.toggled.connect(self.hora.setEnabled)
        self.hora.setEnabled(self.usar_hora.isChecked())
        self.tipo = QComboBox()
        self.tipo.addItem("Curto (30 questões, 2 h)", "curto")
        self.tipo.addItem("Completo (60 questões, 4 h)", "completo")
        self.tipo.addItem("Personalizado", "personalizado")
        self.questoes, self.duracao = QSpinBox(), QSpinBox()
        self.questoes.setRange(1, 300)
        self.duracao.setRange(10, 600)
        self.duracao.setSuffix(" min")
        self.tipo.currentIndexChanged.connect(self._tipo)
        self.tipo.setCurrentIndex(max(0, self.tipo.findData(agendado.tipo if agendado else "curto")))
        self._tipo()
        if agendado:
            self.questoes.setValue(agendado.questoes)
            self.duracao.setValue(agendado.duracao_min)
        self.obs = QLineEdit(agendado.observacao or "" if agendado else "")
        linha_h = QHBoxLayout()
        linha_h.addWidget(self.usar_hora)
        linha_h.addWidget(self.hora)
        f.addRow("Data", self.data)
        f.addRow("Hora", linha_h)
        f.addRow("Tipo", self.tipo)
        f.addRow("Questões", self.questoes)
        f.addRow("Duração", self.duracao)
        f.addRow("Observação", self.obs)
        bt = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        bt.accepted.connect(self.accept)
        bt.rejected.connect(self.reject)
        f.addRow(bt)

    def _tipo(self, *_):
        t = self.tipo.currentData()
        pers = t == "personalizado"
        self.questoes.setEnabled(pers)
        self.duracao.setEnabled(pers)
        if not pers:
            q, m = sag.tipo_padrao(t)
            self.questoes.setValue(q)
            self.duracao.setValue(m)

    def valores(self) -> dict:
        return {"data": self.data.date().toPython(), "tipo": self.tipo.currentData(),
                "hora": self.hora.time().toString("HH:mm") if self.usar_hora.isChecked() else None,
                "questoes": self.questoes.value(), "duracao_min": self.duracao.value(),
                "observacao": self.obs.text().strip() or None}


class DialogoSugerir(QDialog):
    """Fases do plano → lista de simulados para marcar/desmarcar antes de salvar."""

    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.setWindowTitle("Sugerir agenda de simulados")
        self.resize(640, 620)
        lay = QVBoxLayout(self)
        lay.addWidget(rotulo("Fases pela data da prova. Ajuste as datas e os dias; a lista abaixo se refaz. "
                             "Desmarque o que não quiser e salve. Dias que já têm simulado são pulados.",
                             "suave", quebra=True))
        self.fases = sag.fases_padrao(ctx.conn, ctx.concurso_id, tempo.hoje())
        self.campos = []
        for i, fase in enumerate(self.fases):
            card = Card(f"Fase {i + 1}: " + " + ".join(
                f"1 {t} por semana ({DIAS[d]}{' ' + h if h else ''})" for t, d, h in fase.itens))
            linha = QHBoxLayout()
            ini, fim = QDateEdit(QDate(fase.inicio)), QDateEdit(QDate(fase.fim))
            for w in (ini, fim):
                w.setCalendarPopup(True)
                w.setDisplayFormat("dd/MM/yyyy")
                w.dateChanged.connect(self._refazer)
            linha.addWidget(rotulo("de"))
            linha.addWidget(ini)
            linha.addWidget(rotulo("até"))
            linha.addWidget(fim)
            dias = []
            for t, d, h in fase.itens:
                cb = QComboBox()
                for n, nome in enumerate(DIAS):
                    cb.addItem(f"{t}: {nome}", n)
                cb.setCurrentIndex(d)
                cb.currentIndexChanged.connect(self._refazer)
                linha.addWidget(cb)
                dias.append(cb)
            linha.addStretch(1)
            card.corpo.addLayout(linha)
            lay.addWidget(card)
            self.campos.append((ini, fim, dias))
        self.tabela = QTableWidget(0, 3)
        self.tabela.setHorizontalHeaderLabels(["Salvar", "Data", "Tipo"])
        self.tabela.verticalHeader().setVisible(False)
        self.tabela.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        lay.addWidget(self.tabela, 1)
        bt = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        bt.accepted.connect(self.accept)
        bt.rejected.connect(self.reject)
        lay.addWidget(bt)
        self._refazer()

    def _refazer(self, *_):
        fases = []
        for fase, (ini, fim, dias) in zip(self.fases, self.campos):
            itens = [(t, cb.currentData(), h) for (t, _, h), cb in zip(fase.itens, dias)]
            fases.append(sag.Fase(ini.date().toPython(), fim.date().toPython(), itens))
        self.itens = sag.sugerir(self.ctx.conn, self.ctx.concurso_id, fases, tempo.hoje())
        self.tabela.setRowCount(len(self.itens))
        for i, (d, t, h) in enumerate(self.itens):
            ok = QTableWidgetItem()
            ok.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled)
            ok.setCheckState(Qt.Checked)
            self.tabela.setItem(i, 0, ok)
            self.tabela.setItem(i, 1, QTableWidgetItem(f"{d:%d/%m/%Y} ({DIAS[d.weekday()]})"))
            self.tabela.setItem(i, 2, QTableWidgetItem(f"{t}{' · ' + h if h else ''}"))

    def escolhidos(self):
        return [it for i, it in enumerate(self.itens) if self.tabela.item(i, 0).checkState() == Qt.Checked]


class TelaSimulados(TelaBase):
    titulo_tela = "Simulados"

    def __init__(self, ctx, parent=None):
        super().__init__(ctx, parent)
        self.itens: list[sag.Agendado] = []
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 20, 24, 24)
        lay.setSpacing(12)
        lay.addWidget(rotulo("Simulados", "titulo"))
        lay.addWidget(rotulo("A agenda fica no app: o Início avisa o próximo e os atrasados, o Plano de hoje põe o "
                             "simulado como bloco principal, e o tutor recebe tudo no Contexto (Ctrl+T). Ao importar "
                             "o resultado, o app marca como feito o agendado do mesmo tipo mais próximo "
                             f"(até {sag.JANELA_LIGACAO} dias).", "suave", quebra=True))
        self.vazio = EstadoVazio("Nenhum concurso ativo", "Cadastre ou importe um concurso primeiro.",
                                 [("Ir para Concursos", lambda: ctx.navegar.emit("concursos"))])
        lay.addWidget(self.vazio)
        barra = QHBoxLayout()
        barra.addWidget(botao("+ Novo simulado", "primario", None, self.novo))
        barra.addWidget(botao("Sugerir agenda", None, "Preenche pelas fases do plano até a prova", self.sugerir))
        self.b_editar = botao("Editar / remarcar", None, "Duplo clique também", self.editar)
        self.b_feito = botao("Marcar como feito", None, "Feito sem importar o resultado", lambda: self._sit("feito"))
        self.b_cancelar = botao("Cancelar", None, None, lambda: self._sit("cancelado"))
        self.b_excluir = botao("Excluir", "perigo", None, self.excluir)
        for b in (self.b_editar, self.b_feito, self.b_cancelar, self.b_excluir):
            barra.addWidget(b)
        barra.addStretch(1)
        self.c_cancelados = QCheckBox("Mostrar cancelados")
        self.c_cancelados.toggled.connect(lambda *_: self.atualizar())
        barra.addWidget(self.c_cancelados)
        lay.addLayout(barra)
        self.tabela = QTableWidget(0, 6)
        self.tabela.setHorizontalHeaderLabels(["Data", "Hora", "Tipo", "Situação", "Resultado", "Observação"])
        self.tabela.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tabela.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tabela.setSelectionMode(QAbstractItemView.SingleSelection)
        self.tabela.verticalHeader().setVisible(False)
        self.tabela.horizontalHeader().setSectionResizeMode(5, QHeaderView.Stretch)
        self.tabela.doubleClicked.connect(lambda *_: self.editar())
        self.tabela.itemSelectionChanged.connect(self._botoes)
        lay.addWidget(self.tabela, 1)
        self._conteudo = [self.tabela]

    def _sel(self) -> sag.Agendado | None:
        linhas = self.tabela.selectionModel().selectedRows()
        return self.itens[linhas[0].row()] if linhas else None

    def _botoes(self):
        a = self._sel()
        for b in (self.b_editar, self.b_excluir):
            b.setEnabled(a is not None)
        self.b_feito.setEnabled(a is not None and a.situacao in ("agendado", "atrasado"))
        self.b_cancelar.setEnabled(a is not None and a.situacao != "feito")
        if a is not None:
            self.b_cancelar.setText("Reativar" if a.situacao == "cancelado" else "Cancelar")

    def atualizar(self):
        cid = self.ctx.concurso_id
        self.vazio.setVisible(not cid)
        self.tabela.setVisible(bool(cid))
        self.itens = sag.listar(self.ctx.conn, cid, tempo.hoje(), self.c_cancelados.isChecked()) if cid else []
        self.tabela.setRowCount(len(self.itens))
        for i, a in enumerate(self.itens):
            tipo = a.tipo if a.tipo != "personalizado" else f"{a.questoes} q / {a.duracao_min} min"
            vals = [f"{a.data:%d/%m/%Y} ({DIAS[a.data.weekday()][:3]})", a.hora or "—", tipo, a.situacao,
                    a.resultado or "—", a.observacao or ""]
            for j, v in enumerate(vals):
                it = QTableWidgetItem(v)
                if j == 3 and a.situacao in CORES:
                    from PySide6.QtGui import QColor
                    it.setForeground(QColor(CORES[a.situacao]))
                self.tabela.setItem(i, j, it)
        self.tabela.resizeColumnsToContents()
        self.tabela.horizontalHeader().setSectionResizeMode(5, QHeaderView.Stretch)
        self._botoes()

    def novo(self):
        if not self.ctx.concurso_id:
            return
        d = DialogoSimulado(parent=self)
        if d.exec() and executar(self, sag.salvar, self.ctx.conn, self.ctx.concurso_id, **d.valores()) is not None:
            self.ctx.avisar_mudanca()

    def editar(self):
        a = self._sel()
        if not a:
            return
        d = DialogoSimulado(a, self)
        if d.exec() and executar(self, sag.salvar, self.ctx.conn, self.ctx.concurso_id, agendado_id=a.id,
                                 **d.valores()) is not None:
            self.ctx.avisar_mudanca()

    def _sit(self, situacao):
        a = self._sel()
        if not a:
            return
        if situacao == "cancelado" and a.situacao == "cancelado":
            situacao = "ativo"
        executar(self, sag.definir_situacao, self.ctx.conn, a.id, situacao)
        self.ctx.avisar_mudanca()

    def excluir(self):
        a = self._sel()
        if a and confirmar(self, "Excluir simulado", f"Excluir o simulado de {a.data:%d/%m/%Y} da agenda? "
                           "(Um resultado já importado continua nas estatísticas.)", "Excluir", True):
            executar(self, sag.excluir, self.ctx.conn, a.id)
            self.ctx.avisar_mudanca()

    def sugerir(self):
        if not self.ctx.concurso_id:
            return
        d = DialogoSugerir(self.ctx, self)
        if d.exec():
            executar(self, sag.salvar_sugestao, self.ctx.conn, self.ctx.concurso_id, d.escolhidos())
            self.ctx.avisar_mudanca()

