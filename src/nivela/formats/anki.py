"""Arquivo de texto do Anki (2.1.55+) com notas Cloze, para importar e exportar.

    #separator:semicolon
    #html:true
    #notetype:Cloze
    #columns:Text;Back Extra;Deck;Tags
    #deck column:3
    #tags column:4
    O IBGE foi fundado em {{c1::1936}}.;Apostila p. 4;Concurso IBGE Recenseador::Conhecimentos Técnicos::CT1;IBGE CT1

No app, o mesmo conteúdo pode vir dentro de um bloco === CARTOES TUTOR v1 === … === FIM ===.
O assunto sai do último trecho do baralho (…::CT1 → assunto CT1).
"""
from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass, field

from ..domain import cloze
from .sessao import ErroFormato

SEPARADORES = {"semicolon": ";", "tab": "\t", "comma": ",", "pipe": "|", "space": " ", "colon": ":"}
_RE_BLOCO = re.compile(r"===\s*CART[OÕ]ES\s+TUTOR\s+v\d+\s*===\s*(?P<corpo>.*?)\s*===\s*FIM\s*===",
                       re.IGNORECASE | re.DOTALL)
_RE_COD = re.compile(r"^[A-Za-zÀ-ÿ]+\d+[A-Za-z]?$")


@dataclass
class NotaArq:
    texto: str
    verso: str = ""
    baralho: str = ""
    tags: list[str] = field(default_factory=list)
    linha: int = 0

    @property
    def codigo(self) -> str | None:
        """Código do assunto: último trecho do baralho, se tiver o formato LP1, CT12…"""
        ult = self.baralho.split("::")[-1].strip() if self.baralho else ""
        return ult.upper() if _RE_COD.match(ult) else None

    @property
    def concurso(self) -> str | None:
        """Primeiro trecho do baralho, sem o prefixo "Concurso"."""
        if "::" not in self.baralho:
            return None
        prim = self.baralho.split("::")[0].strip()
        return re.sub(r"^concurso\s+", "", prim, flags=re.I) or None


@dataclass
class ArquivoCartoes:
    notas: list[NotaArq]
    avisos: list[str] = field(default_factory=list)
    substituir: str | None = None     # "assuntos" ou "tudo" (cabeçalho #substituir:)


SUBSTITUIR = ("assuntos", "tudo")


def parece_anki(texto: str) -> bool:
    return bool(re.search(r"^#(separator|notetype|columns):", texto, re.M | re.I))


def ler_cartoes(texto: str) -> ArquivoCartoes:
    texto = texto.lstrip("﻿")
    m = _RE_BLOCO.search(texto)
    if m:
        texto = m.group("corpo")
    cab: dict[str, str] = {}
    linhas = texto.splitlines()
    corpo_ini = 0
    for i, l in enumerate(linhas):
        if l.startswith("#"):
            if ":" in l:
                k, v = l[1:].split(":", 1)
                cab[k.strip().lower()] = v.strip()
            corpo_ini = i + 1
        elif l.strip():
            break
        else:
            corpo_ini = i + 1
    substituir = cab.get("substituir", "").strip().lower() or None
    if substituir is not None and substituir not in SUBSTITUIR:
        raise ErroFormato([f"#substituir:{cab['substituir']} não existe. Use #substituir:assuntos (troca os "
                           "cartões dos assuntos presentes no arquivo) ou #substituir:tudo (troca todos os "
                           "cartões do concurso)."])
    sep = cab.get("separator", "semicolon").lower()
    sep = SEPARADORES.get(sep, sep[:1] or ";")
    if cab.get("notetype", "cloze").lower() != "cloze":
        raise ErroFormato([f"O arquivo é do tipo de nota “{cab.get('notetype')}”. O Nivela importa só Cloze."])
    colunas = [c.strip().lower() for c in cab.get("columns", "Text;Back Extra").split(sep)] if "columns" in cab \
        else ["text", "back extra"]
    idx_texto = next((i for i, c in enumerate(colunas) if c in ("text", "texto", "frente")), 0)
    idx_verso = next((i for i, c in enumerate(colunas) if c in ("back extra", "extra", "verso")), 1)
    idx_deck = int(cab["deck column"]) - 1 if cab.get("deck column", "").isdigit() else \
        next((i for i, c in enumerate(colunas) if c in ("deck", "baralho")), None)
    idx_tags = int(cab["tags column"]) - 1 if cab.get("tags column", "").isdigit() else \
        next((i for i, c in enumerate(colunas) if c == "tags"), None)

    notas, avisos, erros = [], [], []
    leitor = csv.reader(io.StringIO("\n".join(linhas[corpo_ini:])), delimiter=sep, quotechar='"')
    for n, campos in enumerate(leitor, start=corpo_ini + 1):
        if not campos or not any(c.strip() for c in campos):
            continue
        pega = lambda i: campos[i].strip() if i is not None and i < len(campos) else ""
        texto_nota = pega(idx_texto)
        if not cloze.valido(texto_nota):
            erros.append(f"linha {n}: sem lacuna {{{{c1::...}}}}: {cloze.texto_puro(texto_nota)[:60]!r}")
            continue
        nota = NotaArq(texto=texto_nota, verso=pega(idx_verso), baralho=pega(idx_deck),
                       tags=pega(idx_tags).split(), linha=n)
        if not nota.codigo:
            avisos.append(f"linha {n}: o baralho “{nota.baralho or '(vazio)'}” não termina num código de assunto "
                          "(ex.: …::CT1); o cartão fica sem assunto.")
        notas.append(nota)
    if erros:
        raise ErroFormato(erros[:20])
    if not notas:
        raise ErroFormato(["Nenhum cartão encontrado no arquivo."])
    return ArquivoCartoes(notas, avisos, substituir)


def gerar(notas: list[NotaArq]) -> str:
    """Texto que o Anki importa sozinho, criando os baralhos que não existirem."""
    buf = io.StringIO()
    buf.write("#separator:semicolon\n#html:true\n#notetype:Cloze\n#columns:Text;Back Extra;Deck;Tags\n"
              "#deck column:3\n#tags column:4\n")
    w = csv.writer(buf, delimiter=";", quotechar='"', quoting=csv.QUOTE_MINIMAL, lineterminator="\n")
    for n in notas:
        limpa = lambda t: (t or "").replace("\r\n", "<br>").replace("\n", "<br>")
        w.writerow([limpa(n.texto), limpa(n.verso), n.baralho, " ".join(n.tags)])
    return buf.getvalue()
