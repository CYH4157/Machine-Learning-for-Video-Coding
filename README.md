# Machine Learning for Video Coding — Final Project (Category B: Fully Learned Video Coding)

視訊壓縮 115-1 期末專題：在助教提供的三支測試序列上評估端到端神經視訊編碼器，並和 HEVC（HM-18.0）、VVC（VTM-24.0）的 LDB 設定比較 RD 表現與 BD-rate（Y-PSNR，PCHIP）。

| 方法 | 論文 | Repository / 版本 | 角色 |
|---|---|---|---|
| **EHVC** | *EHVC: Efficient Hierarchical Reference and Quality Structure for Neural Video Coding*, ACM MM 2025 | https://github.com/bytedance/NEVC（`NEVC-1.0-EHVC`），commit `52a4c95`；權重來自 HF `ByteDance/NEVC1.0` | 論文重現 |
| **DCVC-FM** | *Neural Video Compression with Feature Modulation*, CVPR 2024 | https://github.com/microsoft/DCVC（`DCVC-family/DCVC-FM`），commit `cbdae87` | 替代方法，加上編碼端改良 |
| DCVC-RT / DCVC-UF | CVPR 2025 / CVPR 2026 | 同上 repo（`DCVC-family/DCVC-RT`、repo 根目錄） | 候選比較 |

## 結果

測試條件：三支 1280×720、YUV420、8-bit 序列，各 120 幀（TestSeq1/2 為 50 fps，TestSeq3 為 60 fps），整段只有第一幀是 I 幀。
錨點是助教提供的 QP 22/27/32，加上我們自己用助教的 cfg 編的 QP 37。
位元率算法和 HM/VTM 相同：`kbps = bpp × 1280 × 720 × fps / 1000`。BD-rate 為負代表比錨點省位元率。

### DCVC-FM（只改編碼端設定），每條曲線 4 個連續位元率點

| 序列 | vs HEVC | vs VVC |
|---|---|---|
| TestSeq1（Mobcal，複雜畫面） | **−0.21%** | +47.96% |
| TestSeq2（ParkRun，快速運動） | **−24.48%** | **−9.20%** |
| TestSeq3（FourPeople，一般畫面） | **−45.80%** | **−24.56%** |

RD 曲線見 `dcvc_results/figs_final/RD_TestSeq*.png`，數據見 `dcvc_results/final_dcvcfm.csv`。
TestSeq2 vs VVC 的數字是在補完 VVC QP37 之後重算的；repo 裡的 `figs_final/bd_rate.md` 是補完之前產生的，那一格寫的是 −3.69%。

### EHVC（RGB 模式，論文作者使用的評測路徑）

| 序列 | vs HEVC | vs VVC |
|---|---|---|
| TestSeq1 | +130.81% | +298.76% |
| TestSeq2 | +6.06% | +26.32% |
| TestSeq3 | **−23.90%** | +9.02% |

`reset_interval` 消融實驗：改成 64 時三支序列都變好，相對預設值 32 的 BD-rate 為 −14.9% / −1.9% / −2.8%。

### 候選方法比較（預設設定，8 個位元率點，vs HEVC / vs VVC）

| 序列 | DCVC-RT | DCVC-UF（LD） | DCVC-FM（原始設定） |
|---|---|---|---|
| TestSeq1 | +85 / +197 | +130 / +272 | +28 / +103 |
| TestSeq2 | −1 / +38 | +11 / +61 | −20 / +4 |
| TestSeq3 | −37 / −10 | −35 / −7 | −42 / −20 |

### DCVC-FM 的編碼端改良（模型權重與解碼器不變）

| 改動 | 效果（TestSeq1 vs HEVC） |
|---|---|
| `--reset_interval` 32 → 64 → **9999**（不週期性重置時域特徵） | +28.3% → +7.4% → **+2.9%** |
| I 幀 q index 比 P 幀高 8（`q_i = q_p + 8`），只用在 TestSeq1 | +2.9% → +2.6%（8 點）；取 4 個連續點後為 −0.21% |
| `--rate_gop_size 4` | 變差（+20%～+27%） |
| 週期性高品質 P 幀（`--refresh_period/--refresh_dq`） | 沒效果（+2.6%～+6.2%） |
| 編碼端 latent 最佳化（`--tto_iters`） | 沒效果。逐幀貪婪最佳化會破壞時域特徵傳遞 |

每個 q index 都會寫進該幀的 SPS，所以原版解碼器可以直接解碼。測試程式會實際解碼每個 bitstream，並 assert 解碼端 PSNR 和編碼端一致，全部通過。

## 目錄結構

```
code/            所有腳本（環境建置、執行、patch、分析）
dcvc_results/    DCVC-RT/FM/UF 結果、最終 4 點數據、RD 圖、BD-rate 表、原始 JSON
FinalProject/    助教提供的 HM/VTM cfg 與腳本、參考 RD 資料、序列 metadata（YUV 不在 repo 裡）
```

## 重現步驟

環境：Linux、NVIDIA GPU（我們用 H100，driver 550 / CUDA 12.4）、miniconda（只用 conda-forge channel）、gcc/g++。
下面假設這個 repo clone 在 `~/repo`，助教的 `FinalProject` 資料夾（含三支 YUV）放在 `~/FinalProject`。

### 0. 測試序列

YUV 太大放不進 repo。可以直接用助教提供的檔案，或從 Xiph 原始來源重建（重建結果和助教的 SHA-256 完全一致）：

```bash
python ~/repo/code/fetch_testseqs.py "$HOME/repo/FinalProject/Test Sequences/metadata.csv" "$HOME/FinalProject/Test Sequences"
cd "$HOME/FinalProject/Test Sequences" && sha256sum -c ~/repo/FinalProject/Test\ Sequences/SHA256SUMS
```

### 1. HEVC / VVC 錨點（QP 37）

```bash
bash ~/repo/code/run_anchors_qp37.sh ~/FinalProject ~/anchors      # 編譯 HM-18.0 與 VTM-24.0，平行編 6 支
python ~/repo/code/collect_anchors.py --ref "$HOME/repo/FinalProject/Reference RD Data/reference_rd_data.csv" \
    --hm_logs ~/anchors/HEVC/logs --vtm_logs ~/anchors/VVC/logs --out anchors.csv
```

### 2. DCVC-FM（最終結果）

```bash
bash ~/repo/code/setup_dcvc_rt.sh      # 建立 ~/dcvc/DCVC @cbdae87 與 conda env "dcvcrt"（torch 2.6.0+cu124、numpy<2）
cd ~/dcvc/DCVC/DCVC-family/DCVC-FM
# 編譯 DCVC-FM 自己的 extension（rANS 與 flow warp）
mkdir -p src/build && cd src/build
cmake ../cpp -DCMAKE_BUILD_TYPE=Release -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -DPYTHON_EXECUTABLE=$(which python) && make -j
cd ../models/extensions && CUDA_HOME=$CONDA_PREFIX TORCH_CUDA_ARCH_LIST=9.0 python setup.py build_ext --inplace
# 權重 cvpr2024_image.pth.tar、cvpr2024_video.pth.tar 放到 DCVC-FM/checkpoints/
#   官方：README 裡的 OneDrive 連結；我們用的是 HF 鏡像 LittleYang0531/DCVC-family（SHA-256 見下方）
python ~/repo/code/patch_dcvc_fm.py ~/dcvc/DCVC/DCVC-family/DCVC-FM   # 編碼端 patch（冪等）
cp ~/repo/code/run_dcvc_fm.sh ~/repo/code/sweep_fm2.sh ~/dcvc/
```

最終的 4 個點（每個 q 點是獨立且確定性的編碼，結果和 `dcvc_results/` 裡的數字相同）：

```bash
cd ~/dcvc; R="$HOME/FinalProject/Test Sequences"
bash sweep_fm2.sh TestSeq1 "$R" "18 27 36 45" "final:--q_indexes_i 26 35 44 53"
bash sweep_fm2.sh TestSeq2 "$R" "27 36 45 54" "final:"
bash sweep_fm2.sh TestSeq3 "$R" "18 27 36 45" "final:"
# 輸出：~/dcvc/sweep_fm/TestSeqN/final.json
python ~/repo/code/bd_from_json.py --anchors anchors.csv ~/dcvc/sweep_fm/TestSeq*/final.json
```

`sweep_fm2.sh` 的基準設定是 `--reset_interval 9999 --rate_gop_size 8 --force_intra_period 9999 --write_stream 1`，預設用 GPU 1–3（環境變數 `CUDA_IDS` 可改）。

### 3. EHVC

```bash
bash ~/repo/code/setup_ehvc.sh                      # ~/ehvc，conda env "ehvc"，NEVC @52a4c95，下載權重
conda activate ehvc
bash ~/repo/code/run_ehvc_both_modes.sh "$HOME/FinalProject/Test Sequences" ~/ehvc/results_full   # YUV 與 RGB 兩種模式
python ~/repo/code/parse_ehvc.py ~/ehvc/results_full/rgb/results_testseq_IP-1.json --out ehvc_rgb.csv
python ~/repo/code/analyze_rd.py --anchors anchors.csv --test ehvc_rgb.csv --out_dir figs_ehvc
bash ~/repo/code/run_reset_interval_ablation.sh ~/ehvc/results_full/png ~/ehvc/results_reset   # reset_interval 消融實驗
```

### 4. 候選方法（選用）

```bash
bash ~/repo/code/run_dcvc_rt.sh "$HOME/FinalProject/Test Sequences"   # DCVC-RT，權重 cvpr2025_*.pth.tar
bash ~/repo/code/run_dcvc_uf.sh "$HOME/FinalProject/Test Sequences"   # DCVC-UF LD，需另建 env "dcvcuf"（見腳本開頭說明）
```

## 注意事項（踩過的坑）

- **numpy 必須小於 2**：EHVC 內附的 pybind11 v2.9.2 搭配 numpy 2 時，rANS bitstream 會在沒有任何錯誤訊息的情況下損毀（PSNR 只剩約 7 dB）。
- **EHVC 要用 RGB 模式**：`--yuv420 1` 的結果差 6–7 dB，ParkRun 的 q3 甚至會崩潰（`verify_modes.py` 有獨立驗證）。所以先把 YUV 轉成 BT.601 PNG，用 `--yuv420 0` 跑，再從 `psnr_y` 取 Y-PSNR。
- **DCVC-FM 會把 `intra_period -1` 當成每一幀都是 I 幀**（`frame_idx % -1 == 0`），所以要用 9999。
- 編譯 DCVC 的 CUDA extension 需要 conda-forge 的 `cuda-nvcc=12.4`，以及 libcusparse/cublas/cusolver/curand 的 dev 套件。使用前要先 `import torch` 再 import extension。
- 在 `set -u` 的腳本裡跑 `conda activate` 之前，要先 `set +u`。
- 權重 SHA-256：
  - `cvpr2024_image.pth.tar`：`cfcfa7a0083405a4cf91ac2143eb08d222a74ea2228686d6294ebc60903987ea`
  - `cvpr2024_video.pth.tar`：`cfe881ce1db33837a853494d8a72613297dd7e21539557de4bab992b47a2dd31`
  - 載入時用 `torch.load(..., weights_only=True)`。

## 限制

- TestSeq1 vs HEVC 的 −0.21% 餘裕很小，而且會因為選哪 4 個點而改變。我們固定只取連續的 4 個點。
- 對 DCVC-FM 和 EHVC 的改良都是調整測試時的超參數或編碼端設定，沒有重新訓練模型。TestSeq1 的 `q_i = q_p + 8` 是針對單一序列調的。
- 我們的 Y-PSNR 評估方式和 EHVC 論文不同：論文用 RGB PSNR，而且論文的測試集不含 Mobcal 和 ParkRun。
