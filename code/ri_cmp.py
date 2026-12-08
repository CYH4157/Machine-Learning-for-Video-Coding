"""reset_interval ablation: BD-rate of ri16 / ri64 / ri-1 vs the default ri32, plus
per-frame Y-PSNR drift (mean over frames 0-31 / 32-63 / 64-95 / 96-119).

    python code/ri_cmp.py [results dir]     # default: ehvc_results

The results dir holds results_reset/ri{16,32,64,-1}/ehvc.csv (+ results.json) from
run_reset_interval_ablation.sh and results_full/rgb/results_testseq_IP-1.json.
"""
import sys, csv, json, re, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(sys.argv[1] if len(sys.argv) > 1 else 'ehvc_results')
from analyze_rd import bd_rate_pchip
def load(p):
    d = {}
    for r in csv.DictReader(open(p)):
        d.setdefault(r['seq'], []).append((float(r['kbps']), float(r['ypsnr'])))
    return d
base = load('results_reset/ri32/ehvc.csv')
print('BD-rate vs ri32 (negative = saves bits)')
for ri in ['16', '64', '-1']:
    t = load(f'results_reset/ri{ri}/ehvc.csv')
    out = []
    for s in sorted(base):
        a = sorted(base[s]); b = sorted(t[s])
        bd, ov, fr = bd_rate_pchip([x[0] for x in a], [x[1] for x in a], [x[0] for x in b], [x[1] for x in b])
        out.append(f'{s} {bd:+.2f}% (ov {fr*100:.0f}%)')
    print(f'ri{ri}: ' + ' | '.join(out))
print('\nPer-frame Y-PSNR, mean over frames [0-31] / [32-63] / [64-95] / [96-119], q0 and q3')
for ri, path in [('32', 'results_full/rgb/results_testseq_IP-1.json'), ('-1', 'results_reset/ri-1/results.json'), ('64', 'results_reset/ri64/results.json')]:
    txt = re.sub(r'\bnan\b', 'NaN', open(path).read())
    j = json.loads(txt)
    for cls in j.values():
        for seq, pts in sorted(cls.items()):
            for q in ['000', '003']:
                p = pts[q]['frame_psnr_y'] if 'frame_psnr_y' in pts[q] else None
                b = pts[q].get('frame_bpp')
                if p is None: continue
                seg = lambda v, a, e: sum(v[a:e]) / len(v[a:e])
                print(f'ri{ri} {seq[:8]} q{q[-1]} psnr ' + ' '.join(f'{seg(p, a, e):.2f}' for a, e in [(0, 32), (32, 64), (64, 96), (96, 120)])
                      + '  bpp ' + ' '.join(f'{seg(b, a, e):.4f}' for a, e in [(1, 32), (32, 64), (64, 96), (96, 120)]))
