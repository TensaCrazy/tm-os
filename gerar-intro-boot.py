#!/usr/bin/env python3
"""Gera a animação de boot do TM OS com a logo oficial TM GAMES (8 s, 1920x1080, 30 fps).

Sequência: fundo azul-marinho com scanlines -> a logo pixelada se monta
bloco a bloco (efeito pixel reveal) com brilho azul -> "ARCADE MACHINE"
surge abaixo -> "INSERT COIN" piscando -> fade para o cardápio.
Requer a logo transparente em ../logo/tm-games-logo.png.
Saída: frames PNG em /tmp/intro-tmos/ (o ffmpeg monta o mp4 depois).
"""
import math
import os
import random

from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS, DUR = 1920, 1080, 30, 8.0
N = int(FPS * DUR)
OUT = "/tmp/intro-tmos"
os.makedirs(OUT, exist_ok=True)
BASE = os.path.dirname(os.path.abspath(__file__))

FB = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FM = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
AMBAR = (255, 191, 0)
AZUL = (30, 90, 220)

# fundo: azul-marinho profundo (cor da marca escurecida) + scanlines
bg = Image.new("RGB", (W, H), (3, 6, 20))
d = ImageDraw.Draw(bg)
for y in range(H):
    v = 1 - abs(y - H / 2) / (H / 2)
    d.line([(0, y), (W, y)], fill=(3 + int(6 * v), 6 + int(14 * v), 20 + int(34 * v)))
scan = Image.new("RGBA", (W, H), (0, 0, 0, 0))
ds = ImageDraw.Draw(scan)
for y in range(0, H, 4):
    ds.line([(0, y), (W, y)], fill=(0, 0, 0, 60))
bg = Image.alpha_composite(bg.convert("RGBA"), scan).convert("RGB")

# logo: upscale NEAREST x2 para manter os pixels nítidos
logo = Image.open(os.path.join(BASE, "..", "logo", "tm-games-logo.png")).convert("RGBA")
logo = logo.resize((logo.width * 2, logo.height * 2), Image.NEAREST)
lx = (W - logo.width) // 2
ly = 140

# brilho azul atrás da logo (silhueta borrada)
silhueta = Image.new("RGBA", logo.size, AZUL + (255,))
silhueta.putalpha(logo.getchannel("A"))
brilho = Image.new("RGBA", (W, H), (0, 0, 0, 0))
brilho.alpha_composite(silhueta, (lx, ly))
brilho = brilho.filter(ImageFilter.GaussianBlur(26))

# pixel reveal: blocos de 24 px com ordem aleatória fixa
BLOCO = 24
cols = math.ceil(logo.width / BLOCO)
rows = math.ceil(logo.height / BLOCO)
random.seed(42)
ordem = [(c, r) for r in range(rows) for c in range(cols)]
random.shuffle(ordem)
reveal = {bloco: i / len(ordem) for i, bloco in enumerate(ordem)}

fonte_sub = ImageFont.truetype(FB, 66)
fonte_coin = ImageFont.truetype(FM, 58)
fonte_rodape = ImageFont.truetype(FM, 30)


def texto_central(img, texto, fonte, y, cor, alpha, espacamento=0):
    if alpha <= 0:
        return
    camada = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dc = ImageDraw.Draw(camada)
    larg = [dc.textbbox((0, 0), c, font=fonte)[2] for c in texto]
    total_t = sum(larg) + espacamento * (len(texto) - 1)
    xx = (W - total_t) // 2
    for c, lw in zip(texto, larg):
        dc.text((xx, y), c, font=fonte, fill=cor + (alpha,))
        xx += lw + espacamento
    img.alpha_composite(camada)


def suavizar(t, t0, t1):
    if t <= t0:
        return 0.0
    if t >= t1:
        return 1.0
    p = (t - t0) / (t1 - t0)
    return p * p * (3 - 2 * p)


for f in range(N):
    t = f / FPS
    img = bg.convert("RGBA")

    # brilho pulsando atrás da logo
    p_brilho = suavizar(t, 1.6, 2.4)
    if p_brilho > 0:
        pulso = 0.75 + 0.25 * math.sin(t * 2.4)
        b = brilho.copy()
        b.putalpha(b.getchannel("A").point(lambda v: int(v * p_brilho * pulso)))
        img.alpha_composite(b)

    # logo se montando bloco a bloco (0,6 s -> 2,0 s)
    p = suavizar(t, 0.6, 2.0)
    if p > 0:
        mascara = Image.new("L", logo.size, 0)
        dm = ImageDraw.Draw(mascara)
        for (c, r), frac in reveal.items():
            if frac <= p:
                dm.rectangle([c * BLOCO, r * BLOCO, (c + 1) * BLOCO - 1, (r + 1) * BLOCO - 1], fill=255)
        lg = logo.copy()
        alfa = lg.getchannel("A")
        lg.putalpha(Image.composite(alfa, Image.new("L", logo.size, 0), mascara))
        img.alpha_composite(lg, (lx, ly))

    # ARCADE MACHINE (2,3 s -> 3,0 s)
    a = int(255 * suavizar(t, 2.3, 3.0))
    dy = int((1 - suavizar(t, 2.3, 3.0)) * 18)
    texto_central(img, "ARCADE MACHINE", fonte_sub, ly + logo.height + 45 + dy,
                  (235, 242, 255), a, espacamento=24)

    # INSERT COIN piscando a partir de 3,4 s
    if t >= 3.4 and (t % 1.0) < 0.55:
        texto_central(img, "INSERT COIN", fonte_coin, ly + logo.height + 175, AMBAR, 255, espacamento=10)

    # rodapé TM OS
    a = int(150 * suavizar(t, 3.0, 3.8))
    texto_central(img, "TM OS", fonte_rodape, H - 80, (160, 180, 210), a, espacamento=8)

    # fade de entrada e saída
    alfa = suavizar(t, 0.0, 0.5) * (1.0 - suavizar(t, DUR - 0.7, DUR))
    if alfa < 1.0:
        img.alpha_composite(Image.new("RGBA", (W, H), (0, 0, 0, int(255 * (1 - alfa)))))

    img.convert("RGB").save(f"{OUT}/f{f:04d}.png")

print(f"{N} frames em {OUT}")
