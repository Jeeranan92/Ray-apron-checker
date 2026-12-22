"""
History Page — ประวัติการวัด
"""
import streamlit as st
import pandas as pd
import json


def show():
    st.markdown('<div class="section-header">📊 ประวัติการวัด</div>',
                unsafe_allow_html=True)

    history = st.session_state.get("history", [])

    if not history:
        st.info("ยังไม่มีประวัติการวัด — ทำการวิเคราะห์ภาพก่อนเพื่อบันทึกผล")
        return

    rows = []
    for i, h in enumerate(history):
        for r in h.get("results", []):
            rows.append({
                "#":             i + 1,
                "เวลา":          h["timestamp"][:19].replace("T", " "),
                "ไฟล์":          h["file"],
                "ROI":           r["label"],
                "mmPb":          r["thickness"],
                "สถานะ":         r["status"],
            })

    df = pd.DataFrame(rows)

    # Color status
    def color_status(val):
        if val == "PASS":
            return "background-color:#d4edda;color:#155724"
        elif val == "WARNING":
            return "background-color:#fff3cd;color:#856404"
        elif val == "FAIL":
            return "background-color:#f8d7da;color:#721c24"
        return ""

    styled = df.style.applymap(color_status, subset=["สถานะ"])
    st.dataframe(styled, use_container_width=True, hide_index=True)

    col1, col2 = st.columns(2)
    with col1:
        csv = df.to_csv(index=False).encode("utf-8-sig")
        st.download_button("⬇️ Export CSV", data=csv,
                           file_name="lead_apron_history.csv",
                           mime="text/csv", use_container_width=True)
    with col2:
        if st.button("🗑️ ล้างประวัติทั้งหมด", type="secondary", use_container_width=True):
            st.session_state["history"] = []
            st.rerun()
