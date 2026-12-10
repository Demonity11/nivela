"""Fixture real: arquivo que o tutor gerou em 10/12 (1 edital, 3 sessões e 1 bloco de estado no fim)."""
from datetime import date

import pytest

from nivela.formats.estado import ler as ler_estado
from nivela.repo import concursos as rc
from nivela.repo import conteudo as rt
from nivela.services import conteudo as sc
from nivela.services import estado as se
from nivela.services import importacao_multipla as im

from conftest import EXEMPLOS

HOJE = date(2026, 12, 10)
NOME = "IBGE Recenseador 2027"


@pytest.fixture
def arquivo():
    return (EXEMPLOS / "importar_tudo_ibge_2026-12-10.txt").read_text(encoding="utf-8")


def bloco_estado(texto):
    return next(b for t, b in im.separar(texto) if t == "estado")


def conferir_tudo(conn, cid, arquivo):
    c = rc.obter(conn, cid)
    assert c["nome"] == NOME and c["sigla"] == "IBGE" and c["banca"] == "Cesgranrio"
    assert (c["nota_minima"], c["duracao_min"], c["alternativas"], c["hora_prova"]) == (18, 240, 5, "13:00")
    assert c["data_prova"] == "2027-01-31" and c["total_questoes"] == 60 and c["meta_nota"] == 48
    assert "Censo Agropecuário" in c["observacoes"]
    crit = conn.execute("SELECT descricao FROM criterio_desempate WHERE concurso_id=? ORDER BY ordem",
                        (cid,)).fetchall()
    assert len(crit) == 5 and crit[0][0].startswith("Idade")
    assert sc.siglas_desempate(conn, cid) == ["CT", "MAT"]
    assert conn.execute("SELECT COUNT(*) FROM concurso_data WHERE concurso_id=?", (cid,)).fetchone()[0] >= 3
    discs = rt.disciplinas(conn, cid)
    assert len(discs) == 3 and all(d["nome"] != d["sigla"] for d in discs)
    assert all(d["minimo"] == 1 for d in discs)
    assuntos = rt.mapa_codigos(conn, cid)
    assert len(assuntos) == 32 and all(a["nome"] for a in assuntos.values())
    assert {k for k, a in assuntos.items() if a["estrela"]} == {"CT12", "CT13", "CT14"}
    assert all(a["paginas"] for k, a in assuntos.items() if k.startswith("CT"))  # o edital traz páginas de CT
    assert conn.execute("SELECT COUNT(*) FROM sessao WHERE concurso_id=?", (cid,)).fetchone()[0] == 3
    assert conn.execute("SELECT COUNT(*) FROM lote l JOIN sessao s ON s.id=l.sessao_id "
                        "WHERE s.concurso_id=?", (cid,)).fetchone()[0] == 13
    # o bloco que o app exporta bate com o bloco de estado do tutor
    gerado = ler_estado(se.gerar_texto(conn, cid, HOJE))
    tutor = ler_estado(bloco_estado(arquivo))
    assert gerado.niveis == tutor.niveis
    assert sorted(gerado.lidos) == sorted(tutor.lidos)
    assert gerado.ultima_revisao == tutor.ultima_revisao


def test_previa_resume_cada_bloco(conn, arquivo):
    lote = im.previa(conn, arquivo, hoje=HOJE)
    assert not lote.tem_erros and lote.ignorados  # estado ignorado porque há sessões
    assert [i.tipo for i in lote.itens] == ["edital", "sessao", "sessao", "sessao"]
    assert lote.itens[0].resumo.startswith("35 nomes, 3 disciplinas, 32 assuntos")
    assert lote.itens[2].resumo.startswith("8 lote(s), 52 questões")
    assert lote.concurso_nome == NOME
    assert rc.listar(conn) == []


def test_banco_vazio(conn, arquivo):
    im.gravar(conn, arquivo, hoje=HOJE)
    assert len(rc.listar(conn)) == 1
    conferir_tudo(conn, rc.por_nome(conn, NOME)["id"], arquivo)


def test_concurso_criado_antes_pelo_bloco_de_estado(conn, arquivo):
    im.gravar(conn, bloco_estado(arquivo), hoje=HOJE)        # só o estado, como aconteceu no app
    c = rc.listar(conn)[0]
    assert c["nome"] == "IBGE" and not any(a["nome"] for a in rt.mapa_codigos(conn, c["id"]).values())
    hist_antes = conn.execute("SELECT COUNT(*) FROM historico_nivel").fetchone()[0]
    lote = im.gravar(conn, arquivo, hoje=HOJE)
    assert lote.concurso_nome == NOME
    assert len(rc.listar(conn)) == 1                          # não duplicou o concurso
    conferir_tudo(conn, c["id"], arquivo)
    # importar o mesmo arquivo de novo não duplica nada
    n = [conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
         for t in ("sessao", "lote", "historico_nivel", "erro", "questao_usada")]
    im.gravar(conn, arquivo, hoje=HOJE)
    assert n == [conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                 for t in ("sessao", "lote", "historico_nivel", "erro", "questao_usada")]
    assert conn.execute("SELECT COUNT(*) FROM historico_nivel WHERE origem='estado'").fetchone()[0] == hist_antes


def test_so_estado_ainda_funciona(conn, arquivo):
    lote = im.previa(conn, bloco_estado(arquivo), hoje=HOJE)
    assert [i.tipo for i in lote.itens] == ["estado"] and "sem nome" in lote.itens[0].resumo


def test_desempate_editado_preserva_outros_criterios(conn, arquivo):
    im.gravar(conn, arquivo, hoje=HOJE)
    cid = rc.por_nome(conn, NOME)["id"]
    sc.definir_desempate(conn, cid, ["MAT", "CT"])
    crit = sc.criterios_desempate(conn, cid)
    assert [s for _, s in crit] == [None, "MAT", "CT", None, None]
    assert crit[0][0].startswith("Idade") and crit[4][0] == "Maior idade"
    assert crit[1][0] == "Maior nota em Matemática"


def test_importacao_unica_com_cartoes(conn, arquivo):
    cartoes = (EXEMPLOS / "cartoes_anki_ibge_ct1-ct3.txt").read_text(encoding="utf-8")
    tudo = arquivo + "\n=== CARTOES TUTOR v1 ===\n" + cartoes + "=== FIM ===\n"
    lote = im.previa(conn, tudo, hoje=HOJE)
    assert [i.tipo for i in lote.itens] == ["edital", "sessao", "sessao", "sessao", "cartoes"]
    assert lote.itens[-1].resumo.startswith("12 nota(s) nova(s) (22 cartões)")
    im.gravar(conn, tudo, hoje=HOJE)
    cid = rc.por_nome(conn, NOME)["id"]
    assert conn.execute("SELECT COUNT(*) FROM nota_cartao WHERE concurso_id=? AND assunto_id IS NOT NULL",
                        (cid,)).fetchone()[0] == 12
    im.gravar(conn, tudo, hoje=HOJE)  # de novo: nada duplica
    assert conn.execute("SELECT COUNT(*) FROM cartao").fetchone()[0] == 22
    # o .txt do Anki sozinho, sem marcadores, também entra pela importação única
    assert [t for t, _ in im.separar(cartoes)] == ["cartoes"]
