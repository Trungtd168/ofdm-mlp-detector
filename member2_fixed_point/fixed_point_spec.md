# Đặc tả số học Fixed-Point & Giao diện Bàn giao cho VHDL (Thành viên 2 → Thành viên 3)

Tài liệu này quy định đầy đủ biểu diễn số học fixed-point, thứ tự phép tính MAC/làm tròn/bão hòa/ReLU, cấu trúc tệp ROM, định dạng vector kiểm thử và giao thức nạp symbol giữa **Thành viên 2 (Thành — Lượng tử hóa & mô hình Python số nguyên)** và **Thành viên 3 (Phúc — Thiết kế RTL VHDL, mô phỏng Vivado XSim & tổng hợp FPGA)**.

---

## 1. Tổng quan kiến trúc mạng & ánh xạ tín hiệu OFDM

Dựa trên kết quả cuối cùng của Thành viên 1 (`ofdm-mlp-detector/results/paper_float_updates.npz`, kiến trúc Hình 2 của Brennsteiner và cộng sự, DOI `10.1145/3494049`):

- **Cấu hình OFDM**: FFT/IFFT 64 điểm (`norm='ortho'`), CP 16 mẫu, 8 pilot cố định kiểu comb tại các bin `0, 8, 16, 24, 32, 40, 48, 56` và 56 bin dữ liệu QPSK mang **112 bit dữ liệu**.
- **Đầu vào mạng (128 giá trị I/Q sau FFT)**: Sắp xếp **xen kẽ phần thực và phần ảo theo từng bin** từ `0` đến `63`:
  ```text
  x[0] = Re(Y_0), x[1] = Im(Y_0), x[2] = Re(Y_1), x[3] = Im(Y_1), ..., x[126] = Re(Y_63), x[127] = Im(Y_63)
  ```
- **Kiến trúc 4 lớp (2 lớp chung + 8 nhánh độc lập)**:
  1. **Layer 0 (Shared Dense + ReLU)**: `128 → 600` (`W0[600, 128]`, `b0[600]`)
  2. **Layer 1 (Shared Dense + ReLU)**: `600 → 304` (`W1[304, 600]`, `b1[304]`)
  3. **Layer 2 (8 nhánh độc lập, Dense + ReLU)**: mỗi nhánh `b ∈ {0..7}` nhận cùng vector kích hoạt `a1[0..303]` của Layer 1 và tính `304 → 120` (`W2[8, 120, 304]`, `b2[8, 120]`)
  4. **Layer 3 (8 nhánh độc lập, Dense Logit)**: mỗi nhánh `b ∈ {0..7}` tính `120 → 16` logit (`W3[8, 16, 120]`, `b3[8, 16]`)
- **Tổng số tham số**: `566.400` trọng số + `1.992` bias = `568.392` tham số (tổng số phép MAC cho 1 symbol = `566.400`).
- **Trích xuất 112 bit dữ liệu từ 128 đầu ra mạng**:
  - 8 nhánh tạo thành 128 đầu ra toàn cục `out[g]` với `g = branch * 16 + local_idx` (`branch ∈ 0..7`, `local_idx ∈ 0..15`), tương ứng `bin = g // 2` (`I` khi `g` chẵn, `Q` khi `g` lẻ).
  - Trong **mỗi nhánh** `branch ∈ 0..7`, **2 đầu ra đầu tiên (`local_idx = 0, 1`) là bit pilot** (ứng với bin `8 * branch`), còn **14 đầu ra tiếp theo (`local_idx = 2..15`) là 14 bit dữ liệu**.
  - Do đó, 112 bit dữ liệu đầu ra `data_bits[0..111]` có ánh xạ trực tiếp cực kỳ đơn giản trong VHDL:
    ```vhdl
    -- Với branch = 0..7, local_idx = 2..15:
    data_bit_idx := branch * 14 + (local_idx - 2);  -- chạy đúng từ 0 đến 111
    ```
  - Lưu ý: RTL có thể chỉ cần tính và xuất trực tiếp 14 neuron `local_idx = 2..15` ở Layer 3 (bỏ qua 2 neuron pilot mỗi nhánh để tiết kiệm `16 × 120 = 1.920` MAC), hoặc tính đủ 16 neuron rồi lọc `local_idx >= 2`. Tệp ROM `w3_rom.hex` và `b3_rom.hex` chứa đủ cả 16 neuron/nhánh để tương thích cả hai cách.

---

## 2. Quy ước biểu diễn số học & định dạng `Qm.f` từng lớp

Mọi dữ liệu trong phần cứng dùng **số nguyên có dấu dạng bù hai (signed two's complement)**. Ký hiệu `Qm.f` biểu diễn số có dấu tổng độ rộng `W = m + f` bit (gồm 1 bit dấu, `m - 1` bit nguyên và `f` bit phần lẻ), biểu diễn giá trị thực:
$$x_{\text{real}} = x_{\text{int}} \cdot 2^{-f}, \quad x_{\text{int}} \in \left[-2^{W-1},\; 2^{W-1} - 1\right]$$

### 2.1. Phương pháp chọn số bit phần lẻ (Calibration)
- Chọn hoàn toàn trên **15.360 khung OFDM thuộc tập kênh validation** (lấy mẫu từ 60 tệp trong nhóm kênh train `H_dataset/1..300`, SNR `5–25 dB`, **tuyệt đối không chạm tập test `301–400`**).
- Với đầu vào `x` và kích hoạt sau ReLU (`a0, a1, a2`): áp dụng hệ số dự phòng biên độ **`margin = 1,25` (+25% headroom)** trên cực đại đo được ở validation để tránh bão hòa ngoài ý muốn.
- Với trọng số (`W0..W3`): chọn `f_w` lớn nhất sao cho `max(|W_i|) < 2^(15 - f_w)` → **0 trọng số bị cắt bão hòa**.
- Với bias (`b0..b3`): đưa trực tiếp về **đơn vị của tích** tại mỗi lớp (`f_bias = f_acc = f_in + f_w`), lưu bằng **signed 32-bit (`int32`)** (tất cả 4 lớp đều nằm gọn trong signed 32-bit, không cần dịch bias trước khi nạp vào bộ tích lũy!).

### 2.2. Bảng định dạng `Qm.f` và độ rộng từng lớp

| Lớp | Đầu vào (`16b`) | Trọng số (`16b`) | Bias (`32b`) | `f_acc = f_in + f_w` | Bộ tích lũy tối thiểu (không tràn) | Bộ tích lũy RTL thống nhất | Dịch phải `S` | Offset làm tròn `2^(S-1)` | Đầu ra |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **L0** (`128 → 600`) | `Q4.12` (`f=12`) | `Q2.14` (`f=14`) | `Q6.26` (`f=26`) | `26` | `39 bit` | **`48 bit` signed** | **`15`** | `16384` (`0x4000`) | `Q5.11` (`16b`, ReLU) |
| **L1** (`600 → 304`) | `Q5.11` (`f=11`) | `Q2.14` (`f=14`) | `Q7.25` (`f=25`) | `25` | `41 bit` | **`48 bit` signed** | **`16`** | `32768` (`0x8000`) | `Q7.9` (`16b`, ReLU) |
| **L2** (`8 × 304 → 120`) | `Q7.9` (`f=9`) | `Q3.13` (`f=13`) | `Q10.22` (`f=22`) | `22` | `40 bit` | **`48 bit` signed** | **`15`** | `16384` (`0x4000`) | `Q9.7` (`16b`, ReLU) |
| **L3** (`8 × 120 → 16`) | `Q9.7` (`f=7`) | `Q1.15` (`f=15`) | `Q10.22` (`f=22`) | `22` | `38 bit` | **`48 bit` signed** | **`0`** | `0` | **`Q26.22` (`48b`, lấy dấu)** |

> **Ghi chú thiết kế FPGA**: Bộ tích lũy thống nhất **signed 48-bit (`signed(47 downto 0)`)** vừa đảm bảo **0% khả năng tràn số** cho mọi đầu vào 16-bit hợp lệ (biên toán học xấu nhất qua cả 4 lớp là 41 bit, thực đo trên 250.000 symbol chỉ đạt tối đa 34 bit), vừa khớp **1:1 với thanh ghi tích lũy 48-bit chuẩn của DSP48E1/DSP48E2 trên FPGA Xilinx/AMD Vivado**.

### 2.3. Thống kê dải giá trị hiệu chuẩn (15.360 khung validation, `H_dataset/1..300`)

| Tín hiệu | Min | Max | p99,99 (`|·|`) | Định dạng chọn | Dải biểu diễn |
| --- | ---: | ---: | ---: | :---: | :---: |
| Đầu vào `x` (I/Q) | `-4,2203` | `+4,3569` | `3,1324` | `Q4.12` (16b) | `[-8,0000 ; +7,9998]` |
| Sau L0 ReLU (`a0`) | `0,0000` | `+11,6770` | `5,9792` | `Q5.11` (16b) | `[0,0000 ; +15,9995]` |
| Sau L1 ReLU (`a1`) | `0,0000` | `+49,7638` | `29,1582` | `Q7.9` (16b) | `[0,0000 ; +63,9980]` |
| Sau L2 ReLU (`a2`) | `0,0000` | `+128,8994` | `72,7373` | `Q9.7` (16b) | `[0,0000 ; +255,9922]` |
| L3 Logit (`z3`) | `-1062,64` | `+1080,55` | `678,29` | `Q26.22` (48b) | `[-3,35×10^7 ; +3,35×10^7]` |

---

## 3. Quy tắc số học chi tiết cho từng bước MAC → Làm tròn → ReLU → Bão hòa → Quyết định

Để mô phỏng VHDL khớp **100% từng bit (bit-exact)** với `fixed_model.py`, RTL phải thực hiện đúng các quy tắc sau:

### Bước 1 — Khởi tạo bộ tích lũy bằng Bias
Mở rộng dấu (sign-extend) giá trị bias 32-bit từ Bias ROM lên 48-bit có dấu:
```vhdl
acc := resize(bias_s32, 48);
```

### Bước 2 — Vòng lặp MAC tuần tự (`j = 0` đến `fan_in - 1`)
Nhân signed 16-bit × signed 16-bit tạo tích exact signed 32-bit, mở rộng dấu lên 48-bit rồi cộng dồn vào `acc`:
```vhdl
prod_s32 := a_in_s16 * w_s16;            -- signed(31 downto 0)
acc      := acc + resize(prod_s32, 48);  -- signed(47 downto 0), không bao giờ tràn
```

### Bước 3 — Làm tròn và dịch phải số học (cho lớp ẩn L0, L1, L2)
- **Quy tắc làm tròn**: **Round-Half-Up về phía $+\infty$ (asymmetric round-half-up)**: cộng hằng số `2^(S-1)` rồi dịch phải số học `S` bit (giữ bit dấu — arithmetic right shift).
- **Công thức toán học & VHDL** (khớp tuyệt đối từng bit với toán tử `>>` trên số nguyên có dấu của Python!):
  ```vhdl
  -- Với S = 15 (L0, L2) thì ROUND_CONST = to_signed(16384, 48)
  -- Với S = 16 (L1)     thì ROUND_CONST = to_signed(32768, 48)
  rounded := shift_right(acc + ROUND_CONST, S);
  ```
- **Xử lý số âm và điểm giữa (`0.5`) — Ví dụ minh họa với `S = 2` (`2^S = 4`, `ROUND_CONST = 2`)**:
  - `+5` (`+1,25`): `shift_right(5 + 2, 2) = shift_right(7, 2) = +1`
  - `+6` (`+1,50`, điểm giữa dương): `shift_right(6 + 2, 2) = shift_right(8, 2) = +2` (làm tròn lên `+\infty`)
  - `-5` (`-1,25`): `shift_right(-5 + 2, 2) = shift_right(-3, 2) = -1`
  - `-6` (`-1,50`, điểm giữa âm): `shift_right(-6 + 2, 2) = shift_right(-4, 2) = -1` (làm tròn về `+\infty`)
  - `-7` (`-1,75`): `shift_right(-7 + 2, 2) = shift_right(-5, 2) = -2`
  - Lưu ý quan trọng: vì `ieee.numeric_std.shift_right` trên kiểu `signed` là dịch phải số học (chia lấy phần nguyên sàn $\lfloor x / 2^S \rfloor$), biểu thức `shift_right(acc + 2^(S-1), S)` **không cần nhánh `if acc < 0`** mà vẫn khớp 100% với Python `(acc + (1 << (S - 1))) >> S`!

### Bước 4 — ReLU và Bão hòa về Signed 16-bit (cho lớp ẩn L0, L1, L2)
```vhdl
if rounded < 0 then
    act_out_s16 := to_signed(0, 16);        -- ReLU: kẹp giá trị âm về 0x0000
elsif rounded > 32767 then
    act_out_s16 := to_signed(32767, 16);    -- Bão hòa dương: kẹp về 0x7FFF (không wrap-around!)
else
    act_out_s16 := resize(rounded, 16);     -- Giữ nguyên giá trị trong [0, 32767]
end if;
```
> **Lưu ý tính tương đương**: Với mọi `acc < 0`, ta luôn có `acc + 2^(S-1) < 2^S` nên `rounded <= 0`, do đó `ReLU(round_half_up(acc))` tương đương hoàn toàn với việc kiểm tra `acc < 0` trước. Thứ tự chuẩn quy ước là `Làm tròn+Dịch -> ReLU -> Bão hòa`.

### Bước 5 — Quyết định bit tại lớp cuối (Layer 3)
- **Điểm quyết định thống nhất**: xét dấu trực tiếp trên **bộ tích lũy 48-bit nguyên vẹn `acc`** của Layer 3 (không dịch, không làm tròn để tránh sai lệch tại ranh giới `0`):
  $$\text{bit} = \begin{cases} \text{'1'} & \text{nếu } \text{acc} \ge 0 \\ \text{'0'} & \text{nếu } \text{acc} < 0 \end{cases}$$
- **Trong VHDL** (chỉ tốn 1 cổng NOT trên bit dấu MSB):
  ```vhdl
  bit_out := not acc(47);  -- '1' khi acc >= 0, '0' khi acc < 0
  ```

---

## 4. Định dạng tệp ROM và quy tắc đánh địa chỉ

Tất cả các tệp ROM nằm trong thư mục `rom/`, ghi theo **mã hex bù hai viết hoa, mỗi dòng đúng 1 từ, không có dòng tiêu đề hay chú thích** (đọc trực tiếp bằng `hread` trong `std.textio` / `ieee.std_logic_textio` hoặc khởi tạo BRAM Vivado).

### Bảng danh mục tệp ROM

| Tệp ROM | Loại | Kích thước gốc | Số dòng (Depth) | Độ rộng từ | Số ký tự Hex | Định dạng | Công thức địa chỉ (0-based) |
| --- | :---: | :---: | ---: | :---: | :---: | :---: | --- |
| `w0_rom.hex` | Trọng số L0 | `(600, 128)` | `76.800` | `16 bit` | `4` | `Q2.14` | `addr = out_n * 128 + in_j` |
| `b0_rom.hex` | Bias L0 | `(600,)` | `600` | `32 bit` | `8` | `Q6.26` | `addr = out_n` |
| `w1_rom.hex` | Trọng số L1 | `(304, 600)` | `182.400` | `16 bit` | `4` | `Q2.14` | `addr = out_n * 600 + in_j` |
| `b1_rom.hex` | Bias L1 | `(304,)` | `304` | `32 bit` | `8` | `Q7.25` | `addr = out_n` |
| `w2_rom.hex` | Trọng số L2 | `(8, 120, 304)` | `291.840` | `16 bit` | `4` | `Q3.13` | `addr = (br * 120 + out_n) * 304 + in_j` |
| `b2_rom.hex` | Bias L2 | `(8, 1, 120)` | `960` | `32 bit` | `8` | `Q10.22` | `addr = br * 120 + out_n` |
| `w3_rom.hex` | Trọng số L3 | `(8, 16, 120)` | `15.360` | `16 bit` | `4` | `Q1.15` | `addr = (br * 16 + out_n) * 120 + in_j` |
| `b3_rom.hex` | Bias L3 | `(8, 1, 16)` | `128` | `32 bit` | `8` | `Q10.22` | `addr = br * 16 + out_n` |

- **Tổng dung lượng ROM**:
  - Trọng số: `566.400 × 16 bit = 9.062.400 bit ≈ 1.133 KB` (~252 khối BRAM36K hoặc ~126 khối URAM nếu tổng hợp toàn bộ trên chip).
  - Bias: `1.992 × 32 bit = 63.744 bit ≈ 8 KB` (~2 khối BRAM36K).
  - *Lưu ý cho Thành viên 3 khi chọn mã FPGA trong Vivado*: Do toàn bộ trọng số 16-bit cần ~254 khối BRAM36K, nên chọn mã FPGA có đủ BRAM (ví dụ **Artix-7 `xc7a200t`** có 365 BRAM36K, **Kintex-7 `xc7k325t`** có 445 BRAM36K, hoặc **Zynq-7000 `xc7z045`** có 545 BRAM36K; tránh các mã nhỏ như `xc7a35t` chỉ có 50 BRAM36K!).

---

## 5. Định dạng tệp vector kiểm thử & tệp truy vết trung gian

Thư mục `vectors/` chứa trọn bộ **16 symbol kiểm thử và hồi quy** (đánh chỉ số `0..15`):

1. **`vectors_input.hex`** (`2.048` dòng = `16 × 128` dòng):
   - Mỗi dòng là **1 số signed 16-bit hex (4 ký tự viết hoa)** ở định dạng `Q4.12`.
   - Symbol `s` (`0..15`) chiếm đúng 128 dòng liên tiếp từ dòng `s*128 + 1` đến `(s+1)*128` theo thứ tự `Re(Y_0), Im(Y_0), ..., Re(Y_63), Im(Y_63)`.
2. **`vectors_expected.txt`** (`16` dòng):
   - Mỗi dòng là chuỗi nhị phân đúng **112 ký tự `'0'`/`'1'**, tương ứng 112 bit dữ liệu đầu ra kỳ vọng từ mô hình Python fixed-point (`bit[0]` ở bên trái nhất, ứng với `std_logic_vector(0 to 111)` hoặc `bit[k]` = ký tự thứ `k`).
3. **`vectors_expected_128.txt`** (`16` dòng):
   - Chuỗi nhị phân **128 ký tự `'0'`/`'1'**, gồm đủ 16 đầu ra của cả 8 nhánh (kể cả 16 bit pilot) để đối chiếu nếu cần.
4. **`vectors_tx_bits.txt`**:
   - Chứa bit phát gốc 112 bit (tách riêng khỏi `vectors_expected.txt`) của các symbol OFDM thực tế để tính BER.
5. **`demo_trace.txt` & `demo_trace.json`**:
   - Chứa **toàn bộ giá trị trung gian** cho **Symbol 0 (`demo_h1_noiseless`)**: 128 đầu vào `x_q`, 600 giá trị `acc` & `act` của L0, 304 giá trị của L1, `8×120` giá trị của L2, và 128 logit `acc` của L3 (kèm dạng số nguyên, hex 48-bit, hex 16-bit và quy đổi float). Nếu testbench VHDL sai bit ở Symbol 0, Thành viên 3 chỉ cần in `L0[0..5]`, `L1[0..5]`, `L2[br=0, 0..5]`, `L3[0..15]` và so trực tiếp với `demo_trace.txt` để tìm đúng tầng bị lệch!

### Danh sách 16 vector kiểm thử & hồi quy (`vectors_meta.json`)

| Idx | Tên ca kiểm thử | Nhóm | Mục đích kiểm chứng phần cứng |
| :---: | --- | :---: | --- |
| `0` | `demo_h1_noiseless` | Demo | Vector demo từ TV1 (`h=[1]`, không nhiễu), khớp 112/112 bit phát; có `demo_trace` đầy đủ |
| `1..5` | `ofdm_test_snr5..25dB` | OFDM Test | 5 symbol OFDM thực từ tập kênh test `301–400` ở 5, 10, 15, 20, 25 dB |
| `6` | `regression_all_negative_inputs` | Số âm | Cả 128 đầu vào đều âm — kiểm tra mở rộng dấu và MAC số âm |
| `7` | `regression_int16_min_max_corner` | Góc biên | Chứa đủ biên int16 `-32768 (0x8000)`, `-1 (0xFFFF)`, `+1`, `+32767 (0x7FFF)` |
| `8` | `regression_near_zero_positive` | Sát ngưỡng | Symbol 5 dB có logit dương nhỏ nhất `acc3 = +2.642` (`+0,00063` ≥ 0 → bit `1`) |
| `9` | `regression_near_zero_negative` | Sát ngưỡng | Symbol 5 dB có logit âm nhỏ nhất `acc3 = -561` (`-0,00013` < 0 → bit `0`) |
| `10` | `regression_near_zero_both_sides` | Sát ngưỡng | Symbol chứa đồng thời logit sát 0 ở cả hai phía dương và âm |
| `11` | `regression_saturation_scaled_ofdm` | Bão hòa | Kích hoạt bão hòa `+32767` ở **cả 3 lớp ẩn** (`L0: 3, L1: 6, L2: 1`) |
| `12` | `regression_saturation_max_aligned` | Bão hòa | Bão hòa nặng trên cả 3 lớp ẩn (`L0: 27, L1: 77, L2: 1`) |
| `13` | `regression_saturation_alternating` | Bão hòa | Đầu vào xen kẽ `+28000/-28000`, vừa bão hòa vừa kẹp ReLU âm |
| `14` | `regression_all_zero_bias_check` | Sanity | Toàn bộ đầu vào `0x0000` — kiểm tra nạp Bias ROM, dịch/làm tròn và ReLU thuần |
| `15` | `regression_asymmetric_ramp_order` | Thứ tự | Dốc tăng dần `-4096..+4032` — phát hiện ngay lỗi đảo thứ tự I/Q, địa chỉ ROM hay nhánh |

---

## 6. Giao thức nạp symbol & gợi ý giao diện RTL cho Thành viên 3

Đề xuất cổng giao diện top-level VHDL (`ofdm_dnn_detector`) đơn giản, chuẩn đồng bộ 1 clock:

```vhdl
entity ofdm_dnn_detector is
    port (
        clk       : in  std_logic;
        rst       : in  std_logic;                          -- đồng bộ, mức cao
        in_valid  : in  std_logic;                          -- '1' khi nạp 1 mẫu I/Q
        in_ready  : out std_logic;                          -- '1' khi sẵn sàng nhận 128 mẫu
        in_data   : in  std_logic_vector(15 downto 0);      -- signed Q4.12 (x[0] -> x[127])
        out_valid : out std_logic;                          -- xung 1 chu kỳ khi đủ 112 bit
        out_bits  : out std_logic_vector(0 to 111)          -- 112 bit dữ liệu (bit 0 = MSB trái)
    );
end entity;
```

- **Trình tự hoạt động cho 1 symbol**:
  1. Khi `in_ready = '1'`, testbench lần lượt cấp 128 từ từ `vectors_input.hex` khi `in_valid = '1'` (1 từ/chu kỳ, hoặc theo handshake `in_valid and in_ready`).
  2. Sau mẫu thứ 128 (`x[127]`), `in_ready` hạ xuống `'0'`, FSM tuần tự tính `L0 → L1 → L2 (8 nhánh) → L3 (8 nhánh)` dùng 1 bộ MAC chia sẻ (48-bit accumulator).
  3. **Ước lượng số chu kỳ tính toán với 1 bộ MAC tuần tự**:
     - `L0`: `600 × 128 = 76.800` chu kỳ MAC
     - `L1`: `304 × 600 = 182.400` chu kỳ MAC
     - `L2`: `8 × 120 × 304 = 291.840` chu kỳ MAC
     - `L3`: `8 × 16 × 120 = 15.360` chu kỳ MAC (hoặc `8 × 14 × 120 = 13.440` nếu bỏ qua 16 bit pilot)
     - **Tổng**: `≈ 566.400` chu kỳ MAC (+ vài nghìn chu kỳ nạp/overhead FSM/pipeline; ở tần số 100 MHz tương đương `≈ 5,7 ms/symbol`). Testbench nên đặt giới hạn timeout khoảng `650.000` chu kỳ/symbol.
  4. Khi hoàn tất, module bật `out_valid = '1'` trong 1 chu kỳ với `out_bits` hợp lệ, sau đó quay về trạng thái sẵn sàng nhận symbol tiếp theo (`in_ready = '1'`).
- **Tối ưu bộ đệm trung gian (Activation SRAM/BRAM)**:
  - Buffer đầu vào: `128 × 16 bit`
  - Buffer sau L0: `600 × 16 bit`
  - Buffer sau L1: `304 × 16 bit`
  - Buffer sau L2: vì 8 nhánh độc lập, **chỉ cần bộ đệm `120 × 16 bit` cho 1 nhánh** (tính xong L2 của nhánh `b` thì tính ngay L3 của nhánh `b`, ghi 14 bit dữ liệu vào thanh ghi `out_bits(b*14 to b*14+13)`, rồi tái sử dụng buffer 120 từ cho nhánh `b+1`!).
