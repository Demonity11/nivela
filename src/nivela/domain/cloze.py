"""Cloze no formato do Anki: {{c1::resposta}} ou {{c1::resposta::dica}}.

Cada número de lacuna gera um cartão. No cartão cN, as lacunas cN ficam escondidas
e as outras aparecem com a resposta (como no Anki).
"""
from __future__ import annotations

import hashlib
import re
import unicodedata

_RE = re.compile(r"\{\{c(\d+)::(.*?)(?:::(.*?))?\}\}", re.DOTALL)
COR = "#2563EB"


def numeros(texto: str) -> list[int]:
    return sorted({int(m.group(1)) for m in _RE.finditer(texto or "")})


def valido(texto: str) -> bool:
    return bool(numeros(texto))


def frente(texto: str, n: int) -> str:
    """HTML da pergunta do cartão n."""
    def troca(m):
        if int(m.group(1)) == n:
            dica = m.group(3)
            return f"<b style='color:{COR}'>[{dica if dica else '...'}]</b>"
        return m.group(2)
    return _RE.sub(troca, texto)


def verso(texto: str, n: int) -> str:
    """HTML da resposta do cartão n (lacuna revelada e destacada)."""
    def troca(m):
        if int(m.group(1)) == n:
            return f"<b style='color:{COR}'>{m.group(2)}</b>"
        return m.group(2)
    return _RE.sub(troca, texto)


def texto_puro(texto: str) -> str:
    """Sem marcação de cloze e sem HTML: para busca e listas."""
    t = _RE.sub(lambda m: m.group(2), texto or "")
    t = re.sub(r"<br\s*/?>", " ", t, flags=re.I)
    t = re.sub(r"<[^>]+>", "", t)
    return " ".join(t.split())


def chave(texto: str, codigo_assunto: str | None) -> str:
    """Identidade da nota para não duplicar na reimportação: texto normalizado + assunto."""
    t = unicodedata.normalize("NFC", texto or "")
    t = re.sub(r"<br\s*/?>", " ", t, flags=re.I)
    t = " ".join(t.split()).casefold()
    return hashlib.sha256(f"{(codigo_assunto or '').upper()}|{t}".encode("utf-8")).hexdigest()[:32]
