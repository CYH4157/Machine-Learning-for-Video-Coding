# EHVC 實驗結果

上一層 `README.md` 表格裡的數字都來自這個資料夾（bitstream 太大，沒有放進來）。

```
final/                       主結果：anchors.csv（HEVC/VVC 4 點）、bd_rate.csv / .md、RD_TestSeq{1,2,3}.png
results_full/
  ehvc_rgb.csv               EHVC RGB 模式（報告用），每支序列 4 個位元率點：bpp、kbps、Y-PSNR
  ehvc_yuv.csv               EHVC YUV 模式（--yuv420 1，有 bug，只作對照，見上一層 README 的注意事項）
  rgb/results_testseq_IP-1.json   test.py 的原始輸出（含逐幀 bpp 與 PSNR）
results_reset/ri{16,32,64,-1}/    reset_interval 消融：ehvc.csv、bd_rate.*、RD 圖、results.json（ri32 = 預設，等同 results_full）
```

重算（在 repo 根目錄執行）：

```bash
python code/analyze_rd.py --anchors ehvc_results/final/anchors.csv --test ehvc_results/results_full/ehvc_rgb.csv --out_dir figs_ehvc
python code/ri_cmp.py      # 消融：相對 ri32 的 BD-rate 與逐幀 PSNR 漂移
```
