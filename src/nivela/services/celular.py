"""Lógica do app Android (sem Kivy aqui, para dar para testar no PC).

O celular é um leitor e estudante de cartões:
- recebe tudo do PC pelo retrato (``sincronizacao.sincronizar(baixar_retrato=True, enviar_retrato=False)``);
- estuda cartões offline (as avaliações viram eventos, como no PC);
- mostra estatísticas.
O concurso escolhido no celular fica numa chave ``sync_`` para o retrato do PC não sobrescrever.
"""
from __future__ import annotations

import html
import re
from dataclasses import dataclass, field

from ..domain import cloze, srs
from ..repo import concursos as rc
from . import cartoes as sc
from . import estatisticas as est
from . import painel
from . import sincronizacao as sy

C_CONCURSO = "sync_concurso_celular"


# --- concurso ---------------------------------------------------------------------

def concursos(conn) -> list[tuple[int, str]]:
    return [(r["id"], r["nome"]) for r in rc.listar(conn)]


def concurso_atual(conn) -> tuple[int, str] | None:
    lista = concursos(conn)
    if not lista:
        return None
    escolhido = sy._cfg(conn, C_CONCURSO)
    for cid, nome in lista:
        if str(cid) == escolhido:
            return cid, nome
    a = rc.ativo(conn)
    if a:
        return a["id"], a["nome"]
    return lista[0]


def escolher_concurso(conn, concurso_id: int) -> None:
    sy._gravar(conn, **{C_CONCURSO: str(concurso_id)})


def sincronizar(conn) -> sy.Resultado:
    return sy.sincronizar(conn, enviar_retrato=False, baixar_retrato=True)


# --- texto dos cartões ----------------------------------------------------------------

_TAG = re.compile(r"<[^>]+>")
_QUEBRA = re.compile(r"<\s*(br|/p|/div|/li)\s*/?>", re.IGNORECASE)


def _texto(trecho: str) -> str:
    """HTML do Anki → texto puro, escapado para o markup do Kivy."""
    t = _QUEBRA.sub("\n", trecho)
    t = html.unescape(_TAG.sub("", t))
    return t.replace("&", "&amp;").replace("[", "&bl;").replace("]", "&br;")


def _marcado(t: str, cor: str) -> str:
    return f"[b][color={cor}]{t}[/color][/b]"


def frente(texto: str, n: int, cor: str = cloze.COR) -> str:
    """Pergunta do cartão n em markup do Kivy (lacuna como [...] ou [dica])."""
    partes, pos = [], 0
    for m in cloze._RE.finditer(texto):
        partes.append(_texto(texto[pos:m.start()]))
        if int(m.group(1)) == n:
            partes.append(_marcado(_texto("[" + (m.group(3) or "...") + "]"), cor))
        else:
            partes.append(_texto(m.group(2)))
        pos = m.end()
    partes.append(_texto(texto[pos:]))
    return "".join(partes).strip()


def resposta(texto: str, n: int, cor: str = cloze.COR) -> str:
    partes, pos = [], 0
    for m in cloze._RE.finditer(texto):
        partes.append(_texto(texto[pos:m.start()]))
        partes.append(_marcado(_texto(m.group(2)), cor) if int(m.group(1)) == n else _texto(m.group(2)))
        pos = m.end()
    partes.append(_texto(texto[pos:]))
    return "".join(partes).strip()


def extra(verso: str | None) -> str:
    return _texto(verso or "").strip()


def botoes(cartao: sc.CartaoEstudo) -> list[tuple[int, str]]:
    """[(nota, 'Bom · 10 min'), ...] para os quatro botões."""
    prev = srs.previsao(cartao.estado, sc._agora())
    return [(n, f"{srs.NOMES[n]}\n{prev[n]}") for n in srs.NOMES]


# --- estatísticas ------------------------------------------------------------------

def _pct(v: float | None) -> str:
    return "—" if v is None else f"{v * 100:.0f}%"


def _q(v: float) -> str:
    return f"{v:.0f}" if abs(v - round(v)) < 0.05 else f"{v:.1f}"


@dataclass
class LinhaDisc:
    sigla: str
    nome: str
    questoes: str
    acerto: str
    niveis: list[int] = field(default_factory=list)     # quantos assuntos em cada nível 0–4
    media: float = 0.0


@dataclass
class Resumo:
    concurso: str
    cartoes_hoje: int
    novos: int
    aprendendo: int
    revisao: int
    questoes: str
    acerto: str
    acerto_firme: str
    dias: int
    disciplinas: list[LinhaDisc]
    cartoes: sc.EstatCartoes
    revisar_hoje: list[str]


def resumo(conn, concurso_id: int) -> Resumo:
    nome = rc.obter(conn, concurso_id)["nome"]
    fila = sc.fila_do_dia(conn, concurso_id)
    e = est.calcular(conn, concurso_id)
    por_sigla = {l.chave: l for l in e.por_disciplina}
    linhas = []
    hoje = sc._agora().date()
    mapa = painel.mapa_de_niveis(conn, concurso_id)
    for d in mapa:
        n = [0] * 5
        for a in d.assuntos:
            n[max(0, min(4, a.nivel))] += 1
        media = sum(a.nivel for a in d.assuntos) / len(d.assuntos) if d.assuntos else 0.0
        l = por_sigla.get(d.sigla)
        linhas.append(LinhaDisc(d.sigla, d.nome, _q(l.questoes) if l else "0", _pct(l.pct if l else None), n, media))
    revisar = [(f"{i.codigo} {i.nome or ''}".strip() + (f"  (atrasada {i.dias_atraso} d)" if i.atrasado else ""))
               for i in painel.fila_de_revisao(mapa, hoje)]
    return Resumo(nome, len(fila.cartoes), fila.novos, fila.aprendendo, fila.revisao, _q(e.geral.questoes),
                  _pct(e.geral.pct), _pct(e.geral.pct_firme), e.dias, linhas,
                  sc.estatisticas(conn, concurso_id), revisar)
