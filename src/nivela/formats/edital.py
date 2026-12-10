"""Edital estruturado (formato 6.3): dados do concurso, disciplinas e assuntos com nome.

    === EDITAL TUTOR v1 ===
    { "versao": 1, "concurso": {...}, "disciplinas": [ {..., "assuntos": [...]}, ... ] }
    === FIM ===

Tudo é opcional, exceto a sigla de cada disciplina e o código de cada assunto: o app só
atualiza o que vier preenchido. Campos extras são ignorados.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from ..domain.prioridade import sigla_do_codigo
from .sessao import ErroFormato, _V

VERSAO_SUPORTADA = 1
_RE_BLOCO = re.compile(r"===\s*EDITAL\s+TUTOR\s+v(?P<v>\d+)\s*===\s*(?P<json>.*?)\s*===\s*FIM\s*===",
                       re.IGNORECASE | re.DOTALL)

# campo do arquivo -> (coluna no banco, tipo)
CAMPOS_CONCURSO = {
    "nome": "texto", "sigla": "texto", "orgao": "texto", "cargo": "texto", "banca": "texto",
    "escolaridade": "texto", "data_prova": "data", "hora_prova": "hora", "duracao_min": "inteiro",
    "total_questoes": "inteiro", "alternativas": "inteiro", "nota_minima": "numero", "meta_nota": "numero",
    "desconto_erro": "bool", "link_edital": "texto", "observacoes": "texto",
}


@dataclass
class AssuntoEdital:
    codigo: str
    nome: str | None = None
    paginas: str | None = None
    estrela: bool | None = None
    questoes_estimadas: float | None = None
    meta: int | None = None


@dataclass
class DisciplinaEdital:
    sigla: str
    nome: str | None = None
    questoes: int | None = None
    peso: float | None = None
    minimo: float | None = None
    cor: str | None = None
    assuntos: list[AssuntoEdital] = field(default_factory=list)


@dataclass
class EditalArquivo:
    concurso: dict
    criterios: list[tuple[str, str | None]] | None   # (descrição, sigla da disciplina)
    datas: list[tuple[str, str, str | None]] | None  # (tipo, data, descrição)
    disciplinas: list[DisciplinaEdital]
    avisos: list[str] = field(default_factory=list)

    @property
    def total_assuntos(self) -> int:
        return sum(len(d.assuntos) for d in self.disciplinas)


def _extrair(texto: str) -> str:
    texto = texto.lstrip("﻿")
    m = _RE_BLOCO.search(texto)
    corpo = (m.group("json") if m else texto).strip()
    corpo = re.sub(r"^```(?:json)?\s*", "", corpo)
    return re.sub(r"\s*```$", "", corpo)


def ler_edital(texto: str) -> EditalArquivo:
    corpo = _extrair(texto)
    if not corpo:
        raise ErroFormato(["O arquivo está vazio."])
    try:
        dados = json.loads(corpo)
    except json.JSONDecodeError as e:
        raise ErroFormato([f"JSON inválido na linha {e.lineno}, coluna {e.colno}: {e.msg}.",
                           "Confira se o bloco foi copiado inteiro, de '=== EDITAL TUTOR v1 ===' até "
                           "'=== FIM ==='."]) from None
    if not isinstance(dados, dict):
        raise ErroFormato(["O conteúdo deveria ser um objeto JSON { ... }."])
    v = _V()
    versao = dados.get("versao", VERSAO_SUPORTADA)
    if versao != VERSAO_SUPORTADA:
        v.err("versao", f"versão {versao} não suportada (aceita {VERSAO_SUPORTADA}). Atualize o Nivela.")

    c = dados.get("concurso") or {}
    if not isinstance(c, dict):
        v.err("concurso", "deveria ser um objeto {...}")
        c = {}
    concurso: dict = {}
    for chave, tipo in CAMPOS_CONCURSO.items():
        if c.get(chave) is None or c.get(chave) == "":
            continue
        p = "concurso."
        if tipo == "texto":
            concurso[chave] = v.texto(c, chave, p, obrig=False)
        elif tipo == "data":
            d = v.data(c, chave, p, obrig=False)
            if d:
                concurso[chave] = d.isoformat()
        elif tipo == "hora":
            h = str(c[chave]).strip().replace("h", ":")
            mm = re.fullmatch(r"(\d{1,2}):?(\d{2})?", h)
            if mm:
                concurso[chave] = f"{int(mm.group(1)):02d}:{mm.group(2) or '00'}"
            else:
                v.err(p + chave, f"horário inválido {c[chave]!r} (use HH:MM)")
        elif tipo == "inteiro":
            concurso[chave] = v.inteiro(c, chave, p, obrig=False, padrao=None)
        elif tipo == "numero":
            concurso[chave] = v.numero(c, chave, p)
        elif tipo == "bool":
            concurso[chave] = int(bool(c[chave]))
    concurso = {k: val for k, val in concurso.items() if val is not None}

    criterios = None
    if "criterios_desempate" in c:
        criterios = []
        for i, it in enumerate(v.lista(c, "criterios_desempate", "concurso.")):
            if isinstance(it, str) and it.strip():
                criterios.append((it.strip(), None))
            elif isinstance(it, dict):
                desc = str(it.get("descricao") or "").strip()
                sig = str(it.get("disciplina") or "").strip().upper() or None
                if not desc:
                    desc = f"Maior nota em {sig}" if sig else ""
                if desc:
                    criterios.append((desc, sig))
            else:
                v.err(f"concurso.criterios_desempate[{i}]", "use texto ou {\"descricao\": ..., \"disciplina\": \"CT\"}")

    datas = None
    if "datas" in c:
        datas = []
        for i, it in enumerate(v.lista(c, "datas", "concurso.")):
            d = v.objeto(it, f"concurso.datas[{i}]")
            if d is None:
                continue
            dt = v.data(d, "data", f"concurso.datas[{i}].")
            tipo = v.texto(d, "tipo", f"concurso.datas[{i}].")
            if dt and tipo:
                datas.append((tipo.lower(), dt.isoformat(), v.texto(d, "descricao", "", obrig=False)))

    discs: list[DisciplinaEdital] = []
    vistos_cod: set[str] = set()
    vistas_sig: set[str] = set()
    avisos: list[str] = []
    for i, item in enumerate(v.lista(dados, "disciplinas", "")):
        p = f"disciplinas[{i}]."
        d = v.objeto(item, p[:-1])
        if d is None:
            continue
        sigla = (v.texto(d, "sigla", p) or "").upper()
        if sigla in vistas_sig:
            v.err(p + "sigla", f"sigla {sigla} repetida")
        vistas_sig.add(sigla)
        disc = DisciplinaEdital(
            sigla=sigla, nome=v.texto(d, "nome", p, obrig=False),
            questoes=v.inteiro(d, "questoes", p, obrig=False, padrao=None),
            peso=v.numero(d, "peso", p), minimo=v.numero(d, "minimo", p),
            cor=v.texto(d, "cor", p, obrig=False))
        for j, a in enumerate(v.lista(d, "assuntos", p)):
            pa = f"{p}assuntos[{j}]."
            ad = v.objeto(a, pa[:-1])
            if ad is None:
                continue
            cod = (v.texto(ad, "codigo", pa) or "").upper()
            if not cod:
                continue
            if cod in vistos_cod:
                v.err(pa + "codigo", f"código {cod} repetido")
            vistos_cod.add(cod)
            if sigla and sigla_do_codigo(cod) not in (None, sigla):
                avisos.append(f"{cod} está dentro de {sigla}; confira se a disciplina está certa.")
            meta = ad.get("meta")
            if meta is not None:
                meta = v.inteiro(ad, "meta", pa, obrig=False, padrao=None, minimo=0, maximo=4)
            pag = ad.get("paginas")
            disc.assuntos.append(AssuntoEdital(
                codigo=cod, nome=v.texto(ad, "nome", pa, obrig=False),
                paginas=str(pag).strip() if pag not in (None, "") else None,
                estrela=bool(ad["estrela"]) if ad.get("estrela") is not None else None,
                questoes_estimadas=v.numero(ad, "questoes_estimadas", pa), meta=meta))
        discs.append(disc)

    if not discs and not concurso:
        v.err("", "o arquivo não tem dados do concurso nem disciplinas")
    if v.erros:
        raise ErroFormato(v.erros)
    return EditalArquivo(concurso, criterios, datas, discs, avisos)
