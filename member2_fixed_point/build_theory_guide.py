"""Build detailed Theory-Mapping & Defense Preparation Guide (.md and .docx).

Maps every syntax construct, arithmetic choice, hardware architecture decision,
and verification method in Member 2 (Thành)'s work directly to the exact lecture
files and slide numbers in `C:\\Users\\DELL\\Downloads\\Slides VHDL` (Lectures 1..8,
Dr. Võ Lê Cường), plus a module-by-module Python code explanation and 15 oral
defense Q&As with live demo commands.
"""

from pathlib import Path

from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls
from docx.shared import Cm, Pt, RGBColor

from build_word_report import (
    DARK,
    FONT_BODY,
    MUTED,
    NAVY,
    ORANGE,
    TEAL,
    add_bullet,
    add_callout,
    add_code_block,
    add_heading_1,
    add_heading_2,
    add_heading_3,
    add_page_number_field,
    add_para,
    add_styled_table,
)


BASE_DIR = Path(__file__).resolve().parent
REPORTS_DIR = BASE_DIR / "reports"


QUICK_MAP = [
    ["Số có dấu bù hai & định dạng Qm.f", "Lecture1_Cuong.pdf (Sl. 6)", "quantize.py (select_frac_bits, quantize_tensor_signed); fixed_model.py (twos_complement_to_int)"],
    ["HW-SW Co-design & 10% design / 90% validation", "Lecture1_Cuong.pdf (Sl. 17–18, 21)", "Phân công Python (hiệu chuẩn/kiểm chứng) + VHDL; bộ verify_handover.py (7/7 check)"],
    ["Kiến trúc FPGA (LUT, FF, DSP48, BRAM) & Moore FSM", "Lecture1_Cuong.pdf (Sl. 29–37)", "fixed_point_spec.md mục 4 & 6 (BRAM36K, acc 48b DSP48, fsm_controller 7 trạng thái)"],
    ["Biểu diễn số Hex/Nhị phân & độ rộng từ", "Lecture2_Cuong.pdf (Sl. 6–7)", "export_vectors.py (write_hex_rom: 4 hex 16b, 8 hex 32b); fixed_model.py (int_to_twos_complement_hex)"],
    ["Vector, Bit-select, Array & Memory", "Lecture2_Cuong.pdf (Sl. 13–17)", "fixed_point_spec.md mục 3 (not acc(47)), mục 4 (mảng ROM 1D); vectors_input.hex"],
    ["Parameter / Localparam & Phân cấp module + Overflow", "Lecture2_Cuong.pdf (Sl. 18–19, 28–36)", "quantize.py (min_acc_bits < 48); fixed_point_spec.md (tham số S, FAN_IN, 6 module con)"],
    ["Testbench, DUT, $display/$monitor & Kiểm thử hồi quy", "lecture3_Cuong.ppt/.pdf (Sl. 7–17)", "export_vectors.py (16 vector: -32768, sát 0, bão hòa); verify_handover.py (extra bits int64)"],
    ["Ghép vector {}, mở rộng dấu & Dịch số học (>>> vs >>)", "lecture3_Cuong.ppt/.pdf (Sl. 32–37)", "fixed_model.py ((acc + 2^(S-1)) >> S); VHDL shift_right(acc + ROUND_CONST, S)"],
    ["Mạch MAC 16×16 & Toán tử điều kiện (? :) = Mux 2:1", "lecture3_Cuong.ppt/.pdf (Sl. 39–42)", "fixed_model.py (infer_int MAC + ReLU/Sat); fixed_point_spec.md (Mux kẹp [0, 32767])"],
    ["Flip-Flop, Blocking (=) vs Non-blocking (<=), Tránh Latch", "lecture4_Cuong.ppt/.pdf (Sl. 11–25, 32–34)", "fixed_point_spec.md mục 3 (đầy đủ nhánh if/elsif/else trong round_relu_sat)"],
    ["Counter, Shifter giữ dấu & FSM 2 khối + Counter", "lecture5_Cuong.ppt/.pdf (Sl. 4–6, 10–19)", "fixed_point_spec.md mục 6 (fsm_controller + in_cnt/out_cnt/br_cnt, dịch giữ dấu)"],
    ["File I/O ($fopen, $fscanf), Phần mềm sinh vector & $readmemh", "lecture6.ppt/.pdf (Sl. 11–19, 22–34)", "export_vectors.py sinh vectors_input.hex + vectors_expected.txt + 8 tệp ROM .hex"],
    ["Thứ tự ưu tiên tổng hợp & Timing/Area/Power", "lecture7_Cuong.ppt/.pdf (Sl. 2–7, 17–22, 40)", "Ưu tiên Functionality (bit-exact) → Timing (không tràn, bỏ shift L3) → Area (1 MAC)"],
    ["Loop Unrolling vs FSM+Counter & Multi-Cycle Shared MAC", "lecture8_Cuong.ppt/.pdf (Sl. 3–12, 27–33)", "Thay 566.400 phép nhân bằng 1 MAC tuần tự chia sẻ (giảm ~3× diện tích)"],
    ["Late-Arriving Signals, Logic Reorganization & Tách FF", "lecture8_Cuong.ppt/.pdf (Sl. 39–54)", "Tiền đồng bộ bias 32-bit vào đơn vị tích; loại bộ dịch ở L3 (not acc(47))"],
]


LECTURES_DETAIL = [
    {
        "title": "1. Lecture 1 — Tổng quan thiết kế số, HDL, FPGA & FSM (Lecture1_Cuong.pdf)",
        "items": [
            (
                "Slide 6 (Number representations: unsigned, signed, 2's complement)",
                "Slide nhấn mạnh nền tảng bắt buộc của mạch số là biểu diễn số nguyên có dấu dạng bù hai (two's complement).",
                "Trong quantize.py (select_frac_bits, quantize_tensor_signed) và fixed_model.py (twos_complement_to_int), toàn bộ dữ liệu I/Q đầu vào (Q4.12), trọng số 16-bit (Q2.14, Q3.13, Q1.15), bias 32-bit và bộ tích lũy 48-bit đều dùng chuẩn bù hai thống nhất, biểu diễn [-2^(W-1), 2^(W-1)-1].",
                "Khi thầy hỏi: 'Tại sao không dùng sign-magnitude hay số thực float trên FPGA?' → Trả lời theo Slide 6: phép cộng/nhân bù hai dùng chung phần cứng cộng (adder) tự nhiên cho cả số âm và dương, tránh phải kiểm tra dấu phức tạp trước khi cộng, khớp trực tiếp thanh ghi DSP48.",
            ),
            (
                "Slides 12–18 (Digital circuit in wireless communication & HW-SW Co-design)",
                "Slide 15 minh họa mạch số trong hệ thống truyền thông không dây; Slides 17–18 trình bày phương pháp Hardware-Software Co-design và đánh đổi giữa lập trình linh hoạt, hiệu năng và chi phí.",
                "Nhóm chia rõ ranh giới HW-SW Co-design: phần mềm Python (TV1 train Float32 + TV2 hiệu chuẩn Qm.f, lượng tử hóa, sinh ROM & vector) chạy ngoại tuyến; phần cứng FPGA VHDL (TV3) chỉ thực thi suy luận số nguyên thuần theo đặc tả cố định.",
                "Khi thầy hỏi: 'Vai trò của phần mềm Python của em trong hệ thống phần cứng là gì?' → Trả lời theo Slides 17–18: đây là bước tiền xử lý và chuẩn hóa mô hình cố định dấu phẩy trong HW-SW Co-design, giúp phần cứng không phải tính log/sqrt/chia hay định dạng động.",
            ),
            (
                "Slide 21 (Simulating/Validating HDL: '10% design, 90% validation')",
                "Slide khẳng định tỷ lệ vàng trong thiết kế số công nghiệp: chỉ 10% thời gian viết mạch, 90% thời gian dành cho mô phỏng và kiểm chứng.",
                "Phần lớn công sức của TV2 tập trung vào kiểm chứng: đánh giá trên 250.000 symbol (28 triệu bit) ở evaluate_fixed.py, tạo 16 vector góc biên ở export_vectors.py, demo_trace.txt từng neuron ở 4 lớp và verify_handover.py (7/7 kiểm chứng tự động).",
                "Khi thầy hỏi: 'Tại sao lại tạo tới 16 vector và demo_trace dài hàng nghìn dòng?' → Dẫn Slide 21: kiểm chứng chiếm 90% công sức để đảm bảo không lọt lỗi góc biên (số âm, -32768, sát ngưỡng 0, bão hòa) trước khi tổng hợp FPGA.",
            ),
            (
                "Slides 29–37 (FPGAs: LUT/Memory, Moore/Mealy FSM)",
                "Slide 32 giải thích FPGA cấu tạo từ khối logic/LUT và bộ nhớ nhỏ liên kết qua mạng nối khả trình; Slides 34–37 phân biệt Moore FSM (ngõ ra chỉ phụ thuộc trạng thái hiện tại, đồng bộ clock) và Mealy FSM.",
                "Trong fixed_point_spec.md mục 4 & 6, TV2 tính toán dung lượng bộ nhớ cần thiết (~254 khối BRAM36K cho 566.400 trọng số 16b + 1.992 bias 32b), khuyến nghị mã FPGA đủ BRAM (xc7a200t/xc7k325t/xc7z045) và thiết kế giao thức điều phối kiểu Moore FSM.",
                "Khi thầy hỏi: 'Tại sao không dùng xc7a35t trên kit Basys3?' → Dẫn Slide 32 & bảng dung lượng ROM: xc7a35t chỉ có 50 BRAM36K, không chứa nổi 9,06 Mbit trọng số (~254 BRAM36K), nên phải chọn Artix-7 xc7a200t (365 BRAM36K) trở lên.",
            ),
        ],
    },
    {
        "title": "2. Lecture 2 — Cú pháp cơ bản, Vector, Arrays, Parameters & Phân cấp (Lecture2_Cuong.pdf)",
        "items": [
            (
                "Slides 6–7 (Numbers in Verilog: Hex/Binary formatting & width)",
                "Trình bày cách biểu diễn hằng số có độ rộng bit xác định và định dạng hex/nhị phân trong HDL.",
                "Trong export_vectors.py (write_hex_rom) và fixed_model.py (int_to_twos_complement_hex), mọi trọng số 16-bit được định dạng cố định 4 ký tự hex viết hoa (`(val & 0xFFFF):04X`), mọi bias 32-bit dài 8 ký tự hex (`(val & 0xFFFFFFFF):08X`), không tiêu đề để đọc thẳng vào HDL.",
                "Khi thầy hỏi: 'Tại sao số âm -1 trong w0_rom.hex lại ghi là FFFF?' → Dẫn Slide 6 Lecture 2 + Slide 6 Lecture 1: 4 ký tự hex tương ứng đúng vector 16-bit `16'hFFFF` biểu diễn -1 trong hệ bù hai.",
            ),
            (
                "Slides 13–17 (Nets, Registers, Vectors, Bit-select, Arrays & Memories)",
                "Slide 15–16 giải thích vector là bus nhiều bit và cách cắt chọn 1 bit đơn lẻ hoặc dải bit; Slide 17 giải thích mảng bộ nhớ (Memories).",
                "Trong fixed_point_spec.md, bộ tích lũy là vector có dấu 48-bit `signed(47 downto 0)`. Quyết định ở Layer 3 chỉ cắt đúng bit MSB `acc(47)` (`not acc(47)`). Các tệp `w0..w3_rom.hex` ánh xạ mảng trọng số 2D/3D thành mảng bộ nhớ 1D qua công thức địa chỉ tuyến tính.",
                "Khi thầy hỏi: 'Làm sao đọc được bit dấu hoặc tách 112 bit từ 128 đầu ra?' → Dẫn Slides 16–17: dùng bit-select `acc(47)` để kiểm tra `acc >= 0`, và mảng 1D đánh địa chỉ tuyến tính `addr = out_n * fan_in + in_j` để tổng hợp thành Block RAM.",
            ),
            (
                "Slides 18–19 & 28–36 (Parameters, Localparam, Hierarchy & Overflow detection)",
                "Slides 18–19 khuyến khích dùng `parameter`/`localparam` thay vì hard-code; Slides 28–33 hướng dẫn phân cấp module và Slide 33 lấy ví dụ phát hiện tràn số (Detecting overflow).",
                "Trong quantize.py, TV2 tính toán chính xác `acc_min_bits_overflow_free` (39, 41, 40, 38 bit) và kiểm tra chống tràn ở runtime (`_check_acc_bounds` trong fixed_model.py); đặc tả chia top `ofdm_dnn_detector` thành 6 module con tham số hóa `FAN_IN`, `SHIFT_S`, `ROUND_CONST`.",
                "Khi thầy hỏi: 'Làm sao chắc chắn bộ cộng 48-bit không bao giờ tràn?' → Chứng minh theo toán học: |acc|max = |b| + FAN_IN × 2^15 × 2^15 cần tối đa 41 bit có dấu (tại L1 với FAN_IN=600) < 48 bit.",
            ),
        ],
    },
    {
        "title": "3. Lecture 3 — Testbench, Simulator, Phép toán số học & Dataflow (lecture3_Cuong.ppt/.pdf)",
        "items": [
            (
                "Slides 7–17 (Testbench Basics, Exhaustive vs Regression, Loop Wrap-Around)",
                "Slide 7–13 mô tả cấu trúc testbench không cổng bọc quanh DUT; Slides 14–17 cảnh báo bẫy tràn biến đếm vòng lặp (extra bit to prevent wrap-around) khi sinh vector kiểm thử.",
                "Vì không gian đầu vào 128 × 16-bit = 2^2048 không thể kiểm vét cạn (exhaustive), TV2 dùng kiểm thử định hướng (directed regression) gồm 16 symbol phủ đủ biên. Riêng trong fixed_model.py, mọi phép tính trung gian đều ép kiểu `np.int64` (dư dả bit như 'extra bit' ở Slide 15) để phép kiểm chứng không bị wrap-around.",
                "Khi thầy hỏi: 'Tại sao testbench chỉ dùng 16 vector chứ không test hết?' → Dẫn Slide 14: vét cạn chỉ khả thi với 8–9 bit đầu vào; với 2048 bit đầu vào của OFDM-DNN phải dùng tập hồi quy phủ các ca góc biên kết hợp đo BER thống kê trên 250.000 symbol.",
            ),
            (
                "Slides 32–37 (Concatenation {}, Sign Extension & Arithmetic Shift >>> vs >>)",
                "Slide 34 minh họa nhân bản bit dấu trong ghép vector `{}` để mở rộng dấu; Slide 37 phân biệt rõ dịch logic (`>>` chèn 0) và dịch số học (`>>>` giữ bit dấu).",
                "Đây là nền tảng cốt lõi của Bước 3 trong fixed_model.py (`(acc + offset) >> s`) và VHDL (`shift_right(acc + ROUND_CONST, S)` trên kiểu `signed`). Nếu dùng nhầm dịch logic trên số âm, bit dấu '1' sẽ bị đẩy thành '0' làm sai lệch hoàn toàn giá trị âm!",
                "Khi thầy hỏi: 'Điểm khác nhau giữa dịch >> và >>> (hoặc shift_right trên unsigned vs signed) trong code của em?' → Dẫn Slide 37: dịch số học bảo toàn bit dấu (arithmetic shift), tương đương chia cho 2^S làm tròn xuống sàn trên số nguyên có dấu, nhờ đó xử lý thống nhất cả số dương lẫn âm.",
            ),
            (
                "Slides 39–42 (32-bit MAC Unit & Conditional Operator ? : = 2:1 Mux)",
                "Slides 39–40 thiết kế khối Multiply-Accumulate (MAC) và kiểm tra bit overflow; Slides 41–42 chứng minh toán tử điều kiện lồng nhau tương đương chuỗi Mux 2:1 trong phần cứng.",
                "Khối `mac_unit_48b` kế thừa trực tiếp mô hình MAC Slide 39–40 nhưng nâng lên `16 × 16 → 48-bit` có dấu. Khối `round_relu_sat` chính là chuỗi Mux 2:1 lồng nhau (Slide 41–42): kiểm tra `rounded < 0 ? 0 : (rounded > 32767 ? 32767 : rounded[15:0])`.",
                "Khi thầy hỏi: 'Câu lệnh ReLU và bão hòa trong Python tổng hợp ra phần cứng gì?' → Dẫn Slide 41–42: tổng hợp thành 2 bộ so sánh dấu/ngưỡng nối với chuỗi Mux 2:1.",
            ),
        ],
    },
    {
        "title": "4. Lecture 4 — Behavioral Modeling, Flip-Flop, Blocking vs Non-Blocking & Latch (lecture4_Cuong.ppt/.pdf)",
        "items": [
            (
                "Slides 11–16 (D-Flip-Flop, Synchronous/Asynchronous Reset, Enable Flop)",
                "Phân tích cách code tạo Flip-Flop chuẩn có reset đồng bộ hoặc bất đồng bộ và chân enable.",
                "Trong đặc tả giao diện `ofdm_dnn_detector` (fixed_point_spec.md mục 6), thiết kế chọn `rst` đồng bộ mức cao để phù hợp chuẩn Xilinx Vivado/BRAM (khuyến khích synchronous reset cho DSP48 và Block RAM) và chân `in_valid` đóng vai trò enable ghi vào `input_buffer`.",
                "Khi thầy hỏi: 'Tại sao nên dùng reset đồng bộ cho module có DSP48 và BRAM?' → Dẫn Slide 13 & tài liệu FPGA: thanh ghi nội bên trong khối DSP48 và BRAM của Xilinx hỗ trợ reset đồng bộ trực tiếp mà không tốn thêm LUT logic bên ngoài.",
            ),
            (
                "Slides 17–25 & 32–34 (Blocking = vs Non-Blocking <=, if...else Synthesis & Avoiding Latches)",
                "Slide 18–25 nhấn mạnh quy tắc sống còn (Cummings SNUG): dùng Blocking (`=`) cho mạch tổ hợp, Non-Blocking (`<=`) cho mạch tuần tự; Slide 33–34 chỉ rõ `if...else` thiếu nhánh sẽ sinh Latch ngoài ý muốn.",
                "Trong đặc tả khối tổ hợp `round_relu_sat`, TV2 viết đầy đủ cả 3 nhánh `if rounded < 0 ... elsif rounded > 32767 ... else ... end if;` để đảm bảo công cụ tổng hợp tạo ra mạch tổ hợp Mux thuần túy, tuyệt đối không tạo Latch.",
                "Khi thầy hỏi: 'Nếu quên nhánh else trong bộ bão hòa thì phần cứng bị gì?' → Dẫn Slide 34: tín hiệu `act_out` phải giữ giá trị cũ khi nằm trong [0, 32767], công cụ tổng hợp sẽ sinh Latch gây lỗi timing và giữ trạng thái sai.",
            ),
        ],
    },
    {
        "title": "5. Lecture 5 — Counters, Shifters & State Machine Coding (lecture5_Cuong.ppt/.pdf)",
        "items": [
            (
                "Slides 4–6 & 10 (Counters with Reset/Enable & Arithmetic Shifter)",
                "Slides 4–6 mô tả chuẩn bộ đếm 2 khối (tổ hợp tính `nxt_cnt` + FF lưu `cnt`); Slide 10 trình bày Shifter dùng `{Data_Out[3], Data_Out[3:1]}` để dịch phải giữ bit dấu.",
                "Cơ chế dịch phải S∈{15,16,15} của `round_relu_sat` áp dụng nguyên lý nhân bản bit dấu ở Slide 10 (trong VHDL `shift_right` trên `signed` làm tự động). `fsm_controller` dùng các bộ đếm `in_cnt`, `out_cnt`, `br_cnt` có reset/enable chuẩn Slide 4–5.",
                "Khi thầy hỏi: 'Tại sao không dùng dịch bit cố định một kiểu cho cả 4 lớp?' → Vì mỗi lớp có phân bố biên độ khác nhau (L0: Q5.11, L1: Q7.9, L2: Q9.7), nên cần hệ số dịch riêng S = 15, 16, 15 để tận dụng tối đa 15 bit phần dương (0..32767).",
            ),
            (
                "Slides 14–19 (SM Coding Guidelines & SM Interacting with Counter/Timer)",
                "Slide 18 nêu 3 nguyên tắc vàng viết FSM (tách thanh ghi trạng thái `<=`, gán giá trị mặc định cho `nxt_state` và ngõ ra); Slide 19 chỉ cách FSM tương tác với Counter để giữ trạng thái theo số chu kỳ xác định.",
                "`fsm_controller` của `ofdm_dnn_detector` tuân thủ đúng Slide 18–19: thanh ghi trạng thái tuần tự 7 pha (`IDLE → LOAD_IQ → L0 → L1 → L2 → L3 → DONE`) phối hợp với các bộ đếm chỉ số nơ-ron `in_cnt` (0..fan_in-1), `out_cnt` (0..fan_out-1) và `br_cnt` (0..7) để đếm đủ 566.400 chu kỳ.",
                "Khi thầy hỏi: 'FSM làm sao biết khi nào chuyển từ L0 sang L1?' → Dẫn Slide 19: FSM kiểm tra cờ hoàn tất của bộ đếm lồng (`in_cnt == 127` và `out_cnt == 599`) tương tự cơ chế `tm_eq_3ms` trong Slide 19.",
            ),
        ],
    },
    {
        "title": "6. Lecture 6 — Testbench File I/O, $readmemh & Tasks/Functions (lecture6.ppt/.pdf)",
        "items": [
            (
                "Slides 11–17 (File I/O — Software-Generated Stimulus & Expected Output)",
                "Slide 11 chỉ rõ quy trình chuẩn công nghiệp: dùng chương trình phần mềm (C/Python) sinh ra 1 file chứa input và 1 file chứa expected output, rồi testbench HDL đọc tự động bằng `$fopen`, `$fscanf`, `$fgets` (hoặc `readline`/`hread` trong VHDL `std.textio`).",
                "Đây chính là lý do ra đời của `export_vectors.py`! Script Python sinh cặp file chuẩn `vectors_input.hex` và `vectors_expected.txt` (kèm `demo_trace.txt`) theo đúng kiến trúc Slide 11.",
                "Khi thầy hỏi: 'Testbench kiểm tra đúng sai 112 bit bằng cách nào nếu không hard-code?' → Mở Slide 11 Lecture 6: dùng File I/O nạp cặp input/expected được Python sinh sẵn, tự động in PASS/FAIL cho cả 16 symbol.",
            ),
            (
                "Slides 18–19 (Loading Memory Data From Files — $readmemh)",
                "Slide 18–19 hướng dẫn nạp nội dung ROM/RAM từ tệp hex bằng `$readmemh(\"<file_name>\", mem)` (hoặc `hread` trong hàm khởi tạo ROM VHDL).",
                "8 tệp `w0..w3_rom.hex` và `b0..b3_rom.hex` trong thư mục `rom/` được thiết kế đúng định dạng Slide 19: mỗi dòng đúng 1 từ hex bù hai, không có header hay comment, sẵn sàng nạp trực tiếp vào mảng ROM của cả Verilog lẫn VHDL.",
                "Khi thầy hỏi: 'Làm sao nạp hơn nửa triệu trọng số vào mô phỏng và FPGA?' → Mở Slide 19: định dạng `.hex` 1 từ/dòng tương thích trực tiếp với `$readmemh` (Verilog) và `readline`/`hread` (VHDL) khi khởi tạo mảng hằng/BRAM.",
            ),
            (
                "Slides 22–34 (Functions & Tasks in Testbenches)",
                "Slide 22–26 giải thích `function` (tổ hợp, trả về 1 giá trị, không trễ); Slides 27–34 giải thích `task` (gói thủ tục có clock/timing như nạp 1 symbol hoặc kiểm tra kết quả).",
                "Trong testbench bàn giao cho Thành viên 3 (và kiểm thử Python trong `verify_handover.py`), các thao tác lặp lại được tách rõ: hàm chuyển đổi bù hai/làm tròn (`function`) và thủ tục nạp 128 mẫu I/Q theo handshake `in_valid/in_ready` + so sánh 112 bit (`task` / `procedure`).",
                "Khi thầy hỏi: 'Khi viết testbench nạp 16 symbol, phần nạp dữ liệu nên viết bằng function hay task/procedure?' → Dẫn Slide 22 vs 28: phải dùng `task` (Verilog) hoặc `procedure` (VHDL) vì thao tác nạp 128 chu kỳ có chờ `@(posedge clk)` / `wait until rising_edge(clk)`, điều mà `function` không được phép chứa.",
            ),
        ],
    },
    {
        "title": "7. Lecture 7 — Tổng hợp (Synthesis), Ràng buộc Timing & Đánh đổi (lecture7_Cuong.ppt/.pdf)",
        "items": [
            (
                "Slides 2–3 & 26 (Synthesis Priorities: Functionality → Timing → Area → Power)",
                "Slide 2–3 nêu thứ tự ưu tiên bất biến của tổng hợp: (1) Đúng chức năng (Boolean & Sequential correct, không latch) → (2) Timing → (3) Area → (4) Power.",
                "TV2 tuân thủ tuyệt đối thứ tự này: ưu tiên hàng đầu là bit-exact với mô hình số nguyên (`Functionality`: BER 1,2269% vs Float32 1,2267%, 7/7 PASS); tiếp theo đảm bảo độ trễ đường tổ hợp ngắn (Timing) và chỉ dùng 1 bộ MAC (Area).",
                "Khi thầy hỏi: 'Tại sao em chọn 16-bit trọng số mà không ép xuống 4-bit cho nhỏ diện tích?' → Dẫn Slide 2–3: Functionality là ưu tiên số 1; Slide 11 của TV1 và biểu đồ ablation của TV2 chứng minh 4-bit/8-bit PTQ làm hỏng BER nghiêm trọng, còn 16-bit giữ nguyên chức năng nhận dạng bit.",
            ),
            (
                "Slides 4–7 & 17–22 (Timing Constraints, Setup/Hold & Slack)",
                "Slides 4–7 định nghĩa ràng buộc `create_clock`, `input_delay`, `output_delay`; Slides 17–22 giải thích phân tích Setup (max delay) và Hold (min delay) thông qua giá trị Slack.",
                "Để đường truyền dữ liệu bên trong `mac_unit_48b` và `round_relu_sat` luôn đạt Slack dương ở tần số mục tiêu (~100 MHz), các phép nhân-cộng 48-bit được đăng ký qua thanh ghi clock sau mỗi phép MAC, và khối `round_relu_sat` chỉ chạy 1 lần sau khi xong cả `fan_in` chu kỳ thay vì nằm trong vòng lặp MAC.",
                "Khi thầy hỏi: 'Đường critical path của kiến trúc đề xuất nằm ở đâu?' → Nằm ở bộ nhân 16×16 cộng dồn 48-bit trong `mac_unit_48b` (hoặc bộ cộng làm tròn 48-bit + dịch S tại cuối mỗi neuron ẩn). Đưa bias về 32-bit sẵn và tách `round_relu_sat` ra khỏi chu kỳ tích lũy giúp rút ngắn đáng kể critical path.",
            ),
            (
                "Slides 29–35 & 40 (Top-Down vs Bottom-Up & Area vs Delay Trade-off)",
                "Slide 29–31 so sánh chiến lược tổng hợp Top-Down vs Bottom-Up; Slide 40 nêu nguyên lý đánh đổi Area vs Delay ('Fastest given area' hoặc 'Smallest given speed').",
                "Đồ án chọn chiến lược 'Smallest given acceptable speed': dùng 1 MAC chia sẻ cho thời gian suy luận ~5,66 ms/symbol tại 100 MHz (đủ cho demo và xử lý ngoại tuyến) nhưng diện tích DSP nhỏ nhất có thể (1 DSP48).",
                "Khi thầy hỏi: 'Nếu cần tốc độ nhanh hơn gấp 8 lần thì đánh đổi gì?' → Dẫn Slide 40: nhân bản 8 bộ MAC song song cho 8 nhánh L2/L3 (hoặc 8 nơ-ron L0/L1), đổi thêm 7 khối DSP48 để giảm độ trễ xuống ~8 lần.",
            ),
        ],
    },
    {
        "title": "8. Lecture 8 — Tối ưu hóa Tổng hợp: Shared MAC, Tránh Latch & Logic Reorganization (lecture8_Cuong.ppt/.pdf)",
        "items": [
            (
                "Slides 3–12 (For Loops & Synthesis: Loop Unrolling vs FSM+Counter)",
                "Slides 3–8 cảnh báo vòng `for` trong HDL bị trải phẳng (loop unrolling) thành phần cứng song song khổng lồ! Slides 11–12 hướng dẫn cách thay thế vòng lặp có chu kỳ bằng `FSM + Counter`.",
                "Nếu viết `for j in 0 to 599` tổ hợp cho L1, công cụ tổng hợp sẽ sinh ra 600 bộ nhân song song làm tràn sạch FPGA! Áp dụng đúng Slide 11–12, toàn bộ các vòng lặp `for` tính tích vô hướng trong `fixed_model.py` (`infer_single_trace`) được đặc tả thành vòng lặp tuần tự theo clock bởi `fsm_controller` + bộ đếm `in_cnt`.",
                "Khi thầy hỏi: 'Vì sao trong Python em dùng nhân ma trận/vòng for, nhưng xuống VHDL lại bắt buộc dùng FSM?' → Mở Slides 4 & 11–12 Lecture 8: vòng `for` bị unroll thành 566.400 bộ nhân nếu trải toàn bộ; dùng FSM+Counter phân phối phép tính qua nhiều chu kỳ clock để tái sử dụng 1 bộ MAC.",
            ),
            (
                "Slides 21–24 (Unintentional Latches — Area 44.02 vs 16.08)",
                "Slides 21–24 chứng minh một thiếu sót nhánh `else` biến mạch tổ hợp 16.08 thành mạch có Latch 44.02 (tốn gần gấp 3 lần diện tích và hỏng timing).",
                "Mọi bộ chọn/bão hòa trong đặc tả của TV2 (`round_relu_sat`, giải mã địa chỉ ROM trong `fsm_controller`) đều quy định giá trị mặc định và nhánh `else` tường minh để bảo đảm 0 Latch.",
                "Khi thầy hỏi: 'Làm sao tránh Latch khi viết khối ReLU và Saturation?' → Dẫn Slides 22–23: luôn phủ đủ các trường hợp `if < 0 ... elsif > 32767 ... else ...` (hoặc gán giá trị mặc định đầu `process`/`always`).",
            ),
            (
                "Slides 27–33 (Multi-Cycle Shared Multiplier — Area 15,990 vs 47,500)",
                "Slides 29–30 chứng minh trực tiếp bằng số liệu tổng hợp: chia sẻ 1 bộ nhân qua 4 chu kỳ (`Multi-Cycle Shared Multiplier`) giảm diện tích từ `47.500` xuống `15.990` (giảm ~3 lần!).",
                "Đây là cơ sở lý thuyết trực tiếp của toàn bộ kiến trúc `mac_unit_48b` dùng chung cho cả 4 lớp L0→L1→L2→L3 (566.400 MAC chỉ cần 1 bộ nhân 16×16).",
                "Khi thầy hỏi: 'Lý thuyết nào trong bài giảng chứng minh kiến trúc 1-MAC chia sẻ giúp giảm diện tích?' → Mở ngay Slides 29–30 Lecture 8: Multi-Cycle Shared Multiplier cho thấy diện tích giảm 66% (từ 47.500 xuống 15.990).",
            ),
            (
                "Slides 39–43 (Late-Arriving Signals & Logic Reorganization)",
                "Slides 39–43 hướng dẫn kỹ thuật sắp xếp lại biểu thức đại số (`Logic Reorganization`) để loại bỏ phép toán số học trên nhánh tín hiệu đến muộn (`critical path`), giúp mạch vừa nhanh hơn vừa nhỏ và ít tốn điện hơn.",
                "TV2 áp dụng kỹ thuật này ở 2 chỗ: (1) Tiền đồng bộ Bias từ Q_bias sang đơn vị tích Q_{f_in+f_w} ở Python ngoại tuyến → phần cứng bỏ hẳn bộ dịch trái bias trước khi cộng; (2) Bỏ hoàn toàn phép cộng làm tròn và dịch phải ở Layer 3 vì `acc >= 0` tương đương trực tiếp `not acc(47)`.",
                "Khi thầy hỏi: 'Tại sao Layer 3 trong bảng Qm.f lại có Shift = 0 và không làm tròn như L0, L1, L2?' → Dẫn Slides 39–43: phép dịch/làm tròn không làm đổi dấu của phần lớn giá trị nhưng lại tốn bộ cộng 48-bit và tăng critical path ở lớp ra; tái tổ chức logic bằng cách xét thẳng MSB của bộ tích lũy 48-bit giúp mạch nhanh và gọn hơn.",
            ),
        ],
    },
]


PYTHON_MODULES = [
    (
        "ofdm_sim.py",
        "Mô phỏng OFDM & Kênh truyền bằng NumPy thuần",
        "Tái tạo chính xác quy ước vật lý của Thành viên 1 (`paper_data.py`): đọc H_dataset.zip (files 1..300 train, 301..400 test), điều chế QPSK ±1/√2, chèn 8 pilot comb tại bin 0,8,...,56, IFFT/FFT 64 điểm chuẩn `norm='ortho'`, tính công suất nhiễu AWGN trên đoạn hữu ích trước nhiễu, đóng gói 128 số Re/Im xen kẽ, bộ thu LS nội suy tuyến tính tuần hoàn và mô hình tham chiếu Float32 (`float_forward_numpy`).",
    ),
    (
        "quantize.py",
        "Hiệu chuẩn Qm.f & Lượng tử hóa mô hình",
        "Nạp checkpoint `paper_float_updates.npz`, kiểm tra nghiêm ngặt shape 4 lớp (`load_member1_checkpoint`). Hiệu chuẩn dải giá trị trên 15.360 khung validation thuộc tập train 1–300 (`calibrate_on_validation`), chọn số bit phần lẻ với `margin=1.25` (`select_frac_bits`), lượng tử hóa trọng số 16-bit và đồng bộ bias 32-bit về đơn vị tích (`quantize_tensor_signed`), kiểm tra biên tràn toán học và xuất `quantized_model.npz` + `quantization_params.json`.",
    ),
    (
        "fixed_model.py",
        "Mô hình suy luận số nguyên thuần (Bit-Exact)",
        "Cài đặt lớp `FixedPointDetector` với 0 phép toán float trong `infer_int` và `infer_single_trace`: đọc trực tiếp từ NPZ (`from_npz`) hoặc độc lập từ thư mục ROM `.hex` (`from_rom_dir`), nạp bias 32-bit vào acc 48-bit, nhân-cộng `int64`, làm tròn round-half-up `(acc + 2^(S-1)) >> S`, ReLU + bão hòa `[0, 32767]`, và quyết định `logits_acc >= 0` → tách 112 bit dữ liệu.",
    ),
    (
        "export_vectors.py",
        "Xuất 8 tệp ROM .hex, 16 vector & demo_trace",
        "Xuất `w0..w3_rom.hex` (16b) và `b0..b3_rom.hex` (32b) dạng bù hai chuẩn LF kèm SHA-256 (`rom_manifest.json`). Xây dựng 16 vector kiểm thử/hồi quy phủ demo `h=[1]`, OFDM 5–25 dB, toàn âm, `-32768`, sát ngưỡng dương (`+2642`) và âm (`-561`), bão hòa L0/L1/L2, all-zero và dốc tăng; đồng thời xuất `demo_trace.txt/json` ghi toàn bộ giá trị trung gian của Symbol 0.",
    ),
    (
        "evaluate_fixed.py",
        "Đo BER Fixed-Point vs Float32 vs LS",
        "Đánh giá trên toàn bộ 100 tệp test độc lập (`301..400`, 50.000 symbol/SNR = 28 triệu bit). Trước khi chạy quét lớn bằng GEMM số nguyên chính xác 53-bit, khẳng định khớp 0-LSB so với `int64` thuần (`verify_pure_int64`). Ghi bảng `ber_fixed.csv`, `ber_comparison.csv` và thống kê bộ tích lũy tối đa `[31, 32, 31, 34]` bit.",
    ),
    (
        "verify_handover.py",
        "Bộ kiểm chứng nghiệm thu tự động 7/7",
        "Kiểm tra toàn bộ 7 tiêu chí bàn giao: (1) đơn vị số học bù hai & làm tròn, (2) SHA-256 ROM vs NPZ, (3) đọc độc lập ROM `.hex` + `vectors_input.hex` chạy `int64` thuần khớp 16/16 symbol, (4) khớp `demo_trace.json`, (5) demo `h=[1]` đạt 112/112 bit, (6) đủ độ phủ hồi quy, (7) nhất quán BER.",
    ),
]


QA_LIST = [
    (
        "1. Vì sao phần việc của em lại chọn số nguyên có dấu bù hai (signed two's complement) mà không dùng sign-magnitude?",
        "Theo Lecture 1 Slide 6, phép cộng/trừ bù hai dùng chung một mạch cộng duy nhất không phân biệt dấu, không có hai số 0 (+0/-0) và ánh xạ trực tiếp 1:1 lên bộ nhân-cộng DSP48E1/E2 của FPGA.",
    ),
    (
        "2. Tại sao chọn 16-bit cho trọng số/kích hoạt mà không chọn 8-bit như các mô hình thương mại?",
        "Theo Lecture 7 Slide 2–3, ưu tiên số 1 khi tổng hợp phần cứng là Functionality (độ chính xác chức năng). Thực nghiệm trên 5.120 khung validation cho thấy PTQ 8-bit làm BER tăng từ 5,621% lên 5,978%–6,336%, trong khi 16-bit theo lớp giữ BER 1,2269% tại 25 dB (chỉ lệch +0,00014% so với Float32 1,2267%).",
    ),
    (
        "3. Làm thế nào em chứng minh phép hiệu chuẩn Qm.f không bị gian lận (data leakage) từ tập test?",
        "Trong `quantize.py` (`calibrate_on_validation`), hàm kiểm tra rõ `train_end < testing_channel_files[0]` và chỉ lấy mẫu 60 tệp từ `H_dataset/1..300`, hoàn toàn tách biệt với 100 tệp test `301..400`.",
    ),
    (
        "4. Tại sao phải nhân thêm hệ số margin = 1,25 khi chọn Qm.f cho đầu vào và kích hoạt?",
        "Do tập validation chỉ là mẫu hữu hạn (15.360 khung); khi gặp nhiễu AWGN lớn trên 250.000 symbol test, đỉnh biên độ có thể nhỉnh hơn đỉnh validation. Hệ số +25% headroom đảm bảo số lần bão hòa thực tế trên cả 250.000 symbol bằng đúng 0.",
    ),
    (
        "5. Tại sao bias lại lưu ở độ rộng 32-bit và có Q-format riêng ở mỗi lớp (Q6.26, Q7.25, Q10.22)?",
        "Áp dụng kỹ thuật Logic Reorganization (Lecture 8 Slides 39–43): nếu lưu bias 16-bit với dấu phẩy khác tích `a_in × w`, phần cứng phải dịch trái bias ở mỗi neuron. Đưa sẵn bias về đúng đơn vị của tích (`f_bias = f_in + f_w`) dạng 32-bit giúp nạp thẳng `resize(bias_s32, 48)` vào bộ tích lũy.",
    ),
    (
        "6. Giải thích cơ chế làm tròn số âm và điểm giữa -0,5 trong code Python và VHDL của em?",
        "Cả Python (`(acc + 2^(S-1)) >> S`) và VHDL (`shift_right(acc + ROUND_CONST, S)` trên `signed` — Lecture 3 Slide 37) đều thực hiện dịch phải số học (floor division theo 2^S). Ví dụ với S=2: `-6` (-1,5) thành `(-6+2)>>2 = -1` (làm tròn về +∞), `-7` (-1,75) thành `-2`. Không cần câu lệnh `if acc < 0` rẽ nhánh.",
    ),
    (
        "7. Nếu phần cứng bị thiếu nhánh `else` ở bước ReLU + Bão hòa thì lỗi gì xảy ra khi tổng hợp?",
        "Theo Lecture 4 Slide 33–34 và Lecture 8 Slides 21–24, thiếu nhánh `else` trong khối tổ hợp buộc công cụ tổng hợp suy diễn thành Latch để giữ giá trị cũ, làm phình diện tích (~2,7× theo ví dụ Slide 22–23 Lecture 8) và gây lỗi timing.",
    ),
    (
        "8. Chứng minh bộ tích lũy 48-bit không bao giờ bị tràn số (overflow)?",
        "Với `a_in, w ∈ [-32768, 32767]`, mỗi tích có độ lớn tối đa `2^30`. Lớp có `FAN_IN` lớn nhất là L1 (`600`), do đó `|acc|max = |b1|max + 600 × 2^30 ≈ 6,44 × 10^11 < 2^40`, chỉ cần tối đa 41 bit có dấu (< 48 bit). Thực đo trên 250.000 symbol đạt tối đa `[31, 32, 31, 34]` bit.",
    ),
    (
        "9. Tại sao Layer 3 lại có Right Shift = 0 và không qua khối ReLU/Saturation?",
        "Lớp ra chỉ cần so sánh `logit >= 0` để quyết định bit `1`/`0`. Bỏ bước cộng làm tròn và dịch phải ở L3 vừa tránh sai số làm tròn gần 0, vừa rút ngắn critical path theo nguyên lý Lecture 8 Slides 39–43; phần cứng chỉ cần `not acc(47)` (Lecture 2 Slide 16).",
    ),
    (
        "10. Tại sao ở mô hình 128 đầu ra chỉ lấy 112 bit, và VHDL ánh xạ ra sao?",
        "Vì 8 sóng mang tại bin `0, 8, ..., 56` là pilot cố định đã biết; 8 nhánh mạng mỗi nhánh xuất 16 bit ứng với 8 bin liên tiếp, nên 2 bit đầu của mỗi nhánh (`local_idx = 0, 1`) là pilot và 14 bit sau (`local_idx = 2..15`) là dữ liệu: `data_bit_idx = branch * 14 + (local_idx - 2)`.",
    ),
    (
        "11. Kiến trúc 1-MAC chia sẻ áp dụng bài học nào trong Slides VHDL và đánh đổi điều gì?",
        "Áp dụng Multi-Cycle Shared Multiplier (Lecture 8 Slides 29–30) và FSM+Counter thay Loop Unrolling (Lecture 8 Slides 11–12): giảm từ 566.400 phép nhân xuống đúng 1 khối DSP48, đổi lại độ trễ là 566.400 chu kỳ (~5,66 ms @ 100 MHz).",
    ),
    (
        "12. Tại sao buffer L2 trong `act_buffer` chỉ cần 120 từ thay vì 8 × 120 = 960 từ?",
        "Vì 8 nhánh sau Layer 1 hoàn toàn độc lập nhau. FSM tính xong 120 nơ-ron L2 của nhánh `b` thì tính tiếp ngay 16 nơ-ron L3 của nhánh `b`, chốt 14 bit đầu ra rồi ghi đè buffer 120 từ cho nhánh `b+1` — tiết kiệm 87,5% RAM L2.",
    ),
    (
        "13. Tại sao lại chọn mã FPGA `xc7a200t` trở lên thay vì `xc7a35t`?",
        "566.400 trọng số 16-bit chiếm ~9,06 Mbit ≈ 252 BRAM36K (+ 2 BRAM36K cho bias = ~254 BRAM36K). Theo Lecture 1 Slide 32 về tài nguyên FPGA, `xc7a35t` chỉ có 50 BRAM36K nên không chứa nổi, trong khi `xc7a200t` có 365 BRAM36K.",
    ),
    (
        "14. Trong 16 vector kiểm thử, ca số 8 (`acc3 = +2642`) và số 9 (`acc3 = -561`) dùng để bắt lỗi gì?",
        "Dùng để bắt lỗi làm tròn sai dấu hoặc ngưỡng so sánh (`>` thay vì `>=`) sát ranh giới 0 — nơi chỉ lệch 1 LSB cũng làm đảo bit đầu ra.",
    ),
    (
        "15. Nếu thầy yêu cầu mô phỏng/chỉnh sửa code trực tiếp trên máy ngay lúc bảo vệ, em làm gì?",
        "Em có thể: (a) chạy `python verify_handover.py` kiểm tra toàn vẹn 7/7; (b) chạy `python quantize.py --weight-bits 8` hoặc `--margin 1.0` để tái tạo và quan sát biến động Qm.f/bão hòa; (c) dùng `python -c ...` với `fixed_model.py` chứng minh bất kỳ vector hoặc phép làm tròn số âm nào.",
    ),
]


def build_markdown(out_md):
    lines = []
    lines.append("# GIẢI THÍCH CHI TIẾT PHẦN CÔNG VIỆC THÀNH VIÊN 2 ÁP DỤNG THEO LÝ THUYẾT `Slides VHDL`")
    lines.append("")
    lines.append("- **Sinh viên**: Nguyễn Chí Thành (Thành viên 2)")
    lines.append("- **Giảng viên hướng dẫn**: TS. Võ Lê Cường")
    lines.append("- **Tài liệu lý thuyết tham chiếu**: `C:\\Users\\DELL\\Downloads\\Slides VHDL` (`Lecture1_Cuong.pdf` đến `lecture8_Cuong.pdf/.ppt`)")
    lines.append("- **Thư mục mã nguồn**: `C:\\VHDL_Project\\member2_fixed_point` (Branch `Thành` trên `Trungtd168/ofdm-mlp-detector`)")
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("## PHẦN 1. BẢNG TRA CỨU NHANH THEO CHỦ ĐỀ")
    lines.append("")
    lines.append("| Chủ đề / Kỹ thuật | Nguồn trong `Slides VHDL` | Áp dụng trong phần việc của Thành |")
    lines.append("| --- | --- | --- |")
    for topic, src, app in QUICK_MAP:
        lines.append(f"| {topic} | {src} | {app} |")
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("## PHẦN 2. ÁNH XẠ CHI TIẾT TỪNG BÀI GIẢNG (`Lecture 1` → `Lecture 8`)")
    lines.append("")
    for lec in LECTURES_DETAIL:
        lines.append(f"### {lec['title']}")
        lines.append("")
        for slide_ref, theory, impl, oral in lec["items"]:
            lines.append(f"#### {slide_ref}")
            lines.append(f"- **Kiến thức gốc trong slide**: {theory}")
            lines.append(f"- **Áp dụng cụ thể trong code / đặc tả của Thành**: {impl}")
            lines.append(f"- **Cách trả lời khi thầy hỏi**: {oral}")
            lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("## PHẦN 3. GIẢI THÍCH CẤU TRÚC CODE TỪNG TỆP PYTHON CỦA THÀNH VIÊN 2")
    lines.append("")
    for fname, role, desc in PYTHON_MODULES:
        lines.append(f"### `{fname}` — {role}")
        lines.append(desc)
        lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("## PHẦN 4. 15 CÂU HỎI VẤN ĐÁP THƯỜNG GẶP & LỆNH DEMO TRỰC TIẾP")
    lines.append("")
    for q, a in QA_LIST:
        lines.append(f"**{q}**")
        lines.append(f"> {a}")
        lines.append("")
    lines.append("### Lệnh demo & điều chỉnh tham số trực tiếp trên laptop khi bảo vệ")
    lines.append("```powershell")
    lines.append("cd C:\\VHDL_Project\\ofdm-mlp-detector\\member2_fixed_point")
    lines.append("# 1. Kiểm chứng toàn vẹn 7/7 (đọc độc lập ROM .hex + 16 vector)")
    lines.append("python verify_handover.py")
    lines.append("# 2. Thử nghiệm đổi độ rộng trọng số sang 8-bit hoặc giảm margin xuống 1.0")
    lines.append("python quantize.py --weight-bits 8 --out-dir work_ablation")
    lines.append("python quantize.py --margin 1.0 --out-dir work_margin1")
    lines.append("# 3. Đo BER nhanh trên 100 tệp test (ví dụ 50 mẫu/tệp = 5.000 symbol/SNR)")
    lines.append("python evaluate_fixed.py --per-file 50 --out-dir work_eval")
    lines.append("```")
    out_md.write_text("\n".join(lines) + "\n", encoding="utf-8")


def build_docx(out_docx):
    doc = Document()
    sec = doc.sections[0]
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.top_margin = Cm(2.0)
    sec.bottom_margin = Cm(2.0)
    sec.left_margin = Cm(2.5)
    sec.right_margin = Cm(2.0)
    sec.different_first_page_header_footer = True

    hdr = sec.header.paragraphs[0]
    hdr.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    rh = hdr.add_run("Giải thích Lý thuyết Slides VHDL — Thành viên 2: Nguyễn Chí Thành")
    rh.font.name = FONT_BODY
    rh.font.size = Pt(9)
    rh.font.color.rgb = MUTED

    ftr = sec.footer.paragraphs[0]
    ftr.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    rf1 = ftr.add_run("Ánh xạ Lectures 1–8 (TS. Võ Lê Cường)  |  Trang ")
    rf1.font.name = FONT_BODY
    rf1.font.size = Pt(9)
    rf1.font.color.rgb = MUTED
    rf2 = ftr.add_run()
    rf2.font.name = FONT_BODY
    rf2.font.size = Pt(9)
    rf2.font.color.rgb = MUTED
    add_page_number_field(rf2)

    # Title Banner
    p_t = doc.add_paragraph()
    p_t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_t.paragraph_format.space_before = Pt(6)
    p_t.paragraph_format.space_after = Pt(4)
    r = p_t.add_run("TÀI LIỆU GIẢI THÍCH CHI TIẾT & CHUẨN BỊ BẢO VỆ")
    r.font.name = FONT_BODY
    r.font.size = Pt(16)
    r.font.bold = True
    r.font.color.rgb = NAVY

    p_s = doc.add_paragraph()
    p_s.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_s.paragraph_format.space_after = Pt(10)
    r = p_s.add_run("Ánh xạ phần công việc Thành viên 2 theo lý thuyết môn học (Slides VHDL — Lectures 1–8)")
    r.font.name = FONT_BODY
    r.font.size = Pt(12)
    r.font.bold = True
    r.font.color.rgb = TEAL

    add_styled_table(
        doc,
        ["Thông tin tài liệu", "Chi tiết"],
        [
            ["Sinh viên trình bày", "Nguyễn Chí Thành — Thành viên 2 (Phần Fixed-Point, Đặc tả RTL, ROM & Kiểm thử)"],
            ["Giảng viên hướng dẫn", "TS. Võ Lê Cường"],
            ["Thư mục slide môn học", "C:\\Users\\DELL\\Downloads\\Slides VHDL (Lecture1_Cuong.pdf .. lecture8_Cuong.pdf/.ppt)"],
            ["Thư mục code & kết quả", "C:\\VHDL_Project\\ofdm-mlp-detector\\member2_fixed_point (Branch: Thành)"],
        ],
        [4.8, 11.7],
        font_size=9.8,
    )

    add_heading_1(doc, "PHẦN 1. BẢNG TRA CỨU NHANH THEO CHỦ ĐỀ (MỞ SLIDE KHI THẦY HỎI)")
    add_para(
        doc,
        "Bảng dưới đây cho phép tra cứu ngay lập tức từ một kỹ thuật hoặc cú pháp trong phần việc của Thành viên 2 tới đúng tên file và số slide trong thư mục Slides VHDL để mở đối chiếu trực tiếp khi bảo vệ:",
    )
    add_styled_table(
        doc,
        ["Chủ đề / Cú pháp kỹ thuật", "Tệp & Slide trong Slides VHDL", "Áp dụng ở file / hàm của Thành"],
        QUICK_MAP,
        [4.5, 4.8, 7.2],
        font_size=9.1,
    )

    add_heading_1(doc, "PHẦN 2. GIẢI THÍCH CHI TIẾT TỪNG BÀI GIẢNG (LECTURE 1 → LECTURE 8)")
    for lec in LECTURES_DETAIL:
        add_heading_2(doc, lec["title"])
        for slide_ref, theory, impl, oral in lec["items"]:
            add_heading_3(doc, slide_ref)
            add_bullet(doc, "Kiến thức gốc trong slide: ", theory)
            add_bullet(doc, "Áp dụng trong code/đặc tả của Thành: ", impl)
            add_bullet(doc, "Gợi ý giải thích khi thầy hỏi: ", oral)

    add_heading_1(doc, "PHẦN 3. GIẢI THÍCH CẤU TRÚC TỪNG FILE PYTHON CỦA THÀNH VIÊN 2")
    add_styled_table(
        doc,
        ["Tên tệp", "Vai trò", "Chức năng & Hàm cốt lõi"],
        PYTHON_MODULES,
        [3.1, 4.0, 9.4],
        font_size=9.3,
    )

    add_heading_1(doc, "PHẦN 4. 15 CÂU HỎI VẤN ĐÁP THƯỜNG GẶP & LỆNH DEMO TRỰC TIẾP")
    for q, a in QA_LIST:
        add_para(doc, q, bold=True, color=NAVY, space_after=2)
        add_para(doc, a, color=DARK, space_after=6)

    add_heading_2(doc, "Lệnh chạy demo và điều chỉnh tham số trực tiếp trên máy khi bảo vệ")
    add_code_block(
        doc,
        """cd C:\\VHDL_Project\\ofdm-mlp-detector\\member2_fixed_point

# 1. Kiểm chứng toàn bộ 7 tiêu chí bàn giao (đọc độc lập ROM .hex + 16 vector)
python verify_handover.py

# 2. Thử nghiệm đổi cấu hình sang trọng số 8-bit hoặc giảm margin xuống 1.0
python quantize.py --weight-bits 8 --out-dir work_ablation
python quantize.py --margin 1.0 --out-dir work_margin1

# 3. Chạy nhanh đánh giá BER trên 100 tệp test (50 symbol/tệp = 5.000 symbol/SNR)
python evaluate_fixed.py --per-file 50 --out-dir work_eval""",
    )

    doc.save(out_docx)


def main():
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    out_md = REPORTS_DIR / "GiaiThich_LyThuyet_SlidesVHDL_ThanhVien2.md"
    out_docx = REPORTS_DIR / "GiaiThich_LyThuyet_SlidesVHDL_ThanhVien2.docx"
    build_markdown(out_md)
    build_docx(out_docx)
    print(f"[theory_guide] Saved Markdown guide -> {out_md}")
    print(f"[theory_guide] Saved Word guide     -> {out_docx}")


if __name__ == "__main__":
    main()
