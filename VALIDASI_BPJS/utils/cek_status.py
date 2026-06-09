def status_pa_from_result(cek_pa_result):
    catatan = cek_pa_result.get("Catatan", "").strip().lower()

    if "ditemukan dari teks" in catatan or "ditemukan dari ocr" in catatan:
        return "✅ Valid"
    elif "konteks negatif" in catatan:
        return "❌ Tidak Valid"
    elif "tidak ditemukan" in catatan:
        return "⚠️ Belum Valid"
    else:
        return "❓ Tidak Diketahui"

def status_ekg_from_result(cek_ekg_result):
    """
    Menentukan status klaim dan catatan EKG.
    """
    if cek_ekg_result.get("Ditemukan dokumen EKG ?"):
        return "✅ Valid"
            
    else:
        return "❌ Belum Valid"
            
def status_laporan_operasi_from_result(cek_laporan_result):
    flag = cek_laporan_result.get("Flag Validasi", "").lower()
    
    if flag == "valid":
        return "✅ Valid"
    elif flag == "belum valid":
        return "❌ Belum Valid"
    elif flag == "tidak ada laporan operasi":
        return "⚠️ Tidak Ditemukan Laporan Operasi"
    else:
        return "❓ Status Tidak Diketahui"

def status_kemoterapi_from_result(cek_kemoterapi_result):
    """
    Menentukan status validasi kemoterapi berdasarkan kelengkapan dokumen.
    Parameter:
        cek_kemoterapi_result (dict): Hasil pengecekan kemoterapi
    Return:
        str: '✅ Valid' jika semua dokumen lengkap, '❌ Belum Valid' jika ada yang kurang
    """
    dokumen_wajib = [
        "Pengkajian Kemoterapi Rawat Inap",
        "Bukti Pelayanan Pasien",
        "Protokol Kemoterapi",
        "Monitoring Kemoterapi"
    ]
    
    if all(cek_kemoterapi_result.get(doc) == "Ada" for doc in dokumen_wajib):
        return "✅ Valid"
    else:
        return "❌ Belum Valid"

