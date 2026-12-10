"""Casos de uso de concursos, disciplinas e assuntos."""
from __future__ import annotations

from ..db import transacao
from ..domain.prioridade import chave_codigo, sigla_do_codigo
from ..repo import concursos as rc
from ..repo import conteudo as rt
from ..tempo import carimbo

# Cores por disciplina: legíveis nos temas claro e escuro.
PALETA_DISCIPLINAS = ["#3B82F6", "#F59E0B", "#10B981", "#EF4444", "#8B5CF6",
                      "#EC4899", "#14B8A6", "#F97316", "#6366F1", "#84CC16"]


class ErroRegra(ValueError):
    """Erro de regra de negócio, com mensagem pronta para o usuário."""


# --- concursos ---------------------------------------------------------------

def criar_concurso(conn, campos: dict) -> int:
    nome = (campos.get("nome") or "").strip()
    if not nome:
        raise ErroRegra("Informe o nome do concurso.")
    if rc.por_nome(conn, nome) and rc.por_nome(conn, nome)["nome"].lower() == nome.lower():
        raise ErroRegra(f"Já existe um concurso chamado “{nome}”.")
    with transacao(conn):
        cid = rc.inserir(conn, dict(campos, nome=nome))
        if rc.ativo(conn) is None:
            rc.definir_ativo(conn, cid)
    return cid


def atualizar_concurso(conn, concurso_id: int, campos: dict) -> None:
    if "nome" in campos and not (campos["nome"] or "").strip():
        raise ErroRegra("O nome do concurso não pode ficar vazio.")
    with transacao(conn):
        rc.atualizar(conn, concurso_id, campos)


def ativar_concurso(conn, concurso_id: int) -> None:
    with transacao(conn):
        rc.arquivar(conn, concurso_id, None)
        rc.definir_ativo(conn, concurso_id)


def arquivar_concurso(conn, concurso_id: int, arquivar: bool = True) -> None:
    with transacao(conn):
        rc.arquivar(conn, concurso_id, carimbo() if arquivar else None)
        if arquivar and rc.ativo(conn) is None:
            outros = rc.listar(conn)
            if outros:
                rc.definir_ativo(conn, outros[0]["id"])


def excluir_concurso(conn, concurso_id: int) -> None:
    with transacao(conn):
        rc.excluir(conn, concurso_id)
        if rc.ativo(conn) is None:
            outros = rc.listar(conn)
            if outros:
                rc.definir_ativo(conn, outros[0]["id"])


def sigla_do_concurso(c) -> str:
    """Nome curto para o cabeçalho do bloco de estado."""
    if c["sigla"]:
        return c["sigla"]
    if c["orgao"]:
        return c["orgao"].split()[0]
    return c["nome"].split()[0]


# --- disciplinas e assuntos ----------------------------------------------------

def criar_disciplina(conn, concurso_id: int, campos: dict) -> int:
    sigla = (campos.get("sigla") or "").strip().upper()
    if not sigla:
        raise ErroRegra("Informe a sigla da disciplina (ex.: LP).")
    if rt.disciplina_por_sigla(conn, concurso_id, sigla):
        raise ErroRegra(f"A disciplina {sigla} já existe neste concurso.")
    campos = dict(campos, sigla=sigla, nome=(campos.get("nome") or sigla).strip())
    if not campos.get("cor"):
        n = len(rt.disciplinas(conn, concurso_id))
        campos["cor"] = PALETA_DISCIPLINAS[n % len(PALETA_DISCIPLINAS)]
    with transacao(conn):
        return rt.inserir_disciplina(conn, concurso_id, campos)


def atualizar_disciplina(conn, disciplina_id: int, campos: dict) -> None:
    if "sigla" in campos:
        campos = dict(campos, sigla=(campos["sigla"] or "").strip().upper())
        if not campos["sigla"]:
            raise ErroRegra("A sigla não pode ficar vazia.")
    with transacao(conn):
        rt.atualizar_disciplina(conn, disciplina_id, campos)


def criar_assunto(conn, concurso_id: int, campos: dict) -> int:
    codigo = (campos.get("codigo") or "").strip().upper()
    if not codigo:
        raise ErroRegra("Informe o código do assunto (ex.: CT12).")
    if codigo in rt.mapa_codigos(conn, concurso_id):
        raise ErroRegra(f"O código {codigo} já existe neste concurso.")
    if not campos.get("disciplina_id"):
        raise ErroRegra("Escolha a disciplina do assunto.")
    with transacao(conn):
        return rt.inserir_assunto(conn, concurso_id, dict(campos, codigo=codigo))


def atualizar_assunto(conn, assunto_id: int, campos: dict) -> None:
    if "codigo" in campos:
        campos = dict(campos, codigo=(campos["codigo"] or "").strip().upper())
        if not campos["codigo"]:
            raise ErroRegra("O código não pode ficar vazio.")
    with transacao(conn):
        rt.atualizar_assunto(conn, assunto_id, campos)


def garantir_assunto(conn, concurso_id: int, codigo: str) -> tuple[int, bool]:
    """Devolve (id, criado). Cria disciplina (pela sigla do código) e assunto se faltarem."""
    codigo = codigo.strip().upper()
    existente = rt.mapa_codigos(conn, concurso_id).get(codigo)
    if existente:
        return existente["id"], False
    sigla = sigla_do_codigo(codigo) or "GERAL"
    disc = rt.disciplina_por_sigla(conn, concurso_id, sigla)
    disc_id = disc["id"] if disc else criar_disciplina(conn, concurso_id, {"sigla": sigla, "nome": sigla})
    ordem = _ordem_natural(conn, disc_id, codigo)
    return rt.inserir_assunto(conn, concurso_id, {"disciplina_id": disc_id, "codigo": codigo,
                                                   "nome": "", "ordem": ordem}), True


def _ordem_natural(conn, disc_id: int, codigo: str) -> int:
    """Posição pelo número do código (CT12 depois de CT11), abrindo espaço se preciso."""
    linhas = conn.execute("SELECT id, codigo, ordem FROM assunto WHERE disciplina_id=? ORDER BY ordem, id",
                          (disc_id,)).fetchall()
    if not linhas:
        return 0
    chave = chave_codigo(codigo)
    for r in linhas:
        if chave_codigo(r["codigo"]) > chave:
            conn.execute("UPDATE assunto SET ordem = ordem + 1 WHERE disciplina_id=? AND ordem >= ?",
                         (disc_id, r["ordem"]))
            return r["ordem"]
    return linhas[-1]["ordem"] + 1


def mover(conn, tabela: str, item_id: int, para_cima: bool) -> bool:
    """Troca de lugar com o vizinho. Devolve False se já está na ponta."""
    if tabela == "disciplina":
        pai = conn.execute("SELECT concurso_id FROM disciplina WHERE id=?", (item_id,)).fetchone()[0]
        irmaos = [r[0] for r in conn.execute(
            "SELECT id FROM disciplina WHERE concurso_id=? ORDER BY ordem, id", (pai,))]
    else:
        pai = conn.execute("SELECT disciplina_id FROM assunto WHERE id=?", (item_id,)).fetchone()[0]
        irmaos = [r[0] for r in conn.execute(
            "SELECT id FROM assunto WHERE disciplina_id=? ORDER BY ordem, id", (pai,))]
    i = irmaos.index(item_id)
    j = i - 1 if para_cima else i + 1
    if not 0 <= j < len(irmaos):
        return False
    with transacao(conn):
        # normaliza as ordens antes de trocar
        for k, x in enumerate(irmaos):
            conn.execute(f"UPDATE {tabela} SET ordem=? WHERE id=?", (k, x))
        rt.trocar_ordem(conn, tabela, irmaos[i], irmaos[j])
    return True


# --- critérios de desempate e nível manual -------------------------------------

def siglas_desempate(conn, concurso_id: int) -> list[str]:
    return [r[0] for r in conn.execute(
        "SELECT d.sigla FROM criterio_desempate c JOIN disciplina d ON d.id=c.disciplina_id "
        "WHERE c.concurso_id=? ORDER BY c.ordem", (concurso_id,))]


def criterios_desempate(conn, concurso_id: int) -> list[tuple[str, str | None]]:
    """Todos os critérios, na ordem: (descrição, sigla da disciplina ou None)."""
    return [(r[0], r[1]) for r in conn.execute(
        "SELECT c.descricao, d.sigla FROM criterio_desempate c LEFT JOIN disciplina d ON d.id=c.disciplina_id "
        "WHERE c.concurso_id=? ORDER BY c.ordem, c.id", (concurso_id,))]


def definir_desempate(conn, concurso_id: int, siglas: list[str]) -> list[str]:
    """Troca os critérios 'maior nota em <disciplina>' pela lista dada, mantendo os outros critérios
    (idade, jurado…) e as posições originais. Devolve siglas desconhecidas."""
    desconhecidas = []
    novas = []
    for s in (x.strip().upper() for x in siglas if x.strip()):
        d = rt.disciplina_por_sigla(conn, concurso_id, s)
        if d is None:
            desconhecidas.append(s)
        else:
            novas.append(d)
    with transacao(conn):
        antigas = conn.execute("SELECT id, ordem, descricao, disciplina_id FROM criterio_desempate "
                               "WHERE concurso_id=? AND disciplina_id IS NOT NULL ORDER BY ordem, id",
                               (concurso_id,)).fetchall()
        desc_antiga = {r["disciplina_id"]: r["descricao"] for r in antigas}
        vagas = [r["ordem"] for r in antigas]
        maior = conn.execute("SELECT COALESCE(MAX(ordem), -1) FROM criterio_desempate WHERE concurso_id=?",
                             (concurso_id,)).fetchone()[0]
        conn.execute("DELETE FROM criterio_desempate WHERE concurso_id=? AND disciplina_id IS NOT NULL",
                     (concurso_id,))
        for i, d in enumerate(novas):
            ordem = vagas[i] if i < len(vagas) else maior + 1 + i
            conn.execute("INSERT INTO criterio_desempate (concurso_id, ordem, descricao, disciplina_id) "
                         "VALUES (?,?,?,?)", (concurso_id, ordem,
                                              desc_antiga.get(d["id"], f"Maior nota em {d['nome']}"), d["id"]))
    return desconhecidas


def definir_nivel_manual(conn, assunto_id: int, nivel: int, motivo: str, data: str) -> None:
    from . import recalculo
    from ..repo import estudo
    if not 0 <= nivel <= 4:
        raise ErroRegra("O nível vai de 0 a 4.")
    with transacao(conn):
        antes = estudo.nivel_em(conn, assunto_id)
        if antes == nivel:
            return
        estudo.inserir_historico(conn, assunto_id, None, data, antes, nivel,
                                 motivo or "ajuste manual", "manual", None, carimbo())
        recalculo.recalcular(conn, [assunto_id])
