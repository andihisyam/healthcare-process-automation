import streamlit as st
import re
import json
import os
import numpy as np
import pandas as pd
import tempfile
import requests
from io import BytesIO
from datetime import datetime

from utils.cek_pa_api import cek_apakah_pa
from utils.rule_resolver import load_combined_mapping, resolve_checks
from utils.cek_ekg import cek_ekg
from utils.cek_pa import cek_pa
from utils.cek_kemo import cek_kemo
from utils.cek_laporan_operasi import cek_laporan_operasi
from utils.extract_ina_cbg import extract_ina_cbg_diagnosis
from utils.cek_status import (
    status_pa_from_result,
    status_ekg_from_result,
    status_laporan_operasi_from_result,
    status_kemoterapi_from_result
)
from utils.wajib_aksi import get_required_actions
from utils.cek_venti import cek_ventilator
from utils.cek_readmisi import cek_readmisi

# --- Konfigurasi Login ---
LOGIN_URL = "http://xxxxxxx"
MAIN_PAGE_URL = "http://xxxxxxxx"

if "session" not in st.session_state:
    st.session_state.session = requests.Session()
if "login_success" not in st.session_state:
    st.session_state.login_success = False

def login_to_system(username, password):
    payload = {'username': username, 'pass': password}
    resp = st.session_state.session.post(LOGIN_URL, data=payload, allow_redirects=False)
    if resp.status_code == 200 and resp.text.strip() == "1":
        st.session_state.session.get(MAIN_PAGE_URL)
        return True
    return False

def perlu_cek_ekg(diagnosa_utama):
    if not diagnosa_utama:
        return False
    if isinstance(diagnosa_utama, dict):
        diagnosa_utama = diagnosa_utama.get("Deskripsi", "")
    deskripsi = diagnosa_utama.lower()
    kata_kunci_wajib = [
        "myocardial infarction", "heart attack", "angina",
        "arrhythmia", "cardiac arrest", "heart failure",
        "ischemic heart disease", "coronary artery disease",
        "tachycardia", "bradycardia", "palpitations",
        "syncope", "atrial fibrillation", "ventricular fibrillation",
        "bundle branch block", "st elevation", "non-st elevation",
        "unstable angina", "stable angina", "pericarditis",
        "myocarditis", "endocarditis", "cardiomyopathy"
    ]
    return any(k in deskripsi for k in kata_kunci_wajib)

import re

def clean_icd_list(text):
    if not text or not isinstance(text, str):
        return ""
    # Hilangkan "( ... )" dan spasi berlebih
    text = re.sub(r"\(.*?\)", "", text)
    text = text.strip(" ,")
    # Rapikan koma jadi format standar
    codes = [c.strip() for c in text.split(",") if c.strip()]
    return ", ".join(codes)

def is_icd_code_list(text):
    if not text or not isinstance(text, str):
        return False
    text = clean_icd_list(text)
    icd_pattern = r'^[A-Z]\d{2}(\.\d+)?$'
    codes = [c.strip() for c in text.split(",") if c.strip()]
    valid_codes = [c for c in codes if re.match(icd_pattern, c)]
    return len(valid_codes) == len(codes) and len(codes) > 0


# ==== UI ====
st.set_page_config(page_title="Analisis Klaim BPJS Otomatis", layout="wide")
st.title("Analisis Klaim BPJS Otomatis")

# --- CSS untuk styling box ---
st.markdown("""
<style>
.step-box {
    background-color: #f0f2f6;
    border-left: 6px solid #4CAF50;
    border-radius: 8px;
    padding: 15px;
    margin-bottom: 10px;
    font-size: 16px;
}
.step-icon {
    font-size: 22px;
    margin-right: 10px;
}
</style>
""", unsafe_allow_html=True)

# --- Langkah-langkah ---
st.markdown('<div class="step-box"><span class="step-icon">1️⃣</span><b>Login ke Sistem SIM RS</b><br>Masukkan username dan password, lalu klik tombol Login. Tunggu notifikasi ✅ Login berhasil sebelum melanjutkan.</div>', unsafe_allow_html=True)

st.markdown('<div class="step-box"><span class="step-icon">2️⃣</span><b>Unggah File PDF Pasien</b><br>Klik tombol Unggah file PDF. Bisa mengunggah lebih dari satu file sekaligus. Sistem akan mulai memproses file setelah semua diunggah.</div>', unsafe_allow_html=True)

st.markdown('<div class="step-box"><span class="step-icon">3️⃣</span><b>Upload SEP Lama (Jika Ada Readmisi)</b><br>Jika pasien terindikasi readmisi, unggah file SEP lama sesuai nomor SEP masing-masing pasien. Pastikan semua SEP lama diunggah agar pemeriksaan lengkap bisa dilakukan.</div>', unsafe_allow_html=True)

st.markdown('<div class="step-box"><span class="step-icon">4️⃣</span><b>Tunggu Proses Pemeriksaan</b><br>Sistem akan memproses semua file (readmisi & non-readmisi). Pastikan semua file yang diminta telah diunggah. Progress akan ditampilkan secara real-time.</div>', unsafe_allow_html=True)

st.markdown('<div class="step-box"><span class="step-icon">5️⃣</span><b>Lihat Hasil Analisis Klaim</b><br>Setelah proses selesai, hasil ditampilkan di tabel interaktif. Periksa status klaim, hasil EKG, PA, operasi, kemoterapi, dan ventilator.</div>', unsafe_allow_html=True)

st.markdown('<div class="step-box"><span class="step-icon">6️⃣</span><b>Unduh Hasil ke Excel</b><br>Klik tombol 📥 Unduh Hasil ke Excel. Simpan file untuk dokumentasi atau analisis lebih lanjut.</div>', unsafe_allow_html=True)
# Step 1: Login
with st.form("login_form"):
    username = st.text_input("Masukkan username SIM RS")
    password = st.text_input("Masukkan password SIM RS", type="password")
    login_button = st.form_submit_button("Login")

if login_button:
    if username.strip() and password.strip():
        if login_to_system(username, password):
            st.session_state.login_success = True
            st.success("✅ Login berhasil! Silakan unggah file PDF.")
        else:
            st.session_state.login_success = False
            st.error("❌ Login gagal.")
    else:
        st.error("❌ Username dan password wajib diisi.")

# Step 2: Upload & Proses
if st.session_state.login_success:
    uploaded_files = st.file_uploader(
        "Unggah file PDF", type=["pdf"], accept_multiple_files=True
    )
    results = []
    rule_mapping, fallback_mapping = load_combined_mapping()

    if uploaded_files:
        st.subheader("🔎 Deteksi Readmisi")

        # --- Inisialisasi session_state ---
        if "readmisi_list" not in st.session_state:
            st.session_state.readmisi_list = []
        if "non_readmisi_files" not in st.session_state:
            st.session_state.non_readmisi_files = []
        if "tmp_files" not in st.session_state:
            st.session_state.tmp_files = []
        if "readmisi_uploads" not in st.session_state:
            st.session_state.readmisi_uploads = {}

        # --- Tahap 1: Deteksi Readmisi ---
        processed_files = (
            [f['nama_file_baru'] for f in st.session_state.readmisi_list] +
            [f['nama_file'] for f in st.session_state.non_readmisi_files]
        )

        for uploaded_file in uploaded_files:
            if uploaded_file.name not in processed_files:
                with st.spinner(f"Memproses (deteksi readmisi): {uploaded_file.name}"):
                    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp_file:
                        tmp_file.write(uploaded_file.read())
                        file_path = tmp_file.name
                        st.session_state.tmp_files.append(file_path)

                    data_cbgs = extract_ina_cbg_diagnosis(file_path)
                    patient_id = data_cbgs.get("Patient_ID")
                    tgl_masuk = datetime.strptime(data_cbgs.get("Tanggal_Masuk"), "%d/%m/%Y")

                    readmisi = cek_readmisi(st.session_state.session, patient_id, tgl_masuk)

                    if readmisi["readmisi"]:
                        sep_lama = readmisi["sep_lama"]
                        st.session_state.readmisi_list.append({
                            "patient_id": patient_id,
                            "sep_lama": sep_lama,
                            "file_path_baru": file_path,
                            "nama_file_baru": uploaded_file.name,
                            "data_cbgs_baru": data_cbgs,
                            "sep_lama_uploaded": False,
                            "readmisi_valid": None
                        })
                    else:
                        st.session_state.non_readmisi_files.append({
                            "file_path": file_path,
                            "nama_file": uploaded_file.name,
                            "data_cbgs": data_cbgs
                        })

        # --- Tahap 2: Upload SEP Lama untuk Readmisi ---
        readmisi_list = st.session_state.readmisi_list

        if readmisi_list:
            st.warning(
                f"⚠️ Terdapat {len(readmisi_list)} pasien terindikasi readmisi. "
                "Silahkan unggah dokumen SEP lama masing-masing."
            )

            for idx, r in enumerate(st.session_state.readmisi_list):
                key = f"upload_sep_lama_{r['sep_lama']}_{r['patient_id']}_{idx}"

                uploaded_sep_lama = st.file_uploader(
                    label=f"Unggah PDF untuk SEP {r['sep_lama']}",
                    type=["pdf"],
                    key=key
                )
                # Tandai di session state
                if uploaded_sep_lama:
                    r["sep_lama_uploaded"] = True
                    st.success(f"📄 SEP lama {r['sep_lama']} sudah diupload ✅")
                
                # Hanya tampilkan notif jika belum diupload
                if not r.get("sep_lama_uploaded", False):
                    st.info(f"⏳ Belum upload SEP lama {r['sep_lama']}")

                if uploaded_sep_lama:
                    # hanya ekstraksi sekali
                    if key not in st.session_state.readmisi_uploads:
                        data_cbgs_lama = extract_ina_cbg_diagnosis(uploaded_sep_lama)
                        st.session_state.readmisi_uploads[key] = {
                            "file": uploaded_sep_lama,
                            "data_cbgs_lama": data_cbgs_lama
                        }
                    else:
                        data_cbgs_lama = st.session_state.readmisi_uploads[key]["data_cbgs_lama"]

                    # ambil data lama
                    kode_ina_lama = data_cbgs_lama.get("INA_CBG")
                    diag_utama_lama = data_cbgs_lama.get("Diagnosa_Utama")
                    diag_sekunder_lama = data_cbgs_lama.get("Diagnosa_Sekunder") or []

                    # ambil data baru
                    data_baru = r["data_cbgs_baru"]
                    kode_ina_baru = data_baru.get("INA_CBG")
                    diag_utama_baru = data_baru.get("Diagnosa_Utama")
                    diag_sekunder_baru = data_baru.get("Diagnosa_Sekunder") or []

                    # cek readmisi
                    is_readmisi_valid = (
                        kode_ina_baru == kode_ina_lama or
                        diag_utama_baru == diag_utama_lama or
                        any(d in diag_sekunder_lama for d in diag_sekunder_baru)
                    )

                    # simpan hasil
                    r["readmisi_valid"] = is_readmisi_valid
                    r["sep_lama_uploaded"] = True
                    r["data_cbgs_lama"] = data_cbgs_lama

                    # tampilkan status readmisi
                    if is_readmisi_valid:
                        st.success(
                            f"✅ SEP terbaru ({r['nama_file_baru']}) terindikasi readmisi "
                            f"dengan SEP lama {r['sep_lama']}"
                        )
                    else:
                        st.info(
                            f"SEP terbaru ({r['nama_file_baru']}) TIDAK terindikasi readmisi "
                            f"dengan SEP lama {r['sep_lama']}, tetap akan diperiksa lengkap."
                        )



        # --- Tahap 3: Pemeriksaan Lengkap ---
        # Sistem pause: cek apakah ada readmisi yang belum upload SEP lama
        pause_needed = any(
            r.get("readmisi_valid") is None for r in readmisi_list
        )

        if pause_needed:
            st.warning("⏸️ Sistem pause: Tunggu semua SEP lama diupload sebelum pemeriksaan lengkap.")
        else:
            st.subheader("🔬 Pemeriksaan Lengkap")
            all_to_process = []

            # Tambahkan file non-readmisi
            all_to_process.extend(st.session_state.non_readmisi_files)

            # Tambahkan semua readmisi (valid atau tidak)
            for r in readmisi_list:
                all_to_process.append({
                    "file_path": r["file_path_baru"],
                    "nama_file": r["nama_file_baru"],
                    "data_cbgs": r["data_cbgs_baru"],
                    "readmisi_info": {
                        "sep_lama": r["sep_lama"],
                        "uploaded": r.get("sep_lama_uploaded", False),
                        "valid": r.get("readmisi_valid", False)
                    }
                })

            progress_bar = st.progress(0)
            total_files = len(all_to_process)

            for idx, f in enumerate(all_to_process, 1):
                with st.spinner(f"Memproses lengkap: {f['nama_file']}"):
                    data_cbgs = f["data_cbgs"]
                    kode_ina_cbg = data_cbgs.get("INA_CBG")
                    ina_cbg_deskripsi = data_cbgs.get("INA_CBG_Deskripsi")
                    patient_id = data_cbgs.get("Patient_ID")
                    tgl_masuk = datetime.strptime(data_cbgs.get("Tanggal_Masuk"), "%d/%m/%Y")
                    tgl_keluar = datetime.strptime(data_cbgs.get("Tanggal_Keluar"), "%d/%m/%Y")
                    prosedur=data_cbgs.get("Prosedur") 
                    diagnosa_utama = data_cbgs.get("Diagnosa_Utama")
                    diagnosa_sekunder = data_cbgs.get("Diagnosa_Sekunder") or []
                    diagnosa_masuk = data_cbgs.get("Diagnosa_Masuk")
                    diagnosa_keluar = data_cbgs.get("Diagnosa_Keluar")
                    icd10_kode = data_cbgs.get("ICD10_Kode")
                    icd9_kode = data_cbgs.get("ICD9_Kode")
                    # Gabungkan list ke string supaya bisa dicek polanya
                    icd10_str = ", ".join(icd10_kode) if icd10_kode else ""
                    icd9_str = ", ".join(icd9_kode) if icd9_kode else ""

                    # Kalau pola tidak cocok ICD → set ke None atau "-"
                    if not is_icd_code_list(icd10_str):
                        icd10_str = "-"
                    if not is_icd_code_list(icd9_str):
                        icd9_str = "-"

                    hasil_ventilator = cek_ventilator(f["file_path"], ina_cbg_deskripsi)

                    status_klaim = "✅ Valid"
                    hasil_pa_rm = "-"
                    ekg_result, pa_result, operasi_result, kemo_result = {}, {}, {}, {}
                    pa_status, ekg_status, operasi_status, status_kemo = None, None, None, None
                    indikasi_rawat_inap = False
                    pemeriksaan_labels = {
                        "cek_pa": "Pemeriksaan PA",
                        "cek_ekg": "Pemeriksaan EKG",
                        "cek_operasi": "Pemeriksaan Operasi",
                        "cek_kemo": "Pemeriksaan Kemoterapi",
                        "cek_ventilator": "Pemeriksaan Ventilator"
                    }

                    if not kode_ina_cbg:
                        status_klaim = "❌ Belum Valid"
                    else:
                        hasil_pa_rm = cek_apakah_pa(
                            st.session_state.session, patient_id, tgl_masuk, tgl_keluar
                        )
                        actions = resolve_checks(kode_ina_cbg, rule_mapping, fallback_mapping, ina_cbg_deskripsi)
                        required_actions = get_required_actions(kode_ina_cbg, ina_cbg_deskripsi)
                        # === FILTER: hapus cek_ekg kalau diagnosa utama tidak memenuhi kriteria ===
                        filtered_required_actions = []
                        for act in required_actions:
                            if act == "cek_ekg" and not perlu_cek_ekg(diagnosa_utama):
                                continue  # Skip EKG kalau tidak diperlukan
                            filtered_required_actions.append(act)
                        required_actions = filtered_required_actions

                        pemeriksaan_wajib_list = [pemeriksaan_labels.get(act, act) for act in required_actions]

                        # === LOOP CEK BERDASARKAN ACTIONS ===
                        for act in actions:
                            if isinstance(act, dict) and act.get("action") == "cek_pa":
                                mode = act.get("mode", "carcinoma")
                                pa_result.update(cek_pa(f["file_path"], mode=mode))
                                pa_status = status_pa_from_result(pa_result)
                            elif act == "cek_ekg" or (isinstance(act, dict) and act.get("action") == "cek_ekg"):
                                ekg_result.update(cek_ekg(f["file_path"]))
                                ekg_status = status_ekg_from_result(ekg_result)
                            elif act == "cek_operasi" or (isinstance(act, dict) and act.get("action") == "cek_operasi"):
                                operasi_result.update(cek_laporan_operasi(f["file_path"]))
                                operasi_status = status_laporan_operasi_from_result(operasi_result)
                            elif act == "cek_kemo" or (isinstance(act, dict) and act.get("action") == "cek_kemo"):
                                # Jalankan cek_kemo
                                found_docs, _, indikasi_rawat_inap = cek_kemo(f["file_path"])
                                kemo_result.update(found_docs)
                                status_kemo = status_kemoterapi_from_result(kemo_result)

                        # Tentukan status klaim
                        is_valid = True
                        for wajib in required_actions:
                            status = None
                            if wajib == "cek_pa":
                                status = pa_status
                            elif wajib == "cek_ekg":
                                status = ekg_status
                            elif wajib == "cek_operasi":
                                status = operasi_status
                            elif wajib == "cek_kemo":
                                status = status_kemo
                            if status != "✅ Valid":
                                is_valid = False
                        if "cek_kemo" in required_actions and not indikasi_rawat_inap:
                            if not indikasi_rawat_inap:
                                print("[INFO] Kemoterapi tidak terindikasi rawat inap")
                                # is_valid = False
                        # Override logika readmisi
                        readmisi_info = f.get("readmisi_info", {})
                        if readmisi_info.get("uploaded") is False:
                            # SEP lama belum diupload → klaim belum valid
                            is_valid = False
                        elif readmisi_info.get("uploaded") and readmisi_info.get("valid") is True:
                            # SEP lama sudah diupload dan memang readmisi → klaim tetap belum valid
                            is_valid = False
                        # Kalau SEP lama sudah diupload tapi ternyata bukan readmisi, is_valid tetap sesuai pemeriksaan lengkap

                        status_klaim = "✅ Terindikasi Valid" if is_valid else "❌ Belum Valid"

                    # Simpan hasil per-file
                    result_item = {
                        "No SEP": f["nama_file"],
                        "Kode INA-CBG": kode_ina_cbg or "-",
                        "Diagnosa Masuk": diagnosa_masuk or "-",
                        "Diagnosa Keluar": diagnosa_keluar or "-",
                        "Diagnosa Utama": diagnosa_utama or "-",
                        "Diagnosa Sekunder": "; ".join(
                            [
                                str(ds.get("Kode", "-") + " : " + ds.get("Deskripsi", "-"))
                                if isinstance(ds, dict)
                                else str(ds)
                                for ds in diagnosa_sekunder
                                if ds
                            ]
                        ),
                        "Prosedur": "; ".join(prosedur) if prosedur else "-",
                        "ICD-10 pada Resume": clean_icd_list(", ".join(icd10_kode)) if icd10_kode else "-",
                        "ICD-9 pada Resume": clean_icd_list(", ".join(icd9_kode)) if icd9_kode else "-",
                        "Pemeriksaan Wajib": ", ".join(pemeriksaan_wajib_list) if pemeriksaan_wajib_list else "Tidak ada",
                        "Hasil Cek Ventilator": json.dumps(hasil_ventilator, ensure_ascii=False),
                        "Hasil Cek EKG": json.dumps(ekg_result, ensure_ascii=False),
                        "Hasil PA di SIM-RS": json.dumps(hasil_pa_rm, ensure_ascii=False),
                        "Hasil Cek PA di Rekam Medis": json.dumps(pa_result, ensure_ascii=False),
                        "Hasil Cek Operasi": json.dumps(operasi_result, ensure_ascii=False),
                        "Hasil Cek Kemoterapi": json.dumps(kemo_result, ensure_ascii=False),
                        "Status Readmisi": "Readmisi" if f.get('readmisi_info', {}).get('valid', False) else "Tidak Readmisi"
                        
                    }

                    # Flag indikasi rawat inap hanya jika cek_kemo ada di pemeriksaan wajib
                    if "cek_kemo" in required_actions:
                        result_item["Terindikasi Rawat Inap Kemoterapi"] = "Ya" if indikasi_rawat_inap else "Tidak"

                    # Status klaim di paling akhir
                    result_item["Status Klaim"] = status_klaim

                    results.append(result_item)

                    progress_bar.progress(idx / total_files)

            # Hapus semua file sementara
            for fpath in st.session_state.tmp_files:
                try:
                    os.remove(fpath)
                except Exception as e:
                    print(f"[WARNING] Gagal menghapus file sementara: {e}")

            df = pd.DataFrame(results)
            st.subheader("📄 Hasil Analisis Klaim")
            st.dataframe(df)

            output = BytesIO()
            with pd.ExcelWriter(output, engine='openpyxl') as writer:
                df.to_excel(writer, index=False)
            output.seek(0)

            st.download_button(
                label="📥 Unduh Hasil ke Excel",
                data=output,
                file_name="hasil_klaim_bpjs_simplified.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            )
