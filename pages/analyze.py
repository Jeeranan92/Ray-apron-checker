"""
Main Analysis Page — multi-ROI lead apron equivalence checker
"""
import streamlit as st
import numpy as np
import pandas as pd
from PIL import Image
import plotly.graph_objects as go
import plotly.express as px
from streamlit_drawable_canvas import st_canvas
import cv2
import json
import datetime
import io

from utils.dicom_utils import (
    load_dicom, normalize_for_display, extract_roi,
    compute_roi_stats, compute_histogram,
    generate_heatmap, match_lead_equivalence, assess_uniformity,
)
from utils.pdf_report import generate_report


def _init_state():
    defaults = {
        "dicom_data":      None,
        "display_img":     None,
        "roi_list":        [],          # list of {id, label, x,y,w,h}
        "roi_results":     {},          # id -> result dict
        "analysis_done":   False,
        "reference_db":    [],
        "history":         [],
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


# ── Helpers ────────────────────────────────────────────────────────────────

def _canvas_rects_to_rois(canvas_result, scale_x: float, scale_y: float) -> list:
    """Convert streamlit-drawable-canvas JSON objects to ROI dicts."""
    rois = []
    if canvas_result.json_data is None:
        return rois
    objects = canvas_result.json_data.get("objects", [])
    for i, obj in enumerate(objects):
        if obj.get("type") != "rect":
            continue
        left   = obj.get("left",   0)
        top    = obj.get("top",    0)
        width  = obj.get("width",  0)
        height = obj.get("height", 0)
        scaleX = obj.get("scaleX", 1)
        scaleY = obj.get("scaleY", 1)
        rois.append({
            "id":     i,
            "label":  f"ROI {i+1}",
            "x":      int(left  * scale_x),
            "y":      int(top   * scale_y),
            "width":  int(width  * scaleX * scale_x),
            "height": int(height * scaleY * scale_y),
        })
    return rois


def _color_badge(status: str) -> str:
    colors = {"PASS": "#d4edda", "WARNING": "#fff3cd", "FAIL": "#f8d7da"}
    texts  = {"PASS": "#155724", "WARNING": "#856404", "FAIL": "#721c24"}
    bg = colors.get(status, "#eee")
    fg = texts.get(status, "#333")
    return (f'<span style="background:{bg};color:{fg};padding:3px 10px;'
            f'border-radius:12px;font-weight:600">{status}</span>')


def _plotly_heatmap(heatmap: np.ndarray, title: str = "Uniformity Heatmap"):
    fig = px.imshow(
        heatmap,
        color_continuous_scale=[[0, "#721c24"], [0.5, "#856404"], [1, "#155724"]],
        zmin=0.6, zmax=1.2,
        labels={"color": "Relative intensity"},
        title=title,
        aspect="auto",
    )
    fig.update_layout(
        margin=dict(l=0, r=0, t=30, b=0),
        height=200,
        coloraxis_colorbar=dict(thickness=10, len=0.8),
    )
    return fig


def _plotly_histogram(hist_counts, hist_edges, ref_counts=None, ref_edges=None,
                       title="Pixel value distribution"):
    centers = [(hist_edges[i]+hist_edges[i+1])/2 for i in range(len(hist_counts))]
    fig = go.Figure()
    fig.add_trace(go.Bar(x=centers, y=hist_counts,
                         name="Sample", marker_color="#0f3460", opacity=0.75))
    if ref_counts and ref_edges:
        rc = [(ref_edges[i]+ref_edges[i+1])/2 for i in range(len(ref_counts))]
        fig.add_trace(go.Bar(x=rc, y=ref_counts,
                             name="Reference", marker_color="#e07b39", opacity=0.65))
    fig.update_layout(
        barmode="overlay", title=title, height=220,
        margin=dict(l=0, r=0, t=30, b=0),
        xaxis_title="Pixel value", yaxis_title="Count",
        legend=dict(x=0.75, y=0.95),
    )
    return fig


# ── Main page ──────────────────────────────────────────────────────────────

def show():
    _init_state()
    db = st.session_state["reference_db"]

    st.markdown('<div class="section-header">🔍 วิเคราะห์ความหนาเทียบเท่าตะกั่ว</div>',
                unsafe_allow_html=True)

    if not db:
        st.warning(
            "⚠️ ยังไม่มีข้อมูล Reference DB  "
            "→ กรุณาไปที่ **📚 จัดการ Reference DB** เพื่อเพิ่มภาพอ้างอิงก่อน"
        )

    # ── Step 1: Upload ─────────────────────────────────────────────────
    with st.expander("📁 ขั้นตอน 1 — อัปโหลดภาพ DICOM ของเสื้อตะกั่ว", expanded=True):
        uploaded = st.file_uploader(
            "เลือกไฟล์ DICOM (.dcm)", type=["dcm", "dicom"], key="sample_dcm"
        )
        modality_filter = st.selectbox(
            "กรองค่าอ้างอิงตาม Modality",
            ["ทั้งหมด", "CR", "DR", "RF (Fluoroscopy)", "CT"],
            help="เลือกให้ตรงกับเครื่องที่ใช้ถ่าย เพื่อให้การเปรียบเทียบแม่นยำขึ้น"
        )
        machine_filter = st.text_input(
            "กรองตามรหัสเครื่อง (ตรงกับที่บันทึกใน DB)",
            placeholder="เช่น GE-Discovery-1F  (เว้นว่างถ้าไม่กรอง)"
        )

        if uploaded:
            try:
                uploaded.seek(0)
                data = load_dicom(uploaded)
                st.session_state["dicom_data"] = data

                wc = data["meta"].get("window_center")
                ww = data["meta"].get("window_width")

                col_a, col_b = st.columns([2, 1])
                with col_a:
                    display = normalize_for_display(data["pixels"], wc, ww)
                    st.session_state["display_img"] = display

                with col_b:
                    m = data["meta"]
                    st.markdown(f"""
| รายการ | ค่า |
|--------|-----|
| Modality | **{m['modality']}** |
| kVp | {m['kVp']} |
| mAs | {m['mAs']} |
| ขนาด | {m['rows']}×{m['cols']} px |
| Institution | {m['institution']} |
| Model | {m['model']} |
""")
                    if m['kVp'] and db:
                        ref_kvps = [r.get("kVp") for r in db if r.get("kVp")]
                        if ref_kvps:
                            avg_kvp = sum(ref_kvps)/len(ref_kvps)
                            if abs(float(m['kVp']) - avg_kvp) > 10:
                                st.warning(
                                    f"⚠️ kVp ของภาพตัวอย่าง ({m['kVp']}) "
                                    f"ต่างจาก Reference DB ({avg_kvp:.0f}) มากกว่า 10 kVp "
                                    f"อาจส่งผลต่อความแม่นยำ"
                                )
            except Exception as e:
                st.error(str(e))

    # ── Step 2: Draw ROIs ──────────────────────────────────────────────
    if st.session_state["dicom_data"] is not None:
        with st.expander("✏️ ขั้นตอน 2 — วาด ROI บนภาพ (รองรับหลาย ROI)", expanded=True):
            display_img = st.session_state["display_img"]
            orig_h, orig_w = display_img.shape[:2]

            canvas_w = 680
            canvas_h = int(orig_h * canvas_w / orig_w)
            scale_x  = orig_w / canvas_w
            scale_y  = orig_h / canvas_h

            st.info(
                "**วิธีใช้:** วาดสี่เหลี่ยมคลุมบริเวณที่ต้องการตรวจสอบ  "
                "คุณสามารถวาดได้หลาย ROI พร้อมกัน  "
                "แต่ละ ROI จะถูกวิเคราะห์แยกกัน"
            )

            
            # Convert NumPy image to PIL RGB image for drawable canvas
            if isinstance(display_img, np.ndarray):
                canvas_image = display_img
            
                # Ensure image is uint8
                if canvas_image.dtype != np.uint8:
                    canvas_image = np.clip(canvas_image, 0, 255).astype(np.uint8)
            
                # Convert grayscale to RGB
                if canvas_image.ndim == 2:
                    canvas_image = cv2.cvtColor(canvas_image, cv2.COLOR_GRAY2RGB)
            
                # Convert RGBA to RGB if needed
                elif canvas_image.ndim == 3 and canvas_image.shape[2] == 4:
                    canvas_image = cv2.cvtColor(canvas_image, cv2.COLOR_RGBA2RGB)
            
                canvas_image = Image.fromarray(canvas_image).convert("RGB")
            else:
                canvas_image = display_img.convert("RGB")

            # Convert NumPy array to PIL Image
            canvas_image = np.asarray(display_img)
            
            # Ensure image is uint8
            if canvas_image.dtype != np.uint8:
                if np.issubdtype(canvas_image.dtype, np.floating):
                    if canvas_image.max() <= 1.0:
                        canvas_image = canvas_image * 255
            
                canvas_image = np.clip(canvas_image, 0, 255).astype(np.uint8)
            
            # Convert image to PIL
            if canvas_image.ndim == 2:
                canvas_image = Image.fromarray(canvas_image).convert("RGB")
            elif canvas_image.ndim == 3 and canvas_image.shape[2] == 4:
                canvas_image = Image.fromarray(canvas_image, mode="RGBA").convert("RGB")
            elif canvas_image.ndim == 3 and canvas_image.shape[2] == 3:
                canvas_image = Image.fromarray(canvas_image, mode="RGB")
            else:
                st.error("Unsupported image format for ROI canvas.")
                st.stop()
                
            canvas_result = st_canvas(
                fill_color="rgba(15, 52, 96, 0.10)",
                stroke_width=2,
                stroke_color="#e07b39",
                background_image = canvas_image,
                update_streamlit=True,
                height=canvas_h,
                width=canvas_w,
                drawing_mode="rect",
                key="canvas",
            )

            rois = _canvas_rects_to_rois(canvas_result, scale_x, scale_y)
            st.session_state["roi_list"] = rois

            if rois:
                st.success(f"✅ วาด {len(rois)} ROI แล้ว")
                # ROI label editor
                st.markdown("**ตั้งชื่อ ROI (optional)**")
                for i, roi in enumerate(rois):
                    lbl = st.text_input(
                        f"ROI {i+1} label", value=roi["label"],
                        key=f"lbl_{i}", label_visibility="collapsed"
                    )
                    st.session_state["roi_list"][i]["label"] = lbl
            else:
                st.caption("วาดสี่เหลี่ยมบนภาพด้านบนเพื่อเลือก ROI")

    # ── Step 3: Analyse ────────────────────────────────────────────────
    rois = st.session_state.get("roi_list", [])
    data = st.session_state.get("dicom_data")

    if data and rois:
        with st.expander("⚙️ ขั้นตอน 3 — วิเคราะห์", expanded=True):
            notes_input = st.text_area(
                "หมายเหตุเพิ่มเติม (บันทึกลงรายงาน PDF)",
                placeholder="เช่น ยี่ห้อเสื้อ, วันที่รับ, ผู้ตรวจ..."
            )

            if st.button("🚀 เริ่มวิเคราะห์", type="primary", use_container_width=True):
                pixels   = data["pixels"]
                mod_key  = None if modality_filter == "ทั้งหมด" else modality_filter
                mach_key = machine_filter.strip() or None

                # Filter reference DB
                ref_db = st.session_state["reference_db"]
                if mach_key:
                    ref_db_f = [r for r in ref_db if mach_key.lower() in r.get("machine","").lower()]
                    if ref_db_f:
                        ref_db = ref_db_f

                results = {}
                with st.spinner("กำลังวิเคราะห์…"):
                    for roi in rois:
                        roi_pixels = extract_roi(pixels, roi)
                        if roi_pixels.size == 0:
                            continue
                        stats        = compute_roi_stats(roi_pixels)
                        hist_c, hist_e = compute_histogram(roi_pixels)
                        heatmap      = generate_heatmap(roi_pixels)
                        uniformity   = assess_uniformity(stats["cv_pct"], heatmap)
                        match        = match_lead_equivalence(
                            stats["mean"], stats["std"], ref_db, mod_key
                        )
                        results[roi["id"]] = {
                            "roi":        roi,
                            "stats":      stats,
                            "heatmap":    heatmap.tolist(),
                            "histogram":  {"counts": hist_c, "edges": hist_e},
                            "uniformity": uniformity,
                            "match":      match,
                            "label":      roi["label"],
                        }

                st.session_state["roi_results"]   = results
                st.session_state["analysis_done"] = True
                st.session_state["notes_input"]   = notes_input

                # Save to history
                hist_entry = {
                    "timestamp": datetime.datetime.now().isoformat(),
                    "file":      uploaded.name if uploaded else "-",
                    "rois":      len(rois),
                    "results":   [
                        {
                            "label":     v["label"],
                            "thickness": v["match"].get("interpolated_thickness"),
                            "status":    v["uniformity"]["status"],
                        }
                        for v in results.values()
                    ]
                }
                st.session_state["history"].append(hist_entry)
                st.rerun()

    # ── Step 4: Results ────────────────────────────────────────────────
    if st.session_state["analysis_done"] and st.session_state["roi_results"]:
        results = st.session_state["roi_results"]
        meta    = st.session_state["dicom_data"]["meta"]

        st.markdown('<div class="section-header">📊 ผลการวิเคราะห์</div>',
                    unsafe_allow_html=True)

        # Summary cards
        n_pass    = sum(1 for r in results.values() if r["uniformity"]["status"] == "PASS")
        n_warn    = sum(1 for r in results.values() if r["uniformity"]["status"] == "WARNING")
        n_fail    = sum(1 for r in results.values() if r["uniformity"]["status"] == "FAIL")
        thicknesses = [r["match"].get("interpolated_thickness", 0) for r in results.values()]

        col1, col2, col3, col4 = st.columns(4)
        col1.metric("ROI ทั้งหมด", len(results))
        col2.metric("✅ PASS",    n_pass,    delta=None)
        col3.metric("⚠️ WARNING", n_warn,    delta=None)
        col4.metric("❌ FAIL",   n_fail,    delta=None)

        st.markdown("---")

        # Detail per ROI
        for roi_id, res in results.items():
            roi       = res["roi"]
            stats     = res["stats"]
            match     = res["match"]
            uniform   = res["uniformity"]
            heatmap   = np.array(res["heatmap"])
            hist_data = res["histogram"]
            status    = uniform["status"]
            label     = res["label"]

            with st.container():
                header_col, badge_col = st.columns([4, 1])
                with header_col:
                    st.markdown(f"### 📌 {label}")
                with badge_col:
                    st.markdown(_color_badge(status), unsafe_allow_html=True)

                c1, c2, c3, c4 = st.columns(4)
                c1.markdown(
                    f'<div class="metric-card">'
                    f'<div class="label">ความหนาเทียบเท่าตะกั่ว</div>'
                    f'<div class="value">{match.get("interpolated_thickness","-")}</div>'
                    f'<div class="unit">mmPb</div></div>',
                    unsafe_allow_html=True
                )
                c2.markdown(
                    f'<div class="metric-card">'
                    f'<div class="label">Mean Pixel Value</div>'
                    f'<div class="value">{stats["mean"]:.1f}</div>'
                    f'<div class="unit">gray / HU</div></div>',
                    unsafe_allow_html=True
                )
                c3.markdown(
                    f'<div class="metric-card">'
                    f'<div class="label">CV (%)</div>'
                    f'<div class="value">{stats["cv_pct"]:.1f}</div>'
                    f'<div class="unit">%</div></div>',
                    unsafe_allow_html=True
                )
                c4.markdown(
                    f'<div class="metric-card">'
                    f'<div class="label">ความน่าเชื่อถือ</div>'
                    f'<div class="value">{match.get("confidence",0)*100:.0f}</div>'
                    f'<div class="unit">%</div></div>',
                    unsafe_allow_html=True
                )

                st.caption(f"💬 {uniform['message']}")

                viz_col1, viz_col2 = st.columns(2)
                with viz_col1:
                    st.plotly_chart(
                        _plotly_heatmap(heatmap, f"Uniformity Heatmap — {label}"),
                        use_container_width=True, key=f"hm_{roi_id}"
                    )
                    thin = uniform["thin_zones"]
                    if thin > 0:
                        st.warning(
                            f"⚠️ พบ {thin} บล็อกที่มีความเข้มต่ำกว่า 80% ของค่าเฉลี่ย "
                            f"— อาจมีรอยแตกหรือช่องว่าง"
                        )

                with viz_col2:
                    # Best reference histogram for overlay
                    nearest = match.get("nearest_refs", [])
                    ref_hist = None
                    if nearest:
                        ref_hist = nearest[0].get("histogram")
                    st.plotly_chart(
                        _plotly_histogram(
                            hist_data["counts"], hist_data["edges"],
                            ref_hist["counts"] if ref_hist else None,
                            ref_hist["edges"]  if ref_hist else None,
                            f"Histogram — {label}"
                        ),
                        use_container_width=True, key=f"hist_{roi_id}"
                    )

                # Nearest references table
                if nearest:
                    st.markdown("**อ้างอิงที่ใกล้เคียงที่สุด:**")
                    ref_rows = []
                    for nr in nearest:
                        ref_rows.append({
                            "ความหนา (mmPb)": nr["thickness_mmPb"],
                            "Modality":       nr.get("modality", "-"),
                            "Machine":        nr.get("machine",  "-"),
                            "Mean (px)":      f'{nr["mean"]:.2f}',
                            "ระยะห่าง":       f'{nr["distance"]:.2f}',
                        })
                    st.dataframe(pd.DataFrame(ref_rows), use_container_width=True,
                                 hide_index=True)

                st.markdown("---")

        # ── Export PDF ─────────────────────────────────────────────────
        st.markdown('<div class="section-header">📄 Export รายงาน PDF</div>',
                    unsafe_allow_html=True)

        if st.button("📥 สร้างและดาวน์โหลด PDF Report", type="primary", use_container_width=True):
            with st.spinner("กำลังสร้าง PDF…"):
                roi_report_list = []
                for res in results.values():
                    roi_report_list.append({
                        "label":      res["label"],
                        "stats":      res["stats"],
                        "match":      res["match"],
                        "uniformity": res["uniformity"],
                        "heatmap":    res["heatmap"],
                        "histogram":  res["histogram"],
                    })

                report_data = {
                    "file_name":   uploaded.name if uploaded else "-",
                    "modality":    meta.get("modality",    "-"),
                    "kVp":         meta.get("kVp",          "-"),
                    "mAs":         meta.get("mAs",          "-"),
                    "study_date":  meta.get("study_date",   "-"),
                    "institution": meta.get("institution",  "-"),
                    "model":       meta.get("model",        "-"),
                    "rois":        roi_report_list,
                    "notes":       st.session_state.get("notes_input", ""),
                }
                try:
                    pdf_bytes = generate_report(report_data)
                    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M")
                    st.download_button(
                        "⬇️ ดาวน์โหลด PDF",
                        data=pdf_bytes,
                        file_name=f"lead_apron_report_{ts}.pdf",
                        mime="application/pdf",
                        use_container_width=True,
                    )
                except Exception as e:
                    st.error(f"สร้าง PDF ผิดพลาด: {e}")
