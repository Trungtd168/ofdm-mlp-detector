"""Build Member 2 (Thành) 15-slide Vietnamese PowerPoint report (.pptx).

Aligned 1-to-1 with all 7 Final Project grading criteria while preserving the
clean visual design of Member 1's presentation:
  1. Cover
  2. (Rubric 1) Phân chia công việc nhóm & luồng bàn giao
  3. (Rubric 2) Khảo sát bài báo, GitHub & sản phẩm thương mại + ưu/nhược điểm
  4. (Rubric 3) Mục tiêu, Yêu cầu chức năng / phi chức năng & Spec
  5. (Rubric 4) Kiến trúc phần cứng Top-Level & 6 module con (datapath_architecture.png)
  6. (Rubric 4) Kiến trúc Datapath số học 5 bước, làm tròn số âm & FSM
  7. Hiệu chuẩn Qm.f trên 15.360 khung validation (1–300)
  8. Bảng Qm.f 4 lớp, Bias 32b đồng bộ & Bộ tích lũy 48b DSP48
  9. Kết quả BER Fixed-Point 16-bit vs Float32 vs LS (ber_fixed_vs_float_ls.png)
 10. So sánh độ rộng bit 16b vs PTQ 8b & tài nguyên tích lũy thực đo (quant_ablation.png)
 11. 8 tệp ROM hex bù hai & tài nguyên BRAM36K / mã FPGA khuyến nghị
 12. (Rubric 5) Chiến lược kiểm thử Top/Sub-module, 16 vector hồi quy & demo_trace
 13. (Rubric 5) Kết quả kiểm chứng 7/7 PASS & Kịch bản Demo trực tiếp
 14. (Rubric 6) Ánh xạ lý thuyết Slides VHDL (Lectures 1–8) vào thiết kế & code
 15. (Rubric 7) Cải tiến hướng tới A/A+ & Kết luận bàn giao Thành viên 3
"""

import json
import shutil
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.oxml import parse_xml
from pptx.util import Inches, Pt


BASE_DIR = Path(__file__).resolve().parent
REPORTS_DIR = BASE_DIR / "reports"
ARTIFACTS_DIR = BASE_DIR / "artifacts"
ROM_DIR = BASE_DIR / "rom"
VECTORS_DIR = BASE_DIR / "vectors"

# Member 1 palette
NAVY = RGBColor(0x10, 0x2A, 0x43)
TEAL = RGBColor(0x00, 0x7C, 0x7C)
KICKER_TEAL = RGBColor(0x58, 0xB8, 0xB0)
ORANGE = RGBColor(0xD9, 0x5F, 0x2B)
CARD_BG = RGBColor(0xED, 0xF2, 0xF5)
ALT_ROW = RGBColor(0xF2, 0xF6, 0xF9)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
MUTED = RGBColor(0x5C, 0x6F, 0x82)
SUBTITLE_COVER = RGBColor(0xCB, 0xD5, 0xE1)

FONT_NAME = "Arial"


def generate_charts(ber_summary):
    """Generate high-DPI BER curve and quantization ablation bar chart."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    plt.rcParams["font.family"] = "DejaVu Sans"

    rows = ber_summary["rows"]
    snrs = [r["snr_db"] for r in rows]
    ls_ber = [r["ls_ber"] * 100.0 for r in rows]
    f32_ber = [r["float32_ber"] * 100.0 for r in rows]
    fx16_ber = [r["fixed16_ber"] * 100.0 for r in rows]

    fig, ax = plt.subplots(figsize=(7.2, 4.6), dpi=220)
    fig.patch.set_facecolor("white")
    ax.set_facecolor("white")

    ax.plot(snrs, ls_ber, color="#D95F2B", marker="o", markersize=7, linewidth=2.4, label="LS (8 pilot)", zorder=3)
    ax.plot(snrs, f32_ber, color="#102A43", linestyle="--", linewidth=2.6, label="DNN Float32", zorder=4)
    ax.plot(snrs, fx16_ber, color="#007C7C", marker="o", markersize=6.5, linewidth=2.2, label="DNN Fixed-Point 16-bit", zorder=5)

    ax.set_xticks(snrs)
    ax.set_ylim(0, 20.0)
    ax.set_yticks(np.arange(0, 20.1, 2.0))
    ax.set_yticklabels([f"{y:.1f}" for y in np.arange(0, 20.1, 2.0)], fontsize=10, color="#102A43")
    ax.set_xticklabels([str(s) for s in snrs], fontsize=10.5, color="#102A43")
    ax.set_xlabel("SNR (dB)", fontsize=10.5, fontweight="bold", color="#102A43", labelpad=8)
    ax.set_ylabel("BER (%)", fontsize=10.5, fontweight="bold", color="#102A43", labelpad=8)
    ax.yaxis.grid(True, color="#D8E2EA", linewidth=0.8, zorder=0)
    ax.xaxis.grid(False)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    ax.spines["left"].set_color("#CBD5E1")
    ax.spines["bottom"].set_color("#CBD5E1")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.15), ncol=3, frameon=False, fontsize=10)
    plt.tight_layout()
    ber_chart_path = REPORTS_DIR / "ber_fixed_vs_float_ls.png"
    fig.savefig(ber_chart_path, dpi=220, bbox_inches="tight", facecolor="white")
    plt.close(fig)

    labels = ["Float32\n(chuẩn)", "Fixed 16b\nper-layer", "Fixed 16b\nđồng nhất", "PTQ 8b\nper-layer", "PTQ 8b\nđồng nhất"]
    vals = [5.621, 5.622, 5.623, 5.978, 6.336]
    colors = ["#102A43", "#007C7C", "#2A9D8F", "#D95F2B", "#D95F2B"]

    fig, ax = plt.subplots(figsize=(7.6, 4.3), dpi=220)
    fig.patch.set_facecolor("white")
    ax.set_facecolor("white")
    bars = ax.bar(labels, vals, width=0.52, color=colors, zorder=3)
    for bar, v in zip(bars, vals):
        ax.text(
            bar.get_x() + bar.get_width() / 2.0, v + 0.14,
            f"{v:.3f}%".replace(".", ","),
            ha="center", va="bottom", fontsize=10.5, fontweight="bold", color="#102A43",
        )
    ax.set_ylim(0, 7.6)
    ax.set_yticks(np.arange(0, 7.6, 1.0))
    ax.set_yticklabels([f"{y:.1f}" for y in np.arange(0, 7.6, 1.0)], fontsize=10, color="#102A43")
    ax.set_xticks(range(len(labels)))
    ax.set_xticklabels(labels, fontsize=9.8, color="#102A43")
    ax.set_ylabel("Validation BER (%)", fontsize=10.5, fontweight="bold", color="#102A43", labelpad=8)
    ax.yaxis.grid(True, color="#D8E2EA", linewidth=0.8, zorder=0)
    ax.xaxis.grid(False)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    ax.spines["left"].set_color("#CBD5E1")
    ax.spines["bottom"].set_color("#CBD5E1")
    plt.tight_layout()
    ablation_chart_path = REPORTS_DIR / "quant_ablation.png"
    fig.savefig(ablation_chart_path, dpi=220, bbox_inches="tight", facecolor="white")
    plt.close(fig)

    return ber_chart_path, ablation_chart_path


def set_slide_bg(slide, color):
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_rect(slide, left, top, width, height, fill_color, line_color=None, line_pt=0.75):
    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, left, top, width, height)
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill_color
    if line_color is None:
        shape.line.fill.background()
    else:
        shape.line.color.rgb = line_color
        shape.line.width = Pt(line_pt)
    return shape


def add_textbox(
    slide, left, top, width, height, text="", font_size=14,
    bold=False, color=NAVY, align=PP_ALIGN.LEFT, valign=MSO_ANCHOR.TOP,
    line_spacing=1.15, word_wrap=True
):
    tb = slide.shapes.add_textbox(left, top, width, height)
    tf = tb.text_frame
    tf.word_wrap = word_wrap
    tf.vertical_anchor = valign
    tf.margin_left = Inches(0.04)
    tf.margin_right = Inches(0.04)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    p = tf.paragraphs[0]
    p.alignment = align
    p.line_spacing = line_spacing
    run = p.add_run()
    run.text = text
    run.font.name = FONT_NAME
    run.font.size = Pt(font_size)
    run.font.bold = bold
    run.font.color.rgb = color
    return tb


def add_paragraphs(
    slide, left, top, width, height, items,
    font_size=14, color=NAVY, space_after=6, line_spacing=1.15, valign=MSO_ANCHOR.TOP
):
    tb = slide.shapes.add_textbox(left, top, width, height)
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = valign
    tf.margin_left = Inches(0.04)
    tf.margin_right = Inches(0.04)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    for idx, item in enumerate(items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.space_after = Pt(space_after)
        p.line_spacing = line_spacing
        if isinstance(item, tuple):
            txt, bld, clr = item
        else:
            txt, bld, clr = item, False, color
        run = p.add_run()
        run.text = txt
        run.font.name = FONT_NAME
        run.font.size = Pt(font_size)
        run.font.bold = bld
        run.font.color.rgb = clr if clr is not None else color
    return tb


def add_header_footer(slide, title, source_text, slide_num):
    set_slide_bg(slide, WHITE)
    add_textbox(
        slide, Inches(0.65), Inches(0.36), Inches(12.0), Inches(0.65),
        title, font_size=25, bold=True, color=NAVY,
    )
    add_rect(slide, Inches(0.65), Inches(1.04), Inches(0.82), Inches(0.055), TEAL)
    add_textbox(
        slide, Inches(0.65), Inches(7.04), Inches(10.8), Inches(0.30),
        source_text, font_size=9.5, color=MUTED,
    )
    add_textbox(
        slide, Inches(12.1), Inches(7.04), Inches(0.6), Inches(0.30),
        str(slide_num), font_size=10, color=MUTED, align=PP_ALIGN.RIGHT,
    )


def set_cell_border(cell, color_hex="CBD5E1", sz="6"):
    tcPr = cell._tc.get_or_add_tcPr()
    for edge in ("lnL", "lnR", "lnT", "lnB"):
        existing = tcPr.find(qn(f"a:{edge}"))
        if existing is not None:
            tcPr.remove(existing)
        ln = parse_xml(
            f'<a:{edge} xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" w="{int(sz)*1270}" cap="flat" cmpd="sng" algn="ctr">'
            f'<a:solidFill><a:srgbClr val="{color_hex}"/></a:solidFill>'
            f'</a:{edge}>'
        )
        tcPr.append(ln)


def add_styled_table(
    slide, left, top, width, height, col_widths, headers, rows,
    font_size=11.0, header_size=11.2, aligns=None, row_height=None
):
    n_rows = 1 + len(rows)
    n_cols = len(headers)
    table_shape = slide.shapes.add_table(n_rows, n_cols, left, top, width, height)
    tbl = table_shape.table
    for c_idx, w in enumerate(col_widths):
        tbl.columns[c_idx].width = w
    if row_height is not None:
        for r_idx in range(n_rows):
            tbl.rows[r_idx].height = row_height

    for c_idx, h_text in enumerate(headers):
        cell = tbl.cell(0, c_idx)
        cell.fill.solid()
        cell.fill.fore_color.rgb = NAVY
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        cell.margin_left = Inches(0.07)
        cell.margin_right = Inches(0.07)
        cell.margin_top = Inches(0.03)
        cell.margin_bottom = Inches(0.03)
        set_cell_border(cell, "102A43", "6")
        p = cell.text_frame.paragraphs[0]
        p.alignment = aligns[c_idx] if aligns else PP_ALIGN.LEFT
        run = p.add_run()
        run.text = h_text
        run.font.name = FONT_NAME
        run.font.size = Pt(header_size)
        run.font.bold = True
        run.font.color.rgb = WHITE

    for r_idx, row in enumerate(rows):
        bg = WHITE if r_idx % 2 == 0 else ALT_ROW
        for c_idx, val in enumerate(row):
            cell = tbl.cell(r_idx + 1, c_idx)
            cell.fill.solid()
            cell.fill.fore_color.rgb = bg
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.margin_left = Inches(0.07)
            cell.margin_right = Inches(0.07)
            cell.margin_top = Inches(0.03)
            cell.margin_bottom = Inches(0.03)
            set_cell_border(cell, "CBD5E1", "4")
            p = cell.text_frame.paragraphs[0]
            p.alignment = aligns[c_idx] if aligns else PP_ALIGN.LEFT
            if isinstance(val, tuple):
                txt, bld, clr = val
            else:
                txt, bld, clr = str(val), False, NAVY
            run = p.add_run()
            run.text = txt
            run.font.name = FONT_NAME
            run.font.size = Pt(font_size)
            run.font.bold = bld
            run.font.color.rgb = clr if clr is not None else NAVY

    return table_shape


def add_flow_box(slide, left, top, width, height, title, subtitle="", fill=CARD_BG, title_color=NAVY):
    add_rect(slide, left, top, width, height, fill)
    tb = slide.shapes.add_textbox(left + Inches(0.08), top + Inches(0.06), width - Inches(0.16), height - Inches(0.12))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p1 = tf.paragraphs[0]
    p1.alignment = PP_ALIGN.CENTER
    p1.space_after = Pt(2)
    r1 = p1.add_run()
    r1.text = title
    r1.font.name = FONT_NAME
    r1.font.size = Pt(13.5)
    r1.font.bold = True
    r1.font.color.rgb = title_color
    if subtitle:
        p2 = tf.add_paragraph()
        p2.alignment = PP_ALIGN.CENTER
        r2 = p2.add_run()
        r2.text = subtitle
        r2.font.name = FONT_NAME
        r2.font.size = Pt(11.0)
        r2.font.color.rgb = NAVY


def add_arrow_text(slide, left, top, width=Inches(0.38), height=Inches(0.48)):
    add_textbox(
        slide, left, top, width, height, "→",
        font_size=20, bold=True, color=TEAL,
        align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE,
    )


def fmt_vn(val, dec=4):
    return f"{val:.{dec}f}".replace(".", ",")


def build_deck():
    quant_params = json.loads((ARTIFACTS_DIR / "quantization_params.json").read_text(encoding="utf-8"))
    ber_summary = json.loads((REPORTS_DIR / "ber_summary.json").read_text(encoding="utf-8"))

    ber_chart_path, ablation_chart_path = generate_charts(ber_summary)
    arch_diagram_path = REPORTS_DIR / "datapath_architecture.png"

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    # =========================================================================
    # SLIDE 1: Cover
    # =========================================================================
    s1 = prs.slides.add_slide(blank)
    set_slide_bg(s1, NAVY)
    add_rect(s1, Inches(0.75), Inches(0.95), Inches(0.95), Inches(0.065), ORANGE)
    add_textbox(
        s1, Inches(0.75), Inches(1.40), Inches(11.0), Inches(0.45),
        "BÁO CÁO FINAL PROJECT — PHẦN VIỆC THÀNH VIÊN 2",
        font_size=14, bold=True, color=KICKER_TEAL,
    )
    add_textbox(
        s1, Inches(0.75), Inches(1.98), Inches(11.8), Inches(1.85),
        "Lượng tử hóa Fixed-Point,\nKiến trúc Phần cứng & Kiểm thử DNN",
        font_size=38, bold=True, color=WHITE, line_spacing=1.15,
    )
    add_textbox(
        s1, Inches(0.75), Inches(4.02), Inches(11.5), Inches(0.55),
        "Khảo sát • Đặc tả Spec • Datapath 1-MAC 48-bit • ROM & Vector • Lý thuyết Slides VHDL",
        font_size=17.5, color=WHITE,
    )
    add_textbox(
        s1, Inches(0.75), Inches(4.78), Inches(11.5), Inches(0.45),
        "Bộ phát hiện bit OFDM (Kiến trúc Hình 2 Brennsteiner)  |  GVHD: TS. Võ Lê Cường",
        font_size=14, color=SUBTITLE_COVER,
    )
    add_textbox(
        s1, Inches(0.75), Inches(6.65), Inches(11.0), Inches(0.35),
        "Nguyễn Chí Thành — Thành viên 2  |  14/12/2026  |  Branch: Thành",
        font_size=12, color=SUBTITLE_COVER,
    )

    # =========================================================================
    # SLIDE 2 (Rubric 1): Phân chia công việc nhóm & luồng bàn giao
    # =========================================================================
    s2 = prs.slides.add_slide(blank)
    add_header_footer(
        s2,
        "Phân chia công việc nhóm và luồng bàn giao (Tiêu chí 1)",
        "Nguồn: Phân công đồ án VHDL nhóm & repo Trungtd168/ofdm-mlp-detector (branch Thành)",
        2,
    )
    add_flow_box(s2, Inches(0.65), Inches(1.42), Inches(3.55), Inches(1.18), "TV1: Trung", "Mô phỏng OFDM & Train Float32/QAT", fill=CARD_BG)
    add_arrow_text(s2, Inches(4.30), Inches(1.76), Inches(0.55), Inches(0.5))
    add_flow_box(s2, Inches(4.92), Inches(1.42), Inches(3.55), Inches(1.18), "TV2: Nguyễn Chí Thành", "Fixed-Point 16b/48b • ROM • Vector", fill=CARD_BG, title_color=TEAL)
    add_arrow_text(s2, Inches(8.57), Inches(1.76), Inches(0.55), Inches(0.5))
    add_flow_box(s2, Inches(9.20), Inches(1.42), Inches(3.48), Inches(1.18), "TV3: Phúc", "RTL VHDL • Vivado XSim & Tổng hợp", fill=CARD_BG)

    team_rows = [
        [("TV1: Trung", True, NAVY), "Mô phỏng kênh WINNER II (FFT 64, CP 16, 8 pilot), train mô hình Hình 2.", "paper_float_updates.npz, demo_x, BER Float32 & LS."],
        [("TV2: Thành\n(Phần này)", True, TEAL), "Hiệu chuẩn Qm.f trên validation (1–300), viết suy luận int64, đặc tả RTL, xuất ROM & đo BER 28M bit.", "fixed_point_spec.md, 8 ROM .hex, 16 vector, demo_trace, verify_handover.py."],
        [("TV3: Phúc", True, NAVY), "Thiết kế RTL VHDL 1-MAC 48-bit, testbench đọc file hex, tổng hợp FPGA Vivado.", "RTL VHDL, log PASS trên XSim, waveform & báo cáo LUT/FF/DSP/BRAM."],
    ]
    add_styled_table(
        s2, Inches(0.65), Inches(2.84), Inches(12.0), Inches(3.25),
        [Inches(2.1), Inches(5.3), Inches(4.6)],
        ["Thành viên", "Phạm vi thực hiện", "Sản phẩm bàn giao"],
        team_rows,
        font_size=11.8, header_size=12.0, row_height=Inches(0.85),
    )

    # =========================================================================
    # SLIDE 3 (Rubric 2): Khảo sát bài báo, GitHub & công cụ thương mại
    # =========================================================================
    s3 = prs.slides.add_slide(blank)
    add_header_footer(
        s3,
        "Khảo sát bài báo, GitHub và công cụ thương mại (Tiêu chí 2)",
        "Nguồn: IEEE WCL 2018, ACM TRETS 2022 (DOI 10.1145/3494049), GitHub & tài liệu AMD/Xilinx",
        3,
    )
    survey_rows = [
        [("Ye et al. (2018)\nhaoyye/OFDM_DNN", True, NAVY), "7 MLP (256→500→250→120→16), 2 block.", "Đặt nền tảng phát hiện bit end-to-end.", "Hơn 2M tham số, quá nặng BRAM cho FPGA tầm trung."],
        [("Brennsteiner (2022)\nDOI 10.1145/3494049", True, NAVY), "Hình 2: 128 I/Q → 600 → 304 → 8×(120→16).", "Giảm 4× tham số (566.400 W), 1 symbol.", "Không công bố mã nguồn và bảng Qm.f chi tiết."],
        [("TV1: ofdm-mlp-detector", True, NAVY), "Tái lập Hình 2 trên PyTorch/CUDA (4M kênh).", "Tách chuẩn train/test, BER 1,23% @ 25 dB.", "Chưa có bộ suy luận số nguyên và ROM VHDL."],
        [("AMD Vitis AI (DPU)", True, TEAL), "IP bộ xử lý tensor thương mại INT8.", "Công cụ biên dịch mạnh cho CNN lớn.", "Cần Zynq UltraScale+/DDR; PTQ INT8 tăng BER OFDM."],
        [("Xilinx FINN / hls4ml", True, TEAL), "Sinh kiến trúc streaming QONNX / HLS.", "Độ trễ cực thấp nhờ pipeline toàn phần.", "Tốn quá nhiều DSP; khó giải thích từng thanh ghi RTL."],
        [("Giải pháp của TV2", True, ORANGE), "Custom Fixed-Point 16b + Acc 48b + 1-MAC.", "Khớp 99,994% Float32, tốn đúng 1 DSP48.", "Độ trễ 566.400 chu kỳ (mở rộng được lên N-MAC)."],
    ]
    add_styled_table(
        s3, Inches(0.65), Inches(1.40), Inches(12.0), Inches(5.35),
        [Inches(2.5), Inches(3.2), Inches(3.0), Inches(3.3)],
        ["Công trình / Công cụ", "Đặc điểm kỹ thuật", "Ưu điểm", "Nhược điểm / Điều chỉnh"],
        survey_rows,
        font_size=10.8, header_size=11.2, row_height=Inches(0.76),
    )

    # =========================================================================
    # SLIDE 4 (Rubric 3): Mục tiêu, Yêu cầu & Spec cụ thể
    # =========================================================================
    s4 = prs.slides.add_slide(blank)
    add_header_footer(
        s4,
        "Mục tiêu, Yêu cầu (FR/NFR) và Đặc tả kỹ thuật (Tiêu chí 3)",
        "Nguồn: fixed_point_spec.md & artifacts/quantization_params.json",
        4,
    )
    add_rect(s4, Inches(0.65), Inches(1.38), Inches(5.85), Inches(2.55), CARD_BG)
    add_paragraphs(
        s4, Inches(0.82), Inches(1.50), Inches(5.5), Inches(2.35),
        [
            ("Yêu cầu Chức năng (FR1–FR6)", True, TEAL),
            "• FR1–2: Nạp NPZ TV1; hiệu chuẩn chỉ trên kênh 1–300.",
            "• FR3: Suy luận int64 thuần 128 I/Q → 112 bit dữ liệu.",
            "• FR4: Xuất 8 ROM .hex bù hai kèm địa chỉ & SHA-256.",
            "• FR5–6: 16 vector hồi quy + demo_trace + đo BER 301–400.",
        ],
        font_size=12.5, space_after=5,
    )

    add_rect(s4, Inches(6.82), Inches(1.38), Inches(5.85), Inches(2.55), CARD_BG)
    add_paragraphs(
        s4, Inches(7.00), Inches(1.50), Inches(5.5), Inches(2.35),
        [
            ("Yêu cầu Phi chức năng (NFR1–NFR6)", True, TEAL),
            "• NFR1 (Độ chính xác): |ΔBER| < 0,0005; khớp bit ≥ 99,98%.",
            "• NFR2 (An toàn): 0 tràn tích lũy 48b; 0 bão hòa thực đo.",
            "• NFR3 (Phần cứng): 1 DSP48E1/E2; ~254 khối BRAM36K.",
            "• NFR4–6: Chạy Python+NumPy thuần; giữ LF qua .gitattributes.",
        ],
        font_size=12.5, space_after=5,
    )

    spec_rows = [
        ["Khung OFDM", "64 FFT, CP=16, 8 pilot comb, 56 bin QPSK", "Đầu vào / Ra", "128 × 16b Q4.12 → 112 bit (bỏ pilot 0,1/nhánh)"],
        ["Mạng DNN", "128→600→304→8×(120→16) (566.400 W, 1.992 b)", "Làm tròn & ReLU", "Round-half-up (acc+2^(S-1))>>S → [0; +32767]"],
        ["Số học RTL", "Signed bù hai; W 16b; Bias 32b; Acc 48b", "FPGA mục tiêu", "xc7a200t / xc7k325t / xc7z045 (≥ 260 BRAM36K)"],
    ]
    add_styled_table(
        s4, Inches(0.65), Inches(4.18), Inches(12.0), Inches(2.45),
        [Inches(2.0), Inches(4.1), Inches(2.0), Inches(3.9)],
        ["Thông số Spec", "Giá trị", "Thông số Spec", "Giá trị"],
        spec_rows,
        font_size=11.2, header_size=11.5, row_height=Inches(0.62),
    )

    # =========================================================================
    # SLIDE 5 (Rubric 4): Kiến trúc phần cứng Top-Level & 6 Module con
    # =========================================================================
    s5 = prs.slides.add_slide(blank)
    add_header_footer(
        s5,
        "Kiến trúc phần cứng Top-Level và 6 Module con (Tiêu chí 4)",
        "Nguồn: reports/datapath_architecture.png & fixed_point_spec.md",
        5,
    )
    s5.shapes.add_picture(str(arch_diagram_path), Inches(1.16), Inches(1.24), width=Inches(11.0))

    # =========================================================================
    # SLIDE 6 (Rubric 4): Datapath số học 5 bước, làm tròn số âm & FSM
    # =========================================================================
    s6 = prs.slides.add_slide(blank)
    add_header_footer(
        s6,
        "Datapath số học 5 bước khớp 1:1 với VHDL (Tiêu chí 4)",
        "Nguồn: fixed_model.py & fixed_point_spec.md (thống nhất với Thành viên 3)",
        6,
    )
    add_flow_box(s6, Inches(0.65), Inches(1.48), Inches(2.15), Inches(1.10), "1. Nạp Bias", "resize(b_s32, 48)")
    add_arrow_text(s6, Inches(2.85), Inches(1.78), Inches(0.35), Inches(0.45))
    add_flow_box(s6, Inches(3.25), Inches(1.48), Inches(2.35), Inches(1.10), "2. MAC tuần tự", "acc += a_s16 × w_s16")
    add_arrow_text(s6, Inches(5.65), Inches(1.78), Inches(0.35), Inches(0.45))
    add_flow_box(s6, Inches(6.05), Inches(1.48), Inches(2.45), Inches(1.10), "3. Làm tròn & Dịch", "(acc + 2^(S-1)) >> S")
    add_arrow_text(s6, Inches(8.55), Inches(1.78), Inches(0.35), Inches(0.45))
    add_flow_box(s6, Inches(8.95), Inches(1.48), Inches(1.85), Inches(1.10), "4. ReLU + Sat", "[0 ; 32767]")
    add_arrow_text(s6, Inches(10.85), Inches(1.78), Inches(0.35), Inches(0.45))
    add_flow_box(s6, Inches(11.25), Inches(1.48), Inches(1.43), Inches(1.10), "5. L3 Sign", "not acc(47)")

    add_textbox(s6, Inches(0.65), Inches(2.92), Inches(6.2), Inches(0.4), "Xử lý số âm & điểm giữa (+0,5) khi làm tròn", font_size=15.5, bold=True, color=TEAL)
    round_rows = [
        ["+5 (+1,25)", "+1", "Dưới điểm giữa"],
        ["+6 (+1,50)", "+2", "Điểm giữa dương → lên +∞"],
        ["-5 (-1,25)", "-1", "Gần -1 hơn"],
        ["-6 (-1,50)", "-1", "Điểm giữa âm → lên +∞"],
        ["-7 (-1,75)", "-2", "Gần -2 hơn"],
    ]
    add_styled_table(
        s6, Inches(0.65), Inches(3.38), Inches(6.25), Inches(3.05),
        [Inches(1.65), Inches(1.2), Inches(3.4)],
        ["acc (ví dụ S=2)", "(acc+2)>>2", "Ghi chú round-half-up"],
        round_rows,
        font_size=11.5, header_size=11.5,
        aligns=[PP_ALIGN.CENTER, PP_ALIGN.CENTER, PP_ALIGN.LEFT],
        row_height=Inches(0.49),
    )

    add_rect(s6, Inches(7.2), Inches(3.38), Inches(5.48), Inches(3.05), CARD_BG)
    add_paragraphs(
        s6, Inches(7.42), Inches(3.55), Inches(5.05), Inches(2.75),
        [
            ("Tương đương tuyệt đối trong VHDL", True, NAVY),
            "• Dùng ieee.numeric_std.shift_right(acc + ROUND_CONST, S) trên kiểu signed — KHÔNG cần rẽ nhánh dấu.",
            "• ReLU & bão hòa: kẹp < 0 về 0x0000, > 32767 về 0x7FFF (cấm wrap-around).",
            "• L3 Decision: xét bit dấu trực tiếp trên acc 48b; trích 112 bit theo br×14 + (loc−2).",
        ],
        font_size=13, space_after=8,
    )

    # =========================================================================
    # SLIDE 7: Hiệu chuẩn Qm.f trên 15.360 khung validation
    # =========================================================================
    s7 = prs.slides.add_slide(blank)
    add_header_footer(
        s7,
        "Hiệu chuẩn dải giá trị trên 15.360 khung validation",
        "Nguồn: artifacts/quantization_params.json (mẫu từ H_dataset/1..300, SNR 5–25 dB)",
        7,
    )
    cs = quant_params["calibration_stats"]
    cal_rows = [
        ["Đầu vào x (I/Q)", fmt_vn(cs["input_x"]["min"]), fmt_vn(cs["input_x"]["max"]), fmt_vn(cs["input_x"]["abs_p99_99"]), ("Q4.12 (16b)", True, TEAL), "[-8,000 ; +7,999]"],
        ["Sau L0 ReLU (a0)", "0,0000", fmt_vn(cs["after_L0_relu"]["max"]), fmt_vn(cs["after_L0_relu"]["abs_p99_99"]), ("Q5.11 (16b)", True, TEAL), "[0,000 ; +16,000]"],
        ["Sau L1 ReLU (a1)", "0,0000", fmt_vn(cs["after_L1_relu"]["max"]), fmt_vn(cs["after_L1_relu"]["abs_p99_99"]), ("Q7.9 (16b)", True, TEAL), "[0,000 ; +63,998]"],
        ["Sau L2 ReLU (a2)", "0,0000", fmt_vn(cs["after_L2_relu"]["max"]), fmt_vn(cs["after_L2_relu"]["abs_p99_99"]), ("Q9.7 (16b)", True, TEAL), "[0,000 ; +255,992]"],
        ["Logit L3 (z3)", fmt_vn(cs["L3_logits"]["min"], 2), fmt_vn(cs["L3_logits"]["max"], 2), fmt_vn(cs["L3_logits"]["abs_p99_99"], 2), ("Q26.22 (48b)", True, TEAL), "Không cắt (lấy dấu)"],
    ]
    add_styled_table(
        s7, Inches(0.65), Inches(1.48), Inches(12.0), Inches(3.25),
        [Inches(2.3), Inches(1.55), Inches(1.55), Inches(1.85), Inches(1.95), Inches(2.8)],
        ["Tín hiệu", "Min đo được", "Max đo được", "p99,99 (|·|)", "Định dạng chọn", "Dải biểu diễn"],
        cal_rows,
        font_size=12, header_size=12,
        aligns=[PP_ALIGN.LEFT, PP_ALIGN.RIGHT, PP_ALIGN.RIGHT, PP_ALIGN.RIGHT, PP_ALIGN.CENTER, PP_ALIGN.CENTER],
        row_height=Inches(0.54),
    )

    add_rect(s7, Inches(0.65), Inches(5.05), Inches(12.0), Inches(1.55), CARD_BG)
    add_paragraphs(
        s7, Inches(0.85), Inches(5.20), Inches(11.6), Inches(1.3),
        [
            ("Nguyên tắc chống rò rỉ dữ liệu & chống tràn:", True, TEAL),
            "• Tập hiệu chuẩn chỉ rút ngẫu nhiên 60 tệp thuộc bank train (H_dataset/1..300) — tuyệt đối không chạm tập test 301..400.",
            "• Áp dụng hệ số dự phòng biên độ +25% (margin = 1,25) cho đầu vào và kích hoạt ẩn; trọng số khớp khít 0 giá trị bị cắt.",
        ],
        font_size=13.5, space_after=6,
    )

    # =========================================================================
    # SLIDE 8: Bảng Qm.f từng lớp & bộ tích lũy 48-bit
    # =========================================================================
    s8 = prs.slides.add_slide(blank)
    add_header_footer(
        s8,
        "Bảng định dạng Qm.f từng lớp và bộ tích lũy 48-bit",
        "Nguồn: artifacts/quantization_params.json và fixed_point_spec.md",
        8,
    )
    q_rows = [
        ["L0 (128 → 600)", "Q4.12 (16b)", "Q2.14 (16b)", "Q6.26 (32b)", "39 bit", "48 bit", "15", "16.384 (0x4000)", ("Q5.11 (ReLU)", True, TEAL)],
        ["L1 (600 → 304)", "Q5.11 (16b)", "Q2.14 (16b)", "Q7.25 (32b)", "41 bit", "48 bit", "16", "32.768 (0x8000)", ("Q7.9 (ReLU)", True, TEAL)],
        ["L2 (8×304 → 120)", "Q7.9 (16b)", "Q3.13 (16b)", "Q10.22 (32b)", "40 bit", "48 bit", "15", "16.384 (0x4000)", ("Q9.7 (ReLU)", True, TEAL)],
        ["L3 (8×120 → 16)", "Q9.7 (16b)", "Q1.15 (16b)", "Q10.22 (32b)", "38 bit", "48 bit", "0", "0", ("Q26.22 (MSB)", True, TEAL)],
    ]
    add_styled_table(
        s8, Inches(0.65), Inches(1.48), Inches(12.0), Inches(2.95),
        [Inches(1.85), Inches(1.2), Inches(1.2), Inches(1.3), Inches(1.15), Inches(1.0), Inches(0.75), Inches(1.75), Inches(1.8)],
        ["Lớp", "Đầu vào", "Trọng số", "Bias 32b", "Min (toán)", "RTL Acc", "Dịch S", "Round Offset", "Đầu ra"],
        q_rows,
        font_size=11.5, header_size=11.5,
        aligns=[PP_ALIGN.LEFT] + [PP_ALIGN.CENTER] * 8,
        row_height=Inches(0.58),
    )

    add_rect(s8, Inches(0.65), Inches(4.78), Inches(5.8), Inches(1.82), CARD_BG)
    add_paragraphs(
        s8, Inches(0.85), Inches(4.94), Inches(5.4), Inches(1.55),
        [
            ("Bias đồng bộ trực tiếp đơn vị tích", True, NAVY),
            "• f_bias = f_in + f_w ở cả 4 lớp → mọi bias nằm gọn trong signed 32-bit.",
            "• Không cần dịch căn chỉnh bias trong critical path của mạch cộng.",
        ],
        font_size=13, space_after=6,
    )

    add_rect(s8, Inches(6.85), Inches(4.78), Inches(5.8), Inches(1.82), CARD_BG)
    add_paragraphs(
        s8, Inches(7.05), Inches(4.94), Inches(5.4), Inches(1.55),
        [
            ("Bộ tích lũy 48-bit chuẩn DSP48E1/E2", True, TEAL),
            "• Biên tràn toán học xấu nhất là 41 bit < 48 bit → 0% khả năng tràn.",
            "• Thực đo trên 250.000 symbol: tối đa dùng [31, 32, 31, 34] bit có dấu.",
        ],
        font_size=13, space_after=6,
    )

    # =========================================================================
    # SLIDE 9: BER Fixed-Point 16-bit vs Float32 vs LS
    # =========================================================================
    s9 = prs.slides.add_slide(blank)
    add_header_footer(
        s9,
        "Fixed-Point 16-bit giữ nguyên BER của Float32 ở cả 5 SNR",
        "Nguồn: reports/ber_summary.json • 50.000 symbol/SNR (5,6 triệu bit/điểm) trên H_dataset/301..400",
        9,
    )
    s9.shapes.add_picture(str(ber_chart_path), Inches(0.65), Inches(1.40), width=Inches(8.35))

    add_textbox(s9, Inches(9.35), Inches(1.55), Inches(3.3), Inches(0.42), "Tại 25 dB", font_size=19, bold=True, color=MUTED)
    add_textbox(s9, Inches(9.35), Inches(2.10), Inches(3.3), Inches(0.75), "1,227%", font_size=40, bold=True, color=TEAL)
    add_textbox(s9, Inches(9.35), Inches(2.85), Inches(3.3), Inches(0.38), "DNN Fixed-Point 16-bit", font_size=15, color=NAVY)

    add_textbox(s9, Inches(9.35), Inches(3.45), Inches(3.3), Inches(0.75), "1,227%", font_size=36, bold=True, color=NAVY)
    add_textbox(s9, Inches(9.35), Inches(4.15), Inches(3.3), Inches(0.38), "DNN Float32 (chênh +0,00014%)", font_size=14, color=NAVY)

    add_textbox(s9, Inches(9.35), Inches(4.72), Inches(3.3), Inches(0.75), "4,706%", font_size=36, bold=True, color=ORANGE)
    add_textbox(s9, Inches(9.35), Inches(5.42), Inches(3.3), Inches(0.38), "LS (8 pilot)", font_size=15, color=NAVY)

    add_textbox(s9, Inches(9.35), Inches(6.05), Inches(3.65), Inches(0.45), "99,994% khớp Float32 • 0 bão hòa", font_size=14.5, bold=True, color=NAVY)

    # =========================================================================
    # SLIDE 10: So sánh độ rộng bit 16b vs PTQ 8b
    # =========================================================================
    s10 = prs.slides.add_slide(blank)
    add_header_footer(
        s10,
        "16-bit theo lớp vượt trội so với PTQ 8-bit và đồng nhất",
        "Nguồn: thử nghiệm trên 5.120 khung validation (1–300) và đánh giá 28M bit test (301–400)",
        10,
    )
    s10.shapes.add_picture(str(ablation_chart_path), Inches(0.65), Inches(1.48), width=Inches(7.75))

    add_rect(s10, Inches(8.65), Inches(1.52), Inches(4.02), Inches(5.05), CARD_BG)
    add_paragraphs(
        s10, Inches(8.88), Inches(1.72), Inches(3.58), Inches(4.7),
        [
            ("So sánh thiết kế lượng tử hóa", True, TEAL),
            "• PTQ 8-bit trọng số làm tăng mạnh validation BER (+0,36% đến +0,72%) do chưa fine-tune QAT.",
            "• 16-bit đồng nhất (W=Q3.13) sai khác 83/573.440 bit, còn 16-bit per-layer giảm xuống chỉ 52/573.440 bit (0,009%).",
            ("Kiểm chứng trên 250.000 symbol test", True, NAVY),
            "• Số lần bão hòa L0/L1/L2 = [0, 0, 0].",
            "• Độ rộng tích lũy thực đo tối đa: [31, 32, 31, 34] bit — dự phòng 14–17 bit so với 48-bit RTL.",
        ],
        font_size=13, space_after=9,
    )

    # =========================================================================
    # SLIDE 11: 8 tệp ROM hex & Tài nguyên FPGA
    # =========================================================================
    s11 = prs.slides.add_slide(blank)
    add_header_footer(
        s11,
        "8 tệp ROM hex bù hai và dung lượng BRAM trên FPGA",
        "Nguồn: rom/rom_manifest.json và fixed_point_spec.md",
        11,
    )
    rom_rows = [
        ["w0_rom.hex", "76.800", "16b (4 hex)", "Q2.14", "out_n × 128 + in_j"],
        ["b0_rom.hex", "600", "32b (8 hex)", "Q6.26", "out_n"],
        ["w1_rom.hex", "182.400", "16b (4 hex)", "Q2.14", "out_n × 600 + in_j"],
        ["b1_rom.hex", "304", "32b (8 hex)", "Q7.25", "out_n"],
        ["w2_rom.hex", "291.840", "16b (4 hex)", "Q3.13", "(br × 120 + out_n) × 304 + in_j"],
        ["b2_rom.hex", "960", "32b (8 hex)", "Q10.22", "br × 120 + out_n"],
        ["w3_rom.hex", "15.360", "16b (4 hex)", "Q1.15", "(br × 16 + out_n) × 120 + in_j"],
        ["b3_rom.hex", "128", "32b (8 hex)", "Q10.22", "br × 16 + out_n"],
    ]
    add_styled_table(
        s11, Inches(0.65), Inches(1.45), Inches(8.05), Inches(5.15),
        [Inches(1.55), Inches(1.2), Inches(1.45), Inches(1.1), Inches(2.75)],
        ["Tệp ROM", "Số dòng", "Độ rộng", "Q-format", "Công thức địa chỉ (0-based)"],
        rom_rows,
        font_size=11.5, header_size=11.5,
        aligns=[PP_ALIGN.LEFT, PP_ALIGN.RIGHT, PP_ALIGN.CENTER, PP_ALIGN.CENTER, PP_ALIGN.LEFT],
        row_height=Inches(0.55),
    )

    add_rect(s11, Inches(8.95), Inches(1.45), Inches(3.72), Inches(5.15), CARD_BG)
    add_paragraphs(
        s11, Inches(9.18), Inches(1.65), Inches(3.28), Inches(4.8),
        [
            ("Tổng tài nguyên bộ nhớ", True, TEAL),
            "• Trọng số: 566.400 × 16b ≈ 1,13 MB (~252 khối BRAM36K).",
            "• Bias: 1.992 × 32b ≈ 8 KB (~2 khối BRAM36K).",
            ("Khuyến nghị mã FPGA Vivado", True, NAVY),
            "• Chọn FPGA ≥ 260 BRAM36K: Artix-7 xc7a200t (365), Kintex-7 xc7k325t (445) hoặc Zynq xc7z045 (545).",
            "• Bộ đệm trung gian gọn: 128 + 600 + 304 + 120 từ (tái sử dụng buffer 120 từ qua 8 nhánh).",
        ],
        font_size=12.8, space_after=8,
    )

    # =========================================================================
    # SLIDE 12 (Rubric 5): Chiến lược kiểm thử & 16 vector hồi quy
    # =========================================================================
    s12 = prs.slides.add_slide(blank)
    add_header_footer(
        s12,
        "Kiểm thử Top/Sub-module, 16 vector hồi quy và demo_trace (Tiêu chí 5)",
        "Nguồn: vectors/vectors_meta.json, vectors_input.hex, vectors_expected.txt và demo_trace.txt",
        12,
    )
    vec_rows = [
        ["0", "demo_h1_noiseless", "Demo h=[1]", "Khớp 112/112 bit phát; có demo_trace cho cả 4 lớp (Sub-module debug)"],
        ["1–5", "ofdm_test_snr5..25dB", "OFDM Test", "5 symbol thực từ H_dataset/301..321 ở 5, 10, 15, 20, 25 dB"],
        ["6–7", "all_negative & int16_min_max", "Số âm / biên", "128 đầu vào âm; góc biên -32768 (0x8000), -1, +1, +32767"],
        ["8–10", "near_zero (+ / - / both)", "Sát ngưỡng", "Symbol 5 dB có acc₃ = +2.642 (bit 1) và -561 (bit 0)"],
        ["11–13", "saturation (scaled/max/alt)", "Bão hòa", "Kích hoạt bão hòa +32767 ở cả 3 lớp L0, L1, L2 (tối đa 27/77/1)"],
        ["14–15", "all_zero & asymmetric_ramp", "Sanity / thứ tự", "Kiểm tra Bias ROM thuần (0x0000) và lỗi đảo chỉ số I/Q"],
    ]
    add_styled_table(
        s12, Inches(0.65), Inches(1.45), Inches(12.0), Inches(3.85),
        [Inches(0.9), Inches(3.15), Inches(1.85), Inches(6.1)],
        ["Idx", "Tên ca kiểm thử", "Nhóm", "Phạm vi kiểm chứng cho Top & Module con"],
        vec_rows,
        font_size=11.8, header_size=12,
        aligns=[PP_ALIGN.CENTER, PP_ALIGN.LEFT, PP_ALIGN.CENTER, PP_ALIGN.LEFT],
        row_height=Inches(0.54),
    )

    add_rect(s12, Inches(0.65), Inches(5.52), Inches(12.0), Inches(1.15), CARD_BG)
    add_paragraphs(
        s12, Inches(0.85), Inches(5.65), Inches(11.6), Inches(0.92),
        [
            ("Kiểm thử 2 cấp (Sub-module + Top-Level) với demo_trace.txt / demo_trace.json:", True, TEAL),
            "• Mức Sub-module: đối chiếu acc 48b & act 16b từng nơ-ron (600 L0, 304 L1, 8×120 L2, 128 L3) để cô lập ngay module sai.\n"
            "• Mức Top-Level: testbench đọc vectors_input.hex → chạy handshake → so khớp 16 × 112 bit với vectors_expected.txt.",
        ],
        font_size=12.5, space_after=4,
    )

    # =========================================================================
    # SLIDE 13 (Rubric 5): Kết quả kiểm chứng 7/7 PASS & Kịch bản Demo
    # =========================================================================
    s13 = prs.slides.add_slide(blank)
    add_header_footer(
        s13,
        "Kết quả kiểm chứng 7/7 PASS và kịch bản Demo trực tiếp (Tiêu chí 5)",
        "Nguồn: verify_handover.py — chạy kiểm tra độc lập bằng Python 3 + NumPy",
        13,
    )
    ver_rows = [
        ["1. Số học & làm tròn", "Bù hai 16/32/48b, điểm giữa ±0,5, ranh giới 0 / -1", ("PASS", True, TEAL)],
        ["2. Toàn vẹn ROM .hex", "SHA-256 8 tệp ROM khớp 100% NPZ (566.400 W + 1.992 b)", ("PASS", True, TEAL)],
        ["3. Suy luận chỉ từ ROM", "Đọc độc lập .hex (int64 thuần) → khớp 16/16 symbol", ("PASS", True, TEAL)],
        ["4. Truy vết từng lớp", "Khớp bit-exact toàn bộ L0, L1, L2, L3 trong demo_trace", ("PASS", True, TEAL)],
        ["5. Độ chính xác Demo", "Symbol 0 (h=[1]) khôi phục đúng 112/112 bit phát", ("PASS", True, TEAL)],
        ["6. Độ phủ hồi quy", "Đủ toàn âm, -32768, sát ngưỡng ±0, bão hòa L0/L1/L2", ("PASS", True, TEAL)],
        ["7. Nhất quán BER", "BER Fixed-Point tại 5–25 dB lệch < 0,0005 vs Float32", ("PASS", True, TEAL)],
    ]
    add_styled_table(
        s13, Inches(0.65), Inches(1.45), Inches(8.15), Inches(5.15),
        [Inches(2.35), Inches(4.75), Inches(1.05)],
        ["Hạng mục kiểm chứng", "Nội dung kiểm tra", "KQ"],
        ver_rows,
        font_size=11.5, header_size=11.5,
        aligns=[PP_ALIGN.LEFT, PP_ALIGN.LEFT, PP_ALIGN.CENTER],
        row_height=Inches(0.62),
    )

    add_rect(s13, Inches(9.05), Inches(1.45), Inches(3.62), Inches(5.15), CARD_BG)
    add_paragraphs(
        s13, Inches(9.25), Inches(1.65), Inches(3.22), Inches(4.8),
        [
            ("Kịch bản Demo tại chỗ", True, ORANGE),
            "1. Chạy python verify_handover.py chứng minh 7/7 PASS.",
            "2. Đổi tham số trực tiếp nếu thầy yêu cầu: python quantize.py --weight-bits 8 hoặc --margin 1.0.",
            "3. Đối chiếu trực tiếp làm tròn số âm & điểm giữa giữa fixed_model.py và shift_right VHDL.",
        ],
        font_size=12.8, space_after=10,
    )

    # =========================================================================
    # SLIDE 14 (Rubric 6): Ánh xạ lý thuyết Slides VHDL (Lectures 1–8)
    # =========================================================================
    s14 = prs.slides.add_slide(blank)
    add_header_footer(
        s14,
        "Ánh xạ lý thuyết môn học (Slides VHDL) vào thiết kế & code (Tiêu chí 6)",
        "Nguồn: C:\\Users\\DELL\\Downloads\\Slides VHDL (Lectures 1–8, TS. Võ Lê Cường) & GiaiThich_LyThuyet_SlidesVHDL_ThanhVien2.docx",
        14,
    )
    lec_rows = [
        ["Lecture 1\n(Sl. 6, 17–21, 32–37)", "Số bù hai, HW-SW co-design, 90% validation, FPGA BRAM & Moore FSM.", "Chọn bù hai 16b/48b; đầu tư kiểm thử hồi quy; chọn FPGA ≥260 BRAM36K."],
        ["Lecture 2\n(Sl. 6–19, 28–36)", "Hex/nhị phân, bit-select, parameter/localparam, phân cấp module & overflow.", "ROM hex; lấy dấu acc(47); tham số S, FAN_IN; chia 6 module con."],
        ["Lecture 3\n(Sl. 7–17, 32–42)", "Testbench tự động, bẫy wrap-around, dịch số học (>>>), MAC 16×16 & Mux (? :).", "16 vector góc biên (-32768, sát 0); shift_right signed; MAC 48b; ReLU/Sat Mux."],
        ["Lecture 4 & 5\n(L4:11–34; L5:4–19)", "Blocking (=) vs Non-blocking (<=), tránh latch, Shifter giữ dấu, FSM + Counter.", "Tổ hợp đầy đủ mọi nhánh ở round_relu_sat; FSM 7 trạng thái + bộ đếm chỉ số."],
        ["Lecture 6\n(Sl. 11–19, 22–34)", "File I/O ($fopen, $fscanf), phần mềm sinh input/expected, $readmemh, task.", "export_vectors.py sinh vectors_input.hex + vectors_expected.txt + 8 ROM hex."],
        ["Lecture 7 & 8\n(L7:2–40; L8:3–54)", "Timing/Area/Power, Multi-Cycle Shared Multiplier, Late-Arriving Signals.", "1 MAC đa chu kỳ (giảm ~3× DSP); tiền đồng bộ bias 32b & bỏ shift ở L3."],
    ]
    add_styled_table(
        s14, Inches(0.65), Inches(1.42), Inches(12.0), Inches(5.30),
        [Inches(2.3), Inches(4.85), Inches(4.85)],
        ["Bài giảng (Slide)", "Kiến thức cốt lõi trong Slides VHDL", "Áp dụng trực tiếp ở phần việc Thành viên 2"],
        lec_rows,
        font_size=11.0, header_size=11.5, row_height=Inches(0.76),
    )

    # =========================================================================
    # SLIDE 15 (Rubric 7): Cải tiến hướng tới A/A+ & Kết luận
    # =========================================================================
    s15 = prs.slides.add_slide(blank)
    add_header_footer(
        s15,
        "Cải tiến hướng tới A/A+ và sẵn sàng bàn giao Thành viên 3 (Tiêu chí 7)",
        "Nguồn: gói bàn giao member2_fixed_point (branch Thành)",
        15,
    )
    conclusions = [
        ("01", "Tiền đồng bộ Bias 32b & bỏ shift/làm tròn L3 — rút ngắn critical path (Late-Arriving Signals)"),
        ("02", "1 MAC 48b + tái sử dụng buffer 120 từ L2 — tiết kiệm 87,5% RAM L2, chỉ tốn 1 DSP48"),
        ("03", "BER 1,227% @ 25 dB (khớp 99,994% Float32, tốt hơn LS 74%, 0 bão hòa), đạt 7/7 kiểm chứng"),
    ]
    y_pos = Inches(1.62)
    for num, text in conclusions:
        add_textbox(s15, Inches(0.75), y_pos, Inches(0.9), Inches(0.60), num, font_size=28, bold=True, color=TEAL)
        add_textbox(s15, Inches(1.85), y_pos + Inches(0.06), Inches(10.85), Inches(0.62), text, font_size=18.0, bold=True, color=NAVY)
        y_pos += Inches(1.12)

    add_rect(s15, Inches(0.65), Inches(5.25), Inches(12.0), Inches(1.22), CARD_BG)
    add_paragraphs(
        s15, Inches(0.90), Inches(5.36), Inches(11.5), Inches(1.02),
        [
            ("Hướng mở rộng & Tiếp theo (Thành viên 3):", True, TEAL),
            "• Thành viên 3: Viết RTL 6 module theo fixed_point_spec.md → XSim 16 vector → tổng hợp Vivado (LUT/FF/DSP/BRAM).\n"
            "• Mở rộng hiệu năng cao: nhân bản P = 8 làn MAC song song cho 8 nhánh độc lập + kết hợp Pruning/QAT giảm 2–4× BRAM.",
        ],
        font_size=13.5, space_after=4,
    )

    out_in_repo = REPORTS_DIR / "PhanViec_ThanhVien2_Thanh.pptx"
    out_root = BASE_DIR.parent / "PhanViec_ThanhVien2_Thanh.pptx"
    prs.save(out_in_repo)
    shutil.copy2(out_in_repo, out_root)
    print(f"[slides] Saved {len(prs.slides)}-slide PPTX -> {out_in_repo}")
    print(f"[slides] Updated convenience copy -> {out_root}")


if __name__ == "__main__":
    build_deck()
