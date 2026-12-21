"""Nivela para Android (Kivy): abas Início, Edital, Desempenho, Cartões e Ajustes.

Início, Edital e Desempenho são somente leitura e mostram o mesmo que o PC. Cartões estuda offline.
Funciona sem internet; sincroniza com o PC e se atualiza sozinho pelo GitHub (como no Windows).
A lógica fica em ``nivela.services.celular`` (testada no PC); aqui só a tela.
No build, o workflow copia ``src/nivela`` para esta pasta.
"""
from __future__ import annotations

import os
import sys
import threading
import traceback
import weakref
from pathlib import Path

AQUI = Path(__file__).resolve().parent
if not (AQUI / "nivela").exists():  # rodando do repositório, no PC
    sys.path.insert(0, str(AQUI.parent / "src"))
sys.path.insert(0, str(AQUI))

from kivy.app import App  # noqa: E402
from kivy.base import ExceptionHandler, ExceptionManager  # noqa: E402
from kivy.clock import Clock  # noqa: E402
from kivy.core.window import Window  # noqa: E402
from kivy.graphics import Color, Line, Rectangle  # noqa: E402
from kivy.metrics import dp, sp  # noqa: E402
from kivy.uix.behaviors import ButtonBehavior  # noqa: E402
from kivy.uix.boxlayout import BoxLayout  # noqa: E402
from kivy.uix.button import Button  # noqa: E402
from kivy.uix.checkbox import CheckBox  # noqa: E402
from kivy.uix.floatlayout import FloatLayout  # noqa: E402
from kivy.uix.gridlayout import GridLayout  # noqa: E402
from kivy.uix.label import Label  # noqa: E402
from kivy.uix.popup import Popup  # noqa: E402
from kivy.uix.scrollview import ScrollView  # noqa: E402
from kivy.uix.spinner import Spinner  # noqa: E402
from kivy.uix.stacklayout import StackLayout  # noqa: E402
from kivy.uix.textinput import TextInput  # noqa: E402
from kivy.uix.widget import Widget  # noqa: E402
from kivy.utils import get_color_from_hex  # noqa: E402

import instalador  # noqa: E402

FUNDO = (0.07, 0.09, 0.15, 1)
CARTAO = (0.12, 0.16, 0.22, 1)
BARRA = (0.09, 0.12, 0.18, 1)
ABA_ATIVA = (0.16, 0.25, 0.42, 1)
TEXTO_ABA = (0.75, 0.78, 0.84, 1)
TEXTO_ABA_ATIVA = (0.62, 0.79, 1, 1)
PRIMARIA = (0.15, 0.39, 0.92, 1)
PERIGO = (0.78, 0.22, 0.22, 1)
NEUTRO = (0.22, 0.26, 0.33, 1)
SUAVE = (0.62, 0.66, 0.72, 1)
COR_LACUNA = "#60A5FA"
LARGURA_MAX = 760      # dp: em tablet o conteúdo fica centralizado nessa largura
LARGURA_LATERAL = 900  # dp: a partir daqui as abas viram barra lateral
ABAS = [("inicio", "Início"), ("edital", "Edital"), ("desempenho", "Desempenho"), ("cartoes", "Cartões"),
        ("ajustes", "Ajustes")]

_largos: "weakref.WeakSet" = weakref.WeakSet()


def _margem_lateral() -> float:
    largura = Window.width - (dp(150) if Window.width >= dp(LARGURA_LATERAL) else 0)
    return max(dp(12), (largura - dp(LARGURA_MAX)) / 2)


def _ajustar_larguras(*_):
    m = _margem_lateral()
    for w in list(_largos):
        w.padding = (m, w.padding_vertical, m, w.padding_vertical)


def largo(caixa, vertical=12):
    """Faz a caixa usar no máximo LARGURA_MAX de largura, centralizada (tablet e paisagem)."""
    caixa.padding_vertical = dp(vertical)
    _largos.add(caixa)
    m = _margem_lateral()
    caixa.padding = (m, dp(vertical), m, dp(vertical))
    return caixa


# --- peças de tela ----------------------------------------------------------------

def fundo(w, cor=CARTAO):
    with w.canvas.before:
        Color(*cor)
        r = Rectangle(pos=w.pos, size=w.size)
    w.bind(pos=lambda o, v: setattr(r, "pos", v), size=lambda o, v: setattr(r, "size", v))
    return w


def texto(t="", tam=15, cor=(1, 1, 1, 1), negrito=False, alinhar="left", markup=True):
    """Label que quebra linha e cresce para caber o texto."""
    l = Label(text=t, font_size=sp(tam), color=cor, bold=negrito, halign=alinhar, valign="top",
              markup=markup, size_hint_y=None)
    l.bind(width=lambda w, v: setattr(w, "text_size", (v, None)),
           texture_size=lambda w, v: setattr(w, "height", v[1] + dp(4)))
    return l


def botao(t, ao_tocar, cor=PRIMARIA, altura=48, tam=15):
    b = Button(text=t, font_size=sp(tam), size_hint_y=None, height=dp(altura), background_normal="",
               background_color=cor, halign="center", markup=True)
    b.bind(on_release=lambda *_: ao_tocar(), size=lambda w, v: setattr(w, "text_size", (v[0] - dp(8), None)))
    return b


def campo(dica, senha=False, valor=""):
    return TextInput(hint_text=dica, text=valor, password=senha, multiline=False, size_hint_y=None,
                     height=dp(48), font_size=sp(16), write_tab=False,
                     background_color=(0.95, 0.96, 0.98, 1), padding=(dp(10), dp(12)))


def coluna(espaco=10):
    c = BoxLayout(orientation="vertical", spacing=dp(espaco), size_hint_y=None)
    c.bind(minimum_height=c.setter("height"))
    return largo(c)


def bloco(espaco=6, padding=10):
    """Cartão com fundo (como os Cards do PC)."""
    c = BoxLayout(orientation="vertical", spacing=dp(espaco), padding=dp(padding), size_hint_y=None)
    c.bind(minimum_height=c.setter("height"))
    return fundo(c)


def rolagem(conteudo):
    s = ScrollView(do_scroll_x=False)
    s.add_widget(conteudo)
    return s


def titulo_secao(t):
    return texto(t, 17, negrito=True)


def kpis(lista, colunas):
    g = GridLayout(cols=colunas, spacing=dp(8), size_hint_y=None)
    g.bind(minimum_height=g.setter("height"))
    for k in lista:
        b = bloco(2, 8)
        b.add_widget(texto(k.rotulo, 12, SUAVE))
        b.add_widget(texto(f"[b]{k.valor}[/b]", 22))
        if k.detalhe:
            b.add_widget(texto(k.detalhe, 11, SUAVE))
        g.add_widget(b)
    return g


class Quadro(Widget):
    """Quadro de desenho por cima do cartão (S-Pen ou dedo), como o do AnkiDroid.

    Os traços ficam em ``linhas`` (listas de pontos) para sobreviver ao "Mostrar resposta".
    A rejeição da palma é do próprio Android/tablet: aqui cada toque vira um traço.
    """

    COR = (1, 0.84, 0.35, 1)

    def __init__(self, linhas, **kw):
        super().__init__(**kw)
        self.linhas = linhas
        self.bind(pos=self._redesenhar, size=self._redesenhar)

    def _redesenhar(self, *_):
        self.canvas.clear()
        with self.canvas:
            Color(*self.COR)
            for pts in self.linhas:
                Line(points=self._abs(pts), width=dp(1.6))

    def _abs(self, pts):   # guarda relativo ao quadro (gira a tela sem bagunçar o desenho)
        return [v * (self.width if i % 2 == 0 else self.height) + (self.x if i % 2 == 0 else self.y)
                for i, v in enumerate(pts)]

    def _rel(self, x, y):
        return [(x - self.x) / max(self.width, 1), (y - self.y) / max(self.height, 1)]

    def on_touch_down(self, toque):
        if not self.collide_point(*toque.pos):
            return False
        pts = self._rel(*toque.pos)
        self.linhas.append(pts)
        with self.canvas:
            Color(*self.COR)
            toque.ud["linha"] = Line(points=self._abs(pts), width=dp(1.6))
        toque.ud["pts"] = pts
        toque.grab(self)
        return True

    def on_touch_move(self, toque):
        if toque.grab_current is not self or "linha" not in toque.ud:
            return False
        toque.ud["pts"] += self._rel(*toque.pos)
        toque.ud["linha"].points += [toque.x, toque.y]
        return True

    def on_touch_up(self, toque):
        if toque.grab_current is self:
            toque.ungrab(self)
            return True
        return False

    def limpar(self):
        self.linhas.clear()
        self.canvas.clear()


class LinhaToque(ButtonBehavior, BoxLayout):
    """Linha inteira tocável (ex.: um assunto no Edital)."""


def selo(t, cor_hex, lado=30):
    """Quadradinho colorido com um número (nível), preso no alto da linha."""
    s = Label(text=t, bold=True, font_size=sp(13), size_hint=(None, None), size=(dp(lado), dp(lado)))
    fundo(s, get_color_from_hex(cor_hex))
    caixa = BoxLayout(orientation="vertical", size_hint_x=None, width=dp(lado))
    caixa.add_widget(s)
    caixa.add_widget(Widget())
    return caixa


def mostrar(titulo, corpo):
    g = GridLayout(cols=1, padding=dp(8), size_hint_y=None)
    g.bind(minimum_height=g.setter("height"))
    g.add_widget(texto(corpo, 15))
    p = Popup(title=titulo, content=rolagem(g), size_hint=(0.92, None),
              height=min(Window.height * 0.7, dp(420)))
    p.open()
    return p


def seletor(valor, valores, ao_mudar, largura=None):
    s = Spinner(text=valor, values=valores, size_hint_y=None, height=dp(44), font_size=sp(14),
                background_normal="", background_color=NEUTRO)
    if largura:
        s.size_hint_x, s.width = None, dp(largura)
    s.bind(text=lambda w, v: ao_mudar(v))
    return s


# --- app ---------------------------------------------------------------------------

class NivelaApp(App):
    title = "Nivela"

    def build(self):
        Window.clearcolor = FUNDO
        Window.softinput_mode = "below_target"
        Window.bind(on_keyboard=self._tecla, size=self._redimensionou)
        os.environ["APPDATA"] = self.user_data_dir   # nivela.paths guarda o banco aqui
        from nivela import REPOSITORIO, SERVIDOR_PADRAO, __version__, paths, tempo
        from nivela.db import abrir, migrar
        from nivela.services import cartoes as sc
        from nivela.services import celular as ce
        from nivela.services import sincronizacao as sy
        self.sc, self.ce, self.sy, self.paths, self.tempo = sc, ce, sy, paths, tempo
        self.versao, self.servidor_padrao, self.repo = __version__, SERVIDOR_PADRAO, REPOSITORIO
        self.conn = abrir(paths.arquivo_banco())
        migrar(self.conn)
        self.ocupado = False
        self.fila = self.atual = None
        self.aba = sy._cfg(self.conn, "sync_cel_aba", "inicio")
        if self.aba not in dict(ABAS):
            self.aba = "inicio"
        self.estudando = False
        self.lateral = None
        self.edital_abertas: set[str] = set()
        self.edital_filtro = ""
        self.desemp = {"periodo": "Tudo", "visao": self.ce.VISOES_DESEMPENHO[0], "disc": "Todas"}
        self.raiz = BoxLayout()
        if sy.conectado(self.conn):
            self.montar()
            Clock.schedule_once(lambda *_: self.sincronizar(silencioso=True), 0.5)
        else:
            self.ir_login()
        if self.ce.atualizar_ao_abrir(self.conn):
            Clock.schedule_once(lambda *_: self.procurar_atualizacao(automatico=True), 3)
        return self.raiz

    def on_resume(self):
        if self.sy.conectado(self.conn) and not self.estudando:
            self.sincronizar(silencioso=True)

    def _tecla(self, janela, tecla, *args):
        if tecla == 27:  # botão Voltar do Android
            if self.estudando:
                self.sair_do_estudo()
                return True
            if self.sy.conectado(self.conn) and self.aba != "inicio":
                self.abrir_aba("inicio")
                return True
        return False

    def _redimensionou(self, *_):
        _ajustar_larguras()
        lateral = Window.width >= dp(LARGURA_LATERAL)
        if self.lateral is not None and lateral != self.lateral:
            self.montar()

    # --- moldura: cabeçalho + conteúdo + abas (embaixo no celular, na lateral em tela larga) ---------

    def montar(self):
        self.lateral = Window.width >= dp(LARGURA_LATERAL)
        self.raiz.clear_widgets()
        self.raiz.orientation = "horizontal" if self.lateral else "vertical"
        self.area = BoxLayout(orientation="vertical")
        self.botoes_abas = {}
        barra = fundo(BoxLayout(orientation="vertical" if self.lateral else "horizontal",
                                size_hint=(None, 1) if self.lateral else (1, None),
                                width=dp(150), height=dp(58), spacing=dp(4),
                                padding=(dp(8), dp(12)) if self.lateral else (dp(2), dp(4))), BARRA)
        if self.lateral:
            marca = Label(text="[b]Nivela[/b]", markup=True, font_size=sp(22), size_hint_y=None, height=dp(56),
                          halign="center", valign="middle")
            marca.bind(size=lambda w, v: setattr(w, "text_size", v))
            barra.add_widget(marca)
        estreita = Window.width < dp(480)
        for chave, nome in ABAS:
            b = Button(text=nome, font_size=sp(15 if self.lateral else (12 if estreita else 14)),
                       background_normal="", background_color=BARRA, color=TEXTO_ABA, halign="center",
                       valign="middle", size_hint_y=None if self.lateral else 1, height=dp(50))
            b.bind(size=lambda w, v: setattr(w, "text_size", (v[0] - dp(4), v[1])))
            b.bind(on_release=lambda *_, c=chave: self.abrir_aba(c))
            self.botoes_abas[chave] = b
            barra.add_widget(b)
        if self.lateral:
            barra.add_widget(BoxLayout())   # empurra as abas para cima
            self.raiz.add_widget(barra)
            self.raiz.add_widget(self.area)
        else:
            self.raiz.add_widget(self.area)
            self.raiz.add_widget(barra)
        self.abrir_aba(self.aba)

    def _cabecalho(self):
        b = largo(BoxLayout(size_hint_y=None, height=dp(60), spacing=dp(8)), 6)
        atual = self.ce.concurso_atual(self.conn)
        lista = self.ce.concursos(self.conn)
        if atual and len(lista) > 1:
            nomes = dict((n, i) for i, n in lista)
            b.add_widget(seletor(atual[1], list(nomes), lambda v: self._trocar_concurso(nomes[v])))
        else:
            t = Label(text=f"[b]{self.ce.e(atual[1]) if atual else 'Nivela'}[/b]", markup=True, font_size=sp(18),
                      halign="left", valign="middle", shorten=True)
            t.bind(size=lambda w, v: setattr(w, "text_size", v))
            b.add_widget(t)
        self.b_sync = Button(text="Sincronizar", font_size=sp(13), size_hint=(None, None), size=(dp(110), dp(44)),
                             background_normal="", background_color=NEUTRO)
        self.b_sync.bind(on_release=lambda *_: self.sincronizar())
        b.add_widget(self.b_sync)
        return b

    def abrir_aba(self, chave):
        self.aba = chave
        self.estudando = False
        self.sy._gravar(self.conn, sync_cel_aba=chave)   # reabre na mesma aba
        for c, b in self.botoes_abas.items():
            ativa = c == chave
            b.background_color = ABA_ATIVA if ativa else BARRA
            b.color = TEXTO_ABA_ATIVA if ativa else TEXTO_ABA
            b.bold = ativa
        self.area.clear_widgets()
        self.area.add_widget(self._cabecalho())
        try:
            conteudo = getattr(self, f"aba_{chave}")()
        except Exception:  # noqa: BLE001 - uma aba com erro não derruba o app
            traceback.print_exc()
            conteudo = coluna()
            conteudo.add_widget(texto("Não deu para mostrar esta aba. Mande um print disto:\n\n"
                                      + self.ce.e(traceback.format_exc()[-1500:]), 12))
        self.area.add_widget(rolagem(conteudo))

    def _trocar_concurso(self, cid):
        self.ce.escolher_concurso(self.conn, cid)
        self.abrir_aba(self.aba)

    def _sem_dados(self, c):
        c.add_widget(texto("[b]Ainda não há dados aqui.[/b]", 18))
        c.add_widget(texto("Sincronize para baixar o que você cadastrou no Nivela do PC "
                           "(lá: botão Sincronizar).", 15, SUAVE))
        return c

    # --- aba Início -------------------------------------------------------------------

    def aba_inicio(self):
        c = coluna(12)
        atual = self.ce.concurso_atual(self.conn)
        if not atual:
            return self._sem_dados(c)
        d = self.ce.inicio(self.conn, atual[0], self.tempo.hoje())
        c.add_widget(texto(d.sub, 14, SUAVE))
        c.add_widget(kpis(d.kpis, 4 if Window.width >= dp(700) else 2))
        if d.aviso:
            c.add_widget(texto(f"[color=#F59E0B]{d.aviso}[/color]", 14))
        if d.simulados_atrasados:
            c.add_widget(texto("[color=#F87171][b]Simulado atrasado:[/b] " + ", ".join(d.simulados_atrasados)
                               + ". Remarque ou registre no PC.[/color]", 15))
        sim = bloco()
        sim.add_widget(titulo_secao("Próximo simulado"))
        sim.add_widget(texto(d.simulado or "Nenhum agendado (agende no PC, aba Simulados).", 14,
                             (1, 1, 1, 1) if d.simulado else SUAVE))
        c.add_widget(sim)

        cart = bloco()
        cart.add_widget(texto(d.cartoes, 15))
        cart.add_widget(botao("Estudar cartões", lambda: self.abrir_aba("cartoes"), PRIMARIA, 44))
        c.add_widget(cart)

        mapa = bloco(8)
        mapa.add_widget(titulo_secao("Mapa de níveis"))
        mapa.add_widget(texto("Toque num assunto para ver os detalhes. A cor é o nível (0 = não visto):", 12, SUAVE))
        legenda = BoxLayout(size_hint_y=None, height=dp(30), spacing=dp(6))
        for n in range(5):
            legenda.add_widget(selo(str(n), self.ce.CORES_NIVEL[n], 26))
        legenda.add_widget(Widget())
        mapa.add_widget(legenda)
        for disc in d.mapa:
            mapa.add_widget(texto(disc.titulo, 14))
            pilha = StackLayout(size_hint_y=None, spacing=dp(4))
            pilha.bind(minimum_height=pilha.setter("height"))
            for q in disc.quadrados:
                b = Button(text=self.ce.e(q.codigo), font_size=sp(11), size_hint=(None, None),
                           size=(dp(56), dp(34)), background_normal="", markup=True,
                           background_color=get_color_from_hex(q.cor))
                b.bind(on_release=lambda *_, q=q: mostrar("Assunto", q.detalhe))
                pilha.add_widget(b)
            mapa.add_widget(pilha)
        c.add_widget(mapa)

        for nome, linhas, vazio in (("Fila de revisão", d.fila, "Nada para revisar hoje."),
                                    ("Próximo a estudar", d.proximos, "Todos os assuntos estão na meta."),
                                    ("Divergências recentes (tutor × regras)", d.divergencias, None)):
            if not linhas and vazio is None:
                continue
            b = bloco()
            b.add_widget(titulo_secao(nome))
            for l in linhas or [vazio]:
                b.add_widget(texto(l, 14, SUAVE if not linhas else (1, 1, 1, 1)))
            c.add_widget(b)
        return c

    # --- aba Edital e conteúdo ------------------------------------------------------------

    def aba_edital(self):
        c = coluna(10)
        atual = self.ce.concurso_atual(self.conn)
        if not atual:
            return self._sem_dados(c)
        discs, resumo, aviso = self.ce.conteudo(self.conn, atual[0])
        c.add_widget(texto(f"{resumo} · somente leitura (edite no PC). Toque num assunto para ver os "
                           f"detalhes; o quadrado é o nível, e {self.ce.ESTRELA.strip()} marca assunto prioritário.",
                           13, SUAVE))
        if aviso:
            c.add_widget(texto(f"[color=#F59E0B]{aviso}[/color]", 14))
        filtro = campo("Filtrar por código ou nome", valor=self.edital_filtro)
        c.add_widget(filtro)
        lista = BoxLayout(orientation="vertical", spacing=dp(8), size_hint_y=None)
        lista.bind(minimum_height=lista.setter("height"))
        c.add_widget(lista)

        def desenhar(*_):
            self.edital_filtro = filtro.text
            f = filtro.text.strip().lower()
            lista.clear_widgets()
            for d in discs:
                linhas = [a for a in d.assuntos if not f or f in a.busca]
                if f and not linhas:
                    continue
                aberta = bool(f) or d.titulo in self.edital_abertas
                b = bloco(4)
                cab = botao(("–  " if aberta else "+  ") + d.titulo, lambda t=d.titulo: alternar(t), CARTAO, 44)
                cab.halign = "left"
                b.add_widget(cab)
                b.add_widget(texto(d.resumo, 12))
                if aberta:
                    for a in linhas:
                        linha = LinhaToque(size_hint_y=None, spacing=dp(10), height=dp(42))
                        t = texto(a.texto, 14)
                        linha.add_widget(selo(str(a.nivel), a.cor))
                        linha.add_widget(t)
                        t.bind(height=lambda w, v, l=linha: setattr(l, "height", max(v, dp(30)) + dp(6)))
                        linha.bind(on_release=lambda *_, a=a: mostrar("Assunto", a.detalhe))
                        b.add_widget(linha)
                lista.add_widget(b)

        def alternar(titulo):
            self.edital_abertas.symmetric_difference_update({titulo})
            desenhar()

        filtro.bind(text=desenhar)
        desenhar()
        return c

    # --- aba Desempenho ----------------------------------------------------------------

    def aba_desempenho(self):
        c = coluna(10)
        atual = self.ce.concurso_atual(self.conn)
        if not atual:
            return self._sem_dados(c)
        dias = dict(self.ce.PERIODOS)[self.desemp["periodo"]]
        d = self.ce.desempenho(self.conn, atual[0], self.tempo.hoje(), dias)
        topo = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(8))
        topo.add_widget(seletor(self.desemp["periodo"], [p for p, _ in self.ce.PERIODOS],
                                lambda v: self._desemp("periodo", v)))
        topo.add_widget(seletor(self.desemp["visao"], self.ce.VISOES_DESEMPENHO, lambda v: self._desemp("visao", v)))
        c.add_widget(topo)
        if d.vazio:
            c.add_widget(texto("Nenhuma questão registrada neste período. Importe sessões do tutor no PC e "
                               "sincronize.", 15, SUAVE))
            return c
        c.add_widget(kpis(d.kpis, 4 if Window.width >= dp(700) else 2))
        linhas = d.visoes[self.desemp["visao"]]
        if self.desemp["visao"] == "Por assunto":
            nomes = ["Todas"] + [f"{s} — {n}" for s, n in d.disciplinas]
            if self.desemp["disc"] not in nomes:
                self.desemp["disc"] = "Todas"
            c.add_widget(seletor(self.desemp["disc"], nomes, lambda v: self._desemp("disc", v)))
            if self.desemp["disc"] != "Todas":
                sigla = self.desemp["disc"].split(" — ")[0]
                linhas = [l for l in linhas if l.disciplina == sigla]
        for l in linhas:
            b = bloco(2, 8)
            b.add_widget(texto(l.texto, 13))
            c.add_widget(b)
        if not linhas:
            c.add_widget(texto("Nada para mostrar aqui.", 14, SUAVE))
        c.add_widget(texto(d.nota, 12))
        return c

    def _desemp(self, chave, valor):
        if self.desemp.get(chave) != valor:
            self.desemp[chave] = valor
            Clock.schedule_once(lambda *_: self.abrir_aba("desempenho"), 0)

    # --- aba Cartões --------------------------------------------------------------------

    def aba_cartoes(self):
        c = coluna(12)
        atual = self.ce.concurso_atual(self.conn)
        if not atual:
            return self._sem_dados(c)
        r = self.ce.resumo(self.conn, atual[0])
        c.add_widget(texto(f"[b]{r.cartoes_hoje}[/b] cartões para hoje  ·  {r.novos} novos, "
                           f"{r.aprendendo} aprendendo, {r.revisao} revisões", 16))
        c.add_widget(botao("Estudar cartões" if r.cartoes_hoje else "Nenhum cartão para agora",
                           self.ir_estudo, PRIMARIA if r.cartoes_hoje else NEUTRO, 60, 18))
        k = r.cartoes
        ret = "—" if k.retencao_30d is None else f"{k.retencao_30d * 100:.0f}%"
        b = bloco()
        b.add_widget(titulo_secao("Estatísticas dos cartões"))
        b.add_widget(texto(f"{k.cartoes} cartões ({k.notas} notas)\nNovos {k.novos} · aprendendo {k.aprendendo} "
                           f"· jovens {k.jovens} · maduros {k.maduros}\nRetenção (30 dias): {ret}", 14))
        prev = "  ".join(f"{d[8:10]}/{d[5:7]}: {n}" for d, n in k.previsao)
        b.add_widget(texto(f"Próximos 7 dias: {prev}", 13, SUAVE))
        c.add_widget(b)
        c.add_widget(texto("Os cartões são criados e editados no PC. As avaliações feitas aqui vão para o PC "
                           "na próxima sincronização.", 12, SUAVE))
        return c

    def ir_estudo(self):
        atual = self.ce.concurso_atual(self.conn)
        if not atual:
            return
        self.fila = self.sc.fila_do_dia(self.conn, atual[0])
        self.estudados = 0
        self.estudando = True
        self.tracos = []
        self.mostrar_cartao()

    def _tela_estudo(self, *widgets):
        self.area.clear_widgets()
        cab = largo(BoxLayout(size_hint_y=None, height=dp(60), spacing=dp(8)), 6)
        v = Button(text="Voltar", font_size=sp(14), size_hint=(None, None), size=(dp(90), dp(44)),
                   background_normal="", background_color=NEUTRO)
        v.bind(on_release=lambda *_: self.sair_do_estudo())
        cab.add_widget(v)
        f = self.fila
        cab.add_widget(texto(f"Novos {f.novos}  ·  Aprendendo {f.aprendendo}  ·  Revisão {f.revisao}", 13, SUAVE))
        if self.atual is not None:    # quadro de desenho: liga/desliga aqui e fica salvo até desligar
            ligado = self._desenho_ligado()
            d = Button(text="Desenho: sim" if ligado else "Desenhar", font_size=sp(13), size_hint=(None, None),
                       size=(dp(110), dp(44)), background_normal="", background_color=PRIMARIA if ligado else NEUTRO)
            d.bind(on_release=lambda *_: self._alternar_desenho())
            cab.add_widget(d)
            if ligado:
                lp = Button(text="Limpar", font_size=sp(13), size_hint=(None, None), size=(dp(80), dp(44)),
                            background_normal="", background_color=NEUTRO)
                lp.bind(on_release=lambda *_: self.quadro.limpar() if getattr(self, "quadro", None) else None)
                cab.add_widget(lp)
        self.area.add_widget(cab)
        for w in widgets:
            self.area.add_widget(w)

    def _desenho_ligado(self) -> bool:
        return self.sy._cfg(self.conn, "sync_cel_desenho", "0") == "1"

    def _alternar_desenho(self):
        self.sy._gravar(self.conn, sync_cel_desenho="0" if self._desenho_ligado() else "1")
        self._desenhar_cartao(self.revelado)

    def mostrar_cartao(self):
        self.tracos = []          # cada cartão começa com o quadro limpo
        self.atual = self.sc.proximo(self.fila) if self.fila else None
        if not self.atual:
            c = coluna(14)
            c.add_widget(texto("[b]Pronto por hoje![/b]", 24, alinhar="center"))
            c.add_widget(texto(f"Você estudou {self.estudados} cartão(ões). As avaliações vão para o PC na "
                               "próxima sincronização.", 16, SUAVE, alinhar="center"))
            c.add_widget(botao("Voltar", self.sair_do_estudo))
            self._tela_estudo(rolagem(c))
            return
        self._desenhar_cartao(revelado=False)

    def _desenhar_cartao(self, revelado):
        self.revelado = revelado
        ca, ce = self.atual, self.ce
        c = coluna(12)
        if ca.codigo or ca.assunto:
            c.add_widget(texto(ce.e(f"{ca.codigo or ''} {ca.assunto or ''}".strip()), 13, SUAVE))
        corpo = ce.resposta(ca.texto, ca.cloze_n, COR_LACUNA) if revelado else ce.frente(ca.texto, ca.cloze_n,
                                                                                          COR_LACUNA)
        c.add_widget(texto(corpo, 20))
        if revelado and ca.verso_extra:
            c.add_widget(texto(ce.extra(ca.verso_extra), 15, SUAVE))
        rodape = largo(BoxLayout(size_hint_y=None, height=dp(76), spacing=dp(6)), 8)
        if revelado:
            for nota, rot in ce.botoes(ca):
                rodape.add_widget(botao(rot, lambda n=nota: self.avaliar(n), PERIGO if nota == 1 else
                                        (PRIMARIA if nota == 3 else NEUTRO), 60, 14))
        else:
            rodape.add_widget(botao("Mostrar resposta", lambda: self._desenhar_cartao(True), PRIMARIA, 60, 18))
        corpo_cartao = rolagem(c)
        self.quadro = None
        if self._desenho_ligado():
            camada = FloatLayout()
            camada.add_widget(corpo_cartao)
            self.quadro = Quadro(self.tracos, size_hint=(1, 1), pos_hint={"x": 0, "y": 0})
            camada.add_widget(self.quadro)
            corpo_cartao = camada
        self._tela_estudo(corpo_cartao, rodape)

    def avaliar(self, nota):
        atual = self.ce.concurso_atual(self.conn)
        self.sc.avaliar(self.conn, self.atual.id, nota)
        self.estudados += 1
        self.fila = self.sc.fila_do_dia(self.conn, atual[0])
        self.mostrar_cartao()

    def sair_do_estudo(self):
        self.abrir_aba("cartoes")
        if self.estudados:  # como o Anki: manda as avaliações ao sair do estudo
            self.sincronizar(silencioso=True)

    # --- aba Ajustes ----------------------------------------------------------------

    def aba_ajustes(self):
        c = coluna(12)
        b = bloco(8)
        b.add_widget(titulo_secao("Conta e sincronização"))
        self.l_sync = texto(self._texto_sync(), 14, SUAVE)
        b.add_widget(self.l_sync)
        b.add_widget(botao("Sincronizar agora", lambda: self.sincronizar()))
        b.add_widget(botao("Sair da conta", self.sair, NEUTRO, 44, 14))
        c.add_widget(b)

        a = bloco(8)
        a.add_widget(titulo_secao("Atualizações"))
        a.add_widget(texto(f"Versão instalada: {self.versao}", 14, SUAVE))
        linha = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(8))
        chk = CheckBox(active=self.ce.atualizar_ao_abrir(self.conn), size_hint=(None, None), size=(dp(44), dp(44)))
        chk.bind(active=lambda w, v: self.ce.definir_atualizar_ao_abrir(self.conn, v))
        linha.add_widget(chk)
        linha.add_widget(texto("Procurar versão nova ao abrir o app", 14))
        a.add_widget(linha)
        self.l_atu = texto("", 13, SUAVE)
        a.add_widget(self.l_atu)
        a.add_widget(botao("Procurar atualizações", lambda: self.procurar_atualizacao(automatico=False)))
        a.add_widget(botao("Página do projeto", lambda: instalador.abrir_link(
            f"https://github.com/{self.repo}/releases"), NEUTRO, 44, 14))
        c.add_widget(a)
        return c

    # --- tarefas de rede em segundo plano -------------------------------------------------

    def em_segundo_plano(self, tarefa, ao_terminar, ao_falhar, banco=True, exclusivo=True):
        """Roda tarefa(conn) numa thread com conexão própria ao banco (SQLite não divide conexão).

        exclusivo: só uma tarefa dessas por vez (sincronização, login); atualização não bloqueia.
        """
        if exclusivo and self.ocupado:
            return False
        if exclusivo:
            self.ocupado = True
        from nivela.db import abrir

        def rodar():
            conn = abrir(self.paths.arquivo_banco()) if banco else None
            try:
                r = tarefa(conn)
                Clock.schedule_once(lambda *_: self._fim(ao_terminar, r, exclusivo))
            except Exception as e:  # noqa: BLE001 - mostrado para o usuário
                conhecido = type(e).__name__ in ("ErroSync", "ErroAtualizacao")
                msg = str(e) if conhecido else f"Erro inesperado: {e}"
                if not conhecido:
                    traceback.print_exc()
                Clock.schedule_once(lambda *_: self._fim(ao_falhar, msg, exclusivo))
            finally:
                if conn is not None:
                    conn.close()

        threading.Thread(target=rodar, daemon=True).start()
        return True

    def _fim(self, funcao, valor, exclusivo=True):
        if exclusivo:
            self.ocupado = False
        funcao(valor)

    # --- login --------------------------------------------------------------------

    def ir_login(self, aviso=""):
        self.lateral = None
        self.raiz.clear_widgets()
        e = self.sy.estado(self.conn)
        c = coluna(12)
        c.add_widget(texto("[b]Nivela[/b]", 30))
        c.add_widget(texto("Entre com a mesma conta do PC para ver seu painel, o edital, o desempenho e "
                           "estudar os cartões, mesmo sem internet.", 15, SUAVE))
        self.f_serv = campo("Servidor", valor=e["servidor"] or self.servidor_padrao)
        self.f_email = campo("E-mail", valor=e["email"])
        self.f_senha = campo("Senha", senha=True)
        for w in (self.f_serv, self.f_email, self.f_senha):
            c.add_widget(w)
        c.add_widget(botao("Entrar", lambda: self.conta(False)))
        c.add_widget(botao("Criar conta nova", lambda: self.conta(True), NEUTRO))
        self.l_login = texto(self.ce.e(aviso), 14, SUAVE)
        c.add_widget(self.l_login)
        c.add_widget(texto(f"Versão {self.versao}", 12, SUAVE))
        self.raiz.add_widget(rolagem(c))

    def conta(self, criar):
        serv, email, senha = self.f_serv.text, self.f_email.text, self.f_senha.text
        self.l_login.text = "Conectando…"

        def tarefa(conn):
            (self.sy.criar_conta if criar else self.sy.entrar)(conn, serv, email, senha)
            return self.ce.sincronizar(conn)

        def ok(res):
            self.aba = "inicio"
            self.montar()
            mostrar("Conectado", self.ce.e(res.resumo()))

        def falhou(msg):
            self.l_login.text = self.ce.e(msg)

        self.em_segundo_plano(tarefa, ok, falhou)

    def _texto_sync(self):
        e = self.sy.estado(self.conn)
        quando = e["ultima"][:16].replace("T", " ") if e["ultima"] else "nunca"
        pend = f"\n{e['pendentes']} avaliação(ões) esperando envio" if e["pendentes"] else ""
        return self.ce.e(f"Conta: {e['email']}\nÚltima sincronização: {quando}{pend}")

    def sincronizar(self, silencioso=False):
        if getattr(self, "b_sync", None) is not None:
            self.b_sync.text = "..."

        def ok(res):
            if not self.estudando:
                self.abrir_aba(self.aba)
            if not silencioso:
                mostrar("Sincronizado", self.ce.e(res.resumo()))

        def falhou(msg):
            if getattr(self, "b_sync", None) is not None:
                self.b_sync.text = "Sincronizar"
            if not silencioso:
                mostrar("Não sincronizou", self.ce.e(msg))

        if not self.em_segundo_plano(self.ce.sincronizar, ok, falhou) and not silencioso:
            mostrar("Aguarde", "Já tem uma sincronização ou download em andamento.")

    def sair(self):
        def tarefa(conn):
            self.sy.sair(conn)

        self.em_segundo_plano(tarefa, lambda _: self.ir_login("Você saiu da conta. Seus dados continuam aqui."),
                              lambda msg: self.ir_login(msg))

    # --- atualização (igual ao Windows: ao abrir e pelo botão) -------------------------------

    def procurar_atualizacao(self, automatico):
        if not automatico and getattr(self, "l_atu", None) is not None:
            self.l_atu.text = "Procurando…"

        def ok(achou):
            if getattr(self, "l_atu", None) is not None:
                self.l_atu.text = "" if achou else "Você já está na versão mais nova."
            if achou:
                self._oferecer(*achou)
            elif not automatico:
                mostrar("Atualizações", f"Você já está na versão mais nova ({self.versao}).")

        def falhou(msg):
            if not automatico:
                if getattr(self, "l_atu", None) is not None:
                    self.l_atu.text = self.ce.e(msg)
                mostrar("Atualizações", self.ce.e(msg))

        self.em_segundo_plano(lambda conn: self.ce.versao_nova(conn, automatico), ok, falhou, exclusivo=False)

    def _oferecer(self, release, apk):
        caixa = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(8))
        notas = GridLayout(cols=1, size_hint_y=None)
        notas.bind(minimum_height=notas.setter("height"))
        notas.add_widget(texto(self.ce.e(release.notas[:3000] or "Sem notas."), 13))
        caixa.add_widget(texto(f"[b]{self.ce.e(release.titulo)}[/b] está disponível (você tem {self.versao}).", 15))
        caixa.add_widget(rolagem(notas))
        status = texto("", 13, SUAVE)
        caixa.add_widget(status)
        botoes = BoxLayout(size_hint_y=None, height=dp(52), spacing=dp(6))
        p = Popup(title="Atualização do Nivela", content=caixa, size_hint=(0.94, 0.8), auto_dismiss=False)

        def pular():
            self.ce.pular_versao(self.conn, release.tag)
            p.dismiss()

        botoes.add_widget(botao("Atualizar", lambda: self._baixar(apk, status, p), PRIMARIA, 48, 14))
        botoes.add_widget(botao("Depois", p.dismiss, NEUTRO, 48, 14))
        botoes.add_widget(botao("Pular esta versão", pular, NEUTRO, 48, 13))
        caixa.add_widget(botoes)
        p.open()

    def _baixar(self, apk, status, popup):
        if instalador.no_android() and not instalador.pode_instalar():
            status.text = ("Permita que o Nivela instale atualizações (próxima tela) e depois toque em "
                           "Atualizar de novo.")
            instalador.abrir_permissao()
            return
        from nivela.services import atualizacao as at
        pasta = Path(self.user_data_dir) / "atualizacao"
        status.text = "Baixando… 0%"

        def progresso(feito, total):
            if total:
                Clock.schedule_once(lambda *_: setattr(status, "text", f"Baixando… {feito * 100 // total}%"))

        def ok(caminho):
            status.text = "Download conferido. Confirme a instalação na tela do Android."
            try:
                instalador.instalar(str(caminho), lambda msg: Clock.schedule_once(
                    lambda *_: setattr(status, "text", self.ce.e(msg))))
            except Exception as e:  # noqa: BLE001 - plano B: baixar pelo navegador
                traceback.print_exc()
                status.text = self.ce.e(f"Não deu para abrir o instalador ({e}). Abrindo o download no navegador…")
                instalador.abrir_link(apk.url)

        def falhou(msg):
            status.text = self.ce.e(msg)

        self.em_segundo_plano(lambda _: at.baixar(apk, pasta, progresso), ok, falhou, banco=False, exclusivo=False)


class MostrarErro(ExceptionHandler):
    """Erro durante o uso: mostra numa janela e segue o app, em vez de fechar."""

    def handle_exception(self, inst):
        erro = "".join(traceback.format_exception(type(inst), inst, inst.__traceback__))
        print(erro)
        try:
            mostrar("Algo deu errado: mande um print", erro[-3000:].replace("[", "(").replace("]", ")"))
        except Exception:  # noqa: BLE001
            return ExceptionManager.RAISE
        return ExceptionManager.PASS


class Falha(App):
    """Se algo quebrar ao abrir, mostra o erro em vez de fechar sem explicação."""

    def __init__(self, erro):
        super().__init__()
        self.erro = erro

    def build(self):
        g = GridLayout(cols=1, padding=dp(16), size_hint_y=None)
        g.bind(minimum_height=g.setter("height"))
        g.add_widget(texto("O Nivela encontrou um erro. Mande um print disto:\n\n" + self.erro, 13, markup=False))
        return rolagem(g)


if __name__ == "__main__":
    ExceptionManager.add_handler(MostrarErro())
    try:
        NivelaApp().run()
    except Exception:  # noqa: BLE001
        erro = traceback.format_exc()
        print(erro)
        Falha(erro).run()
