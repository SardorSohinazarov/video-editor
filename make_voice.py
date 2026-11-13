#!/usr/bin/env python3
"""Matndan ovoz (edge-tts) va har bir so'zning vaqtini (JSON) yaratish.

So'z vaqtlari compose_video.py da animatsiyalarni aytilgan so'zga moslash va subtitr uchun kerak.
"""

import argparse
import asyncio
import json
import os
from pathlib import Path

import edge_tts


async def synth(text: str, voice: str, rate: str, mp3: Path, words_json: Path) -> None:
    # Proksi ortida (HTTPS_PROXY) ishlaganda edge-tts unga o'zi ulanmaydi
    comm = edge_tts.Communicate(text, voice, rate=rate, boundary="WordBoundary",
                                proxy=os.environ.get("HTTPS_PROXY") or None)
    words = []
    with open(mp3, "wb") as f:
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                # offset va duration 100 nanosekundlik birlikda keladi
                start = chunk["offset"] / 1e7
                words.append({"word": chunk["text"], "start": round(start, 3),
                              "end": round(start + chunk["duration"] / 1e7, 3)})
    words_json.write_text(json.dumps(words, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{mp3} va {words_json}: {len(words)} so'z")


def main() -> None:
    p = argparse.ArgumentParser(description="Matndan ovoz va so'z vaqtlari")
    p.add_argument("--text", required=True, help="Matn fayli")
    p.add_argument("--out", required=True, help="Chiqadigan mp3")
    p.add_argument("--words", required=True, help="So'z vaqtlari JSON")
    p.add_argument("--voice", default="uz-UZ-SardorNeural")
    p.add_argument("--rate", default="+0%")
    args = p.parse_args()
    text = Path(args.text).read_text(encoding="utf-8")
    asyncio.run(synth(text, args.voice, args.rate, Path(args.out), Path(args.words)))


if __name__ == "__main__":
    main()
