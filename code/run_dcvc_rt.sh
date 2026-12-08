#!/usr/bin/env bash
# Run DCVC-RT (CVPR 2025) on TestSeq1..3 in native YUV420 (1280x720, 120 frames, intra period -1).
# Requires setup_dcvc_rt.sh.
#
#   bash run_dcvc_rt.sh <dir with TestSeq1.yuv..TestSeq3.yuv> [extra test_video.py args]
#
# Defaults: 8 rate points (qp 0,9,18,27,36,45,54,63 of the model's 64 levels) so that 4 points with
# good PSNR overlap against HM/VTM can be picked afterwards. Override, e.g.:
#   --rate_num 4 --qp_i 30 40 50 63 --qp_p 30 40 50 63
#   --force_frame_num 8          quick smoke test
# GPUs: GPU0 on the lab server has ECC errors -> default CUDA ids 1 2 3 (CUDA_IDS env to change).
set -euo pipefail
ROOT=$(realpath "${1:?folder containing TestSeq1.yuv..TestSeq3.yuv}")
shift
W=${DCVC_HOME:-$HOME/dcvc}
R="$W/DCVC/DCVC-family/DCVC-RT"
OUT=${OUT_DIR:-$W/results}
CUDA_IDS=${CUDA_IDS:-"1 2 3"}
source "${CONDA_BASE:-$HOME/miniconda3}/etc/profile.d/conda.sh"
set +u; conda activate "${DCVC_ENV:-dcvcrt}"; set -u
mkdir -p "$OUT"

CFG="$OUT/testseq_yuv420_IP-1.json"
python - "$ROOT" "$CFG" <<'EOF'
import json, os, sys
root, out = sys.argv[1], sys.argv[2]
seqs = {f"TestSeq{i}.yuv": {"width": 1280, "height": 720, "frames": 120, "intra_period": -1}
        for i in (1, 2, 3)}
cfg = {"root_path": os.path.dirname(root),
       "test_classes": {"TestSeq": {"test": 1, "base_path": os.path.basename(root),
                                    "src_type": "yuv420", "sequences": seqs}}}
json.dump(cfg, open(out, "w"), indent=4)
print("wrote", out)
EOF

cd "$R"
python test_video.py \
    --model_path_i ./checkpoints/cvpr2025_image.pth.tar \
    --model_path_p ./checkpoints/cvpr2025_video.pth.tar \
    --rate_num 8 \
    --test_config "$CFG" \
    --cuda 1 --cuda_idx $CUDA_IDS -w 3 \
    --write_stream 1 \
    --force_zero_thres 0.12 \
    --force_intra_period -1 \
    --reset_interval 64 \
    --force_frame_num -1 \
    --check_existing 0 \
    --verbose_json 1 \
    --verbose 1 \
    --stream_path "$OUT/bitstreams" \
    --output_path "$OUT/results_testseq_IP-1.json" \
    "$@"
echo "done -> $OUT/results_testseq_IP-1.json"
