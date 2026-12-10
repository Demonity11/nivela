"""Temas claro e escuro, com opção de seguir o Windows. A troca vale na hora."""
from __future__ import annotations

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QColor, QGuiApplication, QPalette
from PySide6.QtWidgets import QApplication

CLARO = {
    "fundo": "#F4F6FA", "superficie": "#FFFFFF", "superficie2": "#EEF1F6", "borda": "#D9DEE7",
    "texto": "#1F2430", "texto_suave": "#5B6475", "primaria": "#2563EB", "primaria_texto": "#FFFFFF",
    "perigo": "#DC2626", "sucesso": "#15803D", "aviso": "#B45309", "selecao": "#DBE6FD",
    "lateral": "#1E2533", "lateral_texto": "#C9D1E0", "lateral_sel": "#2F3A50",
}
ESCURO = {
    "fundo": "#14171E", "superficie": "#1C2029", "superficie2": "#252A35", "borda": "#333A48",
    "texto": "#E6E9EF", "texto_suave": "#9AA3B5", "primaria": "#5B8DEF", "primaria_texto": "#0B1020",
    "perigo": "#F87171", "sucesso": "#4ADE80", "aviso": "#FBBF24", "selecao": "#2A3756",
    "lateral": "#0F1217", "lateral_texto": "#B8C1D3", "lateral_sel": "#232B3B",
}

# Cores de nível 0–4, escolhidas para contraste com texto escuro (claro) e claro (escuro).
NIVEL_CLARO = {0: "#D5DAE3", 1: "#F6A5A5", 2: "#FCD38A", 3: "#97DDAF", 4: "#8FC1F5"}
NIVEL_ESCURO = {0: "#3A4150", 1: "#8E3B3B", 2: "#8A6516", 3: "#2F7A4B", 4: "#2C5F96"}
TEXTO_NIVEL_CLARO = "#1F2430"
TEXTO_NIVEL_ESCURO = "#F2F4F8"

MODOS = {"sistema": "Seguir o Windows", "claro": "Claro", "escuro": "Escuro"}


class GerenciadorTema(QObject):
    mudou = Signal()

    def __init__(self, modo: str = "sistema"):
        super().__init__()
        self._modo = modo if modo in MODOS else "sistema"
        hints = QGuiApplication.styleHints()
        if hasattr(hints, "colorSchemeChanged"):  # Qt 6.5+
            hints.colorSchemeChanged.connect(self._sistema_mudou)

    @property
    def modo(self) -> str:
        return self._modo

    def definir_modo(self, modo: str) -> None:
        self._modo = modo
        self.aplicar()

    def escuro(self) -> bool:
        if self._modo == "escuro":
            return True
        if self._modo == "claro":
            return False
        hints = QGuiApplication.styleHints()
        if hasattr(hints, "colorScheme"):
            return hints.colorScheme() == Qt.ColorScheme.Dark
        return False

    @property
    def cores(self) -> dict:
        return ESCURO if self.escuro() else CLARO

    @property
    def cores_nivel(self) -> dict:
        return NIVEL_ESCURO if self.escuro() else NIVEL_CLARO

    @property
    def texto_nivel(self) -> str:
        return TEXTO_NIVEL_ESCURO if self.escuro() else TEXTO_NIVEL_CLARO

    def _sistema_mudou(self, *_):
        if self._modo == "sistema":
            self.aplicar()

    def aplicar(self) -> None:
        app = QApplication.instance()
        c = self.cores
        pal = QPalette()
        pal.setColor(QPalette.Window, QColor(c["fundo"]))
        pal.setColor(QPalette.WindowText, QColor(c["texto"]))
        pal.setColor(QPalette.Base, QColor(c["superficie"]))
        pal.setColor(QPalette.AlternateBase, QColor(c["superficie2"]))
        pal.setColor(QPalette.Text, QColor(c["texto"]))
        pal.setColor(QPalette.Button, QColor(c["superficie2"]))
        pal.setColor(QPalette.ButtonText, QColor(c["texto"]))
        pal.setColor(QPalette.Highlight, QColor(c["primaria"]))
        pal.setColor(QPalette.HighlightedText, QColor(c["primaria_texto"]))
        pal.setColor(QPalette.ToolTipBase, QColor(c["superficie"]))
        pal.setColor(QPalette.ToolTipText, QColor(c["texto"]))
        pal.setColor(QPalette.PlaceholderText, QColor(c["texto_suave"]))
        pal.setColor(QPalette.Link, QColor(c["primaria"]))
        pal.setColor(QPalette.Disabled, QPalette.Text, QColor(c["texto_suave"]))
        pal.setColor(QPalette.Disabled, QPalette.ButtonText, QColor(c["texto_suave"]))
        app.setPalette(pal)
        app.setStyleSheet(qss(c))
        self.mudou.emit()


def qss(c: dict) -> str:
    return f"""
    QWidget {{ font-size: 10pt; }}
    QMainWindow, QStackedWidget > QWidget {{ background: {c['fundo']}; }}
    QToolTip {{ background: {c['superficie']}; color: {c['texto']}; border: 1px solid {c['borda']};
                padding: 6px; }}

    #lateral {{ background: {c['lateral']}; border: none; }}
    #lateral QListWidget {{ background: transparent; border: none; color: {c['lateral_texto']};
                            outline: 0; font-size: 10.5pt; }}
    #lateral QListWidget::item {{ padding: 10px 14px; border-radius: 8px; margin: 2px 8px; }}
    #lateral QListWidget::item:selected {{ background: {c['lateral_sel']}; color: #FFFFFF; }}
    #lateral QListWidget::item:hover:!selected {{ background: {c['lateral_sel']}; }}
    #marca {{ color: #FFFFFF; font-size: 16pt; font-weight: 700; padding: 18px 16px 0px 16px; }}
    #submarca {{ color: {c['lateral_texto']}; font-size: 8.5pt; padding: 0px 16px 12px 16px; }}

    #barraTopo {{ background: {c['superficie']}; border-bottom: 1px solid {c['borda']}; }}

    QFrame#card {{ background: {c['superficie']}; border: 1px solid {c['borda']}; border-radius: 12px; }}
    QLabel[papel="titulo"] {{ font-size: 17pt; font-weight: 600; }}
    QLabel[papel="subtitulo"] {{ font-size: 12pt; font-weight: 600; }}
    QLabel[papel="suave"] {{ color: {c['texto_suave']}; }}
    QLabel[papel="kpi"] {{ font-size: 20pt; font-weight: 600; }}
    QLabel[papel="erro"] {{ color: {c['perigo']}; }}
    QLabel[papel="aviso"] {{ color: {c['aviso']}; }}

    QPushButton {{ background: {c['superficie2']}; border: 1px solid {c['borda']}; border-radius: 8px;
                   padding: 7px 14px; color: {c['texto']}; }}
    QPushButton:hover {{ border-color: {c['primaria']}; }}
    QPushButton:disabled {{ color: {c['texto_suave']}; }}
    QPushButton[papel="primario"] {{ background: {c['primaria']}; color: {c['primaria_texto']};
                                     border: none; font-weight: 600; }}
    QPushButton[papel="perigo"] {{ color: {c['perigo']}; }}

    QLineEdit, QPlainTextEdit, QTextEdit, QTextBrowser, QSpinBox, QDoubleSpinBox, QDateEdit, QTimeEdit,
    QComboBox {{ background: {c['superficie']}; border: 1px solid {c['borda']}; border-radius: 6px;
                 padding: 5px; color: {c['texto']}; selection-background-color: {c['primaria']}; }}
    QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {{ min-height: 20px; }}
    QLineEdit:focus, QPlainTextEdit:focus, QSpinBox:focus, QComboBox:focus {{ border-color: {c['primaria']}; }}

    QTreeWidget, QTableWidget, QListWidget {{ background: {c['superficie']}; border: 1px solid {c['borda']};
        border-radius: 8px; alternate-background-color: {c['superficie2']}; }}
    QTreeWidget::item, QTableWidget::item {{ padding: 4px; }}
    QTreeWidget::item:selected, QTableWidget::item:selected, QListWidget::item:selected {{
        background: {c['selecao']}; color: {c['texto']}; }}
    QHeaderView::section {{ background: {c['superficie2']}; color: {c['texto_suave']}; border: none;
        border-bottom: 1px solid {c['borda']}; padding: 6px; font-weight: 600; }}

    QTabWidget::pane {{ border: 1px solid {c['borda']}; border-radius: 8px; top: -1px;
                        background: {c['superficie']}; }}
    QTabBar::tab {{ padding: 8px 16px; border: none; color: {c['texto_suave']}; }}
    QTabBar::tab:selected {{ color: {c['texto']}; border-bottom: 2px solid {c['primaria']}; }}

    QScrollArea {{ border: none; background: transparent; }}
    QCheckBox {{ spacing: 6px; }}
    """
