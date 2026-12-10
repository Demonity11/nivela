"""Exportar: bloco de estado para o chat e backups."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QGuiApplication, QKeySequence, QShortcut
from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QPlainTextEdit, QVBoxLayout

from ...db import migrar
from ...services import backup as sb
from ...services import estado as se
from ...tempo import agora, hoje
from ..comum import Card, EstadoVazio, TelaBase, botao, confirmar, executar, fonte_mono, info, rotulo


class TelaExportar(TelaBase):
    titulo_tela = "Exportar"

    def __init__(self, ctx, parent=None):
        super().__init__(ctx, parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 20, 24, 24)
        lay.setSpacing(14)
        lay.addWidget(rotulo("Exportar e backup", "titulo"))

        self.vazio = EstadoVazio("Nenhum concurso ativo", "Cadastre ou importe um concurso para gerar o bloco.",
                                 [("Ir para Concursos", lambda: ctx.navegar.emit("concursos"))])
        lay.addWidget(self.vazio)

        self.card_estado = Card("Bloco de estado para o chat")
        self.card_estado.corpo.addWidget(rotulo(
            "Cole num chat novo depois de “retomar:”. O texto é refeito a cada mudança nos dados.",
            "suave", quebra=True))
        self.texto = QPlainTextEdit()
        self.texto.setReadOnly(True)
        self.texto.setFont(fonte_mono())
        self.texto.setMinimumHeight(200)
        self.card_estado.corpo.addWidget(self.texto, 1)
        self.card_estado.corpo.addWidget(rotulo("Observações para o tutor (salvas automaticamente):", "suave"))
        self.obs = QPlainTextEdit()
        self.obs.setFixedHeight(70)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(600)
        self._timer.timeout.connect(self._salvar_obs)
        self.obs.textChanged.connect(self._timer.start)
        self.card_estado.corpo.addWidget(self.obs)
        linha = QHBoxLayout()
        self.b_copiar = botao("Copiar bloco", "primario", "Ctrl+Shift+C", self.copiar)
        self.aviso_copia = rotulo("", "suave")
        linha.addWidget(self.b_copiar)
        linha.addWidget(botao("Salvar como .txt…", None, None, self.salvar_txt))
        linha.addWidget(self.aviso_copia)
        linha.addStretch(1)
        self.card_estado.corpo.addLayout(linha)
        lay.addWidget(self.card_estado, 1)
        atalho = QShortcut(QKeySequence("Ctrl+Shift+C"), self)
        atalho.activated.connect(self.copiar)

        card_bk = Card("Backup")
        card_bk.corpo.addWidget(rotulo(
            "O app faz cópias automáticas ao abrir e antes de cada importação, e guarda as mais recentes "
            "(quantidade em Configurações). O backup em JSON leva todos os concursos.", "suave", quebra=True))
        lb = QHBoxLayout()
        lb.addWidget(botao("Fazer backup agora", None, None, self.backup_agora))
        lb.addWidget(botao("Exportar backup JSON…", None, None, self.exportar_json))
        lb.addWidget(botao("Restaurar backup…", "perigo", "Substitui todos os dados pelos do backup", self.restaurar))
        lb.addWidget(botao("Abrir pasta de backups", None, None,
                           lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.ctx.pasta_backups)))))
        lb.addStretch(1)
        card_bk.corpo.addLayout(lb)
        lay.addWidget(card_bk)

    def atualizar(self):
        cid = self.ctx.concurso_id
        self.vazio.setVisible(cid is None)
        self.card_estado.setVisible(cid is not None)
        if cid is None:
            return
        self.obs.blockSignals(True)
        self.obs.setPlainText(se.observacoes_salvas(self.ctx.conn, cid))
        self.obs.blockSignals(False)
        self._gerar()

    def _gerar(self):
        cid = self.ctx.concurso_id
        if cid is not None:
            self.texto.setPlainText(se.gerar_texto(self.ctx.conn, cid, hoje(), self.obs.toPlainText()))

    def _salvar_obs(self):
        cid = self.ctx.concurso_id
        if cid is not None:
            executar(self, se.salvar_observacoes, self.ctx.conn, cid, self.obs.toPlainText())
            self._gerar()

    def copiar(self):
        if self._timer.isActive():
            self._timer.stop()
            self._salvar_obs()
        QGuiApplication.clipboard().setText(self.texto.toPlainText())
        self.aviso_copia.setText("✓ Copiado. Cole no chat com “retomar:”.")
        QTimer.singleShot(4000, lambda: self.aviso_copia.setText(""))

    def salvar_txt(self):
        nome = f"estado-{hoje().isoformat()}.txt"
        caminho, _ = QFileDialog.getSaveFileName(self, "Salvar bloco de estado", str(Path.home() / nome),
                                                 "Texto (*.txt)")
        if caminho:
            executar(self, Path(caminho).write_text, self.texto.toPlainText(), encoding="utf-8")

    def backup_agora(self):
        p = executar(self, sb.backup_automatico, self.ctx.conn, self.ctx.pasta_backups, "manual")
        if p:
            info(self, "Backup feito", f"Backup salvo em:\n{p}")

    def exportar_json(self):
        nome = f"nivela-backup-{agora().strftime('%Y-%m-%d')}.json"
        caminho, _ = QFileDialog.getSaveFileName(self, "Exportar backup", str(Path.home() / nome), "JSON (*.json)")
        if caminho:
            if executar(self, lambda: sb.exportar_json(self.ctx.conn, Path(caminho)) or True):
                info(self, "Backup exportado", f"Arquivo salvo em:\n{caminho}")

    def restaurar(self):
        caminho, _ = QFileDialog.getOpenFileName(
            self, "Restaurar backup", str(self.ctx.pasta_backups),
            "Backups (*.json *.db);;Todos os arquivos (*)")
        if not caminho:
            return
        if not confirmar(self, "Restaurar backup",
                         "Todos os dados atuais serão substituídos pelos do backup.\n"
                         "Antes disso, uma cópia do estado atual é guardada na pasta de backups.",
                         "Restaurar", perigoso=True):
            return
        conn = self.ctx.conn
        if caminho.lower().endswith(".db"):
            ok = executar(self, lambda: sb.restaurar_arquivo_db(conn, Path(caminho), self.ctx.pasta_backups) or True)
            if ok:
                executar(self, migrar, conn)
        else:
            ok = executar(self, sb.restaurar_json, conn, Path(caminho), self.ctx.pasta_backups)
        if ok:
            info(self, "Backup restaurado", "Dados restaurados.")
            self.ctx.avisar_mudanca(concurso_trocou=True)
