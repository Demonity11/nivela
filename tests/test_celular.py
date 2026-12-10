"""Lógica do app Android (services/celular.py), sem Kivy."""
from __future__ import annotations

from nivela.domain import srs
from nivela.services import cartoes as sc
from nivela.services import celular as ce
from nivela.services import sincronizacao as sy

from test_sincronizacao import T0, banco, cid, pc, servidor  # noqa: F401


def test_frente_e_resposta_em_markup():
    t = "A [base] do {{c1::IBGE::órgão}} é <b>{{c2::Rio}}</b> &amp; mais"
    assert ce.frente(t, 1) == "A &bl;base&br; do [b][color=#2563EB]&bl;órgão&br;[/color][/b] é Rio &amp; mais"
    assert ce.frente(t, 2).endswith("[b][color=#2563EB]&bl;...&br;[/color][/b] &amp; mais")
    assert ce.resposta(t, 2) == "A &bl;base&br; do IBGE é [b][color=#2563EB]Rio[/color][/b] &amp; mais"
    assert ce.extra("linha<br>outra") == "linha\noutra"


def test_celular_baixa_estuda_e_mostra_resumo(servidor, pc, monkeypatch):  # noqa: F811
    monkeypatch.setattr(sc, "_agora", lambda: T0)
    sy.criar_conta(pc, "nivela.test", "eu@x.com", "segredo123")
    sy.sincronizar(pc)
    cel = banco("cel")
    sy.entrar(cel, "nivela.test", "eu@x.com", "segredo123")
    ce.sincronizar(cel)
    assert ce.concursos(cel) and ce.concurso_atual(cel)[1] == "IBGE Recenseador 2027"
    c = ce.concurso_atual(cel)[0]
    r = ce.resumo(cel, c)
    assert r.cartoes_hoje > 0 and r.disciplinas and r.questoes != "0"
    assert sum(sum(d.niveis) for d in r.disciplinas) > 0
    fila = sc.fila_do_dia(cel, c)
    cart = sc.proximo(fila)
    assert [n for n, _ in ce.botoes(cart)] == [1, 2, 3, 4]
    sc.avaliar(cel, cart.id, srs.BOM)
    # concurso escolhido no celular sobrevive a uma nova sincronização com retrato novo
    ce.escolher_concurso(cel, c)
    sy.sincronizar(pc)
    ce.sincronizar(cel)
    assert sy._cfg(cel, ce.C_CONCURSO) == str(c)
    # a avaliação feita no celular chega ao PC
    chave = sc.chave_cartao(cel, cart.id)
    sy.sincronizar(pc)
    assert pc.execute("SELECT reps FROM cartao WHERE id=?", (sc.cartao_pela_chave(pc, chave),)).fetchone()[0] == 1


def test_abas_somente_leitura(servidor, pc, monkeypatch):  # noqa: F811
    monkeypatch.setattr(sc, "_agora", lambda: T0)
    c = ce.concurso_atual(pc)[0]
    hoje = T0.date()
    i = ce.inicio(pc, c, hoje)
    assert i.titulo == "IBGE Recenseador 2027" and len(i.kpis) == 4
    assert i.mapa and all(q.cor.startswith("#") for d in i.mapa for q in d.quadrados)
    assert "cartões para hoje" in i.cartoes and i.proximos
    discs, resumo, _ = ce.conteudo(pc, c)
    assert discs and "assuntos" in resumo and discs[0].assuntos[0].detalhe
    d = ce.desempenho(pc, c, hoje)
    assert not d.vazio and d.kpis[0].valor != "0"
    assert all(d.visoes[v] for v in ce.VISOES_DESEMPENHO)
    assert any(l.disciplina for l in d.visoes["Por assunto"])
    assert ce.desempenho(pc, c, hoje, 7).kpis


def test_atualizacao_no_celular(monkeypatch):
    from nivela.services import atualizacao as at
    cel = banco("cel")
    r = at.ler_manifesto({"tag": "v99.0.0", "assets": [
        {"nome": "Nivela-v99.0.0-windows.zip", "tamanho": 1}, {"nome": "Nivela-99.0.0.apk", "tamanho": 2,
                                                                "sha256": "AB"}]})
    monkeypatch.setattr(at, "buscar_ultima", lambda: r)
    rel, apk = ce.versao_nova(cel, automatico=True)
    assert apk.nome.endswith(".apk") and apk.sha256 == "ab"
    ce.pular_versao(cel, "v99.0.0")
    assert ce.versao_nova(cel, automatico=True) is None
    assert ce.versao_nova(cel, automatico=False)            # "Procurar atualizações" ignora o pulo
    assert ce.atualizar_ao_abrir(cel)
    ce.definir_atualizar_ao_abrir(cel, False)
    assert not ce.atualizar_ao_abrir(cel)
    assert ce.C_VERSAO_PULADA.startswith("sync_")  # o retrato do PC não sobrescreve
