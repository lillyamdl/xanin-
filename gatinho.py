"""Gatinho de desktop que digita com você (Windows).

Instalar:  pip install pynput PySide6 uiautomation
Rodar:     pythonw gatinho.py
Segure para pegar e levar. Clique na cabeça para fazer carinho.
Fecha os olhos em campos de senha e dorme depois de 30 s sem você.
Botão direito abre o menu (tamanho e fechar). A rodinha também muda o tamanho.
"""
import html
import math
import sys
import threading
import time

from PySide6.QtCore import Qt, QTimer, QByteArray, QPoint
from PySide6.QtGui import QCursor, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication, QMenu, QWidget
from pynput import keyboard, mouse as rato

LINHA = "#a5643f"
LISTRA = "#cf7428"
PELO = "#f09a45"
OLHO = "#3a2228"
CREME = "#fff3e2"
LACO = "#ff8fab"
ROSA = "#d6336c"
SONO_APOS = 30
ORELHA_E = ORELHA_D = None  # None: mesma cor do pelo

# A tecla só serve para a patinha e a bolinha; nada é salvo nem enviado.
FILEIRAS = ("1234567890-=", "qwertyuiop´[", "asdfghjklç~]", "zxcvbnm,.;/")
NOMES = {"space": "espaço", "enter": "enter", "backspace": "apagar", "delete": "del",
         "tab": "tab", "caps_lock": "caps", "esc": "esc", "shift": "shift", "ctrl": "ctrl",
         "alt": "alt", "alt_gr": "alt gr", "cmd": "win", "menu": "menu",
         "up": "↑", "down": "↓", "left": "←", "right": "→",
         "home": "home", "end": "end", "page_up": "pg up", "page_down": "pg dn",
         "insert": "insert", "print_screen": "prtsc", "scroll_lock": "scrlk",
         "pause": "pause", "num_lock": "num lk",
         "media_play_pause": "play/pausa", "media_next": "próxima",
         "media_previous": "anterior", "media_volume_up": "vol +",
         "media_volume_down": "vol -", "media_volume_mute": "mudo"}
NUMERICO = {96 + n: str(n) for n in range(10)}
NUMERICO.update({106: "*", 107: "+", 109: "-", 110: ",", 111: "/"})
# onde a patinha vai nas teclas especiais
LUGARES = {"esc": (68, 204), "tab": (68, 212), "caps": (68, 220), "shift": (70, 226),
           "ctrl": (68, 230), "win": (82, 230), "alt": (96, 230), "espaço": (130, 230),
           "alt gr": (164, 230), "apagar": (192, 204), "enter": (192, 218),
           "↑": (184, 222), "←": (174, 230), "↓": (184, 230), "→": (194, 230)}

estado = {"toques": 0, "ultimo": time.time(), "apertadas": set(), "alvo": (130, 222),
          "letra": "", "clique": None, "bolinha": False, "mods": set(), "senha": False,
          "botao": None, "clique_ate": 0}


def codigo(tecla):
    return getattr(getattr(tecla, "value", tecla), "vk", None) or str(tecla)


def rotulo(tecla):
    nome = getattr(tecla, "name", None)
    if nome:  # tecla especial
        base = nome if nome in NOMES else nome.replace("_l", "").replace("_r", "")
        return NOMES.get(base, base)  # F1 a F12 caem aqui
    letra, vk = getattr(tecla, "char", None), getattr(tecla, "vk", None)
    if letra and letra.isprintable():
        return letra
    if vk in NUMERICO:
        return NUMERICO[vk]
    if vk and (48 <= vk <= 57 or 65 <= vk <= 90):  # com Ctrl apertado
        return chr(vk).lower()
    return "?"


def posicao(texto):
    if texto in LUGARES:
        return LUGARES[texto]
    for n, fileira in enumerate(FILEIRAS):
        if len(texto) == 1 and texto.lower() in fileira:
            return 68 + fileira.index(texto.lower()) * 11 + n * 3, 201 + n * 8
    if texto.startswith("f") and texto[1:].isdigit():
        return 68 + int(texto[1:]) * 10, 198
    return 180, 210


def vigiar_senha():
    """Pergunta ao Windows se o campo em foco é de senha."""
    try:
        import uiautomation as auto  # importado aqui para não brigar com o Qt
    except ImportError:
        print("Instale o uiautomation para o gatinho fechar os olhos em senhas.")
        return
    with auto.UIAutomationInitializerInThread():
        while True:
            try:
                controle = auto.GetFocusedControl()
                estado["senha"] = bool(controle and controle.Element.CurrentIsPassword)
            except Exception:
                estado["senha"] = False
            if estado["senha"]:
                estado["letra"] = ""
            time.sleep(0.1)


def ao_apertar(tecla):
    if estado["senha"]:  # não reage ao que é digitado numa senha
        estado["ultimo"] = time.time()
        return
    chave, texto = codigo(tecla), rotulo(tecla)
    if texto in ("ctrl", "alt", "win", "alt gr"):
        estado["mods"].add(texto)
    if chave not in estado["apertadas"]:
        estado["apertadas"].add(chave)
        estado["toques"] += 1
        estado["alvo"] = posicao(texto)
        mods = estado["mods"] - {texto}
        if mods and "alt gr" not in mods | {texto}:  # atalhos, como ctrl+c
            texto = "+".join(sorted(mods)) + "+" + texto
        estado["letra"] = "" if texto.endswith("espaço") else texto  # espaço não vira bolinha
    estado["ultimo"] = time.time()


def ao_soltar(tecla):
    estado["apertadas"].discard(codigo(tecla))
    estado["mods"].discard(rotulo(tecla))


def ao_clicar(x, y, botao, apertou):
    estado["clique"] = botao.name if apertou else None
    if apertou:  # mantém o botão aceso um instante, mesmo em clique rápido
        estado["botao"], estado["clique_ate"] = botao.name, time.time() + 0.25
    estado["ultimo"] = time.time()


def forma(d, cor, borda=LINHA, larg=2):
    return f'<path d="{d}" fill="{cor}" stroke="{borda}" stroke-width="{larg}" stroke-linejoin="round"/>'


def traco(d, cor, larg):
    return f'<path d="{d}" fill="none" stroke="{cor}" stroke-width="{larg}" stroke-linecap="round"/>'


def elipse(x, y, rx, ry, cor, extra=""):
    return f'<ellipse cx="{x}" cy="{y}" rx="{rx}" ry="{ry}" fill="{cor}" {extra}/>'


def mistura(a, b, p):
    return a + (b - a) * p


def cabeca(dy, giro, fechados, olhar, abre, carinho):
    agora = time.time()
    aperto = abs(math.sin(agora * 7)) if carinho else 0  # amassadinha no carinho
    fase = agora % 10.6  # de tempos em tempos, uma orelha treme (uma de cada vez)
    s = [f'<g transform="translate(0 {dy:.2f}) rotate({giro:.2f} 130 100) translate(130 113) '
         f'scale({1 + 0.05 * aperto:.3f} {1 - 0.07 * aperto:.3f}) translate(-130 -113)">']
    orelhas = (("M80 64Q80 30 85 23Q89 18 97 22Q113 28 124 38Z", "M88 48Q88 33 92 30Q103 32 111 39Z", ORELHA_E, 100, 0),
               ("M180 64Q180 30 175 23Q171 18 163 22Q147 28 136 38Z", "M172 48Q172 33 168 30Q157 32 149 39Z", ORELHA_D, 160, 5.3))
    for fora, dentro, cor, x, quando in orelhas:
        t = (fase - quando) % 10.6
        treme = math.sin(t / 0.35 * 2 * math.pi) * 8 if t < 0.35 else 0
        s.append(f'<g transform="rotate({treme:.2f} {x} 44)"><path fill="{cor or PELO}" d="{fora}"/>'
                 f'<path fill="#ffb9c0" d="{dentro}"/></g>')
    s.append(elipse(130, 71, 55, 42, PELO))
    s += [traco("M130 33 v9", LISTRA, 6), traco("M117 35 l1 6", LISTRA, 5), traco("M143 35 l-1 6", LISTRA, 5)]
    s.append(elipse(130, 92, 18, 11, CREME))
    for cx in (104, 156):
        if carinho:
            s.append(traco(f"M{cx - 11} 79 Q{cx} 65 {cx + 11} 79", OLHO, 3.8))
        elif fechados:
            s.append(traco(f"M{cx - 11} 75 Q{cx} 85 {cx + 11} 75", OLHO, 3.8))
        else:
            x, y = cx + olhar[0], 76 + olhar[1]
            s += [elipse(x, y, 11.5, 13 * abre, OLHO), elipse(x - 3.5, y - 5.5 * abre, 4.8, 5 * abre, "#fff"),
                  elipse(x + 4, y + 6 * abre, 2.4, 2.4 * abre, "#fff")]
    s += [elipse(x, 91, 11, 6, "#ff7f93", f'opacity="{0.8 if carinho else 0.55}"') for x in (90, 170)]
    s.append(forma("M126 85 Q130 83 134 85 Q132 89 130 89 Q128 89 126 85 Z", "#e8707f", "none"))
    s.append(traco("M122 92 q4 5 8 0 q4 5 8 0", LINHA, 1.8))
    for d in ("M82 87 l-15 -3", "M83 96 l-14 3", "M178 87 l15 -3", "M177 96 l14 3"):
        s.append(traco(d, "#c9906a", 1.4))
    s.append("</g>")
    return "".join(s)


def laco(y):
    return (f'<g transform="translate(0 {y - 156:.2f})">'
            + forma("M130 154 C116 143 108 148 110 156 C112 167 122 163 130 158 Z", LACO, "none")
            + forma("M130 154 C144 143 152 148 150 156 C148 167 138 163 130 158 Z", LACO, "none")
            + elipse(130, 156, 5.5, 5.5, "#ffc0d0") + "</g>")


def desenhar(t, patas, abre, dormindo, olhar, mouse, carinho, bolinha=None, pulo=0, giro=0,
             digita=0, senha=False):
    sono = 1 if dormindo else 0
    respira = math.sin(t * (1.5 if dormindo else 2.6)) * 1.4
    abano = math.sin(t * 2.2) * (3 if dormindo else 10)
    topo, larg = mistura(92, 112, digita), mistura(36, 46, digita)
    hy = mistura(70, 90, digita) + 7 * sono + pulo * 2
    s = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 260 250">']
    s.append(elipse(130, 236, 100, 9, "#000000", 'opacity="0.10"'))
    rabo = f"M160 186 C202 198 {210 + abano / 2} 162 {228 + abano} 146"
    s.append(traco(rabo, PELO, 15))
    s.append(f'<g transform="translate(0 {respira:.2f})">')
    s.append(f'<path fill="{PELO}" d="M130 {topo} C{130 + larg * .8} {topo} {130 + larg * 1.2} {topo + 55} '
             f'{130 + larg} 182 C{126 + larg} 203 {134 - larg} 203 {130 - larg} 182 '
             f'C{130 - larg * 1.2} {topo + 55} {130 - larg * .8} {topo} 130 {topo} Z"/>')
    s.append(elipse(130, mistura(142, 160, digita), 20, mistura(34, 26, digita), CREME))
    for lado in (-1, 1):  # listras do corpo e pés de trás
        for y in (150, 164):
            s.append(traco(f"M{130 + lado * (larg - 1)} {y} l{-lado * 13} 5", LISTRA, 5))
        s.append(elipse(130 + lado * (larg - 7), 196, 14, 7, CREME))
    s.append("</g>")
    s.append(cabeca(hy - 70 + respira, giro, senha or dormindo or abre < 0.2, olhar, abre, carinho))
    s.append(laco(hy + 40 + respira))
    # teclado e mouse (o mouse fica à esquerda)
    s.append('<rect x="56" y="199" width="148" height="38" rx="10" fill="#a98fd0"/>'
             '<rect x="56" y="195" width="148" height="38" rx="10" fill="#cdb8e8"/>')
    for n in range(3):
        for i in range(10):
            s.append(f'<rect x="{64 + i * 13 + n * 2}" y="{199 + n * 10}" width="10" height="8" rx="3" fill="#fff9ff"/>')
    mx, my = 32 + mouse[0], 212 + mouse[1]
    aceso = estado["botao"] if estado["clique"] or t < estado["clique_ate"] else None
    s.append(elipse(mx, my, 15, 21, "#fff9ff", 'stroke="#a98fd0" stroke-width="2"'))
    for nome, lado, arco in (("left", -1, 0), ("right", 1, 1)):  # botões virados para fora do gato
        if aceso == nome:
            s.append(forma(f"M{mx} {my + 1} h{lado * 15} A15 20 0 0 {arco} {mx} {my + 21} Z", ROSA, "none"))
    s.append(traco(f"M{mx - 15} {my + 1} h30 M{mx} {my + 1} v20", "#a98fd0", 1.4))
    s.append(f'<rect x="{mx - 2.5}" y="{my + 4}" width="5" height="9" rx="2.5" fill="{ROSA if aceso == "middle" else "#a98fd0"}"/>')
    # braços: saem do peito e esticam até onde a patinha vai
    for lado, (x, y) in patas.items():
        ox = 130 + (-1 if lado == "esq" else 1) * mistura(16, 24, digita)
        oy = mistura(158, 162, digita) + respira
        s += [traco(f"M{mistura(ox, x, .4)} {mistura(oy, y, .4)} L{x} {y}", LISTRA, 18.5),
              traco(f"M{ox} {oy} L{x} {y}", PELO, 16),
              elipse(x, y, 12, 9, CREME),
              traco(f"M{x - 4} {y + 3} v4 M{x + 4} {y + 3} v4", "#d9b99a", 1.4)]
    if carinho:
        for i in range(3):
            f = (t * 0.9 + i / 3) % 1
            x, y = 64 + i * 66 + math.sin(f * 6) * 6, 50 - f * 40
            s.append(f'<path d="M{x} {y} c-7 -10 -19 2 0 13 c19 -11 7 -23 0 -13 Z" fill="{LACO}" opacity="{1 - f:.2f}"/>')
    if bolinha:
        texto, x, y = bolinha
        lb = max(30, len(texto) * 10 + 14)
        s.append(f'<rect x="{x - lb / 2}" y="{y - 48}" width="{lb}" height="28" rx="14" fill="#fff"/>'
                 f'<text x="{x}" y="{y - 29}" font-family="Segoe UI" font-size="16" font-weight="bold" '
                 f'text-anchor="middle" fill="{LINHA}">{html.escape(texto)}</text>')
    if dormindo:
        sobe = 44 - (t * 12) % 22
        for x, y, c in ((196, sobe + 16, 8), (212, sobe - 2, 12)):
            s.append(traco(f"M{x} {y} h{c} l-{c} {c} h{c}", "#8a7bc0", 2.5))
    s.append("</svg>")
    return "".join(s)


def desenhar_pendurado(t, balanco, abre=1):
    chute = math.sin(t * 5) * 3
    s = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 260 250">',
         f'<g transform="rotate({balanco:.2f} 130 30)">',
         traco(f"M136 184 C152 204 134 218 {142 + chute * 2} 232", PELO, 13)]
    for lado in (-1, 1):  # pernas soltas
        x, y = 130 + lado * 24 + chute * .5, 210 + lado * chute
        s += [traco(f"M{130 + lado * 22} 172 L{x} {y}", PELO, 21), elipse(x, y + 4, 12, 9, CREME)]
    s.append(f'<path fill="{PELO}" d="M130 90 C158 90 172 150 166 176 C158 198 102 198 94 176 C88 150 102 90 130 90 Z"/>')
    s.append(elipse(130, 146, 19, 34, CREME))
    for lado in (-1, 1):  # patinhas da frente encolhidas
        for y in (150, 166):
            s.append(traco(f"M{130 + lado * 34} {y} l{-lado * 12} 5", LISTRA, 5))
        ombro, pata = 130 + lado * 22, 130 + lado * 10
        s += [traco(f"M{ombro} 122 L{pata} 150", LISTRA, 19), traco(f"M{ombro} 122 L{pata} 150", PELO, 15),
              elipse(pata, 153, 11, 9, CREME), traco(f"M{pata - 3} 156 v4 M{pata + 3} 156 v4", "#d9b99a", 1.4)]
    s += [cabeca(-4, 0, estado["senha"] or abre < 0.2, (0, 2), abre, False), laco(106), "</g></svg>"]
    return "".join(s)


def cursor_patinha():
    dedos = "".join(f'<circle cx="{x}" cy="{y}" r="3.8"/>' for x, y in ((6, 14), (12, 7), (20, 7), (26, 14)))
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><g fill="{LACO}" stroke="{LINHA}" '
           f'stroke-width="1.5">{dedos}<ellipse cx="16" cy="21" rx="9" ry="7.5"/></g></svg>')
    imagem = QPixmap(32, 32)
    imagem.fill(Qt.transparent)
    pintor = QPainter(imagem)
    pintor.setRenderHint(QPainter.Antialiasing)
    QSvgRenderer(QByteArray(svg.encode())).render(pintor)
    pintor.end()
    return QCursor(imagem, 16, 16)


def limitar(v, menor, maior):
    return max(menor, min(maior, v))


class Gatinho(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setMouseTracking(True)
        self.setCursor(Qt.OpenHandCursor)
        self.patas = {"esq": [116, 197], "dir": [144, 197]}
        self.olhar = [0, 0]
        self.digita = self.vistos = self.ate = self.mexeu = self.carinho_ate = self.pulo = 0
        self.antes = time.time()
        self.ponteiro = self.pego = None
        self.svg = QSvgRenderer(self)
        self.aperto, self.segurado = None, False
        self.aperto_em = self.balanco = self.vel = self.x_antes = self.digita = 0
        self.patinha = cursor_patinha()
        self.mudar_tamanho(0.8)
        tela = QApplication.primaryScreen().availableGeometry()
        self.move(tela.right() - self.width() - 20, tela.bottom() - self.height())
        self.relogio = QTimer(self)
        self.relogio.setTimerType(Qt.PreciseTimer)
        self.relogio.timeout.connect(self.atualizar)
        self.relogio.start(16)  # cerca de 60 quadros por segundo
        self.atualizar()

    def mudar_tamanho(self, escala):
        self.escala = limitar(escala, 0.4, 1.6)
        self.resize(round(260 * self.escala), round(250 * self.escala))

    def atualizar(self):
        agora = time.time()
        dt, self.antes = min(agora - self.antes, 0.05), agora
        suave = lambda rapidez: 1 - math.exp(-dt * rapidez)
        if self.aperto is not None and not self.segurado and agora - self.aperto_em > 0.25:
            self.pegar()
        if self.segurado:  # balança conforme o cursor anda
            x = QCursor.pos().x()
            alvo = limitar((x - self.x_antes) / max(dt, 0.001) * 0.025, -35, 35)
            self.x_antes = x
            self.vel += ((alvo - self.balanco) * 90 - self.vel * 6) * dt
            self.balanco += self.vel * dt
            estado["ultimo"] = agora
            self.mostrar(desenhar_pendurado(agora, self.balanco + math.sin(agora * 3) * 3))
            return
        if estado["toques"] != self.vistos:
            self.vistos, self.ate, self.pulo = estado["toques"], agora + 0.14, 1
        self.pulo *= math.exp(-dt * 12)
        p = QCursor.pos()
        if p != self.ponteiro:
            self.ponteiro, self.mexeu = p, agora
            estado["ultimo"] = agora
        area = QApplication.primaryScreen().geometry()
        mouse = (p.x() / area.width() * 10 - 5, p.y() / area.height() * 8 - 4)
        tx, ty = estado["alvo"]
        lado_tecla = "esq" if tx < 130 else "dir"
        senha = estado["senha"]
        aperta = agora < self.ate and not senha
        sobre = self.rect().contains(self.mapFromGlobal(p))  # cursor no gato: ele fica sentadinho
        if sobre:  # clique no próprio gato (carinho, pegar, menu) não conta
            estado["clique"], estado["clique_ate"] = None, 0
        clicando = estado["clique"] is not None or agora < estado["clique_ate"]
        usando = not senha and not sobre and (clicando or (
            agora - self.mexeu < 2 and not (aperta and lado_tecla == "esq")))
        ativo = not senha and (usando or agora < self.ate + 1.2)  # abaixa para digitar
        self.digita += (ativo - self.digita) * suave(9)
        for lado, sinal in (("esq", -1), ("dir", 1)):
            repouso = (130 + sinal * (14 + 4 * self.digita), 197 - 33 * self.digita)
            destino = (tx, ty - 4) if aperta and lado == lado_tecla else repouso
            if lado == "esq" and usando:
                destino = (32 + mouse[0], 200 + mouse[1] + (4 if clicando else 0))
            for i in (0, 1):
                self.patas[lado][i] += (destino[i] - self.patas[lado][i]) * suave(22)
        carinho = agora < self.carinho_ate
        if usando:
            olhar = (-4 + mouse[0] * 0.3, 3 + mouse[1] * 0.3)
        else:
            olhar = (limitar((p.x() - self.x() - 130 * self.escala) / 90, -4, 4),
                     limitar((p.y() - self.y() - 70 * self.escala) / 90, -3, 3))
        for i in (0, 1):
            self.olhar[i] += (olhar[i] - self.olhar[i]) * suave(10)
        giro = self.olhar[0] * 0.6 + (math.sin(agora * 9) * 3 if carinho else 0)
        fase = agora % 3.8  # pisca suave
        abre = 1 if fase > 0.2 else abs(fase - 0.1) / 0.1
        bolinha = None
        if estado["bolinha"] and not senha and agora < self.ate + 0.5 and estado["letra"]:
            bolinha = (estado["letra"], tx, ty)
        quadro = desenhar(agora, self.patas, abre, agora - estado["ultimo"] > SONO_APOS,
                          self.olhar, mouse, carinho, bolinha, self.pulo, giro,
                          self.digita, senha)
        self.mostrar(quadro)

    def mostrar(self, quadro):
        self.svg.load(QByteArray(quadro.encode()))
        self.update()

    def pegar(self):
        self.segurado = True
        self.pego = QPoint(round(130 * self.escala), round(30 * self.escala))  # pendurado pela cabeça
        self.move(QCursor.pos() - self.pego)
        self.x_antes, self.balanco, self.vel = QCursor.pos().x(), 0, 0
        self.setCursor(self.patinha)

    def paintEvent(self, _):
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.Antialiasing)
        self.svg.render(pintor)

    def na_cabeca(self, ponto):
        x, y = ponto.x() / self.escala, ponto.y() / self.escala
        return ((x - 130) / 57) ** 2 + ((y - 68 - 20 * self.digita) / 51) ** 2 <= 1

    def ajustar_cursor(self, ponto):
        self.setCursor(self.patinha if self.na_cabeca(ponto) else Qt.OpenHandCursor)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.aperto, self.aperto_em = e.globalPosition().toPoint(), time.time()

    def mouseMoveEvent(self, e):
        ponto = e.globalPosition().toPoint()
        if self.segurado:
            self.move(ponto - self.pego)
        elif self.aperto is None:
            self.ajustar_cursor(e.position())
        elif (ponto - self.aperto).manhattanLength() > 6:
            self.pegar()

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.LeftButton or self.aperto is None:
            return
        if not self.segurado and self.na_cabeca(e.position()):  # clique rápido na cabeça = carinho
            self.carinho_ate = time.time() + 1.5
        self.aperto, self.segurado = None, False
        self.ajustar_cursor(e.position())

    def wheelEvent(self, e):
        self.mudar_tamanho(self.escala + (0.1 if e.angleDelta().y() > 0 else -0.1))

    def montar_menu(self):
        menu = QMenu(self)
        for nome, escala in (("Mini", 0.5), ("Pequeno", 0.65), ("Médio", 0.8), ("Grande", 1.1)):
            menu.addAction(nome, lambda escala=escala: self.mudar_tamanho(escala))
        menu.addSeparator()
        tecla = menu.addAction("Mostrar tecla apertada")
        tecla.setCheckable(True)
        tecla.setChecked(estado["bolinha"])
        tecla.toggled.connect(lambda v: estado.update(bolinha=v))
        vidro = menu.addAction("Meio transparente")
        vidro.setCheckable(True)
        vidro.setChecked(self.windowOpacity() < 0.9)
        vidro.toggled.connect(lambda v: self.setWindowOpacity(0.6 if v else 1.0))
        menu.addAction("Fechar", QApplication.quit)
        return menu

    def contextMenuEvent(self, e):
        self.montar_menu().exec(e.globalPos())


if __name__ == "__main__":
    app = QApplication(sys.argv)
    gato = Gatinho()
    gato.show()
    threading.Thread(target=vigiar_senha, daemon=True).start()
    keyboard.Listener(on_press=ao_apertar, on_release=ao_soltar, daemon=True).start()
    rato.Listener(on_click=ao_clicar, daemon=True).start()
    sys.exit(app.exec())
