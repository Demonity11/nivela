"""Gera as capturas do app Android (celular e tablet) para a documentação.

Roda o app Kivy de verdade numa janela do tamanho de um celular e de um tablet, com os dados de
exemplos/ e o relógio fixo em 12/12/2026 10h (igual às capturas do PC). Não usa rede nem dados reais.
Uso (Linux, sem tela):  xvfb-run python android/capturas.py docs/img/android
"""
from __future__ import annotations

import os
import sys
import tempfile
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(RAIZ / "src"), str(RAIZ / "android")]
PASTA = tempfile.mkdtemp(prefix="nivela-capturas-android-")
os.environ["APPDATA"] = PASTA
os.environ.setdefault("KIVY_METRICS_DENSITY", "2")   # imagens nítidas: 1 dp = 2 px
os.environ.setdefault("KIVY_NO_ARGS", "1")
DENS = float(os.environ["KIVY_METRICS_DENSITY"])
CELULAR = (int(412 * DENS), int(860 * DENS))
TABLET = (int(1200 * DENS), int(750 * DENS))

from kivy.config import Config  # noqa: E402

Config.set("graphics", "width", str(CELULAR[0]))
Config.set("graphics", "height", str(CELULAR[1]))
Config.set("graphics", "resizable", "1")

from nivela import tempo  # noqa: E402

AGORA = datetime(2026, 12, 12, 10, 0, tzinfo=tempo.TZ)
tempo.agora = lambda: AGORA

from kivy.clock import Clock  # noqa: E402
from kivy.core.window import Window  # noqa: E402
from kivy.uix.scrollview import ScrollView  # noqa: E402

import main as M  # noqa: E402
from nivela import paths  # noqa: E402
from nivela.db import abrir, migrar  # noqa: E402
from nivela.services import cartoes as sc  # noqa: E402
from nivela.services import celular as ce  # noqa: E402
from nivela.services import importacao_multipla as im  # noqa: E402
from nivela.services import sincronizacao as sy  # noqa: E402

sc._agora = lambda: AGORA
EXEMPLOS = RAIZ / "exemplos"


def preparar_banco() -> None:
    conn = abrir(paths.arquivo_banco())
    migrar(conn)
    tudo = (EXEMPLOS / "importar_tudo_ibge_2026-12-10.txt").read_text(encoding="utf-8")
    cartoes = (EXEMPLOS / "cartoes_anki_ibge_ct1-ct3.txt").read_text(encoding="utf-8")
    im.gravar(conn, tudo + "\n=== CARTOES TUTOR v1 ===\n" + cartoes + "=== FIM ===\n", hoje=AGORA.date())
    # "conectado" só para abrir direto nas abas (a sincronização fica desligada abaixo)
    sy._gravar(conn, sync_servidor="https://exemplo.invalid", sync_token="captura", sync_email="voce@exemplo.com",
               sync_quando=AGORA.isoformat())
    conn.close()


class AppCaptura(M.NivelaApp):
    @property
    def user_data_dir(self):
        return PASTA

    def sincronizar(self, silencioso=False):   # sem rede nas capturas
        pass

    def procurar_atualizacao(self, automatico):
        pass


def rolar(app, quanto):
    for w in app.area.walk():
        if isinstance(w, ScrollView):
            w.scroll_y = quanto
            return


def main(destino: Path) -> None:
    destino.mkdir(parents=True, exist_ok=True)
    preparar_banco()
    app = AppCaptura()

    def edital_aberto():
        discs = ce.conteudo(app.conn, ce.concurso_atual(app.conn)[0])[0]
        app.edital_abertas = {d.titulo for d in discs[:1]}
        app.abrir_aba("edital")

    def estudo():
        app.abrir_aba("cartoes")
        app.ir_estudo()
        app._desenhar_cartao(True)

    passos = [
        (CELULAR, lambda: app.abrir_aba("inicio"), "celular-inicio.png"),
        (CELULAR, lambda: rolar(app, 0.45), "celular-inicio-mapa.png"),
        (CELULAR, edital_aberto, "celular-edital.png"),
        (CELULAR, lambda: app.abrir_aba("desempenho"), "celular-desempenho.png"),
        (CELULAR, lambda: app.abrir_aba("cartoes"), "celular-cartoes.png"),
        (CELULAR, estudo, "celular-estudo.png"),
        (CELULAR, lambda: app.abrir_aba("ajustes"), "celular-ajustes.png"),
        (TABLET, lambda: app.abrir_aba("inicio"), "tablet-inicio.png"),
        (TABLET, lambda: app.abrir_aba("desempenho"), "tablet-desempenho.png"),
    ]

    def proximo(i):
        if i >= len(passos):
            app.stop()
            return
        tamanho, acao, nome = passos[i]
        if tuple(Window.size) != tamanho:
            Window.size = tamanho
        Clock.schedule_once(lambda *_: (acao(), Clock.schedule_once(lambda *_: tirar(i), 1.0)), 0.6)

    def tirar(i):
        alvo = destino / passos[i][2]
        if alvo.exists():
            alvo.unlink()
        feito = Window.screenshot(name=str(alvo))   # o Kivy acrescenta um número ao nome
        if feito:
            os.replace(feito, alvo)
        print("captura:", alvo.name, Window.size)
        Clock.schedule_once(lambda *_: proximo(i + 1), 0.2)

    Clock.schedule_once(lambda *_: proximo(0), 1.5)
    app.run()


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "docs/img/android"))
