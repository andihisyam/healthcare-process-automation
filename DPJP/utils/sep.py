import tempfile
import re
import pdfplumber
import pandas as pd
import streamlit as st

def extract_from_pdf(uploaded_file):
    """
    Mengekstrak No. SEP, nilai disetujui dari file PDF BPJS, 
    serta mengambil Total Bea.Diajukan dan Total Bea.Disetujui.
    """
    hasil = []
    semua_teks = ""

    # Simpan uploaded_file ke file sementara
    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp_file:
        tmp_file.write(uploaded_file.read())
        temp_pdf_path = tmp_file.name

    with pdfplumber.open(temp_pdf_path) as pdf:
        total_pages = len(pdf.pages)
        progress_bar = st.progress(0)
        status_text = st.empty()

        for i, page in enumerate(pdf.pages):
            status_text.text(f"Memproses halaman {i+1} dari {total_pages}...")
            text = page.extract_text()

            if text:
                semua_teks += text + "\n"  # Kumpulkan semua teks dari tiap halaman

                lines = text.split('\n')
                for line in lines:
                    sep_match = re.search(r'0108R\d{7,}V\d{6,}', line)
                    if sep_match:
                        no_sep = sep_match.group(0)

                        angka_match = re.findall(r'\d{1,3}(?:,\d{3})+', line)
                        if angka_match:
                            disetujui = angka_match[-1]
                            disetujui_int = int(disetujui.replace(',', ''))
                            hasil.append([no_sep, disetujui_int])

            progress_bar.progress((i + 1) / total_pages)

        status_text.text("📄 Ekstraksi selesai.")
        progress_bar.empty()

    # Cari Total Bea.Diajukan dan Total Bea.Disetujui
    diajukan_match = re.search(r'Total Bea\.Diajukan:\s*([\d,]+)', semua_teks)
    disetujui_match = re.search(r'Total Bea\.Disetujui:\s*([\d,]+)', semua_teks)

    total_diajukan = int(diajukan_match.group(1).replace(',', '')) if diajukan_match else None
    total_disetujui = int(disetujui_match.group(1).replace(',', '')) if disetujui_match else None

    df = pd.DataFrame(hasil, columns=["No. SEP", "Disetujui"])
    
    return df, total_diajukan, total_disetujui
