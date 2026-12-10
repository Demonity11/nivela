"""Regras de nível (0 a 4) por assunto.

0 = não visto
1 = erra mesmo após explicação
2 = acerta com dúvida, ou 50–79% no lote
3 = ≥ 80% em lote de ≥ 5 questões, maioria sem dúvida, em 2 sessões diferentes,
    uma delas de revisão
4 = ≥ 85% em 2 lotes com pegadinhas

Sobe um degrau por vez a partir do nível 1. Saindo do 0, o primeiro lote posiciona
o assunto direto em 1 ou 2 (como um diagnóstico). Um lote bom isolado fica em 2.
Acerto no chute não conta; falha em revisão baixa 1 nível.

No modo normal o tutor decide o nível. Este módulo só calcula o que os dados
justificam e aponta divergências; quem corrige é o usuário.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

NIVEL_MIN, NIVEL_MAX = 0, 4
TETO_PRIMEIRA_CLASSIFICACAO = 2

NOMES_NIVEL = {
    0: "Não visto",
    1: "Erra após explicação",
    2: "Acerta com dúvida",
    3: "Domina",
    4: "Domina com pegadinhas",
}

# Abaixo destes percentuais, um lote de revisão conta como falha (chave = nível antes).
LIMIAR_FALHA_REVISAO = {2: 0.50, 3: 0.80, 4: 0.80}
TIPOS_REVISAO = {"revisao"}  # "misto" é lote de vários assuntos, não revisão


@dataclass(frozen=True)
class DesempenhoLote:
    """Desempenho de UM assunto em UM lote."""

    sessao: str          # identifica a sessão (para contar sessões diferentes)
    data: date
    tipo: str
    questoes: int
    acertos: int
    duvida: int = 0
    chute: int = 0
    pegadinhas: bool | None = None

    @property
    def taxa_valida(self) -> float:
        """Acerto sem contar os chutes."""
        if self.questoes <= 0:
            return 0.0
        return max(self.acertos - self.chute, 0) / self.questoes

    @property
    def maioria_sem_duvida(self) -> bool:
        firmes = self.acertos - self.duvida - self.chute
        return firmes * 2 > self.acertos

    @property
    def eh_revisao(self) -> bool:
        return self.tipo in TIPOS_REVISAO

    @property
    def bom_para_3(self) -> bool:
        return self.questoes >= 5 and self.taxa_valida >= 0.80 and self.maioria_sem_duvida

    @property
    def bom_para_4(self) -> bool:
        return self.pegadinhas is True and self.taxa_valida >= 0.85 and self.questoes >= 5


def nivel_justificado(lotes: list[DesempenhoLote], lido: bool = False) -> int:
    """Maior nível que o histórico justifica, ignorando a regra do degrau.

    Ter lido o assunto (sem lote ainda) justifica o nível 1.
    """
    lotes = [l for l in lotes if l.questoes > 0]
    if not lotes:
        return 1 if lido else 0
    nivel = 1
    if any(l.taxa_valida >= 0.50 for l in lotes):
        nivel = 2
    bons = [l for l in lotes if l.bom_para_3]
    if len({l.sessao for l in bons}) >= 2 and any(l.eh_revisao for l in bons):
        nivel = 3
        if sum(1 for l in lotes if l.bom_para_4) >= 2:
            nivel = 4
    return nivel


def falhou_revisao(lote: DesempenhoLote, nivel_antes: int) -> bool:
    limiar = LIMIAR_FALHA_REVISAO.get(nivel_antes)
    return bool(limiar) and lote.eh_revisao and lote.questoes > 0 and lote.taxa_valida < limiar


def nivel_sugerido(antes: int, historico: list[DesempenhoLote], da_sessao: list[DesempenhoLote],
                   lido: bool = False) -> int:
    """Nível que o app calcularia sozinho depois da sessão.

    ``historico`` inclui todos os lotes do assunto até a sessão (inclusive);
    ``da_sessao`` são só os lotes da sessão que está sendo avaliada.
    """
    if any(falhou_revisao(l, antes) for l in da_sessao):
        return max(antes - 1, NIVEL_MIN)
    if not da_sessao:
        return 1 if antes == 0 and lido else antes
    passo = TETO_PRIMEIRA_CLASSIFICACAO if antes == 0 else antes + 1
    alvo = min(nivel_justificado(historico, lido), passo)
    return max(antes, alvo)


def divergencias(
    antes: int,
    depois: int,
    historico: list[DesempenhoLote],
    da_sessao: list[DesempenhoLote],
    lido: bool = False,
) -> list[str]:
    """Compara o nível informado pelo tutor com as regras. Lista vazia = tudo certo."""
    msgs: list[str] = []
    if not NIVEL_MIN <= depois <= NIVEL_MAX:
        return [f"nível {depois} fora da escala 0–4"]
    if antes == 0 and depois > TETO_PRIMEIRA_CLASSIFICACAO:
        msgs.append(f"a primeira classificação vai no máximo ao nível {TETO_PRIMEIRA_CLASSIFICACAO}")
    elif antes > 0 and depois > antes + 1:
        msgs.append(f"subiu {depois - antes} degraus de uma vez (a regra é um por vez)")
    falha = any(falhou_revisao(l, antes) for l in da_sessao)
    if falha and depois >= antes:
        msgs.append("houve falha em revisão, que deveria baixar 1 nível")
    if depois > antes:
        just = nivel_justificado(historico, lido)
        if depois > just:
            msgs.append(f"os lotes registrados justificam no máximo o nível {just}")
            if depois == 4 and not any(l.pegadinhas for l in historico):
                msgs.append("nível 4 exige lotes marcados com pegadinhas")
    return msgs
