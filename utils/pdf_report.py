"""
PDF Report Generator for Lead Apron Equivalence Checker
Uses reportlab for PDF generation
"""
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    HRFlowable, Image as RLImage, KeepTogether
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
import io
import datetime
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.colors as mcolors


BRAND_DARK  = colors.HexColor("#0f3460")
BRAND_MID   = colors.HexColor("#16213e")
PASS_GREEN  = colors.HexColor("#155724")
WARN_ORANGE = colors.HexColor("#856404")
FAIL_RED    = colors.HexColor("#721c24")
LIGHT_GREY  = colors.HexColor("#f8f9fa")
MID_GREY    = colors.HexColor("#dee2e6")


def _heatmap_to_image(heatmap: np.ndarray, width_cm: float = 8) -> io.BytesIO:
    fig, ax = plt.subplots(figsize=(width_cm / 2.54, width_cm / 2.54 * 0.7))
    cmap = mcolors.LinearSegmentedColormap.from_list(
        "apron", ["#721c24", "#856404", "#155724"], N=256
    )
    im = ax.imshow(heatmap, cmap=cmap, vmin=0.6, vmax=1.2, aspect="auto")
    plt.colorbar(im, ax=ax, label="Relative intensity")
    ax.set_title("Uniformity heatmap", fontsize=8)
    ax.axis("off")
    plt.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=120, bbox_inches="tight")
    plt.close(fig)
    buf.seek(0)
    return buf


def _histogram_to_image(histogram_data: dict, width_cm: float = 8) -> io.BytesIO:
    fig, ax = plt.subplots(figsize=(width_cm / 2.54, width_cm / 2.54 * 0.6))
    counts = histogram_data.get("counts", [])
    edges  = histogram_data.get("edges", [])
    if counts and edges:
        centers = [(edges[i] + edges[i+1]) / 2 for i in range(len(counts))]
        ax.bar(centers, counts, width=(edges[1] - edges[0]) * 0.9,
               color="#0f3460", alpha=0.7, edgecolor="white", linewidth=0.3)
    ax.set_xlabel("Pixel value", fontsize=7)
    ax.set_ylabel("Count", fontsize=7)
    ax.set_title("Pixel value histogram", fontsize=8)
    ax.tick_params(labelsize=6)
    plt.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=120, bbox_inches="tight")
    plt.close(fig)
    buf.seek(0)
    return buf


def generate_report(report_data: dict) -> bytes:
    """
    Generate a PDF report from analysis results.

    report_data keys:
        file_name, modality, kVp, mAs, study_date,
        institution, model, rois (list of roi result dicts),
        notes (optional str)
    """
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        topMargin=1.5*cm, bottomMargin=2*cm,
        leftMargin=2*cm,  rightMargin=2*cm,
        title="Lead Apron Equivalence Report",
        author="Lead Apron Checker v1.0",
    )

    styles  = getSampleStyleSheet()
    story   = []
    W, H    = A4

    # ── Custom styles ──────────────────────────────────────────────────
    title_style = ParagraphStyle(
        "Title2", parent=styles["Title"],
        fontSize=18, textColor=BRAND_DARK, spaceAfter=4,
        alignment=TA_CENTER
    )
    subtitle_style = ParagraphStyle(
        "Subtitle", parent=styles["Normal"],
        fontSize=10, textColor=colors.grey,
        alignment=TA_CENTER, spaceAfter=12
    )
    h2_style = ParagraphStyle(
        "H2", parent=styles["Heading2"],
        fontSize=12, textColor=BRAND_DARK,
        spaceBefore=14, spaceAfter=4,
        borderPad=4,
    )
    h3_style = ParagraphStyle(
        "H3", parent=styles["Heading3"],
        fontSize=10, textColor=BRAND_MID,
        spaceBefore=8, spaceAfter=2
    )
    normal = ParagraphStyle(
        "Normal2", parent=styles["Normal"],
        fontSize=9, leading=14
    )
    small = ParagraphStyle(
        "Small", parent=styles["Normal"],
        fontSize=8, textColor=colors.grey
    )

    # ── Header ──────────────────────────────────────────────────────────
    story.append(Paragraph("🛡️ Lead Apron Equivalence Report", title_style))
    story.append(Paragraph(
        f"Generated: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')}  |  "
        f"IEC 61331-3 Reference",
        subtitle_style
    ))
    story.append(HRFlowable(width="100%", thickness=2, color=BRAND_DARK, spaceAfter=10))

    # ── DICOM Info table ─────────────────────────────────────────────────
    story.append(Paragraph("1. ข้อมูลภาพ DICOM", h2_style))

    info_rows = [
        ["รายการ", "ข้อมูล"],
        ["ชื่อไฟล์",       report_data.get("file_name", "-")],
        ["Modality",      report_data.get("modality", "-")],
        ["kVp",           str(report_data.get("kVp",  "-"))],
        ["mAs / Exposure",str(report_data.get("mAs",  "-"))],
        ["วันที่ถ่ายภาพ",  str(report_data.get("study_date", "-"))],
        ["สถาบัน",        report_data.get("institution", "-")],
        ["เครื่อง",        report_data.get("model", "-")],
    ]
    info_table = Table(info_rows, colWidths=[4.5*cm, 12.5*cm])
    info_table.setStyle(TableStyle([
        ("BACKGROUND",  (0,0), (-1,0), BRAND_DARK),
        ("TEXTCOLOR",   (0,0), (-1,0), colors.white),
        ("FONTSIZE",    (0,0), (-1,0), 9),
        ("FONTSIZE",    (0,1), (-1,-1), 9),
        ("BACKGROUND",  (0,1), (-1,-1), LIGHT_GREY),
        ("ROWBACKGROUNDS",(0,1),(-1,-1),[LIGHT_GREY, colors.white]),
        ("GRID",        (0,0), (-1,-1), 0.5, MID_GREY),
        ("LEFTPADDING", (0,0), (-1,-1), 8),
        ("TOPPADDING",  (0,0), (-1,-1), 5),
        ("BOTTOMPADDING",(0,0),(-1,-1), 5),
    ]))
    story.append(info_table)
    story.append(Spacer(1, 12))

    # ── ROI Results ──────────────────────────────────────────────────────
    story.append(Paragraph("2. ผลการวิเคราะห์แต่ละ ROI", h2_style))

    rois = report_data.get("rois", [])
    for i, roi in enumerate(rois):
        match    = roi.get("match", {})
        stats    = roi.get("stats", {})
        uniform  = roi.get("uniformity", {})
        heatmap  = roi.get("heatmap", None)
        hist_data= roi.get("histogram", {})
        label    = roi.get("label", f"ROI {i+1}")

        # Status color
        status   = uniform.get("status", "FAIL")
        s_color  = PASS_GREEN if status == "PASS" else (WARN_ORANGE if status == "WARNING" else FAIL_RED)
        s_text   = f'<font color="#{s_color.hexval()[1:]}"><b>{status}</b></font>'

        story.append(KeepTogether([
            Paragraph(f"ROI {i+1}: {label}", h3_style),
            HRFlowable(width="100%", thickness=0.5, color=MID_GREY, spaceAfter=6),
        ]))

        # Result summary row
        summary_data = [
            [
                Paragraph("<b>ความหนาเทียบเท่าตะกั่ว</b>", normal),
                Paragraph(f"<b><font color='#0f3460' size='14'>"
                          f"{match.get('interpolated_thickness', '-')} mmPb</font></b>", normal),
                Paragraph("<b>ความน่าเชื่อถือ</b>", normal),
                Paragraph(f"{match.get('confidence', 0)*100:.0f}%", normal),
                Paragraph("<b>สถานะ</b>", normal),
                Paragraph(s_text, normal),
            ]
        ]
        summary_table = Table(summary_data, colWidths=[3.5*cm, 3.5*cm, 3.5*cm, 2.5*cm, 2.5*cm, 2.0*cm])
        summary_table.setStyle(TableStyle([
            ("BACKGROUND", (0,0), (-1,-1), LIGHT_GREY),
            ("BOX",        (0,0), (-1,-1), 1, BRAND_DARK),
            ("LEFTPADDING",(0,0), (-1,-1), 8),
            ("TOPPADDING", (0,0), (-1,-1), 8),
            ("BOTTOMPADDING",(0,0),(-1,-1), 8),
            ("VALIGN",     (0,0), (-1,-1), "MIDDLE"),
        ]))
        story.append(summary_table)
        story.append(Spacer(1, 8))

        # Detailed stats table
        detail_rows = [
            ["พารามิเตอร์", "ค่า", "พารามิเตอร์", "ค่า"],
            ["Mean pixel value", f"{stats.get('mean', 0):.2f}",
             "Std deviation",    f"{stats.get('std',  0):.2f}"],
            ["CV (%)",           f"{stats.get('cv_pct',  0):.2f}%",
             "Uniformity CV (%)",f"{uniform.get('hmap_cv', 0):.2f}%"],
            ["Min pixel",        f"{stats.get('min', 0):.1f}",
             "Max pixel",         f"{stats.get('max', 0):.1f}"],
            ["Thin zones (blocks)", str(uniform.get("thin_zones", 0)),
             "Pixel count",      f"{stats.get('count', 0):,}"],
        ]
        detail_table = Table(detail_rows, colWidths=[4*cm, 3.5*cm, 4.5*cm, 5*cm])
        detail_table.setStyle(TableStyle([
            ("BACKGROUND", (0,0), (-1,0), BRAND_MID),
            ("TEXTCOLOR",  (0,0), (-1,0), colors.white),
            ("FONTSIZE",   (0,0), (-1,-1), 8),
            ("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white, LIGHT_GREY]),
            ("GRID",       (0,0), (-1,-1), 0.3, MID_GREY),
            ("LEFTPADDING",(0,0), (-1,-1), 6),
            ("TOPPADDING", (0,0), (-1,-1), 4),
            ("BOTTOMPADDING",(0,0),(-1,-1), 4),
        ]))
        story.append(detail_table)
        story.append(Spacer(1, 6))

        # Uniformity message
        story.append(Paragraph(f"💬 {uniform.get('message', '')}", small))
        story.append(Spacer(1, 6))

        # Heatmap & histogram images side by side
        img_elements = []
        if heatmap is not None and len(heatmap) > 0:
            try:
                hm_arr = np.array(heatmap)
                hm_buf = _heatmap_to_image(hm_arr, width_cm=8)
                img_elements.append(RLImage(hm_buf, width=8*cm, height=5.5*cm))
            except Exception:
                img_elements.append(Paragraph("(heatmap unavailable)", small))

        if hist_data:
            try:
                hist_buf = _histogram_to_image(hist_data, width_cm=8)
                img_elements.append(RLImage(hist_buf, width=8*cm, height=5.5*cm))
            except Exception:
                img_elements.append(Paragraph("(histogram unavailable)", small))

        if img_elements:
            while len(img_elements) < 2:
                img_elements.append(Spacer(1, 1))
            img_table = Table([img_elements], colWidths=[9*cm, 9*cm])
            img_table.setStyle(TableStyle([
                ("VALIGN", (0,0), (-1,-1), "TOP"),
                ("LEFTPADDING",  (0,0),(-1,-1), 0),
                ("RIGHTPADDING", (0,0),(-1,-1), 0),
            ]))
            story.append(img_table)

        story.append(Spacer(1, 12))

    # ── Notes ───────────────────────────────────────────────────────────
    notes = report_data.get("notes", "").strip()
    if notes:
        story.append(Paragraph("3. หมายเหตุ / บันทึก", h2_style))
        story.append(Paragraph(notes, normal))
        story.append(Spacer(1, 12))

    # ── Footer disclaimer ────────────────────────────────────────────────
    story.append(HRFlowable(width="100%", thickness=1, color=MID_GREY, spaceAfter=6))
    story.append(Paragraph(
        "⚠️ รายงานนี้ใช้เพื่อการตรวจสอบเบื้องต้นเท่านั้น ควรใช้ร่วมกับการทดสอบด้วยวิธีมาตรฐาน (IEC 61331-3) "
        "โดยนักฟิสิกส์การแพทย์ที่มีความเชี่ยวชาญ ก่อนใช้ผลในการตัดสินใจทางคลินิก",
        ParagraphStyle("Disclaimer", parent=styles["Normal"],
                       fontSize=7.5, textColor=colors.HexColor("#666"),
                       alignment=TA_CENTER)
    ))

    doc.build(story)
    return buf.getvalue()
