import os
import sys
import json
import math
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from pipeline.bungkus_smokeviz import read_uncompressed_tiff_float64

def check_flagged():
    pack_dir = r"D:\smokeviz_pack"
    data_dir = r"D:\smokeviz_sampel\data\2023"

    with open(os.path.join(pack_dir, "index.json"), "r") as f:
        idx = json.load(f)

    flagged_zero = []
    flagged_gcd = []

    for s_info in idx["shards"]:
        shard_path = os.path.join(pack_dir, s_info["shard_file"])
        with np.load(shard_path) as npz:
            flag_arr = npz["flag"]
            d_arr = npz["d"]
            x_arr = npz["x"]
            meta_list = json.loads(str(npz["meta"]))
            
            for i in range(len(meta_list)):
                for c in range(3):
                    if flag_arr[i, c] == 1:
                        item = {
                            "rel_path": meta_list[i]["rel_path"],
                            "channel": c,
                            "k": x_arr[i, :, :, c],
                            "d": int(d_arr[i, c]),
                            "meta": meta_list[i]
                        }
                        df_path = os.path.join(data_dir, meta_list[i]["rel_path"])
                        d_orig = read_uncompressed_tiff_float64(df_path)[:, :, c]
                        item["d_orig"] = d_orig
                        
                        uvals = np.unique(d_orig)
                        if len(uvals) == 1 and uvals[0] == 0:
                            flagged_zero.append(item)
                        else:
                            u_nz = uvals[uvals > 1e-9]
                            if len(u_nz) == 0:
                                flagged_zero.append(item)
                            else:
                                flagged_gcd.append(item)

    print(f"Jumlah kanal zero: {len(flagged_zero)}")
    print(f"Jumlah kanal gcd > 1: {len(flagged_gcd)}")

    # 1. Galat pada kanal zero
    zero_max_errors = []
    zero_mean_errors = []
    for it in flagged_zero:
        rec = it["k"].astype(np.float64) / float(it["d"])
        diff = np.abs(rec - it["d_orig"])
        zero_max_errors.append(np.max(diff))
        zero_mean_errors.append(np.mean(diff))

    print(f"Kanal zero (33 kanal):")
    print(f"  Max error: {max(zero_max_errors):.6e}")
    print(f"  Avg error: {np.mean(zero_mean_errors):.6e}")

    # 2. Galat pada 4 kanal gcd > 1
    print(f"\nKanal gcd > 1 (4 kanal):")
    gcd_max_list = []
    gcd_mean_list = []
    for it in flagged_gcd:
        rec = it["k"].astype(np.float64) / float(it["d"])
        diff = np.abs(rec - it["d_orig"])
        max_e = float(np.max(diff))
        mean_e = float(np.mean(diff))
        gcd_max_list.append(max_e)
        gcd_mean_list.append(mean_e)
        print(f"  Berkas: {it['rel_path']}, Ch: {it['channel']}")
        print(f"    Max error: {max_e:.6e}, Mean error: {mean_e:.6e}")
        print(f"    Nilai unik asli: {np.unique(it['d_orig'])}")

    print(f"\nRingkasan 4 kanal gcd > 1:")
    print(f"  Galat maksimum gabungan: {max(gcd_max_list):.6e}")
    print(f"  Galat rata-rata gabungan: {np.mean(gcd_mean_list):.6e}")

    # 3. Hitung kanal lossy (galat > 1e-9)
    total_channels = 7839 * 3
    lossy_channels = 0
    for it in flagged_zero:
        rec = it["k"].astype(np.float64) / float(it["d"])
        if np.max(np.abs(rec - it["d_orig"])) > 1e-9:
            lossy_channels += 1

    for it in flagged_gcd:
        rec = it["k"].astype(np.float64) / float(it["d"])
        if np.max(np.abs(rec - it["d_orig"])) > 1e-9:
            lossy_channels += 1

    print(f"\nTotal kanal BENAR-BENAR lossy (galat > 1e-9): {lossy_channels} / {total_channels} ({lossy_channels / total_channels * 100:.6f}%)")
    print(f"Syarat (c) revisi: fraksi kanal lossy <= 0.1% -> {'LULUS' if lossy_channels / total_channels <= 0.001 else 'GAGAL'}")

if __name__ == "__main__":
    check_flagged()
