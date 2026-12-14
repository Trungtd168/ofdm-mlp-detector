"""Generate high-DPI hardware datapath & hierarchical sub-module diagram.

Matches Member 1/2 color palette (#102A43 Navy, #007C7C Teal, #D95F2B Orange,
#EDF2F5 Ice-Blue) and illustrates the exact RTL architecture agreed upon in
`fixed_point_spec.md` for `ofdm_dnn_detector` (6 sub-modules + FSM).
"""

from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch


BASE_DIR = Path(__file__).resolve().parent
OUT_PATH = BASE_DIR / "reports" / "datapath_architecture.png"

NAVY = "#102A43"
TEAL = "#007C7C"
ORANGE = "#D95F2B"
CARD_BG = "#EDF2F5"
LIGHT_TEAL = "#E6F4F4"
LIGHT_ORANGE = "#FDF0EB"
MUTED = "#486581"


def draw_box(
    ax, x, y, w, h, title, subtitle,
    bg=CARD_BG, edge=NAVY, title_color=NAVY,
    lw=1.6, title_size=10.2, sub_size=8.4
):
    box = FancyBboxPatch(
        (x, y), w, h,
        boxstyle="round,pad=0.02,rounding_size=0.14",
        facecolor=bg, edgecolor=edge, linewidth=lw, zorder=3,
    )
    ax.add_patch(box)
    if subtitle:
        ax.text(
            x + w / 2.0, y + h * 0.69, title,
            ha="center", va="center", fontsize=title_size, fontweight="bold",
            color=title_color, zorder=4,
        )
        ax.text(
            x + w / 2.0, y + h * 0.31, subtitle,
            ha="center", va="center", fontsize=sub_size,
            color=NAVY, linespacing=1.26, zorder=4,
        )
    else:
        ax.text(
            x + w / 2.0, y + h * 0.5, title,
            ha="center", va="center", fontsize=title_size, fontweight="bold",
            color=title_color, zorder=4,
        )


def draw_arrow(
    ax, x1, y1, x2, y2, label="", color=TEAL, lw=1.7,
    label_pos=None, rad=0.0, ls="-"
):
    arr = FancyArrowPatch(
        (x1, y1), (x2, y2),
        arrowstyle="-|>,head_length=5.5,head_width=3.5",
        color=color, linewidth=lw, linestyle=ls,
        connectionstyle=f"arc3,rad={rad}",
        zorder=2,
    )
    ax.add_patch(arr)
    if label:
        if label_pos is None:
            mx, my = (x1 + x2) / 2.0, (y1 + y2) / 2.0 + 0.16
        else:
            mx, my = label_pos
        ax.text(
            mx, my, label,
            ha="center", va="center", fontsize=7.9, fontweight="bold",
            color=color,
            bbox=dict(boxstyle="round,pad=0.14", facecolor="white", edgecolor="none", alpha=0.92),
            zorder=5,
        )


def build_diagram():
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    plt.rcParams["font.family"] = "DejaVu Sans"

    fig, ax = plt.subplots(figsize=(14.4, 7.2), dpi=220)
    fig.patch.set_facecolor("white")
    ax.set_facecolor("white")
    ax.set_xlim(0, 15.2)
    ax.set_ylim(0, 7.6)
    ax.axis("off")

    # Outer Top-Level Module Boundary: ofdm_dnn_detector
    top_box = FancyBboxPatch(
        (1.68, 0.32), 11.78, 6.95,
        boxstyle="round,pad=0.02,rounding_size=0.18",
        facecolor="#F8FAFC", edgecolor=NAVY, linewidth=2.0, linestyle="--", zorder=1,
    )
    ax.add_patch(top_box)
    ax.text(
        7.57, 6.98,
        "TOP MODULE: ofdm_dnn_detector   (clk, rst, 1 MAC chia sẻ 48-bit, 566.400 chu kỳ/symbol)",
        ha="center", va="center", fontsize=10.8, fontweight="bold", color=NAVY, zorder=4,
    )

    # External Inputs (Left)
    draw_box(
        ax, 0.12, 3.45, 1.25, 1.45,
        "Đầu vào I/Q",
        "in_valid\nin_ready\nin_data[15:0]\n(Q4.12)",
        bg=LIGHT_ORANGE, edge=ORANGE, title_color=ORANGE, title_size=9.5, sub_size=8.0,
    )

    # Module 1: input_buffer
    draw_box(
        ax, 1.98, 3.45, 2.05, 1.45,
        "1. input_buffer",
        "RAM 128 × 16-bit\nLưu 64 Re/Im Q4.12\n(≈ 1 BRAM18K)",
        bg=CARD_BG, edge=NAVY,
    )

    # Module 2: rom_weight_bias (centered over MAC)
    draw_box(
        ax, 4.75, 5.42, 2.85, 1.25,
        "2. rom_weight_bias",
        "Weight ROM: 566.400 × 16b\nBias ROM: 1.992 × 32b\n(~254 khối BRAM36K)",
        bg=LIGHT_TEAL, edge=TEAL, title_color=TEAL,
    )

    # Module 3: mac_unit_48b
    draw_box(
        ax, 4.82, 3.45, 2.70, 1.45,
        "3. mac_unit_48b",
        "DSP48E1/E2 (16b × 16b)\nacc ← resize(bias, 48)\nacc += a_in × w  (0 tràn)",
        bg="#EBF4FF", edge=NAVY, title_color=NAVY, lw=2.0,
    )

    # Module 4: round_relu_sat (Top right branch for L0..L2)
    draw_box(
        ax, 8.55, 5.18, 2.45, 1.42,
        "4. round_relu_sat",
        "L0/L1/L2 (S = 15, 16, 15)\n+2^(S-1) → shift_right\nReLU → bão hòa +32767",
        bg=CARD_BG, edge=TEAL, title_color=TEAL,
    )

    # Module 5: act_buffer (Middle right for L0..L2 hidden vectors)
    draw_box(
        ax, 8.55, 2.40, 2.45, 1.42,
        "5. act_buffer",
        "L0: 600×16b | L1: 304×16b\nL2: 120×16b (dùng chung\ncho cả 8 nhánh độc lập)",
        bg=CARD_BG, edge=NAVY,
    )

    # Module 6: decision_unit (Far right for L3)
    draw_box(
        ax, 11.45, 3.28, 1.78, 1.75,
        "6. decision_unit",
        "L3: not acc(47)\nBỏ 16 pilot (0,1)\nĐóng gói 112 bit:\nbr×14 + (loc−2)",
        bg=LIGHT_TEAL, edge=TEAL, title_color=TEAL, title_size=9.8, sub_size=8.0,
    )

    # External Outputs (Right)
    draw_box(
        ax, 13.75, 3.45, 1.32, 1.45,
        "Đầu ra 112b",
        "out_valid\nout_bits(0..111)\n(khớp 99,994%\nFloat32)",
        bg=LIGHT_ORANGE, edge=ORANGE, title_color=ORANGE, title_size=9.5, sub_size=8.0,
    )

    # FSM Controller at Bottom
    draw_box(
        ax, 1.98, 0.56, 11.25, 1.15,
        "fsm_controller (Moore FSM + Bộ đếm chỉ số)",
        "Trạng thái: IDLE → LOAD_IQ (0..127) → L0 (128×600) → L1 (600×304) → L2 (8×304×120) → L3 (8×120×16) → DONE\n"
        "Điều phối địa chỉ Weight/Bias ROM, nguồn MAC (input_buffer / act_buffer), dịch S ∈ {15,16,15} và thanh ghi out_bits",
        bg="#F1F5F9", edge=NAVY, lw=1.7, title_size=10.2, sub_size=8.3,
    )

    # Dataflow Arrows (well-separated labels)
    draw_arrow(ax, 1.37, 4.18, 1.98, 4.18, "16b", color=ORANGE, label_pos=(1.67, 4.42))
    draw_arrow(ax, 4.03, 4.18, 4.82, 4.18, "a_in[15:0]", color=NAVY, label_pos=(4.42, 4.42))
    draw_arrow(ax, 6.17, 5.42, 6.17, 4.90, "w[15:0], b[31:0]", color=TEAL, label_pos=(6.17, 5.16))

    # MAC -> round_relu_sat (L0..L2)
    draw_arrow(ax, 7.52, 4.62, 8.55, 5.82, "acc[47:0] (L0..L2)", color=TEAL, label_pos=(7.88, 5.42))
    # round_relu_sat -> act_buffer
    draw_arrow(ax, 9.78, 5.18, 9.78, 3.82, "act[15:0]", color=TEAL, label_pos=(9.78, 4.50))
    # act_buffer -> MAC feedback (L1, L2, L3 input)
    draw_arrow(ax, 8.55, 3.12, 6.95, 3.45, "a_hidden[15:0]\n(L1 / L2 / L3)", color=NAVY, label_pos=(7.72, 2.86))

    # MAC -> decision_unit (L3)
    draw_arrow(ax, 7.52, 4.16, 11.45, 4.16, "L3 acc[47:0]", color=ORANGE, label_pos=(9.65, 4.02))
    # decision_unit -> Output
    draw_arrow(ax, 13.23, 4.18, 13.75, 4.18, "112b", color=ORANGE, label_pos=(13.49, 4.42))

    # Control signals from FSM (clean non-overlapping vertical & routed arrows)
    draw_arrow(ax, 2.95, 1.71, 2.95, 3.45, "wr / rd", color=MUTED, lw=1.25, ls="--", label_pos=(2.95, 2.52))
    draw_arrow(ax, 4.42, 1.71, 4.42, 6.05, "", color=MUTED, lw=1.15, ls="--")
    draw_arrow(ax, 4.42, 6.05, 4.75, 6.05, "rom_addr", color=MUTED, lw=1.15, ls="--", label_pos=(4.42, 5.05))
    draw_arrow(ax, 5.75, 1.71, 5.75, 3.45, "clr / en", color=MUTED, lw=1.25, ls="--", label_pos=(5.75, 2.52))
    draw_arrow(ax, 9.78, 1.71, 9.78, 2.40, "buf_addr", color=MUTED, lw=1.25, ls="--", label_pos=(9.78, 2.04))
    draw_arrow(ax, 11.20, 1.71, 11.20, 5.88, "", color=MUTED, lw=1.15, ls="--")
    draw_arrow(ax, 11.20, 5.88, 11.00, 5.88, "shift S", color=MUTED, lw=1.15, ls="--", label_pos=(11.20, 5.38))
    draw_arrow(ax, 12.34, 1.71, 12.34, 3.28, "br / loc", color=MUTED, lw=1.25, ls="--", label_pos=(12.34, 2.46))

    fig.savefig(OUT_PATH, dpi=220, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"[diagram] Saved hardware architecture diagram -> {OUT_PATH}")


if __name__ == "__main__":
    build_diagram()
