"""Bloco de estado do tutor (formato 6.2): gerar e ler.

    === ESTADO TUTOR IBGE ===
    data: 2026-12-10 | dias_restantes: 52 | meta: 48/60
    niveis: LP1=2 LP2=1 MAT1=2 CT1=2 CT15=0
    lidos: CT1 CT2
    ultima_revisao: CT12=2026-12-08
    revisar_hoje: CT12 LP3
    erros_recorrentes: [CT12: data de referência é 31/12/2026] [LP5: crase antes de verbo]
    simulados: [2026-12-06: total=41 LP=12 MAT=10 CT=19]
    foco_atual: CT7
    observacoes: texto livre
    === FIM ===

A leitura é tolerante: aceita a linha de simulados também como "41 LP=12…" ou "41 12/10/19"
(ordem das disciplinas), datas em DD/MM/AAAA e observações em várias linhas.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime

from .sessao import ErroFormato

CHAVES = ("data", "dias_restantes", "meta", "niveis", "lidos", "ultima_revisao", "revisar_hoje",
          "erros_recorrentes", "simulados", "foco_atual", "observacoes")

_RE_INICIO = re.compile(r"===\s*ESTADO\s+TUTOR\s*(?P<nome>[^=]*?)\s*===", re.IGNORECASE)
_RE_FIM = re.compile(r"===\s*FIM\s*===", re.IGNORECASE)
_RE_CHAVE = re.compile(r"^\s*(?P<k>[a-z_]+)\s*:\s*(?P<v>.*)$", re.IGNORECASE)
_RE_COD = r"[A-Za-zÀ-ÿ]+\d+[A-Za-z]?"


@dataclass
class SimuladoEstado:
    data: date
    total: float | None
    por_disciplina: dict[str, float] = field(default_factory=dict)
    posicional: list[float] = field(default_factory=list)  # quando vier "12/10/19"


@dataclass
class ErroRecorrente:
    assunto: str
    texto: str


@dataclass
class EstadoTutor:
    nome: str = ""
    data: date | None = None
    dias_restantes: int | None = None
    meta: float | None = None
    total: int | None = None
    niveis: dict[str, int] = field(default_factory=dict)
    lidos: list[str] = field(default_factory=list)
    ultima_revisao: dict[str, date] = field(default_factory=dict)
    revisar_hoje: list[str] = field(default_factory=list)
    erros_recorrentes: list[ErroRecorrente] = field(default_factory=list)
    simulados: list[SimuladoEstado] = field(default_factory=list)
    foco_atual: list[str] = field(default_factory=list)
    observacoes: str = ""
    avisos: list[str] = field(default_factory=list)


def _num(x: float | None) -> str:
    if x is None:
        return "?"
    return str(int(x)) if float(x).is_integer() else f"{x:g}".replace(".", ",")


def gerar(e: EstadoTutor) -> str:
    """Monta o texto do bloco. A ordem dos códigos é a recebida (o serviço já ordena)."""
    cab = []
    if e.data:
        cab.append(f"data: {e.data.isoformat()}")
    if e.dias_restantes is not None:
        cab.append(f"dias_restantes: {e.dias_restantes}")
    if e.meta is not None:
        cab.append(f"meta: {_num(e.meta)}/{e.total if e.total is not None else '?'}")
    linhas = [f"=== ESTADO TUTOR {e.nome.upper()} ===".replace("  ", " "), " | ".join(cab)]
    linhas.append("niveis: " + " ".join(f"{c}={n}" for c, n in e.niveis.items()))
    linhas.append("lidos: " + " ".join(e.lidos))
    linhas.append("ultima_revisao: " + " ".join(f"{c}={d.isoformat()}" for c, d in e.ultima_revisao.items()))
    linhas.append("revisar_hoje: " + " ".join(e.revisar_hoje))
    linhas.append("erros_recorrentes: " + " ".join(
        f"[{x.assunto}: {_limpar(x.texto)}]" for x in e.erros_recorrentes))
    sims = []
    for s in e.simulados:
        partes = [f"{s.data.isoformat()}: total={_num(s.total)}"]
        partes += [f"{sig}={_num(v)}" for sig, v in s.por_disciplina.items()]
        sims.append("[" + " ".join(partes) + "]")
    linhas.append("simulados: " + " ".join(sims))
    linhas.append("foco_atual: " + " ".join(e.foco_atual))
    linhas.append("observacoes: " + (e.observacoes.strip().replace("\n", " ") if e.observacoes else ""))
    linhas.append("=== FIM ===")
    return "\n".join(linhas) + "\n"


def _limpar(t: str) -> str:
    return " ".join(t.replace("[", "(").replace("]", ")").split())


def _data(s: str) -> date | None:
    s = s.strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d/%m/%y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    return None


def _float(s: str) -> float | None:
    try:
        return float(s.replace(",", "."))
    except ValueError:
        return None


def ler(texto: str) -> EstadoTutor:
    texto = texto.lstrip("﻿")
    m = _RE_INICIO.search(texto)
    if not m:
        raise ErroFormato(["Não encontrei o cabeçalho '=== ESTADO TUTOR ... ==='."])
    corpo = texto[m.end():]
    fim = _RE_FIM.search(corpo)
    if fim:
        corpo = corpo[:fim.start()]
    e = EstadoTutor(nome=m.group("nome").strip())

    # Junta as linhas por chave; linhas sem chave continuam o campo anterior.
    campos: dict[str, str] = {}
    atual = None
    for linha in corpo.splitlines():
        if not linha.strip():
            continue
        partes = [p for p in linha.split("|")] if "|" in linha else [linha]
        reconhecida = False
        for p in partes:
            mk = _RE_CHAVE.match(p)
            if mk and mk.group("k").lower() in CHAVES:
                atual = mk.group("k").lower()
                campos[atual] = (campos.get(atual, "") + " " + mk.group("v")).strip()
                reconhecida = True
            elif mk and len(partes) == 1:
                e.avisos.append(f"Campo desconhecido ignorado: {mk.group('k')}")
                atual = None
                reconhecida = True
        if not reconhecida and atual:
            sep = "\n" if atual == "observacoes" else " "
            campos[atual] = campos[atual] + sep + linha.strip()

    if "data" in campos:
        e.data = _data(campos["data"])
        if e.data is None:
            e.avisos.append(f"Data não reconhecida: {campos['data']!r}")
    if "dias_restantes" in campos:
        mm = re.search(r"-?\d+", campos["dias_restantes"])
        e.dias_restantes = int(mm.group()) if mm else None
    if "meta" in campos:
        mm = re.match(r"\s*([\d.,]+)\s*(?:/\s*(\d+))?", campos["meta"])
        if mm:
            e.meta = _float(mm.group(1))
            e.total = int(mm.group(2)) if mm.group(2) else None

    for cod, n in re.findall(rf"({_RE_COD})\s*=\s*(\d)", campos.get("niveis", "")):
        nivel = int(n)
        if nivel > 4:
            e.avisos.append(f"Nível {nivel} de {cod} fora da escala; ignorado.")
            continue
        e.niveis[cod.upper()] = nivel
    e.lidos = [c.upper() for c in re.findall(_RE_COD, campos.get("lidos", ""))]
    for cod, d in re.findall(rf"({_RE_COD})\s*=\s*([\d/\-]+)", campos.get("ultima_revisao", "")):
        dt = _data(d)
        if dt:
            e.ultima_revisao[cod.upper()] = dt
        else:
            e.avisos.append(f"Data de revisão inválida para {cod}: {d}")
    e.revisar_hoje = [c.upper() for c in re.findall(_RE_COD, campos.get("revisar_hoje", ""))]
    e.foco_atual = [c.upper() for c in re.findall(_RE_COD, campos.get("foco_atual", ""))]
    e.observacoes = campos.get("observacoes", "").strip()

    er = campos.get("erros_recorrentes", "").strip()
    itens = re.findall(r"\[([^\]]+)\]", er) if "[" in er else [x for x in er.split(";") if x.strip()]
    for it in itens:
        mm = re.match(rf"\s*({_RE_COD})\s*[:\-–]\s*(.+)", it, re.DOTALL)
        if mm:
            e.erros_recorrentes.append(ErroRecorrente(mm.group(1).upper(), " ".join(mm.group(2).split())))
        elif it.strip():
            e.avisos.append(f"Erro recorrente sem código de assunto: {it.strip()!r}")

    for it in re.findall(r"\[([^\]]+)\]", campos.get("simulados", "")):
        mm = re.match(r"\s*([\d/\-]+)\s*:\s*(.*)", it)
        dt = _data(mm.group(1)) if mm else None
        if not dt:
            e.avisos.append(f"Simulado sem data válida: {it!r}")
            continue
        resto = mm.group(2).split()
        sim = SimuladoEstado(data=dt, total=None)
        if resto and "=" not in resto[0] and "/" not in resto[0]:  # formato antigo: "41 LP=12 ..."
            sim.total = _float(resto.pop(0))
        for tok in resto:
            if "=" in tok:
                sig, val = tok.split("=", 1)
                v = _float(val)
                if v is None:
                    continue
                if sig.lower() == "total":
                    sim.total = v
                else:
                    sim.por_disciplina[sig.upper()] = v
            elif "/" in tok:
                sim.posicional = [x for x in (_float(p) for p in tok.split("/")) if x is not None]
        e.simulados.append(sim)

    if not e.niveis and not e.lidos:
        raise ErroFormato(["O bloco não tem níveis nem lidos; confira se foi colado inteiro."])
    return e
