"""Aba Pomodoro: cronômetro de foco que registra sozinho o tempo de estudo do dia.

O app é a fonte das horas: num dia com blocos de pomodoro, eles valem no Início e no Desempenho
(as horas mandadas pelo tutor nesse dia são ignoradas, sem somar). Ver repo/pomodoro.py.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta

from PySide6.QtCore import QDate, QDateTime, Qt, QTimer
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QComboBox, QDateEdit, QDateTimeEdit,
                               QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout, QFrame, QHBoxLayout,
                               QHeaderView, QMessageBox, QScrollArea, QSpinBox, QSystemTrayIcon, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from ... import tempo
from ...domain import pomodoro as pm
from ...domain.plano import sequencia_dias
from ...repo import config as rcfg
from ...repo import conteudo as rt
from ...repo import estudo
from ...repo import pomodoro as rp
from ...tempo import br
from ..comum import Card, CartaoKpi, EstadoVazio, TelaBase, botao, confirmar, rotulo

C_ESTADO = "pomodoro_estado"


def _combo_estudo(ctx, selecionado=(None, None)) -> QComboBox:
    """Disciplina ou assunto do bloco (opcional)."""
    cb = QComboBox()
    cb.addItem("Sem disciplina definida", (None, None))
    if ctx.concurso_id:
        for d in rt.disciplinas(ctx.conn, ctx.concurso_id):
            cb.addItem(f"{d['sigla']} — {d['nome']}", (d["id"], None))
        for a in rt.assuntos(ctx.conn, ctx.concurso_id):
            cb.addItem(f"   {a['codigo']} · {a['nome'] or ''}", (None, a["id"]))
    i = cb.findData(selecionado)
    cb.setCurrentIndex(max(0, i))
    cb.setMaxVisibleItems(20)
    return cb


class DialogoBloco(QDialog):
    """Lançar ou corrigir um bloco à mão (ex.: esqueceu o cronômetro ligado)."""

    def __init__(self, ctx, bloco=None, dia=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Editar bloco de foco" if bloco else "Lançar bloco de foco")
        self.setMinimumWidth(460)
        form = QFormLayout(self)
        self.inicio = QDateTimeEdit()
        self.inicio.setDisplayFormat("dd/MM/yyyy HH:mm")
        self.inicio.setCalendarPopup(True)
        if bloco:
            dt = datetime.fromisoformat(bloco["inicio"])
        else:
            base = tempo.agora().replace(tzinfo=None, second=0, microsecond=0)
            dt = base - timedelta(minutes=25) if dia is None or dia == base.date() \
                else datetime.combine(dia, base.time()).replace(hour=9, minute=0)
        self.inicio.setDateTime(QDateTime(dt))
        self.minutos = QDoubleSpinBox()
        self.minutos.setRange(1, 600)
        self.minutos.setDecimals(0)
        self.minutos.setSuffix(" min")
        self.minutos.setValue(float(bloco["minutos"]) if bloco else 25)
        sel = (bloco["disciplina_id"], bloco["assunto_id"]) if bloco else (None, None)
        if bloco and bloco["assunto_id"]:
            sel = (None, bloco["assunto_id"])
        self.estudo = _combo_estudo(ctx, sel)
        form.addRow("Início", self.inicio)
        form.addRow("Duração do foco", self.minutos)
        form.addRow("Estudando", self.estudo)
        bt = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        bt.accepted.connect(self.accept)
        bt.rejected.connect(self.reject)
        form.addRow(bt)

    def valores(self):
        disc, ass = self.estudo.currentData()
        return self.inicio.dateTime().toPython(), self.minutos.value(), disc, ass


class TelaPomodoro(TelaBase):
    titulo_tela = "Pomodoro"

    def __init__(self, ctx, parent=None):
        super().__init__(ctx, parent)
        self.crono = pm.Cronometro(self._ajustes())
        self.tray = None
        self._titulo_original = None
        self._ultimo_salvo = None
        self.relogio = QTimer(self)
        self.relogio.setInterval(1000)
        self.relogio.timeout.connect(self._tick)

        # Com rolagem: com a janela pequena, os cartões não se espremem (texto cortado).
        externo = QVBoxLayout(self)
        externo.setContentsMargins(0, 0, 0, 0)
        rolagem = QScrollArea()
        rolagem.setWidgetResizable(True)
        rolagem.setFrameShape(QFrame.NoFrame)
        conteudo = QWidget()
        rolagem.setWidget(conteudo)
        externo.addWidget(rolagem)
        lay = QVBoxLayout(conteudo)
        lay.setContentsMargins(24, 20, 24, 24)
        lay.setSpacing(14)
        lay.addWidget(rotulo("Pomodoro", "titulo"))
        lay.addWidget(rotulo("O cronômetro registra sozinho o seu tempo de estudo: ele é a fonte das horas no Início "
                             "e no Desempenho. No fim do dia, mande só “parar” ao tutor.", "suave", quebra=True))
        self.vazio = EstadoVazio("Nenhum concurso ativo", "Cadastre ou importe um concurso para registrar o tempo.",
                                 [("Ir para Concursos", lambda: ctx.navegar.emit("concursos"))])
        lay.addWidget(self.vazio)

        # cronômetro
        topo = QHBoxLayout()
        cron = Card()
        self.l_fase = rotulo("", "subtitulo")
        self.l_tempo = rotulo("25:00")
        self.l_tempo.setStyleSheet("font-size: 54pt; font-weight: 600;")
        self.l_tempo.setAlignment(Qt.AlignCenter)
        self.l_fase.setAlignment(Qt.AlignCenter)
        self.l_ciclo = rotulo("", "suave")
        self.l_ciclo.setAlignment(Qt.AlignCenter)
        cron.corpo.addWidget(self.l_fase)
        cron.corpo.addWidget(self.l_tempo)
        cron.corpo.addWidget(self.l_ciclo)
        linha = QHBoxLayout()
        linha.addWidget(rotulo("Estudando:"))
        self.estudo = QComboBox()
        linha.addWidget(self.estudo, 1)
        cron.corpo.addLayout(linha)
        bts = QHBoxLayout()
        self.b_iniciar = botao("Iniciar", "primario", "Começa um foco ou continua de onde parou (Ctrl+Espaço)",
                               self.iniciar_ou_pausar)
        self.b_parar = botao("Parar", None, "Interrompe; se houver foco em andamento, pergunta se guarda o parcial",
                             self.parar)
        self.b_pular = botao("Pular pausa", None, "Termina a pausa agora", self.pular_pausa)
        for b in (self.b_iniciar, self.b_parar, self.b_pular):
            bts.addWidget(b)
        cron.corpo.addLayout(bts)
        topo.addWidget(cron, 3)

        kpis = QVBoxLayout()
        self.k_hoje = CartaoKpi("Hoje", "Pomodoros concluídos e tempo de foco do dia")
        self.k_semana = CartaoKpi("Nesta semana", "Horas estudadas desde segunda (pomodoro; nos dias sem pomodoro, "
                                                  "as horas da sessão do tutor)")
        self.k_seq = CartaoKpi("Sequência", "Dias seguidos com estudo registrado")
        for k in (self.k_hoje, self.k_semana, self.k_seq):
            kpis.addWidget(k)
        topo.addLayout(kpis, 2)
        lay.addLayout(topo)

        # blocos do dia
        blocos = Card("Blocos de foco")
        nav = QHBoxLayout()
        nav.addWidget(rotulo("Dia:"))
        self.dia = QDateEdit()
        self.dia.setCalendarPopup(True)
        self.dia.setDisplayFormat("dd/MM/yyyy")
        self.dia.setDate(QDate(tempo.hoje()))
        self.dia.dateChanged.connect(lambda *_: self._carregar_blocos())
        nav.addWidget(self.dia)
        nav.addWidget(botao("Hoje", None, None, lambda: self.dia.setDate(QDate(tempo.hoje()))))
        nav.addStretch(1)
        nav.addWidget(botao("Lançar à mão", None, "Para quando estudou sem o cronômetro", self.lancar))
        self.b_editar = botao("Editar", None, "Corrigir início, duração ou disciplina (duplo clique)", self.editar)
        self.b_apagar = botao("Apagar", None, None, self.apagar)
        nav.addWidget(self.b_editar)
        nav.addWidget(self.b_apagar)
        blocos.corpo.addLayout(nav)
        self.tabela = QTableWidget(0, 4)
        self.tabela.setHorizontalHeaderLabels(["Início", "Foco", "Estudando", "Tipo"])
        self.tabela.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tabela.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tabela.setSelectionMode(QAbstractItemView.SingleSelection)
        self.tabela.verticalHeader().setVisible(False)
        self.tabela.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.tabela.doubleClicked.connect(lambda *_: self.editar())
        self.tabela.setMinimumHeight(180)
        blocos.corpo.addWidget(self.tabela)
        self.l_total = rotulo("", "suave")
        blocos.corpo.addWidget(self.l_total)
        lay.addWidget(blocos)

        # ajustes
        aj = Card("Ajustes do cronômetro")
        la = QHBoxLayout()
        self.s_foco, self.s_pausa, self.s_longa, self.s_ciclo = (QSpinBox() for _ in range(4))
        for s, chave, rot, faixa in ((self.s_foco, "pomodoro_foco", "Foco", (5, 120)),
                                     (self.s_pausa, "pomodoro_pausa", "Pausa", (1, 60)),
                                     (self.s_longa, "pomodoro_longa", "Pausa longa", (1, 90)),
                                     (self.s_ciclo, "pomodoro_ciclo", "Pausa longa a cada", (2, 12))):
            s.setRange(*faixa)
            s.setSuffix(" focos" if s is self.s_ciclo else " min")
            s.setValue(rcfg.ler_int(ctx.conn, chave) or faixa[0])
            s.valueChanged.connect(lambda v, c=chave: self._gravar_ajuste(c, v))
            la.addWidget(rotulo(rot))
            la.addWidget(s)
        self.c_aviso = QCheckBox("Som e notificação do Windows no fim do foco e da pausa")
        self.c_aviso.setChecked(rcfg.ler(ctx.conn, "pomodoro_aviso") != "0")
        self.c_aviso.toggled.connect(lambda v: self._gravar_ajuste("pomodoro_aviso", "1" if v else "0"))
        self.c_pausa_auto = QCheckBox("Iniciar a pausa automaticamente ao fim do foco")
        self.c_pausa_auto.setToolTip("Desmarcado: a pausa fica pronta e espera você clicar em “Iniciar pausa”, "
                                     "para terminar o que estava fazendo")
        self.c_pausa_auto.setChecked(rcfg.ler(ctx.conn, "pomodoro_pausa_auto") != "0")
        self.c_pausa_auto.toggled.connect(lambda v: self._gravar_ajuste("pomodoro_pausa_auto", "1" if v else "0"))
        la.addStretch(1)
        aj.corpo.addLayout(la)
        aj.corpo.addWidget(self.c_pausa_auto)
        aj.corpo.addWidget(self.c_aviso)
        lay.addWidget(aj)
        self._conteudo = [cron, blocos, aj] + [self.k_hoje, self.k_semana, self.k_seq]

        self._restaurar()
        self._mostrar()

    # --- dados -------------------------------------------------------------------------

    def _ajustes(self) -> pm.Ajustes:
        c = self.ctx.conn
        return pm.Ajustes(rcfg.ler_int(c, "pomodoro_foco") or 25, rcfg.ler_int(c, "pomodoro_pausa") or 5,
                          rcfg.ler_int(c, "pomodoro_longa") or 15, rcfg.ler_int(c, "pomodoro_ciclo") or 4,
                          rcfg.ler(c, "pomodoro_pausa_auto") != "0")

    def _gravar_ajuste(self, chave, valor):
        rcfg.gravar(self.ctx.conn, chave, str(valor))
        self.ctx.conn.commit()
        self.crono.ajustes = self._ajustes()
        self._mostrar()

    def _salvar_estado(self):
        agora = tempo.agora()
        estado = None if self.crono.fase == pm.PARADO else json.dumps(self.crono.para_dict(agora))
        rcfg.gravar(self.ctx.conn, C_ESTADO, estado)
        self.ctx.conn.commit()
        self._ultimo_salvo = agora

    def _restaurar(self):
        """Se o app fechou no meio de um foco, pergunta o que fazer (logo depois de abrir)."""
        bruto = rcfg.ler(self.ctx.conn, C_ESTADO)
        if not bruto:
            return
        try:
            c = pm.Cronometro.de_dict(json.loads(bruto), self._ajustes())
        except (ValueError, KeyError, TypeError):
            rcfg.gravar(self.ctx.conn, C_ESTADO, None)
            return
        if c.fase != pm.FOCO:      # pausa interrompida: só recomeça do zero
            c = pm.Cronometro(self._ajustes())
        self.crono = c
        if c.fase == pm.FOCO and c.decorrido >= pm.MINIMO_PARCIAL_SEG:
            QTimer.singleShot(1500, self._perguntar_retomada)

    def _perguntar_retomada(self):
        minutos = self.crono.decorrido / 60
        caixa = QMessageBox(self)
        caixa.setWindowTitle("Pomodoro")
        caixa.setText(f"Um foco ficou em andamento quando o Nivela fechou ({minutos:.0f} min contados, "
                      f"iniciado às {self.crono.inicio_foco:%H:%M}).")
        continuar = caixa.addButton("Continuar daqui", QMessageBox.AcceptRole)
        guardar = caixa.addButton("Guardar o parcial", QMessageBox.ActionRole)
        caixa.addButton("Descartar", QMessageBox.RejectRole)
        caixa.exec()
        if caixa.clickedButton() is continuar:
            self.iniciar_ou_pausar()
            return
        parcial = self.crono.parar(tempo.agora())
        if caixa.clickedButton() is guardar and parcial:
            self._registrar(parcial)
        self._salvar_estado()
        self._mostrar()

    def _registrar(self, foco: pm.FocoConcluido):
        cid = self.ctx.concurso_id
        if not cid:
            return
        disc, ass = self.estudo.currentData() or (None, None)
        rp.inserir(self.ctx.conn, cid, foco.inicio, foco.minutos, foco.completo, disc, ass)
        self.ctx.avisar_mudanca()

    # --- ações ---------------------------------------------------------------------------

    def iniciar_ou_pausar(self):
        if not self.ctx.concurso_id:
            return
        agora = tempo.agora()
        if self.crono.rodando:
            self.crono.pausar(agora)
        else:
            self.crono.iniciar(agora)
        self._salvar_estado()
        self._ligar_relogio()
        self._mostrar()

    def parar(self):
        agora = tempo.agora()
        foco_em_andamento = self.crono.fase == pm.FOCO
        self.crono.pausar(agora)
        guardar = False
        if foco_em_andamento and self.crono.decorrido >= pm.MINIMO_PARCIAL_SEG:
            m = self.crono.decorrido / 60
            r = QMessageBox.question(self, "Parar o foco",
                                     f"Guardar os {m:.0f} min deste foco como bloco parcial?",
                                     QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel, QMessageBox.Yes)
            if r == QMessageBox.Cancel:
                return
            guardar = r == QMessageBox.Yes
        parcial = self.crono.parar(agora)
        if guardar and parcial:
            self._registrar(parcial)
        self._salvar_estado()
        self._ligar_relogio()
        self._mostrar()

    def pular_pausa(self):
        self.crono.pular_pausa()
        self._salvar_estado()
        self._ligar_relogio()
        self._mostrar()

    def _ligar_relogio(self):
        if self.crono.rodando:
            self.relogio.start()
        else:
            self.relogio.stop()

    def _tick(self):
        agora = tempo.agora()
        for ev in self.crono.tick(agora):
            if isinstance(ev, pm.FocoConcluido):
                self._registrar(ev)
                n = len([b for b in rp.do_dia(self.ctx.conn, self.ctx.concurso_id, tempo.hoje().isoformat())
                         if b["completo"]]) if self.ctx.concurso_id else 0
                pausa = "pausa longa" if self.crono.fase == pm.LONGA else "pausa"
                fim = (f"A {pausa} já começou." if self.crono.rodando else
                       f"Quando quiser, clique em “Iniciar pausa” para começar a {pausa}.")
                self._avisar("Foco concluído", f"{n} pomodoro(s) hoje. {fim}")
            elif ev == "pausa_concluida":
                self._avisar("Pausa terminou", "Hora de voltar a estudar: clique em Iniciar.")
            self._salvar_estado()
        if self._ultimo_salvo is None or (agora - self._ultimo_salvo).total_seconds() >= 30:
            self._salvar_estado()      # protege contra queda do app no meio do foco
        self._ligar_relogio()
        self._mostrar(so_relogio=True)

    def _avisar(self, titulo, texto):
        if rcfg.ler(self.ctx.conn, "pomodoro_aviso") == "0":
            return
        QApplication.beep()
        janela = self.window()
        QApplication.alert(janela, 0)
        if QSystemTrayIcon.isSystemTrayAvailable():
            if self.tray is None:
                self.tray = QSystemTrayIcon(QApplication.windowIcon(), self)
                self.tray.setToolTip("Nivela — Pomodoro")
                self.tray.activated.connect(lambda *_: (janela.showNormal(), janela.activateWindow()))
            self.tray.show()
            self.tray.showMessage(titulo, texto, QSystemTrayIcon.Information, 10000)

    def ao_fechar(self):
        """O app vai fechar: guarda o foco pausado para perguntar na próxima abertura."""
        if self.crono.rodando:
            self.crono.pausar(tempo.agora())
        self._salvar_estado()
        if self.tray is not None:
            self.tray.hide()

    # --- blocos ---------------------------------------------------------------------------

    def _selecionado(self):
        linha = self.tabela.currentRow()
        item = self.tabela.item(linha, 0) if linha >= 0 else None
        return item.data(Qt.UserRole) if item else None

    def lancar(self):
        if not self.ctx.concurso_id:
            return
        d = DialogoBloco(self.ctx, dia=self.dia.date().toPython(), parent=self)
        if d.exec():
            inicio, minutos, disc, ass = d.valores()
            rp.inserir(self.ctx.conn, self.ctx.concurso_id, inicio, minutos, True, disc, ass, origem="manual")
            self.dia.setDate(QDate(inicio.date()))
            self.ctx.avisar_mudanca()

    def editar(self):
        pid = self._selecionado()
        bloco = rp.obter(self.ctx.conn, pid) if pid else None
        if not bloco:
            return
        d = DialogoBloco(self.ctx, bloco, parent=self)
        if d.exec():
            inicio, minutos, disc, ass = d.valores()
            rp.atualizar(self.ctx.conn, pid, inicio, minutos, disc, ass)
            self.dia.setDate(QDate(inicio.date()))
            self.ctx.avisar_mudanca()

    def apagar(self):
        pid = self._selecionado()
        bloco = rp.obter(self.ctx.conn, pid) if pid else None
        if bloco and confirmar(self, "Apagar bloco", f"Apagar o bloco das {bloco['inicio'][11:16]} "
                               f"({bloco['minutos']:g} min)?", "Apagar", perigoso=True):
            rp.apagar(self.ctx.conn, pid)
            self.ctx.avisar_mudanca()

    # --- tela -----------------------------------------------------------------------------

    def atualizar(self):
        sel = self.estudo.currentData() if self.estudo.count() else (None, None)
        novo = _combo_estudo(self.ctx, sel or (None, None))
        self.estudo.clear()
        for i in range(novo.count()):
            self.estudo.addItem(novo.itemText(i), novo.itemData(i))
        self.estudo.setCurrentIndex(max(0, self.estudo.findData(sel)))
        self._carregar_blocos()
        self._mostrar()

    def _carregar_blocos(self):
        cid = self.ctx.concurso_id
        blocos = rp.do_dia(self.ctx.conn, cid, self.dia.date().toPython().isoformat()) if cid else []
        self.tabela.setRowCount(len(blocos))
        for i, b in enumerate(blocos):
            if b["codigo"]:
                oque = f"{b['codigo']} · {b['assunto'] or ''}"
            elif b["sigla"]:
                oque = f"{b['sigla']} — {b['disciplina']}"
            else:
                oque = "—"
            tipo = "lançado à mão" if b["origem"] == "manual" else ("completo" if b["completo"] else "parcial")
            valores = [b["inicio"][11:16], pm.formatar_horas(b["minutos"]), oque, tipo]
            for j, v in enumerate(valores):
                it = QTableWidgetItem(v)
                if j == 0:
                    it.setData(Qt.UserRole, b["id"])
                self.tabela.setItem(i, j, it)
        total = sum(b["minutos"] for b in blocos)
        completos = sum(1 for b in blocos if b["completo"])
        dia = self.dia.date().toPython()
        self.l_total.setText(f"{br(dia.isoformat())}: {completos} pomodoro(s) completo(s) · "
                             f"{pm.formatar_horas(total)} de foco" if blocos else
                             f"{br(dia.isoformat())}: nenhum bloco registrado.")
        self.tabela.resizeColumnsToContents()
        self.tabela.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)

    def _mostrar(self, so_relogio=False):
        tem = bool(self.ctx.concurso_id)
        self.vazio.setVisible(not tem)
        for w in self._conteudo:
            w.setVisible(tem)
        agora = tempo.agora()
        c = self.crono
        self.l_tempo.setText(pm.formatar(c.restante(agora)))
        pronta = c.fase in (pm.PAUSA, pm.LONGA) and not c.rodando and c.decorrido == 0
        estado = pm.NOMES[c.fase] + ("" if c.rodando or c.fase == pm.PARADO else
                                     (" pronta: clique para começar" if pronta else " (pausado)"))
        self.l_fase.setText(estado)
        cor = {pm.FOCO: "#DC2626", pm.PAUSA: "#16A34A", pm.LONGA: "#2563EB"}.get(c.fase)
        self.l_tempo.setStyleSheet("font-size: 54pt; font-weight: 600;" + (f" color: {cor};" if cor else ""))
        self.l_ciclo.setText(f"Foco {c.focos_no_ciclo % c.ajustes.ciclo + (1 if c.fase in (pm.FOCO, pm.PARADO) else 0)}"
                             f" de {c.ajustes.ciclo} até a pausa longa")
        self.b_iniciar.setText("Pausar" if c.rodando else ("Iniciar" if c.fase == pm.PARADO else
                                                          ("Iniciar pausa" if pronta else "Continuar")))
        self.b_iniciar.setEnabled(tem)
        self.b_parar.setEnabled(c.fase != pm.PARADO)
        self.b_pular.setEnabled(c.fase in (pm.PAUSA, pm.LONGA))
        self._titulo_janela(c, agora)
        if so_relogio or not tem:
            return
        cid = self.ctx.concurso_id
        hoje = tempo.hoje()
        blocos = rp.do_dia(self.ctx.conn, cid, hoje.isoformat())
        completos = sum(1 for b in blocos if b["completo"])
        self.k_hoje.definir(f"{completos} pomodoro{'s' if completos != 1 else ''}",
                            f"{pm.formatar_horas(sum(b['minutos'] for b in blocos))} de foco")
        seg = hoje - timedelta(days=hoje.weekday())
        horas = estudo.horas_entre(self.ctx.conn, cid, seg.isoformat(), hoje.isoformat())
        self.k_semana.definir(pm.formatar_horas(horas * 60), "desde segunda-feira")
        datas = {datetime.fromisoformat(d).date() for d in estudo.datas_estudadas(self.ctx.conn, cid)}
        n = sequencia_dias(datas, hoje)
        self.k_seq.definir(f"{n} dia{'s' if n != 1 else ''}")

    def _titulo_janela(self, c, agora):
        janela = self.window()
        if janela is None or janela is self:
            return
        if self._titulo_original is None:
            self._titulo_original = janela.windowTitle()
        if c.fase == pm.PARADO:
            janela.setWindowTitle(self._titulo_original)
        else:
            janela.setWindowTitle(f"{pm.formatar(c.restante(agora))} · {pm.NOMES[c.fase]} — "
                                  f"{self._titulo_original}")
