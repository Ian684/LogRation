# Fallback repetition budget for large canonical board runs

Accepted 2026-12-02 before collecting the 100,000-event synthetic
canonical-to-report timings.

The 100,000-event canonical synthetic case uses three warmups and ten
paired trials. A run that times out still remains in the evidence
inventory. The original job, event identity, policies, rule, output
contract, raw timing requirement and exact report comparisons remain.

The smaller 10,000-event OpenSSH experiment measured a 25.01-second
FPGA median for a single trial. The larger experiment has ten times as
many events and generates full witnesses, impact reports and byte
accounting for eight policies. The original board queue budget was
4,200 seconds for each experiment. The decision precedes execution of
the larger cell and uses the large-workload provision in P13.2. A
ten-sample p95 or p99 describes the sample only.

The first board run verified physical masks and reached the existing
120-second scalar replay timeout before observing a complete pair. The
retry raises the per-CPU-replay limit to 600 seconds and streams trial
progress and completed timing rows to separate board files. The frozen
input, trial count, comparison paths and timing boundary remain as
registered.

The 600-second run also timed out during the first scalar warmup after
the Z2 filled its 1,023 MiB of swap. The receipt verifies 100,000 exact
raw FPGA masks and contains zero timed pairs. The next retry uses the
rebuilt Cortex-A9 CLI, which serializes policy reports incrementally.
Both CLI paths produced the same per-mode report digests in an
independent Windows replay of the frozen workload. The physical
inputs, overlay and trial budget were kept unchanged.
