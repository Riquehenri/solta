"""Janelinha de progresso, no canto da tela, para conversões demoradas."""
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QApplication, QHBoxLayout, QLabel, QProgressBar, QPushButton, QVBoxLayout, QWidget

from estilo import cores


class Andamento(QWidget):
    def __init__(self, cancelar):
        super().__init__()
        self.setWindowTitle("Solta: convertendo")
        self.setWindowFlags(Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)  # não rouba o foco de quem está digitando
        self.setFixedWidth(340)
        self.nome, self.barra, self.botao = QLabel(), QProgressBar(), QPushButton("Cancelar")
        self.barra.setTextVisible(False)
        self.barra.setAccessibleName("Progresso da conversão")
        self.pct = QLabel()
        self.botao.clicked.connect(cancelar)
        self.botao.clicked.connect(lambda: self.botao.setEnabled(False))
        layout, linha = QVBoxLayout(self), QHBoxLayout()
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)
        linha.addWidget(self.pct, 1)
        linha.addWidget(self.botao)
        for item in (self.nome, self.barra):
            layout.addWidget(item)
        layout.addLayout(linha)

    def atualizar(self, titulo, pct):
        """pct -1: sem medida, a barra só mostra que está trabalhando (o Word não pode ser cancelado)."""
        self.nome.ensurePolished()  # mede com a fonte do estilo, não com a padrão
        self.nome.setText(self.nome.fontMetrics().elidedText(titulo, Qt.ElideMiddle, 300))
        self.nome.setToolTip(titulo)
        self.barra.setRange(0, 100 if pct >= 0 else 0)
        self.barra.setValue(pct)
        self.pct.setText(f"{pct}%" if pct >= 0 else "Pelo Word")
        self.botao.setVisible(pct >= 0)
        if not self.isVisible():
            self.botao.setEnabled(True)
            self.show()
        self.adjustSize()
        tela = QApplication.primaryScreen().availableGeometry()
        self.move(tela.right() - self.width() - 16, tela.bottom() - self.height() - 16)

    def paintEvent(self, _):
        tema = cores()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        fundo, borda = QColor(tema["vidro"]), QColor(tema["texto"])
        fundo.setAlpha(245)
        borda.setAlpha(40)
        p.setBrush(fundo)
        p.setPen(QPen(borda, 1))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 14, 14)
