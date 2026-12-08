"""RD curves + BD-rate (PCHIP) for EHVC vs HEVC (HM) and VVC (VTM).

    python analyze_rd.py --anchors anchors.csv --test ehvc.csv --out_dir figs
    python analyze_rd.py --anchors anchors.csv --test fm8.csv --test_codec DCVC-FM --out_dir figs_fm8

--test_codec picks the codec column of the test csv; it also names the curve in the
plots and tables (EHVC is drawn as "Selected (EHVC)").

anchors.csv : codec,seq,point,kbps,ypsnr   (codec = HEVC / VVC; QP22/27/32 from
              the TAs entered by hand, QP37 appended by run_anchor_qp37.py)
ehvc.csv    : codec,seq,point,bpp,kbps,ypsnr  (from parse_ehvc.py)

Outputs, per sequence: figs/RD_<seq>.png ; and figs/bd_rate.csv / .md
BD-rate: log-rate interpolated over Y-PSNR with PCHIP, averaged over the
overlapping PSNR range (negative = EHVC saves bitrate). If the `bjontegaard`
package is installed, its result (method='pchip') is reported alongside as a
cross-check.
"""
import argparse
import csv
import os
from collections import defaultdict

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.interpolate import PchipInterpolator

try:
    import bjontegaard as bd
except ImportError:
    bd = None

STYLE = {"EHVC": dict(color="tab:red", marker="o", ls="-"),
         "HEVC": dict(color="tab:blue", marker="s", ls="--"),
         "VVC": dict(color="tab:green", marker="^", ls="-.")}


def load(path):
    d = defaultdict(list)  # (codec, seq) -> [(kbps, psnr)]
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            if not r.get("kbps"):
                continue
            d[(r["codec"].strip(), r["seq"].strip())].append((float(r["kbps"]), float(r["ypsnr"])))
    return {k: sorted(set(v)) for k, v in d.items()}


def bd_rate_pchip(r_a, p_a, r_t, p_t):
    """Return (BD-rate %, overlap dB, overlap fraction of the narrower curve)."""
    def curve(r, p):
        o = np.argsort(p)
        return np.asarray(p)[o], np.log10(np.asarray(r)[o])
    pa, la = curve(r_a, p_a)
    pt, lt = curve(r_t, p_t)
    lo, hi = max(pa[0], pt[0]), min(pa[-1], pt[-1])
    if hi <= lo:
        return float("nan"), 0.0, 0.0
    fa, ft = PchipInterpolator(pa, la), PchipInterpolator(pt, lt)
    avg = (ft.integrate(lo, hi) - fa.integrate(lo, hi)) / (hi - lo)
    frac = (hi - lo) / min(pa[-1] - pa[0], pt[-1] - pt[0])
    return (10 ** avg - 1) * 100, hi - lo, frac


def plot_seq(seq, curves, out_dir, name="EHVC"):
    fig, ax = plt.subplots(figsize=(6.4, 4.8))
    for codec in ["EHVC", "HEVC", "VVC"]:
        if codec not in curves:
            continue
        r, p = zip(*curves[codec])
        st = STYLE[codec]
        o = np.argsort(r)
        r, p = np.array(r)[o], np.array(p)[o]
        if len(r) >= 2:  # smooth PCHIP line through the points
            xs = np.linspace(r[0], r[-1], 200)
            ax.plot(xs, PchipInterpolator(r, p)(xs), color=st["color"], ls=st["ls"])
        ax.plot(r, p, color=st["color"], marker=st["marker"], ls="none")
        ax.plot([], [], color=st["color"], marker=st["marker"], ls=st["ls"],
                label=(f"Selected ({name})" if name == "EHVC" else name) if codec == "EHVC" else codec)
    ax.set_xlabel("Bitrate (kbps)")
    ax.set_ylabel("Y-PSNR (dB)")
    ax.set_title(f"RD Curve Comparison - {seq}")
    ax.grid(True, alpha=0.4)
    ax.legend()
    fig.tight_layout()
    path = os.path.join(out_dir, f"RD_{seq}.png")
    fig.savefig(path, dpi=200)
    plt.close(fig)
    return path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--anchors", required=True)
    ap.add_argument("--test", required=True)
    ap.add_argument("--test_codec", default="EHVC")
    ap.add_argument("--out_dir", default="figs")
    a = ap.parse_args()
    os.makedirs(a.out_dir, exist_ok=True)

    data = load(a.anchors)
    data.update(load(a.test))
    seqs = sorted({s for _, s in data})

    rows = []
    for seq in seqs:
        curves = {c: data[(c, s)] for (c, s) in data if s == seq}
        if a.test_codec in curves and a.test_codec != "EHVC":
            curves["EHVC"] = curves.pop(a.test_codec)
        print(f"\n== {seq} ==")
        for c, pts in curves.items():
            print(f"  {c:5s}: " + ", ".join(f"({r:.1f} kbps, {p:.2f} dB)" for r, p in pts))
            if len(pts) != 4:
                print(f"  ! {c} has {len(pts)} points (expected 4)")
        print("  ->", plot_seq(seq, curves, a.out_dir, a.test_codec))
        if "EHVC" not in curves:
            continue
        rt, pt = zip(*curves["EHVC"])
        for anchor in ["HEVC", "VVC"]:
            if anchor not in curves:
                continue
            ra, pa = zip(*curves[anchor])
            val, ov, frac = bd_rate_pchip(ra, pa, rt, pt)
            ref = ""
            if bd is not None:
                try:
                    ref = bd.bd_rate(list(ra), list(pa), list(rt), list(pt), method="pchip",
                                     require_matching_points=False)
                except Exception as e:  # e.g. too little overlap
                    ref = f"err: {e}"
            warn = " (WARNING: overlap < 50%, BD-rate unreliable)" if frac < 0.5 else ""
            print(f"  BD-rate {a.test_codec} vs {anchor}: {val:+.2f}%  overlap {ov:.2f} dB "
                  f"({frac*100:.0f}%){warn}" + (f"  [bjontegaard: {ref}]" if ref != "" else ""))
            rows.append(dict(seq=seq, comparison=f"{a.test_codec} vs. {anchor}", bd_rate=f"{val:+.2f}%",
                             overlap_db=f"{ov:.2f}", bjontegaard=ref))

    if rows:
        with open(os.path.join(a.out_dir, "bd_rate.csv"), "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        with open(os.path.join(a.out_dir, "bd_rate.md"), "w", encoding="utf-8") as f:
            f.write("| Sequence | Comparison | BD-rate (Y-PSNR, PCHIP) |\n|---|---|---|\n")
            for r in rows:
                f.write(f"| {r['seq']} | {r['comparison']} | {r['bd_rate']} |\n")
        print(f"\nBD-rate table -> {a.out_dir}/bd_rate.csv, bd_rate.md")
    if bd is None:
        print("(tip: `pip install bjontegaard` to cross-check with the course-recommended package)")


if __name__ == "__main__":
    main()
