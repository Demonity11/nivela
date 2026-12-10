"""Campos de formulário que aceitam 'vazio' (None)."""
from __future__ import annotations

from datetime import date

from PySide6.QtCore import QDate, QTime
from PySide6.QtWidgets import QCheckBox, QDateEdit, QDoubleSpinBox, QHBoxLayout, QSpinBox, QTimeEdit, QWidget

from ...tempo import hoje


class CampoData(QWidget):
    def __init__(self, texto_check: str = "definida", parent=None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.check = QCheckBox(texto_check)
        self.edit = QDateEdit()
        self.edit.setCalendarPopup(True)
        self.edit.setDisplayFormat("dd/MM/yyyy")
        self.edit.setDate(_qdate(hoje()))
        self.edit.setEnabled(False)
        self.check.toggled.connect(self.edit.setEnabled)
        lay.addWidget(self.check)
        lay.addWidget(self.edit, 1)

    def definir(self, iso: str | None) -> None:
        self.check.setChecked(bool(iso))
        if iso:
            self.edit.setDate(_qdate(date.fromisoformat(iso[:10])))

    def valor(self) -> str | None:
        if not self.check.isChecked():
            return None
        d = self.edit.date()
        return date(d.year(), d.month(), d.day()).isoformat()


class CampoHora(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.check = QCheckBox("definido")
        self.edit = QTimeEdit()
        self.edit.setDisplayFormat("HH:mm")
        self.edit.setTime(QTime(13, 0))
        self.edit.setEnabled(False)
        self.check.toggled.connect(self.edit.setEnabled)
        lay.addWidget(self.check)
        lay.addWidget(self.edit, 1)

    def definir(self, texto: str | None) -> None:
        self.check.setChecked(bool(texto))
        if texto:
            t = QTime.fromString(texto[:5], "HH:mm")
            if t.isValid():
                self.edit.setTime(t)

    def valor(self) -> str | None:
        return self.edit.time().toString("HH:mm") if self.check.isChecked() else None


class NumeroOpcional(QDoubleSpinBox):
    """Número que pode ficar vazio: o valor mínimo aparece como o texto especial."""

    def __init__(self, maximo: float = 9999, casas: int = 1, texto_vazio: str = "—", parent=None):
        super().__init__(parent)
        self.setDecimals(casas)
        self.setRange(-1, maximo)
        self.setSpecialValueText(texto_vazio)
        self.setValue(-1)

    def definir(self, v) -> None:
        self.setValue(-1 if v is None else float(v))

    def valor(self) -> float | None:
        return None if self.value() < 0 else self.value()


class InteiroOpcional(QSpinBox):
    def __init__(self, maximo: int = 9999, texto_vazio: str = "—", parent=None):
        super().__init__(parent)
        self.setRange(-1, maximo)
        self.setSpecialValueText(texto_vazio)
        self.setValue(-1)

    def definir(self, v) -> None:
        self.setValue(-1 if v is None else int(v))

    def valor(self) -> int | None:
        return None if self.value() < 0 else self.value()


def _qdate(d: date) -> QDate:
    return QDate(d.year, d.month, d.day)
