"""Onde ficam os dados: %APPDATA%\\Nivela (ou pasta escolhida)."""
from __future__ import annotations

import json
import os
from pathlib import Path

NOME_PASTA = "Nivela"


def pasta_config() -> Path:
    """Pasta fixa onde fica o config.json (aponta para a pasta de dados)."""
    base = os.environ.get("APPDATA")
    if base:
        p = Path(base) / NOME_PASTA
    else:  # Linux/macOS, útil para desenvolver e testar
        p = Path.home() / ".local" / "share" / NOME_PASTA
    p.mkdir(parents=True, exist_ok=True)
    return p


def _arquivo_config() -> Path:
    return pasta_config() / "config.json"


def ler_config_local() -> dict:
    try:
        return json.loads(_arquivo_config().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def gravar_config_local(dados: dict) -> None:
    _arquivo_config().write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")


def pasta_dados() -> Path:
    escolhida = ler_config_local().get("pasta_dados")
    p = Path(escolhida) if escolhida else pasta_config()
    p.mkdir(parents=True, exist_ok=True)
    return p


def arquivo_banco() -> Path:
    return pasta_dados() / "nivela.db"


def pasta_backups() -> Path:
    p = pasta_dados() / "backups"
    p.mkdir(parents=True, exist_ok=True)
    return p


def pasta_logs() -> Path:
    p = pasta_config() / "logs"
    p.mkdir(parents=True, exist_ok=True)
    return p


def recurso(relativo: str) -> Path | None:
    """Arquivo empacotado junto (ícone etc.), no .exe do PyInstaller ou rodando do código."""
    import sys
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
    p = base / relativo
    return p if p.exists() else None
