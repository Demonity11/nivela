"""Dados do dashboard: mapa de níveis, fila de revisão, prioridade, progresso."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta

from ..domain.plano import fase_do_plano, sequencia_dias
from ..domain.prioridade import (ItemPrioridade, distribuir_questoes, meta_do_assunto,
                                 ordenar_prioridade, progresso_geral)
from ..domain.revisao import ItemFila, montar_fila
from ..repo import concursos as rc
from ..repo import conteudo as rt
from ..repo import estudo
from ..tempo import de_iso, iso


@dataclass
class AssuntoMapa:
    id: int
    codigo: str
    nome: str
    nivel: int
    meta: int
    estrela: bool
    lido: bool
    questoes_estimadas: float
    ultima_revisao: date | None
    proxima_revisao: date | None
    foco: bool = False


@dataclass
class DisciplinaMapa:
    id: int
    sigla: str
    nome: str
    cor: str
    n_questoes: int
    assuntos: list[AssuntoMapa] = field(default_factory=list)


@dataclass
class DadosPainel:
    concurso: object
    dias_restantes: int | None
    fase: str
    progresso: float
    sequencia: int
    horas_semana: float
    mapa: list[DisciplinaMapa]
    fila: list[ItemFila]
    proximos: list[ItemPrioridade]
    contagem_niveis: dict[int, int]
    divergencias: list


def mapa_de_niveis(conn, concurso_id: int) -> list[DisciplinaMapa]:
    discs = {d["id"]: DisciplinaMapa(d["id"], d["sigla"], d["nome"], d["cor"] or "#888888", d["n_questoes"])
             for d in rt.disciplinas(conn, concurso_id)}
    linhas = rt.assuntos(conn, concurso_id)
    por_disc: dict[int, list] = {}
    for a in linhas:
        por_disc.setdefault(a["disciplina_id"], []).append(a)
    for did, lista in por_disc.items():
        est = distribuir_questoes([(a["id"], bool(a["estrela"]), a["questoes_estimadas"]) for a in lista],
                                  discs[did].n_questoes)
        for a in lista:
            discs[did].assuntos.append(AssuntoMapa(
                id=a["id"], codigo=a["codigo"], nome=a["nome"], nivel=a["nivel_atual"],
                meta=meta_do_assunto(a["meta_nivel"], bool(a["estrela"])), estrela=bool(a["estrela"]),
                lido=bool(a["lido"]), questoes_estimadas=est[a["id"]],
                ultima_revisao=de_iso(a["ultima_revisao"]), proxima_revisao=de_iso(a["proxima_revisao"])))
    return list(discs.values())


def itens_prioridade(mapa: list[DisciplinaMapa]) -> list[ItemPrioridade]:
    return [ItemPrioridade(a.id, a.codigo, a.nome, d.id, a.nivel, a.meta, a.questoes_estimadas,
                           a.ultima_revisao, a.estrela)
            for d in mapa for a in d.assuntos]


def proximos_a_estudar(conn, concurso_id: int, hoje: date, mapa=None, limite: int = 8) -> list[ItemPrioridade]:
    mapa = mapa if mapa is not None else mapa_de_niveis(conn, concurso_id)
    return ordenar_prioridade(itens_prioridade(mapa), hoje, rc.disciplinas_desempate(conn, concurso_id))[:limite]


def fila_de_revisao(mapa: list[DisciplinaMapa], hoje: date) -> list[ItemFila]:
    return montar_fila([(a.id, a.codigo, a.nome, a.nivel, a.proxima_revisao)
                        for d in mapa for a in d.assuntos], hoje)


def dados_painel(conn, concurso_id: int, hoje: date, n_foco: int = 3) -> DadosPainel:
    c = rc.obter(conn, concurso_id)
    mapa = mapa_de_niveis(conn, concurso_id)
    proximos = proximos_a_estudar(conn, concurso_id, hoje, mapa)
    foco = {p.assunto_id for p in proximos[:n_foco]}
    todos = [a for d in mapa for a in d.assuntos]
    for a in todos:
        a.foco = a.id in foco
    prova = de_iso(c["data_prova"])
    dias = (prova - hoje).days if prova else None
    contagem = {n: 0 for n in range(5)}
    for a in todos:
        contagem[a.nivel] = contagem.get(a.nivel, 0) + 1
    seg = hoje - timedelta(days=hoje.weekday())
    datas = {de_iso(d) for d in estudo.datas_estudadas(conn, concurso_id)}
    return DadosPainel(
        concurso=c, dias_restantes=dias,
        fase=fase_do_plano(dias, contagem.get(0, 0)),
        progresso=progresso_geral([(a.nivel, a.meta, a.questoes_estimadas) for a in todos]),
        sequencia=sequencia_dias(datas, hoje),
        horas_semana=estudo.horas_entre(conn, concurso_id, iso(seg), iso(hoje)),
        mapa=mapa, fila=fila_de_revisao(mapa, hoje), proximos=proximos,
        contagem_niveis=contagem, divergencias=estudo.divergencias_recentes(conn, concurso_id, 10),
    )
