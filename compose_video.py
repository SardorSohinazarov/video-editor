#!/usr/bin/env python3
"""Gapiruvchi video ustiga mazmunga mos animatsiyalar qo'yib, vertikal (9:16) video yig'ish.

Kirish:
- gapiruvchi video (Wav2Lip/GFPGAN natijasi, oq fonli portret);
- so'z vaqtlari (make_voice.py natijasi);
- ssenariy (storyboard_*.json): har sahna qaysi so'zdan boshlanadi, kadr ko'rinishi va grafikalar.

Kadr ko'rinishlari: full (yaqin plan), split (tepada grafika, pastda odam), circle (doira avatar).
Grafikalar: name_card, terminal, timeline, ab, rec, pip, steps, pops, voice_badge, tts, summary, title, pills, cta; butun video bo'ylab so'zma-so'z subtitr.
"""

import argparse
import json
import math
import re
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from blend_mouth import ffmpeg_writer

FONTS = Path("C:/Windows/Fonts")
FPS = 25
LEAD = 0.15  # sahna so'zdan biroz oldin almashadi
TRANS = 0.45  # sahnalar orasidagi kamera o'tishi (s)

# Asl kadrdagi (900x1200) yuz markazi atrofidagi nuqta — kadr ko'rinishlari shunga nisbatan
FACE_X, FACE_Y = 450, 540


# Windows shriftlari yo'q bo'lsa (Linux) — o'rniga shunga o'xshash ochiq shriftlar
FALLBACK = {
    "segoeui.ttf": "LiberationSans-Regular.ttf",
    "segoeuib.ttf": "LiberationSans-Bold.ttf",
    "consola.ttf": "DejaVuSansMono.ttf",
    "consolab.ttf": "DejaVuSansMono-Bold.ttf",
    "georgiaz.ttf": "LiberationSerif-BoldItalic.ttf",
    "seguisym.ttf": "DejaVuSans.ttf",
}


def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    path = FONTS / name
    return ImageFont.truetype(str(path) if path.exists() else FALLBACK.get(name, name), size)


def hex_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def norm(w: str) -> str:
    # ' ’ va oʻ/gʻ dagi ʻ belgilari solishtirishda hisobga olinmaydi
    return re.sub(r"[^\w]|[ʻʼ]", "", w.lower())


# ---------------- vaqt yordamchilari ----------------

def ease_out(x: float) -> float:
    x = min(max(x, 0.0), 1.0)
    return 1 - (1 - x) ** 3


def ease_in_out(x: float) -> float:
    x = min(max(x, 0.0), 1.0)
    return 3 * x * x - 2 * x * x * x


def ease_back(x: float) -> float:
    """Sakrab chiqish (biroz kattalashib, keyin joyiga tushadi)."""
    x = min(max(x, 0.0), 1.0)
    c1 = 1.70158
    return 1 + (c1 + 1) * (x - 1) ** 3 + c1 * (x - 1) ** 2


class Timeline:
    def __init__(self, words: list[dict]):
        self.words = words

    def find(self, word: str, after: float = -1.0) -> float:
        key = norm(word)
        for w in self.words:
            if w["start"] >= after - 1e-6 and norm(w["word"]) == key:
                return w["start"]
        raise SystemExit(f"Ssenariydagi so'z matnda topilmadi: '{word}'")


# ---------------- kadr ko'rinishlari ----------------

def place(frame: np.ndarray, size, scale: float, src_pt, dst_pt, bg) -> np.ndarray:
    """Asl kadrni masshtablab, src_pt nuqtasini kanvasdagi dst_pt ga qo'yish."""
    W, H = size
    M = np.float32([[scale, 0, dst_pt[0] - src_pt[0] * scale], [0, scale, dst_pt[1] - src_pt[1] * scale]])
    return cv2.warpAffine(frame, M, (W, H), flags=cv2.INTER_CUBIC,
                          borderMode=cv2.BORDER_CONSTANT, borderValue=bg)


R_OPEN = 2400  # doira shu radiusdan katta bo'lsa — kesilmaydi (butun kadr)


def layout_params(name: str, frame_shape, size, k: float) -> np.ndarray:
    """Kadr ko'rinishi = kamera: [masshtab, src_x, src_y, dst_x, dst_y, doira_radiusi].

    Hammasi bitta ko'rinishda bo'lgani uchun sahnalar orasida qiymatlarni silliq o'tkazish mumkin
    (zoom, siljish, doiraning kichrayishi) — ikki kadrni ustma-ust qo'yish shart emas.
    k — sahna ichidagi sekin zoom uchun 0..1.
    """
    W, H = size
    fh, fw = frame_shape[:2]
    zoom = 1 + 0.04 * k
    if name == "full":
        return np.array([1.75 * zoom, FACE_X, FACE_Y + 20, W / 2, H * 0.46, R_OPEN])
    if name == "split":
        return np.array([W / fw * zoom, fw / 2, fh, W / 2, H, R_OPEN])
    if name == "circle":
        return np.array([300 / 330 * zoom, FACE_X, FACE_Y - 10, W / 2, H * 0.45, 300])
    raise SystemExit(f"Noma'lum kadr ko'rinishi: {name}")


def render_camera(frame: np.ndarray, size, bg, accent, cam: np.ndarray) -> np.ndarray:
    W, H = size
    s, sx, sy, dx, dy, r = cam
    img = place(frame, size, s, (sx, sy), (dx, dy), bg)
    if r >= R_OPEN - 1:
        return img
    cx, cy = int(W / 2), int(H * 0.45)
    mask = np.zeros((H, W), np.uint8)
    cv2.circle(mask, (cx, cy), int(r), 255, -1, cv2.LINE_AA)
    m = (mask.astype(np.float32) / 255)[..., None]
    canvas = np.full((H, W, 3), bg, np.uint8)
    img = (img * m + canvas * (1 - m)).astype(np.uint8)
    ring_a = min(max((700 - r) / 400, 0), 1)  # halqa doira kichrayganda paydo bo'ladi
    if ring_a > 0:
        ring = img.copy()
        cv2.circle(ring, (cx, cy), int(r) + 4, accent[::-1], 10, cv2.LINE_AA)
        img = cv2.addWeighted(ring, ring_a, img, 1 - ring_a, 0)
    return img


# ---------------- grafikalar (PIL, RGBA qatlam) ----------------

def paste_scaled(layer: Image.Image, img: Image.Image, center, scale: float, alpha: float = 1.0) -> None:
    if scale <= 0.01 or alpha <= 0.01:
        return
    w, h = img.size
    im = img.resize((max(1, int(w * scale)), max(1, int(h * scale))), Image.LANCZOS)
    if alpha < 1:
        a = im.getchannel("A").point(lambda v: int(v * alpha))
        im.putalpha(a)
    layer.alpha_composite(im, (int(center[0] - im.width / 2), int(center[1] - im.height / 2)))


def rounded_box(w: int, h: int, fill, radius: int = 28, outline=None, width: int = 0) -> Image.Image:
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(im).rounded_rectangle((0, 0, w - 1, h - 1), radius, fill=fill, outline=outline, width=width)
    return im


class Graphics:
    def __init__(self, accent):
        self.accent = accent
        self.f_title = font("segoeuib.ttf", 64)
        self.f_mono = font("consola.ttf", 40)
        self.f_mono_b = font("consolab.ttf", 40)
        self.f_small = font("segoeui.ttf", 30)
        self.f_pill = font("segoeuib.ttf", 50)
        self.f_head = font("segoeuib.ttf", 76)
        self.f_cta = font("georgiaz.ttf", 110)
        self.f_btn = font("segoeuib.ttf", 46)
        self.f_sym = font("seguisym.ttf", 40)
        self.f_sub = font("segoeuib.ttf", 70)
        self.f_lbl = font("segoeuib.ttf", 28)
        self.f_ab = font("segoeuib.ttf", 170)
        self.f_pop = font("segoeuib.ttf", 96)
        self.f_mono_s = font("consola.ttf", 30)
        self.f_sum = font("segoeuib.ttf", 40)
        self.f_mono_m = font("consolab.ttf", 36)
        self.f_badge = font("segoeuib.ttf", 44)
        self.top = 70  # tepadagi oynalar (terminal, rec, timeline) shu y dan boshlanadi
        self.f_tool = font("consola.ttf", 22)
        self._pip = {}
        self.media = {}  # timeline uchun: wave, thumbs, duration, words, chunks, marks (main() to'ldiradi)

    # --- ism kartochkasi ---
    def name_card(self, layer, t, it, tl):
        t0 = tl.find(it["at"])
        if t < t0:
            return
        typed_t0 = tl.find(it.get("type_at", it["at"]))
        p = ease_out((t - t0) / 0.4)
        sub = "> " + it["subtitle"][: max(0, int((t - typed_t0) * 22))]
        cursor = "_" if int(t * 2.5) % 2 == 0 else " "
        card = rounded_box(560, 190, (255, 255, 255, 235), 26, (0, 0, 0, 30), 2)
        d = ImageDraw.Draw(card)
        d.rectangle((0, 30, 8, 160), fill=self.accent)
        d.text((40, 22), it["title"], font=self.f_title, fill=(25, 25, 30))
        d.text((42, 112), sub + cursor, font=self.f_mono_b, fill=self.accent)
        x = -300 + (60 + 280 + 300) * p
        layer.alpha_composite(card, (int(x - 280), 1330))

    # --- terminal oynasi ---
    def terminal(self, layer, t, it, tl, scene_t0):
        p = ease_out((t - scene_t0) / 0.35)
        if p <= 0:
            return
        W, H = 940, 400
        box = rounded_box(W, H, (30, 31, 46, 245), 26)
        d = ImageDraw.Draw(box)
        for i, c in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
            d.ellipse((30 + i * 44, 26, 30 + i * 44 + 24, 50), fill=c)
        d.text((W / 2, 38), it.get("title", "bash"), font=self.f_small, fill=(150, 152, 170), anchor="mm")
        y = 92
        cmd = it["command"][: max(0, int((t - scene_t0 - 0.3) * 20))]
        d.text((34, y), "$", font=self.f_mono_b, fill=self.accent)
        d.text((74, y), cmd, font=self.f_mono, fill=(235, 235, 245))
        last_x, last_y = 74 + d.textlength(cmd, font=self.f_mono), y
        for ln in it["lines"]:
            lt = tl.find(ln["at"], scene_t0 - 1)
            if t < lt:
                break
            y += 68
            shown = ln["text"][: max(0, int((t - lt) * 40))]
            d.text((34, y - 2), "✓", font=self.f_sym, fill=(80, 220, 120))
            d.text((84, y), shown, font=self.f_mono, fill=(235, 235, 245))
            last_x, last_y = 84 + d.textlength(shown, font=self.f_mono), y
        if int(t * 2.5) % 2 == 0:
            d.rectangle((last_x + 6, last_y + 4, last_x + 28, last_y + 44), fill=(235, 235, 245))
        paste_scaled(layer, box, (540, self.top + H / 2 + (1 - p) * 60), 0.92 + 0.08 * p, p)

    # --- montaj stoli: yo'lakchalar birma-bir paydo bo'ladi ---
    TRACK_COLORS = {"wave": (255, 122, 26), "frames": (255, 255, 255), "words": (80, 220, 120), "subs": (170, 140, 255)}

    def timeline(self, layer, t, it, tl, scene_t0):
        p = ease_out((t - scene_t0) / 0.35)
        if p <= 0:
            return
        m = self.media
        dur = m["duration"]
        W, H = 940, 400
        X0, BW, ROW, TH = 262, 652, 78, 60  # yo'lakcha boshi, eni, qator qadami, balandligi
        box = rounded_box(W, H, (30, 31, 46, 245), 26)
        d = ImageDraw.Draw(box)
        for i, c in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
            d.ellipse((30 + i * 44, 22, 30 + i * 44 + 24, 46), fill=c)
        d.text((W / 2, 34), it.get("title", "montaj"), font=self.f_small, fill=(150, 152, 170), anchor="mm")
        d.text((W - 30, 34), f"{int(t // 60):02d}:{t % 60:04.1f}", font=self.f_tool, fill=(150, 152, 170), anchor="rm")

        first_t0 = None
        for r, tr in enumerate(it["tracks"]):
            t0 = max(tl.find(tr["at"], scene_t0 - 1), scene_t0)
            first_t0 = t0 if first_t0 is None else first_t0
            y = 70 + r * ROW
            d.rounded_rectangle((X0, y, X0 + BW, y + TH), 10, fill=(44, 46, 66))
            if t < t0:
                d.text((26, y + TH / 2), tr["label"], font=self.f_lbl, fill=(95, 97, 115), anchor="lm")
                continue
            d.text((26, y + 4), tr["label"], font=self.f_lbl, fill=(240, 240, 248))
            d.text((26, y + 36), tr.get("tool", ""), font=self.f_tool, fill=self.accent)
            kind = tr.get("kind", "words")
            col = self.TRACK_COLORS.get(kind, (255, 255, 255))
            strip = Image.new("RGBA", (BW, TH), (0, 0, 0, 0))
            sd = ImageDraw.Draw(strip)
            if kind == "wave":
                wave = m["wave"]
                step = BW / len(wave)
                for i, v in enumerate(wave):
                    h = max(3, v * (TH - 10))
                    sd.rounded_rectangle((i * step + 1, TH / 2 - h / 2, (i + 1) * step - 1, TH / 2 + h / 2), 2, fill=col)
            elif kind == "frames":
                x = 0
                for th in m["thumbs"]:
                    strip.paste(th, (x, 0))
                    x += th.width + 2
            elif kind == "words":
                for w in m["words"]:
                    x1, x2 = w["start"] / dur * BW, max(w["end"] / dur * BW, w["start"] / dur * BW + 4)
                    sd.rounded_rectangle((x1, 14, x2 - 1, TH - 14), 6, fill=col)
            else:  # subs: subtitr bo'laklari + grafika chiqadigan nuqtalar
                for ch in m["chunks"]:
                    sd.rounded_rectangle((ch["start"] / dur * BW, 30, ch["end"] / dur * BW - 2, TH - 8), 6, fill=col)
                for mt in m["marks"]:
                    cx = mt / dur * BW
                    sd.polygon([(cx, 6), (cx + 8, 14), (cx, 22), (cx - 8, 14)], fill=self.accent)
            shown = int(BW * ease_out((t - t0) / 0.8))
            if shown > 0:
                mask = rounded_box(BW, TH, (255, 255, 255, 255), 10).split()[3]
                part = Image.new("RGBA", (BW, TH), (0, 0, 0, 0))
                part.paste(strip.crop((0, 0, shown, TH)), (0, 0))
                box.paste(part, (X0, y), Image.composite(part.split()[3], Image.new("L", (BW, TH), 0), mask))
        if first_t0 is not None and t >= first_t0:  # o'ynatish chizig'i videoning haqiqiy vaqtida yuradi
            px = X0 + min(t / dur, 1.0) * BW
            d = ImageDraw.Draw(box)
            d.line((px, 60, px, 70 + len(it["tracks"]) * ROW - 12), fill=(255, 255, 255), width=3)
            d.polygon([(px - 9, 54), (px + 9, 54), (px, 68)], fill=(255, 255, 255))
        paste_scaled(layer, box, (540, self.top + H / 2 + (1 - p) * 60), 0.92 + 0.08 * p, p)

    # --- kadr ichida kichik video/rasm (masalan oldingi videoni ko'rsatish) ---
    def pip(self, layer, t, it, tl, scene_t0):
        t0 = max(tl.find(it["at"], scene_t0 - 1), scene_t0)
        t1 = tl.find(it["until"], t0) if "until" in it else t0 + it.get("duration", 4.0)
        if not (t0 <= t < t1):
            return
        w = it.get("width", 300)
        h = int(w * 16 / 9)
        key = (it["src"], w)
        if key not in self._pip:  # kerakli kadrlar bir marta o'qiladi
            frames = []
            if Path(it["src"]).suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}:
                frames.append(cv2.imread(it["src"]))
            else:
                cap = cv2.VideoCapture(it["src"])
                self._pip_fps = cap.get(cv2.CAP_PROP_FPS) or FPS
                cap.set(cv2.CAP_PROP_POS_MSEC, it.get("start", 0.0) * 1000)
                for _ in range(int((t1 - t0 + 0.5) * self._pip_fps)):
                    ok, f = cap.read()
                    if not ok:
                        break
                    frames.append(f)
                cap.release()
            if not frames or frames[0] is None:
                raise SystemExit(f"pip: faylni o'qib bo'lmadi: {it['src']}")
            self._pip[key] = [Image.fromarray(cv2.cvtColor(cv2.resize(f, (w, h), interpolation=cv2.INTER_AREA),
                                                           cv2.COLOR_BGR2RGB)).convert("RGBA") for f in frames]
        frames = self._pip[key]
        cover_t = it.get("cover_time", 1.5) if "cover" in it else 0.0
        if t - t0 < cover_t:  # avval muqova rasmi, keyin videodan parcha
            ckey = (it["cover"], w)
            if ckey not in self._pip:
                self._pip[ckey] = Image.open(it["cover"]).convert("RGBA").resize((w, h), Image.LANCZOS)
            frame = self._pip[ckey]
        else:
            frame = frames[min(int((t - t0 - cover_t) * getattr(self, "_pip_fps", FPS)), len(frames) - 1)]

        B, LBL = 8, 64  # oq ramka va pastdagi yozuv joyi
        card = rounded_box(w + 2 * B, h + 2 * B + LBL, (255, 255, 255, 255), 26, (0, 0, 0, 40), 2)
        mask = rounded_box(w, h, (255, 255, 255, 255), 20).split()[3]
        card.paste(frame, (B, B), mask)
        d = ImageDraw.Draw(card)
        cy = B + h + LBL / 2 + 2
        d.polygon([(B + 14, cy - 13), (B + 14, cy + 13), (B + 36, cy)], fill=self.accent)
        d.text((B + 48, cy), it.get("label", ""), font=self.f_lbl, fill=(25, 25, 30), anchor="lm")
        cx, cyc = it.get("pos", [1080 - 60 - (w + 2 * B) // 2, 110 + (h + 2 * B + LBL) // 2])
        a_in, a_out = ease_out((t - t0) / 0.2), ease_out((t1 - t) / 0.25)
        scale = ease_back((t - t0) / 0.4) * (0.9 + 0.1 * a_out)
        paste_scaled(layer, card.rotate(it.get("tilt", -4), resample=Image.BICUBIC, expand=True),
                     (cx + (1 - a_in) * 120, cyc), scale, min(a_in, a_out))

    # --- A/B taqqoslash: ikki kartochka, gapirayotgani jonlanadi ---
    def ab(self, layer, t, it, tl, scene_t0):
        p = ease_out((t - scene_t0) / 0.35)
        if p <= 0:
            return
        ta = max(tl.find(it["a_at"], scene_t0 - 1), scene_t0)
        tb = tl.find(it["b_at"], ta + 0.01)
        tq = tl.find(it["ask_at"], tb)
        env = self.media.get("env")
        level = float(env[min(int(t * 50), len(env) - 1)]) if env is not None and len(env) else 0.0
        W, H, CW = 940, 400, 450
        box = Image.new("RGBA", (W, H + 40), (0, 0, 0, 0))
        for k, (letter, t_on, t_off) in enumerate([("A", ta, tb), ("B", tb, tq)]):
            active, asked = t_on <= t < t_off, t >= tq
            lit = active or asked
            card = rounded_box(CW, H, (30, 31, 46, 245), 30, (*self.accent, 255) if lit else (70, 72, 95, 255), 8 if lit else 3)
            d = ImageDraw.Draw(card)
            d.text((CW / 2, 120), letter, font=self.f_ab, fill=(255, 255, 255) if lit or t < ta else (120, 122, 140), anchor="mm")
            if asked:
                bob = 6 * math.sin((t - tq) * 6 + k * 1.6)
                d.text((CW / 2, 300 + bob), "?", font=self.f_head, fill=self.accent, anchor="mm")
            else:  # ekvalayzer: faqat gapirayotgan kartochkada harakatlanadi
                n, bw = 13, 18
                x0 = CW / 2 - (n * bw + (n - 1) * 8) / 2
                for i in range(n):
                    amp = (0.25 + 0.75 * abs(math.sin(t * 9 + i * 1.7))) * level if active else 0.0
                    h = 8 + amp * 150
                    col = (*self.accent, 255) if active else (70, 72, 95, 255)
                    d.rounded_rectangle((x0 + i * (bw + 8), 300 - h / 2, x0 + i * (bw + 8) + bw, 300 + h / 2), 6, fill=col)
            scale = 1.0 + (0.04 * ease_out((t - t_on) / 0.2) if active else 0.0)
            paste_scaled(box, card, (CW / 2 + k * (W - CW), 20 + H / 2), scale, 1.0)
        paste_scaled(layer, box, (540, 50 + (H + 40) / 2 + (1 - p) * 60), 0.92 + 0.08 * p, p)
        if "question" in it and t >= tq:
            im = Image.new("RGBA", (1000, 110), (0, 0, 0, 0))
            ImageDraw.Draw(im).text((500, 55), it["question"], font=self.f_pill, fill=(25, 25, 30), anchor="mm")
            paste_scaled(layer, im, (540, 540), ease_back((t - tq) / 0.4), ease_out((t - tq) / 0.2))

    # --- ovoz yozish oynasi: REC, taymer, jonli to'lqin, maslahat yorliqlari ---
    def rec(self, layer, t, it, tl, scene_t0):
        p = ease_out((t - scene_t0) / 0.35)
        if p <= 0:
            return
        t0 = max(tl.find(it["at"], scene_t0 - 1), scene_t0)
        W, H = 940, 400
        box = rounded_box(W, H, (30, 31, 46, 245), 26)
        d = ImageDraw.Draw(box)
        for i, c in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
            d.ellipse((30 + i * 44, 22, 30 + i * 44 + 24, 46), fill=c)
        d.text((W / 2, 34), it.get("title", "ovoz yozish"), font=self.f_small, fill=(150, 152, 170), anchor="mm")
        on = t >= t0
        total = it.get("seconds", 10)
        # taymer sahna davomida 0 dan `seconds` gacha yetib boradi
        span = max(it.get("span", 5.0), 0.1)
        sec = min((t - t0) / span, 1.0) * total if on else 0.0
        if on and int(t * 2) % 2 == 0:
            d.ellipse((60, 92, 96, 128), fill=(255, 70, 60))
        d.text((112, 110), "REC", font=self.f_lbl, fill=(255, 255, 255) if on else (95, 97, 115), anchor="lm")
        d.text((W - 60, 110), f"00:{int(sec):02d} / 00:{total:02d}", font=self.f_mono, fill=(235, 235, 245), anchor="rm")
        env = self.media.get("env")
        n, bw, gap = 46, 12, 6
        x0 = (W - (n * bw + (n - 1) * gap)) / 2
        filled = int(n * sec / total)
        for i in range(n):  # to'lqin chapdan o'ngga "yoziladi"
            if i < filled and env is not None and len(env):
                v = float(env[min(int((t0 + i / n * span) * 50), len(env) - 1)])
                h, col = 10 + v * 120, (*self.accent, 255)
            else:
                h, col = 6, (70, 72, 95, 255)
            d.rounded_rectangle((x0 + i * (bw + gap), 215 - h / 2, x0 + i * (bw + gap) + bw, 215 + h / 2), 5, fill=col)
        d.rounded_rectangle((60, 296, W - 60, 304), 4, fill=(70, 72, 95))
        d.rounded_rectangle((60, 296, 60 + (W - 120) * sec / total, 304), 4, fill=self.accent)
        x = 60
        for tip in it.get("tips", []):
            tt = tl.find(tip["at"], scene_t0 - 1)
            tw = int(d.textlength(tip["text"], font=self.f_lbl)) + 44
            if t >= tt:
                d.rounded_rectangle((x, 330, x + tw, 380), 25, fill=(*self.accent, 255))
                d.text((x + tw / 2, 354), tip["text"], font=self.f_lbl, fill=(255, 255, 255), anchor="mm")
            x += tw + 16
        paste_scaled(layer, box, (540, self.top + H / 2 + (1 - p) * 60), 0.92 + 0.08 * p, p)

    # --- qadam ko'rsatkichi: tepada 1-2-3, joriy qadam yonadi, o'tgani belgilanadi ---
    def steps(self, layer, t, it, tl, scene_t0):
        t_show = tl.find(it["show_at"])
        if t < t_show:
            return
        times, after = [], t_show
        for st in it["steps"]:
            after = tl.find(st["at"], after)
            times.append(after)
        t_done = tl.find(it["done_at"], times[-1])
        t_hide = tl.find(it["hide_at"], t_done)
        if t >= t_hide + 0.3:
            return
        a = min(ease_out((t - t_show) / 0.35), ease_out((t_hide + 0.3 - t) / 0.3))
        n, R, GAP = len(times), 30, 150
        W, H = (n - 1) * GAP + 2 * R + 220, 84
        bar = rounded_box(W, H, (30, 31, 46, 235), 42)
        d = ImageDraw.Draw(bar)
        d.text((30, H / 2), "QADAM", font=self.f_lbl, fill=(150, 152, 170), anchor="lm")
        x0, cy = 190, H / 2
        for i in range(n - 1):
            x1, x2 = x0 + i * GAP + R, x0 + (i + 1) * GAP - R
            d.line((x1 + 6, cy, x2 - 6, cy), fill=(70, 72, 95), width=6)
            done = t >= (times[i + 1] if i + 1 < n else t_done)
            if done:
                k = ease_out((t - times[i + 1]) / 0.4)
                d.line((x1 + 6, cy, x1 + 6 + (x2 - x1 - 12) * k, cy), fill=self.accent, width=6)
        for i, ti in enumerate(times):
            cx = x0 + i * GAP
            nxt = times[i + 1] if i + 1 < n else t_done
            if t >= nxt:  # o'tilgan
                d.ellipse((cx - R, cy - R, cx + R, cy + R), fill=self.accent)
                draw_check(d, (cx, cy), 13, (255, 255, 255))
            elif t >= ti:  # joriy
                pulse = 1 + 0.12 * ease_back((t - ti) / 0.35) * (1 - ease_out((t - ti - 0.35) / 0.3))
                r = R * pulse
                d.ellipse((cx - r - 7, cy - r - 7, cx + r + 7, cy + r + 7), outline=(*self.accent, 120), width=4)
                d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=self.accent)
                d.text((cx, cy + 1), str(i + 1), font=self.f_lbl, fill=(255, 255, 255), anchor="mm")
            else:  # hali kelmagan
                d.ellipse((cx - R, cy - R, cx + R, cy + R), outline=(95, 97, 115), width=4)
                d.text((cx, cy + 1), str(i + 1), font=self.f_lbl, fill=(150, 152, 170), anchor="mm")
        paste_scaled(layer, bar, (540, it.get("y", 52) + (1 - a) * -40), 0.95 + 0.05 * a, a)

    # --- otilib chiqadigan kalit so'zlar ---
    def pops(self, layer, t, it, tl, scene_t0):
        for pp in it["items"]:
            t0 = tl.find(pp["at"], pp.get("after", -1.0))
            dur = pp.get("dur", 1.4)
            if not (t0 <= t < t0 + dur):
                continue
            txt = pp["text"]
            tw = int(ImageDraw.Draw(Image.new("RGBA", (1, 1))).textlength(txt, font=self.f_pop))
            im = rounded_box(tw + 90, 150, (*self.accent, 255), 34)
            ImageDraw.Draw(im).text(((tw + 90) / 2, 72), txt, font=self.f_pop, fill=(255, 255, 255), anchor="mm")
            tilt = pp.get("tilt", -3)
            im = im.rotate(tilt, resample=Image.BICUBIC, expand=True)
            k_in, k_out = ease_back((t - t0) / 0.3), ease_out((t0 + dur - t) / 0.2)
            paste_scaled(layer, im, (540, pp.get("y", 1480)), k_in * (0.85 + 0.15 * k_out), min(ease_out((t - t0) / 0.1), k_out))

    # --- hook: "KLON OVOZ" belgisi, ovozga qarab harakatlanadi ---
    def voice_badge(self, layer, t, it, tl, scene_t0):
        t0 = tl.find(it["at"])
        t1 = tl.find(it["until"], t0)
        if not (t0 <= t < t1 + 0.25):
            return
        env = self.media.get("env")
        level = float(env[min(int(t * 50), len(env) - 1)]) if env is not None and len(env) else 0.0
        nb, bw = 7, 12
        label = it.get("text", "KLON OVOZ")
        tw = ImageDraw.Draw(Image.new("RGBA", (1, 1))).textlength(label, font=self.f_badge)
        W, H = int(34 + nb * (bw + 7) + 14 + tw + 40), 104  # eni yozuvga qarab
        im = rounded_box(W, H, (30, 31, 46, 240), 52, (*self.accent, 255), 5)
        d = ImageDraw.Draw(im)
        for i in range(nb):
            h = 10 + (0.3 + 0.7 * abs(math.sin(t * 11 + i * 1.9))) * level * 62
            x = 34 + i * (bw + 7)
            d.rounded_rectangle((x, H / 2 - h / 2, x + bw, H / 2 + h / 2), 5, fill=self.accent)
        d.text((34 + nb * (bw + 7) + 14, H / 2 + 2), label, font=self.f_badge,
               fill=(255, 255, 255), anchor="lm")
        hit = 0.0
        if "hit_at" in it:
            th = tl.find(it["hit_at"], t0)
            if th <= t < th + 0.45:
                hit = math.sin(math.pi * (t - th) / 0.45)
        a = min(ease_out((t - t0) / 0.25), ease_out((t1 + 0.25 - t) / 0.25))
        x, y = it.get("pos", [540, 1470])
        paste_scaled(layer, im, (x, y), ease_back((t - t0) / 0.4) * (1 + 0.18 * hit), a)

    # --- 3-qadam: namuna + matn -> model -> klon ovoz ---
    def tts(self, layer, t, it, tl, scene_t0):
        p = ease_out((t - scene_t0) / 0.35)
        if p <= 0:
            return
        f = lambda k: max(tl.find(it[k], scene_t0 - 1), scene_t0)
        tA, tB, tC, tD = f("ref_at"), f("text_at"), f("model_at"), f("out_at")
        W, H = 940, 400
        box = rounded_box(W, H, (30, 31, 46, 245), 26)
        d = ImageDraw.Draw(box)
        for i, c in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
            d.ellipse((30 + i * 44, 22, 30 + i * 44 + 24, 46), fill=c)
        d.text((W / 2, 34), it.get("title", "klonlash"), font=self.f_small, fill=(150, 152, 170), anchor="mm")
        dim, white, acc = (70, 72, 95), (235, 235, 245), self.accent
        env = self.media.get("env")
        wave = lambda i: float(env[(i * 37 + 11) % len(env)]) if env is not None and len(env) else 0.5

        # chap: namuna (ovozim.wav) va matn
        on = t >= tA
        d.rounded_rectangle((36, 74, 420, 140), 18, fill=(44, 46, 66), outline=acc if on else dim, width=3)
        for i in range(9):
            h = 6 + (wave(i) * 34 if on else 0)
            d.rounded_rectangle((56 + i * 13, 107 - h / 2, 64 + i * 13, 107 + h / 2), 3, fill=acc if on else dim)
        d.text((190, 107), it.get("ref_name", "ovozim.wav"), font=self.f_mono_s, fill=white if on else dim, anchor="lm")
        on = t >= tB
        d.rounded_rectangle((36, 156, 420, 290), 18, fill=(44, 46, 66), outline=acc if on else dim, width=3)
        if on:
            full = it.get("text", "Salom! Bu mening\nklon ovozim.")
            shown = full[:int((t - tB) * 20)]
            d.multiline_text((56, 174), shown + ("_" if int(t * 2.5) % 2 == 0 else ""), font=self.f_mono_s,
                             fill=white, spacing=10)
        else:
            d.text((56, 174), it.get("text_name", "matn.txt"), font=self.f_mono_s, fill=dim)

        # o'rta: model
        on = t >= tC
        cx, cy = 492, 182
        d.line((432, cy, 540, cy), fill=acc if on else dim, width=6)
        d.polygon([(540, cy - 16), (562, cy), (540, cy + 16)], fill=acc if on else dim)
        d.text((cx, cy - 46), "AI", font=self.f_lbl, fill=white if on else dim, anchor="mm")
        if on and t < tD:
            for i in range(3):
                k = 0.5 + 0.5 * math.sin((t - tC) * 9 - i * 1.2)
                d.ellipse((cx - 30 + i * 22, cy + 30, cx - 18 + i * 22, cy + 42), fill=(*acc, int(90 + 165 * k)))

        # o'ng: klon ovoz
        on = t >= tD
        d.rounded_rectangle((574, 74, 904, 290), 18, fill=(44, 46, 66), outline=acc if on else dim, width=3)
        n = 16
        shown = int(n * ease_out((t - tD) / 1.2)) if on else 0
        for i in range(n):
            h = 8 + (wave(i + 40) * 100 if i < shown else 0)
            d.rounded_rectangle((600 + i * 18, 160 - h / 2, 610 + i * 18, 160 + h / 2), 4, fill=acc if i < shown else dim)
        d.text((600, 250), it.get("out_name", "klon.wav"), font=self.f_mono_s, fill=white if on else dim, anchor="lm")
        if on and t >= tD + 1.2:
            d.ellipse((846, 232, 882, 268), fill=(39, 201, 63))
            draw_check(d, (864, 250), 10, (255, 255, 255))

        # pastki holat qatori
        if t >= tC:
            k = min((t - tC) / max(tD - tC, 0.3), 1.0)
            d.rounded_rectangle((36, 330, 904, 342), 6, fill=(70, 72, 95))
            d.rounded_rectangle((36, 330, 36 + 868 * k, 342), 6, fill=acc)
            msg = it.get("done", "tayyor: sizning ovozingizda") if t >= tD else it.get("busy", "OmniVoice ishlayapti...")
            d.text((36, 372), msg, font=self.f_tool, fill=(150, 152, 170), anchor="lm")
        paste_scaled(layer, box, (540, self.top + H / 2 + (1 - p) * 60), 0.92 + 0.08 * p, p)

    # --- oxirida yig'ma ro'yxat ---
    def summary(self, layer, t, it, tl, scene_t0):
        p = ease_out((t - scene_t0) / 0.35)
        if p <= 0:
            return
        W, H = 940, 470
        box = rounded_box(W, H, (30, 31, 46, 245), 26)
        d = ImageDraw.Draw(box)
        t_warn = max(tl.find(it["warn_at"], scene_t0 - 1), scene_t0)
        if t >= t_warn:
            tw = d.textlength(it["warn"], font=self.f_badge)
            k = ease_out((t - t_warn) / 0.3)
            d.rounded_rectangle((36, 30, 36 + tw + 100, 104), 37, fill=(*self.accent, int(255 * k)))
            d.ellipse((52, 45, 96, 89), fill=(255, 255, 255))
            d.text((74, 67), "!", font=self.f_badge, fill=self.accent, anchor="mm")
            d.text((112, 68), it["warn"], font=self.f_badge, fill=(255, 255, 255), anchor="lm")
        y = 140
        for i, ln in enumerate(it["lines"]):
            ti = (max(tl.find(ln["at"], scene_t0 - 1), scene_t0) if "at" in ln
                  else t_warn + it.get("first", 0.5) + i * it.get("stagger", 0.45))
            if t >= ti:
                k = ease_out((t - ti) / 0.3)
                x = 36 + (1 - k) * 40
                d.ellipse((x, y, x + 48, y + 48), fill=(*self.accent, int(255 * k)))
                draw_check(d, (x + 24, y + 24), 12, (255, 255, 255))
                fnt = self.f_mono_m if ln.get("mono") else self.f_sum
                d.text((x + 70, y + 25), ln["text"], font=fnt, fill=(235, 235, 245, int(255 * k)), anchor="lm")
            y += 76
        paste_scaled(layer, box, (540, self.top + H / 2 + (1 - p) * 60), 0.92 + 0.08 * p, p)

    # --- sarlavha ---
    def title(self, layer, t, it, tl, scene_t0):
        t0 = max(tl.find(it["at"], scene_t0 - 1), scene_t0)
        if t < t0:
            return
        im = Image.new("RGBA", (1000, 120), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((500, 60), it["text"], font=self.f_head, fill=(25, 25, 30), anchor="mm")
        paste_scaled(layer, im, (540, 210), ease_back((t - t0) / 0.4), ease_out((t - t0) / 0.2))

    # --- yorliqlar (doira atrofida) ---
    PILL_POS = [(230, 470), (850, 540), (210, 1190), (870, 1120), (540, 1330)]

    def pills(self, layer, t, it, tl, scene_t0):
        for (x, y), pl in zip(self.PILL_POS, it["pills"]):
            t0 = tl.find(pl["at"], scene_t0 - 1)
            if t < t0:
                continue
            tw = int(ImageDraw.Draw(Image.new("RGBA", (1, 1))).textlength(pl["text"], font=self.f_pill))
            im = rounded_box(tw + 70, 96, (*self.accent, 255), 48)
            ImageDraw.Draw(im).text(((tw + 70) / 2, 46), pl["text"], font=self.f_pill, fill=(255, 255, 255), anchor="mm")
            paste_scaled(layer, im, (x, y), ease_back((t - t0) / 0.35), ease_out((t - t0) / 0.15))

    # --- obuna chaqirig'i ---
    def cta(self, layer, t, it, tl, scene_t0):
        t0 = tl.find(it["at"], scene_t0 - 1)
        if t < t0:
            return
        txt = Image.new("RGBA", (1060, 170), (0, 0, 0, 0))
        ImageDraw.Draw(txt).text((530, 85), it["text"], font=self.f_cta, fill=(255, 255, 255), anchor="mm",
                                 stroke_width=5, stroke_fill=(30, 30, 35))
        paste_scaled(layer, txt, (540, 1410), ease_back((t - t0) / 0.45), ease_out((t - t0) / 0.2))

        tc = tl.find(it["click_at"], t0)
        clicked = t >= tc
        label = it["done"] if clicked else it["button"]
        fill = (90, 90, 95, 255) if clicked else (230, 33, 23, 255)
        tw = int(ImageDraw.Draw(Image.new("RGBA", (1, 1))).textlength(label, font=self.f_btn))
        bw = tw + 150
        btn = rounded_box(bw, 110, fill, 55)
        d = ImageDraw.Draw(btn)
        if clicked:
            draw_check(d, (48, 55), 20, (255, 255, 255))
        else:
            shake = 6 * math.sin(t * 40) if t0 + 0.4 < t < tc else 0  # bosilguncha qo'ng'iroq silkinadi
            draw_bell(d, (54 + shake, 55), 22, (255, 255, 255))
        d.text((bw / 2 + 28, 53), label, font=self.f_btn, fill=(255, 255, 255), anchor="mm")
        press = 1 - 0.08 * math.sin(math.pi * min(max((t - tc) / 0.25, 0), 1)) if clicked else 1
        bt0 = t0 + 0.3
        if t >= bt0:
            paste_scaled(layer, btn, (540, 1545), ease_back((t - bt0) / 0.4) * press, ease_out((t - bt0) / 0.2))
            if clicked and t < tc + 0.6:  # bosish izi
                r = int(30 + 90 * (t - tc) / 0.6)
                ring = Image.new("RGBA", (2 * r + 8, 2 * r + 8), (0, 0, 0, 0))
                a = int(200 * (1 - (t - tc) / 0.6))
                ImageDraw.Draw(ring).ellipse((4, 4, 2 * r + 4, 2 * r + 4), outline=(255, 255, 255, a), width=6)
                layer.alpha_composite(ring, (640 - r, 1555 - r))

    # --- subtitr ---
    def subtitles(self, layer, t, chunks, replace, on_light: bool):
        """on_light — fon oq bo'lsa (doira sahnasi) qora matn, aks holda oq matn qora chegarali."""
        for ch in chunks:
            if ch["start"] - 0.05 <= t < ch["end"]:
                break
        else:
            return
        words = [replace.get(norm(w["word"]), w["word"]) for w in ch["words"]]
        d = ImageDraw.Draw(layer)
        widths = [d.textlength(w, font=self.f_sub) for w in words]
        space = d.textlength(" ", font=self.f_sub)
        x = 540 - (sum(widths) + space * (len(words) - 1)) / 2
        pop = ease_back((t - ch["start"]) / 0.25)
        y = 1730 + (1 - pop) * 20
        # Faqat oxirgi boshlangan so'z rangli (so'zlar vaqti bir-birini qoplashi mumkin)
        active_i = max((i for i, w in enumerate(ch["words"]) if w["start"] <= t), default=-1)
        base = (30, 30, 35) if on_light else (255, 255, 255)
        stroke = dict(stroke_width=0) if on_light else dict(stroke_width=7, stroke_fill=(20, 20, 25))
        for i, (w, wd) in enumerate(zip(words, widths)):
            color = self.accent if i == active_i else base
            d.text((x, y), w, font=self.f_sub, fill=color, anchor="ls", **stroke)
            x += wd + space


def draw_check(d: ImageDraw.ImageDraw, c, s: int, color) -> None:
    x, y = c
    d.line([(x - s, y), (x - s * 0.3, y + s * 0.7), (x + s, y - s * 0.8)], fill=color, width=max(3, s // 3), joint="curve")


def draw_bell(d: ImageDraw.ImageDraw, c, s: int, color) -> None:
    x, y = c
    d.pieslice((x - s * 0.8, y - s, x + s * 0.8, y + s * 0.6), 180, 360, fill=color)
    d.rectangle((x - s * 0.8, y - s * 0.2, x + s * 0.8, y + s * 0.5), fill=color)
    d.polygon([(x - s * 1.1, y + s * 0.75), (x - s * 0.8, y + s * 0.3), (x + s * 0.8, y + s * 0.3),
               (x + s * 1.1, y + s * 0.75)], fill=color)
    d.ellipse((x - s * 0.25, y + s * 0.75, x + s * 0.25, y + s * 1.15), fill=color)


def audio_envelope(path: str, bars: int = 130) -> list[float]:
    """Ovozning to'lqin shakli (0..1), timeline yo'lakchasi uchun."""
    import subprocess
    import imageio_ffmpeg
    raw = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-i", path, "-ac", "1", "-ar", "8000",
                          "-f", "s16le", "-"], capture_output=True, check=True).stdout
    x = np.abs(np.frombuffer(raw, dtype=np.int16).astype(np.float32))
    if not len(x):
        return [0.0] * bars
    env = np.array([seg.mean() if len(seg) else 0.0 for seg in np.array_split(x, bars)])
    return list(np.sqrt(env / max(env.max(), 1.0)))


def frame_thumbs(frames: list, n: int = 11, size: int = 58) -> list:
    """Videodan teng oraliqda olingan yuz kadrlari (timeline yo'lakchasi uchun)."""
    out = []
    for i in range(n):
        f = frames[min(int((i + 0.5) / n * len(frames)), len(frames) - 1)]
        h, w = f.shape[:2]
        half = min(w, h) * 0.30
        cx, cy = FACE_X * w / 900, FACE_Y * h / 1200
        x1, y1 = int(max(cx - half, 0)), int(max(cy - half, 0))
        crop = f[y1:int(min(cy + half, h)), x1:int(min(cx + half, w))]
        im = Image.fromarray(cv2.cvtColor(crop, cv2.COLOR_BGR2RGB)).resize((size, size + 2), Image.LANCZOS)
        out.append(im.convert("RGBA"))
    return out


def sound_events(story: dict, tl, starts: list) -> list:
    """Grafikalar paydo bo'ladigan paytlar -> tovush effekti turi (whoosh/pop/tick/click/boom)."""
    ev = []
    f = lambda w, after=-1.0: tl.find(w, after)
    for i, (sc, st) in enumerate(zip(story["scenes"], starts)):
        if i:
            ev.append((st, "whoosh"))
        for it in sc["items"]:
            k, a0 = it["type"], st - 1
            if k in ("title", "pip"):
                ev.append((max(f(it["at"], a0), st), "pop" if k == "title" else "whoosh"))
            for key in ("lines", "pills", "tips", "tracks"):
                for x in it.get(key, []):
                    if "at" in x:
                        ev.append((max(f(x["at"], a0), st), "tick" if key != "pills" else "pop"))
            if k == "cta":
                t0 = f(it["at"], a0)
                ev += [(t0, "whoosh"), (f(it["click_at"], t0), "click")]
            if k == "tts":
                ev += [(max(f(it[x], a0), st), "tick") for x in ("ref_at", "text_at", "model_at")]
                ev.append((max(f(it["out_at"], a0), st), "pop"))
            if k == "summary":
                tw = max(f(it["warn_at"], a0), st)
                ev.append((tw, "pop"))
                for j, ln in enumerate(it["lines"]):
                    ev.append((max(f(ln["at"], a0), st) if "at" in ln else tw + it.get("first", 0.5) + j * it.get("stagger", 0.45), "tick"))
    for it in story.get("overlays", []):
        k = it["type"]
        if k == "voice_badge":
            t0 = f(it["at"])
            ev.append((t0, "pop"))
            if "hit_at" in it:
                ev.append((f(it["hit_at"], t0), "boom"))
        if k == "steps":
            t = f(it["show_at"])
            ev.append((t, "whoosh"))
            for st_ in it["steps"]:
                t = f(st_["at"], t)
                ev.append((t, "tick"))
        if k == "pops":
            ev += [(f(x["at"], x.get("after", -1.0)), "pop") for x in it["items"]]
    for pu in story.get("punches", []):
        ev.append((f(pu["at"], pu.get("after", -1.0)), "boom" if pu.get("boom") else "whoosh"))
    ev.sort()
    out = []
    for t, k in ev:  # bir-biriga juda yaqin tovushlarni tashlab yuborish
        if not out or t - out[-1][0] > 0.09:
            out.append((t, k))
    return out


def make_chunks(words: list[dict], max_chars: int = 20, gap: float = 0.35) -> list[dict]:
    """So'zlarni subtitr bo'laklariga ajratish (pauza yoki uzunlik bo'yicha)."""
    chunks, cur = [], []
    for i, w in enumerate(words):
        if cur and (len(" ".join(x["word"] for x in cur + [w])) > max_chars or w["start"] - cur[-1]["end"] > gap):
            chunks.append(cur)
            cur = []
        cur.append(w)
    if cur:
        chunks.append(cur)
    out = []
    for i, c in enumerate(chunks):
        end = c[-1]["end"] + 0.35
        if i + 1 < len(chunks):
            end = min(end, chunks[i + 1][0]["start"])
        out.append({"words": c, "start": c[0]["start"], "end": end})
    return out


def main() -> None:
    p = argparse.ArgumentParser(description="Gapiruvchi video + mazmunga mos animatsiyalar (9:16)")
    p.add_argument("--video", required=True, help="Gapiruvchi video (masalan talking_portrait_v4.mp4)")
    p.add_argument("--words", required=True, help="So'z vaqtlari (make_voice.py)")
    p.add_argument("--story", required=True, help="Ssenariy JSON")
    p.add_argument("--audio", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--preview", default="", help="Faqat shu soniyalardagi kadrlarni PNG qilib saqlash, masalan 2,7,15,24")
    args = p.parse_args()

    story = json.loads(Path(args.story).read_text(encoding="utf-8"))
    words = json.loads(Path(args.words).read_text(encoding="utf-8"))
    size = tuple(story.get("size", [1080, 1920]))
    accent = hex_rgb(story.get("accent", "#FF7A1A"))
    replace = {norm(k): v for k, v in story.get("replace", {}).items()}
    tl = Timeline(words)
    gfx = Graphics(accent)
    chunks = make_chunks(words)

    cap = cv2.VideoCapture(args.video)
    frames = []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        frames.append(f)
    cap.release()
    corner = frames[0][:20, :20].reshape(-1, 3).mean(0)
    bg = tuple(int(v) for v in corner)  # BGR — portret foni bilan bir xil rang

    # Sahna vaqtlari
    starts, after = [], -1.0
    for sc in story["scenes"]:
        s = tl.find(sc["from"], after)
        starts.append(0.0 if not starts else max(0.0, s - LEAD))
        after = s
    duration = max(words[-1]["end"] + 1.0, len(frames) / FPS)
    ends = starts[1:] + [duration]

    gfx.top = story.get("top", 70)
    all_items = [it for sc in story["scenes"] for it in sc["items"]] + story.get("overlays", [])
    if any(it["type"] in ("timeline", "ab", "rec", "voice_badge", "tts") for it in all_items):
        marks = []
        for sc, st0 in zip(story["scenes"], starts):
            for it in sc["items"]:
                for sub in [it] + it.get("lines", []) + it.get("pills", []) + it.get("tracks", []):
                    if "at" in sub:
                        marks.append(tl.find(sub["at"], st0 - 1))
        gfx.media = {"wave": audio_envelope(args.audio), "thumbs": frame_thumbs(frames), "duration": words[-1]["end"],
                     "words": words, "chunks": chunks, "marks": sorted(set(marks)),
                     "env": np.array(audio_envelope(args.audio, bars=int(duration * 50)))}

    punches = [(pu, tl.find(pu["at"], pu.get("after", -1.0))) for pu in story.get("punches", [])]

    def scene_at(t):
        for i in range(len(starts)):
            if starts[i] <= t < ends[i]:
                return i
        return len(starts) - 1

    def render(t: float) -> np.ndarray:
        frame = frames[min(int(t * FPS), len(frames) - 1)]
        i = scene_at(t)
        sc = story["scenes"][i]
        k = (t - starts[i]) / max(ends[i] - starts[i], 1e-3)
        cam = layout_params(sc["layout"], frame.shape, size, k)
        if i > 0 and t - starts[i] < TRANS:  # oldingi sahnadan kamera silliq o'tadi
            lin = (t - starts[i]) / TRANS
            prev = layout_params(story["scenes"][i - 1]["layout"], frame.shape, size, 1.0)
            target_r = cam[5]
            cam = prev + (cam - prev) * ease_in_out(lin)
            # Doira yopilayotganda tez kichrayadi, ochilayotganda oxirida ochiladi —
            # shunda rasmning kesilgan chetlari ko'rinmaydi
            ar = ease_out(lin) if target_r < prev[5] else lin ** 2
            cam[5] = prev[5] + (target_r - prev[5]) * ar
        if sc["layout"] != "split":  # kamera zarbasi: muhim so'zda yuzga keskin yaqinlashish
            for pu, tp in punches:
                if tp <= t < tp + pu.get("dur", 0.9):
                    x = (t - tp) / pu.get("dur", 0.9)
                    cam = cam.copy()
                    cam[0] *= 1 + pu.get("amount", 0.12) * min(ease_out(x / 0.15), 1.0) * (1 - ease_in_out(max(x - 0.55, 0) / 0.45))
        img = render_camera(frame, size, bg, accent, cam)

        layer = Image.new("RGBA", size, (0, 0, 0, 0))
        for it in sc["items"]:
            kind = it["type"]
            if kind == "name_card":
                gfx.name_card(layer, t, it, tl)
            else:  # grafikalar kamera to'xtagandan keyin chiqadi
                getattr(gfx, kind)(layer, t, it, tl, starts[i] + (TRANS if i else 0))
        for it in story.get("overlays", []):  # butun video bo'ylab (sahnaga bog'liq emas)
            getattr(gfx, it["type"])(layer, t, it, tl, 0.0)
        if sc.get("subtitles", True):
            # Subtitr ostidagi fon och bo'lsa qora matn, aks holda oq matn
            under = img[1650:1760, 240:840]
            on_light = float(cv2.cvtColor(under, cv2.COLOR_BGR2GRAY).mean()) > 170
            gfx.subtitles(layer, t, chunks, replace, on_light=on_light)

        base = Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB)).convert("RGBA")
        base.alpha_composite(layer)
        return cv2.cvtColor(np.array(base.convert("RGB")), cv2.COLOR_RGB2BGR)

    if args.preview:
        out_dir = Path(args.out).with_suffix("")
        out_dir.mkdir(parents=True, exist_ok=True)
        for s in args.preview.split(","):
            cv2.imwrite(str(out_dir / f"t{float(s):05.1f}.png"), render(float(s)))
        print(f"Namunalar: {out_dir}")
        return

    n = int(duration * FPS)
    audio_out = args.audio
    snd = story.get("sound")
    if snd:  # tovush effektlari + fon musiqasi
        import tempfile
        sys.path.insert(0, str(Path(__file__).resolve().parent / "tools"))
        import soundtrack
        audio_out = str(Path(tempfile.gettempdir()) / f"mix_{Path(args.out).stem}.wav")
        events = sound_events(story, tl, starts)
        soundtrack.build(args.audio, events, duration, audio_out, snd)
        print(f"Tovush: {len(events)} effekt, musiqa: {snd.get('music', True)}", flush=True)
    proc = ffmpeg_writer(size[0], size[1], FPS, audio_out, args.out)
    for fi in range(n):
        proc.stdin.write(render(fi / FPS).tobytes())
        if (fi + 1) % 100 == 0:
            print(f"{fi + 1}/{n} kadr", flush=True)
    proc.stdin.close()
    proc.wait()
    print(f"Tayyor: {args.out}")


if __name__ == "__main__":
    main()
