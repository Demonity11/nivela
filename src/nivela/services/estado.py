"""Bloco de estado: gerar (para colar no chat) e importar (estado inicial)."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta

from ..db import transacao
from ..domain.prioridade import chave_codigo, sigla_do_codigo
from ..formats import estado as fmt
from ..repo import concursos as rc
from ..repo import config as rcfg
from ..repo import conteudo as rt
from ..repo import estudo
from ..tempo import carimbo, de_iso, iso
from . import recalculo
from .conteudo import criar_concurso, garantir_assunto, sigla_do_concurso
from .painel import fila_de_revisao, mapa_de_niveis, proximos_a_estudar


def _chave_obs(concurso_id: int) -> str:
    return f"observacoes_tutor:{concurso_id}"


def observacoes_salvas(conn, concurso_id: int) -> str:
    salvo = rcfg.ler(conn, _chave_obs(concurso_id), "")
    if salvo:
        return salvo
    ult = estudo.ultimas_sessoes(conn, concurso_id, 1)
    return (ult[0]["observacoes"] or "") if ult else ""


def salvar_observacoes(conn, concurso_id: int, texto: str) -> None:
    with transacao(conn):
        rcfg.gravar(conn, _chave_obs(concurso_id), texto.strip())


def montar(conn, concurso_id: int, hoje: date, observacoes: str | None = None) -> fmt.EstadoTutor:
    c = rc.obter(conn, concurso_id)
    mapa = mapa_de_niveis(conn, concurso_id)
    assuntos = [a for d in mapa for a in d.assuntos]
    prova = de_iso(c["data_prova"])
    sims = []
    for s in reversed(estudo.simulados(conn, concurso_id, 5)):
        por = {r["sigla"]: r["acertos"] for r in estudo.simulado_por_disciplina(conn, s["id"])
               if r["acertos"] is not None}
        sims.append(fmt.SimuladoEstado(de_iso(s["data"]), s["nota_total"], por))
    return fmt.EstadoTutor(
        nome=sigla_do_concurso(c),
        data=hoje,
        dias_restantes=(prova - hoje).days if prova else None,
        meta=c["meta_nota"], total=c["total_questoes"],
        niveis={a.codigo: a.nivel for a in assuntos},
        lidos=[a.codigo for a in assuntos if a.lido],
        ultima_revisao={a.codigo: a.ultima_revisao for a in assuntos if a.ultima_revisao},
        revisar_hoje=[i.codigo for i in fila_de_revisao(mapa, hoje)],
        erros_recorrentes=[fmt.ErroRecorrente(e["codigo"] or "?", e["regra"])
                           for e in estudo.erros_recorrentes(conn, concurso_id)],
        simulados=sims,
        foco_atual=[p.codigo for p in proximos_a_estudar(conn, concurso_id, hoje, mapa, 3)],
        observacoes=observacoes if observacoes is not None else observacoes_salvas(conn, concurso_id),
    )


def gerar_texto(conn, concurso_id: int, hoje: date, observacoes: str | None = None) -> str:
    return fmt.gerar(montar(conn, concurso_id, hoje, observacoes))


# --- importação ---------------------------------------------------------------

@dataclass
class PreviaEstado:
    estado: fmt.EstadoTutor
    concurso_id: int | None
    concurso_nome: str
    disciplinas_novas: list[str]
    assuntos_novos: list[str]
    mudancas: list[tuple[str, int, int]]  # código, nível no app, nível do bloco
    avisos: list[str] = field(default_factory=list)


def preparar_importacao(conn, texto: str, concurso_id: int | None = None) -> PreviaEstado:
    e = fmt.ler(texto)
    c = rc.obter(conn, concurso_id) if concurso_id else rc.por_nome(conn, e.nome)
    avisos = list(e.avisos)
    mapa = rt.mapa_codigos(conn, c["id"]) if c else {}
    siglas = {d["sigla"].upper() for d in rt.disciplinas(conn, c["id"])} if c else set()
    codigos = set(e.niveis) | set(e.lidos) | set(e.ultima_revisao) | {x.assunto for x in e.erros_recorrentes}
    novos = sorted((x for x in codigos if x not in mapa), key=chave_codigo)
    novas_disc = sorted({sigla_do_codigo(x) or "GERAL" for x in novos} - siglas)
    mudancas = [(cod, mapa[cod]["nivel_atual"] if cod in mapa else 0, n)
                for cod, n in sorted(e.niveis.items(), key=lambda kv: chave_codigo(kv[0]))
                if (mapa[cod]["nivel_atual"] if cod in mapa else 0) != n]
    if any(e.simulados) and any(s.posicional for s in e.simulados):
        avisos.append("Notas de simulado por disciplina sem sigla: vou seguir a ordem das disciplinas.")
    nome = c["nome"] if c else (e.nome or "Concurso importado")
    if not c:
        avisos.insert(0, f"O concurso “{nome}” será criado. Complete os dados dele depois em Concursos.")
    return PreviaEstado(e, c["id"] if c else None, nome, novas_disc, novos, mudancas, avisos)


def aplicar_importacao(conn, previa: PreviaEstado, hoje: date) -> int:
    e = previa.estado
    data = e.data or hoje
    dstr = iso(data)
    agora = carimbo()
    with transacao(conn):
        cid = previa.concurso_id
        if cid is None:
            campos = {"nome": previa.concurso_nome, "sigla": e.nome or None,
                      "meta_nota": e.meta, "total_questoes": e.total}
            if e.dias_restantes is not None:
                campos["data_prova"] = iso(data + timedelta(days=e.dias_restantes))
            cid = criar_concurso(conn, campos)
        ids: dict[str, int] = {}

        def aid(cod: str) -> int:
            if cod not in ids:
                ids[cod], _ = garantir_assunto(conn, cid, cod)
            return ids[cod]

        for cod, nivel in e.niveis.items():
            a = aid(cod)
            atual = estudo.nivel_em(conn, a)
            tem_hist = conn.execute("SELECT 1 FROM historico_nivel WHERE assunto_id=?", (a,)).fetchone()
            if atual != nivel or not tem_hist:
                estudo.inserir_historico(conn, a, None, dstr, atual, nivel,
                                         "importado do bloco de estado", "estado", None, agora)
        for cod in e.lidos:
            conn.execute("UPDATE assunto SET lido=1, lido_em=COALESCE(lido_em, ?) WHERE id=?", (dstr, aid(cod)))
        for cod, d in e.ultima_revisao.items():
            conn.execute("UPDATE assunto SET revisao_importada = MAX(COALESCE(revisao_importada, ''), ?) "
                         "WHERE id=?", (iso(d), aid(cod)))
        for er in e.erros_recorrentes:
            a = aid(er.assunto)
            if not estudo.erro_existe(conn, cid, a, er.texto):
                estudo.inserir_erro(conn, cid, a, None, dstr, None, er.texto, None, True, "estado")
        discs = rt.disciplinas(conn, cid)
        por_sigla = {d["sigla"].upper(): d["id"] for d in discs}
        for s in e.simulados:
            if estudo.simulado_existe(conn, cid, iso(s.data), s.total):
                continue
            sid = estudo.inserir_simulado(conn, cid, None, iso(s.data), "completo", s.total, "estado")
            valores = dict(s.por_disciplina)
            if not valores and s.posicional:
                valores = {d["sigla"].upper(): v for d, v in zip(discs, s.posicional)}
            for sig, v in valores.items():
                if sig.upper() in por_sigla:
                    estudo.inserir_simulado_disciplina(conn, sid, por_sigla[sig.upper()], v, None, None)
        if e.observacoes:
            rcfg.gravar(conn, _chave_obs(cid), e.observacoes)
        if e.meta is not None or e.total is not None:
            c = rc.obter(conn, cid)
            rc.atualizar(conn, cid, {"meta_nota": c["meta_nota"] if c["meta_nota"] is not None else e.meta,
                                     "total_questoes": c["total_questoes"] or e.total})
        recalculo.recalcular_concurso(conn, cid)
    return cid
