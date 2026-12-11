"""Gera as capturas de tela do README com dados reais (os arquivos de exemplos/).

Uso: python scripts/capturas.py docs/img
Roda o app de verdade numa pasta de dados temporária, importa o arquivo do tutor e os
cartões, simula alguns dias de revisão de cartões e salva uma imagem de cada tela.
Feito para rodar no GitHub Actions (workflow "Capturas de tela"), no Windows.
"""
from __future__ import annotations

import os
import sys
import tempfile
from datetime import timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))
os.environ["APPDATA"] = tempfile.mkdtemp(prefix="nivela-capturas-")  # nunca toca nos dados reais
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # janela do tamanho que quisermos, sem depender da tela
if sys.platform == "win32":  # o modo offscreen lê as fontes por esta pasta
    os.environ.setdefault("QT_QPA_FONTDIR", os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts"))

# Relógio fixo em 12/12/2026 10h: dia com revisões na fila (o plano que o tutor fez em 10/12).
from datetime import datetime  # noqa: E402

from nivela import tempo  # noqa: E402

AGORA = datetime(2026, 12, 12, 10, 0, tzinfo=tempo.TZ)
tempo.agora = lambda: AGORA

from PySide6.QtCore import QEventLoop, QTimer  # noqa: E402
from PySide6.QtGui import QFont  # noqa: E402
from PySide6.QtWidgets import QApplication, QStyleFactory  # noqa: E402

from nivela import paths  # noqa: E402
from nivela.db import abrir, migrar  # noqa: E402
from nivela.services import cartoes as sc  # noqa: E402
from nivela.services import importacao_multipla as im  # noqa: E402
from nivela.ui.comum import Contexto  # noqa: E402
from nivela.ui.janela import JanelaPrincipal  # noqa: E402
from nivela.ui.tema import GerenciadorTema  # noqa: E402

sc._agora = lambda: AGORA

LARG, ALT = 1366, 820


def esperar(ms: int = 400) -> None:
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


def main(destino: Path) -> None:
    destino.mkdir(parents=True, exist_ok=True)
    app = QApplication(sys.argv)
    app.setStyle(QStyleFactory.create("Fusion"))
    app.setFont(QFont("Segoe UI", 10))
    conn = abrir(paths.arquivo_banco())
    migrar(conn)
    tema = GerenciadorTema("claro")
    tema.aplicar()
    ctx = Contexto(conn, tema, paths.pasta_backups())
    janela = JanelaPrincipal(ctx)
    janela.resize(LARG, ALT)
    janela.show()
    esperar()

    def foto(nome: str, ms: int = 500) -> None:
        esperar(ms)
        janela.grab().save(str(destino / f"{nome}.png"))
        print("ok", nome)

    ex = RAIZ / "exemplos"
    tudo = (ex / "importar_tudo_ibge_2026-12-10.txt").read_text(encoding="utf-8")
    cartoes = (ex / "cartoes_anki_ibge_ct1-ct3.txt").read_text(encoding="utf-8")
    pacote = tudo + "\n=== CARTOES TUTOR v1 ===\n" + cartoes + "=== FIM ===\n"

    # 1. Prévia da importação (banco ainda vazio)
    janela.navegar("importar")
    painel = janela.telas["importar"].painel
    painel.entrada.setPlainText(pacote)
    painel.analisar()
    foto("importar")

    # Grava tudo e simula uma semana de cartões: 3 novos por dia, revisões quando vencem,
    # e passos curtos de aprendizado repetidos 10 minutos depois (como numa sessão real).
    im.gravar(conn, pacote)
    from nivela.repo import config as rcfg
    rcfg.gravar(conn, "cartoes_novos_dia", "3")
    padrao = [3, 3, 4, 3, 2, 3, 1, 3, 3, 4]
    k = 0
    for dias_atras in range(7, 0, -1):
        momento = AGORA - timedelta(days=dias_atras, hours=1)
        for rodada in range(3):
            t = momento + timedelta(minutes=12 * rodada)
            for c in sc.fila_do_dia(conn, ctx.concurso_id, agora=t).cartoes:
                if c.estado.estado == "novo" or (c.estado.vence_em and c.estado.vence_em <= t):
                    sc.avaliar(conn, c.id, padrao[k % len(padrao)] if rodada == 0 else 3, t)
                    k += 1
    rcfg.gravar(conn, "cartoes_novos_dia", "20")
    painel.entrada.clear()
    painel.limpar()
    ctx.avisar_mudanca(concurso_trocou=True)

    # 2. Telas principais
    janela.navegar("inicio")
    foto("inicio")
    janela.navegar("conteudo")
    foto("edital_conteudo")
    janela.navegar("desempenho")
    t = janela.telas["desempenho"]
    t.abas.setCurrentIndex(0)
    foto("desempenho_assunto")
    t.abas.setCurrentIndex(1)
    foto("desempenho_disciplina")
    janela.navegar("cartoes")
    tc = janela.telas["cartoes"]
    tc.abas.setCurrentWidget(tc.estudar)
    tc.estudar.carregar()
    foto("cartoes_frente")
    tc.estudar.revelar()
    foto("cartoes_resposta")
    tc.abas.setCurrentWidget(tc.estat)
    foto("cartoes_estatisticas")
    janela.navegar("exportar")
    foto("exportar")

    # Pomodoro: três focos de manhã e um em andamento
    from datetime import timedelta

    from nivela.repo import conteudo as rt
    from nivela.repo import pomodoro as rp
    cid = ctx.concurso_id
    cts = [a for a in rt.assuntos(conn, cid) if a["codigo"].startswith("CT")][:3]
    for i, a in enumerate(cts):
        rp.inserir(conn, cid, AGORA.replace(hour=8) + timedelta(minutes=30 * i), 25, True, None, a["id"])
    tp = janela.telas["pomodoro"]
    tp.crono.iniciar(AGORA - timedelta(minutes=7))
    tp.crono.focos_no_ciclo = 3
    ctx.avisar_mudanca()
    janela.navegar("pomodoro")
    foto("pomodoro")
    tp.crono.parar(AGORA)
    tp._salvar_estado()

    # 3. Tema escuro
    tema.definir_modo("escuro")
    janela.navegar("inicio")
    foto("inicio_escuro", 800)
    conn.close()


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "docs/img"))
