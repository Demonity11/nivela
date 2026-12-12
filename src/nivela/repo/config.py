"""Configurações guardadas no banco (chave/valor em texto)."""
from __future__ import annotations

PADROES = {
    "pomodoro_foco": "25", "pomodoro_pausa": "5", "pomodoro_longa": "15", "pomodoro_ciclo": "4",
    "pomodoro_aviso": "1", "pomodoro_pausa_auto": "1",        # som + notificação do Windows no fim do foco e da pausa
    "tema": "sistema",           # sistema | claro | escuro
    "backups_manter": "10",
    "horas_planejadas": "4",
    "dias_leves": "",             # dias da semana: "6" = domingo (0 = segunda)
    "atualizar_ao_abrir": "1",    # procurar versão nova no GitHub ao abrir
    "versao_pulada": "",
    "cartoes_novos_dia": "20",   # limite de cartões novos por dia
}


def ler(conn, chave: str, padrao: str | None = None) -> str | None:
    r = conn.execute("SELECT valor FROM config WHERE chave=?", (chave,)).fetchone()
    if r is not None:
        return r[0]
    return padrao if padrao is not None else PADROES.get(chave)


def gravar(conn, chave: str, valor: str | None) -> None:
    conn.execute("INSERT INTO config(chave, valor) VALUES (?,?) "
                 "ON CONFLICT(chave) DO UPDATE SET valor=excluded.valor", (chave, valor))


def ler_int(conn, chave: str) -> int:
    try:
        return int(ler(conn, chave) or 0)
    except ValueError:
        return int(PADROES.get(chave, "0") or 0)


def ler_float(conn, chave: str) -> float:
    try:
        return float((ler(conn, chave) or "0").replace(",", "."))
    except ValueError:
        return float(PADROES.get(chave, "0") or 0)
