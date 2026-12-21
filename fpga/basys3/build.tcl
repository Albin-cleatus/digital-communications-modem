# From repository root: vivado -mode batch -source fpga/basys3/build.tcl
set out build/basys3
file mkdir $out
file delete -force $out/basys3_fec.bit
set rom fpga/vectors/fec1024.mem
if {![file isfile $rom]} { error "Missing golden FEC vectors" }
set f [open $rom r]
set words [split [string trim [read $f]] "\n"]
close $f
if {[llength $words] != 1024} { error "Expected 1024 FEC words" }
foreach word $words {
    if {![regexp {^[0-7]$} [string trim $word]]} { error "Bad 3-bit FEC word" }
}
if {[string trim [lindex $words 0]] ne "7"} { error "Missing first impulse sentinel" }
set_msg_config -id {Synth 8-4445} -new_severity ERROR
read_verilog {rtl/conv_encoder_k7.v fpga/basys3/fec_bist.v fpga/basys3/basys3_fec_top.v}
read_mem $rom
read_xdc fpga/basys3/basys3.xdc
synth_design -top basys3_fec_top -part xc7a35tcpg236-1
opt_design
place_design
route_design
report_utilization -file $out/utilization.rpt
report_timing_summary -file $out/timing.rpt
report_drc -file $out/drc.rpt
foreach type {max min} {
    set paths [get_timing_paths -max_paths 1 -delay_type $type]
    if {[llength $paths] == 0} { error "Missing $type timing paths" }
    set slack [get_property SLACK [lindex $paths 0]]
    puts "Worst $type-delay slack: $slack ns"
    if {$slack < 0} { error "Timing failed; no bitstream written" }
}
write_bitstream -force $out/basys3_fec.bit
