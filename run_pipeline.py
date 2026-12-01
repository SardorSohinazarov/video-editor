#!/usr/bin/env python3
"""Matn + foto -> tayyor 9:16 video: README'dagi barcha qadamlarni ketma-ket ishga tushiradi.

Misol:
    .venv\\Scripts\\python.exe run_pipeline.py --name clone --photo photo.jpg

`--name clone` bo'lsa `clone_script.txt` va `storyboard_clone.json` olinadi, oraliq fayllar
`build/clone/` ga, natija `clone_shorts.mp4` ga yoziladi. Tayyor bo'lgan qadam qayta ishlamaydi;
biror qadamni qaytadan qilish uchun uning faylini o'chiring yoki `--force` bering.
"""

import argparse
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PY = sys.executable
DRIVING_SRC = ROOT / "liveportrait" / "assets" / "examples" / "driving" / "d13.mp4"


def ffmpeg_exe() -> str:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def run(cmd: list, cwd: Path = ROOT) -> None:
    print("\n>>> " + " ".join(str(c) for c in cmd), flush=True)
    subprocess.run([str(c) for c in cmd], cwd=cwd, check=True)


def duration(path: Path) -> float:
    out = subprocess.run([ffmpeg_exe(), "-i", str(path)], capture_output=True, text=True).stderr
    m = re.search(r"Duration: (\d+):(\d+):(\d+\.?\d*)", out)
    if not m:
        raise SystemExit(f"Uzunlikni aniqlab bo'lmadi: {path}")
    h, mi, s = m.groups()
    return int(h) * 3600 + int(mi) * 60 + float(s)


def loop_motion(cycle: Path, out: Path, seconds: float, fps: int = 25, blend: int = 6) -> None:
    """Bir sikllik harakat videosini kerakli uzunlikkacha takrorlash (sikl oxiri boshiga silliq ulanadi)."""
    import cv2
    import numpy as np
    cap = cv2.VideoCapture(str(cycle))
    frames = []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        frames.append(f)
    cap.release()
    if not frames:
        raise SystemExit(f"Harakat sikli o'qilmadi: {cycle}")
    n = len(frames)
    for k in range(blend):  # oxirgi kadrlar birinchi kadrga asta o'tadi - takrorlashda sakrash bo'lmaydi
        w = (k + 1) / (blend + 1)
        frames[n - blend + k] = cv2.addWeighted(frames[n - blend + k], 1 - w, frames[0], w, 0)
    h, w_ = frames[0].shape[:2]
    out.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.Popen([ffmpeg_exe(), "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w_}x{h}",
                             "-r", str(fps), "-i", "-", "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", str(out)],
                            stdin=subprocess.PIPE)
    for i in range(int(seconds * fps)):
        proc.stdin.write(frames[i % n].tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise SystemExit("ffmpeg harakat videosini yoza olmadi")


def step(title: str, out: Path, force: bool, fn) -> None:
    if out.exists() and not force:
        print(f"\n[o'tkazildi] {title}: {out.name} bor")
        return
    print(f"\n=== {title} ===", flush=True)
    t0 = time.time()
    fn()
    if not out.exists():
        raise SystemExit(f"{title}: kutilgan fayl chiqmadi: {out}")
    print(f"[tayyor] {title}: {time.time() - t0:.0f} s")


def main() -> None:
    p = argparse.ArgumentParser(description="Matn + foto -> 9:16 gapiruvchi video (hamma qadam)")
    p.add_argument("--name", required=True, help="Masalan clone -> clone_script.txt, storyboard_clone.json")
    p.add_argument("--photo", default="photo.jpg")
    p.add_argument("--text", help="Standart: <name>_script.txt")
    p.add_argument("--story", help="Standart: storyboard_<name>.json")
    p.add_argument("--out", help="Standart: <name>_shorts.mp4")
    p.add_argument("--rate", default="+0%", help="Ovoz tezligi, masalan +10%%")
    p.add_argument("--face-det-batch", default="4", help="Wav2Lip yuz aniqlash to'plami (xotira yetmasa kamaytiring)")
    p.add_argument("--my-voice", help="O'z ovozingiz namunasi (wav) - berilsa ovoz OmniVoice bilan klonlanadi")
    p.add_argument("--my-voice-text", help="Namunada aytilgan matn fayli (standart: namuna yonidagi .txt)")
    p.add_argument("--voice-only", action="store_true", help="Faqat ovozni yasab to'xtash (talaffuzni tekshirish uchun)")
    p.add_argument("--preview", default="", help="Oxirgi qadamda video o'rniga shu soniyalardagi kadrlar, masalan 3,10,16")
    p.add_argument("--force", action="store_true", help="Hamma qadamni qaytadan ishlatish")
    a = p.parse_args()

    photo = (ROOT / a.photo).resolve()
    text = ROOT / (a.text or f"{a.name}_script.txt")
    story = ROOT / (a.story or f"storyboard_{a.name}.json")
    final = ROOT / (a.out or f"{a.name}_shorts.mp4")
    for f in (photo, text, story):
        if not f.exists():
            raise SystemExit(f"Fayl topilmadi: {f}")

    b = ROOT / "build" / a.name
    b.mkdir(parents=True, exist_ok=True)
    voice, words = b / "voice.mp3", b / "words.json"
    moving = b / "moving.mp4"
    raw, blended, enhanced = b / "talking_raw.mp4", b / "talking_v1.mp4", b / "talking_v2.mp4"

    if a.my_voice:  # o'z ovozi: OmniVoice kloni, so'z vaqtlari edge-tts dan DTW bilan ko'chiriladi
        ref = (ROOT / a.my_voice).resolve()
        ref_txt = Path(a.my_voice_text).resolve() if a.my_voice_text else ref.with_suffix(".txt")
        voice_cmd = [PY, "make_voice_clone.py", "--text", text, "--out", voice, "--words", words,
                     "--ref", ref, "--ref-text-file", ref_txt]
    else:
        voice_cmd = [PY, "make_voice.py", "--text", text, "--out", voice, "--words", words, "--rate", a.rate]
    step("1/7 Ovoz va so'z vaqtlari", voice, a.force, lambda: run(voice_cmd))
    dur = duration(voice)
    print(f"Ovoz uzunligi: {dur:.1f} s. Eshitib ko'ring: {voice}")
    if a.voice_only:
        return

    # Bosh harakati: namuna video oldinga-orqaga bitta sikl qilinadi va LivePortrait faqat SHU SIKL uchun
    # bir marta ishlaydi (foto bo'yicha keshlanadi). Sikl boshi va oxiri bir xil holat, shuning uchun kerakli
    # uzunlik uni takrorlash bilan olinadi: uzun video ham xotiraga sig'adi va keyingi videolarda bu qadam o'tkaziladi.
    cache = ROOT / "build" / "_lp_cache" / photo.stem
    cache.mkdir(parents=True, exist_ok=True)
    cyc_drv, cyc_out = cache / "cycle.mp4", cache / "lp_out" / f"{photo.stem}--cycle.mp4"
    step("2/7 Harakat sikli", cyc_drv, a.force, lambda: run(
        [ffmpeg_exe(), "-y", "-i", DRIVING_SRC, "-filter_complex",
         "[0:v]fps=25,split=2[a][b];[b]reverse[r];[a][r]concat=n=2:v=1[v]", "-map", "[v]", cyc_drv]))
    step("3/7 Bosh harakati (LivePortrait, bir marta)", cyc_out, a.force, lambda: run(
        [PY, "inference.py", "-s", photo, "-d", cyc_drv, "-o", cache / "lp_out", "--flag-force-cpu",
         "--no-flag-use-half-precision", "--animation-region", "pose", "--flag-crop-driving-video"],
        cwd=ROOT / "liveportrait"))
    step("3/7 Harakatni ovoz uzunligiga moslash", moving, a.force, lambda: loop_motion(cyc_out, moving, dur + 0.5))

    step("4/7 Lab sinxroni (Wav2Lip)", raw, a.force, lambda: run(
        [PY, "inference.py", "--checkpoint_path", Path("checkpoints") / "wav2lip_gan.pth",
         "--face", moving, "--audio", voice, "--outfile", raw,
         "--face_det_batch_size", a.face_det_batch], cwd=ROOT / "wav2lip"))

    step("5/7 Og'izni ulash", blended, a.force, lambda: run(
        [PY, "blend_mouth.py", "--face", moving, "--audio", voice, "--out", blended]))

    step("6/7 Yuzni tiniqlashtirish (GFPGAN, eng sekin qadam)", enhanced, a.force, lambda: run(
        [PY, "enhance_mouth.py", "--video", blended, "--face", moving, "--audio", voice,
         "--out", enhanced, "--region", "face"]))

    compose = [PY, "compose_video.py", "--video", enhanced, "--words", words, "--story", story,
               "--audio", voice, "--out", final]
    if a.preview:
        print("\n=== 7/7 Kadrlarni tekshirish ===")
        run(compose + ["--preview", a.preview])
    else:
        step("7/7 Montaj (9:16, grafika, subtitr)", final, True, lambda: run(compose))
        print(f"\nTayyor video: {final}")


if __name__ == "__main__":
    main()
