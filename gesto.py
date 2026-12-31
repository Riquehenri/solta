"""Gesto do Solta: segurar Ctrl+Shift durante um arraste."""
import ctypes

DISTANCIA = 20  # pixels até o clique virar arraste


class Gesto:
    """Recebe o estado do mouse a cada tique e diz quando mostrar ou esconder."""

    def __init__(self):
        self.origem = None
        self.aberto = False

    def tique(self, botao, atalho, pos):
        if not botao:
            estava_aberto = self.aberto
            self.origem, self.aberto = None, False
            return "esconder" if estava_aberto else None
        if self.origem is None:
            self.origem = pos
        andou = abs(pos[0] - self.origem[0]) + abs(pos[1] - self.origem[1])
        if not self.aberto and atalho and andou >= DISTANCIA:
            self.aberto = True
            return "mostrar"
        return None


def apertada(tecla):
    return bool(ctypes.windll.user32.GetAsyncKeyState(tecla) & 0x8000)


def check():
    g = Gesto()
    assert g.tique(True, True, (0, 0)) is None  # só clicou
    assert g.tique(True, False, (50, 0)) is None  # arraste sem o atalho
    assert g.tique(True, True, (50, 0)) == "mostrar"
    assert g.tique(True, True, (90, 0)) is None  # abre uma vez por arraste
    assert g.tique(False, True, (90, 0)) == "esconder"
    assert g.tique(False, True, (500, 0)) is None  # sem botão, nada
    print("ok")


if __name__ == "__main__":
    check()
