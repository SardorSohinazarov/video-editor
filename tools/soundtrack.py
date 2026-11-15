#!/usr/bin/env python3
"""Ovoz ustiga tovush effektlari (sintez) va fon musiqasi qo'shib, bitta audio yig'ish.

Hamma tovushlar shu yerda kod bilan yasaladi (fayl va mualliflik huquqi muammosi yo'q).
Musiqa o'rniga o'z faylingizni ham berish mumkin: storyboard'da "sound": {"music": "musiqa.mp3"}.
"""
import subprocess

import imageio_ffmpeg
import numpy as np

SR = 48000


def load(path: str) -> np.ndarray:
    raw = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-i", path, "-ac", "1", "-ar", str(SR),
                          "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).copy()


def db(x: float) -> float:
    return 10 ** (x / 20)


def lowpass(x: np.ndarray, cutoff: float) -> np.ndarray:
    a = np.exp(-2 * np.pi * cutoff / SR)
    y = np.empty_like(x)
    acc = 0.0
    for i, v in enumerate(x):  # bir qutbli filtr (qisqa signallar uchun yetarli tez)
        acc = (1 - a) * v + a * acc
        y[i] = acc
    return y


def env_ad(n: int, attack: float, decay: float) -> np.ndarray:
    t = np.arange(n) / SR
    return np.minimum(t / max(attack, 1e-4), 1.0) * np.exp(-np.maximum(t - attack, 0) / decay)


# ---------------- effektlar ----------------
_rng = np.random.default_rng(7)


def sfx_whoosh(dur: float = 0.38) -> np.ndarray:
    n = int(SR * dur)
    noise = _rng.standard_normal(n).astype(np.float32)
    t = np.arange(n) / n
    # past chastotadan yuqoriga siljiydigan shovqin: ikki xil "tekislik"dagi filtr aralashmasi
    lo, hi = lowpass(noise, 600), lowpass(noise, 4000)
    x = lo * (1 - t) + (hi - lowpass(hi, 900)) * t * 1.6
    return (x * np.sin(np.pi * t) ** 1.5 * 0.9).astype(np.float32)


def sfx_pop(dur: float = 0.16, f0: float = 900, f1: float = 300) -> np.ndarray:
    n = int(SR * dur)
    t = np.arange(n) / SR
    f = f1 + (f0 - f1) * np.exp(-t / 0.03)
    return (np.sin(2 * np.pi * np.cumsum(f) / SR) * env_ad(n, 0.002, 0.045)).astype(np.float32)


def sfx_tick() -> np.ndarray:
    n = int(SR * 0.05)
    t = np.arange(n) / SR
    x = np.sin(2 * np.pi * 2400 * t) * 0.6 + _rng.standard_normal(n) * 0.25
    return (x * env_ad(n, 0.001, 0.008)).astype(np.float32)


def sfx_click() -> np.ndarray:
    a, b = sfx_tick(), sfx_pop(0.12, 600, 250) * 0.8
    out = np.zeros(max(len(a), len(b)), np.float32)
    out[:len(a)] += a
    out[:len(b)] += b
    return out


def sfx_boom() -> np.ndarray:
    n = int(SR * 0.45)
    t = np.arange(n) / SR
    f = 45 + 70 * np.exp(-t / 0.05)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * env_ad(n, 0.003, 0.16)
    w = sfx_whoosh(0.3)
    x[: len(w)] += w * 0.5
    return (x * 0.8).astype(np.float32)


SFX = {"whoosh": (sfx_whoosh, 0.0), "pop": (sfx_pop, 0.0), "tick": (sfx_tick, 0.0),
       "click": (sfx_click, 0.0), "boom": (sfx_boom, -0.02)}


# ---------------- musiqa ----------------
def music(duration: float, bpm: float = 96) -> np.ndarray:
    """Yumshoq lo-fi fon: Am-F-C-G akkordlari, bas, yengil baraban."""
    n = int(SR * duration)
    out = np.zeros(n, np.float32)
    beat = 60 / bpm
    bar = beat * 4
    chords = [(220.0, 261.63, 329.63), (174.61, 220.0, 261.63), (261.63, 329.63, 392.0), (196.0, 246.94, 293.66)]
    roots = [110.0, 87.31, 130.81, 98.0]
    t_all = np.arange(int(SR * (bar + 0.6))) / SR
    k = 0
    while k * bar < duration:
        i0 = int(k * bar * SR)
        ch, root = chords[k % 4], roots[k % 4]
        seg = np.zeros(len(t_all), np.float32)
        for f in ch:  # pad: biroz farqli ikki sinus - "iliq" tovush
            seg += np.sin(2 * np.pi * f * t_all) + 0.6 * np.sin(2 * np.pi * f * 1.004 * t_all)
        pad_env = np.minimum(t_all / 0.35, 1.0) * np.clip((bar + 0.6 - t_all) / 0.6, 0, 1)
        seg *= pad_env * 0.06
        for b in (0, 2):  # bas
            j = int(b * beat * SR)
            m = int(beat * 1.6 * SR)
            tt = np.arange(m) / SR
            seg[j:j + m] += (np.sin(2 * np.pi * root * tt) * env_ad(m, 0.005, 0.35) * 0.22)[: len(seg) - j]
        for b in range(4):
            j = int(b * beat * SR)
            if b in (0, 2):  # kik
                m = int(0.3 * SR)
                tt = np.arange(m) / SR
                f = 48 + 60 * np.exp(-tt / 0.03)
                seg[j:j + m] += (np.sin(2 * np.pi * np.cumsum(f) / SR) * env_ad(m, 0.002, 0.09) * 0.35)[: len(seg) - j]
            else:  # shaqildoq (snare o'rniga yumshoq)
                m = int(0.12 * SR)
                nz = _rng.standard_normal(m).astype(np.float32)
                seg[j:j + m] += ((nz - lowpass(nz, 1500)) * env_ad(m, 0.001, 0.04) * 0.12)[: len(seg) - j]
            j2 = int((b + 0.5) * beat * SR)  # xet (yarim urg'uda)
            m = int(0.04 * SR)
            nz = _rng.standard_normal(m).astype(np.float32)
            seg[j2:j2 + m] += ((nz - lowpass(nz, 6000)) * env_ad(m, 0.001, 0.012) * 0.06)[: len(seg) - j2]
        e = min(n, i0 + len(seg))
        out[i0:e] += seg[: e - i0]
        k += 1
    out = lowpass(out, 5000)
    return out


def duck(voice: np.ndarray, depth_db: float = -9.0) -> np.ndarray:
    """Ovoz bor joyda musiqa pasayadi (sidechain)."""
    hop = int(SR * 0.02)
    frames = np.sqrt(np.convolve(voice ** 2, np.ones(hop) / hop, mode="same")[::hop])
    act = np.clip((20 * np.log10(frames + 1e-9) + 45) / 15, 0, 1)
    sm = np.zeros_like(act)
    for i in range(len(act)):  # tez tushadi, sekin ko'tariladi
        prev = sm[i - 1] if i else 0.0
        sm[i] = act[i] if act[i] > prev else prev + (act[i] - prev) * 0.08
    g = db(depth_db) ** sm
    return np.interp(np.arange(len(voice)), np.arange(len(g)) * hop, g).astype(np.float32)


def build(voice_path: str, events: list, duration: float, out_wav: str, cfg: dict) -> None:
    import soundfile as sf
    voice = load(voice_path)
    n = max(len(voice), int(SR * duration))
    voice = np.pad(voice, (0, n - len(voice)))
    v_rms = float(np.sqrt(np.mean(voice[np.abs(voice) > 0.01] ** 2))) if np.any(np.abs(voice) > 0.01) else 0.1

    fx = np.zeros(n, np.float32)
    if cfg.get("sfx", True):
        cache = {}
        for t, kind in events:
            if kind not in SFX:
                continue
            fn, off = SFX[kind]
            s = cache.setdefault(kind, fn())
            i = max(int((t + off) * SR), 0)
            e = min(n, i + len(s))
            fx[i:e] += s[: e - i]
        fx *= v_rms / (np.sqrt(np.mean(sfx_pop() ** 2)) + 1e-9) * db(cfg.get("sfx_db", -12))

    mu = np.zeros(n, np.float32)
    if cfg.get("music", True):
        mu = load(cfg["music"]) if isinstance(cfg.get("music"), str) else music(n / SR, cfg.get("bpm", 96))
        mu = np.resize(mu, n) if len(mu) < n else mu[:n]
        m_rms = float(np.sqrt(np.mean(mu ** 2))) + 1e-9
        mu = mu / m_rms * v_rms * db(cfg.get("music_db", -20)) * duck(voice, cfg.get("duck_db", -8))
        fade = int(SR * 0.6)
        mu[:fade] *= np.linspace(0, 1, fade)
        mu[-int(SR * 1.2):] *= np.linspace(1, 0, int(SR * 1.2))

    mix = voice + fx + mu
    mix *= min(1.0, db(-1) / (np.abs(mix).max() + 1e-9))
    sf.write(out_wav, mix, SR)
