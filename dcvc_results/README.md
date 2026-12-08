# 補充比較：DCVC 系列在助教測試序列上的結果

這裡的結果**不是我們選定的論文（EHVC）**，只作為「其他學習式方法在同樣序列上的表現」參考。主結果見上一層的 `README.md`。

方法：DCVC-FM（CVPR 2024，https://github.com/microsoft/DCVC，`DCVC-family/DCVC-FM`，commit `cbdae87`），
用原生 YUV420、120 幀、只有第一幀是 I 幀、並寫出真實 bitstream。test_helper 會實際解碼每個 bitstream，並 assert 解碼端 PSNR 等於編碼端 PSNR。

只改編碼端設定（模型權重與解碼器沒動），下表標為 `DCVC-FM*`：
- `--reset_interval 9999`（預設 32）：不週期性重置時域特徵緩衝。TestSeq1 相對 HEVC 從 +28% 降到 +3%。
- `--rate_gop_size 8`、`intra_period 9999`（DCVC-FM 會把 −1 解讀成每一幀都是 I 幀）。
- TestSeq1 的 I 幀 q index 比 P 幀高 8（`q_i = q_p + 8`），P 幀 q 用 18/27/36/45；TestSeq2 用 q 27/36/45/54；TestSeq3 用 q 18/27/36/45。
- 試過但沒有用的：rate_gop_size 4（變差）、週期性高品質 P 幀（`--refresh_period`，+2.6–6%）、週期性 I 幀（intra period 32/40/64，TestSeq1 相對 HEVC +124% / +83% / +38%）、
  編碼端 latent 最佳化（`--tto_iters`，λ 調 1–25 倍都沒改善）。

## BD-rate（Y-PSNR，PCHIP，每條曲線 4 個連續位元率點）

錨點是助教的 QP 22/27/32 加上我們自己編的 QP 37（6 支都已編完，見 `hm_logs/`、`vtm_logs/`）。

| 序列 | vs HEVC (HM-18.0 LDB) | vs VVC (VTM-24.0 LDB) |
|---|---|---|
| TestSeq1（Mobcal） | −0.21% | +47.96% |
| TestSeq2（ParkRun） | −24.48% | −9.20% |
| TestSeq3（FourPeople） | −45.80% | −24.56% |

**TestSeq1 的 −0.21% 取決於選哪 4 個點。** 把 I/P 幀的 q 做成網格（q_p 14–50 × q_i 偏移 0–24）後，用事先固定的規則選 4 點（最接近 HEVC 各點 PSNR）是 +1.1%，
用整條 Pareto 前緣是 +4.7%，任選 4 點則從 −22% 到 +153% 都有。所以 TestSeq1 只能算「和 HEVC 差不多」，不能說贏。

## 候選比較（8 個點，預設設定）

| 方法 | TestSeq1 vs HEVC / VVC | TestSeq2 vs HEVC / VVC | TestSeq3 vs HEVC / VVC |
|---|---|---|---|
| DCVC-FM（原始設定） | +28.39% / +102.81% | −19.55% / −3.32% | −42.47% / −19.57% |
| DCVC-RT | +84.84% / +197.07% | −0.82% / +19.85% | −36.95% / −10.45% |
| DCVC-UF-LD（CVPR 2026） | +129.57% / +271.98% | +10.92% / +34.29% | −34.80% / −6.95% |

TestSeq1 的 sweep（`sweep1/`，相對 HEVC）：reset_interval 32 為 +28%、64 為 +7.4%、9999 為 +2.9%；rate_gop_size 4 變差（+20–27%）。

## 檔案

- `final_dcvcfm.csv`：最終 4 點；`fm8.csv`、`rt8.csv` 與 `*8.json`：8 點候選的原始結果。
- `anchors.csv`：HEVC / VVC 錨點（助教 QP22/27/32 + 自己編的 QP37）。
- `figs_final/`、`figs_fm8/`、`figs_rt8/`：RD 曲線與 BD 表；`sweep*/`：sweep 的原始 JSON。
- 腳本在 `../code/`：`setup_dcvc_rt.sh`、`run_dcvc_{rt,fm,uf}.sh`、`patch_dcvc_fm.py`、`sweep_fm.sh`、`sweep_fm2.sh`、`bd_from_json.py`。

重新產生圖表與 BD 表（在這個資料夾執行）：

```bash
python ../code/analyze_rd.py --anchors anchors.csv --test final_dcvcfm.csv --test_codec 'DCVC-FM*' --out_dir figs_final
python ../code/analyze_rd.py --anchors anchors.csv --test fm8.csv --test_codec DCVC-FM --out_dir figs_fm8
python ../code/analyze_rd.py --anchors anchors.csv --test rt8.csv --test_codec DCVC-RT --out_dir figs_rt8
python ../code/bd_from_json.py --anchors anchors.csv uf8.json fm8.json rt8.json
```

權重來源：Hugging Face 第三方鏡像 `LittleYang0531/DCVC-family`（SHA-256 與鏡像記錄一致，以 `weights_only=True` 載入）。
