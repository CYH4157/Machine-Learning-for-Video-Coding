"""Convert EHVC's results JSON into ehvc.csv (bitrate in kbps, Y-PSNR).

    python parse_ehvc.py results_testseq_IP-1.json --out ehvc.csv
    (fps defaults to the TA metadata: TestSeq1/2 = 50, TestSeq3 = 60)

Layout written by NEVC-1.0-EHVC/test.py:
    {class: {"TestSeq1.yuv": {"000": {...}, "001": {...}, ...}}}
Each rate entry has I/P-frame averages (ave_i_frame_bpp, ave_p_frame_bpp,
ave_i_frame_psnr_y, ave_p_frame_psnr_y, ...) and, with --output_frame_RD 1,
per-frame lists (frame_bpp, frame_psnr_y). There is no whole-sequence
average, so it is computed here:
    bpp    = mean(frame_bpp)            (= total bits / frames / pixels)
    Y-PSNR = mean(frame_psnr_y)         (same as HM/VTM's averaged Y-PSNR)
    kbps   = bpp * width * height * fps / 1000   (same definition as HM/VTM)
Y-PSNR vs the original Y plane needs test.py --yuv420 1. In RGB mode the
'psnr_y' field is measured against Y re-derived from the RGB PNGs instead.
"""
import argparse
import csv
import json
import re
import sys


def seq_average(r):
    """Return (bpp, y_psnr, n_frames) averaged over all frames of one run."""
    if "frame_bpp" in r and "frame_psnr_y" in r:
        b, p = r["frame_bpp"], r["frame_psnr_y"]
        return sum(b) / len(b), sum(p) / len(p), len(b)
    ni, np_ = r.get("i_frame_num", 0), r.get("p_frame_num", 0)
    if "ave_i_frame_psnr_y" not in r:
        raise KeyError("no Y-PSNR in results: run test.py with --yuv420 1")
    n = ni + np_
    bpp = (ni * r["ave_i_frame_bpp"] + np_ * r.get("ave_p_frame_bpp", 0)) / n
    psnr = (ni * r["ave_i_frame_psnr_y"] + np_ * r.get("ave_p_frame_psnr_y", 0)) / n
    return bpp, psnr, n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("json")
    ap.add_argument("--fps", nargs="+", default=["TestSeq1=50", "TestSeq2=50", "TestSeq3=60"],
                    help="one number for all sequences, or SEQ=FPS pairs "
                         "(default: TA metadata, TestSeq1/2 = 50, TestSeq3 = 60)")
    ap.add_argument("--width", type=int, default=1280)
    ap.add_argument("--height", type=int, default=720)
    ap.add_argument("--out", default="ehvc.csv")
    ap.add_argument("--codec", default="EHVC")
    args = ap.parse_args()

    fps_map, fps_all = {}, None
    for tok in args.fps:
        if "=" in tok:
            k, v = tok.split("=", 1)
            fps_map[k] = float(v)
        else:
            fps_all = float(tok)

    with open(args.json) as f:
        data = json.load(f)

    rows = []
    for ds, seqs in data.items():
        for seq, rates in seqs.items():
            name = re.sub(r"\.yuv$", "", seq)
            fps = fps_map.get(name, fps_all)
            if fps is None:
                sys.exit(f"no fps for {name}; pass --fps {name}=<fps>")
            for rate, r in rates.items():
                try:
                    bpp, psnr, n = seq_average(r)
                except KeyError as e:
                    sys.exit(f"{ds}/{seq}/{rate}: {e}")
                rows.append(dict(codec=args.codec, seq=name, point=rate, frames=n,
                                 fps=fps, bpp=bpp,
                                 kbps=bpp * args.width * args.height * fps / 1000.0,
                                 ypsnr=psnr))
    if not rows:
        sys.exit("no results found in " + args.json)

    rows.sort(key=lambda r: (r["seq"], r["kbps"]))
    with open(args.out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["codec", "seq", "point", "frames", "fps", "bpp", "kbps", "ypsnr"])
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        print(f"{r['seq']:10s} rate={r['point']} frames={r['frames']} bpp={r['bpp']:.5f} "
              f"kbps={r['kbps']:9.2f} Y-PSNR={r['ypsnr']:.4f}")
    print("wrote", args.out)


if __name__ == "__main__":
    main()
