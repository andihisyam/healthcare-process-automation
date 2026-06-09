import pdfplumber
import pytesseract
from pdf2image import convert_from_path
import cv2
import numpy as np

def deskew_image(image):
    """Memperbaiki kemiringan (deskew) gambar sebelum OCR."""
    gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)
    gray = cv2.bitwise_not(gray)

    coords = np.column_stack(np.where(gray > 0))
    if len(coords) == 0:
        return image  # Tidak ada teks terdeteksi

    angle = cv2.minAreaRect(coords)[-1]
    if angle < -45:
        angle = -(90 + angle)
    else:
        angle = -angle

    (h, w) = image.shape[:2]
    center = (w // 2, h // 2)
    M = cv2.getRotationMatrix2D(center, angle, 1.0)
    rotated = cv2.warpAffine(image, M, (w, h),
                            flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)

    print(f"[DEBUG] Sudut koreksi: {angle:.3f} derajat")
    return rotated

def cek_pa(file_path, mode="carcinoma"):
    cek_pa_result = {
        "Catatan": ""
    }

    keyword = "carcinoma" if mode == "carcinoma" else "malignan"
    negative_phrases = [
        f"non {keyword}", f"bukan {keyword}", f"tanpa {keyword}",
        f"tidak ditemukan {keyword}", f"tidak ada {keyword}", f"tidak dijumpai {keyword}"
    ]

    all_text = ""
    pages_with_no_text = []

    # ====== PDFPLUMBER CHECK ======
    try:
        with pdfplumber.open(file_path) as pdf:
            print(f"[DEBUG] Membuka PDF dengan pdfplumber, total halaman: {len(pdf.pages)}")
            for i, page in enumerate(pdf.pages):
                text = page.extract_text() or ""
                if text.strip():
                    all_text += "\n" + text
                else:
                    pages_with_no_text.append(i + 1)

            print(f"[DEBUG] Halaman tanpa teks (pdfplumber): {pages_with_no_text}")
            print(f"[DEBUG] Preview teks pdfplumber (200 char): {all_text[:200].replace(chr(10), ' ')}")

        all_text_lower = all_text.lower()
        ada_indikasi_pa = (
            "patologi anatomi" in all_text_lower or
            "laporan pa" in all_text_lower or
            "hasil pa" in all_text_lower or
            "hasil laboratorium (pa)" in all_text_lower
        )
        print(f"[DEBUG] Ada indikasi laporan PA di pdfplumber? {ada_indikasi_pa}")

        if ada_indikasi_pa:
            if keyword in all_text_lower:
                print(f"[DEBUG] Keyword '{keyword}' ditemukan di teks pdfplumber")
                if any(neg in all_text_lower for neg in negative_phrases):
                    cek_pa_result["Catatan"] = f"{keyword.capitalize()} disebut tetapi bermakna hasil negatif"
                else:
                    cek_pa_result["Catatan"] = f"{keyword.capitalize()} ditemukan pada laporan PA"
                
                return cek_pa_result
            else:
                print(f"[DEBUG] Keyword '{keyword}' TIDAK ditemukan di teks pdfplumber, lanjut ke OCR")
        else:
            print("[DEBUG] Tidak ada indikasi laporan PA di teks Rekam Medis, lanjut ke OCR")

    except Exception as e:
        cek_pa_result["Catatan"] = f"Gagal membaca Rekam Medis: {str(e)}"
        print(f"[ERROR] {cek_pa_result['Catatan']}")

    # ====== OCR CHECK ======
    if pages_with_no_text:
        try:
            print("[DEBUG] Memulai proses OCR...")
            ocr_text = ""
            pages_with_keyword = []
            for page_num in pages_with_no_text:
                print(f"[DEBUG] Melakukan OCR pada halaman {page_num}...")
                image = convert_from_path(file_path, dpi=500, first_page=page_num, last_page=page_num)[0]

                image_cv = np.array(image)
                image_cv = deskew_image(image_cv)

                gray = cv2.cvtColor(image_cv, cv2.COLOR_RGB2GRAY)
                enhanced = cv2.adaptiveThreshold(
                    gray, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY, 15, 10
                )

                page_text = pytesseract.image_to_string(enhanced, config="--oem 3 --psm 6")
                print(f"[DEBUG] Hasil OCR halaman {page_num} (preview): {page_text[:100].replace(chr(10), ' ')}...")

                ocr_text += "\n" + page_text
                if keyword in page_text.lower():
                    pages_with_keyword.append(page_num)

            if pages_with_keyword:
                print(f"[DEBUG] Keyword '{keyword}' ditemukan di halaman OCR: {pages_with_keyword}")
                if any(neg in ocr_text.lower() for neg in negative_phrases):
                    
                    cek_pa_result["Catatan"] = f"{keyword.capitalize()} disebut tetapi bermakna hasil negatif"
                else:
                    
                    cek_pa_result["Catatan"] = f"{keyword.capitalize()} ditemukan pada dokumen PA"
                    
            else:
                cek_pa_result["Catatan"] = f"Tidak ditemukan {keyword} pada Rekam Medis. Tolong cek manual dokumen."
                print(f"[DEBUG] Keyword '{keyword}' TIDAK ditemukan di hasil OCR")
        except Exception as e:
            cek_pa_result["Catatan"] = f"Gagal OCR: {str(e)}"
            
            print(f"[ERROR] {cek_pa_result['Catatan']}")
    else:
        cek_pa_result["Catatan"] = "Tidak ada dokumen PA ditemukan di Rekam Medis. Tolong cek manual dokumen."
        

    return cek_pa_result
