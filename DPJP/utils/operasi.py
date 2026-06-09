import pandas as pd
import re

import pandas as pd
import re

def normalisasi_rm(no_rm_raw):
    if not no_rm_raw:
        return None
    no_rm = no_rm_raw.replace('.', '')
    return str(int(no_rm))  # Hilangkan leading zero dengan casting ke int

def cari_index_header(df_preview):
    for idx, row in df_preview.iterrows():
        row_str = row.astype(str).str.upper().tolist()
        if 'NO' in row_str and 'IDENTIFIKASI' in row_str:
            return idx
    return None

def extract_no_rm(identifikasi):
    if not isinstance(identifikasi, str):
        return None
    # Tangkap RM: atau RM. dengan angka
    match = re.search(r'RM\s*[:\.]?\s*((?:\d+\.)*\d+)', identifikasi, re.IGNORECASE)
    return normalisasi_rm(match.group(1)) if match else None

def extract_date_only(tanggal_str):
    if not isinstance(tanggal_str, str):
        return None
    # Hilangkan nama hari, ambil bagian angka dengan split
    parts = tanggal_str.split()
    for part in parts:
        try:
            parsed = pd.to_datetime(part, format='%d/%m/%Y', errors='raise')
            return parsed
        except:
            continue
    return None

def proses_file_operasi(file):
    operasi_records = []

    try:
        xl = pd.ExcelFile(file)
        for sheet_name in xl.sheet_names:
            print(f"\n✅ Membaca sheet: {sheet_name}")

            df_preview = xl.parse(sheet_name, header=None, nrows=10)
            idx_header = cari_index_header(df_preview)

            if idx_header is None:
                print(f"⚠️ Header tidak ditemukan di sheet {sheet_name}")
                continue

            df_header = xl.parse(sheet_name, header=None, skiprows=idx_header, nrows=2)
            df_header = df_header.replace('', pd.NA).ffill(axis=1)

            combined_headers = [
                f"{str(col1).strip()} {str(col2).strip()}" if str(col1).strip() != str(col2).strip() else str(col1).strip()
                for col1, col2 in zip(df_header.iloc[0], df_header.iloc[1])
            ]

            df = xl.parse(sheet_name, header=None, skiprows=idx_header + 2)

            if len(combined_headers) < df.shape[1]:
                combined_headers += [f"Extra_{i}" for i in range(len(combined_headers), df.shape[1])]
            elif len(combined_headers) > df.shape[1]:
                combined_headers = combined_headers[:df.shape[1]]

            df.columns = combined_headers
            print(f"✅ Header setelah diratakan: {df.columns.tolist()}")

            kolom_identifikasi = next((col for col in df.columns if 'IDENTIFIKASI' in col.upper()), None)
            kolom_tgl_operasi = next((col for col in df.columns if 'TGL OPERASI' in col.upper() or 'TANGGAL' in col.upper()), None)
            kolom_anestesi_operator = next((col for col in df.columns if 'ANESTESI' in col.upper() and 'OPERATOR' in col.upper()), None)

            if not kolom_identifikasi or not kolom_tgl_operasi:
                print(f"⚠️ Kolom kunci tidak ditemukan di sheet {sheet_name}")
                print(f"🟥 Kolom tersedia: {df.columns.tolist()}")
                continue

            print(f"🔍 Kolom digunakan: IDENTIFIKASI='{kolom_identifikasi}', TGL_OPERASI='{kolom_tgl_operasi}', ANESTESI='{kolom_anestesi_operator}'")
            print("🟦 Contoh baris pertama:", df.iloc[0].to_dict())
            MAX_ROWS_SCAN = 100  
            for idx, row in df.iterrows():
                if idx >= MAX_ROWS_SCAN:
                    print(f"⏩ Melewati scanning karena sudah lebih dari {MAX_ROWS_SCAN} baris di sheet '{sheet_name}'")
                    break
                identifikasi = str(row.get(kolom_identifikasi, "")).strip()
                no_rm = extract_no_rm(identifikasi)

                if not no_rm:
                    print(f"❌ Tidak ditemukan No RM di baris {idx}: '{identifikasi}'")
                    continue

                raw_tgl_operasi = row.get(kolom_tgl_operasi)
                tgl_operasi_parsed = extract_date_only(raw_tgl_operasi)
                tgl_operasi = tgl_operasi_parsed.date() if tgl_operasi_parsed is not None and not pd.isna(tgl_operasi_parsed) else None

                if not tgl_operasi:
                    print(f"❌ Tanggal operasi tidak valid di baris {idx}: '{raw_tgl_operasi}'")
                    continue

                anestesi = row.get(kolom_anestesi_operator, "-") if kolom_anestesi_operator else "-"

                operasi_records.append({
                    "No RM": no_rm,
                    "Tgl Operasi": tgl_operasi,
                    "Anestesi": anestesi
                })
                print(f"✅ Baris {idx} -> RM: {no_rm}, Tgl Operasi: {tgl_operasi}, Anestesi: {anestesi}")

    except Exception as e:
        print(f"⚠️ Gagal memproses file operasi: {e}")

    if not operasi_records:
        print("⚠️ Tidak ada data operasi yang berhasil diekstrak dari semua sheet.")

    return pd.DataFrame(operasi_records)


def cari_anestesi_sederhana(no_rm, semua_tgl_operasi, df_operasi):
    if pd.isna(no_rm) or semua_tgl_operasi == "-" or pd.isna(semua_tgl_operasi):
        return "-"

    df_operasi['Tgl Operasi'] = pd.to_datetime(df_operasi['Tgl Operasi'], errors='coerce').dt.date
    anestesi_ditemukan = "-"

    for tgl_str in semua_tgl_operasi.split(", "):
        try:
            tgl_operasi = pd.to_datetime(tgl_str, errors='coerce').date()
        except:
            continue

        hasil = df_operasi[
            (df_operasi["No RM"] == str(no_rm)) &
            (df_operasi["Tgl Operasi"] == tgl_operasi)
        ]

        if not hasil.empty:
            anestesi_ditemukan = hasil.iloc[0]["Anestesi"]
            break

    return anestesi_ditemukan
