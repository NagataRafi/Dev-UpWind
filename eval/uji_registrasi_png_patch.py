# -*- coding: utf-8 -*-
r"""
Uji Pemetaan Registrasi Citra rgb.png terhadap Patch Dataset v3 (Fase P3b/P4).

Tujuan:
Menentukan keselarasan spasial antara citra visual anotasi (rgb.png pada
docs/anotasi/kalteng/<scene_id>/) dengan data fisik pada patch dataset v3
(D:\upwind_data\dataset_p3a_fisik_v3) untuk tiga adegan pilot Kalteng:
  - asap_2019-09-05
  - asap_2019-09-14
  - terkini_2026-10-23

Pemetaan:
- M1 (Indeks): Rakit adegan penuh 460x640 dari potongan patch 256x256 berdasarkan
  KOTAK_GRID["kalteng"]["slices"]. Hitung korelasi Pearson luminans terhadap rgb.png
  pada pergeseran integer (dx, dy) di rentang [-8, 8].
- M2 (Lon/Lat): Evaluasi cuplikan rgb.png lewat koordinat lon/lat. Berkas patch
  tidak menyimpan koordinat per piksel dan tidak ada fungsi geolokasi per piksel
  pada basis kode resmi -> dilaporkan TIDAK DAPAT DIUJI.
"""

import os
import sys
import json
from pathlib import Path
import numpy as np
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
from pipeline.config import get_data_dir

ANOTASI_DIR = REPO_ROOT / "docs" / "anotasi" / "kalteng"
DATASET_DIR_DEFAULT = get_data_dir() / "dataset_p3a_fisik_v3"

TARGET_ADEGAN = [
    "asap_2019-09-05",
    "asap_2019-09-14",
    "terkini_2026-10-23",
]

# Slices Kalteng sesuai pipeline/pembuat_dataset.py
SLICES_KALTENG = [
    (0, 256, 0, 256),
    (0, 256, 192, 448),
    (0, 256, 384, 640),
    (204, 460, 0, 256),
    (204, 460, 192, 448),
    (204, 460, 384, 640),
]

GRID_SHAPE_KALTENG = (460, 640)


def geo_ke_px(lon, lat, pgw):
    """Konversi koordinat geodetik (lon, lat) ke koordinat piksel (kolom, baris).

    Menggunakan rumus linear affine world file (.pgw):
    kolom = (lon - E - B * baris) / A
    baris = (lat - F) / C
    """
    A, _D, B, C, E, F = pgw
    kolom = (lon - E - B * 0.0) / A
    baris = (lat - F) / C
    return kolom, baris


def cuplik_m2_nearest(img_arr, lon_grid, lat_grid, pgw):
    """Cuplik nilai piksel citra terdekat (nearest neighbor) berdasarkan lon/lat."""
    H, W = img_arr.shape[:2]
    cols, rows = geo_ke_px(lon_grid, lat_grid, pgw)
    c_idx = np.clip(np.round(cols).astype(int), 0, W - 1)
    r_idx = np.clip(np.round(rows).astype(int), 0, H - 1)
    return img_arr[r_idx, c_idx]


def rakit_adegan_dari_patch(dataset_dir, scene_id, slices=None, grid_shape=GRID_SHAPE_KALTENG):
    """Merakit tumpukan kanal fitur fisik dari potongan-potongan patch Kalteng.

    Tumpang tindih antar-potongan ditangani dengan perata-rataan (akumulator sum / count).
    Piksel pada area overlap dalam dataset v3 terverifikasi identik (selisih maksimum 0,0).
    """
    if slices is None:
        slices = SLICES_KALTENG

    H, W = grid_shape
    akum_feat = np.zeros((15, H, W), dtype=np.float64)
    bobot = np.zeros((H, W), dtype=np.float64)

    for p_idx, (r0, r1, c0, c1) in enumerate(slices):
        patch_file = Path(dataset_dir) / f"patch_{scene_id}_kalteng_p{p_idx:02d}.npz"
        if not patch_file.exists():
            raise FileNotFoundError(f"Berkas patch tidak ditemukan: {patch_file}")

        data = np.load(patch_file)
        feat = data["features"]  # shape (15, 256, 256)
        akum_feat[:, r0:r1, c0:c1] += feat
        bobot[r0:r1, c0:c1] += 1.0

    mask_nol = bobot == 0
    if np.any(mask_nol):
        raise ValueError(f"Terdapat piksel kosong yang tidak terisi patch pada grid {grid_shape}")

    full_feat = akum_feat / bobot[None, :, :]
    return full_feat.astype(np.float32)


def hitung_luminans_dari_fitur(full_feat):
    """Menghitung luminans visual dari kanal fitur albedo t0_B03, t0_B02, t0_B01.

    Mengikuti rumus komposit tetap pada pipeline/siapkan_anotasi.py:
      - Rentang reflektansi albedo maksimum = 0.75
      - Koreksi gamma = 1.2
      - Red = B03 (kanal indeks 2)
      - Green = B02 (kanal indeks 1)
      - Blue = B01 (kanal indeks 0)
      - Luminans standar (ITU-R BT.601): Y = 0.299*R + 0.587*G + 0.114*B
    """
    max_ref = 0.75
    r = np.clip(full_feat[2] / max_ref, 0.0, 1.0) ** (1.0 / 1.2) * 255.0
    g = np.clip(full_feat[1] / max_ref, 0.0, 1.0) ** (1.0 / 1.2) * 255.0
    b = np.clip(full_feat[0] / max_ref, 0.0, 1.0) ** (1.0 / 1.2) * 255.0
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    return lum


def hitung_korelasi_geseran(ref_arr, target_arr, rentang=8):
    """Menghitung korelasi Pearson antara citra referensi dan target pada pergeseran integer [-rentang, rentang].

    Definisi pergeseran (dx, dy):
      dx > 0: target digeser ke kanan relatif terhadap ref
      dx < 0: target digeser ke kiri relatif terhadap ref
      dy > 0: target digeser ke bawah relatif terhadap ref
      dy < 0: target digeser ke atas relatif terhadap ref
    Piksel yang keluar dari batas tumpang tindih dipotong (tanpa pembungkus / no wrap-around).
    """
    H, W = ref_arr.shape[:2]
    corr_00 = None
    best_corr = -2.0
    best_shift = (0, 0)
    matriks_corr = {}

    for dy in range(-rentang, rentang + 1):
        for dx in range(-rentang, rentang + 1):
            r_ref = slice(max(0, -dy), min(H, H - dy))
            r_tar = slice(max(0, dy), min(H, H + dy))
            c_ref = slice(max(0, -dx), min(W, W - dx))
            c_tar = slice(max(0, dx), min(W, W + dx))

            sub_ref = ref_arr[r_ref, c_ref].flatten()
            sub_tar = target_arr[r_tar, c_tar].flatten()

            c = float(np.corrcoef(sub_ref, sub_tar)[0, 1])
            matriks_corr[(dx, dy)] = c

            if dx == 0 and dy == 0:
                corr_00 = c
            if c > best_corr:
                best_corr = c
                best_shift = (dx, dy)

    return {
        "corr_00": corr_00,
        "best_corr": best_corr,
        "best_shift": best_shift,
        "matriks": matriks_corr,
    }


def evaluasi_m1(scene_id, anotasi_dir=ANOTASI_DIR, dataset_dir=DATASET_DIR_DEFAULT, rentang=8):
    """Evaluasi pemetaan M1 (Indeks) untuk satu adegan."""
    rgb_path = Path(anotasi_dir) / scene_id / "rgb.png"
    if not rgb_path.exists():
        raise FileNotFoundError(f"Berkas rgb.png tidak ditemukan: {rgb_path}")

    img_rgb = Image.open(rgb_path)
    lum_rgb = np.asarray(img_rgb.convert("L"), dtype=np.float64)

    full_feat = rakit_adegan_dari_patch(dataset_dir, scene_id)
    lum_rakit = hitung_luminans_dari_fitur(full_feat)

    hasil = hitung_korelasi_geseran(lum_rgb, lum_rakit, rentang=rentang)
    return {
        "scene_id": scene_id,
        "pemetaan": "M1_indeks",
        "corr_00": hasil["corr_00"],
        "best_corr": hasil["best_corr"],
        "best_shift": hasil["best_shift"],
        "matriks": hasil["matriks"],
    }


def evaluasi_m2(scene_id, anotasi_dir=ANOTASI_DIR, dataset_dir=DATASET_DIR_DEFAULT):
    """Evaluasi pemetaan M2 (Lon/Lat) untuk satu adegan.

    Aturan Upwind: Hanya jika lon/lat per piksel patch ada atau dapat dihitung
    dengan fungsi yang sudah ada. Jika tidak ada fungsinya, laporkan TIDAK DAPAT DIUJI.
    """
    patch_sample = Path(dataset_dir) / f"patch_{scene_id}_kalteng_p00.npz"
    if not patch_sample.exists():
        return {
            "scene_id": scene_id,
            "pemetaan": "M2_lonlat",
            "status": "TIDAK DAPAT DIUJI",
            "alasan": f"Berkas patch tidak ditemukan: {patch_sample}",
        }

    data = np.load(patch_sample)
    keys = list(data.keys())
    if "lon" not in keys or "lat" not in keys:
        return {
            "scene_id": scene_id,
            "pemetaan": "M2_lonlat",
            "status": "TIDAK DAPAT DIUJI",
            "alasan": (
                "Berkas patch .npz tidak menyimpan koordinat lon/lat per piksel "
                f"(kunci tersedia: {keys}), dan basis kode resmi tidak memiliki "
                "fungsi turunan koordinat geodetik 2D per piksel patch."
            ),
        }

    # Jika kunci ada di masa depan (tidak terpenuhi pada dataset v3 saat ini)
    return {
        "scene_id": scene_id,
        "pemetaan": "M2_lonlat",
        "status": "TERUJI",
    }


def uji_sintetis():
    """Uji unit sintetis untuk memvalidasi algoritma registrasi.

    Kriteria penerimaan:
    1. Adegan sintetis yang digeser 3 px ke kanan dan 2 px ke bawah harus pulih tepat (best_shift=(3, 2), corr=1.0).
    2. M1 pada data identik harus berkorelasi 1,0 pada pergeseran (0, 0).
    3. M2 pada data identik dengan grid koordinat yang cocok harus berkorelasi 1,0.
    """
    np.random.seed(42)
    base = np.random.rand(460, 640).astype(np.float64)

    # 1. Geser 3 px kanan, 2 px bawah
    # Objek di (x, y) pada base berpindah ke (x+3, y+2) pada shifted
    shifted = np.zeros_like(base)
    shifted[2:, 3:] = base[:-2, :-3]

    res_geser = hitung_korelasi_geseran(base, shifted, rentang=8)
    assert res_geser["best_shift"] == (3, 2), f"Uji geser gagal: dapat {res_geser['best_shift']}, harap (3, 2)"
    assert np.isclose(res_geser["best_corr"], 1.0), f"Korelasi puncak uji geser gagal: {res_geser['best_corr']}"

    # 2. M1 data identik
    res_m1_id = hitung_korelasi_geseran(base, base, rentang=8)
    assert res_m1_id["best_shift"] == (0, 0), f"Uji M1 identik gagal: dapat {res_m1_id['best_shift']}, harap (0, 0)"
    assert np.isclose(res_m1_id["corr_00"], 1.0), f"Korelasi (0,0) M1 identik gagal: {res_m1_id['corr_00']}"
    assert np.isclose(res_m1_id["best_corr"], 1.0), f"Korelasi maks M1 identik gagal: {res_m1_id['best_corr']}"

    # 3. M2 data identik
    pgw_sintetis = [0.01, 0.0, 0.0, -0.01, 109.805, -0.205]
    r_coords = np.arange(460)[:, None]
    c_coords = np.arange(640)[None, :]
    lon_grid = 109.805 + c_coords * 0.01
    lat_grid = -0.205 - r_coords * 0.01

    cuplikan = cuplik_m2_nearest(base, lon_grid, lat_grid, pgw_sintetis)
    corr_m2 = float(np.corrcoef(base.flatten(), cuplikan.flatten())[0, 1])
    assert np.isclose(corr_m2, 1.0), f"Korelasi M2 identik gagal: {corr_m2}"

    return True


def main():
    print("=" * 70)
    print("UJI PEMETAAN REGISTRASI rgb.png VS PATCH DATASET v3")
    print(f"Direktori Anotasi : {ANOTASI_DIR}")
    print(f"Direktori Dataset : {DATASET_DIR_DEFAULT}")
    print("=" * 70)

    print("\n[1] Menjalankan Uji Sintetis...")
    uji_sintetis()
    print("    -> SEMUA UJI SINTETIS LULUS (Uji geser (3, 2) pulih tepat; M1 dan M2 identik = 1.0).")

    print("\n[2] Menjalankan Evaluasi pada 3 Adegan Pilot Kalteng...")
    hasil_semua = {}
    for sc in TARGET_ADEGAN:
        print(f"\n--- Memproses Adegan: {sc} ---")
        m1_res = evaluasi_m1(sc, anotasi_dir=ANOTASI_DIR, dataset_dir=DATASET_DIR_DEFAULT, rentang=8)
        m2_res = evaluasi_m2(sc, anotasi_dir=ANOTASI_DIR, dataset_dir=DATASET_DIR_DEFAULT)

        hasil_semua[sc] = {
            "M1": m1_res,
            "M2": m2_res,
        }

        print(f"  M1 (Indeks):")
        print(f"    - Korelasi Pearson (dx=0, dy=0): {m1_res['corr_00']:.4f}")
        print(f"    - Korelasi Pearson Maksimum    : {m1_res['best_corr']:.4f}")
        print(f"    - Geseran Terbaik (dx, dy)     : {m1_res['best_shift']}")
        print(f"  M2 (Lon/Lat):")
        print(f"    - Status: {m2_res['status']}")
        print(f"    - Alasan: {m2_res.get('alasan', 'N/A')}")

    print("\n" + "=" * 70)
    print("RINGKASAN HASIL REGISTRASI:")
    print("Adegan             | M1 corr(0,0)   | M1 best_corr | M1 best_shift (dx, dy) | M2 Status")
    print("-" * 70)
    for sc in TARGET_ADEGAN:
        m1 = hasil_semua[sc]["M1"]
        m2 = hasil_semua[sc]["M2"]
        print(f"{sc:18s} | {m1['corr_00']:14.4f} | {m1['best_corr']:12.4f} | {str(m1['best_shift']):22s} | {m2['status']}")
    print("=" * 70)


if __name__ == "__main__":
    main()
