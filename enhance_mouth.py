#!/usr/bin/env python3
"""blend_mouth.py natijasidagi xira og'iz/lablarni GFPGAN bilan tiklash.

Rasm statik, shuning uchun yuz faqat bir marta (1-kadrda) aniqlanadi va shu tekislash matritsasi
hamma kadrlar uchun ishlatiladi — yuz titramaydi va tezroq ishlaydi. Tiklangan yuzdan faqat
og'iz qismi (blend_mouth.py dagi yumshoq maska) olinadi, ko'zlar asl holicha qoladi.
"""

import argparse
import subprocess
import time
from pathlib import Path

import cv2
import imageio_ffmpeg
import numpy as np
import torch
from basicsr.utils import img2tensor, tensor2img
import facexlib.utils.face_restoration_helper as frh
from facexlib.utils.face_restoration_helper import FaceRestoreHelper
from gfpgan.archs.gfpganv1_clean_arch import GFPGANv1Clean
from torchvision.transforms.functional import normalize

from blend_mouth import build_mask, read_frames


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


def main() -> None:
    p = argparse.ArgumentParser(description="Og'iz qismini GFPGAN bilan tiniqlashtirish")
    p.add_argument("--video", required=True, help="blend_mouth.py natijasi")
    p.add_argument("--face", required=True, help="Asl rasm")
    p.add_argument("--raw", default="wav2lip/temp/result.avi", help="Wav2Lip xom natijasi (maska uchun)")
    p.add_argument("--audio", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--weights", default="gfpgan_weights", help="GFPGANv1.4.pth va facexlib modellari papkasi")
    p.add_argument("--strength", type=float, default=1.0, help="0..1 — tiklangan og'iz ulushi")
    p.add_argument("--fps", type=float, default=25)
    p.add_argument("--limit", type=int, default=0, help="Sinov uchun faqat N kadr")
    args = p.parse_args()

    torch.set_num_threads(max(1, torch.get_num_threads()))
    weights = Path(args.weights)
    orig = cv2.imread(args.face)
    frames = read_frames(Path(args.video))
    if args.limit:
        frames = frames[: args.limit]
    h, w = orig.shape[:2]

    mask = build_mask(orig, read_frames(Path(args.raw)), feather=28) * args.strength
    ring = (mask[..., 0] > 0.15 * args.strength) & (mask[..., 0] < 0.6 * args.strength)

    # Yuzni bir marta aniqlab, tekislash matritsasini olamiz. facexlib parsing modelini
    # use_parse=False bo'lsa ham yuklaydi — bizga kerak emas, shuning uchun o'chirib qo'yamiz.
    frh.init_parsing_model = lambda *a, **k: None
    helper = FaceRestoreHelper(1, face_size=512, crop_ratio=(1, 1), det_model="retinaface_resnet50",
                               use_parse=False, device=torch.device("cpu"), model_rootpath=str(weights))
    helper.read_image(orig)
    if helper.get_face_landmarks_5(only_center_face=True, eye_dist_threshold=5) == 0:
        raise SystemExit("Yuz topilmadi")
    helper.align_warp_face()
    M = helper.affine_matrices[0]
    M_inv = cv2.invertAffineTransform(M)

    net = load_gfpgan(weights / "GFPGANv1.4.pth")

    cmd = [
        imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w}x{h}", "-r", str(args.fps), "-i", "-",
        "-i", args.audio,
        "-c:v", "libx264", "-crf", "16", "-preset", "slow", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest", args.out,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    start = time.time()
    for i, f in enumerate(frames, 1):
        crop = cv2.warpAffine(f, M, (512, 512), borderMode=cv2.BORDER_REFLECT101)
        back = cv2.warpAffine(restore(net, crop), M_inv, (w, h))
        fl = f.astype(np.float32)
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
