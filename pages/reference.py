"""
Reference Database Management Page
"""
import streamlit as st
import json
import numpy as np
import pandas as pd
import io
from utils.dicom_utils import (
    load_dicom, normalize_for_display,
    compute_roi_stats, compute_histogram
)


def _init_db():
    if "reference_db" not in st.session_state:
        st.session_state["reference_db"] = []


def show():
    _init_db()
    db = st.session_state["reference_db"]

    st.markdown('<div class="section-header">📚 จัดการฐานข้อมูลภาพอ้างอิง (Reference DB)</div>',
                unsafe_allow_html=True)

    st.info(
        "📌 **วิธีสร้าง Reference DB ที่ถูกต้อง:** ถ่ายภาพแผ่นตะกั่วจริงหลายความหนา "
        "(0.10, 0.25, 0.35, 0.50 mmPb ฯลฯ) **ด้วยเครื่องและพารามิเตอร์เดียวกัน** กับที่ใช้วัดเสื้อตะกั่ว "
        "แล้วอัปโหลดแต่ละ DICOM พร้อมระบุความหนาด้านล่างนี้"
    )

    tab1, tab2, tab3 = st.tabs(["➕ เพิ่มภาพอ้างอิง", "📋 ดู/ลบ รายการ", "💾 Import/Export"])

    # ── Tab 1: Add reference ──────────────────────────────────────────
    with tab1:
        col_form, col_prev = st.columns([1, 1])

        with col_form:
            st.markdown("#### อัปโหลดภาพ DICOM ของตะกั่วอ้างอิง")
            ref_file = st.file_uploader(
                "เลือกไฟล์ DICOM (.dcm)", type=["dcm", "dicom"],
                key="ref_uploader"
            )

            thickness = st.number_input(
                "ความหนาตะกั่ว (mmPb)", min_value=0.01, max_value=5.0,
                value=0.25, step=0.05, format="%.2f"
            )
            modality_opt = st.selectbox(
                "ประเภทเครื่อง", ["CR", "DR", "RF (Fluoroscopy)", "CT", "อื่นๆ"]
            )
            machine_label = st.text_input(
                "ชื่อ/รหัสเครื่อง X-ray (เพื่อแยก calibration set)",
                placeholder="เช่น GE-Discovery-1F, Ward-C-Philips"
            )
            kVp_ref  = st.number_input("kVp ที่ใช้ถ่าย", min_value=40, max_value=150, value=80)
            mAs_ref  = st.number_input("mAs ที่ใช้ถ่าย", min_value=0.0, max_value=1000.0, value=5.0)
            roi_note = st.text_input("หมายเหตุ (optional)", placeholder="เช่น แผ่นตะกั่วบริสุทธิ์ 99.9%")

        with col_prev:
            if ref_file:
                try:
                    data = load_dicom(ref_file)
                    arr  = normalize_for_display(
                        data["pixels"],
                        data["meta"].get("window_center"),
                        data["meta"].get("window_width"),
                    )
                    st.image(arr, caption="Preview ภาพอ้างอิง", use_container_width=True,
                             clamp=True)
                    st.caption(
                        f"ขนาด: {data['meta']['rows']}×{data['meta']['cols']} px | "
                        f"Modality: {data['meta']['modality']} | "
                        f"kVp: {data['meta']['kVp']}"
                    )
                except Exception as e:
                    st.error(str(e))

        if st.button("✅ บันทึกลง Reference DB", type="primary", use_container_width=True):
            if ref_file is None:
                st.error("กรุณาอัปโหลดไฟล์ DICOM ก่อน")
            else:
                try:
                    ref_file.seek(0)
                    data     = load_dicom(ref_file)
                    pixels   = data["pixels"]
                    stats    = compute_roi_stats(pixels)
                    hist_c, hist_e = compute_histogram(pixels)

                    entry = {
                        "thickness_mmPb": thickness,
                        "modality":       modality_opt,
                        "machine":        machine_label,
                        "kVp":            kVp_ref,
                        "mAs":            mAs_ref,
                        "mean":           stats["mean"],
                        "std":            stats["std"],
                        "histogram":      {"counts": hist_c, "edges": hist_e},
                        "note":           roi_note,
                        "file_name":      ref_file.name,
                        "rows":           data["meta"]["rows"],
                        "cols":           data["meta"]["cols"],
                    }
                    db.append(entry)
                    st.session_state["reference_db"] = db
                    st.success(
                        f"✅ บันทึกแล้ว: {thickness} mmPb | mean={stats['mean']:.2f} | "
                        f"machine={machine_label or 'ไม่ระบุ'}"
                    )
                except Exception as e:
                    st.error(f"เกิดข้อผิดพลาด: {e}")

    # ── Tab 2: View / delete ──────────────────────────────────────────
    with tab2:
        if not db:
            st.warning("ยังไม่มีข้อมูลใน Reference DB — กรุณาเพิ่มภาพอ้างอิงก่อน")
        else:
            rows = []
            for i, r in enumerate(db):
                rows.append({
                    "#":             i+1,
                    "ความหนา (mmPb)": r["thickness_mmPb"],
                    "Modality":      r["modality"],
                    "Machine":       r.get("machine", "-"),
                    "kVp":           r.get("kVp", "-"),
                    "mAs":           r.get("mAs", "-"),
                    "Mean (px)":     f"{r['mean']:.2f}",
                    "Std (px)":      f"{r['std']:.2f}",
                    "File":          r.get("file_name", "-"),
                })
            df = pd.DataFrame(rows).set_index("#")
            st.dataframe(df, use_container_width=True)

            del_idx = st.number_input(
                "ลบรายการที่ (ใส่เลข #)", min_value=1,
                max_value=len(db), step=1, value=1
            )
            if st.button("🗑️ ลบรายการที่เลือก", type="secondary"):
                db.pop(del_idx - 1)
                st.session_state["reference_db"] = db
                st.rerun()

    # ── Tab 3: Import / Export ─────────────────────────────────────────
    with tab3:
        col_exp, col_imp = st.columns(2)
        with col_exp:
            st.markdown("#### Export DB เป็น JSON")
            if db:
                export_data = json.dumps(db, indent=2, default=str)
                st.download_button(
                    "⬇️ Download reference_db.json",
                    data=export_data,
                    file_name="reference_db.json",
                    mime="application/json",
                    use_container_width=True,
                )
            else:
                st.info("ไม่มีข้อมูลให้ export")

        with col_imp:
            st.markdown("#### Import DB จาก JSON")
            imp_file = st.file_uploader("เลือกไฟล์ .json", type=["json"], key="import_db")
            if imp_file and st.button("📂 Import", use_container_width=True):
                try:
                    imported = json.load(imp_file)
                    st.session_state["reference_db"] = imported
                    st.success(f"Import สำเร็จ: {len(imported)} รายการ")
                    st.rerun()
                except Exception as e:
                    st.error(f"Import ผิดพลาด: {e}")
