"""Agenda de simulados: situação, sugestão pelas fases, ligação com o resultado, contexto e plano do dia."""
from __future__ import annotations

from datetime import date

from nivela.services import conteudo as sco
from nivela.services import contexto_tutor as ct
from nivela.services import importacao_multipla as im
from nivela.services import simulados as sag

HOJE = date(2026, 12, 21)


def _concurso(conn):
    cid = sco.criar_concurso(conn, {"nome": "IBGE Recenseador 2027", "sigla": "IBGE", "data_prova": "2027-01-31"})
    for i, (sig, nome) in enumerate((("LP", "Português"), ("MAT", "Matemática"), ("CT", "Conhecimentos"))):
        conn.execute("INSERT INTO disciplina (concurso_id, sigla, nome, ordem) VALUES (?,?,?,?)", (cid, sig, nome, i))
    conn.commit()
    return cid


def _sessao(texto):
    return f"=== SESSAO TUTOR v2 ===\n{texto}\n=== FIM ==="


def test_sugestao_pelas_fases_do_ibge(conn):
    cid = _concurso(conn)
    fases = sag.fases_padrao(conn, cid, HOJE)
    assert (fases[0].inicio, fases[0].fim) == (HOJE, date(2027, 1, 17))
    assert (fases[1].inicio, fases[1].fim) == (date(2027, 1, 18), date(2027, 1, 29))
    itens = sag.sugerir(conn, cid, fases, HOJE)
    assert [(d.isoformat(), t) for d, t, _ in itens] == [
        ("2026-12-26", "curto"), ("2027-01-02", "curto"), ("2027-01-09", "curto"), ("2027-01-16", "curto"),
        ("2027-01-20", "curto"), ("2027-01-23", "completo"), ("2027-01-27", "curto")]
    assert all(h == "13:00" for _, _, h in itens)
    sag.salvar_sugestao(conn, cid, itens)
    assert sag.sugerir(conn, cid, fases, HOJE) == []          # não repete dias já agendados


def test_situacao_ligacao_e_avulso(conn):
    cid = _concurso(conn)
    atras = sag.salvar(conn, cid, date(2026, 12, 19), "curto")
    sag.salvar(conn, cid, date(2026, 12, 26), "curto", "13:00")
    cancel = sag.salvar(conn, cid, date(2026, 12, 30), "completo")
    sag.definir_situacao(conn, cancel, "cancelado")
    assert [a.situacao for a in sag.listar(conn, cid, HOJE)] == ["atrasado", "agendado", "cancelado"]
    assert sag.proximo(conn, cid, HOJE).data == date(2026, 12, 26)

    s = _sessao("data: 2026-12-22\nS curto | total=24/30 LP=6/8 MAT=7/7 CT=11/15 | tempo=95")
    lote = im.previa(conn, s, cid)
    assert any("marca como feito o agendado para 2026-12-19" in a for a in lote.itens[0].previa.avisos)
    im.gravar(conn, s, cid)
    sits = {a.id: a for a in sag.listar(conn, cid, HOJE)}
    assert sits[atras].situacao == "feito" and sits[atras].resultado.startswith("24/30 · LP 6/8")

    # completo sem agendado parecido: fica avulso; reimportar a sessão desfaz a ligação sozinho
    im.gravar(conn, _sessao("data: 2026-12-22\nS completo | total=50/60"), cid)
    assert conn.execute("SELECT COUNT(*) FROM simulado").fetchone()[0] == 1   # mesma sessão (id do dia) substituída
    assert {a.id: a.situacao for a in sag.listar(conn, cid, HOJE)}[atras] == "atrasado"


def test_contexto_e_plano_com_simulado(conn):
    cid = _concurso(conn)
    sag.salvar(conn, cid, date(2026, 12, 19), "curto")
    sag.salvar(conn, cid, date(2026, 12, 26), "curto", "13:00")
    sag.salvar(conn, cid, date(2027, 1, 23), "completo", "13:00")
    im.gravar(conn, _sessao("data: 2026-12-10\nid: x\nS curto | LP=6/8 MAT=7/7 CT=11/15"), cid)
    t = ct.contexto(conn, cid, HOJE)
    assert "Simulados agendados: 2026-12-26 curto 13:00 · 2027-01-23 completo 13:00" in t
    assert "Simulados atrasados: 2026-12-19 curto (não feito)" in t
    assert "- 2026-12-10 curto total=24/30 LP=6/8 MAT=7/7 CT=11/15" in t
    assert len(t.splitlines()) <= ct.MAX_LINHAS
    itens, texto = ct.plano_do_dia(conn, cid, date(2026, 12, 26), piso_horas=3)
    assert itens[0].tipo == "simulado" and itens[0].minutos == 120 and "SIMULADO curto" in texto
    assert len(itens) <= 3          # 3 h: 2 h de simulado + no máximo 2 blocos de 25+5


def test_inicio_do_celular_mostra_simulados(conn):
    from nivela.services import celular as ce
    cid = _concurso(conn)
    sag.salvar(conn, cid, date(2026, 12, 19), "curto")
    sag.salvar(conn, cid, date(2026, 12, 22), "completo", "13:00")
    i = ce.inicio(conn, cid, HOJE)
    assert "22/12" in i.simulado and "amanhã" in i.simulado and "13:00" in i.simulado
    assert i.simulados_atrasados == ["curto de 19/12 (não feito)"]
