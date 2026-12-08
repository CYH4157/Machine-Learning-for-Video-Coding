"""Independent check of EHVC's YUV vs RGB input modes, NOT using test.py's
own PSNR/bit numbers:
  * bits   = actual bitstream file sizes written by test.py (--write_stream 1)
  * Y-PSNR = original TA YUV Y plane vs decoded frames saved by test.py
             (--save_decoded_frame 1): YUV mode -> decoded .yuv,
             RGB mode -> decoded PNGs converted to Y with EHVC's BT.601 function.

    python verify_modes.py --orig TestSeq3.yuv --frames 16 \
        --yuv_dec <decoded yuv dir> --yuv_bin <bitstream dir> \
        --rgb_dec <decoded png dir> --rgb_bin <bitstream dir> --ehvc_dir <NEVC-1.0-EHVC>
Each *_dec / *_bin dir holds one sub-folder per rate (as test.py writes them).
"""
import argparse
import glob
import os
import sys

import numpy as np
from PIL import Image

W, H = 1280, 720


def orig_y(path, n):
    f = open(path, "rb")
    ys = []
    for i in range(n):
        f.seek(i * W * H * 3 // 2)
        ys.append(np.frombuffer(f.read(W * H), np.uint8).astype(np.float64).reshape(H, W))
    return ys


def psnr(a, b):
    return 10 * np.log10(255.0 ** 2 / np.mean((a - b) ** 2))


def bits_of(d):
    return sum(os.path.getsize(p) for p in glob.glob(os.path.join(d, "*.bin"))) * 8


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--orig", required=True)
    ap.add_argument("--frames", type=int, default=16)
    ap.add_argument("--fps", type=float, default=60)
    for m in ("yuv", "rgb"):
        ap.add_argument(f"--{m}_dec", required=True)
        ap.add_argument(f"--{m}_bin", required=True)
    ap.add_argument("--ehvc_dir", required=True)
    a = ap.parse_args()
    sys.path.insert(0, a.ehvc_dir)
    from src.transforms.functional import rgb_to_ycbcr444_bt601

    n = a.frames
    y0 = orig_y(a.orig, n)
    for mode in ("yuv", "rgb"):
        dec_root, bin_root = getattr(a, f"{mode}_dec"), getattr(a, f"{mode}_bin")
        for rd in sorted(glob.glob(os.path.join(dec_root, "*"))):
            rate = os.path.basename(rd).split("_")[0]  # test.py renames to "<rate>_..."
            if mode == "yuv":
                yuvs = glob.glob(os.path.join(rd, "*.yuv"))
                f = open(yuvs[0], "rb")
                ys = []
                for i in range(n):
                    f.seek(i * W * H * 3 // 2)
                    ys.append(np.frombuffer(f.read(W * H), np.uint8).astype(np.float64).reshape(H, W))
            else:
                ys = []
                for i in range(1, n + 1):
                    rgb = np.asarray(Image.open(os.path.join(rd, f"im{i:05d}.png"))).astype(np.float32)
                    y, _ = rgb_to_ycbcr444_bt601(rgb.transpose(2, 0, 1) / 255.0)
                    ys.append(np.clip(np.rint(y[0] * 255.0), 0, 255).astype(np.float64))
            p = np.mean([psnr(y0[i], ys[i]) for i in range(n)])
            bits = bits_of(os.path.join(bin_root, rate))
            kbps = bits / n * a.fps / 1000
            print(f"{mode.upper()} mode rate {rate}: {kbps:9.1f} kbps (real bitstream)  "
                  f"Y-PSNR vs original YUV {p:6.2f} dB")


if __name__ == "__main__":
    main()
