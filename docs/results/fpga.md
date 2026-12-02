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
describe implementation. DMA behavior and the clock on the physical board
still require the board measurements in P12/P13.
