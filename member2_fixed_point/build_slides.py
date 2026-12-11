"""Build Member 2 (Thành) 12-slide Vietnamese PowerPoint report (.pptx).

Matches the visual language, color palette, typography, and layout discipline
of Member 1's presentation while presenting Member 2's verified quantization,
pure-integer arithmetic, BER evaluation, ROMs, regression vectors, and handover
verification results.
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
BORDER_GRAY = RGBColor(0xD0, 0xDA, 0xE2)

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

    # 1. BER vs SNR line chart (matching Member 1 Slide 8 style)
    fig, ax = plt.subplots(figsize=(7.2, 4.6), dpi=220)
    fig.patch.set_facecolor("white")
    ax.set_facecolor("white")

    ax.plot(
        snrs, ls_ber,
        color="#D95F2B", marker="o", markersize=7, linewidth=2.4,
        label="LS (8 pilot)", zorder=3,
    )
    ax.plot(
        snrs, f32_ber,
        color="#102A43", linestyle="--", linewidth=2.6,
        label="DNN Float32", zorder=4,
    )
    ax.plot(
        snrs, fx16_ber,
        color="#007C7C", marker="o", markersize=6.5, linewidth=2.2,
        label="DNN Fixed-Point 16-bit", zorder=5,
    )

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

    ax.legend(
        loc="upper center",
        bbox_to_anchor=(0.5, -0.15),
        ncol=3,
        frameon=False,
        fontsize=10,
    )
    plt.tight_layout()
    ber_chart_path = REPORTS_DIR / "ber_fixed_vs_float_ls.png"
    fig.savefig(ber_chart_path, dpi=220, bbox_inches="tight", facecolor="white")
    plt.close(fig)

    # 2. Validation BER ablation bar chart (matching Member 1 Slide 11 style)
    labels = [
        "Float32\n(chuẩn)",
        "Fixed 16b\nper-layer",
        "Fixed 16b\nđồng nhất",
        "PTQ 8b\nper-layer",
        "PTQ 8b\nđồng nhất",
    ]
    # Measured on 5,120 validation frames (H_dataset 1..300)
    vals = [5.621, 5.622, 5.623, 5.978, 6.336]
    colors = ["#102A43", "#007C7C", "#2A9D8F", "#D95F2B", "#D95F2B"]

    fig, ax = plt.subplots(figsize=(7.6, 4.3), dpi=220)
    fig.patch.set_facecolor("white")
    ax.set_facecolor("white")

    bars = ax.bar(labels, vals, width=0.52, color=colors, zorder=3)
    for bar, v in zip(bars, vals):
        ax.text(
            bar.get_x() + bar.get_width() / 2.0,
            v + 0.14,
            f"{v:.3f}%".replace(".", ","),
            ha="center",
            va="bottom",
            fontsize=10.5,
            fontweight="bold",
            color="#102A43",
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
    """items: list of str or (str, bool_bold, RGBColor_or_None)."""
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
        slide, Inches(0.65), Inches(0.38), Inches(12.0), Inches(0.65),
        title, font_size=26, bold=True, color=NAVY,
    )
    add_rect(slide, Inches(0.65), Inches(1.06), Inches(0.82), Inches(0.055), TEAL)
    add_textbox(
        slide, Inches(0.65), Inches(7.02), Inches(10.8), Inches(0.32),
        source_text, font_size=9.5, color=MUTED,
    )
    add_textbox(
        slide, Inches(12.1), Inches(7.02), Inches(0.6), Inches(0.32),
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
    font_size=11.5, header_size=11.5, aligns=None, row_height=None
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

    # Header
    for c_idx, h_text in enumerate(headers):
        cell = tbl.cell(0, c_idx)
        cell.fill.solid()
        cell.fill.fore_color.rgb = NAVY
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        cell.margin_left = Inches(0.08)
        cell.margin_right = Inches(0.08)
        cell.margin_top = Inches(0.04)
        cell.margin_bottom = Inches(0.04)
        set_cell_border(cell, "102A43", "6")
        p = cell.text_frame.paragraphs[0]
        p.alignment = aligns[c_idx] if aligns else PP_ALIGN.LEFT
        run = p.add_run()
        run.text = h_text
        run.font.name = FONT_NAME
        run.font.size = Pt(header_size)
        run.font.bold = True
        run.font.color.rgb = WHITE

    # Body
    for r_idx, row in enumerate(rows):
        bg = WHITE if r_idx % 2 == 0 else ALT_ROW
        for c_idx, val in enumerate(row):
            cell = tbl.cell(r_idx + 1, c_idx)
            cell.fill.solid()
            cell.fill.fore_color.rgb = bg
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.margin_left = Inches(0.08)
            cell.margin_right = Inches(0.08)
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
    tb = slide.shapes.add_textbox(left + Inches(0.1), top + Inches(0.08), width - Inches(0.2), height - Inches(0.16))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p1 = tf.paragraphs[0]
    p1.alignment = PP_ALIGN.CENTER
    p1.space_after = Pt(2)
    r1 = p1.add_run()
    r1.text = title
    r1.font.name = FONT_NAME
    r1.font.size = Pt(14)
    r1.font.bold = True
    r1.font.color.rgb = title_color
    if subtitle:
        p2 = tf.add_paragraph()
        p2.alignment = PP_ALIGN.CENTER
        r2 = p2.add_run()
        r2.text = subtitle
        r2.font.name = FONT_NAME
        r2.font.size = Pt(11.5)
        r2.font.color.rgb = NAVY


def add_arrow_text(slide, left, top, width=Inches(0.4), height=Inches(0.5)):
    add_textbox(
        slide, left, top, width, height, "→",
        font_size=20, bold=True, color=TEAL,
        align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE,
    )


def build_deck():
    quant_params = json.loads((ARTIFACTS_DIR / "quantization_params.json").read_text(encoding="utf-8"))
    ber_summary = json.loads((REPORTS_DIR / "ber_summary.json").read_text(encoding="utf-8"))
    vectors_meta = json.loads((VECTORS_DIR / "vectors_meta.json").read_text(encoding="utf-8"))
    rom_manifest = json.loads((ROM_DIR / "rom_manifest.json").read_text(encoding="utf-8"))

    ber_chart_path, ablation_chart_path = generate_charts(ber_summary)

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    # =========================================================================
    # SLIDE 1: Cover (Deep Navy, matching Member 1 Slide 1)
    # =========================================================================
    s1 = prs.slides.add_slide(blank)
    set_slide_bg(s1, NAVY)
    add_rect(s1, Inches(0.75), Inches(0.95), Inches(0.95), Inches(0.065), ORANGE)
    add_textbox(
        s1, Inches(0.75), Inches(1.42), Inches(10.0), Inches(0.45),
        "PHẦN VIỆC THÀNH VIÊN 2", font_size=14, bold=True, color=KICKER_TEAL,
    )
    add_textbox(
        s1, Inches(0.75), Inches(2.0), Inches(11.5), Inches(1.8),
        "Lượng tử hóa cố định\nvà chuẩn hóa cho VHDL",
        font_size=40, bold=True, color=WHITE, line_spacing=1.15,
    )
    add_textbox(
        s1, Inches(0.75), Inches(3.98), Inches(11.5), Inches(0.55),
        "Hiệu chuẩn Qm.f • Suy luận số nguyên • ROM & Vector kiểm thử",
        font_size=19, color=WHITE,
    )
    add_textbox(
        s1, Inches(0.75), Inches(4.78), Inches(11.5), Inches(0.45),
        "Chuyển đổi mô hình Hình 2 (paper_float_updates) sang số nguyên 16-bit/48-bit chuẩn FPGA",
        font_size=14.5, color=SUBTITLE_COVER,
    )
    add_textbox(
        s1, Inches(0.75), Inches(6.65), Inches(10.0), Inches(0.35),
        "Thành viên 2 (Thành)  |  11/12/2026",
        font_size=12, color=SUBTITLE_COVER,
    )

    # =========================================================================
    # SLIDE 2: Role & Workflow Overview (matching Member 1 Slide 2)
    # =========================================================================
    s2 = prs.slides.add_slide(blank)
    add_header_footer(
        s2,
        "Cầu nối từ mô hình Python Float sang RTL VHDL",
        "Nguồn: Thành viên 1 (ofdm-mlp-detector) và gói bàn giao member2_fixed_point",
        2,
    )
    add_flow_box(s2, Inches(0.65), Inches(1.62), Inches(3.55), Inches(1.32), "1. Hiệu chuẩn & Qm.f", "Lấy dải từ validation (1–300)")
    add_arrow_text(s2, Inches(4.30), Inches(2.02), Inches(0.55), Inches(0.5))
    add_flow_box(s2, Inches(4.92), Inches(1.62), Inches(3.55), Inches(1.32), "2. Suy luận số nguyên", "0 phép float • đối chiếu BER")
    add_arrow_text(s2, Inches(8.57), Inches(2.02), Inches(0.55), Inches(0.5))
    add_flow_box(s2, Inches(9.20), Inches(1.62), Inches(3.48), Inches(1.32), "3. Xuất ROM & Vector", "8 tệp hex • 16 ca hồi quy")

    add_textbox(s2, Inches(0.65), Inches(3.48), Inches(5.5), Inches(0.45), "Đã hoàn thành", font_size=20, bold=True, color=TEAL)
    add_paragraphs(
        s2, Inches(0.65), Inches(4.02), Inches(5.8), Inches(2.6),
        [
            "• Lượng tử hóa signed 16-bit từ paper_float_updates.npz",
            "• Bộ suy luận int64 thuần (fixed_model.py), 0% tràn số",
            "• Đo BER trên 250.000 symbol (28 triệu bit) ở 5–25 dB",
            "• Kiểm chứng tự động 7/7 bước (verify_handover.py)",
        ],
        font_size=14.5, space_after=10,
    )

    add_textbox(s2, Inches(6.95), Inches(3.48), Inches(5.5), Inches(0.45), "Bàn giao cho Thành viên 3", font_size=20, bold=True, color=TEAL)
    add_paragraphs(
        s2, Inches(6.95), Inches(4.02), Inches(5.8), Inches(2.6),
        [
            "• Đặc tả số học & giao diện (fixed_point_spec.md)",
            "• 8 tệp ROM hex bù hai + rom_manifest.json (SHA-256)",
            "• 16 vector kiểm thử & hồi quy + demo_trace từng lớp",
            "• Bộ công cụ chạy bằng Python 3 + NumPy thuần",
        ],
        font_size=14.5, space_after=10,
    )

    # =========================================================================
    # SLIDE 3: Inherited Architecture & Data Mapping
    # =========================================================================
    s3 = prs.slides.add_slide(blank)
    add_header_footer(
        s3,
        "Kiến trúc kế thừa: 128 → 600 → 304 → 8 nhánh (120 → 16)",
        "Nguồn: ofdm-mlp-detector/results/paper_float_updates.npz (Hình 2 Brennsteiner)",
        3,
    )
    add_flow_box(s3, Inches(0.65), Inches(1.75), Inches(1.95), Inches(1.25), "Đầu vào 128 I/Q", "Q4.12 (16-bit)", fill=CARD_BG)
    add_arrow_text(s3, Inches(2.65), Inches(2.12), Inches(0.4), Inches(0.5))
    add_flow_box(s3, Inches(3.10), Inches(1.75), Inches(2.15), Inches(1.25), "L0: Dense 600", "ReLU → Q5.11", fill=CARD_BG)
    add_arrow_text(s3, Inches(5.30), Inches(2.12), Inches(0.4), Inches(0.5))
    add_flow_box(s3, Inches(5.75), Inches(1.75), Inches(2.15), Inches(1.25), "L1: Dense 304", "ReLU → Q7.9", fill=CARD_BG)
    add_arrow_text(s3, Inches(7.95), Inches(2.12), Inches(0.4), Inches(0.5))
    add_flow_box(s3, Inches(8.42), Inches(1.52), Inches(4.25), Inches(0.78), "Nhánh 0..7: L2 (304 → 120, ReLU)", "Q9.7 • dùng chung buffer 120 từ", fill=CARD_BG)
    add_flow_box(s3, Inches(8.42), Inches(2.46), Inches(4.25), Inches(0.78), "Nhánh 0..7: L3 (120 → 16, Logit)", "Q26.22 (48-bit) • acc ≥ 0 → '1'", fill=CARD_BG)

    add_textbox(s3, Inches(0.65), Inches(3.55), Inches(12.0), Inches(0.45), "566.400 trọng số (16-bit)  |  1.992 bias (32-bit)  |  112 bit dữ liệu đầu ra", font_size=19, bold=True, color=TEAL)
    add_paragraphs(
        s3, Inches(0.65), Inches(4.15), Inches(12.0), Inches(2.4),
        [
            "• Đầu vào xen kẽ sau FFT 64 điểm: Re(Y₀), Im(Y₀), ..., Re(Y₆₃), Im(Y₆₃) — bỏ CP 16 mẫu.",
            "• Mỗi nhánh phụ trách 8 sóng mang (16 bit): 2 bit đầu (local 0, 1) là pilot cố định; 14 bit sau (local 2..15) là dữ liệu.",
            "• Ánh xạ trực tiếp sang 112 bit dữ liệu trong VHDL: data_bit_idx = branch × 14 + (local_idx − 2) (8 × 14 = 112 bit).",
            "• Lưu ý phần cứng: L3 có thể tính cả 16 neuron hoặc chỉ 14 neuron dữ liệu để tiết kiệm 1.920 MAC/symbol.",
        ],
        font_size=14, space_after=8,
    )

    # =========================================================================
    # SLIDE 4: Validation Calibration (No Test Leakage)
    # =========================================================================
    s4 = prs.slides.add_slide(blank)
    add_header_footer(
        s4,
        "Hiệu chuẩn dải giá trị trên 15.360 khung validation",
        "Nguồn: artifacts/quantization_params.json (mẫu từ H_dataset/1..300, SNR 5–25 dB)",
        4,
    )
    cs = quant_params["calibration_stats"]
    def fmt_vn(val, dec=4):
        return f"{val:.{dec}f}".replace(".", ",")

    cal_rows = [
        ["Đầu vào x (I/Q)", fmt_vn(cs["input_x"]["min"]), fmt_vn(cs["input_x"]["max"]), fmt_vn(cs["input_x"]["abs_p99_99"]), ("Q4.12 (16b)", True, TEAL), "[-8,000 ; +7,999]"],
        ["Sau L0 ReLU (a0)", "0,0000", fmt_vn(cs["after_L0_relu"]["max"]), fmt_vn(cs["after_L0_relu"]["abs_p99_99"]), ("Q5.11 (16b)", True, TEAL), "[0,000 ; +16,000]"],
        ["Sau L1 ReLU (a1)", "0,0000", fmt_vn(cs["after_L1_relu"]["max"]), fmt_vn(cs["after_L1_relu"]["abs_p99_99"]), ("Q7.9 (16b)", True, TEAL), "[0,000 ; +63,998]"],
        ["Sau L2 ReLU (a2)", "0,0000", fmt_vn(cs["after_L2_relu"]["max"]), fmt_vn(cs["after_L2_relu"]["abs_p99_99"]), ("Q9.7 (16b)", True, TEAL), "[0,000 ; +255,992]"],
        ["Logit L3 (z3)", fmt_vn(cs["L3_logits"]["min"], 2), fmt_vn(cs["L3_logits"]["max"], 2), fmt_vn(cs["L3_logits"]["abs_p99_99"], 2), ("Q26.22 (48b)", True, TEAL), "Không cắt (lấy dấu)"],
    ]
    add_styled_table(
        s4, Inches(0.65), Inches(1.50), Inches(12.0), Inches(3.25),
        [Inches(2.3), Inches(1.55), Inches(1.55), Inches(1.85), Inches(1.95), Inches(2.8)],
        ["Tín hiệu", "Min đo được", "Max đo được", "p99,99 (|·|)", "Định dạng chọn", "Dải biểu diễn"],
        cal_rows,
        font_size=12, header_size=12,
        aligns=[PP_ALIGN.LEFT, PP_ALIGN.RIGHT, PP_ALIGN.RIGHT, PP_ALIGN.RIGHT, PP_ALIGN.CENTER, PP_ALIGN.CENTER],
        row_height=Inches(0.54),
    )

    add_rect(s4, Inches(0.65), Inches(5.05), Inches(12.0), Inches(1.55), CARD_BG)
    add_paragraphs(
        s4, Inches(0.85), Inches(5.20), Inches(11.6), Inches(1.3),
        [
            ("Nguyên tắc chống rò rỉ dữ liệu & chống tràn:", True, TEAL),
            "• Tập hiệu chuẩn chỉ rút ngẫu nhiên 60 tệp thuộc bank train (H_dataset/1..300) — tuyệt đối không chạm tập test 301..400.",
            "• Áp dụng hệ số dự phòng biên độ +25% (margin = 1,25) cho đầu vào và kích hoạt ẩn; trọng số khớp khít 0 giá trị bị cắt.",
        ],
        font_size=13.5, space_after=6,
    )

    # =========================================================================
    # SLIDE 5: Layer-by-Layer Qm.f & 48-bit Accumulator
    # =========================================================================
    s5 = prs.slides.add_slide(blank)
    add_header_footer(
        s5,
        "Bảng định dạng Qm.f từng lớp và bộ tích lũy 48-bit",
        "Nguồn: artifacts/quantization_params.json và fixed_point_spec.md",
        5,
    )
    q_rows = [
        ["L0 (128 → 600)", "Q4.12 (16b)", "Q2.14 (16b)", "Q6.26 (32b)", "39 bit", "48 bit", "15", "16.384 (0x4000)", ("Q5.11 (ReLU)", True, TEAL)],
        ["L1 (600 → 304)", "Q5.11 (16b)", "Q2.14 (16b)", "Q7.25 (32b)", "41 bit", "48 bit", "16", "32.768 (0x8000)", ("Q7.9 (ReLU)", True, TEAL)],
        ["L2 (8×304 → 120)", "Q7.9 (16b)", "Q3.13 (16b)", "Q10.22 (32b)", "40 bit", "48 bit", "15", "16.384 (0x4000)", ("Q9.7 (ReLU)", True, TEAL)],
        ["L3 (8×120 → 16)", "Q9.7 (16b)", "Q1.15 (16b)", "Q10.22 (32b)", "38 bit", "48 bit", "0", "0", ("Q26.22 (MSB)", True, TEAL)],
    ]
    add_styled_table(
        s5, Inches(0.65), Inches(1.50), Inches(12.0), Inches(2.95),
        [Inches(1.85), Inches(1.2), Inches(1.2), Inches(1.3), Inches(1.15), Inches(1.0), Inches(0.75), Inches(1.75), Inches(1.8)],
        ["Lớp", "Đầu vào", "Trọng số", "Bias 32b", "Min (toán)", "RTL Acc", "Dịch S", "Round Offset", "Đầu ra"],
        q_rows,
        font_size=11.5, header_size=11.5,
        aligns=[PP_ALIGN.LEFT, PP_ALIGN.CENTER, PP_ALIGN.CENTER, PP_ALIGN.CENTER, PP_ALIGN.CENTER, PP_ALIGN.CENTER, PP_ALIGN.CENTER, PP_ALIGN.CENTER, PP_ALIGN.CENTER],
        row_height=Inches(0.58),
    )

    add_rect(s5, Inches(0.65), Inches(4.78), Inches(5.8), Inches(1.82), CARD_BG)
    add_paragraphs(
        s5, Inches(0.85), Inches(4.94), Inches(5.4), Inches(1.55),
        [
            ("Bias đồng bộ trực tiếp đơn vị tích", True, NAVY),
            "• f_bias = f_in + f_w ở cả 4 lớp → mọi bias đều nằm gọn trong signed 32-bit.",
            "• Không cần bước dịch căn chỉnh bias trước khi nạp vào bộ tích lũy.",
        ],
        font_size=13, space_after=6,
    )

    add_rect(s5, Inches(6.85), Inches(4.78), Inches(5.8), Inches(1.82), CARD_BG)
    add_paragraphs(
        s5, Inches(7.05), Inches(4.94), Inches(5.4), Inches(1.55),
        [
            ("Bộ tích lũy 48-bit chuẩn DSP48E1/E2", True, TEAL),
            "• Biên tràn toán học xấu nhất qua cả 4 lớp là 41 bit < 48 bit → 0% khả năng tràn.",
            "• Thực đo trên 250.000 symbol: tối đa chỉ dùng [31, 32, 31, 34] bit có dấu.",
        ],
        font_size=13, space_after=6,
    )

    # =========================================================================
    # SLIDE 6: Pure-Integer Arithmetic Pipeline
    # =========================================================================
    s6 = prs.slides.add_slide(blank)
    add_header_footer(
        s6,
        "Quy tắc số học nguyên thuần khớp 1:1 với VHDL",
        "Nguồn: fixed_model.py và fixed_point_spec.md (thống nhất với Thành viên 3)",
        6,
    )
    add_flow_box(s6, Inches(0.65), Inches(1.55), Inches(2.15), Inches(1.15), "1. Nạp Bias", "resize(b_s32, 48)")
    add_arrow_text(s6, Inches(2.85), Inches(1.88), Inches(0.35), Inches(0.45))
    add_flow_box(s6, Inches(3.25), Inches(1.55), Inches(2.35), Inches(1.15), "2. MAC tuần tự", "acc += a_s16 × w_s16")
    add_arrow_text(s6, Inches(5.65), Inches(1.88), Inches(0.35), Inches(0.45))
    add_flow_box(s6, Inches(6.05), Inches(1.55), Inches(2.45), Inches(1.15), "3. Làm tròn & Dịch", "(acc + 2^(S-1)) >> S")
    add_arrow_text(s6, Inches(8.55), Inches(1.88), Inches(0.35), Inches(0.45))
    add_flow_box(s6, Inches(8.95), Inches(1.55), Inches(1.85), Inches(1.15), "4. ReLU + Sat", "[0 ; 32767]")
    add_arrow_text(s6, Inches(10.85), Inches(1.88), Inches(0.35), Inches(0.45))
    add_flow_box(s6, Inches(11.25), Inches(1.55), Inches(1.43), Inches(1.15), "5. L3 Sign", "not acc(47)")

    add_textbox(s6, Inches(0.65), Inches(3.05), Inches(6.2), Inches(0.4), "Xử lý số âm & điểm giữa (+0,5) khi làm tròn", font_size=16, bold=True, color=TEAL)
    round_rows = [
        ["+5 (+1,25)", "+1", "Dưới điểm giữa"],
        ["+6 (+1,50)", "+2", "Điểm giữa dương → lên +∞"],
        ["-5 (-1,25)", "-1", "Gần -1 hơn"],
        ["-6 (-1,50)", "-1", "Điểm giữa âm → lên +∞"],
        ["-7 (-1,75)", "-2", "Gần -2 hơn"],
    ]
    add_styled_table(
        s6, Inches(0.65), Inches(3.52), Inches(6.25), Inches(2.95),
        [Inches(1.65), Inches(1.2), Inches(3.4)],
        ["acc (ví dụ S=2)", "(acc+2)>>2", "Ghi chú round-half-up"],
        round_rows,
        font_size=11.5, header_size=11.5,
        aligns=[PP_ALIGN.CENTER, PP_ALIGN.CENTER, PP_ALIGN.LEFT],
        row_height=Inches(0.48),
    )

    add_rect(s6, Inches(7.2), Inches(3.52), Inches(5.48), Inches(2.95), CARD_BG)
    add_paragraphs(
        s6, Inches(7.42), Inches(3.68), Inches(5.05), Inches(2.65),
        [
            ("Tương đương tuyệt đối trong VHDL", True, NAVY),
            "• Dùng ieee.numeric_std.shift_right(acc + ROUND_CONST, S) trên kiểu signed — KHÔNG cần rẽ nhánh dấu.",
            "• ReLU & bão hòa: kẹp < 0 về 0x0000, > 32767 về 0x7FFF (cấm wrap-around).",
            "• Điểm quyết định L3: xét bit dấu trực tiếp trên thanh ghi 48-bit (acc >= 0 → '1', acc < 0 → '0').",
        ],
        font_size=13, space_after=8,
    )

    # =========================================================================
    # SLIDE 7: BER Results vs Float32 & LS (matching Member 1 Slide 8)
    # =========================================================================
    s7 = prs.slides.add_slide(blank)
    add_header_footer(
        s7,
        "Fixed-Point 16-bit giữ nguyên BER của Float32 ở cả 5 SNR",
        "Nguồn: reports/ber_summary.json • 50.000 symbol/SNR (5,6 triệu bit/điểm) trên H_dataset/301..400",
        7,
    )
    s7.shapes.add_picture(str(ber_chart_path), Inches(0.65), Inches(1.42), width=Inches(8.35))

    add_textbox(s7, Inches(9.35), Inches(1.55), Inches(3.3), Inches(0.42), "Tại 25 dB", font_size=19, bold=True, color=MUTED)
    add_textbox(s7, Inches(9.35), Inches(2.10), Inches(3.3), Inches(0.75), "1,227%", font_size=40, bold=True, color=TEAL)
    add_textbox(s7, Inches(9.35), Inches(2.85), Inches(3.3), Inches(0.38), "DNN Fixed-Point 16-bit", font_size=15, color=NAVY)

    add_textbox(s7, Inches(9.35), Inches(3.45), Inches(3.3), Inches(0.75), "1,227%", font_size=36, bold=True, color=NAVY)
    add_textbox(s7, Inches(9.35), Inches(4.15), Inches(3.3), Inches(0.38), "DNN Float32 (chênh +0,00014%)", font_size=14, color=NAVY)

    add_textbox(s7, Inches(9.35), Inches(4.72), Inches(3.3), Inches(0.75), "4,706%", font_size=36, bold=True, color=ORANGE)
    add_textbox(s7, Inches(9.35), Inches(5.42), Inches(3.3), Inches(0.38), "LS (8 pilot)", font_size=15, color=NAVY)

    add_textbox(
        s7, Inches(9.35), Inches(6.05), Inches(3.65), Inches(0.45),
        "99,994% khớp Float32 • 0 bão hòa",
        font_size=14.5, bold=True, color=NAVY,
    )

    # =========================================================================
    # SLIDE 8: Bit-Width Ablation & Dynamic Range
    # =========================================================================
    s8 = prs.slides.add_slide(blank)
    add_header_footer(
        s8,
        "16-bit theo lớp vượt trội so với PTQ 8-bit và đồng nhất",
        "Nguồn: thử nghiệm trên 5.120 khung validation (1–300) và đánh giá 28M bit test (301–400)",
        8,
    )
    s8.shapes.add_picture(str(ablation_chart_path), Inches(0.65), Inches(1.48), width=Inches(7.75))

    add_rect(s8, Inches(8.65), Inches(1.52), Inches(4.02), Inches(5.05), CARD_BG)
    add_paragraphs(
        s8, Inches(8.88), Inches(1.72), Inches(3.58), Inches(4.7),
        [
            ("So sánh thiết kế lượng tử hóa", True, TEAL),
            "• PTQ 8-bit trọng số làm tăng mạnh validation BER (+0,36% đến +0,72%) do chưa fine-tune QAT.",
            "• 16-bit đồng nhất (W=Q3.13) sai khác 83/573.440 bit, còn 16-bit per-layer giảm xuống chỉ 52/573.440 bit (0,009%).",
            ("Kiểm chứng trên 250.000 symbol test", True, NAVY),
            "• Số lần bão hòa L0/L1/L2 = [0, 0, 0].",
            "• Độ rộng tích lũy thực đo tối đa: [31, 32, 31, 34] bit có dấu — dự phòng 14–17 bit so với 48-bit RTL.",
        ],
        font_size=13, space_after=9,
    )

    # =========================================================================
    # SLIDE 9: ROM Files & FPGA Memory Footprint
    # =========================================================================
    s9 = prs.slides.add_slide(blank)
    add_header_footer(
        s9,
        "8 tệp ROM hex bù hai và dung lượng BRAM trên FPGA",
        "Nguồn: rom/rom_manifest.json và fixed_point_spec.md",
        9,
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
        s9, Inches(0.65), Inches(1.45), Inches(8.05), Inches(5.15),
        [Inches(1.55), Inches(1.2), Inches(1.45), Inches(1.1), Inches(2.75)],
        ["Tệp ROM", "Số dòng", "Độ rộng", "Q-format", "Công thức địa chỉ (0-based)"],
        rom_rows,
        font_size=11.5, header_size=11.5,
        aligns=[PP_ALIGN.LEFT, PP_ALIGN.RIGHT, PP_ALIGN.CENTER, PP_ALIGN.CENTER, PP_ALIGN.LEFT],
        row_height=Inches(0.55),
    )

    add_rect(s9, Inches(8.95), Inches(1.45), Inches(3.72), Inches(5.15), CARD_BG)
    add_paragraphs(
        s9, Inches(9.18), Inches(1.65), Inches(3.28), Inches(4.8),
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
    # SLIDE 10: 16 Test & Regression Vectors + Demo Trace
    # =========================================================================
    s10 = prs.slides.add_slide(blank)
    add_header_footer(
        s10,
        "16 vector kiểm thử, hồi quy và truy vết trung gian",
        "Nguồn: vectors/vectors_meta.json, vectors_input.hex, vectors_expected.txt và demo_trace.txt",
        10,
    )
    vec_rows = [
        ["0", "demo_h1_noiseless", "Demo h=[1]", "Khớp 112/112 bit phát; có demo_trace đầy đủ từng lớp"],
        ["1–5", "ofdm_test_snr5..25dB", "OFDM Test", "5 symbol thực từ H_dataset/301..321 ở 5, 10, 15, 20, 25 dB"],
        ["6–7", "all_negative & int16_min_max", "Số âm / biên", "128 đầu vào âm; góc biên -32768 (0x8000), -1, +1, +32767"],
        ["8–10", "near_zero (+ / - / both)", "Sát ngưỡng", "Symbol 5 dB có acc₃ = +2.642 (bit 1) và -561 (bit 0)"],
        ["11–13", "saturation (scaled/max/alt)", "Bão hòa", "Kích hoạt bão hòa +32767 ở cả 3 lớp L0, L1, L2 (tối đa 27/77/1)"],
        ["14–15", "all_zero & asymmetric_ramp", "Sanity / thứ tự", "Kiểm tra Bias ROM thuần (0x0000) và lỗi đảo chỉ số I/Q"],
    ]
    add_styled_table(
        s10, Inches(0.65), Inches(1.48), Inches(12.0), Inches(3.85),
        [Inches(0.9), Inches(3.15), Inches(1.85), Inches(6.1)],
        ["Idx", "Tên ca kiểm thử", "Nhóm", "Phạm vi kiểm chứng cho RTL VHDL"],
        vec_rows,
        font_size=12, header_size=12,
        aligns=[PP_ALIGN.CENTER, PP_ALIGN.LEFT, PP_ALIGN.CENTER, PP_ALIGN.LEFT],
        row_height=Inches(0.54),
    )

    add_rect(s10, Inches(0.65), Inches(5.55), Inches(12.0), Inches(1.12), CARD_BG)
    add_paragraphs(
        s10, Inches(0.85), Inches(5.68), Inches(11.6), Inches(0.9),
        [
            ("Hỗ trợ gỡ lỗi testbench nhanh với demo_trace.txt / demo_trace.json (Symbol 0):", True, TEAL),
            "Ghi sẵn toàn bộ giá trị 48-bit acc và 16-bit activation của 600 neuron L0, 304 neuron L1, 8×120 neuron L2 và 128 logit L3 (cả thập phân & hex).",
        ],
        font_size=13, space_after=4,
    )

    # =========================================================================
    # SLIDE 11: Automated Verification Results (verify_handover.py)
    # =========================================================================
    s11 = prs.slides.add_slide(blank)
    add_header_footer(
        s11,
        "Kiểm chứng tự động 7/7 tiêu chí bàn giao đều đạt",
        "Nguồn: kết quả chạy verify_handover.py trên gói member2_fixed_point",
        11,
    )
    ver_rows = [
        ["1. Số học & làm tròn", "Kiểm thử đơn vị bù hai, điểm giữa ±0,5, ranh giới logit = 0 / -1", ("PASS", True, TEAL)],
        ["2. Toàn vẹn ROM .hex", "SHA-256 của 8 tệp ROM khớp 100% với quantized_model.npz (566.400 W + 1.992 b)", ("PASS", True, TEAL)],
        ["3. Suy luận chỉ từ ROM", "Đọc độc lập ROM .hex + vectors_input.hex (int64 thuần) → khớp 16/16 symbol", ("PASS", True, TEAL)],
        ["4. Truy vết từng lớp", "Mọi giá trị trung gian L0, L1, L2 và L3 trong demo_trace.json khớp từng bit", ("PASS", True, TEAL)],
        ["5. Độ chính xác Demo", "Symbol 0 (h=[1], không nhiễu) khôi phục đúng 112/112 bit dữ liệu phát", ("PASS", True, TEAL)],
        ["6. Độ phủ hồi quy", "Xác nhận có đủ ca toàn âm, -32768, sát ngưỡng ±0 và bão hòa L0/L1/L2", ("PASS", True, TEAL)],
        ["7. Nhất quán BER", "BER Fixed-Point 16-bit tại 5–25 dB sai khác < 0,0005 so với Float32", ("PASS", True, TEAL)],
    ]
    add_styled_table(
        s11, Inches(0.65), Inches(1.48), Inches(12.0), Inches(5.05),
        [Inches(2.5), Inches(8.1), Inches(1.4)],
        ["Hạng mục kiểm chứng", "Nội dung kiểm tra độc lập", "Kết quả"],
        ver_rows,
        font_size=12.5, header_size=12.5,
        aligns=[PP_ALIGN.LEFT, PP_ALIGN.LEFT, PP_ALIGN.CENTER],
        row_height=Inches(0.61),
    )

    # =========================================================================
    # SLIDE 12: Conclusion & Handover to Member 3 (matching Member 1 Slide 14)
    # =========================================================================
    s12 = prs.slides.add_slide(blank)
    add_header_footer(
        s12,
        "Đã sẵn sàng bộ chuẩn Fixed-Point cho triển khai VHDL",
        "Nguồn: gói bàn giao member2_fixed_point (branch Thành)",
        12,
    )

    conclusions = [
        ("01", "Hoàn tất lượng tử hóa 16-bit/48-bit và mô hình số nguyên không phụ thuộc PyTorch"),
        ("02", "BER 1,227% tại 25 dB — khớp 99,994% bit với Float32, tốt hơn LS 74%, 0 bão hòa"),
        ("03", "Đầy đủ 8 ROM hex, 16 ca hồi quy, demo_trace và đặc tả RTL đã qua 7/7 kiểm thử"),
    ]
    y_pos = Inches(1.75)
    for num, text in conclusions:
        add_textbox(s12, Inches(0.75), y_pos, Inches(0.9), Inches(0.60), num, font_size=28, bold=True, color=TEAL)
        add_textbox(s12, Inches(1.85), y_pos + Inches(0.08), Inches(10.85), Inches(0.55), text, font_size=18.5, bold=True, color=NAVY)
        y_pos += Inches(1.12)

    add_rect(s12, Inches(0.65), Inches(5.35), Inches(12.0), Inches(1.05), CARD_BG)
    add_textbox(
        s12, Inches(0.95), Inches(5.52), Inches(11.4), Inches(0.72),
        "Tiếp theo (Thành viên 3): Viết RTL 1 MAC 48-bit → mô phỏng XSim 16 vector → tổng hợp Vivado (báo cáo LUT/FF/DSP/BRAM)",
        font_size=16.5, bold=True, color=TEAL, valign=MSO_ANCHOR.MIDDLE,
    )

    out_in_repo = REPORTS_DIR / "PhanViec_ThanhVien2_Thanh.pptx"
    out_root = BASE_DIR.parent / "PhanViec_ThanhVien2_Thanh.pptx"
    prs.save(out_in_repo)
    shutil.copy2(out_in_repo, out_root)
    print(f"[slides] Saved {len(prs.slides)}-slide PPTX -> {out_in_repo}")
    print(f"[slides] Copied convenience copy -> {out_root}")


if __name__ == "__main__":
    build_deck()
