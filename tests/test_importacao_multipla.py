import json

import pytest

from nivela.formats.sessao import ErroFormato
from nivela.repo import concursos as rc
from nivela.repo import conteudo as rt
from nivela.services import importacao_multipla as im

from conftest import EXEMPLOS


def sessao(ident, data, **extra):
    d = {"versao": 1, "id_sessao": ident, "concurso": "Concurso Exemplo 2027", "data": data}
    d.update(extra)
    return "=== SESSAO TUTOR v1 ===\n" + json.dumps(d, ensure_ascii=False) + "\n=== FIM ===\n"


@pytest.fixture
def colagem():
    edital = (EXEMPLOS / "edital_exemplo.txt").read_text(encoding="utf-8")
    lote = {"tipo": "lote", "assuntos": ["MAT1"], "questoes": 8, "acertos": 7}
    # fora de ordem de propósito: o app ordena por data
    s2 = sessao("ex-2026-12-08", "2026-12-08", lotes=[lote],
                niveis=[{"assunto": "MAT1", "antes": 2, "depois": 2, "motivo": "manteve"}])
    s1 = sessao("ex-2026-12-07", "2026-12-07", lotes=[dict(lote, tipo="diagnostico")],
                niveis=[{"assunto": "MAT1", "antes": 0, "depois": 2, "motivo": "diagnóstico"}])
    estado = "=== ESTADO TUTOR EXEMPLO ===\nniveis: MAT1=2\n=== FIM ===\n"
    return "Aqui estão os arquivos:\n\n" + edital + "\n" + s2 + "\ntexto solto\n" + s1 + estado


def test_separar(colagem):
    assert [t for t, _ in im.separar(colagem)] == ["edital", "sessao", "sessao", "estado"]
    assert [t for t, _ in im.separar(sessao("a", "2026-12-07"))] == ["sessao"]
    corpo = sessao("a", "2026-12-07").split("\n")[1]   # JSON solto, sem marcadores
    assert [t for t, _ in im.separar(corpo)] == ["sessao"]


def test_previa_nao_grava(conn, colagem):
    lote = im.previa(conn, colagem)
    assert not lote.tem_erros and lote.sessoes == 2 and lote.ignorados
    rotulos = [i.rotulo for i in lote.itens]
    assert rotulos[0].startswith("Edital") and "07/12" in rotulos[1] and "08/12" in rotulos[2]
    # a prévia da 2ª sessão já enxerga o nível que a 1ª definiu
    assert lote.itens[2].previa.mudancas[0].antes_app == 2
    assert lote.itens[1].previa.mudancas[0].divergencias == []
    assert rc.listar(conn) == []  # nada gravado


def test_gravar_tudo_e_substituir(conn, colagem):
    im.gravar(conn, colagem)
    c = rc.por_nome(conn, "Concurso Exemplo 2027")
    assert rt.mapa_codigos(conn, c["id"])["MAT1"]["nivel_atual"] == 2
    assert conn.execute("SELECT COUNT(*) FROM sessao").fetchone()[0] == 2
    # colar de novo (ex.: sessão parcial depois completa) substitui, sem duplicar
    lote = im.previa(conn, colagem)
    assert len(lote.substituicoes) == 2
    im.gravar(conn, colagem)
    assert conn.execute("SELECT COUNT(*) FROM sessao").fetchone()[0] == 2


def test_erro_em_um_bloco_nao_grava_nada(conn, colagem):
    ruim = colagem + "=== SESSAO TUTOR v1 ===\n{ quebrado }\n=== FIM ==="
    lote = im.previa(conn, ruim)
    assert lote.tem_erros
    with pytest.raises(ErroFormato):
        im.gravar(conn, ruim)
    assert rc.listar(conn) == []
