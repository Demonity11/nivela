"""Disciplinas e assuntos."""
from __future__ import annotations

import sqlite3

CAMPOS_DISC = ("sigla", "nome", "n_questoes", "peso", "minimo", "cor", "ordem")
CAMPOS_ASSUNTO = ("disciplina_id", "codigo", "nome", "paginas", "estrela", "meta_nivel",
                  "questoes_estimadas", "lido", "lido_em", "ordem")


def disciplinas(conn, concurso_id: int) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM disciplina WHERE concurso_id=? ORDER BY ordem, id", (concurso_id,)).fetchall()


def disciplina_por_sigla(conn, concurso_id: int, sigla: str) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT * FROM disciplina WHERE concurso_id=? AND sigla=?", (concurso_id, sigla)).fetchone()


def inserir_disciplina(conn, concurso_id: int, campos: dict) -> int:
    if "ordem" not in campos:
        campos = dict(campos, ordem=_prox_ordem(conn, "disciplina", "concurso_id", concurso_id))
    cols = [c for c in CAMPOS_DISC if c in campos]
    cur = conn.execute(
        f"INSERT INTO disciplina (concurso_id, {', '.join(cols)}) VALUES (?, {', '.join('?' for _ in cols)})",
        [concurso_id] + [campos[c] for c in cols])
    return cur.lastrowid


def atualizar_disciplina(conn, disciplina_id: int, campos: dict) -> None:
    cols = [c for c in CAMPOS_DISC if c in campos]
    if cols:
        conn.execute(f"UPDATE disciplina SET {', '.join(c + '=?' for c in cols)} WHERE id=?",
                     [campos[c] for c in cols] + [disciplina_id])


def excluir_disciplina(conn, disciplina_id: int) -> None:
    conn.execute("DELETE FROM disciplina WHERE id=?", (disciplina_id,))


def assuntos(conn, concurso_id: int) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT a.*, d.sigla AS disc_sigla, d.nome AS disc_nome, d.ordem AS disc_ordem "
        "FROM assunto a JOIN disciplina d ON d.id = a.disciplina_id "
        "WHERE a.concurso_id=? ORDER BY d.ordem, d.id, a.ordem, a.id", (concurso_id,)).fetchall()


def assunto(conn, assunto_id: int) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM assunto WHERE id=?", (assunto_id,)).fetchone()


def mapa_codigos(conn, concurso_id: int) -> dict[str, sqlite3.Row]:
    return {r["codigo"].upper(): r for r in conn.execute(
        "SELECT * FROM assunto WHERE concurso_id=?", (concurso_id,))}


def inserir_assunto(conn, concurso_id: int, campos: dict) -> int:
    if "ordem" not in campos:
        campos = dict(campos, ordem=_prox_ordem(conn, "assunto", "disciplina_id", campos["disciplina_id"]))
    cols = [c for c in CAMPOS_ASSUNTO if c in campos]
    cur = conn.execute(
        f"INSERT INTO assunto (concurso_id, {', '.join(cols)}) VALUES (?, {', '.join('?' for _ in cols)})",
        [concurso_id] + [campos[c] for c in cols])
    return cur.lastrowid


def atualizar_assunto(conn, assunto_id: int, campos: dict) -> None:
    cols = [c for c in CAMPOS_ASSUNTO if c in campos]
    if cols:
        conn.execute(f"UPDATE assunto SET {', '.join(c + '=?' for c in cols)} WHERE id=?",
                     [campos[c] for c in cols] + [assunto_id])


def excluir_assunto(conn, assunto_id: int) -> None:
    conn.execute("DELETE FROM assunto WHERE id=?", (assunto_id,))


def trocar_ordem(conn, tabela: str, id_a: int, id_b: int) -> None:
    assert tabela in ("disciplina", "assunto")
    oa = conn.execute(f"SELECT ordem FROM {tabela} WHERE id=?", (id_a,)).fetchone()[0]
    ob = conn.execute(f"SELECT ordem FROM {tabela} WHERE id=?", (id_b,)).fetchone()[0]
    if oa == ob:  # ordens iguais (dados antigos): desempata pelo id
        ob = oa + (1 if id_b > id_a else -1)
    conn.execute(f"UPDATE {tabela} SET ordem=? WHERE id=?", (ob, id_a))
    conn.execute(f"UPDATE {tabela} SET ordem=? WHERE id=?", (oa, id_b))


def _prox_ordem(conn, tabela: str, col: str, valor: int) -> int:
    r = conn.execute(f"SELECT COALESCE(MAX(ordem), -1) + 1 FROM {tabela} WHERE {col}=?", (valor,)).fetchone()
    return r[0]
