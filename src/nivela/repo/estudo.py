"""Sessões, lotes, histórico de nível, revisões, erros, simulados e banco de questões."""
from __future__ import annotations

import json
import sqlite3


def sessao_por_id_externo(conn, id_externo: str) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM sessao WHERE id_externo=?", (id_externo,)).fetchone()


def assuntos_da_sessao(conn, sessao_id: int) -> set[int]:
    """Todos os assuntos afetados por uma sessão (para recalcular ao substituir)."""
    sql = """
        SELECT la.assunto_id FROM lote_assunto la JOIN lote l ON l.id=la.lote_id WHERE l.sessao_id=:s
        UNION SELECT assunto_id FROM historico_nivel WHERE sessao_id=:s
        UNION SELECT assunto_id FROM revisao_agendada WHERE sessao_id=:s
    """
    return {r[0] for r in conn.execute(sql, {"s": sessao_id})}


def inserir_sessao(conn, concurso_id: int, d: dict) -> int:
    cur = conn.execute(
        "INSERT INTO sessao (concurso_id, id_externo, data, tipo_dia, horas_planejadas, horas_estudadas,"
        " pomodoros, origem, observacoes, json_bruto, importado_em)"
        " VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (concurso_id, d.get("id_externo"), d["data"], d.get("tipo_dia", "normal"),
         d.get("horas_planejadas"), d.get("horas_estudadas"), d.get("pomodoros"),
         d.get("origem", "arquivo"), d.get("observacoes"), d.get("json_bruto"), d["importado_em"]))
    return cur.lastrowid


def excluir_sessao(conn, sessao_id: int) -> None:
    conn.execute("DELETE FROM sessao WHERE id=?", (sessao_id,))


def inserir_lote(conn, sessao_id: int, ordem: int, l) -> int:
    cur = conn.execute(
        "INSERT INTO lote (sessao_id, ordem, tipo, questoes, acertos, acertos_duvida, acertos_chute,"
        " reais, geradas, pegadinhas, provas) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (sessao_id, ordem, l.tipo, l.questoes, l.acertos, l.acertos_duvida, l.acertos_chute,
         l.reais, l.geradas, None if l.pegadinhas is None else int(l.pegadinhas),
         json.dumps(l.provas, ensure_ascii=False) if l.provas else None))
    return cur.lastrowid


def ligar_lote_assunto(conn, lote_id: int, assunto_id: int) -> None:
    conn.execute("INSERT OR IGNORE INTO lote_assunto (lote_id, assunto_id) VALUES (?,?)", (lote_id, assunto_id))


def inserir_resposta(conn, lote_id: int, r, assunto_id: int | None) -> None:
    ac = r.acertou
    conn.execute(
        "INSERT INTO resposta (lote_id, n, assunto_id, resposta, gabarito, confianca, acertou, tipo_erro)"
        " VALUES (?,?,?,?,?,?,?,?)",
        (lote_id, r.n, assunto_id, r.resposta, r.gabarito, r.confianca,
         None if ac is None else int(ac), r.tipo_erro))


def lotes_do_assunto(conn, assunto_id: int, ate_data: str | None = None,
                     excluir_sessao: int | None = None) -> list[sqlite3.Row]:
    """Lotes que incluem o assunto, em ordem cronológica, com dados da sessão."""
    sql = ("SELECT l.*, s.data AS data, s.id AS sessao_id, "
           " (SELECT COUNT(*) FROM lote_assunto x WHERE x.lote_id = l.id) AS n_assuntos "
           "FROM lote l JOIN lote_assunto la ON la.lote_id=l.id JOIN sessao s ON s.id=l.sessao_id "
           "WHERE la.assunto_id=?")
    args: list = [assunto_id]
    if ate_data:
        sql += " AND s.data <= ?"
        args.append(ate_data)
    if excluir_sessao:
        sql += " AND s.id != ?"
        args.append(excluir_sessao)
    return conn.execute(sql + " ORDER BY s.data, l.ordem, l.id", args).fetchall()


def respostas_do_lote(conn, lote_id: int) -> list[sqlite3.Row]:
    return conn.execute("SELECT * FROM resposta WHERE lote_id=? ORDER BY n", (lote_id,)).fetchall()


def ultima_data_lote(conn, assunto_id: int) -> str | None:
    r = conn.execute(
        "SELECT MAX(s.data) FROM lote_assunto la JOIN lote l ON l.id=la.lote_id "
        "JOIN sessao s ON s.id=l.sessao_id WHERE la.assunto_id=?", (assunto_id,)).fetchone()
    return r[0]


# --- histórico de nível -----------------------------------------------------

def inserir_historico(conn, assunto_id: int, sessao_id: int | None, data: str, antes: int, depois: int,
                      motivo: str | None, origem: str, divergencia: str | None, criado_em: str) -> None:
    conn.execute(
        "INSERT INTO historico_nivel (assunto_id, sessao_id, data, antes, depois, motivo, origem,"
        " divergencia, criado_em) VALUES (?,?,?,?,?,?,?,?,?)",
        (assunto_id, sessao_id, data, antes, depois, motivo, origem, divergencia, criado_em))


def nivel_em(conn, assunto_id: int, ate_data: str | None = None, excluir_sessao: int | None = None,
             estritamente_antes: bool = False) -> int:
    """Nível do assunto segundo o histórico (último registro por data e ordem de inclusão)."""
    sql = "SELECT depois FROM historico_nivel WHERE assunto_id=?"
    args: list = [assunto_id]
    if ate_data:
        sql += " AND data < ?" if estritamente_antes else " AND data <= ?"
        args.append(ate_data)
    if excluir_sessao:
        sql += " AND (sessao_id IS NULL OR sessao_id != ?)"
        args.append(excluir_sessao)
    r = conn.execute(sql + " ORDER BY data DESC, id DESC LIMIT 1", args).fetchone()
    return r[0] if r else 0


def historico_do_assunto(conn, assunto_id: int) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM historico_nivel WHERE assunto_id=? ORDER BY data, id", (assunto_id,)).fetchall()


def divergencias_recentes(conn, concurso_id: int, limite: int = 20) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT h.*, a.codigo, a.nome FROM historico_nivel h JOIN assunto a ON a.id=h.assunto_id "
        "WHERE a.concurso_id=? AND h.divergencia IS NOT NULL ORDER BY h.data DESC, h.id DESC LIMIT ?",
        (concurso_id, limite)).fetchall()


# --- revisões agendadas ------------------------------------------------------

def inserir_revisao(conn, assunto_id: int, sessao_id: int | None, data: str, origem: str = "tutor") -> None:
    conn.execute("INSERT INTO revisao_agendada (assunto_id, sessao_id, data, origem) VALUES (?,?,?,?)",
                 (assunto_id, sessao_id, data, origem))


def revisao_agendada_recente(conn, assunto_id: int) -> str | None:
    r = conn.execute(
        "SELECT r.data FROM revisao_agendada r LEFT JOIN sessao s ON s.id=r.sessao_id "
        "WHERE r.assunto_id=? ORDER BY COALESCE(s.data, r.data) DESC, r.id DESC LIMIT 1",
        (assunto_id,)).fetchone()
    return r[0] if r else None


# --- erros, simulados, banco ------------------------------------------------

def inserir_erro(conn, concurso_id: int, assunto_id: int | None, sessao_id: int | None, data: str,
                 tipo: str | None, regra: str, fonte: str | None, recorrente: bool, origem: str) -> None:
    conn.execute(
        "INSERT INTO erro (concurso_id, assunto_id, sessao_id, data, tipo, regra, fonte, recorrente, origem)"
        " VALUES (?,?,?,?,?,?,?,?,?)",
        (concurso_id, assunto_id, sessao_id, data, tipo, regra, fonte, int(recorrente), origem))


def erro_existe(conn, concurso_id: int, assunto_id: int | None, regra: str) -> bool:
    return conn.execute(
        "SELECT 1 FROM erro WHERE concurso_id=? AND assunto_id IS ? AND regra=? AND excluido_em IS NULL",
        (concurso_id, assunto_id, regra)).fetchone() is not None


def erros_recorrentes(conn, concurso_id: int) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT e.*, a.codigo FROM erro e LEFT JOIN assunto a ON a.id=e.assunto_id "
        "WHERE e.concurso_id=? AND e.recorrente=1 AND e.resolvido_em IS NULL AND e.excluido_em IS NULL "
        "ORDER BY e.data, e.id", (concurso_id,)).fetchall()


def inserir_simulado(conn, concurso_id: int, sessao_id: int | None, data: str, tipo: str,
                     nota_total: float | None, origem: str, questoes: int | None = None,
                     tempo_min: float | None = None) -> int:
    cur = conn.execute(
        "INSERT INTO simulado (concurso_id, sessao_id, data, tipo, nota_total, origem, questoes, tempo_min) "
        "VALUES (?,?,?,?,?,?,?,?)", (concurso_id, sessao_id, data, tipo, nota_total, origem, questoes, tempo_min))
    return cur.lastrowid


def inserir_simulado_disciplina(conn, simulado_id: int, disciplina_id: int, acertos, questoes, tempo) -> None:
    conn.execute(
        "INSERT OR REPLACE INTO simulado_disciplina (simulado_id, disciplina_id, acertos, questoes, tempo_min)"
        " VALUES (?,?,?,?,?)", (simulado_id, disciplina_id, acertos, questoes, tempo))


def simulado_existe(conn, concurso_id: int, data: str, nota_total) -> bool:
    return conn.execute("SELECT 1 FROM simulado WHERE concurso_id=? AND data=? AND nota_total IS ?",
                        (concurso_id, data, nota_total)).fetchone() is not None


def simulados(conn, concurso_id: int, limite: int = 5) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM simulado WHERE concurso_id=? ORDER BY data DESC, id DESC LIMIT ?",
        (concurso_id, limite)).fetchall()


def simulado_por_disciplina(conn, simulado_id: int) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT sd.*, d.sigla FROM simulado_disciplina sd JOIN disciplina d ON d.id=sd.disciplina_id "
        "WHERE sd.simulado_id=? ORDER BY d.ordem", (simulado_id,)).fetchall()


def garantir_prova(conn, concurso_id: int, descricao: str) -> int:
    r = conn.execute("SELECT id FROM prova WHERE concurso_id=? AND descricao=?",
                     (concurso_id, descricao)).fetchone()
    if r:
        return r[0]
    banca, ano, caderno = _partes_prova(descricao)
    return conn.execute(
        "INSERT INTO prova (concurso_id, descricao, banca, ano, caderno) VALUES (?,?,?,?,?)",
        (concurso_id, descricao, banca, ano, caderno)).lastrowid


def _partes_prova(desc: str) -> tuple[str | None, int | None, str | None]:
    """'Cesgranrio 2010 Branca' -> ('Cesgranrio', 2010, 'Branca')."""
    import re
    m = re.match(r"\s*(.*?)\s+((?:19|20)\d\d)\s*(.*)$", desc)
    if not m:
        return None, None, None
    return m.group(1) or None, int(m.group(2)), m.group(3) or None


def marcar_questao_usada(conn, prova_id: int, numero: int, assunto_id: int | None,
                         sessao_id: int | None, data: str) -> bool:
    cur = conn.execute(
        "INSERT OR IGNORE INTO questao_usada (prova_id, numero, assunto_id, sessao_id, data) VALUES (?,?,?,?,?)",
        (prova_id, numero, assunto_id, sessao_id, data))
    return cur.rowcount > 0


def datas_estudadas(conn, concurso_id: int) -> set[str]:
    """Dias com sessão importada ou com bloco de pomodoro (conta para a sequência)."""
    from . import pomodoro
    sessoes = {r[0] for r in conn.execute("SELECT DISTINCT data FROM sessao WHERE concurso_id=?", (concurso_id,))}
    return sessoes | pomodoro.datas(conn, concurso_id)


def horas_entre(conn, concurso_id: int, inicio: str, fim: str) -> float:
    """Horas estudadas no período: o pomodoro do app prevalece sobre as horas do tutor (ver repo/pomodoro.py)."""
    from . import pomodoro
    return pomodoro.horas_entre(conn, concurso_id, inicio, fim)


def ultimas_sessoes(conn, concurso_id: int, limite: int = 10) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT s.*, (SELECT COALESCE(SUM(questoes),0) FROM lote WHERE sessao_id=s.id) AS questoes,"
        " (SELECT COALESCE(SUM(acertos),0) FROM lote WHERE sessao_id=s.id) AS acertos "
        "FROM sessao s WHERE concurso_id=? ORDER BY data DESC, id DESC LIMIT ?",
        (concurso_id, limite)).fetchall()
