# DCVC-FM（編碼端改良版）在助教測試序列上的結果

方法：DCVC-FM（CVPR 2024，https://github.com/microsoft/DCVC，`DCVC-family/DCVC-FM`，commit `cbdae87`），
用原生 YUV420、120 幀、只有第一幀是 I 幀、並寫出真實 bitstream。test_helper 會實際解碼每個 bitstream，並 assert 解碼端 PSNR 等於編碼端 PSNR。

只改編碼端設定（模型權重與解碼器沒動）：
- `--reset_interval 9999`（預設 32）：不週期性重置時域特徵緩衝。TestSeq1 相對 HEVC 從 +28% 降到 +3%。
- TestSeq1 的 I 幀 q index 比 P 幀高 8（`q_i = q_p + 8`），P 幀 q 用 18/27/36/45。
- `intra_period 9999`：DCVC-FM 會把 −1 解讀成每一幀都是 I 幀。
- 試過但沒有用的：rate_gop_size 4（變差）、週期性高品質 P 幀（`--refresh_period`，差不多持平）、編碼端 latent 最佳化（`--tto_iters`，λ 調 1–25 倍都沒改善）。

## BD-rate（Y-PSNR，PCHIP，每條曲線 4 個連續位元率點）

| 序列 | vs HEVC (HM-18.0 LDB) | vs VVC (VTM-24.0 LDB) |
|---|---|---|
| TestSeq1（Mobcal） | **−0.21%** | +47.96% |
| TestSeq2（ParkRun） | **−24.48%** | −3.69%（PSNR 重疊僅 34%，VVC QP37 尚未編完，不可靠） |
| TestSeq3（FourPeople） | **−45.80%** | **−24.56%** |

候選比較（8 個點，預設設定，vs HEVC / VVC）：DCVC-RT Seq1 +85/+197、Seq2 −1/+38、Seq3 −37/−10；
DCVC-UF-LD Seq1 +130/+272、Seq2 +11/+61、Seq3 −35/−7；DCVC-FM（原始設定）Seq1 +28/+103、Seq2 −20/+4、Seq3 −42/−20。

檔案：`final_dcvcfm.csv`（最終 4 點）、`anchors.csv`（助教 QP22/27/32 加上自己編的 QP37）、`figs_final/`（RD 曲線與 BD 表）、
`sweep*/`（原始 JSON）。腳本放在 `../code/`：`setup_dcvc_rt.sh`、`run_dcvc_{rt,fm,uf}.sh`、`patch_dcvc_fm.py`、
`sweep_fm.sh`、`sweep_fm2.sh`、`bd_from_json.py`。

尚未完成：VVC TestSeq2 的 QP37（VTM 還在伺服器 `~/ehvc/anchors/VVC` 編碼中）。編完後重跑
`collect_anchors.py` 和 `analyze_rd.py` 即可更新。
