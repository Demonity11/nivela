"""Contexto para o tutor e plano do dia.

contexto(): bloco curto (no máximo ~40 linhas) para colar no início de uma conversa nova com o tutor,
sem precisar do histórico antigo. plano_do_dia(): sugestão pelas regras (revisões vencidas primeiro,
depois maior prioridade), dentro do piso de horas; o tutor só confirma ou ajusta.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from ..repo import concursos as rc
from ..repo import config as rcfg
from ..tempo import br, de_iso
from . import painel

C_PREFERENCIAS = "tutor_preferencias"
MAX_LINHAS = 40


def _intervalos(nums: list[int]) -> str:
    """[1, 2, 3, 4, 7, 8, 10] → '1-4,7-8,10'."""
    nums = sorted(set(nums))
    partes, i = [], 0
    while i < len(nums):
        j = i
        while j + 1 < len(nums) and nums[j + 1] == nums[j] + 1:
            j += 1
        partes.append(str(nums[i]) if i == j else f"{nums[i]}-{nums[j]}" if j > i + 1 else
                      f"{nums[i]},{nums[j]}")
        i = j + 1
    return ",".join(partes)


def _banco(conn, cid: int) -> list[str]:
    """'LP1: 2006 1,2,6,7 · 2009 1,2,4,5' por assunto. Se todas as provas são da mesma banca, só o ano."""
    linhas = conn.execute(
        "SELECT COALESCE(a.codigo, '?') AS cod, p.descricao AS prova, q.numero FROM questao_usada q "
        "JOIN prova p ON p.id = q.prova_id LEFT JOIN assunto a ON a.id = q.assunto_id "
        "WHERE p.concurso_id = ? ORDER BY a.ordem, a.codigo, p.descricao, q.numero", (cid,)).fetchall()
    if not linhas:
        return []
    bancas = {r["prova"].split()[0] for r in linhas if r["prova"].split()}
    curto = (lambda d: " ".join(d.split()[1:]) or d) if len(bancas) == 1 else (lambda d: d)
    por: dict[str, dict[str, list[int]]] = {}
    for r in linhas:
        por.setdefault(r["cod"], {}).setdefault(curto(r["prova"]), []).append(r["numero"])
    return [f"{cod}: " + " · ".join(f"{p} {_intervalos(n)}" for p, n in provas.items())
            for cod, provas in por.items()]


def _sessoes(conn, cid: int) -> list[str]:
    out = []
    for s in conn.execute("SELECT id, data FROM sessao WHERE concurso_id=? ORDER BY data DESC, id DESC LIMIT 3",
                          (cid,)).fetchall():
        q, a = conn.execute("SELECT COALESCE(SUM(questoes),0), COALESCE(SUM(acertos),0) FROM lote WHERE sessao_id=?",
                            (s["id"],)).fetchone()
        subiu = [f"{r[0]} {r[1]}→{r[2]}" for r in conn.execute(
            "SELECT a.codigo, h.antes, h.depois FROM historico_nivel h JOIN assunto a ON a.id = h.assunto_id "
            "WHERE h.sessao_id=? AND h.depois <> h.antes ORDER BY a.ordem", (s["id"],))]
        pct = f" ({a / q:.0%})" if q else ""
        out.append(f"{br(s['data'])}: {q} questões, {a} acertos{pct}" + (f"; níveis: {', '.join(subiu)}" if subiu
                                                                        else ""))
    return out


def contexto(conn, concurso_id: int, hoje: date) -> str:
    c = rc.obter(conn, concurso_id)
    mapa = painel.mapa_de_niveis(conn, concurso_id)
    assuntos = [a for d in mapa for a in d.assuntos]
    L = ["=== CONTEXTO NIVELA ===", f"Concurso: {c['nome']}"]
    linha = []
    if c["data_prova"]:
        dias = (de_iso(c["data_prova"]) - hoje).days
        linha.append(f"prova {br(c['data_prova'])} ({dias} dias)")
    if c["meta_nota"] is not None:
        linha.append(f"meta {c['meta_nota']:g}/{c['total_questoes'] or '?'}")
    piso = rcfg.ler_float(conn, "horas_planejadas")
    if piso:
        linha.append(f"piso {piso:g} h/dia")
    if linha:
        L.append(" · ".join(linha).capitalize())
    L.append(f"Hoje: {br(hoje.isoformat())}")
    L.append("Níveis: " + " ".join(f"{a.codigo}={a.nivel}" for a in assuntos))
    vencidas = painel.fila_de_revisao(mapa, hoje)
    L.append("Revisões vencidas: " + (", ".join(
        f"{i.codigo}" + (f" (+{i.dias_atraso}d)" if i.atrasado else "") for i in vencidas) or "nenhuma"))
    prox = sorted((a.proxima_revisao, a.codigo) for a in assuntos
                  if a.proxima_revisao and hoje < a.proxima_revisao <= hoje + timedelta(days=3))
    L.append("Próximos 3 dias: " + (", ".join(f"{cod} {d:%d/%m}" for d, cod in prox) or "nenhuma"))
    erros = conn.execute(
        "SELECT a.codigo, e.regra FROM erro e LEFT JOIN assunto a ON a.id = e.assunto_id WHERE e.concurso_id=? "
        "AND e.recorrente=1 AND e.excluido_em IS NULL AND e.resolvido_em IS NULL GROUP BY a.codigo, e.regra "
        "ORDER BY MAX(e.data) DESC LIMIT 8", (concurso_id,)).fetchall()
    if erros:
        L.append("Erros recorrentes:")
        L += [f"- {r[0] or '?'}: {r[1]}" for r in erros]
    from . import simulados as sag
    L += sag.linhas_contexto(conn, concurso_id, hoje)
    sess = _sessoes(conn, concurso_id)
    if sess:
        L.append("Últimas sessões:")
        L += [f"- {s}" for s in sess]
    banco = _banco(conn, concurso_id)
    if banco:
        L.append("Questões do banco já usadas:")
        L += [f"- {b}" for b in banco]
    teorias = [r[0] for r in conn.execute("SELECT codigo FROM teoria WHERE concurso_id=? ORDER BY data, id",
                                          (concurso_id,))]
    if teorias:
        L.append("Teorias já entregues: " + ", ".join(teorias))
    pref = (rcfg.ler(conn, C_PREFERENCIAS) or "").strip()
    reservado = (len(pref.splitlines()) + 2) if pref else 1
    if len(L) > MAX_LINHAS - reservado:          # corta o que menos importa (banco é o mais longo)
        L = L[:MAX_LINHAS - reservado - 1] + ["(… lista cortada para caber; peça o resto se precisar)"]
    if pref:
        L.append("Preferências do tutor:")
        L += [p.rstrip() for p in pref.splitlines() if p.strip()]
    L.append("=== FIM ===")
    return "\n".join(L)


# --- plano do dia ------------------------------------------------------------------------

@dataclass
class ItemPlano:
    tipo: str            # "simulado", "revisão" ou "estudo"
    codigo: str
    nome: str
    motivo: str
    minutos: int


def plano_do_dia(conn, concurso_id: int, hoje: date, piso_horas: float | None = None) -> tuple[list[ItemPlano], str]:
    """Revisões vencidas primeiro; depois maior prioridade = (meta − nível) × questões estimadas.

    Cada item ocupa um bloco de foco do Pomodoro (padrão 25 min + 5 de pausa) até o piso de horas.
    Devolve (itens, texto para copiar e mandar ao tutor).
    """
    piso = piso_horas if piso_horas is not None else (rcfg.ler_float(conn, "horas_planejadas") or 4.0)
    foco = rcfg.ler_int(conn, "pomodoro_foco") or 25
    pausa = rcfg.ler_int(conn, "pomodoro_pausa") or 5
    from . import simulados as sag
    itens: list[ItemPlano] = []
    minutos_livres = piso * 60
    for s in sag.do_dia(conn, concurso_id, hoje):      # no dia do simulado, ele é o bloco principal
        hora = f", às {s.hora}" if s.hora else ""
        itens.append(ItemPlano("simulado", s.tipo, f"{s.questoes} questões",
                               f"{s.duracao_min // 60}h{s.duracao_min % 60:02d}{hora}", s.duracao_min))
        minutos_livres -= s.duracao_min
    blocos = len(itens) + max(0, int(minutos_livres // (foco + pausa)))
    mapa = painel.mapa_de_niveis(conn, concurso_id)
    for r in painel.fila_de_revisao(mapa, hoje):
        if len(itens) >= blocos:
            break
        atraso = f", atrasada {r.dias_atraso} dia(s)" if r.atrasado else ""
        itens.append(ItemPlano("revisão", r.codigo, r.nome or "", f"nível {r.nivel}{atraso}", foco))
    ja = {i.codigo for i in itens}
    for p in painel.proximos_a_estudar(conn, concurso_id, hoje, mapa, limite=500):
        if len(itens) >= blocos:
            break
        if p.codigo in ja:
            continue
        itens.append(ItemPlano("estudo", p.codigo, p.nome or "",
                               f"nível {p.nivel}/{p.meta}, prioridade {p.valor:.1f}".replace(".", ","), foco))
    total = sum(i.minutos for i in itens)
    linhas = [f"plano hoje ({br(hoje.isoformat())}, piso {piso:g} h):"]
    rot = {"simulado": "SIMULADO", "revisão": "Revisão", "estudo": "Estudar"}
    linhas += [f"{n}. {rot[i.tipo]} {i.codigo} {i.nome} ({i.motivo})" for n, i in enumerate(itens, 1)]
    linhas.append(f"Total: {total // 60}h{total % 60:02d} de foco. Confirme ou ajuste.")
    return itens, "\n".join(linhas)
