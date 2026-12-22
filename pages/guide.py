"""
Guide / How-to Page
"""
import streamlit as st


def show():
    st.markdown('<div class="section-header">ℹ️ วิธีใช้งานและข้อควรระวัง</div>',
                unsafe_allow_html=True)

    st.markdown("""
## 🔬 หลักการทำงานของระบบ

ระบบเปรียบเทียบค่า **pixel intensity** ของภาพเสื้อตะกั่วกับภาพตะกั่วจริงที่ถ่ายด้วยเงื่อนไขเดียวกัน
โดยใช้วิธี **histogram matching** + **interpolation** ระหว่างความหนาที่ใกล้เคียงที่สุด

---

## 📋 ขั้นตอนการใช้งาน

### ขั้นตอนที่ 1 — สร้าง Reference DB (ทำครั้งเดียวต่อเครื่อง X-ray)

1. เตรียมแผ่นตะกั่วบริสุทธิ์หลายความหนา เช่น **0.10, 0.25, 0.35, 0.50 mmPb**
2. ถ่ายภาพแต่ละแผ่น **ด้วยเครื่องและพารามิเตอร์เดียวกัน** กับที่ใช้ถ่ายเสื้อตะกั่ว:
   - kVp เดียวกัน (แนะนำ 80 kVp สำหรับเสื้อตะกั่ว)
   - mAs เดียวกัน
   - ระยะ Focus-to-Object Distance (FOD) เดียวกัน
   - ความหนา phantom เดียวกัน (ถ้ามี)
3. อัปโหลดแต่ละ DICOM ใน **📚 จัดการ Reference DB** พร้อมระบุความหนา

### ขั้นตอนที่ 2 — วิเคราะห์เสื้อตะกั่ว

1. ไปที่ **🔍 วิเคราะห์ภาพ**
2. อัปโหลดภาพ DICOM ของเสื้อตะกั่วที่ต้องการตรวจ
3. วาด ROI บนบริเวณที่ต้องการตรวจ (วาดได้หลายจุด)
4. กด **เริ่มวิเคราะห์**
5. ดูผลและ export PDF

---

## ⚠️ ข้อจำกัดและข้อควรระวัง

| ประเด็น | รายละเอียด |
|--------|-----------|
| **ต้องใช้เครื่องเดียวกัน** | gray value ขึ้นกับ kVp, mAs, detector gain ของแต่ละเครื่อง |
| **kVp สำคัญมาก** | ความต่าง 10 kVp ทำให้ผลคลาดเคลื่อนได้มากกว่า 20% |
| **ไม่ใช่ผลมาตรฐาน** | ต้องใช้ร่วมกับการทดสอบ IEC 61331-3 โดยนักฟิสิกส์การแพทย์ |
| **DICOM windowing** | ระบบใช้ raw pixel value ก่อน windowing เสมอ |
| **Fluoroscopy (RF)** | ต้องสร้าง Reference DB แยกจาก X-ray ทั่วไป |

---

## 📖 มาตรฐานอ้างอิง

- **IEC 61331-3:2014** — Protective devices against diagnostic medical X-radiation
- **AAPM Task Group 108** — PET/CT Acceptance Testing
- สอดคล้องกับแนวทางของ **สำนักงานปรมาณูเพื่อสันติ (OAP)**

---

## 🛠️ Dependencies

```
streamlit>=1.32
pydicom>=2.4
numpy
opencv-python-headless
scikit-image
plotly
pandas
reportlab
matplotlib
streamlit-drawable-canvas
```
""")
