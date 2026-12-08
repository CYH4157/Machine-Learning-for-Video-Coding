#!/usr/bin/env bash
# EHVC environment setup (tested on Ubuntu 24.04, H100, driver 550 / CUDA 12.4, miniconda).
#
#   bash setup_ehvc.sh                 # installs into ~/ehvc, conda env "ehvc"
#
# Differences from the official NEVC-1.0-EHVC README, all required to get
# correct results:
#  * numpy<2 : pybind11 v2.9.2 (fetched by src/cpp) predates numpy 2 support.
#    With numpy 2.x the rANS encoder/decoder silently mis-reads the symbol
#    arrays: the bitstream decodes to garbage (~7 dB PSNR) with no error.
#  * cmake from pip (4.x) needs -DCMAKE_POLICY_VERSION_MINIMUM=3.5 for the
#    bundled pybind11; build_entropy.sh's hard-coded /home/tiger/... Python
#    path is replaced by the env's Python.
#  * test.py patched by patch_test_py.py (q-index NameError, two --yuv420 crashes).
#  * conda env created from conda-forge only (no Anaconda ToS needed).
# For RTX 50-series (sm_120) use torch 2.7.1 + cu128 instead of 2.3.1 + cu121.
set -euo pipefail
CODE_DIR=$(cd "$(dirname "$0")" && pwd)
W=${EHVC_HOME:-$HOME/ehvc}
ENV=${EHVC_ENV:-ehvc}
mkdir -p "$W" && cd "$W"

# 1. source, pinned to the evaluated commit
[ -d NEVC ] || git clone https://github.com/bytedance/NEVC.git
git -C NEVC checkout -q 52a4c95
E="$W/NEVC/NEVC-1.0-EHVC"

# 2. conda env + packages
source "$(conda info --base)/etc/profile.d/conda.sh"
conda env list | grep -qE "^$ENV\s" || conda create -y -q -n "$ENV" -c conda-forge --override-channels python=3.11
conda activate "$ENV"
pip install -q torch==2.3.1 torchvision==0.18.1 --index-url https://download.pytorch.org/whl/cu121
pip install -q -r "$E/requirements.txt" cmake huggingface_hub
pip install -q "numpy<2"          # must come last: see header
python -c "import torch, numpy; print('torch', torch.__version__, '| cuda', torch.cuda.is_available(), '| numpy', numpy.__version__)"

# 3. patch test.py
python "$CODE_DIR/patch_test_py.py" "$E/test.py"

# 4. build the entropy coder (C++ / pybind11)
rm -rf "$E/src/build" && mkdir -p "$E/src/build" && cd "$E/src/build"
cmake ../cpp -DCMAKE_BUILD_TYPE=Release -DCMAKE_POLICY_VERSION_MINIMUM=3.5 \
      -DPYTHON_EXECUTABLE="$(which python)" > cmake.log
make -j"$(nproc)" > make.log
ls "$E/src/models"/MLCodec_*.so

# 5. pretrained weights (Hugging Face ByteDance/NEVC1.0)
python - <<EOF
from huggingface_hub import hf_hub_download
for f in ["models/nevc1.0_intra.pth.tar", "models/nevc1.0_inter.pth.tar"]:
    print(hf_hub_download("ByteDance/NEVC1.0", f, local_dir="$W/checkpoints"))
EOF
sha256sum "$W"/checkpoints/models/*.pth.tar
# expected:
# 75907ad25a572e64dc58fd832c0c8877c0a39734d77b80383066f656240eec37  nevc1.0_intra.pth.tar
# 991679f77367bda9d0d65045155607b9b98170a8e23c71ceaba3ab5dfdeb7cb9  nevc1.0_inter.pth.tar
echo "setup done: conda activate $ENV; then bash $CODE_DIR/run_ehvc.sh ..."
