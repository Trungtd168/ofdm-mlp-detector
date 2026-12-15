create_clock -name sys_clk -period 10.000 [get_ports clk]
set_input_delay -clock sys_clk 2.0 [get_ports {rst in_valid sample[*]}]
set_output_delay -clock sys_clk 2.0 [all_outputs]
