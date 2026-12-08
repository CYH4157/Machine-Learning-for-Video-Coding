#!/usr/bin/env bash
# Run DCVC-UF (CVPR 2026, repo main of microsoft/DCVC), low-delay variant (--model_structure ld),
# on TestSeq1..3 in native YUV420 (1280x720, 120 frames, intra period -1 = one I frame).
# The chunk-based HT-L/HT-S variants code several frames jointly (not low-delay), so LD is used
# to match the LDB anchors.
# Env "dcvcuf" = clone of "dcvcrt" with DCVC-UF's own extensions:
#   pip uninstall MLCodec_extensions_cpp inference_extensions_cuda; pip install psutil
#   git clone --depth 1 -b v4.4.1 https://github.com/NVIDIA/cutlass third_party/cutlass
#   (cd src/cpp && pip install --no-build-isolation .)
#   (cd src/layers/extensions/inference && CUDA_HOME=$CONDA_PREFIX pip install --no-build-isolation .)
# Weights: checkpoints/cvpr2026_image.pth.tar, checkpoints/cvpr2026_video_ld.pth.tar
#
#   bash run_dcvc_uf.sh <dir with TestSeq1.yuv..TestSeq3.yuv> [extra test_video.py args]
set -euo pipefail
ROOT=$(realpath "${1:?folder containing TestSeq1.yuv..TestSeq3.yuv}")
shift
W=${DCVC_HOME:-$HOME/dcvc}
R="$W/DCVC"
OUT=${OUT_DIR:-$W/results_uf}
CUDA_IDS=${CUDA_IDS:-"1 2 3"}
source "${CONDA_BASE:-$HOME/miniconda3}/etc/profile.d/conda.sh"
set +u; conda activate "${DCVC_ENV:-dcvcuf}"; set -u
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
    --model_path_i ./checkpoints/cvpr2026_image.pth.tar \
    --model_path_p ./checkpoints/cvpr2026_video_ld.pth.tar \
    --model_structure ld \
    --rate_num 8 \
    --test_config "$CFG" \
    --cuda_idx $CUDA_IDS -w 3 \
    --skip_thres 0.15 \
    --force_intra 0 \
    --reset_interval 128 \
    --verbose_json 1 \
    --verbose 1 \
    --stream_path "$OUT/bitstreams" \
    --output_path "$OUT/results_testseq_IP-1.json" \
    "$@"
echo "done -> $OUT/results_testseq_IP-1.json"
