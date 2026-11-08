#!/usr/bin/env python3
"""blend_mouth.py natijasidagi xira og'iz/lablarni GFPGAN bilan tiklash.

Tiklangan yuzdan faqat og'iz qismi (blend_mouth.py dagi yumshoq maska) olinadi, ko'zlar asl holicha qoladi.
- Rasm rejimi: yuz faqat bir marta aniqlanadi — hamma kadr uchun bitta tekislash matritsasi.
- Video rejimi: bosh qimirlaydi, shuning uchun yuz har kadrda aniqlanadi va 5 nuqta vaqt bo'yicha
  silliqlanadi (aks holda tiklangan og'iz titraydi).
"""

import argparse
import time
from pathlib import Path

import cv2
import facexlib.utils.face_restoration_helper as frh
import numpy as np
import torch
from basicsr.utils import img2tensor, tensor2img
from facexlib.utils.face_restoration_helper import FaceRestoreHelper
from gfpgan.archs.gfpganv1_clean_arch import GFPGANv1Clean
from torchvision.transforms.functional import normalize

from blend_mouth import IMAGE_EXTS, ffmpeg_writer, load_inputs, read_frames, ring_of


def load_gfpgan(path: Path) -> GFPGANv1Clean:
    net = GFPGANv1Clean(out_size=512, num_style_feat=512, channel_multiplier=2, decoder_load_path=None,
                        fix_decoder=False, num_mlp=8, input_is_latent=True, different_w=True,
                        narrow=1, sft_half=True)
    ckpt = torch.load(path, map_location="cpu")
    net.load_state_dict(ckpt["params_ema"] if "params_ema" in ckpt else ckpt["params"], strict=True)
    return net.eval()


@torch.no_grad()
def restore(net, face: np.ndarray) -> np.ndarray:
    t = img2tensor(face / 255.0, bgr2rgb=True, float32=True)
    normalize(t, (0.5, 0.5, 0.5), (0.5, 0.5, 0.5), inplace=True)
    out = net(t.unsqueeze(0), return_rgb=False)[0]
    return tensor2img(out.squeeze(0), rgb2bgr=True, min_max=(-1, 1)).astype(np.float32)


def landmarks(helper: FaceRestoreHelper, img: np.ndarray) -> np.ndarray | None:
    helper.clean_all()
    helper.read_image(img)
    if helper.get_face_landmarks_5(only_center_face=True, eye_dist_threshold=5) == 0:
        return None
    return np.array(helper.all_landmarks_5[0], np.float32)


def affine_for(helper: FaceRestoreHelper, lm: np.ndarray) -> np.ndarray:
    # facexlib bilan bir xil: 5 nuqtani 512x512 shablonga moslash
    return cv2.estimateAffinePartial2D(lm, helper.face_template, method=cv2.LMEDS)[0]


def per_frame_affines(helper, frames: list[np.ndarray], k: int = 7) -> list[np.ndarray]:
    lms = []
    for i, f in enumerate(frames):
        lm = landmarks(helper, f)
        lms.append(lm if lm is not None else (lms[-1] if lms else None))
        if (i + 1) % 100 == 0:
            print(f"  yuz aniqlash: {i + 1}/{len(frames)}", flush=True)
    first = next(x for x in lms if x is not None)
    lms = np.stack([x if x is not None else first for x in lms])
    # Vaqt bo'yicha silliqlash
    pad = np.pad(lms, ((k // 2, k // 2), (0, 0), (0, 0)), mode="edge")
    smooth = np.stack([pad[i:i + k].mean(0) for i in range(len(lms))])
    return [affine_for(helper, lm) for lm in smooth]


def face_mask_512() -> np.ndarray:
    """Tekislangan (512x512) yuz ichidagi yumshoq oval — butun yuzni tiklash rejimi uchun."""
    m = np.zeros((512, 512), np.float32)
    cv2.ellipse(m, (256, 285), (165, 195), 0, 0, 360, 1.0, -1)
    return cv2.GaussianBlur(m, (0, 0), 22)


def main() -> None:
    p = argparse.ArgumentParser(description="Og'iz qismini GFPGAN bilan tiniqlashtirish")
    p.add_argument("--video", required=True, help="blend_mouth.py natijasi")
    p.add_argument("--face", required=True, help="Wav2Lip'ga berilgan asl rasm yoki video")
    p.add_argument("--raw", default="wav2lip/temp/result.avi", help="Wav2Lip xom natijasi (maska uchun)")
    p.add_argument("--coords", default="wav2lip/temp/coords.json", help="Video rejimi uchun yuz qutilari")
    p.add_argument("--audio", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--weights", default="gfpgan_weights", help="GFPGANv1.4.pth va facexlib modellari papkasi")
    p.add_argument("--strength", type=float, default=1.0, help="0..1 — tiklangan og'iz ulushi")
    p.add_argument("--region", choices=["mouth", "face"], default="mouth",
                   help="mouth — faqat og'iz; face — butun yuz (LivePortrait yumshatgan videolar uchun)")
    p.add_argument("--face-strength", type=float, default=0.7, help="face rejimida yuzning qolgan qismi ulushi")
    p.add_argument("--fps", type=float, default=25)
    p.add_argument("--limit", type=int, default=0, help="Sinov uchun faqat N kadr")
    args = p.parse_args()

    weights = Path(args.weights)
    frames = read_frames(Path(args.video))
    _, _, mask_of = load_inputs(args.face, args.raw, args.coords, feather=28)
    if args.limit:
        frames = frames[: args.limit]
    h, w = frames[0].shape[:2]

    # facexlib parsing modelini use_parse=False bo'lsa ham yuklaydi — bizga kerak emas
    frh.init_parsing_model = lambda *a, **k: None
    helper = FaceRestoreHelper(1, face_size=512, crop_ratio=(1, 1), det_model="retinaface_resnet50",
                               use_parse=False, device=torch.device("cpu"), model_rootpath=str(weights))

    if Path(args.face).suffix.lower() in IMAGE_EXTS:
        lm = landmarks(helper, cv2.imread(args.face))
        if lm is None:
            raise SystemExit("Yuz topilmadi")
        affines = [affine_for(helper, lm)] * len(frames)
    else:
        print("Har kadrda yuz aniqlanmoqda...")
        affines = per_frame_affines(helper, frames)

    net = load_gfpgan(weights / "GFPGANv1.4.pth")
    proc = ffmpeg_writer(w, h, args.fps, args.audio, args.out)

    fm512 = face_mask_512()
    start = time.time()
    for i, (f, M) in enumerate(zip(frames, affines), 1):
        mask = mask_of(i - 1) * args.strength
        M_inv = cv2.invertAffineTransform(M)
        if args.region == "face":
            fm = cv2.warpAffine(fm512, M_inv, (w, h))[..., None] * args.face_strength
            mask = np.maximum(mask, fm)
        crop = cv2.warpAffine(f, M, (512, 512), borderMode=cv2.BORDER_REFLECT101)
        back = cv2.warpAffine(restore(net, crop), M_inv, (w, h))
        fl = f.astype(np.float32)
        ring = ring_of(mask)
        back += fl[ring].mean(0) - back[ring].mean(0)  # teri rangini moslash
        out = fl * (1 - mask) + back * mask
        proc.stdin.write(np.clip(out, 0, 255).astype(np.uint8).tobytes())
        if i % 25 == 0 or i == len(frames):
            el = time.time() - start
            print(f"{i}/{len(frames)} kadr, qolgan ~{el / i * (len(frames) - i) / 60:.1f} daq", flush=True)

    proc.stdin.close()
    proc.wait()
    print(f"Tayyor: {args.out}")


if __name__ == "__main__":
    main()
