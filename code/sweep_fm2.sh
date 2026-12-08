#!/usr/bin/env bash
# Generic DCVC-FM config sweep (needs patch_dcvc_fm.py applied).
#   bash sweep_fm2.sh <seq> <yuv dir> "<q_p list>" "tag1:extra args" "tag2:extra args" ...
# Base settings: q_i = q_p, --rate_gop_size 8, --reset_interval 9999 (best found), unless overridden.
# Results -> $W/sweep_fm/<seq>/<tag>.json
set -euo pipefail
SEQ=${1:?seq}; ROOT=$(realpath "${2:?yuv dir}"); QP=${3:?q_p list}; shift 3
W=${DCVC_HOME:-$HOME/dcvc}
OUTD="$W/sweep_fm/$SEQ"; mkdir -p "$OUTD"
CFG="$OUTD/cfg.json"
python3 - "$ROOT" "$CFG" "$SEQ" <<'EOF'
import json, os, sys
root, out, seq = sys.argv[1:4]
cfg = {"root_path": os.path.dirname(root),
       "test_classes": {"TestSeq": {"test": 1, "base_path": os.path.basename(root), "src_type": "yuv420",
           "sequences": {f"{seq}.yuv": {"width": 1280, "height": 720, "frames": 120, "intra_period": 9999}}}}}
json.dump(cfg, open(out, "w"), indent=4)
EOF
n=$(echo $QP | wc -w)
for spec in "$@"; do
  tag=${spec%%:*}; extra=${spec#*:}
  [ -f "$OUTD/$tag.json" ] && { echo "$tag exists"; continue; }
  # shellcheck disable=SC2086
  OUT_DIR="$OUTD/tmp_$tag" bash "$W/run_dcvc_fm.sh" "$ROOT" --test_config "$CFG" \
    --rate_num $n --q_indexes_p $QP --q_indexes_i $QP --rate_gop_size 8 --reset_interval 9999 \
    $extra --output_path "$OUTD/$tag.json" > "$OUTD/$tag.log" 2>&1 || echo "FAIL $tag"
  rm -rf "$OUTD/tmp_$tag"
  echo "$tag done"
done
