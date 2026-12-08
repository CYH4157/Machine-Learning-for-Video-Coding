#!/usr/bin/env bash
# Build HM-18.0 + VTM-24.0 (TA versions) and encode TestSeq1..3 at QP 37, LDB,
# using the TA's unmodified cfg files and scripts. The six encodes run in parallel.
#
#   bash run_anchors_qp37.sh <FinalProject dir> <work dir>
#
# Results: <work>/HEVC/logs/TestSeqN_HM_LDB_QP37.log
#          <work>/VVC/logs/TestSeqN_VTM_lowdelay_QP37.log
# then:    python collect_anchors.py --ref <FinalProject>/"Reference RD Data"/reference_rd_data.csv \
#                 --hm_logs <work>/HEVC/logs --vtm_logs <work>/VVC/logs
set -euo pipefail
FP=$(realpath "${1:?FinalProject dir (TA release)}")
W=$(realpath -m "${2:?work dir}")
SEQ="$FP/Test Sequences"
mkdir -p "$W"
(cd "$SEQ" && sha256sum -c SHA256SUMS)

# ---------- HM-18.0 via the TA's build script (in a copy of the TA folder)
rm -rf "$W/HEVC"; cp -r "$FP/HEVC Reference Encoders" "$W/HEVC"
(cd "$W/HEVC" && bash build_hm.sh)

# ---------- VTM-24.0 (commit ca331de, per VTM_README.md)
rm -rf "$W/VVC"; cp -r "$FP/VVC Reference Encoders" "$W/VVC"
if [ ! -x "$W/VTM/bin/EncoderAppStatic" ]; then
  rm -rf "$W/VTM"
  git clone -q --branch VTM-24.0 --depth 1 https://vcgit.hhi.fraunhofer.de/jvet/VVCSoftware_VTM.git "$W/VTM"
  git -C "$W/VTM" log --oneline -1
  cmake -S "$W/VTM" -B "$W/VTM/build" -DCMAKE_BUILD_TYPE=Release > "$W/VTM_cmake.log"
  cmake --build "$W/VTM/build" -j"$(nproc)" --target EncoderApp > "$W/VTM_build.log"
fi
VTM_ENC=$(find "$W/VTM/bin" -type f -name "EncoderAppStatic" -perm -u+x | head -n 1)
[ -n "$VTM_ENC" ] || { echo "EncoderAppStatic not found" >&2; exit 1; }

# ---------- QP 37 encodes, 6 in parallel
mkdir -p "$W/HEVC/logs" "$W/HEVC/out" "$W/VVC/logs" "$W/VVC/out"
pids=()
for s in TestSeq1 TestSeq2 TestSeq3; do
  # HM: same command as the TA's hm_commands.sh
  ( cd "$W/HEVC" && bin/TAppEncoder -c cfg/encoder_lowdelay_main10.cfg -c "cfg/$s.cfg" \
        -i "$SEQ/$s.yuv" -q 37 -b "out/${s}_HM_LDB_QP37.bin" -o "" \
        > "logs/${s}_HM_LDB_QP37.log" 2>&1 ) & pids+=($!)
  # VTM: same command as the TA's encode_vtm.sh (input path given with -i)
  ( cd "$W/VVC" && "$VTM_ENC" -c cfg/encoder_lowdelay_vtm.cfg -c "cfg/$s.cfg" \
        -i "$SEQ/$s.yuv" -q 37 -b "out/${s}_VTM_lowdelay_QP37.bin" -o "out/${s}_VTM_lowdelay_QP37_rec.yuv" \
        > "logs/${s}_VTM_lowdelay_QP37.log" 2>&1 ) & pids+=($!)
done
echo "started ${#pids[@]} encodes: ${pids[*]}"
fail=0; for p in "${pids[@]}"; do wait "$p" || fail=1; done
grep -H -E "^[[:space:]]*[0-9]+[[:space:]]+a[[:space:]]" "$W"/HEVC/logs/*QP37.log "$W"/VVC/logs/*QP37.log
exit $fail
