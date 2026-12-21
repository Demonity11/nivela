"""SESSAO TUTOR v2: formato compacto, uma linha por lote. O app calcula acertos, % e níveis.

Exemplo (documentado em docs/INSTRUCOES_TUTOR.md, seção 3):

    === SESSAO TUTOR v2 ===
    data: 2026-12-17
    L LP2 lote 8 | 1A 2C 3D 4B 5A>E:A 6X 7A 8A>D:A | reais=Cesgranrio 2006:3,5
    L CT9 lote 8 | 1B 2D? 3A 4E 5C 6B 7D 8A | peg
    R revisao 6 | LP4:1D LP4:2A LP4:3B CT9:4C CT10:5E CT11:6D
    T LP9 teoria 16 | 11A? (questionário final da teoria)
    E LP2 A | regra correta numa linha | apostila p. 12
    C LP7 erro | Na norma-padrão: "namora {{c1::a::a ou com a?}} filha" | Namorar alguém, sem com
    N: observação livre
    === FIM ===

Resposta: nº + letra marcada; "?" dúvida; "c" chute; ">E" gabarito (só quando errou);
":A".. ":D" tipo de erro; "X" anulada (não conta); "-" em branco. Em revisão/misto, "LP4:1D".
"""
from __future__ import annotations

import re
from datetime import date

from .sessao import (TIPOS_ERRO, BancoArq, ErroArq, ErroFormato, LoteArq, NivelArq, RespostaArq, RevisaoArq,
                     SessaoArquivo, SimuladoArq)

_RE_RESP = re.compile(r"^(?:(?P<cod>[A-Za-z][A-Za-z0-9]*):)?(?P<n>\d+)(?P<r>[A-Ea-eXx\-])(?P<conf>[?cC])?"
                      r"(?:>(?P<gab>[A-Ea-e]))?(?::(?P<tipo>[A-Da-d]))?$")
_TIPOS = {"lote": "lote", "misto": "misto", "revisao": "revisao", "revisão": "revisao", "teoria": "lote",
          "diagnostico": "diagnostico", "diagnóstico": "diagnostico", "simulado": "simulado"}
_LETRA_TIPO = {"L": "lote", "R": "revisao", "T": "lote", "D": "diagnostico"}


def _cods(txt: str) -> list[str]:
    return [c.strip().upper() for c in re.split(r"[,\s]+", txt) if c.strip()]


def _data(txt: str, onde: str, erros: list[str]) -> date | None:
    try:
        return date.fromisoformat(txt.strip())
    except ValueError:
        erros.append(f"{onde}: data inválida {txt.strip()!r} (use AAAA-MM-DD)")
        return None


def _reais(txt: str, assunto: str | None) -> tuple[int, list[BancoArq], list[str]]:
    """'Cesgranrio 2006:3,5; FGV 2017 Tipo1:21-23' → (quantas, [BancoArq], [provas])."""
    total, banco, provas = 0, [], []
    for parte in txt.split(";"):
        if not parte.strip():
            continue
        prova, _, nums = parte.rpartition(":")
        if not prova.strip():
            prova, nums = nums, ""
        numeros: list[int] = []
        for pedaco in re.split(r"[,\s]+", nums.strip()):
            if re.fullmatch(r"\d+-\d+", pedaco):
                a, b = map(int, pedaco.split("-"))
                numeros += list(range(a, b + 1))
            elif pedaco.isdigit():
                numeros.append(int(pedaco))
        provas.append(prova.strip())
        total += len(numeros)
        if numeros:
            banco.append(BancoArq(prova.strip(), numeros, assunto))
    return total, banco, provas


def _linha_lote(letra: str, cab: str, resto: list[str], n_linha: int, erros: list[str]):
    onde = f"linha {n_linha}"
    tokens = cab.split()
    tipo = _LETRA_TIPO[letra]
    questoes_cab, assuntos = None, []
    for t in tokens:
        if t.isdigit():
            questoes_cab = int(t)
        elif t.lower() in _TIPOS:
            tipo = _TIPOS[t.lower()]
        else:
            assuntos += _cods(t)
    if not resto:
        erros.append(f"{onde}: faltam as respostas depois de '|'")
        return None, [], False
    respostas, anuladas = [], 0
    for tok in re.sub(r"\(.*?\)", " ", resto[0]).split():   # comentário entre parênteses é ignorado
        m = _RE_RESP.match(tok)
        if not m:
            erros.append(f"{onde}: resposta {tok!r} não entendida (ex.: 5A, 2D?, 3Bc, 5A>E:A, 6X, LP4:1D)")
            continue
        r = m.group("r").upper()
        if r == "X":
            anuladas += 1
            continue
        cod = (m.group("cod") or "").upper() or (assuntos[0] if len(assuntos) == 1 else None)
        if cod is None:
            erros.append(f"{onde}: em lote com vários assuntos (ou revisão) cada resposta leva o assunto, "
                         f"ex.: LP4:{tok}")
        marcada = None if r == "-" else r
        gab = (m.group("gab") or "").upper() or None
        if gab is None and marcada is None:
            erros.append(f"{onde}: questão {m.group('n')} em branco precisa do gabarito (ex.: {m.group('n')}->C)")
        conf = {"?": "duvida", "c": "chute"}.get((m.group("conf") or "").lower(), "branco" if marcada is None
                                                 else "certo")
        tipo_erro = (m.group("tipo") or "").upper() or None
        if tipo_erro and gab is None:
            erros.append(f"{onde}: {tok}: tipo de erro só vale em questão errada (com >gabarito)")
        if gab is not None and gab == marcada:
            erros.append(f"{onde}: {tok}: o gabarito é igual à marcada; para acerto, escreva só {m.group('n')}{r}")
        respostas.append(RespostaArq(int(m.group("n")), cod, marcada, gab or marcada, conf, tipo_erro))
    if not assuntos:
        assuntos = list(dict.fromkeys(r.assunto for r in respostas if r.assunto))
    if not assuntos:
        erros.append(f"{onde}: informe o assunto (ex.: L LP2 lote 8)")
    if len(assuntos) > 1 and tipo == "lote":
        tipo = "misto"
    implicitas = 0     # lote de um assunto: as questões não listadas são acertos sem dúvida
    listadas = len(respostas) + anuladas
    if questoes_cab is not None and questoes_cab != listadas:
        if questoes_cab > listadas and len(assuntos) == 1 and tipo != "revisao":
            implicitas = questoes_cab - listadas
        else:
            erros.append(f"{onde}: o cabeçalho diz {questoes_cab} questões, mas vieram {listadas} respostas "
                         "(contando as anuladas X). Em revisão ou lote com vários assuntos, liste todas.")
    certas = [r for r in respostas if r.acertou]
    pegadinhas, reais, banco, provas = None, 0, [], []
    for extra in resto[1:]:
        p = re.sub(r"\(.*?\)", "", extra).strip()       # comentário entre parênteses é ignorado
        if re.match(r"peg\b", p, re.I):
            pegadinhas, p = True, p[3:].strip()
        if p.lower().startswith("reais="):
            reais, banco, provas = _reais(p[6:], assuntos[0] if len(assuntos) == 1 else None)
        elif re.search(r"\bpeg\b", p, re.I):
            pegadinhas = True
    q = len(respostas) + implicitas
    if q == 0:
        erros.append(f"{onde}: nenhuma questão válida")
        return None, [], False
    lote = LoteArq(tipo=tipo, assuntos=assuntos, questoes=q, acertos=len(certas) + implicitas,
                   acertos_duvida=sum(1 for r in certas if r.confianca == "duvida"),
                   acertos_chute=sum(1 for r in certas if r.confianca == "chute"),
                   reais=min(reais, q), geradas=max(q - reais, 0), provas=provas, pegadinhas=pegadinhas,
                   respostas=respostas)
    return lote, banco, letra == "T"


_RE_NOTA = re.compile(r"^(?P<k>[A-Za-z][A-Za-z0-9]*)=(?P<a>\d+(?:[.,]\d+)?)(?:/(?P<q>\d+))?$")


def _linha_simulado(resto: str, n_linha: int, erros: list[str]):
    """S curto 2026-12-22 | total=24/30 LP=6/8 MAT=7/7 CT=11/15 | tempo=95"""
    onde = f"linha {n_linha}"
    partes = [p.strip() for p in resto.split("|")]
    tipo, data = "completo", None
    for t in partes[0].split():
        if t.lower() in ("completo", "curto", "personalizado"):
            tipo = t.lower()
        elif re.fullmatch(r"\d{4}-\d{2}-\d{2}", t):
            data = _data(t, onde, erros)
        else:
            erros.append(f"{onde}: {t!r} (use: S curto|completo|personalizado [AAAA-MM-DD] | total=24/30 LP=6/8 …)")
    total, questoes, disc, tempo = None, None, {}, None
    for p in partes[1:]:
        for tok in p.split():
            if tok.lower().startswith("tempo="):
                try:
                    tempo = float(tok[6:].lower().rstrip("min").replace(",", "."))
                except ValueError:
                    erros.append(f"{onde}: {tok!r} (tempo em minutos, ex.: tempo=95)")
                continue
            m = _RE_NOTA.match(tok)
            if not m:
                erros.append(f"{onde}: {tok!r} não entendido (ex.: total=24/30, LP=6/8, tempo=95)")
                continue
            a = float(m.group("a").replace(",", "."))
            q = int(m.group("q")) if m.group("q") else None
            if m.group("k").lower() == "total":
                total, questoes = a, q
            else:
                disc[m.group("k").upper()] = {"acertos": a, "questoes": q}
    if total is None and disc:
        total = sum(v["acertos"] for v in disc.values())
        if all(v["questoes"] for v in disc.values()):
            questoes = sum(v["questoes"] for v in disc.values())
    if total is None:
        erros.append(f"{onde}: falta o resultado (total=24/30 ou as disciplinas LP=6/8 …)")
        return None
    return SimuladoArq(data=data, tipo=tipo, nota_total=total, disciplinas=disc, questoes=questoes,
                       tempo_min=tempo)


def ler_sessao_v2(corpo: str) -> SessaoArquivo:
    erros: list[str] = []
    cab: dict[str, str] = {}
    s = SessaoArquivo(versao=2, id_sessao="", concurso="", data=date.min, json_bruto=corpo.strip(),
                      calcular_niveis=True)
    obs: list[str] = []
    for n_linha, bruta in enumerate(corpo.strip().splitlines(), start=1):
        linha = bruta.strip()
        if not linha or linha.startswith("#"):
            continue
        letra = linha[0].upper()
        if len(linha) > 1 and linha[1] == " " and letra in "LRTD":
            partes = [p.strip() for p in linha[2:].split("|")]
            lote, banco, teoria = _linha_lote(letra, partes[0], partes[1:], n_linha, erros)
            if lote:
                s.lotes.append(lote)
                s.banco += banco
                if teoria:
                    s.teorias += [c for c in lote.assuntos if c not in s.teorias]
            continue
        if len(linha) > 1 and linha[1] == " " and letra == "E":
            partes = [p.strip() for p in linha[2:].split("|")]
            tok = partes[0].split()
            cod = tok[0].upper() if tok else ""
            tipo = tok[1].upper() if len(tok) > 1 else None
            if tipo is not None and tipo not in TIPOS_ERRO:
                erros.append(f"linha {n_linha}: tipo de erro {tipo!r} (use A, B, C ou D)")
                tipo = None
            if not cod or len(partes) < 2 or not partes[1]:
                erros.append(f"linha {n_linha}: erro no formato 'E CÓDIGO TIPO | regra | fonte'")
                continue
            s.erros.append(ErroArq(cod, tipo, partes[1], partes[2] if len(partes) > 2 and partes[2] else None))
            continue
        if len(linha) > 1 and linha[1] == " " and letra == "C":
            partes = [p.strip() for p in linha[2:].split("|")]
            tok = partes[0].split()
            if not tok or len(partes) < 2 or "{{c" not in partes[1]:
                erros.append(f"linha {n_linha}: cartão no formato 'C CÓDIGO tag | texto com {{{{c1::...}}}} | verso'")
                continue
            s.cartoes.append((tok[0].upper(), " ".join(tok[1:]), partes[1], " | ".join(partes[2:])))
            continue
        if len(linha) > 1 and linha[1] == " " and letra == "S":
            sim = _linha_simulado(linha[2:], n_linha, erros)
            if sim:
                s.simulados.append(sim)
            continue
        if letra == "N" and linha[1:2] in (":", " "):
            obs.append(linha[2:].strip())
            continue
        if ":" in linha:
            k, v = linha.split(":", 1)
            cab[k.strip().lower()] = v.strip()
            continue
        erros.append(f"linha {n_linha}: não entendi {linha[:60]!r} (linhas começam com L, R, T, S, E, C, N: ou campo:)")

    if "data" not in cab:
        erros.append("falta a linha 'data: AAAA-MM-DD'")
    else:
        s.data = _data(cab["data"], "data", erros) or date.min
    s.concurso = cab.get("concurso", "")
    s.id_sessao = cab.get("id", "") or cab.get("id_sessao", "")
    tipo_dia = cab.get("tipo_dia", cab.get("dia", "normal")).lower()
    s.tipo_dia = "leve" if "leve" in tipo_dia else "normal"
    s.lidos = _cods(cab.get("lidos", ""))
    s.teorias = list(dict.fromkeys(_cods(cab.get("teorias", "")) + s.teorias))
    for item in _cods(cab.get("niveis", "").replace("=", " = ").replace(" = ", "=")):
        cod, _, val = item.partition("=")
        if not val.isdigit() or not 0 <= int(val) <= 4:
            erros.append(f"niveis: {item!r} (use CÓDIGO=nível, ex.: LP2=3)")
            continue
        s.niveis.append(NivelArq(cod, None, int(val), "informado pelo tutor"))
    for item in _cods(cab.get("revisoes", "")):
        cod, _, val = item.partition("=")
        d = _data(val, f"revisoes {cod}", erros)
        if d:
            s.revisoes.append(RevisaoArq(cod, d))
    if "horas" in cab:   # aceito por compatibilidade; o Pomodoro do app prevalece
        try:
            s.horas_estudadas = float(cab["horas"].lower().rstrip("h").replace(",", "."))
        except ValueError:
            erros.append(f"horas: {cab['horas']!r}")
    s.observacoes = "\n".join(obs)
    for sim in s.simulados:          # sem data na linha S: vale a data da sessão
        if sim.data is None:
            sim.data = s.data
    if erros:
        raise ErroFormato(erros[:30])
    return s
