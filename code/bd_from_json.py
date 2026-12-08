"""Quick BD-rate (PCHIP, Y-PSNR) of DCVC-style result JSONs vs HEVC/VVC anchors.

    python bd_from_json.py --anchors anchors.csv a.json b.json ... [--pick4]

Each JSON: {class: {"TestSeqN.yuv": {"000": {...frame_bpp, frame_psnr_y...}, ...}}}.
--pick4 : also search all 4-point subsets of each curve for the one with the best mean
          BD-rate vs HEVC and VVC, subject to >= 60% PSNR overlap with each anchor.
"""
import argparse
import itertools
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analyze_rd import bd_rate_pchip, load  # noqa: E402
from parse_ehvc import seq_average  # noqa: E402

FPS = {"TestSeq1": 50, "TestSeq2": 50, "TestSeq3": 60}


def curves(path):
    d = json.load(open(path))
    out = {}
    for _, seqs in d.items():
        for seq, rates in seqs.items():
            name = seq.replace(".yuv", "")
            pts = []
            for k, r in sorted(rates.items()):
                bpp, psnr, _ = seq_average(r)
                pts.append((bpp * 1280 * 720 * FPS[name] / 1000, psnr, k,
                            r.get("qp_i", r.get("q_index_i")), r.get("qp_p", r.get("q_index_p"))))
            out[name] = sorted(pts)
    return out


def bd(anchor, pts):
    ra, pa = zip(*anchor)
    rt = [p[0] for p in pts]
    pt = [p[1] for p in pts]
    return bd_rate_pchip(ra, pa, rt, pt)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--anchors", required=True)
    ap.add_argument("--pick4", action="store_true")
    ap.add_argument("jsons", nargs="+")
    a = ap.parse_args()
    anc = load(a.anchors)
    for j in a.jsons:
        for seq, pts in curves(j).items():
            res = []
            for c in ("HEVC", "VVC"):
                if (c, seq) in anc:
                    v, ov, fr = bd(anc[(c, seq)], pts)
                    res.append(f"{c} {v:+7.2f}% (ov {fr*100:3.0f}%)")
            print(f"{os.path.basename(j):28s} {seq}: " + " | ".join(res))
            if a.pick4 and len(pts) > 4:
                best = None
                for sub in itertools.combinations(pts, 4):
                    vals = []
                    ok = True
                    for c in ("HEVC", "VVC"):
                        if (c, seq) not in anc:
                            continue
                        v, ov, fr = bd(anc[(c, seq)], sub)
                        if fr < 0.6 or v != v:
                            ok = False
                        vals.append(v)
                    if ok and (best is None or sum(vals) < best[0]):
                        best = (sum(vals), vals, sub)
                if best:
                    print("    best 4: " + ", ".join(f"{p[2]}(q{p[3]}/{p[4]}) {p[0]:.0f}kbps {p[1]:.2f}dB"
                                                  for p in best[2]) +
                          "  -> " + " / ".join(f"{v:+.2f}%" for v in best[1]))


if __name__ == "__main__":
    main()
