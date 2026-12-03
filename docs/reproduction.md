# Thử tái lập Hình 6: A Real-Time Deep Learning OFDM Receiver

Nguồn: Stefan Brennsteiner, Tughrul Arslan, John Thompson và Andrew McCormick, *A Real-Time Deep Learning OFDM Receiver*, DOI [10.1145/3494049](https://doi.org/10.1145/3494049). Đối chiếu bản PDF tác giả cung cấp qua Edinburgh Research Explorer: Hình 2 ở trang PDF 9; Bảng 2 và Hình 6 ở trang PDF 16; lịch QAT/pruning ở trang PDF 17.

## Kết luận và phạm vi

**Chưa tái lập được kết quả Hình 6a và xu hướng pruning Hình 6b.** Đã triển khai và đo một thử nghiệm theo kiến trúc/khung tín hiệu của bài, kèm phân tích sai khác bên dưới. Không dùng các đường BER tự đo thay cho dữ liệu gốc của tác giả. Đường tham chiếu Proposed NN được đọc xấp xỉ từ ảnh Hình 6a; không có CSV gốc để xác nhận từng điểm.

Mục tiêu là phần phát hiện bit và các phép nén mô hình trong Hình 6. Chưa tái lập FPGA, Huffman, throughput, timing hoặc tài nguyên phần cứng của các phần khác trong bài. Các đường [49], MMSE [49] và Same Structure as [49] trong Hình 6a không có checkpoint/mã đánh giá đi kèm để đo lại trực tiếp; biểu đồ thử nghiệm không giả tạo chúng thành đường đo mới.

## Những phần đã triển khai theo bài

| Nội dung | Bài báo / cách triển khai |
| --- | --- |
| OFDM | 64 bin, CP 16, QPSK; 8 pilot cố định nằm xen trong symbol dữ liệu. |
| Đầu vào | 128 số sau FFT, xen kẽ real/imag của từng bin, theo phương trình (7)–(8). Không thêm block pilot riêng như các thử nghiệm cũ. |
| Kiến trúc | Hai lớp chung 128→600→304, tám nhánh 304→120→16, đúng Hình 2. |
| Quy mô | 566.400 trọng số; 568.392 tham số kể cả bias. Con số 566.400 trong Bảng 2 khớp số trọng số, không phải số neuron thực. |
| Loss | Sigmoid đầu ra, MSE riêng từng nhánh rồi cộng tám loss theo (10)–(12). |
| Kênh | Đủ 3 triệu đáp ứng từ file 1–300 và 1 triệu test từ file 301–400 trong H_dataset của repo [haoyye/OFDM_DNN](https://github.com/haoyye/OFDM_DNN), commit 423775dd6e57f52ad4bc9511b60b60f99a24fdac. |
| SNR train | Chọn ngẫu nhiên mức dB nguyên từ 5 đến 25 cho từng frame. |
| SNR test | 5, 10, 15, 20, 25 dB; một triệu kênh test tại mỗi điểm. |
| Nén | QAT BW4/BW6/BW8, activation 16 bit; BW6/BW8 kết hợp pruning 12,5%, 25%, 50%. |
| Lịch | Bắt đầu QAT sau epoch 500, pruning từ 750, tổng 2.000 epoch. |

Một nhánh bao phủ tám bin liền nhau, do đó có 16 đầu ra gồm cả bit pilot trong nhóm đó. `ber` chỉ tính 112 bit dữ liệu; `ber_all` tính cả 128 đầu ra. Báo cáo cả hai để tránh đạt BER thấp giả tạo bằng cách tính thêm các bit pilot đã biết.

## Các lựa chọn chưa xác định được từ bài

Những lựa chọn dưới đây được ghi công khai trong JSON, không được coi là thông số đã xác nhận của tác giả:

- Bài không nêu batch size và số bước cập nhật/epoch. Ở đây `epochs` là số vòng train với số batch định trước, **không phải 2.000 lượt quét toàn bộ 3 triệu mẫu**. Bản chính dùng 8 batch × 256 frame/vòng: 16.000 cập nhật và 4.096.000 frame ở 2.000 vòng. Biến thể kiểm tra ngân sách dùng 32 batch/vòng: 64.000 cập nhật, 16.384.000 frame. Cùng giá trị epoch không chứng minh cùng lượng huấn luyện với tác giả.
- Không có optimizer, learning rate, lịch giảm learning rate, khởi tạo và seed đầy đủ của Brennsteiner. Bản thử dùng RMSProp lr 0,001, Xavier uniform, bias 0, giảm lr tại epoch 1.000 và 1.500. Đây là lựa chọn triển khai, không phải trích nguyên thông số tác giả.
- Bài không công bố chính xác các pilot cố định, seed tạo kênh và công thức quy đổi SNR thành công suất AWGN trong mã huấn luyện. Bản thử dùng QPSK nhánh ±1/√2, IFFT/FFT unitary; noise lấy theo công suất 64 mẫu hữu ích trước nhiễu.
- Bảng 2 gọi tỷ lệ pilot/data là 1/8; ở đây hiểu theo mật độ pilot 8/64 bin. Tập mức SNR train được chọn là 21 giá trị dB nguyên; bài nói tập rời rạc 5–25 dB nhưng không nêu rõ bước giữa các mức.
- QAT hiện là fake quantization với STE: trọng số symmetric theo từng ma trận lớp/nhánh, activation uniform theo EMA; bias giữ float. Chưa phải mô hình số nguyên tái tạo chính xác bộ tích lũy, bias 18 bit hoặc bảng dịch của phần cứng tác giả. Cách xác định range của mã TensorFlow gốc không có để đối chiếu.
- Mask pruning chọn trọng số nhỏ nhất theo độ lớn từng tensor; sparsity tăng cubic từ epoch 750 đến 1.250, cập nhật mỗi 25 epoch. Bài nêu mốc bắt đầu và ý tưởng tăng dần nhưng không cung cấp đủ tham số lịch mask. Các nhánh trong tensor được xếp hạng chung, có thể khác cách áp dụng từng layer của framework gốc.
- Validation dùng frame mới, bit/nhiễu mới trên bank train; một triệu kênh test hoàn toàn tách theo file. Đây không phải validation độc lập theo kênh. Checkpoint chỉ chọn theo validation, không chọn bằng test.

## Kết quả đo

Các bảng sau được tạo trực tiếp từ 11 file kết quả NPZ. Mỗi giá trị BER được tính từ số lỗi đếm được, không suy ra từ đường bài báo.

| Mô hình | BER 5 dB | BER 10 dB | BER 15 dB | BER 20 dB | BER 25 dB |
| --- | ---: | ---: | ---: | ---: | ---: |
| paper_float | 0.162808 | 0.078496 | 0.042582 | 0.030226 | 0.026299 |
| paper_float_updates | 0.153938 | 0.066055 | 0.029041 | 0.016386 | 0.012323 |
| paper_bw4 | 0.243022 | 0.188559 | 0.165476 | 0.157250 | 0.154571 |
| paper_bw6 | 0.170718 | 0.088757 | 0.053327 | 0.040958 | 0.036967 |
| paper_bw8 | 0.163327 | 0.079124 | 0.043234 | 0.030870 | 0.026927 |
| paper_bw6_prune125 | 0.169822 | 0.087529 | 0.051935 | 0.039531 | 0.035565 |
| paper_bw6_prune25 | 0.168334 | 0.085526 | 0.049923 | 0.037557 | 0.033612 |
| paper_bw6_prune50 | 0.167633 | 0.084425 | 0.048571 | 0.036120 | 0.032120 |
| paper_bw8_prune125 | 0.163004 | 0.078884 | 0.043073 | 0.030749 | 0.026839 |
| paper_bw8_prune25 | 0.162808 | 0.078613 | 0.042812 | 0.030507 | 0.026600 |
| paper_bw8_prune50 | 0.163409 | 0.079143 | 0.043198 | 0.030841 | 0.026908 |
| LS (8 pilot) | 0.174344 | 0.094093 | 0.061435 | 0.050429 | 0.046964 |

So với điểm Proposed NN đọc xấp xỉ từ Hình 6a (không phải dữ liệu gốc):

| SNR | Bài, xấp xỉ | Float 4,096M frame: dữ liệu / tất cả bit | Float 16,384M frame: dữ liệu / tất cả bit |
| ---: | ---: | ---: | ---: |
| 5 | ~0.1200 | 0.162808 / 0.142457 | 0.153938 / 0.134695 |
| 10 | ~0.0490 | 0.078496 / 0.068684 | 0.066055 / 0.057798 |
| 15 | ~0.0210 | 0.042582 / 0.037259 | 0.029041 / 0.025411 |
| 20 | ~0.0100 | 0.030226 / 0.026447 | 0.016386 / 0.014337 |
| 25 | ~0.0072 | 0.026299 / 0.023011 | 0.012323 / 0.010782 |

**Phép kiểm tra ngân sách:** tăng từ 16.000 lên 64.000 cập nhật làm BER 25 dB giảm từ 0.026299 xuống 0.012323, tương đương giảm khoảng 53.1% số lỗi. Đây là bằng chứng ngân sách/lịch huấn luyện có ảnh hưởng trong bản triển khai; không chứng minh đã tìm được đầy đủ nguyên nhân chênh với bài. Lịch giảm LR vẫn theo số vòng, nên phép thử thay đổi đồng thời số frame, số cập nhật và vị trí giảm LR tính theo bước.

Ở 25 dB, bản nhiều cập nhật vẫn cao hơn điểm bài đọc xấp xỉ ~0,0072: BER dữ liệu cao hơn khoảng 1.71 lần; tính cả pilot cao hơn khoảng 1.50 lần. **Chưa tái lập được kết quả định lượng Hình 6a.**

**Hình 6b:** QAT6 không pruning có BER 25 dB 0.036967; pruning 50% cho 0.032120. Trong lần thử này pruning giảm lỗi, trái với xu hướng suy giảm rõ trong Hình 6b. **Chưa tái lập được xu hướng pruning của bài.** Sai khác có thể liên quan range lượng tử hóa, lịch mask, optimizer và mức hội tụ trước QAT; chưa có ablation đối chiếu mã gốc để gán một nguyên nhân duy nhất.

Các điểm test có 1.000.000 frame/SNR: 112.000.000 bit dữ liệu, hoặc 128.000.000 bit nếu tính pilot. Không thể coi khoảng cách lớn với đường bài là đã khớp chỉ vì cùng chiều giảm theo SNR.


## Đánh giá nguyên nhân sai khác

Phân biệt rõ bằng chứng thực nghiệm và giả thuyết:

1. **Xác nhận:** mô hình cũ trong repo không đúng mô hình đề xuất của Brennsteiner: đầu vào hai block miền thời gian, các mạng không chia sẻ lớp. Vì vậy không dùng kết quả cũ để tuyên bố tái lập Hình 6.
2. **Đã sửa và kiểm tra:** đường tín hiệu hiện tại là một symbol sau FFT, I/Q xen kẽ. Ca kiểm tra đối chiếu với tích chập tuyến tính + CP và NumPy; LS không nhiễu trên kênh phẳng khôi phục đúng bit. Kiến trúc, số trọng số, thứ tự nhánh và tính chia sẻ gradient được kiểm tra bằng test.
3. **Phép kiểm tra ngân sách:** chạy cùng kiến trúc với 4 lần số bước và số frame huấn luyện, không đổi kích thước mạng. Chênh lệch BER giữa hai lần chạy cho biết ngân sách cập nhật có ảnh hưởng trong bản triển khai này; không chứng minh đó là nguyên nhân duy nhất chênh với tác giả.
4. **Chưa xác nhận:** optimizer, pilot, range QAT, lịch pruning và định nghĩa epoch của tác giả có thể góp phần vào khoảng cách. Chưa có ablation tái tạo đúng từng chi tiết gốc, nên không gán một nguyên nhân chắc chắn hoặc nói phần cứng GPU yếu làm BER cao.
5. **Mẫu số BER:** tính cả 16 bit pilot đã biết có thể giảm BER so với chỉ tính dữ liệu. Bản thử lưu cả hai; nếu cả hai vẫn cách đường bài báo thì không thể giải thích toàn bộ sai khác bằng mẫu số.
6. **Baseline:** LS trong thử nghiệm dùng 8 pilot, nội suy tuyến tính tuần hoàn, cân bằng zero-forcing. Nếu đường LS khác Hình 6a, đó là thêm một dấu hiệu protocol chưa trùng, không phải lý do chỉnh baseline cho khớp hình. Mã baseline cụ thể của tác giả không được cung cấp trong PDF.

Pruning nhẹ có thể cải thiện kết quả của một mô hình QAT trong bản thử này. Nếu xu hướng ấy trái với Hình 6b, phải ghi nhận chưa tái lập xu hướng pruning; không đổi nhãn hoặc chọn bỏ đường để làm hình giống bài.

## Tái lập và kiểm chứng

```powershell
.\work\cuda-venv\Scripts\python.exe -m project_ofdm.paper --suite --device cuda
.\.venv\Scripts\python.exe -m project_ofdm.paper_report --plot work/figure6-attempt.png
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\work\cuda-venv\Scripts\python.exe -m project_ofdm.paper --evaluate results/paper_float.npz --device cuda
```

Kết quả đo sử dụng PyTorch 2.11.0+cu128 và RTX 3050 Laptop. Metadata ghi SHA-256 dữ liệu kênh, thiết bị, phiên bản, checkpoint được chọn và số frame đã huấn luyện. Số liệu test được đếm trực tiếp theo luồng, không nội suy từ đường mục tiêu, không chỉnh trọng số để khớp test.

NPZ paper không lưu lặp hàng triệu đầu vào: nó lưu công thức sinh dữ liệu và nguồn kênh. RNG CPU/CUDA khác nhau; muốn khớp từng số lỗi phải dùng cùng thiết bị RNG, phiên bản thư viện và batch test. `evaluate --verify` chỉ kiểm tra demo nạp lại (và NumPy độc lập), không tuyên bố đo lại toàn bộ BER triệu kênh. Phép kiểm tra CPU/GPU QAT cho phép sai khác số học nhỏ khi một giá trị nằm sát ranh giới làm tròn; vẫn yêu cầu bit demo trùng.
