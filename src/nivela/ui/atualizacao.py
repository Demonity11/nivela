"""Interface da atualização: verificar em segundo plano, perguntar, baixar e trocar."""
from __future__ import annotations

import logging
import tempfile
import threading
from pathlib import Path

from PySide6.QtCore import QObject, Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QApplication, QDialog, QHBoxLayout, QProgressDialog, QTextBrowser,
                               QVBoxLayout)

from .. import __version__
from ..db import transacao
from ..repo import config as rcfg
from ..services import atualizacao as A
from ..services.backup import backup_automatico
from .comum import aviso, botao, info, rotulo

log = logging.getLogger(__name__)


class Verificador(QObject):
    """Consulta o GitHub numa thread e devolve o resultado por sinais (seguro para a interface)."""

    encontrada = Signal(object)   # Release
    sem_novidade = Signal()
    falhou = Signal(str)
    _progresso = Signal(int, int)
    _baixado = Signal(object)
    _erro_download = Signal(str)

    def __init__(self, ctx, janela):
        super().__init__(janela)
        self.ctx = ctx
        self.janela = janela
        self._manual = False
        self._ocupado = False
        self.encontrada.connect(self._mostrar)
        self.sem_novidade.connect(self._sem_novidade)
        self.falhou.connect(self._falhou)

    # --- verificação -----------------------------------------------------------
    def verificar(self, manual: bool = False) -> None:
        if self._ocupado:
            return
        self._ocupado = True
        self._manual = manual
        threading.Thread(target=self._trabalho, daemon=True).start()

    def _trabalho(self):
        try:
            r = A.buscar_ultima()
            if r and A.mais_nova(r):
                self.encontrada.emit(r)
            else:
                self.sem_novidade.emit()
        except A.ErroAtualizacao as e:
            self.falhou.emit(str(e))
        except Exception as e:  # nunca derruba o app por causa da verificação
            log.exception("Falha ao verificar atualização")
            self.falhou.emit(str(e))
        finally:
            self._ocupado = False

    def _sem_novidade(self):
        if self._manual:
            info(self.janela, "Atualizações", f"Você já está na versão mais nova ({__version__}).")

    def _falhou(self, msg: str):
        log.info("Verificação de atualização: %s", msg)
        if self._manual:
            aviso(self.janela, "Atualizações", f"Não consegui verificar agora.\n{msg}")

    def _mostrar(self, release):
        pulada = rcfg.ler(self.ctx.conn, "versao_pulada", "")
        if not self._manual and pulada == release.tag:
            return
        DialogoAtualizacao(self, release, self.janela).exec()

    # --- download e troca -------------------------------------------------------
    def atualizar(self, release) -> None:
        modo = A.modo_instalacao()
        asset = A.asset_para(release, modo)
        if asset is None:
            if modo == "codigo":
                info(self.janela, "Atualização", "Você está rodando a partir do código. "
                                                 "Atualize com:  git pull  e depois  pip install -e .")
            QDesktopServices.openUrl(QUrl(release.pagina))
            return
        pasta = Path(tempfile.mkdtemp(prefix="nivela-atualizacao-"))
        barra = QProgressDialog(f"Baixando a versão {release.tag}…", "Cancelar", 0, 100, self.janela)
        barra.setWindowTitle("Atualizando o Nivela")
        barra.setWindowModality(Qt.WindowModal)
        barra.setMinimumDuration(0)
        barra.setValue(0)
        cancelado = {"v": False}
        barra.canceled.connect(lambda: cancelado.update(v=True))

        def prog(feito, total):
            if cancelado["v"]:
                raise A.ErroAtualizacao("Download cancelado.")
            self._progresso.emit(feito, total)

        def baixar():
            try:
                self._baixado.emit(A.baixar(asset, pasta, prog))
            except A.ErroAtualizacao as e:
                self._erro_download.emit(str(e))
            except Exception as e:
                log.exception("Falha no download da atualização")
                self._erro_download.emit(str(e))

        def ao_progresso(feito, total):
            if total:
                barra.setValue(int(feito * 100 / total))

        def ao_erro(msg):
            barra.close()
            if not cancelado["v"]:
                aviso(self.janela, "Atualização", msg)
            self._desligar(ao_progresso, ao_baixado, ao_erro)

        def ao_baixado(arquivo):
            barra.setValue(100)
            barra.close()
            self._desligar(ao_progresso, ao_baixado, ao_erro)
            try:
                backup_automatico(self.ctx.conn, self.ctx.pasta_backups, "antes-atualizar")
                script = A.preparar_troca(arquivo, modo, pasta)
            except A.ErroAtualizacao as e:
                aviso(self.janela, "Atualização", str(e))
                return
            except Exception as e:
                log.exception("Falha ao preparar a atualização")
                aviso(self.janela, "Atualização", f"Não consegui preparar a atualização: {e}")
                return
            info(self.janela, "Atualização pronta",
                 f"O Nivela vai fechar agora e abrir sozinho em alguns segundos, já na versão {release.tag}.\n"
                 "Seus dados não mudam.")
            A.executar_troca(script)
            self.ctx.conn.close()
            QApplication.quit()

        self._progresso.connect(ao_progresso)
        self._baixado.connect(ao_baixado)
        self._erro_download.connect(ao_erro)
        threading.Thread(target=baixar, daemon=True).start()

    def _desligar(self, *slots):
        for sinal, slot in zip((self._progresso, self._baixado, self._erro_download), slots):
            try:
                sinal.disconnect(slot)
            except (RuntimeError, TypeError):
                pass

    def pular(self, release) -> None:
        with transacao(self.ctx.conn):
            rcfg.gravar(self.ctx.conn, "versao_pulada", release.tag)


def avisar_se_atualizou(ctx, janela) -> None:
    """Na primeira abertura depois de uma atualização, confirma que deu certo."""
    anterior = rcfg.ler(ctx.conn, "versao_aberta", "")
    if anterior != __version__:
        with transacao(ctx.conn):
            rcfg.gravar(ctx.conn, "versao_aberta", __version__)
        if anterior:
            log.info("Atualizado de %s para %s", anterior, __version__)
            info(janela, "Nivela atualizado", f"Atualização concluída: versão {anterior} → {__version__}.\n"
                                              "As novidades estão na página do projeto, em Releases.")


class DialogoAtualizacao(QDialog):
    def __init__(self, verificador: Verificador, release, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Nova versão do Nivela")
        self.resize(520, 420)
        lay = QVBoxLayout(self)
        lay.addWidget(rotulo(f"Versão {release.tag} disponível", "subtitulo"))
        lay.addWidget(rotulo(f"Você usa a {__version__}. Antes de atualizar, o app faz um backup dos dados.",
                             "suave", quebra=True))
        notas = QTextBrowser()
        notas.setOpenExternalLinks(True)
        notas.setMarkdown(release.notas or "Sem notas para esta versão.")
        lay.addWidget(notas, 1)
        linha = QHBoxLayout()
        linha.addWidget(botao("Pular esta versão", None, "Não avisar de novo sobre esta versão",
                              lambda: (verificador.pular(release), self.reject())))
        linha.addWidget(botao("Ver no GitHub", None, None,
                              lambda: QDesktopServices.openUrl(QUrl(release.pagina))))
        linha.addStretch(1)
        linha.addWidget(botao("Depois", None, None, self.reject))
        linha.addWidget(botao("Atualizar agora", "primario", None,
                              lambda: (self.accept(), verificador.atualizar(release))))
        lay.addLayout(linha)
