import tempfile
import unittest
from pathlib import Path

from PIL import Image

from converter import comprimir, convert, limpar, metadados, recortar, redimensionar


class TesteConversao(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.pasta = Path(temp.name)
        self.foto = self.pasta / "foto.png"
        Image.new("RGBA", (4, 4), (0, 0, 0, 0)).save(self.foto)

    def test_jpg_ganha_fundo_branco(self):
        with Image.open(convert(self.foto, "jpg")) as img:
            self.assertEqual(img.getpixel((0, 0)), (255, 255, 255))

    def test_nao_sobrescreve(self):
        original = self.foto.read_bytes()
        self.assertEqual(convert(self.foto, "png").name, "foto (1).png")
        self.assertEqual(convert(self.foto, "png").name, "foto (2).png")
        self.assertEqual(self.foto.read_bytes(), original)

    def test_webp(self):
        with Image.open(convert(self.foto, "webp")) as img:
            self.assertEqual(img.format, "WEBP")

    def test_nao_imagem_falha_sem_criar_nada(self):
        texto = self.pasta / "nota.jpg"
        texto.write_text("oi")
        with self.assertRaises(OSError):
            convert(texto, "png")
        self.assertEqual(len(list(self.pasta.iterdir())), 2)

    def test_recortar_e_redimensionar(self):
        with Image.open(recortar(self.foto, (0, 0, 2, 3))) as img:
            self.assertEqual(img.size, (2, 3))
        with Image.open(redimensionar(self.foto, 2)) as img:
            self.assertEqual(img.size, (2, 2))

    def test_limpar_remove_metadados(self):
        foto = self.pasta / "camera.jpg"
        exif = Image.Exif()
        exif[0x010F] = "Marca"
        Image.new("RGB", (4, 4)).save(foto, exif=exif)
        self.assertIn("Make: Marca", metadados(foto))
        self.assertEqual(metadados(limpar(foto)), [])

    def test_comprimir_nunca_entrega_maior(self):
        grande = self.pasta / "grande.jpg"
        Image.effect_noise((200, 200), 60).save(grande, quality=100)
        self.assertLess(comprimir(grande).stat().st_size, grande.stat().st_size)
        antes = len(list(self.pasta.iterdir()))
        with self.assertRaises(ValueError):
            comprimir(self.foto)
        self.assertEqual(len(list(self.pasta.iterdir())), antes)


if __name__ == "__main__":
    unittest.main()
