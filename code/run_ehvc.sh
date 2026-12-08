#!/usr/bin/env bash
# Run EHVC on TestSeq1..3 (YUV420, 1280x720, 120 frames, intra period -1).
# Requires setup_ehvc.sh; run inside the conda env:  PY=$(which python) bash run_ehvc.sh ...
#
#   bash run_ehvc.sh <intra_ckpt> <inter_ckpt> <dir with TestSeq1.yuv..TestSeq3.yuv> [extra test.py args]
#
# Extra args examples:
#   --force_frame_num 8                      quick smoke test
#   --rate_num 4 --i_frame_q_indexes 0 21 42 63   choose rate points for PSNR overlap
set -euo pipefail

I_CKPT=$(realpath "${1:?intra checkpoint}")
P_CKPT=$(realpath "${2:?inter checkpoint}")
ROOT=$(realpath "${3:?folder containing TestSeq1.yuv..TestSeq3.yuv}")
shift 3
CODE_DIR=$(cd "$(dirname "$0")" && pwd)
W=${EHVC_HOME:-$HOME/ehvc}
PY=${PY:-$W/.venv/bin/python}   # e.g. PY=$(which python) inside a conda env
OUT=${OUT_DIR:-$W/results}
cd "$W/NEVC/NEVC-1.0-EHVC"

CFG=./cfg/testseq_yuv420_IP-1.json
"$PY" "$CODE_DIR/make_ehvc_cfg.py" \
    --template ./cfg/dataset_config_rgb_allF_IP-1.json \
    --root "$ROOT" --out "$CFG" > /dev/null

mkdir -p "$OUT"
"$PY" test.py \
    --i_frame_model_path "$I_CKPT" \
    --p_frame_model_path "$P_CKPT" \
    --rate_num 4 \
    --test_config "$CFG" \
    --yuv420 1 \
    --cuda 1 \
    --output_frame_RD 1 \
    --worker 1 \
    --write_stream 1 \
    --verbose 1 \
    --output_path "$OUT/results_testseq_IP-1.json" \
    --stream_path "$OUT/bitstreams/" \
    "$@"

echo "done -> $OUT/results_testseq_IP-1.json"
