#!/usr/bin/env bash
# DCVC-RT (CVPR 2025) environment setup on the lab server (Ubuntu, H100, driver 550 / CUDA 12.4,
# no system nvcc). Installs into ~/dcvc, conda env "dcvcrt" (conda-forge only).
#
#   bash setup_dcvc_rt.sh
#
# Notes:
#  * Source: https://github.com/microsoft/DCVC, folder DCVC-family/DCVC-RT (repo main is DCVC-UF now).
#  * torch 2.6.0 + cu124 matches driver 550. nvcc comes from conda-forge (cuda-nvcc 12.4) so the
#    fused CUDA inference kernels can be built; if that build fails DCVC-RT falls back to pytorch
#    ("cannot import cuda implementation for inference, fallback to pytorch") - slower, same result.
#  * numpy<2 kept for the pybind11 rANS coder (same silent-corruption risk as EHVC).
#  * Pretrained weights (cvpr2025_image.pth.tar, cvpr2025_video.pth.tar) are on OneDrive; place them
#    in $W/DCVC/DCVC-family/DCVC-RT/checkpoints/.
set -euo pipefail
W=${DCVC_HOME:-$HOME/dcvc}
ENV=${DCVC_ENV:-dcvcrt}
COMMIT=${DCVC_COMMIT:-cbdae87}
mkdir -p "$W" && cd "$W"
[ -d DCVC ] || git clone https://github.com/microsoft/DCVC.git
git -C DCVC checkout -q "$COMMIT"
R="$W/DCVC/DCVC-family/DCVC-RT"

source "${CONDA_BASE:-$HOME/miniconda3}/etc/profile.d/conda.sh"
conda env list | grep -qE "^$ENV\s" || conda create -y -q -n "$ENV" -c conda-forge --override-channels \
    python=3.12 cuda-nvcc=12.4 cuda-cudart-dev=12.4 cuda-version=12.4 gxx_linux-64=12 cmake ninja
set +u; conda activate "$ENV"; set -u
pip install -q torch==2.6.0 torchvision==0.21.0 --index-url https://download.pytorch.org/whl/cu124
pip install -q -r "$R/requirements.txt"
pip install -q "numpy<2"
python -c "import torch, numpy; print('torch', torch.__version__, '| cuda', torch.cuda.is_available(), '| numpy', numpy.__version__)"

# entropy coder (C++/pybind11)
cd "$R/src/cpp" && pip install -q --no-build-isolation . 2>&1 | tail -3
# fused CUDA kernels (optional; H100 = sm_90)
export CUDA_HOME="$CONDA_PREFIX" TORCH_CUDA_ARCH_LIST="9.0"
cd "$R/src/layers/extensions/inference" && (pip install -q --no-build-isolation . 2>&1 | tail -3 \
    || echo "WARN: CUDA kernel build failed, will fall back to pytorch")
python -c "import MLCodec_extensions_cpp; print('rANS ok')"
python -c "import inference_extensions_cuda; print('cuda kernels ok')" || true
echo "setup done: conda activate $ENV"
