#!/usr/bin/env python3
"""Pauzalardagi nafas tovushlarini susaytirish.

Nutq orasidagi jarangsiz bo'laklar (>= 0.22 s) topiladi; ularning chetlari (so'z oxiri/boshidagi undoshlar)
tegilmaydi, o'rtasi esa silliq susaytiriladi. `--report` faqat pauzalar ichidagi tovush darajasini ko'rsatadi.

    python tools/debreath.py in.wav out.wav
"""
import argparse

import librosa
import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfiltfilt

HOP = 0.005


def analyse(y: np.ndarray, sr: int, min_pause: float = 0.22, guard_after: float = 0.12, guard_before: float = 0.09):
    """Qaytaradi: [(start_s, end_s, daraja_dB)] — susaytiriladigan pauza o'rtalari."""
    hop = int(sr * HOP)
    low = sosfiltfilt(butter(4, [80, 500], btype="band", fs=sr, output="sos"), y)
    env = lambda x: 20 * np.log10(librosa.feature.rms(y=x, frame_length=hop * 4, hop_length=hop)[0] + 1e-9)
    e_low, e_all = env(low), env(y)
    voiced = e_low > (np.percentile(e_low, 95) - 30)  # past chastotali energiya = jarangli nutq
    out, i, n = [], 0, len(voiced)
    while i < n:
        if voiced[i]:
            i += 1
            continue
        j = i
        while j < n and not voiced[j]:
            j += 1
        s = i * HOP + (guard_after if i > 0 else 0.0)
        e = j * HOP - (guard_before if j < n else 0.0)
        if (j - i) * HOP >= min_pause and e - s > 0.04:
            seg = e_all[int(s / HOP):int(e / HOP)]
            out.append((s, e, float(seg.max())))
        i = j
    return out, float(np.percentile(e_all, 95))


def process(y: np.ndarray, sr: int, atten_db: float = 30.0, fade: float = 0.03) -> np.ndarray:
    """1) pauza o'rtalarini susaytiradi; 2) so'zga yopishgan nafasni ham: jarangsiz va past (nutqdan ~17 dB past)
    kadrlar susayadi, baland undoshlar (s, sh, ch, t, k) va so'z boshidagi 70 ms / oxiridagi 40 ms saqlanadi."""
    segs, _ = analyse(y, sr)
    gain = np.ones(len(y), dtype=np.float32)
    g, f = 10 ** (-atten_db / 20), int(sr * fade)
    for s, e, _ in segs:
        a, b = int(s * sr), int(e * sr)
        gain[a:b] = g
        gain[a:a + f] = np.minimum(gain[a:a + f], np.linspace(1, g, f)[:len(gain[a:a + f])])
        gain[max(b - f, a):b] = np.linspace(g, 1, f)[-len(gain[max(b - f, a):b]):]

    hop = int(sr * HOP)
    low = sosfiltfilt(butter(4, [80, 500], btype="band", fs=sr, output="sos"), y)
    env = lambda x: 20 * np.log10(librosa.feature.rms(y=x, frame_length=hop * 4, hop_length=hop)[0] + 1e-9)
    e_low, e_all = env(low), env(y)
    voiced = e_low > (np.percentile(e_low, 95) - 30)
    thr = np.percentile(e_all, 95) - 17
    n = len(voiced)
    near = np.zeros(n, dtype=bool)  # jarangli nutqqa yopishgan kadrlar (undosh o'tishlari)
    idx = np.flatnonzero(voiced)
    for k in idx:
        near[max(k - int(0.07 / HOP), 0):min(k + int(0.04 / HOP) + 1, n)] = True
    breath = (~voiced) & (~near) & (e_all < thr)
    g2 = np.where(breath, 10 ** (-24 / 20), 1.0).astype(np.float32)
    g2 = np.convolve(g2, np.ones(5) / 5, mode="same")  # 25 ms silliqlash
    gain2 = np.interp(np.arange(len(y)), np.arange(n) * hop, g2).astype(np.float32)
    return y * np.minimum(gain, gain2)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("src")
    p.add_argument("dst", nargs="?")
    p.add_argument("--report", action="store_true")
    a = p.parse_args()
    y, sr = librosa.load(a.src, sr=None)
    segs, speech = analyse(y, sr)
    if a.report or not a.dst:
        print(f"nutq darajasi {speech:.0f} dB; pauzalar: " + ", ".join(f"{s:.2f}-{e:.2f}s {l:.0f}dB" for s, e, l in segs))
    if a.dst:
        sf.write(a.dst, process(y, sr), sr)
