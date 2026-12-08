#!/usr/bin/env bash
# Encoder-side parameter sweep for DCVC-FM on one sequence (decoder/model unchanged).
#   bash sweep_fm.sh <seq name e.g. TestSeq1> <dir with yuv> "<q_p list>"
# Varies (env DS, GS, RS override): I-frame q offset d (q_i = q_p + d), --rate_gop_size, --reset_interval.
# Each config -> $W/sweep_fm/<seq>/<tag>.json
set -euo pipefail
SEQ=${1:?seq}; ROOT=$(realpath "${2:?yuv dir}"); QP=${3:-"18 27 36 45 54 63"}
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
for d in ${DS:-0 8 16}; do
  QI=""; for q in $QP; do v=$((q + d)); [ $v -gt 63 ] && v=63; QI="$QI $v"; done
  for g in ${GS:-8 4}; do
    for r in ${RS:-32 64 9999}; do
      tag="d${d}_g${g}_r${r}"
      [ -f "$OUTD/$tag.json" ] && continue
      OUT_DIR="$OUTD/tmp_$tag" bash "$W/run_dcvc_fm.sh" "$ROOT" --test_config "$CFG" \
        --rate_num $n --q_indexes_p $QP --q_indexes_i $QI --rate_gop_size $g --reset_interval $r \
        --output_path "$OUTD/$tag.json" > "$OUTD/$tag.log" 2>&1 || echo "FAIL $tag"
      rm -rf "$OUTD/tmp_$tag"
      echo "$tag done"
    done
  done
done
