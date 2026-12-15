source ../scripts/demo.tcl
if {[llength [get_waves *]] != 16} {error "Wave count"}
puts [get_waves *]
save_wave_config demo.wcfg
