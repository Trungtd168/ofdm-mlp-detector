# Câu hỏi bảo vệ

### 1. Tại sao đầu vào và đầu ra đều có số 128?

Đầu vào là 64 cặp I/Q, mỗi thành phần dùng 16 bit. Đầu ra thô là 64 cặp bit QPSK. Hai con số biểu diễn hai đại lượng khác nhau.

### 2. Tại sao chỉ tính BER trên 112 bit?

8 pilot đã biết chiếm 16 bit. Còn 56 sóng mang dữ liệu, mỗi sóng mang chứa 2 bit.

### 3. MLP luôn tốt hơn LS không?

Chỉ có thể kết luận trên các điều kiện đã đo. Khi đổi phân bố kênh, SNR hoặc cách nội suy LS, cần đánh giá lại. Xem [giới hạn tái lập](reproduction.md).

### 4. Vì sao cần bộ tích lũy 48 bit?

Tích hai số signed 16 bit có thể cần 32 bit. Tổng nhiều tích và bias cần thêm bit để tránh tràn trước khi dịch và thu hẹp kết quả.

### 5. BER gần nhau có chứng minh hai mô hình cho cùng kết quả?

Không. Hai mô hình có thể sai ở các vị trí khác nhau. Đối chiếu từng bit và tổng trung gian giúp phát hiện lỗi thứ tự, thang số hoặc làm tròn.

### 6. Vì sao 576.360 chu kỳ?

Số tích là 128×600 + 600×304 + 8×(304×120 + 120×16) = 566.400. Có 600 + 304 + 8×(120 + 16) = 1.992 neuron. Mỗi neuron thêm 5 chu kỳ điều khiển và độ trễ đường dữ liệu. Thời gian này tính từ mẫu cuối.

### 7. Nếu XSim PASS, BER có bằng 0?

PASS nghĩa là mạch khớp mô hình fixed-point trên vector thử. BER so sánh với bit phát ban đầu, nên cả hai vẫn có thể cùng phát hiện sai.

### 8. Có thể tăng tốc bằng cách thêm DSP?

Có thể tính nhiều tích song song nếu ROM cấp đủ trọng số mỗi chu kỳ. Cần đánh giá lại cách chia bank, tài nguyên, độ trễ cộng và timing sau đi dây.

### 9. Đã chạy trên FPGA thật chưa?

Bằng chứng trong repo gồm mô phỏng và kết quả triển khai Vivado. Để xác nhận trên board cần gán chân, cấp clock, truyền vector và đo đầu ra thực tế.
