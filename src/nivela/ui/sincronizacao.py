"""Sincronização na interface: botão, ao abrir (em segundo plano) e ao fechar."""
from __future__ import annotations

import logging
import threading

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import QApplication, QProgressDialog

from .. import paths
from ..db import abrir
from ..services import sincronizacao as sy
from .comum import aviso, info

log = logging.getLogger(__name__)


class Sincronizador(QObject):
    """Roda a sincronização numa thread com conexão própria ao banco e avisa por sinais."""

    terminou = Signal(object, bool)   # Resultado, manual
    falhou = Signal(str, bool)
    mudou_estado = Signal()

    def __init__(self, ctx, janela):
        super().__init__(janela)
        self.ctx, self.janela = ctx, janela
        self.ocupado = False
        self.terminou.connect(self._ok)
        self.falhou.connect(self._erro)

    def disponivel(self) -> bool:
        return sy.conectado(self.ctx.conn)

    def iniciar(self, manual: bool = True) -> None:
        if self.ocupado or not self.disponivel():
            if manual and not self.disponivel():
                aviso(self.janela, "Sincronização", "Entre na sua conta em Configurações → Sincronização.")
            return
        self.ocupado = True
        self.mudou_estado.emit()
        threading.Thread(target=self._trabalho, args=(manual,), daemon=True).start()

    def _trabalho(self, manual: bool):
        conn = None
        try:
            conn = abrir(paths.arquivo_banco())
            self.terminou.emit(sy.sincronizar(conn), manual)
        except sy.ErroSync as e:
            self.falhou.emit(str(e), manual)
        except Exception as e:  # nunca derruba o app
            log.exception("Falha na sincronização")
            self.falhou.emit(f"Erro inesperado: {e}", manual)
        finally:
            if conn is not None:
                conn.close()

    def _ok(self, res, manual: bool):
        self.ocupado = False
        self.mudou_estado.emit()
        self.ctx.avisar_mudanca()
        if manual:
            info(self.janela, "Sincronizado", res.resumo() + ("\n\n" + "\n".join(res.avisos) if res.avisos else ""))

    def _erro(self, msg: str, manual: bool):
        self.ocupado = False
        self.mudou_estado.emit()
        log.info("Sincronização não concluída: %s", msg)
        if manual:
            aviso(self.janela, "Sincronização", msg)

    def ao_fechar(self) -> None:
        """Sincroniza antes de fechar (na thread principal, com aviso de progresso). Falha não impede fechar."""
        if not self.disponivel() or sy._cfg(self.ctx.conn, sy.C_AO_FECHAR, "1") == "0":
            return
        barra = QProgressDialog("Sincronizando antes de fechar…", None, 0, 0, self.janela)
        barra.setWindowTitle("Nivela")
        barra.setWindowModality(Qt.WindowModal)
        barra.setMinimumDuration(0)
        barra.show()
        QApplication.processEvents()
        try:
            sy.sincronizar(self.ctx.conn)
        except Exception as e:
            log.info("Sincronização ao fechar falhou: %s", e)
        finally:
            barra.close()
