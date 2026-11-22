# -*- coding: utf-8 -*-
"""Analisis sensitivitas rasterisasi anotasi: R0 (Pillow inklusif) vs R1 (titik-tengah piksel).

Mengukur apakah aturan tepi inklusif Pillow mengubah statistik label dan
kesimpulan Fase 1 dan 1b. Eksploratif, tanpa uji signifikansi.

Protokol dibekukan di docs/PROTOKOL_SENSITIVITAS_RASTERISASI.md (Komit 1)
sebelum analisis ini dijalankan.

Pustaka: stdlib, numpy, Pillow, matplotlib (hanya matplotlib.path).
"""
import json
import os
import sys
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from eval.validasi_anotasi import baca_pgw, geo_ke_px, raster_geometri
from eval.konsensus import muat_mask_pasti_dan_ragu, baca_pgw_fleksibel
from eval.histogram_kelas import (
    muat_dan_rekonstruksi_mozaik, hitung_ambang_otsu,
    H_GRID, W_GRID, DATASET_LABEL_DIR, DATASET_FISIK_DIR,
)
from pilot.metrik import evaluasi_mosaik_dua_skenario

# ---------------------------------------------------------------------------
# Konstanta
# ---------------------------------------------------------------------------
ADEGAN = ["asap_2019-09-05", "asap_2019-09-14", "terkini_2026-10-23"]
LABEL_FOLD = {0: "asap_2019-09-05", 1: "asap_2019-09-14", 2: "terkini_2026-10-23"}
NAMA_PENDEK = {"asap_2019-09-05": "05-Sep", "asap_2019-09-14": "14-Sep",
               "terkini_2026-10-23": "23-Okt"}
ANOTASI_DIR = REPO_ROOT / "docs" / "anotasi" / "kalteng"

# IoU A vs B kanonik (dari penguncian label pilot)
KANONIK_IOU_AB = {
    "asap_2019-09-05": 0.3354,
    "asap_2019-09-14": 0.4685,
    "terkini_2026-10-23": 0.6557,
}

# Kriteria material (dibekukan di protokol sebelum analisis)
AMBANG_FRAKSI_REL = 0.05       # >5% perubahan relatif fraksi kelas
AMBANG_DELTA_IOU_BL = 0.02     # >0.02 delta IoU baseline deterministik
AMBANG_DELTA_IOU_AB = 0.02     # >0.02 delta IoU A vs B

# Kunci baseline dari analisis_fase1b.py
BASELINE_R0 = {
    0: {  # asap_2019-09-05
        "B01_i": 0.0770, "B01_ii": 0.0821,
        "B03_i": 0.0498, "B03_ii": 0.0504,
        "All1_i": 0.0286, "All1_ii": 0.0303,
    },
    1: {  # asap_2019-09-14
        "B01_i": 0.4802, "B01_ii": 0.6438,
        "B03_i": 0.3842, "B03_ii": 0.4972,
        "All1_i": 0.2131, "All1_ii": 0.2800,
    },
    2: {  # terkini_2026-10-23
        "B01_i": 0.4082, "B01_ii": 0.5000,
        "B03_i": 0.4718, "B03_ii": 0.5447,
        "All1_i": 0.2441, "All1_ii": 0.2796,
    },
}


# ===========================================================================
# Fungsi rasterisasi R1 (titik-tengah piksel via matplotlib.path)
# ===========================================================================

def raster_geometri_r1(geom, pgw, lebar, tinggi):
    """Rasterisasi geometri dengan aturan titik-tengah piksel (R1).

    Piksel masuk poligon bila titik tengahnya (c+0.5, r+0.5) ada di dalam
    poligon. Lubang ditangani dengan outer & ~inner.

    Memakai matplotlib.path.Path.contains_points().
    """
    from matplotlib.path import Path as MplPath

    pgw_params = baca_pgw_fleksibel(pgw)
    mask_total = np.zeros((tinggi, lebar), dtype=bool)

    poligon = geom["coordinates"]
    if geom["type"] == "Polygon":
        poligon = [poligon]

    # Grid titik tengah piksel
    cols, rows = np.meshgrid(np.arange(lebar) + 0.5,
                             np.arange(tinggi) + 0.5)
    pts = np.column_stack([cols.ravel(), rows.ravel()])

    for pol in poligon:
        # Cincin pertama = luar
        ring_luar = pol[0]
        sekuens_luar = [geo_ke_px(t[0], t[1], pgw_params) for t in ring_luar]
        path_luar = MplPath(sekuens_luar)
        mask_pol = path_luar.contains_points(pts).reshape(tinggi, lebar)

        # Cincin lubang: kurangi
        for ring_dalam in pol[1:]:
            sekuens_dalam = [geo_ke_px(t[0], t[1], pgw_params)
                             for t in ring_dalam]
            path_dalam = MplPath(sekuens_dalam)
            mask_lubang = path_dalam.contains_points(pts).reshape(tinggi, lebar)
            mask_pol = mask_pol & (~mask_lubang)

        mask_total |= mask_pol

    return mask_total


# ===========================================================================
# Fungsi rasterisasi fleksibel (R0 atau R1)
# ===========================================================================

def muat_mask_geojson_varian(geojson_path, pgw, lebar=640, tinggi=460,
                              varian="R0"):
    """Rasterisasi seluruh fitur GeoJSON dengan varian R0 atau R1."""
    with open(geojson_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    pgw_params = baca_pgw_fleksibel(pgw)
    mask_total = np.zeros((tinggi, lebar), dtype=bool)
    for ft in data.get("features", []):
        geom = ft.get("geometry")
        if not geom:
            continue
        if varian == "R1":
            mask_ft = raster_geometri_r1(geom, pgw_params, lebar, tinggi)
        else:
            mask_ft = raster_geometri(geom, pgw_params, lebar, tinggi)
        mask_total |= mask_ft
    return mask_total


def muat_mask_pasti_dan_ragu_varian(geojson_path, pgw, lebar=640, tinggi=460,
                                     varian="R0"):
    """Rasterisasi fitur GeoJSON dipisahkan pasti/ragu, dengan varian R0 atau R1."""
    if varian == "R0":
        return muat_mask_pasti_dan_ragu(geojson_path, pgw, lebar, tinggi)

    # R1: reimplementasi logika muat_mask_pasti_dan_ragu dengan raster_geometri_r1
    mask_pasti = np.zeros((tinggi, lebar), dtype=bool)
    mask_ragu = np.zeros((tinggi, lebar), dtype=bool)
    if not geojson_path:
        return mask_pasti, mask_ragu

    if isinstance(geojson_path, dict):
        data = geojson_path
    elif os.path.isfile(str(geojson_path)):
        with open(str(geojson_path), "r", encoding="utf-8") as f:
            data = json.load(f)
    else:
        return mask_pasti, mask_ragu

    pgw_params = baca_pgw_fleksibel(pgw)
    for ft in data.get("features", []):
        props = ft.get("properties") or {}
        val_ragu = props.get("ragu")
        is_ragu = val_ragu in (1, "1", True)
        geom = ft.get("geometry")
        if not geom:
            continue
        mask_ft = raster_geometri_r1(geom, pgw_params, lebar, tinggi)
        if is_ragu:
            mask_ragu |= mask_ft
        else:
            mask_pasti |= mask_ft
    return mask_pasti, mask_ragu


def bangun_label_konsensus_varian(path_a, path_b, path_pgw,
                                   lebar=640, tinggi=460, varian="R0"):
    """Bangun larik label konsensus uint8 dengan varian rasterisasi R0 atau R1.

    Logika identik dengan eval.konsensus.bangun_label_konsensus.
    """
    a_pasti, a_ragu = muat_mask_pasti_dan_ragu_varian(
        path_a, path_pgw, lebar, tinggi, varian=varian)
    b_pasti, b_ragu = muat_mask_pasti_dan_ragu_varian(
        path_b, path_pgw, lebar, tinggi, varian=varian)

    ragu_fitur = a_ragu | b_ragu
    mask_pasti = (a_pasti & b_pasti) & (~ragu_fitur)
    hanya_a = a_pasti & (~b_pasti) & (~ragu_fitur)
    hanya_b = b_pasti & (~a_pasti) & (~ragu_fitur)
    mask_ragu_total = hanya_a | hanya_b | ragu_fitur

    label_array = np.zeros((tinggi, lebar), dtype=np.uint8)
    label_array[mask_pasti] = 1
    label_array[mask_ragu_total] = 255

    total_px = int(tinggi * lebar)
    px_pasti = int(np.sum(mask_pasti))
    px_ragu = int(np.sum(mask_ragu_total))
    px_bukan = total_px - px_pasti - px_ragu

    return label_array, {
        "pasti": px_pasti,
        "ragu": px_ragu,
        "bukan": px_bukan,
        "total": total_px,
    }


# ===========================================================================
# Verifikasi sintetis
# ===========================================================================

def verifikasi_sintetis():
    """Verifikasi R0 vs R1 pada dua kasus sintetis yang dibekukan di protokol.

    1. Kotak 40x40 piksel: R0 harus 1681 (+5.06%), R1 harus 1600 tepat.
    2. Poligon sempit lebar 3 piksel panjang 60: R0 harus 244 (+35.56%), R1 harus 180.
    """
    # PGW identitas: dx=1, dy=-1, x0=0, y0=tinggi-1
    # Raster 100x100
    lebar, tinggi = 100, 100
    pgw = [1.0, 0.0, 0.0, -1.0, 0.0, float(tinggi - 1)]

    # --- Kasus 1: Kotak 40x40 ---
    # Poligon kontinu dengan lebar 40 dan tinggi 40:
    # col: 10 .. 50 (lebar 40)
    # row: 10 .. 50 (tinggi 40, lat 89 .. 49)
    # R1 titik-tengah: col 10..49, row 10..49 -> 40 x 40 = 1600 piksel
    # R0 Pillow tepi inklusif: col 10..50, row 10..50 -> 41 x 41 = 1681 piksel (+5.06%)
    geom_kotak = {
        "type": "Polygon",
        "coordinates": [[
            [10, 89], [50, 89], [50, 49], [10, 49], [10, 89]
        ]],
    }
    mask_r0_kotak = raster_geometri(geom_kotak, pgw, lebar, tinggi)
    mask_r1_kotak = raster_geometri_r1(geom_kotak, pgw, lebar, tinggi)
    n_r0_kotak = int(np.sum(mask_r0_kotak))
    n_r1_kotak = int(np.sum(mask_r1_kotak))

    # --- Kasus 2: Poligon sempit lebar 3 piksel, panjang 60 ---
    # col: 20 .. 80 (panjang 60)
    # row: 20 .. 23 (lebar 3, lat 79 .. 76)
    # R1 titik-tengah: col 20..79, row 20..22 -> 60 x 3 = 180 piksel
    # R0 Pillow tepi inklusif: col 20..80, row 20..23 -> 61 x 4 = 244 piksel (+35.56%)
    geom_sempit = {
        "type": "Polygon",
        "coordinates": [[
            [20, 79], [80, 79], [80, 76], [20, 76], [20, 79]
        ]],
    }
    mask_r0_sempit = raster_geometri(geom_sempit, pgw, lebar, tinggi)
    mask_r1_sempit = raster_geometri_r1(geom_sempit, pgw, lebar, tinggi)
    n_r0_sempit = int(np.sum(mask_r0_sempit))
    n_r1_sempit = int(np.sum(mask_r1_sempit))

    return {
        "kotak_40x40": {
            "R0": n_r0_kotak, "R1": n_r1_kotak,
            "delta_persen_R0": 100.0 * (n_r0_kotak - n_r1_kotak) / n_r1_kotak,
        },
        "sempit_60x3": {
            "R0": n_r0_sempit, "R1": n_r1_sempit,
            "delta_persen_R0": 100.0 * (n_r0_sempit - n_r1_sempit) / n_r1_sempit
                               if n_r1_sempit > 0 else float("inf"),
        },
    }


# ===========================================================================
# Analisis utama
# ===========================================================================

def hitung_piksel_per_adegan(adegan, varian="R0"):
    """Hitung jumlah piksel mask A dan B untuk satu adegan."""
    path_a = str(ANOTASI_DIR / adegan / "hasil_anotasi_kalteng.geojson")
    path_b = str(ANOTASI_DIR / adegan / "penganotasi_B" /
                 "hasil_anotasi_kalteng_B.geojson")
    path_pgw = str(ANOTASI_DIR / adegan / "rgb.pgw")
    pgw = baca_pgw(path_pgw)

    mask_a = muat_mask_geojson_varian(path_a, pgw, varian=varian)
    mask_b = muat_mask_geojson_varian(path_b, pgw, varian=varian)

    return {
        "A": int(np.sum(mask_a)),
        "B": int(np.sum(mask_b)),
    }


def hitung_iou_ab(adegan, varian="R0"):
    """Hitung IoU A vs B untuk satu adegan dengan varian rasterisasi."""
    path_a = str(ANOTASI_DIR / adegan / "hasil_anotasi_kalteng.geojson")
    path_b = str(ANOTASI_DIR / adegan / "penganotasi_B" /
                 "hasil_anotasi_kalteng_B.geojson")
    path_pgw = str(ANOTASI_DIR / adegan / "rgb.pgw")
    pgw = baca_pgw(path_pgw)

    mask_a = muat_mask_geojson_varian(path_a, pgw, varian=varian)
    mask_b = muat_mask_geojson_varian(path_b, pgw, varian=varian)

    irisan = int(np.sum(mask_a & mask_b))
    gabungan = int(np.sum(mask_a | mask_b))
    iou = float(irisan) / float(gabungan) if gabungan > 0 else 0.0
    return iou


def hitung_konsensus_per_adegan(adegan, varian="R0"):
    """Hitung label konsensus dan statistik kelas per adegan."""
    path_a = str(ANOTASI_DIR / adegan / "hasil_anotasi_kalteng.geojson")
    path_b = str(ANOTASI_DIR / adegan / "penganotasi_B" /
                 "hasil_anotasi_kalteng_B.geojson")
    path_pgw = str(ANOTASI_DIR / adegan / "rgb.pgw")

    label_arr, stats = bangun_label_konsensus_varian(
        path_a, path_b, path_pgw, varian=varian)
    return label_arr, stats


def hitung_iou_r0_vs_r1_pasti(adegan):
    """Hitung IoU antara mask pasti R0 dan mask pasti R1 untuk satu adegan."""
    path_a = str(ANOTASI_DIR / adegan / "hasil_anotasi_kalteng.geojson")
    path_b = str(ANOTASI_DIR / adegan / "penganotasi_B" /
                 "hasil_anotasi_kalteng_B.geojson")
    path_pgw = str(ANOTASI_DIR / adegan / "rgb.pgw")

    label_r0, _ = bangun_label_konsensus_varian(
        path_a, path_b, path_pgw, varian="R0")
    label_r1, _ = bangun_label_konsensus_varian(
        path_a, path_b, path_pgw, varian="R1")

    pasti_r0 = (label_r0 == 1)
    pasti_r1 = (label_r1 == 1)

    irisan = int(np.sum(pasti_r0 & pasti_r1))
    gabungan = int(np.sum(pasti_r0 | pasti_r1))
    iou = float(irisan) / float(gabungan) if gabungan > 0 else 0.0
    return iou


def hitung_baseline_deterministik_r1(fold_idx):
    """Hitung baseline Otsu dan All-1 di bawah label R1 untuk satu fold.

    Langkah:
    1. Muat mozaik fitur dari NPZ (sama untuk R0 dan R1).
    2. Bangun label konsensus R1 dari GeoJSON.
    3. Bangun label konsensus R0 dari GeoJSON (untuk luar_bingkai).
    4. Hitung ambang Otsu pada fitur daylight (sama karena Otsu dari fitur).
    5. Evaluasi prediksi Otsu terhadap label R1 dengan evaluasi_mosaik_dua_skenario.
    """
    adegan = LABEL_FOLD[fold_idx]
    mozaik = muat_dan_rekonstruksi_mozaik(adegan)

    # Label R1 dari GeoJSON
    path_a = str(ANOTASI_DIR / adegan / "hasil_anotasi_kalteng.geojson")
    path_b = str(ANOTASI_DIR / adegan / "penganotasi_B" /
                 "hasil_anotasi_kalteng_B.geojson")
    path_pgw = str(ANOTASI_DIR / adegan / "rgb.pgw")

    label_r1, _ = bangun_label_konsensus_varian(
        path_a, path_b, path_pgw, varian="R1")

    # luar_bingkai tetap dari NPZ (tidak terpengaruh rasterisasi)
    lb = mozaik["luar_bingkai"]
    valid_mask = (lb == 0)
    daylight = mozaik["daylight"]

    hasil = {}
    # B01 (idx=0), B03 (idx=2)
    for nama_bl, k_idx in [("B01", 0), ("B03", 2)]:
        feat_k = mozaik["features"][k_idx]
        sah_mask = valid_mask & daylight
        val_all_sah = feat_k[sah_mask]
        t_otsu = hitung_ambang_otsu(val_all_sah, nbins=256)

        # Prediksi albedo: asap >= t_otsu
        pred_prob = np.where(feat_k >= t_otsu, 1.0, 0.0).astype(np.float32)
        metrik = evaluasi_mosaik_dua_skenario(pred_prob, label_r1, lb)
        hasil["%s_i" % nama_bl] = metrik["skenario_i_ragu_bukan"]["iou"]
        hasil["%s_ii" % nama_bl] = metrik["skenario_ii_ragu_diabaikan"]["iou"]

    # All-1
    pred_all1 = np.ones((H_GRID, W_GRID), dtype=np.float32)
    metrik_all1 = evaluasi_mosaik_dua_skenario(pred_all1, label_r1, lb)
    hasil["All1_i"] = metrik_all1["skenario_i_ragu_bukan"]["iou"]
    hasil["All1_ii"] = metrik_all1["skenario_ii_ragu_diabaikan"]["iou"]

    return hasil


def terapkan_kriteria_material(hasil_lengkap):
    """Terapkan kriteria material dari protokol yang dibekukan.

    Mengembalikan daftar temuan material.
    """
    temuan = []

    # 1. Fraksi relatif kelas >5%
    for adegan in ADEGAN:
        konsensus_r0 = hasil_lengkap["konsensus"][adegan]["R0"]
        konsensus_r1 = hasil_lengkap["konsensus"][adegan]["R1"]
        for kelas in ["pasti", "ragu", "bukan"]:
            px_r0 = konsensus_r0[kelas]
            px_r1 = konsensus_r1[kelas]
            if px_r0 > 0:
                delta_rel = abs(px_r1 - px_r0) / px_r0
                if delta_rel > AMBANG_FRAKSI_REL:
                    temuan.append({
                        "kriteria": "fraksi_kelas",
                        "adegan": adegan,
                        "kelas": kelas,
                        "R0": px_r0,
                        "R1": px_r1,
                        "delta_rel": delta_rel,
                        "ambang": AMBANG_FRAKSI_REL,
                    })

    # 2. Delta IoU baseline deterministik >0.02
    for fold_idx in range(3):
        adegan = LABEL_FOLD[fold_idx]
        bl_r1 = hasil_lengkap["baseline_r1"][fold_idx]
        bl_r0 = BASELINE_R0[fold_idx]
        for kunci in bl_r0:
            delta = abs(bl_r1[kunci] - bl_r0[kunci])
            if delta > AMBANG_DELTA_IOU_BL:
                temuan.append({
                    "kriteria": "delta_iou_baseline",
                    "adegan": adegan,
                    "baseline": kunci,
                    "R0": bl_r0[kunci],
                    "R1": bl_r1[kunci],
                    "delta": delta,
                    "ambang": AMBANG_DELTA_IOU_BL,
                })

    # 3. Delta IoU A vs B >0.02
    for adegan in ADEGAN:
        iou_r0 = hasil_lengkap["iou_ab"][adegan]["R0"]
        iou_r1 = hasil_lengkap["iou_ab"][adegan]["R1"]
        delta = abs(iou_r1 - iou_r0)
        if delta > AMBANG_DELTA_IOU_AB:
            temuan.append({
                "kriteria": "delta_iou_ab",
                "adegan": adegan,
                "R0": iou_r0,
                "R1": iou_r1,
                "delta": delta,
                "ambang": AMBANG_DELTA_IOU_AB,
            })

    return temuan


# ===========================================================================
# Pembuat tabel markdown
# ===========================================================================

def tabel_piksel_mask(hasil_piksel):
    """Tabel 1: Jumlah piksel mask per penganotasi, R0 vs R1."""
    baris = []
    baris.append("| Adegan | A_R0 | A_R1 | Δ_A% | B_R0 | B_R1 | Δ_B% |")
    baris.append("|--------|------|------|------|------|------|------|")
    for adegan in ADEGAN:
        r0 = hasil_piksel[adegan]["R0"]
        r1 = hasil_piksel[adegan]["R1"]
        d_a = 100.0 * (r1["A"] - r0["A"]) / r0["A"] if r0["A"] > 0 else 0.0
        d_b = 100.0 * (r1["B"] - r0["B"]) / r0["B"] if r0["B"] > 0 else 0.0
        baris.append("| %s | %d | %d | %+.2f%% | %d | %d | %+.2f%% |"
                     % (NAMA_PENDEK[adegan],
                        r0["A"], r1["A"], d_a,
                        r0["B"], r1["B"], d_b))
    return "\n".join(baris)


def tabel_konsensus(hasil_konsensus):
    """Tabel 2: Jumlah piksel konsensus per kelas, R0 vs R1."""
    baris = []
    baris.append("| Adegan | Pasti_R0 | Pasti_R1 | Δ_Pasti% | Ragu_R0 | Ragu_R1 | Bukan_R0 | Bukan_R1 |")
    baris.append("|--------|----------|----------|----------|---------|---------|----------|----------|")
    for adegan in ADEGAN:
        r0 = hasil_konsensus[adegan]["R0"]
        r1 = hasil_konsensus[adegan]["R1"]
        d_p = 100.0 * (r1["pasti"] - r0["pasti"]) / r0["pasti"] if r0["pasti"] > 0 else 0.0
        baris.append("| %s | %d | %d | %+.2f%% | %d | %d | %d | %d |"
                     % (NAMA_PENDEK[adegan],
                        r0["pasti"], r1["pasti"], d_p,
                        r0["ragu"], r1["ragu"],
                        r0["bukan"], r1["bukan"]))
    return "\n".join(baris)


def tabel_iou_ab(hasil_iou_ab):
    """Tabel 3: IoU A vs B, R0 vs R1."""
    baris = []
    baris.append("| Adegan | IoU_R0 | IoU_R1 | Delta |")
    baris.append("|--------|--------|--------|-------|")
    for adegan in ADEGAN:
        r0 = hasil_iou_ab[adegan]["R0"]
        r1 = hasil_iou_ab[adegan]["R1"]
        delta = r1 - r0
        baris.append("| %s | %.6f | %.6f | %+.6f |" %
                     (NAMA_PENDEK[adegan], r0, r1, delta))
    return "\n".join(baris)


def tabel_iou_r0_r1_pasti(hasil_iou_r0r1):
    """Tabel 4: IoU antara mask pasti R0 dan R1."""
    baris = []
    baris.append("| Adegan | IoU R0-pasti vs R1-pasti |")
    baris.append("|--------|-------------------------|")
    for adegan in ADEGAN:
        baris.append("| %s | %.4f |" % (NAMA_PENDEK[adegan],
                                         hasil_iou_r0r1[adegan]))
    return "\n".join(baris)


def tabel_baseline(baseline_r0_dict, baseline_r1_dict):
    """Tabel 5: Baseline deterministik IoU di bawah R0 vs R1."""
    baris = []
    baris.append("| Adegan | Baseline | IoU_i R0 | IoU_i R1 | Δ_i | IoU_ii R0 | IoU_ii R1 | Δ_ii |")
    baris.append("|--------|----------|----------|----------|-----|-----------|-----------|------|")
    for fold_idx in range(3):
        adegan = LABEL_FOLD[fold_idx]
        r0 = baseline_r0_dict[fold_idx]
        r1 = baseline_r1_dict[fold_idx]
        for bl_nama, kunci_i, kunci_ii in [
            ("B01", "B01_i", "B01_ii"),
            ("B03", "B03_i", "B03_ii"),
            ("All-1", "All1_i", "All1_ii"),
        ]:
            d_i = r1[kunci_i] - r0[kunci_i]
            d_ii = r1[kunci_ii] - r0[kunci_ii]
            baris.append("| %s | %s | %.4f | %.4f | %+.4f | %.4f | %.4f | %+.4f |"
                         % (NAMA_PENDEK[adegan], bl_nama,
                            r0[kunci_i], r1[kunci_i], d_i,
                            r0[kunci_ii], r1[kunci_ii], d_ii))
    return "\n".join(baris)


def tabel_temuan_material(temuan):
    """Tabel 6: Temuan material."""
    baris = []
    baris.append("| # | Kriteria | Adegan | Detail | R0 | R1 | Delta/Rel | Ambang |")
    baris.append("|---|----------|--------|--------|----|----|-----------|--------|")
    for i, t in enumerate(temuan, 1):
        if t["kriteria"] == "fraksi_kelas":
            detail = "kelas: %s" % t["kelas"]
            r0_str = "%d" % t["R0"]
            r1_str = "%d" % t["R1"]
            delta_str = "%.2f%%" % (t["delta_rel"] * 100)
            ambang_str = ">%.0f%%" % (t["ambang"] * 100)
        elif t["kriteria"] == "delta_iou_baseline":
            detail = t["baseline"]
            r0_str = "%.4f" % t["R0"]
            r1_str = "%.4f" % t["R1"]
            delta_str = "%.4f" % t["delta"]
            ambang_str = ">%.2f" % t["ambang"]
        else:
            detail = "IoU A vs B"
            r0_str = "%.4f" % t["R0"]
            r1_str = "%.4f" % t["R1"]
            delta_str = "%.4f" % t["delta"]
            ambang_str = ">%.2f" % t["ambang"]
        baris.append("| %d | %s | %s | %s | %s | %s | %s | %s |"
                     % (i, t["kriteria"], NAMA_PENDEK[t["adegan"]],
                        detail, r0_str, r1_str, delta_str, ambang_str))
    return "\n".join(baris)


# ===========================================================================
# Fungsi utama
# ===========================================================================

def jalankan_analisis():
    """Jalankan seluruh analisis dan kembalikan dict hasil lengkap."""
    print("=" * 60)
    print("ANALISIS SENSITIVITAS RASTERISASI R0 vs R1")
    print("=" * 60)

    # 0. Verifikasi sintetis
    print("\n--- Verifikasi Sintetis ---")
    sintetis = verifikasi_sintetis()
    print("Kotak 40x40: R0=%d, R1=%d, Δ=+%.2f%%" % (
        sintetis["kotak_40x40"]["R0"], sintetis["kotak_40x40"]["R1"],
        sintetis["kotak_40x40"]["delta_persen_R0"]))
    print("Sempit 60x3: R0=%d, R1=%d, Δ=+%.2f%%" % (
        sintetis["sempit_60x3"]["R0"], sintetis["sempit_60x3"]["R1"],
        sintetis["sempit_60x3"]["delta_persen_R0"]))

    # Asersi sintetis
    assert sintetis["kotak_40x40"]["R1"] == 1600, \
        "R1 kotak 40x40 harus 1600, dapat %d" % sintetis["kotak_40x40"]["R1"]
    assert sintetis["sempit_60x3"]["R1"] == 180, \
        "R1 sempit 60x3 harus 180, dapat %d" % sintetis["sempit_60x3"]["R1"]

    # 1. Piksel per penganotasi
    print("\n--- Piksel per Penganotasi ---")
    hasil_piksel = {}
    for adegan in ADEGAN:
        hasil_piksel[adegan] = {
            "R0": hitung_piksel_per_adegan(adegan, "R0"),
            "R1": hitung_piksel_per_adegan(adegan, "R1"),
        }
        print("%s: A_R0=%d A_R1=%d | B_R0=%d B_R1=%d" % (
            NAMA_PENDEK[adegan],
            hasil_piksel[adegan]["R0"]["A"],
            hasil_piksel[adegan]["R1"]["A"],
            hasil_piksel[adegan]["R0"]["B"],
            hasil_piksel[adegan]["R1"]["B"]))

    # 2. Konsensus per kelas
    print("\n--- Konsensus per Kelas ---")
    hasil_konsensus = {}
    for adegan in ADEGAN:
        _, stats_r0 = hitung_konsensus_per_adegan(adegan, "R0")
        _, stats_r1 = hitung_konsensus_per_adegan(adegan, "R1")
        hasil_konsensus[adegan] = {"R0": stats_r0, "R1": stats_r1}
        print("%s: Pasti R0=%d R1=%d | Ragu R0=%d R1=%d" % (
            NAMA_PENDEK[adegan],
            stats_r0["pasti"], stats_r1["pasti"],
            stats_r0["ragu"], stats_r1["ragu"]))

    # 3. IoU A vs B
    print("\n--- IoU A vs B ---")
    hasil_iou_ab = {}
    for adegan in ADEGAN:
        iou_r0 = hitung_iou_ab(adegan, "R0")
        iou_r1 = hitung_iou_ab(adegan, "R1")
        hasil_iou_ab[adegan] = {"R0": iou_r0, "R1": iou_r1}
        print("%s: R0=%.6f R1=%.6f Δ=%+.6f" % (
            NAMA_PENDEK[adegan], iou_r0, iou_r1, iou_r1 - iou_r0))

    # Verifikasi IoU R0 cocok dengan kanonik
    for adegan in ADEGAN:
        iou_r0 = hasil_iou_ab[adegan]["R0"]
        kanonik = KANONIK_IOU_AB[adegan]
        assert abs(iou_r0 - kanonik) < 0.0001, \
            "IoU R0 %s = %.6f tidak cocok kanonik %.4f" % (adegan, iou_r0, kanonik)
    print("✓ IoU R0 A vs B cocok kanonik (toleransi <0.0001)")

    # 4. IoU R0-pasti vs R1-pasti
    print("\n--- IoU R0-pasti vs R1-pasti ---")
    hasil_iou_r0r1 = {}
    for adegan in ADEGAN:
        iou = hitung_iou_r0_vs_r1_pasti(adegan)
        hasil_iou_r0r1[adegan] = iou
        print("%s: %.4f" % (NAMA_PENDEK[adegan], iou))

    # 5. Baseline deterministik R1
    print("\n--- Baseline Deterministik R1 ---")
    baseline_r1 = {}
    for fold_idx in range(3):
        bl = hitung_baseline_deterministik_r1(fold_idx)
        baseline_r1[fold_idx] = bl
        adegan = LABEL_FOLD[fold_idx]
        print("%s: B01_i=%.4f B01_ii=%.4f B03_i=%.4f B03_ii=%.4f All1_i=%.4f All1_ii=%.4f" % (
            NAMA_PENDEK[adegan],
            bl["B01_i"], bl["B01_ii"],
            bl["B03_i"], bl["B03_ii"],
            bl["All1_i"], bl["All1_ii"]))

    # 6. Kriteria material
    hasil_lengkap = {
        "sintetis": sintetis,
        "piksel": hasil_piksel,
        "konsensus": hasil_konsensus,
        "iou_ab": hasil_iou_ab,
        "iou_r0r1_pasti": hasil_iou_r0r1,
        "baseline_r0": BASELINE_R0,
        "baseline_r1": baseline_r1,
    }
    temuan = terapkan_kriteria_material(hasil_lengkap)
    hasil_lengkap["temuan_material"] = temuan

    print("\n--- Temuan Material ---")
    if temuan:
        for t in temuan:
            print("  MATERIAL: %s | %s | %s" % (
                t["kriteria"], t.get("adegan", ""), t.get("detail", t.get("kelas", t.get("baseline", "")))))
    else:
        print("  Tidak ada temuan material.")

    # 7. Cetak tabel
    print("\n" + "=" * 60)
    print("TABEL HASIL")
    print("=" * 60)

    print("\n### Tabel 1: Piksel Mask per Penganotasi")
    print(tabel_piksel_mask(hasil_piksel))

    print("\n### Tabel 2: Konsensus per Kelas")
    print(tabel_konsensus(hasil_konsensus))

    print("\n### Tabel 3: IoU A vs B")
    print(tabel_iou_ab(hasil_iou_ab))

    print("\n### Tabel 4: IoU R0-pasti vs R1-pasti")
    print(tabel_iou_r0_r1_pasti(hasil_iou_r0r1))

    print("\n### Tabel 5: Baseline Deterministik")
    print(tabel_baseline(BASELINE_R0, baseline_r1))

    if temuan:
        print("\n### Tabel 6: Temuan Material")
        print(tabel_temuan_material(temuan))

    return hasil_lengkap


def main():
    hasil = jalankan_analisis()
    return hasil


if __name__ == "__main__":
    main()
