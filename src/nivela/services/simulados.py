"""Agenda de simulados: cadastro, situação, sugestão pelas fases do plano e ligação com o resultado.

A situação mostrada é calculada (não gravada), para se corrigir sozinha se uma sessão for reimportada:
- feito: tem resultado ligado (simulado_id) ou foi marcado à mão (situacao='feito');
- cancelado: situacao='cancelado';
- atrasado: ativo, sem resultado e a data já passou;
- agendado: o resto.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from ..db import transacao
from ..repo import concursos as rc
from ..tempo import br, de_iso, iso

TIPOS = {"completo": (60, 240), "curto": (30, 120)}     # tipo -> (questões, minutos)
NOMES_TIPO = {"completo": "completo", "curto": "curto", "personalizado": "personalizado"}
JANELA_LIGACAO = 7          # dias entre a data agendada e a do resultado para ligar os dois
SABADO, QUARTA = 5, 2


@dataclass
class Agendado:
    id: int
    data: date
    hora: str | None
    tipo: str
    questoes: int
    duracao_min: int
    observacao: str | None
    situacao: str          # agendado | atrasado | feito | cancelado
    simulado_id: int | None
    resultado: str = ""    # "24/30 · LP 6/8 MAT 7/7"

    def descricao(self) -> str:
        t = self.tipo if self.tipo != "personalizado" else f"{self.questoes}q/{self.duracao_min} min"
        return f"{self.data.isoformat()} {t}" + (f" {self.hora}" if self.hora else "")


def tipo_padrao(tipo: str) -> tuple[int, int]:
    return TIPOS.get(tipo, (30, 120))


def _situacao(r, hoje: date) -> str:
    if r["situacao"] == "cancelado":
        return "cancelado"
    if r["simulado_id"] is not None or r["situacao"] == "feito":
        return "feito"
    return "atrasado" if de_iso(r["data"]) < hoje else "agendado"


def resultado_texto(conn, simulado_id: int | None) -> str:
    if not simulado_id:
        return ""
    s = conn.execute("SELECT * FROM simulado WHERE id=?", (simulado_id,)).fetchone()
    if s is None:
        return ""
    por = conn.execute("SELECT d.sigla, sd.acertos, sd.questoes FROM simulado_disciplina sd JOIN disciplina d "
                       "ON d.id = sd.disciplina_id WHERE sd.simulado_id=? ORDER BY d.ordem", (simulado_id,)).fetchall()
    tot = f"{s['nota_total']:g}" if s["nota_total"] is not None else "?"
    if s["questoes"]:
        tot += f"/{s['questoes']}"
    partes = [f"{r['sigla']} {r['acertos']:g}" + (f"/{r['questoes']}" if r["questoes"] else "")
              for r in por if r["acertos"] is not None]
    return tot + (" · " + " ".join(partes) if partes else "")


def listar(conn, concurso_id: int, hoje: date, incluir_cancelados: bool = True) -> list[Agendado]:
    linhas = conn.execute("SELECT * FROM simulado_agendado WHERE concurso_id=? ORDER BY data, hora, id",
                          (concurso_id,)).fetchall()
    out = []
    for r in linhas:
        sit = _situacao(r, hoje)
        if sit == "cancelado" and not incluir_cancelados:
            continue
        out.append(Agendado(r["id"], de_iso(r["data"]), r["hora"], r["tipo"], r["questoes"], r["duracao_min"],
                            r["observacao"], sit, r["simulado_id"], resultado_texto(conn, r["simulado_id"])))
    return out


def proximo(conn, concurso_id: int, hoje: date) -> Agendado | None:
    return next((a for a in listar(conn, concurso_id, hoje, False) if a.situacao == "agendado"), None)


def atrasados(conn, concurso_id: int, hoje: date) -> list[Agendado]:
    return [a for a in listar(conn, concurso_id, hoje, False) if a.situacao == "atrasado"]


def do_dia(conn, concurso_id: int, dia: date) -> list[Agendado]:
    return [a for a in listar(conn, concurso_id, dia, False) if a.data == dia and a.situacao == "agendado"]


# --- edição ------------------------------------------------------------------------------

def salvar(conn, concurso_id: int, data: date, tipo: str, hora: str | None = None, questoes: int | None = None,
           duracao_min: int | None = None, observacao: str | None = None, agendado_id: int | None = None) -> int:
    q, m = tipo_padrao(tipo)
    q, m = questoes or q, duracao_min or m
    hora = (hora or "").strip() or None
    with transacao(conn):
        if agendado_id:
            conn.execute("UPDATE simulado_agendado SET data=?, hora=?, tipo=?, questoes=?, duracao_min=?, observacao=? "
                         "WHERE id=?", (iso(data), hora, tipo, q, m, observacao, agendado_id))
            return agendado_id
        return conn.execute("INSERT INTO simulado_agendado (concurso_id, data, hora, tipo, questoes, duracao_min, "
                            "observacao) VALUES (?,?,?,?,?,?,?)",
                            (concurso_id, iso(data), hora, tipo, q, m, observacao)).lastrowid


def definir_situacao(conn, agendado_id: int, situacao: str) -> None:
    """'ativo' (reativar), 'cancelado' ou 'feito' (feito sem importar o resultado)."""
    with transacao(conn):
        conn.execute("UPDATE simulado_agendado SET situacao=? WHERE id=?", (situacao, agendado_id))


def excluir(conn, agendado_id: int) -> None:
    with transacao(conn):
        conn.execute("DELETE FROM simulado_agendado WHERE id=?", (agendado_id,))


# --- sugestão pelas fases do plano ---------------------------------------------------------

@dataclass
class Fase:
    inicio: date
    fim: date
    itens: list[tuple[str, int, str | None]]     # (tipo, dia da semana 0=seg, hora)


def fases_padrao(conn, concurso_id: int, hoje: date) -> list[Fase]:
    """Fase 2: de hoje até prova−14, 1 curto por semana (sábado 13:00).
    Fase 3: prova−13 a prova−2, 1 completo no sábado 13:00 + 1 curto na quarta."""
    c = rc.obter(conn, concurso_id)
    prova = de_iso(c["data_prova"]) if c and c["data_prova"] else hoje + timedelta(days=42)
    ini3, fim3 = prova - timedelta(days=13), prova - timedelta(days=2)
    fases = []
    if hoje <= ini3 - timedelta(days=1):
        fases.append(Fase(hoje, ini3 - timedelta(days=1), [("curto", SABADO, "13:00")]))
    fases.append(Fase(max(hoje, ini3), fim3, [("completo", SABADO, "13:00"), ("curto", QUARTA, "13:00")]))
    return fases


def sugerir(conn, concurso_id: int, fases: list[Fase], hoje: date) -> list[tuple[date, str, str | None]]:
    """Datas sugeridas, sem repetir dia que já tem simulado ativo e nunca no dia da prova."""
    c = rc.obter(conn, concurso_id)
    prova = de_iso(c["data_prova"]) if c and c["data_prova"] else None
    ocupados = {a.data for a in listar(conn, concurso_id, hoje, False) if a.situacao != "cancelado"}
    out = []
    for f in fases:
        d = f.inicio
        while d <= f.fim:
            for tipo, dia_semana, hora in f.itens:
                if d.weekday() == dia_semana and d >= hoje and d != prova and d not in ocupados:
                    out.append((d, tipo, hora))
                    ocupados.add(d)
            d += timedelta(days=1)
    return sorted(out)


def salvar_sugestao(conn, concurso_id: int, itens) -> int:
    for d, tipo, hora in itens:
        salvar(conn, concurso_id, d, tipo, hora)
    return len(itens)


# --- ligação com o resultado importado ---------------------------------------------------------

def tipo_do_resultado(tipo: str | None, questoes: int | None) -> str:
    t = (tipo or "").strip().lower()
    if t in TIPOS or t == "personalizado":
        return t
    if questoes:
        return "completo" if questoes >= 50 else "curto"
    return "completo"


def candidato(conn, concurso_id: int, data: date, tipo: str):
    """O agendado sem resultado, do mesmo tipo, com a data mais próxima (até JANELA_LIGACAO dias)."""
    linhas = conn.execute("SELECT * FROM simulado_agendado WHERE concurso_id=? AND tipo=? AND situacao='ativo' "
                          "AND simulado_id IS NULL", (concurso_id, tipo)).fetchall()
    perto = [(abs((de_iso(r["data"]) - data).days), r["data"], r) for r in linhas
             if abs((de_iso(r["data"]) - data).days) <= JANELA_LIGACAO]
    return min(perto, key=lambda x: (x[0], x[1]))[2] if perto else None


def ligar(conn, concurso_id: int, simulado_id: int, data: date, tipo: str) -> str:
    """Liga o resultado ao agendado mais próximo. Devolve a frase para a prévia/resumo."""
    r = candidato(conn, concurso_id, data, tipo)
    if r is None:
        return f"Simulado {tipo} de {br(iso(data))} registrado como avulso (nenhum agendado parecido)."
    conn.execute("UPDATE simulado_agendado SET simulado_id=? WHERE id=?", (simulado_id, r["id"]))
    return f"Marca como feito o simulado {tipo} agendado para {br(r['data'])}."


def linhas_contexto(conn, concurso_id: int, hoje: date) -> list[str]:
    """As linhas de simulados do CONTEXTO NIVELA."""
    lista = listar(conn, concurso_id, hoje, False)
    futuros = [a for a in lista if a.situacao == "agendado"][:4]
    atras = [a for a in lista if a.situacao == "atrasado"]
    L = ["Simulados agendados: " + (" · ".join(a.descricao() for a in futuros) or "nenhum"),
         "Simulados atrasados: " + (" · ".join(f"{a.descricao()} (não feito)" for a in atras) or "nenhum")]
    ultimos = conn.execute("SELECT * FROM simulado WHERE concurso_id=? ORDER BY data DESC, id DESC LIMIT 3",
                           (concurso_id,)).fetchall()
    if ultimos:
        L.append("Últimos simulados:")
        for s in ultimos:
            por = conn.execute("SELECT d.sigla, sd.acertos, sd.questoes FROM simulado_disciplina sd JOIN disciplina d "
                               "ON d.id = sd.disciplina_id WHERE sd.simulado_id=? ORDER BY d.ordem",
                               (s["id"],)).fetchall()
            tot = "?" if s["nota_total"] is None else f"{s['nota_total']:g}" + (f"/{s['questoes']}" if s["questoes"]
                                                                                 else "")
            disc = " ".join(f"{r['sigla']}={r['acertos']:g}" + (f"/{r['questoes']}" if r["questoes"] else "")
                            for r in por if r["acertos"] is not None)
            L.append(f"- {s['data']} {s['tipo'] or ''} total={tot} {disc}".replace("  ", " ").rstrip())
    return L
