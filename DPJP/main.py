import streamlit as st
import pandas as pd
import io
import requests

from utils.sep import extract_from_pdf
from utils.rm import extract_from_excel
from utils.cppt import ambil_cppt, ambil_cppt_rajal
from utils.operasi import proses_file_operasi, cari_anestesi_sederhana


LOGIN_URL = "http://xxxxxx"
MAIN_PAGE_URL = "http://xxxxx"

def login_to_system(username: str, password: str):
    session = requests.Session()
    try:
        payload = {'username': username, 'pass': password}
        resp = session.post(LOGIN_URL, data=payload, allow_redirects=False)

        if resp.status_code == 200 and resp.text.strip() == "1":
            session.get(MAIN_PAGE_URL)
            return session
        else:
            return None
    except Exception as e:
        st.error(f"⚠️ Error saat login: {e}")
        return None


st.set_page_config(page_title="Analisis DPJP dari Data SEP & CPPT", layout="wide")
st.title("Penentuan DPJP dari Data SEP BPJS dan Pasien RS")

# --- CSS untuk styling guide box ---
st.markdown("""
<style>
.guide-box {
    background-color: #f0f9ff;
    padding: 20px 25px;
    border-radius: 12px;
    font-size: 16px;
    line-height: 1.6;
    color: #1e293b;
    box-shadow: 0 3px 8px rgba(0,0,0,0.1);
    margin-bottom: 20px;
    transition: transform 0.2s ease, box-shadow 0.2s ease;
}
.guide-box h4 {
    margin-top: 0;
    margin-bottom: 10px;
    font-size: 18px;
    font-weight: 600;
    color: #0369a1;
}
.guide-subtitle {
    margin-top: 8px;
    margin-bottom: 6px;
    font-size: 15px;
    font-weight: 500;
    color: #0f766e;
}
</style>
""", unsafe_allow_html=True)

# --- Step 1 ---
st.markdown("""
<div class="guide-box">
    <h4>1️⃣ Login ke Sistem SIM RS</h4>
    <div class="guide-subtitle">🔐 Masukkan kredensial</div>
    Masukkan <b>username</b> dan <b>password</b> pada form login. Klik tombol <b>Login</b>.
    <ul>
        <li>Jika login berhasil, notifikasi “Login berhasil! Silakan lanjutkan.” akan muncul.</li>
        <li>Jika login gagal, periksa kembali username dan password.</li>
    </ul>
</div>
""", unsafe_allow_html=True)

# --- Step 2 ---
st.markdown("""
<div class="guide-box">
    <h4>2️⃣ Pilih Jenis Pelayanan</h4>
    Pilih salah satu: <b>Rawat Inap (Ranap)</b> atau <b>Rawat Jalan (Rajal)</b>.
</div>
""", unsafe_allow_html=True)

# --- Step 3 ---
st.markdown("""
<div class="guide-box">
    <h4>3️⃣ Unggah File Excel Daftar Pasien RS</h4>
    Gunakan tombol <b>Upload</b> untuk mengunggah file Excel daftar pasien. 
    Sistem akan mengekstrak data pasien dan menampilkan tabel preview.
</div>
""", unsafe_allow_html=True)

# --- Step 4 ---
st.markdown("""
<div class="guide-box">
    <h4>4️⃣ Unggah PDF Umpan Balik SEP (Opsional)</h4>
    Unggah file PDF SEP jika tersedia. Pastikan file daftar pasien telah diunggah sebelumnya.
    Sistem akan mengekstrak data klaim dan menyiapkan kolom <b>Disetujui Setelah Potongan</b>.
</div>
""", unsafe_allow_html=True)

# --- Step 5 ---
st.markdown("""
<div class="guide-box">
    <h4>5️⃣ Klik Tombol “Lanjutkan”</h4>
    - Sistem menampilkan periode perawatan pasien.  
    - Jika SEP tersedia, masukkan <b>Total Audit Bulan Ini</b> dan klik <b>Hitung Potongan</b>.
</div>
""", unsafe_allow_html=True)

# --- Step 6 ---
st.markdown("""
<div class="guide-box">
    <h4>6️⃣ Unggah Dokumen Operasi (Excel)</h4>
    Unggah semua file laporan operasi. Sistem akan memproses data operasi dan menampilkan jumlah data yang berhasil diproses.
</div>
""", unsafe_allow_html=True)

# --- Step 7 ---
st.markdown("""
<div class="guide-box">
    <h4>7️⃣ Proses CPPT dan Identifikasi DPJP</h4>
    Klik tombol <b>Proses CPPT dan Identifikasi DPJP</b>. Sistem akan:
    <ul>
        <li>Memproses data pasien sesuai jenis pelayanan.</li>
        <li>Memisahkan CPPT Valid dan Pending.</li>
        <li>Memperluas multirow DPJP tambahan.</li>
        <li>Mencocokkan DPJP anestesi dari data operasi jika tersedia.</li>
    </ul>
</div>
""", unsafe_allow_html=True)

# --- Step 8 ---
st.markdown("""
<div class="guide-box">
    <h4>8️⃣ Verifikasi dan Unduh Hasil</h4>
    Tinjau tabel hasil CPPT, lalu klik <b>Unduh Hasil sebagai Excel</b>.
    File Excel akan berisi sheet:
    <ul>
        <li>Hasil CPPT</li>
        <li>Hasil CPPT Valid (jika tersedia)</li>
        <li>Hasil CPPT Pending (jika tersedia)</li>
        <li>Data Valid & Data Pending (jika tersedia)</li>
    </ul>
</div>
""", unsafe_allow_html=True)
# --- Form Login ---
if "logged_in" not in st.session_state:
    st.session_state.logged_in = False
    st.session_state.session_obj = None

if not st.session_state.logged_in:
    st.subheader("🔐 Login ke Sistem SIM RS")
    username = st.text_input("Username")
    password = st.text_input("Password", type="password")
    if st.button("Login"):
        sess = login_to_system(username, password)
        if sess:
            st.session_state.logged_in = True
            st.session_state.session_obj = sess
            st.success("✅ Login berhasil! Silakan lanjutkan.")
            st.rerun()
        else:
            st.error("❌ Login gagal. Periksa username/password Anda.")
    st.stop()  # Hentikan eksekusi kalau belum login

# --- 1️⃣ Pilih jenis pelayanan ---
jenis_pelayanan = st.selectbox(
    "🏥 Pilih Jenis Pelayanan:",
    ["Rawat Inap (Ranap)", "Rawat Jalan (Rajal)"]
)

# --- 2️⃣ Upload Excel Daftar Pasien ---
excel_file = st.file_uploader("📊 Unggah File Excel Daftar Pasien RS", type=["xlsx"])
if excel_file:
    rm_df = extract_from_excel(excel_file)
    st.session_state['rm_df'] = rm_df
    st.success("✅ Data Pasien berhasil diekstrak.")
    st.dataframe(rm_df)

# --- 3️⃣ Upload SEP (Opsional) ---
sep_file = st.file_uploader("📄 Unggah PDF Umpan Balik SEP dari BPJS (Opsional)", type=["pdf"])
if sep_file and 'rm_df' in st.session_state:
    sep_df, total_diajukan, total_disetujui = extract_from_pdf(sep_file)
    sep_df["Disetujui Setelah Potongan"] = sep_df["Disetujui"]

    # Merge Excel + SEP
    merged_df = st.session_state['rm_df'].merge(sep_df, on="No. SEP", how="left")
    merged_df["Ada_SEP"] = merged_df["No. SEP"].notna()
    st.session_state['all_patients'] = merged_df
    st.session_state['total_disetujui'] = total_disetujui

    st.success("✅ Data SEP berhasil digabung dengan daftar pasien.")
    st.dataframe(merged_df)

# Jika SEP tidak diunggah, pakai Excel murni
if 'rm_df' in st.session_state and 'all_patients' not in st.session_state:
    df = st.session_state['rm_df'].copy()
    df["Ada_SEP"] = False
    st.session_state['all_patients'] = df

# --- ✅ Cek apakah SEP diupload atau tidak ---
sep_diupload = False
if 'all_patients' in st.session_state:
    if 'Ada_SEP' in st.session_state['all_patients'].columns:
        sep_diupload = st.session_state['all_patients']['Ada_SEP'].any()


# --- 4️⃣ Tombol Lanjutkan ---
if st.button("➡️ Lanjutkan"):
    st.session_state['lanjutkan_ditekan'] = True
    if 'rm_df' not in st.session_state:
        st.error("❌ Harap unggah file pasien terlebih dahulu!")
        st.session_state['lanjutkan_ditekan'] = False
    else:
        rm_df = st.session_state['rm_df']
        if not rm_df["Tgl Masuk"].isna().all():
            bulan_awal = rm_df["Tgl Masuk"].min().strftime("%B %Y")
            bulan_akhir = rm_df["Tgl Masuk"].max().strftime("%B %Y")
            st.session_state['info_periode_operasi'] = (
                f"📅 Pasien dirawat dari **{bulan_awal}** sampai **{bulan_akhir}**. Harap unggah dokumen operasi."
            )

# --- 5️⃣ Input Audit & Hitung Potongan (hanya pasien dengan SEP) ---
if st.session_state.get('lanjutkan_ditekan', False) and st.session_state['all_patients']['Ada_SEP'].any():
    st.subheader("💰 Perhitungan Audit & Potongan")
    audit = st.number_input("Masukkan Total Audit Bulan Ini (Rp)", min_value=0, value=0, step=100000)

    if st.button("Hitung Potongan"):
        df = st.session_state['all_patients']

        # Hanya pasien dengan SEP kena potongan
        pasien_sep = df[df["Ada_SEP"]].copy()
        pasien_no_sep = df[~df["Ada_SEP"]].copy()

        total_disetujui = pasien_sep["Disetujui"].sum() if not pasien_sep.empty else 0
        total_pasien_sep = len(pasien_sep)

        potongan_audit_per_pasien = audit / total_pasien_sep if total_pasien_sep else 0
        potongan_tetap = 25000 if total_disetujui - audit >= 1_000_000_000 else 2900
        potongan_tetap_per_pasien = potongan_tetap / total_pasien_sep if total_pasien_sep else 0

        pasien_sep["Potongan Audit Per Pasien"] = potongan_audit_per_pasien
        pasien_sep["Potongan Admin Bank Per Pasien"] = potongan_tetap_per_pasien
        pasien_sep["Total Potongan Per Pasien"] = potongan_audit_per_pasien + potongan_tetap_per_pasien
        pasien_sep["Disetujui Setelah Potongan"] = pasien_sep["Disetujui"] - pasien_sep["Total Potongan Per Pasien"]

        # Gabungkan kembali
        df_final = pd.concat([pasien_sep, pasien_no_sep], ignore_index=True)
        st.session_state['all_patients'] = df_final
        st.session_state['potongan_selesai'] = True

        st.markdown("### 🔹 10 Pasien Teratas Setelah Audit")
        st.dataframe(df_final[['Nama', 'Disetujui', 'Disetujui Setelah Potongan', 'Ada_SEP']].head(10))
        st.success("✅ Potongan berhasil dihitung (hanya pasien dengan SEP).")

# --- 6️⃣ Upload Dokumen Operasi (Opsional) ---
if st.session_state.get('lanjutkan_ditekan', False):
    # Muncul selalu, tapi jika SEP ada, muncul setelah potongan selesai
    potongan_selesai = st.session_state.get('potongan_selesai', False)
    
    show_operasi_upload = (not sep_diupload) or (sep_diupload and potongan_selesai)
    
    if show_operasi_upload:
        st.info(st.session_state.get('info_periode_operasi', ''))
        uploaded_operasi_files = st.file_uploader(
            "Unggah file laporan operasi (Excel) (Opsional)",
            type=["xlsx"],
            accept_multiple_files=True,
            key="operasi_file"
        )

        if uploaded_operasi_files:
            all_operasi_records = []
            for file in uploaded_operasi_files:
                operasi_records = proses_file_operasi(file)
                all_operasi_records.extend(operasi_records.to_dict(orient='records'))

            if all_operasi_records:
                df_operasi = pd.DataFrame(all_operasi_records)
                st.session_state['df_operasi'] = df_operasi
                st.session_state['operasi_selesai'] = True
                st.success(f"✅ Berhasil memproses total {len(df_operasi)} data operasi.")
                st.markdown("### 🔹 Preview Data Operasi")
                st.dataframe(df_operasi.head(10))
            else:
                st.warning("⚠️ Tidak ada data operasi yang berhasil diproses.")

# --- 7️⃣ Tombol Proses CPPT ---
# Muncul jika: SEP tidak diupload, atau SEP diupload dan potongan selesai
potongan_ok = st.session_state.get('potongan_selesai', False)
show_cppt_button = (not sep_diupload) or (sep_diupload and potongan_ok)

if st.session_state.get('lanjutkan_ditekan', False) and show_cppt_button:
    if st.button("🔍 Proses CPPT dan Identifikasi DPJP"):
        sess = st.session_state.get("session_obj")
        if sess is None:
            st.error("❌ Sesi login tidak ditemukan. Silakan login ulang.")
            st.stop()

        st.info("Memulai proses CPPT... Mohon tunggu.")
        all_claims = st.session_state['all_patients']
        hasil_cppt = []
        progress_bar = st.progress(0)
        status_text = st.empty()
        total = len(all_claims)

        for idx, row in all_claims.iterrows():
            status_text.text(f"🔍 Memproses {idx+1}/{total} - {row.get('Nama', 'Data Pending')}")
            fungsi_cppt = ambil_cppt if "ranap" in jenis_pelayanan.lower() else ambil_cppt_rajal
            try:
                result = fungsi_cppt(
                    session=sess,
                    patient_id=str(row.get("No. RM", "")),
                    patient_name=row.get("Nama", "Data Pending"),
                    tgl_masuk=row.get("Tgl Masuk"),
                    tgl_keluar=row.get("Tgl Pulang"),
                    biaya_disetujui=row.get("Disetujui Setelah Potongan", row.get("Disetujui", 0)),
                    no_sep=row.get("No. SEP", ""),
                    jenis_pelayanan="rajal" if "rajal" in jenis_pelayanan.lower() else "ranap"
                )
                hasil_cppt.append(result)
            except Exception as e:
                print(f"⚠️ Error pada index {idx+1}, pasien {row.get('Nama', '')}: {e}")
                continue
            progress_bar.progress((idx + 1) / total)

        progress_bar.empty()
        status_text.text("✅ Semua data selesai diproses.")
        st.session_state['hasil_cppt'] = pd.DataFrame(hasil_cppt)
        st.dataframe(st.session_state['hasil_cppt']) 
        hasil_df = pd.DataFrame(hasil_cppt)

        # Pisahkan valid & pending
        if 'Verifikasi BPJS' in hasil_df.columns:
            hasil_cppt_valid_raw = hasil_df[hasil_df['Verifikasi BPJS'] == True]
            hasil_cppt_pending_raw = hasil_df[hasil_df['Verifikasi BPJS'] == False]
        else:
            hasil_cppt_valid_raw = hasil_df.copy()
            hasil_cppt_pending_raw = pd.DataFrame(columns=hasil_df.columns)

        # Expand multirow
        def expand_multirow(df):
            multi_value_columns = ["DPJP 2", "DPJP 4", "DPJP Lab PK", "DPJP Lab PA", "DPJP Radiologi"]
            expanded_rows = []

            for _, row in df.iterrows():
                expansion_needed = {
                    col: row[col] if isinstance(row[col], list) else ([row[col]] if row[col] != "-" else ["-"])
                    for col in multi_value_columns
                }
                max_len = max([len(v) for v in expansion_needed.values()] + [1])
                for i in range(max_len):
                    new_row = {
                        col: (expansion_needed[col][i] if i < len(expansion_needed[col]) else "")
                        if col in expansion_needed else (row[col] if i == 0 else "")
                        for col in df.columns
                    }
                    new_row["Is Main Row"] = (i == 0)
                    expanded_rows.append(new_row)

            return pd.DataFrame(expanded_rows)

        hasil_df_expanded = expand_multirow(hasil_df)
        hasil_cppt_valid = expand_multirow(hasil_cppt_valid_raw)
        hasil_cppt_pending = expand_multirow(hasil_cppt_pending_raw)

        # Pencocokan Anestesi
        if 'df_operasi' in st.session_state:
            df_operasi = st.session_state['df_operasi']
            for df in [hasil_df_expanded, hasil_cppt_valid, hasil_cppt_pending]:
                df["DPJP Anestesi"] = df.apply(
                    lambda row: cari_anestesi_sederhana(row["No. RM"], row["Tanggal Operasi"], df_operasi),
                    axis=1
                )
            st.success("✅ Pencocokan Anestesi selesai.")
            st.dataframe(hasil_df_expanded)

        # Export Excel
        try:
            with io.BytesIO() as output:
                with pd.ExcelWriter(output, engine='openpyxl') as writer:
                    if 'sep_df' in st.session_state and 'valid_klaim' in st.session_state:
                        hasil_df_expanded.to_excel(writer, sheet_name="Hasil CPPT", index=False)
                        hasil_cppt_valid.to_excel(writer, sheet_name="Hasil CPPT Valid", index=False)
                        hasil_cppt_pending.to_excel(writer, sheet_name="Hasil CPPT Pending", index=False)
                        st.session_state['valid_klaim'].to_excel(writer, sheet_name="Data Valid", index=False)
                        st.session_state['pending_klaim'].to_excel(writer, sheet_name="Data Pending", index=False)
                    else:
                        hasil_df_expanded.to_excel(writer, sheet_name="Hasil CPPT", index=False)

                data = output.getvalue()

            st.download_button(
                "📥 Unduh Hasil sebagai Excel",
                data=data,
                file_name="hasil_dpjp.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            )
        except Exception as e:
            st.error(f"Gagal menyimpan ke Excel: {e}")
    else:
        st.warning("⚠️ Harap selesaikan proses hitung potongan sebelum memproses CPPT.")
