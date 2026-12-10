"""Revisão espaçada dos cartões: FSRS-4.5 com os parâmetros padrão (sem otimizador).

Estados: novo → aprendendo → revisao; uma falha em revisão leva a reaprendendo.
Avaliações: 1 Errei, 2 Difícil, 3 Bom, 4 Fácil. Retenção desejada: 90%.

Passos curtos (minutos) para cartões novos e em (re)aprendizado; depois, intervalos em
dias calculados pela estabilidade (S) e dificuldade (D) do FSRS.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace
from datetime import datetime, timedelta

W = (0.4872, 1.4003, 3.7145, 13.8206, 5.1618, 1.2298, 0.8975, 0.031, 1.6474, 0.1367, 1.0461,
     2.1072, 0.0793, 0.3246, 1.587, 0.2272, 2.8755)
DECAY = -0.5
FACTOR = 19 / 81
RETENCAO = 0.9
INTERVALO_MAX = 36500
MADURO_DIAS = 21  # intervalo a partir do qual o cartão é "maduro"

ERREI, DIFICIL, BOM, FACIL = 1, 2, 3, 4
NOMES = {ERREI: "Errei", DIFICIL: "Difícil", BOM: "Bom", FACIL: "Fácil"}
PASSOS_NOVO = {ERREI: 1, DIFICIL: 5, BOM: 10}          # minutos
PASSOS_APRENDENDO = {ERREI: 5, DIFICIL: 10}            # minutos; Bom/Fácil formam


@dataclass(frozen=True)
class Estado:
    estado: str = "novo"
    estabilidade: float | None = None
    dificuldade: float | None = None
    reps: int = 0
    lapsos: int = 0
    ultima_rev: datetime | None = None
    vence_em: datetime | None = None


def _clamp_d(d: float) -> float:
    return min(max(d, 1.0), 10.0)


def retrievability(dias: float, s: float) -> float:
    return (1 + FACTOR * dias / s) ** DECAY


def intervalo(s: float) -> int:
    dias = s / FACTOR * (RETENCAO ** (1 / DECAY) - 1)
    return int(min(max(round(dias), 1), INTERVALO_MAX))


def _s0(g: int) -> float:
    return W[g - 1]


def _d0(g: int) -> float:
    return _clamp_d(W[4] - (g - 3) * W[5])


def _prox_d(d: float, g: int) -> float:
    d2 = d - W[6] * (g - 3)
    return _clamp_d(W[7] * _d0(4) + (1 - W[7]) * d2)


def _s_acerto(d: float, s: float, r: float, g: int) -> float:
    penal = W[15] if g == DIFICIL else 1.0
    bonus = W[16] if g == FACIL else 1.0
    return s * (math.exp(W[8]) * (11 - d) * s ** (-W[9]) * (math.exp((1 - r) * W[10]) - 1) * penal * bonus + 1)


def _s_falha(d: float, s: float, r: float) -> float:
    return W[11] * d ** (-W[12]) * ((s + 1) ** W[13] - 1) * math.exp((1 - r) * W[14])


def avaliar(e: Estado, nota: int, agora: datetime) -> Estado:
    """Novo estado do cartão depois da avaliação ``nota`` (1–4) feita ``agora``."""
    if nota not in NOMES:
        raise ValueError("avaliação deve ser 1, 2, 3 ou 4")
    base = replace(e, reps=e.reps + 1, ultima_rev=agora)

    if e.estado == "novo" or e.estabilidade is None:
        s, d = _s0(nota), _d0(nota)
        if nota in PASSOS_NOVO:
            return replace(base, estado="aprendendo", estabilidade=s, dificuldade=d,
                           vence_em=agora + timedelta(minutes=PASSOS_NOVO[nota]))
        return replace(base, estado="revisao", estabilidade=s, dificuldade=d,
                       vence_em=agora + timedelta(days=intervalo(s)))

    s, d = e.estabilidade, e.dificuldade or _d0(BOM)
    if e.estado in ("aprendendo", "reaprendendo"):
        d2 = _prox_d(d, nota)
        if nota in PASSOS_APRENDENDO:
            return replace(base, dificuldade=d2, vence_em=agora + timedelta(minutes=PASSOS_APRENDENDO[nota]))
        dias = intervalo(s) + (1 if nota == FACIL else 0)
        return replace(base, estado="revisao", dificuldade=d2, vence_em=agora + timedelta(days=dias))

    # revisão
    passados = max((agora - e.ultima_rev).total_seconds() / 86400, 0) if e.ultima_rev else 0
    r = retrievability(passados, s)
    d2 = _prox_d(d, nota)
    if nota == ERREI:
        s2 = min(_s_falha(d, s, r), s)
        return replace(base, estado="reaprendendo", estabilidade=s2, dificuldade=d2, lapsos=e.lapsos + 1,
                       vence_em=agora + timedelta(minutes=10))
    s_hard, s_good, s_easy = (_s_acerto(d, s, r, g) for g in (DIFICIL, BOM, FACIL))
    i_hard = intervalo(s_hard)
    i_good = max(intervalo(s_good), i_hard + 1)
    i_easy = max(intervalo(s_easy), i_good + 1)
    s2, dias = {DIFICIL: (s_hard, i_hard), BOM: (s_good, i_good), FACIL: (s_easy, i_easy)}[nota]
    return replace(base, estado="revisao", estabilidade=s2, dificuldade=d2, vence_em=agora + timedelta(days=dias))


def previsao(e: Estado, agora: datetime) -> dict[int, str]:
    """Texto do próximo intervalo para cada botão (ex.: {1: '1 min', 3: '3 d'})."""
    out = {}
    for nota in NOMES:
        prox = avaliar(e, nota, agora).vence_em
        seg = (prox - agora).total_seconds()
        out[nota] = (f"{round(seg / 60)} min" if seg < 3600 else f"{round(seg / 3600)} h" if seg < 86400
                     else f"{round(seg / 86400)} d" if seg < 86400 * 60 else f"{seg / 86400 / 30:.0f} m")
    return out
