import tempfile
import unittest
import zipfile
from pathlib import Path

from PIL import Image
from PySide6.QtGui import QPainter, QPdfWriter
from PySide6.QtWidgets import QApplication

from converter import convert
from documentos import documento_pdf, pdf_docx, pdf_imagens, pdf_texto

app = QApplication.instance() or QApplication([])


class TesteDocumentos(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.pasta = Path(temp.name)
        self.pdf = self.pasta / "doc.pdf"
        escritor = QPdfWriter(str(self.pdf))
        p = QPainter(escritor)
        p.drawText(500, 500, "primeira")
        escritor.newPage()
        p.drawText(500, 500, "segunda")
        p.end()

    def test_uma_imagem_por_pagina(self):
        saidas = pdf_imagens(self.pdf, "png")
        self.assertEqual([s.name for s in saidas], ["doc página 1.png", "doc página 2.png"])
        with Image.open(saidas[0]) as img:
            self.assertEqual(img.getpixel((0, 0)), (255, 255, 255))

    def test_texto(self):
        texto = pdf_texto(self.pdf).read_text(encoding="utf-8")
        self.assertIn("primeira", texto)
        self.assertIn("segunda", texto)

    def test_docx(self):
        with zipfile.ZipFile(pdf_docx(self.pdf)) as z:
            corpo = z.read("word/document.xml").decode("utf-8")
        self.assertIn("primeira", corpo)
        self.assertIn("segunda", corpo)

    def test_imagem_vira_pdf(self):
        foto = self.pasta / "foto.png"
        Image.new("RGBA", (10, 10)).save(foto)
        self.assertTrue(convert(foto, "pdf").read_bytes().startswith(b"%PDF"))

    def test_entradas_invalidas_nao_criam_nada(self):
        ruim = self.pasta / "ruim.pdf"
        ruim.write_text("oi")
        antes = len(list(self.pasta.iterdir()))
        for acao in (lambda: pdf_texto(ruim), lambda: documento_pdf(ruim)):
            with self.assertRaises(ValueError):
                acao()
        self.assertEqual(len(list(self.pasta.iterdir())), antes)


if __name__ == "__main__":
    unittest.main()
