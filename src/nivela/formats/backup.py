"""Backup completo em JSON e restauração."""
from __future__ import annotations

import json
import sqlite3

from ..db import transacao, versao_atual
from .sessao import ErroFormato

# Ordem que respeita as chaves estrangeiras (pais antes dos filhos).
ORDEM_TABELAS = [
    "concurso", "concurso_data", "disciplina", "criterio_desempate", "assunto", "material",
    "sessao", "lote", "lote_assunto", "resposta", "historico_nivel", "revisao_agendada",
    "erro", "simulado", "simulado_disciplina", "prova", "prova_questao", "questao_usada",
    "nota_cartao", "cartao", "revisao_cartao", "evento_local", "pomodoro", "teoria", "simulado_agendado", "config",
]
ASSINATURA = "Nivela"


def _tabelas(conn: sqlite3.Connection) -> list[str]:
    existentes = {r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' "
        "AND name != 'schema_version'")}
    ordem = [t for t in ORDEM_TABELAS if t in existentes]
    return ordem + sorted(existentes - set(ordem))  # tabelas de migrações futuras no fim


def exportar(conn: sqlite3.Connection, gerado_em: str) -> str:
    dados = {
        "app": ASSINATURA,
        "versao_schema": versao_atual(conn),
        "gerado_em": gerado_em,
        "tabelas": {},
    }
    for t in _tabelas(conn):
        cur = conn.execute(f'SELECT * FROM "{t}"')
        cols = [c[0] for c in cur.description]
        dados["tabelas"][t] = [dict(zip(cols, row)) for row in cur]
    return json.dumps(dados, ensure_ascii=False, indent=1)


def restaurar(conn: sqlite3.Connection, texto: str) -> dict[str, int]:
    """Substitui TODO o conteúdo do banco pelo backup. Devolve linhas por tabela."""
    try:
        dados = json.loads(texto)
    except json.JSONDecodeError as e:
        raise ErroFormato([f"Backup ilegível: {e.msg} (linha {e.lineno})."]) from None
    if not isinstance(dados, dict) or dados.get("app") != ASSINATURA:
        raise ErroFormato(["Este arquivo não é um backup do Nivela."])
    versao = dados.get("versao_schema", 0)
    if versao > versao_atual(conn):
        raise ErroFormato([f"Backup de uma versão mais nova do app (esquema {versao}). Atualize o app."])
    tabelas = dados.get("tabelas") or {}
    existentes = _tabelas(conn)
    contagem: dict[str, int] = {}
    with transacao(conn):
        for t in reversed(existentes):
            conn.execute(f'DELETE FROM "{t}"')
        for t in existentes:
            linhas = tabelas.get(t) or []
            if not linhas:
                continue
            cols_validas = {r[1] for r in conn.execute(f'PRAGMA table_info("{t}")')}
            for linha in linhas:
                cols = [c for c in linha if c in cols_validas]
                conn.execute(
                    f'INSERT INTO "{t}" ({", ".join(chr(34) + c + chr(34) for c in cols)}) '
                    f'VALUES ({", ".join("?" for _ in cols)})',
                    [linha[c] for c in cols],
                )
            contagem[t] = len(linhas)
    return contagem
