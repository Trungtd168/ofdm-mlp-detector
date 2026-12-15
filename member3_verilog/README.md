# Bộ phát hiện OFDM–MLP bằng Verilog

Môn học VHDL, mã phần cứng Verilog-2001. Bản này chạy độc lập với thư mục member3_vhdl. Mốc dữ liệu Git af620c1. Mô hình Python và dữ liệu fixed-point do hai thành viên đầu cung cấp.

## Chạy lại

Mở PowerShell tại ofdm-mlp-detector. Các script dùng Python trong .venv với NumPy và Vivado 2025.2 tại D:\Xilinx\2025.2\Vivado\bin. Nếu cài chỗ khác, sửa đường dẫn trong run.ps1 và sim.ps1.

```powershell
.\member3_verilog\scripts\run.ps1 demo
.\member3_verilog\scripts\run.ps1 sim
.\member3_verilog\scripts\run.ps1 fpga
```

Chọn demo để ghi waveform một symbol, sim để chạy cả demo và 16 symbol, fpga để tổng hợp và đi dây. Chế độ all chạy cả ba. Mỗi lần chạy sẽ kiểm tra dữ liệu bàn giao và tạo lại tệp trong build từ member2_fixed_point. Thư mục build và reports được Git bỏ qua.

Để xem waveform sau khi chạy demo, mở Vivado Tcl Console tại member3_verilog/build và chạy `source ../scripts/demo.tcl`. Quan sát iv, ready và sample khi nạp, rồi dut/state, dut/layer, dut/neuron, dut/product và dut/acc. Khi ov lên cao, đọc data_bits.

## Giao diện và kiến trúc

- [rtl/mlp.v](rtl/mlp.v) chứa rom_bank, detector và top mlp. Reset rst đồng bộ mức cao hủy symbol hiện hành. Trên mỗi cạnh lên khi ready và in_valid cùng bằng 1, nạp một sample signed Q4.12. Nạp lần lượt I0, Q0 đến I63, Q63. Có thể ngắt in_valid giữa các mẫu.
- ROM đồng bộ trễ một chu kỳ. $readmemh đọc 18 bank trọng số 32.768 × 16 và một bank bias 2.048 × 32 từ thư mục build. RAM kích hoạt chia hai nửa, mỗi nửa 1.024 từ. Không cần tệp .vhd hay thư viện XPM.
- FSM đi qua LOAD, SEED, ISSUE, DRAIN và COMMIT. MAC nhân signed 16 × 16, cộng dồn 48 bit. Ba lớp ẩn dịch phải số học 15, 16, 15 bit, cộng bit làm tròn và giới hạn trong [0,32767]. Lớp cuối quyết định 1 khi tổng không âm.
- Sau mẫu cuối là 566.400 + 5 × 1.992 = 576.360 chu kỳ. out_valid bật một chu kỳ, ready trở lại mức cao. data_bits[0:111] giữ 14 bit cuối của mỗi nhóm 16 bit theo thứ tự nhánh 0 đến 7. Chỉ detector có cổng kiểm tra đủ 128 bit và bộ tích lũy.

## Kiểm chứng

[tb/test.v](tb/test.v) kiểm tra ROM, làm tròn, ReLU, bão hòa, reset giữa lúc nạp và lúc tính, ngắt luồng đầu vào, thời gian xử lý và độ rộng xung. XSim khớp 1.992 tổng trung gian của symbol 0, 2.048 bit đầy đủ và 1.792 bit dữ liệu trên 16 symbol. Xem reports/xsim1.log và reports/xsim16.log. Script báo lỗi nếu thiếu dòng PASS.

FPGA mục tiêu xc7a200tsbg484-1. Ràng buộc ban đầu 10 ns, trễ I/O 2 ns. Xem reports/impl.rpt, route.rpt và timing.rpt sau khi chạy fpga. Chưa gán chân cho board cụ thể.

## Tái lập từ gói ZIP

Giải nén giữ hai thư mục member2_fixed_point và member3_verilog cạnh nhau. Tại thư mục cha, nếu chưa có môi trường Python, chạy các lệnh sau trước khi chạy script PowerShell.

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install numpy
```

## Kết quả sau đi dây

Vivado 2025.2 báo 0 lỗi đi dây, 954 LUT, 664 thanh ghi, 291 BRAM và 1 DSP. Ở 100 MHz, WNS = −2,859 ns và WHS = −0,009 ns. Khi kiểm tra lại cùng bố trí ở 62,5 MHz, WNS = +3,141 ns và WHS = −0,009 ns. Đường hold vi phạm đi từ rst đến chân reset của thanh ghi bit 34. Giảm tần số không khắc phục được lỗi hold.

Để tối ưu hold riêng sau bước fpga, chạy từ thư mục cha của member3_verilog.

```powershell
Push-Location member3_verilog\build
& D:\Xilinx\2025.2\Vivado\bin\vivado.bat -mode batch -source ../scripts/fix_hold.tcl -log ../reports/fix_hold.log -nojournal
Pop-Location
```

Chế độ fpga và all đã bao gồm bước tối ưu trên. Kết quả cuối trong build/fixed_62_5.dcp đạt 62,5 MHz với WNS +3,141 ns, WHS +0,078 ns và 0 lỗi đi dây. Xem reports/fixed_timing.rpt, fixed_route.rpt và fixed_impl.rpt. Thiết kế dùng 955 LUT sau tối ưu. Thời gian tính sau mẫu cuối là 9,22176 ms ở 62,5 MHz.
