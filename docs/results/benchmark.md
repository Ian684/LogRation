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
and hashes are in `20261202T090451.027770Z-72a99c403bc4`. Representative
public workloads, ARM performance, board stress, hardware cycles,
device resources, physical timing, throughput and power remain unmeasured.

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
are in `20261202T113944.231948Z-2904f27be30e`. Physical ARM and FPGA timings
remain unavailable.
