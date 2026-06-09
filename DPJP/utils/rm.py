import pandas as pd

# Fungsi bantu ubah nama bulan Indonesia ke Inggris
def ubah_bulan_ke_inggris(tanggal_str: str) -> str:
    bulan_dict = {
        "Jan": "January", "Feb": "February", "Mar": "March",
        "Apr": "April", "Mei": "May", "Jun": "June", "Jul": "July",
        "Agu": "August", "Sep": "September", "Okt": "October",
        "Nov": "November", "Des": "December"
    }
    for indo, eng in bulan_dict.items():
        if indo in tanggal_str:
            return tanggal_str.replace(indo, eng)
    return tanggal_str


def extract_from_excel(file_excel_path):
    """
    Mengambil dan membersihkan data ranap dari file Excel.

    :param file_excel_path: path ke file Excel klaim
    :return: DataFrame yang sudah dibersihkan dengan Tgl. Masuk & Pulang sebagai datetime
    """
    try:
        ranap_df = pd.read_excel(file_excel_path, skiprows=3)
        ranap_df = ranap_df.dropna(thresh=10)

        # Ambil kolom penting dan rename
        ranap_df = ranap_df[[
            "No. RM", "Nama Pasien", "No. Klaim / SEP", "Tgl. Masuk", "Tgl. Pulang"
        ]]
        ranap_df = ranap_df.rename(columns={
            "No. RM": "No. RM",
            "Nama Pasien": "Nama",
            "No. Klaim / SEP": "No. SEP",
            "Tgl. Masuk": "Tgl Masuk",
            "Tgl. Pulang": "Tgl Pulang"
        })

        # Pastikan No. RM bertipe string
        ranap_df["No. RM"] = ranap_df["No. RM"].astype(int).astype(str)

        # Konversi tanggal: ubah dulu ke format Inggris
        ranap_df["Tgl Masuk"] = ranap_df["Tgl Masuk"].astype(str).apply(ubah_bulan_ke_inggris)
        ranap_df["Tgl Pulang"] = ranap_df["Tgl Pulang"].astype(str).apply(ubah_bulan_ke_inggris)

        ranap_df["Tgl Masuk"] = pd.to_datetime(ranap_df["Tgl Masuk"], errors="coerce")
        ranap_df["Tgl Pulang"] = pd.to_datetime(ranap_df["Tgl Pulang"], errors="coerce")

        return ranap_df

    except Exception as e:
        print(f"❌ Terjadi error saat membaca Excel klaim: {e}")
        return pd.DataFrame()
