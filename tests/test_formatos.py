import json
from datetime import date

import pytest

from nivela.formats import estado as E
from nivela.formats.sessao import ErroFormato, ler_sessao


class TestSessao:
    def test_exemplo_valido(self, texto_sessao):
        s = ler_sessao(texto_sessao)
        assert s.id_sessao == "ibge-recenseador-2026-12-08"
        assert s.data == date(2026, 12, 8)
        assert len(s.lotes) == 3 and s.lotes[2].respostas[0].acertou is True
        assert s.lotes[1].pegadinhas is False
        assert s.revisoes[0].data == date(2026, 12, 13)
        assert "LP5" in s.codigos_citados()

    def test_sem_marcadores_e_com_cerca_de_codigo(self, texto_sessao):
        corpo = texto_sessao.split("===\n", 1)[1].rsplit("=== FIM", 1)[0]
        assert ler_sessao(corpo).id_sessao
        assert ler_sessao("=== SESSAO TUTOR v1 ===\n```json\n" + corpo + "\n```\n=== FIM ===").id_sessao

    def test_json_quebrado(self):
        with pytest.raises(ErroFormato) as e:
            ler_sessao("=== SESSAO TUTOR v1 ===\n{ \"versao\": 1, }\n=== FIM ===")
        assert "linha" in e.value.mensagens[0]

    def test_reune_varios_erros(self):
        dados = {"versao": 1, "id_sessao": "x", "concurso": "C", "data": "08/12/2026",
                 "lotes": [{"assuntos": ["CT1"], "questoes": 5, "acertos": 7}],
                 "niveis": [{"assunto": "CT1", "depois": 9}]}
        with pytest.raises(ErroFormato) as e:
            ler_sessao(json.dumps(dados))
        msgs = "\n".join(e.value.mensagens)
        assert "data inválida" in msgs
        assert "7 acertos em 5" in msgs
        assert "maior que 4" in msgs

    def test_versao_futura(self):
        with pytest.raises(ErroFormato, match="versão 2"):
            ler_sessao(json.dumps({"versao": 2, "id_sessao": "x", "concurso": "C", "data": "2026-12-08"}))

    def test_codigos_normalizados(self):
        s = ler_sessao(json.dumps({"versao": 1, "id_sessao": "x", "concurso": "C", "data": "2026-12-08",
                                   "lidos": ["ct1"], "tipo_dia": "dia leve"}))
        assert s.lidos == ["CT1"] and s.tipo_dia == "leve"


class TestEstado:
    def test_le_exemplo(self, texto_estado):
        e = E.ler(texto_estado)
        assert e.nome == "IBGE"
        assert e.dias_restantes == 55 and e.meta == 48 and e.total == 60
        assert e.niveis["CT12"] == 1 and len(e.niveis) == 17
        assert e.ultima_revisao["CT2"] == date(2026, 12, 6)
        assert e.erros_recorrentes[0].assunto == "LP3"
        assert e.simulados[0].por_disciplina == {"LP": 13, "MAT": 8, "CT": 17}
        assert e.observacoes.startswith("Começar CT12")

    def test_ida_e_volta(self, texto_estado):
        e = E.ler(texto_estado)
        e2 = E.ler(E.gerar(e))
        for campo in ("nome", "data", "dias_restantes", "meta", "total", "niveis", "lidos",
                      "ultima_revisao", "foco_atual", "observacoes"):
            assert getattr(e2, campo) == getattr(e, campo), campo
        assert e2.simulados[0].por_disciplina == e.simulados[0].por_disciplina

    def test_tolerante(self):
        txt = """=== ESTADO TUTOR TESTE ===
data: 07/12/2026 | dias_restantes: 10 | meta: 40/50
niveis: LP1=2 ... MAT1=3
simulados: [2026-12-06: 30 10/8/12]
erros_recorrentes: LP1: vírgula antes de 'e'
observacoes: linha um
linha dois
=== FIM ==="""
        e = E.ler(txt)
        assert e.data == date(2026, 12, 7)
        assert e.niveis == {"LP1": 2, "MAT1": 3}
        assert e.simulados[0].posicional == [10, 8, 12]
        assert e.erros_recorrentes[0].assunto == "LP1"
        assert e.observacoes == "linha um\nlinha dois"

    def test_simulados_formatos(self):
        base = "=== ESTADO TUTOR T ===\nniveis: LP1=2\nsimulados: {}\n=== FIM ==="
        for linha in ("[2027-01-10: total=41 LP=12 MAT=10 CT=19]", "[2027-01-10: 41 LP=12 MAT=10 CT=19]"):
            s = E.ler(base.format(linha)).simulados[0]
            assert s.total == 41 and s.por_disciplina == {"LP": 12, "MAT": 10, "CT": 19}

    def test_sem_cabecalho(self):
        with pytest.raises(ErroFormato):
            E.ler("niveis: LP1=2")
