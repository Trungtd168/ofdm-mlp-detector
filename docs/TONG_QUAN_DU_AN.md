# Từ tín hiệu OFDM đến 112 bit dữ liệu

Mục tiêu là khôi phục bit qua kênh có nhiễu. Nhóm so sánh MLP với bộ thu dùng ước lượng kênh bình phương tối thiểu (LS), sau đó chuyển riêng phép suy luận MLP lên FPGA. Môn học là VHDL, mã RTL trong repo viết bằng Verilog-2001.

## 1. Mô phỏng và huấn luyện

[Python](../project_ofdm/paper_data.py) mô phỏng kênh và thực hiện FFT. Mỗi symbol có 64 sóng mang, gồm 8 pilot. Sau FFT, mỗi số phức cho hai giá trị thực I và Q. Mạng nhận 128 giá trị xen kẽ. LS dùng pilot để ước lượng kênh và nội suy, còn MLP học cách quyết định bit từ tín hiệu thu.

Đọc [kiến trúc](../project_ofdm/paper_model.py) và [cấu hình bàn giao](../configs/paper_float_updates.json). Hai lớp chung 600 và 304 neuron cấp dữ liệu cho 8 nhánh, mỗi nhánh có 120 neuron ẩn và 16 đầu ra. Dùng results/paper_float_updates.npz khi chuyển sang fixed-point. Các thí nghiệm legacy đầu vào 256 giá trị thuộc kiến trúc khác.

## 2. Chuyển sang số nguyên

[Đặc tả](../member2_fixed_point/fixed_point_spec.md) quy định thang số, làm tròn và bão hòa. [Mô hình tham chiếu](../member2_fixed_point/fixed_model.py) tạo kết quả để đối chiếu RTL. Thành viên 2 bàn giao trọng số và bias trong rom/, đầu vào và đầu ra mong đợi trong vectors/ thuộc [member2_fixed_point](../member2_fixed_point/README.md).

## 3. Suy luận trong phần cứng

[RTL](../member3_verilog/rtl/mlp.v) nhận 128 mẫu Q4.12, dùng lại một bộ nhân cộng dồn qua các neuron. Mỗi nhánh bỏ 2 bit pilot và giữ 14 bit dữ liệu. [Testbench](../member3_verilog/tb/test.v) so sánh với kết quả Python. Xem [hướng dẫn Vivado](../member3_verilog/README.md) để chạy lại.
