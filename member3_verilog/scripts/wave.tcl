set top [current_scope]
foreach s {clk rst iv sample ready ov bits data_bits dut/state dut/layer dut/neuron dut/idx dut/wa dut/weight dut/product dut/acc dut/pipe} {
    log_wave ${top}/$s
}
run all
quit
