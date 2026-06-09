import streamlit as st
import tempfile, os, json, zipfile
import pandas as pd
from io import BytesIO
from datetime import datetime

# --- Import utils ---
from utils.extract_ina_cbg import extract_ina_cbg_diagnosis
from utils.cek_pa import cek_pa
from utils.rule_resolver import load_combined_mapping
from utils.cek_ekg import cek_ekg
from utils.cek_kemo import cek_kemo
from utils.cek_hemodialis import cek_hemodialis_user
from utils.cek_rehab import cek_poli_rehab

# ==========================
# Keyword 
# ==========================
EKG_KEYWORDS = [
    "myocardial infarction", "heart attack", "angina", "arrhythmia",
    "cardiac arrest", "heart failure", "ischemic heart disease",
    "coronary artery disease", "tachycardia", "bradycardia", "palpitations",
    "syncope", "atrial fibrillation", "ventricular fibrillation",
    "bundle branch block", "st elevation", "non-st elevation",
    "unstable angina", "stable angina", "pericarditis",
    "myocarditis", "endocarditis", "cardiomyopathy"
]

rehab_keywords = [
    "rehabilitation", "rehab",
    "therapy", "treatment", "follow-up", "follow up", "evaluation", "control",
    "physiotherapy", "physical therapy", "exercise therapy",
    "musculoskeletal therapy", "manual therapy",
    "z50", "z09", "z54", "z74"
]

def safe_str(d):
    if isinstance(d, dict):
        return f"{d.get('Kode', '')} {d.get('Deskripsi', '')}"
    return str(d or "")

def interpretasi_pa(cek_pa_result):
    catatan = (cek_pa_result or {}).get("Catatan", "").lower()
    if any(kw in catatan for kw in ["ditemukan pada laporan pa", "ditemukan pada dokumen pa"]):
        return "✅ Valid (PA ditemukan)"
    elif "gagal" in catatan:
        return f"⚠️ Error baca PA: {catatan}"
    else:
        return f"❌ Tidak Valid ({catatan})"

# ==========================
# Fungsi proses PDF
# ==========================
def process_pdf_file(file_path, uploaded_file_name):
    data_cbgs = extract_ina_cbg_diagnosis(file_path)
    kode_ina_cbg = data_cbgs.get("INA_CBG")
    ina_cbg_deskripsi = data_cbgs.get("INA_CBG_Deskripsi")
    prosedur = data_cbgs.get("Prosedur") or []
    diagnosa_utama = data_cbgs.get("Diagnosa_Utama")
    diagnosa_sekunder = data_cbgs.get("Diagnosa_Sekunder") or []

    pa_result, ekg_result, kemo_result, hemo_result, rehab_result = {}, {}, {}, {}, {}
    status_kemo = '-'
    barrier_flag = False

    # 1. PA
    if kode_ina_cbg and kode_ina_cbg.strip().upper().startswith("C"):
        pa_mode = "malignan" if (ina_cbg_deskripsi and "tumor" in ina_cbg_deskripsi.lower()) else "carcinoma"
        pa_result = cek_pa(file_path, mode=pa_mode)
        pa_status = interpretasi_pa(pa_result)
        if not pa_status.startswith("✅"):
            barrier_flag = True
    else:
        pa_status = "-"

    # 2. EKG
    diagnosa_all = " ".join([
        safe_str(diagnosa_utama),
        " ".join([safe_str(ds) for ds in diagnosa_sekunder])
    ]).lower()
    if any(kw in diagnosa_all for kw in EKG_KEYWORDS):
        ekg_result = cek_ekg(file_path)

    # 3. Kemoterapi / Radioterapi
    if ina_cbg_deskripsi:
        desc_lower = ina_cbg_deskripsi.lower()
        if "kemoterapi" in desc_lower:
            kemo_result, status_kemo, _ = cek_kemo(file_path)
            if not status_kemo.startswith("✅"):
                barrier_flag = True
        elif "radioterapi" in desc_lower:
            kemo_result = "⚠️ Radioterapi → cek dokumen manual"
            barrier_flag = True

    # 4. Hemodialisis
    if "dialisis" in (ina_cbg_deskripsi or "").lower():
        try:
            hemo_detail, hemo_pesan = cek_hemodialis_user(file_path, prosedur)
            hemo_result = hemo_pesan
            if not hemo_detail["Status"].startswith("✅"):
                barrier_flag = True
        except Exception as e:
            hemo_result = f"❌ Error cek hemodialisis: {str(e)}"
    else:
        hemo_result = "-"

    # 5. Rehab
    texts_to_check = [
        safe_str(ina_cbg_deskripsi),
        safe_str(diagnosa_utama),
        " ".join([safe_str(ds) for ds in diagnosa_sekunder]),
        " ".join([str(p) for p in prosedur])
    ]
    if any(kw.lower() in txt.lower() for txt in texts_to_check for kw in rehab_keywords):
        rehab_result = cek_poli_rehab(file_path)
        if not rehab_result or rehab_result.get("Status", "").startswith("❌"):
            barrier_flag = True

    result_item = {
        "No SEP": uploaded_file_name,
        "Kode INA-CBG": kode_ina_cbg or "-",
        "Deskripsi INA-CBG": ina_cbg_deskripsi or "-",
        "Diagnosa Utama": safe_str(diagnosa_utama),
        "Diagnosa Sekunder": "; ".join([safe_str(ds) for ds in diagnosa_sekunder]),
        "Prosedur": "; ".join(prosedur) if prosedur else "-",
        "Hasil PA": json.dumps(pa_result, ensure_ascii=False),
        "Hasil Cek EKG": json.dumps(ekg_result, ensure_ascii=False),
        "Hasil Cek Kemoterapi/Radioterapi": json.dumps(kemo_result, ensure_ascii=False),
        "Hasil Cek Hemodialisis": json.dumps(hemo_result, ensure_ascii=False),
        "Hasil Cek Rehabilitasi": json.dumps(rehab_result, ensure_ascii=False),
        "Status Klaim": "❌ Belum Valid" if barrier_flag else "✅ Terindikasi Valid"
    }
    return result_item

# ==========================
# Streamlit UI Upload
# ==========================
st.set_page_config(page_title="Analisis Klaim BPJS Rawat Jalan", layout="wide")
st.title("Analisis Klaim BPJS Rawat Jalan")

st.markdown("""
<style>
.step-box {
    background-color: #f0f2f6;
    border-left: 6px solid #2196F3;
    border-radius: 8px;
    padding: 15px;
    margin-bottom: 10px;
    font-size: 16px;
}
.step-icon { font-size: 22px; margin-right: 10px; }
</style>
""", unsafe_allow_html=True)

st.markdown('<div class="step-box"><span class="step-icon">1️⃣</span><b>Unggah File PDF Pasien</b><br>Bisa mengunggah lebih dari satu file sekaligus.</div>', unsafe_allow_html=True)
st.markdown('<div class="step-box"><span class="step-icon">2️⃣</span><b>Tunggu Proses</b><br>Progress akan ditampilkan secara real-time.</div>', unsafe_allow_html=True)
st.markdown('<div class="step-box"><span class="step-icon">3️⃣</span><b>Lihat Hasil Analisis</b><br>Hasil ditampilkan di tabel interaktif dan bisa diunduh Excel.</div>', unsafe_allow_html=True)

uploaded_files = st.file_uploader(
    "Unggah file PDF atau ZIP Rawat Jalan",
    type=["pdf", "zip"],
    accept_multiple_files=True
)
results = []

rule_mapping, fallback_mapping = load_combined_mapping()

if uploaded_files:
    progress_bar = st.progress(0)
    tmp_dir = tempfile.TemporaryDirectory()  
    all_pdf_files = []
    

    # 1️⃣ Simpan semua PDF ke tmp_dir 
    for uploaded_file in uploaded_files:
        if uploaded_file.name.lower().endswith(".zip"):
            zip_path = os.path.join(tmp_dir.name, uploaded_file.name)
            with open(zip_path, "wb") as f:
                f.write(uploaded_file.read())
            with zipfile.ZipFile(zip_path, 'r') as z:
                for file_name in z.namelist():
                    if file_name.lower().endswith(".pdf"):
                        extracted_path = os.path.join(tmp_dir.name, os.path.basename(file_name))
                        with open(extracted_path, "wb") as ef:
                            ef.write(z.read(file_name))
                        all_pdf_files.append((extracted_path, file_name))
        else:
            pdf_path = os.path.join(tmp_dir.name, uploaded_file.name)
            with open(pdf_path, "wb") as f:
                f.write(uploaded_file.read())
            all_pdf_files.append((pdf_path, uploaded_file.name))

    # 2️⃣ Proses semua PDF 
    total_pdf = len(all_pdf_files)
    for idx, (pdf_path, pdf_name) in enumerate(all_pdf_files, 1):
        with st.spinner(f"Memproses: {pdf_name}"):
            results.append(process_pdf_file(pdf_path, pdf_name))
        progress_bar.progress(idx / total_pdf)

    # 3️⃣ Hasil
    df_results = pd.DataFrame(results)
    st.dataframe(df_results)

    # 4️⃣ Download 
    excel_buffer = BytesIO()
    df_results.to_excel(excel_buffer, index=False)
    st.download_button(
        "Download Hasil Excel",
        data=excel_buffer.getvalue(),
        file_name=f"hasil_validasi_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
