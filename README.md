# Machine Learning for Video Coding — Final Project（Category B: Fully Learned Video Coding）

視訊壓縮 115-1 期末專題。我們選的論文是 **EHVC**，在助教提供的三支測試序列上執行 EHVC，
並和 HEVC（HM-18.0）、VVC（VTM-24.0）的 Low-Delay B 設定比較 RD 曲線與 BD-rate（Y-PSNR，PCHIP）。

## 選定方法

| 項目 | 內容 |
|---|---|
| 論文 | *EHVC: Efficient Hierarchical Reference and Quality Structure for Neural Video Coding*, ACM MM 2025 |
| Repository | https://github.com/bytedance/NEVC （子資料夾 `NEVC-1.0-EHVC`） |
| 版本 | commit `52a4c95` |
| 預訓練權重 | Hugging Face `ByteDance/NEVC1.0`：`models/nevc1.0_intra.pth.tar`、`models/nevc1.0_inter.pth.tar`（SHA-256 見 `code/setup_ehvc.sh`） |
| 模型 | 沒有重新訓練，使用官方權重 |

## 實驗設定

| 項目 | 設定 |
|---|---|
| 測試序列 | TestSeq1（Mobcal，complex scene）、TestSeq2（ParkRun，fast motion）、TestSeq3（FourPeople，normal） |
| 格式 | 1280×720、8-bit、YUV 4:2:0、各 120 幀 |
| 幀率 | 50 / 50 / 60 fps（依 `FinalProject/Test Sequences/metadata.csv`；HEVC、VVC 和 EHVC 都用同一組幀率） |
| HEVC / VVC 錨點 | 助教提供的 QP 22/27/32，加上我們用助教的 LDB cfg 編的 QP 37（HM-18.0、VTM-24.0） |
| EHVC 編碼結構 | 整段只有第一幀是 I 幀（intra period −1），`reset_interval` 32（官方預設） |
| EHVC 位元率點 | checkpoint 內 4 個訓練好的 q_scale（q index 0–3），即 4 個不同位元率 |
| EHVC 輸入路徑 | RGB 模式：YUV → BT.601 RGB PNG，`test.py --yuv420 0`，Y-PSNR 取自結果的 `psnr_y`（理由見「注意事項」） |
| 位元率 | `kbps = bpp × 1280 × 720 × fps / 1000`（和 HM/VTM 的算法相同） |
| BD-rate | PCHIP 內插 log-rate，在兩條曲線的 PSNR 重疊區間平均；負值代表比錨點省位元率。另用課程推薦的 `bjontegaard` 套件（`method="pchip"`）交叉驗證，結果相同 |

## 結果

### EHVC 原始數據（RGB 模式，Y-PSNR）

| 序列 | q | bpp | kbps | Y-PSNR (dB) |
|---|---|---|---|---|
| TestSeq1 | 0 | 0.04546 | 2094.92 | 34.6259 |
| TestSeq1 | 1 | 0.07692 | 3544.26 | 35.5372 |
| TestSeq1 | 2 | 0.13900 | 6405.00 | 36.3851 |
| TestSeq1 | 3 | 0.25271 | 11644.95 | 37.0503 |
| TestSeq2 | 0 | 0.17717 | 8164.22 | 29.9501 |
| TestSeq2 | 1 | 0.26027 | 11993.46 | 31.0706 |
| TestSeq2 | 2 | 0.39557 | 18227.94 | 32.1391 |
| TestSeq2 | 3 | 0.58293 | 26861.41 | 32.9720 |
| TestSeq3 | 0 | 0.01084 | 599.29 | 40.2038 |
| TestSeq3 | 1 | 0.01539 | 850.92 | 41.2230 |
| TestSeq3 | 2 | 0.02506 | 1385.47 | 42.2501 |
| TestSeq3 | 3 | 0.04362 | 2411.75 | 43.0768 |

### BD-rate 與 PSNR 重疊範圍

| 序列 | 比較 | BD-rate | EHVC PSNR 範圍 | 錨點 PSNR 範圍 | 重疊 | 佔 EHVC 範圍 | 佔錨點範圍 |
|---|---|---|---|---|---|---|---|
| TestSeq1 | EHVC vs. HEVC | +130.81% | 34.63–37.05 | 29.94–37.76 | 2.42 dB | 100% | 31% |
| TestSeq1 | EHVC vs. VVC | +298.76% | 34.63–37.05 | 30.71–37.98 | 2.42 dB | 100% | 33% |
| TestSeq2 | EHVC vs. HEVC | +6.06% | 29.95–32.97 | 25.66–36.87 | 3.02 dB | 100% | 27% |
| TestSeq2 | EHVC vs. VVC | +26.32% | 29.95–32.97 | 25.91–37.10 | 3.02 dB | 100% | 27% |
| TestSeq3 | EHVC vs. HEVC | −23.90% | 40.20–43.08 | 34.77–42.50 | 2.30 dB | 80% | 30% |
| TestSeq3 | EHVC vs. VVC | +9.02% | 40.20–43.08 | 35.61–42.79 | 2.58 dB | 90% | 36% |

**關於重疊範圍：** EHVC 的 4 個訓練好的位元率點只涵蓋約 2.4–3.0 dB，錨點的 4 點涵蓋 7–11 dB。
所以重疊區間幾乎包含整條 EHVC 曲線（80–100%），但只佔錨點曲線的 27–36%。
`bjontegaard` 套件的預設門檻是 75%，因此會對這 6 組比較都發出 overlap 警告，但算出的數值和我們一致。
EHVC 用 q index 0–63 時是在第 0 和第 3 個 q_scale 之間做對數內插，最低就是 q0，不能在不改模型的情況下涵蓋更低的 PSNR。

### 觀察

- TestSeq3（FourPeople，視訊會議類）贏 HEVC 23.9%，輸 VVC 9.0%。論文 Table 4 中 HEVC Class E（FourPeople、Johnny、KristenAndSara 三支視訊會議序列的平均）相對 VTM 是 +2.32%，同樣是輸 VVC，方向一致。
- TestSeq1（Mobcal）和 TestSeq2（ParkRun）大幅落後：這兩支都不在論文的測試集裡，而且都是細紋理、高頻內容。
- 論文以 RGB PSNR 評估，我們依作業規定只算 Y-PSNR，這也會讓數字和論文不同。
- 在官方權重裡，EHVC 的 layer-wise q scale 幾乎都是 1.0，實際上沒有作用。

### 可能的改進：`reset_interval` 消融實驗

`reset_interval` 是 EHVC 測試時週期性重置時域特徵的間隔（官方預設 32）。只改這個參數、不重新訓練：

| 設定 | 相對預設 32 的 BD-rate（Seq1 / Seq2 / Seq3） |
|---|---|
| 16 | +23.5% / +3.5% / +8.0% |
| **64** | **−14.9% / −1.9% / −2.8%**（三支都變好） |
| −1（永不重置） | −17.6% / −2.4% / +1.3%（Seq3 品質會隨時間漂移：q0 從 40.12 降到 38.54 dB） |

`reset_interval 64` 相對錨點：TestSeq1 +91.43% / +226.58%，TestSeq2 +3.26% / +23.01%，TestSeq3 −26.36% / +5.27%（vs HEVC / vs VVC）。

## 目錄結構

```
README.md        本說明
code/            所有腳本：環境建置、EHVC 執行與 patch、HM/VTM QP37 錨點、RD 圖與 BD-rate 分析
FinalProject/    助教提供的 HM/VTM cfg 與腳本、參考 RD 資料、序列 metadata（YUV 太大，不在這裡）
ehvc_results/    EHVC 的結果：主結果（final/、results_full/）與 reset_interval 消融（results_reset/），見 ehvc_results/README.md
dcvc_results/    補充比較：DCVC 系列在同樣序列上的結果（不是我們選定的論文）
```

## 重現步驟

環境：Linux（我們用 Ubuntu 24.04）、NVIDIA GPU（H100，driver 550 / CUDA 12.4）、miniconda（只用 conda-forge channel）、gcc/g++、cmake。
以下假設這份資料夾放在 `~/repo`，助教的 `FinalProject` 資料夾（含三支 YUV）放在 `~/FinalProject`。

### 0. 測試序列

直接用助教提供的 YUV。也可以從 Xiph 原始來源重建，重建結果和助教的 SHA-256 完全一致：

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

`anchors.csv` 會含助教的 QP 22/27/32 和我們的 QP 37，每支序列、每個 codec 各 4 點。

### 2. EHVC 環境

```bash
bash ~/repo/code/setup_ehvc.sh      # 建立 ~/ehvc、conda env "ehvc"、clone NEVC 並 checkout 52a4c95、編譯熵編碼器、下載權重
conda activate ehvc
```

`setup_ehvc.sh` 和官方 README 的差異（都是得到正確結果所必需）：

- 安裝 `numpy<2`（原因見「注意事項」）。
- cmake 加 `-DCMAKE_POLICY_VERSION_MINIMUM=3.5`，並改用 env 自己的 Python（官方 `build_entropy.sh` 寫死了作者機器的路徑）。
- 用 `code/patch_test_py.py` 修正 `test.py` 的三個 bug：q index 變數未初始化造成的 NameError，以及 `--yuv420` 的兩處當機。

### 3. 執行 EHVC 並計算 BD-rate

```bash
# YUV 與 RGB 兩種模式都會跑；報告用的是 RGB 模式（rgb/）
bash ~/repo/code/run_ehvc_both_modes.sh "$HOME/FinalProject/Test Sequences" ~/ehvc/results_full
python ~/repo/code/parse_ehvc.py ~/ehvc/results_full/rgb/results_testseq_IP-1.json --codec EHVC --out ehvc_rgb.csv
pip install bjontegaard        # 選用：課程推薦的套件，analyze_rd.py 偵測到就會一併交叉驗證
python ~/repo/code/analyze_rd.py --anchors anchors.csv --test ehvc_rgb.csv --out_dir figs_ehvc
```

輸出：`figs_ehvc/RD_TestSeq{1,2,3}.png`（每支序列一張 RD 圖，含 EHVC、HEVC、VVC）、`figs_ehvc/bd_rate.csv` 與 `bd_rate.md`。
結果應和上面的表格相同（EHVC 推論是確定性的）。我們跑出來的結果放在 `ehvc_results/`，不重跑 EHVC 也能直接重算 BD-rate：

```bash
python ~/repo/code/analyze_rd.py --anchors ~/repo/ehvc_results/final/anchors.csv \n    --test ~/repo/ehvc_results/results_full/ehvc_rgb.csv --out_dir figs_ehvc
```

### 4. `reset_interval` 消融實驗（選用）

```bash
bash ~/repo/code/run_reset_interval_ablation.sh ~/ehvc/results_full/png ~/ehvc/results_reset   # 16、64、-1，各用一張 GPU
mkdir -p ~/ehvc/results_reset/ri32 && cp ehvc_rgb.csv ~/ehvc/results_reset/ri32/ehvc.csv     # 預設 32 就是第 3 步的結果
python ~/repo/code/ri_cmp.py ~/ehvc   # 相對 ri32 的 BD-rate 與逐幀 PSNR 漂移；不帶參數則讀 repo 內的 ehvc_results/
```

### 5. 補充比較：DCVC 系列（選用）

不是我們選定的論文，只作為「其他學習式方法在同樣序列上的表現」參考。
步驟、patch 與結果見 `dcvc_results/README.md`；腳本是 `code/setup_dcvc_rt.sh`、`code/run_dcvc_{rt,fm,uf}.sh`、
`code/patch_dcvc_fm.py`、`code/sweep_fm2.sh`、`code/bd_from_json.py`。
DCVC repo：https://github.com/microsoft/DCVC，commit `cbdae87`。

## 注意事項（踩過的坑）

- **numpy 必須小於 2：** EHVC 內附的 pybind11 v2.9.2 不支援 numpy 2。用 numpy 2 時，rANS bitstream 會在沒有任何錯誤訊息的情況下損毀（PSNR 只剩約 7 dB）。
- **EHVC 要用 RGB 模式：** `--yuv420 1` 的結果比 RGB 模式差 6–7 dB，TestSeq2 的 q3 甚至會崩潰（P 幀 bpp 約 0.0009，PSNR 顯示佔位值 999.9）。
  `code/verify_modes.py` 有獨立驗證。論文作者的評測流程也是 RGB 輸入。
- 非互動式 ssh shell 裡 `conda` 可能不在 PATH，可以直接用 `~/miniconda3/envs/ehvc/bin/python`。
- 在 `set -u` 的腳本裡跑 `conda activate` 之前，要先 `set +u`。

## 限制

- EHVC 只有 4 個訓練好的位元率點，PSNR 範圍窄，和錨點的重疊只佔錨點範圍的 27–36%（見上方表格）。
- 我們只算 Y-PSNR，論文用 RGB PSNR；TestSeq1、TestSeq2 的內容也不在論文的測試集裡，所以數字不能直接和論文比較。
- `reset_interval` 的改進只是調整測試時的超參數，沒有重新訓練模型。
