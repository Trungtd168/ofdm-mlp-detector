# Phần việc Thành viên 2 (Thành) — Lượng tử hóa Fixed-Point & Vector chuẩn cho Verilog

Thư mục này chứa toàn bộ mã nguồn Python, đặc tả số học, tệp ROM hex bù hai, vector kiểm thử/hồi quy và báo cáo BER fixed-point của **Thành viên 2 (Thành)**, được xây dựng trực tiếp từ kết quả tốt nhất của **Thành viên 1 (Trung)** (`../ofdm-mlp-detector/results/paper_float_updates.npz`, kiến trúc Hình 2 của Brennsteiner và cộng sự — `128 → 600 → 304 → 8 × (120 → 16)`).

## 1. Cấu trúc thư mục bàn giao

```text
member2_fixed_point/
├── ofdm_sim.py              # Mô phỏng OFDM (64-FFT, CP16, 8 comb pilot) & LS bằng NumPy thuần
├── quantize.py              # Đọc NPZ Thành viên 1, hiệu chuẩn Qm.f trên validation (1–300), lượng tử hóa
├── fixed_model.py           # Mô hình suy luận số nguyên thuần (int64 MAC, 0 float) & nạp lại từ ROM hex
├── export_vectors.py        # Xuất 8 tệp ROM hex, 16 vector kiểm thử/hồi quy và demo_trace.txt/json
├── evaluate_fixed.py        # Đánh giá BER Fixed-Point 16-bit vs Float32 vs LS trên tập test (301–400)
├── verify_handover.py       # Bộ kiểm chứng tự động "Điều kiện đạt" (đọc lại ROM & vector phải khớp 100%)
├── fixed_point_spec.md      # Đặc tả số học chi tiết cho Thành viên 3 (Verilog RTL & Vivado XSim)
├── artifacts/
│   ├── quantization_params.json
│   └── quantized_model.npz
├── rom/
│   ├── w0_rom.hex ... w3_rom.hex   # 566.400 trọng số signed 16-bit hex bù hai
│   ├── b0_rom.hex ... b3_rom.hex   # 1.992 bias signed 32-bit hex bù hai (đã đồng bộ đơn vị tích)
│   └── rom_manifest.json           # Bảng ánh xạ địa chỉ, kích thước & SHA-256 của từng ROM
├── vectors/
│   ├── vectors_input.hex           # 16 symbol × 128 giá trị I/Q signed 16-bit Q4.12 (2.048 dòng)
│   ├── vectors_expected.txt        # 16 dòng × 112 bit dữ liệu kỳ vọng từ Python fixed-point
│   ├── vectors_expected_128.txt    # 16 dòng × 128 bit đầu ra thô (gồm cả 16 bit pilot)
│   ├── vectors_tx_bits.txt         # Bit phát gốc 112 bit (tách riêng để tính BER)
│   ├── vectors_meta.json           # Mô tả từng ca kiểm thử & thông số biên/bão hòa
│   ├── demo_trace.txt              # Giá trị trung gian từng lớp (L0, L1, L2, L3) cho Symbol 0 (đọc tay)
│   └── demo_trace.json             # Giá trị trung gian từng lớp cho Symbol 0 (đọc tự động)
└── reports/
    ├── ber_fixed.csv               # BER fixed-point theo từng SNR (số lỗi, tổng bit, BER, độ khớp Float32)
    ├── ber_comparison.csv          # Bảng ghép BER Float32, Fixed-Point 16-bit và LS
    └── ber_summary.json            # Tổng hợp đánh giá & thống kê bộ tích lũy/bão hòa
```

## 2. Tóm tắt kết quả lượng tử hóa & BER

### Định dạng số học Fixed-Point (hiệu chuẩn trên 15.360 khung validation, `H_dataset/1..300`)

| Lớp | Đầu vào (16b) | Trọng số (16b) | Bias (32b) | Bộ tích lũy tối thiểu / RTL | Dịch phải `S` | Đầu ra |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| L0 (`128 → 600`) | `Q4.12` | `Q2.14` | `Q6.26` | `39b` / `48b signed` | `15` | `Q5.11` (ReLU) |
| L1 (`600 → 304`) | `Q5.11` | `Q2.14` | `Q7.25` | `41b` / `48b signed` | `16` | `Q7.9` (ReLU) |
| L2 (`8 × 304 → 120`) | `Q7.9` | `Q3.13` | `Q10.22` | `40b` / `48b signed` | `15` | `Q9.7` (ReLU) |
| L3 (`8 × 120 → 16`) | `Q9.7` | `Q1.15` | `Q10.22` | `38b` / `48b signed` | `0` | `Q26.22` (`acc >= 0` → `'1'`) |

### So sánh BER trên tập kênh test độc lập `H_dataset/301..400` (50.000 symbol = 5.600.000 bit/SNR)

| SNR (dB) | Float32 DNN | Fixed-Point 16-bit DNN | Chênh lệch (`Fixed16 - Float32`) | Độ khớp bit vs Float32 | LS (8 pilot) | Tham chiếu TV1 (1M kênh Float32) |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **5** | `0,154030` | **`0,154031`** | `+0,000001` | `99,9835%` | `0,174571` | `0,153938` |
| **10** | `0,065837` | **`0,065840`** | `+0,000003` | `99,9881%` | `0,094120` | `0,066055` |
| **15** | `0,028964` | **`0,028971`** | `+0,000007` | `99,9918%` | `0,061485` | `0,029041` |
| **20** | `0,016376` | **`0,016379`** | `+0,000003` | `99,9944%` | `0,050598` | `0,016386` |
| **25** | `0,012267` | **`0,012269`** | `+0,000002` | `99,9944%` | `0,047057` | `0,012323` |

- **Số lần bão hòa trên toàn bộ 250.000 symbol (28.000.000 bit dữ liệu)**: `0` lần ở cả L0, L1, L2.
- **Độ rộng bộ tích lũy thực đo lớn nhất**: `[31, 32, 31, 34]` bit (nằm gọn trong 48-bit DSP48E1/E2).
- **Vector demo (`demo_h1_noiseless`)**: khôi phục đúng **112/112 bit dữ liệu** (0 lỗi), khớp 100% Float32.

## 3. Lệnh chạy lại toàn bộ quy trình (chỉ cần Python 3 + NumPy)

```powershell
cd C:\VHDL_Project\member2_fixed_point

# 1. Lượng tử hóa & hiệu chuẩn trên tập kênh validation (1..300)
python quantize.py

# 2. Xuất 8 tệp ROM hex, 16 vector kiểm thử/hồi quy và demo_trace
python export_vectors.py

# 3. Đánh giá BER Fixed-Point vs Float32 vs LS trên tập kênh test (301..400)
python evaluate_fixed.py --per-file 500

# 4. Kiểm chứng tự động "Điều kiện đạt" (đọc lại ROM + vector và kiểm tra khớp 100%)
python verify_handover.py
```

Đọc chi tiết đặc tả cho thiết kế Verilog tại [`fixed_point_spec.md`](fixed_point_spec.md).
