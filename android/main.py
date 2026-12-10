"""Nivela para Android (Kivy): estudar cartões, ver estatísticas e sincronizar com o PC.

Funciona offline. A lógica fica em ``nivela.services.celular`` (testada no PC); aqui só a tela.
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

from kivy.app import App  # noqa: E402
from kivy.base import ExceptionHandler, ExceptionManager  # noqa: E402
from kivy.clock import Clock  # noqa: E402
from kivy.core.window import Window  # noqa: E402
from kivy.metrics import dp, sp  # noqa: E402
from kivy.uix.boxlayout import BoxLayout  # noqa: E402
from kivy.uix.button import Button  # noqa: E402
from kivy.uix.gridlayout import GridLayout  # noqa: E402
from kivy.uix.label import Label  # noqa: E402
from kivy.uix.popup import Popup  # noqa: E402
from kivy.uix.screenmanager import NoTransition, Screen, ScreenManager  # noqa: E402
from kivy.uix.scrollview import ScrollView  # noqa: E402
from kivy.uix.spinner import Spinner  # noqa: E402
from kivy.uix.textinput import TextInput  # noqa: E402

FUNDO = (0.07, 0.09, 0.15, 1)
CARTAO = (0.12, 0.16, 0.22, 1)
PRIMARIA = (0.15, 0.39, 0.92, 1)
PERIGO = (0.78, 0.22, 0.22, 1)
NEUTRO = (0.22, 0.26, 0.33, 1)
SUAVE = (0.62, 0.66, 0.72, 1)
COR_LACUNA = "#60A5FA"
LARGURA_MAX = 760   # dp: em tablet/deitado o conteúdo fica centralizado nessa largura

_largos: "weakref.WeakSet" = weakref.WeakSet()   # caixas que se centralizam em tela larga


def _margem_lateral() -> float:
    return max(dp(16), (Window.width - dp(LARGURA_MAX)) / 2)


def _ajustar_larguras(*_):
    m = _margem_lateral()
    for w in list(_largos):
        w.padding = (m, w.padding_vertical, m, w.padding_vertical)


def largo(caixa, vertical=16):
    """Faz a caixa usar no máximo LARGURA_MAX de largura, centralizada (tablet e paisagem)."""
    caixa.padding_vertical = dp(vertical)
    _largos.add(caixa)
    m = _margem_lateral()
    caixa.padding = (m, dp(vertical), m, dp(vertical))
    return caixa


# --- peças de tela ----------------------------------------------------------------

def texto(t="", tam=15, cor=(1, 1, 1, 1), negrito=False, alinhar="left", markup=False):
    """Label que quebra linha e cresce para caber o texto."""
    l = Label(text=t, font_size=sp(tam), color=cor, bold=negrito, halign=alinhar, valign="top",
              markup=markup, size_hint_y=None)
    l.bind(width=lambda w, v: setattr(w, "text_size", (v, None)),
           texture_size=lambda w, v: setattr(w, "height", v[1] + dp(4)))
    return l


def botao(t, ao_tocar, cor=PRIMARIA, altura=52, tam=16):
    b = Button(text=t, font_size=sp(tam), size_hint_y=None, height=dp(altura), background_normal="",
               background_color=cor, halign="center")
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


def rolagem(conteudo):
    s = ScrollView(do_scroll_x=False)
    s.add_widget(conteudo)
    return s


def cabecalho(titulo, voltar=None):
    b = largo(BoxLayout(size_hint_y=None, height=dp(56), spacing=dp(8)), 4)
    if voltar:
        v = Button(text="<", font_size=sp(22), size_hint=(None, None), size=(dp(48), dp(48)),
                   background_normal="", background_color=NEUTRO)
        v.bind(on_release=lambda *_: voltar())
        b.add_widget(v)
    t = Label(text=titulo, font_size=sp(20), bold=True, halign="left", valign="middle")
    t.bind(size=lambda w, v: setattr(w, "text_size", v))
    b.add_widget(t)
    return b


# --- app ---------------------------------------------------------------------------

class NivelaApp(App):
    title = "Nivela"

    def build(self):
        Window.clearcolor = FUNDO
        Window.softinput_mode = "below_target"
        Window.bind(on_keyboard=self._tecla, size=_ajustar_larguras)
        os.environ["APPDATA"] = self.user_data_dir   # nivela.paths guarda o banco aqui
        from nivela import SERVIDOR_PADRAO, __version__, paths
        from nivela.db import abrir, migrar
        from nivela.services import cartoes as sc
        from nivela.services import celular as ce
        from nivela.services import sincronizacao as sy
        self.sc, self.ce, self.sy, self.paths = sc, ce, sy, paths
        self.versao, self.servidor_padrao = __version__, SERVIDOR_PADRAO
        self.conn = abrir(paths.arquivo_banco())
        migrar(self.conn)
        self.ocupado = False
        self.fila = None
        self.atual = None

        self.telas = ScreenManager(transition=NoTransition())
        for nome in ("login", "inicio", "estudo", "stats"):
            self.telas.add_widget(Screen(name=nome))
        if sy.conectado(self.conn):
            self.ir_inicio()
            Clock.schedule_once(lambda *_: self.sincronizar(silencioso=True), 0.5)
        else:
            self.ir_login()
        return self.telas

    def on_resume(self):
        if self.sy.conectado(self.conn) and self.telas.current == "inicio":
            self.sincronizar(silencioso=True)

    def _tecla(self, janela, tecla, *args):
        if tecla == 27 and self.telas.current in ("estudo", "stats"):  # botão Voltar do Android
            self.ir_inicio()
            return True
        return False

    def _tela(self, nome, *widgets):
        s = self.telas.get_screen(nome)
        s.clear_widgets()
        caixa = BoxLayout(orientation="vertical")
        for w in widgets:
            caixa.add_widget(w)
        s.add_widget(caixa)
        self.telas.current = nome

    # --- tarefas de rede em segundo plano -------------------------------------------------

    def em_segundo_plano(self, tarefa, ao_terminar, ao_falhar):
        """Roda tarefa(conn) numa thread com conexão própria ao banco (SQLite não divide conexão)."""
        if self.ocupado:
            return
        self.ocupado = True
        from nivela.db import abrir

        def rodar():
            conn = abrir(self.paths.arquivo_banco())
            try:
                r = tarefa(conn)
                Clock.schedule_once(lambda *_: self._fim(ao_terminar, r))
            except Exception as e:  # noqa: BLE001 - mostrado para o usuário
                msg = str(e) if isinstance(e, self.sy.ErroSync) else f"Erro inesperado: {e}"
                if not isinstance(e, self.sy.ErroSync):
                    traceback.print_exc()
                Clock.schedule_once(lambda *_: self._fim(ao_falhar, msg))
            finally:
                conn.close()

        threading.Thread(target=rodar, daemon=True).start()

    def _fim(self, funcao, valor):
        self.ocupado = False
        funcao(valor)

    # --- login --------------------------------------------------------------------

    def ir_login(self, aviso=""):
        e = self.sy.estado(self.conn)
        c = coluna(12)
        c.add_widget(texto("Nivela", 30, negrito=True))
        c.add_widget(texto("Entre com a mesma conta do PC para estudar os cartões e ver suas estatísticas, "
                           "mesmo sem internet.", 15, SUAVE))
        self.f_serv = campo("Servidor", valor=e["servidor"] or self.servidor_padrao)
        self.f_email = campo("E-mail", valor=e["email"])
        self.f_senha = campo("Senha", senha=True)
        for w in (self.f_serv, self.f_email, self.f_senha):
            c.add_widget(w)
        c.add_widget(botao("Entrar", lambda: self.conta(False)))
        c.add_widget(botao("Criar conta nova", lambda: self.conta(True), NEUTRO))
        self.l_login = texto(aviso, 14, SUAVE)
        c.add_widget(self.l_login)
        c.add_widget(texto(f"Versão {self.versao}", 12, SUAVE))
        self._tela("login", rolagem(c))

    def conta(self, criar):
        serv, email, senha = self.f_serv.text, self.f_email.text, self.f_senha.text
        self.l_login.text = "Conectando…"

        def tarefa(conn):
            (self.sy.criar_conta if criar else self.sy.entrar)(conn, serv, email, senha)
            return self.ce.sincronizar(conn)

        def ok(res):
            self.ir_inicio(f"Conectado. {res.resumo()}")

        def falhou(msg):
            self.l_login.text = msg

        self.em_segundo_plano(tarefa, ok, falhou)

    # --- início ---------------------------------------------------------------------

    def ir_inicio(self, aviso=""):
        ce = self.ce
        c = coluna(12)
        atual = ce.concurso_atual(self.conn)
        if not atual:
            c.add_widget(texto("Ainda não há dados aqui.", 18, negrito=True))
            c.add_widget(texto("Sincronize para baixar o que você cadastrou no Nivela do PC "
                               "(lá: botão Sincronizar).", 15, SUAVE))
        else:
            cid, nome = atual
            lista = ce.concursos(self.conn)
            if len(lista) > 1:
                sp_ = Spinner(text=nome, values=[n for _, n in lista], size_hint_y=None, height=dp(48),
                              font_size=sp(16), background_normal="", background_color=NEUTRO)
                sp_.bind(text=lambda w, v: self._trocar_concurso(dict((n, i) for i, n in lista)[v]))
                c.add_widget(sp_)
            else:
                c.add_widget(texto(nome, 20, negrito=True))
            r = ce.resumo(self.conn, cid)
            c.add_widget(texto(f"[b]{r.cartoes_hoje}[/b] cartões para hoje  ·  {r.novos} novos, "
                               f"{r.aprendendo} aprendendo, {r.revisao} revisões", 16, markup=True))
            c.add_widget(botao("Estudar cartões" if r.cartoes_hoje else "Nenhum cartão para agora",
                               self.ir_estudo, PRIMARIA if r.cartoes_hoje else NEUTRO, 64, 18))
            c.add_widget(texto(f"Questões: {r.questoes}  ·  acerto {r.acerto} (firme {r.acerto_firme})", 15))
            if r.revisar_hoje:
                c.add_widget(texto("[b]Revisões de assunto para hoje:[/b]\n" + "\n".join(
                    "• " + ce._texto(x) for x in r.revisar_hoje[:8]), 14, markup=True))
            c.add_widget(botao("Estatísticas", self.ir_stats, NEUTRO))
        c.add_widget(botao("Sincronizar", lambda: self.sincronizar(), NEUTRO))
        self.l_sync = texto(aviso or self._texto_sync(), 13, SUAVE)
        c.add_widget(self.l_sync)
        c.add_widget(botao("Sair da conta", self.sair, CARTAO, 44, 14))
        self._tela("inicio", cabecalho("Nivela"), rolagem(c))

    def _texto_sync(self):
        e = self.sy.estado(self.conn)
        quando = e["ultima"][:16].replace("T", " ") if e["ultima"] else "nunca"
        pend = f"  ·  {e['pendentes']} avaliação(ões) para enviar" if e["pendentes"] else ""
        return f"Última sincronização: {quando}{pend}\nConta: {e['email']}"

    def _trocar_concurso(self, cid):
        self.ce.escolher_concurso(self.conn, cid)
        self.ir_inicio()

    def sincronizar(self, silencioso=False):
        if not silencioso and hasattr(self, "l_sync"):
            self.l_sync.text = "Sincronizando…"

        def ok(res):
            if self.telas.current == "inicio":
                self.ir_inicio(f"Sincronizado. {res.resumo()}\n{self._texto_sync()}")

        def falhou(msg):
            if self.telas.current == "inicio" and hasattr(self, "l_sync"):
                self.l_sync.text = msg if not silencioso else f"Sem sincronizar agora: {msg}"

        self.em_segundo_plano(self.ce.sincronizar, ok, falhou)

    def sair(self):
        def tarefa(conn):
            self.sy.sair(conn)

        self.em_segundo_plano(tarefa, lambda _: self.ir_login("Você saiu da conta. Seus dados continuam aqui."),
                              lambda msg: self.ir_login(msg))

    # --- estudo de cartões ------------------------------------------------------------

    def ir_estudo(self):
        atual = self.ce.concurso_atual(self.conn)
        if not atual:
            return
        self.fila = self.sc.fila_do_dia(self.conn, atual[0])
        self.estudados = 0
        self.mostrar_cartao()

    def mostrar_cartao(self):
        self.atual = self.sc.proximo(self.fila) if self.fila else None
        if not self.atual:
            c = coluna(14)
            c.add_widget(texto("Pronto por hoje!", 24, negrito=True, alinhar="center"))
            c.add_widget(texto(f"Você estudou {self.estudados} cartão(ões). As avaliações vão para o PC na "
                               "próxima sincronização.", 16, SUAVE, alinhar="center"))
            c.add_widget(botao("Voltar ao início", self.sair_do_estudo))
            self._tela("estudo", cabecalho("Cartões", self.sair_do_estudo), rolagem(c))
            return
        self._desenhar_cartao(revelado=False)

    def _desenhar_cartao(self, revelado):
        ca, ce = self.atual, self.ce
        f = self.fila
        c = coluna(12)
        c.add_widget(texto(f"Novos {f.novos}  ·  Aprendendo {f.aprendendo}  ·  Revisão {f.revisao}", 13, SUAVE))
        if ca.codigo or ca.assunto:
            c.add_widget(texto(ce._texto(f"{ca.codigo or ''} {ca.assunto or ''}".strip()), 13, SUAVE))
        corpo = ce.resposta(ca.texto, ca.cloze_n, COR_LACUNA) if revelado else ce.frente(ca.texto, ca.cloze_n,
                                                                                          COR_LACUNA)
        c.add_widget(texto(corpo, 20, markup=True))
        if revelado and ca.verso_extra:
            c.add_widget(texto(ce.extra(ca.verso_extra), 15, SUAVE))
        rodape = largo(BoxLayout(size_hint_y=None, height=dp(76), spacing=dp(6)), 8)
        if revelado:
            for nota, rot in ce.botoes(ca):
                rodape.add_widget(botao(rot, lambda n=nota: self.avaliar(n), PERIGO if nota == 1 else
                                        (PRIMARIA if nota == 3 else NEUTRO), 60, 14))
        else:
            rodape.add_widget(botao("Mostrar resposta", lambda: self._desenhar_cartao(True), PRIMARIA, 60, 18))
        self._tela("estudo", cabecalho("Cartões", self.sair_do_estudo), rolagem(c), rodape)

    def avaliar(self, nota):
        atual = self.ce.concurso_atual(self.conn)
        self.sc.avaliar(self.conn, self.atual.id, nota)
        self.estudados += 1
        self.fila = self.sc.fila_do_dia(self.conn, atual[0])
        self.mostrar_cartao()

    def sair_do_estudo(self):
        self.ir_inicio()
        if self.estudados:  # como o Anki: manda as avaliações ao sair do estudo
            self.sincronizar(silencioso=True)

    # --- estatísticas ------------------------------------------------------------------

    def ir_stats(self):
        atual = self.ce.concurso_atual(self.conn)
        if not atual:
            return
        r = self.ce.resumo(self.conn, atual[0])
        c = coluna(10)
        c.add_widget(texto(r.concurso, 18, negrito=True))
        c.add_widget(texto(f"Questões feitas: [b]{r.questoes}[/b]\nAcerto: [b]{r.acerto}[/b]  ·  "
                           f"firme (sem dúvida nem chute): [b]{r.acerto_firme}[/b]\nDias de estudo: {r.dias}",
                           16, markup=True))
        c.add_widget(texto("Por disciplina", 17, negrito=True))
        for d in r.disciplinas:
            niveis = "  ".join(f"N{i}: {n}" for i, n in enumerate(d.niveis) if n)
            c.add_widget(texto(f"[b]{self.ce._texto(d.sigla)}[/b] {self.ce._texto(d.nome)}\n"
                               f"{d.questoes} questões · acerto {d.acerto} · nível médio {d.media:.1f}\n"
                               f"[color=#9CA3AF]{niveis or 'sem assuntos'}[/color]", 15, markup=True))
        k = r.cartoes
        ret = "—" if k.retencao_30d is None else f"{k.retencao_30d * 100:.0f}%"
        c.add_widget(texto("Cartões", 17, negrito=True))
        c.add_widget(texto(f"{k.cartoes} cartões ({k.notas} notas)\nNovos {k.novos} · aprendendo {k.aprendendo} · "
                           f"jovens {k.jovens} · maduros {k.maduros}\nRetenção (30 dias): {ret}", 15))
        prev = "  ".join(f"{d[8:10]}/{d[5:7]}: {n}" for d, n in k.previsao)
        c.add_widget(texto(f"Próximos 7 dias: {prev}", 14, SUAVE))
        self._tela("stats", cabecalho("Estatísticas", self.ir_inicio), rolagem(c))


class MostrarErro(ExceptionHandler):
    """Erro durante o uso: mostra numa janela e segue o app, em vez de fechar."""

    def handle_exception(self, inst):
        erro = "".join(traceback.format_exception(type(inst), inst, inst.__traceback__))
        print(erro)
        try:
            g = GridLayout(cols=1, padding=dp(8), size_hint_y=None)
            g.bind(minimum_height=g.setter("height"))
            g.add_widget(texto("Mande um print disto para corrigir:\n\n" + erro[-3000:], 12))
            Popup(title="Algo deu errado", content=rolagem(g), size_hint=(0.95, 0.8)).open()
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
        g.add_widget(texto("O Nivela encontrou um erro. Mande um print disto:\n\n" + self.erro, 13))
        return rolagem(g)


if __name__ == "__main__":
    ExceptionManager.add_handler(MostrarErro())
    try:
        NivelaApp().run()
    except Exception:  # noqa: BLE001
        erro = traceback.format_exc()
        print(erro)
        Falha(erro).run()
