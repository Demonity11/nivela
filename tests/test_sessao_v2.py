"""SESSAO TUTOR v2 (compacta): o app calcula acertos e níveis; deve dar o mesmo que o v1 equivalente."""
from __future__ import annotations

import json

import pytest

from conftest import EXEMPLOS
from nivela.formats.sessao import ErroFormato, ler_sessao
from nivela.services import conteudo as sco
from nivela.services import importacao_multipla as im
from nivela.services import importar_sessao as si

V2_DIA1 = """=== SESSAO TUTOR v2 ===
concurso: IBGE Recenseador 2027
data: 2026-12-10
lidos: CT7
L CT6 lote 8 | 1A 2B 3A>C:B 4D 5E 6C? 7A 8D | reais=Cesgranrio 2006:21-24
L CT9 lote 6 | 1B 2D 3A>E:A 4E 5C 6B
E CT6 B | A pesquisa censitária cobre todo o universo | apostila p. 60
=== FIM ==="""

V2_DIA2 = """=== SESSAO TUTOR v2 ===
concurso: IBGE Recenseador 2027
data: 2026-12-15
R revisao 10 | CT6:1A CT6:2B CT6:3C CT6:4D CT6:5E CT9:6A>B:A CT9:7B>C:B CT9:8C CT9:9D>E:A CT9:10E
E CT6 B | a pesquisa censitária cobre TODO o universo!
=== FIM ==="""


def _v1(data, lotes, niveis, banco=(), lidos=(), erros=()):
    return "=== SESSAO TUTOR v1 ===\n" + json.dumps({
        "versao": 1, "id_sessao": f"ibge-recenseador-2027-{data}", "concurso": "IBGE Recenseador 2027",
        "data": data, "lidos": list(lidos), "lotes": lotes, "niveis": niveis, "questoes_banco_usadas": list(banco),
        "erros": list(erros)}) + "\n=== FIM ==="


V1_DIA1 = _v1("2026-12-10", [
    {"tipo": "lote", "assuntos": ["CT6"], "questoes": 8, "acertos": 7, "acertos_duvida": 1,
     "origem": {"reais": 4, "geradas": 4, "provas": ["Cesgranrio 2006"]}},
    {"tipo": "lote", "assuntos": ["CT9"], "questoes": 6, "acertos": 5}],
    [{"assunto": "CT6", "antes": 0, "depois": 2}, {"assunto": "CT9", "antes": 0, "depois": 2},
     {"assunto": "CT7", "antes": 0, "depois": 1, "motivo": "lido"}],
    banco=[{"prova": "Cesgranrio 2006", "numeros": [21, 22, 23, 24], "assunto": "CT6"}], lidos=["CT7"])
V1_DIA2 = _v1("2026-12-15", [
    {"tipo": "revisao", "assuntos": ["CT6", "CT9"], "questoes": 10, "acertos": 7, "respostas": [
        {"n": i, "assunto": "CT6" if i <= 5 else "CT9", "resposta": "A", "gabarito": "B" if i in (6, 7, 9) else "A",
         "confianca": "certo"} for i in range(1, 11)]}],
    [{"assunto": "CT6", "antes": 2, "depois": 3}, {"assunto": "CT9", "antes": 2, "depois": 1}])


def _niveis(conn, cid):
    return dict(conn.execute("SELECT codigo, nivel_atual FROM assunto WHERE concurso_id=? ORDER BY codigo",
                             (cid,)).fetchall())


def _concurso(conn):
    return sco.criar_concurso(conn, {"nome": "IBGE Recenseador 2027", "sigla": "IBGE"})


def test_le_o_exemplo_do_formato():
    s = ler_sessao((EXEMPLOS / "sessao_v2_2026-12-17.txt").read_text(encoding="utf-8"))
    l = {x.assuntos[0] if len(x.assuntos) == 1 else "R": x for x in s.lotes}
    assert (l["CT6"].questoes, l["CT6"].acertos, l["CT6"].acertos_duvida) == (8, 6, 1)
    assert l["CT9"].pegadinhas is True and l["R"].tipo == "revisao" and l["R"].acertos == 5
    assert (l["CT10"].questoes, l["CT10"].acertos) == (5, 5)          # não listadas = acertos
    assert s.teorias == ["CT10"] and s.banco[0].numeros == [21, 22, 23, 24, 25]
    assert s.cartoes and s.erros[0].tipo == "B" and s.calcular_niveis
    assert (s.simulados[0].tipo, s.simulados[0].nota_total, s.simulados[0].questoes) == ("curto", 24, 30)


def test_v2_da_os_mesmos_niveis_que_o_v1(conn):
    cid = _concurso(conn)
    for t in (V1_DIA1, V1_DIA2):
        im.gravar(conn, t, cid)
    v1 = _niveis(conn, cid)
    from nivela.db import abrir, migrar
    c2 = abrir(":memory:")
    migrar(c2)
    cid2 = _concurso(c2)
    im.gravar(c2, V2_DIA1 + "\n" + V2_DIA2, cid2)          # v2 sem "niveis:": o app calcula
    assert _niveis(c2, cid2) == v1 == {"CT6": 3, "CT7": 1, "CT9": 1}
    assert c2.execute("SELECT COUNT(*) FROM questao_usada").fetchone()[0] == 4
    assert c2.execute("SELECT recorrente FROM erro ORDER BY id DESC").fetchone()[0] == 1   # mesma regra, outro dia


def test_niveis_explicitos_divergentes_deixam_o_aluno_escolher(conn):
    cid = _concurso(conn)
    t = V2_DIA1.replace("lidos: CT7", "lidos: CT7\nniveis: CT6=3")
    p = si.preparar(conn, t, cid)
    m = next(x for x in p.mudancas if x.codigo == "CT6")
    assert m.depois == 3 and m.sugerido == 2 and any("app calcula 2" in d for d in m.divergencias)
    p2 = si.preparar(conn, t, cid, usar_app={f"{p.sessao.id_sessao}:CT6"})
    m2 = next(x for x in p2.mudancas if x.codigo == "CT6")
    assert m2.depois == 2 and m2.usou_app
    im.gravar(conn, t, cid, usar_app={f"{p.sessao.id_sessao}:CT6"})
    assert _niveis(conn, cid)["CT6"] == 2


def test_v1_e_v2_no_mesmo_arquivo_e_cartoes_da_linha_c(conn):
    cid = _concurso(conn)
    texto = V1_DIA1 + "\n\n" + V2_DIA2.replace("=== FIM ===",
                                               "C CT9 erro | O Censo Agro é feito pelo {{c1::IBGE}}. | p. 4\n=== FIM ===")
    lote = im.previa(conn, texto, cid)
    assert [i.tipo for i in lote.itens] == ["sessao", "sessao", "cartoes"]
    im.gravar(conn, texto, cid)
    assert conn.execute("SELECT COUNT(*) FROM sessao").fetchone()[0] == 2
    assert conn.execute("SELECT COUNT(*) FROM nota_cartao").fetchone()[0] == 1
    assert _niveis(conn, cid)["CT9"] == 1


def test_erros_de_formato_v2():
    with pytest.raises(ErroFormato) as e:
        ler_sessao("=== SESSAO TUTOR v2 ===\ndata: 2026-12-17\nR revisao 2 | 1A 2Z\n=== FIM ===")
    msgs = " ".join(e.value.mensagens)
    assert "2Z" in msgs and "LP4:" in msgs


def test_contexto_e_plano_do_dia(conn):
    from datetime import date

    from nivela.repo import config as rcfg
    from nivela.services import contexto_tutor as ct
    cid = _concurso(conn)
    im.gravar(conn, V2_DIA1.replace("L CT9", "T CT11 teoria 3 | 2B\nL CT9") + "\n" + V2_DIA2, cid)
    rcfg.gravar(conn, ct.C_PREFERENCIAS, "Questões reais primeiro.\nAlternativas equilibradas.")
    t = ct.contexto(conn, cid, date(2026, 12, 17))
    linhas = t.splitlines()
    assert len(linhas) <= ct.MAX_LINHAS and linhas[0] == "=== CONTEXTO NIVELA ===" and linhas[-1] == "=== FIM ==="
    assert "CT6=3" in t and "CT9=1" in t
    assert "CT6: 2006 21-24" in t                       # uma banca só: mostra só o ano
    assert "Teorias já entregues: CT11" in t
    assert "Erros recorrentes:" in t and "Alternativas equilibradas." in t
    assert "15/12/2026: 10 questões, 7 acertos (70%)" in t
    assert ct._intervalos([1, 2, 6, 7, 9, 10, 11, 12]) == "1,2,6,7,9-12"
    itens, texto = ct.plano_do_dia(conn, cid, date(2026, 12, 21), piso_horas=2)
    assert 1 <= len(itens) <= 4 and itens[0].tipo == "revisão"   # 2 h = até 4 blocos; revisão vencida primeiro
    assert texto.startswith("plano hoje")


def test_exemplo_da_documentacao_e_valido():
    import re
    doc = (EXEMPLOS.parent / "docs" / "INSTRUCOES_TUTOR.md").read_text(encoding="utf-8")
    bloco = re.search(r"=== SESSAO TUTOR v2 ===.*?=== FIM ===", doc, re.S).group(0)
    s = ler_sessao(bloco)
    assert len(s.lotes) == 5 and len(s.erros) == 2 and len(s.cartoes) == 1 and s.lidos == ["CT7"]
    assert [b.numeros for b in s.banco] == [[3, 5, 7]]
