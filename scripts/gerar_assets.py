"""Gera assets/icone.ico e assets/splash.png (o repositório guarda só código).

Uso: python scripts/gerar_assets.py   (precisa do Pillow: pip install pillow)
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

RAIZ = Path(__file__).resolve().parent.parent
ASSETS = RAIZ / "assets"
FUNDO = "#1E2533"
CORES_NIVEL = ["#F6A5A5", "#FCD38A", "#97DDAF", "#8FC1F5"]


def icone(tamanho: int = 256) -> Image.Image:
    img = Image.new("RGBA", (tamanho, tamanho), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    k = tamanho / 256
    d.rounded_rectangle((8 * k, 8 * k, tamanho - 8 * k, tamanho - 8 * k), radius=52 * k, fill=FUNDO)
    larg, esp, x0, base = 38 * k, 14 * k, 46 * k, 206 * k
    for i, (cor, h) in enumerate(zip(CORES_NIVEL, (70, 105, 140, 175))):
        x = x0 + i * (larg + esp)
        d.rounded_rectangle((x, base - h * k, x + larg, base), radius=9 * k, fill=cor)
    return img


def fonte(nomes: list[str], tamanho: int):
    for n in nomes:
        try:
            return ImageFont.truetype(n, tamanho)
        except OSError:
            continue
    return ImageFont.load_default()


def splash() -> Image.Image:
    img = Image.new("RGB", (420, 220), FUNDO)
    ic = icone(100)
    img.paste(ic, (36, 60), ic)
    d = ImageDraw.Draw(img)
    grande = fonte(["segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf"], 38)
    pequena = fonte(["segoeui.ttf", "arial.ttf", "DejaVuSans.ttf"], 14)
    d.text((156, 72), "Nivela", fill="white", font=grande)
    d.text((158, 120), "Painel de estudos para concursos", fill="#C9D1E0", font=pequena)
    d.text((158, 150), "Abrindo…", fill="#9AA3B5", font=pequena)
    return img


if __name__ == "__main__":
    ASSETS.mkdir(exist_ok=True)
    icone().save(ASSETS / "icone.ico", sizes=[(s, s) for s in (16, 24, 32, 48, 64, 128, 256)])
    splash().save(ASSETS / "splash.png")
    print("assets gerados em", ASSETS)
