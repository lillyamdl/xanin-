"""Xanin: seu gatinho de desktop, com painel para personalizar. Rodar: pythonw xanin.py"""
import datetime
import html
import json
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QByteArray, QRectF, QStandardPaths
from PySide6.QtGui import QAction, QColor, QFont, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (QAbstractButton, QApplication, QButtonGroup, QFrame, QGridLayout,
                               QHBoxLayout, QLabel, QLineEdit, QMenu, QMessageBox, QPushButton,
                               QStackedWidget, QSystemTrayIcon, QVBoxLayout, QWidget)

import gatinho as g

ARQUIVO = Path.home() / ".xanin.json"
cfg = {"pelagem": "laranja", "roupa": "laco", "cor_laco": "#ff8fab",
       "tamanho": 80, "opacidade": 100, "teclas": False, "nome": "", "aniversario": ""}
ICONE = str(Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)) / "xanin.ico")
try:
    cfg.update(json.loads(ARQUIVO.read_text(encoding="utf-8")))
except (OSError, ValueError):
    pass  # primeira vez

PELAGENS = {
    "laranja": dict(PELO="#f09a45", LISTRA="#cf7428", CREME="#fff3e2", LINHA="#a5643f",
                    ORELHA_E=None, ORELHA_D=None),
    "tricolor": dict(PELO="#fbf3e8", LISTRA="#e3d2bd", CREME="#ffffff", LINHA="#a5643f",
                     ORELHA_E="#f09a45", ORELHA_D="#453c46"),
}
MANCHAS = ('<path fill="#f09a45" d="M101 36Q112 28 124 30Q122 58 77 66Q80 46 101 36Z"/>'
           '<path fill="#453c46" d="M159 36Q148 28 136 30Q138 58 183 66Q180 46 159 36Z"/>')
CHAPEUS = {
    "natal": '<path fill="#d9364f" d="M96 38C104 6 152-4 178 24L164 38Z"/>'
             '<rect x="90" y="32" width="80" height="12" rx="6" fill="#fff" stroke="#e5dbe8"/>'
             '<circle cx="180" cy="28" r="9" fill="#fff" stroke="#e5dbe8"/>',
    "saojoao": '<ellipse cx="130" cy="35" rx="56" ry="10" fill="#e6b95c"/>'
               '<path fill="#f2cd78" d="M102 35Q104 5 130 5Q156 5 158 35Z"/>'
               '<path d="M104 27Q130 33 156 27" fill="none" stroke="#d9364f" stroke-width="6"/>'
               '<g fill="#8a4b2a"><circle cx="90" cy="84" r="1.6"/><circle cx="96" cy="88" r="1.6"/>'
               '<circle cx="164" cy="88" r="1.6"/><circle cx="170" cy="84" r="1.6"/></g>',
    "halloween": '<ellipse cx="130" cy="36" rx="52" ry="9" fill="#6d46a0"/>'
                 '<path fill="#6d46a0" d="M103 35Q122 24 132 3Q146 7 160 2Q148 18 157 35Z"/>'
                 '<path d="M106 31Q130 37 154 31" fill="none" stroke="#ff9d2e" stroke-width="5"/>',
}
PESCOCO = {
    "natal": '<path d="M104 150Q130 166 156 150" fill="none" stroke="#2e8b57" stroke-width="8" stroke-linecap="round"/>'
             '<circle cx="130" cy="164" r="7" fill="#ffd23f" stroke="#b8860b"/>',
    "saojoao": '<path fill="#d9364f" d="M104 150Q130 160 156 150L130 180Z"/>'
               '<path d="M116 156L142 170M130 156L146 162M144 156L118 170M130 156L114 162" stroke="#fff" stroke-width="2"/>',
    "halloween": '<path d="M106 150Q130 164 154 150" fill="none" stroke="#6d46a0" stroke-width="6"/>'
                 '<ellipse cx="130" cy="166" rx="11" ry="9" fill="#ff9d2e"/>'
                 '<path d="M130 158v-5" stroke="#3f7d3a" stroke-width="3"/>'
                 '<path fill="#3b2a22" d="M124 164l3-4 2 4zM131 164l3-4 2 4zM123 168q7 6 14 0z"/>',
}

# O Xanin reaproveita o gatinho.py: aqui só trocamos as peças que mudam de visual.
_elipse, _traco, _cabeca, _laco = g.elipse, g.traco, g.cabeca, g.laco


def elipse(x, y, rx, ry, cor, extra=""):
    svg = _elipse(x, y, rx, ry, cor, extra)
    if cfg["pelagem"] == "tricolor":
        if cor == g.PELO and rx == 55:
            svg += MANCHAS
        elif cor == g.CREME and rx in (19, 20):  # barriga: manchas vêm por baixo
            svg = _elipse(104, y + 8, 12, 19, "#f09a45") + _elipse(157, y + 20, 11, 15, "#453c46") + svg
    return svg


def traco(d, cor, larg):
    if cfg["pelagem"] == "tricolor" and cor == g.PELO and larg == 15:  # rabo
        cor = "#f09a45"
    return _traco(d, cor, larg)


CHAPEU_FESTA = ('<path fill="#a98fd0" stroke="#6d46a0" stroke-width="2" stroke-linejoin="round" '
                'd="M106 38L130 9L154 38Q130 29 106 38Z"/><g fill="#ffd23f"><circle cx="121" cy="29" r="3"/>'
                '<circle cx="137" cy="28" r="3"/><circle cx="130" cy="20" r="3"/></g>'
                '<circle cx="130" cy="9" r="7" fill="#ff8fab"/>')
miniaturando = False  # as miniaturas mostram só a roupinha


def data_valida(texto):
    """Devolve (dia, mês) de um "dd/mm", ou None."""
    try:
        dia, mes = (int(p) for p in texto.split("/"))
        datetime.date(2000, mes, dia)  # 2000 é bissexto: aceita 29/02
        return dia, mes
    except ValueError:
        return None


def festa():
    data = data_valida(cfg["aniversario"])
    if not data or miniaturando:
        return False
    hoje = datetime.date.today()
    if data == (29, 2) and hoje.year % 4:  # sem 29/02 no ano: comemora dia 28
        data = (28, 2)
    return data == (hoje.day, hoje.month)


def cabeca(*args):
    chapeu = CHAPEU_FESTA if festa() else CHAPEUS.get(cfg["roupa"], "")
    return _cabeca(*args)[:-4] + chapeu + "</g>"


def laco(y):
    if cfg["roupa"] == "laco":
        return _laco(y)
    return f'<g transform="translate(0 {y - 156:.2f})">{PESCOCO[cfg["roupa"]]}</g>'


g.elipse, g.traco, g.cabeca, g.laco = elipse, traco, cabeca, laco
_desenhar = g.desenhar


def desenhar_com_nome(*args, **kwargs):
    svg = _desenhar(*args, **kwargs)
    if not cfg["nome"]:
        return svg
    larg = len(cfg["nome"]) * 9 + 22
    placa = (f'<rect x="{130 - larg / 2}" y="230" width="{larg}" height="19" rx="9.5" fill="#ffe3ee" '
             'stroke="#b73468" stroke-width="1.5"/><text x="130" y="244" font-family="Segoe UI" font-size="13" '
             f'font-weight="bold" text-anchor="middle" fill="#4a1c35">{html.escape(cfg["nome"])}</text>')
    return svg.replace("</svg>", placa + "</svg>")


g.desenhar = desenhar_com_nome


def aplicar_visual():
    if cfg["pelagem"] not in PELAGENS:  # escolha antiga
        cfg["pelagem"] = "laranja"
    for nome, cor in PELAGENS[cfg["pelagem"]].items():
        setattr(g, nome, cor)
    g.LACO = cfg["cor_laco"]
    g.estado["bolinha"] = cfg["teclas"]


def salvar():
    try:
        ARQUIVO.write_text(json.dumps(cfg), encoding="utf-8")
    except OSError:
        pass  # sem permissão: vale só até fechar


class Xanin(g.Gatinho):
    def __init__(self):
        self.bandeja = None
        tamanho = cfg["tamanho"]
        self.painel = None
        aplicar_visual()
        super().__init__()
        self.mudar_tamanho(tamanho / 100)
        self.setWindowOpacity(cfg["opacidade"] / 100)
        tela = QApplication.primaryScreen().availableGeometry()
        self.move(tela.right() - self.width() - 20, tela.bottom() - self.height())

    def mudar_tamanho(self, escala):
        super().mudar_tamanho(escala)
        cfg["tamanho"] = round(self.escala * 100)
        salvar()
        if self.painel:
            self.painel.sincronizar()

    def guardar(self, chave, valor):
        cfg[chave] = valor
        salvar()
        self.painel.sincronizar()

    def alternar(self):
        self.setVisible(not self.isVisible())

    def montar_menu(self):
        menu = super().montar_menu()
        for acao in menu.actions():
            if acao.text() == "Mostrar tecla apertada":
                acao.toggled.connect(lambda v: self.guardar("teclas", v))
            elif acao.text() == "Meio transparente":
                acao.toggled.connect(lambda v: self.guardar("opacidade", 60 if v else 100))
        abrir = QAction("Abrir o xanin", menu)
        abrir.triggered.connect(self.painel.abrir)
        primeiro = menu.actions()[0]
        menu.insertAction(primeiro, abrir)
        menu.insertSeparator(primeiro)
        esconder = menu.addAction("Esconder o gatinho", self.alternar)
        menu.insertAction(menu.actions()[-2], esconder)  # logo antes do "Fechar"
        menu.addAction("Desinstalar o xanin…", desinstalar)
        return menu


ESTILO = """
QLabel, QLineEdit, QPushButton { color: #4a1c35; font-family: 'Inter', 'Segoe UI'; font-size: 13px; background: transparent; }
QLabel#sobre { color: #9b2f58; font-size: 11px; font-weight: bold; letter-spacing: 1px; }
QLabel#titulo { font-family: 'Fraunces', 'Georgia'; font-size: 34px; font-weight: bold; }
QLabel#suave { color: #7d6572; }
QLabel#forte { font-weight: bold; }
QFrame#cartao { background: white; border: 1px solid #f1d9e2; border-radius: 12px; }
QLineEdit { border: none; font-size: 15px; font-weight: bold; }
QFrame#trilho { background: #f8e6ec; border-radius: 10px; }
QPushButton#aba { border: none; border-radius: 8px; padding: 8px 0; color: #7d6572; }
QPushButton#aba:checked { background: white; color: #4a1c35; font-weight: bold; }
QPushButton#aba:focus { border: 1px solid #9b2f58; }
QPushButton#soltar { background: #8c2d52; color: white; border-radius: 12px; padding: 16px; font-size: 14px; font-weight: bold; text-align: left; }
QPushButton#soltar:hover, QPushButton#soltar:focus { background: #a43761; }
QPushButton#fechar { background: #fbdbe6; border-radius: 8px; font-size: 18px; }
"""


def bandeirinhas(y):
    svg = f'<path d="M0 {y}Q150 {y + 36} 300 {y}" fill="none" stroke="#f3eee6"/>'
    for i in range(11):
        x = 6 + i * 27
        t = (x + 9) / 300
        cor = ("#e5484d", "#ffc53d", "#46a758", "#3e93e0")[i % 4]
        svg += f'<path fill="{cor}" d="M{x} {y + 72 * t * (1 - t):.0f}h18v22l-9-7-9 7z"/>'
    return svg


# cada roupinha leva o gato para um cenário: (parede, mesa, enfeites)
CENARIOS = {
    "laco": ("#a9c8c2", "#c08a62",
             '<rect x="34" y="60" width="100" height="126" rx="50" fill="#eaf6ff" stroke="#fffdf8" stroke-width="8"/>'
             '<path d="M84 60v126M34 126h100" stroke="#fffdf8" stroke-width="5"/>'
             '<g transform="translate(0 53)"><path fill="#4c8a5b" d="M266 320c-34-6-36-40-28-48c20 4 28 26 28 48c2-36 16-54 28-54c10 24-4 48-28 54z"/>'
             '<path fill="#d9724a" d="M248 352l-4-34h44l-4 34z"/></g>'),
    "natal": ("#1f4d43", "#8d5a3b",
              '<path d="M0 40Q75 90 150 50T300 46" fill="none" stroke="#0f2b25" stroke-width="3"/>'
              + "".join(f'<circle cx="{x}" cy="{y}" r="7" fill="{c}"/>' for x, y, c in (
                  (30, 62, "#ffc53d"), (75, 70, "#e5484d"), (125, 60, "#6fc3ff"),
                  (180, 52, "#ffc53d"), (232, 58, "#e5484d"), (278, 55, "#6fc3ff")))
              + "".join(f'<circle cx="{(i * 83) % 300}" cy="{100 + (i * 47) % 200}" r="2.5" fill="#fff"/>' for i in range(20))),
    "saojoao": ("#1d2b55", "#a96f45", bandeirinhas(20) + bandeirinhas(70)),
    "halloween": ("#3a2b52", "#5a3d33",
                  '<circle cx="226" cy="84" r="42" fill="#ffd98a"/>'
                  '<path fill="#1d1430" d="M50 90q16-16 26 0q4-8 8 0q10-16 26 0q-18-4-26 12q-4-6-8 0q-8-16-26-12z"/>'
                  '<path fill="#1d1430" d="M110 140q10-10 16 0q3-5 6 0q6-10 16 0q-11-2-16 8q-3-4-6 0q-5-10-16-8z"/>'),
}


def desenho():
    return g.desenhar(time.time(), {"esq": [116, 197], "dir": [144, 197]}, 1, False, (0, 0), (0, 0), False)


def miniatura(**troca):
    global miniaturando
    antes = dict(cfg)
    cfg.update(troca)
    miniaturando = True
    aplicar_visual()
    svg = desenho().replace('viewBox="0 0 260 250"', 'viewBox="62 0 136 144"')
    cfg.update(antes)
    miniaturando = False
    aplicar_visual()
    imagem = QPixmap(204, 216)
    imagem.fill(Qt.transparent)
    pintor = QPainter(imagem)
    pintor.setRenderHint(QPainter.Antialiasing)
    QSvgRenderer(QByteArray(svg.encode())).render(pintor)
    pintor.end()
    return QIcon(imagem)


FRASES = {"laco": ("CANTINHO DO XANIN", "Hora do chamego!"), "natal": ("NATAL DO XANIN", "Então é Natal!"),
          "saojoao": ("ARRAIÁ DO XANIN", "Pronto pra festa!"), "halloween": ("NOITE DO XANIN", "Doce ou miau?"),
          "festa": ("DIA DE FESTA", "Feliz aniversário!")}


def pintor_de(alvo):
    p = QPainter(alvo)
    p.setRenderHint(QPainter.Antialiasing)
    return p


def renderizar(p, svg, *area):
    QSvgRenderer(QByteArray(svg.encode())).render(p, *area)


def fonte(familia, px, negrito=True):
    f = QFont()
    f.setFamilies([familia, "Segoe UI" if familia == "Inter" else "Georgia"])
    f.setPixelSize(px)
    f.setBold(negrito)
    return f


class Palco(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedSize(340, 536)

    def paintEvent(self, _):
        parede, mesa, enfeites = CENARIOS[cfg["roupa"]]
        enfeites = enfeites.replace("translate(0 53)", "translate(0 55)")
        fundo = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 473">'
                 f'<rect width="300" height="473" fill="{parede}"/>{enfeites}'
                 f'<rect y="407" width="300" height="66" fill="{mesa}"/></svg>')
        p = pintor_de(self)
        canto = QPainterPath()
        canto.addRoundedRect(QRectF(self.rect()), 16, 16)
        p.setClipPath(canto)
        renderizar(p, fundo)
        sobre, frase = FRASES["festa" if festa() else cfg["roupa"]]
        claro = cfg["roupa"] != "laco"
        p.setPen(QColor("#ffd98a" if claro else "#6b2142"))
        p.setFont(fonte("Inter", 11))
        p.drawText(QRectF(0, 146, 340, 18), Qt.AlignCenter, sobre)
        p.setPen(QColor("white" if claro else "#4a1c35"))
        p.setFont(fonte("Fraunces", 26))
        p.drawText(QRectF(0, 168, 340, 36), Qt.AlignCenter, frase)
        renderizar(p, desenho(), QRectF(23, 219, 294, 283))


class Bloco(QAbstractButton):
    """Cartão de roupinha ou pelagem."""
    def __init__(self, texto, fundo):
        super().__init__()
        self.setText(texto)
        self.fundo = QColor(fundo)
        self.setCheckable(True)
        self.setFixedHeight(97)
        self.setCursor(Qt.PointingHandCursor)

    def paintEvent(self, _):
        p, marcado = pintor_de(self), self.isChecked()
        p.setPen(QPen(QColor("#8c2d52" if marcado or self.hasFocus() else "#f1d9e2"), 2 if marcado else 1))
        p.setBrush(QColor("#fde9f0" if marcado else "white"))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 12, 12)
        x = self.width() // 2
        p.setPen(Qt.NoPen)
        p.setBrush(self.fundo)
        p.drawEllipse(x - 32, 8, 64, 64)
        self.icon().paint(p, x - 29, 8, 58, 62)
        p.setPen(QColor("#4a1c35"))
        p.setFont(fonte("Inter", 12))
        p.drawText(QRectF(0, 73, self.width(), 18), Qt.AlignCenter, self.text())
        if marcado:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#8c2d52"))
            p.drawEllipse(self.width() - 28, 8, 20, 20)
            p.setPen(QColor("white"))
            p.drawText(QRectF(self.width() - 28, 8, 20, 20), Qt.AlignCenter, "✓")


class Chave(QAbstractButton):
    """Botão liga/desliga."""
    def __init__(self, nome):
        super().__init__()
        self.setAccessibleName(nome)
        self.setCheckable(True)
        self.setFixedSize(40, 24)
        self.setCursor(Qt.PointingHandCursor)

    def paintEvent(self, _):
        p = pintor_de(self)
        p.setPen(QPen(QColor("#4a1c35"), 2) if self.hasFocus() else Qt.NoPen)
        p.setBrush(QColor("#8c2d52" if self.isChecked() else "#bfaab4"))
        p.drawRoundedRect(QRectF(1, 1, 38, 22), 11, 11)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("white"))
        p.drawEllipse(19 if self.isChecked() else 3, 3, 18, 18)


LOGO = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 14 294 90">
<g fill="none" stroke="#4a1c35" stroke-width="14" stroke-linecap="round" stroke-linejoin="round">
<path d="M12 49C25 57 34 79 48 90M48 49C35 57 26 79 12 90"/>
<circle cx="91" cy="69" r="21"/><path d="M112 49V90"/>
<path d="M132 49V90M132 66C132 42 168 42 168 66V90"/><path d="M190 49V90"/>
<path d="M212 49V90M212 66C212 42 248 42 248 66V76C248 94 266 96 274 84C282 72 270 62 281 46"/>
</g>
<path fill="#b73468" d="M181 25Q190 19 199 25Q198 34 190 38Q182 34 181 25Z"/>
</svg>"""


def letreiro(largura, altura):
    imagem = QPixmap(largura * 2, altura * 2)  # o dobro, para ficar nítido
    imagem.fill(Qt.transparent)
    pintor = QPainter(imagem)
    pintor.setRenderHint(QPainter.Antialiasing)
    QSvgRenderer(QByteArray(LOGO.encode())).render(pintor)
    pintor.end()
    imagem.setDevicePixelRatio(2)
    return imagem


ROSTO = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 40 30">
<path fill="#b73468" d="M4 2L16 9L3 15ZM36 2L24 9L37 15ZM17 18h6l-3 4z"/>
<path fill="none" stroke="#4a1c35" stroke-width="2" stroke-linecap="round" d="M14 23q3 4 6 0q3 4 6 0"/>
<path stroke="#b73468" stroke-width="1.5" d="M2 20l8 2M2 26l8-2M38 20l-8 2M38 26l-8-2"/></svg>"""


def rotulo_de(texto, nome="", **kw):
    return QLabel(texto, objectName=nome, **kw)


def cartao(altura):
    c = QFrame(objectName="cartao")
    c.setFixedHeight(altura)
    return c


class Painel(QWidget):
    def __init__(self, gato):
        super().__init__()
        self.gato, self.blocos_criados, self.pagina = gato, [], 0
        self.setWindowTitle("Xanin")
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setStyleSheet(ESTILO)
        self.setFixedSize(824, 640)

        marca = rotulo_de("", parent=self, accessibleName="xanin")
        imagem = QPixmap(240, 60)
        imagem.fill(Qt.transparent)
        p = pintor_de(imagem)
        renderizar(p, ROSTO, QRectF(0, 6, 64, 48))
        renderizar(p, LOGO, QRectF(72, 4, 168, 52))
        p.end()
        imagem.setDevicePixelRatio(2)
        marca.setPixmap(imagem)
        marca.setGeometry(24, 13, 120, 30)
        rotulo_de("Companheiro de desktop", "suave", parent=self, alignment=Qt.AlignCenter).setGeometry(262, 0, 300, 56)
        fechar = QPushButton("×", self, objectName="fechar", accessibleName="Fechar painel")
        fechar.setGeometry(772, 13, 30, 30)
        fechar.clicked.connect(self.hide)

        self.palco = Palco()
        self.palco.setParent(self)
        self.palco.move(24, 80)
        direita = QWidget(self)
        direita.setGeometry(389, 80, 411, 536)
        col = QVBoxLayout(direita)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(0)
        self.titulo, self.sub = rotulo_de("", "titulo"), rotulo_de("", "suave")
        col.addWidget(rotulo_de("O CANTINHO DO SEU GATINHO", "sobre"))
        col.addWidget(self.titulo)
        col.addWidget(self.sub)
        col.addSpacing(12)
        nome = QLineEdit(cfg["nome"], placeholderText="Qual o nome dele?", maxLength=14, accessibleName="Nome do gatinho")
        nome.textChanged.connect(lambda t: self.mudar("nome", t.strip()))
        col.addWidget(self.campo("Nome do gatinho", nome))
        col.addSpacing(12)
        trilho, linha = self.trilho(("Roupinha", "Pelagem", "Ajustes"), self.ir)
        col.addWidget(trilho)
        col.addSpacing(10)
        self.paginas = QStackedWidget()
        self.paginas.addWidget(self.blocos("roupa", [("Lacinho", "laco", "#fde6ee"), ("Natal", "natal", "#e4f0e6"),
                                                     ("São João", "saojoao", "#fdf0d5"), ("Halloween", "halloween", "#ece4f7")]))
        self.paginas.addWidget(self.blocos("pelagem", [("Laranja", "laranja", "#fdf0d5"), ("Tricolor", "tricolor", "#f3ece6")]))
        self.paginas.addWidget(self.ajustes())
        col.addWidget(self.paginas, 1)
        col.addSpacing(10)
        pronto = QPushButton("Soltar o gatinho  ↗", objectName="soltar")
        pronto.clicked.connect(self.hide)
        pronto.clicked.connect(lambda: self.gato.show())
        col.addWidget(pronto)
        self.miniaturas()
        self.sincronizar()
        self.textos()
        self.relogio = QTimer(self)
        self.relogio.timeout.connect(lambda: self.isVisible() and self.palco.update())
        self.relogio.start(50)

    def paintEvent(self, _):
        p = pintor_de(self)
        forma = QPainterPath()
        forma.addRoundedRect(QRectF(self.rect()), 20, 20)
        p.fillPath(forma, QColor("#fff8f6"))
        p.setClipPath(forma)
        p.fillRect(0, 0, 824, 56, QColor("#ffe8ef"))

    def mousePressEvent(self, e):  # arrastar pelo topo
        if e.button() == Qt.LeftButton and e.position().y() < 56:
            self.windowHandle().startSystemMove()

    def campo(self, texto, entrada):
        c = cartao(48)
        linha = QHBoxLayout(c)
        linha.setContentsMargins(14, 0, 14, 0)
        linha.addWidget(rotulo_de(texto, "suave"))
        entrada.setAlignment(Qt.AlignRight)
        linha.addWidget(entrada, 1)
        return c

    def trilho(self, nomes, ao_clicar):
        t, grupo = QFrame(objectName="trilho"), QButtonGroup(self)
        linha = QHBoxLayout(t)
        linha.setContentsMargins(4, 4, 4, 4)
        botoes = []
        for i, nome in enumerate(nomes):
            b = QPushButton(nome, objectName="aba", checkable=True, checked=i == 0)
            b.clicked.connect(lambda _, i=i: ao_clicar(i))
            grupo.addButton(b)
            linha.addWidget(b, 1)
            botoes.append(b)
        return t, botoes

    def ir(self, i):
        self.pagina = i
        self.paginas.setCurrentIndex(i)
        self.textos()

    def textos(self):
        nome = cfg["nome"] or "o gatinho"  # nome próprio vai sem artigo
        titulo, sub = ((f"Vista {nome}", "Dê ao seu companheiro de tela um look só dele."),
                       ("Escolha a pelagem", f"Qual combina mais com {nome}?"),
                       ("Do seu jeitinho", f"Ajuste como {nome} aparece no seu desktop."))[self.pagina]
        self.titulo.setText(titulo)
        self.sub.setText(sub)

    def blocos(self, chave, opcoes):
        pagina, grupo = QWidget(), QButtonGroup(self)
        grade = QGridLayout(pagina)
        grade.setContentsMargins(0, 0, 0, 0)
        grade.setSpacing(8)
        for i, (texto, valor, fundo) in enumerate(opcoes):
            b = Bloco(texto, fundo)
            b.setChecked(cfg[chave] == valor)
            b.clicked.connect(lambda _, v=valor: self.mudar(chave, v))
            grupo.addButton(b)
            grade.addWidget(b, i // 2, i % 2)
            self.blocos_criados.append((b, chave, valor))
        if chave == "roupa":  # cores do laço, só quando ele está usando o laço
            self.cores, tons = QWidget(), QButtonGroup(self)
            linha = QHBoxLayout(self.cores)
            linha.setContentsMargins(0, 0, 0, 0)
            linha.addWidget(rotulo_de("Cor do laço", "suave"))
            for nome, cor in (("Rosa", "#ff8fab"), ("Lilás", "#a98fd0"), ("Azul", "#6fa8e8"), ("Vermelho", "#e5566a")):
                c = QPushButton(checkable=True, checked=cfg["cor_laco"] == cor, toolTip=nome, accessibleName=nome)
                c.setFixedSize(28, 28)
                c.setStyleSheet(f"QPushButton {{ background: {cor}; border: 3px solid white; border-radius: 14px; }}"
                                "QPushButton:checked { border-color: #4a1c35; }")
                c.clicked.connect(lambda _, cor=cor: self.mudar("cor_laco", cor))
                tons.addButton(c)
                linha.addWidget(c)
            self.cores.setVisible(cfg["roupa"] == "laco")
            grade.addWidget(self.cores, 2, 0, 1, 2)
        grade.setRowStretch(3, 1)
        return pagina

    def ajustes(self):
        pagina = QWidget()
        col = QVBoxLayout(pagina)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(6)
        c = cartao(74)
        dentro = QVBoxLayout(c)
        dentro.setContentsMargins(10, 6, 10, 8)
        dentro.addWidget(rotulo_de("Tamanho no desktop", "forte"))
        self.medidas = (50, 65, 80, 110)
        trilho, self.tamanhos = self.trilho(("Mini", "Pequeno", "Médio", "Grande"),
                                            lambda i: self.mudar("tamanho", self.medidas[i]))
        dentro.addWidget(trilho)
        col.addWidget(c)
        chaves = []
        for titulo, explica in (("Mostrar tecla apertada", "Exibe a última tecla junto ao gatinho."),
                                ("Meio transparente", "Deixa o gatinho mais discreto na tela.")):
            c = cartao(54)
            linha = QHBoxLayout(c)
            linha.setContentsMargins(12, 4, 12, 4)
            textos = QVBoxLayout()
            textos.setSpacing(0)
            textos.addWidget(rotulo_de(titulo, "forte"))
            textos.addWidget(rotulo_de(explica, "suave"))
            linha.addLayout(textos, 1)
            chaves.append(Chave(titulo))
            linha.addWidget(chaves[-1])
            col.addWidget(c)
        self.teclas, self.vidro = chaves
        self.teclas.clicked.connect(lambda v: self.mudar("teclas", v))
        self.vidro.clicked.connect(lambda v: self.mudar("opacidade", 60 if v else 100))
        self.data = QLineEdit(cfg["aniversario"], placeholderText="dd/mm", maxLength=5, accessibleName="Seu aniversário")
        self.data.textEdited.connect(self.digitar_data)
        col.addWidget(self.campo("Seu aniversário 🎂", self.data))
        col.addStretch()
        return pagina

    def digitar_data(self, texto):
        n = re.sub(r"\D", "", texto)[:4]  # a barra entra sozinha
        texto = n[:2] + "/" + n[2:] if len(n) > 2 else n
        self.data.setText(texto)
        if len(n) == 4 and data_valida(texto):
            self.mudar("aniversario", texto)
        elif not n:
            self.mudar("aniversario", "")

    def miniaturas(self):
        for b, chave, valor in self.blocos_criados:
            b.setIcon(miniatura(**{chave: valor}))

    def mudar(self, chave, valor):
        cfg[chave] = valor
        aplicar_visual()
        if chave == "tamanho":
            self.gato.mudar_tamanho(valor / 100)
        elif chave == "opacidade":
            self.gato.setWindowOpacity(valor / 100)
        elif chave == "nome":
            self.textos()
            if self.gato.bandeja:
                self.gato.bandeja.setToolTip(valor or "xanin")
        elif chave in ("pelagem", "roupa", "cor_laco"):
            self.miniaturas()
            self.cores.setVisible(cfg["roupa"] == "laco")
        salvar()

    def sincronizar(self):  # o que mudou direto no gato aparece aqui
        for b, medida in zip(self.tamanhos, self.medidas):
            b.setAutoExclusive(False)
            b.group().setExclusive(False)
            b.setChecked(cfg["tamanho"] == medida)
            b.group().setExclusive(True)
        self.teclas.setChecked(cfg["teclas"])
        self.vidro.setChecked(cfg["opacidade"] < 90)

    def abrir(self):
        self.sincronizar()
        self.showNormal()
        self.raise_()
        self.activateWindow()


def desinstalar():
    caixa = QMessageBox(QMessageBox.Question, "Desinstalar o xanin",
                        "Apagar o xanin, seus atalhos e suas escolhas deste computador?")
    sim = caixa.addButton("Desinstalar", QMessageBox.DestructiveRole)
    caixa.setDefaultButton(caixa.addButton("Cancelar", QMessageBox.RejectRole))
    caixa.exec()
    if caixa.clickedButton() is not sim:
        return
    area = Path(QStandardPaths.writableLocation(QStandardPaths.DesktopLocation))
    programas = Path(QStandardPaths.writableLocation(QStandardPaths.ApplicationsLocation))
    for pasta in (area, programas, programas / "Startup"):
        for atalho in pasta.glob("xanin*.lnk"):
            atalho.unlink(missing_ok=True)
    ARQUIVO.unlink(missing_ok=True)
    if getattr(sys, "frozen", False):  # o .exe se apaga depois de fechar
        subprocess.Popen(f'cmd /c ping -n 6 127.0.0.1 >nul & del /f /q "{sys.executable}"',
                         cwd=str(Path.home()), creationflags=subprocess.CREATE_NO_WINDOW)
    QApplication.quit()


if __name__ == "__main__":
    if sys.platform == "win32":  # sem isto a barra de tarefas mostra o ícone do Python
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("xanin.app")
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)  # fechar o painel não fecha o gato
    app.setWindowIcon(QIcon(ICONE))
    primeira_vez = not ARQUIVO.exists()
    gato = Xanin()
    gato.painel = Painel(gato)
    gato.show()
    gato.bandeja = QSystemTrayIcon(QIcon(ICONE), app)
    atalhos = QMenu()
    atalhos.addAction("Abrir o xanin", gato.painel.abrir)
    ver = atalhos.addAction("Esconder o gatinho", gato.alternar)
    atalhos.aboutToShow.connect(lambda: ver.setText("Esconder o gatinho" if gato.isVisible() else "Mostrar o gatinho"))
    atalhos.addSeparator()
    atalhos.addAction("Desinstalar o xanin…", desinstalar)
    atalhos.addAction("Fechar", app.quit)
    gato.bandeja.setContextMenu(atalhos)
    gato.bandeja.activated.connect(lambda m: m == QSystemTrayIcon.Trigger and gato.painel.abrir())
    gato.bandeja.setToolTip(cfg["nome"] or "xanin")
    gato.bandeja.show()
    if primeira_vez:
        gato.painel.abrir()
    threading.Thread(target=g.vigiar_senha, daemon=True).start()
    g.keyboard.Listener(on_press=g.ao_apertar, on_release=g.ao_soltar, daemon=True).start()
    g.rato.Listener(on_click=g.ao_clicar, daemon=True).start()
    sys.exit(app.exec())
