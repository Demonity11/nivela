"""Sincronização PC ⇄ celular contra um servidor falso com o mesmo protocolo do worker."""
from datetime import datetime, timedelta

import pytest

from nivela.db import abrir, migrar
from nivela.domain import srs
from nivela.repo import concursos as rc
from nivela.services import cartoes as sc
from nivela.services import importacao_multipla as im
from nivela.services import sincronizacao as sy
from nivela.tempo import TZ

from conftest import EXEMPLOS

T0 = datetime(2026, 12, 10, 9, 0, tzinfo=TZ)


class Servidor:
    """Mesmo comportamento das rotas de servidor/worker.js (testado em servidor/teste.mjs)."""

    def __init__(self):
        self.contas, self.tokens, self.eventos, self.retrato = {}, {}, [], None

    def __call__(self, servidor, metodo, caminho, corpo=None, token=None):
        rota = caminho.split("?")[0]
        if rota == "/v1/saude":
            return {"ok": True, "app": "Nivela"}
        if rota == "/v1/conta":
            if self.contas:
                raise sy.ErroSync("Este servidor não aceita novas contas.")
            self.contas[corpo["email"]] = corpo["senha"]
            return {"ok": True}
        if rota == "/v1/entrar":
            if self.contas.get(corpo["email"]) != corpo["senha"]:
                raise sy.ErroSync("E-mail ou senha incorretos.")
            t = f"tok{len(self.tokens)}"
            self.tokens[t] = corpo["dispositivo"]
            return {"token": t}
        if token not in self.tokens:
            raise sy.ErroSync("A sessão expirou.")
        disp = self.tokens[token]
        if rota == "/v1/eventos" and metodo == "POST":
            vistos = {e["uid"] for e in self.eventos}
            for e in corpo["eventos"]:
                if e["uid"] not in vistos:
                    self.eventos.append(dict(e, id=len(self.eventos) + 1, dispositivo=corpo["dispositivo"]))
            return {"aceitos": 0, "ultimo": len(self.eventos)}
        if rota == "/v1/eventos":
            desde = int(caminho.split("desde=")[1].split("&")[0])
            evs = [e for e in self.eventos if e["id"] > desde]
            return {"eventos": evs, "ultimo": evs[-1]["id"] if evs else desde, "mais": False}
        if rota == "/v1/retrato" and metodo == "GET":
            return self.retrato or {"versao": 0}
        if rota == "/v1/retrato":
            atual = self.retrato["versao"] if self.retrato else 0
            if corpo["versao_base"] != atual:
                raise sy._Conflito()
            self.retrato = {"versao": atual + 1, "conteudo": corpo["conteudo"], "dispositivo": disp}
            return {"versao": atual + 1}
        if rota == "/v1/sair":
            self.tokens.pop(token)
            return {"ok": True}
        raise AssertionError(rota)


@pytest.fixture
def servidor(monkeypatch):
    s = Servidor()
    monkeypatch.setattr(sy, "_pedir", s)
    return s


def banco(nome):
    c = abrir(":memory:")
    migrar(c)
    sy._gravar(c, **{sy.C_DISPOSITIVO: nome})
    return c


@pytest.fixture
def pc():
    c = banco("pc")
    tudo = (EXEMPLOS / "importar_tudo_ibge_2026-12-10.txt").read_text(encoding="utf-8")
    cart = (EXEMPLOS / "cartoes_anki_ibge_ct1-ct3.txt").read_text(encoding="utf-8")
    im.gravar(c, tudo + "\n=== CARTOES TUTOR v1 ===\n" + cart + "=== FIM ===\n", hoje=T0.date())
    return c


def cid(c):
    return rc.por_nome(c, "IBGE Recenseador 2027")["id"]


def estado_cartoes(c):
    return {r[0]: tuple(r[1:]) for r in c.execute(
        "SELECT n.hash || ':' || c.cloze_n, c.estado, c.vence_em, round(c.estabilidade, 6), c.reps, c.lapsos "
        "FROM cartao c JOIN nota_cartao n ON n.id=c.nota_id")}


def test_conta_e_primeira_sincronizacao(servidor, pc):
    sy.criar_conta(pc, "nivela.test", "eu@x.com", "segredo123")
    assert sy.conectado(pc) and sy.estado(pc)["servidor"] == "https://nivela.test"
    r = sy.sincronizar(pc)
    assert r.retrato_versao == 1 and servidor.retrato["dispositivo"] == "pc"
    # o retrato não leva o token nem as configurações deste aparelho
    assert "tok0" not in str(sy.gerar_retrato(pc)) and "sync_" not in __import__("gzip").decompress(
        __import__("base64").b64decode(sy.gerar_retrato(pc))).decode()


def test_pc_e_celular_estudando_offline_convergem(servidor, pc):
    sy.criar_conta(pc, "nivela.test", "eu@x.com", "segredo123")
    sy.sincronizar(pc)
    cel = banco("celular")
    sy.entrar(cel, "nivela.test", "eu@x.com", "segredo123")
    sy.sincronizar(cel, enviar_retrato=False, baixar_retrato=True)
    assert estado_cartoes(cel) == estado_cartoes(pc)

    # os dois estudam sem internet, cada um em horários diferentes, inclusive o mesmo cartão
    f_pc = sc.fila_do_dia(pc, cid(pc), agora=T0)
    f_cel = sc.fila_do_dia(cel, cid(cel), agora=T0)
    mesmo = f_pc.cartoes[0].id
    sc.avaliar(pc, mesmo, srs.BOM, T0)
    sc.avaliar(cel, mesmo, srs.ERREI, T0 + timedelta(minutes=5))
    sc.avaliar(cel, f_cel.cartoes[1].id, srs.FACIL, T0 + timedelta(minutes=6))
    sc.avaliar(pc, f_pc.cartoes[2].id, srs.BOM, T0 + timedelta(minutes=7))

    r_cel = sy.sincronizar(cel, enviar_retrato=False)
    assert r_cel.enviados == 2
    r_pc = sy.sincronizar(pc)
    assert (r_pc.enviados, r_pc.aplicados) == (2, 2)
    r_cel2 = sy.sincronizar(cel, enviar_retrato=False, baixar_retrato=True)
    assert r_cel2.enviados == 0
    assert estado_cartoes(cel) == estado_cartoes(pc)
    # o cartão revisado nos dois tem as duas avaliações, na ordem dos horários
    assert [r[0] for r in pc.execute("SELECT avaliacao FROM revisao_cartao WHERE cartao_id=? ORDER BY momento",
                                     (mesmo,))] == [srs.BOM, srs.ERREI]
    # sincronizar de novo não muda nada nem duplica
    antes = pc.execute("SELECT COUNT(*) FROM revisao_cartao").fetchone()[0]
    assert sy.sincronizar(pc).aplicados == 0
    assert pc.execute("SELECT COUNT(*) FROM revisao_cartao").fetchone()[0] == antes == 4


def test_celular_mantem_avaliacoes_nao_enviadas_ao_baixar_retrato(servidor, pc):
    sy.criar_conta(pc, "nivela.test", "eu@x.com", "segredo123")
    sy.sincronizar(pc)
    cel = banco("celular")
    sy.entrar(cel, "nivela.test", "eu@x.com", "segredo123")
    sy.sincronizar(cel, enviar_retrato=False, baixar_retrato=True)
    c = sc.fila_do_dia(cel, cid(cel), agora=T0).cartoes[0]
    sc.avaliar(cel, c.id, srs.FACIL, T0)
    # o PC envia um retrato novo antes de o celular mandar a avaliação
    sc.avaliar(pc, sc.fila_do_dia(pc, cid(pc), agora=T0).cartoes[3].id, srs.BOM, T0)
    sy.sincronizar(pc)
    # baixar o retrato novo não pode apagar a avaliação local pendente
    sy.aplicar_retrato(cel, servidor.retrato["conteudo"])
    assert cel.execute("SELECT COUNT(*) FROM evento_local WHERE enviado=0").fetchone()[0] == 1
    assert cel.execute("SELECT estado FROM cartao WHERE id=?", (c.id,)).fetchone()[0] == "revisao"
    assert sy._cfg(cel, sy.C_TOKEN)  # a sessão continua


def test_sessao_expirada_e_sair(servidor, pc):
    with pytest.raises(sy.ErroSync, match="Entre na sua conta"):
        sy.sincronizar(pc)
    sy.criar_conta(pc, "nivela.test", "eu@x.com", "segredo123")
    sy.sair(pc)
    assert not sy.conectado(pc)
    with pytest.raises(sy.ErroSync):
        sy.entrar(pc, "nivela.test", "eu@x.com", "errada")
