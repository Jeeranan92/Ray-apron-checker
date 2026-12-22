import streamlit as st
import sys
import plotly

st.write("Python:", sys.version)
st.write("Plotly version:", plotly.__version__)

st.set_page_config(
    page_title="Lead Apron Equivalence Checker",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Custom CSS
st.markdown("""
<style>
    .main-header {
        background: linear-gradient(135deg, #1a1a2e 0%, #16213e 50%, #0f3460 100%);
        padding: 2rem;
        border-radius: 12px;
        margin-bottom: 1.5rem;
        text-align: center;
        color: white;
    }
    .main-header h1 { margin: 0; font-size: 2rem; }
    .main-header p  { margin: 0.5rem 0 0; opacity: 0.8; font-size: 1rem; }
    .metric-card {
        background: #f8f9fa;
        border-radius: 10px;
        padding: 1.2rem;
        border-left: 4px solid #0f3460;
        margin-bottom: 1rem;
    }
    .metric-card .label { font-size: 0.8rem; color: #666; font-weight: 600; letter-spacing: 0.05em; text-transform: uppercase; }
    .metric-card .value { font-size: 1.8rem; font-weight: 700; color: #0f3460; }
    .metric-card .unit  { font-size: 0.9rem; color: #888; }
    .pass-badge   { background:#d4edda; color:#155724; padding:0.3rem 0.8rem; border-radius:20px; font-weight:600; }
    .fail-badge   { background:#f8d7da; color:#721c24; padding:0.3rem 0.8rem; border-radius:20px; font-weight:600; }
    .warning-badge{ background:#fff3cd; color:#856404; padding:0.3rem 0.8rem; border-radius:20px; font-weight:600; }
    .section-header { font-size:1.1rem; font-weight:700; color:#0f3460; border-bottom:2px solid #0f3460; padding-bottom:0.4rem; margin:1.2rem 0 0.8rem; }
</style>
""", unsafe_allow_html=True)

st.markdown("""
<div class="main-header">
    <h1>🛡️ Lead Apron Equivalence Checker</h1>
    <p>ระบบตรวจวัดความหนาเทียบเท่าตะกั่วของเสื้อตะกั่วจากภาพ DICOM</p>
</div>
""", unsafe_allow_html=True)

# Sidebar navigation
st.sidebar.title("📋 เมนูหลัก")
page = st.sidebar.radio(
    "เลือกหน้า",
    ["🔍 วิเคราะห์ภาพ", "📚 จัดการ Reference DB", "📊 ประวัติการวัด", "ℹ️ วิธีใช้งาน"],
    label_visibility="collapsed"
)

st.sidebar.markdown("---")
st.sidebar.markdown("**เวอร์ชัน:** 1.0.0")
st.sidebar.markdown("**มาตรฐาน:** IEC 61331-3")

if page == "🔍 วิเคราะห์ภาพ":
    from pages.analyze import show
    show()
elif page == "📚 จัดการ Reference DB":
    from pages.reference import show
    show()
elif page == "📊 ประวัติการวัด":
    from pages.history import show
    show()
elif page == "ℹ️ วิธีใช้งาน":
    from pages.guide import show
    show()
