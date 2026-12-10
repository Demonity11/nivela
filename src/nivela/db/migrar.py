from __future__ import annotations

import logging
import sqlite3

from .migrations import MIGRACOES

log = logging.getLogger(__name__)


def versao_atual(conn: sqlite3.Connection) -> int:
    conn.execute(
        "CREATE TABLE IF NOT EXISTS schema_version ("
        " versao INTEGER PRIMARY KEY, aplicada_em TEXT NOT NULL DEFAULT (datetime('now')))"
    )
    row = conn.execute("SELECT MAX(versao) FROM schema_version").fetchone()
    return row[0] or 0


def versao_mais_nova() -> int:
    return max(v for v, _ in MIGRACOES)


def migrar(conn: sqlite3.Connection) -> int:
    """Aplica as migrações pendentes, cada uma na sua transação. Devolve a versão final."""
    atual = versao_atual(conn)
    if atual > versao_mais_nova():
        raise RuntimeError(
            f"O banco está na versão {atual}, mais nova que este app ({versao_mais_nova()}). "
            "Atualize o Nivela."
        )
    for versao, sql in sorted(MIGRACOES):
        if versao <= atual:
            continue
        log.info("Aplicando migração %s", versao)
        conn.execute("BEGIN")
        try:
            for comando in _dividir(sql):
                conn.execute(comando)
            conn.execute("INSERT INTO schema_version(versao) VALUES (?)", (versao,))
        except BaseException:
            conn.execute("ROLLBACK")
            raise
        conn.execute("COMMIT")
        atual = versao
    return atual


def _dividir(sql: str) -> list[str]:
    """Divide o script em comandos completos (executescript faria COMMIT implícito)."""
    comandos, buf = [], ""
    for linha in sql.splitlines(keepends=True):
        buf += linha
        if sqlite3.complete_statement(buf):
            if buf.strip():
                comandos.append(buf)
            buf = ""
    if buf.strip():
        comandos.append(buf)
    return comandos
