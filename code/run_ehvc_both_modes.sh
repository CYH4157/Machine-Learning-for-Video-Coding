#!/usr/bin/env bash
# Run EHVC on TestSeq1..3 in both input modes (run inside the "ehvc" conda env):
#   YUV mode : test.py --yuv420 1 reads the YUV420 files directly (GPU $GPU_YUV)
#   RGB mode : YUV -> BT.601 RGB PNG (yuv2png.py), test.py --yuv420 0 = the
#              path the EHVC authors used for their paper results (GPU $GPU_RGB)
#
#   bash run_ehvc_both_modes.sh <seq dir> <out dir> [extra test.py args, e.g. --rate_num 6]
set -euo pipefail
SEQ=$(realpath "${1:?dir with TestSeq1..3.yuv}")
OUT=$(realpath -m "${2:?output dir}")
shift 2
EXTRA=("$@")
CODE=$(cd "$(dirname "$0")" && pwd)
W=${EHVC_HOME:-$HOME/ehvc}
E="$W/NEVC/NEVC-1.0-EHVC"
I="$W/checkpoints/models/nevc1.0_intra.pth.tar"
P="$W/checkpoints/models/nevc1.0_inter.pth.tar"
PY=$(which python)
GPU_YUV=${GPU_YUV:-1}
GPU_RGB=${GPU_RGB:-2}
mkdir -p "$OUT"

# ---- YUV mode
( CUDA_VISIBLE_DEVICES=$GPU_YUV PY=$PY OUT_DIR="$OUT/yuv" \
    bash "$CODE/run_ehvc.sh" "$I" "$P" "$SEQ" "${EXTRA[@]}" > "$OUT/yuv.log" 2>&1 ) &
pid_yuv=$!

# ---- RGB mode
(
  set -e
  for s in TestSeq1 TestSeq2 TestSeq3; do
    [ -f "$OUT/png/$s/im00120.png" ] || "$PY" "$CODE/yuv2png.py" "$SEQ/$s.yuv" "$OUT/png/$s" --ehvc_dir "$E"
  done
  "$PY" - "$E/cfg/dataset_config_rgb_allF_IP-1.json" "$OUT/png" "$E/cfg/testseq_rgb_IP-1.json" <<'EOF'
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
  CUDA_VISIBLE_DEVICES=$GPU_RGB "$PY" test.py --i_frame_model_path "$I" --p_frame_model_path "$P" \
      --rate_num 4 --test_config cfg/testseq_rgb_IP-1.json --yuv420 0 --cuda 1 \
      --output_frame_RD 1 --worker 1 --write_stream 1 --verbose 1 \
      --stream_path "$OUT/rgb/bitstreams/" --output_path "$OUT/rgb/results_testseq_IP-1.json" "${EXTRA[@]}"
) > "$OUT/rgb.log" 2>&1 &
pid_rgb=$!

fail=0
wait $pid_yuv || { echo "YUV mode failed, see $OUT/yuv.log"; fail=1; }
wait $pid_rgb || { echo "RGB mode failed, see $OUT/rgb.log"; fail=1; }
for m in yuv rgb; do
  [ -f "$OUT/$m/results_testseq_IP-1.json" ] && \
    "$PY" "$CODE/parse_ehvc.py" "$OUT/$m/results_testseq_IP-1.json" --codec "EHVC-$m" --out "$OUT/ehvc_$m.csv"
done
exit $fail
