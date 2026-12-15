# Re-evaluate exactly the routed paths. Do not overwrite the 100 MHz DCP.
open_checkpoint routed.dcp
create_clock -name sys_clk -period 16.000 [get_ports clk]
set_input_delay -clock sys_clk 2.0 [get_ports {rst in_valid sample[*]}]
set_output_delay -clock sys_clk 2.0 [all_outputs]
report_timing_summary -delay_type min_max -file ../reports/timing_62_5.rpt
