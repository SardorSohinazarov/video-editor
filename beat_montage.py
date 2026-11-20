#!/usr/bin/env python3
"""Tayyor musiqaga (nutqsiz) dasturlash mavzusidagi 9:16 montaj: grafikalar musiqa zarblariga mos chiqadi.

Gapiruvchi avatar kerak emas, faqat Pillow + ffmpeg — og'ir model yo'q, oddiy kompyuterda 1-2 daqiqa.

Misol:
    .venv\\Scripts\\python.exe beat_montage.py --story storyboard_juma.json --audio reel.mp4 --out juma_shorts.mp4
    .venv\\Scripts\\python.exe beat_montage.py --story storyboard_juma.json --audio reel.mp4 --out juma --preview "1,3.5,9,13.5,17.5,19.5"

`--audio` sifatida musiqali videoning o'zini berish mumkin: undan faqat ovoz olinadi.
Vaqtlar storyboardda soniyada yoziladi (musiqada so'z yo'q, shuning uchun so'zga bog'lanmaydi).
"""

import argparse
import json
import math
import random
import re
import shutil
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent
FONTS = Path("C:/Windows/Fonts")
FALLBACK = {
    "segoeui.ttf": "LiberationSans-Regular.ttf",
    "segoeuib.ttf": "LiberationSans-Bold.ttf",
    "consola.ttf": "DejaVuSansMono.ttf",
    "consolab.ttf": "DejaVuSansMono-Bold.ttf",
}

BG = (16, 17, 26)
WHITE = (240, 242, 248)
MUTED = (140, 146, 170)
GREEN = (61, 214, 140)
RED = (229, 72, 77)


def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    path = FONTS / name
    return ImageFont.truetype(str(path) if path.exists() else FALLBACK.get(name, name), size)


def hex_rgb(h: str) -> tuple:
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def clamp(x: float) -> float:
    return min(max(x, 0.0), 1.0)


def ease_out(x: float) -> float:
    return 1 - (1 - clamp(x)) ** 3


def ease_back(x: float) -> float:
    x = clamp(x)
    c1 = 1.70158
    return 1 + (c1 + 1) * (x - 1) ** 3 + c1 * (x - 1) ** 2


def ffmpeg_exe() -> str:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def media_duration(path: str) -> float:
    out = subprocess.run([ffmpeg_exe(), "-i", path], capture_output=True, text=True).stderr
    m = re.search(r"Duration: (\d+):(\d+):(\d+\.?\d*)", out)
    if not m:
        raise SystemExit(f"Uzunlikni aniqlab bo'lmadi: {path}")
    h, mi, s = m.groups()
    return int(h) * 3600 + int(mi) * 60 + float(s)


def vgradient(size, top, bottom) -> Image.Image:
    W, H = size
    k = np.linspace(0, 1, H)[:, None, None]
    arr = np.array(top, np.float32) * (1 - k) + np.array(bottom, np.float32) * k
    return Image.fromarray(np.repeat(arr, W, axis=1).astype(np.uint8)).convert("RGBA")


def rounded(w, h, fill, r=28, outline=None, width=0) -> Image.Image:
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(im).rounded_rectangle((0, 0, w - 1, h - 1), r, fill=fill, outline=outline, width=width)
    return im


def paste_scaled(layer, img, center, scale=1.0, alpha=1.0) -> None:
    if scale <= 0.01 or alpha <= 0.01:
        return
    if abs(scale - 1) > 1e-3:
        img = img.resize((max(1, int(img.width * scale)), max(1, int(img.height * scale))), Image.LANCZOS)
    if alpha < 1:
        img = img.copy()
        img.putalpha(img.getchannel("A").point(lambda v: int(v * alpha)))
    layer.alpha_composite(img, (int(center[0] - img.width / 2), int(center[1] - img.height / 2)))


def text_c(d, xy, text, f, fill, anchor="mm", spacing=10) -> None:
    d.multiline_text(xy, text, font=f, fill=fill, anchor=anchor, align="center", spacing=spacing)


class ClipReader:
    """Video kadrlarini ffmpeg orqali ketma-ket o'qiydi; vaqt sakrasa (preview) o'sha joydan qayta ochadi."""

    def __init__(self, path: Path, size, fps: float):
        if not path.exists():
            raise SystemExit(f"Video topilmadi: {path}")
        self.path, self.size, self.fps = path, size, fps
        self.proc, self.next_t, self.last = None, None, None

    def _open(self, src: float) -> None:
        if self.proc:
            self.proc.kill()
        W, H = self.size
        vf = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={self.fps}"
        cmd = [ffmpeg_exe(), "-loglevel", "error", "-ss", f"{max(src, 0):.3f}", "-i", str(self.path),
               "-vf", vf, "-an", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
        self.proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        self.next_t = src

    def get(self, src: float) -> Image.Image:
        if self.proc is None or abs(src - self.next_t) > 0.5 / self.fps:
            self._open(src)
        W, H = self.size
        buf = self.proc.stdout.read(W * H * 3)
        self.next_t = src + 1 / self.fps
        if len(buf) == W * H * 3:
            self.last = Image.frombytes("RGB", (W, H), buf).convert("RGBA")
        if self.last is None:
            raise SystemExit(f"Videodan kadr o'qib bo'lmadi: {self.path} @ {src:.2f}s")
        return self.last


class Montage:
    def __init__(self, story: dict, duration: float):
        self.s = story
        self.size = tuple(story["size"])
        self.W, self.H = self.size
        self.accent = hex_rgb(story.get("accent", "#FF7A1A"))
        self.duration = duration
        sc = story["scenes"]
        self.starts = [x["start"] for x in sc]
        self.ends = self.starts[1:] + [duration]
        b = story.get("beats", {"start": 0.0, "step": 0.5})
        self.beat0, self.beat_step = b["start"], b["step"]

        self.f_head = font("segoeuib.ttf", 96)
        self.f_sub = font("segoeui.ttf", 44)
        self.f_title = font("segoeuib.ttf", 64)
        self.f_big = font("segoeuib.ttf", 200)
        self.f_huge = font("segoeuib.ttf", 130)
        self.f_mono = font("consola.ttf", 44)
        self.f_mono_b = font("consolab.ttf", 44)
        self.f_note_t = font("segoeuib.ttf", 42)
        self.f_note_b = font("segoeui.ttf", 36)
        self.f_note_app = font("segoeuib.ttf", 28)
        self.f_btn = font("segoeuib.ttf", 54)
        self.f_sub_big = font("segoeuib.ttf", 62)

        self.bg = vgradient(self.size, (22, 23, 36), (10, 10, 16))
        self.sunset = vgradient(self.size, (52, 30, 70), (236, 128, 60))
        self.photo = None
        self.clips = {}
        # Video ustidagi soya: yuqori yarmi ochiq, pastga qarab qorayadi (matn o'qilishi uchun)
        self.shade = Image.new("RGBA", self.size, (0, 0, 0, 255))
        self.shade.putalpha(Image.linear_gradient("L").resize(self.size).point(lambda v: int(max(v - 110, 0) * 1.5)))
        for x in sc:
            if x.get("photo"):
                self.photo = self.circle_photo(ROOT / x["photo"], 380)

    # ---------- yordamchilar ----------
    def beat_pulse(self, t: float) -> float:
        """Har zarbda 1 ga sakrab, keyin tez so'nadigan qiymat."""
        if t < self.beat0:
            return 0.0
        ph = ((t - self.beat0) % self.beat_step) / self.beat_step
        return math.exp(-ph * 6)

    @staticmethod
    def circle_photo(path: Path, d: int) -> Image.Image:
        if not path.exists():
            return None
        im = Image.open(path).convert("RGB")
        s = min(im.size)
        # Yuz odatda kadrning yuqori qismida — kvadratni biroz tepadan kesamiz
        top = int((im.height - s) * 0.1)
        im = im.crop(((im.width - s) // 2, top, (im.width - s) // 2 + s, top + s)).resize((d, d), Image.LANCZOS)
        mask = Image.new("L", (d * 4, d * 4), 0)
        ImageDraw.Draw(mask).ellipse((0, 0, d * 4 - 1, d * 4 - 1), fill=255)
        im = im.convert("RGBA")
        im.putalpha(mask.resize((d, d), Image.LANCZOS))
        return im

    def terminal_box(self, t, sc, center_y) -> Image.Image:
        W, H = 960, 520
        box = rounded(W, H, (28, 29, 44, 250), 28, (255, 255, 255, 25), 2)
        d = ImageDraw.Draw(box)
        for i, c in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
            d.ellipse((30 + i * 44, 26, 58 + i * 44, 54), fill=c)
        d.text((W / 2, 40), sc.get("title", "bash"), font=self.f_note_app, fill=MUTED, anchor="mm")
        y = 100
        cursor_shown = False
        for ln in sc["lines"]:
            if t < ln["t"]:
                break
            if ln["kind"] == "cmd":
                n = int((t - ln["t"]) * 30)
                txt = ln["text"][:n]
                d.text((36, y), "$", font=self.f_mono_b, fill=GREEN)
                d.text((76, y), txt, font=self.f_mono, fill=WHITE)
                if n <= len(ln["text"]):
                    w = d.textlength(txt, font=self.f_mono)
                    if int(t * 4) % 2 == 0 or n < len(ln["text"]):
                        d.rectangle((78 + w, y + 4, 100 + w, y + 50), fill=WHITE)
                    cursor_shown = True
            else:
                color = {"ok": GREEN, "err": RED}.get(ln["kind"], MUTED)
                d.text((76, y), ln["text"], font=self.f_mono, fill=color)
            y += 72
        if not cursor_shown and int(t * 4) % 2 == 0:
            d.text((36, y), "$", font=self.f_mono_b, fill=GREEN)
            d.rectangle((78, y + 4, 100, y + 50), fill=WHITE)
        return box

    # ---------- sahnalar ----------
    def typing(self, img, d, t, sc, t0, t1):
        p = ease_out((t - t0) / 0.3)
        f = self.f_head
        if f.getlength(sc["header"]) > self.W - 120:  # uzun sarlavha ekranga sig'sin
            f = font("segoeuib.ttf", int(96 * (self.W - 120) / f.getlength(sc["header"])))
        text_c(d, (self.W / 2, 560 - 40 * (1 - p)), sc["header"], f, WHITE + (int(255 * p),))
        if sc.get("sub"):
            text_c(d, (self.W / 2, 670), sc["sub"], self.f_sub, MUTED + (int(255 * p),))
        box = self.terminal_box(t, sc, 1100)
        paste_scaled(img, box, (self.W / 2, 1100), 0.92 + 0.08 * ease_back((t - t0) / 0.35), p)
        fa = sc.get("flash_at")
        if fa is not None and t >= fa:  # Enter bosildi: oq chaqnash
            a = int(220 * math.exp(-(t - fa) * 12))
            img.alpha_composite(Image.new("RGBA", self.size, (255, 255, 255, a)))

    def progress(self, img, d, t, sc, t0, t1):
        text_c(d, (self.W / 2, 760), sc["title"], self.f_title, WHITE)
        k = ease_out((t - t0) / max(sc["fill_end"] - t0, 0.1))
        x0, x1, y = 120, self.W - 120, 900
        d.rounded_rectangle((x0, y, x1, y + 60), 30, fill=(40, 42, 60))
        if k > 0.01:
            d.rounded_rectangle((x0, y, x0 + (x1 - x0) * k, y + 60), 30, fill=self.accent if k < 1 else GREEN)
        text_c(d, (self.W / 2, 1010), f"{int(k * 100)}%", self.f_sub, MUTED)
        if t >= sc["fill_end"]:
            q = ease_back((t - sc["fill_end"]) / 0.35)
            badge = rounded(620, 130, GREEN + (255,), 65)
            bd = ImageDraw.Draw(badge)
            text_c(bd, (310, 65), sc["done"], self.f_title, (10, 30, 20))
            paste_scaled(img, badge, (self.W / 2, 1200), q)
            if sc.get("aside") and t >= sc["fill_end"] + 0.25:
                text_c(d, (self.W / 2, 1340), "(" + sc["aside"] + ")", self.f_sub, MUTED)

    def fine(self, img, d, t, sc, t0, t1):
        notes = [n for n in sc["notes"] if t >= n["t"]]
        heat = len(notes) / max(len(sc["notes"]), 1)
        # Fon asta qizaradi, pastdan "olov" ko'tariladi
        if heat > 0:
            img.alpha_composite(self.fire_layer(t, heat))
        # Avatar va "hammasi joyida"
        cy = 1400
        pulse = self.beat_pulse(t)
        ring_r = 215 + 10 * pulse
        d.ellipse((self.W / 2 - ring_r, cy - ring_r, self.W / 2 + ring_r, cy + ring_r), outline=self.accent, width=8)
        if self.photo is not None:
            paste_scaled(img, self.photo, (self.W / 2, cy), ease_back((t - t0) / 0.4))
        else:
            text_c(d, (self.W / 2, cy), ":)", self.f_big, WHITE)
        d.text((self.W / 2 - 215, cy - 240), sc["label"], font=self.f_title, fill=WHITE, anchor="ls")
        text_c(d, (self.W / 2, cy + 290), sc["caption"], self.f_title, WHITE)
        # Bildirishnomalar tepadan bittalab tushadi
        rng = random.Random(int(t * 30))
        shake = 6 * heat
        for i, n in enumerate(notes):
            card = self.note_card(n)
            q = ease_back((t - n["t"]) / 0.35)
            y = 120 + i * 160 + card.height / 2
            x = self.W / 2 + rng.uniform(-shake, shake)
            paste_scaled(img, card, (x, y - 120 * (1 - q)), 0.85 + 0.15 * q, clamp((t - n["t"]) / 0.12))

    def wrap(self, text, f, max_w) -> list:
        lines, cur = [], ""
        for w in text.split():
            nxt = (cur + " " + w).strip()
            if cur and f.getlength(nxt) > max_w:
                lines.append(cur)
                cur = w
            else:
                cur = nxt
        return lines + ([cur] if cur else [])

    def feed(self, img, d, t, sc, t0, t1):
        """Ijtimoiy tarmoq lentasi: yangi xabar tepadan chiqadi, eskilari pastga suriladi."""
        p = ease_out((t - t0) / 0.3)
        d.text((60, 130), sc["header"], font=self.f_title, fill=WHITE + (int(255 * p),), anchor="ls")
        d.text((self.W - 60, 130), sc.get("clock", ""), font=self.f_sub, fill=MUTED + (int(255 * p),), anchor="rs")
        posts = [x for x in sc["posts"] if t >= x["t"]]
        if not posts:
            return
        step = 290
        newest = posts[-1]
        shift = ease_out((t - newest["t"]) / 0.3)
        for k, post in enumerate(reversed(posts)):  # k=0 eng yangisi
            card = self.post_card(post)
            # Hammasi bir tasma kabi pastga suriladi, yangisi tepadan kirib keladi
            y = 190 + (k - 1 + shift) * step + card.height / 2
            if y - card.height / 2 < self.H:
                paste_scaled(img, card, (self.W / 2, y))
        img.paste(self.bg.crop((0, 0, self.W, 175)), (0, 0))  # sarlavha ostidagi joy toza qoladi

    def post_card(self, post) -> Image.Image:
        W, H = 960, 270
        card = rounded(W, H, (30, 32, 48, 255), 30, (255, 255, 255, 22), 2)
        d = ImageDraw.Draw(card)
        c = hex_rgb(post.get("color", "#E5484D"))
        d.ellipse((30, 26, 100, 96), fill=c)
        text_c(d, (65, 61), post["source"][0], self.f_note_t, (255, 255, 255))
        d.text((120, 32), post["source"], font=self.f_note_t, fill=WHITE)
        d.text((120, 80), post.get("meta", "1 soat oldin"), font=self.f_note_app, fill=MUTED)
        if post.get("tag"):
            tw = d.textlength(post["tag"], font=self.f_note_app) + 36
            d.rounded_rectangle((W - 30 - tw, 34, W - 30, 82), 24, fill=RED)
            d.text((W - 30 - tw / 2, 58), post["tag"], font=self.f_note_app, fill=(255, 255, 255), anchor="mm")
        y = 130
        for ln in self.wrap(post["text"], self.f_note_t, W - 70)[:2]:
            d.text((32, y), ln, font=self.f_note_t, fill=WHITE)
            y += 56
        return card

    def ask(self, img, d, t, sc, t0, t1):
        """Tomoshabinga savol: qatorlar zarblarda chiqadi, pastda avatar o'ylab turadi."""
        img.alpha_composite(vgradient(self.size, (14, 22, 48), (8, 8, 14)))
        self.ghosts(img, t, sc.get("ghosts", []))
        d2 = ImageDraw.Draw(img)
        y = sc.get("top", 330)
        for ln in sc["lines"]:
            if t < ln["t"]:
                break
            f = {"small": self.f_sub, "big": self.f_huge}.get(ln.get("style"), self.f_title)
            color = self.accent if ln.get("accent") else (MUTED if ln.get("style") == "small" else WHITE)
            q = ease_back((t - ln["t"]) / 0.3)
            for row in self.wrap(ln["text"], f, self.W - 120):
                lay = Image.new("RGBA", (self.W, int(f.size * 1.5)), (0, 0, 0, 0))
                text_c(ImageDraw.Draw(lay), (self.W / 2, lay.height / 2), row, f, color)
                paste_scaled(img, lay, (self.W / 2, y + lay.height / 2), 0.8 + 0.2 * q, clamp((t - ln["t"]) / 0.12))
                y += int(f.size * 1.25)
            y += 30
        cy = sc.get("avatar_y", 1450)
        ring_r = 200 + 10 * self.beat_pulse(t)
        d2.ellipse((self.W / 2 - ring_r, cy - ring_r, self.W / 2 + ring_r, cy + ring_r), outline=self.accent, width=8)
        if self.photo is not None:
            paste_scaled(img, self.photo, (self.W / 2, cy), 360 / self.photo.width)
        if sc.get("caption"):
            text_c(d2, (self.W / 2, cy + 270), sc["caption"], self.f_sub, MUTED)

    def ghosts(self, img, t, texts) -> None:
        """Fonda xira sarlavhalar sekin suzadi — lentadagi shovqin hali ham boshda aylanayotgandek."""
        if not texts:
            return
        lay = Image.new("RGBA", self.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)
        for i, txt in enumerate(texts):
            y = 120 + i * (self.H - 240) / max(len(texts) - 1, 1)
            speed = 40 + 25 * (i % 3)
            x = (-600 if i % 2 else 200) + (speed * t if i % 2 else -speed * t)
            d.text((x, y), txt, font=self.f_title, fill=(255, 255, 255, 22))
        img.alpha_composite(lay)

    def versus(self, img, d, t, sc, t0, t1):
        """Ikki ustun: chapda qo'rqadigan, o'ngda o'rganadigan dasturchi; qatorlar zarblarda chiqadi."""
        img.alpha_composite(vgradient(self.size, (14, 22, 48), (8, 8, 14)))
        d2 = ImageDraw.Draw(img)
        p = ease_out((t - t0) / 0.3)
        text_c(d2, (self.W / 2, 230), sc["header"], self.f_title, WHITE + (int(255 * p),))
        colW, gap, top = 470, 20, 340
        heads = [(sc["left"], RED), (sc["right"], GREEN)]
        for j, (title, c) in enumerate(heads):
            x = 60 + j * (colW + gap)
            box = rounded(colW, 120, c + (255,), 26)
            bd = ImageDraw.Draw(box)
            for r, row in enumerate(self.wrap(title, self.f_note_t, colW - 30)[:2]):
                text_c(bd, (colW / 2, 38 + r * 46 if len(self.wrap(title, self.f_note_t, colW - 30)) > 1 else 60),
                       row, self.f_note_t, (255, 255, 255))
            paste_scaled(img, box, (x + colW / 2, top + 60), ease_back((t - t0 - 0.05 * j) / 0.35))
        y = top + 150
        for row in sc["rows"]:
            if t < row["t"]:
                break
            q = ease_back((t - row["t"]) / 0.3)
            for j, txt in enumerate((row["left"], row["right"])):
                x = 60 + j * (colW + gap)
                lines = self.wrap(txt, self.f_note_b, colW - 50)[:3]
                h = 40 + 46 * len(lines)
                cell = rounded(colW, max(h, 130), (30, 32, 48, 255), 22, (255, 255, 255, 20), 2)
                cd = ImageDraw.Draw(cell)
                for r, ln in enumerate(lines):
                    cd.text((25, 22 + r * 46), ln, font=self.f_note_b, fill=(255, 200, 200) if j == 0 else (200, 255, 225))
                paste_scaled(img, cell, (x + colW / 2, y + cell.height / 2), 0.85 + 0.15 * q,
                             clamp((t - row["t"] - 0.08 * j) / 0.12))
            y += 150
        if sc.get("footer") and t >= sc["footer_at"]:
            q = ease_back((t - sc["footer_at"]) / 0.35)
            lay = Image.new("RGBA", (self.W, 340), (0, 0, 0, 0))
            text_c(ImageDraw.Draw(lay), (self.W / 2, 170), sc["footer"], self.f_huge, self.accent, spacing=8)
            paste_scaled(img, lay, (self.W / 2, y + 170), q)

    def footage(self, img, d, t, sc, t0, t1):
        """Video fon (masalan AI bilan yasalgan kadrlar) + ustida zarbga mos sarlavhalar va savollar."""
        key = sc["video"]
        if key not in self.clips:
            self.clips[key] = ClipReader(ROOT / key, self.size, self.s.get("fps", 30))
        frame = self.clips[key].get(sc.get("src_start", 0.0) + (t - t0))
        z = sc.get("zoom")  # video tugagach oxirgi kadrga sekin yaqinlashish (komik "dramatik" zoom)
        if z and t > z["t0"]:
            k = 1 + (z["to"] - 1) * ease_out((t - z["t0"]) / (z["t1"] - z["t0"]))
            cx, cy = z.get("center", [self.W / 2, self.H / 2])
            w, h = self.W / k, self.H / k
            x0 = min(max(cx - w / 2, 0), self.W - w)
            y0 = min(max(cy - h / 2, 0), self.H - h)
            frame = frame.resize(self.size, Image.BICUBIC, box=(x0, y0, x0 + w, y0 + h))
        img.alpha_composite(frame)
        if sc.get("shade", True):
            img.alpha_composite(self.shade)  # pastki qism qorong'i — matn o'qiladi, yuz ochiq qoladi
        d2 = ImageDraw.Draw(img)
        for c in sc.get("captions", []):
            if c["t0"] <= t < c.get("t1", t1):
                self.caption(img, t, c)
        if sc.get("header"):
            p = ease_out((t - t0) / 0.3)
            text_c(d2, (self.W / 2, 1380 + 30 * (1 - p)), sc["header"], self.f_title, WHITE + (int(255 * p),))
            if sc.get("sub"):
                text_c(d2, (self.W / 2, 1470), sc["sub"], self.f_sub, (220, 225, 240, int(255 * p)))
        # Lentadagi sarlavhalar pastdan chiqadi, eskilari tepaga suriladi (eng ko'pi 3 ta)
        until = sc.get("posts_until", t1)
        posts = [x for x in sc.get("posts", []) if x["t"] <= t < until]
        if posts:
            shift = ease_out((t - posts[-1]["t"]) / 0.3)
            for k, post in enumerate(reversed(posts[-4:])):
                card = self.mini_card(post)
                y = 1640 - (k - 1 + shift) * 150
                a = 1.0 if k < 3 else 1 - shift
                if k == 0:
                    a = clamp((t - post["t"]) / 0.15)
                paste_scaled(img, card, (self.W / 2, y), 1.0, a)
        # Savollar (sarlavhalar tugagach)
        y = sc.get("lines_top", 1200)
        for ln in sc.get("lines", []):
            if t < ln["t"]:
                break
            f = {"small": self.f_sub, "big": self.f_huge}.get(ln.get("style"), self.f_title)
            color = self.accent if ln.get("accent") else ((220, 225, 240) if ln.get("style") == "small" else WHITE)
            q = ease_back((t - ln["t"]) / 0.3)
            for row in self.wrap(ln["text"], f, self.W - 120):
                lay = Image.new("RGBA", (self.W, int(f.size * 1.5)), (0, 0, 0, 0))
                text_c(ImageDraw.Draw(lay), (self.W / 2, lay.height / 2), row, f, (0, 0, 0, 200))
                lay = lay.filter(ImageFilter.GaussianBlur(8))  # video ustida o'qilishi uchun soya
                text_c(ImageDraw.Draw(lay), (self.W / 2, lay.height / 2), row, f, color)
                paste_scaled(img, lay, (self.W / 2, y + lay.height / 2), 0.8 + 0.2 * q, clamp((t - ln["t"]) / 0.12))
                y += int(f.size * 1.2)
            y += 24

    def caption(self, img, t, c) -> None:
        """top: meme uslubidagi oq quti + qora matn; sub: pastda oq matn qora chegarali (subtitr)."""
        q = ease_back((t - c["t0"]) / 0.25)
        if c.get("pos", "sub") == "top":
            f = self.f_title
            rows = self.wrap(c["text"], f, self.W - 160)
            h = 50 + len(rows) * int(f.size * 1.25)
            box = rounded(self.W - 80, h, (255, 255, 255, 245), 26)
            bd = ImageDraw.Draw(box)
            for r, row in enumerate(rows):
                text_c(bd, (box.width / 2, 25 + (r + 0.5) * f.size * 1.25), row, f, (15, 15, 20))
            paste_scaled(img, box, (self.W / 2, c.get("y", 200) + h / 2), 0.9 + 0.1 * q)
        else:
            f = self.f_sub_big
            rows = self.wrap(c["text"], f, self.W - 140)
            lay = Image.new("RGBA", (self.W, len(rows) * int(f.size * 1.25) + 40), (0, 0, 0, 0))
            ld = ImageDraw.Draw(lay)
            for r, row in enumerate(rows):
                ld.text((self.W / 2, 20 + (r + 0.5) * f.size * 1.25), row, font=f, fill=self.accent if c.get("accent") else WHITE,
                        anchor="mm", stroke_width=6, stroke_fill=(0, 0, 0))
            paste_scaled(img, lay, (self.W / 2, c.get("y", 1480)), 0.85 + 0.15 * q, clamp((t - c["t0"]) / 0.1))

    def mini_card(self, post) -> Image.Image:
        W, H = 960, 130
        card = rounded(W, H, (24, 26, 40, 235), 26, (255, 255, 255, 30), 2)
        d = ImageDraw.Draw(card)
        d.ellipse((24, 30, 94, 100), fill=hex_rgb(post.get("color", "#E5484D")))
        text_c(d, (59, 65), post["source"][0], self.f_note_t, (255, 255, 255))
        d.text((116, 22), post["source"] + "  ·  " + post.get("meta", ""), font=self.f_note_app, fill=MUTED)
        rows = self.wrap(post["text"], self.f_note_t, W - 150)
        d.text((116, 58), rows[0] + ("…" if len(rows) > 1 else ""), font=self.f_note_t, fill=WHITE)
        if post.get("tag"):
            tw = d.textlength(post["tag"], font=self.f_note_app) + 32
            d.rounded_rectangle((W - 24 - tw, 18, W - 24, 58), 20, fill=RED)
            d.text((W - 24 - tw / 2, 38), post["tag"], font=self.f_note_app, fill=(255, 255, 255), anchor="mm")
        return card

    def fire_layer(self, t, heat) -> Image.Image:
        H = self.H
        k = np.linspace(0, 1, H)[:, None]
        flicker = 0.85 + 0.15 * math.sin(t * 23) * math.sin(t * 7.3)
        a = np.clip((k - (1 - 0.55 * heat)) / (0.55 * heat + 1e-6), 0, 1) ** 1.6 * 200 * flicker
        arr = np.zeros((H, 1, 4), np.uint8)
        arr[..., 0] = 255
        arr[..., 1] = (90 - 60 * k).astype(np.uint8)
        arr[..., 2] = 20
        arr[..., 3] = a.astype(np.uint8)
        return Image.fromarray(arr, "RGBA").resize(self.size)

    def note_card(self, n) -> Image.Image:
        W, H = 960, 150
        card = rounded(W, H, (250, 250, 252, 245), 30)
        d = ImageDraw.Draw(card)
        c = hex_rgb(n["color"])
        d.rounded_rectangle((26, 30, 116, 120), 22, fill=c)
        text_c(d, (71, 75), n["app"][0], self.f_title, (255, 255, 255))
        d.text((140, 22), n["app"].upper(), font=self.f_note_app, fill=(120, 120, 135))
        d.text((W - 30, 22), "hozir", font=self.f_note_app, fill=(150, 150, 160), anchor="ra")
        d.text((140, 56), n["title"], font=self.f_note_t, fill=(20, 20, 28))
        d.text((140, 104), n["body"], font=self.f_note_b, fill=(70, 70, 85))
        return card

    def alarm(self, img, d, t, sc, t0, t1):
        on = self.beat_pulse(t)
        img.alpha_composite(Image.new("RGBA", self.size, (170 + int(60 * on), 10, 20, 255)))
        rng = random.Random(int(t * 30))
        dx, dy = rng.uniform(-18, 18), rng.uniform(-18, 18)
        q = ease_back((t - t0) / 0.25)
        lay = Image.new("RGBA", (self.W, 700), (0, 0, 0, 0))
        text_c(ImageDraw.Draw(lay), (self.W / 2, 350), sc["text"], self.f_big, WHITE, spacing=0)
        paste_scaled(img, lay, (self.W / 2 + dx, 900 + dy), 1.4 - 0.4 * q)
        d2 = ImageDraw.Draw(img)
        text_c(d2, (self.W / 2, 1420), sc["sub"], self.f_title, (255, 220, 220))

    def pause(self, img, d, t, sc, t0, t1):
        img.alpha_composite(Image.new("RGBA", self.size, (0, 0, 0, 255)))
        d2 = ImageDraw.Draw(img)
        dots = "." * (1 + int((t - t0) / 0.25) % 3)
        d2.text((self.W / 2 - 170, self.H / 2), sc["text"] + dots, font=self.f_mono_b, fill=MUTED, anchor="lm")

    def success(self, img, d, t, sc, t0, t1):
        img.alpha_composite(self.sunset)
        d2 = ImageDraw.Draw(img)
        q = ease_back((t - t0) / 0.45)
        badge = Image.new("RGBA", (360, 360), (0, 0, 0, 0))
        bd = ImageDraw.Draw(badge)
        bd.ellipse((0, 0, 359, 359), fill=GREEN)
        bd.line([(95, 185), (155, 245), (270, 120)], fill=(255, 255, 255), width=34, joint="curve")
        paste_scaled(img, badge, (self.W / 2, 820), q)
        a = int(255 * clamp((t - t0 - 0.15) / 0.3))
        text_c(d2, (self.W / 2, 1120), sc["title"], self.f_title, WHITE + (a,))
        text_c(d2, (self.W / 2, 1210), sc["sub"], self.f_sub, (255, 230, 210, a))

    def outro(self, img, d, t, sc, t0, t1):
        p = ease_out((t - t0) / 0.4)
        up = 260 if sc.get("options") else 0  # variantlar bo'lsa matn tepaga suriladi
        d.text((self.W / 2, 700 - up), sc["kicker"], font=self.f_title, fill=self.accent + (int(255 * p),), anchor="mm")
        text_c(d, (self.W / 2, 930 - up - 40 * (1 - p)), sc["text"], self.f_huge, WHITE + (int(255 * p),), spacing=12)
        y = 1000
        for opt in sc.get("options", []):  # so'rovnoma: javobni izohda raqam bilan yozish
            if t < opt["t"]:
                break
            q = ease_back((t - opt["t"]) / 0.35)
            box = rounded(880, 120, (30, 32, 48, 255), 60, (255, 255, 255, 40), 3)
            bd = ImageDraw.Draw(box)
            bd.ellipse((22, 18, 106, 102), fill=self.accent)
            text_c(bd, (64, 60), opt["key"], self.f_note_t, (255, 255, 255))
            bd.text((135, 60), opt["text"], font=self.f_note_t, fill=WHITE, anchor="lm")
            paste_scaled(img, box, (self.W / 2, y), 0.85 + 0.15 * q, clamp((t - opt["t"]) / 0.12))
            y += 150
        ba = sc.get("button_at", t0)
        if t >= ba:
            q = ease_back((t - ba) / 0.4)
            btn = rounded(620, 130, self.accent + (255,), 65)
            text_c(ImageDraw.Draw(btn), (310, 65), sc["button"], self.f_btn, (255, 255, 255))
            paste_scaled(img, btn, (self.W / 2, y + 60 if sc.get("options") else 1300), q)

    # ---------- kadr ----------
    def render(self, t: float) -> Image.Image:
        i = max(j for j, s in enumerate(self.starts) if s <= t + 1e-6) if t >= self.starts[0] else 0
        sc = self.s["scenes"][i]
        img = self.bg.copy()
        layer = Image.new("RGBA", self.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        getattr(self, sc["type"])(img, d, t, sc, self.starts[i], self.ends[i])
        img.alpha_composite(layer)
        # Sahna almashganda qisqa chaqnash — kesish musiqa zarbiga tushadi
        dt = t - self.starts[i]
        if i > 0 and dt < 0.12 and sc["type"] not in ("pause",):
            img.alpha_composite(Image.new("RGBA", self.size, (255, 255, 255, int(110 * (1 - dt / 0.12)))))
        return img.convert("RGB")


def main() -> None:
    p = argparse.ArgumentParser(description="Musiqaga (nutqsiz) dasturlash mavzusidagi 9:16 montaj")
    p.add_argument("--story", required=True, help="Masalan storyboard_juma.json")
    p.add_argument("--audio", required=True, help="Musiqa yoki musiqali video (undan faqat ovoz olinadi)")
    p.add_argument("--out", required=True)
    p.add_argument("--preview", default="", help="Video o'rniga shu soniyalardagi kadrlarni PNG qilish, masalan 1,9,17")
    a = p.parse_args()

    story = json.loads(Path(a.story).read_text(encoding="utf-8"))
    duration = media_duration(a.audio)
    story_end = json.loads(Path(a.story).read_text(encoding="utf-8")).get("end")
    if story_end:  # masalan musiqa tugagach qolgan jimlikni kesish
        duration = min(duration, story_end)
    m = Montage(story, duration)
    fps = story.get("fps", 30)

    if a.preview:
        out_dir = Path(a.out).with_suffix("")
        out_dir.mkdir(parents=True, exist_ok=True)
        for s in a.preview.split(","):
            m.render(float(s)).save(out_dir / f"t{float(s):05.2f}.png")
        print(f"Namunalar: {out_dir}")
        return

    W, H = m.size
    cmd = [
        ffmpeg_exe(), "-y", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
        "-i", a.audio, "-map", "0:v", "-map", "1:a:0",
        "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest", a.out,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    n = int(duration * fps)
    for fi in range(n):
        proc.stdin.write(m.render(fi / fps).tobytes())
        if (fi + 1) % 60 == 0:
            print(f"{fi + 1}/{n} kadr", flush=True)
    proc.stdin.close()
    proc.wait()
    print(f"Tayyor: {a.out}")


if __name__ == "__main__":
    main()
