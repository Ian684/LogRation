# Repetition budget for the million-event 128-policy board cell

Accepted 2026-12-02, before collecting this cell's board timings.

P13.2 allows at least ten measured repetitions for a large workload with
an advance rationale. The million-event, 128-policy cell requires five
physical P32 passes per FPGA trial and exact per-lane comparisons for all
three single-threaded Cortex-A9 kernels. The project has one board and
runs different measurements serially to preserve timing isolation.

This cell uses three warmups and ten paired measured repetitions. The
100,000-event 128-policy cell and the exposed-width cells keep three
warmups and thirty paired repetitions. All cells retain their archived
input and output contract, deterministic execution-order seed and
paired bootstrap summary. The reported p95 and p99 for ten observations
describe the measured sample. The prepared-wire boundary includes
merging the five tile outputs. Kernel time sums the physical tile cycles
or CPU prepared kernel times.
