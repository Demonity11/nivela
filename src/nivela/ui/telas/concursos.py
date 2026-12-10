"""Concursos: lista, criação, edição, arquivamento e troca do concurso ativo."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDialog, QDialogButtonBox,
                               QFormLayout, QHBoxLayout, QHeaderView, QLineEdit, QPlainTextEdit,
                               QScrollArea, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from ...repo import concursos as rc
from ...repo.concursos import STATUS
from ...services import conteudo as sc
from ...tempo import br
from ..comum import TelaBase, aviso, botao, confirmar, executar, rotulo
from ..widgets.campos import CampoData, CampoHora, InteiroOpcional, NumeroOpcional

NOMES_STATUS = {"estudando": "Estudando", "inscrito": "Inscrito", "prova_feita": "Prova feita",
                "resultado": "Resultado", "arquivado": "Arquivado"}


class DialogoConcurso(QDialog):
    def __init__(self, ctx, concurso=None, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.concurso = concurso
        self.setWindowTitle("Editar concurso" if concurso else "Novo concurso")
        self.resize(560, 640)

        rol = QScrollArea()
        rol.setWidgetResizable(True)
        corpo = QWidget()
        form = QFormLayout(corpo)
        form.setFieldGrowthPolicy(QFormLayout.ExpandingFieldsGrow)
        rol.setWidget(corpo)

        self.nome = QLineEdit()
        self.nome.setPlaceholderText("Ex.: IBGE Recenseador 2027")
        self.sigla = QLineEdit()
        self.sigla.setPlaceholderText("Nome curto do bloco de estado (ex.: IBGE)")
        self.orgao, self.cargo, self.banca, self.escolaridade = QLineEdit(), QLineEdit(), QLineEdit(), QLineEdit()
        self.data_prova = CampoData()
        self.hora = CampoHora()
        self.duracao = InteiroOpcional(1000)
        self.duracao.setSuffix(" min")
        self.total = InteiroOpcional(500)
        self.alternativas = InteiroOpcional(10)
        self.minima = NumeroOpcional(1000)
        self.meta = NumeroOpcional(1000)
        self.desconto = QCheckBox("Cada erro anula um acerto (ou desconta pontos)")
        self.link = QLineEdit()
        self.status = QComboBox()
        for k in STATUS:
            self.status.addItem(NOMES_STATUS[k], k)
        self.desempate = QLineEdit()
        self.desempate.setPlaceholderText("Siglas na ordem do edital, ex.: CT, MAT")
        self.criterios = rotulo("", "suave", quebra=True)
        self.dias = rotulo("", "suave")
        self.data_prova.edit.dateChanged.connect(lambda _: self._mostrar_dias())
        self.data_prova.check.toggled.connect(lambda _: self._mostrar_dias())
        self.desempate.setToolTip("Disciplinas cujo 'maior nota em…' é critério de desempate.\n"
                                  "Elas vencem os empates na prioridade do que estudar.")
        self.obs = QPlainTextEdit()
        self.obs.setFixedHeight(80)

        form.addRow("Nome *", self.nome)
        form.addRow("Sigla", self.sigla)
        form.addRow("Órgão", self.orgao)
        form.addRow("Cargo", self.cargo)
        form.addRow("Banca", self.banca)
        form.addRow("Escolaridade", self.escolaridade)
        form.addRow("Data da prova", self.data_prova)
        form.addRow("", self.dias)
        form.addRow("Horário", self.hora)
        form.addRow("Duração", self.duracao)
        form.addRow("Total de questões", self.total)
        form.addRow("Alternativas por questão", self.alternativas)
        form.addRow("Nota mínima total", self.minima)
        form.addRow("Meta de nota", self.meta)
        form.addRow("", self.desconto)
        form.addRow("Desempate por disciplina", self.desempate)
        form.addRow("", self.criterios)
        form.addRow("Link do edital", self.link)
        form.addRow("Situação", self.status)
        form.addRow("Observações", self.obs)

        botoes = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        botoes.button(QDialogButtonBox.Save).setText("Salvar")
        botoes.button(QDialogButtonBox.Cancel).setText("Cancelar")
        botoes.accepted.connect(self.salvar)
        botoes.rejected.connect(self.reject)
        lay = QVBoxLayout(self)
        lay.addWidget(rol)
        lay.addWidget(rotulo("A nota mínima por disciplina fica em Edital e conteúdo.", "suave"))
        lay.addWidget(botoes)

        if concurso:
            self._preencher(concurso)

    def _preencher(self, c):
        self.nome.setText(c["nome"] or "")
        self.sigla.setText(c["sigla"] or "")
        self.orgao.setText(c["orgao"] or "")
        self.cargo.setText(c["cargo"] or "")
        self.banca.setText(c["banca"] or "")
        self.escolaridade.setText(c["escolaridade"] or "")
        self.data_prova.definir(c["data_prova"])
        self.hora.definir(c["hora_prova"])
        self.duracao.definir(c["duracao_min"])
        self.total.definir(c["total_questoes"])
        self.alternativas.definir(c["alternativas"])
        self.minima.definir(c["nota_minima"])
        self.meta.definir(c["meta_nota"])
        self.desconto.setChecked(bool(c["desconto_erro"]))
        self.link.setText(c["link_edital"] or "")
        i = self.status.findData(c["status"])
        self.status.setCurrentIndex(max(i, 0))
        self.obs.setPlainText(c["observacoes"] or "")
        self._desempate_inicial = ", ".join(sc.siglas_desempate(self.ctx.conn, c["id"]))
        self.desempate.setText(self._desempate_inicial)
        crit = sc.criterios_desempate(self.ctx.conn, c["id"])
        self.criterios.setText("Critérios do edital, na ordem: " + "; ".join(
            f"{i}. {d}" for i, (d, _) in enumerate(crit, 1)) if crit else "Nenhum critério cadastrado ainda.")
        self._mostrar_dias()

    def _mostrar_dias(self):
        from ...tempo import de_iso, hoje
        v = self.data_prova.valor()
        if not v:
            self.dias.setText("")
            return
        n = (de_iso(v) - hoje()).days
        self.dias.setText(f"faltam {n} dias" if n > 0 else "é hoje" if n == 0 else f"foi há {-n} dias")

    def campos(self) -> dict:
        t = lambda w: w.text().strip() or None
        return {
            "nome": self.nome.text().strip(), "sigla": t(self.sigla), "orgao": t(self.orgao),
            "cargo": t(self.cargo), "banca": t(self.banca), "escolaridade": t(self.escolaridade),
            "data_prova": self.data_prova.valor(), "hora_prova": self.hora.valor(),
            "duracao_min": self.duracao.valor(), "total_questoes": self.total.valor(),
            "alternativas": self.alternativas.valor(), "nota_minima": self.minima.valor(),
            "meta_nota": self.meta.valor(), "desconto_erro": int(self.desconto.isChecked()),
            "link_edital": t(self.link), "status": self.status.currentData(),
            "observacoes": self.obs.toPlainText().strip() or None,
        }

    def salvar(self):
        conn = self.ctx.conn
        campos = self.campos()
        if self.concurso:
            ok = executar(self, lambda: sc.atualizar_concurso(conn, self.concurso["id"], campos) or True)
            cid = self.concurso["id"]
        else:
            cid = executar(self, sc.criar_concurso, conn, campos)
            ok = cid is not None
        if not ok:
            return
        texto_desempate = ", ".join(x.strip().upper() for x in self.desempate.text().split(",") if x.strip())
        if texto_desempate == getattr(self, "_desempate_inicial", ""):
            self.accept()
            return
        desc = executar(self, sc.definir_desempate, conn, cid, self.desempate.text().split(","))
        if desc:
            aviso(self, "Desempate", "Estas siglas não existem no concurso e foram ignoradas: "
                  + ", ".join(desc) + ".\nCadastre as disciplinas em Edital e conteúdo.")
        self.accept()


class TelaConcursos(TelaBase):
    titulo_tela = "Concursos"

    def __init__(self, ctx, parent=None):
        super().__init__(ctx, parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 20, 24, 24)
        lay.setSpacing(12)
        lay.addWidget(rotulo("Concursos", "titulo"))
        lay.addWidget(rotulo("Cada concurso tem seus próprios dados. O concurso ativo é o que aparece "
                             "no Início e nas importações.", "suave", quebra=True))

        barra = QHBoxLayout()
        barra.addWidget(botao("+ Novo concurso", "primario", ao_clicar=self.novo))
        self.b_editar = botao("Editar", ao_clicar=self.editar)
        self.b_ativar = botao("Tornar ativo", ao_clicar=self.ativar)
        self.b_arquivar = botao("Arquivar", ao_clicar=self.arquivar)
        self.b_excluir = botao("Excluir", "perigo", ao_clicar=self.excluir)
        for b in (self.b_editar, self.b_ativar, self.b_arquivar, self.b_excluir):
            barra.addWidget(b)
        barra.addStretch(1)
        self.mostrar_arq = QCheckBox("Mostrar arquivados")
        self.mostrar_arq.toggled.connect(lambda _: self.recarregar())
        barra.addWidget(self.mostrar_arq)
        lay.addLayout(barra)

        self.tabela = QTableWidget(0, 6)
        self.tabela.setHorizontalHeaderLabels(["", "Nome", "Banca", "Prova", "Situação", "Meta"])
        self.tabela.verticalHeader().hide()
        self.tabela.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tabela.setSelectionMode(QAbstractItemView.SingleSelection)
        self.tabela.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tabela.setAlternatingRowColors(True)
        h = self.tabela.horizontalHeader()
        h.setSectionResizeMode(1, QHeaderView.Stretch)
        h.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.tabela.doubleClicked.connect(lambda _: self.editar())
        self.tabela.itemSelectionChanged.connect(self._botoes)
        lay.addWidget(self.tabela, 1)

    def _selecionado(self):
        linhas = self.tabela.selectionModel().selectedRows()
        if not linhas:
            return None
        cid = self.tabela.item(linhas[0].row(), 1).data(Qt.UserRole)
        return rc.obter(self.ctx.conn, cid)

    def _botoes(self):
        c = self._selecionado()
        for b in (self.b_editar, self.b_ativar, self.b_arquivar, self.b_excluir):
            b.setEnabled(c is not None)
        if c:
            self.b_arquivar.setText("Desarquivar" if c["arquivado_em"] else "Arquivar")
            self.b_ativar.setEnabled(not c["ativo"])

    def atualizar(self):
        lista = rc.listar(self.ctx.conn, self.mostrar_arq.isChecked())
        self.tabela.setRowCount(len(lista))
        for i, c in enumerate(lista):
            marca = "● ativo" if c["ativo"] else ("arquivado" if c["arquivado_em"] else "")
            meta = f"{c['meta_nota']:g}/{c['total_questoes'] or '?'}" if c["meta_nota"] is not None else "—"
            vals = [marca, c["nome"], c["banca"] or "—", br(c["data_prova"]),
                    NOMES_STATUS.get(c["status"], c["status"]), meta]
            for j, v in enumerate(vals):
                it = QTableWidgetItem(v)
                if j == 1:
                    it.setData(Qt.UserRole, c["id"])
                self.tabela.setItem(i, j, it)
        self._botoes()

    def novo(self):
        if DialogoConcurso(self.ctx, None, self).exec():
            self.ctx.avisar_mudanca(concurso_trocou=True)

    def editar(self):
        c = self._selecionado()
        if c and DialogoConcurso(self.ctx, c, self).exec():
            self.ctx.avisar_mudanca(concurso_trocou=True)

    def ativar(self):
        c = self._selecionado()
        if c:
            executar(self, sc.ativar_concurso, self.ctx.conn, c["id"])
            self.ctx.avisar_mudanca(concurso_trocou=True)

    def arquivar(self):
        c = self._selecionado()
        if not c:
            return
        executar(self, sc.arquivar_concurso, self.ctx.conn, c["id"], not c["arquivado_em"])
        self.ctx.avisar_mudanca(concurso_trocou=True)

    def excluir(self):
        c = self._selecionado()
        if not c:
            return
        if not confirmar(self, "Excluir concurso",
                         f"Excluir “{c['nome']}” e TODOS os dados dele (assuntos, sessões, erros)?\n\n"
                         "Um backup automático é feito antes. Se quiser só tirar da lista, use Arquivar.",
                         "Excluir", perigoso=True):
            return
        from ...services.backup import backup_automatico
        executar(self, backup_automatico, self.ctx.conn, self.ctx.pasta_backups, "antes-excluir")
        executar(self, sc.excluir_concurso, self.ctx.conn, c["id"])
        self.ctx.avisar_mudanca(concurso_trocou=True)
