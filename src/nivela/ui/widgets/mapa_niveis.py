"""Mapa de níveis: uma linha por disciplina, uma célula por assunto.

Cada célula mostra o código e o nome do assunto (cortado se for longo). Cor = nível (0–4). Pontinhos embaixo = quanto falta para a meta. ★ = alta incidência.
Borda grossa = foco atual (topo da prioridade). Passe o mouse para ver os detalhes.
"""
from __future__ import annotations

from PySide6.QtCore import QEvent, QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QSizePolicy, QToolTip, QWidget

from ...domain.niveis import NOMES_NIVEL
from ...tempo import br

CEL_L, CEL_A, ESP = 96, 54, 6
ROT_L = 64
LEGENDA_A = 28


class MapaNiveis(QWidget):
    assunto_clicado = Signal(int)

    def __init__(self, tema, parent=None):
        super().__init__(parent)
        self.tema = tema
        self.disciplinas = []
        self._celulas: list[tuple[QRectF, object, object]] = []
        self.setMouseTracking(True)
        pol = QSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        pol.setHeightForWidth(True)
        self.setSizePolicy(pol)
        tema.mudou.connect(self.update)

    def definir(self, disciplinas) -> None:
        self.disciplinas = disciplinas
        self.setMinimumHeight(self.heightForWidth(max(self.width(), 300)))
        self.updateGeometry()
        self.update()

    # --- tamanho -------------------------------------------------------------
    def _por_linha(self, largura: int) -> int:
        return max(1, (largura - ROT_L) // (CEL_L + ESP))

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, w: int) -> int:
        n = self._por_linha(w)
        linhas = sum(max(1, -(-len(d.assuntos) // n)) for d in self.disciplinas)
        return LEGENDA_A + linhas * (CEL_A + ESP) + len(self.disciplinas) * 6 + 4

    def sizeHint(self) -> QSize:
        return QSize(600, self.heightForWidth(600))

    def minimumSizeHint(self) -> QSize:
        return QSize(ROT_L + CEL_L + ESP, LEGENDA_A + CEL_A)

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        alvo = self.heightForWidth(self.width())
        if self.minimumHeight() != alvo:
            self.setMinimumHeight(alvo)

    # --- desenho -------------------------------------------------------------
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = self.tema.cores
        cn = self.tema.cores_nivel
        txt_nivel = QColor(self.tema.texto_nivel)
        base = QFont(self.font())

        # legenda
        x = 0.0
        f = QFont(base)
        f.setPointSizeF(base.pointSizeF() * 0.85)
        p.setFont(f)
        for n in range(5):
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(cn[n]))
            p.drawRoundedRect(QRectF(x, 6, 14, 14), 3, 3)
            p.setPen(QColor(c["texto_suave"]))
            r = QRectF(x + 18, 0, 160, 26)
            texto = f"{n} {NOMES_NIVEL[n]}"
            p.drawText(r, Qt.AlignVCenter | Qt.AlignLeft, texto)
            x += 26 + p.fontMetrics().horizontalAdvance(texto)
        p.setPen(QColor(c["texto_suave"]))
        p.drawText(QRectF(x + 6, 0, 260, 26), Qt.AlignVCenter | Qt.AlignLeft, "★ alta incidência · borda = foco")

        self._celulas = []
        n = self._por_linha(self.width())
        y = float(LEGENDA_A)
        fonte_cod = QFont(base)
        fonte_cod.setBold(True)
        fonte_cod.setPointSizeF(base.pointSizeF() * 0.9)
        fonte_peq = QFont(base)
        fonte_peq.setPointSizeF(base.pointSizeF() * 0.75)
        for d in self.disciplinas:
            # rótulo da disciplina
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(d.cor))
            p.drawRoundedRect(QRectF(0, y + 4, 4, CEL_A - 8), 2, 2)
            p.setPen(QColor(c["texto"]))
            p.setFont(fonte_cod)
            p.drawText(QRectF(10, y, ROT_L - 12, CEL_A), Qt.AlignVCenter | Qt.AlignLeft, d.sigla)
            if not d.assuntos:
                p.setFont(fonte_peq)
                p.setPen(QColor(c["texto_suave"]))
                p.drawText(QRectF(ROT_L, y, 300, CEL_A), Qt.AlignVCenter, "sem assuntos cadastrados")
                y += CEL_A + ESP + 6
                continue
            for i, a in enumerate(d.assuntos):
                col, lin = i % n, i // n
                r = QRectF(ROT_L + col * (CEL_L + ESP), y + lin * (CEL_A + ESP), CEL_L, CEL_A)
                self._celulas.append((r, a, d))
                p.setBrush(QColor(cn.get(a.nivel, cn[0])))
                if a.foco:
                    p.setPen(QPen(QColor(c["primaria"]), 2.5))
                else:
                    p.setPen(QPen(QColor(c["borda"]), 1))
                p.drawRoundedRect(r.adjusted(1, 1, -1, -1), 6, 6)
                p.setPen(txt_nivel)
                p.setFont(fonte_cod)
                p.drawText(QRectF(r.left(), r.top() + 3, r.width(), 18), Qt.AlignCenter, a.codigo)
                if a.nome:
                    p.setFont(fonte_peq)
                    nome = p.fontMetrics().elidedText(a.nome, Qt.ElideRight, int(r.width() - 8))
                    p.drawText(QRectF(r.left() + 4, r.top() + 20, r.width() - 8, 16), Qt.AlignCenter, nome)
                # pontos: nível alcançado / meta
                p.setPen(Qt.NoPen)
                total = max(a.meta, 1)
                larg = total * 7 - 3
                x0 = r.center().x() - larg / 2
                for k in range(total):
                    cor = QColor(txt_nivel)
                    cor.setAlpha(230 if k < a.nivel else 70)
                    p.setBrush(cor)
                    p.drawEllipse(QRectF(x0 + k * 7, r.bottom() - 10, 4, 4))
                if a.estrela:
                    p.setPen(txt_nivel)
                    p.setFont(fonte_peq)
                    p.drawText(QRectF(r.right() - 14, r.top() + 1, 12, 12), Qt.AlignCenter, "★")
            linhas = max(1, -(-len(d.assuntos) // n))
            y += linhas * (CEL_A + ESP) + 6
        p.end()

    # --- interação -----------------------------------------------------------
    def _em(self, pos):
        for r, a, d in self._celulas:
            if r.contains(pos):
                return a, d
        return None, None

    def event(self, ev):
        if ev.type() == QEvent.ToolTip:
            a, d = self._em(QPointF(ev.pos()))
            if a:
                linhas = [f"<b>{a.codigo}</b> {a.nome or ''}".strip(),
                          f"{d.nome} · nível {a.nivel} ({NOMES_NIVEL.get(a.nivel, '')}) · meta {a.meta}"]
                if a.estrela:
                    linhas.append("★ alta incidência")
                linhas.append(f"questões estimadas: {a.questoes_estimadas:.1f}".replace(".", ","))
                linhas.append(f"última revisão: {br(a.ultima_revisao)} · próxima: {br(a.proxima_revisao)}")
                linhas.append("lido" if a.lido else "ainda não lido")
                if a.foco:
                    linhas.append("<i>foco atual</i>")
                QToolTip.showText(ev.globalPos(), "<br>".join(linhas), self)
            else:
                QToolTip.hideText()
                ev.ignore()
            return True
        return super().event(ev)

    def mouseMoveEvent(self, ev):
        a, _ = self._em(ev.position())
        self.setCursor(Qt.PointingHandCursor if a else Qt.ArrowCursor)

    def mouseReleaseEvent(self, ev):
        if ev.button() == Qt.LeftButton:
            a, _ = self._em(ev.position())
            if a:
                self.assunto_clicado.emit(a.id)
