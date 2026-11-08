#!/usr/bin/env python3
"""Rasmlardan avtomatik YouTube video yasash (Ken Burns effekti + crossfade + musiqa)."""

import argparse
import json
import random
import sys
from pathlib import Path

from moviepy import (
    AudioFileClip,
    CompositeVideoClip,
    ImageClip,
    concatenate_videoclips,
    vfx,
    afx,
)

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}


def load_images(input_dir: Path, shuffle: bool) -> list[Path]:
    images = sorted(p for p in input_dir.iterdir() if p.suffix.lower() in IMAGE_EXTS)
    if not images:
        raise SystemExit(f"'{input_dir}' papkasida rasm topilmadi ({sorted(IMAGE_EXTS)})")
    if shuffle:
        random.shuffle(images)
    return images


def ken_burns_clip(path: Path, duration: float, size: tuple[int, int], zoom: float, fade: float):
    w, h = size
    clip = ImageClip(str(path)).with_duration(duration)

    # Ramkani to'liq qoplash uchun kattalashtirib, markazdan kesamiz
    scale = max(w / clip.w, h / clip.h) * zoom
    clip = clip.resized(scale)

    # Ken Burns: vaqt o'tishi bilan asta-sekin zoom qilish
    clip = clip.resized(lambda t: 1 + 0.08 * (t / duration))

    composed = CompositeVideoClip([clip.with_position("center")], size=size)
    composed = composed.with_effects([vfx.CrossFadeIn(fade), vfx.CrossFadeOut(fade)])
    return composed.with_duration(duration)


def build_video(
    input_dir: Path,
    output: Path,
    duration: float,
    fade: float,
    size: tuple[int, int],
    zoom: float,
    fps: int,
    music: Path | None,
    shuffle: bool,
) -> None:
    images = load_images(input_dir, shuffle)
    print(f"{len(images)} ta rasm topildi. Klip yaratilmoqda...")

    clips = [ken_burns_clip(p, duration, size, zoom, fade) for p in images]
    video = concatenate_videoclips(clips, padding=-fade, method="compose")

    if music:
        audio = AudioFileClip(str(music))
        if audio.duration > video.duration:
            audio = audio.subclipped(0, video.duration)
        audio = audio.with_effects([afx.AudioFadeOut(1)])
        video = video.with_audio(audio)

    output.parent.mkdir(parents=True, exist_ok=True)
    video.write_videofile(str(output), fps=fps, codec="libx264", audio_codec="aac")


def parse_size(value: str) -> tuple[int, int]:
    w, h = value.lower().split("x")
    return int(w), int(h)


def main() -> None:
    parser = argparse.ArgumentParser(description="Rasmlardan avtomatik video yasash")
    parser.add_argument("--input", required=True, help="Rasmlar papkasi")
    parser.add_argument("--output", default="output.mp4", help="Chiqadigan video fayli")
    parser.add_argument("--music", default=None, help="Fon musiqasi (mp3/wav), ixtiyoriy")
    parser.add_argument("--duration", type=float, default=4.0, help="Har bir rasm davomiyligi (soniya)")
    parser.add_argument("--fade", type=float, default=1.0, help="O'tish (crossfade) davomiyligi (soniya)")
    parser.add_argument("--resolution", default="1920x1080", help="Masalan: 1920x1080 yoki 1080x1920 (Shorts)")
    parser.add_argument("--vertical", action="store_true", help="Shorts uchun 1080x1920 (--resolution'ni bekor qiladi)")
    parser.add_argument("--zoom", type=float, default=1.0, help="Qo'shimcha zoom darajasi (1.0 = standart)")
    parser.add_argument("--fps", type=int, default=30)
    parser.add_argument("--shuffle", action="store_true", help="Rasmlar tartibini aralashtirish")
    args = parser.parse_args()

    size = (1080, 1920) if args.vertical else parse_size(args.resolution)

    build_video(
        input_dir=Path(args.input),
        output=Path(args.output),
        duration=args.duration,
        fade=args.fade,
        size=size,
        zoom=args.zoom,
        fps=args.fps,
        music=Path(args.music) if args.music else None,
        shuffle=args.shuffle,
    )


if __name__ == "__main__":
    main()
