import re
import pdfplumber

def cek_hemodialis(file_path, ina_cbg_prosedur):
    """
    Mengecek apakah pasien menjalani Hemodialisis
    berdasarkan Resume Medis, INA-CBG, dan keberadaan dokumen assesment.
    """

    # Normalisasi INA-CBG
    if isinstance(ina_cbg_prosedur, str):
        ina_cbg_list = [ina_cbg_prosedur.lower().strip()]
    else:
        ina_cbg_list = [p.lower().strip() for p in ina_cbg_prosedur]

    resume_tindakan = []
    resume_active = False
    ada_assesment = False

    # === 1. Buka PDF & scanning semua halaman ===
    with pdfplumber.open(file_path) as pdf:
        for page_num, page in enumerate(pdf.pages, start=1):
            text = page.extract_text() or ""
            normalized_text = text.lower()

            # Cek kalau ada dokumen assesment keperawatan pasien HD
            if "assesment keperawatan pasien hemodialisis" in normalized_text:
                ada_assesment = True

            # Mulai parsing saat ditemukan header Resume Medis
            if "resume medis" in normalized_text:
                resume_active = True

            if resume_active:
                lines = text.split('\n')
                for line in lines:
                    # Ambil baris Terapi / Tindakan
                    match_tindakan = re.search(r"terapi\s*/\s*tindakan\s*:\s*(.*)", line, re.IGNORECASE)
                    if match_tindakan:
                        tindakan_items = match_tindakan.group(1).split(",")
                        for item in tindakan_items:
                            resume_tindakan.append(item.strip())

                # Stop parsing kalau ketemu akhir Resume Medis
                if "assesment keperawatan pasien hemodialisis" in normalized_text:
                    resume_active = False

    # === 2. Normalisasi tindakan resume ===
    resume_tindakan_norm = [t.lower() for t in resume_tindakan if t.strip()]
    keywords_resume = ["hemodialisis", "dialisis", "hd", "rrt"]

    ada_resume = any(any(kw in t for kw in keywords_resume) for t in resume_tindakan_norm)
    ada_inacbg = any("hemodialysis" in p or "dialisis" in p or "39.95" in p for p in ina_cbg_list)

    # === 3. Tentukan status & alasan ===
    if ada_resume and ada_inacbg and ada_assesment:
        status = "✅ Valid"
        alasan = "Resume Medis & INA-CBG sesuai, dan dokumen Assesment Keperawatan Hemodialisis ada"
    else:
        status = "❌ Belum Valid"
        alasan = []
        if not ada_resume:
            alasan.append("Resume Medis tidak mencantumkan Hemodialisis")
        if not ada_inacbg:
            alasan.append("INA-CBG tidak memuat prosedur Hemodialisis")
        if not ada_assesment:
            alasan.append("Dokumen Assesment Keperawatan Hemodialisis tidak ditemukan")
        alasan = " | ".join(alasan)

    hasil = {
        "Status": status,
        "Hasil": alasan,
        "Ada_Assessment": ada_assesment
    }

    return hasil


def cek_hemodialis_user(file_path, ina_cbg_prosedur):
    hasil = cek_hemodialis(file_path, ina_cbg_prosedur)
    pesan_user = f"{hasil['Status']} - {hasil['Hasil']}"
    return hasil, pesan_user
