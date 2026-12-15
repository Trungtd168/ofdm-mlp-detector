# Bộ phát hiện bit OFDM bằng MLP trên FPGA

Bắt đầu với [tổng quan ba phần](docs/TONG_QUAN_DU_AN.md), [kết quả](docs/KET_QUA_THUC_NGHIEM.md), [kịch bản thuyết trình](docs/HUONG_DAN_THUYET_TRINH.md) và [câu hỏi bảo vệ](docs/CAU_HOI_BAO_VE.md). Phần dưới trình bày thí nghiệm Python của thành viên 1.
## OFDM DNN và LS

**Môn VHDL** dùng [RTL Verilog và testbench XSim](member3_verilog/README.md). Từ thư mục này chạy `.\member3_verilog\scripts\run.ps1 sim` để kiểm tra 16 symbol.

Phần Python của Thành viên 1: mô phỏng OFDM, huấn luyện DNN float và đo BER với LS. Mỗi thí nghiệm có **một file cấu hình JSON** và **một file kết quả NPZ cùng tên**.

## Mục tiêu chính: Hình 6 của Brennsteiner và cộng sự

Bài cần làm lại là **A Real-Time Deep Learning OFDM Receiver**, DOI `10.1145/3494049`. Các thử nghiệm bảy mạng Ye trước đây là thử nghiệm tham khảo, không phải mô hình đề xuất trong bài này. Đọc [báo cáo tái lập và giải thích sai khác](docs/reproduction.md) trước khi dùng kết quả trong báo cáo nhóm.

Mô hình Hình 2 dùng đầu vào 128 I/Q xen kẽ **sau FFT của một symbol**, hai lớp dùng chung `128→600→304`, sau đó tám nhánh độc lập `304→120→16`. Tổng 566.400 trọng số, 568.392 tham số nếu tính bias. Đầu ra 128 bit gồm cả 16 bit pilot đã biết; BER chính chỉ đếm 112 bit dữ liệu, đồng thời lưu `ber_all` để đối chiếu cách đếm cả pilot.

| Cấu hình | Mục đích | File kết quả |
| --- | --- | --- |
| `configs/paper_float.json` | Float, 2.000 epoch × 8 batch × 256 frame | `results/paper_float.npz` |
| `configs/paper_float_updates.json` | Kiểm tra ảnh hưởng ngân sách: 32 batch/epoch | `results/paper_float_updates.npz` |
| `configs/paper_bw4.json`, `paper_bw6.json`, `paper_bw8.json` | QAT, trọng số 4/6/8 bit, activation 16 bit | NPZ cùng tên trong `results/` |
| `configs/paper_bw6_prune125.json`, `paper_bw6_prune25.json`, `paper_bw6_prune50.json` | BW6, pruning 12,5%/25%/50% | NPZ cùng tên trong `results/` |
| `configs/paper_bw8_prune125.json`, `paper_bw8_prune25.json`, `paper_bw8_prune50.json` | BW8, pruning 12,5%/25%/50% | NPZ cùng tên trong `results/` |

```powershell
# Xem kết quả hiện có, không cần dữ liệu kênh hoặc GPU
.\.venv\Scripts\python.exe -m project_ofdm.evaluate results/paper_float.npz
.\.venv\Scripts\python.exe -m project_ofdm.compare_models --family paper

# Biểu đồ thử tái lập Hình 6 (đường bài báo chỉ là điểm đọc xấp xỉ, không phải số liệu gốc)
.\.venv\Scripts\python.exe -m project_ofdm.paper_report --plot work/figure6-attempt.png

# Huấn luyện từ một cấu hình
.\.venv\Scripts\python.exe -m project_ofdm.train --config configs/paper_float.json
```

Các kết quả paper được đo bằng PyTorch `2.11.0+cu128` trên RTX 3050. Môi trường CUDA đã chuẩn bị tại `work/cuda-venv/`; `.venv/` cũ dùng CPU và vẫn đọc kết quả được. Nếu chạy lại bằng CPU hoặc phiên bản thư viện khác, RNG có thể sinh mẫu bit/nhiễu khác nên không hứa khớp từng số lỗi. Muốn tái tạo môi trường GPU trên máy mới:

```powershell
uv venv work/cuda-venv --python 3.12
uv pip install --python work/cuda-venv/Scripts/python.exe torch==2.11.0 --index-url https://download.pytorch.org/whl/cu128
uv pip install --python work/cuda-venv/Scripts/python.exe numpy matplotlib
.\work\cuda-venv\Scripts\python.exe -m project_ofdm.paper --suite --device cuda
```

`paper_data.py` đọc đầy đủ 4 triệu kênh vào cache trên đĩa, tạo frame một symbol, pilot kiểu comb, I/Q xen kẽ. `paper_model.py` là mạng chia nhánh, fake quantization và mask pruning. `paper.py` thực hiện lịch FP/QAT/pruning và đo test theo luồng; `paper_report.py` so sánh đường đo với tham chiếu Hình 6. Mỗi cấu hình vẫn chỉ ghi một NPZ chứa config, metadata, trạng thái mô hình, lịch train, BER dữ liệu, BER tất cả bit và demo. Bản float lưu thêm trạng thái ở epoch 500 để mọi biến thể QAT bắt đầu từ cùng checkpoint và optimizer.

Tập test paper quá lớn để chép lặp vào từng kết quả: NPZ lưu công thức tạo mẫu, phiên bản/thiết bị RNG, số kênh và SHA-256 ZIP nguồn. Muốn đo lại đầy đủ cần ZIP và môi trường tương ứng. `evaluate --verify` với family paper chỉ kiểm tra demo nạp lại và suy luận NumPy; không gọi đó là kiểm tra lại BER trên một triệu kênh. Với family legacy, lệnh này vẫn tính lại toàn bộ tập test nhỏ đã lưu.

Đo lại toàn bộ test và yêu cầu từng số lỗi khớp, trong môi trường CUDA gốc:

```powershell
.\work\cuda-venv\Scripts\python.exe -m project_ofdm.paper --evaluate results/paper_float.npz --device cuda
```

## Các thử nghiệm cũ (family legacy)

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
.\.venv\Scripts\python.exe -m project_ofdm.compare_models --family legacy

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
