from pathlib import Path

import pytest

from nivela.db import abrir, migrar

EXEMPLOS = Path(__file__).resolve().parent.parent / "exemplos"


@pytest.fixture
def conn():
    c = abrir(":memory:")
    migrar(c)
    yield c
    c.close()


@pytest.fixture
def texto_sessao() -> str:
    return (EXEMPLOS / "sessao_2026-12-08.txt").read_text(encoding="utf-8")


@pytest.fixture
def texto_estado() -> str:
    return (EXEMPLOS / "estado_ibge.txt").read_text(encoding="utf-8")
