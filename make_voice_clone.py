#!/usr/bin/env python3
"""Matnni O'Z OVOZIDA o'qitish (OmniVoice, zero-shot klon) va har bir so'zning vaqtini chiqarish.

make_voice.py bilan bir xil natija beradi (mp3 + words.json), shuning uchun pipeline'ning qolgan qismi o'zgarmaydi.

So'z vaqtlari qayerdan olinadi: OmniVoice ularni bermaydi. Shuning uchun har xatboshi edge-tts bilan ham
o'qitiladi (u so'z vaqtlarini beradi), so'ng ikki ovoz DTW bilan bir-biriga moslanib, vaqtlar klon ovozga ko'chiriladi.

    python make_voice_clone.py --text clone_script.txt --out voice.mp3 --words words.json \
        --ref voice_samples/ref1.wav --ref-text-file voice_samples/ref1.txt
"""

import argparse
import asyncio
import json
import os
import subprocess
import tempfile
from pathlib import Path

import edge_tts
import imageio_ffmpeg
import librosa
import numpy as np
import soundfile as sf
import torch
from omnivoice import OmniVoice

SR = 24000   # OmniVoice chiqishi
HOP = 0.01   # DTW qadami (s)
GAP = 0.35   # xatboshilar orasidagi pauza (s)


async def edge_words(text: str, voice: str, mp3: Path) -> list[dict]:
    comm = edge_tts.Communicate(text, voice, boundary="WordBoundary", proxy=os.environ.get("HTTPS_PROXY") or None)
    words = []
    with open(mp3, "wb") as f:
        async for ch in comm.stream():
            if ch["type"] == "audio":
                f.write(ch["data"])
            elif ch["type"] == "WordBoundary":
                st = ch["offset"] / 1e7
                words.append({"word": ch["text"], "start": st, "end": st + ch["duration"] / 1e7})
    return words


def feats(y: np.ndarray, sr: int) -> np.ndarray:
    m = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=20, hop_length=int(sr * HOP), n_fft=int(sr * 0.025))[1:]
    return (m - m.mean(1, keepdims=True)) / (m.std(1, keepdims=True) + 1e-6)  # ovoz farqini kamaytirish


def transfer_times(words: list[dict], edge_y, clone_y) -> list[dict]:
    """edge-tts dagi so'z vaqtlarini klon ovozga DTW yo'li orqali ko'chirish."""
    a, b = feats(edge_y, 16000), feats(clone_y, 16000)
    _, wp = librosa.sequence.dtw(X=a, Y=b, metric="cosine")
    wp = wp[::-1]
    idx = np.searchsorted(wp[:, 0], np.arange(a.shape[1]), side="left").clip(0, len(wp) - 1)
    to_clone = wp[idx, 1] * HOP  # edge kadri -> klon vaqti
    f = lambda t: float(to_clone[min(int(t / HOP), len(to_clone) - 1)])
    out, prev = [], 0.0
    for w in words:
        s = max(f(w["start"]), prev)
        e = max(f(w["end"]), s + 0.06)
        out.append({"word": w["word"], "start": s, "end": e})
        prev = s
    return out


def main() -> None:
    p = argparse.ArgumentParser(description="O'z ovozida ovoz + so'z vaqtlari (OmniVoice + DTW)")
    p.add_argument("--text", required=True)
    p.add_argument("--out", required=True, help="Chiqadigan mp3")
    p.add_argument("--words", required=True, help="So'z vaqtlari JSON")
    p.add_argument("--ref", required=True, help="O'z ovozingiz namunasi, 8-12 s, toza (wav)")
    p.add_argument("--ref-text-file", required=True, help="Namunada aynan aytilgan matn (txt)")
    p.add_argument("--voice", default="uz-UZ-SardorNeural", help="So'z vaqtlari uchun edge-tts ovozi")
    p.add_argument("--speed", type=float, default=1.0)
    p.add_argument("--steps", type=int, default=32)
    a = p.parse_args()

    paras = [x.strip() for x in Path(a.text).read_text(encoding="utf-8").split("\n") if x.strip()]
    cuda = torch.cuda.is_available()
    model = OmniVoice.from_pretrained("k2-fsa/OmniVoice", device_map="cuda:0" if cuda else "cpu",
                                      dtype=torch.float16 if cuda else torch.float32)
    prompt = model.create_voice_clone_prompt(ref_audio=a.ref,
                                             ref_text=Path(a.ref_text_file).read_text(encoding="utf-8").strip())
    audio, words, t0 = [], [], 0.0
    with tempfile.TemporaryDirectory() as tmp:
        for i, para in enumerate(paras):
            mp3 = Path(tmp) / f"e{i}.mp3"
            ew = asyncio.run(edge_words(para, a.voice, mp3))
            clone = model.generate(text=para, voice_clone_prompt=prompt, num_step=a.steps, speed=a.speed)[0]
            edge_y, _ = librosa.load(str(mp3), sr=16000)
            cw = transfer_times(ew, edge_y, librosa.resample(clone.astype(np.float32), orig_sr=SR, target_sr=16000))
            words += [{"word": w["word"], "start": round(t0 + w["start"], 3), "end": round(t0 + w["end"], 3)} for w in cw]
            audio += [clone, np.zeros(int(SR * GAP), dtype=clone.dtype)]
            t0 += len(clone) / SR + GAP
            print(f"{i + 1}/{len(paras)} xatboshi: {len(clone) / SR:.1f} s", flush=True)
        wav = Path(tmp) / "voice.wav"
        sf.write(wav, np.concatenate(audio[:-1]), SR)
        subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-v", "error", "-i", str(wav), "-b:a", "192k", a.out],
                       check=True)
    Path(a.words).write_text(json.dumps(words, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{a.out} va {a.words}: {len(words)} so'z, {t0 - GAP:.1f} s")


if __name__ == "__main__":
    main()
