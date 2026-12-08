"""Build anchors.csv = TA reference RD data (QP 22/27/32) + our QP 37 encodes.

    python collect_anchors.py --ref "../FinalProject/Reference RD Data/reference_rd_data.csv" \
        --hm_logs  path/to/HEVC/logs  --vtm_logs path/to/VTM/logs  --out anchors.csv

QP 37 values are read from the encoder summary line "<frames> a <kbps> <Y-PSNR> ...",
as the TA instructions say (same line hm_commands.sh / encode_vtm.sh print).
Log names follow the TA scripts:
    HM : TestSeqN_HM_LDB_QP37.log
    VTM: TestSeqN_VTM_lowdelay_QP37.log
"""
import argparse
import csv
import os
import re
import sys

SEQS = ["TestSeq1", "TestSeq2", "TestSeq3"]
LINE = re.compile(r"^\s*(\d+)\s+a\s+([\d.]+)\s+([\d.]+)", re.M)


def summary(path):
    m = LINE.search(open(path, errors="ignore").read())
    if not m:
        print(f"WARNING: no summary line 'a' in {path} (encode unfinished?) - skipped", file=sys.stderr)
        return None
    frames, kbps, y = int(m.group(1)), float(m.group(2)), float(m.group(3))
    if frames != 120:
        print(f"WARNING: {path} has {frames} frames, expected 120", file=sys.stderr)
    return kbps, y


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", required=True)
    ap.add_argument("--hm_logs")
    ap.add_argument("--vtm_logs")
    ap.add_argument("--qp", type=int, default=37)
    ap.add_argument("--out", default="anchors.csv")
    a = ap.parse_args()

    rows = []
    with open(a.ref, newline="") as f:
        for r in csv.DictReader(f):
            rows.append(dict(codec=r["codec"], seq=r["sequence"], point=f"QP{r['qp']}",
                             kbps=float(r["bitrate_kbps"]), ypsnr=float(r["y_psnr_db"]),
                             source="TA reference"))
    for codec, d, pat in [("HEVC", a.hm_logs, "{s}_HM_LDB_QP{q}.log"),
                          ("VVC", a.vtm_logs, "{s}_VTM_lowdelay_QP{q}.log")]:
        if not d:
            continue
        for s in SEQS:
            p = os.path.join(d, pat.format(s=s, q=a.qp))
            if not os.path.exists(p):
                print(f"missing {p} - skipped", file=sys.stderr)
                continue
            res = summary(p)
            if res is None:
                continue
            kbps, y = res
            rows.append(dict(codec=codec, seq=s, point=f"QP{a.qp}", kbps=kbps, ypsnr=y,
                             source="our encode"))

    rows.sort(key=lambda r: (r["seq"], r["codec"], r["kbps"]))
    with open(a.out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["codec", "seq", "point", "kbps", "ypsnr", "source"])
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        print(f"{r['seq']} {r['codec']:4s} {r['point']:5s} {r['kbps']:11.4f} kbps  {r['ypsnr']:.4f} dB  ({r['source']})")
    print("wrote", a.out)


if __name__ == "__main__":
    main()
