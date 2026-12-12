"""Cartões cloze: criar, importar, estudar (FSRS) e exportar para o Anki."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from ..db import transacao
from ..domain import cloze, srs
from ..formats import anki
from ..repo import concursos as rc
from ..repo import config as rcfg
from ..repo import conteudo as rt
from ..tempo import TZ, carimbo
from .conteudo import ErroRegra, garantir_assunto

ORIGENS = {"manual": "Manual", "erro": "Erro", "decoreba": "Decoreba", "importado": "Importado"}


def _agora() -> datetime:
    return datetime.now(TZ).replace(microsecond=0)


def _dt(s: str | None) -> datetime | None:
    if not s:
        return None
    d = datetime.fromisoformat(s)
    return d if d.tzinfo else d.replace(tzinfo=TZ)


def _iso(d: datetime | None) -> str | None:
    return d.isoformat() if d else None


def _origem_das_tags(tags: list[str]) -> str:
    t = {x.lower() for x in tags}
    return "erro" if "erro" in t else "decoreba" if "decoreba" in t else "importado"


# --- notas e cartões ----------------------------------------------------------

def _sincronizar_cartoes(conn, nota_id: int, texto: str) -> None:
    """Um cartão por número de lacuna: cria os que faltam e apaga os que sumiram (mantém histórico dos outros)."""
    quero = set(cloze.numeros(texto))
    tenho = {r[0] for r in conn.execute("SELECT cloze_n FROM cartao WHERE nota_id=?", (nota_id,))}
    for n in sorted(quero - tenho):
        conn.execute("INSERT INTO cartao (nota_id, cloze_n) VALUES (?, ?)", (nota_id, n))
    for n in tenho - quero:
        conn.execute("DELETE FROM cartao WHERE nota_id=? AND cloze_n=?", (nota_id, n))


def criar_nota(conn, concurso_id: int, assunto_id: int | None, texto: str, verso: str = "",
               tags: list[str] | str = "", origem: str = "manual") -> int:
    texto = (texto or "").strip()
    if not cloze.valido(texto):
        raise ErroRegra("O texto precisa de pelo menos uma lacuna, como {{c1::resposta}}.")
    tags_txt = tags if isinstance(tags, str) else " ".join(tags)
    codigo = rt.assunto(conn, assunto_id)["codigo"] if assunto_id else None
    h = cloze.chave(texto, codigo)
    if conn.execute("SELECT 1 FROM nota_cartao WHERE concurso_id=? AND hash=?", (concurso_id, h)).fetchone():
        raise ErroRegra("Já existe um cartão com esse texto nesse assunto.")
    agora = carimbo()
    with transacao(conn):
        nid = conn.execute(
            "INSERT INTO nota_cartao (concurso_id, assunto_id, texto, verso, tags, origem, hash, criado_em, "
            "atualizado_em) VALUES (?,?,?,?,?,?,?,?,?)",
            (concurso_id, assunto_id, texto, verso.strip(), tags_txt.strip(), origem, h, agora, agora)).lastrowid
        _sincronizar_cartoes(conn, nid, texto)
    return nid


def editar_nota(conn, nota_id: int, assunto_id: int | None, texto: str, verso: str, tags: str,
                origem: str | None = None) -> None:
    texto = (texto or "").strip()
    if not cloze.valido(texto):
        raise ErroRegra("O texto precisa de pelo menos uma lacuna, como {{c1::resposta}}.")
    n = conn.execute("SELECT * FROM nota_cartao WHERE id=?", (nota_id,)).fetchone()
    codigo = rt.assunto(conn, assunto_id)["codigo"] if assunto_id else None
    h = cloze.chave(texto, codigo)
    outra = conn.execute("SELECT id FROM nota_cartao WHERE concurso_id=? AND hash=? AND id!=?",
                         (n["concurso_id"], h, nota_id)).fetchone()
    if outra:
        raise ErroRegra("Já existe outro cartão com esse texto nesse assunto.")
    with transacao(conn):
        conn.execute("UPDATE nota_cartao SET assunto_id=?, texto=?, verso=?, tags=?, origem=?, hash=?, "
                     "atualizado_em=? WHERE id=?",
                     (assunto_id, texto, (verso or "").strip(), (tags or "").strip(), origem or n["origem"], h,
                      carimbo(), nota_id))
        _sincronizar_cartoes(conn, nota_id, texto)


def suspender(conn, nota_id: int, suspensa: bool = True) -> None:
    with transacao(conn):
        conn.execute("UPDATE nota_cartao SET suspensa=? WHERE id=?", (int(suspensa), nota_id))


def excluir_nota(conn, nota_id: int) -> None:
    excluir_notas(conn, [nota_id])


def excluir_notas(conn, ids) -> int:
    """Exclui as notas (com os cartões e o histórico de revisão). Devolve quantas foram excluídas."""
    ids = list(dict.fromkeys(int(i) for i in ids))
    with transacao(conn):
        for i in range(0, len(ids), 500):
            parte = ids[i:i + 500]
            conn.execute(f"DELETE FROM nota_cartao WHERE id IN ({','.join('?' * len(parte))})", parte)
    return len(ids)


def listar_notas(conn, concurso_id: int, busca: str = "", disciplina_id: int | None = None,
                 assunto_id: int | None = None) -> list[dict]:
    sql = ("SELECT n.*, a.codigo, a.nome AS assunto_nome, d.sigla, "
           " (SELECT COUNT(*) FROM cartao c WHERE c.nota_id=n.id) AS n_cartoes, "
           " (SELECT MIN(c.vence_em) FROM cartao c WHERE c.nota_id=n.id AND c.estado!='novo') AS proxima, "
           " (SELECT SUM(c.estado='novo') FROM cartao c WHERE c.nota_id=n.id) AS novos "
           "FROM nota_cartao n LEFT JOIN assunto a ON a.id=n.assunto_id "
           "LEFT JOIN disciplina d ON d.id=a.disciplina_id WHERE n.concurso_id=?")
    args: list = [concurso_id]
    if disciplina_id:
        sql += " AND a.disciplina_id=?"
        args.append(disciplina_id)
    if assunto_id:
        sql += " AND n.assunto_id=?"
        args.append(assunto_id)
    linhas = [dict(r) for r in conn.execute(sql + " ORDER BY d.ordem, a.ordem, n.id", args)]
    b = busca.strip().casefold()
    if b:
        linhas = [l for l in linhas if b in cloze.texto_puro(l["texto"]).casefold() or b in (l["tags"] or "").casefold()
                  or b in (l["codigo"] or "").casefold() or b in (l["assunto_nome"] or "").casefold()]
    return linhas


# --- estudo -------------------------------------------------------------------

@dataclass
class CartaoEstudo:
    id: int
    nota_id: int
    cloze_n: int
    texto: str
    verso_extra: str
    codigo: str | None
    assunto: str | None
    estado: srs.Estado

    @property
    def frente(self) -> str:
        return cloze.frente(self.texto, self.cloze_n)

    @property
    def resposta(self) -> str:
        return cloze.verso(self.texto, self.cloze_n)


def _estado(r) -> srs.Estado:
    return srs.Estado(r["estado"], r["estabilidade"], r["dificuldade"], r["reps"], r["lapsos"],
                      _dt(r["ultima_rev"]), _dt(r["vence_em"]))


def _filtro(concurso_id, disciplina_id, assunto_id):
    sql = " n.concurso_id=? AND n.suspensa=0"
    args: list = [concurso_id]
    if disciplina_id:
        sql += " AND a.disciplina_id=?"
        args.append(disciplina_id)
    if assunto_id:
        sql += " AND n.assunto_id=?"
        args.append(assunto_id)
    return sql, args


def novos_estudados_hoje(conn, concurso_id: int, agora: datetime | None = None) -> int:
    agora = agora or _agora()
    inicio = agora.replace(hour=0, minute=0, second=0).isoformat()
    return conn.execute(
        "SELECT COUNT(*) FROM revisao_cartao r JOIN cartao c ON c.id=r.cartao_id "
        "JOIN nota_cartao n ON n.id=c.nota_id WHERE n.concurso_id=? AND r.estado_antes='novo' AND r.momento>=?",
        (concurso_id, inicio)).fetchone()[0]


@dataclass
class Fila:
    cartoes: list[CartaoEstudo]
    novos: int
    aprendendo: int
    revisao: int


def fila_do_dia(conn, concurso_id: int, disciplina_id: int | None = None, assunto_id: int | None = None,
                agora: datetime | None = None) -> Fila:
    """Vencidos (aprendizado primeiro, depois revisões) + novos até o limite diário."""
    agora = agora or _agora()
    fim_do_dia = agora.replace(hour=23, minute=59, second=59).isoformat()
    filtro, args = _filtro(concurso_id, disciplina_id, assunto_id)
    base = ("SELECT c.*, n.texto, n.verso, a.codigo, a.nome AS assunto_nome FROM cartao c "
            "JOIN nota_cartao n ON n.id=c.nota_id LEFT JOIN assunto a ON a.id=n.assunto_id WHERE" + filtro)
    vencidos = conn.execute(base + " AND c.estado!='novo' AND c.vence_em<=? "
                            "ORDER BY c.estado='revisao', c.vence_em", args + [fim_do_dia]).fetchall()
    limite = max(rcfg.ler_int(conn, "cartoes_novos_dia") - novos_estudados_hoje(conn, concurso_id, agora), 0)
    novos = conn.execute(base + " AND c.estado='novo' ORDER BY n.id, c.cloze_n LIMIT ?",
                         args + [limite]).fetchall() if limite else []
    # aprendendo que vence mais tarde hoje entra no fim; o resto já está em ordem
    cartoes = [CartaoEstudo(r["id"], r["nota_id"], r["cloze_n"], r["texto"], r["verso"], r["codigo"],
                            r["assunto_nome"], _estado(r)) for r in list(vencidos) + list(novos)]
    return Fila(cartoes, sum(1 for c in cartoes if c.estado.estado == "novo"),
                sum(1 for c in cartoes if c.estado.estado in ("aprendendo", "reaprendendo")),
                sum(1 for c in cartoes if c.estado.estado == "revisao"))


def proximo(fila: Fila, agora: datetime | None = None) -> CartaoEstudo | None:
    """Próximo cartão para mostrar agora: aprendizado vencido > revisão > novo > aprendizado de hoje."""
    agora = agora or _agora()
    prontos = [c for c in fila.cartoes if c.estado.estado == "novo" or (c.estado.vence_em and c.estado.vence_em <= agora)]
    return prontos[0] if prontos else (fila.cartoes[0] if fila.cartoes else None)


def chave_cartao(conn, cartao_id: int) -> str:
    """Identidade do cartão igual em todos os aparelhos: hash da nota + número da lacuna."""
    r = conn.execute("SELECT n.hash, c.cloze_n FROM cartao c JOIN nota_cartao n ON n.id=c.nota_id WHERE c.id=?",
                     (cartao_id,)).fetchone()
    return f"{r[0]}:{r[1]}"


def cartao_pela_chave(conn, chave: str) -> int | None:
    h, _, n = chave.rpartition(":")
    r = conn.execute("SELECT c.id FROM cartao c JOIN nota_cartao n ON n.id=c.nota_id WHERE n.hash=? AND c.cloze_n=?",
                     (h, int(n) if n.isdigit() else -1)).fetchone()
    return r[0] if r else None


def _gravar_estado(conn, cartao_id: int, e: srs.Estado) -> None:
    conn.execute("UPDATE cartao SET estado=?, vence_em=?, estabilidade=?, dificuldade=?, reps=?, lapsos=?, "
                 "ultima_rev=? WHERE id=?",
                 (e.estado, _iso(e.vence_em), e.estabilidade, e.dificuldade, e.reps, e.lapsos, _iso(e.ultima_rev),
                  cartao_id))


def avaliar(conn, cartao_id: int, nota: int, agora: datetime | None = None) -> srs.Estado:
    """Avalia o cartão e registra o evento para a sincronização."""
    import json
    import uuid

    from ..repo import config as rcfg_
    agora = agora or _agora()
    r = conn.execute("SELECT * FROM cartao WHERE id=?", (cartao_id,)).fetchone()
    antes = _estado(r)
    depois = srs.avaliar(antes, nota, agora)
    intervalo = (depois.vence_em - agora).total_seconds() / 86400
    uid = uuid.uuid4().hex
    with transacao(conn):
        _gravar_estado(conn, cartao_id, depois)
        conn.execute("INSERT INTO revisao_cartao (cartao_id, momento, avaliacao, estado_antes, intervalo_dias, "
                     "estabilidade, dificuldade, uid, dispositivo) VALUES (?,?,?,?,?,?,?,?,?)",
                     (cartao_id, _iso(agora), nota, antes.estado, intervalo, depois.estabilidade,
                      depois.dificuldade, uid, rcfg_.ler(conn, "sync_dispositivo", "")))
        conn.execute("INSERT INTO evento_local (uid, tipo, dados, momento) VALUES (?,?,?,?)",
                     (uid, "revisao_cartao", json.dumps({"cartao": chave_cartao(conn, cartao_id), "avaliacao": nota}),
                      _iso(agora)))
    return depois


def recalcular_cartao(conn, cartao_id: int) -> srs.Estado:
    """Refaz o estado do cartão reaplicando todas as revisões em ordem de horário.

    É o que torna a sincronização livre de conflitos: revisões feitas no PC e no celular,
    mesmo offline, se juntam e o resultado é o mesmo em qualquer aparelho."""
    e = srs.Estado()
    revs = conn.execute("SELECT id, momento, avaliacao FROM revisao_cartao WHERE cartao_id=?", (cartao_id,)).fetchall()
    revs = sorted(revs, key=lambda r: (_dt(r["momento"]), r["id"]))
    for r in revs:
        m = _dt(r["momento"])
        novo = srs.avaliar(e, r["avaliacao"], m)
        conn.execute("UPDATE revisao_cartao SET estado_antes=?, intervalo_dias=?, estabilidade=?, dificuldade=? "
                     "WHERE id=?", (e.estado, (novo.vence_em - m).total_seconds() / 86400, novo.estabilidade,
                                    novo.dificuldade, r["id"]))
        e = novo
    _gravar_estado(conn, cartao_id, e)
    return e


def pendentes_hoje(conn, concurso_id: int, agora: datetime | None = None) -> int:
    return len(fila_do_dia(conn, concurso_id, agora=agora).cartoes)


# --- estatísticas -----------------------------------------------------------------

@dataclass
class EstatCartoes:
    notas: int
    cartoes: int
    novos: int
    aprendendo: int
    jovens: int
    maduros: int
    suspensos: int
    retencao_30d: float | None
    revisoes_por_dia: list[tuple[str, int]]       # últimos 14 dias
    previsao: list[tuple[str, int]]               # próximos 7 dias


def estatisticas(conn, concurso_id: int, agora: datetime | None = None) -> EstatCartoes:
    agora = agora or _agora()
    linhas = conn.execute(
        "SELECT c.estado, c.vence_em, c.estabilidade, n.suspensa FROM cartao c "
        "JOIN nota_cartao n ON n.id=c.nota_id WHERE n.concurso_id=?", (concurso_id,)).fetchall()
    cont = Counter()
    for r in linhas:
        if r["suspensa"]:
            cont["suspensos"] += 1
        elif r["estado"] == "novo":
            cont["novos"] += 1
        elif r["estado"] in ("aprendendo", "reaprendendo"):
            cont["aprendendo"] += 1
        elif (r["estabilidade"] or 0) >= srs.MADURO_DIAS:
            cont["maduros"] += 1
        else:
            cont["jovens"] += 1
    desde = (agora - timedelta(days=30)).isoformat()
    revs = conn.execute(
        "SELECT r.avaliacao, r.estado_antes, substr(r.momento, 1, 10) AS dia FROM revisao_cartao r "
        "JOIN cartao c ON c.id=r.cartao_id JOIN nota_cartao n ON n.id=c.nota_id "
        "WHERE n.concurso_id=? AND r.momento>=?", (concurso_id, desde)).fetchall()
    em_revisao = [r for r in revs if r["estado_antes"] == "revisao"]
    retencao = sum(1 for r in em_revisao if r["avaliacao"] > 1) / len(em_revisao) if em_revisao else None
    por_dia = Counter(r["dia"] for r in revs)
    hoje = agora.date()
    ultimos = [((hoje - timedelta(days=i)).isoformat(), por_dia.get((hoje - timedelta(days=i)).isoformat(), 0))
               for i in range(13, -1, -1)]
    prev = Counter()
    for r in linhas:
        if not r["suspensa"] and r["estado"] != "novo" and r["vence_em"]:
            d = max(_dt(r["vence_em"]).date(), hoje)
            if (d - hoje).days < 7:
                prev[d.isoformat()] += 1
    previsao = [((hoje + timedelta(days=i)).isoformat(), prev.get((hoje + timedelta(days=i)).isoformat(), 0))
                for i in range(7)]
    n_notas = conn.execute("SELECT COUNT(*) FROM nota_cartao WHERE concurso_id=?", (concurso_id,)).fetchone()[0]
    return EstatCartoes(n_notas, len(linhas), cont["novos"], cont["aprendendo"], cont["jovens"], cont["maduros"],
                        cont["suspensos"], retencao, ultimos, previsao)


# --- importação e exportação ----------------------------------------------------

@dataclass
class PreviaCartoes:
    concurso_id: int | None
    concurso_nome: str
    novas: int
    atualizadas: int
    iguais: int
    cartoes_novos: int
    por_assunto: dict[str, int]                 # código (ou "sem assunto") -> notas
    assuntos_novos: list[str]
    avisos: list[str] = field(default_factory=list)
    _arquivo: object = None
    substituir: str | None = None       # "assuntos" | "tudo" (cabeçalho #substituir:)
    excluir_notas: int = 0              # notas que a substituição vai excluir
    excluir_cartoes: int = 0
    _excluir_ids: list = field(default_factory=list)


def _destino(conn, arq, concurso_padrao):
    nomes = [n.concurso for n in arq.notas if n.concurso]
    for nome in dict.fromkeys(nomes):
        c = rc.por_nome(conn, nome)
        if c:
            return c
    if concurso_padrao:
        return rc.obter(conn, concurso_padrao)
    return rc.ativo(conn)


def preparar_importacao(conn, texto: str, concurso_padrao: int | None = None) -> PreviaCartoes:
    arq = anki.ler_cartoes(texto)
    c = _destino(conn, arq, concurso_padrao)
    if c is None:
        raise ErroRegra("Não há concurso para receber os cartões. Importe o edital ou cadastre o concurso antes.")
    mapa = rt.mapa_codigos(conn, c["id"])
    existentes = {r["hash"]: r for r in conn.execute("SELECT * FROM nota_cartao WHERE concurso_id=?", (c["id"],))}
    novas = atualizadas = iguais = cartoes_novos = 0
    por_assunto: Counter = Counter()
    vistos = set()
    for n in arq.notas:
        h = cloze.chave(n.texto, n.codigo)
        if h in vistos:
            continue
        vistos.add(h)
        por_assunto[n.codigo or "sem assunto"] += 1
        ex = existentes.get(h)
        if ex is None:
            novas += 1
            cartoes_novos += len(cloze.numeros(n.texto))
        elif ex["verso"] != n.verso or ex["tags"] != " ".join(n.tags):
            atualizadas += 1
        else:
            iguais += 1
    assuntos_novos = sorted({n.codigo for n in arq.notas if n.codigo and n.codigo not in mapa})
    previa = PreviaCartoes(c["id"], c["nome"], novas, atualizadas, iguais, cartoes_novos, dict(por_assunto),
                           assuntos_novos, list(arq.avisos), arq, arq.substituir)
    if arq.substituir:
        alvo = _alvo_substituicao(conn, c["id"], arq, vistos)
        previa._excluir_ids = [r["id"] for r in alvo]
        previa.excluir_notas = len(alvo)
        previa.excluir_cartoes = sum(r["n"] for r in alvo)
    return previa


def _alvo_substituicao(conn, concurso_id: int, arq, hashes_do_arquivo: set) -> list:
    """Notas que a substituição exclui: as do concurso (tudo) ou as dos assuntos citados no arquivo (assuntos).

    Notas idênticas às do arquivo ficam (mesmo texto e assunto): assim não se perde o histórico delas.
    """
    sql = ("SELECT n.id, n.hash, (SELECT COUNT(*) FROM cartao c WHERE c.nota_id = n.id) AS n "
           "FROM nota_cartao n LEFT JOIN assunto a ON a.id = n.assunto_id WHERE n.concurso_id = ?")
    args: list = [concurso_id]
    if arq.substituir == "assuntos":
        codigos = sorted({n.codigo for n in arq.notas if n.codigo})
        if not codigos:
            return []
        sql += f" AND a.codigo IN ({','.join('?' * len(codigos))})"
        args += codigos
    return [r for r in conn.execute(sql, args) if r["hash"] not in hashes_do_arquivo]


def aplicar_importacao(conn, previa: PreviaCartoes, criar_assuntos: bool = True) -> int:
    """Grava os cartões. Reimportar atualiza verso e tags e mantém o histórico. Devolve notas novas."""
    cid = previa.concurso_id
    agora = carimbo()
    novas = 0
    with transacao(conn):
        ids = previa._excluir_ids
        for i in range(0, len(ids), 500):   # #substituir: tira as notas antigas antes de gravar as novas
            parte = ids[i:i + 500]
            conn.execute(f"DELETE FROM nota_cartao WHERE id IN ({','.join('?' * len(parte))})", parte)
        mapa = {k: r["id"] for k, r in rt.mapa_codigos(conn, cid).items()}
        for n in previa._arquivo.notas:
            aid = mapa.get(n.codigo) if n.codigo else None
            if n.codigo and aid is None and criar_assuntos:
                aid, _ = garantir_assunto(conn, cid, n.codigo)
                mapa[n.codigo] = aid
            h = cloze.chave(n.texto, n.codigo)
            ex = conn.execute("SELECT id FROM nota_cartao WHERE concurso_id=? AND hash=?", (cid, h)).fetchone()
            if ex:
                conn.execute("UPDATE nota_cartao SET verso=?, tags=?, assunto_id=COALESCE(?, assunto_id), "
                             "atualizado_em=? WHERE id=?", (n.verso, " ".join(n.tags), aid, agora, ex[0]))
                continue
            nid = conn.execute(
                "INSERT INTO nota_cartao (concurso_id, assunto_id, texto, verso, tags, origem, hash, criado_em, "
                "atualizado_em) VALUES (?,?,?,?,?,?,?,?,?)",
                (cid, aid, n.texto, n.verso, " ".join(n.tags), _origem_das_tags(n.tags), h, agora, agora)).lastrowid
            _sincronizar_cartoes(conn, nid, n.texto)
            novas += 1
    return novas


def exportar_anki(conn, concurso_id: int, disciplina_id: int | None = None, assunto_id: int | None = None) -> str:
    c = rc.obter(conn, concurso_id)
    nome_baralho = f"Concurso {c['nome']}"
    notas = []
    for n in listar_notas(conn, concurso_id, disciplina_id=disciplina_id, assunto_id=assunto_id):
        if n["codigo"]:
            disc = conn.execute("SELECT d.nome FROM disciplina d JOIN assunto a ON a.disciplina_id=d.id "
                                "WHERE a.id=?", (n["assunto_id"],)).fetchone()[0]
            baralho = f"{nome_baralho}::{disc}::{n['codigo']}"
        else:
            baralho = nome_baralho
        notas.append(anki.NotaArq(n["texto"], n["verso"], baralho, (n["tags"] or "").split()))
    return anki.gerar(notas)
