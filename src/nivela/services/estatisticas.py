"""Estatísticas de questões feitas: geral, por disciplina e por assunto.

Como cada lote é dividido entre os assuntos:
- lote de um assunto só: tudo vai para ele;
- lote com vários assuntos e respostas de TODAS as questões: cada questão vai para o seu assunto;
- lote com vários assuntos sem todas as respostas: divide em partes iguais (aproximação).
Assim a soma por assunto bate com o total geral, sem contar questão duas vezes.
Em lote de um assunto só, o tutor lista só as erradas: o total sai de questoes/acertos do lote.

Além disso: acerto por tipo de lote (primeiro contato × revisão), por origem (reais × geradas),
por semana, erros do caderno por tipo (A–D) e disciplina, e volume estudado × peso na prova.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta

from ..repo import conteudo as rt
from ..tempo import de_iso, iso


@dataclass
class Linha:
    chave: str
    rotulo: str
    questoes: float = 0.0
    acertos: float = 0.0
    duvida: float = 0.0
    chute: float = 0.0
    ultima: date | None = None
    aproximado: bool = False

    @property
    def pct(self) -> float | None:
        return self.acertos / self.questoes if self.questoes else None

    @property
    def pct_firme(self) -> float | None:
        """Acertos sem dúvida e sem chute."""
        return (self.acertos - self.duvida - self.chute) / self.questoes if self.questoes else None

    def somar(self, q, a, du, ch, data, aprox=False):
        self.questoes += q
        self.acertos += a
        self.duvida += du
        self.chute += ch
        if data and (self.ultima is None or data > self.ultima):
            self.ultima = data
        self.aproximado |= aprox


@dataclass
class LinhaAssunto(Linha):
    disciplina: str = ""
    nivel: int = 0


@dataclass
class Estatisticas:
    geral: Linha
    reais: int
    geradas: int
    lotes: int
    dias: int
    horas: float
    por_disciplina: list[Linha] = field(default_factory=list)
    por_assunto: list[LinhaAssunto] = field(default_factory=list)
    por_tipo: list[Linha] = field(default_factory=list)       # lote, revisao, misto…
    por_origem: list[Linha] = field(default_factory=list)     # reais, geradas, mistas
    por_semana: list[Linha] = field(default_factory=list)     # chave = segunda-feira (ISO)
    erros_por_tipo: dict[str, dict[str, int]] = field(default_factory=dict)   # sigla -> {A: n, ...}
    peso_na_prova: dict[str, float] = field(default_factory=dict)             # sigla -> fração das questões
    minutos_foco: dict[str, float] = field(default_factory=dict)  # sigla -> minutos no pomodoro ('' = sem disc.)

    def tempo(self, sigla: str) -> float | None:
        """Fração do tempo de foco (pomodoro) que foi para esta disciplina."""
        total = sum(self.minutos_foco.values())
        return self.minutos_foco.get(sigla, 0.0) / total if total else None

    def volume(self, sigla: str) -> float | None:
        """Fração das questões feitas que foram desta disciplina."""
        d = next((l for l in self.por_disciplina if l.chave == sigla), None)
        return d.questoes / self.geral.questoes if d and self.geral.questoes else None


NOMES_TIPO = {"diagnostico": "Diagnóstico", "lote": "Primeiro contato (lote)", "misto": "Misto",
              "revisao": "Revisão", "simulado": "Simulado"}
NOMES_ORIGEM = {"reais": "Só questões reais (banca)", "geradas": "Só questões geradas",
                "mistas": "Reais e geradas no mesmo lote", "sem_info": "Origem não informada"}


def calcular(conn, concurso_id: int, desde: date | None = None) -> Estatisticas:
    filtro, args = "", [concurso_id]
    if desde:
        filtro, args = " AND s.data >= ?", [concurso_id, iso(desde)]
    lotes = conn.execute(
        "SELECT l.*, s.data AS data FROM lote l JOIN sessao s ON s.id = l.sessao_id "
        "WHERE s.concurso_id = ?" + filtro + " ORDER BY s.data, l.id", args).fetchall()
    ids = [l["id"] for l in lotes]
    por_lote_assuntos: dict[int, list[int]] = defaultdict(list)
    respostas: dict[int, list] = defaultdict(list)
    if ids:
        marc = ",".join("?" * len(ids))
        for r in conn.execute(f"SELECT lote_id, assunto_id FROM lote_assunto WHERE lote_id IN ({marc}) "
                              "ORDER BY assunto_id", ids):
            por_lote_assuntos[r[0]].append(r[1])
        for r in conn.execute(f"SELECT lote_id, assunto_id, acertou, confianca FROM resposta "
                              f"WHERE lote_id IN ({marc})", ids):
            respostas[r[0]].append((r[1], r[2], r[3]))

    assuntos = {a["id"]: a for a in rt.assuntos(conn, concurso_id)}
    discs = {d["id"]: d for d in rt.disciplinas(conn, concurso_id)}
    geral = Linha("geral", "Geral")
    por_ass: dict[int, LinhaAssunto] = {}
    por_tipo: dict[str, Linha] = {}
    por_origem: dict[str, Linha] = {}
    por_semana: dict[date, Linha] = {}
    reais = geradas = 0
    datas: set[str] = set()

    def linha_assunto(aid: int) -> LinhaAssunto:
        if aid not in por_ass:
            a = assuntos[aid]
            por_ass[aid] = LinhaAssunto(a["codigo"], a["nome"] or "", disciplina=a["disc_sigla"],
                                        nivel=a["nivel_atual"])
        return por_ass[aid]

    for l in lotes:
        data = de_iso(l["data"])
        datas.add(l["data"])
        q, a, du, ch = l["questoes"], l["acertos"], l["acertos_duvida"], l["acertos_chute"]
        geral.somar(q, a, du, ch, data)
        reais += l["reais"] or 0
        geradas += l["geradas"] or 0
        por_tipo.setdefault(l["tipo"], Linha(l["tipo"], NOMES_TIPO.get(l["tipo"], l["tipo"]))).somar(
            q, a, du, ch, data)
        r_, g_ = l["reais"] or 0, l["geradas"] or 0
        origem = "sem_info" if not (r_ or g_) else "reais" if not g_ else "geradas" if not r_ else "mistas"
        por_origem.setdefault(origem, Linha(origem, NOMES_ORIGEM[origem])).somar(q, a, du, ch, data)
        seg = data - timedelta(days=data.weekday())
        por_semana.setdefault(seg, Linha(seg.isoformat(), f"Semana de {seg.strftime('%d/%m')}")).somar(
            q, a, du, ch, data)
        alvos = [x for x in por_lote_assuntos.get(l["id"], []) if x in assuntos]
        if not alvos:
            continue
        resp = respostas.get(l["id"], [])
        completas = (len(alvos) > 1 and len(resp) == q
                     and all(r[0] in assuntos and r[1] is not None for r in resp))
        if len(alvos) == 1:
            linha_assunto(alvos[0]).somar(q, a, du, ch, data)
        elif completas:
            for aid, acertou, conf in resp:
                linha_assunto(aid).somar(1, int(bool(acertou)), int(bool(acertou) and conf == "duvida"),
                                         int(bool(acertou) and conf == "chute"), data)
        else:
            n = len(alvos)
            for aid in alvos:
                linha_assunto(aid).somar(q / n, a / n, du / n, ch / n, data, aprox=True)

    por_disc: dict[int, Linha] = {}
    for aid, la in por_ass.items():
        did = assuntos[aid]["disciplina_id"]
        d = discs[did]
        ld = por_disc.setdefault(did, Linha(d["sigla"], d["nome"]))
        ld.somar(la.questoes, la.acertos, la.duvida, la.chute, la.ultima, la.aproximado)

    erros: dict[str, dict[str, int]] = {}
    for r in conn.execute(
            "SELECT d.sigla, e.tipo, COUNT(*) FROM erro e JOIN assunto a ON a.id = e.assunto_id "
            "JOIN disciplina d ON d.id = a.disciplina_id WHERE e.concurso_id = ? AND e.excluido_em IS NULL "
            "AND e.tipo IS NOT NULL" + (" AND e.data >= ?" if desde else "") + " GROUP BY d.sigla, e.tipo",
            args):
        erros.setdefault(r[0], {})[r[1]] = r[2]
    total_prova = sum(d["n_questoes"] or 0 for d in discs.values())
    peso = {d["sigla"]: (d["n_questoes"] or 0) / total_prova for d in discs.values()} if total_prova else {}

    ordem_disc = {did: i for i, did in enumerate(discs)}
    ordem_ass = {aid: i for i, aid in enumerate(assuntos)}
    from ..repo import pomodoro as rp
    horas = rp.horas_entre(conn, concurso_id, iso(desde) if desde else None, None)
    return Estatisticas(
        geral=geral, reais=reais, geradas=geradas, lotes=len(lotes), dias=len(datas), horas=float(horas),
        por_disciplina=[por_disc[k] for k in sorted(por_disc, key=ordem_disc.get)],
        por_assunto=[por_ass[k] for k in sorted(por_ass, key=ordem_ass.get)],
        por_tipo=[por_tipo[k] for k in sorted(por_tipo, key=lambda t: list(NOMES_TIPO).index(t)
                                              if t in NOMES_TIPO else 99)],
        por_origem=[por_origem[k] for k in NOMES_ORIGEM if k in por_origem],
        por_semana=[por_semana[k] for k in sorted(por_semana)],
        erros_por_tipo=erros, peso_na_prova=peso,
        minutos_foco=rp.minutos_por_disciplina(conn, concurso_id, iso(desde) if desde else None),
    )
