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

Public workload, 1M-event/64–128-policy cells, full pipeline stage
profiling and ARM comparison are outside the measured evidence. P13
board stress, hardware cycles, device resources, timing, throughput
and power are unmeasured. No FPGA speed claim is made.

Recompute this report's summaries:

```powershell
python scripts/summarize_cpu.py evidence/runs/20261202T080857.809230Z-f5b3bb4f525d/stdout.log
```
