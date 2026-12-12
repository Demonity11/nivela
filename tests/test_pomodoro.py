"""Pomodoro: cronômetro (domínio), blocos no banco e a regra das horas (o app prevalece, sem somar)."""
from __future__ import annotations

from datetime import datetime, timedelta

from nivela.db import abrir, migrar
from nivela.domain import pomodoro as pm
from nivela.repo import estudo
from nivela.repo import pomodoro as rp

T = datetime(2026, 12, 12, 9, 0)


def test_ciclo_completo_com_pausa_longa():
    c = pm.Cronometro(pm.Ajustes(foco=25, pausa=5, longa=15, ciclo=2))
    c.iniciar(T)
    assert c.fase == pm.FOCO and pm.formatar(c.restante(T)) == "25:00"
    assert c.tick(T + timedelta(minutes=10)) == []
    ev = c.tick(T + timedelta(minutes=25))
    assert isinstance(ev[0], pm.FocoConcluido) and ev[0].minutos == 25 and ev[0].completo
    assert c.fase == pm.PAUSA and c.rodando                        # a pausa começa sozinha
    assert c.tick(T + timedelta(minutes=30)) == ["pausa_concluida"]
    assert c.fase == pm.PARADO and not c.rodando                   # o foco espera o Iniciar
    c.iniciar(T + timedelta(minutes=31))
    c.tick(T + timedelta(minutes=56))
    assert c.fase == pm.LONGA and c.restante(T + timedelta(minutes=56)) == 15 * 60


def test_pausar_nao_conta_e_parcial():
    c = pm.Cronometro()
    c.iniciar(T)
    c.pausar(T + timedelta(minutes=10))
    assert c.foco_contado(T + timedelta(minutes=40)) == 600        # pausado não conta
    c.iniciar(T + timedelta(minutes=40))
    p = c.parar(T + timedelta(minutes=42))
    assert p and not p.completo and p.minutos == 12.0 and p.inicio == T
    assert c.fase == pm.PARADO
    c.iniciar(T)
    assert c.parar(T + timedelta(seconds=30)) is None              # menos de 1 minuto: nada a guardar


def test_salvar_e_retomar_pausado():
    c = pm.Cronometro()
    c.iniciar(T)
    d = c.para_dict(T + timedelta(minutes=7))
    r = pm.Cronometro.de_dict(d, pm.Ajustes())
    assert r.fase == pm.FOCO and not r.rodando and r.decorrido == 420 and r.inicio_foco == T
    assert pm.formatar_horas(95) == "1h35" and pm.formatar_horas(40) == "40 min"


def _banco():
    conn = abrir(":memory:")
    migrar(conn)
    conn.execute("INSERT INTO concurso (id, nome) VALUES (1, 'X')")
    conn.execute("INSERT INTO disciplina (id, concurso_id, sigla, nome, ordem) VALUES (1, 1, 'CT', 'Conhecimentos', 1)")
    conn.execute("INSERT INTO assunto (id, concurso_id, disciplina_id, codigo, ordem) VALUES (1, 1, 1, 'CT1', 1)")
    conn.commit()
    return conn


def test_app_prevalece_sobre_o_tutor_sem_somar():
    conn = _banco()
    conn.execute("INSERT INTO sessao (concurso_id, data, horas_estudadas) VALUES (1, '2026-12-11', 5)")
    conn.execute("INSERT INTO sessao (concurso_id, data, horas_estudadas) VALUES (1, '2026-12-12', 4)")
    rp.inserir(conn, 1, T, 25, assunto_id=1)
    rp.inserir(conn, 1, T + timedelta(minutes=30), 25)
    rp.inserir(conn, 1, T + timedelta(hours=2), 10, completo=False, disciplina_id=1)
    h = rp.horas_por_dia(conn, 1)
    assert h["2026-12-11"] == 5                     # dia sem pomodoro: vale o tutor
    assert h["2026-12-12"] == 1.0                   # dia com pomodoro: 60 min do app, ignora as 4 h do tutor
    assert estudo.horas_entre(conn, 1, "2026-12-11", "2026-12-12") == 6
    assert rp.minutos_por_disciplina(conn, 1) == {"CT": 35.0, "": 25.0}
    rp.inserir(conn, 1, datetime(2026, 12, 13, 8), 25, origem="manual")
    assert "2026-12-13" in estudo.datas_estudadas(conn, 1)
    b = rp.do_dia(conn, 1, "2026-12-12")
    assert [r["codigo"] for r in b] == ["CT1", None, None] and b[2]["sigla"] == "CT"
    rp.atualizar(conn, b[1]["id"], T + timedelta(minutes=30), 20, None, 1)
    rp.apagar(conn, b[0]["id"])
    assert rp.minutos_por_dia(conn, 1)["2026-12-12"] == 30.0


def test_pausa_espera_o_clique_quando_nao_automatica():
    c = pm.Cronometro(pm.Ajustes(pausa_automatica=False))
    c.iniciar(T)
    ev = c.tick(T + timedelta(minutes=25))
    assert ev and c.fase == pm.PAUSA and not c.rodando
    assert c.tick(T + timedelta(minutes=40)) == []             # a pausa não corre sozinha
    assert c.restante(T + timedelta(minutes=40)) == 5 * 60
    c.iniciar(T + timedelta(minutes=40))                       # "Iniciar pausa"
    assert c.tick(T + timedelta(minutes=45)) == ["pausa_concluida"] and c.fase == pm.PARADO
