import json

def load_combined_mapping(file_path='utils/combined_mapping.json'):
    with open(file_path, 'r') as f:
        data = json.load(f)
    return data.get("rule_mapping", {}), data.get("fallback_mapping", {})

def resolve_checks(kode_ina_cbg, rule_mapping, fallback_mapping, ina_cbg_deskripsi=None):
    if not kode_ina_cbg:
        return []

    prefix = kode_ina_cbg[0].upper()
    suffix = None
    parts = kode_ina_cbg.split("-")
    if len(parts) > 1:
        suffix = parts[1]

    # Ambil actions berdasarkan prefix dan suffix dari rule_mapping atau fallback_mapping
    actions = []
    if prefix in rule_mapping:
        rule_for_prefix = rule_mapping[prefix]
        if suffix and suffix in rule_for_prefix:
            actions = rule_for_prefix[suffix].copy()
        else:
            actions = rule_for_prefix.get("default", []).copy()
    else:
        if suffix and suffix in fallback_mapping:
            actions = fallback_mapping[suffix].copy()
        else:
            actions = fallback_mapping.get("default", []).copy()

    # Debug print
    print(f"[DEBUG] resolve_checks: prefix={prefix}, suffix={suffix}, initial_actions={actions}")

    # Cek apakah sudah ada cek_pa dalam actions
    existing_cek_pa = any(
        (a == "cek_pa") or (isinstance(a, dict) and a.get("action") == "cek_pa")
        for a in actions
    )

    # Tambahkan cek_pa jika belum ada, berdasarkan aturan prefix dan suffix
    if not existing_cek_pa:
        if prefix == "C":
            actions.append({"action": "cek_pa", "mode": "carcinoma"})
            print(f"[DEBUG] Menambahkan cek_pa mode carcinoma untuk prefix C")
        elif suffix == "4" or (ina_cbg_deskripsi and "tumor" in ina_cbg_deskripsi.lower()):
            actions.append({"action": "cek_pa", "mode": "malignan"})
            print(f"[DEBUG] Menambahkan cek_pa mode malignan karena suffix 4 atau ada kata tumor di deskripsi")
        # Tambahkan cek_kemo hanya kalau prefix C + deskripsi mengandung kemoterapi
        if prefix == "C" and ina_cbg_deskripsi and "kemoterapi" in ina_cbg_deskripsi.lower():
            actions_as_str = [a if isinstance(a, str) else a.get("action") for a in actions]
            if "cek_kemo" not in actions_as_str:
                print(f"[DEBUG] Prefix: {prefix}, INA-CBG: {kode_ina_cbg}, Deskripsi: '{ina_cbg_deskripsi}' -> Menambahkan cek_kemo")
                actions.append("cek_kemo")

    return actions



