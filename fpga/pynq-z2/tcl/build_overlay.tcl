# Vivado 2022.2 batch overlay with the installed PYNQ-Z2 board preset.
if {[llength $argv] != 7} {error "expected source_dir out_dir P G KMAX clock_mhz build_id"}
lassign $argv root out p groups kmax clock_mhz build_id
set part xc7z020clg400-1
set board tul.com.tw:pynq-z2:part0:1.0
if {[llength [get_parts -quiet $part]] != 1} {error "part $part not installed"}
if {[llength [get_board_parts -quiet $board]] != 1} {error "PYNQ-Z2 board preset not installed"}

create_project logration $out -part $part
set_property board_part $board [current_project]
set source_dir [file join $root rtl]
set_property include_dirs $source_dir [get_filesets sources_1]
foreach source {
    core/state_bank.sv core/event_count_lane.sv core/policy_engine.sv
    stream/unpack.sv stream/pack.sv control/registers.sv top/logration_top.sv
} {add_files -norecurse [file join $source_dir $source]}
add_files -norecurse [file join $source_dir abi_defs.svh]
add_files -norecurse [file join $root fpga pynq-z2 tcl logration_module.v]
update_compile_order -fileset sources_1
create_bd_design overlay
set ps [create_bd_cell -type ip -vlnv xilinx.com:ip:processing_system7 ps]
apply_bd_automation -rule xilinx.com:bd_rule:processing_system7 -config {
    apply_board_preset 1 make_external {FIXED_IO, DDR} Master Disable Slave Disable
} $ps
set_property -dict [list CONFIG.PCW_USE_M_AXI_GP0 1 CONFIG.PCW_USE_S_AXI_HP0 1 \
    CONFIG.PCW_FPGA0_PERIPHERAL_FREQMHZ $clock_mhz] $ps
set dma [create_bd_cell -type ip -vlnv xilinx.com:ip:axi_dma dma]
set_property -dict {CONFIG.c_include_sg 0 CONFIG.c_sg_length_width 23
    CONFIG.c_m_axis_mm2s_tdata_width 64 CONFIG.c_s_axis_s2mm_tdata_width 64
    CONFIG.c_m_axi_mm2s_data_width 64 CONFIG.c_m_axi_s2mm_data_width 64} $dma
set engine [create_bd_cell -type module -reference logration_module engine]
set_property -dict [list CONFIG.P $p CONFIG.G $groups CONFIG.KMAX $kmax \
    CONFIG.BUILD_ID 0x$build_id] $engine
set ctl [create_bd_cell -type ip -vlnv xilinx.com:ip:axi_interconnect control]
set_property -dict {CONFIG.NUM_SI 1 CONFIG.NUM_MI 2} $ctl
set mem [create_bd_cell -type ip -vlnv xilinx.com:ip:axi_interconnect memory]
set_property -dict {CONFIG.NUM_SI 2 CONFIG.NUM_MI 1} $mem
set reset [create_bd_cell -type ip -vlnv xilinx.com:ip:proc_sys_reset reset]
set_property CONFIG.C_EXT_RESET_HIGH 0 $reset
set constant [create_bd_cell -type ip -vlnv xilinx.com:ip:xlconstant locked]
set_property CONFIG.CONST_VAL 1 $constant

foreach {master slave} {
    ps/M_AXI_GP0 control/S00_AXI
    control/M00_AXI dma/S_AXI_LITE
    control/M01_AXI engine/s_axi
    dma/M_AXI_MM2S memory/S00_AXI
    dma/M_AXI_S2MM memory/S01_AXI
    memory/M00_AXI ps/S_AXI_HP0
    dma/M_AXIS_MM2S engine/s_axis
    engine/m_axis dma/S_AXIS_S2MM
} {connect_bd_intf_net [get_bd_intf_pins $master] [get_bd_intf_pins $slave]}
set clock [get_bd_pins ps/FCLK_CLK0]
foreach endpoint {
    ps/M_AXI_GP0_ACLK ps/S_AXI_HP0_ACLK dma/s_axi_lite_aclk dma/m_axi_mm2s_aclk
    dma/m_axi_s2mm_aclk engine/aclk reset/slowest_sync_clk
    control/ACLK control/S00_ACLK control/M00_ACLK control/M01_ACLK
    memory/ACLK memory/S00_ACLK memory/S01_ACLK memory/M00_ACLK
} {connect_bd_net $clock [get_bd_pins $endpoint]}
connect_bd_net [get_bd_pins ps/FCLK_RESET0_N] [get_bd_pins reset/ext_reset_in]
connect_bd_net [get_bd_pins locked/dout] [get_bd_pins reset/dcm_locked]
set peripheral_reset [get_bd_pins reset/peripheral_aresetn]
foreach endpoint {dma/axi_resetn engine/aresetn control/S00_ARESETN control/M00_ARESETN
    control/M01_ARESETN memory/S00_ARESETN memory/S01_ARESETN memory/M00_ARESETN
} {connect_bd_net $peripheral_reset [get_bd_pins $endpoint]}
connect_bd_net [get_bd_pins reset/interconnect_aresetn] \
    [get_bd_pins control/ARESETN] [get_bd_pins memory/ARESETN]
assign_bd_address
validate_bd_design
save_bd_design
set bd [get_files overlay.bd]
generate_target all $bd
set wrapper [make_wrapper -files $bd -top]
add_files -norecurse $wrapper
set_property top overlay_wrapper [get_filesets sources_1]
update_compile_order -fileset sources_1

launch_runs impl_1 -to_step write_bitstream -jobs 4
wait_on_run impl_1
set implementation [get_runs impl_1]
if {[get_property PROGRESS $implementation] ne "100%" ||
    ![string match "*Complete*" [get_property STATUS $implementation]]} {error "implementation did not complete"}
open_run impl_1
report_utilization -hierarchical -file [file join $out utilization.rpt]
report_timing_summary -check_timing_verbose -report_unconstrained -file [file join $out timing.rpt]
report_drc -file [file join $out drc.rpt]
report_clock_utilization -file [file join $out clocks.rpt]
report_methodology -file [file join $out methodology.rpt]
report_power -file [file join $out power_estimate.rpt]
set setup [get_timing_paths -delay_type max -max_paths 1 -quiet]
set hold [get_timing_paths -delay_type min -max_paths 1 -quiet]
if {[llength $setup] != 1 || [llength $hold] != 1} {error "timing endpoints were not found"}
set timing [open [file join $out timing_summary.tsv] w]
puts $timing "setup_wns_ns\t[get_property SLACK $setup]"
puts $timing "hold_whs_ns\t[get_property SLACK $hold]"
close $timing
set bit [file join [get_property DIRECTORY $implementation] overlay_wrapper.bit]
set hwh_candidates [glob -nocomplain [file join $out logration.gen sources_1 bd overlay hw_handoff *.hwh]]
if {![file exists $bit] || [llength $hwh_candidates] != 1} {error "expected bitstream and a unique matching HWH"}
file copy $bit [file join $out logration.bit]
file copy [lindex $hwh_candidates 0] [file join $out logration.hwh]
if {[get_property SLACK $setup] < 0 || [get_property SLACK $hold] < 0} {error "negative implementation slack"}
