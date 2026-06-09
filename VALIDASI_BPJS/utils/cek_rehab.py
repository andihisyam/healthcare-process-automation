import re
import pdfplumber

def cek_poli_rehab(file_path):
    """
    Mengecek apakah Poli Tujuan di Surat Eligibilitas Peserta adalah Rehabilitasi Medik.
    Kalau iya, langsung kasih status dengan tambahan pesan cek dokumen manual.
    """
    poli_tujuan = None
    status = "❌ Tidak Ditemukan"

    with pdfplumber.open(file_path) as pdf:
        for page in pdf.pages:
            text = page.extract_text() or ""
            normalized = text.lower()

            # Pastikan ini dokumen SEP
            if "surat elegabilitas peserta" in normalized:
                match = re.search(r"poli tujuan\s*:\s*(.*)", text, re.IGNORECASE)
                if match:
                    raw_value = match.group(1).strip()
                    # Potong sebelum "DPJP SKDP" kalau ada
                    poli_tujuan = raw_value.split("DPJP SKDP")[0].strip()

                    if poli_tujuan.lower().startswith("rehabilitasi medik"):
                        status = "✅ Poli Tujuan = Rehabilitasi Medik → ⚠️ Cek dokumen rehab manual"
                    else:
                        status = f"❌ Poli Tujuan bukan Rehabilitasi Medik (ditemukan: {poli_tujuan})"
                break

    hasil = {
        "Status": status
    }
    return hasil
