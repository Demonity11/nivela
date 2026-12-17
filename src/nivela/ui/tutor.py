"""Janela "Para o tutor": contexto para abrir uma conversa nova e o plano do dia sugerido pelas regras."""
from __future__ import annotations

from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (QDialog, QDoubleSpinBox, QHBoxLayout, QPlainTextEdit, QTabWidget, QVBoxLayout,
                               QWidget)

from .. import tempo
from ..repo import config as rcfg
from ..services import contexto_tutor as ct
from .comum import botao, fonte_mono, rotulo


class DialogoTutor(QDialog):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.setWindowTitle("Para o tutor")
        self.resize(760, 640)
        lay = QVBoxLayout(self)
        abas = QTabWidget()
        lay.addWidget(abas)

        # contexto
        w1 = QWidget()
        l1 = QVBoxLayout(w1)
        l1.addWidget(rotulo("Cole este bloco no início de uma conversa nova com o tutor: ele resume o que importa "
                            "sem precisar do histórico antigo. As “Preferências do tutor” vêm de Configurações.",
                            "suave", quebra=True))
        self.t_ctx = QPlainTextEdit()
        self.t_ctx.setReadOnly(True)
        self.t_ctx.setFont(fonte_mono())
        l1.addWidget(self.t_ctx, 1)
        l1.addWidget(botao("Copiar contexto", "primario", None, lambda: self._copiar(self.t_ctx)))
        abas.addTab(w1, "Contexto")

        # plano
        w2 = QWidget()
        l2 = QVBoxLayout(w2)
        l2.addWidget(rotulo("Sugestão pelas regras: revisões vencidas primeiro; depois a maior prioridade "
                            "((meta − nível) × questões estimadas), em blocos do Pomodoro até o piso de horas. "
                            "Mande ao tutor para ele só confirmar ou ajustar.", "suave", quebra=True))
        linha = QHBoxLayout()
        linha.addWidget(rotulo("Piso de horas hoje:"))
        self.piso = QDoubleSpinBox()
        self.piso.setRange(0.5, 16)
        self.piso.setSingleStep(0.5)
        self.piso.setSuffix(" h")
        self.piso.setValue(rcfg.ler_float(ctx.conn, "horas_planejadas") or 4)
        self.piso.valueChanged.connect(lambda _: self._plano())
        linha.addWidget(self.piso)
        linha.addStretch(1)
        l2.addLayout(linha)
        self.t_plano = QPlainTextEdit()
        self.t_plano.setReadOnly(True)
        self.t_plano.setFont(fonte_mono())
        l2.addWidget(self.t_plano, 1)
        l2.addWidget(botao("Copiar plano", "primario", None, lambda: self._copiar(self.t_plano)))
        abas.addTab(w2, "Plano de hoje")

        self.t_ctx.setPlainText(ct.contexto(ctx.conn, ctx.concurso_id, tempo.hoje()))
        self._plano()

    def _plano(self):
        _, texto = ct.plano_do_dia(self.ctx.conn, self.ctx.concurso_id, tempo.hoje(), self.piso.value())
        self.t_plano.setPlainText(texto)

    def _copiar(self, campo):
        QGuiApplication.clipboard().setText(campo.toPlainText())
        self.setWindowTitle("Para o tutor · copiado ✓")
