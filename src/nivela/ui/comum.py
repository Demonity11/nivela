"""Peças reutilizadas pelas telas: contexto do app, mensagens e widgets simples."""
from __future__ import annotations

import logging
import sqlite3
from pathlib import Path

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QMessageBox, QPushButton, QVBoxLayout,
                               QWidget)

from ..formats.sessao import ErroFormato
from ..repo import concursos as rc
from ..services.conteudo import ErroRegra
from .tema import GerenciadorTema

log = logging.getLogger(__name__)


class Contexto(QObject):
    """Estado compartilhado: conexão, tema, concurso ativo e aviso de mudanças."""

    dados_mudaram = Signal()
    concurso_mudou = Signal()
    navegar = Signal(str)  # nome da tela

    def __init__(self, conn: sqlite3.Connection, tema: GerenciadorTema, pasta_backups: Path):
        super().__init__()
        self.conn = conn
        self.tema = tema
        self.pasta_backups = pasta_backups
        self.verificar_atualizacao = lambda manual=False: None  # a janela substitui
        self.sincronizar = lambda manual=True: None

    @property
    def concurso(self):
        return rc.ativo(self.conn)

    @property
    def concurso_id(self) -> int | None:
        c = self.concurso
        return c["id"] if c else None

    def avisar_mudanca(self, concurso_trocou: bool = False) -> None:
        if concurso_trocou:
            self.concurso_mudou.emit()
        self.dados_mudaram.emit()


def executar(parent: QWidget | None, func, *args, **kwargs):
    """Roda uma ação e mostra mensagem amigável se falhar. Devolve o resultado ou None."""
    try:
        return func(*args, **kwargs)
    except ErroRegra as e:
        aviso(parent, "Não foi possível concluir", str(e))
    except ErroFormato as e:
        aviso(parent, "Arquivo com problemas", "\n".join(f"• {m}" for m in e.mensagens[:15]))
    except sqlite3.IntegrityError as e:
        log.warning("Integridade: %s", e)
        aviso(parent, "Dado repetido ou inválido",
              "Já existe um registro com esse código ou nome, ou faltou um campo obrigatório.")
    except Exception:
        log.exception("Erro inesperado em %s", getattr(func, "__name__", func))
        erro(parent, "Algo deu errado",
             "Aconteceu um erro inesperado. Nada foi perdido: a operação foi desfeita.\n"
             "Os detalhes estão no arquivo de log (Configurações → Abrir pasta de logs).")
    return None


def aviso(parent, titulo: str, texto: str) -> None:
    QMessageBox.warning(parent, titulo, texto)


def erro(parent, titulo: str, texto: str) -> None:
    QMessageBox.critical(parent, titulo, texto)


def info(parent, titulo: str, texto: str) -> None:
    QMessageBox.information(parent, titulo, texto)


def confirmar(parent, titulo: str, texto: str, botao_sim: str = "Sim", perigoso: bool = False) -> bool:
    caixa = QMessageBox(parent)
    caixa.setIcon(QMessageBox.Warning if perigoso else QMessageBox.Question)
    caixa.setWindowTitle(titulo)
    caixa.setText(texto)
    sim = caixa.addButton(botao_sim, QMessageBox.AcceptRole)
    nao = caixa.addButton("Cancelar", QMessageBox.RejectRole)
    caixa.setDefaultButton(nao)
    caixa.exec()
    return caixa.clickedButton() is sim


def rotulo(texto: str = "", papel: str | None = None, quebra: bool = False) -> QLabel:
    l = QLabel(texto)
    if papel:
        l.setProperty("papel", papel)
    l.setWordWrap(quebra)
    return l


def botao(texto: str, papel: str | None = None, dica: str | None = None, ao_clicar=None) -> QPushButton:
    b = QPushButton(texto)
    if papel:
        b.setProperty("papel", papel)
    if dica:
        b.setToolTip(dica)
    if ao_clicar:
        b.clicked.connect(ao_clicar)
    b.setCursor(Qt.PointingHandCursor)
    return b


def fonte_mono() -> QFont:
    f = QFontDatabase.systemFont(QFontDatabase.FixedFont)
    f.setPointSize(10)
    return f


class Card(QFrame):
    """Caixa com borda arredondada e título opcional."""

    def __init__(self, titulo: str | None = None, parent=None):
        super().__init__(parent)
        self.setObjectName("card")
        self.corpo = QVBoxLayout(self)
        self.corpo.setContentsMargins(16, 14, 16, 14)
        self.corpo.setSpacing(8)
        if titulo:
            self.corpo.addWidget(rotulo(titulo, "subtitulo"))


class CartaoKpi(Card):
    def __init__(self, titulo: str, dica: str = "", parent=None):
        super().__init__(None, parent)
        self.titulo = rotulo(titulo, "suave")
        self.valor = rotulo("—", "kpi")
        self.detalhe = rotulo("", "suave", quebra=True)
        for w in (self.titulo, self.valor, self.detalhe):
            self.corpo.addWidget(w)
        if dica:
            self.setToolTip(dica)

    def definir(self, valor: str, detalhe: str = "") -> None:
        self.valor.setText(valor)
        self.detalhe.setText(detalhe)
        self.detalhe.setVisible(bool(detalhe))


class EstadoVazio(QWidget):
    """Mensagem que orienta o que fazer quando ainda não há dados."""

    def __init__(self, titulo: str, texto: str, acoes: list[tuple[str, object]], parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.addStretch(1)
        card = Card()
        card.setMaximumWidth(560)
        card.corpo.addWidget(rotulo(titulo, "titulo", quebra=True))
        card.corpo.addWidget(rotulo(texto, "suave", quebra=True))
        linha = QHBoxLayout()
        for i, (txt, fn) in enumerate(acoes):
            linha.addWidget(botao(txt, "primario" if i == 0 else None, ao_clicar=fn))
        linha.addStretch(1)
        card.corpo.addLayout(linha)
        h = QHBoxLayout()
        h.addStretch(1)
        h.addWidget(card)
        h.addStretch(1)
        lay.addLayout(h)
        lay.addStretch(2)


class TelaBase(QWidget):
    """Toda tela tem ``atualizar()``; só recarrega quando está visível (abre rápido)."""

    titulo_tela = ""

    def __init__(self, ctx: Contexto, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self._suja = True
        ctx.dados_mudaram.connect(self._marcar_suja)

    def _marcar_suja(self):
        self._suja = True
        if self.isVisible():
            self.recarregar()

    def showEvent(self, ev):
        super().showEvent(ev)
        if self._suja:
            self.recarregar()

    def recarregar(self):
        self._suja = False
        executar(self, self.atualizar)

    def atualizar(self):  # pragma: no cover - sobrescrito
        pass
