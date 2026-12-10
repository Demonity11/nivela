"""Recalcula o cache de cada assunto (nível atual, última e próxima revisão)
e transforma lotes do banco em DesempenhoLote para as regras de nível."""
from __future__ import annotations

from collections.abc import Iterable

from ..domain.niveis import DesempenhoLote
from ..domain.revisao import proxima_revisao
from ..repo import estudo
from ..tempo import de_iso, iso


def desempenho_por_assunto(
    *, sessao: str, data, tipo: str, questoes: int, acertos: int, duvida: int, chute: int,
    pegadinhas: bool | None, respostas: list[tuple[str | None, bool | None, str | None]],
    codigo: str, n_assuntos: int,
) -> DesempenhoLote:
    """Desempenho de um assunto num lote.

    Se o lote tem respostas para TODAS as questões, com assunto marcado, os números
    saem delas (lotes mistos ficam exatos). Senão, o lote inteiro conta para cada
    assunto dele (aproximação aceitável para lotes de um assunto só).
    respostas = (codigo_assunto, acertou, confianca)
    """
    completas = n_assuntos > 1 and len(respostas) == questoes and all(c and a is not None for c, a, _ in respostas)
    if completas:
        minhas = [(a, conf) for c, a, conf in respostas if c and c.upper() == codigo.upper()]
        q = len(minhas)
        ac = sum(1 for a, _ in minhas if a)
        du = sum(1 for a, conf in minhas if a and conf == "duvida")
        ch = sum(1 for a, conf in minhas if a and conf == "chute")
        return DesempenhoLote(sessao, data, tipo, q, ac, du, ch, pegadinhas)
    return DesempenhoLote(sessao, data, tipo, questoes, acertos, duvida, chute, pegadinhas)


def desempenhos_do_banco(conn, assunto_id: int, codigo: str, ate_data: str | None = None,
                         excluir_sessao: int | None = None) -> list[DesempenhoLote]:
    res = []
    for l in estudo.lotes_do_assunto(conn, assunto_id, ate_data, excluir_sessao):
        resp = []
        if l["n_assuntos"] > 1:
            for r in conn.execute(
                "SELECT a.codigo, r.acertou, r.confianca FROM resposta r "
                "LEFT JOIN assunto a ON a.id=r.assunto_id WHERE r.lote_id=?", (l["id"],)):
                resp.append((r[0], None if r[1] is None else bool(r[1]), r[2]))
        res.append(desempenho_por_assunto(
            sessao=f"db:{l['sessao_id']}", data=de_iso(l["data"]), tipo=l["tipo"],
            questoes=l["questoes"], acertos=l["acertos"], duvida=l["acertos_duvida"],
            chute=l["acertos_chute"],
            pegadinhas=None if l["pegadinhas"] is None else bool(l["pegadinhas"]),
            respostas=resp, codigo=codigo, n_assuntos=l["n_assuntos"]))
    return res


def recalcular(conn, assunto_ids: Iterable[int]) -> None:
    for aid in set(assunto_ids):
        a = conn.execute("SELECT revisao_importada FROM assunto WHERE id=?", (aid,)).fetchone()
        if a is None:
            continue
        nivel = estudo.nivel_em(conn, aid)
        # Último contato com o assunto: lote, revisão vinda do bloco de estado ou mudança de nível
        # registrada numa sessão (o tutor pode mexer no nível sem lote, ex.: questão de diagnóstico).
        hist = conn.execute("SELECT MAX(data) FROM historico_nivel WHERE assunto_id=? AND origem='sessao'",
                            (aid,)).fetchone()[0]
        datas = [d for d in (estudo.ultima_data_lote(conn, aid), a["revisao_importada"], hist) if d]
        ultima = de_iso(max(datas)) if datas else None
        agendada = de_iso(estudo.revisao_agendada_recente(conn, aid))
        prox = proxima_revisao(nivel, ultima, agendada)
        conn.execute("UPDATE assunto SET nivel_atual=?, ultima_revisao=?, proxima_revisao=? WHERE id=?",
                     (nivel, iso(ultima), iso(prox), aid))


def recalcular_concurso(conn, concurso_id: int) -> None:
    recalcular(conn, [r[0] for r in conn.execute("SELECT id FROM assunto WHERE concurso_id=?", (concurso_id,))])
