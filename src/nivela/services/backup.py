"""Backups automáticos (cópia do banco) e manuais (JSON)."""
from __future__ import annotations

import logging
import sqlite3
from pathlib import Path

from ..formats import backup as fmt
from ..repo import config as rcfg
from ..tempo import agora, carimbo

log = logging.getLogger(__name__)
PREFIXO = "nivela-"


def backup_automatico(conn: sqlite3.Connection, pasta: Path, motivo: str = "auto") -> Path:
    """Copia o banco inteiro (API de backup do SQLite, segura com o app aberto)."""
    pasta.mkdir(parents=True, exist_ok=True)
    nome = f"{PREFIXO}{agora().strftime('%Y%m%d-%H%M%S')}-{motivo}.db"
    destino = pasta / nome
    alvo = sqlite3.connect(str(destino))
    try:
        conn.backup(alvo)
    finally:
        alvo.close()
    limpar_antigos(pasta, rcfg.ler_int(conn, "backups_manter") or 10)
    log.info("Backup criado: %s", destino)
    return destino


def limpar_antigos(pasta: Path, manter: int) -> list[Path]:
    arquivos = sorted(pasta.glob(f"{PREFIXO}*.db"), key=lambda p: p.name, reverse=True)
    removidos = []
    for p in arquivos[manter:]:
        try:
            p.unlink()
            removidos.append(p)
        except OSError:
            log.warning("Não consegui apagar o backup antigo %s", p)
    return removidos


def exportar_json(conn, caminho: Path) -> None:
    caminho.write_text(fmt.exportar(conn, carimbo()), encoding="utf-8")


def restaurar_json(conn, caminho: Path, pasta_backups: Path) -> dict[str, int]:
    """Antes de restaurar, guarda uma cópia do estado atual (para poder voltar)."""
    texto = caminho.read_text(encoding="utf-8-sig")
    backup_automatico(conn, pasta_backups, "antes-restaurar")
    return fmt.restaurar(conn, texto)


def restaurar_arquivo_db(conn, origem: Path, pasta_backups: Path) -> None:
    """Restaura um backup automático (.db) sobre o banco aberto."""
    backup_automatico(conn, pasta_backups, "antes-restaurar")
    fonte = sqlite3.connect(str(origem))
    try:
        fonte.backup(conn)
    finally:
        fonte.close()
