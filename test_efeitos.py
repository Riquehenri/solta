import unittest

from PIL import Image

from efeitos import FUNDOS, ajustar, anotar, fundo


class TesteEfeitos(unittest.TestCase):
    def setUp(self):
        self.img = Image.new("RGBA", (100, 80), (100, 100, 100, 255))

    def test_ajuste_muda_brilho_e_mantem_alfa(self):
        self.img.putpixel((0, 0), (100, 100, 100, 0))
        saida = ajustar(self.img, brilho=150)
        self.assertEqual(saida.getpixel((5, 5)), (150, 150, 150, 255))
        self.assertEqual(saida.getpixel((0, 0))[3], 0)

    def test_cada_anotacao_desenha_sem_alterar_a_origem(self):
        for tipo in ("Retângulo", "Seta", "Traço livre", "Texto"):
            saida = anotar(self.img, [(tipo, "#ff0000", [(10, 10), (60, 60)], "Olá")])
            self.assertNotEqual(saida.tobytes(), self.img.tobytes(), tipo)
        self.assertEqual(self.img.getpixel((10, 10)), (100, 100, 100, 255))

    def test_fundo_aumenta_pela_margem(self):
        self.assertEqual(fundo(self.img, "Branco", margem=10, sombra=False).size, (116, 96))
        self.assertIs(fundo(self.img, "Nenhum"), self.img)
        for nome in FUNDOS:
            fundo(self.img, nome)


if __name__ == "__main__":
    unittest.main()
