"""Sincronização entre aparelhos (PC e celular), no estilo do Anki.

- Cada aparelho tem o banco completo e funciona offline; sincroniza num botão
  (e, no PC, também ao abrir e ao fechar).
- O PC envia um RETRATO completo dos dados. O celular baixa esse retrato.
- Avaliações de cartão viram EVENTOS (só se acumulam). Cada aparelho envia os seus e
  recebe os dos outros; o estado do cartão é refeito na ordem dos horários. Assim, estudar
  nos dois aparelhos sem internet não gera conflito nem perde nada.

O servidor é o da pasta servidor/ (Cloudflare Workers + D1). Protocolo em docs/SINCRONIZACAO.md.
"""
from __future__ import annotations

import base64
import gzip
import json
import logging
import platform
import ssl
import urllib.error
import urllib.request
import uuid
from dataclasses import dataclass, field

from .. import __version__
from ..db import transacao, versao_atual
from ..formats import backup
from ..repo import config as rcfg
from ..tempo import carimbo
from . import cartoes

log = logging.getLogger(__name__)
TIMEOUT = 20
LOTE_EVENTOS = 500

# Chaves de configuração que ficam só neste aparelho (nunca vão no retrato).
C_SERVIDOR, C_TOKEN, C_EMAIL = "sync_servidor", "sync_token", "sync_email"
C_DISPOSITIVO, C_ULTIMO, C_VERSAO, C_QUANDO = "sync_dispositivo", "sync_ultimo_evento", "sync_versao", "sync_quando"
C_AO_ABRIR, C_AO_FECHAR = "sync_ao_abrir", "sync_ao_fechar"
PREFIXO_LOCAL = "sync_"


class ErroSync(Exception):
    """Mensagem pronta para o usuário."""


@dataclass
class Resultado:
    enviados: int = 0
    recebidos: int = 0
    aplicados: int = 0
    ignorados: int = 0
    retrato_versao: int | None = None
    avisos: list[str] = field(default_factory=list)

    def resumo(self) -> str:
        partes = [f"{self.enviados} avaliação(ões) enviada(s)", f"{self.aplicados} recebida(s) de outro aparelho"]
        if self.ignorados:
            partes.append(f"{self.ignorados} sem cartão correspondente")
        if self.retrato_versao:
            partes.append(f"dados enviados (versão {self.retrato_versao})")
        return "; ".join(partes) + "."


# --- configuração local ------------------------------------------------------

def _cfg(conn, chave, padrao=""):
    return rcfg.ler(conn, chave, padrao) or padrao


def _gravar(conn, **valores):
    with transacao(conn):
        for k, v in valores.items():
            rcfg.gravar(conn, k, None if v is None else str(v))


def dispositivo(conn) -> str:
    d = _cfg(conn, C_DISPOSITIVO)
    if not d:
        d = f"pc-{platform.node() or 'windows'}-{uuid.uuid4().hex[:8]}"
        _gravar(conn, **{C_DISPOSITIVO: d})
    return d


def conectado(conn) -> bool:
    return bool(_cfg(conn, C_TOKEN) and _cfg(conn, C_SERVIDOR))


def estado(conn) -> dict:
    pend = conn.execute("SELECT COUNT(*) FROM evento_local WHERE enviado=0").fetchone()[0]
    return {"servidor": _cfg(conn, C_SERVIDOR), "email": _cfg(conn, C_EMAIL), "conectado": conectado(conn),
            "ultima": _cfg(conn, C_QUANDO), "pendentes": pend}


# --- HTTP ----------------------------------------------------------------------

def _url(servidor: str) -> str:
    s = (servidor or "").strip().rstrip("/")
    if not s:
        raise ErroSync("Informe o endereço do servidor (ex.: https://nivela-sync.seu-nome.workers.dev).")
    if not s.startswith(("https://", "http://")):
        s = "https://" + s
    return s


def _contexto_ssl():
    """No Android o Python não acha os certificados do sistema: usa os do pacote certifi."""
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return None


def _pedir(servidor: str, metodo: str, caminho: str, corpo=None, token: str | None = None) -> dict:
    dados = json.dumps(corpo).encode("utf-8") if corpo is not None else None
    req = urllib.request.Request(_url(servidor) + caminho, data=dados, method=metodo, headers={
        "content-type": "application/json", "user-agent": f"Nivela/{__version__}",
        **({"authorization": f"Bearer {token}"} if token else {})})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT, context=_contexto_ssl()) as r:
            return json.loads(r.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as e:
        try:
            msg = json.loads(e.read().decode("utf-8")).get("erro")
        except ValueError:
            msg = None
        if e.code == 409:
            raise _Conflito() from None
        if e.code == 401 and token:
            raise ErroSync("A sessão expirou. Entre de novo em Configurações → Sincronização.") from None
        raise ErroSync(msg or f"O servidor respondeu com erro {e.code}.") from None
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise ErroSync("Sem conexão com o servidor de sincronização agora.") from e


class _Conflito(Exception):
    pass


# --- conta ------------------------------------------------------------------------

def testar_servidor(servidor: str) -> None:
    r = _pedir(servidor, "GET", "/v1/saude")
    if r.get("app") != "Nivela":
        raise ErroSync("Esse endereço não é um servidor do Nivela.")


def criar_conta(conn, servidor: str, email: str, senha: str, convite: str = "") -> None:
    testar_servidor(servidor)
    _pedir(servidor, "POST", "/v1/conta", {"email": email, "senha": senha, "convite": convite.strip()})
    entrar(conn, servidor, email, senha)


def entrar(conn, servidor: str, email: str, senha: str) -> None:
    r = _pedir(servidor, "POST", "/v1/entrar", {"email": email, "senha": senha, "dispositivo": dispositivo(conn)})
    _gravar(conn, **{C_SERVIDOR: _url(servidor), C_TOKEN: r["token"], C_EMAIL: email.strip().lower(),
                     C_ULTIMO: _cfg(conn, C_ULTIMO, "0"), C_VERSAO: _cfg(conn, C_VERSAO, "0")})


def sair(conn) -> None:
    if conectado(conn):
        try:
            _pedir(_cfg(conn, C_SERVIDOR), "POST", "/v1/sair", {}, _cfg(conn, C_TOKEN))
        except ErroSync:
            pass
    _gravar(conn, **{C_TOKEN: None})


# --- retrato ------------------------------------------------------------------------

def gerar_retrato(conn) -> str:
    """Todos os dados (sem as configurações de sincronização deste aparelho), em gzip + base64."""
    dados = json.loads(backup.exportar(conn, carimbo()))
    dados["tabelas"]["config"] = [c for c in dados["tabelas"].get("config", [])
                                  if not str(c["chave"]).startswith(PREFIXO_LOCAL)]
    dados["tabelas"].pop("evento_local", None)
    bruto = json.dumps(dados, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return base64.b64encode(gzip.compress(bruto, 9)).decode("ascii")


def aplicar_retrato(conn, conteudo: str) -> None:
    """Substitui os dados locais pelo retrato, mantendo as configurações de sincronização e as
    avaliações locais ainda não enviadas (que são reaplicadas por cima)."""
    dados = json.loads(gzip.decompress(base64.b64decode(conteudo)).decode("utf-8"))
    if dados.get("versao_schema", 0) > versao_atual(conn):
        raise ErroSync("Os dados no servidor vêm de uma versão mais nova do Nivela. Atualize o app.")
    locais = {r["chave"]: r["valor"] for r in conn.execute(
        "SELECT chave, valor FROM config WHERE chave LIKE 'sync\\_%' ESCAPE '\\'")}
    pendentes = [dict(r) for r in conn.execute("SELECT * FROM evento_local WHERE enviado=0")]
    revs = {r["uid"]: dict(r) for r in conn.execute(
        "SELECT r.*, c.cloze_n, n.hash FROM revisao_cartao r JOIN cartao c ON c.id=r.cartao_id "
        "JOIN nota_cartao n ON n.id=c.nota_id WHERE r.uid IN (SELECT uid FROM evento_local WHERE enviado=0)")}
    dados["tabelas"]["config"] = [c for c in dados["tabelas"].get("config", [])
                                  if not str(c["chave"]).startswith(PREFIXO_LOCAL)]
    dados["tabelas"]["config"] += [{"chave": k, "valor": v} for k, v in locais.items()]
    dados["tabelas"]["evento_local"] = pendentes
    with transacao(conn):
        backup.restaurar(conn, json.dumps(dados))
        for uid, r in revs.items():
            _aplicar_revisao(conn, uid, f"{r['hash']}:{r['cloze_n']}", r["avaliacao"], r["momento"], r["dispositivo"])


# --- eventos ----------------------------------------------------------------------

def _aplicar_revisao(conn, uid, chave, avaliacao, momento, disp) -> bool:
    cid = cartoes.cartao_pela_chave(conn, chave)
    if cid is None:
        return False
    cur = conn.execute(
        "INSERT OR IGNORE INTO revisao_cartao (cartao_id, momento, avaliacao, estado_antes, uid, dispositivo) "
        "VALUES (?,?,?,?,?,?)", (cid, momento, int(avaliacao), "novo", uid, disp))
    if cur.rowcount:
        cartoes.recalcular_cartao(conn, cid)
    return True


def aplicar_eventos(conn, eventos: list[dict], meu: str) -> tuple[int, int]:
    """Aplica eventos recebidos. Devolve (aplicados, ignorados)."""
    aplicados = ignorados = 0
    with transacao(conn):
        for e in eventos:
            if e.get("dispositivo") == meu:
                continue
            if e.get("tipo") == "revisao_cartao":
                d = e.get("dados") or {}
                if _aplicar_revisao(conn, e["uid"], d.get("cartao", ""), d.get("avaliacao", 3), e["momento"],
                                    e.get("dispositivo")):
                    aplicados += 1
                else:
                    ignorados += 1
    return aplicados, ignorados


# --- sincronizar -------------------------------------------------------------------

def sincronizar(conn, enviar_retrato: bool = True, baixar_retrato: bool = False) -> Resultado:
    """Envia avaliações pendentes, recebe as dos outros aparelhos e envia (PC) ou baixa
    (celular) o retrato. Erros viram ErroSync com mensagem para o usuário."""
    if not conectado(conn):
        raise ErroSync("Entre na sua conta em Configurações → Sincronização.")
    serv, tok, meu = _cfg(conn, C_SERVIDOR), _cfg(conn, C_TOKEN), dispositivo(conn)
    res = Resultado()

    if baixar_retrato:
        r = _pedir(serv, "GET", "/v1/retrato", token=tok)
        if r.get("versao", 0) > int(_cfg(conn, C_VERSAO, "0")) and r.get("conteudo"):
            aplicar_retrato(conn, r["conteudo"])
            _gravar(conn, **{C_VERSAO: r["versao"]})

    # 1. enviar
    while True:
        pend = conn.execute("SELECT * FROM evento_local WHERE enviado=0 ORDER BY id LIMIT ?",
                            (LOTE_EVENTOS,)).fetchall()
        if not pend:
            break
        _pedir(serv, "POST", "/v1/eventos", {"dispositivo": meu, "eventos": [
            {"uid": p["uid"], "tipo": p["tipo"], "dados": json.loads(p["dados"]), "momento": p["momento"]}
            for p in pend]}, tok)
        with transacao(conn):
            conn.executemany("UPDATE evento_local SET enviado=1 WHERE id=?", [(p["id"],) for p in pend])
        res.enviados += len(pend)

    # 2. receber
    ultimo = int(_cfg(conn, C_ULTIMO, "0"))
    while True:
        r = _pedir(serv, "GET", f"/v1/eventos?desde={ultimo}&limite=1000", token=tok)
        evs = r.get("eventos", [])
        res.recebidos += sum(1 for e in evs if e.get("dispositivo") != meu)
        a, i = aplicar_eventos(conn, evs, meu)
        res.aplicados += a
        res.ignorados += i
        ultimo = r.get("ultimo", ultimo)
        _gravar(conn, **{C_ULTIMO: ultimo})
        if not r.get("mais"):
            break

    # 3. retrato
    if enviar_retrato:
        conteudo = gerar_retrato(conn)
        base = int(_cfg(conn, C_VERSAO, "0"))
        try:
            r = _pedir(serv, "PUT", "/v1/retrato", {"versao_base": base, "conteudo": conteudo, "dispositivo": meu}, tok)
        except _Conflito:
            atual = _pedir(serv, "GET", "/v1/retrato", token=tok)
            if atual.get("dispositivo") not in (None, meu):
                res.avisos.append(f"Os dados no servidor tinham sido enviados por outro aparelho "
                                  f"({atual.get('dispositivo')}) e foram substituídos pelos deste PC.")
            r = _pedir(serv, "PUT", "/v1/retrato", {"versao_base": atual.get("versao", 0), "conteudo": conteudo,
                                                    "dispositivo": meu}, tok)
        res.retrato_versao = r["versao"]
        _gravar(conn, **{C_VERSAO: r["versao"]})

    _gravar(conn, **{C_QUANDO: carimbo()})
    log.info("Sincronização: %s", res.resumo())
    return res
