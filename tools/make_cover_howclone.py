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


def put(scale, x, y, ghost=False, fade_right=0, fade_bottom=None, front=False):
    ph = photo.resize((int(900 * scale), int(1200 * scale)), Image.LANCZOS)
    if ghost:  # klon: to'q sariq tusli och nusxa
        g = ImageOps.colorize(ImageOps.grayscale(ph), black=(200, 90, 10), white=(255, 255, 255))
        ph = Image.blend(Image.new("RGB", ph.size, (255, 255, 255)), g, 0.6)
    if fade_right:  # o'ng chet oqqa singadi - ko'ylakda keskin chegara qolmaydi
        m = Image.linear_gradient("L").rotate(90, expand=True).resize((fade_right, ph.height))
        mask = Image.new("L", ph.size, 255)
        mask.paste(m, (ph.width - fade_right, 0))
        ph = Image.composite(ph, Image.new("RGB", ph.size, (255, 255, 255)), mask)
    if fade_bottom:  # (boshlanish, tugash) kanvas y bo'yicha: pastki qismi fonga singadi
        y0, y1 = fade_bottom[0] - y, fade_bottom[1] - y
        col = Image.linear_gradient("L").resize((1, max(y1 - y0, 1)))
        mask = Image.new("L", ph.size, 255)
        mask.paste(Image.new("L", (ph.width, max(ph.height - y1, 0)), 0), (0, max(y1, 0)))
        mask.paste(col.transpose(Image.FLIP_TOP_BOTTOM).resize((ph.width, max(y1 - y0, 1))), (0, max(y0, 0)))
        ph = Image.composite(ph, Image.new("RGB", ph.size, (255, 255, 255)), mask)
    box = (max(x, 0), max(y, 0), min(x + ph.width, W), min(y + ph.height, H))
    part = ph.crop((box[0] - x, box[1] - y, box[2] - x, box[3] - y))
    under = bg.crop(box)
    mixed = ImageChops.multiply(under, part)
    if front:  # odam oldinda: oq fon bo'lmagan joyda fotoning o'zi (klon ko'rinmaydi), fon joyida aralash
        mask = ImageChops.invert(part.convert("L").point(lambda v: 255 if v > 246 else (0 if v < 200 else int((v - 200) * 5.5))))
        mask = mask.filter(ImageFilter.GaussianBlur(2))
        mixed = Image.composite(part, mixed, mask)
    bg.paste(mixed, box[:2])


# Instagram uchun: asl foto kadrni to'liq to'ldiradi (eni 1080, pasti kadr chetiga tegadi) - chok va oq chiziq yo'q.
# Klon orqada, o'ng tomondan "mo'ralaydi", pastki qismi fonga singib ketadi.
put(1.0, 450, 430, ghost=True, fade_bottom=(1120, 1330))
put(1.2, 0, 480, front=True)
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
st = st.rotate(-8, resample=Image.BICUBIC, expand=True)
bg.paste(st, (34, 660), st)

# ovoz -> klon: kulrang to'lqin to'q sariqqa aylanadi
y0, x0, n, bw, gap = 1436, 70, 40, 14, 9
for i in range(n):
    v = 0.25 + 0.75 * abs(math.sin(i * 0.9) * math.sin(i * 0.37 + 1))
    h = 10 + v * 56
    col = (120, 122, 135) if i < n // 2 - 3 else OR
    x = x0 + i * (bw + gap)
    d.rounded_rectangle((x, y0 - h / 2, x + bw, y0 + h / 2), 7, fill=col)
ax = x0 + (n // 2 - 3) * (bw + gap) - 6
d.ellipse((ax - 34, y0 - 34, ax + 34, y0 + 34), fill=(255, 255, 255), outline=OR, width=5)
d.text((ax, y0 - 2), "AI", font=ImageFont.truetype(B, 30), fill=OR, anchor="mm")

# pastki kartochka
d.rounded_rectangle((62, 1488, 900, 1664), 26, fill=(250, 248, 246), outline=(225, 220, 215), width=2)
d.rectangle((62, 1514, 70, 1638), fill=OR)
d.text((104, 1506), "3 qadam · 10 soniya ovoz", font=ImageFont.truetype(B, 58), fill=INK)
d.text((106, 1588), "> pip install omnivoice_", font=ImageFont.truetype(MONO, 40), fill=OR)
bg.save(sys.argv[2], quality=92)
