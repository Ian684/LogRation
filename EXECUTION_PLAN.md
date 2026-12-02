# LogRation — EXECUTION_PLAN.md

版本：1.0｜2026-12-02｜狀態：規格，尚未實作｜與根目錄 AGENTS.md 共同構成 Codex 執行契約。

## A. 使用方式與執行原則

本計畫不只是 roadmap。每個 Phase 有任務 ID、前置依賴、操作、可交付檔案、具體驗收標準與失敗處理。開始時將每一條任務寫入 `TASKS.md` 或 `tasks.json`，追蹤狀態、commit、驗收命令、證據 ID。不得以規格文件的存在當成功。未實際執行的命令標 NOT_RUN。

第一次開啟 Codex（本機、repository 根目錄）可使用：

> Read AGENTS.md and EXECUTION_PLAN.md in full. Treat them as the acceptance contract. Start with P00, execute the next unblocked task, and keep working through the dependency graph. Implement working code, run real tests, preserve all evidence and update STATUS.md and TASKS.md after every task. Do not stop at a proposal, silently reduce scope, fabricate results or push externally. If hardware access is blocked, record the exact prerequisite and continue independent software work. Report progress in Traditional Chinese.

後續 session 使用：

> Read AGENTS.md, EXECUTION_PLAN.md, STATUS.md and TASKS.md. Verify the actual Git worktree and evidence, resume from the first unblocked task, rerun the last failed acceptance check if needed, and continue. Do not rewrite the roadmap or repeat completed experiments without a reason.

如果 Codex 自動載入的專案指示有長度限制，根目錄 AGENTS.md 保持精簡、完整計畫由 agent 明確讀取。以本機實際 CLI 版本及官方指南為準；不可假設某個旗標必定可用。可用 `codex --help` 檢查是否支援非互動命令，但不在本計畫中啟動無監督的高權限循環。

### A1. 進度與狀態

每個 task 循環：

1. 查依賴/權限、讀最新程式與測試，選擇單一可驗證增量。
2. 寫實作及負例，必要時先建立獨立 oracle/golden。
3. 執行實際命令、保存 stdout/stderr/exit code；錯誤要留原始 log。
4. 逐條驗收；失敗做根因分析，最多三次同類修復或依 log 改採另一個假設。不得無限重跑。進展明確可增加嘗試並記 ADR。
5. 記錄 task ID、輸入、實際結果、未滿足條件、下一個命令。先 commit 程式，再建立或補齊對應 run manifest，必要時獨立 commit 證據索引，避免 circular hash。
6. 不因第一個成功測試停止；執行整個依賴階段的回歸測試，再移下一 task。

`STATUS.md` 至少含：last_update UTC、phase/task、branch/commit、環境版本、最後成功與失敗命令、evidence run_id、必做 gate 狀態、下一 task、阻塞原因與人工操作。`TASKS.md` 每行有 task_id/dependencies/status/artifact/evidence/next_action。`DECISIONS.md` 或 `docs/adr/` 記錄選項、原因、影響、驗證；原本需求不得被新 ADR 偷換。

### A2. 依賴圖與完成等級

- P00→P01→P02→P03→P04→P05。
- P06（資料）於 P02/P03 後開始，P05 後完成最佳化實驗。P07（CPU）需 P04；P08（ABI）需 P03/P04。P09/P10 需 P08，CPU 性能分析可並行。
- P11 需 P09/P10 的核心 gate；P12 需 P11 bit/hwh；P13 需 P06/P07/P12。P14 需 P04/P05，可先做 CPU UI；P15 在各模組成熟後整合；P16 最終審核。
- `SOFTWARE_READY`：P00–P07、P14 CPU 功能、P15 軟體門檻全 PASS。
- `RTL_VERIFIED`：P08–P10 PASS，不代表已合成或上板。
- `IMPLEMENTED`：P11 完整 timing/resources PASS，不代表已上板。
- `BOARD_CORRECT`：P12/P13 正確性、壓力與證據門檻 PASS。
- `ACCELERATION_DEMONSTRATED`：P13 公平 E2E 指標達標；未達標則 NO_SPEEDUP/PARTIAL_SPEEDUP，不改定義。
- `RELEASE_CANDIDATE`：P16 可重現/安全/文件 PASS，版本標示明確；可以是 CPU-only RC 或 FPGA experimental RC，不得混稱全部完成。

### A3. 效能目標與門檻的區別

正確性、語意一致、真實證據與安全是硬門檻。速度目標 >=1.5x E2E、>=2x kernel 是尚未驗證的工程目標，不是可自行填寫的驗收結果。以同板 ARM 最佳化基準與公平資料邊界實測；若不成立，產品仍可有 CPU 價值，硬體研究必須保留負結果。不能降格 CPU、刪除慢案例、挑最小值、忽略多次 DMA/分區或更換模型來達標。

## P00 — 環境、權限與可恢復框架

**依賴：無。成果：即使 Codex 中斷，另一 session 能從真實狀態接續。**

### P00.1 Repository 安全初始化
- 檢查 `pwd`、`git status --short`、`git rev-parse --show-toplevel`、`git remote -v`。空目錄可 `git init`；已有使用者變更不要覆寫、reset 或 clean。若在 `z2_package`/Fault-V 等其他 repository，不在該 repo 建立 LogRation；記錄阻塞並要求新目錄或在已授權空目錄工作。
- 建 `STATUS.md`、`TASKS.md`、`DECISIONS.md`、`RELATED_WORK.md`、`docs/adr/`、`evidence/runs/`、`.gitignore`。Git ignore raw datasets、私密 config、build、bit/hwh 的大型產物（可作 release 附件，manifest 仍保留），不要忽略所有測試證據。
- 設計 `configs/local.example.toml`：Vivado path、Python、工具路徑、board host/port/user/key path、dataset/cache、max disk/download、threads、timeout。真實 `local.toml` 不入 Git，密鑰內容不讀、不印、不複製。
- 不自行新增遠端、不推送、不變更全域 git config，不把使用者研究資料複製到新專案。

### P00.2 Doctor 與版本盤點
- Windows 以 PowerShell `Get-Command`、`where.exe` 等盤點 git、rustc/cargo、python、node/npm、Vivado/vitis_hls、Verilator、Yosys、sby、Z3、SSH/SCP；Linux 以 shutil.which/版本命令等；WSL 存在才測，不自動安裝或重啟。
- Vivado 以 `vivado -version` 及小型 batch Tcl 查 part `xc7z020clg400-1`；實際可執行路徑支援空格。Windows `.bat` wrapper 用安全的引數與 shell escaping，不拼接未信任字串。
- 檢查 Python/Node/Rust 編譯測試、磁碟、記憶體、可用 CPU cores、可用網路（只做授權 public endpoint）。不要強迫安裝最新版本或改 PATH；缺少依賴記錄安裝指令、選項與替代方案。只使用本機允許的依賴安裝流程。
- `doctor --json` 回傳每工具 `available/version/path/status/required_for/reason`，公開版本報告遮蔽家目錄及 host 名。

### P00.3 Runner 與 evidence 基礎
- 建 `scripts/doctor.py`、`scripts/run.py`、`scripts/evidence.py`、`scripts/status.py`，可 `--help`、可乾跑、可明確傳參數。
- Runner 實作 phase dispatcher、子程序逾時、非零 exit code 傳遞、UTC run_id、獨立 run 目錄、atomic write。Windows 與 Linux 不依賴特定 shell 的核心流程；不依賴網路的 smoke test 要能執行。
- Evidence 基本 schema 見附錄 E；至少成功/失敗/timeout/缺工具各一個測試，驗證 log/hash。

**必交：** `docs/environment.md`、doctor JSON、task ledger、runner、`.gitignore`、sample local config、第一份證據。
**驗收：** doctor 可執行；無硬體時仍回傳結構化狀態；runner 能記錄真正非零命令、timeout；`evidence-verify` 能檢出被修改的測試 log；沒有使用者檔案被更改。環境缺項不是 P00 假 PASS：環境盤點 gate 可 PASS，但對應 phase BLOCKED。

## P01 — 產品需求、相關工作與驗收凍結

**依賴：P00。成果：以現有市場為基礎，鎖定可以比較的技術差異，不再換題。**

### P01.1 需求/競品實證
- 查 YC Tarsal（安全資料管線）及現有 Tenzir replay/reduction、Cribl、Microsoft Sentinel、Sigma/pySigma、至少兩項 FPGA complex event processing / rule matching / temporal correlation 研究。優先官方文件、公開原始碼、作者論文。記日期、版本/commit、URL、適用性、限制及未確認內容。
- 矩陣至少包括：source filter、field projection、alert key 比對、correlation、policy sweep、exact/heuristic optimization、counterexample、FPGA implementation、CPU baseline、資料授權、local-only。每格 `yes/no/partial/unknown` 需來源；不以行銷詞或找不到文件判定不存在。
- 寫至少三個具體使用情境：SOC 估算 ingestion、規則升級前評估資料相依性、歷史攻擊情境的保留策略比較。不要虛構企業訪談、客戶數或市場規模。
- 使用者價值：在同一規則與資料條件下，產生「成本減少、哪些警報遺失、何種反例、如何重播」的可查核結果。

### P01.2 規格與研究假設
- 建 `docs/spec/PRODUCT.md`、`docs/spec/SEMANTICS.md`、`docs/spec/ACCEPTANCE.md`、`docs/spec/THREAT_MODEL.md`、`docs/spec/BENCHMARK.md`。將本計畫核心規則逐條引用 task ID。
- 註冊假設 H1：共享運算 replay 與逐策略獨立 reference 等價；H2：策略最佳化在可行問題上可找到不劣於指定基準的 Pareto 解（小型 exact）；H3：FPGA 在某些高策略/高重播工作負載上可能比同板 ARM 優化 CPU 有較高 E2E 吞吐；H4：反例能重播失去的原基準 alert。
- 預先凍結比較規則、資料 split、指標、主要 workload、效能門檻與否證條件。探索資料與 confirmatory 資料分開，修改需 ADR，不覆蓋原計畫。
- 先採 MIT 或 Apache-2.0 為候選自有程式授權；使用者未指定時先記候選與相容性、不要假設第三方規則亦同授權。正式發布前需明確決定。

**必交：** `RELATED_WORK.md`（來源矩陣）、需求/語意/驗收/威脅模型/Benchmark 文件、H1–H4 註冊。
**驗收：** 至少 6 個可核對相關工具/研究，其中至少 1 個最接近日誌 replay reduction、1 個 FPGA 研究；清楚區分已知重疊與未證明差異；所有 claim 有來源或標假設；沒有擅自改產品。網路不可用時標該查核 BLOCKED，仍可做局部規格但不宣稱查新完成。

## P02 — Event/Rule/Policy IR、資料匯入及 provenance

**依賴：P00、P01 基本語意。成果：真實日誌轉成可重現、可追溯的事件流。**

### P02.1 Rust workspace 與 schemas
- 建 workspace、lockfile、pin toolchain（以實測 stable 版本為準）；核心 crate 用 typed errors、禁止常規路徑 panic/unwrap，所有輸入長度、數值、欄位及溢位處理。
- `Event{schema_version,event_id,ts_ms,source,event_type,fields,provenance}`。fields 採 typed value：null、bool、i64/u64、有限浮點、string、list（巢狀支援依宣告），missing 與 null 不混淆。
- `Provenance{dataset_id,source_file_sha256,record_index,raw_len_bytes,mapping_version}`。事件 ID 由 dataset manifest 固定檔順序 + 全域列序產生，溢位拒絕。原始內容重複仍是獨立事件，不默默去重。
- `RuleIR{rule_id,source_scope,predicate,correlation,group_by,version}`、`PolicyIR{id,filters,projection,cost_model,protected_constraints}`、`Alert{key,witness_ids,rule_version,backend,run_id}`，細節按附錄 B。
- JSON Schema、canonical JSON serialization 固定順序、schema version migration 明確；不要以任意浮點數作 ID。

### P02.2 Sources / normalization
- 支援 JSONL 與 CSV streaming parser；最多可設定記錄長度，錯誤行放 quarantine manifest，保留 line number/hash/reason，不能默默吞掉。預設 strict，不可正常分析一半卻宣稱完整。
- 至少兩種來源 adapter：Windows Security/Sysmon JSON（以實際公開樣本欄位實作，XML/EVTX 可列後續）、LANL authentication CSV 或另一公開安全資料。映射表必須版本化；時間欄位單位/時區必須由 source schema 定義，timezone 未知則拒絕/要求設定。
- 對 timestamps 採 i64 UTC ms，排序 `(ts_ms,event_id)`；使用 chunk/external sort 或有界記憶體排序。小資料可 in-memory，大資料有明確限制；不得依賴原始檔總是已排序。
- 支援 `validate`/`normalize`/`inspect` CLI，顯示讀入、成功、拒絕、重複、缺必要欄位、source/category counts、最早/最晚時間及 bytes。未知 mapping 需明確 report。

### P02.3 Golden fixture
- 手寫至少 40 筆涵蓋兩來源的可公開小型合成 fixture；加 timestamp ties、null、Unicode、大小寫、溢位、無效 CSV、malformed JSON、重複內容等負例。
- 真實公開樣本以來源授權允許才保存 fixture，否則提供 reproducible download manifest 和解析統計；原始資料不自動發佈。
- 建 independent Python fixture parser/expected outputs，交叉比對 canonical normalized records（不得讀 Rust 結果充作 oracle）。

**必交：** schemas、ir/ingest crates、mappings、fixture/golden、normalization CLI、quarantine report。
**驗收：** 至少 30 parser/IR 測試（不同有意義案例），至少兩來源實際解析證據；輸入/輸出計數守恆、同 manifest 重跑 hash 相同；所有 malformed/missing cases 行為符合 spec；資料不足標 BLOCKED 並留 synthetic gate，不冒稱真實來源完成。

## P03 — 規則編譯與獨立語意 oracle

**依賴：P02。成果：有可靠的安全偵測 reference，明確哪些 Sigma 功能支援。**

### P03.1 規則 AST 與 Sigma 子集
- 固定讀入 YAML 安全模式（禁止任意 object constructor、limit nesting/alias/bytes）。支援 detection selection、map AND、list OR、`and/or/not`、括號、明確可解析的 `1 of selection*`/`all of selection*`（若實作不正確先 unsupported，驗收前補齊基礎子集）。
- 支援 exact equality、contains、startswith、endswith、有限 glob（`*`,`?`、轉義按實際 Sigma 規格）、`exists`；Sigma text 預設 case-insensitive（Unicode/ASCII 策略凍結與測試）；字串與數值型別分離；未知 modifier、regex（V1 預設不支援）、fieldref、CIDR、base64 等不得靜默退化。
- 定義 missing/null tri-state：對缺欄位的普通 predicate 回 Unknown，`exists` 明確 true/false（欄位存在但值為 null 仍視為存在；null equality 只對明確 null 成立，與缺欄位不同）；NOT Unknown=Unknown；Kleene AND/OR；只有 True 觸發。Sigma 各 backend 對 missing 可能不同，報告顯示 LogRation profile，不能宣稱全 Sigma 一致。支援 `logsource` mapping，來源不符明確 False；mapping unknown 診斷。
- `compile` 產生 canonical AST、field dependency set、diagnostics、支持度報告；匯入規則包時提供 total/supported/unsupported/invalid 及原因，不只報已支援數量。
- 對照固定版本的 Sigma 規格與 pySigma 解析或可用 backend 作外部一致性抽查；不要假設 pySigma 本身就是執行 oracle。至少 10 個真實 Sigma 兼容規則（授權允許時），其餘可自己編寫。

### P03.2 event_count 與 temporal_ordered
- event_count：對被保留且基礎 predicate=True 的事件，按 group 更新最近 W 內事件，`count>=K` 即在當前事件 emit；K>0；視窗閉區間。輸出穩定 witness（最近 K 個 match event IDs，排序固定）。
- temporal_ordered：V1 軟體支援兩至四個不同 base rule 的順序模式，按 group，在 W 內存在嚴格事件排序的匹配序列；最後事件觸發，事件不能同時當同一 witness 兩個 position，允許相同 timestamp 不同 event_id。從所有有效序列選 deterministic witness：觸發事件固定為當前事件，其前序列依 `(ts_ms,event_id)` tuple 的 lexicographic 最小值選取（不以 event_id 單獨排序）。不要以單一 latest event 演算法導致漏掉較早的有效序列。
- 多欄位 grouping 在 CPU 用 typed tuple，缺任何 key 產生診斷、該事件不加入該規則狀態；硬體限單欄位。不同 rule/group 不共享狀態。重複 ID 輸入拒絕。
- `event_count` 支援 >=；其他 comparator 或 value_count/temporal unordered、aliases、aggregate types V1 明確 unsupported，不能做近似替代。與 upstream 語意差異逐項列。

### P03.3 獨立 oracle
- Python 標準庫/少量依賴實作清楚的 brute-force oracle：每個 event/group 重新枚舉時間窗、逐規則逐策略評估，不用 Rust code、RTL code 或其序列化結果當答案；僅共用規格/fixtures。
- Golden cases 先人工計算，含 threshold=1/2/8、window=0（若允許；否則拒絕）、exact boundary W、W+1、同 timestamp、非 match、不留事件、missing、NOT missing、ordered overlap、重複內容、group isolation。
- 編寫 randomized generator 及固定 seed，輸出資料 + rule + policy + expected alerts；Python oracle 的錯誤以手算 golden 與外部規格檢驗，不將它視為不可出錯。

**必交：** `rules` crate、compiler、oracle、規則支援矩陣、手算 golden、外部交叉檢查報告。
**驗收：** 至少 50 個獨立語意例（含負例）、至少 20 條規則案例（其中 10 條公開規則或明確授權替代限制），oracle 與 Rust on golden 完全一致；未知語法必須拒絕，不出現 silent ignore；至少 100 個 seeded randomized cases 差分零 mismatch。

## P04 — Policy、Replay、Impact、Cost 的完整垂直切片

**依賴：P02/P03。成果：不需要 FPGA 就能讓真正使用者測試日誌策略。**

### P04.1 Policy DSL
- `policy` YAML/JSON 支援 `keep_all` baseline、source/event_type/field predicate drop/keep、field projection、protected event/field constraints；先在原事件評估 filter，按固定優先序（protected keep > ordered first matching action > default keep），再 projection；不確定 filter 預設 keep 並 report unknown，不會誤刪資料。
- 欄位 projection 不可刪除 immutable metadata（event_id/ts_ms/source/provenance）；可刪正常 fields，若規則依賴則重新 evaluate。group key projection 會使相關事件 invalid/unknown，不能沿用原 group ID。
- 支援 `simulate` 而不改寫 raw；策略只是離線，無線上部署 connector；輸出可讀 policy plan 和 canonical hash。
- `Policy` protected constraints 在優化中是 hard constraint（若輸入規則允許）；不能悄悄降低 priority。未支援的規則/欄位依賴列 warning，不稱安全。

### P04.2 Replay engine
- Scalar 路徑：對每策略獨立過濾/投影、執行規則，保留完整 AlertKey/witness；可從 JSONL 或 normalized file 批次讀；ordered group state 保持跨 chunk。
- Shared 路徑：只對純 filter 策略共享 original predicate match；為每 event 建策略 bitmask，各策略獨立狀態。projection 或 unsupported hardware types 回到 CPU scalar/shared projection-aware path。
- 輸出 `run.json`、`alerts.jsonl`、`impacts.json`、`policy-cost.json`、診斷；每份包含 dataset/rule/policy hashes、backend、schema 版本。重播輸出不混入 production logs。
- Baseline 為同 rule pack、同資料、keep_all（不可因 policy 改 baseline）。AlertKey 差異 `lost=B\P, retained=B∩P, new=P\B`；witness drift 對 retained keys 另報，保留 raw witness event IDs/來源。
- 定義 `retention=|retained|/|baseline|`，baseline=0→null/N/A，另列 new/unknown/support. 每條規則、來源、severity（rule metadata 非攻擊真值）與整體統計分開。

### P04.3 成本與 UI 前置輸出
- raw bytes 定義為來源 record 實際可計量 bytes（壓縮 raw 與解壓 bytes 不混）；canonical bytes 使用穩定 normalized record serialization；hot bytes 是策略後 canonical bytes，分開報 event count/bytes。投影成本以真實序列化計算，不以欄位數當 bytes。
- 價格模型為 user-provided cost per GB + 可選 archive/retention/egress，明確 GB/GiB、幣別與費率期間；預設只輸出 bytes 無貨幣估算。保留 cold copy 若尚未實作，標 scenario assumption，不說實際轉存。
- 命令 `logration replay --dataset ... --rules ... --policies ... --backend cpu --out ...`；輸出 schema 可供 UI 和後續 optimizer 使用。

**必交：** policy/replay/impact crates、demo policies、CLI、per-alert diff/成本報表、projection 負例。
**驗收：** 至少 200 個 deterministic/randomized case，scalar/shared/oracle 逐 key/witness 零 mismatch（可共享路徑適用時）；單 chunk/多 chunk 等價；所有 baseline 空集合、protected/unknown、projection 改變 predicate/group 的例通過；完整小型 demo 產生真實結果。

## P05 — 反例最小化、策略搜尋與預算最佳化

**依賴：P04。成果：從人工比較提升為能自動提出有證據的保留策略。**

### P05.1 可重播的 Witness
- 對每個 lost alert 保存 baseline rule/group/trigger/witness、策略行為（被移除 event 或 field）、原始來源行及所需 replay window；不得聲稱單一事件就是根因，除非反事實檢查證明。
- 針對 bounded slice（先保存所有相關 group/window rows）建立 predicate：同 baseline alert key 存在且 policy 下不存在；採 ddmin/greedy 逐步刪除不必要事件/欄位或策略 action，保持順序、event IDs、timestamp 與規則設定不變。
- 終止時逐一移除可刪元素重跑 oracle，確認 1-minimal；小型 n<=12 可 exhaustive 找 global minimum，分開標記 `one_minimal/global_minimal/bounded/timeout`。非單調 predicate 不得以 ddmin 宣稱全域最小。
- 反例輸出 `witness.json`、`replay-command.txt`、`expected-diff.json`、可分享的最小已授權/synthetic fixture。真實內容不能分享時僅存 local/hash。

### P05.2 產生策略候選
- Candidate action 可為 drop 指定 source/event_type、刪非保護欄位；以明確 allowlist 和資料統計產生，不能從真實 PII 字串自動公開策略。
- 先做有限集合（例如 <=12 binary actions），不同 action 順序採固定 precedence；不假設每個 action 獨立，組合可能有交互作用。保護事件/欄位 hard constraints。
- Objective：min hot bytes，subject to min overall/per-protected-rule retention（baseline=0 不可假設已驗證；報 N/A，保護規則如無正例需未知提示）、max new alerts 可設定、支持度最低要求、不可改 immutable data。可另加 cost budget、保護高風險 rule。
- Exhaustive oracle 枚舉 <=12 binary actions（至多 4096 組；測試以較小 case 保持 CI），精確比較所有可行解與 Pareto front。不得不安全地以單調性剪枝，除非證明該特定問題成立。
- Larger search：deterministic greedy + beam/local search（至少兩種 baseline），固定 max evaluations/time/seed；cache evaluated candidate hash；平手固定排序。輸出 evaluated count、budget exhausted、constraint failures、是否證明 optimum、未探索數（可知時）。
- 只輸出建議，不自動把策略套 production。若無可行候選，區分 exact proved infeasible 與 heuristic found none。

### P05.3 對照實驗
- 至少 50 個小型 instance exact vs exhaustive oracle，最優目標與 Pareto set 一致；至少 20 個 witness 例通過 1-minimal 重播（部分 global optimum）。
- 大型問題比較 random selection、frequency-only、rule-field dependency-only、greedy、beam；相同 evaluation budget；展示好/壞案例與最佳化時間。
- 建 `logration optimize`、`logration explain --rule --alert-key --policy`、`logration reproduce --witness ...`。可輸出 JSON 與 Markdown。

**必交：** optimize/witness crates、搜尋演算法、CLI、exactness report、counterexample fixtures、Pareto JSON/CSV。
**驗收：** 精確案例零最優性差異；所有回報反例由獨立 oracle 驗證；超時不偽造 optimum；baseline 0/無解/不相容策略/非單調情境有負例；至少一個真實資料策略實驗於 P06 回填。

## P06 — 公開安全資料與真實需求實驗

**依賴：P02/P03，P05 後完成。成果：證明不是只在自造 fixture 有用。**

### P06.1 資料來源、下載與授權
- 優先：LANL Comprehensive Multi-Source Cyber-Security Events (`https://csr.lanl.gov/data/cyber1/`)；Splunk Attack Data (`https://github.com/splunk/attack_data`)；可選 OTRF Security Datasets，需驗證來源/授權。
- LANL 原始資料可能很大，先查檔案大小與可用磁碟；預設 cap 5 GiB 可配置，超出要使用明確授權小檔、有限分區或公開替代資料。不要假稱下載完整資料。若僅取時間段，manifest 指明取樣方式、起迄與可能偏差。
- Splunk 使用 pinned commit 下明確檔案/metadata，保存情境標籤、source、hash、license；不可將 attack-only samples 當作有代表性正常背景。若上游混合授權逐檔核對；rules 另行核對，保留 attribution。
- `datasets/manifests/<id>.json`：url、commit/version、license、citation、retrieved_at、expected SHA（若上游有）、computed SHA256、bytes、format、mapping version、selection/split、標註限制。`scripts/fetch_datasets.py` 支援 dry-run/resume/checksum、限制下載量與路徑穿越；不從 URL 自動執行任何 code。
- 公開原始資料不自動入 Git，禁止下載使用者私密日誌或未授權企業資料。若受限制，保留下載方式及公開小樣本；不公開任何 secrets/PII。

### P06.2 Benchmark 資料分組
- Tiny golden：手工語意正確性，與效能測試分離。
- Real A/B：至少兩個獨立來源/攻擊情境，目標各至少 10,000 筆可合法取得的可解析事件；若某公開攻擊情境不足，保留完整小情境並額外取合法背景資料或第二來源，不能灌重複資料冒稱真實規模。明確報實際筆數。
- Synthetic stress：10k/100k/1M events、group cardinality 1/16/64/128/256、match rate 1/10/50/100%、均勻與 skewed groups、timestamp ties、policy count 1/8/16/32/64/128（超硬體用 tiling）、bursty 與固定頻率。由 seed 產生，synthetic 不混入實證統計。
- 以時間/情境分割 tuning vs confirmatory；先凍結規則、cost constraints、策略候選、測試 split，再看 held-out 結果。禁止資料洩漏或只挑有利情境。

### P06.3 真實資料實驗
- 每來源至少一組 baseline + 8 種候選（含 keep_all、激進 drop、只移除明確非依賴欄位、保護策略、optimizer 建議），實際 supported 規則與命中數據可追溯。
- 指標：原始/策略後 bytes、baseline/retained/lost/new alerts、per-rule retention、witness drift、unknown/unsupported counts、runtime、optimizer eval count。若有可靠情境級標註，可補 case detection 指標，不能把 rule retention 當 attack recall；未標註不等於 benign。
- 保存至少 3 個有代表性的反例（無 lost 時報無、另用合成案例示範，不捏造）；至少一個負面或無收益案例，說明其意義。

**必交：** downloader、manifest、mapping/split、`docs/results/datasets.md`、real/synthetic 分開的 CSV/JSON、圖表來源。
**驗收：** 兩個獨立可追溯公開來源/情境實際重播；授權與取樣記錄完整；真實結果可用固定 command 重現；資料不足或規則不適用需標限制，不把 synthetic 當替代完成證據。

## P07 — CPU 最佳化與公平基準

**依賴：P04，P06 提供實際 workload。成果：在決定 FPGA 前先知道合理 CPU 上限。**

### P07.1 CPU implementations
- `cpu_scalar`：逐策略逐規則 reference，避免無意義 clone/大量 allocation，但保留簡單性。
- `cpu_shared`：一次解析/predicate、策略 bitset（u64 blocks）、dense group state、recent K timestamps；temporal_ordered 等 CPU-only 規則可保持獨立 implementation。
- `cpu_optimized`：profiling 後選擇 SoA、preallocated buffers、chunking、word operations、可行 SIMD/多執行緒（按 rule/group 分區，排序不破壞）；明確 thread count、release flags、架構 feature。至少最佳化 scalar/shared，不要求為了 SIMD 硬寫 unsafe。
- 用 Rust `--release` 或同等最佳化；若板端 ARM Rust toolchain 不可用，實作與 Rust 語意等價的 C baseline（`-O3`、適當 Cortex-A9 flag、測實際 NEON 使用才宣稱）。交叉編譯需 ABI 相容；Python 只作 oracle/控制，不作唯一基準。

### P07.2 Profiling / Baseline benchmark
- 分量測：read/parse/normalize/sort、predicate/filter mask/group lookup、pack、kernel、result decode、impact aggregation；固定 CPU clock/governor 可查但不自動改系統設定。記 CPU 型號、核心、thread、RAM、OS、toolchain、編譯旗標、資料 hash。
- 同板 ARM 與開發機 x86 分開：ARM 是 FPGA speedup 主 baseline；x86 另報，不混成同平台比較。
- 以附錄 D 的 run protocol 測試 1/8/16/32/64/128 策略、10k/100k/1M 事件（可分階段，硬體主要測試先凍結）。至少記中位數、p95、IQR、throughput、peak RSS 或受限時報未量測。
- 不預先假定 CPU 慢；若 profiling 顯示 grouping/packing/parse 主導，調整硬體工作分割但不改產品/驗收。若 event_count kernel 極快，明確把速度目標列風險。

**必交：** CPU implementations、profiler/bench runner、ARM build/runtime plan、baseline CSV、瓶頸分析、H3 workload freeze。
**驗收：** 所有 CPU variants 與 oracle 逐 alert/逐 event 一致；至少兩個規模及四種 policy counts 真實測量；release flags/thread 記錄；若無板端 ARM 工具，x86 baseline 可完成，ARM 比較待 P12；不得以 Python 比硬體得出產品加速結論。

## P08 — 硬體架構、ABI、分割與資源預算

**依賴：P03/P04/P07 初步 profiling。成果：先凍結正確協定，再寫 RTL。**

### P08.1 精確支援子集
- 一 job 固定一 event_count correlation rule、W(ms)、K、單 grouping field。輸入排序、密集 group ID、relative timestamp 由 CPU 驗證。baseline policy bit0=1（所有事件）；其他 policy mask 對原始事件純 filter。base_match 由 CPU 原始 predicate 得到，硬體仍執行所有 policy/group 的歷史狀態更新、threshold 判斷，不接受 precomputed alert。
- V1 parameter 至少 P32、G64、KMAX8；設計 P8/P16/P32、G64/G128/G256、KMAX8/16 的可配置 RTL；策略數 >P 以 tiles 處理，group >G 可依 group partition（保持該 group 全序）；不同 job 狀態 reset。分區合併結果按 AlertKey，計算全部 pass 的時間。
- 每 group/policy 最近 K 個被保留且命中的 timestamp；對當前被保留且 match 的 event，push timestamp，若已存 K 且 `t-oldest_of_latest_K <= W`，alert bit=1。使用 unsigned 差值前保證 t>=old；舊 timestamp 可留在 ring 因為最新 K 足以判斷門檻，不需清除過期元素。
- `active_policy_mask` 由 job config 決定，未用 bits 必須零；policy tiles 的 baseline bit0 重複跑需合併只計一次。硬體輸出 alert keys（每事件 mask）；若需要完整 witness IDs，可由 Host 另行重建並計入 rich-output 成本，不能假稱硬體已有完整 witness。以兩個 output contract 比較：alert-only 和 rich witness。

### P08.2 ABI v1（必須產生 golden vectors 與程式生成常數）

**Input：64-bit AXI4-Stream，4 beats/event，32 bytes/event，little-endian。**

| Beat | bits | 意義 |
|---|---|---|
| 0 | 63:0 | event_id u64 |
| 1 | 63:0 | ts_rel_ms u64（相對 job 起點，不可負，檢查轉換/差值 overflow） |
| 2 | 31:0 | dense group_id u32 |
| 2 | 32 | base_match bool |
| 2 | 63:33 | reserved=0 |
| 3 | 31:0 | retain_mask u32（P<=32，bit0 baseline） |
| 3 | 63:32 | reserved=0 |

**Output：2 beats/event，16 bytes/event。**

| Beat | bits | 意義 |
|---|---|---|
| 0 | 63:0 | 原 event_id |
| 1 | 31:0 | alert_mask u32 |
| 1 | 47:32 | status code u16（0 OK；1 BAD_GROUP；2 BAD_MASK；3 BAD_TIME；4 BAD_FRAME；5 BAD_CONFIG；6 INTERNAL_ERROR） |
| 1 | 63:48 | reserved=0 |

- 每批正好 N events，MM2S input TLAST 在第 4N beat；S2MM output TLAST 在第 2N beat。TKEEP 全 1，非完整 beat 拒絕。N>0；空 batch 在 Host 直接跳過、不得啟動 DMA。無論 match/keep，正常每事件回傳一組結果。`event_id` 不必單調（排序以時間為主），Host 驗證 unique/全序，RTL 至少檢查 ts 非遞減。
- AXI-Lite register map（建 `abi.json` 單一來源並生成 SV/Python/Rust constants）：0x00 CTRL (start_job/clear/abort，設計 W1P 或 handshake)、0x04 STATUS (idle/busy/error/done)、0x08 ABI_VERSION、0x0C BUILD_ID_LO、0x10 BUILD_ID_HI、0x14 PARAM_P、0x18 PARAM_G、0x1C PARAM_KMAX、0x20 W_LO、0x24 W_HI、0x28 K、0x2C ACTIVE_MASK、0x30 BATCH_EVENTS、0x34 ERROR_CODE、0x38 IN_COUNT_LO、0x3C IN_COUNT_HI、0x40 OUT_COUNT_LO、0x44 OUT_COUNT_HI、0x48 CYCLES_LO、0x4C CYCLES_HI。明確 start_batch handshake（可用 CTRL bit3）與 job lifecycle。64-bit counters 在 idle 或 snapshot 後讀取避免撕裂。增補 register 要 bump ABI 或保持向後相容並測試。
- CTRL 狀態機：idle→clear→job_ready→batch_active→job_ready；job 完成由 Host 結束/clear，所有 batches 狀態保留。設定只在 idle/適當 job_ready 生效，不允許 active 中更改 W/K/mask；clear latency 可多 cycles，Host 等 ready。abort/error 使 job invalid，重新 clear 後才能重播。
- Normal error 以 status/sticky error/計數回報；嚴重 malformed frame 可能無法按預期輸出固定長度，定義 abort/drain + Host timeout recovery，不能要求 RTL 對不完整封包虛構事件。確保不會在 malformed 時宣稱成功或繼續使用破損 state。

### P08.3 架構與資源計算
- `docs/spec/HARDWARE.md` 畫 data path：stream unpacker→dispatcher→policy lanes/state banks→alert aggregator→stream packer；control plane/clock/reset/error counters；BRAM banking、RAW hazards、backpressure、tile scheduler。
- State 上界 P*G*KMAX*64 bits + counters/pointers/valid。P32,G64,K8 時 timestamp 理論 1,048,576 bits（128 KiB），未計 BRAM port/banking、alignment、FIFO/control，實際資源以 implementation 為準。不得將名義容量直接當可用容量。
- PYNQ-Z2 名義 220 DSP、630 KB BRAM（查實際 device/工具）；此設計主要 LUT/BRAM，不必刻意使用 DSP。整體設計包含 PS/AXI DMA/interconnect；目標資源保留餘裕（例如 LUT/BRAM 各 <=85% 為設計目標，超過明確風險，不超 device capacity）。
- 估算 cycles/event、beat throughput、BRAM banking；64-bit/100 MHz input 理論上限 800 MB/s，32 B input/event 時單 input link <=25M events/s，尚未計 output/DDR/host/DMA。禁止把此理論值當成實測。
- 選 lane 資料路徑：ring pointers + banked RAM 或 shift registers，先 P1/G4/K4 correctness，再擴 P8/P16/P32；處理同 group 連續事件讀寫 hazard，必要時加入 forwarding 或 stall，不能犧牲正確性換 II。

**必交：** ABI JSON/spec、generated constants、golden binary vector（手算可查）、設計圖、容量/吞吐估算、partition equivalence 設計、error contract。
**驗收：** Rust/Python pack/unpack 對至少 30 個 binary cases bit-exact；reserved/mask/group/overflow 錯誤測試；手算 Kth newest 證明與 Python brute force random 測試；group/policy tiling 與不分區結果一致；ABI freeze ADR。

## P09 — 自製 RTL 加速器

**依賴：P08。成果：以可合成 RTL 實際完成多策略 event_count，不是模擬硬體介面。**

### P09.1 單 lane 核心
- `rtl/core/event_count_lane.sv`：參數 G/KMAX，對每 group 維護 K 最近 timestamps 與有效 count/pointer；config K 於 job start 固定。對 `base_match && retain` 才更新；門檻判斷使用更新後的 Kth newest。
- `rtl/core/state_bank.sv`：同步 RAM、read latency、valid/reset/clear；不要求一次 reset 所有 BRAM data。以逐址清理或 epoch tag（處理 wrap）使舊資料不可讀；清理期間不收新事件。
- 每 cycle 操作定義 ready/valid。若 state RAM 讀寫衝突，stall 或 forward，至少測同 group 連續事件 100 次、不同行交替、K=1/最大 K、count 飽和及 ring wrap。
- 模組可在 Verilator 或 Vivado xsim 執行，不使用 vendor proprietary simulation model 作唯一 oracle；vendor RAM inference 記錄特殊限制。

### P09.2 多 lane、共享 dispatcher 與結果合併
- `rtl/core/policy_engine.sv`：同一個 input record dispatch 至 P lanes；baseline/active mask 驗證，inactive lanes 不更新；最初採簡單同步 aggregate，再依 profiling 最佳化，所有 lane 回傳同 event tag。
- `rtl/stream/unpack.sv`、`pack.sv`：固定 4/2-beat framing，正確處理 arbitrary backpressure；輸出 stalled 時 TDATA/TLAST/TKEEP stable。接收一筆 event 後 tag 不會被下一筆覆蓋。
- `rtl/control/registers.sv`、`rtl/top/logration_top.sv`：control FSM、AXI-Lite W/AW channel 可獨立握手、WSTRB semantics、read response、write error、cfg validation、counters。任何 job error 不允許輸出結果被誤標成功。
- 選擇至少一種有限 FIFO 深度（可調），證明無 drop/dup；記錄在 stream parser / core / output 的 stall cycles。先 correctness，再改善 II。
- RTL 內統計真正的 received/processed/emitted event count、cycle count、error。Host 不可以自己填假 hardware cycles。

### P09.3 綜合前測試與維護性
- lint：所有 width/truncation/undriven/latch warnings 分類，禁止 blanket suppression。只可針對已審查無害 warning 做註解。
- P1/G4/K4、P8/G64/K8、P16/G64/K8、P32/G64/K8 至少各跑 directed tests；P32 以高 group interleave 與 all lanes active 驗證。
- 每批與每 job 設定做 reset isolation；job2 結果不受 job1 汙染；同一 job 多 batches 不 reset 狀態。
- RTL 生成及 build metadata 可重現；任何 vendor IP 版本記於 Tcl 及報告。核心不依賴可疑下載的閉源 RTL。

**必交：** SystemVerilog source、unit TB、Verilator/xsim runner、lint report、RTL architecture README、state hazard ADR。
**驗收：** directed tests 零 mismatch；至少 4 個 parameter profiles 通過基本模擬；P32 實際更新所有有效 lanes；host-only precomputed alerts 測試必須能被拒絕或不在 ABI 中存在；所有 accepted input 正常對應一個 output，tag 與 alert mask 正確。

## P10 — RTL 差分、AXI 壓力與形式驗證

**依賴：P09。成果：建立能自動發現錯誤的驗證體系，避免只看 demo 正確。**

### P10.1 Differential testing
- Python oracle 直接從 event stream/retain mask 計算期望 alert keys，不讀 RTL result 當答案。Rust `cpu_shared` 作第二比較路徑，三方同一 test manifest。
- 固定 seeds + generated random tests。至少 100 seeds、總計至少 100,000 個正常事件（不同參數、policy masks、match rates、group interleave、時序邊界、batch 切割）；至少 20 個 adversarial boundary cases。
- 對每筆 event_id 與每個 active bit 精確比對；保存 mismatch 最小輸入（seed、event list、expected/actual、config、waveform/VCD/FST），一個 mismatch 即 FAIL。
- 包含 Kth newest 等於 W、W+1、K=1、same ts、near u64 max、time decrease、out-of-range group、invalid active mask、reserved bits、invalid config、reset midstream、output stalled、all lanes inactive candidate（baseline 仍 active）。
- AXI4-Stream 隨機 TREADY/TVALID 間隔、batch TLAST、不同 batch sizes（1/7/64/1024），malformed frame 在模擬環境注入；驗證 error/timeout/recovery，實板不隨意注入可能卡死 DMA 的壞封包。
- 使用 metamorphic tests：增加全不匹配 event 不應改有效 alert；policy bit permutation（保留 baseline）後 masks 對應置換；group relabel 不改結果；改 chunk size 不改結果；平移所有 timestamp 不改結果（範圍內）。

### P10.2 Formal verification
- `formal/` 建 SBY/Yosys 等適合的 harness，至少針對小型 P/G/K state abstraction 與 stream/control invariants。將 vendor RAM 替換成語意等價的小型可證模型，說明假設，不可把抽象 proof 宣稱 full board proof。
- Properties：accepted event 唯一 output（有限 stall 假設下 liveness 或 bounded check）；stall 時 output stable；group isolation；policy isolation；masked event 不更新；count/pointer bounds；clear 後舊 state 不影響新 job；timestamp 單調假設；Kth newest 與明確參考序列一致（小型配置）。
- 避免 vacuity：至少 cover 正常 alert、no alert、stall recovery、ring wrap、兩組 group、batch transition、reset/clear。Assumptions 寫出並測不合理 assume 不得排除全部輸入。
- BMC depth 先 32/64 cycles，依 handshake latency 及 state depth 提高；formal 成功要記 mode/depth/solver/runtime/cover。僅 BMC 通過稱 bounded PASS，不宣稱 unbounded proof。若 induction 可行另列。
- 實施 mutation check：故意改 window comparator 或 lane mask、tag handling 中至少 3 種可控 RTL mutation，必須被 tests/formal 抓到；mutation 放 temporary copy，不能污染正式 RTL。

### P10.3 回歸自動化
- `python scripts/run.py verify --tier rtl` 跑 deterministic suite；`--full` 追加較大 random/coverage；`--tier formal` 跑 formal suites。失敗輸出 seed、明確 error 與 evidence dir。
- CI 無 Vivado 時至少開源模擬可跑；tool 缺失回 NOT_RUN/BLOCKED 非綠燈。避免下載/安裝非官方工具鏈。

**必交：** differential harness、random generator、formal harness、proof/cover logs、mutation report、waveform failure samples、RTL coverage report。
**驗收：** >=100k 正常事件逐 bit 零 mismatch；所有負例有預期結果；關鍵 safety properties 至少 bounded check PASS、非 vacuous covers；至少 3 個 RTL mutation 被偵測；沒有未解釋的 critical lint warnings。若正式工具不可用，不能給 RTL_VERIFIED，僅列 simulation pass 和 formal BLOCKED。

## P11 — Vivado 2022.2 完整 FPGA overlay 與 DSE

**依賴：P09/P10。成果：真正的 .bit/.hwh 及完整 timing/resource 證據。**

### P11.1 Tcl 非互動建置
- `fpga/pynq-z2/tcl/build_overlay.tcl` 支援從乾淨目錄重建。用 `vivado -mode batch -source ... -tclargs ...`，參數為 profile/part/clock/output；不依賴 GUI 設定。先檢查實際 PYNQ-Z2 board files/PS preset，若缺 board files 可用 verified PS config；不得用其他板子 preset 猜 DDR 電氣參數。
- Block design：Zynq PS7、AXI-Lite GP 控制、HP DDR port + AXI DMA simple mode、AXI clock/reset、interconnect、PL log engine；MM2S/S2MM 64-bit，TLAST/TKEEP；配置 DMA length width 支援預定 batch，記 IP setting。
- 確保 clock/reset domain 正確、async crossings 有明確機制，PL/PS clock 由實際 BD 設定；連線驗證 `validate_bd_design`、generate targets、top wrapper。
- 自製 RTL IP packager 或 module reference 二選一，記依賴與 licensing。所有 RTL sources、constraints、IP configs 進 Git；不把 Vivado 巨型暫存全入 Git。
- 合成/Implementation/bitstream 使用明確 stop-on-error，輸出 `.bit`、對應 `.hwh`（從實際 HWH export path 定位）、可選 `.xsa`、reports、build metadata、hash。檢查 bit/hwh 同次 build 且位址、時脈、DMA interface 一致。

### P11.2 Timing / resources
- 保存 `report_utilization -hierarchical`、`report_timing_summary`（含 setup/hold、unconstrained/check_timing）、`report_drc`、`report_clock_utilization`、`report_methodology`（若該版本支援）、`report_power`（僅估算，非實測）；保存 synth/impl logs、tool version、part、Tcl hash、seed/strategy。
- 通過標準：bitstream 成功；setup WNS>=0、hold WHS>=0、無未解釋的 critical DRC、無未約束應受約束路徑、設計資源不超 device limits。TNS/THS 與 failing endpoints 應為 0；timing pass 以完整 BD 非 OOC 為準。保留工具警告、逐項說明。
- 若 timing fail，先分析 critical path（lane aggregation、state bank RAW、AXI/CDC、fanout），再 pipeline/BRAM inference/FIFO/時脈調整；每次變更重跑 P10 相關測試。禁止直接把 clock constraint 改寬後宣稱原頻率通過。
- 最少嘗試 profile matrix：P8/G64/K8@100 MHz、P16/G64/K8@100、P32/G64/K8@100；若 P32 100 fail，嘗試 75/50 MHz。擴展 G128/256 或 K16 在必做後按資源選擇。每個 build 保存 pass/fail/blocked，不能只留成功組。
- 主目標 P32/G64/K8；若只能 P16 實作，標 hardware capacity gate FAIL（報告另註 partial capacity；task 不可 PASS），仍可展示已達配置並用 policy tiling 完成軟體功能；不要將 tiling 說成真正 32 lane 並行。

### P11.3 Build automation
- `scripts/run.py fpga-build --profile ...`：讀 profile、工具版本、工作目錄、磁碟預算、timeout；log streaming、失敗可恢復，避免同一 build 多程序互相覆寫。工具運行時間記錄實際值，不預估假結果。
- 建 `fpga/pynq-z2/profiles.json`、`builds.csv`、`collect_vivado_reports.py`。報告 parser 需保留原始檔並驗證格式；缺欄位回 null/unknown，不填 0。報告解析可用 fixture 測試。
- build ID 以可重現的 source/ABI/profile digest 產生（截短到 64-bit 僅辨識），真正完整 bitstream SHA256 保留於 manifest；不能把 build ID 當密碼學簽章。

**必交：** Tcl、profiles、build runner、完整 reports、bit/hwh、SHA256、DSE table、timing failure analysis。
**驗收：** 至少一個完整 overlay timing PASS 且主配置 gate 如實；最少 3 個 profile 有實際結果/具體阻塞；Vivado part/clock 實測正確；清楚區分估算、synthesis、implementation；無 board 或無 license 不得偽造檔案與報告。

## P12 — 板端控制、部署與真正 FPGA smoke test

**依賴：P11。成果：Codex 在使用者授權的 PYNQ-Z2 上自動執行並保存資料。**

### P12.1 安全連線與板端環境
- 只使用 `configs/local.toml` 使用者指定的 host/user/key/known_hosts；預設不掃描 LAN、不猜密碼、不使用其他研究帳號、不修改 sshd 或關閉 host key 驗證。首次 host key 由使用者驗證。連線失敗記 timeout/拒絕/host key 等具體原因。
- Remote doctor（只讀）：`uname -a`、Python/PYNQ/NumPy 版本、可用磁碟、記憶體、CPU、PYNQ allocate API、DMA IP、device image、授權工作目錄。既有 PYNQ 2.5/Python 3.6/NumPy 1.13 相容；板端程式不用 Python 3.8+ 語法/API，`perf_counter_ns` 不存在則 `perf_counter` 轉換並說明精度。
- 預設目錄 `<user-configured>/logration/<build_id>/`；不覆蓋現有 `/home/xilinx/z2` 或 Fault-V。部署前列檔案與大小；只傳已授權產物/公開或合成測試資料。使用者核准的實板執行可透過 `--confirm-board` 或本機 explicit allow profile。
- Overlay reprogram 會影響現有板上 workload；需先確認板子是專用或使用者授權停用現有 overlay。不得自行 sudo、重刷 SD card、改電壓/時脈超規、斷電重啟。若需人工接線/開機，給精確操作並繼續非板端任務。

### P12.2 Board runtime / DMA
- `fpga/pynq-z2/board/run.py`、`protocol.py`、`doctor.py`：載入 `.bit/.hwh` 後檢查 ABI_VERSION、BUILD_ID、P/G/KMAX、clock、DMA 位址；不一致直接 FAIL。
- Allocate contiguous PYNQ buffers，驗證 alignment/actual max transfer（依 DMA length width）、chunk size。input 32B/event、output 16B/event，buffer 大小精確。若使用 cacheable buffer：傳前 flush、讀後 invalidate，確認 driver 自動/手動策略不重複計入且語意正確。non-cacheable profile 另記。
- 設 job config / clear / ready，設定 batch events；receive channel 先 arm，再 start batch/send（依實際 IP/runtime handshake 驗證，不造成 deadlock）。批次結束讀 DMA status、engine counts、TLAST、error code；有限 timeout/polling，避免永久卡在 wait。若舊 PYNQ wait 沒 timeout，採可安全退出的 polling/watchdog 或外部程序 timeout；不能在 DMA 尚運行時釋放 buffer。
- Error recovery：先標 job invalid、停止/abort DMA（使用核准 API）、確認 idle 再釋放/重載；需要硬體重啟時交使用者。禁止在錯誤後回傳上次成功 buffer 冒充本次。
- Batch 間不 clear job；new rule/new group partition/new policy tile 才重新 clear。空 batch host skip。Hardware fallback 必須輸出 `backend_requested=fpga/backend_actual=cpu/fallback_reason`，`--require-fpga` 不允許默默 fallback。

### P12.3 Smoke tests
- 先 1 event、K=1、all retain，檢查 exact alert；再 7 events、boundary/same ts、兩 group、多 policies、兩 batches、第二 job reset isolation。
- 用 P08 binary golden vectors 比對板端 actual；保存 runtime manifest、board doctor、bit/hwh hashes、raw output binary、CPU expected、per-event diff、clock/engine counters。
- 測至少 20 個 golden cases、至少 10 次連續 job、>=1,000 正常事件實板零 mismatch。測 DMA 不可越界、invalid config host-side reject、timeout mock；不任意造成真板 DMA deadlock。

**必交：** SSH deploy runner、board scripts、compat test、remote doctor、smoke binary/results、操作/恢復文件。
**驗收：** 真正硬體 build ID 驗證、zero mismatch、所有 counts 守恆、overlay 確實載入、clock/profile 實測；未有 board 時 P12 BLOCKED，提供可直接複製的連線配置步驟，不給 BOARD_CORRECT。

## P13 — 實板壓力、效能、DSE 與研究結論

**依賴：P06/P07/P12。成果：可以獨立檢查的 FPGA 效能與負結果。**

### P13.1 Board correctness / stress
- 固定至少 20 seeds，總計 >=1,000,000 個正常 FPGA 實板事件（跨 runs；不是 policy bits 數），覆蓋 P/G/K、chunk、match、timestamp ties、group reuse、policy tiling。真實資料至少一個可用 event_count workload，實際規則/命中數據保留。
- 壓力至少 30 個連續 job 或 >=10 分鐘有效循環（記實際時間），監測 timeout、engine counters、DMA errors、RSS/available memory、結果 hash；至少一次跨 batch 的長 window，第二 job 清除驗證。
- FPGA alerts 與 scalar oracle/optimized CPU 逐 event bit 比對，包含 output order、group partition merge、baseline duplicate handling。所有 mismatch=0、drop=0、duplicate=0、unknown error=0 才通過；任何未解 mismatch 先停用對應 backend，保存最小反例。
- 如果完整 oracle 對大資料太慢，golden/random 子集使用獨立 brute force，大規模全量與已驗證 CPU 逐 key 比較；必須公開區別，不能只抽查 total count。

### P13.2 公平 Benchmark
- 凍結主要 workload：real event_count case（選 P06 符合條件者，先記來源）、synthetic 100k/1M events、G64、K8、8/16/32/128 policies（128 含 tiles），另加小 batch 1/32/256 events 量測 crossover。P32 並行是目標，實際配置不足如實列出。
- CPU baseline：同板 Cortex-A9 optimized Rust/C、release flags、實際 thread count，與 FPGA 同輸入/規則/策略/輸出契約。比較 scalar、shared bitset、optimized CPU、FPGA；ARM 最快正確 implementation 作主 denominator。x86/多核主機分開。
- 三種邊界分別量測：
  1. Kernel：CPU prepared normalized event/group/mask→CPU alert mask，FPGA 真實 engine cycles/fclk 另列；FPGA cycles 必須含該 run 的相關 core/buffer stalls（明確測量起迄）。
  2. Transfer-inclusive：相同 prepared input→解碼 alert masks，FPGA 含 packing/flush/DMA/wait/invalidate/decoding/tile passes；CPU 同輸出格式。不將 CPU 提前做的 predicate/mask 時間藏在 FPGA 對比外而稱 E2E。
  3. E2E：從相同 canonical/raw input（明確定義）到完整 alert keys/impact report；兩者包含解析/排序、predicate、group mapping、policy mask、資料搬移、計算、輸出合併、fallback 與同等 witness 要求。冷啟 overlay 與 warm steady-state 分開；遠端 SSH 傳檔成本若不計入，兩者皆在板上本地檔案測，另報 remote transfer。
- 至少 3 warmups、30 measured repetitions 每主要 cell（大 workload 可事先記理由採 >=10，禁止事後挑數）；固定交錯/隨機順序減少溫度與負載偏差。保存每次 raw sample；p50/p95/p99（n<100 時 p99 只描述不做強統計宣稱）、IQR、throughput、speedup、bootstrap CI（固定 seed，方法記錄）。
- 主 speedup = 同輸出邊界 CPU median / FPGA median；報 median ratio + paired/independent bootstrap 依實驗設計。每個 cell 保留 mismatch、event count、policy count、pass count、input/output bytes、clock、runtime。不得將 E2E speedup 與 kernel cycles 混稱。
- 主要目標：至少一個預先凍結、具代表性的高策略負載 E2E >=1.5x，kernel >=2x（可用 engine cycles 對 CPU kernel time 但清楚標 kernel-only），bootstrap interval 與完整 raw data 同時報。另要求至少兩種 workload 量測並公開無加速者；若 CI 含 1 或多數負載未改善，明確標有限/不穩定收益。
- 若 E2E 未達標，先定位 DMA/packing/CPU parser/BRAM stall/tile passes。最多選 2–3 個可驗證改善（batch/ABI packing/pipeline/銀行分區等），另註 exploratory，再用預先留存 held-out workload 重新測。不要反覆針對 test 調參。

### P13.3 DSE 與資源/成本
- 對可用 profiles 報完整 LUT/FF/BRAM/DSP、WNS/WHS、Fclk、throughput、latency、compile time；至少 P8/P16/P32 或實際可行/失敗結果。展示 throughput vs BRAM、policy count vs crossover、E2E breakdown、group skew 影響。
- 功耗：無實際電力計則 `not_measured`；Vivado power report 只標估算及 assumptions，不計算成真實能耗。若使用者額外提供量測設備，記量測邊界、idle subtraction、誤差，不要求為完成而購買。
- 對 optimizer 做一個相同搜索問題 CPU vs FPGA backend 加速（只在語意支援範圍），含搜索時間與候選結果一致。若 FPGA 只加速內部 replay，不稱整個 optimizer 有同等加速。

**必交：** `benchmarks/` runners/configs、raw CSV/JSON、board correct report、DSE 表、latency breakdown、CPU/FPGA plots、失敗紀錄、`docs/results/benchmark.md`。
**驗收：** correctness/stress 全通過才 BOARD_CORRECT；所有實測可查 bitstream/commit/hash；如實 ACCELERATION_DEMONSTRATED/NO_SPEEDUP/PARTIAL_SPEEDUP，未達速度不阻止報告，但不得打上已達目標。缺板標 BLOCKED，所有數字保留 null/NOT_RUN。

## P14 — CLI、API 與 Web Studio

**依賴：P04/P05；可先 CPU，P13 後接 FPGA 結果。成果：真正可用的開源產品，不是只有研究腳本。**

### P14.1 CLI 與錯誤設計
- 命令：`doctor`、`validate`、`normalize`、`rules compile`、`replay`、`optimize`、`explain`、`reproduce`、`benchmark`、`report`、`serve`；`--help` 有例子，錯誤有 exit code、欄位/來源與修復提示；`--json` 適用 automation。
- `--backend cpu|fpga|auto`、`--require-fpga`；每個結果明確 actual backend、fallback，混合 backend 逐規則顯示。資料與結果原始檔不覆蓋；輸出指定目錄需防 traversal/symlink（必要時 refuse）。
- Demo command：一個不需要付費服務、不需要 FPGA 的本地 fixture 命令產生 baseline/reduced diff、cost、Pareto、witness；另一個公開 dataset demo 提供實際 fetch/replay 命令；硬體 demo 需要本機 board 設定。

### P14.2 Local API / persistence
- Rust local server（例如 Axum）或同等小型 server；預設 `127.0.0.1`，不監聽公網；啟動後回實際 URL。禁止無驗證開放遠端 job execution。
- REST API：`GET /api/health`, `GET /api/datasets`, `GET /api/rules`, `POST /api/replays`, `POST /api/optimizations`, `GET /api/jobs/{id}`, `GET /api/runs/{id}`, `GET /api/runs/{id}/impacts`, `GET /api/runs/{id}/witnesses/{id}`, `GET /api/runs/{id}/export`。OpenAPI 或 schema、pagination、job cancellation、bounded job queue/timeout。
- SQLite 或 immutable run dirs 索引；job status `queued/running/completed/failed/canceled/blocked`，取消不能破壞原始資料，partial run 不冒充完成。若 server 未配置板子，FPGA job 拒絕或明示 CPU fallback。
- 只允許核准 dataset root，API 不接受任意 shell command、任意檔案絕對路徑或任意網路 URL；local import 安全處理，限制 file size；敏感 log 不寫 server error/public telemetry。

### P14.3 Studio UI
- React + TypeScript；產品視覺一致、可鍵盤操作、responsive、loading/error/empty/blocked states 完整。不得使用假資料填充正常模式；demo synthetic banner 明確。
- 必要畫面（可整合成 5–7 頁，不為湊頁面）：
  - Overview / Dataset：資料來源、event counts、時間範圍、解析錯誤、授權與 provenance。
  - Rules：supported/unsupported 診斷、欄位相依、規則 baseline 命中、相關規則視窗。
  - Policy Builder：保留/刪減/投影、protected constraints、keep_all 對照、估算/實測成本標籤。
  - Impact Explorer：lost/retained/new per rule、witness drift、alert timeline，篩選、點入證據。
  - Optimizer / Pareto：預算、最低保留率、搜尋結果、exact/heuristic/timeout、點擊策略並重播。
  - Witness Inspector：最小反例、事件/欄位差異、copy replay command、raw evidence 受授權顯示。
  - Benchmark / Hardware：CPU/FPGA actual backend、P50/P95/吞吐、資源、timing、build ID、run source；not_run/blocked 不顯示 0 或假綠燈。
- Charts 必須從 API/run result 產生，單位/分母與 dataset type 清楚；cost 估算不當帳單；無 baseline hits 顯示 N/A；禁止 default 隱藏失敗策略。
- 匯出 JSON/CSV/Markdown，可供其他工具使用；SDK Python 如有時間提供 typed client（HTTP localhost），CLI 是主要自動化入口。

### P14.4 E2E test
- Playwright 或同級工具：從 fixture import→選規則→建 policy→replay→查看 lost alert→optimizer→witness reproduce→export；失敗輸入測試；不依賴線上 API。
- 至少一個測試用 backend 真實產生的 run ID 驗證 UI 數字對應 API，禁止 snapshot 只比假資料。檢查 zero baseline、unsupported rule、blocked hardware、no feasible plan、canceled job。

**必交：** CLI/server/frontend、schemas、可執行 demo、UI 截圖（由真實 demo 產生）、E2E tests、SDK 或 documented HTTP interface。
**驗收：** `cargo test`、frontend build/test、至少 8 個真實 E2E 場景成功；所有核心產品路徑在無 FPGA 環境可執行；API/UI 與 CLI 結果一致；不顯示不存在的加速結果。

## P15 — CI、安全、授權與乾淨環境重現

**依賴：各完成模組。成果：能交給其他開發者安裝、驗證並安全使用。**

### P15.1 CI / Quality
- GitHub Actions：Windows/Linux 軟體 fmt/clippy/build/test；Node lockfile install/build/test；oracle differential；Linux Verilator lint/simulation；formal 安裝/執行固定版本（無工具標不能驗證，不讓必做 gate 假通過）。CI 不需 GPU、付費 API 或私密資料。
- Vivado/board 自架 runner 僅 opt-in/manual、受限 labels、可信分支，不讓不可信 PR 在有 SSH keys/硬體存取的 runner 執行。不把 board IP/密鑰存進 repository 或公開 artifacts。
- 常規 CI 以小型 deterministic suite；full stress/nightly 可另跑，但本地 acceptance 必須有實際 full run 證據。第三方 action pin 可驗證版本/commit；最小 permissions，禁止自動發布。
- Test report 應列 actual tests/pass/fail/skip；coverage 只當輔助。重點 branch 包含 missing、overflow、policy projection、partition、timeout、witness、unsupported；不能用無效測試湊數。

### P15.2 Security / Privacy / Licensing
- `SECURITY.md`：本地工具、信任邊界、負責任回報方式、支援範圍；威脅模型含 malicious YAML/JSON/CSV、path traversal、large inputs/DoS、browser injection、untrusted dataset content、SSH creds、FPGA DMA 範圍及 fallback。
- YAML safe loader、schema、長度/深度限制、HTML escape、CSV formula injection（對輸出使用合理 escape/安全模式並記是否改變表示）、no shell interpolation、temp dirs/atomic writes、check dependency lockfiles、秘密掃描、license notices；合理的 audit 工具缺失列狀態，不聲稱零漏洞。
- 優化不是安全認證；保留率基於已支援規則及固定歷史資料，不保證未來攻擊無漏報。Production deployment 非範圍，原始資料不刪、不自動套 policy。
- `LICENSE`、`NOTICE`、`docs/third-party.md`：自有 code 授權需確認；Sigma rules、資料集、vendor IP 分開列，不能把不相容素材套自有授權。禁止複製研究團隊 `z2_package` 內容；只有公開或明確授權資料可使用。

### P15.3 Reproducibility
- 在 repo 之外或獨立乾淨 clone/temporary worktree（不觸碰使用者更改）重跑 bootstrap→software demo→software/RTL verification→evidence-verify；至少 Windows 或 Linux 主環境實際驗證，另一平台若不可用列 NOT_RUN。
- `scripts/reproduce.py` 或 `run.py reproduce --run-id ...` 讀 manifest，驗證工具/資料 hash/config，重建結果；可區分 deterministic outputs（應同 hash）與 timing metrics（允許波動，重新量測，不要求同 hash）。
- Evidence 完整性：SHA256SUMS 只包含真正存在檔案；大型產物 manifest 指位置與 hash；公開 evidence 做 privacy review；缺檔或 hash mismatch 返回非零。
- 生成 `docs/spec/REQUIREMENTS_TRACEABILITY.md`（每 requirement→task→test→evidence→status），至少所有 AGENTS/本計畫的 required gates 都可找到對應證據。

**必交：** CI workflows、security/third-party 文檔、clean clone log、repro runner、traceability matrix、dependency/audit report。
**驗收：** 乾淨環境核心命令重現；所有必做 CI jobs 實際可執行/結果可核對，未跑項目列出；敏感資料掃描無未處理問題；證據驗證能偵測篡改/缺檔；無擅自發布或擴權。

## P16 — 最終交付、Claim Ledger 與 Release Candidate

**依賴：P00–P15。成果：面試、GitHub、研究展示可直接使用，且不誇大成果。**

### P16.1 Final audit
- 從頭比對 AGENTS.md、EXECUTION_PLAN.md、REQUIREMENTS_TRACEABILITY.md，不以生成的 TASKS.md 代替原規格。每個 PASS 要實際 log/結果，FAIL/BLOCKED/NOT_RUN 要原因、影響、下一步。
- 獨立 code review：檢查語意、error handling、security、data leakage、測試是否依賴 implementation、FPGA fallback/clock/benchmark 邊界。必要時修復後重跑對應完整 regression，不只改 README。
- Claim ledger `docs/results/CLAIMS.md`：每個可宣稱成果有 `claim_id, text, scope, dataset, rule subset, profile, evidence_id, limitations, status`；例如「在 P32/G64/K8、X events、Y policies、同板 Cortex-A9、E2E 某倍率」只在真實證據存在時填。未達或未測不產生正面 claim。
- 最終比對 related work，至少一個可直接實測的比較基準（共享 vs scalar/CPU/FPGA），對競品無法取得實測則只做功能比較並說明。不能宣稱 outperform Tenzir/Cribl 等未測產品。

### P16.2 文檔與展示成果
- README 英文為主，繁中 quickstart 可選；包含一句清晰定位、真實 demo 截圖/輸出、架構、安裝、CPU-only 快速使用、真實資料實驗、規則支援矩陣、FPGA build/board setup、benchmark、限制、related work、重現命令、授權。
- `docs/results/FINAL_REPORT.md`：研究動機、問題、架構、語意與演算法、CPU/RTL/board implementation、正確性、資料來源、benchmark、DSE、負結果、威脅與限制、未來工作。所有 table/chart 由 raw results 產生或可追溯，示意圖明確標示。
- `docs/demo/DEMO.md`：3–5 分鐘展示流程：載入 fixture→比較 keep_all/drop→查看 lost alert 反例→調整保護約束→Pareto→真實 FPGA run（若已驗證）→CPU/FPGA 公平比較。若板子不可用，用已保存實測 run 播放，清楚標 archived；從未實測則只 demo simulation/CPU。
- `CHANGELOG.md`、release notes、version、checksum；產物依授權與大小決定 release attachment 或重建方式，不自動 publish。包 CPU binary/source（依實際平台 build）、可用 bit/hwh、manifest、測試及文檔；將私人 config/raw 排除。

### P16.3 最終使用者報告
- 繁中摘要：完成項目、真正使用方式、實際指標及資料範圍、尚未達標/阻塞、重現命令、repository path、local commit hash、需要使用者的動作。
- 分開列 `SOFTWARE_READY`、`RTL_VERIFIED`、`IMPLEMENTED`、`BOARD_CORRECT`、`ACCELERATION_DEMONSTRATED`、`RELEASE_CANDIDATE` 狀態。硬體未完成也可交付 CPU RC，不把 task ledger 全改 PASS。
- 不自動開發 V2、不換題、不追加無關 AI/ASIC/GPU/UI 功能；若使用者另有指示才開始擴充。

**必交：** audited release candidate、README、FINAL_REPORT、CLAIMS、demo、traceability、checksums、final STATUS。
**驗收：** 原始 required gate 全有真實狀態；一位新使用者可依 README 在乾淨環境完成 CPU demo；所有已宣稱的 FPGA/效能數字可逐項查證；無假資料、無隱瞞失敗、無未授權公開。

---

## 附錄 B — 公開資料格式與語意示例

所有例子皆為 synthetic specification，不是已完成結果。Codex 應把它們寫成獨立手算 golden，再實作。

### B1. Event / rule / policy 示例

```json
{"schema_version":1,"event_id":1,"ts_ms":1000,"source":"windows_security","event_type":"logon_failed","fields":{"user":"u1","host":"h1","event_id_native":4625},"provenance":{"dataset_id":"synthetic-golden","source_file_sha256":"<computed>","record_index":0,"raw_len_bytes":123,"mapping_version":"v1"}}
```

```yaml
# LogRation native rule 示例；不是聲稱完整 Sigma 格式
rule_id: failed_logon_count
source_scope: windows_security
predicate:
  eq: [event_type, logon_failed]
correlation:
  type: event_count
  group_by: [fields.user]
  window_ms: 1000
  threshold: 2
  comparator: gte
```

```yaml
policy_id: drop_failed_example
filters:
  - action: drop
    when:
      eq: [fields.host, h2]
projection:
  remove_fields: []
protected_constraints: []
```

注意：native IR 與 Sigma adapter 分離；上例不是 Sigma 文件，不能直接當第三方 Sigma 規格。ABI group key mapping 須保存可反查原型別值；不能以未檢驗的 hash 代替唯一 ID。

### B2. 手算 event_count Golden

設定 K=2、W=1000ms、group=user、P=3（baseline bit0，policy A bit1，policy B bit2）。

| event_id | t_ms | group | base_match | retain_mask | 預期 alert_mask | 說明 |
|---|---:|---|---:|---:|---:|---|
| 1 | 0 | u1 | 1 | 0b111 | 0b000 | 第一筆 |
| 2 | 500 | u2 | 1 | 0b111 | 0b000 | group 隔離 |
| 3 | 1000 | u1 | 1 | 0b011 | 0b011 | 恰好 W，baseline/A 命中 |
| 4 | 1000 | u1 | 0 | 0b111 | 0b000 | 不匹配，不觸發 |
| 5 | 1001 | u1 | 1 | 0b101 | 0b001 | B 的舊記憶 t=0 已過期；A 不保留 |
| 6 | 1001 | u1 | 1 | 0b111 | 0b111 | baseline/A/B 均有最近兩筆 |
| 7 | 1500 | u2 | 1 | 0b111 | 0b111 | u2 恰好 W |

基準 alerts：event 3、5、6、7。A retained=3、6、7；lost=5。B retained=6、7；lost=3、5。此例可拆成 batch [1–3]、[4–7]，結果必須相同。K=2 witness 對 event 6 在 baseline 為 [5,6]，A 為 [3,6]，B 為 [5,6]；A retained alert 但 witness drift。用此例測 `explain` 與 UI。

### B3. 邊界與錯誤規則

| 測試 | 預期 |
|---|---|
| NOT missing ordinary predicate | Unknown，不命中 |
| `exists` 對真正不存在欄位 | False |
| 未知 Sigma modifier | Unsupported，禁止默默 eq |
| 投影移除 user | group unknown，不能沿用舊 key |
| 兩事件 timestamp 相同 | 按 event_id 排序，distinct events |
| baseline 無 alert | retention=null，N/A |
| 不匹配且被保留 | 無 alert，不能刷新 count |
| count>=K 重複觸發 | 每筆合格事件都產生 alert，不僅 crossing |
| 不合法 group/retain mask | job error，不使用結果 |
| 參數超過 hardware 容量 | 明確 partition/CPU fallback/拒絕 |
| heuristic 搜不到可行解 | 未找到，不等於數學證明無解 |

## 附錄 C — 驗收矩陣（原始硬門檻，禁止自行降級）

| Gate ID | 目標 | 證據 | 類型 |
|---|---|---|---|
| G00 | doctor、runner、復原、錯誤傳遞 | P00 run IDs | 必做 |
| G01 | 競品、需求、凍結規格 | P01 source matrix | 必做 |
| G02 | 兩來源 normalization、資料守恆 | P02 parser results | 必做 |
| G03 | Sigma 子集、oracle >=100 random 零 mismatch | P03 reports | 必做 |
| G04 | replay scalar/shared/oracle >=200 cases 等價 | P04 report | 必做 |
| G05 | >=50 exact small instances、>=20 minimal witnesses | P05 report | 必做 |
| G06 | >=2 獨立公開資料來源/情境，真實重播 | P06 manifest | 必做 |
| G07 | 優化 CPU、profile、不同規模/策略 | P07 raw bench | 必做 |
| G08 | ABI/golden/partition 等價 | P08 binary fixtures | 必做 |
| G09 | RTL profiles、AXI/control、zero mismatch | P09 logs | 必做 |
| G10 | >=100k 模擬 events、formal bounded/cover、mutation | P10 logs | 必做 |
| G11 | 完整 bit/hwh、timing、主配置 P32/G64/K8 | P11 reports | 硬體必做 |
| G12 | 真板 >=1000 events smoke，exact match | P12 evidence | 硬體必做 |
| G13a | 真板 >=1M events、>=20 seeds、壓力、zero mismatch | P13 evidence | 硬體必做 |
| G13b | E2E >=1.5x、kernel >=2x，公平 baseline | P13 raw/CI | 研究目標，未達如實 |
| G14 | 真實 CLI/API/UI demo、>=8 E2E tests | P14 reports | 必做 |
| G15 | CI、security、license、clean reproduction | P15 reports | 必做 |
| G16 | claims/traceability/release audit | P16 report | 必做 |

必做≠允許偽造完成。遇到外部限制保留 BLOCKED，交付可用子集並列剩餘工作；`G13b` 是目標不是可默默跳過的量測任務，量測本身在板端可用時必做。

## 附錄 D — Benchmark 規格與統計公式

- `events/s = processed_events / elapsed_seconds`；另報 `policy-events/s`（事件×實際候選數或 evaluations，baseline duplication/tiling 明確定義），不把 policy-events/s 當真實 input events/s。
- `speedup = median(cpu_elapsed) / median(fpga_elapsed)`；只有同一工作量、同一規則/策略/輸出、同一 measurement boundary 才成立。報實際 active policy count、tile/group/rule passes；CPU 不重複算 FPGA 必須重複計算的部分才算公平。
- `retention = |B∩P|/|B|`，B=keep_all alerts；若 |B|=0，null。`lost=|B\\P|`、`new=|P\\B|`；不能從 retention 推導攻擊召回率。
- `byte_reduction = 1 - hot_bytes/baseline_hot_bytes`，分母零→N/A；cost savings based on provided price assumptions only。
- raw samples schema：`run_id,iteration,backend_actual,host,profile,workload,events,groups,policies,rules,k,w_ms,passes,bytes_in,bytes_out,parse_ns,prep_ns,pack_ns,dma_ns,decode_ns,aggregate_ns,kernel_cycles,clock_hz,e2e_ns,alerts,errors,mismatch,temperature_if_available,commit,dataset_sha,rule_sha,policy_sha,bit_sha`。不適用欄位 null；若 phase 重疊，breakdown 不能直接求和冒稱總時間，記 overlap。
- 固定用 monotonic clock；p50/p95/p99 方法明訂（nearest rank 或 interpolation 固定），bootstrap seed 與 resampling unit 固定；小 n 只描述，保留所有 samples/outliers，排除須預先定義並同時提供全量結果。
- 不聲稱 energy/power 未量測的數值。hardware build report 不是物理功耗量測；simulation latency 不是 FPGA 實測。

## 附錄 E — Evidence 與重現檔案規格

每個 run 的 manifest 至少：

```json
{
  "schema_version": 1,
  "run_id": "<UTC timestamp + unique suffix>",
  "phase": "Pxx",
  "task": "Pxx.y",
  "started_at": "<UTC>",
  "ended_at": "<UTC>",
  "status": "PASS|FAIL|BLOCKED|NOT_RUN",
  "exit_code": null,
  "git_commit": "<actual>",
  "dirty_diff_sha256": null,
  "command_file": "command.json",
  "tool_versions": {},
  "inputs": [{"id":"<id>","sha256":"<actual>","bytes":0}],
  "backend_requested": "cpu|fpga|auto",
  "backend_actual": "cpu|rtl_sim|formal|fpga|null",
  "dataset_kind": "synthetic|public_real|not_applicable",
  "seed": null,
  "config_sha256": "<actual>",
  "bitstream_sha256": null,
  "metrics_file": "results.json",
  "stdout": "stdout.log",
  "stderr": "stderr.log",
  "limitations": [],
  "artifacts": []
}
```

上例為 schema 示意，`0` 不是測試結果。每次執行實際填入。`SHA256SUMS` 不對自身產生 circular hash，manifest/evidence index 如需互相引用應固定寫入順序。evidence verifier 應拒絕絕對路徑/`..`、重複項、缺檔、hash mismatch；raw 大檔保留 location + hash，公開索引不洩漏私密路徑。

建議結果分類：
- `evidence/runs/` immutable raw runs（包含失敗）。
- `evidence/index.json` 可更新的索引，指向 run ID、phase、status、hash。
- `docs/results/` 人類可讀摘要，必須能追溯 run IDs。
- `benchmarks/results/` 由 raw evidence 再生成的 tables/charts；不手改原始數值。
- `experiments/` 事前實驗計畫及設定；探索性修改有 ADR，原始計畫保留。

## 附錄 F — 人工介入最小化與停止條件

Codex 可自行進行（在現有授權/沙盒內）：寫程式、建立測試、讀公開資料、執行本機工具、非破壞性 debug、可重現 benchmark、修改自有專案、更新文檔/本地 commit。不要每個正常開發決策都要求使用者確認。

必須由使用者授權或操作：建立公開遠端/推送、修改其他研究資料、使用受限/私人資料、購買/付費 API、修改系統安全/管理員設定、SSH host key 首次確認、FPGA 專用使用權或覆蓋既有 overlay、實體接線/重啟、SD image 改寫、外部發布資料/bitstream。不能繞過 sandbox、網路政策、工具 license 或主機安全設定。

- 若無 FPGA：P08–P10 繼續，P11 在有 Vivado 時可完成；P12/P13 blocked；P14/P15 CPU 部分照做。
- 若無 Vivado：RTL sim/formal 繼續，建立 Tcl 並明確 NOT_RUN；不能生成假的 `.bit`。
- 若無真實資料：保留下載限制與授權問題、可做 synthetic 正確性，但 G06 不 PASS。
- 若加速不成立：完成公平量測、記負結果、定位瓶頸；不改比較邊界、不新開題目。
- 若同一 task 重複失敗：先保存 log、重現命令、最小 case；安全嘗試不同修復，仍 blocked 則移動到不依賴任務，不以無限重試佔用資源。
- 若 context limit/time limit：更新 status、保存未完成 diff/commit，下一 session 讀文件繼續。不聲稱工具可在 session 結束後自行工作。

## 附錄 G — 參考來源（起始清單，P01 必須更新為實查矩陣）

以下是開發依據，不表示競品功能已完整逐行查核或學術首創。查閱日期：2026-12-02。

1. OpenAI Codex Prompting Guide — AGENTS.md 專案指示： https://developers.openai.com/cookbook/examples/gpt-5/codex_prompting_guide
2. OpenAI — Using PLANS.md for multi-hour problem solving： https://developers.openai.com/cookbook/articles/codex_exec_plans
3. Sigma specification — rule / correlation formats： https://sigmahq.io/sigma-specification/ ；https://github.com/SigmaHQ/sigma-specification
4. Sigma Correlations： https://sigmahq.io/docs/meta/correlations.html
5. pySigma： https://github.com/SigmaHQ/pySigma
6. LANL Comprehensive Multi-Source Cyber-Security Events： https://csr.lanl.gov/data/cyber1/
7. Splunk Attack Data： https://github.com/splunk/attack_data
8. Tenzir replay historical events： https://tenzir.com/docs/guides/replay/replay-historical-events/
9. Tenzir reduction policy： https://tenzir.com/blog/a-reduction-policy-per-source/ （已有 reduction + replay，必須正面比較）
10. YC Tarsal： https://www.ycombinator.com/companies/tarsal （商業需求靈感，非可直接複製的產品）
11. PYNQ DMA 文檔： https://pynq.readthedocs.io/en/v3.1/pynq_libraries/dma.html （核對實際舊版 API）
12. PYNQ v2.5.1 DMA API： https://pynq.readthedocs.io/en/v2.5.1/pynq_package/pynq.lib/pynq.lib.dma.html
13. FPGA 工具文件： https://docs.amd.com/ （以本機 Vivado 2022.2 對應版本查 AXI DMA/AXI4-Stream、timing constraints、report commands）
14. PYNQ-Z2 板卡資訊： https://www.tulembedded.com/ （以實際型號、board preset、Vivado device report 為準）

P01 另須查詢至少兩個 FPGA complex event processing / hardware stream processing / multi-rule matching 相關作品，確認對方的狀態管理、策略並行、資料輸入邊界和可重現效能基準。不得發明不存在的專案或引用不可取得的論文內容。

## 附錄 H — 可選 V2（只有 V1 完成或使用者明確指示才做）

- 硬體 temporal_ordered/更多 correlation 類型；先 exact semantics、oracle、formal，再部署。
- 多規則硬體 predicate compiler、字串/regex acceleration（與既有 IDS 競爭，需新收益證據）。
- 保留策略的增量成本搜尋/bitset SIMD、跨策略共享狀態的精確壓縮。
- 安全日誌缺失感知的模型或 AI prioritization；必須有真實 labeled evaluation，不能僅用 LLM 猜測。
- 更大板卡/PCIe/SmartNIC、動態規則載入或功耗量測；不為 V1 強制採購。

不要將 V2 列入 V1 未完成的理由。先完成可被別人下載、重現、實際使用的 LogRation。
