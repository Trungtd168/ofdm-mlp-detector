# Apply the final interface constraints to the synthesized design as well.
set_input_delay -clock sys_clk 2.0 [get_ports {rst in_valid sample[*]}]
set_output_delay -clock sys_clk 2.0 [all_outputs]
report_timing_summary -file ../reports/pre_route.rpt
opt_design
place_design
route_design
write_checkpoint -force routed.dcp
report_route_status -file ../reports/route.rpt
report_utilization -file ../reports/impl.rpt
report_timing_summary -delay_type min_max -file ../reports/timing.rpt


# Keep the original 100 MHz checkpoint and evaluate the same layout at 62.5 MHz.
create_clock -name sys_clk -period 16.000 [get_ports clk]
set_input_delay -clock sys_clk 2.0 [get_ports {rst in_valid sample[*]}]
set_output_delay -clock sys_clk 2.0 [all_outputs]
report_timing_summary -delay_type min_max -file ../reports/timing_62_5.rpt
