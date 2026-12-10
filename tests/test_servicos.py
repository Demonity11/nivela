from datetime import date

import pytest

from nivela.db import migrar, versao_atual
from nivela.formats import backup as fb
from nivela.repo import concursos as rc
from nivela.repo import conteudo as rt
from nivela.services import conteudo as sc
from nivela.services import estado as se
from nivela.services import importar_sessao as si
from nivela.services.backup import backup_automatico, limpar_antigos
from nivela.services.painel import dados_painel

HOJE = date(2026, 12, 10)


def niveis(conn, cid):
    return {a["codigo"]: a["nivel_atual"] for a in rt.assuntos(conn, cid)}


def test_migracao_idempotente(conn):
    v = versao_atual(conn)
    assert migrar(conn) == v >= 1


class TestConteudo:
    def test_criar_e_garantir(self, conn):
        cid = sc.criar_concurso(conn, {"nome": "Teste"})
        assert rc.ativo(conn)["id"] == cid
        aid, criado = sc.garantir_assunto(conn, cid, "ct12")
        assert criado and rt.disciplina_por_sigla(conn, cid, "CT")
        sc.garantir_assunto(conn, cid, "CT2")
        assert [a["codigo"] for a in rt.assuntos(conn, cid)] == ["CT2", "CT12"]
        assert sc.garantir_assunto(conn, cid, "CT12") == (aid, False)

    def test_duplicados_e_vazios(self, conn):
        cid = sc.criar_concurso(conn, {"nome": "Teste"})
        with pytest.raises(sc.ErroRegra):
            sc.criar_concurso(conn, {"nome": "teste"})
        with pytest.raises(sc.ErroRegra):
            sc.criar_disciplina(conn, cid, {"sigla": ""})

    def test_mover(self, conn):
        cid = sc.criar_concurso(conn, {"nome": "T"})
        for c in ("LP1", "LP2", "LP3"):
            sc.garantir_assunto(conn, cid, c)
        a3 = rt.mapa_codigos(conn, cid)["LP3"]["id"]
        assert sc.mover(conn, "assunto", a3, para_cima=True)
        assert [a["codigo"] for a in rt.assuntos(conn, cid)] == ["LP1", "LP3", "LP2"]

    def test_arquivar_troca_ativo(self, conn):
        a = sc.criar_concurso(conn, {"nome": "A"})
        b = sc.criar_concurso(conn, {"nome": "B"})
        sc.arquivar_concurso(conn, a)
        assert rc.ativo(conn)["id"] == b


class TestImportarSessao:
    def preparar_base(self, conn, texto_estado):
        prev = se.preparar_importacao(conn, texto_estado)
        return se.aplicar_importacao(conn, prev, HOJE)

    def test_previa_e_aplicacao(self, conn, texto_estado, texto_sessao):
        cid = self.preparar_base(conn, texto_estado)
        p = si.preparar(conn, texto_sessao)
        assert p.concurso_id == cid  # "IBGE Recenseador 2027" achou a sigla IBGE
        assert not p.ja_importada
        mud = {m.codigo: m for m in p.mudancas}
        assert mud["CT12"].direcao == "sobe" and not mud["CT12"].divergencias
        # LP5 2→3 com um único lote bom: o app sinaliza, mas não corrige
        assert any("no máximo" in d for d in mud["LP5"].divergencias)
        si.aplicar(conn, p)
        n = niveis(conn, cid)
        assert n["CT12"] == 2 and n["LP5"] == 3
        ct12 = rt.mapa_codigos(conn, cid)["CT12"]
        assert ct12["proxima_revisao"] == "2026-12-13" and ct12["lido"] == 1
        assert conn.execute("SELECT COUNT(*) FROM questao_usada").fetchone()[0] == 8
        assert conn.execute("SELECT COUNT(*) FROM erro WHERE origem='sessao'").fetchone()[0] == 2

    def test_idempotente_e_substituir(self, conn, texto_estado, texto_sessao):
        self.preparar_base(conn, texto_estado)
        si.aplicar(conn, si.preparar(conn, texto_sessao))
        p2 = si.preparar(conn, texto_sessao)
        assert p2.ja_importada
        # o nível "antes" ignora a própria sessão: reimportar não muda a prévia
        assert {m.codigo: m.antes_app for m in p2.mudancas}["CT12"] == 1
        with pytest.raises(sc.ErroRegra):
            si.aplicar(conn, p2)
        si.aplicar(conn, p2, substituir=True)
        assert conn.execute("SELECT COUNT(*) FROM sessao").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM lote").fetchone()[0] == 3
        assert conn.execute("SELECT COUNT(*) FROM historico_nivel WHERE origem='sessao'").fetchone()[0] == 2

    def test_lido_sem_lote_nao_gera_aviso(self, conn):
        import json
        cid = sc.criar_concurso(conn, {"nome": "T"})
        txt = json.dumps({"versao": 1, "id_sessao": "t-1", "concurso": "T", "data": "2026-12-10",
                          "lidos": ["CT7"], "niveis": [{"assunto": "CT7", "antes": 0, "depois": 1, "motivo": "lido"}]})
        p = si.preparar(conn, txt)
        assert p.mudancas[0].divergencias == []
        si.aplicar(conn, p)
        assert niveis(conn, cid)["CT7"] == 1

    def test_cria_concurso_e_assuntos(self, conn, texto_sessao):
        p = si.preparar(conn, texto_sessao)
        assert p.concurso_id is None and "CT12" in p.assuntos_novos
        si.aplicar(conn, p)
        c = rc.por_nome(conn, "IBGE Recenseador 2027")
        assert set(niveis(conn, c["id"])) >= {"CT4", "CT12", "LP5", "MAT2", "MAT3"}

    def test_sem_criar_assuntos(self, conn, texto_sessao):
        cid = sc.criar_concurso(conn, {"nome": "IBGE Recenseador 2027"})
        sc.garantir_assunto(conn, cid, "CT12")
        si.aplicar(conn, si.preparar(conn, texto_sessao), criar_assuntos=False)
        assert set(niveis(conn, cid)) == {"CT12"}

    def test_falha_atomica(self, conn, texto_sessao, monkeypatch):
        cid = sc.criar_concurso(conn, {"nome": "IBGE Recenseador 2027"})
        p = si.preparar(conn, texto_sessao)

        def explode(*a, **k):
            raise RuntimeError("falha simulada")
        monkeypatch.setattr(si.estudo, "inserir_revisao", explode)
        with pytest.raises(RuntimeError):
            si.aplicar(conn, p)
        assert conn.execute("SELECT COUNT(*) FROM sessao").fetchone()[0] == 0
        assert rt.assuntos(conn, cid) == []

    def test_sessao_antiga_nao_sobrescreve_estado_mais_novo(self, conn, texto_sessao, texto_estado):
        si.aplicar(conn, si.preparar(conn, texto_sessao))  # sessão de 08/12
        cid = rc.por_nome(conn, "IBGE Recenseador 2027")["id"]
        txt = texto_estado.replace("2026-12-07", "2026-12-09").replace("CT12=1", "CT12=3")
        se.aplicar_importacao(conn, se.preparar_importacao(conn, txt, cid), HOJE)
        assert niveis(conn, cid)["CT12"] == 3


class TestEstadoEPainel:
    def test_importar_estado(self, conn, texto_estado):
        p = se.preparar_importacao(conn, texto_estado)
        assert p.concurso_id is None and p.disciplinas_novas == ["CT", "LP", "MAT"]
        cid = se.aplicar_importacao(conn, p, HOJE)
        c = rc.obter(conn, cid)
        assert c["sigla"] == "IBGE" and c["data_prova"] == "2027-01-31" and c["meta_nota"] == 48
        n = niveis(conn, cid)
        assert n["LP1"] == 2 and n["CT15"] == 0
        lp1 = rt.mapa_codigos(conn, cid)["LP1"]
        assert lp1["proxima_revisao"] == "2026-12-07"  # 02/12 + 5 dias
        h = conn.execute("SELECT origem, motivo FROM historico_nivel WHERE assunto_id=?", (lp1["id"],)).fetchone()
        assert h["origem"] == "estado"
        # reimportar o mesmo bloco não duplica nada
        se.aplicar_importacao(conn, se.preparar_importacao(conn, texto_estado), HOJE)
        assert conn.execute("SELECT COUNT(*) FROM erro").fetchone()[0] == 2
        assert conn.execute("SELECT COUNT(*) FROM simulado").fetchone()[0] == 1

    def test_gerar_estado(self, conn, texto_estado, texto_sessao):
        cid = se.aplicar_importacao(conn, se.preparar_importacao(conn, texto_estado), HOJE)
        si.aplicar(conn, si.preparar(conn, texto_sessao))
        txt = se.gerar_texto(conn, cid, HOJE)
        assert txt.startswith("=== ESTADO TUTOR IBGE ===")
        assert "dias_restantes: 52" in txt and "meta: 48/60" in txt
        assert "CT12=2" in txt and "CT12=2026-12-08" in txt
        assert "Porcentagem de porcentagem" in txt
        assert "[2026-12-06: total=38 LP=13 MAT=8 CT=17]" in txt
        from nivela.formats.estado import ler
        assert ler(txt).niveis["LP5"] == 3

    def test_dados_painel(self, conn, texto_estado, texto_sessao):
        cid = se.aplicar_importacao(conn, se.preparar_importacao(conn, texto_estado), HOJE)
        si.aplicar(conn, si.preparar(conn, texto_sessao))
        d = dados_painel(conn, cid, HOJE)
        assert d.dias_restantes == 52 and d.fase == "cobertura"
        assert 0 < d.progresso < 1
        assert d.sequencia == 0  # última sessão foi dia 08; hoje é 10
        assert d.horas_semana == 5
        fila = [i.codigo for i in d.fila]
        assert "LP1" in fila and "CT12" not in fila
        assert d.proximos and sum(a.foco for disc in d.mapa for a in disc.assuntos) == 3


class TestBackup:
    def test_json_ida_e_volta(self, conn, texto_estado, texto_sessao):
        se.aplicar_importacao(conn, se.preparar_importacao(conn, texto_estado), HOJE)
        si.aplicar(conn, si.preparar(conn, texto_sessao))
        antes = {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in fb.ORDEM_TABELAS}
        texto = fb.exportar(conn, "agora")
        conn.execute("DELETE FROM concurso")
        cont = fb.restaurar(conn, texto)
        depois = {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in fb.ORDEM_TABELAS}
        assert antes == depois and cont["assunto"] == antes["assunto"]

    def test_rejeita_arquivo_estranho(self, conn):
        from nivela.formats.sessao import ErroFormato
        with pytest.raises(ErroFormato):
            fb.restaurar(conn, '{"outra": 1}')

    def test_backup_automatico_e_limpeza(self, conn, tmp_path):
        for i in range(3):
            (tmp_path / f"nivela-2026010{i}-000000-auto.db").write_bytes(b"x")
        p = backup_automatico(conn, tmp_path, "teste")
        assert p.exists()
        limpar_antigos(tmp_path, 2)
        assert len(list(tmp_path.glob("nivela-*.db"))) == 2 and p.exists()


def test_desempate_e_nivel_manual(conn):
    cid = sc.criar_concurso(conn, {"nome": "T"})
    aid, _ = sc.garantir_assunto(conn, cid, "CT1")
    sc.garantir_assunto(conn, cid, "LP1")
    assert sc.definir_desempate(conn, cid, ["ct", "XX", "LP"]) == ["XX"]
    assert sc.siglas_desempate(conn, cid) == ["CT", "LP"]
    sc.definir_nivel_manual(conn, aid, 2, "", "2026-12-10")
    assert rt.assunto(conn, aid)["nivel_atual"] == 2
    with pytest.raises(sc.ErroRegra):
        sc.definir_nivel_manual(conn, aid, 7, "", "2026-12-10")


def test_bloco_real_do_tutor(conn):
    """Bloco gerado pelo tutor em 10/12: listas vazias, revisões só dos assuntos testados."""
    from conftest import EXEMPLOS
    texto = (EXEMPLOS / "estado_ibge_real.txt").read_text(encoding="utf-8")
    p = se.preparar_importacao(conn, texto)
    assert p.estado.erros_recorrentes == [] and p.estado.simulados == []
    cid = se.aplicar_importacao(conn, p, HOJE)
    fila = lambda d: sorted(i.codigo for i in dados_painel(conn, cid, d).fila if i.dias_atraso == 0)
    # bate com o plano de revisões que o tutor escreveu nas observações
    assert fila(date(2026, 12, 12)) == sorted("LP6 MAT3 MAT4 MAT5 MAT6 MAT7 MAT8 LP2 LP4 LP9".split())
    assert fila(date(2026, 12, 13)) == sorted("LP1 LP5 MAT1 CT4 CT12 CT13 CT14".split())
    assert fila(date(2026, 12, 15)) == sorted("CT1 CT2 CT3 CT5".split())
    assert dados_painel(conn, cid, HOJE).proximos[0].codigo == "CT6"
