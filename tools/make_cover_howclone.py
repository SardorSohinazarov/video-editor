#!/usr/bin/env python3
"""3-video ("Ovozingizni klonlang — 3 qadam") muqovasi.

Instagram profil setkasi muqovani o'rtadan 3:4 qilib kesadi: matn va asosiy elementlar y=240..1680 oralig'ida.
    python tools/make_cover_howclone.py photo.jpg media/howclone_cover.jpg
"""
import math
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps

W, H = 1080, 1920
OR, INK, GREY = (255, 122, 26), (22, 22, 28), (150, 152, 170)
B, MONO = "LiberationSans-Bold.ttf", "DejaVuSansMono-Bold.ttf"

glow = Image.new("RGB", (W, H), (255, 255, 255))
gd = ImageDraw.Draw(glow)
gd.ellipse((-450, 520, 600, 1550), fill=(255, 224, 200))
gd.ellipse((560, 900, 1560, 1900), fill=(255, 214, 184))
bg = glow.filter(ImageFilter.GaussianBlur(130))
photo = Image.open(sys.argv[1]).convert("RGB")


def put(scale, x, y, ghost=False, fade_right=0):
    ph = photo.resize((int(900 * scale), int(1200 * scale)), Image.LANCZOS)
    if ghost:  # klon: to'q sariq tusli och nusxa
        g = ImageOps.colorize(ImageOps.grayscale(ph), black=(200, 90, 10), white=(255, 255, 255))
        ph = Image.blend(Image.new("RGB", ph.size, (255, 255, 255)), g, 0.6)
    if fade_right:  # o'ng chet oqqa singadi - ko'ylakda keskin chegara qolmaydi
        m = Image.linear_gradient("L").rotate(90, expand=True).resize((fade_right, ph.height))
        mask = Image.new("L", ph.size, 255)
        mask.paste(m, (ph.width - fade_right, 0))
        ph = Image.composite(ph, Image.new("RGB", ph.size, (255, 255, 255)), mask)
    box = (max(x, 0), max(y, 0), min(x + ph.width, W), min(y + ph.height, H))
    part = ph.crop((box[0] - x, box[1] - y, box[2] - x, box[3] - y))
    bg.paste(ImageChops.multiply(bg.crop(box), part), box[:2])


put(0.95, 460, 640, ghost=True)            # orqada: klon
put(1.05, -130, 520, fade_right=170)       # oldinda: asl
d = ImageDraw.Draw(bg)


def fit(text, max_w, size):
    while ImageFont.truetype(B, size).getlength(text) > max_w:
        size -= 2
    return ImageFont.truetype(B, size)


f1 = fit("OVOZINGIZNI", 960, 170)
d.text((W / 2, 330), "OVOZINGIZNI", font=f1, fill=INK, anchor="mm")
f2 = fit("KLONLANG", 640, 150)
tw = f2.getlength("KLONLANG")
d.rounded_rectangle((W / 2 - tw / 2 - 44, 418, W / 2 + tw / 2 + 44, 572), 34, fill=OR)
d.text((W / 2, 497), "KLONLANG", font=f2, fill=(255, 255, 255), anchor="mm")

# "BEPUL" stikeri (qiya)
st = Image.new("RGBA", (300, 120), (0, 0, 0, 0))
sd = ImageDraw.Draw(st)
sd.rounded_rectangle((6, 6, 294, 114), 56, fill=INK)
sd.text((150, 61), "BEPUL", font=ImageFont.truetype(B, 62), fill=(255, 255, 255), anchor="mm")
st = st.rotate(8, resample=Image.BICUBIC, expand=True)
bg.paste(st, (735, 610), st)

# ovoz -> klon: kulrang to'lqin to'q sariqqa aylanadi
y0, x0, n, bw, gap = 1408, 70, 40, 14, 9
for i in range(n):
    v = 0.25 + 0.75 * abs(math.sin(i * 0.9) * math.sin(i * 0.37 + 1))
    h = 12 + v * 72
    col = (120, 122, 135) if i < n // 2 - 3 else OR
    x = x0 + i * (bw + gap)
    d.rounded_rectangle((x, y0 - h / 2, x + bw, y0 + h / 2), 7, fill=col)
ax = x0 + (n // 2 - 3) * (bw + gap) - 6
d.ellipse((ax - 34, y0 - 34, ax + 34, y0 + 34), fill=(255, 255, 255), outline=OR, width=5)
d.text((ax, y0 - 2), "AI", font=ImageFont.truetype(B, 30), fill=OR, anchor="mm")

# pastki kartochka
d.rounded_rectangle((62, 1478, 900, 1670), 26, fill=(250, 248, 246), outline=(225, 220, 215), width=2)
d.rectangle((62, 1508, 70, 1640), fill=OR)
d.text((104, 1504), "3 qadam · 10 soniya ovoz", font=ImageFont.truetype(B, 58), fill=INK)
d.text((106, 1590), "> pip install omnivoice_", font=ImageFont.truetype(MONO, 40), fill=OR)
bg.save(sys.argv[2], quality=92)
