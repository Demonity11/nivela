"""Prioridade do que estudar e progresso geral."""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

META_PADRAO, META_ESTRELA = 3, 4
PESO_ESTRELA = 2.0


def meta_do_assunto(meta_nivel: int | None, estrela: bool) -> int:
    if meta_nivel is not None:
        return meta_nivel
    return META_ESTRELA if estrela else META_PADRAO


def distribuir_questoes(
    assuntos: list[tuple[int, bool, float | None]], total_disciplina: float
) -> dict[int, float]:
    """Questões estimadas por assunto.

    assuntos = (id, estrela, valor_informado). Valores informados são mantidos;
    o que sobra das questões da disciplina é dividido entre os demais, com ★ valendo 2.
    """
    res: dict[int, float] = {}
    if total_disciplina <= 0:
        # Disciplina ainda sem nº de questões: usa pesos (1; ★ = 2) para a
        # prioridade continuar funcionando até o edital ser completado.
        return {aid: float(v) if v is not None else (PESO_ESTRELA if est else 1.0)
                for aid, est, v in assuntos}
    informado = sum(v for _, _, v in assuntos if v is not None)
    livres = [(aid, est) for aid, est, v in assuntos if v is None]
    sobra = max(total_disciplina - informado, 0.0)
    pesos = sum(PESO_ESTRELA if est else 1.0 for _, est in livres)
    for aid, est, v in assuntos:
        if v is not None:
            res[aid] = float(v)
        else:
            res[aid] = sobra * (PESO_ESTRELA if est else 1.0) / pesos if pesos else 0.0
    return res


def prioridade(meta: int, nivel: int, questoes_estimadas: float) -> float:
    return max(meta - nivel, 0) * questoes_estimadas


@dataclass(frozen=True)
class ItemPrioridade:
    assunto_id: int
    codigo: str
    nome: str
    disciplina_id: int
    nivel: int
    meta: int
    questoes_estimadas: float
    ultima_revisao: date | None
    estrela: bool = False

    @property
    def valor(self) -> float:
        return prioridade(self.meta, self.nivel, self.questoes_estimadas)


def ordenar_prioridade(
    itens: list[ItemPrioridade], hoje: date, disciplinas_desempate: list[int] | None = None
) -> list[ItemPrioridade]:
    """Maior prioridade primeiro. Só entram assuntos abaixo da meta.

    Empate: disciplina citada nos critérios de desempate do concurso vence (na ordem
    dos critérios); depois, o assunto há mais tempo sem revisão (nunca revisado = primeiro).
    """
    ordem_desempate = {d: i for i, d in enumerate(disciplinas_desempate or [])}

    def chave(it: ItemPrioridade):
        dias = (hoje - it.ultima_revisao).days if it.ultima_revisao else 10**6
        return (
            -round(it.valor, 6),
            ordem_desempate.get(it.disciplina_id, len(ordem_desempate)),
            -dias,
            chave_codigo(it.codigo),
        )

    return sorted((i for i in itens if i.valor > 0), key=chave)


def progresso_geral(itens: list[tuple[int, int, float]]) -> float:
    """itens = (nivel, meta, questoes_estimadas). Média ponderada de min(nível/meta, 1)."""
    if not itens:
        return 0.0
    peso_total = sum(q for _, _, q in itens)
    if peso_total <= 0:
        itens = [(n, m, 1.0) for n, m, _ in itens]
        peso_total = float(len(itens))
    soma = sum(min(n / m, 1.0) * q if m > 0 else q for n, m, q in itens)
    return soma / peso_total


_RE_CODIGO = re.compile(r"^([^\d]*)(\d*)(.*)$")


def chave_codigo(codigo: str) -> tuple:
    """Ordenação natural: LP2 antes de LP10."""
    m = _RE_CODIGO.match(codigo or "")
    pre, num, resto = m.groups() if m else (codigo, "", "")
    return (pre.upper(), int(num) if num else -1, resto)


def sigla_do_codigo(codigo: str) -> str | None:
    """LP1 → LP; CT12 → CT. None se o código não tiver o formato letras+números."""
    m = re.match(r"^([A-Za-zÀ-ÿ]+)\d+[A-Za-z]?$", codigo.strip())
    return m.group(1).upper() if m else None
