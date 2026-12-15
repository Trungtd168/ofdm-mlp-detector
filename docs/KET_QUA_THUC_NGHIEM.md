# Kết quả thực nghiệm

## Chất lượng thu

[BER theo SNR](../member2_fixed_point/reports/ber_comparison.csv) trên 50.000 symbol mỗi mức, tương ứng 5.600.000 bit dữ liệu. BER bằng số bit sai chia tổng bit dữ liệu. Các cột 1 triệu symbol trong CSV thuộc lần đo riêng.

| SNR (dB) | Float32 | Fixed16 | LS |
|---|---:|---:|---:|
| 5 | 0,154030 | 0,154031 | 0,174571 |
| 10 | 0,065837 | 0,065840 | 0,094120 |
| 15 | 0,028964 | 0,028971 | 0,061485 |
| 20 | 0,016376 | 0,016379 | 0,050598 |
| 25 | 0,012267 | 0,012269 | 0,047057 |

Chênh lệch BER lớn nhất giữa Fixed16 và Float32 là 0,00000714 tại 15 dB. Tại đó hai mô hình quyết định khác nhau 460 bit nhưng số lỗi chỉ tăng 40 vì một số quyết định đổi từ sai sang đúng.

## Kiểm chứng phần cứng

[Trích kết quả Vivado](../member3_verilog/evidence/summary.txt) ghi lại lần chạy XSim và triển khai trên xc7a200tsbg484-1. 16 symbol qua kiểm thử với 1.792 bit dữ liệu khớp mẫu fixed-point. Kết quả này kiểm tra tính nhất quán của RTL trên bộ vector đã chọn.

Ở 62,5 MHz, độ dư setup và hold lần lượt là +3,141 ns và +0,078 ns. Thiết kế dùng 955 LUT, 664 thanh ghi, 291/365 BRAM tile và 1 DSP. Bộ nhớ chiếm 79,73%. Sau mẫu cuối, 576.360 chu kỳ × 16 ns = 9,22176 ms. Đây là kết quả sau đi dây trong Vivado, chưa xác nhận trên board.
