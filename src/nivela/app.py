"""Ponto de entrada: log, tratamento global de erros, banco, tema e janela."""
from __future__ import annotations

import logging
import sys
import threading
from logging.handlers import RotatingFileHandler


def configurar_log() -> None:
    from .paths import pasta_logs
    h = RotatingFileHandler(pasta_logs() / "nivela.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8")
    h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    raiz = logging.getLogger()
    raiz.setLevel(logging.INFO)
    raiz.addHandler(h)


def instalar_tratador_erros() -> None:
    """Nenhuma exceção derruba o app sem mensagem: vai para o log e para uma caixa de aviso."""
    log = logging.getLogger("nivela")

    def tratar(tipo, valor, tb):
        if issubclass(tipo, KeyboardInterrupt):
            sys.__excepthook__(tipo, valor, tb)
            return
        log.error("Exceção não tratada", exc_info=(tipo, valor, tb))
        try:
            from PySide6.QtWidgets import QApplication, QMessageBox
            if QApplication.instance():
                QMessageBox.critical(None, "Algo deu errado",
                                     f"Erro inesperado: {valor}\n\nO app continua aberto. Os detalhes foram "
                                     "salvos no log (Configurações → Abrir pasta de logs).")
        except Exception:  # pragma: no cover
            pass

    sys.excepthook = tratar
    threading.excepthook = lambda a: tratar(a.exc_type, a.exc_value, a.exc_traceback)


def main() -> int:
    configurar_log()
    instalar_tratador_erros()
    log = logging.getLogger("nivela")

    from PySide6.QtGui import QFont, QIcon
    from PySide6.QtWidgets import QApplication, QMessageBox, QStyleFactory

    from . import NOME_APP, __version__, paths
    from .db import abrir, migrar
    from .repo import config as rcfg
    from .services.backup import backup_automatico
    from .ui.comum import Contexto
    from .ui.janela import JanelaPrincipal
    from .ui.tema import GerenciadorTema

    app = QApplication(sys.argv)
    app.setApplicationName(NOME_APP)
    app.setApplicationVersion(__version__)
    app.setStyle(QStyleFactory.create("Fusion"))
    if sys.platform == "win32":
        app.setFont(QFont("Segoe UI", 10))
    icone = paths.recurso("assets/icone.ico")
    if icone:
        app.setWindowIcon(QIcon(str(icone)))

    try:
        conn = abrir(paths.arquivo_banco())
        migrar(conn)
    except Exception as e:
        log.exception("Falha ao abrir o banco")
        QMessageBox.critical(None, NOME_APP, f"Não consegui abrir o banco de dados:\n{e}\n\n"
                                             f"Pasta: {paths.pasta_dados()}")
        return 1
    log.info("App iniciado (%s), banco %s", __version__, paths.arquivo_banco())

    try:
        backup_automatico(conn, paths.pasta_backups(), "abertura")
    except Exception:
        log.exception("Backup de abertura falhou")

    tema = GerenciadorTema(rcfg.ler(conn, "tema") or "sistema")
    tema.aplicar()
    ctx = Contexto(conn, tema, paths.pasta_backups())
    janela = JanelaPrincipal(ctx)
    janela.show()
    try:  # fecha a tela de carregamento do .exe onefile, se houver
        import pyi_splash  # type: ignore
        pyi_splash.close()
    except ImportError:
        pass
    from .ui.atualizacao import avisar_se_atualizou
    avisar_se_atualizou(ctx, janela)
    if rcfg.ler(conn, "atualizar_ao_abrir") != "0":
        from PySide6.QtCore import QTimer
        QTimer.singleShot(2500, lambda: ctx.verificar_atualizacao(False))
    from .services import sincronizacao as sy
    if sy.conectado(conn) and sy._cfg(conn, sy.C_AO_ABRIR, "1") != "0":
        from PySide6.QtCore import QTimer as _T
        _T.singleShot(1500, lambda: ctx.sincronizar(False))
    codigo = app.exec()
    conn.close()
    return codigo


if __name__ == "__main__":
    sys.exit(main())
