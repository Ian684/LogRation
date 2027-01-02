# Changelog

## 0.1.0 local engineering preview

- Added versioned IR, hashed normalization and quarantine diagnostics.
- Added restricted Sigma compilation, native correlation, CPU replay,
  policy impact, Pareto search and independently checked witnesses.
- Added an offline Studio and local HTTP API.
- Added the alert timeline, measured CPU replay timings, exact witness
  event fields and JSON, CSV and Markdown exports.
- Verified frozen Splunk and Loghub OpenSSH replays and loss witnesses.
- Added the byte-level FPGA ABI and prepared CPU kernels. Verilator
  passed four profiles, four AXI batch lengths and three mutation cases.
  Bounded formal verification passed for the engine and stream packer.
- Routed P8, P16 and P32 at 100 MHz and verified physical golden, held-out and
  million-event stress results on PYNQ-Z2. Added archived FPGA timing and
  routed resource results to Studio.
- Added PYNQ-ZU board support and a routed P32/G64/K8 overlay. On 2027-01-02,
  both PYNQ-Z2 and PYNQ-ZU loaded P32 overlays through Jupyter and matched the
  independent one-event golden output.
- Streamed per-policy impact reports to reduce memory use in large replays.
  The Windows preview builds its executable and Studio assets from the
  committed source before packing the archive.

See [the engineering preview report](docs/results/FINAL_REPORT.md) for
the Windows archive, checksum, reproduction evidence and release state.
