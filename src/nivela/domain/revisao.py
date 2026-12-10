"""Revisão espaçada das questões: níveis 1 e 2 → 5 dias; nível 3 ou 4 → 7 dias.

O nível 1 entra com 5 dias porque é assim que o tutor agenda na prática.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

INTERVALO_DIAS = {1: 5, 2: 5, 3: 7, 4: 7}


def proxima_revisao(nivel: int, ultima: date | None, agendada: date | None = None) -> date | None:
    """Data da próxima revisão.

    Se o tutor agendou uma data depois do último estudo, vale a dele.
    Nível 0 (não visto) não entra na revisão; aparece em "Próximo a estudar".
    """
    if agendada and (ultima is None or agendada > ultima):
        return agendada
    dias = INTERVALO_DIAS.get(nivel)
    if dias is None or ultima is None:
        return None
    return ultima + timedelta(days=dias)


@dataclass(frozen=True)
class ItemFila:
    assunto_id: int
    codigo: str
    nome: str
    nivel: int
    prevista: date
    dias_atraso: int  # 0 = hoje

    @property
    def atrasado(self) -> bool:
        return self.dias_atraso > 0


def montar_fila(itens: list[tuple[int, str, str, int, date | None]], hoje: date) -> list[ItemFila]:
    """itens = (assunto_id, codigo, nome, nivel, proxima_revisao). Atrasados primeiro."""
    fila = [
        ItemFila(aid, cod, nome, niv, prox, (hoje - prox).days)
        for aid, cod, nome, niv, prox in itens
        if prox is not None and prox <= hoje
    ]
    fila.sort(key=lambda i: (-i.dias_atraso, i.codigo))
    return fila
