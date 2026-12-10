from datetime import date

import pytest

from nivela.formats.edital import ler_edital
from nivela.formats.sessao import ErroFormato
from nivela.repo import concursos as rc
from nivela.repo import conteudo as rt
from nivela.services import edital as sed
from nivela.services import estado as se

from conftest import EXEMPLOS

HOJE = date(2026, 12, 10)


@pytest.fixture
def texto_edital():
    return (EXEMPLOS / "edital_exemplo.txt").read_text(encoding="utf-8")


def test_ler_exemplo(texto_edital):
    e = ler_edital(texto_edital)
    assert e.concurso["data_prova"] == "2027-03-14" and e.concurso["hora_prova"] == "13:00"
    assert e.concurso["desconto_erro"] == 0
    assert [d.sigla for d in e.disciplinas] == ["LP", "MAT", "CT"] and e.total_assuntos == 7
    assert e.criterios[0] == ("Maior nota em Conhecimentos Técnicos", "CT") and e.criterios[2][1] is None
    assert e.disciplinas[0].assuntos[0].estrela is True


def test_erros_reunidos():
    txt = '{"disciplinas": [{"nome": "X", "assuntos": [{"nome": "sem código"}, {"codigo": "A1", "meta": 9}]}]}'
    with pytest.raises(ErroFormato) as e:
        ler_edital(txt)
    msgs = "\n".join(e.value.mensagens)
    assert "sigla" in msgs and "codigo" in msgs and "maior que 4" in msgs


def test_cria_concurso_novo(conn, texto_edital):
    p = sed.preparar(conn, texto_edital)
    assert p.concurso_id is None and len(p.assuntos_novos) == 7 and p.nomes_novos == 7
    cid = sed.aplicar(conn, p)
    c = rc.obter(conn, cid)
    assert c["banca"] == "Banca Exemplo" and c["total_questoes"] == 60
    a = rt.mapa_codigos(conn, cid)
    assert a["MAT2"]["nome"] == "Porcentagem" and a["MAT2"]["estrela"] == 1 and a["CT1"]["questoes_estimadas"] == 4
    assert [d["sigla"] for d in rt.disciplinas(conn, cid)] == ["LP", "MAT", "CT"]
    crit = conn.execute("SELECT descricao, disciplina_id FROM criterio_desempate ORDER BY ordem").fetchall()
    assert len(crit) == 3 and crit[0][1] is not None and crit[2][1] is None
    assert rc.disciplinas_desempate(conn, cid)[0] == rt.disciplina_por_sigla(conn, cid, "CT")["id"]
    # reimportar o mesmo edital não muda nada
    p2 = sed.preparar(conn, texto_edital)
    assert not p2.campos and not p2.assuntos_novos and not p2.assuntos_alterados and not p2.disciplinas_alteradas


def test_completa_concurso_vindo_do_estado_sem_mexer_em_niveis(conn, texto_estado):
    cid = se.aplicar_importacao(conn, se.preparar_importacao(conn, texto_estado), HOJE)
    niveis_antes = {k: r["nivel_atual"] for k, r in rt.mapa_codigos(conn, cid).items()}
    txt = """=== EDITAL TUTOR v1 ===
    {"concurso": {"nome": "IBGE Recenseador 2027", "sigla": "IBGE", "banca": "Cesgranrio"},
     "disciplinas": [
       {"sigla": "CT", "nome": "Conhecimentos Técnicos", "questoes": 30,
        "assuntos": [{"codigo": "CT2", "nome": "Censo"}, {"codigo": "CT1", "nome": "O IBGE"},
                     {"codigo": "CT16", "nome": "Assunto novo"}]},
       {"sigla": "LP", "nome": "Língua Portuguesa", "questoes": 15}
     ]}
    === FIM ==="""
    p = sed.preparar(conn, txt)
    assert p.concurso_id == cid  # achou pela sigla
    assert ("nome", "IBGE", "IBGE Recenseador 2027") in p.campos
    assert p.assuntos_novos == ["CT16"] and set(p.assuntos_alterados) == {"CT1", "CT2"}
    sed.aplicar(conn, p)
    a = rt.mapa_codigos(conn, cid)
    assert a["CT1"]["nome"] == "O IBGE" and a["CT16"]["nome"] == "Assunto novo"
    assert {k: a[k]["nivel_atual"] for k in niveis_antes} == niveis_antes
    ordem_ct = [r["codigo"] for r in rt.assuntos(conn, cid) if r["disc_sigla"] == "CT"]
    assert ordem_ct[:3] == ["CT2", "CT1", "CT16"] and len(ordem_ct) == 9  # os demais vão para o fim
    assert [d["sigla"] for d in rt.disciplinas(conn, cid)] == ["CT", "LP", "MAT"]
    assert rc.obter(conn, cid)["nome"] == "IBGE Recenseador 2027"
