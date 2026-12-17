"""Configurações: tema, backups, horas planejadas, dias leves e pasta de dados."""
from __future__ import annotations

import sqlite3
from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDoubleSpinBox, QFileDialog, QFormLayout, QHBoxLayout,
                               QFrame, QLineEdit, QPlainTextEdit, QScrollArea, QSpinBox, QVBoxLayout, QWidget)

from ... import REPOSITORIO, __version__, paths
from ...db import transacao
from ...repo import config as rcfg
from ..comum import Card, TelaBase, botao, confirmar, executar, info, rotulo
from ..tema import MODOS

DIAS = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]


class TelaConfiguracoes(TelaBase):
    titulo_tela = "Configurações"

    def __init__(self, ctx, parent=None):
        super().__init__(ctx, parent)
        self._carregando = False
        # Com rolagem: em janela pequena os campos não se espremem (antes ficavam cortados).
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
        lay.addWidget(rotulo("Configurações", "titulo"))

        card = Card("Aparência e estudo")
        form = QFormLayout()
        self.tema = QComboBox()
        for k, v in MODOS.items():
            self.tema.addItem(v, k)
        self.tema.currentIndexChanged.connect(self._mudar_tema)
        self.horas = QDoubleSpinBox()
        self.horas.setRange(0, 16)
        self.horas.setSingleStep(0.5)
        self.horas.setSuffix(" h")
        self.horas.valueChanged.connect(lambda v: self._gravar("horas_planejadas", f"{v:g}"))
        dias_box = QHBoxLayout()
        self.dias = []
        for i, nome in enumerate(DIAS):
            cb = QCheckBox(nome)
            cb.toggled.connect(self._gravar_dias)
            self.dias.append(cb)
            dias_box.addWidget(cb)
        dias_box.addStretch(1)
        form.addRow("Tema", self.tema)
        form.addRow("Horas planejadas por dia", self.horas)
        form.addRow("Dias leves", dias_box)
        self.novos_dia = QSpinBox()
        self.novos_dia.setRange(0, 500)
        self.novos_dia.setToolTip("Quantos cartões novos entram na fila por dia (os vencidos entram sempre).")
        self.novos_dia.valueChanged.connect(lambda v: self._gravar("cartoes_novos_dia", str(v)))
        form.addRow("Cartões novos por dia", self.novos_dia)
        card.corpo.addLayout(form)
        lay.addWidget(card)

        card2 = Card("Dados e backups")
        form2 = QFormLayout()
        self.manter = QSpinBox()
        self.manter.setRange(1, 200)
        self.manter.valueChanged.connect(lambda v: self._gravar("backups_manter", str(v)))
        form2.addRow("Backups automáticos guardados", self.manter)
        self.pasta = rotulo("", "suave")
        self.pasta.setWordWrap(True)
        linha = QHBoxLayout()
        linha.addWidget(self.pasta, 1)
        linha.addWidget(botao("Abrir", None, None,
                              lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(paths.pasta_dados())))))
        linha.addWidget(botao("Mudar pasta…", None, "Ex.: uma pasta sincronizada com a nuvem", self.mudar_pasta))
        form2.addRow("Pasta de dados", linha)
        form2.addRow("Logs", botao("Abrir pasta de logs", None, None,
                                   lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(paths.pasta_logs())))))
        card2.corpo.addLayout(form2)
        lay.addWidget(card2)
        card_s = Card("Sincronização (PC ⇄ celular)")
        card_s.corpo.addWidget(rotulo(
            "Guarda uma cópia dos seus dados no servidor do Nivela para usar no celular e em outros PCs. "
            "Cada pessoa cria a sua conta; ninguém vê os dados de ninguém.", "suave", quebra=True))
        self.sync_status = rotulo("", None, quebra=True)
        card_s.corpo.addWidget(self.sync_status)
        form_s = QFormLayout()
        self.sync_servidor = QLineEdit()
        self.sync_servidor.setPlaceholderText("https://nivela-sync.seu-nome.workers.dev")
        self.sync_email = QLineEdit()
        self.sync_senha = QLineEdit()
        self.sync_senha.setEchoMode(QLineEdit.Password)
        self.sync_senha.setPlaceholderText("mínimo de 8 caracteres")
        form_s.addRow("Servidor", self.sync_servidor)
        form_s.addRow("E-mail", self.sync_email)
        form_s.addRow("Senha", self.sync_senha)
        self.sync_convite = QLineEdit()
        self.sync_convite.setPlaceholderText("opcional: só se o servidor pedir um código")
        form_s.addRow("Convite", self.sync_convite)
        self.form_login = QWidget()
        self.form_login.setLayout(form_s)
        card_s.corpo.addWidget(self.form_login)
        linha_s = QHBoxLayout()
        self.b_entrar = botao("Entrar", "primario", None, lambda: self._conta(False))
        self.b_criar = botao("Criar conta", None, "Cria sua conta no servidor (cada pessoa tem a sua)",
                             lambda: self._conta(True))
        self.b_sync = botao("Sincronizar agora", "primario", "Ctrl+Shift+S", lambda: ctx.sincronizar(True))
        self.b_sair = botao("Sair da conta", None, None, self._sair)
        for b in (self.b_entrar, self.b_criar, self.b_sync, self.b_sair):
            linha_s.addWidget(b)
        linha_s.addStretch(1)
        card_s.corpo.addLayout(linha_s)
        linha_s2 = QHBoxLayout()
        self.sync_abrir = QCheckBox("Sincronizar ao abrir")
        self.sync_fechar = QCheckBox("Sincronizar ao fechar")
        self.sync_abrir.toggled.connect(lambda v: self._gravar("sync_ao_abrir", "1" if v else "0"))
        self.sync_fechar.toggled.connect(lambda v: self._gravar("sync_ao_fechar", "1" if v else "0"))
        linha_s2.addWidget(self.sync_abrir)
        linha_s2.addWidget(self.sync_fechar)
        linha_s2.addStretch(1)
        card_s.corpo.addLayout(linha_s2)
        lay.addWidget(card_s)

        card_t = Card("Tutor")
        card_t.corpo.addWidget(rotulo("Preferências do tutor: o que você sempre quer que ele siga. Vão no fim do "
                                      "“Contexto para o tutor” (botão Para o tutor, Ctrl+T).", "suave", quebra=True))
        self.pref_tutor = QPlainTextEdit()
        self.pref_tutor.setPlaceholderText("Ex.: questões reais do banco primeiro; alternativas com tamanho "
                                           "equilibrado; cartões atômicos, uma lacuna só.")
        self.pref_tutor.setFixedHeight(110)
        self.pref_tutor.textChanged.connect(
            lambda: self._gravar("tutor_preferencias", self.pref_tutor.toPlainText().strip() or None))
        card_t.corpo.addWidget(self.pref_tutor)
        lay.addWidget(card_t)

        card3 = Card("Atualizações")
        self.auto = QCheckBox("Procurar versão nova ao abrir o app")
        self.auto.setToolTip("Consulta o GitHub em segundo plano. Sem internet, o app segue normalmente.")
        self.auto.toggled.connect(lambda v: self._gravar("atualizar_ao_abrir", "1" if v else "0"))
        card3.corpo.addWidget(self.auto)
        linha3 = QHBoxLayout()
        linha3.addWidget(rotulo(f"Versão instalada: {__version__}", "suave"))
        linha3.addStretch(1)
        linha3.addWidget(botao("Procurar agora", None, None, lambda: ctx.verificar_atualizacao(True)))
        linha3.addWidget(botao("Página do projeto", None, None, lambda: QDesktopServices.openUrl(
            QUrl(f"https://github.com/{REPOSITORIO}/releases"))))
        card3.corpo.addLayout(linha3)
        lay.addWidget(card3)
        lay.addWidget(rotulo(f"Nivela {__version__} · seus dados ficam neste computador (e no servidor, se você sincronizar)", "suave"))
        lay.addStretch(1)

    def atualizar(self):
        self._carregando = True
        conn = self.ctx.conn
        self.tema.setCurrentIndex(max(self.tema.findData(self.ctx.tema.modo), 0))
        self.horas.setValue(rcfg.ler_float(conn, "horas_planejadas"))
        self.manter.setValue(rcfg.ler_int(conn, "backups_manter") or 10)
        self.novos_dia.setValue(rcfg.ler_int(conn, "cartoes_novos_dia"))
        leves = set((rcfg.ler(conn, "dias_leves") or "").split(","))
        for i, cb in enumerate(self.dias):
            cb.setChecked(str(i) in leves)
        self.pasta.setText(str(paths.pasta_dados()))
        self.auto.setChecked(rcfg.ler(conn, "atualizar_ao_abrir") != "0")
        self._carregar_sync()
        self.pref_tutor.blockSignals(True)
        self.pref_tutor.setPlainText(rcfg.ler(conn, "tutor_preferencias") or "")
        self.pref_tutor.blockSignals(False)
        self._carregando = False

    def _carregar_sync(self):
        from ...services import sincronizacao as sy
        conn = self.ctx.conn
        e = sy.estado(conn)
        ligado = e["conectado"]
        if ligado:
            ultima = e["ultima"][:16].replace("T", " ") if e["ultima"] else "ainda não sincronizou"
            pend = f" · {e['pendentes']} avaliação(ões) esperando envio" if e["pendentes"] else ""
            self.sync_status.setText(f"✓ Conectado como <b>{e['email']}</b> em {e['servidor']}<br>"
                                     f"Última sincronização: {ultima}{pend}")
        else:
            self.sync_status.setText("Desconectado. Na primeira vez, informe e-mail e senha e clique em Criar conta; "
                                     "nos outros aparelhos, use Entrar.")
        self.sync_status.setTextFormat(Qt.RichText)
        self.form_login.setVisible(not ligado)
        for b in (self.b_entrar, self.b_criar):
            b.setVisible(not ligado)
        for b in (self.b_sync, self.b_sair):
            b.setVisible(ligado)
        if not self.sync_servidor.text():
            from ... import SERVIDOR_PADRAO
            self.sync_servidor.setText(e["servidor"] or SERVIDOR_PADRAO)
        if not self.sync_email.text():
            self.sync_email.setText(e["email"])
        self.sync_abrir.setChecked(sy._cfg(conn, sy.C_AO_ABRIR, "1") != "0")
        self.sync_fechar.setChecked(sy._cfg(conn, sy.C_AO_FECHAR, "1") != "0")

    def _conta(self, criar: bool):
        from ...services import sincronizacao as sy
        args = (self.ctx.conn, self.sync_servidor.text(), self.sync_email.text(), self.sync_senha.text())
        try:
            if criar:
                sy.criar_conta(*args, convite=self.sync_convite.text())
            else:
                sy.entrar(*args)
        except sy.ErroSync as e:
            from ..comum import aviso
            aviso(self, "Sincronização", str(e))
            return
        self.sync_senha.clear()
        self.ctx.avisar_mudanca()
        info(self, "Conectado", "Conta conectada. Vou sincronizar agora: as próximas sincronizações acontecem ao "
                                "abrir, ao fechar e no botão ⟳ Sincronizar.")
        self.ctx.sincronizar(True)

    def _sair(self):
        from ...services import sincronizacao as sy
        if confirmar(self, "Sair da conta", "Desconectar este PC do servidor? Seus dados locais continuam aqui.",
                     "Sair"):
            sy.sair(self.ctx.conn)
            self.ctx.avisar_mudanca()

    def _gravar(self, chave, valor):
        if self._carregando:
            return

        def f():
            with transacao(self.ctx.conn):
                rcfg.gravar(self.ctx.conn, chave, valor)
        executar(self, f)

    def _gravar_dias(self, *_):
        self._gravar("dias_leves", ",".join(str(i) for i, cb in enumerate(self.dias) if cb.isChecked()))

    def _mudar_tema(self, *_):
        if self._carregando:
            return
        modo = self.tema.currentData()
        self._gravar("tema", modo)
        self.ctx.tema.definir_modo(modo)

    def mudar_pasta(self):
        destino = QFileDialog.getExistingDirectory(self, "Escolha a nova pasta de dados", str(paths.pasta_dados()))
        if not destino:
            return
        novo = Path(destino) / "nivela.db"
        if novo.exists():
            msg = (f"Já existe um banco em {destino}.\nO app vai passar a usar ESSE banco (os dados atuais "
                   "continuam na pasta antiga). Continuar?")
        else:
            msg = f"Copiar os dados para {destino} e passar a usar essa pasta?"
        if not confirmar(self, "Mudar pasta de dados", msg, "Continuar"):
            return

        def copiar():
            if not novo.exists():
                alvo = sqlite3.connect(str(novo))
                try:
                    self.ctx.conn.backup(alvo)
                finally:
                    alvo.close()
            cfg = paths.ler_config_local()
            cfg["pasta_dados"] = destino
            paths.gravar_config_local(cfg)
            return True
        if executar(self, copiar):
            info(self, "Pasta alterada", "Feche e abra o app para usar a nova pasta.")
