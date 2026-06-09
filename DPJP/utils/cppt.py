import requests
import re
from collections import Counter
from fuzzywuzzy import fuzz
import time
import logging
from bs4 import BeautifulSoup
import re
from collections import Counter
from datetime import datetime, timedelta
from dateutil import parser as dateparser
import traceback

# --- Konfigurasi URL ---
MAIN_PAGE_URL = "http://xxxxx"
PATIENT_DATA_PAST_VISIT_URL_TEMPLATE = "http://xxxxxx"
LOAD_SOAP_URL_TEMPLATE = "http://xxxx"
tgl_lahir_url = "http://"
OPERASI_URL_TEMPLATE = "http://xxxxx"
VENTILATOR_URL_TEMPLATE = "http://xxxxxx"
RADIOLOGI_URL = "http://xxxxxxxx"
url_konsul = "http://xxxxxxxxx"
# --- Dokter ---
dokter_lab_pk = ["DR. NAFIANDI", "Dr. ENNY MARZIAH", "dr. Chairunnisa Kusumawardhani"]
dokter_lab_pa = ["DR. FRIPAMAYA MUNIAH"]
dokter_radiologi = ["DR. ELIUS TUA BUTAR", "DR. ESTER SUCIYANTI"]

# --- Session ---
session = requests.Session()


def is_spesialis(nama_dokter: str) -> bool:
    pattern = r'\bSp\.?\s?[A-Za-z]{1,5}(?:-[A-Za-z]{1,5})?(?:\([A-Za-z]+\))?'
    hasil = bool(re.search(pattern, nama_dokter, flags=re.IGNORECASE))
    if not hasil:
        print(f"🔎 Tidak spesialis: {nama_dokter}")
    else:
        print(f"✅ Spesialis terdeteksi: {nama_dokter}")
    return hasil

def cari_no_reg(rows, tgl_masuk, tgl_keluar):
    if not rows:
        logging.warning("Rows is empty or None.")
        return None, False

    tgl_masuk_date = tgl_masuk.date()
    tgl_keluar_date = tgl_keluar.date()

    batas_awal = tgl_masuk_date - timedelta(days=30)
    batas_akhir = tgl_keluar_date + timedelta(days=30)

    print(f"🔎 Cari no_reg antara {batas_awal} s.d. {batas_akhir}")
    print(f"📦 Jumlah rows: {len(rows)}")

    kandidat_valid = []

    for idx, row in enumerate(rows):
        cell = row.get("cell", [])
        if not cell or len(cell) < 7:
            continue

        try:
            tgl_awal = datetime.strptime(cell[1], "%d %b %Y %H:%M").date()
            tgl_akhir = datetime.strptime(cell[2], "%d %b %Y %H:%M").date()
            penjamin = cell[6].strip().upper()

            if not (batas_awal <= tgl_awal <= batas_akhir):
                continue  # Lewati yang terlalu lama atau terlalu jauh dari tgl_masuk

            print(f"➡️ Row {idx+1}: {tgl_awal} s.d. {tgl_akhir}, Penjamin: {penjamin}")

            # 🔁 Ubah logika penjamin
            if "BPJS" not in penjamin or "RUJUKAN" in penjamin:
                print("❌ Penjamin bukan BPJS reguler. Lewati.")
                continue

            if tgl_masuk_date <= tgl_akhir and tgl_keluar_date >= tgl_awal:
                kandidat_valid.append((row.get("id"), tgl_awal))

        except Exception as e:
            print(f"⚠️ Gagal parsing row {idx+1}, error: {e}")

    if kandidat_valid:
        kandidat_valid.sort(key=lambda x: abs((x[1] - tgl_masuk_date).days))
        best_no_reg = kandidat_valid[0][0]
        print(f"✅ no_reg terbaik dipilih: {best_no_reg}")
        return best_no_reg, True

    print("❌ Tidak ada no_reg yang cocok dalam batas waktu dan penjamin.")
    return None, False


def ambil_data_past_visit(session,patient_id, tgl_masuk, tgl_keluar, jenis_pelayanan="ranap",dpjp2_set=None):
    data_url_template = PATIENT_DATA_PAST_VISIT_URL_TEMPLATE
    max_pages = 20
    semua_rows = []

    if dpjp2_set is None:
        dpjp2_set = set()

    for page in range(1, max_pages + 1):
        data_url = data_url_template.format(patient_id=patient_id)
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
                print(f"❌ Gagal fetch halaman {page} (status {res.status_code})")
                continue

            rows = res.json().get("rows", [])
            print(f"📄 Cek halaman {page}: {len(rows)} rows")
            semua_rows.extend(rows)

        except Exception as e:
            print(f"⚠️ Error ambil data past visit halaman {page}: {e}")

    if not semua_rows:
        print("❌ Tidak ada data visit yang ditemukan.")
        return None, False

    if jenis_pelayanan == "rajal":
        dokter_awal = None
        # 🟡 Gunakan logika baru untuk Rajal
        for idx, row in enumerate(semua_rows):
            cell = row.get("cell", [])
            if len(cell) < 8:
                continue
            try:
                tgl_awal = datetime.strptime(cell[1], "%d %b %Y %H:%M")
                nama_dokter = cell[5].strip()
                penjamin = cell[6].strip().upper()

                # Jika tanggal cocok dan penjamin rujukan, masukkan ke dpjp2
                if tgl_awal.date() == tgl_masuk.date() and "RUJUKAN" in penjamin:
                    if is_spesialis(nama_dokter):
                        dpjp2_set.add(nama_dokter)
                        print(f"🟡 Tambah ke dpjp2 dari BPJS Rujukan: {nama_dokter}")
                    continue  # skip untuk dipilih sebagai no_reg utama

                # Kalau bukan rujukan dan tanggal cocok, gunakan sebagai no_reg utama
                if tgl_awal.date() == tgl_masuk.date():
                    no_reg = row.get("id")
                    print(f"✅ [RAJAL] Cocok di semua_rows, no_reg: {no_reg} | Penjamin: {penjamin}")
                    if penjamin == "BPJS KESEHATAN" and is_spesialis(nama_dokter):
                        print(f"🟢 DPJP 1 dari BPJS KESEHATAN: {nama_dokter}")
                        dokter_awal = nama_dokter
                    return no_reg, True, dokter_awal
                else:
                    print(f"❌ [RAJAL] Tgl tidak cocok. Cek: {tgl_awal.date()} vs {tgl_masuk.date()} | Penjamin: {penjamin}")
            except Exception as e:
                print(f"⚠️ Error parsing Rajal tanggal row {idx+1}: {e}")
        
        return None, False, None

    else:
        # 🔁 Gunakan cari_no_reg untuk Ranap
        no_reg_ranap, status_ranap = cari_no_reg(semua_rows, tgl_masuk, tgl_keluar)
        return no_reg_ranap, status_ranap, None



def ambil_tanggal_lahir(session,no_rm):
    url = tgl_lahir_url
    payload = {
        '_search': 'false',
        'nd': str(int(time.time() * 1000)),
        'rows': '50',
        'page': '1',
        'sidx': 'name_real',
        'sord': 'asc',
        's_view': 'yes',
        'pid': no_rm
    }

    try:
        res = session.post(url, data=payload, timeout=10)
        if res.status_code == 200:
            data = res.json()
            rows = data.get('rows', [])
            if rows:
                tempat_tanggal = rows[0]['cell'][3]
                if ',' in tempat_tanggal:
                    _, tgl_lahir_str = tempat_tanggal.split(',', 1)
                    tgl_lahir = dateparser.parse(tgl_lahir_str.strip(), dayfirst=True)
                    return tgl_lahir
        return None
    except Exception as e:
        print(f"⚠️ Gagal ambil tanggal lahir: {e}")
        return None

def hitung_umur_pasien(tgl_lahir, tgl_masuk):
    umur_hari = (tgl_masuk - tgl_lahir).days
    return umur_hari

def cek_pernah_masuk_icu_picu_nicu(session, no_reg, no_rm, tgl_masuk):
    url = VENTILATOR_URL_TEMPLATE.format(no_reg=no_reg)
    page = 1
    tgl_lahir = ambil_tanggal_lahir(session, no_rm)  # juga harus dikirim session
    status = {
        'ICU': False,
        'NICU': False,
        'PICU': False
    }

    try:
        while True:
            res = session.post(url, data={
                '_search': 'false',
                'nd': str(int(time.time() * 1000)),
                'rows': '50',
                'page': str(page),
                'sidx': 'a.treat_date',
                'sord': 'desc'
            }, timeout=10)

            data = res.json()
            for row in data.get("rows", []):
                cell = row.get("cell", [])
                cell_lower = [str(c).lower() for c in cell]

                if any("icu" in c for c in cell_lower):
                    status['ICU'] = True

                if any("nicu/picu" in c for c in cell_lower) and tgl_lahir:
                    umur_hari = hitung_umur_pasien(tgl_lahir, tgl_masuk)
                    if umur_hari <= 28:
                        status['NICU'] = True
                    elif 29 <= umur_hari <= 6570:
                        status['PICU'] = True

            if len(data.get("rows", [])) < 50:
                break
            page += 1
            time.sleep(2)
    except Exception as e:
        print(f"⚠️ Error checking ICU/NICU/PICU: {e}")

    return status


def cek_operasi(session, no_reg):
    try:
        url = OPERASI_URL_TEMPLATE.format(no_reg=no_reg)
        payload = {'page': 1, 'rows': 10, 'sidx': '', 'sord': 'asc'}
        res = session.post(url, data=payload, timeout=10)
        if res.status_code == 200:
            data = res.json()
            rows = data.get("rows", [])
            if not rows:
                print(f"⚠️ Tidak ada data operasi untuk no_reg: {no_reg}")
            operasi_list = []
            dokter_tercatat = set()
            for row in rows:
                cell = row.get("cell", [])
                print(f"🔍 Cek operasi cell: {cell}")
                if len(cell) >= 5:
                    dokter = cell[3]
                    tgl_operasi = cell[4]
                    if dokter and "HALIM" not in dokter.upper():
                        nama_bersih = ambil_nama_saja(dokter)
                        if nama_bersih not in dokter_tercatat:
                            operasi_list.append({
                                "Dokter": dokter,
                                "Tgl Operasi": tgl_operasi
                            })
                            dokter_tercatat.add(nama_bersih)
            return operasi_list
    except Exception as e:
        print(f"⚠️ Error checking operasi: {e}")
    return []


def cek_ventilator(session, no_reg):
    try:
        url = VENTILATOR_URL_TEMPLATE.format(no_reg=no_reg)
        page = 1

        while True:
            for attempt in range(3):
                try:
                    res = session.post(url, data={
                        '_search': 'false',
                        'nd': str(int(time.time() * 1000)),
                        'rows': '50',
                        'page': str(page),
                        'sidx': 'a.treat_date',
                        'sord': 'desc'
                    }, timeout=10)
                    data = res.json()
                    break
                except Exception as e:
                    print(f"⚠️ Attempt {attempt+1} gagal ambil ventilator: {e}")
                    if attempt == 2:
                        return False
                    time.sleep(2)

            for row in data.get("rows", []):
                cell = row.get("cell", [])
                if any("ventilator" in str(c).lower() for c in cell):
                    print(f"✅ Ventilator ditemukan di page {page}")
                    return True

            if len(data.get("rows", [])) < 50:
                break
            page += 1
            time.sleep(2)
    except Exception as e:
        print(f"⚠️ Error checking ventilator: {e}")
    return False


def cek_radiologi(session, no_reg):
    try:
        payload = {
            '_search': 'false',
            'nd': str(int(time.time() * 1000)),
            'rows': '50',
            'page': '1',
            'sidx': 'tanggal',
            'sord': 'desc',
            'pregid': no_reg
        }
        res = session.post(RADIOLOGI_URL, data=payload, timeout=10)
        if res.status_code == 200:
            data = res.json()
            if data.get('rows'):
                print("✅ Pemeriksaan radiologi ditemukan.")
                return True
            else:
                print("❌ Tidak ada pemeriksaan radiologi.")
        else:
            print(f"⚠️ Gagal cek radiologi. Status {res.status_code}")
    except Exception as e:
        print(f"⚠️ Error saat cek radiologi: {e}")
    return False


def ambil_nama_saja(entry):
    if isinstance(entry, str):
        return entry.split(" (")[0] if " (" in entry else entry
    elif isinstance(entry, dict):
        # Jika dict, ambil nama dokter kalau ada key 'Dokter'
        return entry.get("Dokter", "-")
    return "-"

    
    
def ambil_data_verifikasi(no_reg, tgl_masuk, tgl_keluar, session):
    verifikator_dr = []

    try:
        for page in range(1, 21):
            soap_url = LOAD_SOAP_URL_TEMPLATE.format(no_reg=no_reg, page=page)
            print(f"🔎 Mengambil SOAP dari: {soap_url}")
            
            soap_res = None
            for attempt in range(3):
                try:
                    soap_res = session.get(soap_url, timeout=10)
                    print(f"✅ SOAP page {page} attempt {attempt+1} berhasil. Status: {soap_res.status_code}")
                    break
                except Exception as e:
                    print(f"⚠️ Attempt {attempt+1} gagal ambil SOAP: {e}")
                    time.sleep(2)

            if soap_res is None:
                print(f"❌ Gagal mengambil data SOAP dari {soap_url} setelah 3 percobaan.")
                break

            if soap_res.status_code != 200 or not soap_res.text.strip():
                print(f"🛑 Halaman SOAP kosong atau status bukan 200. Status: {soap_res.status_code}, Text Length: {len(soap_res.text.strip())}")
                break

            soup = BeautifulSoup(soap_res.text, 'html.parser')
            print(f"🔍 Parsing HTML halaman {page} selesai.")

            icons = soup.find_all('i', class_='mdi mdi-approval green-text', title='Verifikasi')
            print(f"✅ Ditemukan {len(icons)} ikon verifikasi di halaman {page}")

            if len(icons) == 0:
                print(f"ℹ️ Tidak ditemukan icon verifikasi di halaman {page}. SOAP text (panjang {len(soap_res.text)}): {soap_res.text[:500]}...")
                break

            for icon in icons:
                text = icon.get_text(" ", strip=True)
                print(f"🔍 Isi icon: {text}")
                match = re.search(r'Verifikasi Oleh (.*?)\s+(\d{2}-\d{2}-\d{4})', text)
                if match:
                    nama = match.group(1).strip()
                    tgl_str = match.group(2).strip()
                    try:
                        tgl_verif = datetime.strptime(tgl_str, "%d-%m-%Y")
                        print(f"📅 Tanggal Verifikasi: {tgl_verif}")
                        if tgl_masuk <= tgl_verif <= tgl_keluar:
                            if nama.lower().startswith("dr"):
                                print(f"🩺 Verifikator cocok: {nama} pada {tgl_verif}")
                                verifikator_dr.append(nama)
                            else:
                                print(f"ℹ️ Verifikator bukan dokter: {nama}")
                        else:
                            print(f"⚠️ Tanggal {tgl_verif} di luar rentang {tgl_masuk} - {tgl_keluar}")
                    except ValueError as e:
                        print(f"⚠️ Gagal parsing tanggal: {tgl_str} ({e})")
                else:
                    print(f"⚠️ Format teks tidak cocok atau regex gagal: {text}")

            time.sleep(1.5)

    except Exception as e:
        print(f"⚠️ Error umum saat memproses SOAP: {e}")

    print(f"📊 Verifikator Dokter ditemukan: {verifikator_dr}")
    return Counter(verifikator_dr).most_common()

def ambil_html_konsul(no_reg, session):
    url = "http://xxxxxxxx"
    payload = {"pregid": no_reg}

    headers = {
        "Content-Type": "xxxxxxx",
        "Accept": "xxxxxxxx",
        "User-Agent": "xxxxxxx",
        "X-Requested-With": "Xxxxxxx",
        "Origin": "http://xxxxxxxx",
        "Referer": f"http://xxxxxxxx",
    }

    response = session.post(url, data=payload, headers=headers)  # <-- pakai session
    print("✅ Status:", response.status_code)
    print("✅ Cuplikan HTML:", response.text[:300])
    return response.text


def ambil_dpjp_dari_html_konsul(html: str, tgl_masuk: datetime, tgl_keluar: datetime) -> tuple[str, list[str]]:
    soup = BeautifulSoup(html, "html.parser")
    rows = soup.select("table tbody tr")

    dpjp_1 = "-"
    dpjp_2_list = []
    seen = set()

    for i, row in enumerate(rows):
        cols = row.find_all("td")
        if len(cols) < 6:
            continue

        try:
            tgl_konsul_str = cols[0].get_text(strip=True)
            tgl_konsul = datetime.strptime(tgl_konsul_str, "%d-%m-%Y")
        except Exception:
            continue

        if not (tgl_masuk <= tgl_konsul <= tgl_keluar):
            continue

        dokter = cols[3].get_text(strip=True)
        tujuan = cols[4].get_text(strip=True)

        if dpjp_1 == "-":
            dpjp_1 = dokter
            seen.add(dpjp_1)

        if tujuan and tujuan not in seen:
            dpjp_2_list.append(tujuan)
            seen.add(tujuan)

    return dpjp_1, dpjp_2_list


def ambil_data_konsul(no_reg, tgl_masuk, tgl_keluar, session):
    html = ambil_html_konsul(no_reg, session)  
    dpjp1, dpjp2_list = ambil_dpjp_dari_html_konsul(html, tgl_masuk, tgl_keluar)
    print(f"✅ DPJP dari histori konsul: DPJP1 = {dpjp1}, DPJP2 = {dpjp2_list}")
    return {
        "DPJP 1": dpjp1,
        "DPJP 2": dpjp2_list
    }

def normalize_name(name):
            name = re.sub(r'\s+', ' ', name).strip().lower()
            name = re.sub(r'[^\w\s]', '', name)
            return name



#--------------------------------------------------------- Fungsi Utama ----------------------------------------------------------
def ambil_cppt(session,patient_id: str, patient_name: str, tgl_masuk: datetime, tgl_keluar: datetime,
            biaya_disetujui: float, no_sep: str, verifikasi_bpjs: bool = False, jenis_pelayanan: str = "ranap") -> dict:
    try:
        
        print(f"🚀 Mulai proses CPPT untuk pasien: {patient_name} (No. RM: {patient_id})")
        hasil = {
            "Nama Pasien": patient_name,
            "No. RM": patient_id,
            "Tgl Masuk": tgl_masuk,
            "Tgl Pulang": tgl_keluar,
            "No. SEP": no_sep,
            "Biaya Disetujui": biaya_disetujui,
            "Verifikasi BPJS": verifikasi_bpjs,
            "DPJP Anestesi": "-",
            "DPJP 1": "-",
            "DPJP 2": "-",
            "DPJP 3": "-",
            "DPJP 4": "-",
            "DPJP Lab PK": "-",
            "DPJP Lab PA": "-",
            "DPJP Radiologi": "-",
            "Masuk ICU": False,
            "Masuk NICU": False,
            "Masuk PICU": False,
            "Operasi":False,
            "Tanggal Operasi": "-",
            "Dokter Umum/IGD": "-"
        }

        if session is None:
            print("❌ Tidak ada session login. Tidak bisa proses pasien.")
            return hasil

        try:
            data_url = PATIENT_DATA_PAST_VISIT_URL_TEMPLATE.format(patient_id=patient_id)
            payload = {
                '_search': 'false',
                'nd': str(int(time.time() * 1000)),
                'rows': '50',
                'page': '1',
                'sidx': 'a.tgl_regis',
                'sord': 'desc',
                'key': ''
            }
            res = session.post(data_url, data=payload, timeout=10)
            print(f"📡 Request ke: {data_url}")
            print(f"📤 Payload: {payload}")
            print(f"📥 Status code: {res.status_code}")
            print(f"📥 Response text (50 char pertama): {res.text[:50]!r}")
            if res.status_code != 200:
                print(f"❌ Gagal ambil data past visit. Status: {res.status_code}")
                return hasil
            try:
                rows = res.json().get("rows", [])
            except :
                print(f"❌ Gagal parse JSON: {e}")
                print(f"--- FULL RESPONSE ---\n{res.text}\n---------------------")
                return hasil

            no_reg, success, _ = ambil_data_past_visit(session,patient_id, tgl_masuk, tgl_keluar, jenis_pelayanan)
            print(f"🔎 No Reg: {no_reg}, Success: {success}")
            if not success:
                print("❌ Gagal mendapatkan no_reg.")
                return hasil
            dokter_bedah = cek_operasi(session,no_reg)
            print(f"👨‍⚕️ Dokter Bedah: {dokter_bedah}")
            ada_operasi = bool(dokter_bedah)
            hasil["Operasi"] = ada_operasi
            print(f"🔍 Ada Operasi? {ada_operasi}")
            if dokter_bedah:
                semua_tanggal = {op.get("Tgl Operasi") for op in dokter_bedah if op.get("Tgl Operasi")}
                hasil["Tanggal Operasi"] = ", ".join(sorted(semua_tanggal))
            else:
                hasil["Tanggal Operasi"] = "-"
            pakai_ventilator = cek_ventilator(session,no_reg)
            print(f"💨 Pakai Ventilator: {pakai_ventilator}")
            ranked_dr = ambil_data_verifikasi(no_reg, tgl_masuk, tgl_keluar,session)
            print(f"📊 Ranked DR mentah (tipe {type(ranked_dr)}), contoh 5 elemen: {ranked_dr[:5]}")
            
            # Debug filter dan unpack ranked_dr
            filtered_ranked_dr = []
            for idx, item in enumerate(ranked_dr):
                print(f"DEBUG ranked_dr[{idx}]: {item} (tipe {type(item)})")
                if not isinstance(item, (tuple, list)):
                    print(f"⚠️ WARNING: item ranked_dr[{idx}] bukan tuple/list, dilewati: {item}")
                    continue
                if len(item) != 2:
                    print(f"⚠️ WARNING: item ranked_dr[{idx}] panjangnya bukan 2, dilewati: {item}")
                    continue
                n, c = item
                if is_spesialis(n):
                    filtered_ranked_dr.append((n, c))
            ranked_dr = filtered_ranked_dr
            print(f"📋 Ranked Dokter Verifikasi (Spesialis) setelah filter: {ranked_dr}")

            # Cek status ICU/NICU/PICU sekaligus DPJP default jika NICU/PICU
            status_icu = cek_pernah_masuk_icu_picu_nicu(session,no_reg, patient_id, tgl_masuk)
            print(f"🏥 Status ICU/NICU/PICU: {status_icu}")
            hasil["Masuk ICU"] = status_icu['ICU']
            hasil["Masuk NICU"] = status_icu['NICU']
            hasil["Masuk PICU"] = status_icu['PICU']
            

            def tentukan_dpjp():
                dpjp = ["-", "-", "-"]
                dpjp_4 = []
                used_names = set()
                treshold = 50
                # Helper function
                def add_used(normalized_name):
                    if normalized_name and normalized_name != "-":
                        used_names.add(normalized_name)


                # Fungsi tambah dokter dengan fuzzy matching
                def add_doctor(doctor_name: str, spesialisasi: str) -> bool:
                    normalized_name = normalize_name(doctor_name)
                    print(f"🔍 Cek dokter baru: '{doctor_name}' (normalisasi: '{normalized_name}')")
                    print(f"👥 Dokter sudah dipakai (used_names): {used_names}")
                    for used_doctor in used_names:
                        similarity = fuzz.ratio(normalized_name, used_doctor)
                        print(f"   🔄 Bandingkan dengan: '{used_doctor}' | Similarity: {similarity}")
                        if similarity >= treshold:
                            print(f"❌ Nama mirip sudah ada (similarity {similarity} >= {treshold}), skip tambah.")
                            # Nama mirip sudah ada, jangan tambah
                            return False
                    # Kalau belum ada mirip, tambahkan ke dpjp yang kosong
                    for i in range(len(dpjp)):
                        if dpjp[i] == "-":
                            dpjp[i] = f"{doctor_name} ({spesialisasi})"
                            add_used(normalized_name)
                            print(f"✅ Dokter '{doctor_name}' ditambahkan ke DPJP index {i}.")
                            print(f"👥 Update used_names: {used_names}")
                            return True
                    print("⚠️ Tidak ada slot kosong di DPJP untuk ditambah dokter baru.")
                    return False
                
                # Bedah bisa berupa string atau list
                bedah_list = dokter_bedah if isinstance(dokter_bedah, list) else [dokter_bedah] if dokter_bedah else []
                bedah_list = list(map(lambda b: b["Dokter"] if isinstance(b, dict) else b, bedah_list))
                # Bedah list debug
                print(f"🔍 bedah_list (tipe {type(bedah_list)}): contoh elemen: {bedah_list[:3]}")
                for dokter in bedah_list:
                    print(f"➡️ Memproses dokter bedah: {dokter}")
                    add_doctor(dokter, "Bedah")
                
                # Dokter non anestesi
                non_anestesi = [(n, c) for n, c in ranked_dr if "HALIM" not in n.upper() and "RIANDIKA" not in n.upper()]
                print(f"🔍 non_anestesi (tipe {type(non_anestesi)}): contoh elemen: {non_anestesi[:3]}")
                for item in non_anestesi:
                    print(f"➡️ Memproses item non anestesi: {item}")
                    try :
                        nama,count = item
                    except Exception as e:
                        print(f"❌ Error unpacking non_anestesi item: {e} - item: {item}")
                        continue
                    add_doctor(nama, str(count))
                
                # Nama PJ khusus PICU & NICU
                pj_nicu = "DR. IED IMILDA, M. BIOMED, SP. A, (K)"
                pj_picu = "DR. IRLISNIA, SP.A., SUBSP.E.T.I.A (K)"
                
                def isi_non_anestesi():
                    for item in non_anestesi:
                        print(f"➡️ isi_non_anestesi memproses: {item}")
                        try :
                            n,c = item
                        except Exception as e:
                            print(f"❌ Error unpacking isi_non_anestesi: {e} - item: {item}")
                            continue
                        berhasil=add_doctor(n,c)
                        if berhasil:
                            print(f"✅ Dokter '{n}' berhasil ditambahkan via add_doctor.")
                        else:
                            print(f"⚠️ Dokter '{n}' tidak ditambahkan karena sudah ada yang mirip.")

                        if all(x != "-" for x in dpjp):
                            print("⚠️ Semua slot DPJP sudah terisi, hentikan pengisian non anestesi.")
                            break
                
                def sisa_ke_dpjp_4():
                    result = []
                    for item in non_anestesi:
                        try:
                            n, c = item
                        except Exception as e:
                            print(f"❌ Error unpacking sisa_ke_dpjp_4: {e} - item: {item}")
                            continue
                        if normalize_name(ambil_nama_saja(n)) not in used_names:
                            result.append(f"{n} ({c})")
                    return result

                # --- NICU/PICU ---
                if status_icu.get('NICU') or status_icu.get('PICU'):
                    dpjp[0] = pj_nicu if status_icu.get('NICU') else pj_picu
                    add_used(normalize_name(ambil_nama_saja(dpjp[0])))
                    isi_non_anestesi()
                    dpjp_4 = sisa_ke_dpjp_4()

                # --- ICU dengan Operasi ---
                elif  status_icu["ICU"] and ada_operasi:
                    if pakai_ventilator:
                        dpjp[0] = "DR. HALIM Sp. An"
                        add_used(normalize_name(ambil_nama_saja(dpjp[0])))
                        if bedah_list:
                            dpjp[1] = bedah_list[0]
                            add_used(normalize_name(ambil_nama_saja(dpjp[1])))
                    else:
                        if bedah_list:
                            dpjp[0] = bedah_list[0]
                            add_used(normalize_name(ambil_nama_saja(dpjp[0])))
                        dpjp[1] = "DR. HALIM Sp. An"
                        add_used(normalize_name(ambil_nama_saja(dpjp[1])))

                    isi_non_anestesi()
                    dpjp_4 = sisa_ke_dpjp_4()

                # --- ICU tanpa Operasi ---
                elif  status_icu["ICU"] and not ada_operasi:
                    if pakai_ventilator:
                        dpjp[0] = "DR. HALIM Sp. An"
                        add_used(normalize_name(ambil_nama_saja(dpjp[0])))
                    else:
                        dpjp[1] = "DR. HALIM Sp. An"
                        add_used(normalize_name(ambil_nama_saja(dpjp[1])))

                    isi_non_anestesi()
                    dpjp_4 = sisa_ke_dpjp_4()

                # --- Rawat Inap Biasa ---
                else:
                    filtered_dr = [(n, c) for n, c in ranked_dr if "HALIM" and "RIANDIKA PUTRA RITONGA" not in n.upper()]
                    print(f"🔍 filtered_dr (tipe {type(filtered_dr)}): contoh elemen: {filtered_dr[:3]}")

                    if len(bedah_list) >= 2:
                        dpjp[0], dpjp[1] = bedah_list[:2]
                        print(f"📌 DPJP[0] dan DPJP[1] diisi oleh: {dpjp[0]}, {dpjp[1]}")
                        add_used(normalize_name(ambil_nama_saja(dpjp[0])))
                        add_used(normalize_name(ambil_nama_saja(dpjp[1])))
                    elif len(bedah_list) == 1:
                        dpjp[0] = bedah_list[0]
                        print(f"📌 DPJP[0] diisi oleh: {dpjp[0]}")
                        add_used(normalize_name(ambil_nama_saja(dpjp[0])))

                    for item in filtered_dr:
                        print(f"➡️ Memproses filtered_dr item: {item}")
                        try:
                            nama, count = item
                        except Exception as e:
                            print(f"❌ Error unpacking filtered_dr item: {e} - item: {item}")
                            continue

                        berhasil = add_doctor(nama, str(count))
                        if berhasil:
                            print(f"✅ Dokter '{nama}' berhasil ditambahkan via add_doctor.")
                        else:
                            print(f"⚠️ Dokter '{nama}' tidak ditambahkan karena sudah ada yang mirip.")

                        if all(x != "-" for x in dpjp):
                            break

                    dpjp_4 = [f"{n} ({c})" for n, c in filtered_dr if normalize_name(n) not in used_names]
                    print(f"📌 dpjp_4 diisi oleh: {dpjp_4}")

                return dpjp + dpjp_4


            # Menentukan DPJP

            if ranked_dr:
                dpjp_list = tentukan_dpjp()
                print(f"🩺 DPJP Ditentukan: {dpjp_list}")
                hasil["DPJP 1"] = dpjp_list[0]
                hasil["DPJP 2"] = dpjp_list[1]
                hasil["DPJP 3"] = dpjp_list[2]
                hasil["DPJP 4"] = dpjp_list[3:] if dpjp_list[3:] else "-"
            # Pemeriksaan Lab
            try:
                payload_lab = {
                    "pregid": no_reg,
                    "from": "cppt_rajal",
                    "arr": "",
                    "is_search": "f",
                    "sdate": tgl_masuk.strftime("%d-%m-%Y"),
                    "edate": tgl_keluar.strftime("%d-%m-%Y"),
                    "dept_support": ""
                }
                urls = [
                    f"http://xxxxxx",
                    f"http://xxxxxx"
                ]
                for url in urls:
                    print(f"🔬 Cek URL Lab/Radiologi: {url}")
                    try:
                        res_lab = session.post(url, data=payload_lab, timeout=10)
                        if res_lab.status_code == 200 and "tidak ada data" not in res_lab.text.lower():
                            print(f"✅ Data lab/rad ditemukan di: {url}")
                            hasil["DPJP Lab PK"] = dokter_lab_pk
                            hasil["DPJP Radiologi"] = dokter_radiologi
                            hasil["DPJP Lab PA"] = dokter_lab_pa
                            break
                    except Exception as e:
                        print(f"⚠️ Gagal ambil data lab/rad: {e}")
            except Exception as e:
                print(f"⚠️ Gagal proses pemeriksaan lab: {e}")

            # --- Pemeriksaan PA (Pathology Anatomi) ---
            try:
                url_pa = f"http://xxxxxxxx"
                payload_pa = {
                    "_search": "false",
                    "nd": str(int(datetime.now().timestamp() * 1000)),
                    "rows": "50",
                    "page": "1",
                    "sidx": "tanggal",
                    "sord": "desc",
                    "pregid": no_reg,
                    "mtlid": "2"
                }

                res_pa = session.post(url_pa, data=payload_pa, timeout=10)
                if res_pa.status_code == 200:
                    data_pa = res_pa.json().get("rows", [])
                    ada_pa = False
                    for item in data_pa:
                        tanggal_order_str = item.get("cell", [])[0]  # index 0 = tanggal
                        if tanggal_order_str:
                            tgl_order = datetime.strptime(tanggal_order_str, "%d-%m-%Y")
                            if tgl_masuk <= tgl_order <= tgl_keluar:
                                ada_pa = True
                                print(f"✅ Ada PA dalam rentang: {tanggal_order_str}")
                                hasil["DPJP Lab PA"] = dokter_lab_pa

                                # 🩺 Implementasi aturan DR. Fripamaya
                                fripamaya = "DR. FRIPAMAYA MUNIAH"
                                if ada_operasi:
                                    if hasil.get("DPJP 2") == "-" or not hasil.get("DPJP 2"):
                                        hasil["DPJP 2"] = fripamaya
                                        print(f"✅ DPJP 2 diisi oleh {fripamaya} karena ada operasi & PA")
                                    else:
                                        if hasil.get("DPJP 4") == "-" or not hasil.get("DPJP 4"):
                                            hasil["DPJP 4"] = [fripamaya]
                                        elif isinstance(hasil.get("DPJP 4"), list):
                                            hasil["DPJP 4"].append(fripamaya)
                                        print(f"✅ {fripamaya} diappend ke DPJP 4 karena DPJP 2 sudah terisi")
                                print(f"📋 DPJP setelah pemeriksaan PA:")
                                print(f"   DPJP 2: {hasil.get('DPJP 2')}")
                                print(f"   DPJP 3: {hasil.get('DPJP 3')}")
                                print(f"   DPJP 1: {hasil.get('DPJP 1')}")
                                print(f"   DPJP 4: {hasil.get('DPJP 4')}")
                                break

            except Exception as e:
                print(f"⚠️ Gagal proses pemeriksaan PA: {e}")  
            
        except Exception as e:
            print(f"⚠️ Terjadi kesalahan umum: {e}")

        return hasil

    except Exception as e:
        print(f"⚠️ Terjadi kesalahan umum: {e}")
        traceback.print_exc()
        return hasil


def ambil_cppt_rajal(session,patient_id: str, patient_name: str, tgl_masuk: datetime, tgl_keluar: datetime,
                    biaya_disetujui: float, no_sep: str, verifikasi_bpjs: bool = False, jenis_pelayanan: str = "rajal") -> dict:
    print(f"🚀 Mulai proses CPPT RAJAL untuk pasien: {patient_name} (No. RM: {patient_id})")

    hasil = {
        "Nama Pasien": patient_name,
        "No. RM": patient_id,
        "Tgl Masuk": tgl_masuk,
        "Tgl Pulang": tgl_keluar,
        "No. SEP": no_sep,
        "Biaya Disetujui": biaya_disetujui,
        "Verifikasi BPJS": verifikasi_bpjs,
        "DPJP 1": "-",
        "DPJP 2": [],
        "DPJP 3": "-",
        "DPJP 4": [],
        "DPJP Lab PK": [],
        "DPJP Lab PA": [],
        "DPJP Radiologi": [],
        "Dokter Umum/IGD": "-",
        "Cek PK": False,
        "Cek PA": False,
        "Cek Radiologi": False,
        "Is Main Row": True,
        "Operasi": False,
        "DPJP Anestesi": "-"
    }

    if session is None:
        print("❌ Tidak ada session login. Tidak bisa proses pasien.")
        return hasil
    print("✅ Login berhasil.")

    dpjp2_dari_bpjs_rujukan = set()

    try:
        # Ambil NoReg
        no_reg, success, dokter_awal = ambil_data_past_visit(session,patient_id, tgl_masuk, tgl_keluar, jenis_pelayanan,dpjp2_set=dpjp2_dari_bpjs_rujukan)
        if not success:
            print("❌ Gagal dapat no_reg.")
            return hasil
        print(f"🔎 No Reg: {no_reg}")

        if dokter_awal and is_spesialis(dokter_awal):
            hasil["DPJP 1"] = dokter_awal
        else:
            # Apapun kasusnya (kosong, None, atau memang dokter umum) tetap isi "DOKTER UMUM"
            hasil["Dokter Umum/IGD"] = "DOKTER UMUM"
            hasil["DPJP 1"] = "-"
            print(f"⚠️ Dokter awal {dokter_awal or '[KOSONG]'} bukan spesialis, kolom Dokter Umum diisi.")
            return hasil  # stop sampai sini, tidak usah cari DPJP 2

        # Ambil data verifikasi → cari spesialis ≠ dokter awal
        ranked_dr = ambil_data_verifikasi(no_reg, tgl_masuk, tgl_keluar,session)
        print(f"📊 Ranked Verifikasi: {ranked_dr}")
        for nama, catatan in ranked_dr:
            if is_spesialis(nama) and nama != dokter_awal:
                dpjp2_dari_bpjs_rujukan.add(nama)

        # Ambil data konsul → tetap dilakukan meskipun DPJP 2 sudah ada
        konsul_list = ambil_data_konsul(no_reg,tgl_masuk,tgl_keluar,session)
        print(f"📄 Data Konsul: {konsul_list}")
        for value in konsul_list.values():
            if isinstance(value, list):
                for nama in value:
                    if is_spesialis(nama) and nama != dokter_awal:
                        dpjp2_dari_bpjs_rujukan.add(nama)
            else:
                if is_spesialis(value) and value != dokter_awal:
                    dpjp2_dari_bpjs_rujukan.add(value)

        hasil["DPJP 2"] = list(dpjp2_dari_bpjs_rujukan)

        # ======================== LAB DAN RADIOLOGI ========================
        # Cek lab PK/PA
        payload_lab = {
            "pregid": no_reg,
            "from": "cppt_rajal",
            "arr": "",
            "is_search": "f",
            "sdate": tgl_masuk.strftime("%d-%m-%Y"),
            "edate": tgl_keluar.strftime("%d-%m-%Y"),
            "dept_support": ""
        }
        urls_lab = [
            f"http://xxxxxxx",
            f"http:/xxxxxx"
        ]

        for url in urls_lab:
            print(f"🔬 Cek URL Lab: {url}")
            try:
                res_lab = session.post(url, data=payload_lab, timeout=10)
                if res_lab.status_code == 200:
                    data = res_lab.json()
                    for row in data.get("rows", []):
                        tanggal_pemeriksaan = datetime.strptime(row["cell"][0], "%d-%m-%Y")
                        if tgl_masuk <= tanggal_pemeriksaan <= tgl_keluar:
                            hasil["DPJP Lab PK"] = dokter_lab_pk
                            hasil["DPJP Lab PA"] = dokter_lab_pa
                            hasil["Cek PK"] = True
                            hasil["Cek PA"] = True
                            break
            except Exception as e:
                print(f"⚠️ Gagal ambil data lab dari {url}: {e}")
            if hasil["Cek PK"]:
                break

        # Radiologi
        payload_rad = {
            "_search": "false",
            "nd": str(int(datetime.now().timestamp() * 1000)),
            "rows": 50,
            "page": 1,
            "sidx": "tanggal",
            "sord": "desc",
            "pregid": no_reg
        }
        headers = {"Content-Type": "xxxxxxx"}

        try:
            res_rad = session.post(RADIOLOGI_URL, data=payload_rad, headers=headers, timeout=10)
            if res_rad.status_code == 200:
                data = res_rad.json()
                for row in data.get("rows", []):
                    tanggal_pemeriksaan = datetime.strptime(row["cell"][0], "%d-%m-%Y")
                    if tgl_masuk <= tanggal_pemeriksaan <= tgl_keluar:
                        hasil["DPJP Radiologi"] = ["DR. ELIUS TUA BUTAR", "DR. ESTER SUCIYANTI"]
                        hasil["DPJP 4"] = ["DR. ELIUS TUA BUTAR", "DR. ESTER SUCIYANTI"]
                        hasil["Cek Radiologi"] = True
                        break
        except Exception as e:
            print(f"⚠️ Gagal ambil data radiologi: {e}")

        # Fallback dari radiologi → isi PK/PA kalau belum
        if hasil["Cek Radiologi"]:
            if not hasil["Cek PK"]:
                hasil["DPJP Lab PK"] = dokter_lab_pk
                
            if not hasil["Cek PA"]:
                hasil["DPJP Lab PA"] = dokter_lab_pa
                

        print(f"✅ DPJP Final: DPJP1={hasil['DPJP 1']}, DPJP2={hasil['DPJP 2']},Dokter Umum={hasil['Dokter Umum/IGD']}")
        return hasil

    except Exception as e:
        print(f"⚠️ Error umum di CPPT Rajal: {e}")
        return hasil






