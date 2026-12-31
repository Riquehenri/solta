"""Cores e estilo do Solta, no claro e no escuro."""
import ctypes
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

CLARO = {"azul": "#0071e3", "fundo": "#f5f5f7", "cartao": "#ffffff", "texto": "#1d1d1f", "linha": "#d2d2d7",
         "vidro": "#ffffff"}
ESCURO = {"azul": "#0a84ff", "fundo": "#1c1c1e", "cartao": "#2c2c2e", "texto": "#f5f5f7", "linha": "#48484a",
          "vidro": "#2c2c2e"}

QSS = """
* {{ font-family: "Segoe UI Variable Text", "Segoe UI"; font-size: 10pt; color: {texto}; }}
QDialog {{ background: {fundo}; }}
QPushButton {{ background: {cartao}; border: 1px solid {linha}; border-radius: 8px; padding: 6px 18px; }}
QPushButton:focus {{ border: 2px solid {azul}; padding: 5px 17px; }}
QPushButton:pressed {{ background: {linha}; }}
QPushButton#principal, QPushButton:default {{ background: {azul}; border-color: {azul}; color: white; }}
QPushButton#principal:focus, QPushButton:default:focus {{ border-color: {texto}; }}
QLineEdit, QSpinBox, QComboBox, QPlainTextEdit {{
    background: {cartao}; border: 1px solid {linha}; border-radius: 8px; padding: 5px 8px;
    selection-background-color: {azul}; selection-color: white; }}
QLineEdit:focus, QSpinBox:focus, QComboBox:focus {{ border: 1px solid {azul}; }}
QComboBox QAbstractItemView {{ background: {cartao}; selection-background-color: {azul}; selection-color: white; }}
QTabWidget::pane {{ background: {cartao}; border: 1px solid {linha}; border-radius: 12px; }}
QTabWidget::tab-bar {{ alignment: center; }}
QTabBar::tab {{ padding: 5px 22px; margin: 0 2px 8px 2px; border-radius: 8px; }}
QTabBar::tab:selected {{ background: {azul}; color: white; }}
QTabWidget QWidget#qt_tabwidget_stackedwidget > QWidget {{ background: transparent; }}
QComboBox::drop-down {{ border: none; width: 26px; }}
QComboBox::down-arrow {{ image: url("{seta}"); width: 12px; height: 8px; }}
QProgressBar {{ min-height: 6px; max-height: 6px; border: none; border-radius: 3px; background: {linha}; }}
QProgressBar::chunk {{ border-radius: 3px; background: {azul}; }}
QSlider {{ min-height: 24px; }}
QSlider::groove:horizontal {{ height: 4px; border-radius: 2px; background: {linha}; }}
QSlider::sub-page:horizontal {{ background: {azul}; border-radius: 2px; }}
QSlider::handle:horizontal {{
    width: 18px; margin: -8px 0; border-radius: 9px; background: white; border: 1px solid #b0b0b5; }}
QSlider::handle:horizontal:focus {{ border: 2px solid {azul}; }}
"""


SETA = (Path(__file__).parent / "seta.svg").as_posix()


def cores():
    escuro = QApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark
    return ESCURO if escuro else CLARO


def animacoes_ligadas():
    """Respeita a opção 'Efeitos de animação' do Windows."""
    ligado = ctypes.c_int(1)
    ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(ligado), 0)
    return bool(ligado.value)


def aplicar(app):
    def pintar(*_):
        app.setStyleSheet(QSS.format(seta=SETA, **cores()))

    app.setStyle("Fusion")
    pintar()
    app.styleHints().colorSchemeChanged.connect(pintar)
