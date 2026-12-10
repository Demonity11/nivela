from datetime import date, timedelta

import pytest

from nivela.domain import niveis as N
from nivela.domain.plano import fase_do_plano, sequencia_dias
from nivela.domain.prioridade import (ItemPrioridade, chave_codigo, distribuir_questoes, meta_do_assunto,
                                      ordenar_prioridade, progresso_geral, sigla_do_codigo)
from nivela.domain.revisao import montar_fila, proxima_revisao

D = date(2026, 12, 8)


def lote(sessao="s1", tipo="lote", q=10, a=8, du=0, ch=0, peg=None, data=D):
    return N.DesempenhoLote(sessao, data, tipo, q, a, du, ch, peg)


# --- níveis -------------------------------------------------------------------

class TestNivelJustificado:
    def test_sem_lotes_e_zero(self):
        assert N.nivel_justificado([]) == 0

    def test_viu_e_errou_e_um(self):
        assert N.nivel_justificado([lote(a=2)]) == 1

    def test_metade_e_dois(self):
        assert N.nivel_justificado([lote(q=10, a=5)]) == 2

    def test_chute_nao_conta(self):
        assert N.nivel_justificado([lote(q=10, a=6, ch=2)]) == 1

    def test_um_lote_bom_isolado_nao_passa_de_2(self):
        assert N.nivel_justificado([lote(q=10, a=10)]) == 2

    def test_dois_bons_mesma_sessao_nao_bastam(self):
        assert N.nivel_justificado([lote(), lote(tipo="revisao")]) == 2

    def test_dois_bons_sem_revisao_nao_bastam(self):
        assert N.nivel_justificado([lote("s1"), lote("s2")]) == 2

    def test_nivel_3(self):
        assert N.nivel_justificado([lote("s1"), lote("s2", tipo="revisao")]) == 3

    def test_lote_pequeno_nao_conta_para_3(self):
        assert N.nivel_justificado([lote("s1", q=4, a=4), lote("s2", tipo="revisao", q=4, a=4)]) == 2

    def test_maioria_com_duvida_nao_conta_para_3(self):
        assert N.nivel_justificado([lote("s1", a=8, du=5), lote("s2", tipo="revisao")]) == 2

    def test_nivel_4_exige_pegadinhas(self):
        base = [lote("s1", a=9), lote("s2", tipo="revisao", a=9)]
        assert N.nivel_justificado(base) == 3
        assert N.nivel_justificado(base + [lote("s3", a=9, peg=True), lote("s4", a=9, peg=True)]) == 4


class TestSugeridoEDivergencias:
    def test_sobe_um_degrau_por_vez(self):
        hist = [lote("s1"), lote("s2", tipo="revisao")]
        assert N.nivel_sugerido(1, hist, hist[1:]) == 2

    def test_falha_em_revisao_baixa(self):
        falha = lote(tipo="revisao", a=6)  # 60% < 80%
        assert N.nivel_sugerido(3, [falha], [falha]) == 2

    def test_falha_nivel_2_usa_limiar_50(self):
        assert N.nivel_sugerido(2, [lote(tipo="revisao", a=6)], [lote(tipo="revisao", a=6)]) == 2
        assert N.nivel_sugerido(2, [lote(tipo="revisao", a=4)], [lote(tipo="revisao", a=4)]) == 1

    def test_sem_lotes_na_sessao_mantem(self):
        assert N.nivel_sugerido(2, [], []) == 2

    def test_sem_divergencia(self):
        l = lote(q=8, a=7)
        assert N.divergencias(1, 2, [l], [l]) == []

    def test_pulo_de_degraus(self):
        l = lote("s1")
        msgs = N.divergencias(1, 3, [l, lote("s2", tipo="revisao")], [l])
        assert any("degraus" in m for m in msgs)

    def test_primeira_classificacao_vai_direto_a_2(self):
        l = lote(q=8, a=7)  # 87% num lote isolado
        assert N.divergencias(0, 2, [l], [l]) == []
        assert N.nivel_sugerido(0, [l], [l]) == 2
        fraco = lote(q=8, a=2)
        assert N.nivel_sugerido(0, [fraco], [fraco]) == 1

    def test_primeira_classificacao_nao_passa_de_2(self):
        hist = [lote("s1"), lote("s2", tipo="revisao")]
        assert any("primeira classificação" in m for m in N.divergencias(0, 3, hist, hist[1:]))

    def test_misto_nao_conta_como_revisao(self):
        assert N.nivel_justificado([lote("s1"), lote("s2", tipo="misto")]) == 2
        fraco = lote(tipo="misto", a=4)
        assert N.nivel_sugerido(2, [fraco], [fraco]) == 2  # 40% num misto não é falha em revisão

    def test_lido_justifica_nivel_1(self):
        assert N.divergencias(0, 1, [], [], lido=True) == []
        assert N.divergencias(0, 1, [], []) != []
        assert N.nivel_sugerido(0, [], [], lido=True) == 1
        assert N.divergencias(0, 2, [], [], lido=True) != []  # nível 2 ainda precisa de lote

    def test_lote_bom_isolado_fica_em_2(self):
        l = lote(q=8, a=7)
        assert N.nivel_sugerido(1, [l], [l]) == 2
        assert any("no máximo o nível 2" in m for m in N.divergencias(2, 3, [l], [l]))

    def test_subida_sem_base(self):
        l = lote(q=10, a=10)
        msgs = N.divergencias(2, 3, [l], [l])
        assert any("no máximo o nível 2" in m for m in msgs)

    def test_falha_nao_aplicada(self):
        l = lote(tipo="revisao", a=5)
        assert any("falha em revisão" in m for m in N.divergencias(3, 3, [l], [l]))

    def test_descer_sem_motivo_nao_e_divergencia(self):
        assert N.divergencias(3, 2, [], []) == []


# --- revisão ------------------------------------------------------------------

class TestRevisao:
    def test_intervalos(self):
        assert proxima_revisao(2, D) == D + timedelta(days=5)
        assert proxima_revisao(3, D) == D + timedelta(days=7)
        assert proxima_revisao(4, D) == D + timedelta(days=7)

    def test_niveis_baixos_sem_revisao(self):
        assert proxima_revisao(0, D) is None
        assert proxima_revisao(1, D) == D + timedelta(days=5)

    def test_agendada_pelo_tutor_vence(self):
        assert proxima_revisao(2, D, date(2026, 12, 10)) == date(2026, 12, 10)

    def test_agendada_antiga_e_ignorada(self):
        assert proxima_revisao(2, D, date(2026, 12, 8)) == D + timedelta(days=5)

    def test_fila_com_atraso(self):
        hoje = date(2026, 12, 10)
        fila = montar_fila([
            (1, "LP1", "", 2, date(2026, 12, 10)),
            (2, "CT1", "", 3, date(2026, 12, 7)),
            (3, "CT2", "", 3, date(2026, 12, 15)),
            (4, "CT3", "", 0, None),
            (5, "CT4", "", 1, None),
        ], hoje)
        assert [(i.codigo, i.dias_atraso) for i in fila] == [("CT1", 3), ("LP1", 0)]


# --- prioridade e progresso ---------------------------------------------------

class TestPrioridade:
    def test_meta_padrao(self):
        assert meta_do_assunto(None, False) == 3
        assert meta_do_assunto(None, True) == 4
        assert meta_do_assunto(2, True) == 2

    def test_distribuicao(self):
        r = distribuir_questoes([(1, True, None), (2, False, None), (3, False, 4)], 10)
        assert r == {1: 4.0, 2: 2.0, 3: 4.0}  # sobram 6: ★ vale 2, o outro 1
        assert distribuir_questoes([(1, True, None), (2, False, None)], 0) == {1: 2.0, 2: 1.0}

    def test_ordem_e_desempates(self):
        hoje = D
        it = lambda i, cod, disc, niv, q, ult: ItemPrioridade(i, cod, "", disc, niv, 3, q, ult)
        itens = [
            it(1, "LP1", 10, 1, 2, None),            # 4
            it(2, "CT1", 20, 1, 2, D - timedelta(3)),  # 4
            it(3, "CT2", 20, 1, 2, D - timedelta(9)),  # 4
            it(4, "MAT1", 30, 0, 3, None),           # 9
            it(5, "MAT2", 30, 3, 5, None),           # 0 -> fora
        ]
        sem = [i.codigo for i in ordenar_prioridade(itens, hoje)]
        assert sem == ["MAT1", "LP1", "CT2", "CT1"]
        com = [i.codigo for i in ordenar_prioridade(itens, hoje, [20])]
        assert com == ["MAT1", "CT2", "CT1", "LP1"]

    def test_progresso(self):
        assert progresso_geral([(3, 3, 2), (0, 3, 2)]) == pytest.approx(0.5)
        assert progresso_geral([(4, 3, 1)]) == 1.0  # limitado a 100%
        assert progresso_geral([]) == 0.0

    def test_codigos(self):
        assert sorted(["LP10", "LP2", "CT1"], key=chave_codigo) == ["CT1", "LP2", "LP10"]
        assert sigla_do_codigo("ct12") == "CT"
        assert sigla_do_codigo("12") is None


class TestPlano:
    def test_fases(self):
        assert fase_do_plano(60, 3) == "cobertura"
        assert fase_do_plano(60, 0) == "ciclo"
        assert fase_do_plano(25, 3) == "simulados"
        assert fase_do_plano(7, 0) == "reta final"

    def test_sequencia(self):
        datas = {D, D - timedelta(1), D - timedelta(2), D - timedelta(5)}
        assert sequencia_dias(datas, D) == 3
        assert sequencia_dias(datas, D + timedelta(1)) == 3  # hoje ainda sem estudo
        assert sequencia_dias(datas, D + timedelta(2)) == 0
