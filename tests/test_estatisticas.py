import json
from datetime import date

import pytest

from nivela.services import conteudo as sc
from nivela.services import estatisticas as est
from nivela.services import importar_sessao as si


def sess(ident, data, lotes):
    return json.dumps({"versao": 1, "id_sessao": ident, "concurso": "T", "data": data, "lotes": lotes})


@pytest.fixture
def cid(conn):
    c = sc.criar_concurso(conn, {"nome": "T"})
    si.aplicar(conn, si.preparar(conn, sess("t-1", "2026-12-07", [
        {"tipo": "lote", "assuntos": ["LP1"], "questoes": 10, "acertos": 8, "acertos_duvida": 2,
         "origem": {"reais": 10}},
        # misto com todas as respostas: dividido exatamente
        {"tipo": "misto", "assuntos": ["CT1", "CT2"], "questoes": 3, "acertos": 2, "respostas": [
            {"n": 1, "assunto": "CT1", "resposta": "A", "gabarito": "A", "confianca": "chute"},
            {"n": 2, "assunto": "CT1", "resposta": "B", "gabarito": "C"},
            {"n": 3, "assunto": "CT2", "resposta": "D", "gabarito": "D"}]},
    ])))
    si.aplicar(conn, si.preparar(conn, sess("t-2", "2026-12-09", [
        # misto sem respostas: dividido em partes iguais (aproximado)
        {"tipo": "misto", "assuntos": ["CT1", "CT2"], "questoes": 4, "acertos": 2, "origem": {"geradas": 4}},
    ])))
    return c


def test_geral_e_por_assunto(conn, cid):
    e = est.calcular(conn, cid)
    assert (e.geral.questoes, e.geral.acertos) == (17, 12)
    assert e.reais == 10 and e.geradas == 4 and e.lotes == 3 and e.dias == 2
    a = {l.chave: l for l in e.por_assunto}
    assert (a["LP1"].questoes, a["LP1"].acertos, a["LP1"].pct_firme) == (10, 8, 0.6)
    assert (a["CT1"].questoes, a["CT1"].acertos, a["CT1"].chute) == (2 + 2, 1 + 1, 1)
    assert a["CT1"].aproximado and not a["LP1"].aproximado
    assert a["CT2"].ultima == date(2026, 12, 9)
    assert sum(l.questoes for l in e.por_assunto) == e.geral.questoes  # nada contado duas vezes


def test_por_disciplina_e_periodo(conn, cid):
    e = est.calcular(conn, cid)
    d = {l.chave: l for l in e.por_disciplina}
    assert d["LP"].questoes == 10 and d["CT"].questoes == 7 and d["CT"].pct == pytest.approx(4 / 7)
    recente = est.calcular(conn, cid, date(2026, 12, 8))
    assert recente.geral.questoes == 4 and [l.chave for l in recente.por_assunto] == ["CT1", "CT2"]


def test_sem_dados(conn):
    c = sc.criar_concurso(conn, {"nome": "Vazio"})
    e = est.calcular(conn, c)
    assert e.geral.questoes == 0 and e.geral.pct is None and e.por_assunto == []


def test_tipo_origem_semana_erros_peso(conn, cid):
    from nivela.repo import conteudo as rt
    rt.atualizar_disciplina(conn, rt.disciplina_por_sigla(conn, cid, "CT")["id"], {"n_questoes": 30})
    rt.atualizar_disciplina(conn, rt.disciplina_por_sigla(conn, cid, "LP")["id"], {"n_questoes": 10})
    conn.execute("INSERT INTO erro (concurso_id, assunto_id, data, tipo, regra) "
                 "SELECT ?, id, '2026-12-07', 'B', 'x' FROM assunto WHERE codigo='CT1'", (cid,))
    e = est.calcular(conn, cid)
    tipos = {l.chave: l.questoes for l in e.por_tipo}
    assert tipos == {"lote": 10, "misto": 7}
    origens = {l.chave: l.questoes for l in e.por_origem}
    assert origens == {"reais": 10, "geradas": 4, "sem_info": 3}
    assert [l.chave for l in e.por_semana] == ["2026-12-07"] and e.por_semana[0].questoes == 17
    assert e.erros_por_tipo == {"CT": {"B": 1}}
    assert e.peso_na_prova["CT"] == 0.75 and e.volume("CT") == pytest.approx(7 / 17)
