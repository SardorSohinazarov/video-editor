#!/usr/bin/env python3
"""Wav2Lip natijasidan faqat og'iz/iyak qismini olib, asl tiniq rasm ustiga yumshoq maska bilan qo'yish.

Wav2Lip butun yuzni 96x96 dan kattalashtirib to'rtburchak qilib yopishtiradi: natijada yuz xira
va iyak atrofida chegara ko'rinadi. Rasm statik bo'lgani uchun asl kadr bor — harakatlanayotgan
qismni (og'iz) aniqlab, faqat shu joyni aralashtiramiz.
"""

import argparse
import subprocess
from pathlib import Path

import cv2
import imageio_ffmpeg
import numpy as np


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


def main() -> None:
    p = argparse.ArgumentParser(description="Wav2Lip og'iz qismini asl rasmga yumshoq aralashtirish")
    p.add_argument("--face", required=True, help="Asl rasm (Wav2Lip'ga berilgan)")
    p.add_argument("--raw", default="wav2lip/temp/result.avi", help="Wav2Lip xom natijasi (ovozsiz)")
    p.add_argument("--audio", required=True, help="Ovoz fayli")
    p.add_argument("--out", required=True, help="Chiqadigan mp4")
    p.add_argument("--fps", type=float, default=25)
    p.add_argument("--feather", type=int, default=28, help="Maska chetining yumshoqligi (piksel)")
    args = p.parse_args()

    orig = cv2.imread(args.face)
    frames = read_frames(Path(args.raw))
    if frames[0].shape != orig.shape:
        raise SystemExit(f"O'lcham mos emas: rasm {orig.shape}, video {frames[0].shape}")

    mask = build_mask(orig, frames, args.feather)
    core = (mask[..., 0] > 0.15) & (mask[..., 0] < 0.6)  # rang moslash uchun halqa
    orig_f = orig.astype(np.float32)
    h, w = orig.shape[:2]

    cmd = [
        imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w}x{h}", "-r", str(args.fps), "-i", "-",
        "-i", args.audio,
        "-c:v", "libx264", "-crf", "16", "-preset", "slow", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest", args.out,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    for f in frames:
        gen = f.astype(np.float32)
        # Xira og'izni biroz tiniqlashtirish
        gen = cv2.addWeighted(gen, 1.6, cv2.GaussianBlur(gen, (0, 0), 2), -0.6, 0)
        # Teri rangini asl rasmga moslash (halqadagi o'rtacha farq)
        gen += (orig_f[core].mean(0) - gen[core].mean(0))
        out = orig_f * (1 - mask) + gen * mask
        proc.stdin.write(np.clip(out, 0, 255).astype(np.uint8).tobytes())

    proc.stdin.close()
    proc.wait()
    print(f"Tayyor: {args.out} ({len(frames)} kadr)")


if __name__ == "__main__":
    main()
