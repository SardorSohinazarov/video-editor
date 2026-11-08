#!/usr/bin/env python3
"""Wav2Lip natijasidan faqat og'iz/iyak qismini olib, asl tiniq kadr ustiga yumshoq maska bilan qo'yish.

Wav2Lip butun yuzni 96x96 dan kattalashtirib to'rtburchak qilib yopishtiradi: natijada yuz xira
va iyak atrofida chegara ko'rinadi. Asl kadr bizda bor, shuning uchun faqat og'iz joyini aralashtiramiz.

Ikki rejim:
- rasm (--face photo.jpg): rasm statik, og'iz joyi kadrlar orasidagi o'zgarishdan topiladi;
- video (--face animated.mp4): bosh qimirlaydi, og'iz joyi har kadrda Wav2Lip yozgan yuz
  qutisidan (wav2lip/temp/coords.json) nisbiy holatda hisoblanadi.
"""

import argparse
import json
import subprocess
from pathlib import Path

import cv2
import imageio_ffmpeg
import numpy as np

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}

# Og'iz ellipsining yuz qutisiga nisbatan joyi (statik rasm natijasidan o'lchangan)
REL_CX, REL_CY, REL_RX, REL_RY = 0.48, 0.80, 0.28, 0.13


def read_frames(path: Path) -> list[np.ndarray]:
    cap = cv2.VideoCapture(str(path))
    frames = []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        frames.append(f)
    cap.release()
    if not frames:
        raise SystemExit(f"'{path}' dan kadr o'qib bo'lmadi")
    return frames


def build_mask(orig: np.ndarray, frames: list[np.ndarray], feather: int) -> np.ndarray:
    """Statik rasm uchun: bitta maska hamma kadrlarga."""
    h, w = orig.shape[:2]
    stack = np.stack([cv2.cvtColor(f, cv2.COLOR_BGR2GRAY) for f in frames[::2]]).astype(np.float32)

    # 1) Wav2Lip yopishtirgan to'rtburchak: asl rasmdan farq qiladigan joy
    diff = np.abs(stack.mean(0) - cv2.cvtColor(orig, cv2.COLOR_BGR2GRAY).astype(np.float32))
    ys, xs = np.where(cv2.GaussianBlur(diff, (0, 0), 3) > 6)
    bx1, bx2, by1, by2 = xs.min(), xs.max(), ys.min(), ys.max()

    # 2) Vaqt bo'yicha o'zgaradigan joy — og'iz
    std = cv2.GaussianBlur(stack.std(0), (0, 0), 4)
    my, mx = np.where(std > std.max() * 0.25)

    # Ellips harakat sohasini to'liq qoplaydi (yuqori lab ham), lekin to'rtburchak chetiga
    # yetmaydi — aks holda chegara yana chiqadi. Pastki chekka iyak chizig'idagi titrashni kesadi.
    x1 = max(mx.min() - 10, bx1 + feather)
    x2 = min(mx.max() + 10, bx2 - feather)
    y1 = max(my.min(), by1 + feather)
    y2 = min(my.max(), by2 - int(feather * 1.2))
    cx, cy = (x1 + x2) // 2, (y1 + y2) // 2
    rx, ry = (x2 - x1) // 2, (y2 - y1) // 2

    mask = np.zeros((h, w), np.float32)
    cv2.ellipse(mask, (cx, cy), (rx, ry), 0, 0, 360, 1.0, -1)
    mask = cv2.GaussianBlur(mask, (0, 0), feather / 2)
    print(f"To'rtburchak: x {bx1}-{bx2}, y {by1}-{by2}; ellips markazi ({cx},{cy}), radius {rx}x{ry}")
    return mask[..., None]


def box_mask(shape: tuple[int, int], box, feather: int) -> np.ndarray:
    """Video uchun: yuz qutisi (y1, y2, x1, x2) ichidagi og'iz ellipsi."""
    h, w = shape
    y1, y2, x1, x2 = box
    bw, bh = x2 - x1, y2 - y1
    cx, cy = x1 + REL_CX * bw, y1 + REL_CY * bh
    rx = min(REL_RX * bw, cx - x1 - feather, x2 - cx - feather)
    ry = min(REL_RY * bh, cy - y1 - feather, y2 - cy - feather * 1.2)
    mask = np.zeros((h, w), np.float32)
    cv2.ellipse(mask, (int(cx), int(cy)), (max(int(rx), 1), max(int(ry), 1)), 0, 0, 360, 1.0, -1)
    return cv2.GaussianBlur(mask, (0, 0), feather / 2)[..., None]


def smooth_boxes(boxes: np.ndarray, k: int = 9) -> np.ndarray:
    """Yuz qutisi titramasligi uchun vaqt bo'yicha o'rtacha."""
    pad = np.pad(boxes.astype(np.float32), ((k // 2, k // 2), (0, 0)), mode="edge")
    kernel = np.ones(k) / k
    return np.stack([np.convolve(pad[:, j], kernel, mode="valid") for j in range(4)], axis=1)


def load_inputs(face: str, raw: str, coords: str, feather: int):
    """(asl kadrlar, Wav2Lip kadrlari, mask_of(i) funksiyasi) qaytaradi.

    Maska har kadr uchun so'ralganda hisoblanadi — hammasini xotirada saqlash ~3 GB oladi.
    """
    gen = read_frames(Path(raw))
    if Path(face).suffix.lower() in IMAGE_EXTS:
        orig = cv2.imread(face)
        if gen[0].shape != orig.shape:
            raise SystemExit(f"O'lcham mos emas: rasm {orig.shape}, video {gen[0].shape}")
        mask = build_mask(orig, gen, feather)
        return [orig] * len(gen), gen, lambda i: mask

    origs = read_frames(Path(face))
    boxes = smooth_boxes(np.array(json.load(open(coords))))
    n = min(len(gen), len(boxes))
    origs = [origs[i % len(origs)] for i in range(n)]  # Wav2Lip ham qisqa videoni aylantiradi
    h, w = origs[0].shape[:2]
    print(f"Video rejimi: {n} kadr, yuz qutisi har kadrda kuzatiladi")
    return origs, gen[:n], lambda i: box_mask((h, w), boxes[i], feather)


def ffmpeg_writer(w: int, h: int, fps: float, audio: str, out: str) -> subprocess.Popen:
    cmd = [
        imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w}x{h}", "-r", str(fps), "-i", "-",
        "-i", audio,
        "-c:v", "libx264", "-crf", "16", "-preset", "slow", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest", out,
    ]
    return subprocess.Popen(cmd, stdin=subprocess.PIPE)


def ring_of(mask: np.ndarray) -> np.ndarray:
    """Rang moslash uchun maska chetidagi halqa."""
    m = mask[..., 0] / max(mask.max(), 1e-6)
    return (m > 0.15) & (m < 0.6)


def main() -> None:
    p = argparse.ArgumentParser(description="Wav2Lip og'iz qismini asl kadrga yumshoq aralashtirish")
    p.add_argument("--face", required=True, help="Wav2Lip'ga berilgan asl rasm yoki video")
    p.add_argument("--raw", default="wav2lip/temp/result.avi", help="Wav2Lip xom natijasi (ovozsiz)")
    p.add_argument("--coords", default="wav2lip/temp/coords.json", help="Video rejimi uchun yuz qutilari")
    p.add_argument("--audio", required=True, help="Ovoz fayli")
    p.add_argument("--out", required=True, help="Chiqadigan mp4")
    p.add_argument("--fps", type=float, default=25)
    p.add_argument("--feather", type=int, default=28, help="Maska chetining yumshoqligi (piksel)")
    args = p.parse_args()

    origs, gens, mask_of = load_inputs(args.face, args.raw, args.coords, args.feather)
    h, w = origs[0].shape[:2]
    proc = ffmpeg_writer(w, h, args.fps, args.audio, args.out)

    for i, (orig, f) in enumerate(zip(origs, gens)):
        mask = mask_of(i)
        orig_f = orig.astype(np.float32)
        gen = f.astype(np.float32)
        # Xira og'izni biroz tiniqlashtirish
        gen = cv2.addWeighted(gen, 1.6, cv2.GaussianBlur(gen, (0, 0), 2), -0.6, 0)
        # Teri rangini asl kadrga moslash (halqadagi o'rtacha farq)
        ring = ring_of(mask)
        gen += orig_f[ring].mean(0) - gen[ring].mean(0)
        out = orig_f * (1 - mask) + gen * mask
        proc.stdin.write(np.clip(out, 0, 255).astype(np.uint8).tobytes())

    proc.stdin.close()
    proc.wait()
    print(f"Tayyor: {args.out} ({len(gens)} kadr)")


if __name__ == "__main__":
    main()
