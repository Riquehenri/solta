"""PDF e documentos. PDF é lido pelo Qt e vira DOCX pelo pdf2docx; documentos viram PDF pelo Word."""
import os
import subprocess
from io import BytesIO
from pathlib import Path

from PIL import Image
from PySide6.QtCore import QBuffer, QSize
from PySide6.QtPdf import QPdfDocument

from converter import reservar, salvar

DOCUMENTOS = (".docx", ".doc", ".odt", ".rtf")
DPI = 150

# Os caminhos vão por variável de ambiente: nome de arquivo nunca vira código.
# AutomationSecurity 3 desliga macros; a senha 'x' faz arquivo protegido falhar em vez de perguntar.
WORD = """
$ErrorActionPreference = 'Stop'
$w = New-Object -ComObject Word.Application
try {
    $w.Visible = $false; $w.DisplayAlerts = 0; $w.AutomationSecurity = 3
    $d = $w.Documents.Open($env:SOLTA_DE, $false, $true, $false, 'x')
    $d.SaveAs2($env:SOLTA_PARA, 17)
    $d.Close([ref]0)
} finally { $w.Quit([ref]0) }
"""


def _abrir_pdf(origem: Path) -> QPdfDocument:
    pdf = QPdfDocument()
    erro = pdf.load(str(origem))
    if erro != QPdfDocument.Error.None_:
        protegido = erro == QPdfDocument.Error.IncorrectPassword
        raise ValueError("PDF protegido por senha" if protegido else "não consegui ler o PDF")
    return pdf


def _textos(pdf):
    return [pdf.getAllText(n).text() for n in range(pdf.pageCount())]


def pdf_imagens(origem: Path, formato: str) -> list[Path]:
    """Uma imagem por página."""
    pdf = _abrir_pdf(origem)
    saidas = []
    for n in range(pdf.pageCount()):
        pontos = pdf.pagePointSize(n)
        # limita o tamanho: página gigante não pode esgotar a memória
        escala = min(DPI / 72, 5000 / max(pontos.width(), pontos.height()))
        pagina = pdf.render(n, QSize(round(pontos.width() * escala), round(pontos.height() * escala)))
        buffer = QBuffer()
        buffer.open(QBuffer.ReadWrite)
        pagina.save(buffer, "PNG")
        img = Image.open(BytesIO(bytes(buffer.data()))).convert("RGBA")
        img = Image.alpha_composite(Image.new("RGBA", img.size, "white"), img).convert("RGB")
        sufixo = f" página {n + 1}" if pdf.pageCount() > 1 else ""
        saidas.append(salvar(img, origem, formato, sufixo))
    return saidas


def pdf_texto(origem: Path) -> Path:
    pdf = _abrir_pdf(origem)
    texto = "\n\n".join(_textos(pdf))
    if not texto.strip():
        raise ValueError("o PDF não tem texto (parece digitalizado)")
    destino = reservar(origem, "txt")
    destino.write_text(texto.replace("\r\n", "\n"), encoding="utf-8")
    return destino


def pdf_docx(origem: Path) -> Path:
    """O layout é aproximado: tabelas e colunas podem mudar."""
    from pdf2docx import Converter  # pesado: só carrega quando usado

    if not any(t.strip() for t in _textos(_abrir_pdf(origem))):
        raise ValueError("o PDF não tem texto (parece digitalizado)")
    destino = reservar(origem, "docx")
    try:
        conversor = Converter(str(origem))
        try:
            conversor.convert(str(destino), ignore_page_error=False)  # sem isso, some página calada
        finally:
            conversor.close()
    except Exception:
        destino.unlink(missing_ok=True)
        raise
    return destino


def _word_pdf(origem: Path) -> Path:
    destino = reservar(origem, "pdf")
    ambiente = {**os.environ, "SOLTA_DE": str(origem.resolve()), "SOLTA_PARA": str(destino.resolve())}
    try:
        subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", WORD], env=ambiente,
                       check=True, capture_output=True, timeout=180, creationflags=subprocess.CREATE_NO_WINDOW)
        if not destino.stat().st_size:
            raise ValueError("o Word não gerou o arquivo")
    except Exception as erro:
        destino.unlink(missing_ok=True)
        raise ValueError("o Word não conseguiu converter (protegido, danificado ou demorou demais)") from erro
    return destino


def documento_pdf(origem: Path) -> Path:
    if origem.suffix.lower() not in DOCUMENTOS:
        raise ValueError("não é um documento que eu converto")
    return _word_pdf(origem)
