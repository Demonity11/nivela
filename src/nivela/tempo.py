"""Datas no fuso America/Sao_Paulo e formatação brasileira."""
from __future__ import annotations

from datetime import date, datetime
from zoneinfo import ZoneInfo

TZ = ZoneInfo("America/Sao_Paulo")


def agora() -> datetime:
    return datetime.now(TZ)


def hoje() -> date:
    return agora().date()


def iso(d: date | None) -> str | None:
    return d.isoformat() if d else None


def de_iso(s: str | None) -> date | None:
    if not s:
        return None
    return date.fromisoformat(s[:10])


def br(d: date | str | None) -> str:
    """2026-12-08 -> 08/12/2026."""
    if isinstance(d, str):
        d = de_iso(d)
    return d.strftime("%d/%m/%Y") if d else "—"


def carimbo() -> str:
    """Data e hora local em ISO, sem micro-segundos."""
    return agora().replace(microsecond=0).isoformat()
