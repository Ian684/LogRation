"""Check Tcl command structure with stubbed Vivado commands."""

import tkinter
from pathlib import Path
vm=tkinter.Tcl()
vm.call("set", "argv", (str(Path.cwd()),"build/test",32,64,8,100,"123456789abcdef0"))
vm.eval("""
proc get_parts {args} {return part}
proc get_board_parts {args} {return board}
proc unknown {name args} {return [lindex $args end]}
proc set_property {property args} {
    if {$property eq "-dict"} {dict size [lindex $args 0]}
}
proc connect_bd_net {args} {
    foreach pin $args {
        if {![regexp {^[a-z_]+/[A-Za-z0-9_]+$} $pin]} {error "bad pin: $pin"}
    }
}
proc launch_runs {args} {error "__STUB_REACHED_IMPLEMENTATION__"}
""")
path=Path("fpga/pynq-z2/tcl/build_overlay.tcl")
try:
 vm.eval(path.read_text(encoding="utf-8"))
except tkinter.TclError as exc:
 if str(exc) != "__STUB_REACHED_IMPLEMENTATION__": raise
else:
 raise RuntimeError("expected stub to stop at implementation")
print("Tcl evaluated through block design setup with validated dictionary and pin arguments.")
