"""Fase do plano e sequência de dias estudados."""
from __future__ import annotations

from datetime import date, timedelta

FASES = ("cobertura", "ciclo", "simulados", "reta final")


def fase_do_plano(dias_restantes: int | None, assuntos_nao_vistos: int) -> str:
    if dias_restantes is not None:
        if dias_restantes <= 10:
            return "reta final"
        if dias_restantes <= 30:
            return "simulados"
    return "cobertura" if assuntos_nao_vistos > 0 else "ciclo"


def sequencia_dias(datas: set[date], hoje: date) -> int:
    """Dias seguidos com estudo (dia leve conta). Se hoje ainda não teve estudo,
    a sequência que terminou ontem continua valendo."""
    d = hoje if hoje in datas else hoje - timedelta(days=1)
    n = 0
    while d in datas:
        n += 1
        d -= timedelta(days=1)
    return n
