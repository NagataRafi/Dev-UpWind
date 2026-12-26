# -*- coding: utf-8 -*-
"""
Modul Pembuat Dataset Tanpa Label (P3a) untuk Model Segmentasi Asap Himawari.
Sesuai PRD.md P3a dan pedoman verifikasi fisik Upwind:
1. Resampling semua band ke grid bersama 1 km (0.01 derajat):
   - Band kasar 2 km (R20): Bilinear
   - Band halus 0.5 km (R05, B03 Himawari-9): Area-averaging (BOX)
   - Band 1 km (R10): Bilinear
2. Tumpukan 15 kanal fitur satelit dalam SATUAN FISIK MURNI:
   - Kanal optik B01, B02, B03, B04: Reflektansi TOA / Albedo fisik murni [c' * (Count * gain + offset)]
   - Kanal inframerah B07, B13: Brightness Temperature dalam Kelvin [K]
   - TANPA peregangan data-dependen / min-max clipping lokal di berkas npz.
3. Metadata lengkap per potongan:
   - Resolusi sumber riil per kanal per bingkai (R05 / R10 / R20)
   - Offset baris dan kolom (row_offset, col_offset) serta grid_shape untuk mosaicing
   - Opsi eksperimen b03_efektif ("native" [default] atau "r20_ekuivalen")
   - Sudut zenit surya (SZA) dan status daylight (SZA < 85 deg)
   - Topeng awan dingin biner (TB13 < 265 K pada t0)
4. Pemotongan 256x256 sistem tumpang tindih (overlap 100% piksel valid, tanpa padding).
"""

import os
import sys
import re
import math
import json
import time
import numpy as np
from PIL import Image
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config import DATA_ROOT
from unduh_pilot_8_adegan import PILOT_SCENES
from olah_himawari_fm1 import baca_hsd, tb_ir, potong_lalo
from penjaga_kotak import penjaga_kotak
from navigasi_ahi import resampel_ke_grid, penjaga_grid_rektifikasi

DATASET_DIR = os.path.join(DATA_ROOT, "dataset_p3a")

def hitung_sudut_zenit_surya(dt_utc, lat, lon):
    """
    Menghitung sudut zenit matahari (Solar Zenith Angle / SZA dalam derajat)
    berdasarkan algoritma NOAA Solar Calculator / Spencer (1971).
    Daylight dinyatakan True bila SZA < 85 derajat (matahari di atas ufuk).
    """
    doy = dt_utc.timetuple().tm_yday
    jam = dt_utc.hour + dt_utc.minute / 60.0 + dt_utc.second / 3600.0
    gamma = 2.0 * math.pi / 365.0 * (doy - 1 + (jam - 12.0) / 24.0)
    eqtime = 229.18 * (0.000075 + 0.001868 * math.cos(gamma) - 0.032077 * math.sin(gamma)
                       - 0.014615 * math.cos(2 * gamma) - 0.040849 * math.sin(2 * gamma))
    decl = (0.006918 - 0.399912 * math.cos(gamma) + 0.070257 * math.sin(gamma)
            - 0.006758 * math.cos(2 * gamma) + 0.000907 * math.sin(2 * gamma)
            - 0.002697 * math.cos(3 * gamma) + 0.00148 * math.sin(3 * gamma))
    tst = jam * 60.0 + eqtime + 4.0 * lon
    ha_rad = math.radians(tst / 4.0 - 180.0)
    lat_rad = math.radians(lat)
    cos_sza = math.sin(lat_rad) * math.sin(decl) + math.cos(lat_rad) * math.cos(decl) * math.cos(ha_rad)
    cos_sza = max(-1.0, min(1.0, cos_sza))
    sza = math.degrees(math.acos(cos_sza))
    return sza, sza < 85.0

# Definisi kotak dan ukuran grid bersama 1 km (0.01 derajat per piksel)
KOTAK_GRID = {
    "kalteng": {
        "bbox": (-0.2, -4.8, 109.8, 116.2), # latN, latS, lonW, lonE (4.6 deg x 6.4 deg)
        "grid_shape": (460, 640),            # (H, W) pada 0.01 deg/px (~1 km)
        "slices": [
            # 2 baris x 3 kolom = 6 potongan 256x256 (overlap: baris 52 px, kolom 64 px)
            (0, 256, 0, 256),
            (0, 256, 192, 448),
            (0, 256, 384, 640),
            (204, 460, 0, 256),
            (204, 460, 192, 448),
            (204, 460, 384, 640),
        ]
    },
    "riau": {
        "bbox": (2.4, -2.6, 97.5, 106.5),   # latN, latS, lonW, lonE (5.0 deg x 9.0 deg)
        "grid_shape": (500, 900),            # (H, W) pada 0.01 deg/px (~1 km)
        "slices": [
            # 2 baris x 4 kolom = 8 potongan 256x256 (overlap: baris 12 px, kolom 42/40 px)
            (0, 256, 0, 256),
            (0, 256, 214, 470),
            (0, 256, 428, 684),
            (0, 256, 644, 900),
            (244, 500, 0, 256),
            (244, 500, 214, 470),
            (244, 500, 428, 684),
            (244, 500, 644, 900),
        ]
    }
}

KANAL_DESKRIPSI = [
    "t0_B01_albedo",
    "t0_B02_albedo",
    "t0_B03_albedo",
    "t0_B04_albedo",
    "t0_B07_TB_kelvin",
    "t0_B13_TB_kelvin",
    "tm10_B03_albedo",
    "tm10_B04_albedo",
    "tm10_B13_TB_kelvin",
    "tm30_B03_albedo",
    "tm30_B04_albedo",
    "tm30_B13_TB_kelvin",
    "tm40_B03_albedo",
    "tm40_B04_albedo",
    "tm40_B13_TB_kelvin",
]

# Skema perluasan offline S1 (28 kanal): menambah B05 (1,6 um), B06 (2,3 um),
# B14 (11,2 um), B15 (12,4 um) pada t0 serta B05, B07, B15 pada beda-waktu
# t-10, t-30, t-40 untuk split-window (B13-B15, B13-B14, B14-B15) dan fase awan.
# Tidak mengubah default v1_15 maupun pipeline produksi / jalankan_terkini.py.
KANAL_DESKRIPSI_V2 = [
    "t0_B01_albedo",
    "t0_B02_albedo",
    "t0_B03_albedo",
    "t0_B04_albedo",
    "t0_B05_albedo",
    "t0_B06_albedo",
    "t0_B07_TB_kelvin",
    "t0_B13_TB_kelvin",
    "t0_B14_TB_kelvin",
    "t0_B15_TB_kelvin",
    "tm10_B03_albedo",
    "tm10_B04_albedo",
    "tm10_B05_albedo",
    "tm10_B07_TB_kelvin",
    "tm10_B13_TB_kelvin",
    "tm10_B15_TB_kelvin",
    "tm30_B03_albedo",
    "tm30_B04_albedo",
    "tm30_B05_albedo",
    "tm30_B07_TB_kelvin",
    "tm30_B13_TB_kelvin",
    "tm30_B15_TB_kelvin",
    "tm40_B03_albedo",
    "tm40_B04_albedo",
    "tm40_B05_albedo",
    "tm40_B07_TB_kelvin",
    "tm40_B13_TB_kelvin",
    "tm40_B15_TB_kelvin",
]

BAND_REFLEKTAN = (1, 2, 3, 4, 5, 6)


def bangun_urutan_kanal(t_0, t_m10, t_m30, t_m40, skema_kanal="v1_15"):
    """Mengembalikan (urutan_kanal[(time_str, band)], nama_kanal_list) untuk skema terpilih."""
    if skema_kanal == "v1_15":
        urutan = [
            (t_0, 1), (t_0, 2), (t_0, 3), (t_0, 4), (t_0, 7), (t_0, 13),
            (t_m10, 3), (t_m10, 4), (t_m10, 13),
            (t_m30, 3), (t_m30, 4), (t_m30, 13),
            (t_m40, 3), (t_m40, 4), (t_m40, 13),
        ]
        return urutan, list(KANAL_DESKRIPSI)
    if skema_kanal == "v2_28":
        urutan = [
            (t_0, 1), (t_0, 2), (t_0, 3), (t_0, 4), (t_0, 5), (t_0, 6),
            (t_0, 7), (t_0, 13), (t_0, 14), (t_0, 15),
            (t_m10, 3), (t_m10, 4), (t_m10, 5), (t_m10, 7), (t_m10, 13), (t_m10, 15),
            (t_m30, 3), (t_m30, 4), (t_m30, 5), (t_m30, 7), (t_m30, 13), (t_m30, 15),
            (t_m40, 3), (t_m40, 4), (t_m40, 5), (t_m40, 7), (t_m40, 13), (t_m40, 15),
        ]
        return urutan, list(KANAL_DESKRIPSI_V2)
    raise ValueError(f"skema_kanal tidak dikenal: {skema_kanal!r}. Pilih 'v1_15' atau 'v2_28'.")

def muat_satu_berkas_band(arg):
    folder, time_str, band = arg
    pola = rf"_B{band:02d}_FLDK_[RR]\d\d_S\d+\.DAT\.bz2$"
    paths = [
        os.path.join(folder, f) for f in os.listdir(folder)
        if re.search(pola, f) and f"_{time_str}_" in f
    ]
    if not paths:
        return (time_str, band, None, None, None)
        
    byres = {}
    for p in paths:
        m = re.search(rf"_B{band:02d}_FLDK_(R\d\d)_S\d+\.DAT\.bz2$", p)
        if m:
            byres.setdefault(m.group(1), []).append(p)
    if not byres:
        return (time_str, band, None, None, None)
        
    # Prioritas resolusi tajam: R05 > R10 > R20
    for pref in ["R05", "R10", "R20"]:
        if pref in byres and len(byres[pref]) > 0:
            res = pref
            break
    else:
        res = max(byres, key=lambda r: len(byres[r]))
    paths = byres[res]
    
    infos, tiles = [], []
    for p in paths:
        i, a = baca_hsd(p)
        infos.append(i)
        tiles.append((int(i["seg_first_line"] or 0), a))
    tiles.sort(key=lambda t: t[0])
    
    info = dict(infos[0])
    info["line0"] = (tiles[0][0] - 1) if int(info["seg_total"] or 1) > 1 else None
    info["lines"] = sum(t[1].shape[0] for t in tiles)
    plane = tiles[0][1] if len(tiles) == 1 else np.vstack([t[1] for t in tiles])
    
    return (time_str, band, info, plane, res)

def saring_sentinel(info, counts):
    """Piksel sentinel header -> NaN + jumlah, tanpa mengubah piksel valid.

    Header HSD melaporkan nilai sentinel:
    - count_value_outside_scan_pixels = 65534 (di luar bidang sapu)
    - count_value_error_pixels = 65535 (galat pembacaan)
    Batas saring = minimum dari nilai sentinel yang tersedia di header.
    Mengembalikan (counts_float32_dengan_NaN, jumlah_piksel_sentinel).
    """
    ambang = [float(info[k]) for k in ("count_out", "count_err")
              if info.get(k) not in (None, 0)]
    if not ambang:
        return counts.astype(np.float32), 0
    batas = min(ambang)
    c = counts.astype(np.float32)
    mask = c >= batas
    c[mask] = np.nan
    return c, int(mask.sum())


def proses_satu_adegan(sc, out_dir, b03_efektif="native", skema_kanal="v1_15",
                       region_filter=None, raw_dir=None):
    sid = sc["id"]
    sat = sc["sat"]
    base_raw = raw_dir if raw_dir is not None else DATA_ROOT
    folder = os.path.join(base_raw, sat, sid)
    kt = sc["key_time"]
    ctx_times = sc["context_times"] # [t-40, t-30, t-10]
    date_str = sc["date"].replace("/", "-")

    t_0 = kt
    t_m10, t_m30, t_m40 = ctx_times[2], ctx_times[1], ctx_times[0]

    urutan_kanal, nama_kanal_list = bangun_urutan_kanal(t_0, t_m10, t_m30, t_m40, skema_kanal=skema_kanal)
    n_kanal = len(urutan_kanal)

    print(f"\n[MEMPROSES ADEGAN] {sid} (Key: {kt} UTC, Konteks: {ctx_times}, Satelit: {sat}, Mode B03: {b03_efektif}, Skema: {skema_kanal} [{n_kanal} ch])", flush=True)
    t0_benchmark = time.time()

    pekerjaan_muat = [(folder, t_str, b) for (t_str, b) in urutan_kanal]

    loaded_bands = {}
    # max_workers 2: 6 thread bz2.decompress 11000x11000 float16 memicu
    # MemoryError di laptop-1 (MemoryError tercatat build v3, 31 Okt 2026).
    with ThreadPoolExecutor(max_workers=2) as ex:
        for t_str, b, info, plane, res in ex.map(muat_satu_berkas_band, pekerjaan_muat):
            if info is not None:
                loaded_bands[(t_str, b)] = (info, plane, res)

    print(f"  Pemuatan {len(loaded_bands)}/{n_kanal} band selesai dalam {time.time() - t0_benchmark:.1f}s", flush=True)
    if len(loaded_bands) < n_kanal:
        print(f"  ! PERINGATAN: Adegan {sid} kekurangan band! Hanya {len(loaded_bands)}/{n_kanal} band.", flush=True)
        return []

    hasil_patches = []

    # Simpan peta resolusi sumber per kanal
    source_res_map = {}
    for (t_str, b), ch_name in zip(urutan_kanal, nama_kanal_list):
        _, _, r_src = loaded_bands[(t_str, b)]
        source_res_map[ch_name] = r_src

    target_regions = set(region_filter) if region_filter is not None else set(KOTAK_GRID.keys())
    for reg_id, g_info in KOTAK_GRID.items():
        if reg_id not in target_regions:
            continue
        ltu, lsl, loB, loT = g_info["bbox"]
        H_target, W_target = g_info["grid_shape"]

        # Resampling seluruh kanal ke grid bersama 1 km (H_target, W_target)
        kanals_resampled = []
        crop_t0_b13 = None
        sentinel_crop = {}

        for (t_str, b), nama_kanal in zip(urutan_kanal, nama_kanal_list):
            info, plane, res = loaded_bands[(t_str, b)]
            # Potong dengan margin +-0.5 deg lalu rektifikasi per piksel via navigasi_ahi
            box, sub = potong_lalo(info, plane, ltu + 0.5, lsl - 0.5, loB - 0.5, loT + 0.5)
            l0_m, _, c0_m, _ = box
            info_sub = dict(info)
            info_sub["line0"] = float(info.get("line0") or 0.0) + l0_m
            info_sub["coff"] = float(info["coff"]) - c0_m
            info_sub["lines"], info_sub["cols"] = sub.shape

            penjaga_grid_rektifikasi(info_sub, (H_target, W_target), (ltu, lsl, loB, loT),
                                     ambang_deg=1e-3,
                                     label="%s %s B%02d" % (sid, t_str, b))
            sub, n_sentinel = saring_sentinel(info_sub, sub)
            sentinel_crop[nama_kanal] = n_sentinel

            # Konversi nilai fisik murni (B01-B06 reflektansi, B07/B13/B14/B15 suhu kecerahan K)
            if b in BAND_REFLEKTAN:
                rad = sub.astype(np.float32) * float(info_sub["gain"]) + float(info_sub["off"])
                c_prime = float(info_sub.get("c_prime", 0.0) or 0.0)
                val_arr = np.maximum(0.0, rad * c_prime).astype(np.float32)
            else:
                val_arr = tb_ir(info_sub, sub).astype(np.float32)

            if b == 3 and b03_efektif == "r20_ekuivalen" and res in ("R05", "R10"):
                h_2km, w_2km = max(1, H_target // 2), max(1, W_target // 2)
                g_2km = resampel_ke_grid(info_sub, val_arr, (ltu, lsl, loB, loT), (h_2km, w_2km), metode="area")
                grid_val = np.asarray(
                    Image.fromarray(g_2km).resize((W_target, H_target), Image.Resampling.BILINEAR),
                    dtype=np.float32,
                )
            else:
                metode_r = "area" if res == "R05" else "bilinear"
                grid_val = resampel_ke_grid(info_sub, val_arr, (ltu, lsl, loB, loT), (H_target, W_target), metode=metode_r)

            if (t_str, b) == (t_0, 13):
                crop_t0_b13 = grid_val

            kanals_resampled.append(grid_val)
            
        stack_penuh = np.stack(kanals_resampled, axis=0) # Shape: (15, H_target, W_target)
        
        # Hitung topeng awan dingin pada t0 kanal 13 (TB13 < 265 K)
        topeng_awan_penuh = (crop_t0_b13 < 265.0).astype(np.uint8) # Shape: (H_target, W_target)
        
        # Pemotongan ke ukuran 256x256 (overlap murni)
        for p_idx, (r0, r1, c0, c1) in enumerate(g_info["slices"]):
            patch_feat = stack_penuh[:, r0:r1, c0:c1].copy() # Shape: (15, 256, 256)
            patch_mask = topeng_awan_penuh[r0:r1, c0:c1].copy() # Shape: (256, 256)
            
            cloud_fraction = float(np.mean(patch_mask))
            
            dlat = (ltu - lsl) / H_target
            dlon = (loT - loB) / W_target
            patch_lat_n = round(ltu - r0 * dlat, 4)
            patch_lat_s = round(ltu - r1 * dlat, 4)
            patch_lon_w = round(loB + c0 * dlon, 4)
            patch_lon_e = round(loB + c1 * dlon, 4)
            
            patch_lat_c = (patch_lat_n + patch_lat_s) / 2.0
            patch_lon_c = (patch_lon_w + patch_lon_e) / 2.0
            dt_key = datetime.strptime(f"{date_str} {kt}", "%Y-%m-%d %H%M").replace(tzinfo=timezone.utc)
            sza_deg, is_daylight = hitung_sudut_zenit_surya(dt_key, patch_lat_c, patch_lon_c)
            
            patch_id = f"patch_{sid}_{reg_id}_p{p_idx:02d}"
            out_file = os.path.join(out_dir, f"{patch_id}.npz")
            
            meta = {
                "patch_id": patch_id,
                "scene_id": sid,
                "sat": sat,
                "date": date_str,
                "key_time_utc": kt,
                "region": reg_id,
                "patch_idx": p_idx,
                "row_offset": r0,
                "col_offset": c0,
                "row_slice": [r0, r1],
                "col_slice": [c0, c1],
                "patch_size": [r1 - r0, c1 - c0],
                "grid_shape": [H_target, W_target],
                "bbox": [patch_lon_w, patch_lat_s, patch_lon_e, patch_lat_n],
                "cloud_fraction": round(cloud_fraction, 4),
                "solar_zenith_angle": round(float(sza_deg), 2),
                "daylight": bool(is_daylight),
                "source_resolutions": source_res_map,
                "sentinel_crop": sentinel_crop,
                "b03_efektif": b03_efektif,
                "skema_kanal": skema_kanal,
                "shape": list(patch_feat.shape),
                "channels": nama_kanal_list
            }
            
            np.savez_compressed(
                out_file,
                features=patch_feat,
                cloud_mask=patch_mask,
                solar_zenith_angle=np.float32(sza_deg),
                daylight=np.bool_(is_daylight),
            )
            hasil_patches.append(meta)
            
    return hasil_patches

def buat_seluruh_dataset(out_dir=None, b03_efektif="native"):
    if out_dir is None:
        out_dir = DATASET_DIR
    os.makedirs(out_dir, exist_ok=True)
    
    print("=" * 70)
    print(f"PEMBUAT DATASET TANPA LABEL UPWIND (P3a - SATUAN FISIK MURNI)")
    print(f"Direktori Keluaran: {out_dir}")
    print(f"Mode B03 Efektif  : {b03_efektif}")
    print("=" * 70)
    
    semua_meta = []
    t_mulai = time.time()
    
    for sc in PILOT_SCENES:
        meta_patches = proses_satu_adegan(sc, out_dir, b03_efektif=b03_efektif)
        semua_meta.extend(meta_patches)
        
    index_file = os.path.join(out_dir, "dataset_index.json")
    with open(index_file, "w", encoding="utf-8") as f:
        json.dump(semua_meta, f, indent=2, ensure_ascii=False)
        
    print("\n" + "=" * 70)
    print(f"DATASET SELESAI DIBUAT DALAM {time.time() - t_mulai:.1f} DETIK")
    print(f"Total Potongan Berhasil : {len(semua_meta)}")
    print(f"Berkas Indeks Tersimpan : {index_file}")
    print("=" * 70)
    return semua_meta

if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "native"
    target = sys.argv[2] if len(sys.argv) > 2 else os.path.join(DATA_ROOT, "dataset_p3a_v2")
    buat_seluruh_dataset(out_dir=target, b03_efektif=mode)
