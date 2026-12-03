# OFDM DNN và LS

Phần Python của Thành viên 1: mô phỏng OFDM, huấn luyện DNN float và đo BER với LS. Mỗi thí nghiệm có **một file cấu hình JSON** và **một file kết quả NPZ cùng tên**.

## Các cấu hình và kết quả

| Cấu hình | Kiến trúc mỗi mạng | Số mạng | Kết quả |
| --- | --- | ---: | --- |
| `configs/baseline.json` | 256 → 500 → 250 → 120 → 16 | 7 | `results/baseline.npz` |
| `configs/single.json` | 256 → 500 → 250 → 120 → 112 | 1 | `results/single.npz` |
| `configs/deeper.json` | 256 → 500 → 250 → 250 → 120 → 16 | 7 | `results/deeper.npz` |
| `configs/wider.json` | 256 → 750 → 375 → 180 → 16 | 7 | `results/wider.npz` |

JSON là cấu hình được chương trình đọc thực sự: kiến trúc, số mạng, learning rate, số epoch, batch, seed, SNR, cách chia file kênh và quy mô dữ liệu. Kiến trúc thí nghiệm không còn khai báo lặp trong `model.py` hay `train.py`. `config.py` giữ quy ước vật lý chung và hàm đọc/kiểm tra JSON. Các thí nghiệm hiện dùng FFT 64, CP 16, 112 bit, pilot cố định; muốn đổi cấu trúc khung truyền cần sửa phần mô phỏng tương ứng, không chỉ đổi số trong JSON.

Các thư mục `artifacts*` và `comparison*` cũ đã được gom và bỏ. Checkpoint `.pt` không cần lưu trùng vì có thể dựng lại mô hình từ trọng số trong NPZ. Bản 128→32→112 ban đầu đã bỏ khỏi cây hiện tại; nếu cần đối chiếu lịch sử, xem commit `d28667e`.

## Đọc kết quả

Đứng trong thư mục repo, dùng môi trường `.venv` đã chuẩn bị:

```powershell
# In bảng BER của một cấu hình
.\.venv\Scripts\python.exe -m project_ofdm.evaluate results/wider.npz

# Tính lại BER, kiểm tra trọng số NumPy/PyTorch và đối chiếu số liệu đã lưu
.\.venv\Scripts\python.exe -m project_ofdm.evaluate results/wider.npz --verify

# So sánh toàn bộ cấu hình (in bảng ra terminal, không sinh thêm file kết quả)
.\.venv\Scripts\python.exe -m project_ofdm.compare_models

# So sánh hai cấu hình và xuất biểu đồ khi cần
.\.venv\Scripts\python.exe -m project_ofdm.compare_models results/baseline.npz results/wider.npz --plot work/ber.png
```

Chỉ đọc/kiểm tra kết quả không cần dữ liệu kênh ZIP. NPZ là file nhị phân NumPy chứa nhiều mảng; không mở như CSV trong trình soạn thảo. Ví dụ đọc bằng Python:

```python
import numpy as np
with np.load("results/wider.npz", allow_pickle=False) as result:
    print(result["ber"])
    print(result["training"])
    print(result["W1"].shape)
```

## Một file kết quả chứa gì?

| Khóa trong NPZ | Nội dung |
| --- | --- |
| `config_json` | Bản chụp cấu hình thực tế lúc chạy; đọc bằng `json.loads(str(result["config_json"]))`. |
| `metadata_json` | Epoch tốt nhất, validation MSE từng mạng, phiên bản PyTorch. |
| `W1`, `b1`, … | Trọng số/bias float32 của tất cả lớp, dùng để nạp lại mô hình hoặc bàn giao lượng tử hóa. |
| `training` | Bảng có các cột epoch, train_mse, validation_mse, validation_ber. |
| `ber` | Bảng có các cột snr_db, detector, symbols, bits, errors, ber. Chỉ hai bộ thu DNN và LS. |
| `test_x`, `test_bits` | Tập kiểm thử cố định: 256 số đầu vào và 112 bit gốc mỗi frame. |
| `test_snr_db`, `test_channel_file`, `test_seed` | SNR, mã file kênh từng frame và seed kiểm thử. |
| `demo_x`, `demo_bits`, `demo_channel`, `demo_noise` | Demo h=[1], không nhiễu. |
| `demo_logits`, `demo_mlp_bits` | Logit và bit DNN trên demo. |

Với bảy mạng, `Wi` có thứ tự **nhóm / neuron đầu ra / đầu vào**, `bi` có thứ tự nhóm / neuron. Với mạng đơn, `Wi` là ma trận neuron đầu ra / đầu vào, `bi` là vector. Bảy nhóm dự đoán lần lượt bit 0–15, 16–31, …, 96–111. Bit 1 khi logit ≥ 0.

## Huấn luyện lại

```powershell
# Máy mới: tạo môi trường
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# Lấy và ghép dữ liệu nguồn (chỉ cần một lần)
git clone --depth 1 https://github.com/haoyye/OFDM_DNN.git ..\OFDM_DNN
.\.venv\Scripts\python.exe -m project_ofdm.prepare_data --source ..\OFDM_DNN

# Chọn đúng một file cấu hình; mặc định ghi đè results/wider.npz
.\.venv\Scripts\python.exe -m project_ofdm.train --config configs/wider.json

# Có thể chọn đích khác khi thử nghiệm
.\.venv\Scripts\python.exe -m project_ofdm.train --config configs/wider.json --out work/trial.npz

# Kiểm tra hồi quy và các kết quả đã lưu
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Chỉnh các thông số trong JSON tương ứng trước khi train. Chương trình đọc cấu hình, huấn luyện, chọn checkpoint theo validation, tính BER, kiểm tra suy luận và ghi **một file NPZ**. Bản chụp cấu hình trong NPZ giúp nhận biết kết quả cũ nếu JSON sau này được thay đổi. Trọng số trong file này đủ để nạp lại suy luận; không có trạng thái optimizer để tiếp tục chính xác từ giữa quá trình train.

## Flow và mã nguồn

```text
configs/<tên>.json + data/H_dataset.zip
    → dataset.py + ofdm.py: tạo frame và bit gốc
    → model.py + train.py: học và chọn checkpoint
    → results/<tên>.npz: toàn bộ kết quả
    → evaluate.py: xem/kiểm chứng một kết quả
    → compare_models.py: so sánh các kết quả
```

`results.py` phụ trách đọc/ghi file, tính BER và kiểm tra NumPy/PyTorch. `prepare_data.py` chỉ ghép ZIP. `tests/` kiểm tra mô phỏng, các kiến trúc, tính độc lập giữa nhóm, khôi phục kết quả và luồng train từ JSON đến một NPZ.

Đầu vào là 256 số miền thời gian sau bỏ CP theo thứ tự **pilot real64, pilot imag64, data real64, data imag64**. Block dữ liệu có 56 bin QPSK mang 112 bit và 8 pilot nhúng. Block pilot riêng có 64 bin đã biết. Hai block dùng cùng kênh và nhiễu độc lập. DNN và LS nhận cùng hai block; LS lấy `Ypilot/Xpilot`, cân bằng dữ liệu và quyết định theo dấu. Không có đường so sánh LS dùng riêng 8 pilot nhúng.

## Kết quả hiện có

Cả bốn cấu hình chạy 50 epoch, MSE và RMSProp lr 0,001, batch 256. Mỗi epoch có 1.200 frame/SNR. Validation cố định 200 frame/SNR, test cố định 500 frame/SNR. Tách file kênh 1–250 train, 251–300 validation, 301–400 test; chọn 16 dòng/file theo seed. Nếu kênh vượt CP thì báo lỗi. `compare_models.py` kiểm tra dữ liệu test giống hệt và các thông số huấn luyện chung khớp trước khi so.

| Cấu hình | Tham số | BER tại 20 dB |
| --- | ---: | ---: |
| baseline | 2.000.642 | 0,026482 |
| single | 297.422 | 0,284893 |
| deeper | 2.439.892 | 0,027196 |
| wider | 3.814.657 | 0,022554 |
| LS | — | 0,006661 |

Một seed cho mỗi kiến trúc; chưa tối ưu riêng lịch học. Bản wider giảm lỗi so với baseline trong lần đo, nhưng tăng gần 91% số tham số và MAC. Bản deeper chưa cải thiện. Không suy rộng thành kết luận mọi mạng đơn/sâu hơn đều kém. Test dùng để báo cáo, không dùng chọn checkpoint; không có tuyên bố đã tái lập chính xác bài báo.

## Nguồn và bàn giao

Tham khảo [haoyye/OFDM_DNN](https://github.com/haoyye/OFDM_DNN), commit `423775dd6e57f52ad4bc9511b60b60f99a24fdac`, đặc biệt `DNN_Detection/Example.py`. Đây là bản triển khai PyTorch dựa trên kiến trúc tác giả, điều chỉnh cho 112 bit của nhóm. QPSK dùng nhánh ±1/√2; AWGN tính từ công suất đoạn hữu ích sau kênh trước nhiễu, khác một số quy ước mã gốc.

Thành viên 2 có thể lấy trọng số và tập test trực tiếp từ NPZ. Thành viên 2–3 cần cập nhật giao diện 256 đầu vào và số lớp theo cấu hình được chốt; thiết kế hai lớp 128→32→112 cũ không còn áp dụng. `data/` chứa ZIP nguồn, `.venv/` chứa môi trường chạy; hai thư mục cần thiết trên máy và được loại khỏi Git. `work/` dành cho file xuất tạm, cũng không đưa lên Git.
