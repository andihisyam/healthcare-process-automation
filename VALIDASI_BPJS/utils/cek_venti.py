import pdfplumber

def cek_ventilator(file_path, ina_cbg_deskripsi):
    ventilator_keywords = ['venti', 'ventilator']
    ada_ventilator_ina = any(k.lower() in ina_cbg_deskripsi.lower() for k in ventilator_keywords)
    print(f"[DEBUG] Cek ventilator di INA-CBG deskripsi: {ada_ventilator_ina}")

    ventilator_lines = []

    with pdfplumber.open(file_path) as pdf:
        for page_num, page in enumerate(pdf.pages, start=1):
            text = page.extract_text() or ""
            if 'invoice rawat inap' in text.lower():
                print(f"[DEBUG] Halaman {page_num} berisi 'invoice rawat inap'")
                lines = text.split('\n')
                for line in lines:
                    if 'ventilator' in line.lower():
                        print(f"[DEBUG] Ditemukan baris ventilator: {line}")
                        ventilator_lines.append(line)
                break
            else:
                print(f"[DEBUG] Halaman {page_num} tidak ada kata 'invoice rawat inap'")

    ada_ventilator_invoice = len(ventilator_lines) > 0
    print(f"[DEBUG] Jumlah baris ventilator ditemukan: {len(ventilator_lines)}")

    ada_ventilator = ada_ventilator_ina or ada_ventilator_invoice

    if ada_ventilator:
        pesan = "Ada indikasi ventilator. Mohon cek RM secara manual."
        return pesan
    else:
        return "Tidak ada cek ventilator"
