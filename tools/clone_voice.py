#!/usr/bin/env python3
"""OmniVoice bilan o'z ovozida matn o'qitish (zero-shot ovoz klonlash).

    python tools/clone_voice.py --ref voice_samples/ref1.wav --ref-text "..." --text matn.txt --out voice.wav
"""
import argparse
import time
from pathlib import Path

import soundfile as sf
import torch
from omnivoice import OmniVoice

p = argparse.ArgumentParser()
p.add_argument("--ref", required=True, help="3-12 soniyalik toza namuna (wav)")
p.add_argument("--ref-text", required=True, help="Namunada aytilgan matn (aynan)")
p.add_argument("--text", required=True, help="O'qiladigan matn fayli yoki matnning o'zi")
p.add_argument("--out", required=True)
p.add_argument("--speed", type=float, default=1.0)
p.add_argument("--steps", type=int, default=32)
a = p.parse_args()

text = Path(a.text).read_text(encoding="utf-8") if Path(a.text).exists() else a.text
cuda = torch.cuda.is_available()
model = OmniVoice.from_pretrained("k2-fsa/OmniVoice", device_map="cuda:0" if cuda else "cpu",
                                  dtype=torch.float16 if cuda else torch.float32)
prompt = model.create_voice_clone_prompt(ref_audio=a.ref, ref_text=a.ref_text)
t0 = time.time()
parts = []
for para in [x.strip() for x in text.split("\n") if x.strip()]:  # har xatboshi alohida — uzun matnda barqarorroq
    parts.append(model.generate(text=para, voice_clone_prompt=prompt, num_step=a.steps, speed=a.speed)[0])
    print(f"{len(parts)} xatboshi tayyor ({time.time() - t0:.0f} s)", flush=True)
import numpy as np
gap = np.zeros(int(24000 * 0.35), dtype=parts[0].dtype)
audio = np.concatenate([x for part in parts for x in (part, gap)][:-1])
sf.write(a.out, audio, 24000)
print(f"{a.out}: {len(audio) / 24000:.1f} s")
