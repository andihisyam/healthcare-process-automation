# utils/cek_readmisi.py
import logging
import time
from datetime import datetime
import re

PATIENT_DATA_PAST_VISIT_URL_TEMPLATE = (
    "http://xxxxx"
)
DETAIL_REGISTRASI_URL_TEMPLATE = (
    "http://xxxxx"
)

def cek_readmisi(session, patient_id, tgl_masuk, batas_hari=30):
    """
    Cek apakah pasien terindikasi readmisi (kunjungan kembali < batas_hari)
    Hanya menghitung kunjungan dengan penjamin BPJS KESEHATAN dan unit RAWAT INAP.
    Mengembalikan juga no_reg dan SEP lama jika ada readmisi.
    """
    max_pages = 20
    semua_rows = []

    # Ambil semua riwayat kunjungan pasien
    for page in range(1, max_pages + 1):
        data_url = PATIENT_DATA_PAST_VISIT_URL_TEMPLATE.format(patient_id=patient_id)
        payload = {
            '_search': 'false',
            'nd': str(int(time.time() * 1000)),
            'rows': '50',
            'page': str(page),
            'sidx': 'a.tgl_regis',
            'sord': 'desc',
            'key': ''
        }
        try:
            res = session.post(data_url, data=payload, timeout=10)
            if res.status_code != 200:
                continue
            rows = res.json().get("rows", [])
            if not rows:
                break
            semua_rows.extend(rows)
        except Exception as e:
            logging.error(f"Error ambil data past visit halaman {page}: {e}")

    if not semua_rows:
        return {
            "ada_riwayat": False,
            "readmisi": False,
            "selisih_hari": None,
            "kunjungan_sebelumnya": None,
            "no_reg_lama": None,
            "sep_lama": None
        }

    readmisi_flag = False
    readmisi_info = None
    no_reg_lama = None
    sep_lama = None

    for row in semua_rows:
        cell = row.get("cell", [])
        if len(cell) < 7:
            continue

        try:
            tgl_awal = datetime.strptime(cell[1], "%d %b %Y %H:%M").date()
            tgl_akhir = datetime.strptime(cell[2], "%d %b %Y %H:%M").date()
            penjamin = cell[6].strip().upper()
            unit = cell[4].strip().upper()
        except Exception:
            continue

        # Skip kunjungan ini sendiri
        if tgl_awal == tgl_masuk.date():
            continue

        # Hanya ambil yang penjamin BPJS KESEHATAN dan unit RAWAT INAP
        if penjamin != "BPJS KESEHATAN" or "RAWAT INAP" not in unit:
            continue

        selisih = (tgl_masuk.date() - tgl_akhir).days
        if 0 < selisih <= batas_hari:
            readmisi_flag = True
            readmisi_info = {
                "selisih_hari": selisih,
                "prev_tgl_awal": tgl_awal,
                "prev_tgl_akhir": tgl_akhir
            }

            # Ambil no_reg lama dari row
            no_reg_lama = row.get("id")

            # Ambil SEP lama dari halaman detail registrasi
            if no_reg_lama:
                try:
                    detail_url = DETAIL_REGISTRASI_URL_TEMPLATE.format(no_reg=no_reg_lama)
                    res_detail = session.get(detail_url, timeout=10)
                    if res_detail.status_code == 200:
                        match = re.search(r"\|\s*(\d{4}R\d+V\d+)", res_detail.text)
                        if match:
                            sep_lama = match.group(1)
                except Exception as e:
                    logging.error(f"Gagal ambil SEP dari detail registrasi no_reg {no_reg_lama}: {e}")

            break  # stop setelah readmisi pertama ditemukan

    return {
        "readmisi": readmisi_flag,
        "sep_lama": sep_lama
    }
