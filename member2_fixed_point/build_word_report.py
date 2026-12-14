"""Build comprehensive Final Project Word report (.docx) for Member 2 (Thành).

Covers all 7 grading criteria from the instructor's Final Project rubric:
  (1) Phân chia công việc rõ ràng (TV1, TV2 Thành, TV3 Phúc)
  (2) Khảo sát chi tiết sản phẩm thương mại, bài báo khoa học, GitHub & ưu/nhược điểm
  (3) Mục tiêu dự án, Yêu cầu chức năng (FR), Phi chức năng (NFR) & Spec cụ thể
  (4) Kiến trúc phần cứng tổng thể & từng module con (nhúng datapath_architecture.png)
  (5) Chiến lược kiểm chứng Top & Sub-module, 16 vector hồi quy, BER 28M bit & demo
  (6) Ánh xạ cú pháp & thiết kế vào lý thuyết Slides VHDL (Lectures 1..8)
  (7) Cải tiến, tối ưu diện tích/tốc độ/công suất hướng tới điểm A / A+
"""

import json
from pathlib import Path

from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Inches, Pt, RGBColor


BASE_DIR = Path(__file__).resolve().parent
REPORTS_DIR = BASE_DIR / "reports"
ARTIFACTS_DIR = BASE_DIR / "artifacts"
ROM_DIR = BASE_DIR / "rom"
VECTORS_DIR = BASE_DIR / "vectors"

NAVY = RGBColor(0x10, 0x2A, 0x43)
TEAL = RGBColor(0x00, 0x7C, 0x7C)
ORANGE = RGBColor(0xD9, 0x5F, 0x2B)
MUTED = RGBColor(0x5C, 0x6F, 0x82)
DARK = RGBColor(0x1E, 0x29, 0x3B)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)

FONT_BODY = "Calibri"
FONT_CODE = "Consolas"


def set_cell_shading(cell, hex_color):
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def set_cell_margins(cell, top=80, bottom=80, left=110, right=110):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for side, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        node = OxmlElement(f"w:{side}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def set_table_borders(table, color="CBD5E1"):
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="6" w:space="0" w:color="102A43"/>'
        f'<w:bottom w:val="single" w:sz="6" w:space="0" w:color="102A43"/>'
        f'<w:left w:val="none"/>'
        f'<w:right w:val="none"/>'
        f'<w:insideH w:val="single" w:sz="4" w:space="0" w:color="{color}"/>'
        f'<w:insideV w:val="single" w:sz="4" w:space="0" w:color="{color}"/>'
        f'</w:tblBorders>'
    )
    tblPr.append(borders)


def add_page_number_field(run):
    fldChar1 = parse_xml(r'<w:fldChar %s w:fldCharType="begin"/>' % nsdecls("w"))
    instrText = parse_xml(r'<w:instrText %s xml:space="preserve"> PAGE </w:instrText>' % nsdecls("w"))
    fldChar2 = parse_xml(r'<w:fldChar %s w:fldCharType="separate"/>' % nsdecls("w"))
    fldChar3 = parse_xml(r'<w:fldChar %s w:fldCharType="end"/>' % nsdecls("w"))
    run._r.append(fldChar1)
    run._r.append(instrText)
    run._r.append(fldChar2)
    run._r.append(fldChar3)


def add_heading_1(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(14)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.keep_with_next = True
    pPr = p._p.get_or_add_pPr()
    pBdr = parse_xml(
        f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="12" w:space="4" w:color="007C7C"/></w:pBdr>'
    )
    pPr.append(pBdr)
    r = p.add_run(text)
    r.font.name = FONT_BODY
    r.font.size = Pt(16)
    r.font.bold = True
    r.font.color.rgb = NAVY
    return p


def add_heading_2(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    r.font.name = FONT_BODY
    r.font.size = Pt(13)
    r.font.bold = True
    r.font.color.rgb = TEAL
    return p


def add_heading_3(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(7)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    r.font.name = FONT_BODY
    r.font.size = Pt(11.5)
    r.font.bold = True
    r.font.color.rgb = NAVY
    return p


def add_para(doc, text, bold=False, italic=False, color=DARK, space_after=5, align=WD_ALIGN_PARAGRAPH.JUSTIFY):
    p = doc.add_paragraph()
    p.alignment = align
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.18
    r = p.add_run(text)
    r.font.name = FONT_BODY
    r.font.size = Pt(11)
    r.font.bold = bold
    r.font.italic = italic
    r.font.color.rgb = color
    return p


def add_bullet(doc, lead, body):
    p = doc.add_paragraph(style="List Bullet")
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.space_after = Pt(3.5)
    p.paragraph_format.line_spacing = 1.15
    if lead:
        r1 = p.add_run(lead)
        r1.font.name = FONT_BODY
        r1.font.size = Pt(11)
        r1.font.bold = True
        r1.font.color.rgb = NAVY
    r2 = p.add_run(body)
    r2.font.name = FONT_BODY
    r2.font.size = Pt(11)
    r2.font.color.rgb = DARK
    return p


def add_callout(doc, title, body, bg="EDF2F5", border_hex="007C7C"):
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell = tbl.cell(0, 0)
    cell.width = Cm(16.5)
    set_cell_shading(cell, bg)
    set_cell_margins(cell, top=100, bottom=100, left=160, right=140)
    tcPr = cell._tc.get_or_add_tcPr()
    borders = parse_xml(
        f'<w:tcBorders {nsdecls("w")}>'
        f'<w:left w:val="single" w:sz="24" w:space="0" w:color="{border_hex}"/>'
        f'<w:top w:val="none"/><w:right w:val="none"/><w:bottom w:val="none"/>'
        f'</w:tcBorders>'
    )
    tcPr.append(borders)
    p = cell.paragraphs[0]
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.line_spacing = 1.15
    r1 = p.add_run(title + "\n")
    r1.font.name = FONT_BODY
    r1.font.size = Pt(11)
    r1.font.bold = True
    r1.font.color.rgb = TEAL
    r2 = p.add_run(body)
    r2.font.name = FONT_BODY
    r2.font.size = Pt(10.5)
    r2.font.color.rgb = DARK
    sp = doc.add_paragraph()
    sp.paragraph_format.space_after = Pt(4)


def add_code_block(doc, code_text):
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell = tbl.cell(0, 0)
    cell.width = Cm(16.5)
    set_cell_shading(cell, "F1F5F9")
    set_cell_margins(cell, top=90, bottom=90, left=140, right=120)
    tcPr = cell._tc.get_or_add_tcPr()
    borders = parse_xml(
        f'<w:tcBorders {nsdecls("w")}>'
        f'<w:left w:val="single" w:sz="12" w:space="0" w:color="102A43"/>'
        f'<w:top w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
        f'<w:right w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
        f'<w:bottom w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
        f'</w:tcBorders>'
    )
    tcPr.append(borders)
    p = cell.paragraphs[0]
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.08
    r = p.add_run(code_text.strip("\n"))
    r.font.name = FONT_CODE
    r.font.size = Pt(9.2)
    r.font.color.rgb = NAVY
    sp = doc.add_paragraph()
    sp.paragraph_format.space_after = Pt(4)


def add_styled_table(doc, headers, rows, col_widths_cm, aligns=None, font_size=9.8):
    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(tbl)

    # Header row repeat
    trPr = tbl.rows[0]._tr.get_or_add_trPr()
    trPr.append(parse_xml(f'<w:tblHeader {nsdecls("w")}/>'))

    for c_idx, h_text in enumerate(headers):
        cell = tbl.cell(0, c_idx)
        cell.width = Cm(col_widths_cm[c_idx])
        cell.vertical_anchor = WD_ALIGN_VERTICAL.CENTER
        set_cell_shading(cell, "102A43")
        set_cell_margins(cell, top=90, bottom=90, left=95, right=95)
        p = cell.paragraphs[0]
        p.alignment = aligns[c_idx] if aligns else WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_after = Pt(0)
        r = p.add_run(h_text)
        r.font.name = FONT_BODY
        r.font.size = Pt(font_size)
        r.font.bold = True
        r.font.color.rgb = WHITE

    for r_idx, row in enumerate(rows):
        bg = "FFFFFF" if r_idx % 2 == 0 else "F2F6F9"
        trPr_r = tbl.rows[r_idx + 1]._tr.get_or_add_trPr()
        trPr_r.append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))
        for c_idx, val in enumerate(row):
            cell = tbl.cell(r_idx + 1, c_idx)
            cell.width = Cm(col_widths_cm[c_idx])
            cell.vertical_anchor = WD_ALIGN_VERTICAL.CENTER
            set_cell_shading(cell, bg)
            set_cell_margins(cell, top=75, bottom=75, left=95, right=95)
            p = cell.paragraphs[0]
            p.alignment = aligns[c_idx] if aligns else WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.12
            if isinstance(val, tuple):
                txt, bld, clr = val
            else:
                txt, bld, clr = str(val), False, DARK
            r = p.add_run(txt)
            r.font.name = FONT_BODY
            r.font.size = Pt(font_size)
            r.font.bold = bld
            r.font.color.rgb = clr

    sp = doc.add_paragraph()
    sp.paragraph_format.space_after = Pt(4)
    return tbl


def add_figure(doc, img_path, caption, width_cm=15.8):
    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(4)
    p_img.paragraph_format.space_after = Pt(3)
    p_img.paragraph_format.keep_with_next = True
    p_img.add_run().add_picture(str(img_path), width=Cm(width_cm))

    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.space_after = Pt(7)
    r = p_cap.add_run(caption)
    r.font.name = FONT_BODY
    r.font.size = Pt(9.8)
    r.font.italic = True
    r.font.color.rgb = MUTED


def fmt_vn(val, dec=4):
    return f"{val:.{dec}f}".replace(".", ",")


def build_report():
    quant_params = json.loads((ARTIFACTS_DIR / "quantization_params.json").read_text(encoding="utf-8"))
    ber_summary = json.loads((REPORTS_DIR / "ber_summary.json").read_text(encoding="utf-8"))
    vectors_meta = json.loads((VECTORS_DIR / "vectors_meta.json").read_text(encoding="utf-8"))
    rom_manifest = json.loads((ROM_DIR / "rom_manifest.json").read_text(encoding="utf-8"))

    doc = Document()

    # Page setup A4
    sec = doc.sections[0]
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.top_margin = Cm(2.0)
    sec.bottom_margin = Cm(2.0)
    sec.left_margin = Cm(2.5)
    sec.right_margin = Cm(2.0)
    sec.different_first_page_header_footer = True

    # Running Header & Footer (pages 2+)
    hdr = sec.header.paragraphs[0]
    hdr.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    rh = hdr.add_run("Đồ án Thiết kế Hệ thống Số & Tổng hợp HDL — Thành viên 2: Nguyễn Chí Thành")
    rh.font.name = FONT_BODY
    rh.font.size = Pt(9)
    rh.font.color.rgb = MUTED

    ftr = sec.footer.paragraphs[0]
    ftr.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    rf1 = ftr.add_run("Bộ phát hiện bit OFDM bằng mạng DNN trên FPGA  |  Trang ")
    rf1.font.name = FONT_BODY
    rf1.font.size = Pt(9)
    rf1.font.color.rgb = MUTED
    rf2 = ftr.add_run()
    rf2.font.name = FONT_BODY
    rf2.font.size = Pt(9)
    rf2.font.color.rgb = MUTED
    add_page_number_field(rf2)

    # =========================================================================
    # COVER PAGE
    # =========================================================================
    p_top = doc.add_paragraph()
    p_top.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_top.paragraph_format.space_before = Pt(18)
    p_top.paragraph_format.space_after = Pt(4)
    r = p_top.add_run("ĐẠI HỌC BÁCH KHOA HÀ NỘI\nTRƯỜNG ĐIỆN - ĐIỆN TỬ")
    r.font.name = FONT_BODY
    r.font.size = Pt(13)
    r.font.bold = True
    r.font.color.rgb = NAVY

    p_sub = doc.add_paragraph()
    p_sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_sub.paragraph_format.space_after = Pt(42)
    r = p_sub.add_run("BÁO CÁO FINAL PROJECT — THIẾT KẾ HỆ THỐNG SỐ & TỔNG HỢP HDL")
    r.font.name = FONT_BODY
    r.font.size = Pt(11.5)
    r.font.bold = True
    r.font.color.rgb = TEAL

    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.space_after = Pt(12)
    r = p_title.add_run("LƯỢNG TỬ HÓA FIXED-POINT, KIẾN TRÚC PHẦN CỨNG\nVÀ BỘ KIỂM THỬ CHO BỘ PHÁT HIỆN BIT OFDM BẰNG DNN")
    r.font.name = FONT_BODY
    r.font.size = Pt(19)
    r.font.bold = True
    r.font.color.rgb = NAVY

    p_part = doc.add_paragraph()
    p_part.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_part.paragraph_format.space_after = Pt(36)
    r = p_part.add_run("PHẦN VIỆC THÀNH VIÊN 2: LƯỢNG TỬ HÓA SỐ NGUYÊN, ĐẶC TẢ RTL, ROM & VECTOR CHUẨN")
    r.font.name = FONT_BODY
    r.font.size = Pt(12)
    r.font.bold = True
    r.font.color.rgb = ORANGE

    add_styled_table(
        doc,
        ["Thông tin báo cáo", "Chi tiết"],
        [
            ["Đề tài nhóm", "Bộ phát hiện bit OFDM bằng mạng DNN (tái lập kiến trúc Hình 2 — Brennsteiner et al.)"],
            ["Giảng viên hướng dẫn", "TS. Võ Lê Cường"],
            ["Sinh viên thực hiện (Phần 2)", ("Nguyễn Chí Thành — Thành viên 2", True, NAVY)],
            ["Thành viên phối hợp", "Thành viên 1: Trung (Mô phỏng OFDM & Train Float) | Thành viên 3: Phúc (RTL VHDL & Vivado)"],
            ["Repository nhóm (Branch)", "https://github.com/Trungtd168/ofdm-mlp-detector (Branch: Thành)"],
            ["Môi trường & Ngày nộp", "Python 3.14 + NumPy thuần (0 phụ thuộc PyTorch khi suy luận)  |  14/12/2026"],
        ],
        [5.5, 11.0],
        font_size=10.2,
    )

    doc.add_page_break()

    # =========================================================================
    # CHƯƠNG 1 (TIÊU CHÍ 1): GIỚI THIỆU & PHÂN CHIA CÔNG VIỆC
    # =========================================================================
    add_heading_1(doc, "CHƯƠNG 1. GIỚI THIỆU ĐỀ TÀI VÀ PHÂN CHIA CÔNG VIỆC NHÓM")
    add_para(
        doc,
        "Trong các hệ thống truyền thông không dây OFDM (Orthogonal Frequency-Division Multiplexing), kênh truyền đa đường (multipath) biến thiên theo tần số gây méo biên độ và pha trên từng sóng mang con. Bộ thu kinh điển Least Squares (LS) nội suy từ các sóng mang pilot thường suy giảm hiệu năng đáng kể khi số lượng pilot ít hoặc SNR thấp/trung bình. Đề tài của nhóm hướng tới thiết kế, mô phỏng, lượng tử hóa phần cứng và hiện thực hóa một bộ phát hiện bit OFDM dựa trên mạng nơ-ron sâu (Deep Neural Network — DNN) nhắm tới triển khai trên FPGA với độ chính xác bit tương đương mô hình dấu phẩy động Float32.",
    )

    add_heading_2(doc, "1.1. Phân công nhiệm vụ các thành viên và luồng bàn giao")
    add_styled_table(
        doc,
        ["Thành viên", "Vai trò chính", "Đầu vào nhận", "Sản phẩm bàn giao"],
        [
            [("TV1: Trung", True, NAVY), "Mô phỏng kênh WINNER II OFDM (FFT 64, CP 16, 8 pilot), huấn luyện DNN Float32/QAT trên PyTorch/CUDA.", "H_dataset (4 triệu kênh), bài báo Brennsteiner.", "paper_float_updates.npz, tập cấu hình JSON, demo_x, bảng BER Float32 & LS."],
            [("TV2: Thành\n(Báo cáo này)", True, TEAL), "Hiệu chuẩn fixed-point trên validation (1–300), xây dựng mô hình số nguyên thuần 16b/48b, đặc tả RTL, xuất 8 ROM hex & 16 vector hồi quy, đo BER 28M bit.", "paper_float_updates.npz, H_dataset.zip (từ TV1).", "quantize.py, fixed_model.py, export_vectors.py, evaluate_fixed.py, verify_handover.py, fixed_point_spec.md, 8 ROM .hex, 16 vector, demo_trace."],
            [("TV3: Phúc", True, NAVY), "Thiết kế RTL VHDL (1 MAC 48-bit chia sẻ), viết testbench đọc vectors_input.hex, chạy Vivado XSim & tổng hợp FPGA.", "fixed_point_spec.md, 8 ROM .hex, 16 vector, demo_trace (từ TV2).", "RTL VHDL tổng hợp được, testbench PASS 16/16 vector, waveform, báo cáo tài nguyên LUT/FF/DSP/BRAM & timing."],
        ],
        [2.7, 5.2, 3.6, 5.0],
        font_size=9.5,
    )

    add_heading_2(doc, "1.2. Phạm vi phần trình bày của Thành viên 2 (Nguyễn Chí Thành)")
    add_bullet(doc, "Lượng tử hóa không mất mát độ chính xác: ", "Chuyển đổi 566.400 trọng số và 1.992 bias từ Float32 sang số nguyên có dấu bù hai (16-bit trọng số, 32-bit bias đồng bộ đơn vị tích) với độ lệch BER tại 25 dB chỉ +0,00014%.")
    add_bullet(doc, "Đặc tả số học bit-exact cho VHDL: ", "Chốt cơ chế làm tròn round-half-up (shift_right(acc + 2^(S-1), S)), bão hòa +32767, và bộ tích lũy thống nhất 48-bit khớp trực tiếp khối DSP48E1/E2.")
    add_bullet(doc, "Chuẩn hóa dữ liệu kiểm chứng & hồi quy: ", "Xuất 8 tệp ROM hex kèm SHA-256, 16 vector kiểm thử bao phủ mọi ca góc biên (số âm, -32768, sát ngưỡng 0, bão hòa 3 lớp) và demo_trace từng lớp.")

    # =========================================================================
    # CHƯƠNG 2 (TIÊU CHÍ 2): KHẢO SÁT TÀI LIỆU, GITHUB & SẢN PHẨM THƯƠNG MẠI
    # =========================================================================
    add_heading_1(doc, "CHƯƠNG 2. KHẢO SÁT CÁC CÔNG TRÌNH, MÃ NGUỒN VÀ CÔNG CỤ LIÊN QUAN")
    add_para(
        doc,
        "Trước khi thiết kế bộ lượng tử hóa và kiến trúc phần cứng cho bộ phát hiện bit OFDM, nhóm và Thành viên 2 đã tiến hành khảo sát có hệ thống các bài báo khoa học nền tảng, các mã nguồn mở trên GitHub và các bộ công cụ thương mại/mã nguồn mở chuyên dụng cho suy luận DNN trên FPGA.",
    )

    add_styled_table(
        doc,
        ["Nguồn / Công cụ khảo sát", "Đặc điểm kỹ thuật chính", "Ưu điểm", "Nhược điểm / Lý do nhóm điều chỉnh"],
        [
            [("1. Ye et al. (IEEE WCL 2018)\nGitHub: haoyye/OFDM_DNN", True, NAVY), "Mạng MLP 256→500→250→120→16 (7 mạng độc lập) dùng 2 block miền thời gian (pilot + data).", "Đặt nền móng phát hiện bit OFDM end-to-end không cần ước lượng kênh tường minh.", "Kích thước >2M tham số (baseline), quá nặng về BRAM/MAC cho FPGA tầm trung; đầu vào 2 block chưa tối ưu."],
            [("2. Brennsteiner et al. (2022)\nDOI: 10.1145/3494049", True, NAVY), "Kiến trúc Hình 2: đầu vào 128 I/Q sau FFT của 1 symbol, 2 lớp chung 128→600→304 + 8 nhánh 304→120→16.", "Giảm 4× số tham số (566.400 trọng số) nhờ chia sẻ 2 lớp đầu; chỉ dùng 1 symbol OFDM có 8 pilot comb.", "Bài báo gốc không công bố mã nguồn, thang range lượng tử hóa TF hay định dạng Qm.f chi tiết cho từng lớp."],
            [("3. Repo nhóm (TV1)\nTrungtd168/ofdm-mlp-detector", True, NAVY), "Tái lập Hình 2 trên PyTorch/CUDA (4 triệu kênh H_dataset); mô hình tốt nhất đạt BER 1,23% @ 25 dB.", "Dữ liệu tách bạch train (1–300) và test (301–400), cung cấp checkpoint FP32 chuẩn và demo_x.", "Vẫn là mô hình Float32 / fake-quantization trên PyTorch; chưa có bộ suy luận số nguyên và file ROM cho VHDL."],
            [("4. AMD/Xilinx Vitis AI (DPU)", True, TEAL), "IP bộ xử lý tensor thương mại hỗ trợ INT8 trên Zynq UltraScale+ / Alveo.", "Hiệu năng cao cho CNN/ResNet lớn, công cụ biên dịch tự động từ PyTorch/TF.", "Cồng kềnh cho MLP nhỏ, yêu cầu bộ nhớ DDR ngoài và chip UltraScale+ đắt tiền; INT8 PTQ làm tăng BER OFDM (+0,36% đến +0,72%)."],
            [("5. Xilinx FINN & hls4ml", True, TEAL), "Sinh RTL/HLS từ mô hình lượng tử hóa cực thấp (QONNX/Brevitas) dạng streaming.", "Độ trễ thấp nhờ pipeline toàn phần giữa các lớp.", "Streaming toàn phần tốn hàng trăm DSP cho mạng 566.400 trọng số; mã HLS sinh ra khó giải thích từng thanh ghi như RTL thuần."],
            [("6. Giải pháp đề xuất của TV2", True, ORANGE), "Custom Fixed-Point 16-bit per-layer + bộ tích lũy 48-bit + kiến trúc 1 MAC tuần tự chia sẻ.", "Đạt BER 1,227% @ 25 dB (khớp 99,994% Float32), chỉ tốn 1 DSP48, 0 bão hòa, đặc tả VHDL tường minh.", "Độ trễ ~566.400 chu kỳ/symbol (5,66 ms @ 100 MHz); có thể tăng tốc dễ dàng bằng N-MAC song song ở hướng mở rộng."],
        ],
        [3.4, 4.4, 4.1, 4.6],
        font_size=9.1,
    )

    add_para(
        doc,
        "Kết luận khảo sát: So với giải pháp thương mại dùng INT8 (như Vitis AI) vốn đòi hỏi tái huấn luyện QAT khắt khe và làm giảm mạnh chất lượng BER nếu lượng tử hóa sau huấn luyện (PTQ), việc tự thiết kế bộ lượng tử hóa 16-bit theo từng lớp (per-layer Qm.f) kết hợp bộ tích lũy 48-bit chuẩn DSP48 cho phép đạt độ chính xác gần như tuyệt đối so với Float32 ngay từ checkpoint đã huấn luyện, đồng thời giữ kiến trúc RTL gọn nhẹ (1 DSP48 duy nhất) phù hợp giảng dạy và triển khai trên FPGA Artix-7/Kintex-7/Zynq-7000.",
    )

    # =========================================================================
    # CHƯƠNG 3 (TIÊU CHÍ 3): MỤC TIÊU DỰ ÁN, YÊU CẦU & SPEC
    # =========================================================================
    add_heading_1(doc, "CHƯƠNG 3. MỤC TIÊU DỰ ÁN, YÊU CẦU HỆ THỐNG VÀ ĐẶC TẢ KỸ THUẬT")

    add_heading_2(doc, "3.1. Mục tiêu dự án")
    add_para(
        doc,
        "Xây dựng hoàn chỉnh tầng chuyển đổi mô hình học sâu OFDM-DNN từ miền số thực dấu phẩy động (Float32) sang mô hình số nguyên chính xác từng bit (bit-exact Fixed-Point) và bộ dữ liệu chuẩn hóa để bộ thu phần cứng VHDL đạt được độ tin cậy tương đương mô hình phần mềm, dễ dàng kiểm chứng trên Vivado XSim và tổng hợp lên FPGA.",
    )

    add_heading_2(doc, "3.2. Yêu cầu chức năng (Functional Requirements)")
    add_styled_table(
        doc,
        ["Mã", "Yêu cầu chức năng", "Tiêu chí nghiệm thu"],
        [
            ["FR1", "Nạp và kiểm tra toàn vẹn checkpoint Float32 của Thành viên 1.", "Xác nhận đúng shape 4 lớp (600×128, 304×600, 8×120×304, 8×16×120)."],
            ["FR2", "Hiệu chuẩn thang đo và số bit phần lẻ Qm.f không rò rỉ dữ liệu test.", "Chỉ lấy mẫu từ H_dataset/1..300 (15.360 khung); 0% cắt trọng số."],
            ["FR3", "Suy luận số nguyên thuần (pure integer) cho 1 symbol 128 I/Q → 112 bit dữ liệu.", "0 phép toán float trong infer_int; ánh xạ đúng branch×14+(loc−2)."],
            ["FR4", "Xuất 8 tệp ROM trọng số/bias dạng hex bù hai kèm bảng địa chỉ và SHA-256.", "Đọc ngược từ .hex phải tái tạo chính xác 100% ma trận lượng tử hóa."],
            ["FR5", "Cung cấp bộ vector kiểm thử & hồi quy kèm đáp án chuẩn và truy vết trung gian.", "16 vector (demo, OFDM, số âm, -32768, sát 0, bão hòa, ramp) + demo_trace."],
            ["FR6", "Đánh giá định lượng BER của Fixed-Point so với Float32 và LS trên tập test.", "Đo trên 100 tệp test 301..400 tại 5, 10, 15, 20, 25 dB (28 triệu bit)."],
        ],
        [1.4, 7.6, 7.5],
        font_size=9.5,
    )

    add_heading_2(doc, "3.3. Yêu cầu phi chức năng (Non-Functional Requirements)")
    add_styled_table(
        doc,
        ["Mã", "Yêu cầu phi chức năng", "Chỉ tiêu kỹ thuật"],
        [
            ["NFR1", "Độ chính xác suy luận (Accuracy / BER Fidelity)", "|BER_Fixed16 − BER_Float32| < 0,0005 ở mọi SNR; độ khớp bit ≥ 99,98%."],
            ["NFR2", "An toàn số học (Overflow & Saturation Safety)", "0 tràn bộ tích lũy (48-bit >= biên toán học 41-bit); 0 bão hòa ngoài ý muốn trên 250.000 symbol."],
            ["NFR3", "Tính tương thích phần cứng FPGA (Hardware Friendliness)", "1 bộ nhân-cộng 16×16→48b khớp 1 DSP48E1/E2; BRAM trọng số + bias ≈ 254 BRAM36K."],
            ["NFR4", "Tính khả chuyển & độc lập thư viện", "Tất cả script TV2 chỉ dùng Python 3 + NumPy (không cần PyTorch/GPU khi kiểm tra)."],
            ["NFR5", "Tính truy vết & gỡ lỗi nhanh (Debuggability)", "Cung cấp demo_trace từng neuron của 4 lớp để khoanh vùng sai lệch RTL trong vài phút."],
            ["NFR6", "Bảo toàn tính toàn vẹn tệp bàn giao", "Chuẩn xuống dòng LF cho mọi .hex/.txt qua .gitattributes, kèm SHA-256 manifest."],
        ],
        [1.4, 6.2, 8.9],
        font_size=9.5,
    )

    add_heading_2(doc, "3.4. Bảng đặc tả kỹ thuật tổng hợp (System Specification)")
    add_styled_table(
        doc,
        ["Thông số", "Giá trị đặc tả", "Thông số", "Giá trị đặc tả"],
        [
            ["Cấu hình OFDM", "64 FFT, CP=16, 8 pilot comb, 56 bin QPSK", "Định dạng đầu vào", "128 từ signed 16-bit Q4.12 (Re/Im xen kẽ)"],
            ["Kiến trúc DNN", "128 → 600 → 304 → 8 × (120 → 16)", "Độ rộng trọng số / Bias", "Signed 16-bit / Signed 32-bit (đồng bộ tích)"],
            ["Tổng số tham số", "566.400 trọng số + 1.992 bias = 568.392", "Độ rộng bộ tích lũy", "Signed 48-bit (toán học max 41b, thực đo 34b)"],
            ["Làm tròn & Kích hoạt", "Round-half-up (acc+2^(S-1))>>S → ReLU → +32767", "Quy tắc quyết định L3", "bit = 1 nếu acc(47) == '0' (acc >= 0)"],
            ["Chu kỳ tính toán (1 MAC)", "566.400 chu kỳ MAC (≈ 5,66 ms @ 100 MHz)", "FPGA mục tiêu khuyến nghị", "Artix-7 xc7a200t / Kintex-7 xc7k325t / Zynq xc7z045"],
        ],
        [3.6, 4.7, 3.7, 4.5],
        font_size=9.4,
    )

    # =========================================================================
    # CHƯƠNG 4 (TIÊU CHÍ 4): KIẾN TRÚC PHẦN CỨNG & SỐ HỌC FIXED-POINT
    # =========================================================================
    add_heading_1(doc, "CHƯƠNG 4. KIẾN TRÚC PHẦN CỨNG VÀ ĐẶC TẢ SỐ HỌC FIXED-POINT")

    add_heading_2(doc, "4.1. Kiến trúc phần cứng tổng thể (Top-Level & 6 Module con)")
    add_para(
        doc,
        "Để tối ưu diện tích phần cứng theo đúng tinh thần thiết kế hệ thống số (Multi-Cycle Shared Multiplier trong Lecture 8), mô hình 566.400 phép tính MAC được triển khai theo kiến trúc tái sử dụng một bộ nhân-cộng (1-MAC) 48-bit duy nhất điều phối bởi một máy trạng thái hữu hạn Moore (FSM). Toàn bộ hệ thống gói gọn trong thực thể top-level ofdm_dnn_detector gồm 6 module con chức năng như minh họa ở Hình 4.1.",
    )
    add_figure(
        doc,
        REPORTS_DIR / "datapath_architecture.png",
        "Hình 4.1. Sơ đồ khối kiến trúc phần cứng Top-Level ofdm_dnn_detector và 6 module con chức năng.",
        width_cm=16.3,
    )

    add_styled_table(
        doc,
        ["Module con", "Chức năng & Cấu trúc bên trong", "Giao diện tín hiệu & Tài nguyên ước tính"],
        [
            [("1. input_buffer", True, NAVY), "RAM đơn giản 128 × 16-bit lưu vector đầu vào I/Q xen kẽ sau FFT (định dạng Q4.12).", "Cổng ghi (wr_en, wr_addr[6:0], in_data[15:0]), cổng đọc (rd_addr[6:0], a_in). ~1 BRAM18K hoặc Distributed RAM."],
            [("2. rom_weight_bias", True, TEAL), "Chứa 4 Weight ROM (16-bit) và 4 Bias ROM (32-bit) khởi tạo từ 8 tệp .hex bù hai.", "Nhận rom_addr từ FSM, xuất đồng thời w_s16 và b_s32. Tổng ≈ 254 khối BRAM36K."],
            [("3. mac_unit_48b", True, NAVY), "1 bộ nhân signed 16×16 → 32-bit, mở rộng dấu 48-bit và cộng dồn; nạp trước resize(b_s32, 48).", "Khớp trực tiếp 1 khối DSP48E1/E2 trên FPGA Xilinx; thanh ghi acc[47:0] không bao giờ tràn."],
            [("4. round_relu_sat", True, TEAL), "Khối tổ hợp làm tròn round-half-up (cộng 2^(S-1), shift_right S), kẹp âm về 0 (ReLU) và bão hòa +32767.", "Nhận acc[47:0] và S∈{15,16,15}; xuất act[15:0] (không dùng cho L3)."],
            [("5. act_buffer", True, NAVY), "Bộ đệm lưu đầu ra lớp ẩn: L0 (600×16b), L1 (304×16b) và L2 (120×16b dùng chung qua 8 nhánh).", "Nhờ 8 nhánh độc lập, buffer L2 chỉ cần 120 từ thay vì 960 từ (tiết kiệm 87,5% bộ đệm L2)."],
            [("6. decision_unit", True, TEAL), "Xét dấu bit MSB của acc[47:0] tại L3 (bit = not acc(47)), bỏ 2 bit pilot mỗi nhánh (local 0, 1).", "Ghi trực tiếp 112 bit vào thanh ghi out_bits(0 to 111) theo chỉ số br×14 + (loc−2)."],
            [("fsm_controller", True, ORANGE), "Moore FSM 7 trạng thái (IDLE → LOAD_IQ → L0 → L1 → L2 → L3 → DONE) kèm bộ đếm out_cnt, in_cnt, br_cnt.", "Sinh tín hiệu điều khiển clr/en MAC, địa chỉ ROM/RAM, tham số dịch S và cờ out_valid/in_ready."],
        ],
        [3.3, 6.7, 6.5],
        font_size=9.3,
    )

    add_heading_2(doc, "4.2. Hiệu chuẩn dải giá trị và bảng định dạng Qm.f từng lớp")
    add_para(
        doc,
        "Dải giá trị của tín hiệu đầu vào và các lớp ẩn được đo lường trên 15.360 khung OFDM lấy mẫu từ 60 tệp thuộc tập kênh huấn luyện (H_dataset/1..300) ở toàn bộ dải SNR 5–25 dB, đảm bảo hoàn toàn độc lập với tập kiểm thử (301–400). Nhằm chống bão hòa trong phần cứng thực tế, số bit phần lẻ của kích hoạt được chọn với hệ số dự phòng biên độ +25% (margin = 1,25) trên cực đại đo được.",
    )
    cs = quant_params["calibration_stats"]
    add_styled_table(
        doc,
        ["Tín hiệu", "Min đo", "Max đo", "p99,99 (|·|)", "Định dạng chọn", "Dải biểu diễn"],
        [
            ["Đầu vào x (I/Q)", fmt_vn(cs["input_x"]["min"]), fmt_vn(cs["input_x"]["max"]), fmt_vn(cs["input_x"]["abs_p99_99"]), ("Q4.12 (16b)", True, TEAL), "[-8,0000 ; +7,9998]"],
            ["Sau L0 ReLU (a0)", "0,0000", fmt_vn(cs["after_L0_relu"]["max"]), fmt_vn(cs["after_L0_relu"]["abs_p99_99"]), ("Q5.11 (16b)", True, TEAL), "[0,0000 ; +15,9995]"],
            ["Sau L1 ReLU (a1)", "0,0000", fmt_vn(cs["after_L1_relu"]["max"]), fmt_vn(cs["after_L1_relu"]["abs_p99_99"]), ("Q7.9 (16b)", True, TEAL), "[0,0000 ; +63,9980]"],
            ["Sau L2 ReLU (a2)", "0,0000", fmt_vn(cs["after_L2_relu"]["max"]), fmt_vn(cs["after_L2_relu"]["abs_p99_99"]), ("Q9.7 (16b)", True, TEAL), "[0,0000 ; +255,9922]"],
            ["Logit L3 (z3)", fmt_vn(cs["L3_logits"]["min"], 2), fmt_vn(cs["L3_logits"]["max"], 2), fmt_vn(cs["L3_logits"]["abs_p99_99"], 2), ("Q26.22 (48b)", True, TEAL), "Không cắt (lấy dấu)"],
        ],
        [3.1, 2.1, 2.1, 2.3, 2.7, 4.2],
        aligns=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER],
        font_size=9.5,
    )

    add_styled_table(
        doc,
        ["Lớp", "Đầu vào (16b)", "Trọng số (16b)", "Bias (32b)", "Min Acc (toán)", "RTL Acc", "Dịch phải S", "Offset làm tròn", "Đầu ra"],
        [
            ["L0 (128→600)", "Q4.12", "Q2.14", "Q6.26", "39 bit", "48 bit", "15", "16384 (0x4000)", ("Q5.11 (ReLU)", True, TEAL)],
            ["L1 (600→304)", "Q5.11", "Q2.14", "Q7.25", "41 bit", "48 bit", "16", "32768 (0x8000)", ("Q7.9 (ReLU)", True, TEAL)],
            ["L2 (8×304→120)", "Q7.9", "Q3.13", "Q10.22", "40 bit", "48 bit", "15", "16384 (0x4000)", ("Q9.7 (ReLU)", True, TEAL)],
            ["L3 (8×120→16)", "Q9.7", "Q1.15", "Q10.22", "38 bit", "48 bit", "0", "0", ("Q26.22 (MSB)", True, TEAL)],
        ],
        [2.5, 1.5, 1.5, 1.6, 1.6, 1.3, 1.3, 2.6, 2.6],
        aligns=[WD_ALIGN_PARAGRAPH.LEFT] + [WD_ALIGN_PARAGRAPH.CENTER] * 8,
        font_size=9.0,
    )

    add_heading_2(doc, "4.3. Quy tắc số học chi tiết và đồng bộ 1:1 giữa Python & VHDL")
    add_para(
        doc,
        "Mọi phép tính trong fixed_model.py đều viết bằng số nguyên int64 để bảo đảm khớp từng bit với VHDL numeric_std. Đặc biệt, bước làm tròn sử dụng quy tắc round-half-up về phía +∞: cộng 2^(S-1) rồi dịch phải số học S bit. Do shift_right trên kiểu signed trong VHDL thực hiện phép chia sàn (floor division theo bội 2^S), biểu thức shift_right(acc + 2^(S-1), S) tự động xử lý chính xác cả số dương, số âm và điểm giữa +0,5/-0,5 mà không cần rẽ nhánh kiểm tra dấu.",
    )
    add_code_block(
        doc,
        """-- Quy chuẩn VHDL trong round_relu_sat & decision_unit (khớp 100% fixed_model.py):
acc := resize(bias_s32, 48);
for j in 0 to FAN_IN - 1 loop
    acc := acc + resize(a_in_s16 * w_s16, 48);
end loop;

-- Lớp ẩn L0, L1, L2 (ROUND_CONST = 2^(S-1)):
rounded := shift_right(acc + ROUND_CONST, S);
if rounded < 0 then
    act_out <= to_signed(0, 16);      -- ReLU kẹp âm về 0x0000
elsif rounded > 32767 then
    act_out <= to_signed(32767, 16);  -- Bão hòa dương về 0x7FFF (cấm wrap-around)
else
    act_out <= resize(rounded, 16);
end if;

-- Lớp cuối L3 (lấy dấu trực tiếp từ acc 48-bit):
bit_out <= not acc(47);               -- '1' khi acc >= 0, '0' khi acc < 0""",
    )

    add_heading_2(doc, "4.4. Cấu trúc 8 tệp ROM hex và công thức đánh địa chỉ")
    rom_rows = []
    for r in rom_manifest["roms"]:
        rom_rows.append([
            r["filename"],
            f"{r['depth']:,}".replace(",", "."),
            f"{r['word_bits']} bit ({r['hex_digits']} hex)",
            r["q_format"],
            r["addressing"],
        ])
    add_styled_table(
        doc,
        ["Tệp ROM", "Số dòng (Depth)", "Độ rộng từ", "Định dạng", "Công thức địa chỉ (0-based)"],
        rom_rows,
        [2.6, 2.3, 2.6, 1.8, 7.2],
        aligns=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.LEFT],
        font_size=9.3,
    )

    # =========================================================================
    # CHƯƠNG 5 (TIÊU CHÍ 5): KIỂM CHỨNG, TESTBENCH & KẾT QUẢ THỰC NGHIỆM
    # =========================================================================
    add_heading_1(doc, "CHƯƠNG 5. KIỂM CHỨNG PHẦN CỨNG, TESTBENCH VÀ KẾT QUẢ THỰC NGHIỆM")

    add_heading_2(doc, "5.1. Chiến lược kiểm thử đa tầng (Unit Test → Sub-module → Top-Level)")
    add_bullet(doc, "Kiểm thử đơn vị số học (Unit Test): ", "Kiểm tra vòng lặp chuyển đổi bù hai 16/32/48-bit qua mọi cực trị, kiểm chứng làm tròn số âm & điểm giữa (+5, +6, -5, -6, -7 với S=2) và ngưỡng quyết định acc = 0 vs acc = -1.")
    add_bullet(doc, "Kiểm thử mức Module con (Sub-module Verification): ", "Đối chiếu từng tầng của ofdm_dnn_detector thông qua tệp demo_trace.txt / demo_trace.json (chứa toàn bộ 600 giá trị acc & act của L0, 304 của L1, 8×120 của L2 và 128 logit của L3 cho Symbol 0). Khi testbench của module con (mac_unit_48b hoặc round_relu_sat) hoặc một lớp bị sai, kỹ sư chỉ cần đối chiếu trực tiếp chỉ số đầu tiên bị lệch.")
    add_bullet(doc, "Kiểm thử mức Top-Level (16 vector hồi quy tự động): ", "File vectors_input.hex (2.048 dòng hex Q4.12) và vectors_expected.txt (16 × 112 bit) cho phép testbench VHDL top-level tự động nạp tuần tự từng symbol qua handshake in_valid/in_ready, chờ out_valid và so sánh bit-exact toàn bộ 16 × 112 = 1.792 bit dữ liệu.")

    add_heading_2(doc, "5.2. Bộ 16 vector kiểm thử và hồi quy")
    vec_rows = []
    for v in vectors_meta["vectors"]:
        sat_str = "/".join(str(x) for x in v["saturation_counts_L0_L1_L2"])
        vec_rows.append([
            str(v["index"]),
            v["name"],
            v["category"],
            str(v["neg_input_count"]),
            str(v["closest_zero_data_logit_acc"]),
            sat_str,
        ])
    add_styled_table(
        doc,
        ["Idx", "Tên ca kiểm thử", "Nhóm", "Đầu vào âm", "Logit sát 0 nhất", "Bão hòa L0/1/2"],
        vec_rows,
        [1.0, 5.8, 2.7, 2.0, 2.7, 2.3],
        aligns=[WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.CENTER],
        font_size=8.8,
    )

    add_heading_2(doc, "5.3. Kết quả đánh giá BER trên 250.000 symbol test (28 triệu bit)")
    add_para(
        doc,
        "Thực hiện đánh giá trên toàn bộ 100 tệp kênh test độc lập (H_dataset/301..400), mỗi tệp lấy 500 kênh tương ứng 50.000 symbol/SNR (5.600.000 bit dữ liệu/SNR; tổng 28.000.000 bit) tại 5 mức SNR 5, 10, 15, 20, 25 dB. Trước khi bật tăng tốc GEMM số nguyên, script khẳng định độ trùng khớp 0-LSB (từng số nguyên trong 128 thanh ghi acc L3) so với phép nhân int64 thuần.",
    )
    ber_rows = []
    for r in ber_summary["rows"]:
        agree = 100.0 * (1.0 - r["bit_diff_vs_float"] / r["data_bits"])
        ber_rows.append([
            f"{r['snr_db']} dB",
            f"{r['float32_ber']:.6f}",
            (f"{r['fixed16_ber']:.6f}", True, TEAL),
            f"{r['delta_ber_fixed_minus_float']:+.6f}",
            f"{agree:.4f}%",
            f"{r['ls_ber']:.6f}",
        ])
    add_styled_table(
        doc,
        ["SNR", "Float32 DNN", "Fixed-Point 16b", "Chênh lệch", "Độ khớp bit vs Float32", "LS (8 pilot)"],
        ber_rows,
        [1.7, 2.8, 2.9, 2.7, 3.6, 2.8],
        aligns=[WD_ALIGN_PARAGRAPH.CENTER] + [WD_ALIGN_PARAGRAPH.RIGHT] * 5,
        font_size=9.5,
    )

    add_figure(
        doc,
        REPORTS_DIR / "ber_fixed_vs_float_ls.png",
        "Hình 5.1. Đường cong BER của Fixed-Point 16-bit trùng khít Float32 và vượt trội LS trên tập test (301–400).",
        width_cm=14.0,
    )
    add_figure(
        doc,
        REPORTS_DIR / "quant_ablation.png",
        "Hình 5.2. So sánh Validation BER giữa Float32, Fixed-Point 16-bit (per-layer / đồng nhất) và PTQ 8-bit.",
        width_cm=14.0,
    )

    add_callout(
        doc,
        "Kết quả kiểm chứng tự động (verify_handover.py — 7/7 PASS) & Kịch bản Demo trực tiếp:",
        "• Toàn bộ 7 hạng mục kiểm chứng (số học bù hai, SHA-256 ROM, suy luận độc lập chỉ đọc .hex, demo_trace từng lớp, demo h=[1] đúng 112/112 bit, độ phủ hồi quy, nhất quán BER) đều PASS.\n"
        "• Trên toàn bộ 250.000 symbol test: số lần bão hòa = [0, 0, 0]; độ rộng bộ tích lũy thực đo tối đa = [31, 32, 31, 34] bit.\n"
        "• Kịch bản demo trực tiếp trước giảng viên: (1) chạy `python verify_handover.py` chứng minh tái tạo ROM→bit 100%; (2) chạy `python quantize.py --weight-bits 8` hoặc đổi `--margin` để minh họa tác động tham số lượng tử hóa ngay tại chỗ.",
    )

    # =========================================================================
    # CHƯƠNG 6 (TIÊU CHÍ 6): ÁNH XẠ LÝ THUYẾT MÔN HỌC (SLIDES VHDL)
    # =========================================================================
    add_heading_1(doc, "CHƯƠNG 6. ÁNH XẠ KIẾN THỨC LÝ THUYẾT MÔN HỌC (SLIDES VHDL)")
    add_para(
        doc,
        "Mọi lựa chọn kiến trúc và cú pháp trong phần việc của Thành viên 2 đều xuất phát trực tiếp từ nền tảng lý thuyết trong bộ bài giảng Slides VHDL của TS. Võ Lê Cường (Lectures 1–8). Tài liệu giải thích chi tiết từng slide được tách riêng trong file GiaiThich_LyThuyet_SlidesVHDL_ThanhVien2.docx để phục vụ tra cứu và vấn đáp; Bảng dưới đây tóm tắt các điểm ánh xạ cốt lõi:",
    )
    add_styled_table(
        doc,
        ["Bài giảng (Slides VHDL)", "Kiến thức cơ bản được áp dụng", "Áp dụng cụ thể trong thiết kế & code Thành viên 2"],
        [
            ["Lecture 1\n(Slides 6, 17–21, 32, 34–37)", "Biểu diễn số bù hai, HW-SW co-design, quy tắc 10% design / 90% validation, kiến trúc FPGA LUT/BRAM & Moore FSM.", "Chọn số bù hai thống nhất; Python lo hiệu chuẩn/kiểm chứng (90% effort); chọn FPGA ≥ 260 BRAM36K; FSM Moore 7 trạng thái."],
            ["Lecture 2\n(Slides 6–7, 13–19, 28–36)", "Định dạng hex/nhị phân, vector bit-select, mảng memory, parameter/localparam, phân cấp module & phát hiện overflow.", "Xuất ROM hex 16b/32b; xét bit dấu acc(47); tham số hóa S, FAN_IN; chia 6 module con và kiểm tra min_acc_bits."],
            ["Lecture 3\n(Slides 7–17, 32–42)", "Testbench tự động, bẫy wrap-around vòng lặp, dịch số học (>>>) vs logic (>>), mạch MAC 16×16 & Mux 2:1 (? :).", "Tạo 16 vector góc biên (-32768, sát 0, bão hòa); dùng shift_right trên signed; MAC 16×16→48b; ReLU & Sat bằng Mux."],
            ["Lecture 4\n(Slides 11–25, 32–34)", "Flip-flop reset đồng bộ, Blocking (=) cho tổ hợp vs Non-blocking (<=) cho tuần tự, nhánh if/else đầy đủ tránh latch.", "Mô tả logic round_relu_sat bằng tổ hợp đầy đủ mọi nhánh (<0, >32767, else) không sinh latch ngoài ý muốn."],
            ["Lecture 5\n(Slides 4–6, 10–19)", "Bộ đếm reset/enable, shifter giữ bit dấu, chuẩn mã hóa FSM 2 khối kết hợp bộ đếm.", "Shifter giữ dấu trong shift_right; cấu trúc fsm_controller + bộ đếm in_cnt/out_cnt/br_cnt điều khiển 566.400 chu kỳ."],
            ["Lecture 6\n(Slides 11–19, 22–34)", "File I/O ($fopen, $fscanf), phần mềm sinh input/expected cho testbench, $readmemh nạp ROM hex, function/task.", "Chính bộ export_vectors.py sinh vectors_input.hex + vectors_expected.txt + 8 ROM .hex theo đúng mô hình Slide 11 & 18–19."],
            ["Lecture 7\n(Slides 2–7, 17–22, 29–40)", "Thứ tự ưu tiên tổng hợp (Functionality → Timing → Area → Power), ràng buộc clock/delay, Setup/Hold & đánh đổi Area vs Delay.", "Ưu tiên đúng bit trước (Functionality), chọn 1-MAC để tối ưu Area & đạt Timing an toàn (1 DSP48/lần tính)."],
            ["Lecture 8\n(Slides 3–12, 21–33, 39–54)", "Loop unrolling vs FSM+Counter, Multi-Cycle Shared Multiplier, Late-Arriving Signals & Logic Reorganization, tách FF reset.", "Thay 566.400 phép nhân bằng 1 MAC đa chu kỳ; tiền đồng bộ bias (Q_acc) & bỏ shift ở L3 để rút ngắn critical path."],
        ],
        [3.1, 6.2, 7.2],
        font_size=9.1,
    )

    # =========================================================================
    # CHƯƠNG 7 (TIÊU CHÍ 7): CẢI TIẾN HƯỚNG TỚI A/A+ VÀ KẾT LUẬN
    # =========================================================================
    add_heading_1(doc, "CHƯƠNG 7. CẢI TIẾN KỸ THUẬT, TỐI ƯU HÓA VÀ KẾT LUẬN")

    add_heading_2(doc, "7.1. Các cải tiến và tối ưu phi chức năng đã thực hiện (hướng tới A / A+)")
    add_bullet(doc, "1. Tiền đồng bộ Bias về đơn vị tích (Logic Reorganization — Lecture 8): ", "Thay vì lưu bias 16-bit rồi phải dịch trái/căn chỉnh động trong critical path của bộ cộng mỗi nơ-ron, TV2 đồng bộ trực tiếp bias sang Q_{f_in+f_w} dạng 32-bit ở bước ngoại tuyến. Phần cứng chỉ việc resize(bias_s32, 48) để nạp sẵn vào thanh ghi tích lũy.")
    add_bullet(doc, "2. Tái sử dụng 1 bộ MAC 48-bit chuẩn DSP48E1/E2 (Area Optimization): ", "Giảm tài nguyên nhân từ hàng trăm/ngàn bộ nhân xuống đúng 1 khối DSP48, bám sát mô hình Multi-Cycle Shared Multiplier (Lecture 8, Slide 29–30 giúp giảm ~3× diện tích).")
    add_bullet(doc, "3. Tái sử dụng bộ đệm nhánh 120 từ ở Layer 2 (Memory Optimization): ", "Nhờ kiến trúc 8 nhánh độc lập sau L1, bộ nhớ act_buffer của L2 chỉ cần 120×16-bit (tính xong L2 nhánh b thì chạy luôn L3 nhánh b) — tiết kiệm 87,5% dung lượng RAM cho tầng L2.")
    add_bullet(doc, "4. Quyết định bit không cần dịch/làm tròn ở Layer 3 (Timing & Area Optimization): ", "Lớp cuối chỉ cần kiểm tra dấu logit (acc >= 0) nên loại bỏ hoàn toàn mạch cộng làm tròn 48-bit và bộ dịch tại tầng ra, thay bằng đúng 1 cổng đảo trên bit dấu `not acc(47)`.")
    add_bullet(doc, "5. Hỗ trợ bỏ qua 16 neuron pilot ở L3 (Throughput & Power Optimization): ", "Trong 128 đầu ra chỉ có 112 bit dữ liệu; phần cứng có thể bỏ qua local_idx 0 và 1 của mỗi nhánh để giảm thêm 1.920 chu kỳ MAC/symbol và giảm công suất chuyển mạch.")
    add_bullet(doc, "6. Chuỗi hồi quy & truy vết tự động hóa hoàn toàn: ", "Khác với kiểm thử thủ công rời rạc, bộ công cụ verify_handover.py + demo_trace + 16 ca góc biên giúp rút ngắn thời gian tích hợp với Thành viên 3 xuống tối thiểu.")

    add_heading_2(doc, "7.2. Hạn chế hiện tại và hướng phát triển tiếp theo")
    add_para(
        doc,
        "Kiến trúc 1-MAC tuần tự tối ưu tuyệt đối về diện tích (1 DSP48) nhưng có độ trễ suy luận ~566.400 chu kỳ (~5,66 ms tại 100 MHz), chưa phù hợp các chuẩn Wi-Fi/5G tốc độ symbol cấp micro-giây nếu không song song hóa. Hướng nâng cấp tự nhiên là nhân bản thành P = 8 hoặc P = 16 làn MAC song song (đặc biệt rất dễ mở rộng tại 8 nhánh L2/L3 vốn hoàn toàn độc lập) và kết hợp kỹ thuật Weight Pruning + QAT 8-bit từ Thành viên 1 để giảm 2–4× dung lượng BRAM36K.",
    )

    add_heading_2(doc, "7.3. Kết luận")
    add_para(
        doc,
        "Phần việc của Thành viên 2 (Nguyễn Chí Thành) đã hoàn thành toàn diện, đạt tất cả các yêu cầu kỹ thuật và nghiệm thu: mô hình Fixed-Point 16-bit/48-bit đạt BER 1,2269% tại 25 dB (trùng khít Float32 với độ khớp bit 99,9944%, vượt trội LS 4,7057% và 0 lần bão hòa), 8 tệp ROM hex, 16 vector kiểm thử/hồi quy, tệp truy vết từng lớp demo_trace, đặc tả phần cứng fixed_point_spec.md và bộ kiểm chứng tự động 7/7 PASS sẵn sàng bàn giao cho Thành viên 3 triển khai VHDL và tổng hợp trên Vivado.",
    )

    out_path = REPORTS_DIR / "BaoCao_FinalProject_ThanhVien2_Thanh.docx"
    doc.save(out_path)
    print(f"[word_report] Saved Final Project Word report -> {out_path}")


if __name__ == "__main__":
    build_report()
