#!/usr/bin/env python3
"""Flow kliplari + kino audiosidan "Mo'jiza" reels montaji."""

import subprocess
from pathlib import Path

import cv2
import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
DL = Path.home() / "Downloads"
AUDIO = DL / "VID_20261120_114149_270.mp3"
OUT = ROOT / "mojiza_shorts.mp4"
W, H, FPS, DUR = 1080, 1920, 24, 19.5

# 16-soniyadan keyingi begona zarba kesiladi, fonning gapsiz bo'lagi ulab davom ettiriladi
BED = "atrim=8.8:10.7,asetpts=PTS-STARTPTS"
AUDIO_FX = (
    "[1:a]aresample=44100,asplit=4[s0][s1][s2][s3];"
    "[s0]atrim=0:15.9,asetpts=PTS-STARTPTS[v];"
    f"[s1]{BED}[b1];[s2]{BED}[b2];[s3]{BED}[b3];"
    "[v][b1]acrossfade=d=0.4:c1=qsin:c2=qsin[x1];[x1][b2]acrossfade=d=0.4:c1=qsin:c2=qsin[x2];"
    f"[x2][b3]acrossfade=d=0.4:c1=qsin:c2=qsin,afade=t=out:st={DUR - 2.8}:d=2.8[a]"
)

CLIPS = {
    "oqish": "Man_reacting_to_phone_news_e931a193.mp4",
    "tur": "Robot_prompts_man_to_stand_03ae1694.mp4",
    "quti": "Man_stares_while_robot_types_8d5a90d4.mp4",
    "ketish": "Man_leaving_office_with_box_474ea3e5.mp4",
    "qol": "Man_and_robotic_hand_5f15c0d6.mp4",
}
# (boshlanish, tugash, klip, klipdagi boshlanish, klipdagi tugash)
REAL = [
    (0.0, 6.2, "oqish", 0.0, 2.15),
    (13.0, 15.7, "oqish", 0.0, 2.15),
    (15.7, DUR, "qol", 2.4, 6.2),
]
DREAM = [
    (5.0, 9.2, "tur", 0.4, 5.7),
    (9.2, 11.0, "quti", 2.7, 4.9),
    (11.0, 14.3, "ketish", 3.2, 7.6),
]
# O'y buluti: chiqadi, ekranni egallaydi, qaytib kichrayadi, yo'qoladi
POP_IN, GROW, SHRINK, POP_OUT = (5.0, 5.25), (5.6, 6.2), (13.0, 13.6), (14.1, 14.3)
CLOUD = (540, 330)
# (tushish vaqti, kanal, sana, saytdagi sarlavha, logo)
NEWS = [
    (0.1, "Daryo", "02.08.2025", "Microsoft sun’iy intellekt tahdid solayotgan 40 ta kasbni e’lon qildi", "D"),
    (1.3, "Qalampir.uz", "31.03.2023", "Sun’iy intellekt 300 million kishini ishsiz qoldirishi mumkin", "Q"),
    (2.5, "Kun.uz", "04.05.2026",
     "Dunyodagi eng yirik kompaniyalardan biri sun’iy intellekt sababli 30 ming xodimini ishdan bo‘shatdi", "K"),
]
NEWS_END = 5.0


def font(size, name="segoeuib.ttf"):
    return ImageFont.truetype(f"C:/Windows/Fonts/{name}", size)


def load(name):
    cap = cv2.VideoCapture(str(DL / name))
    frames = []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        f = f[7:-7, 4:-4]  # Flow klipining chetidagi qora chiziq
        frames.append(cv2.resize(f, (W, H), interpolation=cv2.INTER_LANCZOS4)[:, :, ::-1])
    if not frames:
        raise SystemExit(f"Klip ochilmadi: {name}")
    return frames


def text_center(d, y, text, f, fill):
    d.multiline_text((W // 2, y), text, font=f, fill=fill, anchor="ma", align="center",
                     stroke_width=6, stroke_fill=(0, 0, 0, 255))


def news_card(channel, date, title, logo):
    f, rows, cur = font(38, "seguisb.ttf"), [], ""
    for w in title.split():
        nxt = (cur + " " + w).strip()
        if f.getlength(nxt) > 800:
            rows.append(cur)
            cur = w
        else:
            cur = nxt
    rows.append(cur)
    h = 88 + len(rows) * 48
    card = Image.new("RGBA", (1000, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(card)
    d.rounded_rectangle((0, 0, 999, h - 1), 36, fill=(28, 36, 46, 240))
    mask = Image.new("L", (384, 384), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, 383, 383), fill=255)
    pic = Image.open(ROOT / "logos" / f"{logo}.png").convert("RGB").resize((96, 96), Image.LANCZOS)
    card.paste(pic, (20, 22), mask.resize((96, 96), Image.LANCZOS))
    d.ellipse((660, 22, 692, 54), fill=(42, 171, 238))
    d.polygon([(665, 38), (685, 29), (681, 48), (675, 43), (672, 47), (671, 41)], fill="white")
    d.text((702, 38), "Telegram  ·  " + date, font=font(26, "segoeui.ttf"), fill=(160, 175, 190), anchor="lm")
    d.text((134, 38), channel, font=font(36), fill=(106, 190, 245), anchor="lm")
    for i, r in enumerate(rows):
        d.text((134, 62 + i * 48), r, font=f, fill="white")
    return card


CARDS = [(n[0], news_card(*n[1:])) for n in NEWS]


def draw(img, t):
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    if t < NEWS_END:
        y = 80
        for start, card in CARDS:
            k = ease(t, (start, start + 0.3))
            fade = min(1.0, (NEWS_END - t) / 0.3)
            if k > 0:
                c = card.copy()
                c.putalpha(card.getchannel("A").point(lambda a: int(a * k * fade)))
                layer.alpha_composite(c, (40, max(0, int(y - (1 - k) * 70))))
            y += card.height + 16
    if 6.0 <= t < 7.1:
        text_center(d, 170, "— Tur.", font(84, "seguibl.ttf"), (255, 122, 26, 255))
    if t >= 17.6:
        text_center(d, 1500, "@sardorsohinazarov", font(44), (255, 160, 90, 255))
    return Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB")


def ease(t, span):
    k = min(1.0, max(0.0, (t - span[0]) / (span[1] - span[0])))
    return k * k * (3 - 2 * k)


def shot(shots, t, clips, pingpong):
    for a, b, name, s, e in shots:
        if a <= t < b:
            span = e - s
            if pingpong and name == "oqish":
                pos = (t - a) % (2 * span)
                pos = 2 * span - pos if pos > span else pos
            else:
                pos = (t - a) / (b - a) * span
            frames = clips[name]
            return frames[min(len(frames) - 1, int(round((s + pos) * FPS)))]
    return np.zeros((H, W, 3), np.uint8)


def dreamy(img):
    soft = cv2.GaussianBlur(cv2.resize(np.ascontiguousarray(img), (W // 4, H // 4)), (0, 0), 7)
    soft = cv2.resize(soft, (W, H)).astype(np.float32)
    out = img * 0.72 + soft * 0.38
    out = out * (1 - VIGNETTE) + 255 * VIGNETTE
    return out.clip(0, 255).astype(np.uint8)


def make_vignette():
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.hypot((x - W / 2) / (W / 2), (y - H / 2) / (H / 2))
    return (np.clip((r - 0.75) / 0.6, 0, 1) * 0.55)[..., None]


VIGNETTE = make_vignette()


def cloud_mask(cx, cy, k, pad, dots):
    m = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(m)
    puffs = [(0, 0, 330, 200), (-230, 10, 165, 145), (230, 10, 165, 145), (-120, -110, 180, 130),
             (120, -115, 190, 130), (-120, 110, 180, 120), (130, 110, 180, 120)]
    for x, y, rx, ry in puffs:
        rx, ry = rx * k + pad, ry * k + pad
        d.ellipse((cx + x * k - rx, cy + y * k - ry, cx + x * k + rx, cy + y * k + ry), fill=255)
    for x, y, r in ((655, 625, 30), (640, 690, 17)):
        r = r * dots + (pad if dots > 0.2 else 0)
        if dots > 0:
            d.ellipse((x - r, y - r, x + r, y + r), fill=255)
    return np.asarray(m, np.float32)[..., None] / 255


def frame_at(t, clips):
    if not POP_IN[0] <= t < POP_OUT[1]:
        return Image.fromarray(shot(REAL, t, clips, True))
    dream = dreamy(shot(DREAM, t, clips, False))
    full = ease(t, GROW) * (1 - ease(t, SHRINK))
    if full >= 1:
        return Image.fromarray(dream)
    show = ease(t, POP_IN) * (1 - ease(t, POP_OUT))
    real = shot(REAL, t, clips, True)
    k = show * (1 + 0.02 * np.sin(t * 6)) + full * 6
    cx, cy = CLOUD[0], CLOUD[1] + (H / 2 - CLOUD[1]) * full
    small = 0.62 if t < SHRINK[0] else 0.75
    sc = small + (1 - small) * min(1.0, full * 6)
    focus = 770 if t < SHRINK[0] else 880
    fx, fy = W / 2, focus + (H / 2 - focus) * full
    m = np.float32([[sc, 0, cx - fx * sc], [0, sc, cy - fy * sc]])
    scene = cv2.warpAffine(dream, m, (W, H), borderMode=cv2.BORDER_REFLECT_101)
    out = real.astype(np.float32)
    dots = show * (1 - full)
    if k > 0.02:
        edge, inner = cloud_mask(cx, cy, k, 12, dots), cloud_mask(cx, cy, k, 0, 0)
        out = out * (1 - edge) + 255 * edge
        out = out * (1 - inner) + scene * inner
    return Image.fromarray(out.astype(np.uint8))


def main():
    clips = {k: load(v) for k, v in CLIPS.items()}
    cmd = [imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", str(AUDIO), "-filter_complex", AUDIO_FX, "-map", "0:v", "-map", "[a]",
           "-t", str(DUR), "-c:v", "libx264", "-crf", "17", "-preset", "medium", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(OUT)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(int(DUR * FPS)):
        t = i / FPS
        p.stdin.write(draw(frame_at(t, clips), t).tobytes())
    p.stdin.close()
    if p.wait():
        raise SystemExit("ffmpeg xato berdi")
    print(f"Tayyor video: {OUT}")


if __name__ == "__main__":
    main()
