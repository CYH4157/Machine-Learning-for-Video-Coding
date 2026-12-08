#!/usr/bin/env bash
# Ablation: EHVC context-refresh period (test.py --reset_interval, default 32).
# RGB mode, TestSeq1..3, 120 frames, intra period -1. One GPU per setting.
# Needs the PNGs made by run_ehvc_both_modes.sh (<png dir>/TestSeqN/im00001.png ...).
#
#   bash run_reset_interval_ablation.sh <png dir> <out dir> [interval:gpu ...]
#   default settings: 16:1 64:2 -1:3   (-1 = never refresh)
set -euo pipefail
PNG=$(realpath "${1:?png dir}")
OUT=$(realpath -m "${2:?output dir}")
shift 2
SETTINGS=("$@")
[ $# -eq 0 ] && SETTINGS=(16:1 64:2 -1:3)
CODE=$(cd "$(dirname "$0")" && pwd)
W=${EHVC_HOME:-$HOME/ehvc}
E="$W/NEVC/NEVC-1.0-EHVC"
I="$W/checkpoints/models/nevc1.0_intra.pth.tar"
P="$W/checkpoints/models/nevc1.0_inter.pth.tar"
PY=$(which python)
mkdir -p "$OUT"

# config for the PNG frames (same as run_ehvc_both_modes.sh)
"$PY" - "$E/cfg/dataset_config_rgb_allF_IP-1.json" "$PNG" "$OUT/testseq_rgb_IP-1.json" <<'EOF'
import json, sys
tmpl, root, out = sys.argv[1:]
c = json.load(open(tmpl))
cls = next(iter(c["test_classes"].values()))
cls.update(test=1, base_path="", src_type="png",
           sequences={f"TestSeq{i}": dict(width=1280, height=720, frames=120, gop=120) for i in (1, 2, 3)})
c["root_path"] = root
c["test_classes"] = {"TestSeq": cls}
json.dump(c, open(out, "w"), indent=2)
EOF

cd "$E"
pids=()
for s in "${SETTINGS[@]}"; do
  ri=${s%%:*}; gpu=${s##*:}
  d="$OUT/ri$ri"; mkdir -p "$d"
  CUDA_VISIBLE_DEVICES=$gpu "$PY" test.py --i_frame_model_path "$I" --p_frame_model_path "$P" \
      --rate_num 4 --test_config "$OUT/testseq_rgb_IP-1.json" --yuv420 0 --cuda 1 \
      --output_frame_RD 1 --worker 1 --write_stream 1 --verbose 1 --reset_interval "$ri" \
      --stream_path "$d/bitstreams/" --output_path "$d/results.json" > "$d/run.log" 2>&1 &
  pids+=($!)
done
fail=0; for p in "${pids[@]}"; do wait "$p" || fail=1; done
for s in "${SETTINGS[@]}"; do
  ri=${s%%:*}
  [ -f "$OUT/ri$ri/results.json" ] && "$PY" "$CODE/parse_ehvc.py" "$OUT/ri$ri/results.json" \
      --codec "EHVC" --out "$OUT/ri$ri/ehvc.csv" > /dev/null
done
exit $fail
