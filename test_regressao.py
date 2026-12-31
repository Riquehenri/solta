"""Falhas achadas na revisão."""
import tempfile
import unittest
from pathlib import Path

from PIL import Image
from PySide6.QtWidgets import QApplication

import solta
from converter import convert, metadados

app = QApplication.instance() or QApplication([])


class TesteRegressao(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.pasta = Path(temp.name)

    def test_opcao_errada_para_o_tipo_nao_cria_arquivo(self):
        foto = self.pasta / "f.png"
        Image.new("RGB", (4, 4)).save(foto)
        avisos = []
        menu = solta.Menu(avisos.append)
        for opcao in ("TXT", "DOCX"):
            menu.executar([foto], opcao)
        self.assertEqual(list(self.pasta.iterdir()), [foto])
        self.assertIn("não serve", avisos[0])

    def test_png_16_bits_nao_sai_branco(self):
        foto = self.pasta / "f.png"
        Image.new("I;16", (4, 4), 30000).save(foto)
        with Image.open(convert(foto, "jpg")) as img:
            self.assertAlmostEqual(img.getpixel((0, 0)), 117, delta=2)

    def test_xmp_aparece_nos_metadados(self):
        foto = self.pasta / "f.jpg"
        Image.new("RGB", (4, 4)).save(foto, xmp=b"<x:xmpmeta/>")
        self.assertTrue(any(l.startswith("XMP") for l in metadados(foto)))


if __name__ == "__main__":
    unittest.main()
