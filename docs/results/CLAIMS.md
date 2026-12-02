# Evidence ledger

| ID | Statement | Scope | Evidence | Status |
|---|---|---|---|---|
| C01 | Rust and the independent Python parser produced equal normalized records and deterministic output | 40 authored Windows/LANL records and three LANL documentation rows | `20261202T075346.715837Z-3ed4e87ee2f2` | PASS |
| C02 | Scalar and shared Rust replay matched the Python reference per key and witness | 200 fixed seeds and one manually calculated fixture; canonical native rule subset | `20261202T080200.363128Z-018e11f76ed7` | PASS |
| C03 | Exact Pareto and witness output agreed with independent enumeration | 50 synthetic search instances and 20 synthetic bounded witness cases | `20261202T080452.794721Z-4129f90a79b8` | PASS |
| C04 | Rust and Python agreed on binary input/output records and partition merges | 1,607 records, 32 seeded cases and eight negative cases. CPU reference and ABI, with no RTL comparison | `20261202T080714.291706Z-a5a0c77e917a` | PASS |
| C05 | Optimized prepared event-count CPU path reduced median kernel time on one tested workload | Windows x86-64, 100k synthetic events, 32 policies, one thread, G64/K8 | `20261202T080857.809230Z-f5b3bb4f525d`, `20261202T082903.251567Z-96b5af990659` | PASS |
| C06 | Local API routes produced a durable run, alert diff and independently reproducible witness | Requests in-process through Axum; actual CLI child, test fixture | `20261202T082731.330466Z-e0182da0fbb9` | PASS |
| C07 | Representative public experiment on two independent sources | LANL documentation preview and tiny Splunk capture are available. Representative held-out data pending | `20261202T082449.853106Z-a5445dfc2edc` | BLOCKED |
| C08 | RTL exactness, implemented overlay timing and board speedup | Distinct G09/G10/G11/G12/G13 checks | REQUIREMENTS_TRACEABILITY.md | NOT_RUN |
| C09 | Three CPU implementations matched per-event masks and completed 1,620 timed repeats | Windows, synthetic prepared input and tile merge, 3 sizes × 6 policy counts, one thread | `20261202T084548.030766Z-18cbd1d453e2`, `20261202T084653.448041Z-e00e9780f9a6` | PASS |
| C10 | Scalar and mixed CPU paths returned identical normalized alert streams in the full CLI profile | Windows host, 10k and 100k synthetic events, 3 policies, 3 timed runs per size and path | `20261202T090451.027770Z-72a99c403bc4` | PASS |
| C11 | An imported dataset survived API restart and reproduced loss and witness provenance | In-process Axum with actual CLI replay and bounded input validation | `20261202T090753.560713Z-26249df06543` | PASS |
| C12 | Exact optimization and distinct loss witnesses agreed with the independent oracle on a public capture | Six selected Windows Security events and eight optimizer candidates. The best plan retained all four alerts at 6,037 out of 6,220 baseline hot bytes. | `20261202T110525.173080Z-76d84124dcb7` | PASS |
