# CPU benchmark

The development-host experiment used Windows AMD64 on an AMD Ryzen 7
7700, Rust 1.100.0 release profile, and one processing thread per
measurement. It used prepared synthetic event-count inputs with G64,
K8, a 1,000 ms window, and 10,000 and 100,000 input events. Each event
was assigned a deterministic match, group and retention mask. The
policy counts were 1, 8, 16 and 32.

Each cell includes 3 warmups, 30 measured repetitions and a rotated
backend execution order. Raw samples contain 720 measured durations
and byte-independent per-event checks against the scalar implementation.
The timing boundary is the function from prepared arrays to output
masks, including state/result allocation and excluding normalization,
policy-mask generation, DMA or impact generation.

At 100,000 events and 32 policies, the medians were 6.520 ms for scalar,
3.620 ms for shared and 1.689 ms for optimized. The scalar-to-optimized
median ratio was 3.861, with a descriptive paired bootstrap interval of
3.786–3.918. Each resample uses the run iteration as the paired unit,
2,000 draws with seed 132024 and nearest-rank percentile intervals.
Repeated calls share a development machine and workload, so the
interval describes this experiment, without modeling external hosts.

The full distribution, all variants and all workload cells are in
evidence `20261202T080857.809230Z-f5b3bb4f525d` (raw CSV) and
`20261202T082903.251567Z-96b5af990659` (summary). No observations were
excluded. The summary includes p50/p95/p99, IQR and events/s. At n=30,
p99 is descriptive.

The extended synthetic matrix measured all 18 combinations of 10k, 100k
and 1M events with 1, 8, 16, 32, 64 and 128 policies. It includes
1,620 durations, with 30 repetitions per variant and cell. All variants
timed the same tile passes and merged masks after each pass. Input
preparation time was measured separately. At 1M events and 128 policies,
the medians were 299.871 ms scalar, 157.746 ms shared and 84.509 ms
optimized. The scalar-to-optimized ratio was 3.548 with an interval of
3.529–3.574. The 128-policy condition uses five tiles. See
`20261202T084548.030766Z-18cbd1d453e2` (raw CSV) and
`20261202T084653.448041Z-e00e9780f9a6` (summary).

The full CLI replay experiment used two authored Windows JSONL
corpora (10,000 and 100,000 events), 64 groups and three policies. Each
size and backend used one warmup and three measured runs, alternating
execution order. Across both backends and all repetitions per size,
the normalized alert stream hashes matched. These are stage medians
in milliseconds. The CLI wall clock includes configuration and the
three stages shown. The process wall clock also includes startup and exit.

| Events | CPU path | Read and normalize | Evaluate | Aggregate and export | CLI wall | Process wall |
|---:|---|---:|---:|---:|---:|---:|
| 10,000 | Scalar | 28.097 | 23.038 | 81.206 | 133.008 | 165.294 |
| 10,000 | Mixed shared/scalar | 26.875 | 21.826 | 76.760 | 125.740 | 161.645 |
| 100,000 | Scalar | 277.754 | 246.170 | 1,134.320 | 1,657.312 | 2,057.558 |
| 100,000 | Mixed shared/scalar | 279.801 | 244.842 | 1,136.143 | 1,656.542 | 2,079.825 |

Aggregation and export took the most time in these cases. Raw samples
and hashes are in `20261202T090451.027770Z-72a99c403bc4`. The following
sections cover public workloads and the measured board comparisons.
Device power was not measured.

Recompute this report's summaries:

```powershell
python scripts/summarize_cpu.py evidence/runs/20261202T080857.809230Z-f5b3bb4f525d/stdout.log
python scripts/summarize_cpu.py evidence/runs/20261202T084548.030766Z-18cbd1d453e2/stdout.log
python scripts/profile_replay_pipeline.py
```

The public CPU command now replays the frozen OpenSSH splits with nine
policies on two 10,000-event datasets. The measured debug-build CLI
wall times were 1.565 s for tuning and 1.319 s for held-out. The run
records stage times and input hashes. These are single profiles of
normalized input and are kept separate from release-mode kernel
measurements and board comparisons. Evidence
`20261202T112821.227417Z-5983e01347d0`.

## Frozen public-data release profile

`python scripts/verify_openssh_background.py --profile-release` replays the
registered OpenSSH samples on the local Windows x86-64 host. One warmup and
five timed runs per split and CPU path, with path order alternating. The
mixed path uses sharing when the policy allows it and scalar evaluation when
field projection requires it. The complete alert stream, including witness
IDs, agreed across both paths in every repetition. The profile times cover
input reading through report writing. Process times are retained separately.

| Split (10,000 events each) | CPU path | Median wall time (ms) | Maximum (ms) |
|---|---|---:|---:|
| Tuning | Scalar | 172.863 | 187.637 |
| Tuning | Mixed | 173.824 | 313.322 |
| Held out | Scalar | 140.755 | 143.099 |
| Held out | Mixed | 130.965 | 145.073 |

Five samples per cell support descriptive timings. The sample maximum is
shown instead of interpreting a tail percentile. Raw timings and input hashes
are in `20261202T113944.231948Z-2904f27be30e`. Same-board results appear below.

## Same-board OpenSSH held-out benchmark

The physical PYNQ-Z2 compared all 10,000 frozen held-out prepared events
under the same nine active policies. The ARM kernels checked every
output against the reference. The routed P32/G64/K8 overlay ran at
100.0 MHz and its returned masks independently matched every event.
The baseline rule triggered 1,851 times. Inputs and the original
normalization, rule and policy hashes match the frozen P06 registration.

The board ran three warmups and 30 measured paired trials using order
seed 242024. The Cortex-A9 used one thread. Its fastest median path was
the optimized Rust kernel. FPGA kernel time comes from cumulative
batch-active engine cycles and contains RTL stalls. The prepared-wire
path includes job setup, buffers, packing, DMA and validation on FPGA,
and decoding, replay and output encoding on ARM. Both exclude disk and
overlay startup. The FPGA input is validated once before its timed
trials. The ARM wire path decodes and prepares input on every trial.
ARM process startup is outside its timed regions. The held-out window
contains one distinct group key.

| Boundary | ARM median (ms) | FPGA median (ms) | ARM/FPGA | Paired bootstrap 95% interval |
|---|---:|---:|---:|---:|
| Kernel | 3.037 | 2.260 | 1.344× | [1.339, 1.349] |
| Prepared wire | 17.505 | 67.340 | 0.260× | [0.259, 0.262] |

Sampling pairs by trial with seed 132024 and 2,000 draws estimates the
ratio of medians for the selected ARM comparator. The raw JSON receipt
at `build/z2-openssh-benchmark-receipt.json` contains the original CSV.
Evidence `20261202T131637.571977Z-8e7e8b7fc65e` includes p95, p99, IQR,
throughput, paired intervals and raw hashes. Full E2E, temperature,
power and cold overlay timing were unmeasured in this experiment.

## Same-board 100,000-event synthetic benchmark

The uniform, seed-242024 workload used G64/K8, W=1,000 ms and three
policy widths. All three used the physical P32 overlay at 100.0 MHz.
Three warmups preceded 30 paired trials per cell. Every measured job
checked the exact mask output and all 300,000 outputs from the separate
physical verification jobs matched back on Windows
(`20261202T132334.862260Z-653088a0853a`).
The optimized Rust kernel was fastest at both boundaries in all cells.

| Active policies | Kernel ARM/FPGA | Prepared-wire ARM/FPGA |
|---:|---:|---:|
| 8 | 5.552× [5.523, 5.570] | 0.436× [0.433, 0.437] |
| 16 | 9.363× [9.343, 9.399] | 0.483× [0.480, 0.484] |
| 32 | 17.350× [17.318, 17.409] | 0.630× [0.626, 0.632] |

Brackets give paired bootstrap 95% intervals for ratios of medians.
The raw receipt `build/z2-synthetic-100k-receipt.json` holds all 720 samples.
Summary statistics and hashes are in `20261202T132206.445442Z-ab1052036836`.
These results cover prepared inputs and do not establish full pipeline
acceleration. The three active lane counts do not represent different
physical bitstreams.

![Ratios of median ARM to FPGA time for the frozen public and synthetic cases](board-timings.png)

The Windows project runner checks both a paired receipt and its raw FPGA
mask buffers before reporting timing statistics.

```powershell
python scripts/run.py benchmark --suite synthetic --backend fpga --board-bundle build/deliverables/LogRation-P32-synthetic-100k-board.zip --board-receipt build/z2-synthetic-100k-receipt.json
```

## Same-board 1,000,000-event synthetic benchmark

The million-event suite repeated the registered 8/16/32 active-width
comparisons on the physical P32 overlay. Each cell has three warmups and
thirty paired trials. All 3,000,000 physical verification outputs matched
the independent cohort-specific references. The optimized Cortex-A9 path
was fastest at both boundaries in every cell.

| Active policies | Kernel ARM/FPGA | Prepared-wire ARM/FPGA |
|---:|---:|---:|
| 8 | 5.578× [5.571, 5.601] | 0.527× [0.526, 0.528] |
| 16 | 9.472× [9.442, 9.513] | 0.561× [0.559, 0.564] |
| 32 | 17.627× [17.586, 17.765] | 0.713× [0.708, 0.720] |

Evidence `20261202T140728.230704Z-293fd3a0fc57` records the checksum of
`build/z2-synthetic-1m-receipt.json`, the 720 raw timing samples, three
million verified event records and all summary statistics.

The FPGA intervals nest within each trial. At one million events and 32
active policies the median prepared-wire time was 5,099.72 ms. The paired
outside-batch difference had a median of 4,992.74 ms and the batch-active
interval represented 2.10% of prepared-wire time. The difference includes
Python control, buffer handling, packing and output decoding. This
measurement does not resolve the individual costs of those stages.
See `20261202T141934.949292Z-3570118f4622`.

## Same-board OpenSSH canonical input to report

The same nine-policy held-out OpenSSH case was run from canonical event
records on the PYNQ-Z2 after three warmups, with 30 paired measured
trials. The FPGA path performed JSON parsing, sorting, group mapping,
predicates, policy masks, DMA and reconstruction of exact alert keys,
witnesses, retained bytes and changes from baseline. The ARM comparators
ran the release Rust CLI with its mixed and scalar paths. Every full
report matched under a common comparison format. The measurement
excludes overlay load. Cold overlay load was measured independently.
The CPU CLI process and its regular report export are inside the timed
region. Converting its report to the common comparison format is outside
the timed region.

| Workload | Fastest ARM median | FPGA median | ARM/FPGA | Paired bootstrap 95% interval |
|---|---:|---:|---:|---:|
| OpenSSH held-out, 10,000 events | 4.700 s | 25.007 s | 0.188× | [0.187, 0.190] |

The FPGA path took about 5.32 times as long on this complete workflow.
The complete report hash matched in all 90 samples and all 10,000
initial raw FPGA outputs matched. Evidence `20261202T143121.344819Z-85de55e77331`
checks `build/z2-followup-openssh-e2e-receipt.json` and its original
CSV. This measured cell does not reach the 1.5× research target.

## Exact optimization on the same board

The held-out OpenSSH case evaluated the same eight fixed policy
combinations using the native Rust optimizer and FPGA event-count
replay with host-side policy costing and Pareto selection. The shared
optimum used action mask 3, retained all 1,851 baseline alerts and
introduced zero new alerts at 666,741 hot bytes. The physical masks and
the complete Pareto report hash matched the prior reference.

The ARM median was 2.890 s and the FPGA-assisted median was 21.038 s
after three warmups and 30 paired trials. The ARM/FPGA ratio was 0.137×
with paired bootstrap interval [0.137, 0.138]. This search did not
benefit from FPGA offload. Evidence `20261202T144442.908414Z-171f6466ba3c`
includes 60 raw timing samples, and
`20261202T144442.520184Z-169e70348d75` verifies the 10,000 raw physical
mask records. The original receipt is
`build/z2-followup-optimizer-receipt.json`.

## Same-board 128-policy tiled benchmark

The 100,000-event case used five P32 tile passes. Baseline lane zero
appeared in each pass and was merged once. All 500,000 physical output
records matched their references, and the final 128-bit masks matched
at each of the 100,000 logical events. The optimized single-threaded
Cortex-A9 comparator used the same prepared tiles. Prepared-wire time
includes merging in both arms. After three warmups there were 30
paired trials.

| Logical events | Boundary | ARM median | FPGA median | ARM/FPGA | Paired bootstrap 95% interval |
|---:|---|---:|---:|---:|---:|
| 100,000 | Kernel | 791.361 ms | 54.302 ms | 14.573× | [14.540, 14.609] |
| 100,000 | Prepared wire | 1,458.795 ms | 2,835.473 ms | 0.514× | [0.514, 0.516] |

The original CSV and compressed raw FPGA output are in
`build/z2-followup-wide-100k-receipt.json`. Evidence
`20261202T150238.555517Z-db35022d4c18` verifies the 240 timing samples
and the merged output hash. This is a prepared-input comparison.

The 1,000,000-event wide case used the same five tile passes and passed
all 5,000,000 physical comparisons. The merged result contained
1,000,000 exact 128-policy masks. The registered large-cell budget was
three warmups and ten paired trials.

| Logical events | Boundary | ARM median | FPGA median | ARM/FPGA | Paired bootstrap 95% interval |
|---:|---|---:|---:|---:|---:|
| 1,000,000 | Kernel | 7.974 s | 0.538 s | 14.833× | [14.810, 14.871] |
| 1,000,000 | Prepared wire | 16.615 s | 28.146 s | 0.590× | [0.587, 0.593] |

Evidence `20261202T161202.833641Z-53651e861565` covers the 80 raw timing
samples and exact merged-mask verification. The original receipt is
`build/z2-followup-wide-1m-receipt.json`. The sample p95 and p99 are
descriptive for this ten-trial case.

## Synthetic canonical input to report

The final case ran the frozen 100,000-event uniform input with eight
policies on the same PYNQ-Z2. It measured the single-threaded Cortex-A9
scalar and mixed paths and the P32 physical FPGA path with eight active
lanes. All paths produced the full report with alert keys, witnesses,
per-policy impact and costs. Windows also checked the 100,000 physical
mask records byte for byte. Three warmups preceded ten paired trials.

| Path | Median | P95 | Median events/s |
|---|---:|---:|---:|
| Cortex-A9 scalar | 94.767 s | 96.983 s | 1,055.2 |
| Cortex-A9 mixed | 93.855 s | 99.601 s | 1,065.5 |
| P32 FPGA pipeline | 187.477 s | 188.925 s | 533.4 |

The fastest ARM median divided by the FPGA median was 0.501×
[0.499, 0.506] with a paired bootstrap interval. This workload and the
previous OpenSSH workload both fell below the 1.5× full-pipeline
engineering target. The P95 is descriptive for ten samples. The
timed boundary ends at report creation and excludes transmission to
the host and the post-run verifier. The board used the streamed CPU
report build for this case after two warmup timeouts with the previous
CLI. The archived OpenSSH timings retain their original CPU build.
The Windows output parity check for the streaming change is recorded
in `20261202T163403.732513Z-7a6d53ed46a9`.

The final evidence `20261202T183238.721088Z-021f022d4bcb` hashes the 30
raw timing rows, the exact report and the physical receipt
`build/z2-followup-synthetic-e2e-10-streamed-receipt.json`. The frozen
bundle is `build/deliverables/LogRation-P32-synthetic-canonical-10-streamed.zip`.
The two failed trials started no measured pairs, and their receipts
remain in the evidence inventory
(`20261202T161737.634334Z-e6f0564a8ba5`, `20261202T163809.656026Z-c24d8307f55f`).

```powershell
python scripts/run.py benchmark --suite synthetic --backend fpga --end-to-end `
  --board-bundle build/deliverables/LogRation-P32-synthetic-canonical-10-streamed.zip `
  --board-receipt build/z2-followup-synthetic-e2e-10-streamed-receipt.json
```
