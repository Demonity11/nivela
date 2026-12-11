"""Blocos de foco do pomodoro e as horas do dia.

Regra das horas: num dia com blocos de pomodoro, valem os blocos (o app é a fonte); num dia sem
blocos, vale o `horas_estudadas` da sessão importada do tutor. Nunca se somam os dois.
"""
from __future__ import annotations

import sqlite3
from datetime import datetime

def _local(inicio: datetime) -> datetime:
    """Guarda sempre a hora local sem fuso (o app é de um aluno só, no horário de Brasília)."""
    if inicio.tzinfo is not None:
        from ..tempo import TZ
        inicio = inicio.astimezone(TZ).replace(tzinfo=None)
    return inicio.replace(microsecond=0)


_SELECT = ("SELECT p.*, d.sigla AS sigla, d.nome AS disciplina, a.codigo AS codigo, a.nome AS assunto "
           "FROM pomodoro p LEFT JOIN assunto a ON a.id = p.assunto_id "
           "LEFT JOIN disciplina d ON d.id = COALESCE(p.disciplina_id, a.disciplina_id) ")


def inserir(conn, concurso_id: int, inicio: datetime, minutos: float, completo: bool = True,
            disciplina_id: int | None = None, assunto_id: int | None = None, origem: str = "timer") -> int:
    cur = conn.execute(
        "INSERT INTO pomodoro (concurso_id, data, inicio, minutos, completo, disciplina_id, assunto_id, origem) "
        "VALUES (?,?,?,?,?,?,?,?)",
        (concurso_id, _local(inicio).date().isoformat(), _local(inicio).isoformat(), float(minutos),
         int(completo), disciplina_id, assunto_id, origem))
    conn.commit()
    return cur.lastrowid


def atualizar(conn, pomodoro_id: int, inicio: datetime, minutos: float, disciplina_id: int | None,
              assunto_id: int | None) -> None:
    conn.execute("UPDATE pomodoro SET data=?, inicio=?, minutos=?, disciplina_id=?, assunto_id=? WHERE id=?",
                 (_local(inicio).date().isoformat(), _local(inicio).isoformat(), float(minutos),
                  disciplina_id, assunto_id, pomodoro_id))
    conn.commit()


def apagar(conn, pomodoro_id: int) -> None:
    conn.execute("DELETE FROM pomodoro WHERE id=?", (pomodoro_id,))
    conn.commit()


def obter(conn, pomodoro_id: int) -> sqlite3.Row | None:
    return conn.execute(_SELECT + "WHERE p.id=?", (pomodoro_id,)).fetchone()


def do_dia(conn, concurso_id: int, data: str) -> list[sqlite3.Row]:
    return conn.execute(_SELECT + "WHERE p.concurso_id=? AND p.data=? ORDER BY p.inicio",
                        (concurso_id, data)).fetchall()


def minutos_por_dia(conn, concurso_id: int) -> dict[str, float]:
    return {r[0]: float(r[1]) for r in conn.execute(
        "SELECT data, SUM(minutos) FROM pomodoro WHERE concurso_id=? GROUP BY data", (concurso_id,))}


def horas_por_dia(conn, concurso_id: int, inicio: str | None = None, fim: str | None = None) -> dict[str, float]:
    """Horas de cada dia: pomodoro quando houver blocos naquele dia; senão, as horas da sessão do tutor."""
    horas: dict[str, float] = {}
    for data, h in conn.execute("SELECT data, SUM(horas_estudadas) FROM sessao WHERE concurso_id=? "
                                "AND horas_estudadas IS NOT NULL GROUP BY data", (concurso_id,)):
        horas[data] = float(h)
    for data, m in minutos_por_dia(conn, concurso_id).items():
        horas[data] = m / 60                       # o app prevalece, sem somar
    return {d: h for d, h in horas.items() if (inicio is None or d >= inicio) and (fim is None or d <= fim)}


def horas_entre(conn, concurso_id: int, inicio: str | None, fim: str | None) -> float:
    return sum(horas_por_dia(conn, concurso_id, inicio, fim).values())


def datas(conn, concurso_id: int) -> set[str]:
    return {r[0] for r in conn.execute("SELECT DISTINCT data FROM pomodoro WHERE concurso_id=?", (concurso_id,))}


def minutos_por_disciplina(conn, concurso_id: int, desde: str | None = None) -> dict[str, float]:
    """Minutos de foco por sigla de disciplina ('' = blocos sem disciplina escolhida)."""
    sql = ("SELECT COALESCE(d.sigla, ''), SUM(p.minutos) FROM pomodoro p "
           "LEFT JOIN assunto a ON a.id = p.assunto_id "
           "LEFT JOIN disciplina d ON d.id = COALESCE(p.disciplina_id, a.disciplina_id) "
           "WHERE p.concurso_id=?" + (" AND p.data >= ?" if desde else "") + " GROUP BY 1")
    return {r[0]: float(r[1]) for r in conn.execute(sql, (concurso_id, desde) if desde else (concurso_id,))}
