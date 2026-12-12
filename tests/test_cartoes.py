from datetime import datetime, timedelta

import pytest

from nivela.domain import cloze, srs
from nivela.formats import anki
from nivela.formats.sessao import ErroFormato
from nivela.repo import config as rcfg
from nivela.services import cartoes as sc
from nivela.services import conteudo as sco

from conftest import EXEMPLOS
from nivela.tempo import TZ

T0 = datetime(2026, 12, 10, 9, 0, tzinfo=TZ)


@pytest.fixture
def arquivo():
    return (EXEMPLOS / "cartoes_anki_ibge_ct1-ct3.txt").read_text(encoding="utf-8")


@pytest.fixture
def cid(conn):
    return sco.criar_concurso(conn, {"nome": "IBGE Recenseador 2027", "sigla": "IBGE"})


class TestCloze:
    def test_lacunas(self):
        t = "A {{c1::x}} e {{c2::y::dica}} e {{c1::z}}"
        assert cloze.numeros(t) == [1, 2]
        assert "[...]" in cloze.frente(t, 1) and "y" in cloze.frente(t, 1) and "x" not in cloze.frente(t, 1)
        assert "[dica]" in cloze.frente(t, 2) and " y " not in cloze.frente(t, 2)
        assert ">x<" in cloze.verso(t, 1) and "dica" not in cloze.verso(t, 2)
        assert cloze.texto_puro(t) == "A x e y e z"

    def test_chave_ignora_espacos_e_maiusculas(self):
        assert cloze.chave("A  {{c1::B}}", "ct1") == cloze.chave("a {{c1::b}}", "CT1")
        assert cloze.chave("A {{c1::B}}", "CT1") != cloze.chave("A {{c1::B}}", "CT2")


class TestAnki:
    def test_le_arquivo_do_usuario(self, arquivo):
        a = anki.ler_cartoes(arquivo)
        assert len(a.notas) == 12 and not a.avisos
        assert a.notas[0].codigo == "CT1" and a.notas[0].concurso == "IBGE Recenseador"
        assert a.notas[-1].codigo == "CT12" and "erro" in a.notas[-1].tags
        assert sum(len(cloze.numeros(n.texto)) for n in a.notas) == 22

    def test_bloco_do_tutor_e_ida_e_volta(self, arquivo):
        bloco = "texto\n=== CARTOES TUTOR v1 ===\n" + arquivo + "\n=== FIM ===\nmais texto"
        assert len(anki.ler_cartoes(bloco).notas) == 12
        com_ponto_e_virgula = [anki.NotaArq("A {{c1::x; y}}", 'verso "com" aspas', "C::D::LP1", ["t"])]
        volta = anki.ler_cartoes(anki.gerar(com_ponto_e_virgula)).notas[0]
        assert (volta.texto, volta.verso, volta.codigo) == ("A {{c1::x; y}}", 'verso "com" aspas', "LP1")

    def test_sem_lacuna_e_erro(self):
        with pytest.raises(ErroFormato, match="sem lacuna"):
            anki.ler_cartoes("#separator:semicolon\n#notetype:Cloze\nsem lacuna;verso")


class TestFsrs:
    def test_novo_bom_vira_aprendendo_e_depois_revisao(self):
        e = srs.avaliar(srs.Estado(), srs.BOM, T0)
        assert e.estado == "aprendendo" and e.vence_em == T0 + timedelta(minutes=10)
        e2 = srs.avaliar(e, srs.BOM, T0 + timedelta(minutes=10))
        assert e2.estado == "revisao" and (e2.vence_em - e2.ultima_rev).days >= 3

    def test_facil_pula_aprendizado(self):
        e = srs.avaliar(srs.Estado(), srs.FACIL, T0)
        assert e.estado == "revisao" and (e.vence_em - T0).days >= 10

    def test_intervalos_crescem_e_falha_reinicia(self):
        e = srs.avaliar(srs.Estado(), srs.FACIL, T0)
        t = e.vence_em
        e2 = srs.avaliar(e, srs.BOM, t)
        assert e2.estabilidade > e.estabilidade and (e2.vence_em - t) > (e.vence_em - T0)
        opcoes = {n: srs.avaliar(e, n, t).vence_em for n in (2, 3, 4)}
        assert opcoes[2] < opcoes[3] < opcoes[4]
        falha = srs.avaliar(e2, srs.ERREI, e2.vence_em)
        assert falha.estado == "reaprendendo" and falha.lapsos == 1 and falha.estabilidade < e2.estabilidade

    def test_previsao_dos_botoes(self):
        p = srs.previsao(srs.Estado(), T0)
        assert p[1] == "1 min" and p[3] == "10 min" and p[4].endswith("d")


class TestServico:
    def test_importar_reimportar_sem_duplicar(self, conn, cid, arquivo):
        p = sc.preparar_importacao(conn, arquivo)
        assert p.concurso_id == cid  # "Concurso IBGE Recenseador" casa pela sigla IBGE
        assert (p.novas, p.cartoes_novos) == (12, 22)
        assert p.por_assunto == {"CT1": 3, "CT2": 2, "CT3": 6, "CT12": 1}
        assert p.assuntos_novos == ["CT1", "CT12", "CT2", "CT3"]
        assert sc.aplicar_importacao(conn, p) == 12
        assert conn.execute("SELECT COUNT(*) FROM cartao").fetchone()[0] == 22
        # estudar um cartão e reimportar com o verso mudado: atualiza, sem perder o histórico
        c = sc.proximo(sc.fila_do_dia(conn, cid, agora=T0), T0)
        sc.avaliar(conn, c.id, srs.BOM, T0)
        p2 = sc.preparar_importacao(conn, arquivo.replace("Apostila p. 4 e 8", "Apostila p. 4"))
        assert (p2.novas, p2.atualizadas, p2.iguais) == (0, 1, 11)
        sc.aplicar_importacao(conn, p2)
        assert conn.execute("SELECT COUNT(*) FROM nota_cartao").fetchone()[0] == 12
        assert conn.execute("SELECT COUNT(*) FROM revisao_cartao").fetchone()[0] == 1
        assert conn.execute("SELECT verso FROM nota_cartao WHERE texto LIKE 'O IBGE foi fundado%'").fetchone()[0] \
            == "Apostila p. 4"

    def test_fila_limite_de_novos_e_estatisticas(self, conn, cid, arquivo):
        sc.aplicar_importacao(conn, sc.preparar_importacao(conn, arquivo))
        rcfg.gravar(conn, "cartoes_novos_dia", "5")
        f = sc.fila_do_dia(conn, cid, agora=T0)
        assert f.novos == 5 and len(f.cartoes) == 5
        for c in f.cartoes:
            sc.avaliar(conn, c.id, srs.FACIL, T0)
        f2 = sc.fila_do_dia(conn, cid, agora=T0 + timedelta(minutes=1))
        assert f2.novos == 0  # limite do dia já usado
        e = sc.estatisticas(conn, cid, T0)
        assert e.cartoes == 22 and e.novos == 17 and e.jovens == 5 and e.revisoes_por_dia[-1][1] == 5
        assert sum(n for _, n in e.previsao) == 0  # os 5 só vencem daqui a mais de 7 dias

    def test_filtro_por_assunto_e_criar_editar(self, conn, cid):
        a1, _ = sco.garantir_assunto(conn, cid, "LP1")
        a2, _ = sco.garantir_assunto(conn, cid, "MAT1")
        n1 = sc.criar_nota(conn, cid, a1, "Crase antes de {{c1::palavra feminina}}.", "", "decoreba", "decoreba")
        sc.criar_nota(conn, cid, a2, "MDC de 12 e 18 = {{c1::6}}; MMC = {{c2::36}}.")
        with pytest.raises(sco.ErroRegra):
            sc.criar_nota(conn, cid, a1, "Crase  antes de {{c1::palavra feminina}}.")
        with pytest.raises(sco.ErroRegra):
            sc.criar_nota(conn, cid, a1, "sem lacuna")
        assert len(sc.fila_do_dia(conn, cid, assunto_id=a2, agora=T0).cartoes) == 2
        sc.editar_nota(conn, n1, a1, "Crase antes de {{c1::palavra feminina}} e {{c2::locução}}.", "", "")
        assert conn.execute("SELECT COUNT(*) FROM cartao WHERE nota_id=?", (n1,)).fetchone()[0] == 2
        sc.suspender(conn, n1)
        assert len(sc.fila_do_dia(conn, cid, assunto_id=a1, agora=T0).cartoes) == 0
        texto = sc.exportar_anki(conn, cid)
        assert "Concurso IBGE Recenseador 2027::MAT::MAT1" in texto and texto.startswith("#separator:semicolon")
        assert len(anki.ler_cartoes(texto).notas) == 2


class TestSubstituir:
    """#substituir:assuntos / #substituir:tudo e exclusão em lote."""

    def _base(self, conn, arquivo):
        sc.aplicar_importacao(conn, sc.preparar_importacao(conn, arquivo))   # CT1 3, CT2 2, CT3 6, CT12 1

    def test_substituir_assuntos_troca_so_os_assuntos_do_arquivo(self, conn, cid, arquivo):
        self._base(conn, arquivo)
        c = sc.proximo(sc.fila_do_dia(conn, cid, agora=T0), T0)
        sc.avaliar(conn, c.id, srs.BOM, T0)                    # histórico na 1ª nota de CT1 (que continua igual)
        cab = "\n".join(l for l in arquivo.splitlines() if l.startswith("#"))
        ct1 = [l for l in arquivo.splitlines() if l.endswith("CT1") or "::CT1;" in l]
        novo = (cab + "\n#substituir:assuntos\n" + ct1[0] + "\n"
                + "Nova nota sobre o {{c1::IBGE}}.;;Concurso IBGE Recenseador::Conhecimentos Técnicos::CT1;IBGE\n")
        p = sc.preparar_importacao(conn, novo)
        assert p.substituir == "assuntos"
        assert (p.excluir_notas, p.novas, p.iguais) == (2, 1, 1)    # as outras 2 de CT1 saem; CT2/CT3/CT12 ficam
        assert p.excluir_cartoes > 0
        sc.aplicar_importacao(conn, p)
        n = dict(conn.execute("SELECT a.codigo, COUNT(*) FROM nota_cartao n JOIN assunto a ON a.id = n.assunto_id "
                              "GROUP BY a.codigo").fetchall())
        assert n == {"CT1": 2, "CT2": 2, "CT3": 6, "CT12": 1}
        assert conn.execute("SELECT COUNT(*) FROM revisao_cartao").fetchone()[0] == 1   # a idêntica manteve

    def test_substituir_tudo_e_valor_invalido(self, conn, cid, arquivo):
        self._base(conn, arquivo)
        cab = "\n".join(l for l in arquivo.splitlines() if l.startswith("#"))
        linha = "Só esta nota fica: {{c1::Censo}}.;;Concurso IBGE Recenseador::Conhecimentos Técnicos::CT9;IBGE\n"
        p = sc.preparar_importacao(conn, cab + "\n#substituir:tudo\n" + linha)
        assert (p.excluir_notas, p.novas) == (12, 1)
        sc.aplicar_importacao(conn, p)
        assert conn.execute("SELECT COUNT(*) FROM nota_cartao").fetchone()[0] == 1
        with pytest.raises(ErroFormato):
            sc.preparar_importacao(conn, cab + "\n#substituir:algumas\n" + linha)

    def test_bloco_do_tutor_com_substituir_na_importacao_unica(self, conn, cid, arquivo):
        from nivela.services import importacao_multipla as im
        self._base(conn, arquivo)
        linha = "Bloco novo: {{c1::Censo}}.;;Concurso IBGE Recenseador::Conhecimentos Técnicos::CT2;IBGE\n"
        bloco = ("=== CARTOES TUTOR v1 ===\n#separator:semicolon\n#notetype:Cloze\n#columns:Text;Back Extra;Deck;Tags\n"
                 "#deck column:3\n#tags column:4\n#substituir:assuntos\n" + linha + "=== FIM ===\n")
        lote = im.previa(conn, bloco)
        assert "exclui 2 nota(s)" in lote.itens[0].resumo
        im.gravar(conn, bloco)
        assert conn.execute("SELECT COUNT(*) FROM nota_cartao").fetchone()[0] == 11

    def test_excluir_em_lote(self, conn, cid, arquivo):
        self._base(conn, arquivo)
        ids = [r[0] for r in conn.execute("SELECT id FROM nota_cartao LIMIT 5")]
        assert sc.excluir_notas(conn, ids + ids[:2]) == 5
        assert conn.execute("SELECT COUNT(*) FROM nota_cartao").fetchone()[0] == 7
        assert conn.execute("SELECT COUNT(*) FROM cartao WHERE nota_id NOT IN (SELECT id FROM nota_cartao)"
                            ).fetchone()[0] == 0
