"""Importação do edital estruturado: mescla com o que já existe, sem mexer em níveis."""
from __future__ import annotations

from dataclasses import dataclass, field

from ..db import transacao
from ..formats.edital import EditalArquivo, ler_edital
from ..repo import concursos as rc
from ..repo import conteudo as rt
from . import recalculo
from .conteudo import ErroRegra, PALETA_DISCIPLINAS

NOMES_CAMPO = {
    "nome": "Nome", "sigla": "Sigla", "orgao": "Órgão", "cargo": "Cargo", "banca": "Banca",
    "escolaridade": "Escolaridade", "data_prova": "Data da prova", "hora_prova": "Horário",
    "duracao_min": "Duração (min)", "total_questoes": "Total de questões", "alternativas": "Alternativas",
    "nota_minima": "Nota mínima", "meta_nota": "Meta", "desconto_erro": "Erro desconta",
    "link_edital": "Link do edital", "observacoes": "Observações",
}


@dataclass
class PreviaEdital:
    edital: EditalArquivo
    concurso_id: int | None
    concurso_nome: str
    campos: list[tuple[str, object, object]]          # (campo, antes, depois)
    disciplinas_novas: list[str]
    disciplinas_alteradas: list[str]
    assuntos_novos: list[str]
    assuntos_alterados: list[str]
    nomes_novos: int                                  # assuntos que passam a ter nome
    avisos: list[str] = field(default_factory=list)

    @property
    def sem_mudancas(self) -> bool:
        return not (self.campos or self.disciplinas_novas or self.disciplinas_alteradas or self.assuntos_novos
                    or self.assuntos_alterados or self.edital.criterios is not None or self.edital.datas)


def _campos_disc(d) -> dict:
    campos = {"nome": d.nome, "n_questoes": d.questoes, "peso": d.peso, "minimo": d.minimo, "cor": d.cor}
    return {k: v for k, v in campos.items() if v is not None}


def _campos_assunto(a) -> dict:
    campos = {"nome": a.nome, "paginas": a.paginas,
              "estrela": None if a.estrela is None else int(a.estrela),
              "questoes_estimadas": a.questoes_estimadas, "meta_nivel": a.meta}
    return {k: v for k, v in campos.items() if v is not None}


def _difere(linha, campos: dict) -> bool:
    return any(linha[k] != v for k, v in campos.items())


def preparar(conn, texto: str, concurso_id: int | None = None) -> PreviaEdital:
    e = ler_edital(texto)
    avisos = list(e.avisos)
    c = None
    if concurso_id:
        c = rc.obter(conn, concurso_id)
    else:
        for chave in ("nome", "sigla"):
            if e.concurso.get(chave):
                c = rc.por_nome(conn, e.concurso[chave])
                if c:
                    break
    if c is None and not e.concurso.get("nome"):
        raise ErroRegra("O edital não diz o nome do concurso e não achei um concurso parecido. "
                        "Ative o concurso certo e marque “importar no concurso ativo”.")

    campos = []
    if c is not None:
        for k, novo in e.concurso.items():
            if c[k] != novo:
                campos.append((k, c[k], novo))
    else:
        campos = [(k, None, v) for k, v in e.concurso.items()]
        avisos.insert(0, f"O concurso “{e.concurso['nome']}” será criado.")

    discs = {d["sigla"].upper(): d for d in rt.disciplinas(conn, c["id"])} if c else {}
    assuntos = rt.mapa_codigos(conn, c["id"]) if c else {}
    dn, da, an, aa, nomes = [], [], [], [], 0
    for d in e.disciplinas:
        atual = discs.get(d.sigla)
        if atual is None:
            dn.append(d.sigla)
        elif _difere(atual, _campos_disc(d)):
            da.append(d.sigla)
        for a in d.assuntos:
            ex = assuntos.get(a.codigo)
            ca = _campos_assunto(a)
            if ex is None:
                an.append(a.codigo)
                nomes += bool(a.nome)
            else:
                if ex["disciplina_id"] != (atual["id"] if atual else None):
                    ca["_disciplina"] = d.sigla
                if _difere(ex, {k: v for k, v in ca.items() if not k.startswith("_")}) or "_disciplina" in ca:
                    aa.append(a.codigo)
                nomes += bool(a.nome) and not ex["nome"]
    return PreviaEdital(e, c["id"] if c else None, c["nome"] if c else e.concurso["nome"], campos,
                        dn, da, an, aa, nomes, avisos)


def aplicar(conn, previa: PreviaEdital) -> int:
    e = previa.edital
    with transacao(conn):
        cid = previa.concurso_id
        if cid is None:
            cid = rc.inserir(conn, dict(e.concurso))
            if rc.ativo(conn) is None:
                rc.definir_ativo(conn, cid)
        else:
            rc.atualizar(conn, cid, dict(e.concurso))

        discs = {d["sigla"].upper(): d["id"] for d in rt.disciplinas(conn, cid)}
        assuntos = {k: r["id"] for k, r in rt.mapa_codigos(conn, cid).items()}
        ordem_disc = 0
        for d in e.disciplinas:
            campos = _campos_disc(d)
            if d.sigla in discs:
                did = discs[d.sigla]
                rt.atualizar_disciplina(conn, did, dict(campos, ordem=ordem_disc))
            else:
                campos.setdefault("nome", d.sigla)
                campos.setdefault("cor", PALETA_DISCIPLINAS[len(discs) % len(PALETA_DISCIPLINAS)])
                did = rt.inserir_disciplina(conn, cid, dict(campos, sigla=d.sigla, ordem=ordem_disc))
                discs[d.sigla] = did
            ordem_disc += 1
            for i, a in enumerate(d.assuntos):
                campos = dict(_campos_assunto(a), disciplina_id=did, ordem=i)
                if a.codigo in assuntos:
                    rt.atualizar_assunto(conn, assuntos[a.codigo], campos)
                else:
                    assuntos[a.codigo] = rt.inserir_assunto(conn, cid, dict(campos, codigo=a.codigo,
                                                                            nome=a.nome or ""))
            # assuntos que existem no app mas não vieram no edital vão para o fim, sem perder nada
            fora = conn.execute(
                "SELECT id FROM assunto WHERE disciplina_id=? AND codigo NOT IN (%s) ORDER BY ordem, id"
                % ",".join("?" * len(d.assuntos)) if d.assuntos else
                "SELECT id FROM assunto WHERE disciplina_id=? ORDER BY ordem, id",
                [did] + [a.codigo for a in d.assuntos]).fetchall()
            for k, r in enumerate(fora):
                conn.execute("UPDATE assunto SET ordem=? WHERE id=?", (len(d.assuntos) + k, r[0]))
        # disciplinas que não vieram no edital ficam depois das que vieram
        for k, r in enumerate(conn.execute(
                "SELECT id FROM disciplina WHERE concurso_id=? AND sigla NOT IN (%s) ORDER BY ordem, id"
                % ",".join("?" * len(e.disciplinas)) if e.disciplinas else
                "SELECT id FROM disciplina WHERE concurso_id=? ORDER BY ordem, id",
                [cid] + [d.sigla for d in e.disciplinas]).fetchall()):
            conn.execute("UPDATE disciplina SET ordem=? WHERE id=?", (len(e.disciplinas) + k, r[0]))

        if e.criterios is not None:
            conn.execute("DELETE FROM criterio_desempate WHERE concurso_id=?", (cid,))
            for i, (desc, sig) in enumerate(e.criterios):
                conn.execute("INSERT INTO criterio_desempate (concurso_id, ordem, descricao, disciplina_id) "
                             "VALUES (?,?,?,?)", (cid, i, desc, discs.get(sig) if sig else None))
        if e.datas is not None:
            conn.execute("DELETE FROM concurso_data WHERE concurso_id=?", (cid,))
            for tipo, data, desc in e.datas:
                conn.execute("INSERT INTO concurso_data (concurso_id, tipo, data, descricao) VALUES (?,?,?,?)",
                             (cid, tipo, data, desc))
        recalculo.recalcular_concurso(conn, cid)
    return cid
