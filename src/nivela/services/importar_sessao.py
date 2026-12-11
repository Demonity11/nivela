"""Importação do arquivo de sessão: prévia → confirmação → aplicação idempotente."""
from __future__ import annotations

from dataclasses import dataclass, field

from ..db import transacao
from ..domain import niveis as regras
from ..formats.sessao import SessaoArquivo, ler_sessao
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


def preparar(conn, texto: str, concurso_padrao: int | None = None) -> Previa:
    """Lê, valida e calcula a prévia. Não grava nada."""
    s = ler_sessao(texto)
    avisos: list[str] = []

    c = rc.por_nome(conn, s.concurso)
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

    existente = estudo.sessao_por_id_externo(conn, s.id_sessao)
    if existente and cid and existente["concurso_id"] != cid:
        raise ErroRegra(f"A sessão {s.id_sessao} já foi importada em outro concurso.")
    sessao_antiga = existente["id"] if existente else None

    mapa = rt.mapa_codigos(conn, cid) if cid else {}
    novos = sorted(cod for cod in s.codigos_citados() if cod not in mapa)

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
        mudancas.append(MudancaNivel(
            codigo=n.assunto, antes_app=antes_app, antes_tutor=n.antes, depois=n.depois,
            sugerido=regras.nivel_sugerido(antes_app, hist, da_sessao, lido),
            motivo=n.motivo or "", divergencias=div))

    if s.tipo_dia == "normal" and not s.lotes:
        avisos.append("Dia normal sem nenhum lote de questões.")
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
        for sim in s.simulados:
            sim_id = estudo.inserir_simulado(conn, cid, sid, iso(sim.data), sim.tipo, sim.nota_total, "sessao")
            for sig, val in sim.disciplinas.items():
                if sig in siglas:
                    estudo.inserir_simulado_disciplina(conn, sim_id, siglas[sig], val.get("acertos"),
                                                       val.get("questoes"), val.get("tempo_min"))

        for b in s.banco:
            pid = estudo.garantir_prova(conn, cid, b.prova)
            for num in b.numeros:
                estudo.marcar_questao_usada(conn, pid, num, aid(b.assunto), sid, dstr)

        recalculo.recalcular(conn, afetados)
    return sid
