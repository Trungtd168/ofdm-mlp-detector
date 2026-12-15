open_wave_database demo.wdb
create_wave_config
set top /test
foreach s {clk rst iv ready sample dut/idx dut/state dut/layer dut/neuron dut/wa dut/weight dut/product dut/acc ov bits data_bits} {
  add_wave ${top}/$s
}
