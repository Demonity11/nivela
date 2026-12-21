"""Importação do arquivo de sessão: prévia → confirmação → aplicação idempotente."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

from ..db import transacao
from ..domain import niveis as regras
from ..formats.sessao import NivelArq, SessaoArquivo, ler_sessao
from ..repo import concursos as rc
from ..repo import config as rcfg
from ..repo import conteudo as rt
from ..repo import estudo
from ..tempo import carimbo, iso
from . import recalculo
from .conteudo import ErroRegra, criar_concurso, garantir_assunto


@dataclass
class MudancaNivel:
    codigo: str
    antes_app: int
    antes_tutor: int | None
    depois: int
    sugerido: int
    motivo: str
    divergencias: list[str] = field(default_factory=list)
    calculado: bool = False          # nível calculado pelo app (formato v2, sem "niveis:" do tutor)
    usou_app: bool = False           # o aluno escolheu o nível do app em vez do informado pelo tutor

    @property
    def direcao(self) -> str:
        return "sobe" if self.depois > self.antes_app else "desce" if self.depois < self.antes_app else "mantém"


@dataclass
class Previa:
    sessao: SessaoArquivo
    concurso_id: int | None          # None = concurso será criado
    concurso_nome: str
    ja_importada: bool
    assuntos_novos: list[str]
    mudancas: list[MudancaNivel]
    avisos: list[str] = field(default_factory=list)
    nomes: dict[str, str] = field(default_factory=dict)   # código -> nome do assunto (para a prévia)

    def rotulo(self, codigo: str) -> str:
        nome = self.nomes.get(codigo)
        return f"{codigo} · {nome}" if nome else codigo

    @property
    def total_questoes(self) -> int:
        return sum(l.questoes for l in self.sessao.lotes)

    @property
    def total_acertos(self) -> int:
        return sum(l.acertos for l in self.sessao.lotes)

    @property
    def tem_divergencias(self) -> bool:
        return any(m.divergencias for m in self.mudancas)


def _desempenhos_do_arquivo(s: SessaoArquivo, codigo: str) -> list[regras.DesempenhoLote]:
    res = []
    for l in s.lotes:
        if codigo not in l.assuntos:
            continue
        resp = [(r.assunto, r.acertou, r.confianca) for r in l.respostas]
        res.append(recalculo.desempenho_por_assunto(
            sessao=f"arq:{s.id_sessao}", data=s.data, tipo=l.tipo, questoes=l.questoes,
            acertos=l.acertos, duvida=l.acertos_duvida, chute=l.acertos_chute,
            pegadinhas=l.pegadinhas, respostas=resp, codigo=codigo, n_assuntos=len(l.assuntos)))
    return res


def _slug(t: str) -> str:
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-") or "sessao"


def _norm_regra(t: str) -> str:
    t = unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def preparar(conn, texto: str, concurso_padrao: int | None = None, usar_app: set[str] | None = None) -> Previa:
    """Lê, valida e calcula a prévia. Não grava nada.

    usar_app: assuntos ("CÓDIGO" ou "id_sessao:CÓDIGO") em que o aluno escolheu o nível calculado pelo app
    em vez do informado pelo tutor.
    """
    s = ler_sessao(texto)
    avisos: list[str] = []

    c = rc.por_nome(conn, s.concurso) if s.concurso else None
    if c is None and not s.concurso:      # formato v2 sem "concurso:": vai para o concurso ativo
        c = rc.obter(conn, concurso_padrao) if concurso_padrao else rc.ativo(conn)
        if c is None:
            raise ErroRegra("A sessão não diz o concurso e não há concurso ativo. Acrescente 'concurso: <nome>'.")
    if c is None:
        ativo = rc.obter(conn, concurso_padrao) if concurso_padrao else rc.ativo(conn)
        if ativo is not None:
            c = ativo
            avisos.append(f"O arquivo é do concurso “{s.concurso}”, que não está cadastrado com esse nome; "
                          f"será importado em “{c['nome']}”.")
        else:
            avisos.append(f"O concurso “{s.concurso}” será criado.")
    cid = c["id"] if c else None
    cnome = c["nome"] if c else s.concurso
    if not s.concurso:
        s.concurso = cnome
    if not s.id_sessao:                   # v2: um id por dia; outra sessão no mesmo dia usa "id: ...-2"
        s.id_sessao = f"{_slug(cnome)}-{iso(s.data)}"

    existente = estudo.sessao_por_id_externo(conn, s.id_sessao)
    if existente and cid and existente["concurso_id"] != cid:
        raise ErroRegra(f"A sessão {s.id_sessao} já foi importada em outro concurso.")
    sessao_antiga = existente["id"] if existente else None

    mapa = rt.mapa_codigos(conn, cid) if cid else {}
    novos = sorted(cod for cod in s.codigos_citados() if cod not in mapa)

    if s.calcular_niveis:                 # v2: o app calcula os níveis de tudo o que a sessão tocou
        explicitos = {n.assunto for n in s.niveis}
        tocados = list(dict.fromkeys(
            [c2 for l in s.lotes for c2 in l.assuntos] + [r.assunto for l in s.lotes for r in l.respostas
                                                           if r.assunto] + s.lidos))
        for cod in tocados:
            if cod in explicitos:
                continue
            a = mapa.get(cod)
            antes_app = estudo.nivel_em(conn, a["id"], iso(s.data), excluir_sessao=sessao_antiga) if a else 0
            hist = recalculo.desempenhos_do_banco(conn, a["id"], cod, iso(s.data), sessao_antiga) if a else []
            da_sessao = _desempenhos_do_arquivo(s, cod)
            lido = cod in s.lidos or bool(a is not None and a["lido"])
            novo = regras.nivel_sugerido(antes_app, hist + da_sessao, da_sessao, lido)
            if novo != antes_app:
                s.niveis.append(NivelArq(cod, None, novo, "calculado pelo app"))
        calculados = {n.assunto for n in s.niveis} - explicitos
    else:
        calculados = set()
    usar_app = usar_app or set()

    mudancas = []
    for n in s.niveis:
        a = mapa.get(n.assunto)
        if a is not None:
            antes_app = estudo.nivel_em(conn, a["id"], iso(s.data), excluir_sessao=sessao_antiga)
            hist = recalculo.desempenhos_do_banco(conn, a["id"], n.assunto, iso(s.data), sessao_antiga)
        else:
            antes_app = n.antes if n.antes is not None else 0
            hist = []
        da_sessao = _desempenhos_do_arquivo(s, n.assunto)
        hist = hist + da_sessao
        lido = n.assunto in s.lidos or bool(a is not None and a["lido"])
        div = regras.divergencias(antes_app, n.depois, hist, da_sessao, lido)
        if n.antes is not None and a is not None and n.antes != antes_app:
            div.insert(0, f"o tutor diz que estava no nível {n.antes}; o app tinha {antes_app}")
        sugerido = regras.nivel_sugerido(antes_app, hist, da_sessao, lido)
        if s.calcular_niveis and n.assunto not in calculados and n.depois != sugerido:
            div.append(f"o tutor informou {n.depois}; pelas regras o app calcula {sugerido}")
        m = MudancaNivel(codigo=n.assunto, antes_app=antes_app, antes_tutor=n.antes, depois=n.depois,
                         sugerido=sugerido, motivo=n.motivo or "", divergencias=div,
                         calculado=n.assunto in calculados)
        if (n.assunto in usar_app or f"{s.id_sessao}:{n.assunto}" in usar_app) and m.sugerido != m.depois:
            m.depois, m.usou_app = m.sugerido, True
            m.motivo = f"nível do app (o tutor tinha informado {n.depois})"
            n.depois, n.motivo = m.depois, m.motivo
        mudancas.append(m)

    # erros recorrentes: mesma regra (sem acento, maiúsculas ou pontuação) do mesmo assunto em outra sessão
    if cid is not None and s.erros:
        anteriores = {(r[0], _norm_regra(r[1])) for r in conn.execute(
            "SELECT a.codigo, e.regra FROM erro e JOIN assunto a ON a.id = e.assunto_id WHERE e.concurso_id=? "
            "AND e.excluido_em IS NULL AND (? IS NULL OR e.sessao_id IS NOT ?)", (cid, sessao_antiga, sessao_antiga))}
        for e in s.erros:
            if not e.recorrente and (e.assunto, _norm_regra(e.regra)) in anteriores:
                e.recorrente = True

    if s.tipo_dia == "normal" and not s.lotes:
        avisos.append("Dia normal sem nenhum lote de questões.")
    if cid is not None and s.simulados:
        from . import simulados as sag
        for sim in s.simulados:
            tipo = sag.tipo_do_resultado(sim.tipo, sim.questoes)
            r = sag.candidato(conn, cid, sim.data, tipo)
            avisos.append(f"Simulado {tipo} de {iso(sim.data)}: " + (
                f"marca como feito o agendado para {r['data']}." if r is not None
                else "nenhum agendado parecido; fica registrado como avulso."))
    if cid is not None and s.horas_estudadas is not None:
        from ..repo import pomodoro as rp
        m = rp.minutos_por_dia(conn, cid).get(s.data.isoformat() if hasattr(s.data, "isoformat") else str(s.data))
        if m:
            tutor, app = f"{s.horas_estudadas:g}".replace(".", ","), f"{m / 60:.1f}".replace(".", ",")
            avisos.append(f"As horas mandadas pelo tutor ({tutor} h) serão ignoradas: o Pomodoro do app registrou "
                          f"{app} h nesse dia e prevalece (não soma).")
    return Previa(s, cid, cnome, existente is not None, novos, mudancas, avisos,
                  {k: r["nome"] for k, r in mapa.items() if r["nome"]})


def aplicar(conn, previa: Previa, criar_assuntos: bool = True, substituir: bool = False) -> int:
    """Grava a sessão numa transação só. Devolve o id interno da sessão."""
    s = previa.sessao
    if previa.ja_importada and not substituir:
        raise ErroRegra(f"A sessão {s.id_sessao} já foi importada. Escolha substituir para reimportar.")

    with transacao(conn):
        afetados: set[int] = set()
        antiga = estudo.sessao_por_id_externo(conn, s.id_sessao)
        if antiga:
            afetados |= estudo.assuntos_da_sessao(conn, antiga["id"])
            estudo.excluir_sessao(conn, antiga["id"])  # cascata apaga lotes, erros, níveis…

        cid = previa.concurso_id or criar_concurso(conn, {"nome": s.concurso})
        mapa = {k: r["id"] for k, r in rt.mapa_codigos(conn, cid).items()}

        def aid(codigo: str | None) -> int | None:
            if not codigo:
                return None
            if codigo not in mapa:
                if not criar_assuntos:
                    return None
                mapa[codigo], _ = garantir_assunto(conn, cid, codigo)
            return mapa[codigo]

        dstr = iso(s.data)
        agora = carimbo()
        sid = estudo.inserir_sessao(conn, cid, {
            "id_externo": s.id_sessao, "data": dstr, "tipo_dia": s.tipo_dia,
            "horas_planejadas": s.horas_planejadas if s.horas_planejadas is not None
            else rcfg.ler_float(conn, "horas_planejadas"),
            "horas_estudadas": s.horas_estudadas, "pomodoros": s.pomodoros,
            "origem": "arquivo", "observacoes": s.observacoes, "json_bruto": s.json_bruto,
            "importado_em": agora,
        })

        for cod in s.lidos:
            a = aid(cod)
            if a:
                conn.execute("UPDATE assunto SET lido=1, lido_em=COALESCE(lido_em, ?) WHERE id=?", (dstr, a))

        for i, l in enumerate(s.lotes):
            lid = estudo.inserir_lote(conn, sid, i, l)
            for cod in l.assuntos:
                a = aid(cod)
                if a:
                    estudo.ligar_lote_assunto(conn, lid, a)
                    afetados.add(a)
            for r in l.respostas:
                estudo.inserir_resposta(conn, lid, r, aid(r.assunto or (l.assuntos[0] if len(l.assuntos) == 1 else None)))

        for e in s.erros:
            estudo.inserir_erro(conn, cid, aid(e.assunto), sid, dstr, e.tipo, e.regra, e.fonte,
                                e.recorrente, "sessao")

        div_por_cod = {m.codigo: m for m in previa.mudancas}
        for n in s.niveis:
            a = aid(n.assunto)
            if not a:
                continue
            m = div_por_cod.get(n.assunto)
            antes = m.antes_app if m else (n.antes or 0)
            estudo.inserir_historico(
                conn, a, sid, dstr, antes, n.depois, n.motivo, "sessao",
                "; ".join(m.divergencias) if m and m.divergencias else None, agora)
            afetados.add(a)

        for r in s.revisoes:
            a = aid(r.assunto)
            if a:
                estudo.inserir_revisao(conn, a, sid, iso(r.data), "tutor")
                afetados.add(a)

        siglas = {d["sigla"].upper(): d["id"] for d in rt.disciplinas(conn, cid)}
        from . import simulados as sag
        for sim in s.simulados:
            tipo = sag.tipo_do_resultado(sim.tipo, sim.questoes)
            sim_id = estudo.inserir_simulado(conn, cid, sid, iso(sim.data), tipo, sim.nota_total, "sessao",
                                             sim.questoes, sim.tempo_min)
            sag.ligar(conn, cid, sim_id, sim.data, tipo)
            for sig, val in sim.disciplinas.items():
                if sig in siglas:
                    estudo.inserir_simulado_disciplina(conn, sim_id, siglas[sig], val.get("acertos"),
                                                       val.get("questoes"), val.get("tempo_min"))

        for cod in s.teorias:
            conn.execute("INSERT OR IGNORE INTO teoria (concurso_id, codigo, data, sessao_id) VALUES (?,?,?,?)",
                         (cid, cod, dstr, sid))

        for b in s.banco:
            pid = estudo.garantir_prova(conn, cid, b.prova)
            for num in b.numeros:
                estudo.marcar_questao_usada(conn, pid, num, aid(b.assunto), sid, dstr)

        recalculo.recalcular(conn, afetados)
    return sid
