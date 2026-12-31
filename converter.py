"""Operações em JPG, PNG e WEBP. Nunca sobrescrevem nem alteram o original."""
import re
from itertools import count
from pathlib import Path

from PIL import ExifTags, Image, ImageOps

FORMATOS = {"jpg": "JPEG", "png": "PNG", "webp": "WEBP"}


def abrir(origem: Path):
    """Devolve (imagem já na orientação certa, extensão pelo conteúdo)."""
    with Image.open(origem) as aberta:
        formato = next((e for e, nome in FORMATOS.items() if nome == aberta.format), None)
        if not formato:
            raise ValueError("só aceito JPG, PNG e WEBP")
        # shortcut: animações viram só o primeiro quadro; tratar se alguém precisar
        img = ImageOps.exif_transpose(aberta)  # foto de celular não sai deitada
    if img.mode == "P" or "transparency" in img.info:
        img = img.convert("RGBA")
    elif img.mode == "CMYK":
        img = img.convert("RGB")
        img.info.pop("icc_profile", None)  # perfil CMYK em imagem RGB distorce as cores
    elif img.mode.startswith("I"):  # PNG de 16 bits: sem reduzir, sai quase todo branco
        img = img.convert("I").point(lambda v: v / 256).convert("L")
    return img, formato


def reservar(origem: Path, extensao: str, sufixo="") -> Path:
    """Cria vazio um arquivo novo ao lado do original, sem nunca pegar um que já existe."""
    nome = origem.stem + sufixo
    for n in count():
        destino = origem.with_name(f"{nome}{f' ({n})' if n else ''}.{extensao}")
        try:
            destino.open("xb").close()  # "x" falha se já existir
            return destino
        except FileExistsError:
            continue


def _sem_transparencia(img):
    if img.mode in ("RGBA", "LA"):
        img = img.convert("RGBA")
        img = Image.alpha_composite(Image.new("RGBA", img.size, "white"), img)
    return img if img.mode == "L" else img.convert("RGB")


def salvar(img, origem: Path, formato: str, sufixo="", qualidade=92) -> Path:
    if formato in ("jpg", "pdf"):
        img = _sem_transparencia(img)

    destino = reservar(origem, formato, sufixo)
    try:
        with destino.open("wb") as arquivo:
            img.save(arquivo, FORMATOS.get(formato, "PDF"), quality=qualidade, optimize=True)
    except Exception:
        destino.unlink()  # não deixa arquivo pela metade
        raise
    return destino


def convert(origem: Path, formato: str) -> Path:
    img, _ = abrir(origem)
    return salvar(img, origem, formato)


def ordem_natural(origem: Path):
    """foto2 vem antes de foto10."""
    return [(0, int(t), "") if t.isdecimal() else (1, 0, t) for t in re.split(r"(\d+)", origem.name.lower())]


def juntar(origens: list[Path], passo=lambda i, origem: None):
    """Um PDF com uma imagem por página, por ordem de nome. Devolve (páginas, falhas)."""
    origens = sorted(origens, key=ordem_natural)
    destino = reservar(origens[0], "pdf", f" ({len(origens)} imagens)")
    paginas, falhas = 0, []
    try:
        for i, origem in enumerate(origens):
            passo(i, origem)
            try:
                img = _sem_transparencia(abrir(origem)[0])
            except Exception as erro:  # uma imagem ruim não derruba as outras
                falhas.append(f"{origem.name}: {erro}")
                continue
            # página a página: abrir todas de uma vez poderia esgotar a memória
            img.save(destino, "PDF", append=paginas > 0, quality=92)
            paginas += 1
    except BaseException:
        destino.unlink(missing_ok=True)
        raise
    if not paginas:
        destino.unlink()
    return paginas, falhas


def recortar(origem: Path, caixa) -> Path:
    img, formato = abrir(origem)
    return salvar(img.crop(caixa), origem, formato, " recortada")


def editar(origem: Path, pedir) -> Path | None:
    """pedir(imagem) devolve a imagem editada, ou None para não salvar."""
    img, formato = abrir(origem)
    nova = pedir(img)
    return None if nova is None else salvar(nova, origem, formato, " editada")


def redimensionar(origem: Path, largura: int) -> Path:
    img, formato = abrir(origem)
    altura = max(1, round(img.height * largura / img.width))
    return salvar(img.resize((largura, altura), Image.LANCZOS), origem, formato, f" {largura}px")


def comprimir(origem: Path) -> Path:
    img, formato = abrir(origem)
    if formato == "png" and img.mode in ("RGB", "RGBA"):
        img = img.quantize(256)  # perde um pouco de cor, reduz bastante
    destino = salvar(img, origem, formato, " comprimida", qualidade=70)
    if destino.stat().st_size >= origem.stat().st_size:
        destino.unlink()
        raise ValueError("já está comprimida; não ficaria menor")
    return destino


def metadados(origem: Path) -> list[str]:
    with Image.open(origem) as img:
        exif = img.getexif()
        itens = dict(exif)
        itens.update(exif.get_ifd(0x8769))  # data, câmera, exposição
        gps = exif.get_ifd(0x8825)
        linhas = [f"{ExifTags.TAGS.get(k, k)}: {str(v)[:80]}" for k, v in itens.items() if k not in (0x8769, 0x8825)]
        linhas += [f"GPS {ExifTags.GPSTAGS.get(k, k)}: {v}" for k, v in gps.items()]
        if img.info.get("xmp") or img.info.get("XML:com.adobe.xmp"):
            linhas.append("XMP: presente (pode conter autor e localização)")
        linhas += [f"Texto {k}: {v[:80]}" for k, v in getattr(img, "text", {}).items()]
    return linhas


def limpar(origem: Path) -> Path:
    img, formato = abrir(origem)
    img.info = {k: v for k, v in img.info.items() if k == "icc_profile"}  # mantém só as cores
    return salvar(img, origem, formato, " sem dados")
