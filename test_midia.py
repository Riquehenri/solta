import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from PIL import Image
from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtPdf import QPdfDocument
from PySide6.QtWidgets import QApplication

import midia
import solta

app = QApplication.instance() or QApplication([])


def gerar(destino, *entradas):
    args = [a for e in entradas for a in ("-f", "lavfi", "-i", e)]
    subprocess.run(["ffmpeg", "-loglevel", "error", *args, "-t", "1", str(destino)], check=True)
    return destino


@unittest.skipUnless(shutil.which("ffmpeg"), "sem FFmpeg")
class TesteMidia(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.pasta = Path(temp.name)
        self.video = gerar(self.pasta / "vídeo teste.mov", "testsrc=size=321x241", "sine")
        self.audio = gerar(self.pasta / "som.wav", "sine")

    def test_cada_formato(self):
        for origem, opcoes in ((self.video, solta.VIDEO), (self.audio, solta.AUDIO)):
            for opcao in opcoes:
                if opcao != "COMPRIMIR":
                    self.assertGreater(midia.converter(origem, opcao.lower()).stat().st_size, 0, opcao)

    def test_comprimir_reduz(self):
        self.assertLess(midia.comprimir(self.audio).stat().st_size, self.audio.stat().st_size)

    def test_arquivo_falso_nao_deixa_sobra(self):
        ruim = self.pasta / "ruim.mp4"
        ruim.write_text("oi")
        antes = len(list(self.pasta.iterdir()))
        with self.assertRaises(ValueError):
            midia.converter(ruim, "mp3")
        self.assertEqual(len(list(self.pasta.iterdir())), antes)

    def _executar(self, arquivos, opcao, ao_progredir=lambda t, p: None):
        """Roda pelo menu até o aviso final; devolve (aviso, progresso visto)."""
        avisos, visto, espera = [], [], QEventLoop()
        menu = solta.Menu(lambda texto: (avisos.append(texto), espera.quit()))
        menu.progresso.connect(lambda t, p: (visto.append((t, p)), ao_progredir(t, p)))
        menu.executar(arquivos, opcao)
        self.assertEqual(avisos, [])  # voltou antes de terminar
        QTimer.singleShot(30000, espera.quit)
        espera.exec()
        self.assertFalse(menu.andamento.isVisible())
        return avisos[0], visto

    def test_menu_converte_em_segundo_plano(self):
        aviso, visto = self._executar([self.audio, self.video], "MP3")
        self.assertIn("2 arquivo", aviso)
        self.assertTrue((self.pasta / "som.mp3").exists())
        self.assertEqual(visto[0], ("som.wav (1 de 2)", 0))
        self.assertGreater(max(p for _, p in visto), 50)

    def test_cancelar_para_o_lote_e_nao_deixa_sobra(self):
        longo = self.pasta / "longo.mp4"
        subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=size=1280x720:rate=30",
                        "-t", "20", "-preset", "ultrafast", str(longo)], check=True)
        antes = sorted(self.pasta.iterdir())
        aviso, _ = self._executar([longo, self.video], "WEBM", lambda t, p: midia.cancelar())
        self.assertIn("Cancelado", aviso)
        self.assertEqual(sorted(self.pasta.iterdir()), antes)
        self.assertIn("1 arquivo", self._executar([self.audio], "MP3")[0])  # o próximo pedido funciona

    def test_sair_impede_novos_lotes(self):
        self.addCleanup(setattr, midia, "_saindo", False)
        midia.cancelar(saindo=True)
        midia.novo_lote()
        antes = sorted(self.pasta.iterdir())
        with self.assertRaises(midia.Cancelado):
            midia.converter(self.audio, "mp3")
        self.assertEqual(sorted(self.pasta.iterdir()), antes)

    def test_varias_imagens_viram_um_pdf(self):
        fotos = []
        for n, largura in ((10, 100), (2, 20), (1, 10)):
            fotos.append(self.pasta / f"foto{n}.png")
            Image.new("RGBA", (largura, 50), (255, 0, 0, 128)).save(fotos[-1])
        ruim = self.pasta / "foto3.png"
        ruim.write_text("oi")
        aviso, _ = self._executar([*fotos, ruim], "PDF")
        self.assertIn("3 imagem(ns) em um só arquivo", aviso)
        self.assertIn("foto3.png", aviso)
        saidas = list(self.pasta.glob("*.pdf"))
        self.assertEqual([s.name for s in saidas], ["foto1 (4 imagens).pdf"])
        pdf = QPdfDocument()
        pdf.load(str(saidas[0]))
        self.assertEqual([round(pdf.pagePointSize(n).width()) for n in range(pdf.pageCount())], [10, 20, 100])
        pdf.close()

    def test_so_imagens_ruins_nao_deixam_pdf(self):
        ruins = [self.pasta / "a.png", self.pasta / "b.png"]
        for r in ruins:
            r.write_text("oi")
        self.assertIn("não criado", self._executar(ruins, "PDF")[0])
        self.assertEqual(list(self.pasta.glob("*.pdf")), [])


if __name__ == "__main__":
    unittest.main()
