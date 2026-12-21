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


# A fonte padrão do Kivy (Roboto) não tem estes símbolos: viram um quadradinho na tela.
_SEM_GLIFO = str.maketrans({"★": "*", "☆": "*", "→": "->", "←": "<-", "⇒": "=>", "✓": "v", "✔": "v",
                            "✗": "x", "≈": "~", "⚠": "!", "≥": ">=", "≤": "<=", "≠": "!="})
ESTRELA = " [color=#FBBF24][b]*[/b][/color]"     # assunto com estrela (prioritário)


def _texto(trecho: str) -> str:
    """HTML do Anki → texto puro, escapado para o markup do Kivy."""
    t = _QUEBRA.sub("\n", trecho)
    t = html.unescape(_TAG.sub("", t)).translate(_SEM_GLIFO)
    t = "".join(ch for ch in t if ord(ch) < 0x1F000)   # emojis também não existem na fonte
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


# --- abas somente leitura (Início, Edital e conteúdo, Desempenho) -------------------------
# Tudo já vem formatado em markup do Kivy; a tela só desenha.

from datetime import date, timedelta  # noqa: E402

from ..domain.niveis import NOMES_NIVEL  # noqa: E402
from ..domain.prioridade import meta_do_assunto  # noqa: E402
from ..repo import conteudo as rt  # noqa: E402
from ..tempo import br  # noqa: E402

CORES_NIVEL = {0: "#3A4150", 1: "#8E3B3B", 2: "#8A6516", 3: "#2F7A4B", 4: "#2C5F96"}   # = tema escuro do PC
CINZA = "#9CA3AF"
PERIODOS = [("Tudo", None), ("Últimos 7 dias", 7), ("Últimos 30 dias", 30)]
VISOES_DESEMPENHO = ["Por disciplina", "Por assunto", "Por semana", "Revisão e origem"]


def e(t) -> str:
    """Escapa texto comum para o markup do Kivy."""
    return _texto("" if t is None else str(t))


def cinza(t: str) -> str:
    return f"[color={CINZA}]{t}[/color]"


def _n(x: float) -> str:
    return f"{x:.0f}" if abs(x - round(x)) < 0.05 else f"{x:.1f}".replace(".", ",")


@dataclass
class Kpi:
    rotulo: str
    valor: str
    detalhe: str = ""


@dataclass
class Quadrado:          # um assunto no mapa de níveis
    codigo: str
    nivel: int
    cor: str
    detalhe: str         # markup mostrado ao tocar


@dataclass
class DiscMapa:
    titulo: str          # markup
    cor: str
    quadrados: list[Quadrado]


@dataclass
class Inicio:
    titulo: str
    sub: str
    kpis: list[Kpi]
    aviso: str
    mapa: list[DiscMapa]
    fila: list[str]
    cartoes: str
    proximos: list[str]
    divergencias: list[str]
    simulado: str = ""                                          # próximo simulado (markup)
    simulados_atrasados: list[str] = field(default_factory=list)


def _detalhe_assunto(a, meta: int) -> str:
    linhas = [f"[b]{e(a.codigo)}[/b] {e(a.nome)}{ESTRELA if a.estrela else ''}",
              f"Nível {a.nivel} de meta {meta}: {e(NOMES_NIVEL.get(a.nivel, ''))}",
              f"Questões estimadas: {_n(a.questoes_estimadas)}" + ("  ·  lido" if a.lido else "")]
    if a.ultima_revisao:
        linhas.append(f"Última revisão: {br(a.ultima_revisao)}")
    if a.proxima_revisao:
        linhas.append(f"Próxima revisão: {br(a.proxima_revisao)}")
    return "\n".join(linhas)


def inicio(conn, concurso_id: int, hoje: date) -> Inicio:
    """Mesmo conteúdo da tela Início do PC."""
    from . import cartoes as _sc
    d = painel.dados_painel(conn, concurso_id, hoje)
    c = d.concurso
    partes = []
    if d.dias_restantes is None:
        partes.append("Data da prova não cadastrada")
    elif d.dias_restantes > 0:
        partes.append(f"Prova em {d.dias_restantes} dias ({br(c['data_prova'])})")
    elif d.dias_restantes == 0:
        partes.append("A prova é hoje. Boa prova!")
    else:
        partes.append(f"Prova realizada em {br(c['data_prova'])}")
    partes.append(f"fase: {d.fase}")
    if c["meta_nota"] is not None:
        partes.append(f"meta {c['meta_nota']:g}/{c['total_questoes'] or '?'}")
    atras = sum(1 for i in d.fila if i.atrasado)
    kpis = [
        Kpi("Progresso", f"{d.progresso:.0%}",
            f"{sum(d.contagem_niveis.values())} assuntos · {d.contagem_niveis.get(0, 0)} não vistos"),
        Kpi("Revisões hoje", str(len(d.fila)), f"{atras} atrasada(s)" if atras else "nenhuma atrasada"),
        Kpi("Horas na semana", f"{d.horas_semana:g} h".replace(".", ",")),
        Kpi("Sequência", f"{d.sequencia} dia{'s' if d.sequencia != 1 else ''}"),
    ]
    todos = [a for disc in d.mapa for a in disc.assuntos]
    sem_nome = sum(1 for a in todos if not a.nome)
    sem_q = [disc.sigla for disc in d.mapa if not disc.n_questoes]
    aviso = ""
    if todos and (sem_nome * 2 >= len(todos) or sem_q):
        p = []
        if sem_nome:
            p.append(f"{sem_nome} de {len(todos)} assuntos estão sem nome")
        if sem_q:
            p.append(f"sem nº de questões em {', '.join(sem_q)}")
        frase = "; ".join(p)
        aviso = e(frase[:1].upper() + frase[1:] + ". Complete pelo edital no PC.")
    mapa = []
    for disc in d.mapa:
        quad = [Quadrado(a.codigo, a.nivel, CORES_NIVEL.get(a.nivel, CORES_NIVEL[0]),
                         _detalhe_assunto(a, a.meta)) for a in disc.assuntos]
        mapa.append(DiscMapa(f"[b]{e(disc.sigla)}[/b] {e(disc.nome)}", disc.cor or CINZA, quad))
    fila = []
    for i in d.fila[:12]:
        estado = f"atraso de {i.dias_atraso} dia(s)" if i.atrasado else "hoje"
        cor = "#F59E0B" if i.atrasado else "#FFFFFF"
        fila.append(f"[color={cor}][b]{e(i.codigo)}[/b] {e(i.nome)}[/color]  " + cinza(f"nível {i.nivel} · {estado}"))
    if len(d.fila) > 12:
        fila.append(cinza(f"… e mais {len(d.fila) - 12}"))
    fc = _sc.fila_do_dia(conn, concurso_id)
    cartoes = (f"[b]{len(fc.cartoes)}[/b] cartões para hoje  "
               + cinza(f"(novos {fc.novos} · aprendendo {fc.aprendendo} · revisão {fc.revisao})"))
    proximos = [f"{n}. [b]{e(p.codigo)}[/b]{ESTRELA if p.estrela else ''} {e(p.nome)}  "
                + cinza(f"nível {p.nivel}/{p.meta} · prioridade {p.valor:.1f}".replace(".", ","))
                for n, p in enumerate(d.proximos, 1)]
    div = [f"{br(h['data'])} · [b]{e(h['codigo'])}[/b] {e(h['nome'] or '')} · nível {h['antes']} para {h['depois']}: "
           f"{e(h['divergencia'])}" for h in d.divergencias]
    from . import simulados as sag
    prox = sag.proximo(conn, concurso_id, hoje)
    simulado = ""
    if prox:
        dias = (prox.data - hoje).days
        quando = "hoje" if dias == 0 else ("amanhã" if dias == 1 else f"em {dias} dias")
        simulado = (f"[b]{prox.data:%d/%m}[/b]" + (f" às {e(prox.hora)}" if prox.hora else "")
                    + f" · {e(prox.tipo)} ({prox.questoes} questões, {prox.duracao_min // 60}h"
                    + (f"{prox.duracao_min % 60:02d}" if prox.duracao_min % 60 else "") + f") · {quando}")
    atras = [f"{a.tipo} de {a.data:%d/%m} (não feito)" for a in sag.atrasados(conn, concurso_id, hoje)]
    return Inicio(e(c["nome"]), e(" · ".join(partes)), kpis, aviso, mapa, fila, cartoes, proximos, div,
                  simulado, atras)


@dataclass
class LinhaAssunto:
    codigo: str
    texto: str           # markup da linha
    detalhe: str         # markup ao tocar
    cor: str
    busca: str           # texto em minúsculas para o filtro
    nivel: int = 0


@dataclass
class DiscConteudo:
    titulo: str
    resumo: str
    cor: str
    assuntos: list[LinhaAssunto]


def conteudo(conn, concurso_id: int) -> tuple[list[DiscConteudo], str, str]:
    """(disciplinas, resumo, aviso): o mesmo da tela Edital e conteúdo do PC, só leitura."""
    por_disc: dict[int, list] = {}
    for a in rt.assuntos(conn, concurso_id):
        por_disc.setdefault(a["disciplina_id"], []).append(a)
    estimadas = {a.id: a.questoes_estimadas for d in painel.mapa_de_niveis(conn, concurso_id) for a in d.assuntos}
    saida, total = [], 0
    for d in rt.disciplinas(conn, concurso_id):
        lista = por_disc.get(d["id"], [])
        total += len(lista)
        linhas = []
        for a in lista:
            meta = meta_do_assunto(a["meta_nivel"], bool(a["estrela"]))
            if a["questoes_estimadas"] is None:   # calculada pelo app a partir do nº de questões da disciplina
                q = f"~{_n(estimadas.get(a['id'], 0.0))} questões na prova"
            else:
                q = f"{a['questoes_estimadas']:g} questões na prova"
            lido = (f"lido em {br(a['lido_em'])}" if a["lido_em"] else "lido") if a["lido"] else "não lido"
            texto = (f"[b]{e(a['codigo'])}[/b]{ESTRELA if a['estrela'] else ''} {e(a['nome'] or '')}\n"
                     + cinza(f"nível {a['nivel_atual']}/{meta} · {q} · {lido}"
                             + (f" · págs. {e(a['paginas'])}" if a["paginas"] else "")))
            detalhe = (f"[b]{e(a['codigo'])}[/b] {e(a['nome'] or '(sem nome)')}{ESTRELA if a['estrela'] else ''}\n"
                       f"Nível {a['nivel_atual']}: {e(NOMES_NIVEL.get(a['nivel_atual'], ''))}\nMeta: {meta}\n"
                       f"Questões estimadas: {q}\n"
                       + ("Assunto com estrela (prioritário)\n" if a["estrela"] else "") + f"Páginas: {e(a['paginas'] or '—')}\n{lido.capitalize()}")
            linhas.append(LinhaAssunto(a["codigo"], texto, detalhe,
                                       CORES_NIVEL.get(a["nivel_atual"], CORES_NIVEL[0]),
                                       f"{a['codigo']} {a['nome'] or ''}".lower(), a["nivel_atual"]))
        lidos = sum(1 for a in lista if a["lido"])
        saida.append(DiscConteudo(f"[b]{e(d['sigla'])}[/b] {e(d['nome'])}",
                                  cinza(f"{len(lista)} assuntos · {d['n_questoes'] or '—'} questões na prova · "
                                        f"lidos {lidos}/{len(lista)}"), d["cor"] or CINZA, linhas))
    sem_nome = sum(1 for lst in por_disc.values() for a in lst if not a["nome"])
    aviso = (e(f"{sem_nome} de {total} assuntos estão só com o código. Importe o edital do tutor no PC.")
             if total and sem_nome * 2 >= total else "")
    return saida, f"{len(saida)} disciplinas · {total} assuntos", aviso


@dataclass
class LinhaDesemp:
    texto: str
    disciplina: str = ""     # para o filtro da visão "Por assunto"


@dataclass
class Desempenho:
    kpis: list[Kpi]
    visoes: dict[str, list[LinhaDesemp]]
    disciplinas: list[tuple[str, str]]     # (sigla, nome) para o filtro
    nota: str
    vazio: bool


def _cor_pct(p: float | None) -> str:
    if p is None:
        return CINZA
    return "#F87171" if p < 0.5 else ("#FBBF24" if p < 0.7 else "#4ADE80")


def _numeros(l) -> str:
    pct = "—" if l.pct is None else f"{l.pct:.0%}"
    firme = "—" if l.pct_firme is None else f"{l.pct_firme:.0%}"
    return (f"{_n(l.questoes)} questões · {_n(l.acertos)} acertos · [color={_cor_pct(l.pct)}][b]{pct}[/b][/color]"
            f" · firme {firme}\n" + cinza(f"dúvida {_n(l.duvida)} · chute {_n(l.chute)}"
                                       + (f" · última {br(l.ultima)}" if l.ultima else "")))


def desempenho(conn, concurso_id: int, hoje: date, dias: int | None = None) -> Desempenho:
    """Mesmo conteúdo da tela Desempenho do PC (todas as tabelas), em linhas."""
    ec = est.calcular(conn, concurso_id, hoje - timedelta(days=dias - 1) if dias else None)
    g = ec.geral
    horas = f" · {ec.horas:g} h".replace(".", ",") if ec.horas else ""
    kpis = [Kpi("Questões feitas", _n(g.questoes), f"{ec.reais} reais · {ec.geradas} geradas · {ec.lotes} lotes"),
            Kpi("Acerto", "—" if g.pct is None else f"{g.pct:.0%}", f"{_n(g.acertos)} acertos"),
            Kpi("Acerto firme", "—" if g.pct_firme is None else f"{g.pct_firme:.0%}",
                f"{_n(g.duvida)} com dúvida · {_n(g.chute)} no chute"),
            Kpi("Dias com questões", str(ec.dias), f"no período{horas}")]
    disc = []
    for l in ec.por_disciplina:
        vol, prova = ec.volume(l.chave), ec.peso_na_prova.get(l.chave)
        erros = ec.erros_por_tipo.get(l.chave, {})
        from ..domain.pomodoro import formatar_horas
        foco, fracao = ec.minutos_foco.get(l.chave), ec.tempo(l.chave)
        tempo_txt = (f" · tempo de foco {formatar_horas(foco)} ({fracao:.0%} do tempo)" if foco else "")
        extra = cinza(f"volume estudado {'—' if vol is None else f'{vol:.0%}'} · peso na prova "
                      f"{'—' if prova is None else f'{prova:.0%}'}{tempo_txt} · erros A {erros.get('A', 0)}, "
                      f"B {erros.get('B', 0)}, C {erros.get('C', 0)}, D {erros.get('D', 0)}")
        disc.append(LinhaDesemp(f"[b]{e(l.chave)}[/b] {e(l.rotulo)}\n{_numeros(l)}\n{extra}", l.chave))
    ass = [LinhaDesemp(f"[b]{e(l.chave)}[/b]{' ~' if l.aproximado else ''} {e(l.rotulo)}  "
                       + cinza(f"{e(l.disciplina)} · nível {l.nivel}") + f"\n{_numeros(l)}", l.disciplina)
           for l in ec.por_assunto]
    sem = [LinhaDesemp(f"[b]Semana de {br(l.chave)}[/b] {e(l.rotulo)}\n{_numeros(l)}")
           for l in reversed(ec.por_semana)]
    rev = ([LinhaDesemp("[b]Primeiro contato × revisão[/b]\n" + cinza("Mostra se o conteúdo está fixando."))]
           + [LinhaDesemp(f"[b]{e(l.rotulo)}[/b]\n{_numeros(l)}") for l in ec.por_tipo]
           + [LinhaDesemp("[b]Questões reais × geradas[/b]\n" + cinza("As geradas podem distorcer a média."))]
           + [LinhaDesemp(f"[b]{e(l.rotulo)}[/b]\n{_numeros(l)}") for l in ec.por_origem])
    nota = cinza("Acerto firme = acertos sem dúvida e sem chute: é o número mais parecido com a prova. "
                 "~ = valor aproximado (lote com vários assuntos, questões divididas em partes iguais).")
    return Desempenho(kpis, dict(zip(VISOES_DESEMPENHO, [disc, ass, sem, rev])),
                      [(l.chave, l.rotulo) for l in ec.por_disciplina], nota, not g.questoes)


# --- atualização do app (as chaves começam com sync_ para o retrato do PC não sobrescrever) ---

C_ATUALIZAR_AO_ABRIR = "sync_cel_atualizar_ao_abrir"
C_VERSAO_PULADA = "sync_cel_versao_pulada"


def atualizar_ao_abrir(conn) -> bool:
    return sy._cfg(conn, C_ATUALIZAR_AO_ABRIR, "1") != "0"


def definir_atualizar_ao_abrir(conn, ligado: bool) -> None:
    sy._gravar(conn, **{C_ATUALIZAR_AO_ABRIR: "1" if ligado else "0"})


def pular_versao(conn, tag: str) -> None:
    sy._gravar(conn, **{C_VERSAO_PULADA: tag})


def versao_nova(conn, automatico: bool):
    """(release, asset do APK) se houver versão nova para o celular; senão None.

    No modo automático (ao abrir) respeita "pular esta versão". Levanta ErroAtualizacao sem conexão.
    """
    from . import atualizacao as at
    r = at.buscar_ultima()
    if not r or not at.mais_nova(r):
        return None
    if automatico and sy._cfg(conn, C_VERSAO_PULADA) == r.tag:
        return None
    apk = at.asset_para(r, "android")
    return (r, apk) if apk else None
