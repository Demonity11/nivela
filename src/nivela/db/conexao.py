from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


def abrir(caminho: Path | str) -> sqlite3.Connection:
    """Abre o banco com chaves estrangeiras ligadas e linhas acessíveis por nome.

    ``isolation_level=None`` deixa o controle de transação explícito (ver ``transacao``).
    """
    conn = sqlite3.connect(str(caminho), isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    if str(caminho) != ":memory:":
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("PRAGMA synchronous = NORMAL")
    return conn


@contextmanager
def transacao(conn: sqlite3.Connection) -> Iterator[sqlite3.Connection]:
    """Tudo ou nada. Aninhável: a interna vira um SAVEPOINT."""
    if conn.in_transaction:
        nome = f"sp_{id(conn)}_{conn.total_changes}"
        conn.execute(f"SAVEPOINT {nome}")
        try:
            yield conn
        except BaseException:
            conn.execute(f"ROLLBACK TO {nome}")
            conn.execute(f"RELEASE {nome}")
            raise
        conn.execute(f"RELEASE {nome}")
        return
    conn.execute("BEGIN")
    try:
        yield conn
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    conn.execute("COMMIT")
