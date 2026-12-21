"""Arquivo de sessão gerado pelo tutor ao `parar` (formato 6.1).

    === SESSAO TUTOR v1 ===
    { ...json... }
    === FIM ===

Regras: campos extras são aceitos e ignorados; erros são reunidos numa lista com
o caminho do campo, em português, para mostrar todos de uma vez.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import date

VERSAO_SUPORTADA = 1
TIPOS_LOTE = {"lote", "revisao", "misto", "simulado", "diagnostico"}
CONFIANCAS = {"certo", "duvida", "chute", "branco"}
TIPOS_ERRO = {"A", "B", "C", "D"}

_RE_BLOCO = re.compile(
    r"===\s*SESS[AÃ]O\s+TUTOR\s+v(?P<v>\d+)\s*===\s*(?P<json>.*?)\s*===\s*FIM\s*===",
    re.IGNORECASE | re.DOTALL,
)


class ErroFormato(Exception):
    def __init__(self, mensagens: list[str]):
        self.mensagens = mensagens
        super().__init__("\n".join(mensagens))


@dataclass
class RespostaArq:
    n: int | None
    assunto: str | None
    resposta: str | None
    gabarito: str | None
    confianca: str | None
    tipo_erro: str | None

    @property
    def acertou(self) -> bool | None:
        if self.resposta is None or self.gabarito is None:
            return None
        return self.resposta.strip().upper() == self.gabarito.strip().upper()


@dataclass
class LoteArq:
    tipo: str
    assuntos: list[str]
    questoes: int
    acertos: int
    acertos_duvida: int = 0
    acertos_chute: int = 0
    reais: int = 0
    geradas: int = 0
    provas: list[str] = field(default_factory=list)
    pegadinhas: bool | None = None
    respostas: list[RespostaArq] = field(default_factory=list)


@dataclass
class ErroArq:
    assunto: str
    tipo: str | None
    regra: str
    fonte: str | None = None
    recorrente: bool = False


@dataclass
class NivelArq:
    assunto: str
    antes: int | None
    depois: int
    motivo: str | None = None


@dataclass
class RevisaoArq:
    assunto: str
    data: date


@dataclass
class SimuladoArq:
    data: date
    tipo: str
    nota_total: float | None
    disciplinas: dict[str, dict]  # sigla -> {acertos, questoes, tempo_min}
    questoes: int | None = None   # total de questões (v2: total=24/30)
    tempo_min: float | None = None


@dataclass
class BancoArq:
    prova: str
    numeros: list[int]
    assunto: str | None


@dataclass
class SessaoArquivo:
    versao: int
    id_sessao: str
    concurso: str
    data: date
    tipo_dia: str = "normal"
    horas_estudadas: float | None = None
    horas_planejadas: float | None = None
    pomodoros: int | None = None
    lidos: list[str] = field(default_factory=list)
    lotes: list[LoteArq] = field(default_factory=list)
    erros: list[ErroArq] = field(default_factory=list)
    niveis: list[NivelArq] = field(default_factory=list)
    revisoes: list[RevisaoArq] = field(default_factory=list)
    simulados: list[SimuladoArq] = field(default_factory=list)
    banco: list[BancoArq] = field(default_factory=list)
    observacoes: str = ""
    json_bruto: str = ""
    # só no formato compacto (v2): o app calcula os níveis dos assuntos sem "niveis:" explícito
    calcular_niveis: bool = False
    teorias: list[str] = field(default_factory=list)          # teorias (PDF) entregues no dia
    cartoes: list[tuple[str, str, str, str]] = field(default_factory=list)   # (assunto, tags, texto, verso)

    def codigos_citados(self) -> set[str]:
        cods = set(self.lidos)
        for l in self.lotes:
            cods.update(l.assuntos)
            cods.update(r.assunto for r in l.respostas if r.assunto)
        cods.update(e.assunto for e in self.erros)
        cods.update(n.assunto for n in self.niveis)
        cods.update(r.assunto for r in self.revisoes)
        cods.update(b.assunto for b in self.banco if b.assunto)
        return {c for c in cods if c}


def extrair_json(texto: str) -> tuple[str, int | None]:
    """Devolve (json, versão do marcador). Sem marcadores, tenta o texto inteiro."""
    texto = texto.lstrip("﻿")
    m = _RE_BLOCO.search(texto)
    corpo, versao = (m.group("json"), int(m.group("v"))) if m else (texto, None)
    corpo = corpo.strip()
    # Tolera cercas de código coladas do chat: ```json ... ```
    corpo = re.sub(r"^```(?:json)?\s*", "", corpo)
    corpo = re.sub(r"\s*```$", "", corpo)
    return corpo, versao


class _V:
    """Coletor de erros de validação com caminho do campo."""

    def __init__(self):
        self.erros: list[str] = []

    def err(self, caminho: str, msg: str):
        self.erros.append(f"{caminho}: {msg}")

    def texto(self, d: dict, chave: str, caminho: str, obrig=True, padrao=None):
        v = d.get(chave)
        if v is None or (isinstance(v, str) and not v.strip()):
            if obrig:
                self.err(f"{caminho}{chave}", "campo obrigatório ausente")
            return padrao
        if not isinstance(v, (str, int, float)):
            self.err(f"{caminho}{chave}", "deveria ser texto")
            return padrao
        return str(v).strip()

    def inteiro(self, d: dict, chave: str, caminho: str, obrig=True, padrao=0, minimo=0, maximo=None):
        v = d.get(chave)
        if v is None:
            if obrig:
                self.err(f"{caminho}{chave}", "campo obrigatório ausente")
            return padrao
        if isinstance(v, bool) or not isinstance(v, (int, float)) or int(v) != v:
            self.err(f"{caminho}{chave}", f"deveria ser número inteiro (veio {v!r})")
            return padrao
        v = int(v)
        if minimo is not None and v < minimo:
            self.err(f"{caminho}{chave}", f"não pode ser menor que {minimo}")
        if maximo is not None and v > maximo:
            self.err(f"{caminho}{chave}", f"não pode ser maior que {maximo}")
        return v

    def numero(self, d: dict, chave: str, caminho: str, obrig=False):
        v = d.get(chave)
        if v is None:
            if obrig:
                self.err(f"{caminho}{chave}", "campo obrigatório ausente")
            return None
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            self.err(f"{caminho}{chave}", f"deveria ser número (veio {v!r})")
            return None
        if v < 0:
            self.err(f"{caminho}{chave}", "não pode ser negativo")
        return float(v)

    def data(self, d: dict, chave: str, caminho: str, obrig=True):
        v = d.get(chave)
        if v is None:
            if obrig:
                self.err(f"{caminho}{chave}", "campo obrigatório ausente")
            return None
        try:
            return date.fromisoformat(str(v)[:10])
        except ValueError:
            self.err(f"{caminho}{chave}", f"data inválida {v!r} (use AAAA-MM-DD)")
            return None

    def lista(self, d: dict, chave: str, caminho: str) -> list:
        v = d.get(chave)
        if v is None:
            return []
        if not isinstance(v, list):
            self.err(f"{caminho}{chave}", "deveria ser uma lista [...]")
            return []
        return v

    def objeto(self, item, caminho: str) -> dict | None:
        if not isinstance(item, dict):
            self.err(caminho, "deveria ser um objeto {...}")
            return None
        return item


def _cod(v) -> str:
    return str(v).strip().upper()


def ler_sessao(texto: str) -> SessaoArquivo:
    """Lê e valida. Levanta ErroFormato com todas as mensagens encontradas."""
    m = _RE_BLOCO.search(texto.lstrip("\ufeff"))
    if m and m.group("v") == "2":
        from .sessao_v2 import ler_sessao_v2
        return ler_sessao_v2(m.group("json"))
    corpo, versao_marcador = extrair_json(texto)
    if not corpo:
        raise ErroFormato(["O arquivo está vazio."])
    try:
        dados = json.loads(corpo)
    except json.JSONDecodeError as e:
        raise ErroFormato([
            f"JSON inválido na linha {e.lineno}, coluna {e.colno}: {e.msg}.",
            "Confira se o bloco foi copiado inteiro, de '=== SESSAO TUTOR v1 ===' até '=== FIM ==='.",
        ]) from None
    if not isinstance(dados, dict):
        raise ErroFormato(["O conteúdo deveria ser um objeto JSON { ... }."])

    v = _V()
    versao = dados.get("versao", versao_marcador)
    if versao is None:
        v.err("versao", "campo obrigatório ausente")
    elif versao != VERSAO_SUPORTADA:
        v.err("versao", f"versão {versao} não suportada por este app (aceita {VERSAO_SUPORTADA}). "
                        "Atualize o Nivela.")

    s = SessaoArquivo(
        versao=versao or 0,
        id_sessao=v.texto(dados, "id_sessao", "") or "",
        concurso=v.texto(dados, "concurso", "") or "",
        data=v.data(dados, "data", "") or date.min,
        json_bruto=corpo,
    )
    tipo_dia = (v.texto(dados, "tipo_dia", "", obrig=False, padrao="normal") or "normal").lower()
    tipo_dia = {"dia leve": "leve", "dia_leve": "leve"}.get(tipo_dia, tipo_dia)
    if tipo_dia not in ("normal", "leve"):
        v.err("tipo_dia", f"use 'normal' ou 'leve' (veio {tipo_dia!r})")
    s.tipo_dia = tipo_dia
    s.horas_estudadas = v.numero(dados, "horas_estudadas", "")
    s.horas_planejadas = v.numero(dados, "horas_planejadas", "")
    s.pomodoros = v.inteiro(dados, "pomodoros", "", obrig=False, padrao=None)
    s.observacoes = v.texto(dados, "observacoes", "", obrig=False, padrao="") or ""
    s.lidos = [_cod(c) for c in v.lista(dados, "lidos", "") if str(c).strip()]

    for i, item in enumerate(v.lista(dados, "lotes", "")):
        p = f"lotes[{i}]."
        d = v.objeto(item, p[:-1])
        if d is None:
            continue
        tipo = (v.texto(d, "tipo", p, obrig=False, padrao="lote") or "lote").lower()
        if tipo not in TIPOS_LOTE:
            v.err(p + "tipo", f"tipo desconhecido {tipo!r} (use: {', '.join(sorted(TIPOS_LOTE))})")
        assuntos = d.get("assuntos")
        if isinstance(assuntos, str):
            assuntos = [assuntos]
        if not isinstance(assuntos, list) or not assuntos:
            v.err(p + "assuntos", "informe ao menos um código de assunto")
            assuntos = []
        q = v.inteiro(d, "questoes", p, minimo=1)
        a = v.inteiro(d, "acertos", p)
        du = v.inteiro(d, "acertos_duvida", p, obrig=False)
        ch = v.inteiro(d, "acertos_chute", p, obrig=False)
        if a > q:
            v.err(p + "acertos", f"{a} acertos em {q} questões")
        if du + ch > a:
            v.err(p + "acertos_duvida", "acertos com dúvida + no chute passam do total de acertos")
        origem = d.get("origem") or {}
        if not isinstance(origem, dict):
            v.err(p + "origem", "deveria ser um objeto {...}")
            origem = {}
        peg = d.get("pegadinhas")
        lote = LoteArq(
            tipo=tipo, assuntos=[_cod(c) for c in assuntos], questoes=q, acertos=a,
            acertos_duvida=du, acertos_chute=ch,
            reais=v.inteiro(origem, "reais", p + "origem.", obrig=False),
            geradas=v.inteiro(origem, "geradas", p + "origem.", obrig=False),
            provas=[str(x) for x in (origem.get("provas") or []) if x],
            pegadinhas=bool(peg) if peg is not None else None,
        )
        for j, r in enumerate(v.lista(d, "respostas", p)):
            pr = f"{p}respostas[{j}]."
            rd = v.objeto(r, pr[:-1])
            if rd is None:
                continue
            conf = rd.get("confianca")
            if conf is not None and conf not in CONFIANCAS:
                v.err(pr + "confianca", f"use {', '.join(sorted(CONFIANCAS))}")
                conf = None
            te = rd.get("tipo_erro")
            if te is not None and str(te).upper() not in TIPOS_ERRO:
                v.err(pr + "tipo_erro", "use A, B, C ou D")
                te = None
            lote.respostas.append(RespostaArq(
                n=v.inteiro(rd, "n", pr, obrig=False, padrao=None, minimo=1),
                assunto=_cod(rd["assunto"]) if rd.get("assunto") else None,
                resposta=str(rd["resposta"]) if rd.get("resposta") is not None else None,
                gabarito=str(rd["gabarito"]) if rd.get("gabarito") is not None else None,
                confianca=conf,
                tipo_erro=str(te).upper() if te else None,
            ))
        s.lotes.append(lote)

    for i, item in enumerate(v.lista(dados, "erros", "")):
        p = f"erros[{i}]."
        d = v.objeto(item, p[:-1])
        if d is None:
            continue
        tipo = d.get("tipo")
        if tipo is not None and str(tipo).upper() not in TIPOS_ERRO:
            v.err(p + "tipo", "use A, B, C ou D")
            tipo = None
        s.erros.append(ErroArq(
            assunto=_cod(v.texto(d, "assunto", p) or ""),
            tipo=str(tipo).upper() if tipo else None,
            regra=v.texto(d, "regra", p) or "",
            fonte=v.texto(d, "fonte", p, obrig=False),
            recorrente=bool(d.get("recorrente", False)),
        ))

    for i, item in enumerate(v.lista(dados, "niveis", "")):
        p = f"niveis[{i}]."
        d = v.objeto(item, p[:-1])
        if d is None:
            continue
        s.niveis.append(NivelArq(
            assunto=_cod(v.texto(d, "assunto", p) or ""),
            antes=v.inteiro(d, "antes", p, obrig=False, padrao=None, maximo=4),
            depois=v.inteiro(d, "depois", p, maximo=4),
            motivo=v.texto(d, "motivo", p, obrig=False),
        ))

    for i, item in enumerate(v.lista(dados, "revisoes_agendadas", "")):
        p = f"revisoes_agendadas[{i}]."
        d = v.objeto(item, p[:-1])
        if d is None:
            continue
        dt = v.data(d, "data", p)
        cod = v.texto(d, "assunto", p)
        if dt and cod:
            s.revisoes.append(RevisaoArq(_cod(cod), dt))

    for i, item in enumerate(v.lista(dados, "simulados", "")):
        p = f"simulados[{i}]."
        d = v.objeto(item, p[:-1])
        if d is None:
            continue
        disc = d.get("disciplinas") or d.get("por_disciplina") or {}
        if not isinstance(disc, dict):
            v.err(p + "disciplinas", 'use {"LP": {"acertos": 12, "questoes": 15}, ...}')
            disc = {}
        norm = {}
        for sig, val in disc.items():
            if isinstance(val, (int, float)):
                val = {"acertos": val}
            if not isinstance(val, dict):
                v.err(f"{p}disciplinas.{sig}", "valor inválido")
                continue
            norm[str(sig).upper()] = val
        s.simulados.append(SimuladoArq(
            data=v.data(d, "data", p, obrig=False) or s.data,
            tipo=str(d.get("tipo") or "completo"),
            nota_total=v.numero(d, "nota_total", p),
            disciplinas=norm,
            questoes=d.get("questoes") if isinstance(d.get("questoes"), int) else None,
            tempo_min=v.numero(d, "tempo_min", p),
        ))

    for i, item in enumerate(v.lista(dados, "questoes_banco_usadas", "")):
        p = f"questoes_banco_usadas[{i}]."
        d = v.objeto(item, p[:-1])
        if d is None:
            continue
        nums = d.get("numeros") or []
        if not isinstance(nums, list) or not all(isinstance(n, int) and not isinstance(n, bool) for n in nums):
            v.err(p + "numeros", "deveria ser uma lista de números inteiros")
            nums = []
        s.banco.append(BancoArq(
            prova=v.texto(d, "prova", p) or "",
            numeros=nums,
            assunto=_cod(d["assunto"]) if d.get("assunto") else None,
        ))

    if v.erros:
        raise ErroFormato(v.erros)
    return s
