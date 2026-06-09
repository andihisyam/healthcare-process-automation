
import re

def cek_nama_ina_cbg(deskripsi):
    """
    Mengecek apakah deskripsi INA-CBG mengandung indikasi tumor/kanker.
    Return True jika perlu cek_pa, False jika tidak.
    """
    if not deskripsi:
        return False

    # Normalisasi teks
    desc_lower = deskripsi.lower()

    # Daftar kata kunci yang memicu cek PA
    keywords = [
        "tumor", "neoplasma", "karsinoma", "carcinoma", "kanker", "neoplasm"
    ]

    return any(re.search(rf"\b{k}\b", desc_lower) for k in keywords)
