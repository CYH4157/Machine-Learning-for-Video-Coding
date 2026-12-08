"""Convert an 8-bit YUV420 sequence to RGB PNG frames (im00001.png, ...) for
EHVC's RGB test path, using EHVC's own BT.601 conversion functions so the
colour transform matches what test.py uses internally.

    python yuv2png.py TestSeq1.yuv out_dir/TestSeq1 --ehvc_dir ~/ehvc/NEVC/NEVC-1.0-EHVC
"""
import argparse
import os
import sys

import numpy as np
from PIL import Image


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("yuv")
    ap.add_argument("out_dir")
    ap.add_argument("--ehvc_dir", required=True)
    ap.add_argument("--width", type=int, default=1280)
    ap.add_argument("--height", type=int, default=720)
    ap.add_argument("--frames", type=int, default=-1)
    a = ap.parse_args()

    sys.path.insert(0, os.path.abspath(os.path.expanduser(a.ehvc_dir)))
    from src.transforms.functional import ycbcr420_to_444, ycbcr_to_rgb_bt601

    w, h = a.width, a.height
    fsize = w * h * 3 // 2
    os.makedirs(a.out_dir, exist_ok=True)
    n = 0
    with open(a.yuv, "rb") as f:
        while a.frames < 0 or n < a.frames:
            buf = f.read(fsize)
            if len(buf) < fsize:
                break
            arr = np.frombuffer(buf, np.uint8).astype(np.float32) / 255.0
            y = arr[:w * h].reshape(1, h, w)
            uv = arr[w * h:].reshape(2, h // 2, w // 2)
            rgb = ycbcr_to_rgb_bt601(ycbcr420_to_444(y, uv, order=0))
            img = np.clip(np.rint(rgb.transpose(1, 2, 0) * 255.0), 0, 255).astype(np.uint8)
            n += 1
            Image.fromarray(img).save(os.path.join(a.out_dir, f"im{n:05d}.png"))
    print(f"{a.yuv}: wrote {n} frames to {a.out_dir}")


if __name__ == "__main__":
    main()
