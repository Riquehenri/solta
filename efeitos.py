"""Ajustes, anotações e fundo. Medidas relativas à imagem, para a prévia sair igual ao arquivo."""
import math

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont

FUNDOS = {  # nome: (cor de cima, cor de baixo)
    "Nenhum": None,
    # lisos
    "Branco": ("#ffffff", "#ffffff"),
    "Grafite": ("#4a4e55", "#141517"),
    # degradês
    "Pôr do sol": ("#ff7a45", "#8b3fd1"),
    "Oceano": ("#2bc0e4", "#1f3c88"),
    "Lima": ("#d4fc79", "#3a9d5d"),
}


def ajustar(img, brilho=100, contraste=100, saturacao=100):
    """100 = sem mudança. A transparência é preservada."""
    img = img.convert("RGBA")
    alfa = img.getchannel("A")
    cor = img.convert("RGB")
    for classe, valor in ((ImageEnhance.Brightness, brilho), (ImageEnhance.Contrast, contraste),
                          (ImageEnhance.Color, saturacao)):
        if valor != 100:
            cor = classe(cor).enhance(valor / 100)
    cor.putalpha(alfa)
    return cor


def anotar(img, marcas, escala=1.0):
    """marcas: (tipo, cor, pontos em pixels do original, texto)."""
    img = img.copy()
    desenho = ImageDraw.Draw(img)
    lado = min(img.size)
    traco = max(2, round(lado * 0.008))
    for tipo, cor, pontos, texto in marcas:
        pts = [(x * escala, y * escala) for x, y in pontos]
        (x0, y0), (x1, y1) = pts[0], pts[-1]
        if tipo == "Retângulo":
            desenho.rectangle((min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)), outline=cor, width=traco)
        elif tipo == "Seta":
            angulo = math.atan2(y1 - y0, x1 - x0)
            ponta = traco * 5
            asas = [(x1 - ponta * math.cos(angulo + d), y1 - ponta * math.sin(angulo + d)) for d in (0.45, -0.45)]
            base = (x1 - ponta * 0.8 * math.cos(angulo), y1 - ponta * 0.8 * math.sin(angulo))
            desenho.line((x0, y0, *base), fill=cor, width=traco)
            desenho.polygon([(x1, y1), *asas], fill=cor)
        elif tipo == "Traço livre":
            desenho.line(pts, fill=cor, width=traco, joint="curve")
        elif tipo == "Texto":
            try:
                fonte = ImageFont.truetype("segoeuib.ttf", max(10, round(lado * 0.06)))
            except OSError:
                fonte = ImageFont.load_default(max(10, round(lado * 0.06)))
            desenho.text((x0, y0), texto, fill=cor, font=fonte)
    return img


def margem_de(img, margem):
    return round(min(img.size) * margem / 100)


def fundo(img, nome, margem=8, canto=4, sombra=True):
    """Põe a imagem sobre um fundo; margem e canto em % do menor lado."""
    if not FUNDOS[nome]:
        return img
    img = img.convert("RGBA")
    borda = margem_de(img, margem)
    tamanho = img.width + 2 * borda, img.height + 2 * borda
    cima, baixo = (Image.new("RGBA", tamanho, c) for c in FUNDOS[nome])
    degrade = Image.linear_gradient("L").resize(tamanho)
    tela = Image.composite(baixo, cima, degrade)

    mascara = Image.new("L", img.size, 0)
    raio = round(min(img.size) * canto / 100)
    ImageDraw.Draw(mascara).rounded_rectangle((0, 0, img.width - 1, img.height - 1), raio, fill=255)
    mascara = ImageChops.multiply(mascara, img.getchannel("A"))
    if sombra:
        desfoque = max(1, min(img.size) * 0.025)
        area = Image.new("L", tamanho, 0)
        area.paste(mascara.point(lambda v: v * 45 // 100), (borda, borda + round(desfoque)))
        tela.paste((0, 0, 0, 255), (0, 0), area.filter(ImageFilter.GaussianBlur(desfoque)))
    tela.paste(img, (borda, borda), mascara)
    return tela
