"""Importação única: aceita qualquer combinação de blocos numa colagem ou arquivo(s).

Blocos reconhecidos: === EDITAL TUTOR v1 ===, === SESSAO TUTOR v1 ===, === ESTADO TUTOR … ===
(cada um até === FIM ===), com qualquer texto entre eles. Ordem de aplicação:

1. edital(is): cria ou completa o concurso, disciplinas e assuntos com nome;
2. sessões, em ordem de data (a mesma sessão de novo substitui a anterior);
3. bloco de estado: só quando NÃO há sessões no mesmo texto. Com sessões, ele é
   ignorado, porque as sessões já reconstroem o histórico com mais detalhe;
4. cartões (=== CARTOES TUTOR v1 === ou um .txt do Anki): por último, para cair nos
   assuntos já com nome. Reimportar atualiza verso e tags e mantém o histórico.

A prévia roda tudo de verdade dentro de uma transação e desfaz no fim: assim a prévia
de cada bloco já enxerga os anteriores (níveis "antes" corretos, concurso criado pelo
edital etc.). A gravação repete os mesmos passos e confirma, tudo ou nada.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from ..db import transacao
from ..formats.edital import ler_edital
from ..formats.estado import ler as ler_estado
from ..formats.anki import ler_cartoes, parece_anki
from ..formats.sessao import ErroFormato, ler_sessao
from ..tempo import hoje as _hoje
from . import cartoes as scart
from . import edital as sed
from . import estado as se
from . import importar_sessao as si

_RE_BLOCO = re.compile(
    r"===\s*(?P<tipo>EDITAL\s+TUTOR\s+v\d+|SESS[AÃ]O\s+TUTOR\s+v\d+|CART[OÕ]ES\s+TUTOR\s+v\d+|"
    r"ESTADO\s+TUTOR[^=]*?)\s*===.*?===\s*FIM\s*===",
    re.IGNORECASE | re.DOTALL)
ORDEM = {"edital": 0, "sessao": 1, "estado": 2, "cartoes": 3}
ROTULOS = {"edital": "Edital", "sessao": "Sessão", "estado": "Bloco de estado", "cartoes": "Cartões"}


@dataclass
class Item:
    tipo: str                 # "edital" | "sessao" | "estado"
    rotulo: str
    previa: object = None     # PreviaEdital | Previa | PreviaEstado
    erros: list[str] = field(default_factory=list)
    resumo: str = ""


@dataclass
class Lote:
    itens: list[Item]
    ignorados: list[str] = field(default_factory=list)

    @property
    def tem_erros(self) -> bool:
        return any(i.erros for i in self.itens)

    @property
    def substituicoes(self) -> list[str]:
        return [i.previa.sessao.id_sessao for i in self.itens
                if i.tipo == "sessao" and i.previa is not None and i.previa.ja_importada]

    @property
    def sessoes(self) -> int:
        return sum(1 for i in self.itens if i.tipo == "sessao")

    @property
    def concurso_nome(self) -> str | None:
        """Nome final do concurso de destino (o edital pode renomear)."""
        for i in self.itens:
            if i.tipo == "edital" and i.previa is not None:
                return i.previa.edital.concurso.get("nome") or i.previa.concurso_nome
        return next((i.previa.concurso_nome for i in self.itens if i.previa is not None), None)


def separar(texto: str) -> list[tuple[str, str]]:
    """Devolve [(tipo, trecho)] na ordem em que aparecem no texto.

    Sem marcadores, tenta reconhecer um JSON solto de sessão ou de edital.
    """
    blocos = []
    for m in _RE_BLOCO.finditer(texto):
        t = m.group("tipo").upper()
        tipo = ("edital" if t.startswith("EDITAL") else "estado" if t.startswith("ESTADO")
                else "cartoes" if t.startswith("CART") else "sessao")
        blocos.append((tipo, m.group(0)))
    if not blocos and parece_anki(texto):  # .txt exportado para o Anki, sem marcadores
        return [("cartoes", texto)]
    if not blocos and texto.strip():
        corpo = re.sub(r"^```(?:json)?\s*|\s*```$", "", texto.strip().lstrip("﻿"))
        try:
            dados = json.loads(corpo)
        except ValueError:
            return []
        if isinstance(dados, dict):
            if "id_sessao" in dados:
                blocos.append(("sessao", corpo))
            elif "disciplinas" in dados or "concurso" in dados:
                blocos.append(("edital", corpo))
    return _cartoes_da_sessao_v2(blocos)


def _cartoes_da_sessao_v2(blocos: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """Sessão v2 traz cartões em linhas "C ..."; viram um bloco CARTOES TUTOR v1 (importado depois)."""
    from ..formats.anki import NotaArq, gerar
    extras = []
    for tipo, trecho in blocos:
        if tipo != "sessao" or not re.search(r"SESS[AÃ]O\s+TUTOR\s+v2", trecho, re.I):
            continue
        try:
            s = ler_sessao(trecho)
        except ErroFormato:
            continue          # o erro aparece no item da sessão
        if s.cartoes:
            pre = f"Concurso {s.concurso}::" if s.concurso else ""
            notas = [NotaArq(texto=t, verso=v, baralho=pre + cod, tags=(tags.split() + [cod])) for cod, tags, t, v
                     in s.cartoes]
            extras.append(("cartoes", "=== CARTOES TUTOR v1 ===\n" + gerar(notas) + "=== FIM ==="))
    return blocos + extras


def _pct(a, q) -> str:
    return f"{a / q:.0%}" if q else "—"


def _resumo_edital(p) -> str:
    e = p.edital
    nomes = sum(1 for d in e.disciplinas for a in d.assuntos if a.nome) + sum(1 for d in e.disciplinas if d.nome)
    partes = [f"{nomes} nomes", f"{len(e.disciplinas)} disciplinas", f"{e.total_assuntos} assuntos"]
    if p.assuntos_novos:
        partes.append(f"{len(p.assuntos_novos)} novos")
    if p.campos:
        partes.append(f"{len(p.campos)} dados do concurso")
    if e.criterios:
        partes.append(f"{len(e.criterios)} critérios de desempate")
    return ", ".join(partes)


def _resumo_sessao(p) -> str:
    s = p.sessao
    partes = [f"{len(s.lotes)} lote(s)", f"{p.total_questoes} questões",
              f"{p.total_acertos} acertos ({_pct(p.total_acertos, p.total_questoes)})"]
    if p.mudancas:
        partes.append(f"{len(p.mudancas)} nível(is)")
    if s.erros:
        partes.append(f"{len(s.erros)} erro(s)")
    if p.tem_divergencias:
        partes.append(f"{sum(1 for m in p.mudancas if m.divergencias)} aviso(s)")
    if p.ja_importada:
        partes.append("substitui a já importada")
    return ", ".join(partes)


def _resumo_estado(p) -> str:
    e = p.estado
    partes = [f"{len(e.niveis)} assuntos", f"{len(p.mudancas)} nível(is) alterado(s)", f"{len(e.lidos)} lidos"]
    if p.assuntos_novos:
        partes.append(f"{len(p.assuntos_novos)} assuntos novos sem nome")
    return ", ".join(partes)


def _resumo_cartoes(p) -> str:
    partes = []
    if p.substituir:
        alcance = "do concurso inteiro" if p.substituir == "tudo" else "dos assuntos do arquivo"
        partes.append(f"SUBSTITUI: exclui {p.excluir_notas} nota(s) antiga(s) ({p.excluir_cartoes} cartões, com o "
                      f"histórico) {alcance}" + (f", mantendo {p.iguais + p.atualizadas} idêntica(s)" if p.iguais + p.atualizadas else ""))
    partes.append(f"{p.novas} nota(s) nova(s) ({p.cartoes_novos} cartões)")
    if p.atualizadas:
        partes.append(f"{p.atualizadas} atualizada(s)")
    if p.iguais:
        partes.append(f"{p.iguais} já existente(s)")
    partes.append(" ".join(f"{k} {v}" for k, v in p.por_assunto.items()))
    if p.assuntos_novos:
        partes.append(f"cria {', '.join(p.assuntos_novos)}")
    return ", ".join(partes)


def _rodar(conn, blocos, concurso_padrao, gravar: bool, hoje, usar_app=None) -> Lote:
    lote = Lote([])
    lidos: list[tuple[str, str, tuple]] = []   # (tipo, trecho, chave de ordem)
    for tipo, trecho in blocos:
        try:
            if tipo == "edital":
                ler_edital(trecho)
                lidos.append((tipo, trecho, ()))
            elif tipo == "sessao":
                s = ler_sessao(trecho)
                lidos.append((tipo, trecho, (s.data, s.id_sessao)))
            elif tipo == "cartoes":
                ler_cartoes(trecho)
                lidos.append((tipo, trecho, ()))
            else:
                e = ler_estado(trecho)
                lidos.append((tipo, trecho, (e.data,) if e.data else ()))
        except ErroFormato as e:
            lote.itens.append(Item(tipo, f"{ROTULOS[tipo]} (não lido)", None, e.mensagens))
    if any(t == "sessao" for t, _, _ in lidos) and any(t == "estado" for t, _, _ in lidos):
        lote.ignorados.append("O bloco de estado foi ignorado: as sessões do mesmo arquivo já reconstroem o "
                              "histórico com mais detalhe. Use-o só para conferir o que o app exporta.")
        lidos = [x for x in lidos if x[0] != "estado"]
    lidos.sort(key=lambda x: (ORDEM[x[0]], x[2]))

    destino = concurso_padrao
    for tipo, trecho, _ in lidos:
        try:
            if tipo == "edital":
                c = ler_edital(trecho).concurso
                p = sed.preparar(conn, trecho, None if (c.get("nome") or c.get("sigla")) else concurso_padrao)
                nome = c.get("nome") or p.concurso_nome
                rot = f"Edital · {nome}" if nome == p.concurso_nome else f"Edital · {p.concurso_nome} → {nome}"
                lote.itens.append(Item("edital", rot, p, resumo=_resumo_edital(p)))
                destino = sed.aplicar(conn, p)
            elif tipo == "sessao":
                p = si.preparar(conn, trecho, concurso_padrao, usar_app)
                rot = f"Sessão {p.sessao.data.strftime('%d/%m')} ({p.sessao.id_sessao})"
                lote.itens.append(Item("sessao", rot, p, resumo=_resumo_sessao(p)))
                si.aplicar(conn, p, criar_assuntos=True, substituir=p.ja_importada)
                destino = conn.execute("SELECT concurso_id FROM sessao WHERE id_externo=?",
                                       (p.sessao.id_sessao,)).fetchone()[0]
            elif tipo == "cartoes":
                p = scart.preparar_importacao(conn, trecho, destino)
                lote.itens.append(Item("cartoes", f"Cartões · {p.concurso_nome}", p, resumo=_resumo_cartoes(p)))
                scart.aplicar_importacao(conn, p)
            else:
                p = se.preparar_importacao(conn, trecho)
                data = p.estado.data.strftime("%d/%m") if p.estado.data else "sem data"
                lote.itens.append(Item("estado", f"Bloco de estado · {data}", p, resumo=_resumo_estado(p)))
                destino = se.aplicar_importacao(conn, p, hoje)
        except (ErroFormato, si.ErroRegra) as e:
            lote.itens.append(Item(tipo, ROTULOS[tipo], None, getattr(e, "mensagens", None) or [str(e)]))
    if gravar and lote.tem_erros:
        raise ErroFormato(["Há blocos com erro; nada foi gravado."])
    return lote


class _Desfazer(Exception):
    pass


def previa(conn, texto: str, concurso_padrao: int | None = None, hoje=None) -> Lote:
    """Simula a importação completa e desfaz. Não grava nada."""
    blocos = separar(texto)
    if not blocos:
        raise ErroFormato(["Não encontrei nenhum bloco do tutor. Os blocos começam com "
                           "=== EDITAL TUTOR v1 ===, === SESSAO TUTOR v1 === (ou v2), === CARTOES TUTOR v1 === ou "
                           "=== ESTADO TUTOR … === e terminam com === FIM ===. Um .txt exportado para o Anki "
                           "também é aceito."])
    resultado: list[Lote] = []
    try:
        with transacao(conn):
            resultado.append(_rodar(conn, blocos, concurso_padrao, False, hoje or _hoje()))
            raise _Desfazer
    except _Desfazer:
        pass
    return resultado[0]


def gravar(conn, texto: str, concurso_padrao: int | None = None, hoje=None, usar_app: set | None = None) -> Lote:
    """Grava tudo numa transação só. usar_app: {"id_sessao:CÓDIGO"} onde vale o nível do app (divergências)."""
    with transacao(conn):
        return _rodar(conn, separar(texto), concurso_padrao, True, hoje or _hoje(), usar_app)
