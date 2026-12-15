# Kịch bản thuyết trình 8 phút

1. **Thành viên 1, 2 phút.** Đặt câu hỏi làm sao lấy lại 112 bit khi tín hiệu chịu nhiễu. Vẽ 64 sóng mang, chỉ ra 8 pilot và giải thích I/Q. So sánh LS và MLP ở 15 dB bằng [bảng BER](KET_QUA_THUC_NGHIEM.md). Kết thúc bằng sơ đồ mạng và tên checkpoint bàn giao.
2. **Thành viên 2, 2 phút.** Mở [sơ đồ datapath](../member2_fixed_point/reports/datapath_architecture.png). Minh họa 0,5 thành 2048 ở Q4.12. Giải thích tích lũy rộng, làm tròn và bão hòa. Dùng BER để đánh giá sai số lượng tử hóa. Giới thiệu ROM và vector chuẩn.
3. **Thành viên 3, 3 phút.** Theo một symbol qua LOAD, SEED, ISSUE, DRAIN, COMMIT. Khi ready và in_valid cùng cao thì mạch nhận mẫu. Chỉ ra out_valid trên waveform, đối chiếu 112 bit. Giải thích vì sao dùng một DSP tiết kiệm tài nguyên nhưng cần nhiều chu kỳ.
4. **Kết luận, 1 phút.** Tách ba kết quả gồm chất lượng thu, mức khớp RTL với Python và timing sau đi dây. Nêu giới hạn bộ nhớ và bước tiếp theo là kiểm thử trên board.

## Chuẩn bị demo

Từ gốc repo, làm theo [hướng dẫn](../member3_verilog/README.md) để cài NumPy và chỉnh đường dẫn Vivado. Chạy trước buổi trình bày.

~~~powershell
.\.venv\Scripts\python.exe member2_fixed_point/verify_handover.py
.\member3_verilog\scripts\run.ps1 sim
~~~

Nếu máy trình chiếu thiếu Vivado, mở [kết quả đã lưu](../member3_verilog/evidence/summary.txt) và giải thích điều kiện PASS trong [testbench](../member3_verilog/tb/test.v).
