"""Janela principal: navegação lateral fixa + barra do concurso ativo."""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (QComboBox, QFrame, QHBoxLayout, QListWidget, QListWidgetItem, QMainWindow,
                               QStackedWidget, QVBoxLayout, QWidget)

from .. import NOME_APP, SUBTITULO
from ..repo import concursos as rc
from ..services.conteudo import ativar_concurso
from .atualizacao import Verificador
from .sincronizacao import Sincronizador
from .comum import Contexto, botao, executar, rotulo
from .telas.concursos import TelaConcursos
from .telas.configuracoes import TelaConfiguracoes
from .telas.cartoes import TelaCartoes
from .telas.conteudo import TelaConteudo
from .telas.desempenho import TelaDesempenho
from .telas.exportar import TelaExportar
from .telas.importar import TelaImportar
from .telas.inicio import TelaInicio
from .telas.pomodoro import TelaPomodoro
from .telas.simulados import TelaSimulados

# (chave, rótulo, atalho)
SECOES = [
    ("inicio", "🏠  Início", "Ctrl+1"),
    ("concursos", "🏆  Concursos", "Ctrl+2"),
    ("conteudo", "📚  Edital e conteúdo", "Ctrl+3"),
    ("desempenho", "📊  Desempenho", "Ctrl+4"),
    ("cartoes", "🃏  Cartões", "Ctrl+5"),
    ("pomodoro", "🍅  Pomodoro", "Ctrl+6"),
    ("simulados", "📝  Simulados", "Ctrl+7"),
    ("importar", "⬇️  Importar", "Ctrl+I"),
    ("exportar", "⬆️  Exportar", "Ctrl+E"),
    ("config", "⚙️  Configurações", "Ctrl+,"),
]


class JanelaPrincipal(QMainWindow):
    def __init__(self, ctx: Contexto):
        super().__init__()
        self.ctx = ctx
        self.setWindowTitle(NOME_APP)
        self.resize(1280, 760)
        self.setMinimumSize(QSize(1000, 600))

        central = QWidget()
        raiz = QHBoxLayout(central)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(0)

        lateral = QFrame()
        lateral.setObjectName("lateral")
        lateral.setFixedWidth(220)
        ll = QVBoxLayout(lateral)
        ll.setContentsMargins(0, 0, 0, 12)
        marca = rotulo("Nivela")
        marca.setObjectName("marca")
        ll.addWidget(marca)
        sub = rotulo(SUBTITULO)
        sub.setObjectName("submarca")
        ll.addWidget(sub)
        self.menu = QListWidget()
        for chave, texto, atalho in SECOES:
            it = QListWidgetItem(texto)
            it.setData(Qt.UserRole, chave)
            it.setToolTip(f"{texto.split(maxsplit=1)[-1]} ({atalho})")
            self.menu.addItem(it)
        ll.addWidget(self.menu, 1)
        raiz.addWidget(lateral)

        direita = QVBoxLayout()
        direita.setContentsMargins(0, 0, 0, 0)
        direita.setSpacing(0)
        topo = QFrame()
        topo.setObjectName("barraTopo")
        lt = QHBoxLayout(topo)
        lt.setContentsMargins(24, 10, 24, 10)
        lt.addWidget(rotulo("Concurso ativo:", "suave"))
        self.combo = QComboBox()
        self.combo.setMinimumWidth(280)
        self.combo.setToolTip("Troque o concurso que aparece no Início e recebe as importações")
        self.combo.activated.connect(self._trocar_concurso)
        lt.addWidget(self.combo)
        lt.addStretch(1)
        self.b_sync = botao("⟳  Sincronizar", None, "Envia e recebe as avaliações dos cartões e os seus dados "
                            "(Ctrl+Shift+S)", lambda: self.sincronizador.iniciar(True))
        lt.addWidget(self.b_sync)
        self.b_tutor = botao("Para o tutor", None, "Contexto para uma conversa nova e plano de hoje (Ctrl+T)",
                             self.para_o_tutor)
        lt.addWidget(self.b_tutor)
        lt.addWidget(botao("Importar sessão", "primario", "Ctrl+I", self.importar_sessao))
        direita.addWidget(topo)

        self.pilha = QStackedWidget()
        self.telas = {
            "inicio": TelaInicio(ctx), "concursos": TelaConcursos(ctx), "conteudo": TelaConteudo(ctx),
            "desempenho": TelaDesempenho(ctx), "cartoes": TelaCartoes(ctx), "pomodoro": TelaPomodoro(ctx), "simulados": TelaSimulados(ctx),
            "importar": TelaImportar(ctx), "exportar": TelaExportar(ctx), "config": TelaConfiguracoes(ctx),
        }
        for chave, *_ in SECOES:
            self.pilha.addWidget(self.telas[chave])
        direita.addWidget(self.pilha, 1)
        raiz.addLayout(direita, 1)
        self.setCentralWidget(central)

        self.menu.currentRowChanged.connect(self.pilha.setCurrentIndex)
        self.menu.setCurrentRow(0)

        for i, (chave, _, atalho) in enumerate(SECOES):
            if chave == "importar":
                continue
            s = QShortcut(QKeySequence(atalho), self)
            s.activated.connect(lambda i=i: self.menu.setCurrentRow(i))
        s = QShortcut(QKeySequence("Ctrl+I"), self)
        s.activated.connect(self.importar_sessao)

        self.verificador = Verificador(ctx, self)
        self.sincronizador = Sincronizador(ctx, self)
        ctx.sincronizar = self.sincronizador.iniciar
        self.sincronizador.mudou_estado.connect(self._estado_sync)
        ctx.dados_mudaram.connect(self._estado_sync)
        atalho = QShortcut(QKeySequence("Ctrl+Shift+S"), self)
        atalho.activated.connect(lambda: self.sincronizador.iniciar(True))
        QShortcut(QKeySequence("Ctrl+T"), self).activated.connect(self.para_o_tutor)
        atalho_pomo = QShortcut(QKeySequence("Ctrl+Space"), self)   # inicia/pausa o pomodoro de qualquer tela
        atalho_pomo.activated.connect(self.telas["pomodoro"].iniciar_ou_pausar)
        ctx.verificar_atualizacao = self.verificador.verificar
        ctx.navegar.connect(self.navegar)
        ctx.concurso_mudou.connect(self._carregar_combo)
        self._carregar_combo()
        self._estado_sync()

    def _indice(self, chave: str) -> int:
        return [c for c, *_ in SECOES].index(chave)

    def navegar(self, destino: str):
        chave, _, extra = destino.partition(":")
        self.menu.setCurrentRow(self._indice(chave))
        tela = self.telas[chave]
        if chave == "importar":
            tela.mostrar_aba(extra)
        elif chave == "concursos" and extra == "novo":
            tela.novo()
        elif chave == "conteudo" and extra.isdigit():
            tela.selecionar_assunto(int(extra))

    def importar_sessao(self):
        self.navegar("importar:sessao")
        self.telas["importar"].painel.abrir_dialogo()

    def _carregar_combo(self):
        self.combo.blockSignals(True)
        self.combo.clear()
        for c in rc.listar(self.ctx.conn):
            self.combo.addItem(c["nome"], c["id"])
            if c["ativo"]:
                self.combo.setCurrentIndex(self.combo.count() - 1)
        if self.combo.count() == 0:
            self.combo.addItem("(nenhum concurso)", None)
        self.combo.blockSignals(False)

    def _estado_sync(self):
        from ..services import sincronizacao as sy
        ligado = self.sincronizador.disponivel()
        self.b_sync.setVisible(ligado)
        if not ligado:
            return
        self.b_sync.setEnabled(not self.sincronizador.ocupado)
        self.b_sync.setText("⟳  Sincronizando…" if self.sincronizador.ocupado else "⟳  Sincronizar")
        ultima = sy.estado(self.ctx.conn)["ultima"]
        self.b_sync.setToolTip(f"Última sincronização: {ultima[:16].replace('T', ' ') if ultima else 'nunca'}\n"
                               "Envia e recebe as avaliações dos cartões e os seus dados (Ctrl+Shift+S)")

    def para_o_tutor(self):
        if not self.ctx.concurso_id:
            return
        from .tutor import DialogoTutor
        DialogoTutor(self.ctx, self).exec()

    def closeEvent(self, ev):
        try:
            self.telas["pomodoro"].ao_fechar()
            self.sincronizador.ao_fechar()
        finally:
            super().closeEvent(ev)

    def _trocar_concurso(self, i: int):
        cid = self.combo.itemData(i)
        if cid and cid != self.ctx.concurso_id:
            executar(self, ativar_concurso, self.ctx.conn, cid)
            self.ctx.avisar_mudanca(concurso_trocou=True)
