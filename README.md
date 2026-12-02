# OFDM bit detector bằng MLP float

Phần việc **Thành viên 1**: mô phỏng OFDM 64 bin, tạo dữ liệu từ `H_dataset`, huấn luyện mạng `128 → 32 → 112`, và so BER với bộ thu ước lượng kênh LS. Mã ở `project_ofdm/`; kết quả bàn giao ở `artifacts/`.

## Quy ước chung

- FFT/IFFT 64 điểm, CP 16 mẫu. Pilot ở bin `0, 8, ..., 56`, giá trị `(1+j)/√2`; 56 bin còn lại mang QPSK.
- Bit `0` là nhánh âm và bit `1` là nhánh dương; mỗi nhánh có biên độ `1/√2`.
- Đầu vào MLP là 64 giá trị thực rồi 64 giá trị ảo của FFT, theo thứ tự bin tự nhiên. Đầu ra là 112 bit theo bin dữ liệu tăng dần, I trước Q. Logit `≥ 0` cho bit `1`.
- Nhiễu AWGN được tính từ công suất trung bình của **64 mẫu hữu ích sau tích chập, trước khi thêm nhiễu** ở SNR đã chọn. Bộ thu LS lấy `Y/X` ở pilot, nội suy riêng phần thực và ảo, bao gồm đoạn tuần hoàn từ bin 56 về bin 0.

## Nguồn dữ liệu

Tham khảo [haoyye/OFDM_DNN](https://github.com/haoyye/OFDM_DNN) tại commit [`423775dd6e57f52ad4bc9511b60b60f99a24fdac`](https://github.com/haoyye/OFDM_DNN/commit/423775dd6e57f52ad4bc9511b60b60f99a24fdac), nhất là `DNN_Detection/Example.py` và bốn phần ZIP trong `H_dataset/`. Mã của repo này viết lại cho cấu hình nhóm; không chép mã nguồn cũ. ZIP nguồn 261 MB và dữ liệu giải nén khoảng 1,5 GB, nên `data/` không đưa lên Git. Chương trình đọc trực tiếp ZIP ghép lại.

Mỗi dòng kênh gồm nửa đầu là phần thực và nửa sau là phần ảo. Chọn ngẫu nhiên có seed 16 dòng trong mỗi file. File `1–250` cho train, `251–300` cho validation, `301–400` cho test. Các đáp ứng trong nguồn có 16 tap; mã kiểm tra mọi tap sau chỉ số 16 và báo lỗi nếu khác 0, vì chúng sẽ vượt CP. Không cắt ngắn kênh âm thầm.

## Chạy lại (PowerShell, Python 3.12)

```powershell
git clone --depth 1 https://github.com/haoyye/OFDM_DNN.git ..\OFDM_DNN
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m project_ofdm.prepare_data --source ..\OFDM_DNN
.\.venv\Scripts\python.exe -m project_ofdm.train
.\.venv\Scripts\python.exe -m project_ofdm.evaluate
```

Seed chung là `20261202`. Train dùng Adam `lr=0,001`, `BCEWithLogitsLoss`, batch tối đa 256, tối đa 50 epoch và dừng sớm sau 8 epoch không cải thiện validation loss. Mỗi epoch tạo 1.200 symbol cho mỗi mức SNR `0, 5, 10, 15, 20, 25, 30 dB`, từ kênh train. Validation cố định 200 symbol mỗi mức; test cố định 500 symbol mỗi mức, dùng seed `20261232`. Checkpoint chọn theo validation loss thấp nhất. Validation và test dùng file kênh tách biệt hoàn toàn với train.

## Tệp bàn giao

| Tệp | Nội dung |
| --- | --- |
| `artifacts/demo_symbol.npz` | I/Q FFT, 112 bit phát, logit và bit MLP dự đoán. Kênh `h=[1]`, không nhiễu; LS khôi phục đủ 112 bit. |
| `artifacts/weights_float.npz` | `W1[32,128]`, `b1[32]`, `W2[112,32]`, `b2[112]`, đều `float32`, hàng là neuron đầu ra. |
| `artifacts/checkpoint.pt` | Trạng thái PyTorch ở validation loss thấp nhất. |
| `artifacts/test_set.npz` | Tập test cố định: `x`, `bits`, `snr_db`, `channel_file`, `seed`. |
| `artifacts/ber.csv`, `artifacts/ber.png` | Số symbol, bit, lỗi và BER của MLP float và LS trên cùng tập test. |
| `artifacts/training.csv` | Loss train và validation theo epoch. |

`evaluate.py` nạp lại trọng số bằng NumPy, tính `ReLU(x @ W1.T + b1) @ W2.T + b2`, kiểm tra logit và bit dự đoán với PyTorch, rồi tính BER. `test_set.npz` và `weights_float.npz` là đầu vào cho phần lượng tử hóa của Thành viên 2. `channel_file` lưu mã file nguồn cho từng symbol kiểm thử.

## Kết quả chạy đã bàn giao

Checkpoint tốt nhất ở epoch 50, validation loss `0,681270`. Sai khác logit lớn nhất giữa NumPy và PyTorch trên tập test là `2,5×10⁻⁶`; mọi bit quyết định trùng nhau. Mỗi mức SNR có 500 symbol, tức 56.000 bit cho mỗi bộ thu.

| SNR | BER MLP float | BER LS |
| ---: | ---: | ---: |
| 0 dB | 0,46234 | 0,29596 |
| 5 dB | 0,45312 | 0,17450 |
| 10 dB | 0,45096 | 0,09171 |
| 15 dB | 0,44434 | 0,05793 |
| 20 dB | 0,44425 | 0,05361 |
| 25 dB | 0,43896 | 0,04400 |
| 30 dB | 0,44279 | 0,04223 |

Với kiến trúc 32 neuron ẩn theo phân công, MLP float hiện kém LS trên bộ kênh này; không dùng BER của MLP như bằng chứng đã đạt chất lượng thu tối ưu. `ber.csv` lưu số lỗi chính xác để cả nhóm đối chiếu hoặc thử cải thiện sau.
