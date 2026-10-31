import os
import sys
import glob
import json
import random
import shutil

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from pipeline.bungkus_smokeviz import read_uncompressed_tiff_float64

def siapkan_referensi_dan_manifest():
    data_dir = r"D:\smokeviz_sampel\data\2023"
    truth_dir = r"D:\smokeviz_sampel\truth\2023"
    ref_dir = r"D:\smokeviz_sampel_referensi"
    manifest_dir = r"D:\smokeviz_manifest"
    pack_dir = r"D:\smokeviz_pack"

    all_data_files = sorted(glob.glob(os.path.join(data_dir, "**", "*.tif"), recursive=True))
    print(f"Total berkas data float64: {len(all_data_files)}")

    # 1. 20 pasang acak seed 42
    random.seed(42)
    sample_20_indices = sorted(random.sample(range(len(all_data_files)), 20))
    sample_20_files = [all_data_files[i] for i in sample_20_indices]

    # 2. Semua pasang yang memuat 4 kanal gcd > 1
    # 4 berkas ini:
    gcd_rel_paths = [
        "Light/G16_s20232440040205_e20232440049513_33.tif",
        "Light/G18_s20231901240206_e20231901249514_2.tif",
        "Heavy/G18_s20232591330220_e20232591339528_215.tif",
        "Light/G18_s20232921200212_e20232921209520_1.tif"
    ]
    gcd_files = [os.path.join(data_dir, p.replace("/", "\\")) for p in gcd_rel_paths]

    # 3. 5 pasang yang memuat kanal semua-nol
    with open(os.path.join(pack_dir, "index.json"), "r") as f:
        idx = json.load(f)

    zero_files_pool = []
    for s_info in idx["shards"]:
        shard_path = os.path.join(pack_dir, s_info["shard_file"])
        with np.load(shard_path) as npz:
            flag_arr = npz["flag"]
            meta_list = json.loads(str(npz["meta"]))
            for i in range(len(meta_list)):
                rel = meta_list[i]["rel_path"]
                df_path = os.path.join(data_dir, rel)
                d_orig = read_uncompressed_tiff_float64(df_path)
                for c in range(3):
                    if flag_arr[i, c] == 1:
                        uvals = np.unique(d_orig[:, :, c])
                        if (len(uvals) == 1 and uvals[0] == 0) or len(uvals[uvals > 1e-9]) == 0:
                            if df_path not in zero_files_pool:
                                zero_files_pool.append(df_path)
                            break

    print(f"Kandidat berkas yang memuat kanal semua-nol: {len(zero_files_pool)}")
    # Pilih 5 pertama terurut deterministik
    zero_files_pool.sort()
    sample_zero_5_files = zero_files_pool[:5]

    # Gabungkan semua himpunan referensi unik
    ref_set = set()
    ref_sources = {}
    for f in sample_20_files:
        ref_set.add(f)
        ref_sources.setdefault(f, []).append("acak_seed_42")

    for f in gcd_files:
        ref_set.add(f)
        ref_sources.setdefault(f, []).append("gcd_gt_1")

    for f in sample_zero_5_files:
        ref_set.add(f)
        ref_sources.setdefault(f, []).append("zero_channel")

    ref_files_list = sorted(list(ref_set))
    print(f"\nTotal berkas referensi unik yang dipertahankan: {len(ref_files_list)} pasang")
    for f in ref_files_list:
        rel = os.path.relpath(f, data_dir)
        src = ", ".join(ref_sources[f])
        print(f"  - {rel} [{src}]")

    # Salin pasang referensi ke D:\smokeviz_sampel_referensi
    os.makedirs(ref_dir, exist_ok=True)
    for df in ref_files_list:
        rel = os.path.relpath(df, data_dir)
        tf = os.path.join(truth_dir, rel)

        dst_df = os.path.join(ref_dir, "data", rel)
        dst_tf = os.path.join(ref_dir, "truth", rel)
        os.makedirs(os.path.dirname(dst_df), exist_ok=True)
        os.makedirs(os.path.dirname(dst_tf), exist_ok=True)
        shutil.copy2(df, dst_df)
        shutil.copy2(tf, dst_tf)

    print(f"\nBerhasil menyalin {len(ref_files_list)} pasang float64 ke {ref_dir}.")

    # Susun daftar berkas float64 yang AKAN DIHAPUS dari D:\smokeviz_sampel
    # Berkas yang dihapus: SEMUA data float64 di D:\smokeviz_sampel\data KECUALI yang masuk ref_set?
    # Tunggu! Baca kalimat user:
    # "Pertahankan di D:\smokeviz_sampel_referensi\ dalam float64: 20 pasang acak (seed 42) PLUS semua pasang yang memuat salah satu dari 4 kanal gcd>1 PLUS 5 pasang yang memuat kanal semua-nol. Tulis manifest berkas yang akan dihapus ke D:\smokeviz_manifest\hapus_float64_2026-10-31.txt SEBELUM menghapus. Hapus berkas float64 lain hanya dari D:\smokeviz_sampel, satu per satu, sesuai manifest"
    # Artinya berkas float64 di D:\smokeviz_sampel yang dihapus adalah seluruh berkas float64 SELAIN yang dipertahankan!
    # (7.839 - len(ref_files_list) berkas).
    files_to_delete = [f for f in all_data_files if f not in ref_set]
    print(f"Jumlah berkas float64 yang akan dihapus dari D:\\smokeviz_sampel: {len(files_to_delete)}")

    os.makedirs(manifest_dir, exist_ok=True)
    manifest_path = os.path.join(manifest_dir, "hapus_float64_2026-10-31.txt")
    total_delete_bytes = 0

    with open(manifest_path, "w", encoding="utf-8") as f:
        f.write("# Manifest penghapusan berkas float64 SmokeViz 2026-10-31\n")
        f.write(f"# Total berkas yang akan dihapus: {len(files_to_delete)}\n")
        f.write(f"# Referensi yang dipertahankan di D:\\smokeviz_sampel_referensi: {len(ref_files_list)} pasang\n")
        f.write("# path_relatif\tukuran_byte\n")
        for fpath in files_to_delete:
            rel = os.path.relpath(fpath, r"D:\smokeviz_sampel")
            sz = os.path.getsize(fpath)
            total_delete_bytes += sz
            f.write(f"{rel}\t{sz}\n")

    print(f"Manifest penghapusan ditulis ke {manifest_path}")
    print(f"Total ukuran yang tercantum di manifest: {total_delete_bytes / (1024**3):.2f} GiB ({total_delete_bytes} byte)")

    return files_to_delete, ref_files_list

if __name__ == "__main__":
    import numpy as np
    siapkan_referensi_dan_manifest()
