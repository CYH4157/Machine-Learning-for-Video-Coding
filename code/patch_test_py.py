"""Patch NEVC-1.0-EHVC/test.py (commit 52a4c95).

Fixes:
1. When --i_frame_q_indexes is not given and --rate_num differs from the
   number of q-scales stored in the intra checkpoint, test.py appends to an
   uninitialised list (NameError). Initialised, so e.g. `--rate_num 6` picks
   evenly spaced q indexes in [0, 63].
2. --yuv420 1 crashes in ycbcr_to_rgb_bt601 (tensor passed where a 3xHxW
   numpy array is expected).
3. --yuv420 1 crashes in generate_log_json (missing ssims_rgb argument; the
   list is also never filled in the yuv branch).

    python patch_test_py.py /path/to/NEVC/NEVC-1.0-EHVC/test.py
Idempotent: always re-applies all fixes to the pristine test.py.orig.
"""
import re
import shutil
import sys

# (name, regex, replacement) - each must match at least once in the original
FIXES = [
    ("init i_frame_q_indexes",
     r"(        assert rate_num >= 2 and rate_num <= 64\n)(        for i in np\.linspace)",
     r"\1        i_frame_q_indexes = []  # patched: was never initialised\n\2"),
    # --yuv420 1 crashes: ycbcr_to_rgb_bt601 expects a 3xHxW numpy array but
    # receives the 1x3xHxW reconstruction tensor.
    ("yuv420 rgb_rec conversion",
     r"rgb_rec=ycbcr_to_rgb_bt601\(x_hat\)[ \t]*\n",
     "rgb_rec = torch.from_numpy(ycbcr_to_rgb_bt601(x_hat.squeeze(0).cpu().numpy()))"
     ".unsqueeze(0).to(rgb.device)  # patched\n"),
    # --yuv420 1: generate_log_json is called without the ssims_rgb argument,
    # shifting every later argument (AssertionError), and msssims_rgb is never
    # filled in the yuv branch.
    ("yuv420 collect msssims_rgb",
     r"(                psnrs_rgb\.append\(psnr_rgb\)\n                # Line 274 is modified by ByteDance\n)",
     r"\1                msssims_rgb.append(ssim_rgb)  # patched\n"),
    ("yuv420 generate_log_json args",
     r"psnrs_rgb,psnrs_yuv420, msssims_yuv420,",
     "psnrs_rgb, psnrs_yuv420, msssims_rgb, msssims_yuv420,  # patched\n                                      "),
]
MARK = "# patched"


def main():
    path = sys.argv[1]
    orig = path + ".orig"
    try:
        src = open(orig, encoding="utf-8").read()  # always patch from pristine copy
    except FileNotFoundError:
        src = open(path, encoding="utf-8").read()
        if MARK in src:
            sys.exit("test.py already contains patches but no .orig backup")
        shutil.copyfile(path, orig)
    for name, pat, rep in FIXES:
        src, n = re.subn(pat, rep, src)
        if n == 0:
            sys.exit(f"pattern for '{name}' not found - is this test.py from NEVC commit 52a4c95?")
        print(f"{name}: patched {n} place(s)")
    open(path, "w", encoding="utf-8").write(src)
    print(f"wrote {path} (pristine backup: {orig})")


if __name__ == "__main__":
    main()
