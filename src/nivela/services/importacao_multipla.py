"""Importar vários blocos de uma vez (edital + várias sessões) numa colagem só.

A prévia roda tudo de verdade dentro de uma transação e desfaz no fim: assim a prévia
de cada sessão já enxerga o edital e as sessões anteriores (níveis "antes" corretos).
A gravação repete os mesmos passos e confirma, tudo ou nada.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from ..db import transacao
from ..formats.edital import ler_edital
from ..formats.sessao import ErroFormato, ler_sessao
from . import edital as sed
from . import importar_sessao as si

_RE_BLOCO = re.compile(
    r"===\s*(?P<tipo>EDITAL\s+TUTOR\s+v\d+|SESS[AÃ]O\s+TUTOR\s+v\d+|ESTADO\s+TUTOR[^=]*?)\s*===.*?===\s*FIM\s*===",
    re.IGNORECASE | re.DOTALL)


@dataclass
class Item:
    tipo: str                 # "edital" | "sessao"
    rotulo: str
    previa: object = None     # PreviaEdital | Previa
    erros: list[str] = field(default_factory=list)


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


def separar(texto: str) -> list[tuple[str, str]]:
    """Devolve [(tipo, trecho)] na ordem em que aparecem no texto."""
    blocos = []
    for m in _RE_BLOCO.finditer(texto):
        t = m.group("tipo").upper()
        tipo = "edital" if t.startswith("EDITAL") else "estado" if t.startswith("ESTADO") else "sessao"
        blocos.append((tipo, m.group(0)))
    return blocos


def eh_multiplo(texto: str) -> bool:
    """Há mais de um bloco, ou um edital junto de sessão: usar a importação múltipla."""
    tipos = [t for t, _ in separar(texto)]
    return len(tipos) > 1 or any(t != "sessao" for t in tipos)


def _tem_nome(trecho: str) -> bool:
    e = ler_edital(trecho)
    return bool(e.concurso.get("nome") or e.concurso.get("sigla"))


class _Desfazer(Exception):
    pass


def _rodar(conn, blocos, concurso_padrao, gravar: bool) -> Lote:
    lote = Lote([])
    editais, sessoes = [], []
    for tipo, trecho in blocos:
        if tipo == "estado":
            lote.ignorados.append("Bloco de estado ignorado: as sessões já trazem o histórico. "
                                  "Se precisar dele, use a aba Bloco de estado.")
            continue
        try:
            if tipo == "edital":
                ler_edital(trecho)
                editais.append(trecho)
            else:
                s = ler_sessao(trecho)
                sessoes.append((s.data, s.id_sessao, trecho))
        except ErroFormato as e:
            rotulo = "Edital" if tipo == "edital" else "Sessão (não lida)"
            lote.itens.append(Item(tipo, rotulo, None, e.mensagens))
    sessoes.sort(key=lambda x: (x[0], x[1]))

    for trecho in editais:
        try:
            p = sed.preparar(conn, trecho, concurso_padrao if len(editais) == 1 and not _tem_nome(trecho) else None)
        except (ErroFormato, sed.ErroRegra) as e:
            lote.itens.append(Item("edital", "Edital", None, getattr(e, "mensagens", None) or [str(e)]))
            continue
        lote.itens.append(Item("edital", f"Edital · {p.concurso_nome}", p))
        sed.aplicar(conn, p)
    for data, ident, trecho in sessoes:
        try:
            p = si.preparar(conn, trecho, concurso_padrao)
        except (ErroFormato, si.ErroRegra) as e:
            lote.itens.append(Item("sessao", f"Sessão {data.strftime('%d/%m/%Y')} ({ident})", None,
                                   getattr(e, "mensagens", None) or [str(e)]))
            continue
        lote.itens.append(Item("sessao", f"Sessão {data.strftime('%d/%m/%Y')} ({ident})", p))
        si.aplicar(conn, p, criar_assuntos=True, substituir=p.ja_importada)
    if gravar and lote.tem_erros:
        raise ErroFormato(["Há blocos com erro; nada foi gravado."])
    return lote


def previa(conn, texto: str, concurso_padrao: int | None = None) -> Lote:
    """Simula a importação completa e desfaz. Não grava nada."""
    blocos = separar(texto)
    if not blocos:
        raise ErroFormato(["Não encontrei nenhum bloco (=== EDITAL TUTOR v1 ===, === SESSAO TUTOR v1 === …)."])
    resultado: list[Lote] = []
    try:
        with transacao(conn):
            resultado.append(_rodar(conn, blocos, concurso_padrao, gravar=False))
            raise _Desfazer
    except _Desfazer:
        pass
    return resultado[0]


def gravar(conn, texto: str, concurso_padrao: int | None = None) -> Lote:
    """Grava tudo numa transação só."""
    with transacao(conn):
        return _rodar(conn, separar(texto), concurso_padrao, gravar=True)
