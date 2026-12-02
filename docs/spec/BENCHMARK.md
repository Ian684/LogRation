# Benchmark registration (P01.2, P06, P07, P13)

Freeze per-source rules, candidate actions and the eligible dataset
manifests before opening confirmatory output. On time-based inputs,
use the earliest 60 percent of distinct timestamps for tuning and the
remaining 40 percent for confirmation, keeping timestamp ties together.
On multiple independent capture scenarios, hold out complete scenarios
and record the deterministic split. Source IDs and exact slice bounds
remain pending acquisition. Amendments require a dated ADR before
examining affected results.

P07 synthetic software cells cover 10k/100k/1M events and
1/8/16/32/64/128 policies. The P13 synthetic primary cells use
100k/1M events, G64, K8, W=1000 ms and 8/16/32/128 policies.
An additional real event_count case uses the first eligible held-out
capture by stable manifest ID with a nonempty baseline. Cases include
uniform and skewed group distributions. CPU/FPGA comparisons use the
same prepared inputs and exact output requirement. Record seed 242024
for workload and order generation and 132024 for bootstrap resampling.

Use monotonic times with three warmups and thirty measurements per
primary cell. Compare kernel, transfer-inclusive and end-to-end
boundaries separately as required in P13.2. Report median, nearest-rank
p95/p99, IQR and bootstrap interval, retaining every raw observation.
Separate development-host results from same-board Cortex-A9 comparisons.
Use paired resampling for paired runs. Keep small-batch crossover and
negative results. Report unmeasured quantities as null.
