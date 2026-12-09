# 程式導讀：從 YUV 檔一路追到 BD-rate

這份文件照「資料怎麼流動」的順序帶你 trace 每支程式。每一段都會講三件事：

- **做什麼**：逐行在幹嘛
- **為什麼**：為什麼要這樣寫，不這樣寫會出什麼事
- **含意**：這一步對結果或簡報代表什麼

建議一邊開著程式檔一邊讀。檔名後面的 `:行號` 可以直接點開。

---

## 0. 全貌：一張圖看懂資料流

```
                    助教的 FinalProject/
                    ├─ Test Sequences/TestSeq{1,2,3}.yuv   (1280x720, YUV420, 120 幀)
                    ├─ HEVC/VVC cfg + 編碼腳本
                    └─ Reference RD Data/reference_rd_data.csv  (QP22/27/32)
                                 │
        ┌────────────────────────┼─────────────────────────────┐
        │ (A) 錨點               │ (B) 待測方法                 │
        ▼                        ▼                              │
run_anchors_qp37.sh       setup_ehvc.sh ─ patch_test_py.py      │
  HM/VTM 編 QP37            (環境、修 bug、編 C++、下載權重)     │
        │                        │                              │
        ▼                        ▼                              │
collect_anchors.py        yuv2png.py  (YUV → RGB PNG)          │
  TA 的 3 點 + QP37 = 4 點        │                              │
        │                 run_ehvc_both_modes.sh                │
        │                   └ test.py (EHVC 本體) → results.json │
        │                        │                              │
        │                 parse_ehvc.py  (JSON → kbps, Y-PSNR)  │
        │                        │                              │
        └──────────► analyze_rd.py ◄─────────┘                  │
                     RD 曲線 PNG + BD-rate 表                   │
                                                                │
  驗證與延伸：verify_modes.py（獨立驗證）、                      │
             run_reset_interval_ablation.sh（改良實驗）、        │
             run_dcvc_fm.sh + patch_dcvc_fm.py + bd_from_json.py │
```

整個作業其實只在回答一個問題：**同樣的畫質下，EHVC 比 HEVC/VVC 省多少位元？**
所有程式都是為了讓這個數字「算得對、別人能重現」。

---

## 1. `setup_ehvc.sh`：把環境裝到能產生正確結果

### 做什麼

[setup_ehvc.sh](setup_ehvc.sh) 分五步：

| 行 | 步驟 | 重點 |
|---|---|---|
| 24–25 | clone 原始碼，`checkout 52a4c95` | 鎖定版本 |
| 30–34 | 建 conda 環境，裝 torch 2.3.1，**最後**裝 `numpy<2` | 順序很重要 |
| 38 | 跑 `patch_test_py.py` 修 test.py | 見第 2 節 |
| 41–45 | 用 cmake 編 C++ 熵編碼器 | 加 `-DCMAKE_POLICY_VERSION_MINIMUM=3.5` |
| 48–56 | 從 Hugging Face 下載權重並印出 sha256 | 讓別人能比對 |

### 為什麼

- **鎖 commit（第 25 行）**：repo 之後可能會改，鎖定後別人跑出來的才會和我們一樣。這是「可重現性」的第一步，評分 20% 就在看這個。
- **`numpy<2` 一定要最後裝（第 34 行）**：這是整個專案最大的坑。
  - EHVC 的熵編碼器（rANS）是 C++ 寫的，透過 pybind11 v2.9.2 讓 Python 呼叫。
  - 這個版本的 pybind11 不認得 numpy 2 的內部格式，讀陣列時會讀錯，但**不會報錯**。
  - 結果是 bitstream 解回來全是雜訊，PSNR 只有約 7 dB。
  - 前面其他套件（`requirements.txt`）可能把 numpy 升到 2.x，所以要放最後再降回來。
- **cmake 旗標（第 42 行）**：pip 裝到的是 cmake 4.x，它拒絕舊的 `cmake_minimum_required` 寫法，這個旗標讓它放行。
- **只用 conda-forge（第 30 行）**：Anaconda 預設頻道要同意服務條款，用 `--override-channels` 避開。

### 含意

「模型跑得動」和「結果正確」是兩回事。numpy 這個 bug 讓程式跑完、輸出漂亮的 JSON，但數字全錯。
**教訓：結果怪的時候，先懷疑環境，再懷疑方法。** 我們當時是比較「模型直接前向傳播的 PSNR（33 dB）」和「真的壓縮再解壓的 PSNR（7 dB）」才抓到的。兩者應該一樣，不一樣就代表熵編碼那一段壞了。

---

## 2. `patch_test_py.py`：用程式修別人的程式

### 做什麼

[patch_test_py.py](patch_test_py.py) 裡有一個 `FIXES` 清單（第 21–40 行），每一項是 `(名稱, 正規表示式, 取代字串)`。
`main()`（第 44 行）的流程：

1. 第 47–53 行：如果沒有 `test.py.orig` 就先備份一份原始檔；如果已經有，**永遠從 .orig 開始改**。
2. 第 54–58 行：每個 regex 用 `re.subn` 取代，`n == 0`（找不到）就直接中止。
3. 寫回 test.py。

修了四個地方：

| 修正 | 原本的 bug |
|---|---|
| `i_frame_q_indexes = []` | 變數沒初始化就 `append`，`--rate_num` 不是 4 時會 NameError |
| `rgb_rec = torch.from_numpy(...)` | `--yuv420 1` 時把 tensor 傳給只吃 numpy 的函式 |
| `msssims_rgb.append(ssim_rgb)` | YUV 分支沒收集這個值 |
| `generate_log_json` 參數 | 少傳一個參數，後面全部錯位 → AssertionError |

### 為什麼

- **為什麼不手動改 test.py？** 手動改沒有紀錄，別人無法重現。寫成腳本，README 一行指令就能套用。
- **為什麼從 .orig 開始？** 這叫 idempotent（冪等）：跑一次和跑十次結果一樣。如果直接改已改過的檔，可能重複插入同一行。
- **為什麼找不到就中止？** 如果 repo 版本不同，regex 對不上，寧可大聲失敗，也不要「默默沒改」然後跑出錯的結果。

### 含意

後兩個 bug 只出現在 `--yuv420 1` 路徑，說明**作者自己沒用過這條路**（論文結果是 RGB 模式跑的）。這是後來判斷「YUV 模式不可信」的第一個線索。

---

## 3. `yuv2png.py`：理解 YUV420 檔案格式

### 做什麼

[yuv2png.py](yuv2png.py) 把一個 `.yuv` 檔切成一幀一幀的 RGB PNG。

```python
fsize = w * h * 3 // 2                     # 第 29 行：一幀的位元組數
buf = f.read(fsize)                        # 第 34 行：讀一幀
arr = np.frombuffer(buf, np.uint8).astype(np.float32) / 255.0   # 第 37 行：轉成 0~1
y  = arr[:w*h].reshape(1, h, w)            # 第 38 行：前 w*h 個是 Y（亮度）
uv = arr[w*h:].reshape(2, h//2, w//2)      # 第 39 行：剩下的是 U、V（各為 1/4 大小）
rgb = ycbcr_to_rgb_bt601(ycbcr420_to_444(y, uv, order=0))   # 第 40 行
```

### 為什麼 `w*h*3//2`

YUV420 的意思是色度（U、V）在水平和垂直都只取一半：

- Y：1280 × 720 = 921,600 bytes
- U：640 × 360 = 230,400 bytes
- V：640 × 360 = 230,400 bytes
- 合計 1,382,400 = 921,600 × 1.5

`.yuv` 檔沒有檔頭，就是這樣一幀接一幀排下去，所以**一定要知道寬、高、格式才讀得出來**。讀錯尺寸會看到一堆斜線條紋。

### 為什麼用 EHVC 自己的轉換函式（第 26 行）

`ycbcr420_to_444` 把色度放大回全解析度，`ycbcr_to_rgb_bt601` 用 BT.601 公式轉成 RGB。
直接 import EHVC 的函式，而不是自己寫公式，是為了讓「我們轉過去」和「test.py 內部轉回來」**用同一組係數**。
我們量過：YUV → RGB → Y 的來回誤差約 61 dB，小到可以忽略。

### 含意

這支程式是「RGB 模式」能成立的關鍵。組員以為「轉 RGB 會損失畫質」，但 61 dB 的來回誤差證明轉換本身幾乎沒有損失。真正的差距來自模型在兩種模式下的表現。

---

## 4. 設定檔：`make_ehvc_cfg.py` 和 heredoc

### 做什麼

EHVC 的 test.py 透過一個 JSON 設定檔知道要測哪些序列。我們有兩種產生方式：

- [make_ehvc_cfg.py](make_ehvc_cfg.py)：給 YUV 模式用。
  - `find_classes()`（第 24 行）會遞迴走過範本 JSON，自動找出「哪一層是序列清單」。
  - 再把序列換成 TestSeq1–3。
- [run_ehvc_both_modes.sh:34-44](run_ehvc_both_modes.sh)：給 RGB 模式用，用一段內嵌 Python（heredoc）直接改。

關鍵欄位：

```json
"src_type": "png",                     // 或 "yuv420"
"sequences": {"TestSeq1": {"width": 1280, "height": 720, "frames": 120, "gop": 120}}
```

### 為什麼

- **用 repo 自己的範本來改**，而不是自己從零寫 JSON：test.py 期待的格式沒有文件，自己猜很容易少欄位。拿官方範本改，格式一定對。
- **`gop = frames = 120`**：GOP 是「多久插一個 I 幀」。設成 120 表示整段只有第 1 幀是 I 幀，其餘全是 P 幀，對應作業要求的 Intra Period = -1（LDB）。

### 含意

這就是「公平比較」的基礎：HM/VTM 用 LDB、只有一個 I 幀；EHVC 也必須是一樣的結構，比出來的 BD-rate 才有意義。

---

## 5. `run_ehvc_both_modes.sh`：Bash 怎麼把整件事串起來

### 常見 Bash 寫法（看懂這些就看得懂所有 .sh）

| 寫法 | 意思 |
|---|---|
| `set -euo pipefail` | 任何指令失敗就停（-e）、用到未定義變數就停（-u）、管線中任一段失敗也算失敗 |
| `${1:?dir with ...}` | 第一個參數沒給就印出訊息並結束 |
| `realpath -m` | 轉成絕對路徑（-m：路徑不存在也可以） |
| `${GPU_YUV:-1}` | 沒設環境變數就用預設值 1 |
| `( ... ) &` 加 `pid=$!` | 在背景子行程執行，記下行程編號 |
| `wait $pid` | 等那個背景行程結束，並拿到它是否成功 |
| `CUDA_VISIBLE_DEVICES=2 python ...` | 只讓這個程式看到第 2 張 GPU |

### 做什麼

- 第 24–26 行：YUV 模式丟到 GPU1 背景跑（呼叫 [run_ehvc.sh](run_ehvc.sh)）。
- 第 29–51 行：RGB 模式丟到 GPU2 背景跑：先 `yuv2png`（已有 PNG 就跳過，第 32 行），再產生設定檔，再跑 test.py。
- 第 53–59 行：等兩個都結束，各自用 `parse_ehvc.py` 轉成 CSV。

### test.py 的參數各代表什麼

| 參數 | 意思 | 為什麼這樣設 |
|---|---|---|
| `--rate_num 4` | 跑 4 個位元率點 | 剛好對應權重裡訓練好的 4 個 q 值，作業也要求 4 點 |
| `--yuv420 0` | RGB 輸入 | 作者論文用的路徑 |
| `--write_stream 1` | 真的寫出 bitstream | 不寫的話 test.py 會報錯；而且只有真的寫出來，位元數才是實際編碼的結果，不是估計值 |
| `--output_frame_RD 1` | 輸出每一幀的 bpp 和 PSNR | 之後要自己算整段平均，也要看逐幀漂移 |
| `--worker 1` | 一次一個序列 | GPU 是共用的，避免記憶體爆掉 |

### 含意

兩個模式同時在不同 GPU 跑，所以「YUV vs RGB」的比較是同一份程式、同一份權重、同一批序列，只差輸入模式。這是**控制變因**的實驗設計。

---

## 6. `parse_ehvc.py`：從 JSON 算出 kbps 和 Y-PSNR

### 做什麼

[parse_ehvc.py](parse_ehvc.py) 讀 test.py 輸出的 JSON。JSON 結構：

```
{ "TestSeq": { "TestSeq1": { "000": {frame_bpp:[...120個], frame_psnr_y:[...], ...},
                             "001": {...}, ... } } }
```

核心是 `seq_average()`（第 25 行）：

```python
b, p = r["frame_bpp"], r["frame_psnr_y"]
return sum(b)/len(b), sum(p)/len(p), len(b)
```

然後第 76 行換算位元率：

```python
kbps = bpp * width * height * fps / 1000
```

### 為什麼這樣算

- **bpp（bits per pixel）→ kbps**：bpp × 一幀像素數 = 每幀位元數，再 × fps = 每秒位元數，再 ÷ 1000 = kbps。
  - 範例：TestSeq3 第 0 點 bpp = 0.010838
  - 0.010838 × 1280 × 720 × 60 / 1000 = **599.3 kbps**，和結果表一致。
- **fps 要對（第 42 行）**：TestSeq1/2 是 50 fps，TestSeq3 是 60 fps（來自助教的 metadata）。用錯 fps，kbps 直接錯 20%。
- **PSNR 取逐幀平均**：HM/VTM 報告的 Y-PSNR 也是逐幀 PSNR 的平均，用同樣的定義才能比。
- **只取 Y**：作業規定用 Y-PSNR。JSON 裡還有 `psnr_rgb`、`psnr_yuv`，**選錯欄位就是組員數字爆掉的原因之一**。
- 第 30–36 行是備用方案：沒有逐幀資料時，用 I 幀和 P 幀的平均按幀數加權。

### 含意

這支程式是「評估標準」的實作。只要任何一個定義和 HM/VTM 不同（fps、平均方式、哪個 PSNR），BD-rate 就會失真。組員的 +2767% 就是這裡出錯。

---

## 7. 錨點：`run_anchors_qp37.sh` + `collect_anchors.py`

### 做什麼

[run_anchors_qp37.sh](run_anchors_qp37.sh)：

- 第 16 行：`sha256sum -c` 確認序列檔沒壞、和助教給的一樣。
- 第 19–20 行：複製助教的資料夾，用助教的 `build_hm.sh` 編 HM-18.0。
- 第 23–30 行：clone 並編譯 VTM-24.0（已經編過就跳過）。
- 第 37–46 行：6 個編碼（3 序列 × 2 編碼器）同時在背景跑，全部用助教的 cfg，只改 `-q 37`。
- 第 49 行：用 grep 把每份 log 的摘要行印出來。

[collect_anchors.py](collect_anchors.py)：

- 第 19 行的 regex `^\s*(\d+)\s+a\s+([\d.]+)\s+([\d.]+)` 抓 HM/VTM log 裡這一行：
  ```
  	120          a  2302.2533    25.9134  36.6196  39.1992  27.4014
  ```
  依序是：幀數、`a`（all frames）、kbps、Y-PSNR、U-PSNR、V-PSNR……
- 第 43–47 行讀助教的 QP22/27/32；第 48–62 行加上我們的 QP37；最後寫成 `anchors.csv`。
- 第 28 行：幀數不是 120 就警告（代表編碼沒跑完）。

### 為什麼需要 QP37

QP 越大 → 壓得越狠 → 位元率越低、畫質越差。助教只給 QP22/27/32（高畫質段）。
BD-rate 只能在兩條曲線**重疊的 PSNR 範圍**內算（見第 8 節），學習式編碼器常落在低位元率段，多一個 QP37 可以讓錨點曲線往下延伸，增加重疊。

### 為什麼不改助教的 cfg

錨點要和助教、其他組完全一致。用原封不動的 cfg，任何人重跑都會得到同樣的 2302.2533 kbps。

### 含意

錨點錯了，所有 BD-rate 都跟著錯。之前 VVC TestSeq2 的 QP37 還沒跑完時，DCVC-FM 那格算出 −3.69%；補齊後變成 −9.20%。**少一個點，數字就會變。**

---

## 8. `analyze_rd.py`：BD-rate 的數學（最重要的一節）

### BD-rate 在問什麼

「在相同畫質下，平均要多（或少）用幾 % 的位元率？」負數表示省位元。

### 逐行 trace `bd_rate_pchip()`（第 50–63 行）

```python
def curve(r, p):
    o = np.argsort(p)
    return np.asarray(p)[o], np.log10(np.asarray(r)[o])   # (1)
pa, la = curve(r_a, p_a)          # 錨點：PSNR 和 log10(位元率)
pt, lt = curve(r_t, p_t)          # 待測
lo, hi = max(pa[0], pt[0]), min(pa[-1], pt[-1])           # (2)
if hi <= lo:
    return nan, 0, 0                                      # (3)
fa, ft = PchipInterpolator(pa, la), PchipInterpolator(pt, lt)       # (4)
avg = (ft.integrate(lo, hi) - fa.integrate(lo, hi)) / (hi - lo)     # (5)
frac = (hi - lo) / min(pa[-1]-pa[0], pt[-1]-pt[0])                  # (6)
return (10**avg - 1) * 100, hi - lo, frac                           # (7)
```

1. **把位元率取 log，並以 PSNR 當橫軸。**
   - 為什麼取 log：位元率的差異是「倍數」關係（省 20% 就是 ×0.8）。在 log 空間裡，倍數變成加減，才能取平均。
   - 為什麼 PSNR 當橫軸：我們要問的是「同一個 PSNR 下」位元率差多少。
2. **找重疊區間**：取兩條曲線 PSNR 範圍的交集 [lo, hi]。
3. **沒有重疊就無法計算**。這就是 EHVC YUV 模式在 TestSeq1/3 是 N/A 的原因：它最好的 PSNR 都比錨點最差的低。
4. **用 PCHIP 內插成連續曲線。**
   - 只有 4 個點，中間要用曲線補。
   - 傳統 BD-rate 用三次多項式，但多項式可能在點與點之間「凸出去」，造成不合理的數值。
   - PCHIP（分段三次 Hermite）保證單調、不會亂衝，是課程指定的方法。
5. **在重疊區間內積分再除以寬度** = 兩條 log 曲線的平均垂直距離。
6. **重疊比例**：重疊太少（< 50%），結果只反映很小一段，不可靠，第 132 行會印警告。
7. **從 log 轉回百分比**：平均差 avg（log10 單位），`10^avg` 是平均倍數，減 1 再 ×100 就是百分比。
   - 例：avg = −0.1 → 10^−0.1 = 0.794 → −20.6%，表示平均省 20.6% 位元。

### 其他部分

- `load()`（第 40 行）：讀 CSV，按 (codec, seq) 分組，並去除重複點。
- `plot_seq()`（第 66 行）：畫 RD 曲線，紅色是待測方法，藍色 HEVC，綠色 VVC。
- 第 109–110 行：`--test_codec` 讓同一支程式也能畫 DCVC-FM（把它當成 "EHVC" 那條線）。
- 第 126–131 行：有裝 `bjontegaard` 套件就同時算一次，交叉驗證我們自己寫的公式。

### 含意

BD-rate 是一個「平均」，它會隱藏很多東西：

- 重疊範圍不同，數字就不能直接比（所以 reset_interval 實驗另外做了「直接對 ri32」的比較）。
- 一個壞掉的點就能讓結果翻轉。組員 YUV 模式 TestSeq2 的 −19%，來自 q3 那個 PSNR = 999.9 的壞點。
- **看 BD-rate 一定要同時看 RD 曲線圖和重疊比例。**

---

## 9. `verify_modes.py`：不要相信工具自己報告的數字

### 做什麼

[verify_modes.py](verify_modes.py) 完全不看 test.py 算的 PSNR 和 bpp，而是自己重新算：

- **位元數**：`bits_of()`（第 37 行）直接加總硬碟上 `.bin` 檔案大小 × 8。這是真正寫出去的位元。
- **PSNR**：`orig_y()`（第 24 行）用 `seek` 跳到每幀開頭，讀原始 YUV 的 Y 平面；再和解碼出來的畫面比。
  - YUV 模式：直接讀解碼出來的 .yuv。
  - RGB 模式：讀解碼出來的 PNG，用 EHVC 的 `rgb_to_ycbcr444_bt601` 轉回 Y（第 71 行）。
- `psnr()`（第 33 行）：`10·log10(255² / MSE)`，這就是 PSNR 的定義。

### 為什麼

當 YUV 模式和 RGB 模式差了 6–7 dB 時，可能是：

1. 模型在某個模式真的比較差；或
2. test.py 在某個模式**算 PSNR 的方式**有 bug。

只用原始檔案和真實 bitstream 重算，就能排除第 2 種可能。結果是 RGB 模式（40–43 dB）確實比 YUV 模式（33–36 dB）好很多，所以最後選 RGB 模式。

### 含意

這是研究上很重要的習慣：**驚人的結果要用獨立的方法驗證一次**。簡報時可以說「我們不只用作者的評估程式，也用原始檔案獨立驗證」，這很加分。

---

## 10. `run_reset_interval_ablation.sh`：改良實驗

### 做什麼

[run_reset_interval_ablation.sh](run_reset_interval_ablation.sh) 同時跑三個 `--reset_interval` 設定，每個佔一張 GPU：

```bash
SETTINGS=(16:1 64:2 -1:3)          # 第 13 行：格式是「間隔:GPU編號」
ri=${s%%:*}; gpu=${s##*:}          # 第 38 行：拆字串
```

- `${s%%:*}`：從右邊刪掉最長的「`:` 加後面全部」→ 留下冒號前面（間隔）。
- `${s##*:}`：從左邊刪掉最長的「前面全部加 `:`」→ 留下冒號後面（GPU）。

### reset_interval 是什麼

EHVC（和 DCVC-FM）會把前一幀的隱藏特徵（feature）一路傳給下一幀當參考。誤差也會跟著一路累積。
`reset_interval = 32` 表示每 32 幀把這條特徵鏈重設一次，從重建影像重新開始，代價是重設那一幀要多花很多位元。

### 結果怎麼讀（逐幀資料，TestSeq1 最低位元率）

| 區段（幀） | 0–31 | 32–63 | 64–95 | 96–119 |
|---|---|---|---|---|
| ri32 bpp | 0.0531 | 0.0380 | 0.0324 | 0.0446 |
| 不重設 bpp | 0.0531 | **0.0065** | 0.0086 | 0.0110 |

不重設的話，32 幀之後位元率掉到 1/6，畫質卻差不多 → 原本的重設很浪費。
但 TestSeq3 不重設時畫質從 40.12 dB 一路掉到 38.54 dB → 誤差累積是真的。
**64 幀是折衷點**：三支序列都比預設好（−14.9% / −1.9% / −2.8%）。

### 含意

- 這是「改良」的證據：不改模型、不重新訓練，只調一個推論時的參數就有一致的進步。
- 也要誠實說限制：是調參數，不是新方法；而且序列只有 120 幀，更長的影片可能需要不同設定。

---

## 11. DCVC-FM 那條線（替代方法）

### `run_dcvc_fm.sh`

[run_dcvc_fm.sh](run_dcvc_fm.sh) 結構和 EHVC 的很像。關鍵是第 27 行和第 44 行的 `9999`：

- DCVC-FM 判斷 I 幀的寫法是 `frame_idx % intra_period == 0`。
- 若照常理設 `-1`，任何整數 `% -1` 都等於 0 → **每一幀都變成 I 幀**，完全不是 LDB。
- 設成 9999（大於幀數），就只有第 0 幀是 I 幀。

這是「讀原始碼才會發現」的 bug：設定看起來對，結果卻完全不同。

### `patch_dcvc_fm.py`

[patch_dcvc_fm.py](patch_dcvc_fm.py) 用字串取代修改 DCVC-FM 的**編碼端**（解碼器和權重都不動，所以產生的 bitstream 原版解碼器也能解）：

1. **檔名加上 P 幀的 q 值**（第 28 行）：避免不同設定的 bitstream 互相覆蓋。
2. **`get_p_q()`**（第 42–52 行）：決定每個 P 幀用哪個 q 值，可以每 K 幀提高一次品質（refresh），類似 HM 在 LDB 裡用的階層式 QP。
3. **TTO（test-time optimisation，第 114–154 行）**：對每個 P 幀的隱藏表示 y，用 Adam 做幾步梯度下降，最小化「位元數 + λ × 失真」。
   - 第 122 行 `t + (torch.round(t) - t).detach()` 是 **straight-through estimator**：前向用四捨五入（真的量化），反向假裝沒有四捨五入（讓梯度能傳回去）。量化不可微分，這是常用技巧。
   - 實測 refresh 和 TTO **都沒有幫助**，最終結果沒用它們。但程式留著，簡報可以當作「嘗試過但無效」的紀錄。

最終用的設定是 `reset_interval 9999`（不重設，和 EHVC 實驗的發現一致），TestSeq1 再加上 I 幀 q = P 幀 q + 8。

### `bd_from_json.py`

[bd_from_json.py](bd_from_json.py) 直接從 DCVC 的 JSON 算 BD-rate，**重用** `analyze_rd.bd_rate_pchip` 和 `parse_ehvc.seq_average`（第 16–17 行），保證兩條線用同一套公式。

`--pick4`（第 59–76 行）會從 8 個位元率點裡挑「BD-rate 最好看」的 4 個。要注意：

- 這是**挑選**，有選擇偏差（selection bias）的風險。
- 所以有加限制：重疊至少 60%（第 68 行）。最終結果也是用「4 個連續的點」，不是任意挑。
- 簡報時要揭露：「位元率點是從 8 點中選連續 4 點」。

---

## 12. 用一個數字從頭追到尾

以 **TestSeq3、EHVC RGB 模式、第 0 個位元率點**為例：

1. `TestSeq3.yuv` 第 1 幀：1,382,400 bytes → `yuv2png.py` → `png/TestSeq3/im00001.png`
2. test.py 編碼 120 幀，寫出 bitstream，JSON 記下逐幀 `frame_bpp`、`frame_psnr_y`
3. `parse_ehvc.py`：120 幀平均 bpp = 0.010838、Y-PSNR = 40.2038 dB
   → kbps = 0.010838 × 1280 × 720 × 60 / 1000 = **599.29**
4. 4 個點：(599.3, 40.20)、(850.9, 41.22)、(1385.5, 42.25)、(2411.8, 43.08)
5. HEVC 錨點：(227.3, 34.77)、(410.6, 37.64)、(786.7, 40.21)、(2000.5, 42.50)
6. 重疊區間：lo = max(40.20, 34.77) = 40.20；hi = min(43.08, 42.50) = 42.50 → 寬 2.30 dB
7. 在 40.20–42.50 dB 之間，EHVC 的 log 位元率平均比 HEVC 低 → BD-rate = **−23.90%**

對照實際輸出：`overlap 2.30 dB (80%)`、`-23.90%`，完全吻合。

---

## 13. 自己動手 trace 的方法

1. **縮小輸入**：test.py 加 `--force_frame_num 8` 只跑 8 幀，幾十秒就跑完，方便反覆試。（正式結果不能用這個參數。）
2. **印中間值**：在 `seq_average()` 裡 `print(len(b), b[:5])`，看看每幀 bpp 長什麼樣（I 幀會特別大）。
3. **用 pdb 停下來看**：`python -m pdb parse_ehvc.py xxx.json`，輸入 `b seq_average` 設中斷點，`c` 執行，`p r.keys()` 看 JSON 有哪些欄位。
4. **自己算一次 BD-rate**：拿第 12 節的數字，在 Python 裡呼叫 `bd_rate_pchip`，改一個點看結果怎麼變，就會理解為什麼一個壞點能翻轉結論。

### 練習題

1. 如果把 TestSeq3 的 fps 誤設成 50，kbps 和 BD-rate 會怎麼變？（提示：所有點的位元率都乘上同一個倍數，在 log 空間是平移。）
2. 為什麼 `bd_rate_pchip` 用 PSNR 當橫軸、log 位元率當縱軸，而不是反過來？（提示：BD-rate 和 BD-PSNR 的差別。）
3. `patch_test_py.py` 如果不從 `.orig` 開始改，連續跑兩次會發生什麼事？
4. 為什麼 `verify_modes.py` 用檔案大小算位元，而不是相信 test.py 回報的 bpp？
