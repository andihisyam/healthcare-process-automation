import pdfplumber
import cv2
import numpy as np
from pdf2image import convert_from_path

def cek_ekg(pdf_path):
    """
    Cari halaman gambar di PDF → deteksi pola visual EKG
    """
    cek_ekg_result = { "Ditemukan dokumen EKG ?": False }

    try:
        print(f"[DEBUG] Mulai analisis EKG untuk file: {pdf_path}")

        # 1️⃣ Cari halaman gambar
        pages_to_process = []
        with pdfplumber.open(pdf_path) as pdf:
            for i, page in enumerate(pdf.pages):
                if not page.extract_text():
                    pages_to_process.append(i + 1)
                    print(f"[DEBUG] Halaman {i+1} terdeteksi tanpa teks → dianggap gambar")

        if not pages_to_process:
            print("[DEBUG] Tidak ada halaman gambar ditemukan, proses dihentikan.")
            return cek_ekg_result

        # 2️⃣ Fungsi deteksi visual EKG
        def is_ekg_image(cv2_img):
            gray = cv2.cvtColor(cv2_img, cv2.COLOR_BGR2GRAY)
            blur = cv2.GaussianBlur(gray, (5, 5), 0)
            edges = cv2.Canny(blur, 50, 150)
            lines = cv2.HoughLinesP(edges, 1, np.pi / 180, threshold=100,
                                    minLineLength=100, maxLineGap=10)
            horizontal_lines = 0
            if lines is not None:
                for line in lines:
                    x1, y1, x2, y2 = line[0]
                    if abs(y2 - y1) < 10:
                        horizontal_lines += 1
            print(f"[DEBUG] Jumlah garis horizontal terdeteksi: {horizontal_lines}")
            return horizontal_lines >= 10

        # 3️⃣ Cek setiap halaman gambar
        for page_num in pages_to_process:
            print(f"[DEBUG] Memproses halaman {page_num}...")
            img = convert_from_path(pdf_path, dpi=150, first_page=page_num, last_page=page_num)[0]
            img_cv2 = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)

            if is_ekg_image(img_cv2):
                cek_ekg_result["Ditemukan dokumen EKG ?"] = True
                print(f"[DEBUG] Pola visual EKG terdeteksi di halaman {page_num} → proses dihentikan")
                break
            else:
                print(f"[DEBUG] Halaman {page_num} tidak memiliki pola visual EKG")

        print(f"[DEBUG] Hasil akhir deteksi EKG: {cek_ekg_result}")

    except Exception as e:
        cek_ekg_result["Error"] = f"Gagal memproses PDF: {str(e)}"
        print(f"[ERROR] {cek_ekg_result['Error']}")

    return cek_ekg_result


