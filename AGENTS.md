# AGENTS.md — LogRation / FPGA Policy Replay Engine

> 專案執行契約 v1.0｜2026-12-02｜適用於本 repository 全部目錄。
> 使用者：Ian684；本文件是開發目標與驗收規格，不是已完成成果。工作語言可為英文；給使用者的進度摘要使用繁體中文。

## 0. 先讀這裡（每次啟動必做）

1. 讀完整 `AGENTS.md`，再讀同目錄 `EXECUTION_PLAN.md`（完整任務規格，P00–P16）；不可只依這份摘要自行完成或縮小範圍。若計畫檔缺失，標示 BLOCKED，先完成本文件中不依賴細節的環境盤點，要求補齊檔案。
2. 若存在 `STATUS.md`、`TASKS.md`、`DECISIONS.md`、`docs/spec/SEMANTICS.md`、`evidence/index.json`，先讀它們、`git status --short`、最近 Git commits、最新失敗證據。以實際檔案與測試結果為準，不相信舊摘要或對話記憶。
3. 首次啟動執行 P00；建立可恢復的任務帳本、環境診斷、工作分支、腳本、證據目錄。不得自動修改其他 repository、研究任務包或系統設定。
4. 以 P00–P16 的依賴圖和驗收為準，自行持續實作、測試、修復、重新測試、保存證據，完成可執行的下一個任務。不要只寫架構、TODO、假資料畫面、空殼 API 或最後報告。
5. 每個任務完成後更新 `TASKS.md`、`STATUS.md` 與 evidence index，再建立小型本地 Git commit（在已授權的 repository 內）。若無法 commit，保存 diff 並記錄。不可自動 push、publish、建公開 repo、開 PR 或改遠端設定，除非使用者明確授權。
6. 若遇到阻塞，嘗試安全的診斷與有限修復；超出權限、需要實體操作、密鑰、付費、外部上傳或破壞性操作時，記錄精確原因與人工操作需求，繼續其他不依賴任務。不可自行提高權限、關閉 sandbox 或假裝完成。
7. 上下文或工作階段可能中斷；每次耗時命令前後保存狀態與 log 路徑。長任務若由使用者的本機 runner 接手，下一個 session 必須能復原，不得假設工具會無限執行。

## 1. 產品定位（固定，不可任意改題）

**LogRation — Evidence-driven security telemetry policy optimizer with FPGA-accelerated replay.**

目標是讓藍隊/SOC 工程師在安全的離線環境回答：如果刪減、篩選、移除欄位或轉送安全日誌，哪些既有偵測會消失、改變或產生新的警報？在指定儲存/傳輸成本與必要偵測保留門檻下，哪一組保留策略值得採用？能否透過 FPGA 加速大量歷史策略的反事實重播？

核心交付不是 SIEM、AI 聊天機器人、網路 IDS 或 LogBERT 重製。也不是自動刪除線上安全資料的產品。V1 是 local-first、read-only 分析工具；提供離線策略建議、證據與可重播反例。真實資料永遠不改寫，預設不連生產系統。

三項工程貢獻：
- 明確的 Event/Rule/Policy/Alert IR 與獨立語意參考模型，辨別 unsupported/unknown 與沒有命中。
- 跨策略的偵測影響分析、最小化反例、具可驗證約束的預算最佳化；基準是相同資料上原始規則的命中，並非完整攻擊真值。
- FPGA 共用前處理及平行多策略狀態處理，與合理最佳化 CPU 基準作逐筆等價及端到端效能比較。FPGA 必須有自製核心 RTL；不以 DMA IP 或單一 HLS wrapper 充當核心。

創意優先於堆功能；實用優先於虛高的規則支援數；正確性優先於速度。已有 Tenzir、Cribl、SIEM replay、FPGA CEP 等相關產品/研究，不得宣稱首創或因找到相關工作就自行換題。將差異聚焦於跨策略的共享計算、獨立可驗證 replay 與最佳化。P01 做實際競品調查，記錄證據，不保證原創性。

## 2. 範圍、平台與限制

- 主開發平台：Windows 10/11 PowerShell；Linux/WSL2 可用於 Rust、Verilator、Yosys、formal；不得假設已安裝 WSL 或有管理員。優先跨平台 Python 3 runner，不依賴 Bash-only 指令。
- FPGA：PYNQ-Z2（XC7Z020-1CLG400C，Vivado part 通常為 `xc7z020clg400-1`，須從工具驗證）；現有 Vivado/Vitis HLS 2022.2 為首選。板端可能為 PYNQ 2.5 / Python 3.6 / NumPy 1.13；P00 實測版本，不強迫更新映像。使用 AXI DMA + PS/PL；RTL 為 SystemVerilog，Vivado batch Tcl 建完整 overlay。
- Host：Rust stable + lockfile；CLI clap、序列化 serde、必要時 SQLite；前端 React/TypeScript/Vite，local HTTP API 預設 loopback；Python 獨立 oracle、測試產生器及板端控制。依賴最少且鎖定版本，核心計算不依賴付費 API/LLM/GPU。
- V1 必做：JSONL/CSV 匯入、至少兩種真實來源 mapping、Sigma 偵測子集、event_count/temporal_ordered 軟體相關規則、策略保留/移除/欄位投影、精確 baseline/replay、alert 差異、反例、預算搜尋、CLI/API/UI、CPU 優化、RTL event_count 多策略、模擬/formal、Vivado 實作、可行時實板測試、報告與重現工具。
- RTL V1 僅保證 `event_count >= K`、單一 grouping key、整數毫秒時間、純事件保留/刪除策略；欄位投影、其他相關規則走 CPU，清楚標示分派原因。不可將 CPU 預先計算的相關結果交 FPGA 回傳冒稱加速。
- 不做：全 Sigma 支援、通用 SIEM ingestion、即時自動刪除、任意語言模型、主動攻擊、10/100GbE SmartNIC、ASIC tapeout、Kubernetes、多租戶雲端服務、未授權資料。
- 範圍調整：相容性實作可自行選，正式驗收範圍與基準不可默默降低；需改動者寫 ADR，保留原需求、差異與測試，不涉及使用者授權的技術修正可繼續，重大產品變更須由使用者確認。

## 3. 統一語意（任何模組不得自訂）

- Event identity `event_id:u64` 由固定資料 manifest 與輸入列序生成，重複內容仍為獨立事件；`ts_ms:i64` UTC，排序 `(ts_ms,event_id)`，原始值及來源列可追溯；未知/解析失敗需明確診斷，禁止補零時間。
- 規則為版本化 AST；至少 `eq/in/contains/startswith/endswith`、AND/OR/NOT、缺欄位三值語意，Sigma 匯入支援表及明確拒絕；不可把未支援的 modifier 當成普通相等。字串大小寫、glob、list、數值及缺失語意固定於 spec，與 upstream 差異列出。
- Policy 依原始事件做 keep/drop、再套 field projection；保留 mask 不代表 projection 後的 predicate 仍成立。純事件篩選可共享原始 match；欄位變更必須重新算 predicate/group key 或走 CPU。
- 滑動視窗採閉區間 `[t-W,t]`，以排序後事件逐筆觸發，`event_count>=K` 每次命中且達門檻的事件都產生 alert（非僅 crossing），同 timestamp 依 event ID 順序；非命中/被丟棄事件不觸發。分組欄位缺失不是空字串或任意合併。
- `AlertKey=(rule_id,group_key,trigger_event_id)`；比較 lost/retained/new，另算相同 key 但 witness 改變。基準集合為空時保留率 N/A；unsupported/unknown 不計作偵測成功，報覆蓋率與分母。
- Cost 分 raw bytes、canonical serialized bytes、hot bytes（策略後）；每次都報量測邊界。價格由使用者設定，僅示意/估算，不能宣稱實際帳單。不可刪除原始資料來節省磁碟。
- 最小反例需獨立 oracle 重播證明；1-minimal 與全域最小分開標示。Pareto/預算搜尋精確性須以 exhaustive 小案例驗證，超出界限時明確 heuristic/timeout，不假裝無解。
- 全部數值與效能結果必須有可查核原始證據。真實資料中未標註不等於正常；rule alert retention 不等於攻擊 recall。Synthetic 與 real dataset 永遠分開呈現。

## 4. 硬體接口固定契約（細節見完整計畫）

- 一個 job 對應一個 event_count rule、固定 W/K、一個 grouping field；Host 對所有輸入事件按 `(ts_ms,event_id)` 排序，對 group 做穩定無碰撞的 dense ID mapping。V1 至少 32 策略（bit0 為不可刪除 baseline；31 個候選），至少 64 groups、K=1..8；伸縮目標 P=8/16/32、G=64/128/256、K 最大 16，超資源時明確拒絕或 CPU fallback。
- AXI4-Stream 64-bit、little-endian；每個 input event 4 beats（event_id、非負相對 ts_ms、group/match flags、retain mask）。固定 2-beat output（event_id、alert bitmask/status）；即使未命中也需回傳可核對結果。TVALID/TREADY/TLAST/TKEEP 協定正確，最後 beat 對應 batch end；batch 不等於 job，狀態跨 batch 保留。
- 精確 event_count 只需要每個 group/policy 最近 K 個被保留且命中的時間戳；以 Kth newest 是否在視窗內判斷。時間差防 unsigned underflow，counter/pointer 不溢位；不使用近似 Bloom filter 替代正確性。每個 group/lane 的 state 互相隔離；完整 RTL reset/clear、錯誤狀態、backpressure、watchdog、可辨識 bitstream build ID。
- Hardware 只做實際有價值的狀態更新與 alert 計算；Host normalization、group lookup、predicate eval、policy mask build、packing、DMA、結果解碼、跨 rule pass 與 fallback 一律分別記錄，E2E 必須全計。
- 若 state 需超過板上 BRAM，先 group 分區或 policy tiling，在離線 job 界限內保持語意；不可靜默 eviction、截斷或遺失事件。V1 不做任意動態 DDR cache，除非必做項全部完成且另有 ADR。
- 100 MHz 為設計目標，50/75 MHz 為允許的實板降頻候選；保存所有嘗試，完整 design WNS/WHS>=0 且無未約束應受約束路徑才可稱 timing pass。不能只引用 HLS estimate/OOC。

## 5. 必交付目錄與檔案

```text
logration/
  AGENTS.md                 # 本文件
  EXECUTION_PLAN.md         # 完整任務規格（本次提供）
  README.md LICENSE NOTICE CHANGELOG.md SECURITY.md
  STATUS.md TASKS.md DECISIONS.md RELATED_WORK.md
  Cargo.toml Cargo.lock rust-toolchain.toml
  crates/{ir,ingest,rules,policy,oracle,replay,impact,optimize,witness,hw-protocol,cli,server}/
  apps/studio/              # React/TS，真正呼叫 backend
  schemas/                  # versioned JSON schemas
  sdk/python/               # 可選輕量 client；板端 Python 另行相容
  rtl/{core,stream,control,top}/
  formal/ simulation/ fpga/pynq-z2/{tcl,board,config}/
  datasets/{manifests,fixtures,README.md} # 大量 raw 不入 Git
  rules/{examples,fixtures}/ policies/examples/
  scripts/                  # doctor/build/test/replay/bench/evidence/resume
  benchmarks/ experiments/ evidence/ docs/spec/ docs/results/
  .github/workflows/        # 軟體、RTL、formal CI；實板單獨 opt-in
```

這是預設分工，允許合併過小 crates，須記錄 ADR；不要為了湊資料夾數建立空殼。優先完成真正可執行的垂直切片。

## 6. Phase 與驗收摘要

| Phase | 目標 | 通過條件（完整規格見 EXECUTION_PLAN.md） |
|---|---|---|
| P00 | 環境/工作帳本 | doctor report、權限/工具版本、task ledger、可恢復流程 |
| P01 | 查新/需求/實驗契約 | 競品矩陣、最接近研究、資料授權、凍結 scope 與驗收 |
| P02 | IR/資料匯入 | schemas、兩種來源真實 fixture、錯誤隔離、可重現 manifest |
| P03 | 規則/獨立 oracle | Sigma 子集、手算 golden、unsupported 診斷、獨立語意 |
| P04 | 策略/replay/impact | baseline 與各策略逐筆正確、lost/new/witness drift、成本 |
| P05 | 反例/最佳化 | 小型 exhaustive 最優性比較、1-minimal 反例、Pareto |
| P06 | 真實資料實驗 | 公開來源/授權、真實案例 + 獨立合成壓力測試、無資料外洩 |
| P07 | 最佳化 CPU | scalar/bitset/batched 公平基準、profiling、熱點分析 |
| P08 | 硬體 protocol/架構 | frozen ABI、資源預算、golden vector、排程與錯誤契約 |
| P09 | RTL 核心 | 自製 event_count lane + shared dispatcher，差分測試 zero mismatch |
| P10 | 模擬/formal | 隨機 backpressure/reset/ties/overflow，bounded proof、seed 保存 |
| P11 | Vivado overlay | 完整 implementation、timing/resources、bit/hwh/hash、所有失敗保留 |
| P12 | 板端 runtime | remote doctor、安全 DMA、fallback、實板 smoke、結果可回收 |
| P13 | 實板驗證/DSE | 正確性/壓力/效能矩陣，公平 CPU 比較，正負結果皆公開 |
| P14 | CLI/API/Studio | 端到端真實 demo、資料導入、策略、Pareto、反例、可匯出 |
| P15 | CI/security/repro | CI 與負面測試、第三方授權、乾淨環境重現、證據完整性 |
| P16 | Release audit | requirements traceability、可重現命令、claim ledger、release candidate |

P00→P01→P02→P03→P04→P05；P06/P07/P08 依計畫並行；P09→P10→P11→P12→P13；P14 可從 P04 開始，P15/P16 收斂。FPGA 阻塞不阻止軟體成果，但不可把整個 FPGA 專案標示 COMPLETE。

## 7. 不可跳過的驗收紅線

1. 不使用假報告、硬編碼測試答案、fixture-specific 邏輯或模擬數值冒充實板；不要為通過測試刪除負例、調低門檻或只留下最好一次。
2. 參考 Python oracle 與 Rust/RTL 不共享核心評估程式；差分比對逐 alert/逐 event，而不是只有總數或 hash。資料版本、設定、seed 與錯誤原始輸入保留。
3. FPGA 實板 `mismatch=0`、可追溯 bitstream、沒有資料遺失且 timing pass 才能標 `BOARD_CORRECT`；測不到必標 `NOT_RUN/BLOCKED`。速度目標非事先已達成：E2E 目標 >=1.5×，高策略量 kernel 目標 >=2×，以公平同板 ARM CPU 基準、同工作量與正確性核對；若沒達成，標 `NO_SPEEDUP`/`PARTIAL_SPEEDUP`，報交叉點與原因。CPU-only 可獨立發布，不冒稱 FPGA 已完成。
4. 真實資料至少兩個獨立公開來源/情境、合成壓力資料單列；不能把未標註當 benign。必須固定 tuning/test split、以 test 不反覆調參。若授權/下載不可用，記錄替代來源及限制。
5. 不使用只有 raw count 或手動指定答案的 UI；所有圖表出自已持久化 run ID，可點到對應證據。demo 模式 synthetic 顯著標示。
6. 不將測試環境當生產部署，不自動關閉安全偵測、不對真實主機發起攻擊、不使用未授權日誌、不上傳 PII/secrets；所有資料處理限隔離本機/授權板端。

## 8. 命令與證據約定

Codex 應實作以下入口（不是假設它們已存在），PowerShell 與 Linux 可用：

```text
python scripts/doctor.py --json
python scripts/run.py phase P02
python scripts/run.py verify --tier software
python scripts/run.py verify --tier rtl
python scripts/run.py verify --tier formal
python scripts/run.py fpga-build --profile p32_g64_k8_100mhz
python scripts/run.py board-test --profile local --confirm-board
python scripts/run.py benchmark --suite public --backend cpu
python scripts/run.py benchmark --suite public --backend fpga --confirm-board
python scripts/run.py evidence-verify
python scripts/run.py status
```

每個 run 存 `evidence/runs/<run_id>/manifest.json`, `command.json`, `stdout.log`, `stderr.log`, `results.json`, `SHA256SUMS`。保留 failed runs、tool versions、commit/dirty diff hash、input hash、wall time、exit code、backend 與來源。機器識別資訊、私人路徑與 secrets 在公開 manifest 中遮蔽。大檔案留本機，manifest 記錄檔名/大小/雜湊及再取得方法。

狀態只可用 `TODO/IN_PROGRESS/PASS/FAIL/BLOCKED/NOT_RUN/SKIPPED_OPTIONAL`；驗收依賴項不得標 optional。`STATUS.md` 應記錄當前 phase、最後 commit、最近執行、未通過、下一個具體命令、需要使用者做的事。測試與證據命令要能被下一個 agent 重跑。

## 9. 最終成果定義

完成是可使用、可測、可重現的工具，而不是漂亮 README。最終至少提供：安裝、CLI quickstart、公開資料 demo、語意支援表、反例及最佳化報告、CPU/RTL 結果、完整 FPGA implementation/實板證據（環境允許時）、資源及效能比較、研究限制、第三方授權、版本與 evidence manifest、CI、release candidate。所有未完成項目明確列出，不再自動衍生新產品或附加技術。

開始工作時先讀 `EXECUTION_PLAN.md`；以它的每個 phase 驗收項為真正任務契約。不得只以本文件摘要或模型自行生成的 TODO 作為結案依據。
