import re
import pdfplumber

def extract_ina_cbg_diagnosis(pdf_path):
    hasil = {
        "INA_CBG": None,
        "INA_CBG_Deskripsi": None,
        "Diagnosa_Utama": None,
        "Diagnosa_Sekunder": [],
        "Prosedur": [],
        "Diagnosa_Masuk": None,
        "Diagnosa_Keluar": None,
        "ICD10_Kode": [],
        "ICD9_Kode": [],
        "Patient_ID": None,
        "Tanggal_Masuk": None,
        "Tanggal_Keluar": None
    }

    try:
        print("📥 Membuka file PDF...")
        with pdfplumber.open(pdf_path) as pdf:
            pages_to_check = [0, len(pdf.pages) - 1]
            print(f"🔍 Mengecek halaman awal dan akhir: {pages_to_check}")

            for page_num in pages_to_check:
                text = pdf.pages[page_num].extract_text() or ""
                lines = text.split("\n")

                # INA-CBG, Patient ID, Tanggal Masuk/Keluar
                for line in lines:
                    match_cbg = re.search(r"INA[\s\-]?CBG\s*:\s*([A-Z0-9\-]+)\s*(.*)", line, re.IGNORECASE)
                    if match_cbg and not hasil["INA_CBG"]:
                        hasil["INA_CBG"] = match_cbg.group(1).strip()
                        deskripsi = match_cbg.group(2).strip()
                        deskripsi = re.sub(r"Rp.*", "", deskripsi, flags=re.IGNORECASE).strip()
                        hasil["INA_CBG_Deskripsi"] = deskripsi
                        print(f"✅ Ditemukan INA-CBG: {hasil['INA_CBG']} - {hasil['INA_CBG_Deskripsi']}")

                    match_rm = re.search(r"Nomor Rekam Medis\s*:\s*([0-9]+)", line, re.IGNORECASE)
                    if match_rm and not hasil["Patient_ID"]:
                        hasil["Patient_ID"] = match_rm.group(1).strip()

                    match_tgl_masuk = re.search(r"Tanggal Masuk\s*:\s*(\d{2}/\d{2}/\d{4})", line, re.IGNORECASE)
                    if match_tgl_masuk and not hasil["Tanggal_Masuk"]:
                        hasil["Tanggal_Masuk"] = match_tgl_masuk.group(1).strip()

                    match_tgl_keluar = re.search(r"Tanggal Keluar\s*:\s*(\d{2}/\d{2}/\d{4})", line, re.IGNORECASE)
                    if match_tgl_keluar and not hasil["Tanggal_Keluar"]:
                        hasil["Tanggal_Keluar"] = match_tgl_keluar.group(1).strip()

                # Diagnosa Utama
                for line in lines:
                    match_du = re.search(r"Diagnosa Utama\s*:\s*([A-Z0-9.]+)\s*(.*)", line, re.IGNORECASE)
                    if match_du and not hasil["Diagnosa_Utama"]:
                        hasil["Diagnosa_Utama"] = {
                            "Kode": match_du.group(1).strip(),
                            "Deskripsi": match_du.group(2).strip()
                        }
                        print(f"✅ Diagnosa Utama: {hasil['Diagnosa_Utama']}")

                # Diagnosa Sekunder
                for idx, line in enumerate(lines):
                    match_sekunder_awal = re.search(r"Diagnosa Sekunder\s*:\s*(.*)", line, re.IGNORECASE)
                    if match_sekunder_awal:
                        print(f"🔥 DEBUG DS line[{idx}]: '{line}'")

                        first_line_content = match_sekunder_awal.group(1).strip()
                        if first_line_content and first_line_content != "-":
                            match_ds = re.match(r"([A-Z0-9.]{3,10})\s+(.+)", first_line_content)
                            if match_ds:
                                hasil["Diagnosa_Sekunder"].append(f"{match_ds.group(1)} : {match_ds.group(2)}")
                                print(f"➕ Diagnosa Sekunder: {hasil['Diagnosa_Sekunder'][-1]}")

                        # Baris berikutnya
                        for sec_line in lines[idx+1:]:
                            if re.search(r"(Prosedur|Tindakan|Diagnosis|Ringkasan|Resume|INA[\s\-]?CBG)", sec_line, re.IGNORECASE):
                                break
                            if sec_line.strip() == "" or sec_line.strip() == "-":
                                continue
                            print(f"    [DEBUG DS next] '{sec_line}'")
                            match_ds = re.match(r"([A-Z0-9.]{3,10})\s+(.+)", sec_line.strip())
                            if match_ds:
                                hasil["Diagnosa_Sekunder"].append(f"{match_ds.group(1)} : {match_ds.group(2)}")
                            else:
                                hasil["Diagnosa_Sekunder"].append(sec_line.strip())
                            print(f"➕ Diagnosa Sekunder: {hasil['Diagnosa_Sekunder'][-1]}")
                        

                    # Prosedur
                    match_prosedur = re.search(r"Prosedur\s*:\s*(.*)", line, re.IGNORECASE)
                    if match_prosedur:
                        print(f"🔥 DEBUG PROC line[{idx}]: '{line}'")
                        first_line_content = match_prosedur.group(1).strip()
                        if first_line_content and first_line_content != "-":
                            if not re.search(r"ADL|Hasil Grouping", first_line_content, re.IGNORECASE):
                                hasil["Prosedur"].append(first_line_content)
                                print(f"➕ Prosedur: {first_line_content}")

                        for proc_line in lines[idx+1:]:
                            if re.search(r"(Diagnosa|Tindakan|Ringkasan|Resume|INA[\s\-]?CBG)", proc_line, re.IGNORECASE):
                                break
                            if proc_line.strip() == "" or proc_line.strip() == "-":
                                continue
                            if re.search(r"ADL|Hasil Grouping", proc_line, re.IGNORECASE):
                                continue
                            hasil["Prosedur"].append(proc_line.strip())
                            print(f"➕ Prosedur: {proc_line.strip()}")

            # Cari resume
            print("📄 Mencari halaman resume...")
            for page_num, page in enumerate(pdf.pages):
                text = page.extract_text() or ""
                if "RESUME PELAYANAN RAWAT INAP" in text.upper():
                    print(f"✅ Halaman resume ditemukan di halaman ke-{page_num + 1}")
                    lines = text.split("\n")

                    for i, line in enumerate(lines):
                        if re.search(r"Diagnosa Masuk", line, re.IGNORECASE) and i + 1 < len(lines):
                            hasil["Diagnosa_Masuk"] = lines[i + 1].strip()
                            print(f"🟢 Diagnosa Masuk: {hasil['Diagnosa_Masuk']}")

                        if re.search(r"Diagnosa Keluar", line, re.IGNORECASE) and i + 1 < len(lines):
                            hasil["Diagnosa_Keluar"] = lines[i + 1].strip()
                            print(f"🔵 Diagnosa Keluar: {hasil['Diagnosa_Keluar']}")

                        if "KODE ICD 10" in line.upper() and i + 1 < len(lines):
                            icd10_line = lines[i + 1].strip()
                            hasil["ICD10_Kode"] = [kode.strip() for kode in icd10_line.split(",")]
                            print(f"📌 ICD-10: {hasil['ICD10_Kode']}")

                        if "KODE ICD 9" in line.upper() and i + 1 < len(lines):
                            icd9_line = lines[i + 1].strip()
                            hasil["ICD9_Kode"] = [kode.strip() for kode in icd9_line.split(",")]
                            print(f"📌 ICD-9: {hasil['ICD9_Kode']}")

                    break

        print("✅ Ekstraksi selesai.")
        return hasil

    except Exception as e:
        print(f"❌ Terjadi error saat ekstraksi: {e}")
        return {"Error": str(e)}
