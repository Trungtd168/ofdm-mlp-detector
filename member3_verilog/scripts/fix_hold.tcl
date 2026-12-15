open_checkpoint routed.dcp
create_clock -name sys_clk -period 16.000 [get_ports clk]
set_input_delay -clock sys_clk 2.0 [get_ports {rst in_valid sample[*]}]
set_output_delay -clock sys_clk 2.0 [all_outputs]
phys_opt_design -aggressive_hold_fix
write_checkpoint -force fixed_62_5.dcp
report_route_status -file ../reports/fixed_route.rpt
report_timing_summary -delay_type min_max -file ../reports/fixed_timing.rpt
report_utilization -file ../reports/fixed_impl.rpt
