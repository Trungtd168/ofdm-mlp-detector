set part xc7a200tsbg484-1
set_param general.maxThreads 4
read_verilog ../rtl/mlp.v
read_xdc ../rtl/clock.xdc
synth_design -top mlp -part $part -flatten_hierarchy rebuilt
write_checkpoint -force synth.dcp
report_utilization -file ../reports/synth.rpt
source ../scripts/route.tcl
