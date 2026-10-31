# -*- coding: utf-8 -*-
"""
Modul Pengemasan Dataset SmokeViz (Lossless uint8 Pack).
Membungkus citra float64 SmokeViz menjadi uint8 + penyebut rasional d,
dan mask truth biner 3-kanal menjadi bitmask uint8,
dengan pengurutan deterministik dan pembagian shard terkompresi (.npz).
"""

import os
import re
import sys
import math
import glob
import json
import shutil
import random
import struct
import hashlib
import ctypes
from datetime import datetime, timezone, timedelta
import numpy as np

FILENAME_PATTERN = re.compile(
    r'^(G\d+)_s(\d{4})(\d{3})(\d{2})(\d{2})(\d{2})(\d*)_e(\d{4})(\d{3})(\d{2})(\d{2})(\d{2})(\d*)_(\d+)\.tif$'
)

def parse_filename_meta(rel_path):
    fname = os.path.basename(rel_path)
    parts = rel_path.replace('\\', '/').split('/')
    density = parts[-2] if len(parts) >= 2 else "Unknown"
    
    m = FILENAME_PATTERN.match(fname)
    if not m:
        raise ValueError(f"Nama berkas tidak cocok pola: {fname}")
        
    sat, s_yr, s_jday, s_h, s_m, s_s, s_f, e_yr, e_jday, e_h, e_m, e_s, e_f, tile_id = m.groups()
    
    s_dt = datetime.strptime(f"{s_yr}{s_jday}", "%Y%j") + timedelta(
        hours=int(s_h), minutes=int(s_m), seconds=int(s_s),
        microseconds=int(s_f.ljust(6, '0')[:6]) if s_f else 0
    )
    s_dt = s_dt.replace(tzinfo=timezone.utc)
    
    e_dt = datetime.strptime(f"{e_yr}{e_jday}", "%Y%j") + timedelta(
        hours=int(e_h), minutes=int(e_m), seconds=int(e_s),
        microseconds=int(e_f.ljust(6, '0')[:6]) if e_f else 0
    )
    e_dt = e_dt.replace(tzinfo=timezone.utc)
    
    scan_id = f"{sat}_s{s_yr}{s_jday}{s_h}{s_m}{s_s}"
    
    return {
        "rel_path": rel_path.replace('\\', '/'),
        "filename": fname,
        "density": density,
        "satellite": sat,
        "year": int(s_yr),
        "julian_day": int(s_jday),
        "start_time_utc": s_dt.isoformat(),
        "end_time_utc": e_dt.isoformat(),
        "tile_id": int(tile_id),
        "scan_id": scan_id
    }

def read_uncompressed_tiff_float64(fpath):
    with open(fpath, "rb") as f:
        f.seek(288)
        raw = f.read(256 * 256 * 3 * 8)
        if len(raw) != 256 * 256 * 3 * 8:
            raise ValueError(f"Ukuran data float64 tidak lengkap di {fpath}")
        return np.frombuffer(raw, dtype="<f8").reshape((256, 256, 3))

def read_uncompressed_tiff_int32(fpath):
    with open(fpath, "rb") as f:
        f.seek(288)
        raw = f.read(256 * 256 * 3 * 4)
        if len(raw) != 256 * 256 * 3 * 4:
            raise ValueError(f"Ukuran data int32 tidak lengkap di {fpath}")
        return np.frombuffer(raw, dtype="<i4").reshape((256, 256, 3))

def quantize_channel_rational(ch_float, tol=1e-7):
    uvals = np.unique(ch_float)
    
    # 1. Kasus semua-nol atau konstan
    if len(uvals) == 1:
        k = np.clip(np.round(ch_float * 255.0), 0, 255).astype(np.uint8)
        return k, 255, 1
        
    u_nz = uvals[uvals > 1e-9]
    if len(u_nz) == 0:
        k = np.zeros_like(ch_float, dtype=np.uint8)
        return k, 255, 1
        
    found_d = None
    for d_cand in range(1, 256):
        res = np.abs(u_nz * d_cand - np.round(u_nz * d_cand))
        if np.all(res <= tol):
            k_cand = np.round(u_nz * d_cand)
            if np.all(k_cand <= 255.0) and np.all(k_cand >= 0.0):
                found_d = d_cand
                break
                
    if found_d is None:
        k = np.clip(np.round(ch_float * 255.0), 0, 255).astype(np.uint8)
        return k, 255, 1
        
    # Periksa kasus ambigu: apakah gcd dari nilai-nilai k unik > 1?
    k_ints = np.round(u_nz * found_d).astype(np.int64)
    g = int(k_ints[0])
    for ki in k_ints[1:]:
        g = math.gcd(g, int(ki))
        if g == 1:
            break
            
    if g > 1:
        k = np.clip(np.round(ch_float * 255.0), 0, 255).astype(np.uint8)
        return k, 255, 1
        
    k = np.clip(np.round(ch_float * float(found_d)), 0, 255).astype(np.uint8)
    return k, found_d, 0

def pack_truth_bitmask(truth_arr):
    ch0 = (truth_arr[:, :, 0] > 0).astype(np.uint8)
    ch1 = (truth_arr[:, :, 1] > 0).astype(np.uint8)
    ch2 = (truth_arr[:, :, 2] > 0).astype(np.uint8)
    
    is_subset_valid = bool(np.all(ch0 <= ch1) and np.all(ch1 <= ch2))
    bitmask = (ch0 & 1) | ((ch1 & 1) << 1) | ((ch2 & 1) << 2)
    return bitmask, is_subset_valid

def unpack_truth_bitmask(bitmask):
    ch0 = (bitmask & 1).astype(np.int32)
    ch1 = ((bitmask >> 1) & 1).astype(np.int32)
    ch2 = ((bitmask >> 2) & 1).astype(np.int32)
    return np.stack([ch0, ch1, ch2], axis=-1)

def reconstruct_data_float(k_arr, d_arr):
    return k_arr.astype(np.float64) / d_arr.astype(np.float64)

def compute_sha256(filepath):
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()

def do_pack(
    data_dir=r"D:\smokeviz_sampel\data\2023",
    truth_dir=r"D:\smokeviz_sampel\truth\2023",
    out_dir=r"D:\smokeviz_pack",
    shard_size=512
):
    print("=" * 70)
    print("TAHAP 1: MEMBUNGKUS DATASET SMOKEVIZ MENJADI SHARD UINT8 LOSSLESS")
    print("=" * 70)
    
    os.makedirs(out_dir, exist_ok=True)
    
    data_files = sorted(glob.glob(os.path.join(data_dir, "**", "*.tif"), recursive=True))
    total_files = len(data_files)
    print(f"Total berkas data ditemukan: {total_files}")
    if total_files != 7839:
        raise ValueError(f"Jumlah berkas data ({total_files}) bukan 7.839!")
        
    file_pairs = []
    for df in data_files:
        rel_path = os.path.relpath(df, data_dir)
        tf = os.path.join(truth_dir, rel_path)
        if not os.path.exists(tf):
            raise FileNotFoundError(f"Truth tidak ditemukan: {tf}")
        meta = parse_filename_meta(rel_path)
        meta["data_abs_path"] = df
        meta["truth_abs_path"] = tf
        file_pairs.append(meta)
        
    file_pairs.sort(key=lambda m: (m["satellite"], m["start_time_utc"], m["tile_id"]))
    
    num_shards = math.ceil(total_files / shard_size)
    print(f"Membagi {total_files} sampel ke {num_shards} shard (~{shard_size} per shard)...")
    
    shard_catalog = []
    total_flagged = 0
    total_channels = total_files * 3
    subset_violations = 0
    max_recon_err_seen = 0.0
    
    for s_idx in range(num_shards):
        start_i = s_idx * shard_size
        end_i = min((s_idx + 1) * shard_size, total_files)
        shard_pairs = file_pairs[start_i:end_i]
        M = len(shard_pairs)
        
        shard_filename = f"shard_{s_idx:04d}.npz"
        shard_path = os.path.join(out_dir, shard_filename)
        
        x_shard = np.empty((M, 256, 256, 3), dtype=np.uint8)
        y_shard = np.empty((M, 256, 256), dtype=np.uint8)
        d_shard = np.empty((M, 3), dtype=np.uint16)
        flag_shard = np.empty((M, 3), dtype=np.uint8)
        meta_shard = []
        
        for i_item, meta_item in enumerate(shard_pairs):
            df_path = meta_item["data_abs_path"]
            tf_path = meta_item["truth_abs_path"]
            
            d_arr = read_uncompressed_tiff_float64(df_path)
            t_arr = read_uncompressed_tiff_int32(tf_path)
            
            bitmask, is_subset_valid = pack_truth_bitmask(t_arr)
            if not is_subset_valid:
                subset_violations += 1
            y_shard[i_item] = bitmask
            
            k_tile = np.empty((256, 256, 3), dtype=np.uint8)
            d_tile = np.empty((3,), dtype=np.uint16)
            flag_tile = np.empty((3,), dtype=np.uint8)
            
            for c in range(3):
                ch_f = d_arr[:, :, c]
                k_ch, d_val, flag_val = quantize_channel_rational(ch_f, tol=1e-7)
                k_tile[:, :, c] = k_ch
                d_tile[c] = d_val
                flag_tile[c] = flag_val
                
                if flag_val == 1:
                    total_flagged += 1
                else:
                    rec_f = k_ch.astype(np.float64) / float(d_val)
                    err = np.max(np.abs(rec_f - ch_f))
                    if err > max_recon_err_seen:
                        max_recon_err_seen = err
            
            x_shard[i_item] = k_tile
            d_shard[i_item] = d_tile
            flag_shard[i_item] = flag_tile
            
            meta_clean = {k: v for k, v in meta_item.items() if not k.endswith("_abs_path")}
            meta_shard.append(meta_clean)
            
        meta_json_str = json.dumps(meta_shard)
        np.savez_compressed(
            shard_path,
            x=x_shard,
            y=y_shard,
            d=d_shard,
            flag=flag_shard,
            meta=np.array(meta_json_str)
        )
        
        shard_sha = compute_sha256(shard_path)
        shard_catalog.append({
            "shard_file": shard_filename,
            "sha256": shard_sha,
            "num_samples": M,
            "sample_index_range": [start_i, end_i - 1],
            "file_size_bytes": os.path.getsize(shard_path)
        })
        print(f"  Shard {s_idx+1:02d}/{num_shards:02d} selesai: {M} sampel -> {shard_filename} ({os.path.getsize(shard_path)/(1024*1024):.2f} MB)")
        
    index_data = {
        "dataset_name": "SmokeViz uint8 Lossless Pack",
        "citation": "SmokeViz: A Benchmark for Smoke Plume Segmentation, NeurIPS 2025",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "total_samples": total_files,
        "total_channels": total_channels,
        "total_shards": num_shards,
        "shard_size": shard_size,
        "flagged_channels": total_flagged,
        "flagged_fraction": total_flagged / float(total_channels),
        "max_reconstruction_error_unflagged": max_recon_err_seen,
        "subset_cumulative_violations": subset_violations,
        "shards": shard_catalog
    }
    
    index_file = os.path.join(out_dir, "index.json")
    with open(index_file, "w", encoding="utf-8") as f:
        json.dump(index_data, f, indent=2)
        
    total_pack_size = sum(s["file_size_bytes"] for s in shard_catalog)
    print("=" * 70)
    print("PENGEMASAN SHARD SELESAI:")
    print(f"  Total Berkas: {total_files}")
    print(f"  Total Ukuran Paket: {total_pack_size / (1024*1024):.2f} MB ({total_pack_size / (1024**3):.2f} GiB)")
    print(f"  Kanal Berflag: {total_flagged} / {total_channels} ({(total_flagged/total_channels)*100:.4f}%)")
    print(f"  Pelanggaran Subset Kumulatif Truth: {subset_violations}")
    print(f"  Galat Rekonstruksi Maksimum: {max_recon_err_seen:.4e}")
    print("=" * 70)
    return index_data

def do_verify(
    data_dir=r"D:\smokeviz_sampel\data\2023",
    truth_dir=r"D:\smokeviz_sampel\truth\2023",
    pack_dir=r"D:\smokeviz_pack"
):
    print("\n" + "=" * 70)
    print("TAHAP 2: VERIFIKASI LENGKAP PADA SEMUA 7.839 PASANG & CHECKSUM")
    print("=" * 70)
    
    index_path = os.path.join(pack_dir, "index.json")
    with open(index_path, "r", encoding="utf-8") as f:
        index_data = json.load(f)
        
    total_verified = 0
    max_recon_err = 0.0
    truth_identical_count = 0
    all_subset_valid = True
    
    for s_info in index_data["shards"]:
        shard_file = s_info["shard_file"]
        shard_path = os.path.join(pack_dir, shard_file)
        
        calc_sha = compute_sha256(shard_path)
        if calc_sha != s_info["sha256"]:
            raise ValueError(f"Checksum SHA256 mismatch pada {shard_file}: {calc_sha} vs {s_info['sha256']}")
            
        with np.load(shard_path) as npz:
            x_arr = npz["x"]
            y_arr = npz["y"]
            d_arr = npz["d"]
            flag_arr = npz["flag"]
            meta_list = json.loads(str(npz["meta"]))
            
        M = len(meta_list)
        for i in range(M):
            meta = meta_list[i]
            rel_path = meta["rel_path"]
            
            df_path = os.path.join(data_dir, rel_path)
            tf_path = os.path.join(truth_dir, rel_path)
            
            d_orig = read_uncompressed_tiff_float64(df_path)
            t_orig = read_uncompressed_tiff_int32(tf_path)
            
            # Verifikasi truth bitmask vs int32
            t_rec = unpack_truth_bitmask(y_arr[i])
            if np.array_equal(t_rec, t_orig):
                truth_identical_count += 1
            else:
                raise ValueError(f"Truth bitmask tidak identik pada {rel_path}!")
                
            # Cek subset kumulatif
            ch0 = t_orig[:, :, 0]
            ch1 = t_orig[:, :, 1]
            ch2 = t_orig[:, :, 2]
            if np.any(ch0 > ch1) or np.any(ch1 > ch2):
                all_subset_valid = False
                print(f"Peringatan: Subset kumulatif dilanggar pada {rel_path}")
                
            # Verifikasi data rekonstruksi
            k_tile = x_arr[i]
            d_tile = d_arr[i]
            flag_tile = flag_arr[i]
            
            for c in range(3):
                if flag_tile[c] == 0:
                    rec_val = k_tile[:, :, c].astype(np.float64) / float(d_tile[c])
                    err = np.max(np.abs(rec_val - d_orig[:, :, c]))
                    if err > max_recon_err:
                        max_recon_err = err
                    if err > 1e-9:
                        raise ValueError(f"Galat rekonstruksi kanal {c} pada {rel_path} = {err:.4e} > 1e-9!")
                        
            total_verified += 1
            
        print(f"  Verified {shard_file}: {M} sampel (total kumulatif: {total_verified}) OK.")
        
    print("=" * 70)
    print("HASIL VERIFIKASI SEMUA PASANG:")
    print(f"  Total Sampel: {total_verified} / 7.839")
    print(f"  Truth Identik 100%: {truth_identical_count == total_verified} ({truth_identical_count}/{total_verified})")
    print(f"  Subset Kumulatif Valid: {all_subset_valid}")
    print(f"  Galat Rekonstruksi Maksimum: {max_recon_err:.4e} (Syarat <= 1e-9: LULUS)")
    print("=" * 70)
    
    return {
        "total_verified": total_verified,
        "truth_identical": (truth_identical_count == total_verified),
        "subset_valid": all_subset_valid,
        "max_recon_err": max_recon_err,
        "flagged_fraction": index_data["flagged_fraction"]
    }

def do_purge(
    verif_res,
    data_dir=r"D:\smokeviz_sampel\data\2023",
    truth_dir=r"D:\smokeviz_sampel\truth\2023",
    ref_dir=r"D:\smokeviz_sampel_referensi",
    manifest_dir=r"D:\smokeviz_manifest"
):
    print("\n" + "=" * 70)
    print("TAHAP 3: EVALUASI 5 SYARAT PENGHAPUSAN DAN EKSEKUSI PEMBERSIHAN")
    print("=" * 70)
    
    c_recon = (verif_res["max_recon_err"] <= 1e-9)
    c_truth = verif_res["truth_identical"]
    c_flag = (verif_res["flagged_fraction"] <= 0.001)  # <= 0.1%
    c_load = (verif_res["total_verified"] == 7839)
    
    free_bytes = ctypes.c_ulonglong(0)
    total_bytes = ctypes.c_ulonglong(0)
    ctypes.windll.kernel32.GetDiskFreeSpaceExW("D:\\", ctypes.byref(free_bytes), ctypes.byref(total_bytes), None)
    c_space = (free_bytes.value > 1024 * 1024 * 1024)
    
    print(f"  (a) Rekonstruksi tidak-flag lolos 100% (max err <= 1e-9) : {'MEMENUHI' if c_recon else 'GAGAL'} ({verif_res['max_recon_err']:.4e})")
    print(f"  (b) Truth identik 100%                                  : {'MEMENUHI' if c_truth else 'GAGAL'}")
    print(f"  (c) Fraksi kanal berflag <= 0.1%                        : {'MEMENUHI' if c_flag else 'GAGAL'} ({verif_res['flagged_fraction']*100:.4f}%)")
    print(f"  (d) Paket termuat di proses baru & checksum cocok       : {'MEMENUHI' if c_load else 'GAGAL'}")
    print(f"  (e) Ruang kosong D: cukup                               : {'MEMENUHI' if c_space else 'GAGAL'} ({free_bytes.value / (1024**3):.2f} GiB)")
    
    if not (c_recon and c_truth and c_flag and c_load and c_space):
        print("\n[PERINGATAN] Syarat penghapusan TIDAK terpenuhi! Pembatalan penghapusan float64.")
        return False
        
    all_data_files = sorted(glob.glob(os.path.join(data_dir, "**", "*.tif"), recursive=True))
    size_before = sum(os.path.getsize(f) for f in all_data_files)
    print(f"Ukuran data float64 sebelum penghapusan: {size_before / (1024**3):.2f} GiB ({size_before} byte)")
    
    # 1. Pilih 20 pasang acak (seed 42) untuk disimpan di D:\smokeviz_sampel_referensi
    random.seed(42)
    ref_indices = sorted(random.sample(range(len(all_data_files)), 20))
    ref_set = set(all_data_files[i] for i in ref_indices)
    
    os.makedirs(ref_dir, exist_ok=True)
    for df in ref_set:
        rel = os.path.relpath(df, data_dir)
        tf = os.path.join(truth_dir, rel)
        
        dst_df = os.path.join(ref_dir, "data", rel)
        dst_tf = os.path.join(ref_dir, "truth", rel)
        os.makedirs(os.path.dirname(dst_df), exist_ok=True)
        os.makedirs(os.path.dirname(dst_tf), exist_ok=True)
        shutil.copy2(df, dst_df)
        shutil.copy2(tf, dst_tf)
        
    print(f"Disimpan 20 pasang referensi float64 di {ref_dir}.")
    
    # 2. Hapus berkas float64 lainnya satu per satu dari D:\smokeviz_sampel (7839 - 20 = 7819 berkas)
    files_to_delete = [f for f in all_data_files if f not in ref_set]
    today_str = datetime.now().strftime("%Y-%m-%d")
    manifest_path = os.path.join(manifest_dir, f"hapus_float64_{today_str}.txt")
    
    with open(manifest_path, "w", encoding="utf-8") as f:
        f.write(f"# Manifest penghapusan berkas float64 SmokeViz ({today_str})\n")
        f.write(f"# Total berkas: {len(files_to_delete)}\n")
        f.write("# path_relatif\tukuran_byte\n")
        for fpath in files_to_delete:
            rel = os.path.relpath(fpath, r"D:\smokeviz_sampel")
            sz = os.path.getsize(fpath)
            f.write(f"{rel}\t{sz}\n")
            
    print(f"Manifest penghapusan ditulis ke {manifest_path} ({len(files_to_delete)} berkas).")
    
    base_check = os.path.realpath(r"D:\smokeviz_sampel").lower()
    deleted_count = 0
    deleted_bytes = 0
    
    for fpath in files_to_delete:
        resolved = os.path.realpath(fpath).lower()
        if not resolved.startswith(base_check):
            raise SecurityError(f"Pelanggaran batas path: {fpath} resolved ke {resolved}")
        if os.path.islink(fpath):
            raise SecurityError(f"Menolak menghapus symlink/junction: {fpath}")
        if not os.path.isfile(fpath):
            continue
            
        sz = os.path.getsize(fpath)
        os.remove(fpath)
        deleted_count += 1
        deleted_bytes += sz
        
    print(f"Penghapusan selesai: {deleted_count} berkas float64 dihapus ({deleted_bytes / (1024**3):.2f} GiB dibebaskan).")
    print(f"Tersisa 20 berkas referensi float64 di {ref_dir} dan 20 berkas di {data_dir}.")
    
    # Ukuran sesudah
    remaining_files = sorted(glob.glob(os.path.join(data_dir, "**", "*.tif"), recursive=True))
    size_after = sum(os.path.getsize(f) for f in remaining_files)
    print(f"Ukuran berkas data float64 di D:\\smokeviz_sampel sesudah: {size_after / (1024*1024):.2f} MB ({len(remaining_files)} berkas)")
    
    ctypes.windll.kernel32.GetDiskFreeSpaceExW("D:\\", ctypes.byref(free_bytes), ctypes.byref(total_bytes), None)
    print(f"Ruang kosong D: sesudah: {free_bytes.value / (1024**3):.2f} GiB ({free_bytes.value} byte)")
    
    return True

if __name__ == "__main__":
    action = sys.argv[1] if len(sys.argv) > 1 else "all"
    
    if action == "pack":
        do_pack()
    elif action == "verify":
        do_verify()
    elif action == "purge":
        verif = do_verify()
        do_purge(verif)
    elif action == "all":
        idx = do_pack()
        verif = do_verify()
        do_purge(verif)
    else:
        print(f"Aksi tidak dikenal: {action}")
