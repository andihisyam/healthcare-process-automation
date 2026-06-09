import re
import pdfplumber

def cek_laporan_operasi(pdf_path):
    """
    Mengecek laporan operasi menggunakan pdfplumber tanpa OCR.
    Asumsi: laporan operasi selalu berupa teks.
    """
    hasil = {
        "Jumlah Laporan Operasi": 0,
        "Kelengkapan Deskripsi per Laporan": [],
    }

    try:
        laporan_ditemukan = 0

        with pdfplumber.open(pdf_path) as pdf:
            for page_num, page in enumerate(pdf.pages, start=1):
                text = page.extract_text() or ""
                print(f"[DEBUG] Memproses halaman {page_num}, panjang teks: {len(text)} karakter")
                if not text.strip():
                    print("[DEBUG] Halaman kosong, dilewati")
                    continue  # skip halaman kosong

                if "LAPORAN OPERASI" not in text.upper():
                    print("[DEBUG] Tidak ditemukan kata 'LAPORAN OPERASI' di halaman ini")
                    continue

                laporan_ditemukan += 1
                hasil["Jumlah Laporan Operasi"] = laporan_ditemukan
                print(f"[DEBUG] Laporan operasi ditemukan di halaman {page_num}, total laporan: {laporan_ditemukan}")

                text_lower = text.lower()

                # Cek kelengkapan deskripsi
                if "teknik operasi" in text_lower:
                    bagian_teknik = text_lower[text_lower.find("teknik operasi"):]
                    print(f"[DEBUG] Bagian teknik operasi: {bagian_teknik[:100]}...")  # preview 100 karakter
                else:
                    bagian_teknik = text_lower
                    print("[DEBUG] Tidak ditemukan 'teknik operasi', menggunakan seluruh teks")

                ada_mulai = any(k in bagian_teknik for k in ["operasi dimulai", "operasi mulai", "dimulai"])
                ada_selesai = any(k in bagian_teknik for k in ["operasi selesai", "selesai"])

                if ada_mulai and ada_selesai:
                    kelengkapan_status = "LENGKAP"
                elif ada_selesai:
                    kelengkapan_status = "CUKUP (hanya selesai)"
                else:
                    kelengkapan_status = "TIDAK LENGKAP"
                hasil["Kelengkapan Deskripsi per Laporan"].append(kelengkapan_status)
                print(f"[DEBUG] Status kelengkapan laporan: {kelengkapan_status}")

        if laporan_ditemukan == 0:
            hasil["Warning"] = "Tidak ditemukan laporan operasi dalam file ini."
            hasil["Flag Validasi"] = "Tidak ada laporan operasi"
            print("[DEBUG] Tidak ditemukan laporan operasi sama sekali")
        else:
            kelengkapan = hasil["Kelengkapan Deskripsi per Laporan"]
            if all(status in ["LENGKAP", "CUKUP (hanya selesai)"] for status in kelengkapan):
                hasil["Flag Validasi"] = "Valid"
            else:
                hasil["Flag Validasi"] = "Belum Valid"
            print(f"[DEBUG] Flag validasi: {hasil['Flag Validasi']}")

    except Exception as e:
        hasil["Error"] = f"Terjadi kesalahan: {str(e)}"
        print(f"[ERROR] Terjadi exception: {str(e)}")

    return hasil
