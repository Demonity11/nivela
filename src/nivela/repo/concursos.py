"""Acesso a dados de concursos."""
from __future__ import annotations

import sqlite3

CAMPOS = (
    "nome", "sigla", "orgao", "cargo", "banca", "escolaridade", "data_prova", "hora_prova",
    "duracao_min", "total_questoes", "alternativas", "nota_minima", "meta_nota", "desconto_erro",
    "link_edital", "status", "observacoes",
)
STATUS = ("estudando", "inscrito", "prova_feita", "resultado", "arquivado")


def listar(conn: sqlite3.Connection, incluir_arquivados: bool = False) -> list[sqlite3.Row]:
    sql = "SELECT * FROM concurso"
    if not incluir_arquivados:
        sql += " WHERE arquivado_em IS NULL"
    return conn.execute(sql + " ORDER BY ativo DESC, nome").fetchall()


def obter(conn, concurso_id: int) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM concurso WHERE id=?", (concurso_id,)).fetchone()


def por_nome(conn, nome: str) -> sqlite3.Row | None:
    """Procura por nome exato ou sigla (sem diferenciar maiúsculas)."""
    nome = (nome or "").strip()
    if not nome:
        return None
    r = conn.execute(
        "SELECT * FROM concurso WHERE nome = ? COLLATE NOCASE OR sigla = ? COLLATE NOCASE "
        "ORDER BY arquivado_em IS NOT NULL, ativo DESC LIMIT 1",
        (nome, nome),
    ).fetchone()
    if r is None:
        # "IBGE Recenseador 2027" encontra o concurso de sigla "IBGE"
        primeira = nome.split()[0]
        r = conn.execute(
            "SELECT * FROM concurso WHERE sigla = ? COLLATE NOCASE "
            "ORDER BY arquivado_em IS NOT NULL, ativo DESC LIMIT 1", (primeira,)).fetchone()
    return r


def ativo(conn) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT * FROM concurso WHERE ativo=1 AND arquivado_em IS NULL LIMIT 1").fetchone()


def inserir(conn, campos: dict) -> int:
    cols = [c for c in CAMPOS if c in campos]
    cur = conn.execute(
        f"INSERT INTO concurso ({', '.join(cols)}) VALUES ({', '.join('?' for _ in cols)})",
        [campos[c] for c in cols],
    )
    return cur.lastrowid


def atualizar(conn, concurso_id: int, campos: dict) -> None:
    cols = [c for c in CAMPOS if c in campos]
    if cols:
        conn.execute(
            f"UPDATE concurso SET {', '.join(c + '=?' for c in cols)} WHERE id=?",
            [campos[c] for c in cols] + [concurso_id],
        )


def definir_ativo(conn, concurso_id: int) -> None:
    conn.execute("UPDATE concurso SET ativo = (id = ?)", (concurso_id,))


def arquivar(conn, concurso_id: int, quando: str | None) -> None:
    conn.execute(
        "UPDATE concurso SET arquivado_em=?, ativo=CASE WHEN ? IS NULL THEN ativo ELSE 0 END WHERE id=?",
        (quando, quando, concurso_id))


def excluir(conn, concurso_id: int) -> None:
    conn.execute("DELETE FROM concurso WHERE id=?", (concurso_id,))


def disciplinas_desempate(conn, concurso_id: int) -> list[int]:
    return [r[0] for r in conn.execute(
        "SELECT disciplina_id FROM criterio_desempate WHERE concurso_id=? AND disciplina_id IS NOT NULL "
        "ORDER BY ordem", (concurso_id,))]
