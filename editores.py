"""Telas de recorte, edição e metadados."""
from io import BytesIO

from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QColor, QKeySequence, QPainter, QPen, QPixmap, QShortcut
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLabel,
                               QLineEdit, QPlainTextEdit, QPushButton, QSlider, QTabWidget, QVBoxLayout, QWidget)

from efeitos import FUNDOS, ajustar, anotar, fundo, margem_de
from estilo import cores

CORES = {"Vermelho": "#ff3b30", "Amarelo": "#ffd60a", "Lima": "#b6f23a", "Preto": "#000000", "Branco": "#ffffff"}

PROPORCOES = {"Livre": None, "1:1": 1, "4:3": 4 / 3, "3:4": 3 / 4, "16:9": 16 / 9, "9:16": 9 / 16}


def selecao(x0, y0, x1, y1, proporcao, largura, altura):
    """Retângulo (esq, topo, dir, base) do arraste, dentro da imagem e na proporção pedida."""
    x1, y1 = min(max(x1, 0), largura), min(max(y1, 0), altura)
    w, h = abs(x1 - x0), abs(y1 - y0)
    sx, sy = (1 if x1 >= x0 else -1), (1 if y1 >= y0 else -1)
    if proporcao:
        cabe_w = largura - x0 if sx > 0 else x0
        cabe_h = altura - y0 if sy > 0 else y0
        w = min(w, cabe_w, cabe_h * proporcao)
        h = w / proporcao
    xa, ya = x0 + sx * w, y0 + sy * h
    return min(x0, xa), min(y0, ya), max(x0, xa), max(y0, ya)


class Tela(QWidget):
    def __init__(self, img):
        super().__init__()
        miniatura = img.copy()
        miniatura.thumbnail((800, 560))
        dados = BytesIO()
        miniatura.convert("RGBA").save(dados, "PNG")
        self.pix = QPixmap()
        self.pix.loadFromData(dados.getvalue())
        self.escala = img.width / miniatura.width, img.height / miniatura.height
        self.total = img.size
        self.proporcao, self.inicio, self.area = None, None, None
        self.setFixedSize(self.pix.size())
        self.setCursor(Qt.CrossCursor)

    def mousePressEvent(self, e):
        self.inicio = e.position()
        self.area = None
        self.update()

    def mouseMoveEvent(self, e):
        if self.inicio is not None:
            p = e.position()
            self.area = selecao(self.inicio.x(), self.inicio.y(), p.x(), p.y(),
                                self.proporcao, self.width(), self.height())
            self.update()

    def caixa(self):
        """Seleção em pixels da imagem original, ou None se não houver."""
        if not self.area:
            return None
        ex, ey = self.escala
        esq, topo, dir_, base = self.area
        caixa = (round(esq * ex), round(topo * ey),
                 min(round(dir_ * ex), self.total[0]), min(round(base * ey), self.total[1]))
        return caixa if caixa[2] > caixa[0] and caixa[3] > caixa[1] else None

    def paintEvent(self, _):
        p = QPainter(self)
        p.drawPixmap(0, 0, self.pix)
        if self.area:
            esq, topo, dir_, base = (round(v) for v in self.area)
            p.setPen(QPen(QColor(cores()["azul"]), 2))
            p.drawRect(QRect(QPoint(esq, topo), QPoint(dir_, base)))


def _dialogo(titulo, ok="OK"):
    d = QDialog()
    d.setWindowTitle(titulo)
    d.setWindowFlag(Qt.WindowStaysOnTopHint)
    d.setWindowModality(Qt.WindowModal)  # não bloqueia o botão de cancelar da conversão em andamento
    layout = QVBoxLayout(d)
    layout.setContentsMargins(20, 20, 20, 20)
    layout.setSpacing(14)
    botoes = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    botoes.button(QDialogButtonBox.Ok).setText(ok)
    botoes.button(QDialogButtonBox.Ok).setObjectName("principal")
    botoes.button(QDialogButtonBox.Cancel).setText("Cancelar")
    botoes.accepted.connect(d.accept)
    botoes.rejected.connect(d.reject)
    return d, layout, botoes


def _pixmap(img):
    dados = BytesIO()
    img.convert("RGBA").save(dados, "PNG")
    pix = QPixmap()
    pix.loadFromData(dados.getvalue())
    return pix


def _deslizante(minimo, maximo, valor, ao_mudar):
    s = QSlider(Qt.Horizontal)
    s.setRange(minimo, maximo)
    s.setValue(valor)
    s.valueChanged.connect(ao_mudar)
    return s


class Editor(QWidget):
    """Abas de ajustes, anotação e fundo sobre uma única prévia."""

    def __init__(self, img):
        super().__init__()
        self.img, self.marcas, self.desenhando = img, [], None
        self.base = img.copy()
        self.base.thumbnail((760, 480))
        self.escala = self.base.width / img.width

        self.previa = QLabel()
        self.previa.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        self.previa.setCursor(Qt.CrossCursor)
        self.previa.mousePressEvent = self._apertar
        self.previa.mouseMoveEvent = self._mover
        self.previa.mouseReleaseEvent = self._soltar

        self.abas = QTabWidget()

        ajustes = QWidget()
        form = QFormLayout(ajustes)
        self.ajustes = [_deslizante(0, 200, 100, self.atualizar) for _ in range(3)]
        for rotulo, s in zip(("Brilho", "Contraste", "Saturação"), self.ajustes):
            form.addRow(rotulo, s)
        self.abas.addTab(ajustes, "Ajustes")

        anotacoes = QWidget()
        linha = QHBoxLayout(anotacoes)
        self.tipo, self.cor, self.texto = QComboBox(), QComboBox(), QLineEdit()
        self.tipo.addItems(["Seta", "Retângulo", "Traço livre", "Texto"])
        self.cor.addItems(CORES)
        self.texto.setPlaceholderText("Escreva e clique na imagem")
        desfazer = QPushButton("Desfazer")
        desfazer.clicked.connect(self.desfazer)
        QShortcut(QKeySequence.Undo, self, self.desfazer)
        for item in (self.tipo, self.cor, self.texto, desfazer):
            linha.addWidget(item)
        self.abas.addTab(anotacoes, "Anotar")

        fundos = QWidget()
        form = QFormLayout(fundos)
        self.fundo, self.sombra = QComboBox(), QCheckBox("Sombra")
        self.fundo.addItems(FUNDOS)
        for posicao in (1, 4):  # separa: nenhum | lisos | degradês
            self.fundo.insertSeparator(posicao)
        self.fundo.currentTextChanged.connect(self.atualizar)
        self.margem = _deslizante(0, 25, 8, self.atualizar)
        self.canto = _deslizante(0, 15, 4, self.atualizar)
        self.sombra.setChecked(True)
        self.sombra.toggled.connect(self.atualizar)
        form.addRow("Fundo", self.fundo)
        form.addRow("Margem", self.margem)
        form.addRow("Cantos", self.canto)
        form.addRow(self.sombra)
        self.abas.addTab(fundos, "Fundo")

        layout = QVBoxLayout(self)
        layout.addWidget(self.abas)
        layout.addWidget(self.previa, alignment=Qt.AlignHCenter)
        self.atualizar()

    def _render(self, img, escala, marcas):
        img = anotar(ajustar(img, *(s.value() for s in self.ajustes)), marcas, escala)
        return fundo(img, self.fundo.currentText(), self.margem.value(), self.canto.value(), self.sombra.isChecked())

    def resultado(self):
        """Imagem final em tamanho original."""
        return self._render(self.img, 1.0, self.marcas)

    def mudou(self):
        return bool(self.marcas) or self.fundo.currentText() != "Nenhum" or any(s.value() != 100 for s in self.ajustes)

    def atualizar(self, *_):
        marcas = self.marcas + ([self.desenhando] if self.desenhando else [])
        pix = _pixmap(self._render(self.base, self.escala, marcas))
        # com fundo a prévia cresce pela margem; limita para caber na tela
        self.fator = min(1.0, 760 / pix.width(), 480 / pix.height())
        if self.fator < 1:
            pix = pix.scaled(pix.size() * self.fator, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self.previa.setFixedSize(pix.size())
        self.previa.setPixmap(pix)

    def _ponto(self, e):
        """Posição do mouse em pixels da imagem original."""
        borda = margem_de(self.base, self.margem.value()) if self.fundo.currentText() != "Nenhum" else 0
        p = e.position()
        return ((p.x() / self.fator - borda) / self.escala, (p.y() / self.fator - borda) / self.escala)

    def _apertar(self, e):
        if self.abas.currentIndex() != 1 or e.button() != Qt.LeftButton:
            return
        tipo, cor, p = self.tipo.currentText(), CORES[self.cor.currentText()], self._ponto(e)
        if tipo == "Texto":
            if self.texto.text():
                self.marcas.append((tipo, cor, [p], self.texto.text()))
        else:
            self.desenhando = (tipo, cor, [p], "")
        self.atualizar()

    def _mover(self, e):
        if self.desenhando:
            self.desenhando[2].append(self._ponto(e))
            self.atualizar()

    def _soltar(self, _):
        if self.desenhando:
            if len(self.desenhando[2]) > 1:
                self.marcas.append(self.desenhando)
            self.desenhando = None
            self.atualizar()

    def desfazer(self):
        if self.marcas:
            self.marcas.pop()
            self.atualizar()


def pedir_edicao(img, nome):
    """Imagem editada, ou None se cancelar ou não mudar nada."""
    d, layout, botoes = _dialogo(f"Editar: {nome}", "Salvar cópia")
    editor = Editor(img)
    layout.addWidget(editor)
    layout.addWidget(botoes)
    for botao in botoes.buttons():
        botao.setAutoDefault(False)  # Enter no campo de texto não fecha o editor
        botao.setDefault(False)
    d.activateWindow()
    return editor.resultado() if d.exec() == QDialog.Accepted and editor.mudou() else None


def pedir_recorte(img, nome):
    d, layout, botoes = _dialogo(f"Recortar: {nome}", "Recortar")
    tela, escolha = Tela(img), QComboBox()
    escolha.addItems(PROPORCOES)

    def mudar(texto):
        tela.proporcao, tela.area = PROPORCOES[texto], None
        tela.update()

    escolha.currentTextChanged.connect(mudar)
    for item in (QLabel("Arraste sobre a imagem para marcar o recorte."), escolha, tela, botoes):
        layout.addWidget(item)
    d.activateWindow()
    return tela.caixa() if d.exec() == QDialog.Accepted else None


def pedir_limpeza(linhas, nome):
    """Mostra os metadados; True se for para salvar uma cópia sem eles."""
    d, layout, botoes = _dialogo(f"Metadados: {nome}", "Salvar cópia sem dados")
    texto = QPlainTextEdit("\n".join(linhas) or "Nenhum metadado encontrado.")
    texto.setReadOnly(True)
    texto.setMinimumSize(520, 320)
    layout.addWidget(texto)
    layout.addWidget(botoes)
    d.activateWindow()
    return d.exec() == QDialog.Accepted
