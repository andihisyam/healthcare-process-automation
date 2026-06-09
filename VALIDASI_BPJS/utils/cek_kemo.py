import pdfplumber
import re

def cek_kemo(file_path, diagnosa_utama=None, diagnosa_sekunder=None):
    """
    Mengecek kelengkapan dokumen kemoterapi & indikasi rawat inap BPJS.
    Return:
        - hasil (dict) -> kelengkapan + indikasi
        - status_kemo (str) -> '✅ Valid' / '❌ Belum Valid' (hanya dari dokumen)
        - terindikasi_rawat_inap (bool) -> True jika indikasi BPJS terpenuhi
    """

    # === 1. Keyword dokumen wajib kemoterapi ===
    keyword_sets = {
        "Pengkajian Kemoterapi Rawat Inap": ["pengkajian", "kemoterapi", "rawat", "inap"],
        "Bukti Pelayanan Pasien": ["bukti", "pelayanan", "pasien"],
        "Protokol Kemoterapi": ["protokol", "kemoterapi"],
        "Monitoring Kemoterapi": ["monitoring", "kemoterapi"]
    }
    found_docs_bool = {name: False for name in keyword_sets}

    # === 2. Cek PDF ===
    with pdfplumber.open(file_path) as pdf:
        for page in pdf.pages:
            text = page.extract_text() or ""
            normalized_text = re.sub(r"\s+", " ", text.lower())

            for doc_name, keywords in keyword_sets.items():
                if all(kw in normalized_text for kw in keywords):
                    found_docs_bool[doc_name] = True

    found_docs_str = {k: ("Ada" if v else "Tidak Ada") for k, v in found_docs_bool.items()}

    # === 3. Cek indikasi rawat inap BPJS ===
    indikasi_icd10 = {
        "D70", "D70.0", "D70.1", "D70.8", "D70.9",
        "T45.1",
        "C77", "C78", "C79"
    }
    all_icd_codes = []
    if diagnosa_utama:
        all_icd_codes.append(diagnosa_utama.split()[0])
    if diagnosa_sekunder:
        for diag in diagnosa_sekunder:
            all_icd_codes.append(diag.split()[0])

    terindikasi = any(
        code.split('.')[0] in indikasi_icd10 or code in indikasi_icd10
        for code in all_icd_codes
    )

    alasan_bpjs = (
        f"Kode indikasi ditemukan: {', '.join(set(all_icd_codes) & indikasi_icd10)}"
        if terindikasi else
        "Tidak ada kode indikasi rawat inap sesuai aturan BPJS"
    )

    # === 4. Status kemo (dokumen saja) ===
    dokumen_lengkap = all(found_docs_bool.values())
    status_kemo = "✅ Valid" if dokumen_lengkap else "❌ Belum Valid"

    # === 5. Gabungkan hasil ===
    hasil = {
        **found_docs_str,
        "Indikasi_BPJS": "Ya" if terindikasi else "Tidak",
        "Alasan_BPJS": alasan_bpjs
    }

    return hasil, status_kemo, terindikasi
