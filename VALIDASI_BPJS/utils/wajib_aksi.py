import json
import os

def load_wajib_aksi():
    file_path = os.path.join(os.path.dirname(__file__), "wajib_aksi.json")
    with open(file_path, "r", encoding="utf-8") as f:
        return json.load(f)

def get_required_actions(kode_ina_cbg, ina_cbg_deskripsi=None):
    wajib_aksi = load_wajib_aksi()
    parts = kode_ina_cbg.split("-")
    prefix = parts[0]
    suffix = parts[1] if len(parts) > 1 else ""
    prefix_suffix = f"{prefix}-{suffix}"

    print(f"[DEBUG] Kode INA-CBG masuk: '{kode_ina_cbg}' (normalized: '{prefix_suffix}')")
    print(f"[DEBUG] Full keys: {list(wajib_aksi.get('full', {}).keys())}")

    # 1️⃣ Full override pakai normalized code
    if prefix_suffix in wajib_aksi.get("full", {}):
        actions = set(wajib_aksi["full"][prefix_suffix])
        print(f"[DEBUG] Ketemu di FULL override → {actions}")
    else:
        actions = set()

        # 2️⃣ Prefix rules
        if prefix in wajib_aksi.get("prefix", {}):
            actions.update(wajib_aksi["prefix"][prefix])

        # 3️⃣ Suffix rules
        if suffix in wajib_aksi.get("suffix", {}):
            actions.update(wajib_aksi["suffix"][suffix])

    # 4️⃣ Tambahkan cek_kemo kalau prefix C dan deskripsi mengandung "kemoterapi"
    if prefix == "C" and ina_cbg_deskripsi and "kemoterapi" in ina_cbg_deskripsi.lower():
        actions.add("cek_kemo")
        print(f"[DEBUG] Menambahkan 'cek_kemo' ke required_actions karena deskripsi mengandung kemoterapi")

    return list(actions)

