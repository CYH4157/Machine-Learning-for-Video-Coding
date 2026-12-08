# HANDOFF — EHVC final project (updated 2026-12-08)

Deadline 12/13 23:50. Category B (fully learned). Presentation 70% / reproducibility 20% / report 10%.
Group 23: 315552049 陳旻濠, 314553030 沈靖棠, 413551007 江衍涵, 413551002 塗晨睿.

## Update 2026-12-08 (third session) — slides
- **Slides done** (9 min, 12 main slides + appendices A–C, speaker notes ≈ 8:30 total). They are in the local Dropbox project folder, not in this repo:
  `EHVC_final_presentation.pptx` (Chinese) and `EHVC_final_presentation_EN.pptx` (English slides, Chinese speaker notes).
- **Slide figures** are on the server in `~/ehvc/slides_fig/`: `fig10_rd_overlap.png`, `fig11a_reset_interval_bd.png`, `fig11b_seq3_perframe.png`;
  paper crops in `slides_fig/paper/` (pdftoppm, 300 dpi). Script: `~/ehvc/code/slide_figs.py` (run with `~/venvs/bdcheck/bin/python`). The user asked not to add it to the repo for now.
- **Paper numbers used on the slides** (EHVC, arXiv 2509.04118): Table 6 ablation −10.47 / −12.74 / −13.09 / −13.49%; Table 4 (IP −1) average −17.04%; Table 3 (IP 32) −17.14%;
  1311 kMACs/pixel vs DCVC-FM 1125; 0.93 / 0.84 s per frame (enc / dec) vs 0.91 / 0.81 s.
- **Correction:** the paper's +2.32% vs VTM is the HEVC Class E average (FourPeople, Johnny, KristenAndSara), not FourPeople alone. Fixed here and in README.md.

## Update 2026-12-08 (second session) — read this first
- **Rules check (FinalProject.pdf p.7, 12, 15):** Category B means running *the selected paper's method* (EHVC) at 4 bitrates and comparing with HEVC/VVC.
  There is no BD-rate threshold; the −20.9% / +9.5% on p.8 is only an example. So the main result is EHVC as reproduced; DCVC-FM is at most a supplementary comparison. The user agreed and stopped the DCVC-FM Seq1 push.
- **Backup of all results before this session (read-only):** `~/results_backup_20261208_before_seq1/` (ehvc final/results_full/results_reset/anchors, dcvc sweep_fm/results_*, scripts). The user wants the original results kept.
- **PSNR overlap check (EHVC RGB vs anchors):** the overlap covers 80–100% of the EHVC curve but only 27–36% of the anchor curve (EHVC spans 2.3–3.0 dB, anchors 7–11 dB).
  `bjontegaard` 1.3.0 (`~/venvs/bdcheck`, a separate venv) gives identical BD-rates but warns on all 6 (default min_overlap 75%).
  EHVC interpolates log q_scale between the 4 checkpoint anchors (q index 0–63 = anchor 0..3), so the range cannot widen without extrapolating q_scale (untrained; user decision, not done).
- **README rewritten around EHVC** (raw data, BD-rate + overlap table, reset_interval improvement, reproduction steps; DCVC moved to a supplementary section). Committed as `807206a` and pushed.
- **DCVC-FM Seq1 experiments (all in `~/dcvc/sweep_grid/TestSeq1/`, analysis script `~/dcvc/pareto_bd.py`):**
  - Seq1 bits: the I frame is about half of the total at low rates (P frames ≈ 0.002 bpp). FM/RT/UF intra models are within 3% of each other.
  - I/P q grid (q_p 14–50 × q_i offset 0–24): fixed-rule 4 points (nearest the HEVC PSNRs) +1.1% vs HEVC, whole Pareto front +4.7%; any 4-subset ranges −22% to +153%, so the earlier −0.21% depended on point choice.
  - Periodic intra (intra period 32/40/64, q_i = q_p + 8): much worse, +124% / +83% / +38% vs HEVC.
  - DCVC-FM caps at about 36.5 dB on Seq1 (q 63) and every rate loses about 1 dB after frame 80.
  - Conclusion: no robust Seq1 gain from encoder-side settings.
- Gotcha: `pgrep -f <name>` over ssh matches the ssh command line itself; use `pgrep -f "[n]ame"`.

## Server
- `ssh <server>` (lab server; address and account are in the local, git-ignored `code/server.local.md`), work dir `~/ehvc/`, code copy `~/ehvc/code/` (= this folder).
- Python: `~/miniconda3/envs/ehvc/bin/python` (`conda` is not on PATH in a non-interactive ssh shell). numpy must be <2.
- GPU0 is broken (ECC errors); use GPUs 1–3, shared with the teammate's dcvcrt jobs. SSH is flaky, so launch long jobs with `setsid nohup`.
- **User constraint: keep results on the server; do not copy them back to local until the user asks.**

## Done
- EHVC in RGB mode (yuv→BT.601 PNG, then test.py `--yuv420 0`, Y-PSNR from psnr_y), 120 frames, q 0–3:
  `~/ehvc/results_full/ehvc_rgb.csv`. The YUV mode (`--yuv420 1`) is buggy and 6–7 dB worse (checked with verify_modes.py).
- Anchors: TA's QP22/27/32 plus our own QP37 encodes for all 6 (HM-18.0, VTM-24.0): `~/ehvc/final/anchors.csv`.
- Final BD-rate (Y-PSNR, PCHIP), in `~/ehvc/final/bd_rate.md` and `RD_TestSeq*.png`:

| Seq | vs HEVC | vs VVC |
|---|---|---|
| TestSeq1 | +130.81% | +298.76% |
| TestSeq2 | +6.06% | +26.32% |
| TestSeq3 | −23.90% | +9.02% |

- Why it trails the paper: the paper uses RGB PSNR, while we score Y only; Mobcal and ParkRun are not in the paper's test sets; the paper's HEVC Class E average (FourPeople ≈ Seq3, Johnny, KristenAndSara) is +2.32% vs VTM, also losing to VVC, consistent with ours.
- In the released checkpoint, layer-wise q scale ≈ 1.0, so it is effectively inactive (a talking point). The default q_scale is the 4 trained anchors, so the teammate's q_scale hypothesis is wrong; their large BD numbers come from using the wrong PSNR fields.

## reset_interval ablation (done 2026-12-08)
- Results: `~/ehvc/results_reset/ri{16,32,64,-1}/` (ehvc.csv, bd_rate.md, RD png). Comparison script: `results_reset/ri_cmp.py`.
- BD-rate vs the default ri32: ri16 +23.5/+3.5/+8.0%; **ri64 −14.9/−1.9/−2.8%** (better on all three); ri-1 −17.6/−2.4/**+1.3%**.
- Never resetting (ri-1) lets Seq3's quality drift (q0: 40.12 → 38.54 dB over 120 frames), and longer sequences would drift more. ri64 is the safest improvement.
- With ri64 vs the anchors: Seq1 +91.43% / +226.58%, Seq2 +3.26% / +23.01%, Seq3 −26.36% / +5.27% (vs HEVC / vs VVC).
- Caveat: this tunes a test-time hyperparameter, not a retrained model.

## DCVC-FM alternative (merged from the DCVC session's handoff; details in `../dcvc_results/README.md`)
User goal: any method, or an improved one, that "passes the TA threshold". Working interpretation (**not yet confirmed with the user**): negative BD-rate vs HEVC on all three sequences. The TA's slide example shows −20.9% vs HEVC and +9.5% vs VVC, so losing to VVC is tolerated.

- Final (4 consecutive points, Y-PSNR, PCHIP), re-scored against the complete anchors in `~/ehvc/results_reset/dcvcfm_full/`:
  vs HEVC −0.21 / −24.48 / −45.80%; vs VVC +47.96 / −9.20 / −24.56%.
  Seq1's margin is tiny and depends on which 4 points are chosen.
- Settings (encoder side only; weights and decoder unchanged): `--reset_interval 9999`, `--rate_gop_size 8`, `intra_period 9999`, real bitstream, fp32.
  Seq1 uses `q_i = q_p + 8` with q_p 18/27/36/45; Seq2 uses q 27/36/45/54; Seq3 uses q 18/27/36/45.
  test_helper decodes every bitstream and asserts decoded PSNR == encoder PSNR; all passed.
- Candidates (8 points, default settings, vs HEVC / VVC):
  - DCVC-RT: +85/+197, −1/+38, −37/−10
  - DCVC-UF-LD (CVPR 2026): +130/+272, +11/+61, −35/−7
  - DCVC-FM (stock): +28/+103, −20/+4, −42/−20
  - Seq1 sweep: r32 +28%, r64 +7.4%, r9999 +2.9%, d8_r9999 +2.6%; gop 4 is worse (+20–27%); d16 +4.2%
- Did not help:
  - Periodic high-quality P frames (`--refresh_period`/`--refresh_dq`): +2.6–6%.
  - Encoder-side latent optimization (`--tto_iters`): at λ×1, PSNR drops 2 dB; at ×4–25, no gain. Greedy per-frame refinement breaks temporal feature propagation.
- Server: `~/dcvc/DCVC` = microsoft/DCVC @`cbdae87` (main = DCVC-UF; `DCVC-family/` holds RT and FM).
  - DCVC-FM is patched with `patch_dcvc_fm.py` (idempotent): bitstream name now includes the P-frame q; new args `--refresh_period`, `--refresh_dq`, `--q_offsets_p`, `--tto_*`. Defaults behave like the original.
  - Envs: `dcvcrt` (RT and FM; torch 2.6.0+cu124, numpy 1.26, scipy 1.13, cuda-nvcc 12.4 and CUDA dev headers from conda-forge) and `dcvcuf` (clone with UF's own extensions).
  - Weights come from the HF third-party mirror `LittleYang0531/DCVC-family` (user approved). SHA-256 matches the mirror's records; loaded with `weights_only=True`.
- Gotchas:
  - DCVC-FM reads intra_period −1 as "every frame intra"; use 9999.
  - `import torch` before importing the CUDA extension.
  - Run `set +u` before `conda activate`.
  - The FM CUDA build needs the libcusparse/cublas/cusolver/curand dev packages.
- Local results: `../dcvc_results/` (final_dcvcfm.csv, anchors.csv, figs_final/, sweep1..3/ raw JSON).
- Scripts (this folder): setup_dcvc_rt.sh, run_dcvc_{rt,fm,uf}.sh, patch_dcvc_fm.py, sweep_fm.sh (d/g/r sweep), sweep_fm2.sh (generic sweep, r9999 base), bd_from_json.py (`--pick4`).
- DCVC to-do:
  - Confirm the threshold with the user.
  - Seq1 margin: try motion-latent or multi-frame (temporally aware) latent optimization.
  - Packaging: README with repo URL + commit `cbdae87`, the patch, the weights source.
  - `analyze_rd.py` legend still says EHVC/Selected; rename to DCVC-FM for final figures.

## EHVC YUV mode (--yuv420 1), full 120 frames: `~/ehvc/results_full/ehvc_yuv.csv`, `results_reset/yuv_full/`
- Seq1 28.1–29.2 dB and Seq3 32.9–34.5 dB: no PSNR overlap with the anchors, so BD-rate is undefined.
- Seq2 q3 collapsed (P-frame bpp ≈ 0.0009, PSNR = 999.9 placeholder), so that point is invalid. This is the likely source of the teammate's "−19%".
  With the 3 valid points: +175% vs HEVC / +256% vs VVC, but overlap is only 0.38 / 0.13 dB, so unreliable.

## Combined comparison table (shown to the user 2026-12-08; vs HEVC / vs VVC)
| Seq | EHVC YUV | EHVC RGB (ri32) | EHVC RGB ri64 | DCVC-FM |
|---|---|---|---|---|
| Seq1 | N/A (no overlap) | +130.81 / +298.76 | +91.43 / +226.58 | −0.21 / +47.96 |
| Seq2 | invalid (q3 collapsed) | +6.06 / +26.32 | +3.26 / +23.01 | −24.48 / −9.20 |
| Seq3 | N/A (no overlap) | −23.90 / +9.02 | −26.36 / +5.27 | −45.80 / −24.56 |
- The teammate's table (YUV +1180 / −19 / +367, RGB +2767 / +151 / +1256) is wrong: extrapolation outside the overlap, the broken q3 point, and the wrong PSNR field / bitrate.

## Decision (resolved 2026-12-08)
- The main result is EHVC as reproduced, plus the analysis and the ri64 improvement. DCVC-FM is only a supplementary comparison (README supplementary section, slide appendix).

## Still to do
- Individual report per member (`{studentID}_report.pdf`).
- Package the submission as `23_final.zip` (slides, README, code).
- Done: README for the reproduction (repo URL, commit 52a4c95, setup, RGB mode, fps, kbps formula); slides.

## Key scripts (this folder)
setup_ehvc.sh, patch_test_py.py, yuv2png.py, run_ehvc_both_modes.sh, parse_ehvc.py, run_anchors_qp37.sh,
collect_anchors.py, analyze_rd.py, verify_modes.py, run_reset_interval_ablation.sh.
