"""Início: dashboard do concurso ativo."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QGridLayout, QHBoxLayout, QLabel, QScrollArea, QStackedLayout, QVBoxLayout,
                               QWidget)

from ...services.painel import dados_painel
from ...tempo import br, hoje
from ..comum import Card, CartaoKpi, EstadoVazio, TelaBase, botao, rotulo
from ..widgets.mapa_niveis import MapaNiveis


class TelaInicio(TelaBase):
    titulo_tela = "Início"

    def __init__(self, ctx, parent=None):
        super().__init__(ctx, parent)
        self.pilha = QStackedLayout(self)

        self.vazio = EstadoVazio(
            "Bem-vindo ao Nivela",
            "Importe o que o tutor gerou: o edital (dados da prova e nomes dos assuntos) e as sessões ou o "
            "bloco de estado. Pode ser tudo num arquivo só. Ou cadastre o concurso à mão.",
            [("Importar arquivos do tutor", lambda: ctx.navegar.emit("importar")),
             ("Cadastrar concurso", lambda: ctx.navegar.emit("concursos:novo"))])
        self.pilha.addWidget(self.vazio)

        rolagem = QScrollArea()
        rolagem.setWidgetResizable(True)
        conteudo = QWidget()
        rolagem.setWidget(conteudo)
        lay = QVBoxLayout(conteudo)
        lay.setContentsMargins(24, 20, 24, 24)
        lay.setSpacing(16)

        cab = QHBoxLayout()
        col = QVBoxLayout()
        self.titulo = rotulo("", "titulo")
        self.sub = rotulo("", "suave")
        col.addWidget(self.titulo)
        col.addWidget(self.sub)
        cab.addLayout(col, 1)
        cab.addWidget(botao("⬇  Importar sessão", "primario", "Ctrl+I",
                            lambda: ctx.navegar.emit("importar:sessao")), 0, Qt.AlignTop)
        cab.addWidget(botao("⬆  Bloco de estado", None, "Ctrl+E",
                            lambda: ctx.navegar.emit("exportar")), 0, Qt.AlignTop)
        lay.addLayout(cab)

        self.aviso_nomes = Card()
        self.aviso_nomes.setToolTip("O bloco de estado só traz códigos. O edital traz nomes, nº de questões e ★.")
        linha_av = QHBoxLayout()
        self.txt_aviso = rotulo("", "aviso", quebra=True)
        linha_av.addWidget(self.txt_aviso, 1)
        linha_av.addWidget(botao("Importar edital", "primario", None, lambda: ctx.navegar.emit("importar")))
        self.aviso_nomes.corpo.addLayout(linha_av)
        lay.addWidget(self.aviso_nomes)

        # simulado atrasado: alerta em destaque; próximo simulado: card
        self.alerta_sim = Card()
        self.alerta_sim.setStyleSheet("Card { border: 2px solid #DC2626; }")
        linha_sim = QHBoxLayout()
        self.txt_alerta_sim = rotulo("", None, quebra=True)
        self.txt_alerta_sim.setStyleSheet("color: #DC2626; font-weight: 600;")
        linha_sim.addWidget(self.txt_alerta_sim, 1)
        linha_sim.addWidget(botao("Remarcar ou marcar feito", "primario", None,
                                  lambda: ctx.navegar.emit("simulados")))
        self.alerta_sim.corpo.addLayout(linha_sim)
        lay.addWidget(self.alerta_sim)

        kpis = QGridLayout()
        kpis.setSpacing(12)
        self.k_prog = CartaoKpi("Progresso geral", "Média ponderada (pelas questões estimadas) de nível ÷ meta.")
        self.k_rev = CartaoKpi("Revisões para hoje", "Assuntos com revisão vencida, incluindo os atrasados.")
        self.k_horas = CartaoKpi("Horas nesta semana", "Soma das horas estudadas desde segunda-feira.")
        self.k_seq = CartaoKpi("Sequência", "Dias seguidos com estudo. Dia leve conta.")
        self.k_sim = CartaoKpi("Próximo simulado", "Agendado na aba Simulados (Ctrl+7).")
        for i, k in enumerate((self.k_prog, self.k_rev, self.k_horas, self.k_seq, self.k_sim)):
            kpis.addWidget(k, 0, i)
        lay.addLayout(kpis)

        card_mapa = Card("Mapa de níveis")
        self.mapa = MapaNiveis(ctx.tema)
        self.mapa.assunto_clicado.connect(lambda aid: ctx.navegar.emit(f"conteudo:{aid}"))
        card_mapa.corpo.addWidget(self.mapa)
        lay.addWidget(card_mapa)

        linha = QHBoxLayout()
        linha.setSpacing(12)
        self.card_fila = Card("Fila de revisão")
        self.lista_fila = QVBoxLayout()
        self.card_fila.corpo.addLayout(self.lista_fila)
        self.card_fila.corpo.addStretch(1)
        linha_cart = QHBoxLayout()
        self.txt_cartoes = rotulo("", None)
        linha_cart.addWidget(self.txt_cartoes, 1)
        linha_cart.addWidget(botao("Estudar cartões", None, "Ctrl+5", lambda: ctx.navegar.emit("cartoes")))
        self.card_fila.corpo.addLayout(linha_cart)
        self.card_prox = Card("Próximo a estudar")
        self.lista_prox = QVBoxLayout()
        self.card_prox.corpo.addLayout(self.lista_prox)
        self.card_prox.corpo.addStretch(1)
        linha.addWidget(self.card_fila, 1)
        linha.addWidget(self.card_prox, 1)
        lay.addLayout(linha)

        self.card_div = Card("Divergências recentes (tutor × regras)")
        self.card_div.setToolTip("O app não corrige o nível sozinho. Ajuste em Edital e conteúdo, se concordar.")
        self.lista_div = QVBoxLayout()
        self.card_div.corpo.addLayout(self.lista_div)
        lay.addWidget(self.card_div)
        lay.addStretch(1)
        self.pilha.addWidget(rolagem)

    @staticmethod
    def _limpar(layout):
        while layout.count():
            item = layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def _simulados(self, hoje):
        from ...services import simulados as sag
        cid = self.ctx.concurso_id
        atras = sag.atrasados(self.ctx.conn, cid, hoje)
        self.alerta_sim.setVisible(bool(atras))
        if atras:
            self.txt_alerta_sim.setText("⚠ Simulado atrasado: " + ", ".join(
                f"{a.tipo} de {a.data:%d/%m}" for a in atras) + ". Faça e importe o resultado, remarque ou "
                "cancele.")
        p = sag.proximo(self.ctx.conn, cid, hoje)
        if p is None:
            self.k_sim.definir("nenhum", "Agende em Simulados (Ctrl+7)")
        else:
            dias = (p.data - hoje).days
            quando = "hoje" if dias == 0 else ("amanhã" if dias == 1 else f"em {dias} dias")
            self.k_sim.definir(f"{p.data:%d/%m}" + (f" {p.hora}" if p.hora else ""),
                               f"{p.tipo} ({p.questoes} q) · {quando}")

    def atualizar(self):
        cid = self.ctx.concurso_id
        if cid is None:
            self.pilha.setCurrentIndex(0)
            return
        self.pilha.setCurrentIndex(1)
        d = dados_painel(self.ctx.conn, cid, hoje())
        c = d.concurso
        self.titulo.setText(c["nome"])
        partes = []
        if d.dias_restantes is not None:
            if d.dias_restantes > 0:
                partes.append(f"Prova em {d.dias_restantes} dias ({br(c['data_prova'])})")
            elif d.dias_restantes == 0:
                partes.append("A prova é hoje. Boa prova!")
            else:
                partes.append(f"Prova realizada em {br(c['data_prova'])}")
        else:
            partes.append("Data da prova não cadastrada")
        partes.append(f"fase: {d.fase}")
        if c["meta_nota"] is not None:
            partes.append(f"meta {c['meta_nota']:g}/{c['total_questoes'] or '?'}")
        self.sub.setText(" · ".join(partes))

        self.k_prog.definir(f"{d.progresso:.0%}".replace(".", ","),
                            f"{sum(d.contagem_niveis.values())} assuntos · {d.contagem_niveis.get(0, 0)} não vistos")
        atras = sum(1 for i in d.fila if i.atrasado)
        self.k_rev.definir(str(len(d.fila)), f"{atras} atrasada(s)" if atras else "nenhuma atrasada")
        self.k_horas.definir(f"{d.horas_semana:g} h".replace(".", ","))
        self.k_seq.definir(f"{d.sequencia} dia{'s' if d.sequencia != 1 else ''}")

        todos = [a for disc in d.mapa for a in disc.assuntos]
        sem_nome = sum(1 for a in todos if not a.nome)
        sem_questoes = [disc.sigla for disc in d.mapa if not disc.n_questoes]
        self.aviso_nomes.setVisible(bool(todos) and (sem_nome * 2 >= len(todos) or bool(sem_questoes)))
        self._simulados(d.hoje if hasattr(d, "hoje") else hoje())
        partes = []
        if sem_nome:
            partes.append(f"{sem_nome} de {len(todos)} assuntos estão sem nome")
        if sem_questoes:
            partes.append(f"sem nº de questões em {', '.join(sem_questoes)} (a prioridade fica imprecisa)")
        frase = "; ".join(partes)
        self.txt_aviso.setText("⚠ " + frase[:1].upper() + frase[1:] + ". Importe o edital (EDITAL TUTOR v1) "
                               "para completar.")
        self.mapa.definir(d.mapa)

        self._limpar(self.lista_fila)
        if not d.fila:
            self.lista_fila.addWidget(rotulo("Nada para revisar hoje.", "suave"))
        for i in d.fila[:12]:
            txt = f"<b>{i.codigo}</b> {i.nome}".strip()
            estado = f"atraso de {i.dias_atraso} dia(s)" if i.atrasado else "hoje"
            l = QLabel(f"{txt} &nbsp;<span style='color:gray'>nível {i.nivel} · {estado}</span>")
            if i.atrasado:
                l.setProperty("papel", "aviso")
            l.setTextFormat(Qt.RichText)
            l.setWordWrap(True)
            self.lista_fila.addWidget(l)
        if len(d.fila) > 12:
            self.lista_fila.addWidget(rotulo(f"… e mais {len(d.fila) - 12}", "suave"))

        from ...services.cartoes import fila_do_dia
        fc = fila_do_dia(self.ctx.conn, cid)
        self.txt_cartoes.setText(f"🃏 <b>{len(fc.cartoes)}</b> cartões para hoje "
                                 f"<span style='color:gray'>(novos {fc.novos} · aprendendo {fc.aprendendo} · "
                                 f"revisão {fc.revisao})</span>")
        self.txt_cartoes.setTextFormat(Qt.RichText)
        self._limpar(self.lista_prox)
        if not d.proximos:
            self.lista_prox.addWidget(rotulo("Todos os assuntos estão na meta. 🎉", "suave"))
        for n, p in enumerate(d.proximos, 1):
            est = " ★" if p.estrela else ""
            prio = f"{p.valor:.1f}".replace(".", ",")
            l = QLabel(f"{n}. <b>{p.codigo}</b>{est} {p.nome} &nbsp;<span style='color:gray'>nível {p.nivel}"
                       f"/{p.meta} · prioridade {prio}</span>")
            l.setTextFormat(Qt.RichText)
            l.setWordWrap(True)
            l.setToolTip("prioridade = (meta − nível) × questões estimadas do assunto")
            self.lista_prox.addWidget(l)

        self._limpar(self.lista_div)
        self.card_div.setVisible(bool(d.divergencias))
        for h in d.divergencias:
            l = QLabel(f"{br(h['data'])} · <b>{h['codigo']}</b> {h['nome'] or ''} · {h['antes']}→{h['depois']}: "
                       f"{h['divergencia']}")
            l.setTextFormat(Qt.RichText)
            l.setWordWrap(True)
            self.lista_div.addWidget(l)
