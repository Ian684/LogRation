# Task ledger

| Task | Dependencies | Status | Artifact | Evidence | Next action |
|---|---|---|---|---|---|
| P00.1 | — | PASS | Local worktree, state, ledger and config template | Git `409b521` | `git worktree list` |
| P00.2 | P00.1 | PASS | Environment doctor and part probe | `20261202T074156.210972Z-01f11e627f2e` | `python scripts/doctor.py --json` |
| P00.3 | P00.2 | PASS | Command runner, evidence verifier and regression tests | `20261202T074158.193167Z-393e3c3cdb3c` | `python scripts/run.py phase P00` |
| P01.1 | P00 | PASS | Eight primary-source comparisons and three SOC scenarios | `20261202T075142.612992Z-2ee028010941` | See RELATED_WORK.md |
| P01.2 | P00, P01.1 | PASS | Five spec documents and H1–H4 registration | `20261202T075142.612992Z-2ee028010941` | `python scripts/run.py phase P01` |
| P02.1 | P00/P01 | PASS | Rust workspace, lockfile and v1 schemas | `20261202T075142.983444Z-f6e1e76ed4b4` | `cargo test --workspace --locked --offline` |
| P02.2 | P00/P01, P02.1 | PASS | Windows JSONL, LANL CSV, strict/quarantine CLI | `20261202T075346.715837Z-3ed4e87ee2f2` | `python scripts/run.py phase P02` |
| P02.3 | P00/P01, P02.2 | BLOCKED | 40 synthetic records and three LANL published rows verified; second real source not acquired | `20261202T075346.715837Z-3ed4e87ee2f2` | Obtain authorized Windows capture, then rerun normalization |
| P03.1 | P02 | TODO | 規則 AST 與 Sigma 子集 | — | See EXECUTION_PLAN.md |
| P03.2 | P02, P03.1 | TODO | event_count 與 temporal_ordered | — | See EXECUTION_PLAN.md |
| P03.3 | P02, P03.2 | TODO | 獨立 oracle | — | See EXECUTION_PLAN.md |
| P04.1 | P02/P03 | TODO | Policy DSL | — | See EXECUTION_PLAN.md |
| P04.2 | P02/P03, P04.1 | TODO | Replay engine | — | See EXECUTION_PLAN.md |
| P04.3 | P02/P03, P04.2 | TODO | 成本與 UI 前置輸出 | — | See EXECUTION_PLAN.md |
| P05.1 | P04 | TODO | 可重播的 Witness | — | See EXECUTION_PLAN.md |
| P05.2 | P04, P05.1 | TODO | 產生策略候選 | — | See EXECUTION_PLAN.md |
| P05.3 | P04, P05.2 | TODO | 對照實驗 | — | See EXECUTION_PLAN.md |
| P06.1 | P02/P03; P05 for P06.3 | TODO | 資料來源、下載與授權 | — | See EXECUTION_PLAN.md |
| P06.2 | P02/P03; P05 for P06.3, P06.1 | TODO | Benchmark 資料分組 | — | See EXECUTION_PLAN.md |
| P06.3 | P02/P03; P05 for P06.3, P06.2 | TODO | 真實資料實驗 | — | See EXECUTION_PLAN.md |
| P07.1 | P04; P06 for real workloads | TODO | CPU implementations | — | See EXECUTION_PLAN.md |
| P07.2 | P04; P06 for real workloads, P07.1 | TODO | Profiling / Baseline benchmark | — | See EXECUTION_PLAN.md |
| P08.1 | P03/P04/P07.1 | TODO | 精確支援子集 | — | See EXECUTION_PLAN.md |
| P08.2 | P03/P04/P07.1, P08.1 | TODO | ABI v1（必須產生 golden vectors 與程式生成常數） | — | See EXECUTION_PLAN.md |
| P08.3 | P03/P04/P07.1, P08.2 | TODO | 架構與資源計算 | — | See EXECUTION_PLAN.md |
| P09.1 | P08 | TODO | 單 lane 核心 | — | See EXECUTION_PLAN.md |
| P09.2 | P08, P09.1 | TODO | 多 lane、共享 dispatcher 與結果合併 | — | See EXECUTION_PLAN.md |
| P09.3 | P08, P09.2 | TODO | 綜合前測試與維護性 | — | See EXECUTION_PLAN.md |
| P10.1 | P09 | TODO | Differential testing | — | See EXECUTION_PLAN.md |
| P10.2 | P09, P10.1 | TODO | Formal verification | — | See EXECUTION_PLAN.md |
| P10.3 | P09, P10.2 | TODO | 回歸自動化 | — | See EXECUTION_PLAN.md |
| P11.1 | P09/P10 | TODO | Tcl 非互動建置 | — | See EXECUTION_PLAN.md |
| P11.2 | P09/P10, P11.1 | TODO | Timing / resources | — | See EXECUTION_PLAN.md |
| P11.3 | P09/P10, P11.2 | TODO | Build automation | — | See EXECUTION_PLAN.md |
| P12.1 | P11 | TODO | 安全連線與板端環境 | — | See EXECUTION_PLAN.md |
| P12.2 | P11, P12.1 | TODO | Board runtime / DMA | — | See EXECUTION_PLAN.md |
| P12.3 | P11, P12.2 | TODO | Smoke tests | — | See EXECUTION_PLAN.md |
| P13.1 | P06/P07/P12 | TODO | Board correctness / stress | — | See EXECUTION_PLAN.md |
| P13.2 | P06/P07/P12, P13.1 | TODO | 公平 Benchmark | — | See EXECUTION_PLAN.md |
| P13.3 | P06/P07/P12, P13.2 | TODO | DSE 與資源/成本 | — | See EXECUTION_PLAN.md |
| P14.1 | P04/P05 | TODO | CLI 與錯誤設計 | — | See EXECUTION_PLAN.md |
| P14.2 | P04/P05, P14.1 | TODO | Local API / persistence | — | See EXECUTION_PLAN.md |
| P14.3 | P04/P05, P14.2 | TODO | Studio UI | — | See EXECUTION_PLAN.md |
| P14.4 | P04/P05, P14.3 | TODO | E2E test | — | See EXECUTION_PLAN.md |
| P15.1 | Relevant module gates | TODO | CI / Quality | — | See EXECUTION_PLAN.md |
| P15.2 | Relevant module gates, P15.1 | TODO | Security / Privacy / Licensing | — | See EXECUTION_PLAN.md |
| P15.3 | Relevant module gates, P15.2 | TODO | Reproducibility | — | See EXECUTION_PLAN.md |
| P16.1 | P00–P15 | TODO | Final audit | — | See EXECUTION_PLAN.md |
| P16.2 | P00–P15, P16.1 | TODO | 文檔與展示成果 | — | See EXECUTION_PLAN.md |
| P16.3 | P00–P15, P16.2 | TODO | 最終使用者報告 | — | See EXECUTION_PLAN.md |
