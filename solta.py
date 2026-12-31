"""Solta: arraste arquivos segurando Ctrl+Shift e solte na opção. Sai pelo ícone da bandeja."""
import ctypes
import math
import signal
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PySide6.QtCore import QEasingCurve, QPoint, QRectF, Qt, QTimer, QVariantAnimation, Signal
from PySide6.QtGui import (QColor, QCursor, QFont, QIcon, QPainter, QPainterPath, QPen, QPixmap,
                           QRadialGradient)
from PySide6.QtWidgets import QApplication, QInputDialog, QMenu, QSystemTrayIcon, QWidget

import converter as ferramentas
import documentos
import midia
from andamento import Andamento
from editores import pedir_edicao, pedir_limpeza, pedir_recorte, selecao
from estilo import animacoes_ligadas, aplicar, cores
from gesto import Gesto, apertada

# Listas no sentido anti-horário a partir do topo; na tela, no sentido horário, ficam os grupos:
# converter (PNG, JPG, WEBP, PDF) · editar (CORTAR, TAMANHO, EDITAR) · arquivo (COMPRIMIR, METADADOS)
IMAGEM = ("PNG", "METADADOS", "COMPRIMIR", "EDITAR", "TAMANHO", "CORTAR", "PDF", "WEBP", "JPG")
PDF = ("PNG", "DOCX", "TXT", "JPG")
VIDEO = ("MP4", "COMPRIMIR", "MP3", "WEBM")
AUDIO = ("MP3", "COMPRIMIR", "M4A", "WAV")
RAIO, MIOLO, FOLGA = 140, 46, 12
GRUPOS = {"MP4": 1, "WEBM": 1, "MP3": 1, "WAV": 1, "M4A": 1, "PNG": 1, "JPG": 1, "WEBP": 1, "PDF": 1, "CORTAR": 2, "TAMANHO": 2, "EDITAR": 2,
          "COMPRIMIR": 3, "METADADOS": 3}
ROTULOS = {"WEBM": "WebM", "WEBP": "WebP", "CORTAR": "Cortar", "TAMANHO": "Tamanho", "EDITAR": "Editar",
           "COMPRIMIR": "Comprimir", "METADADOS": "Metadados"}


def opcoes_para(arquivo):
    """O menu só mostra o que serve para o arquivo arrastado."""
    sufixo = Path(arquivo).suffix.lower()
    if sufixo == ".pdf":
        return PDF
    if sufixo in midia.VIDEOS:
        return VIDEO
    if sufixo in midia.AUDIOS:
        return AUDIO
    return ("PDF",) if sufixo in documentos.DOCUMENTOS else IMAGEM


def posicao(x, y, lado, tela):
    """Canto da janela centrada no cursor, sem sair da tela (esq, topo, dir, base)."""
    esq, topo, dir_, base = tela
    return (min(max(x - lado // 2, esq), dir_ - lado), min(max(y - lado // 2, topo), base - lado))


def fatia(dx, dy, fatias=IMAGEM):
    """Opção sob o ponto (relativo ao centro), ou None no miolo e fora do círculo."""
    if not MIOLO <= math.hypot(dx, dy) <= RAIO:
        return None
    angulo = math.degrees(math.atan2(-dy, dx))
    passo = 360 / len(fatias)
    return fatias[int((angulo - 90 + passo / 2) % 360 // passo)]


class Menu(QWidget):
    # vêm da thread de conversão
    progresso = Signal(str, int)
    terminou = Signal(str)

    def __init__(self, avisar):
        super().__init__()
        self.andamento = Andamento(midia.cancelar)
        self.progresso.connect(self.andamento.atualizar)
        self.terminou.connect(self.andamento.hide)
        self.terminou.connect(avisar)
        self.fila = ThreadPoolExecutor(max_workers=1)  # uma conversão demorada por vez
        self.avisar, self.alvo, self.fatias = avisar, None, IMAGEM
        self.setWindowFlags(
            Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAcceptDrops(True)
        self.setFixedSize(2 * (RAIO + FOLGA), 2 * (RAIO + FOLGA))
        self.abertura = 1.0
        curva = QEasingCurve(QEasingCurve.OutBack)
        curva.setOvershoot(1.1)
        self.animacao = QVariantAnimation(self, startValue=0.0, endValue=1.0, duration=220, easingCurve=curva)
        self.animacao.valueChanged.connect(self._animar)
        self.sumir = QTimer(self, singleShot=True, timeout=self.hide)

    def _animar(self, valor):
        self.abertura = valor
        self.update()

    def mostrar(self):
        self.sumir.stop()
        self.alvo, self.fatias = None, IMAGEM
        cursor = QCursor.pos()
        g = (QApplication.screenAt(cursor) or QApplication.primaryScreen()).availableGeometry()
        tela = (g.x(), g.y(), g.x() + g.width(), g.y() + g.height())
        self.move(*posicao(cursor.x(), cursor.y(), self.width(), tela))
        if animacoes_ligadas():
            self.abertura = 0.0
            self.animacao.start()
        self.show()
        self.update()

    def paintEvent(self, _):
        tema = cores()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        centro = QRectF(self.rect()).center()
        t = self.abertura
        p.setOpacity(min(1.0, t))
        p.translate(centro)
        p.scale(0.86 + 0.14 * t, 0.86 + 0.14 * t)
        p.translate(-centro)
        p.setPen(Qt.NoPen)

        sombra = QRadialGradient(centro, RAIO + FOLGA)
        sombra.setColorAt((RAIO - 6) / (RAIO + FOLGA), QColor(0, 0, 0, 60))
        sombra.setColorAt(1, QColor(0, 0, 0, 0))
        p.setBrush(sombra)
        p.drawEllipse(centro, RAIO + FOLGA, RAIO + FOLGA)
        # véu em todo o círculo: pixel 100% transparente deixaria o arquivo cair na pasta de baixo
        veu = QColor(tema["vidro"])
        veu.setAlpha(70)
        p.setBrush(veu)
        p.drawEllipse(centro, RAIO, RAIO)

        fonte = QFont("Segoe UI Variable Text")
        fonte.setPointSize(9)
        fonte.setWeight(QFont.DemiBold)
        p.setFont(fonte)
        n = len(self.fatias)
        passo = 360 / n
        borda = QRectF(centro.x() - RAIO, centro.y() - RAIO, 2 * RAIO, 2 * RAIO)
        dentro = QRectF(centro.x() - MIOLO - 5, centro.y() - MIOLO - 5, 2 * MIOLO + 10, 2 * MIOLO + 10)
        vidro = QColor(tema["vidro"])
        vidro.setAlpha(232)
        for i, opcao in enumerate(self.fatias):
            inicio = 90 - passo / 2 + passo * i
            # respiro maior onde muda o grupo
            antes = 2.2 if GRUPOS.get(self.fatias[i - 1]) != GRUPOS.get(opcao) else 0.3
            depois = 2.2 if GRUPOS.get(self.fatias[(i + 1) % n]) != GRUPOS.get(opcao) else 0.3
            de, ate = inicio + antes, inicio + passo - depois
            forma = QPainterPath()
            forma.arcMoveTo(borda, de)
            forma.arcTo(borda, de, ate - de)
            forma.arcTo(dentro, ate, de - ate)
            forma.closeSubpath()
            escolhida = opcao == self.alvo
            contorno = QColor(tema["texto"])
            contorno.setAlpha(36)  # separa as fatias no tema escuro
            p.setPen(QPen(contorno, 1))
            p.setBrush(QColor(tema["azul"]) if escolhida else vidro)
            p.drawPath(forma)
            meio = math.radians(inicio + passo / 2)
            r = (RAIO + MIOLO) / 2
            x, y = centro.x() + r * math.cos(meio), centro.y() - r * math.sin(meio)
            p.setPen(QColor("white" if escolhida else tema["texto"]))
            p.drawText(QRectF(x - 50, y - 15, 100, 30), Qt.AlignCenter, ROTULOS.get(opcao, opcao))

    def _apontar(self, event):
        d = event.position() - QRectF(self.rect()).center()
        self.alvo = fatia(d.x(), d.y(), self.fatias)
        self.update()
        if self.alvo and event.mimeData().hasUrls():
            event.setDropAction(Qt.CopyAction)  # nunca mover o original
            event.accept()
        else:
            event.ignore()

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.setDropAction(Qt.CopyAction)  # Ctrl+Shift pediria "criar atalho"
            urls = event.mimeData().urls()
            self.fatias = opcoes_para(urls[0].toLocalFile()) if urls else IMAGEM
            self.update()
            event.accept()

    def dragMoveEvent(self, event):
        self._apontar(event)

    def dragLeaveEvent(self, _):
        self.alvo = None
        self.update()

    def dropEvent(self, event):
        self._apontar(event)
        if not event.isAccepted():
            return
        opcao = self.alvo
        arquivos = [Path(u.toLocalFile()) for u in event.mimeData().urls() if u.isLocalFile()]
        self.hide()
        if not arquivos:
            self.avisar("Só converto arquivos salvos no computador.")
            return
        # solta o Explorador antes de processar
        # shortcut: processa na thread da interface; usar QThread se lotes grandes travarem
        QTimer.singleShot(0, lambda: self.executar(arquivos, opcao))

    def _demorados(self, arquivos, opcao):
        """Roda fora da interface: vídeo e Word podem levar minutos."""
        midia.novo_lote()
        falhas, feitos = [], 0
        for i, arquivo in enumerate(arquivos):
            titulo = arquivo.name + (f" ({i + 1} de {len(arquivos)})" if len(arquivos) > 1 else "")
            try:
                midia.conferir()
                if opcao not in opcoes_para(arquivo):
                    raise ValueError(f"{opcao} não serve para este arquivo")
                if arquivo.suffix.lower() in documentos.DOCUMENTOS:
                    self.progresso.emit(titulo, -1)
                    documentos.documento_pdf(arquivo)
                else:
                    def mostrar(pct, titulo=titulo):
                        self.progresso.emit(titulo, pct)
                    mostrar(0)
                    if opcao == "COMPRIMIR":
                        midia.comprimir(arquivo, mostrar)
                    else:
                        midia.converter(arquivo, opcao.lower(), mostrar)
                feitos += 1
            except midia.Cancelado:
                falhas.append("Cancelado.")
                break
            except Exception as erro:
                falhas.append(f"{arquivo.name}: {erro}")
        self.terminou.emit("\n".join([f"{opcao}: {feitos} arquivo(s) processado(s)", *falhas]))

    def _juntar(self, imagens):
        midia.novo_lote()

        def passo(i, origem):
            midia.conferir()
            self.progresso.emit(f"{origem.name} ({i + 1} de {len(imagens)})", 100 * i // len(imagens))
        try:
            paginas, falhas = ferramentas.juntar(imagens, passo)
            texto = "\n".join([f"PDF: {paginas} imagem(ns) em um só arquivo" if paginas else "PDF não criado", *falhas])
        except midia.Cancelado:
            texto = "PDF: cancelado."
        except Exception as erro:
            texto = f"PDF não criado: {erro}"
        self.terminou.emit(texto)

    def encerrar(self):
        self.fila.shutdown(wait=False, cancel_futures=True)
        midia.cancelar(saindo=True)

    def executar(self, arquivos, opcao):
        demorados = [a for a in arquivos if a.suffix.lower() in midia.VIDEOS + midia.AUDIOS + documentos.DOCUMENTOS]
        if demorados:
            self.fila.submit(self._demorados, demorados, opcao)
        arquivos = [a for a in arquivos if a not in demorados]
        if opcao == "PDF":
            imagens = [a for a in arquivos if opcoes_para(a) is IMAGEM]
            if len(imagens) > 1:
                self.fila.submit(self._juntar, imagens)
                arquivos = [a for a in arquivos if a not in imagens]
        if not arquivos:
            return
        if opcao == "TAMANHO":
            largura, ok = QInputDialog.getInt(
                None, "Redimensionar", "Nova largura em pixels (a altura acompanha):", 1280, 1, 20000,
                flags=Qt.WindowStaysOnTopHint)
            if not ok:
                return
        falhas, feitos = [], 0
        for arquivo in arquivos:
            try:
                if opcao not in opcoes_para(arquivo):  # seleção misturada: o menu segue o 1º arquivo
                    raise ValueError(f"{opcao} não serve para este arquivo")
                if opcao == "CORTAR":
                    caixa = pedir_recorte(ferramentas.abrir(arquivo)[0], arquivo.name)
                    if not caixa:
                        continue
                    ferramentas.recortar(arquivo, caixa)
                elif opcao == "EDITAR":
                    if not ferramentas.editar(arquivo, lambda img: pedir_edicao(img, arquivo.name)):
                        continue
                elif opcao == "TAMANHO":
                    ferramentas.redimensionar(arquivo, largura)
                elif opcao == "COMPRIMIR":
                    ferramentas.comprimir(arquivo)
                elif opcao == "METADADOS":
                    if not pedir_limpeza(ferramentas.metadados(arquivo), arquivo.name):
                        continue
                    ferramentas.limpar(arquivo)
                elif arquivo.suffix.lower() == ".pdf":
                    if opcao == "TXT":
                        documentos.pdf_texto(arquivo)
                    elif opcao == "DOCX":
                        documentos.pdf_docx(arquivo)
                    else:
                        documentos.pdf_imagens(arquivo, opcao.lower())
                else:
                    ferramentas.convert(arquivo, opcao.lower())
                feitos += 1
            except Exception as erro:  # um arquivo ruim não interrompe os outros
                falhas.append(f"{arquivo.name}: {erro}")
        if feitos or falhas:
            self.avisar("\n".join([f"{opcao}: {feitos} arquivo(s) processado(s)", *falhas]))


def icone():
    imagem = QPixmap(64, 64)
    imagem.fill(Qt.transparent)
    p = QPainter(imagem)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QPen(QColor(cores()["azul"]), 14))
    p.drawEllipse(QPoint(32, 32), 23, 23)
    p.end()
    return QIcon(imagem)


def main():
    # duas cópias abertas mostrariam dois menus um sobre o outro
    mutex = ctypes.windll.kernel32.CreateMutexW(None, False, "Solta-instancia-unica")
    if ctypes.windll.kernel32.GetLastError() == 183:  # já existe
        print("O Solta já está aberto (veja a bandeja).")
        return
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    aplicar(app)

    bandeja = QSystemTrayIcon(icone())
    opcoes = QMenu()
    opcoes.addAction("Sair", app.quit)
    bandeja.setContextMenu(opcoes)
    bandeja.setToolTip("Solta: arraste segurando Ctrl+Shift")
    bandeja.show()

    janela, gesto = Menu(lambda texto: bandeja.showMessage("Solta", texto)), Gesto()
    # com os botões trocados (canhotos), o botão principal físico é o direito
    principal = 0x02 if ctypes.windll.user32.GetSystemMetrics(23) else 0x01

    app.aboutToQuit.connect(janela.encerrar)

    def tique():
        pos = QCursor.pos()
        atalho = apertada(0x11) and apertada(0x10)  # Ctrl e Shift
        acao = gesto.tique(apertada(principal), atalho, (pos.x(), pos.y()))
        if acao == "mostrar" and not app.activeModalWidget():  # com tela aberta o menu não responderia
            janela.mostrar()
        elif acao == "esconder":
            janela.sumir.start(300)  # dá tempo de o drop chegar

    relogio = QTimer(timeout=tique)
    relogio.start(30)
    app.exec()


def check():
    for fatias in (IMAGEM, PDF, VIDEO, AUDIO, ("PDF",)):
        for i, nome in enumerate(fatias):
            a = math.radians(90 + 360 / len(fatias) * i)
            assert fatia(100 * math.cos(a), -100 * math.sin(a), fatias) == nome
    assert opcoes_para("a.PDF") == PDF and opcoes_para("a.docx") == ("PDF",) and opcoes_para("a.png") == IMAGEM
    assert fatia(0, 0) is None
    tela = (0, 0, 1000, 800)
    assert posicao(500, 400, 300, tela) == (350, 250)
    assert posicao(0, 0, 300, tela) == (0, 0)
    assert posicao(999, 799, 300, tela) == (700, 500)
    assert fatia(0, -300) is None
    assert selecao(0, 0, 100, 50, None, 200, 200) == (0, 0, 100, 50)
    assert selecao(100, 100, 50, 60, 1, 200, 200) == (50, 50, 100, 100)
    assert selecao(0, 0, 500, 500, 2, 200, 200) == (0, 0, 200, 100)
    print("ok")


if __name__ == "__main__":
    check() if "--check" in sys.argv else main()
