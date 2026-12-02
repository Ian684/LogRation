# Vivado implementation results

The primary P32/G64/K8 PYNQ-Z2 overlay synthesized, placed and routed in
Vivado 2022.2 at 100 MHz. The routed design met setup and hold timing with
zero failing endpoints, zero unconstrained internal endpoints, zero clockless
register pins and no DRC errors or critical warnings. P16 and the P8 retry
also met these checks. See [the design matrix](../../fpga/pynq-z2/builds.csv).

The primary same-build files are under
`build/fpga/p32_g64_k8_100mhz-npcngcdv/`. Their digests and the reports'
digests are recorded in `build.json`.

| File | SHA-256 |
|---|---|
| `logration.bit` | `eb4a5fb145a822fcef357ed86a6cd895cfa608bd1dae8f34476e3ff57a815dd5` |
| `logration.hwh` | `b91f08dcee960e65b812f7db2388bb599752a690946602652b6f96933fb1c694` |

The direct Vivado executable failed to load `librdi_tcltasks.dll` before
device enumeration. The official batch launcher, invoked from Windows
PowerShell, supplied the vendor initialization and found the correct part.
Vivado 2022.2 rejected a SystemVerilog top for an IP Integrator module
reference. The Verilog boundary forwards the same ports and parameters to
the existing RTL. The first P8 attempt also hit an intermittent vendor
crossbar Tcl file lookup. The retry passed through the same production build
entry point. Both failures remain in the evidence inventory.

Block-design warnings include negative skew values from the installed
PYNQ-Z2 DDR preset, a read-only reset-polarity parameter and AXI metadata
propagation and ID-width warnings in generated vendor IP. The generated
reset IP uses active-low external reset. The DDR values retain the board
preset. Routed DRC contains vendor-IP warnings and advisories and the
methodology report flags vendor AXI converter FIFO resets. These reports
describe implementation. The physical P32 overlay reported a live 100.0 MHz
FCLK0. The physical smoke and stress receipts are recorded in the task ledger.

## Routed design comparison

| Physical profile | Requested clock (MHz) | LUTs | FFs | BRAM36 equivalent | DSP | WNS (ns) | WHS (ns) | Build command elapsed (s) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| P8/G64/K8 | 100 | 4,555 | 4,847 | 11 | 0 | 0.414 | 0.010 | 340.454 |
| P16/G64/K8 | 100 | 5,936 | 4,965 | 19 | 0 | 0.270 | 0.035 | 351.828 |
| P32/G64/K8 | 100 | 8,645 | 5,266 | 35 | 0 | 0.108 | 0.021 | 402.250 |

Resource counts come from the routed Vivado reports. Time covers the
registered Windows build command. The P8 elapsed value is from the successful
retry. Board timings for the 100,000-event active-lane experiment use the same
physical P32 overlay throughout. Power is `not_measured`.

All three physical overlays subsequently ran the same eight-policy
crossover input with batches of 1, 32 and 256 events. Each cell kept
30 paired samples after three warmups and checked all output masks.
The board returned 100.0 MHz for every overlay.

| Physical profile | 256-event kernel median (µs) | 256-event prepared-wire median (ms) | 256-event prepared-wire events/s |
|---|---:|---:|---:|
| P8/G64/K8 | 158.26 | 4.738 | 54,037 |
| P16/G64/K8 | 162.40 | 4.771 | 53,652 |
| P32/G64/K8 | 161.15 | 4.794 | 53,401 |

With 256 events the prepared-wire times span about 1.2% across the
three physical widths. The larger P32 bitstream occupies more BRAM
while this fixed eight-policy case uses the same number of active lanes.
The evidence IDs are `20261202T140843.768047Z-6f7547e49c30`,
`20261202T140856.268599Z-ae267c2a0d34`, and `20261202T140908.752365Z-5501b7d479be`.

## Group skew

A paired P32 comparison changed only the group assignment in a
100,000-event input. Every other input field, the policy width, window
and threshold were held fixed. The skewed case routes every second event
to group 63. Both cases used three warmups and 30 measured trials, and
all 200,000 verification outputs matched.

| Distribution | FPGA kernel median (ms) | FPGA prepared-wire median (ms) | FPGA prepared-wire events/s | Prepared-wire ARM/FPGA |
|---|---:|---:|---:|---:|
| Uniform | 10.876 | 510.533 | 195,874 | 0.629× |
| Skewed | 10.884 | 509.114 | 196,420 | 0.599× |

The two observed FPGA medians differed by less than 0.3% at both
boundaries. The ARM comparator also changed with group distribution.
The observations are descriptive. Evidence
`20261202T144855.298090Z-3e68822bece1` retains the raw CSV checksum and
per-cell uncertainty, and `20261202T141339.015365Z-f7bd99edcc9c`
verifies the input pairing.
