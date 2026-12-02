# FPGA event-count architecture

```text
AXI4-Stream in (4 beats) -> unpack -> policy dispatcher -> bank per lane
      -> aggregate tag and mask -> pack -> AXI4-Stream out (2 beats)
AXI4-Lite -> lifecycle, profile, validity and transfer counters
```

The ABI is defined by fpga/pynq-z2/abi.json and the input/output wire
format from P08. Each job carries one rule, group mapping, W, K and a
policy bitset. Start-job checks configuration. Start-batch requires an
idle configured job and positive count. Each batch ends in TLAST, with
exactly one normal output record per accepted input. The 64-bit counters
are read once the batch is idle. A sticky error invalidates the job.
Malformed frames stop the input path and require clear/replay.

Lanes retain the latest K timestamps for each group. A ring write
followed by a synchronous read at the next pointer yields the oldest of
the K newest entries once the saturating count reaches K. This suffices
because the window is closed and timestamps are nondecreasing. K=1
bypasses a simultaneous read/write of the same slot. The dispatcher
launches one event at a time and carries its ID through the shared result.
Clear walks every group and invalidates metadata without resetting RAM
contents. The current top holds one input and one output record.

P32/G64/K8 requires 1,048,576 timestamp bits (128 KiB), before bank
granularity, metadata, stream storage and AXI infrastructure. The
64-bit input link at 100 MHz can carry at most 800 MB/s, or 25M complete
32-byte event inputs per second before stalls. This is a line-rate
calculation. Actual hardware throughput requires a bitstream and
same-board measurements.

Policy tiling repeats baseline lane 0 across tiles and merges it once.
Group partitions preserve per-group relative order. The host protocol
check independently exercised both partitions using exact outputs.
Projection, ordered correlation and rich witnesses require CPU work.

Run the baseline and three temporary engine mutations with
`python scripts/run_rtl.py --mutations`. Each mutation must reach the
engine testbench and produce a tag or mask mismatch against the oracle.
Compilation or simulator failures do not count as detection. The
directed inputs cover the inclusive time boundary, policy retention and
event ID preservation. Use `--syntax-only` to check the HDL separately.

`python scripts/run.py verify --tier formal` runs BMC and cover at depth
64 for the stream packer and the event engine. The engine harness fixes
two lanes, two groups, K=2 and W=7, and assumes nondecreasing accepted
timestamps from an 8-bit input domain. Its reference state holds a
single prior qualifying timestamp per lane and group. The result applies
to those bounds. `python scripts/run_formal.py --syntax-only` analyzes
the harness source with Vivado.

Run `python scripts/prepare_board_smoke.py --profile p32_g64_k8_100mhz`
to prepare 1,096 synthetic records and independently checked expected masks
in four batches. The receipt records each input and expected-output hash.
These host artifacts can be prepared before a physical board is available.
Board execution also requires the matched overlay, hardware handoff addresses,
DMA width, build identity and explicit permission to program the board.
