import time
from datetime import datetime, timedelta

PATIENT_DATA_PAST_VISIT_URL_TEMPLATE = "http://xxxxx"
PA_LIST_URL_TEMPLATE = "http://xxxxx

def cari_no_reg(rows, tgl_masuk, tgl_keluar):
    if not rows:
        return None, False

    tgl_masuk_date = tgl_masuk.date()
    tgl_keluar_date = tgl_keluar.date()

    batas_awal = tgl_masuk_date - timedelta(days=30)
    batas_akhir = tgl_keluar_date + timedelta(days=30)

    kandidat_valid = []
    for row in rows:
        cell = row.get("cell", [])
        if not cell or len(cell) < 3:
            continue

        try:
            tgl_awal = datetime.strptime(cell[1], "%d %b %Y %H:%M").date()
            tgl_akhir = datetime.strptime(cell[2], "%d %b %Y %H:%M").date()
            if not (batas_awal <= tgl_awal <= batas_akhir):
                continue
            if tgl_masuk_date <= tgl_akhir and tgl_keluar_date >= tgl_awal:
                kandidat_valid.append((row.get("id"), tgl_awal))
        except:
            continue

    if kandidat_valid:
        kandidat_valid.sort(key=lambda x: abs((x[1] - tgl_masuk_date).days))
        return kandidat_valid[0][0], True

    return None, False

def ambil_data_past_visit(session, patient_id):
    semua_rows = []
    for page in range(1, 21):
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
            print(f"Error ambil data past visit halaman {page}: {e}")
    return semua_rows

def cek_ada_pa(session, no_reg, tgl_masuk, tgl_keluar):
    payload_pa = {
        "_search": "false",
        "nd": str(int(time.time() * 1000)),
        "rows": "50",
        "page": "1",
        "sidx": "tanggal",
        "sord": "desc",
        "pregid": no_reg,
        "mtlid": "2"
    }
    try:
        res_pa = session.post(PA_LIST_URL_TEMPLATE.format(no_reg=no_reg), data=payload_pa, timeout=10)
        if res_pa.status_code == 200:
            data_pa = res_pa.json().get("rows", [])
            for item in data_pa:
                tanggal_order_str = item.get("cell", [])[0]
                if tanggal_order_str:
                    tgl_order = datetime.strptime(tanggal_order_str, "%d-%m-%Y")
                    if tgl_masuk <= tgl_order <= tgl_keluar:
                        return True
    except Exception as e:
        print(f"Error cek PA: {e}")
    return False

def cek_apakah_pa(session, patient_id, tgl_masuk, tgl_keluar):
    semua_rows = ambil_data_past_visit(session, patient_id)
    if not semua_rows:
        return "Tidak ada data kunjungan pasien"

    no_reg, success = cari_no_reg(semua_rows, tgl_masuk, tgl_keluar)
    if not success:
        return "Tidak ditemukan nomor registrasi kunjungan"

    if cek_ada_pa(session, no_reg, tgl_masuk, tgl_keluar):
        return "Pasien melakukan pemeriksaan PA"
    else:
        return "Pasien tidak melakukan pemeriksaan PA pada masa registrasi ini"
