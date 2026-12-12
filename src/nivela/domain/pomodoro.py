"""Cronômetro pomodoro, sem interface: a tela chama tick() a cada segundo com o relógio atual.

Fases: parado → foco → pausa (ou pausa longa a cada N focos) → foco pronto (espera o aluno
clicar em Iniciar). A pausa começa sozinha, ou, com pausa_automatica=False, fica pronta esperando o clique. O tempo de foco conta só o tempo rodando (pausar o foco não conta).
O estado vira um dict simples para ser salvo e retomado se o app fechar no meio.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

PARADO, FOCO, PAUSA, LONGA = "parado", "foco", "pausa", "longa"
NOMES = {PARADO: "Pronto para focar", FOCO: "Foco", PAUSA: "Pausa", LONGA: "Pausa longa"}
MINIMO_PARCIAL_SEG = 60      # foco interrompido com menos de 1 minuto não vale a pena guardar


@dataclass
class Ajustes:
    foco: int = 25
    pausa: int = 5
    longa: int = 15
    ciclo: int = 4       # pausa longa a cada N focos
    pausa_automatica: bool = True   # False: a pausa fica pronta e espera o aluno clicar (terminar o que fazia)

    def duracao(self, fase: str) -> int:
        """Segundos da fase."""
        return 60 * {FOCO: self.foco, PAUSA: self.pausa, LONGA: self.longa}.get(fase, self.foco)


@dataclass
class FocoConcluido:
    inicio: datetime
    minutos: float
    completo: bool       # False = parcial (interrompido e guardado)


@dataclass
class Cronometro:
    ajustes: Ajustes = field(default_factory=Ajustes)
    fase: str = PARADO
    decorrido: float = 0.0               # segundos já contados na fase atual
    retomado_em: datetime | None = None  # rodando desde (None = parado/pausado)
    inicio_foco: datetime | None = None
    focos_no_ciclo: int = 0

    # --- consultas ---------------------------------------------------------------------

    @property
    def rodando(self) -> bool:
        return self.retomado_em is not None

    def _contado(self, agora: datetime) -> float:
        extra = (agora - self.retomado_em).total_seconds() if self.retomado_em else 0.0
        return self.decorrido + max(0.0, extra)

    def restante(self, agora: datetime) -> float:
        """Segundos que faltam na fase (no estado parado, a duração de um foco)."""
        fase = FOCO if self.fase == PARADO else self.fase
        return max(0.0, self.ajustes.duracao(fase) - self._contado(agora))

    def foco_contado(self, agora: datetime) -> float:
        return self._contado(agora) if self.fase == FOCO else 0.0

    # --- ações ---------------------------------------------------------------------

    def iniciar(self, agora: datetime) -> None:
        """Começa um foco (se parado) ou retoma a fase pausada."""
        if self.fase == PARADO:
            self.fase, self.decorrido, self.inicio_foco = FOCO, 0.0, agora
        if not self.rodando:
            self.retomado_em = agora

    def pausar(self, agora: datetime) -> None:
        if self.rodando:
            self.decorrido = self._contado(agora)
            self.retomado_em = None

    def pular_pausa(self) -> None:
        if self.fase in (PAUSA, LONGA):
            self._zerar()

    def parar(self, agora: datetime) -> FocoConcluido | None:
        """Interrompe tudo. Se havia foco com pelo menos 1 minuto, devolve o parcial (a tela pergunta)."""
        parcial = None
        if self.fase == FOCO and self.inicio_foco is not None:
            s = self._contado(agora)
            if s >= MINIMO_PARCIAL_SEG:
                parcial = FocoConcluido(self.inicio_foco, round(s / 60, 1), False)
        self._zerar()
        return parcial

    def tick(self, agora: datetime) -> list:
        """Avança o relógio. Devolve eventos: FocoConcluido e/ou a string 'pausa_concluida'."""
        eventos: list = []
        if not self.rodando or self.restante(agora) > 0:
            return eventos
        if self.fase == FOCO:
            eventos.append(FocoConcluido(self.inicio_foco or agora, self.ajustes.foco, True))
            self.focos_no_ciclo += 1
            longa = self.ajustes.ciclo > 0 and self.focos_no_ciclo % self.ajustes.ciclo == 0
            self.fase, self.decorrido, self.inicio_foco = (LONGA if longa else PAUSA), 0.0, None
            self.retomado_em = agora if self.ajustes.pausa_automatica else None
        else:
            eventos.append("pausa_concluida")
            self._zerar()                     # o próximo foco espera o aluno clicar em Iniciar
        return eventos

    def _zerar(self) -> None:
        self.fase, self.decorrido, self.retomado_em, self.inicio_foco = PARADO, 0.0, None, None

    # --- salvar e retomar -------------------------------------------------------------------

    def para_dict(self, agora: datetime) -> dict:
        return {"fase": self.fase, "decorrido": self._contado(agora),
                "inicio_foco": self.inicio_foco.isoformat() if self.inicio_foco else None,
                "focos_no_ciclo": self.focos_no_ciclo, "rodando": self.rodando, "salvo_em": agora.isoformat()}

    @classmethod
    def de_dict(cls, d: dict, ajustes: Ajustes) -> "Cronometro":
        """Retoma sempre pausado: quem decide continuar é o aluno."""
        c = cls(ajustes)
        c.fase = d.get("fase", PARADO)
        if c.fase not in NOMES:
            c.fase = PARADO
        c.decorrido = min(float(d.get("decorrido") or 0.0), float(ajustes.duracao(c.fase)))
        c.inicio_foco = datetime.fromisoformat(d["inicio_foco"]) if d.get("inicio_foco") else None
        c.focos_no_ciclo = int(d.get("focos_no_ciclo") or 0)
        return c


def formatar(segundos: float) -> str:
    s = int(round(segundos))
    return f"{s // 60:02d}:{s % 60:02d}"


def formatar_horas(minutos: float) -> str:
    """95 → '1h35'; 40 → '40 min'."""
    m = int(round(minutos))
    if m < 60:
        return f"{m} min"
    return f"{m // 60}h{m % 60:02d}"
