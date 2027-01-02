# LogRation 驗收摘要

工作目錄為 `E:\Codex\LogRation`。程式、驗收紀錄與報告提交至
`Ian684/LogRation` 的 `main`。原始計時、FPGA 輸出與實驗套件保存在
本機 `build/`，雜湊與驗證結果列在 `evidence/`。

## 交付狀態

| 項目 | 狀態 |
|---|---|
| SOFTWARE_READY | 通過。Windows 乾淨工作樹重建、CPU 示範和 Studio 驗收成功，原始程式碼採 MIT 授權。 |
| RTL_VERIFIED | 通過。Verilator 比對 100,104 筆資料，並完成 AXI、突變測試與有限深度形式驗證。 |
| IMPLEMENTED | 通過。P8、P16、P32 皆在 100 MHz 通過佈線時序檢查，並產生相符的 bitstream 和 HWH；另新增 PYNQ-ZU P32 overlay 建置支援。 |
| BOARD_CORRECT | 通過。PYNQ-Z2 完成 20 組 golden cases、30 組壓力測試、OpenSSH 保留資料和策略分片比對；PYNQ-ZU 與 PYNQ-Z2 均完成 Jupyter DMA 一筆 golden 上板核對。 |
| ACCELERATION_DEMONSTRATED | 部分 FPGA 核心測試有加速。OpenSSH 與合成資料的端到端量測都低於 1.5 倍目標。 |
| RELEASE_CANDIDATE | 0.1.0 本機 Windows 候選版通過驗收，內含已驗證的實驗性 P32 overlay。 |

Golden cases 回傳 1,160 筆事件。30 組壓力測試回傳 1,020,000 筆事件，
逐筆核對的差異為零。實板時脈是 100.0 MHz。重跑壓力測試耗時 26.06 秒，
程序的峰值常駐記憶體為 33.78 MiB，冷載入 overlay 耗時 1.63 秒。

## 同板效能

下表以最快的單執行緒 Cortex-A9 實作為基準。倍率是 ARM 中位時間除以
FPGA 中位時間。

| 工作負載 | 核心 | 含資料搬移與輸出處理 | 完整流程 |
|---|---:|---:|---:|
| OpenSSH 保留資料，10,000 筆、9 個策略 | 1.34 倍 | 0.26 倍 | 0.188 倍 |
| 合成資料，100,000 筆、8 個策略 | 5.55 倍 | 0.44 倍 | 0.501 倍 |
| 合成資料，1,000,000 筆、32 個策略 | 17.63 倍 | 0.71 倍 | — |
| 合成資料，100,000 筆、128 個策略 | 14.57 倍 | 0.51 倍 | — |
| 合成資料，1,000,000 筆、128 個策略 | 14.83 倍 | 0.59 倍 | — |

OpenSSH 完整流程從標準化事件讀取到產出告警、見證與影響報告，ARM
中位數為 4.70 秒，FPGA 路徑為 25.01 秒。十萬筆合成資料的完整流程中，
ARM 為 93.86 秒，FPGA 為 187.48 秒。10 輪正式量測中，三條路徑的完整
報告都一致，另外核對的 100,000 筆 FPGA 遮罩也沒有差異。八候選策略
最佳化的 Pareto 結果同樣一致，ARM 為 2.89 秒，FPGA 路徑為 21.04 秒。
原始樣本數、區間與輸出驗證見[效能報告](benchmark.md)。

## 執行與重現

本機候選版由提交 `099a0d75` 建置，檔案位於
`E:\Codex\LogRation\build\deliverables\LogRation-0.1.0-windows-preview-099a0d75.zip`。
解壓後已驗證 Windows CLI、Studio 和隨附的 P32 overlay 檔案。ZIP 的
SHA-256 為 `78157ddd71487837dae12f600573499508d0a8d1c08cc66bd0d8bc2e280460b4`。

依 [README](../../README.md) 在 Windows 執行 CPU 示範。已授權的 Z2
可依[實板操作指南](../board.md)重跑 golden suite 和原始遮罩比對。

```powershell
python scripts/run.py verify --tier software
python scripts/run.py evidence-verify
git log -1 --oneline
```

SSH 仍拒絕設定的 `xilinx` 公鑰。實板驗收已透過授權的 Jupyter 終端
完成，使用候選版不需要重新授權。功耗未量測。完整驗收對照見[需求追蹤表](../spec/REQUIREMENTS_TRACEABILITY.md)
與[英文技術報告](FINAL_REPORT.md)。
