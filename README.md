# OFDM: so sánh DNN và LS

Dự án Python 3 / NumPy / PyTorch của Thành viên 1. Mô hình hiện tại gồm **7 mạng độc lập `256 → 500 → 250 → 120 → 16`**, ghép thành 112 bit. Ba lớp ẩn dùng ReLU, lớp cuối sigmoid; huấn luyện bằng MSE và RMSProp (lr 0,001, alpha 0,9).

## Nguồn và phạm vi

Tham khảo [haoyye/OFDM_DNN](https://github.com/haoyye/OFDM_DNN), commit `423775dd6e57f52ad4bc9511b60b60f99a24fdac`, đặc biệt `DNN_Detection/Example.py`. Đây là bản triển khai PyTorch theo kiến trúc và cách dùng hai block của tác giả, chưa phải bản tái lập chính xác số liệu bài báo.

Theo tác giả: đầu vào 256 số từ một block pilot và một block dữ liệu sau bỏ CP; ba lớp ẩn 500/250/120; mỗi mạng đoán 16 bit; sigmoid, MSE, RMSProp; khởi tạo truncated normal std 0,1.

Điều chỉnh cho đồ án: block dữ liệu vẫn gồm 56 bin QPSK mang 112 bit và 8 pilot nhúng ở bin 0,8,...,56; vì vậy dùng 7 mạng. Thêm một block pilot riêng có đủ 64 bin QPSK đã biết. Hai block chịu cùng kênh, nhiễu độc lập. Nhánh QPSK chuẩn hóa ±1/√2; công suất AWGN tính trên đoạn hữu ích sau kênh trước nhiễu. Mã tác giả dùng nhánh ±1 và công suất toàn đoạn tích chập. Giữ split dữ liệu của nhóm và ngân sách mặc định 50 epoch, khác lịch huấn luyện dài trong mã gốc.

## Hai bộ thu được so sánh

- **DNN:** nhận block pilot riêng và block dữ liệu, dự đoán trực tiếp 112 bit.
- **LS:** nhận chính hai block giống DNN; ước lượng `H = Ypilot / Xpilot` ở đủ 64 bin, cân bằng block dữ liệu và quyết định bit theo dấu.

`artifacts/ber.csv` và `ber.png` chỉ chứa hai bộ thu này. Cả hai dùng cùng frame, cùng kênh, cùng nhiễu và cùng thông tin pilot. Các pilot nhúng vẫn có trong tín hiệu dữ liệu, nhưng không có đường đánh giá LS riêng từ 8 pilot trong bảng hay biểu đồ hiện tại.

## Các file và flow

1. `prepare_data.py`: ghép bốn phần ZIP nguồn thành `data/H_dataset.zip`.
2. `dataset.py`: ghép nửa thực và nửa ảo của từng dòng kênh; lấy 16 dòng/file bằng seed cố định; file 1–250 train, 251–300 validation, 301–400 test. Kênh có tap vượt CP báo lỗi, không cắt ngắn.
3. `ofdm.py`: QPSK, FFT/IFFT 64, CP 16, tích chập và AWGN. Đóng gói đầu vào theo thứ tự **pilot real64, pilot imag64, data real64, data imag64**.
4. `model.py`: bảy mạng độc lập, không chia sẻ trọng số. Nhóm g dự đoán bit `16*g` đến `16*g+15`; bit theo bin dữ liệu tăng dần, I trước Q. Bit 1 khi logit ≥ 0.
5. `train.py`: tạo dữ liệu nhiều SNR, train, chọn checkpoint tốt nhất riêng từng nhóm theo validation MSE, xuất trọng số float32 và demo.
6. `evaluate.py`: nạp checkpoint và tập test; kiểm tra logit, bit NumPy/PyTorch; đo BER DNN và LS rồi ghi CSV và biểu đồ.

**Bàn giao FPGA:** giao diện cũ 128 I/Q sau FFT, hai lớp Dense không còn áp dụng. Thành viên 2–3 cần cập nhật sang 256 đầu vào miền thời gian và 7 mạng có bốn lớp Dense mỗi mạng. Tổng mô hình có 2.000.642 tham số; cần tính lại tài nguyên, bộ nhớ và độ trễ.

## Chạy lại bằng PowerShell

```powershell
# Chuẩn bị trên máy mới
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
git clone --depth 1 https://github.com/haoyye/OFDM_DNN.git ..\OFDM_DNN
.\.venv\Scripts\python.exe -m project_ofdm.prepare_data --source ..\OFDM_DNN

# Huấn luyện lại: ghi đè artifact hiện tại
.\.venv\Scripts\python.exe -m project_ofdm.train

# Đánh giá từ checkpoint đã có, không cần dữ liệu ZIP nguồn
.\.venv\Scripts\python.exe -m project_ofdm.evaluate

# Kiểm tra hồi quy
.\.venv\Scripts\python.exe -m unittest discover -s tests
```

Mỗi epoch có 1.200 symbol/SNR; validation cố định 200 symbol/SNR; test 500 symbol/SNR. SNR gồm 0,5,10,15,20,25,30 dB. `run_config.json` ghi seed, lịch sinh dữ liệu, split kênh, cấu hình pilot, thông số chạy, phiên bản PyTorch và epoch tốt nhất từng nhóm. Chỉ chọn mô hình bằng validation; test dùng để đánh giá sau huấn luyện.

## Artifact

| File | Nội dung |
| --- | --- |
| `weights_float.npz` | `W1[7,500,256]`, `W2[7,250,500]`, `W3[7,120,250]`, `W4[7,16,120]`; bias `b1[7,500]` đến `b4[7,16]`. Float32, thứ tự nhóm / neuron đầu ra / đầu vào. |
| `checkpoint.pt` | Trọng số tốt nhất của mỗi mạng, epoch và validation MSE. |
| `test_set.npz` | `x[3500,256]`, `bits[3500,112]`, `snr_db`, `channel_file`, `seed`. |
| `demo_symbol.npz` | Demo h=[1], không nhiễu: x[256], bits[112], logit và bit DNN. |
| `training.csv` | Train MSE, validation MSE và BER từng epoch. |
| `ber.csv`, `ber.png` | Số symbol, số bit, số lỗi, BER và biểu đồ DNN/LS. |
| `run_config.json` | Cấu hình lần huấn luyện đã chạy. |
| `legacy_128_32_112/` | Kết quả mô hình cũ; mã tương ứng ở commit `d28667e`. |

`data/` và `.venv/` không đẩy lên Git. ZIP nguồn khoảng 261 MB, giải nén khoảng 1,5 GB. Tập test mới giữ bit, mã file kênh và tín hiệu dữ liệu của lần cũ, thêm pilot bằng RNG riêng. So sánh với mô hình cũ bao gồm cả thay đổi kiến trúc và đầu vào.

## Kết quả 50 epoch

Mỗi SNR có 500 frame, tức 56.000 bit cho mỗi bộ thu.

| SNR (dB) | BER DNN | BER LS |
| ---: | ---: | ---: |
| 0 | 0,22795 | 0,29864 |
| 5 | 0,11730 | 0,16098 |
| 10 | 0,05552 | 0,06145 |
| 15 | 0,03252 | 0,02114 |
| 20 | 0,02648 | 0,00666 |
| 25 | 0,02186 | 0,00241 |
| 30 | 0,02116 | 0,00066 |

DNN tốt hơn LS ở 0–10 dB trong lần đo này, nhưng kém LS ở 15–30 dB. Không kết luận đã tái lập kết quả bài báo. NumPy và PyTorch cho cùng bit quyết định trên tập test, sai khác logit tối đa khoảng 1,62e-5. Các kiểm tra hồi quy gồm tích chập, LS không nhiễu, độc lập nhóm và xuất trọng số.

## Thử nghiệm một mạng 112 đầu ra

`SingleDetector` trong `model.py` dùng một mạng `256 → 500 → 250 → 120 → 112`: cùng đầu vào và các lớp ẩn như mỗi mạng cũ, nhưng ba lớp ẩn được dùng chung cho toàn bộ 112 bit. `Detector` mặc định vẫn là bảy mạng độc lập. Tham số `--model single` lưu kết quả riêng trong `artifacts_single/`.

```powershell
.\.venv\Scripts\python.exe -m project_ofdm.train --model single
.\.venv\Scripts\python.exe -m project_ofdm.evaluate --artifacts artifacts_single
.\.venv\Scripts\python.exe -m project_ofdm.compare_models
```

Hai cấu hình dùng cùng kênh, seed sinh dữ liệu, bit, pilot, nhiễu, thứ tự batch, 50 epoch, 8.400 frame/epoch, batch 256, RMSProp và MSE. Mã `compare_models.py` kiểm tra tập test giống hệt từng phần tử và cấu hình huấn luyện tương ứng khớp nhau trước khi tạo `comparison/ber.csv`, `ber.png`, `summary.json`. Checkpoint chọn theo validation MSE; mô hình đơn chọn một epoch cho toàn bộ 112 bit, mô hình nhóm chọn riêng từng mạng. Khởi tạo ngẫu nhiên có cùng seed nhưng kích thước trọng số khác nhau, không có cùng bộ trọng số khởi tạo. Loss của mô hình nhóm là tổng bảy MSE riêng để mỗi mạng được cập nhật như một mạng độc lập; mô hình đơn tối ưu một MSE trên 112 bit.

| Kiến trúc | Tham số | Bộ nhớ float32 | MAC của các lớp Dense / frame |
| --- | ---: | ---: | ---: |
| 7 mạng × 16 đầu ra | 2.000.642 | 8.002.568 byte | 1.994.440 |
| 1 mạng × 112 đầu ra | 297.422 | 1.189.688 byte | 296.440 |

| SNR (dB) | BER 7 × 16 | BER 1 × 112 | BER LS |
| ---: | ---: | ---: | ---: |
| 0 | 0,22795 | 0,35996 | 0,29864 |
| 5 | 0,11730 | 0,30920 | 0,16098 |
| 10 | 0,05552 | 0,29368 | 0,06145 |
| 15 | 0,03252 | 0,28509 | 0,02114 |
| 20 | 0,02648 | 0,28489 | 0,00666 |
| 25 | 0,02186 | 0,27809 | 0,00241 |
| 30 | 0,02116 | 0,27945 | 0,00066 |

Lần thử này mô hình đơn giảm khoảng 85,1% tham số nhưng BER kém hơn rõ rệt. Đây là so sánh hai kiến trúc với cùng ngân sách dữ liệu và epoch, không phải cùng tổng số tham số hay cùng chi phí tính toán. Chỉ chạy một seed cho mỗi cấu hình; chưa tối ưu riêng mạng đơn. Không kết luận rằng mọi mạng 112 đầu ra đều kém. Validation MSE của mạng đơn vẫn giảm ở epoch 50, nên chưa chứng minh đã hội tụ. NumPy/PyTorch cho cùng bit trên tập test của mạng đơn, sai khác logit tối đa khoảng 9,36e-6.

## Thử thêm một lớp ẩn cho bảy mạng

Biến thể `grouped_deeper` dùng **7 × `256 → 500 → 250 → 250 → 120 → 16`**. So với bản gốc, thêm một lớp Dense 250 → 250 và ReLU. Số lớp ẩn tăng từ 3 lên 4, tham số tăng từ 2.000.642 lên 2.439.892 (khoảng 22%). Đầu vào, bit đầu ra, pilot và cách chọn checkpoint từng nhóm giữ cùng quy ước.

```powershell
.\.venv\Scripts\python.exe -m project_ofdm.train --model grouped_deeper
.\.venv\Scripts\python.exe -m project_ofdm.evaluate --artifacts artifacts_deeper
.\.venv\Scripts\python.exe -m project_ofdm.compare_models --candidate artifacts_deeper --candidate-label DNN_7x16_deeper --out comparison_depth
```

Checkpoint, trọng số, metadata và test của biến thể mới nằm ở `artifacts_deeper/`; kết quả so với bản bảy mạng gốc và LS nằm ở `comparison_depth/`. File trọng số có thêm `W5[7,16,120]`, `b5[7,16]`; các lớp trước lần lượt là 256→500, 500→250, 250→250, 250→120. Vì vậy Thành viên 2–3 phải đọc cấu hình số lớp tương ứng với từng artifact.

So sánh dùng cùng 50 epoch, dữ liệu train/validation/test, thứ tự batch, seed, optimizer và loss. Khởi tạo ngẫu nhiên có cùng quy tắc nhưng thay đổi số lớp nên các trọng số không hoàn toàn trùng nhau. Thêm lớp đồng thời tăng chiều sâu và số tham số; kết quả một seed không tách riêng được hai tác động này, cũng không bảo đảm tăng độ sâu sẽ luôn giảm BER.

Kết quả đo sau 50 epoch, mỗi mức SNR có 56.000 bit:

| SNR (dB) | BER 7×16 gốc | BER 7×16 thêm lớp |
| ---: | ---: | ---: |
| 0 | 0,22795 | 0,22904 |
| 5 | 0,11730 | 0,12189 |
| 10 | 0,05552 | 0,05664 |
| 15 | 0,03252 | 0,03427 |
| 20 | 0,02648 | 0,02720 |
| 25 | 0,02186 | 0,02246 |
| 30 | 0,02116 | 0,02195 |

Tổng lỗi trên 392.000 bit: bản gốc 28.156 lỗi, bản thêm lớp 28.753 lỗi. Thêm lớp chưa có lợi trong lần chạy này; bản gốc vẫn là mô hình mặc định. Không suy rộng thành kết luận mọi mạng sâu hơn đều kém, vì chưa chạy nhiều seed hoặc điều chỉnh lịch learning rate/ngân sách huấn luyện theo validation. NumPy và PyTorch cho cùng bit với bản thêm lớp trên toàn bộ tập test, sai khác logit tối đa khoảng 2,1e-5; năm kiểm tra hồi quy đều đạt.

## Thử tăng số neuron trong mỗi lớp ẩn

Biến thể `grouped_wider` dùng **7 × `256 → 750 → 375 → 180 → 16`**. Cả ba lớp ẩn tăng 50% số neuron so với 500/250/120 của bản gốc; giữ nguyên ba lớp ẩn, đầu vào 256 số và đầu ra tổng 112 bit. Đây là thử tăng độ rộng, khác thử thêm lớp `grouped_deeper`.

```powershell
.\.venv\Scripts\python.exe -m project_ofdm.train --model grouped_wider
.\.venv\Scripts\python.exe -m project_ofdm.evaluate --artifacts artifacts_wider
.\.venv\Scripts\python.exe -m project_ofdm.compare_models --candidate artifacts_wider --candidate-label DNN_7x16_wider --out comparison_width
```

Kết quả riêng nằm trong `artifacts_wider/`, so sánh với bản gốc và LS nằm trong `comparison_width/`. File trọng số gồm `W1[7,750,256]`, `W2[7,375,750]`, `W3[7,180,375]`, `W4[7,16,180]` và các bias tương ứng. Khối lượng tính toán và bộ nhớ lớn hơn; không tự động chuyển biến thể thử nghiệm thành mô hình mặc định.

Giữ cùng dữ liệu, seed, thứ tự batch, RMSProp, MSE, learning rate và 50 epoch như bản gốc. Tập test được kiểm tra giống hệt từng phần tử trước khi so sánh. Đây là một lần chạy với cùng ngân sách dữ liệu và epoch; chưa phải cùng số tham số hoặc cùng thời gian tính toán, chưa chạy nhiều seed và chưa tối ưu riêng từng biến thể.

Kết quả sau 50 epoch:

| SNR (dB) | BER 7×16 gốc | BER 7×16 rộng hơn | BER LS |
| ---: | ---: | ---: | ---: |
| 0 | 0,22795 | 0,22693 | 0,29864 |
| 5 | 0,11730 | 0,11596 | 0,16098 |
| 10 | 0,05552 | 0,05275 | 0,06145 |
| 15 | 0,03252 | 0,02873 | 0,02114 |
| 20 | 0,02648 | 0,02255 | 0,00666 |
| 25 | 0,02186 | 0,01916 | 0,00241 |
| 30 | 0,02116 | 0,01896 | 0,00066 |

Ở 20 dB, số lỗi giảm từ 1.483 xuống 1.263 trên cùng 56.000 bit (giảm khoảng 14,8% số lỗi). Tổng trên 392.000 bit, bản gốc có 28.156 lỗi, bản rộng có 27.163 lỗi. Bản rộng tốt hơn ở cả bảy điểm SNR trong lần đo, nhưng vẫn kém LS ở 15–30 dB. Một seed chưa đủ để khẳng định ưu thế ổn định qua các lần khởi tạo.

| Tài nguyên suy luận | Bản gốc | Bản rộng |
| --- | ---: | ---: |
| Tham số | 2.000.642 | 3.814.657 |
| Bộ nhớ float32 (byte) | 8.002.568 | 15.258.628 |
| MAC Dense / frame | 1.994.440 | 3.805.410 |

Tăng 50% neuron mỗi lớp làm số tham số và MAC tăng gần 91%, vì ma trận nối hai lớp ẩn tăng theo cả hai chiều. Không đổi mô hình mặc định chỉ theo điểm test tốt hơn; biến thể vẫn là một thử nghiệm riêng. NumPy/PyTorch cho cùng bit dự đoán trên tập test của bản rộng, sai khác logit tối đa khoảng 2,29e-5; sáu kiểm tra hồi quy đều đạt.
