#!/usr/bin/env bash
# Run DCVC-FM (CVPR 2024) on TestSeq1..3 in native YUV420 (1280x720, 120 frames, intra period -1, i.e. one I frame).
# NOTE: DCVC-FM treats intra_period -1 literally (frame_idx % -1 == 0 -> every frame intra), so 9999 is used.
# Same conda env as DCVC-RT (setup_dcvc_rt.sh). DCVC-FM's own extensions are built in-tree:
#   cd DCVC-family/DCVC-FM/src && mkdir build && cd build && \
#     cmake ../cpp -DCMAKE_BUILD_TYPE=Release -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -DPYTHON_EXECUTABLE=$(which python) && make -j
#   cd ../models/extensions && CUDA_HOME=$CONDA_PREFIX TORCH_CUDA_ARCH_LIST=9.0 python setup.py build_ext --inplace
# Weights: cvpr2024_image.pth.tar, cvpr2024_video.pth.tar in DCVC-FM/checkpoints/.
#
#   bash run_dcvc_fm.sh <dir with TestSeq1.yuv..TestSeq3.yuv> [extra test_video.py args]
# Default 8 rate points (q_index 0..63 evenly); override with --rate_num N --q_indexes_i ... --q_indexes_p ...
set -euo pipefail
ROOT=$(realpath "${1:?folder containing TestSeq1.yuv..TestSeq3.yuv}")
shift
W=${DCVC_HOME:-$HOME/dcvc}
R="$W/DCVC/DCVC-family/DCVC-FM"
OUT=${OUT_DIR:-$W/results_fm}
CUDA_IDS=${CUDA_IDS:-"1 2 3"}
source "${CONDA_BASE:-$HOME/miniconda3}/etc/profile.d/conda.sh"
set +u; conda activate "${DCVC_ENV:-dcvcrt}"; set -u
mkdir -p "$OUT"

CFG="$OUT/testseq_yuv420_IP-1.json"
python - "$ROOT" "$CFG" <<'EOF'
import json, os, sys
root, out = sys.argv[1], sys.argv[2]
seqs = {f"TestSeq{i}.yuv": {"width": 1280, "height": 720, "frames": 120, "intra_period": 9999}
        for i in (1, 2, 3)}
cfg = {"root_path": os.path.dirname(root),
       "test_classes": {"TestSeq": {"test": 1, "base_path": os.path.basename(root),
                                    "src_type": "yuv420", "sequences": seqs}}}
json.dump(cfg, open(out, "w"), indent=4)
print("wrote", out)
EOF

cd "$R"
python test_video.py \
    --model_path_i ./checkpoints/cvpr2024_image.pth.tar \
    --model_path_p ./checkpoints/cvpr2024_video.pth.tar \
    --rate_num 8 \
    --test_config "$CFG" \
    --cuda 1 --cuda_idx $CUDA_IDS -w 3 \
    --write_stream 1 \
    --force_intra_period 9999 \
    --force_frame_num -1 \
    --verbose_json 1 \
    --stream_path "$OUT/bitstreams" \
    --output_path "$OUT/results_testseq_IP-1.json" \
    "$@"
echo "done -> $OUT/results_testseq_IP-1.json"
