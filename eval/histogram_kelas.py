# -*- coding: utf-8 -*-
r"""
Modul Analisis Histogram Per Kelas Label dan TB13 di Atas Label Konsensus Terregistrasi.

Tugas dosen pembimbing (Fase P3b/P4):
1. Memetakan kanal satelit Himawari t0:
   - B01: indeks 0, t0_B01_albedo (satuan albedo, reflektansi TOA)
   - B03: indeks 2, t0_B03_albedo (satuan albedo, reflektansi TOA)
   - B04: indeks 3, t0_B04_albedo (satuan albedo, reflektansi TOA)
   - B13: indeks 5, t0_B13_TB_kelvin (satuan Kelvin, Brightness Temperature)
2. Rekonstruksi mozaik 460x640 per adegan dari 6 irisan patch Kalteng dengan asersi
   bahwa nilai piksel tumpang tindih identik antar patch (menghindari penghitungan ganda).
3. Klasifikasi piksel mozaik ke dalam 4 kelas:
   - Kelas 1 ("pasti"): label == 1
   - "hanya-A": mask_a == 1 dan mask_b == 0
   - "hanya-B": mask_b == 1 dan mask_a == 0
   - Kelas 0: label == 0
   - Eksklusi piksel luar_bingkai (luar_bingkai == 1) dari seluruh kelas.
   - Penyaringan daylight == True untuk B01, B03, B04.
   - Perhitungan fraksi cloud_mask per kelas.
4. Bin tetap:
   - Albedo: rentang 0-1, lebar bin 0,02 (50 bin) + 1 bin overflow (>= 1.0)
   - TB13: rentang 200-330 K, lebar bin 2 K (65 bin) + overflow/underflow
5. Metrik piksel mentah:
   - Median, P10, P90, Rerata per kelas.
   - Jarak Wasserstein-1 (satuan fisik) dan Bhattacharyya (1 vs 0, hanya-A vs 0, hanya-B vs 0, hanya-A vs hanya-B).
   - Baseline B1: Ambang Otsu per kanal per adegan dan IoU terhadap label:
     (i) ragu = bukan asap
     (ii) ragu diabaikan (255 diabaikan)
6. Luaran besar di D:\upwind_data\histogram_kelas\ (CSV, JSON, PNG panel).
"""

import os
import sys
import json
import csv
from pathlib import Path
import numpy as np
import scipy.stats
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

_UPWIND_DATA_ROOT = Path(os.environ.get("UPWIND_DATA_ROOT", r"D:\upwind_data"))
DATASET_LABEL_DIR = _UPWIND_DATA_ROOT / "dataset_p3a_label_v1"
DATASET_FISIK_DIR = _UPWIND_DATA_ROOT / "dataset_p3a_fisik_v3"
HISTOGRAM_OUT_DIR = _UPWIND_DATA_ROOT / "histogram_kelas"

TARGET_ADEGAN = [
    "asap_2019-09-05",
    "asap_2019-09-14",
    "terkini_2026-10-23",
]

# Pemetaan kanal t0 dari pipeline/pembuat_dataset.py
# Indeks -> (Nama Kanal, Satuan Fisik, Tipe)
KANAL_MAPPING = {
    "B01": {"idx": 0, "nama": "t0_B01_albedo", "satuan": "albedo", "jenis": "albedo"},
    "B03": {"idx": 2, "nama": "t0_B03_albedo", "satuan": "albedo", "jenis": "albedo"},
    "B04": {"idx": 3, "nama": "t0_B04_albedo", "satuan": "albedo", "jenis": "albedo"},
    "B13": {"idx": 5, "nama": "t0_B13_TB_kelvin", "satuan": "K", "jenis": "TB"},
}

SLICES_KALTENG = [
    (0, 256, 0, 256),
    (0, 256, 192, 448),
    (0, 256, 384, 640),
    (204, 460, 0, 256),
    (204, 460, 192, 448),
    (204, 460, 384, 640),
]

H_GRID, W_GRID = 460, 640

# Definisi Bin Tetap
# Albedo: 0.0 s.d. 1.0, step 0.02 -> 50 bin reguler + 1 bin overflow (>= 1.0)
ALBEDO_BIN_WIDTH = 0.02
ALBEDO_EDGES = np.arange(0.0, 1.0 + 1e-9, ALBEDO_BIN_WIDTH)  # 51 edges -> 50 bins

# TB13: 200.0 s.d. 330.0 K, step 2.0 K -> 65 bin reguler + overflow/underflow
TB13_BIN_WIDTH = 2.0
TB13_EDGES = np.arange(200.0, 330.0 + 1e-9, TB13_BIN_WIDTH)  # 66 edges -> 65 bins


def hitung_ambang_otsu(data, nbins=256, rtol=1e-9, atol=0.0):
    """Menghitung ambang batas Otsu menggunakan numpy murni dengan titik tengah plato maksimum (toleransi relatif murni)."""
    data = np.asarray(data)
    if data.size == 0:
        return 0.0

    counts, edges = np.histogram(data, bins=nbins)
    centers = (edges[:-1] + edges[1:]) / 2.0
    N = float(data.size)

    weight1 = np.cumsum(counts) / N
    weight2 = 1.0 - weight1

    cum_mean = np.cumsum(counts * centers) / N
    total_mean = cum_mean[-1]

    valid = (weight1 > 0) & (weight2 > 0)
    variance = np.zeros_like(weight1, dtype=float)
    variance[valid] = ((total_mean * weight1[valid] - cum_mean[valid]) ** 2) / (weight1[valid] * weight2[valid])

    max_var = np.max(variance)
    if max_var <= 0:
        return float(np.mean(data))

    # Ambil nilai tengah dari seluruh bin yang mencapai variansi maksimum (plato)
    # Toleransi relatif saja (rtol=1e-9, atol=0.0) agar tidak bergantung skala variansi kanal fisik
    idx_max = np.where(np.isclose(variance, max_var, rtol=rtol, atol=atol))[0]
    return float(np.mean(centers[idx_max]))


def hitung_wasserstein(u, v):
    """Menghitung jarak Wasserstein-1 (satuan fisik) antara dua sampel 1D."""
    if len(u) == 0 or len(v) == 0:
        return float("nan")
    return float(scipy.stats.wasserstein_distance(u, v))


def hitung_bhattacharyya(p, q):
    """Menghitung jarak Bhattacharyya antara dua distribusi probabilitas diskret p dan q."""
    p_norm = p / np.sum(p) if np.sum(p) > 0 else p
    q_norm = q / np.sum(q) if np.sum(q) > 0 else q
    bc = float(np.sum(np.sqrt(p_norm * q_norm)))
    if bc <= 0.0:
        return float("inf")
    return float(-np.log(min(bc, 1.0)))


def hitung_histogram_bin_tetap(data, jenis_kanal):
    """Menghitung histogram frekuensi mentah pada bin tetap dan menghitung overflow/underflow.

    Untuk Albedo:
      - 50 bin reguler: [0.0, 0.02), ..., [0.98, 1.00]
      - underflow: < 0.0
      - overflow: > 1.0
    Untuk TB13:
      - 65 bin reguler: [200, 202), ..., [328, 330]
      - underflow: < 200.0
      - overflow: > 330.0
    """
    data = np.asarray(data)
    total_px = data.size
    if total_px == 0:
        return {
            "counts": [],
            "edges": [],
            "densitas": [],
            "underflow_count": 0,
            "overflow_count": 0,
            "underflow_frac": 0.0,
            "overflow_frac": 0.0,
            "total_px": 0,
        }

    if jenis_kanal == "albedo":
        edges = ALBEDO_EDGES
        width = ALBEDO_BIN_WIDTH
        underflow_mask = data < 0.0
        overflow_mask = data > 1.0
        in_range_data = data[(data >= 0.0) & (data <= 1.0)]
    else:  # TB13
        edges = TB13_EDGES
        width = TB13_BIN_WIDTH
        underflow_mask = data < 200.0
        overflow_mask = data > 330.0
        in_range_data = data[(data >= 200.0) & (data <= 330.0)]

    counts, _ = np.histogram(in_range_data, bins=edges)
    underflow_cnt = int(np.sum(underflow_mask))
    overflow_cnt = int(np.sum(overflow_mask))

    # Normalisasi densitas: counts / (total_px * bin_width)
    densitas = counts.astype(float) / (float(total_px) * width) if total_px > 0 else np.zeros_like(counts, dtype=float)

    return {
        "counts": counts.tolist(),
        "edges": edges.tolist(),
        "densitas": densitas.tolist(),
        "underflow_count": underflow_cnt,
        "overflow_count": overflow_cnt,
        "underflow_frac": float(underflow_cnt) / total_px if total_px > 0 else 0.0,
        "overflow_frac": float(overflow_cnt) / total_px if total_px > 0 else 0.0,
        "total_px": int(total_px),
    }


def muat_dan_rekonstruksi_mozaik(scene_id, label_dir=DATASET_LABEL_DIR, fisik_dir=DATASET_FISIK_DIR):
    """Rekonstruksi mozaik 460x640 dari 6 irisan patch Kalteng dengan asersi kesamaan tumpang tindih."""
    manifest_path = label_dir / "manifest.json"
    if not manifest_path.exists():
        raise FileNotFoundError(f"Manifest tidak ditemukan di {manifest_path}")

    with open(manifest_path, "r", encoding="utf-8") as f:
        meta_all = json.load(f)

    patches_sc = [p for p in meta_all["patches"] if p["scene_id"] == scene_id]
    if len(patches_sc) != 6:
        raise ValueError(f"Diharapkan 6 patch untuk {scene_id}, ditemukan {len(patches_sc)}")

    patches_sc.sort(key=lambda x: x["patch_idx"])

    # Canvas mozaik
    feat_full = np.zeros((15, H_GRID, W_GRID), dtype=np.float32)
    cloud_full = np.zeros((H_GRID, W_GRID), dtype=np.uint8)
    daylight_full = np.zeros((H_GRID, W_GRID), dtype=bool)
    lbl_full = np.zeros((H_GRID, W_GRID), dtype=np.uint8)
    ma_full = np.zeros((H_GRID, W_GRID), dtype=np.uint8)
    mb_full = np.zeros((H_GRID, W_GRID), dtype=np.uint8)
    lb_full = np.zeros((H_GRID, W_GRID), dtype=np.uint8)

    terisi = np.zeros((H_GRID, W_GRID), dtype=bool)

    for p in patches_sc:
        p_idx = p["patch_idx"]
        r0, r1 = p["row_slice"]
        c0, c1 = p["col_slice"]

        npz_lbl_path = label_dir / f"{p['patch_id']}.npz"
        npz_fis_path = fisik_dir / f"{p['patch_id']}.npz"

        if not npz_lbl_path.exists() or not npz_fis_path.exists():
            raise FileNotFoundError(f"Berkas npz tidak ditemukan: {npz_lbl_path} atau {npz_fis_path}")

        d_lbl = np.load(npz_lbl_path)
        d_fis = np.load(npz_fis_path)

        p_lbl = d_lbl["label"]
        p_ma = d_lbl["mask_a"]
        p_mb = d_lbl["mask_b"]
        p_lb = d_lbl["luar_bingkai"]

        p_feat = d_fis["features"]
        p_cloud = d_fis["cloud_mask"]
        p_daylight = bool(d_fis["daylight"])

        # Uji asersi tumpang tindih bila area telah terisi sebagian
        overlap_mask = terisi[r0:r1, c0:c1]
        if np.any(overlap_mask):
            # Asersi data label identik
            np.testing.assert_array_equal(
                lbl_full[r0:r1, c0:c1][overlap_mask],
                p_lbl[overlap_mask],
                err_msg=f"Disparitas tumpang tindih label pada patch {p_idx} adegan {scene_id}",
            )
            np.testing.assert_array_equal(
                ma_full[r0:r1, c0:c1][overlap_mask],
                p_ma[overlap_mask],
                err_msg=f"Disparitas tumpang tindih mask_a pada patch {p_idx} adegan {scene_id}",
            )
            np.testing.assert_array_equal(
                mb_full[r0:r1, c0:c1][overlap_mask],
                p_mb[overlap_mask],
                err_msg=f"Disparitas tumpang tindih mask_b pada patch {p_idx} adegan {scene_id}",
            )
            np.testing.assert_array_equal(
                lb_full[r0:r1, c0:c1][overlap_mask],
                p_lb[overlap_mask],
                err_msg=f"Disparitas tumpang tindih luar_bingkai pada patch {p_idx} adegan {scene_id}",
            )
            # Asersi data fisik identik
            np.testing.assert_allclose(
                feat_full[:, r0:r1, c0:c1][:, overlap_mask],
                p_feat[:, overlap_mask],
                rtol=1e-5,
                atol=1e-5,
                err_msg=f"Disparitas tumpang tindih fitur fisik pada patch {p_idx} adegan {scene_id}",
            )
            np.testing.assert_array_equal(
                cloud_full[r0:r1, c0:c1][overlap_mask],
                p_cloud[overlap_mask],
                err_msg=f"Disparitas tumpang tindih cloud_mask pada patch {p_idx} adegan {scene_id}",
            )

        # Salin ke mozaik
        feat_full[:, r0:r1, c0:c1] = p_feat
        cloud_full[r0:r1, c0:c1] = p_cloud
        daylight_full[r0:r1, c0:c1] = p_daylight
        lbl_full[r0:r1, c0:c1] = p_lbl
        ma_full[r0:r1, c0:c1] = p_ma
        mb_full[r0:r1, c0:c1] = p_mb
        lb_full[r0:r1, c0:c1] = p_lb

        terisi[r0:r1, c0:c1] = True

    # Pastikan seluruh mozaik terisi tanpa celah
    assert np.all(terisi), f"Ada piksel yang belum terisi pada mozaik {scene_id}"

    return {
        "scene_id": scene_id,
        "features": feat_full,
        "cloud_mask": cloud_full,
        "daylight": daylight_full,
        "label": lbl_full,
        "mask_a": ma_full,
        "mask_b": mb_full,
        "luar_bingkai": lb_full,
    }


def proses_adegan_dan_kanal(mozaik, out_dir=HISTOGRAM_OUT_DIR):
    """Memproses klasifikasi piksel, histogram bin tetap, metrik piksel mentah, dan baseline Otsu."""
    out_dir.mkdir(parents=True, exist_ok=True)
    scene_id = mozaik["scene_id"]

    total_px = H_GRID * W_GRID  # 294.400
    lb = mozaik["luar_bingkai"] == 1
    px_luar_bingkai = int(np.sum(lb))
    valid_mask = ~lb  # 286.720 piksel

    # Klasifikasi 4 kelas
    lbl = mozaik["label"]
    ma = mozaik["mask_a"]
    mb = mozaik["mask_b"]
    cloud = mozaik["cloud_mask"]
    daylight = mozaik["daylight"]

    mask_1 = (lbl == 1) & valid_mask
    mask_a = (ma == 1) & (mb == 0) & valid_mask
    mask_b = (mb == 1) & (ma == 0) & valid_mask
    mask_0 = (lbl == 0) & valid_mask

    # Asersi partisi 100% dari valid_mask
    mask_gabung = mask_1 | mask_a | mask_b | mask_0
    assert np.array_equal(mask_gabung, valid_mask), f"Partisi kelas tidak mencakup 100% valid piksel pada {scene_id}"

    # Jumlah piksel per kelas
    counts_kelas = {
        "kelas_1": int(np.sum(mask_1)),
        "hanya_A": int(np.sum(mask_a)),
        "hanya_B": int(np.sum(mask_b)),
        "kelas_0": int(np.sum(mask_0)),
    }

    # Fraksi cloud_mask per kelas
    cloud_fracs = {
        "kelas_1": float(np.sum(cloud[mask_1] == 1)) / counts_kelas["kelas_1"] if counts_kelas["kelas_1"] > 0 else 0.0,
        "hanya_A": float(np.sum(cloud[mask_a] == 1)) / counts_kelas["hanya_A"] if counts_kelas["hanya_A"] > 0 else 0.0,
        "hanya_B": float(np.sum(cloud[mask_b] == 1)) / counts_kelas["hanya_B"] if counts_kelas["hanya_B"] > 0 else 0.0,
        "kelas_0": float(np.sum(cloud[mask_0] == 1)) / counts_kelas["kelas_0"] if counts_kelas["kelas_0"] > 0 else 0.0,
    }

    hasil_kanal = {}

    for nama_k, k_info in KANAL_MAPPING.items():
        k_idx = k_info["idx"]
        k_jenis = k_info["jenis"]
        feat_k = mozaik["features"][k_idx]

        # Filter piksel sah per kanal
        if k_jenis == "albedo":
            # Syarat albedo: valid_mask dan daylight == True
            px_non_daylight = int(np.sum(valid_mask & (~daylight)))
            sah_mask = valid_mask & daylight
        else:
            px_non_daylight = 0
            sah_mask = valid_mask

        # Data per kelas
        val_1 = feat_k[mask_1 & sah_mask]
        val_a = feat_k[mask_a & sah_mask]
        val_b = feat_k[mask_b & sah_mask]
        val_0 = feat_k[mask_0 & sah_mask]
        val_all_sah = feat_k[sah_mask]

        # 1. Statistik deskriptif piksel mentah
        stats_raw = {}
        for c_nama, arr in [("kelas_1", val_1), ("hanya_A", val_a), ("hanya_B", val_b), ("kelas_0", val_0)]:
            if len(arr) > 0:
                stats_raw[c_nama] = {
                    "count": int(len(arr)),
                    "mean": float(np.mean(arr)),
                    "median": float(np.median(arr)),
                    "p10": float(np.percentile(arr, 10)),
                    "p90": float(np.percentile(arr, 90)),
                }
            else:
                stats_raw[c_nama] = {
                    "count": 0,
                    "mean": None,
                    "median": None,
                    "p10": None,
                    "p90": None,
                }

        # 2. Histogram bin tetap
        hist_1 = hitung_histogram_bin_tetap(val_1, k_jenis)
        hist_a = hitung_histogram_bin_tetap(val_a, k_jenis)
        hist_b = hitung_histogram_bin_tetap(val_b, k_jenis)
        hist_0 = hitung_histogram_bin_tetap(val_0, k_jenis)

        # 3. Jarak Wasserstein-1 (satuan fisik murni)
        w1_1_vs_0 = hitung_wasserstein(val_1, val_0)
        w1_a_vs_0 = hitung_wasserstein(val_a, val_0)
        w1_b_vs_0 = hitung_wasserstein(val_b, val_0)
        w1_a_vs_b = hitung_wasserstein(val_a, val_b)

        # 4. Jarak Bhattacharyya (dari histogram frekuensi diskret pada bin yang sama)
        bhat_1_vs_0 = hitung_bhattacharyya(np.array(hist_1["counts"]), np.array(hist_0["counts"]))
        bhat_a_vs_0 = hitung_bhattacharyya(np.array(hist_a["counts"]), np.array(hist_0["counts"]))
        bhat_b_vs_0 = hitung_bhattacharyya(np.array(hist_b["counts"]), np.array(hist_0["counts"]))
        bhat_a_vs_b = hitung_bhattacharyya(np.array(hist_a["counts"]), np.array(hist_b["counts"]))

        # 5. Baseline B1: Ambang Otsu dan IoU
        t_otsu = hitung_ambang_otsu(val_all_sah, nbins=256)

        # Tentukan prediksi biner terhadap threshold Otsu
        # Untuk albedo, asap > darat/laut (val >= t_otsu)
        # Untuk TB13, evaluasi polaritas val <= t_otsu (asap dingin) dan val >= t_otsu (asap panas)
        if k_jenis == "albedo":
            pred_asap = feat_k >= t_otsu
        else:
            # Pada TB13, asap bersuhu lebih rendah dari darat tropis siang hari (polaritas val <= t_otsu)
            # Uji kedua polaritas terhadap kelas 1 untuk menentukan arah bermakna
            iou_le = np.sum((feat_k <= t_otsu) & mask_1) / np.sum((feat_k <= t_otsu) | mask_1) if np.sum((feat_k <= t_otsu) | mask_1) > 0 else 0.0
            iou_ge = np.sum((feat_k >= t_otsu) & mask_1) / np.sum((feat_k >= t_otsu) | mask_1) if np.sum((feat_k >= t_otsu) | mask_1) > 0 else 0.0
            pred_asap = (feat_k <= t_otsu) if iou_le >= iou_ge else (feat_k >= t_otsu)
            polaritas_tb = "<= t_otsu" if iou_le >= iou_ge else ">= t_otsu"

        # Evaluasi IoU dua skenario wajib:
        # (i) Skenario 'ragu = bukan asap': GT = (label == 1) di seluruh sah_mask
        gt_sken_i = (lbl == 1) & sah_mask
        pred_sken_i = pred_asap & sah_mask
        inter_i = np.sum(pred_sken_i & gt_sken_i)
        union_i = np.sum(pred_sken_i | gt_sken_i)
        iou_sken_i = float(inter_i) / float(union_i) if union_i > 0 else 0.0

        # (ii) Skenario 'ragu diabaikan': Evaluasi HANYA pada piksel kelas 1 atau kelas 0
        eval_mask_ii = ((lbl == 1) | (lbl == 0)) & sah_mask
        gt_sken_ii = (lbl == 1) & eval_mask_ii
        pred_sken_ii = pred_asap & eval_mask_ii
        inter_ii = np.sum(pred_sken_ii & gt_sken_ii)
        union_ii = np.sum(pred_sken_ii | gt_sken_ii)
        iou_sken_ii = float(inter_ii) / float(union_ii) if union_ii > 0 else 0.0

        # Simpan CSV hitungan mentah
        csv_file = out_dir / f"histogram_hitungan_mentah_{scene_id}_{nama_k}.csv"
        with open(csv_file, "w", newline="", encoding="utf-8") as f_csv:
            writer = csv.writer(f_csv)
            writer.writerow(["bin_idx", "edge_kiri", "edge_kanan", "kelas_1", "hanya_A", "hanya_B", "kelas_0"])
            edges = hist_1["edges"]
            for b_idx in range(len(edges) - 1):
                writer.writerow([
                    b_idx,
                    round(edges[b_idx], 4),
                    round(edges[b_idx + 1], 4),
                    hist_1["counts"][b_idx],
                    hist_a["counts"][b_idx],
                    hist_b["counts"][b_idx],
                    hist_0["counts"][b_idx],
                ])
            # Baris overflow / underflow
            writer.writerow(["underflow", "< min", round(edges[0], 4), hist_1["underflow_count"], hist_a["underflow_count"], hist_b["underflow_count"], hist_0["underflow_count"]])
            writer.writerow(["overflow", round(edges[-1], 4), "> max", hist_1["overflow_count"], hist_a["overflow_count"], hist_b["overflow_count"], hist_0["overflow_count"]])

        # Simpan visual panel PNG
        png_file = out_dir / f"panel_histogram_{scene_id}_{nama_k}.png"
        buat_panel_png(
            png_file,
            scene_id,
            nama_k,
            k_info,
            hist_1,
            hist_a,
            hist_b,
            hist_0,
            stats_raw,
            t_otsu,
            iou_sken_i,
            iou_sken_ii,
            w1_1_vs_0,
            w1_a_vs_b,
        )

        hasil_kanal[nama_k] = {
            "nama_kanal": k_info["nama"],
            "satuan": k_info["satuan"],
            "jenis": k_jenis,
            "px_dibuang": {
                "luar_bingkai": px_luar_bingkai,
                "non_daylight": px_non_daylight,
            },
            "stats_raw": stats_raw,
            "fraksi_di_luar_rentang": {
                "kelas_1": hist_1["underflow_frac"] + hist_1["overflow_frac"],
                "hanya_A": hist_a["underflow_frac"] + hist_a["overflow_frac"],
                "hanya_B": hist_b["underflow_frac"] + hist_b["overflow_frac"],
                "kelas_0": hist_0["underflow_frac"] + hist_0["overflow_frac"],
            },
            "jarak_wasserstein": {
                "1_vs_0": w1_1_vs_0,
                "hanya_A_vs_0": w1_a_vs_0,
                "hanya_B_vs_0": w1_b_vs_0,
                "hanya_A_vs_hanya_B": w1_a_vs_b,
            },
            "jarak_bhattacharyya": {
                "1_vs_0": bhat_1_vs_0,
                "hanya_A_vs_0": bhat_a_vs_0,
                "hanya_B_vs_0": bhat_b_vs_0,
                "hanya_A_vs_hanya_B": bhat_a_vs_b,
            },
            "baseline_otsu": {
                "ambang_otsu": t_otsu,
                "polaritas": (">=" if k_jenis == "albedo" else polaritas_tb),
                "iou_skenario_i_ragu_bukan": iou_sken_i,
                "iou_skenario_ii_ragu_diabaikan": iou_sken_ii,
            },
            "berkas_csv": str(csv_file),
            "berkas_png": str(png_file),
        }

    hasil_adegan = {
        "scene_id": scene_id,
        "satelit": "Himawari-9" if "2026" in scene_id else "Himawari-8",
        "total_piksel_grid": total_px,
        "piksel_luar_bingkai": px_luar_bingkai,
        "piksel_sah": int(np.sum(valid_mask)),
        "jumlah_piksel_kelas": counts_kelas,
        "fraksi_cloud_mask_per_kelas": cloud_fracs,
        "kanal": hasil_kanal,
    }

    # Simpan JSON metrik adegan
    json_file = out_dir / f"metrik_histogram_{scene_id}.json"
    with open(json_file, "w", encoding="utf-8") as f_json:
        json.dump(hasil_adegan, f_json, indent=2)

    return hasil_adegan


def buat_panel_png(
    png_path,
    scene_id,
    nama_k,
    k_info,
    hist_1,
    hist_a,
    hist_b,
    hist_0,
    stats,
    t_otsu,
    iou_i,
    iou_ii,
    w1_1v0,
    w1_avb,
):
    """Membuat gambar panel histogram densitas per kelas dengan anotasi metrik lengkap."""
    fig, ax = plt.subplots(figsize=(10, 6), dpi=150)

    edges = np.array(hist_1["edges"])
    bin_centers = (edges[:-1] + edges[1:]) / 2.0

    ax.plot(bin_centers, hist_1["densitas"], label=f"Kelas 1 Pasti (n={stats['kelas_1']['count']:,})", color="tab:green", lw=2)
    ax.plot(bin_centers, hist_a["densitas"], label=f"Hanya A (n={stats['hanya_A']['count']:,})", color="goldenrod", lw=1.8, ls="--")
    ax.plot(bin_centers, hist_b["densitas"], label=f"Hanya B (n={stats['hanya_B']['count']:,})", color="crimson", lw=1.8, ls="-.")
    ax.plot(bin_centers, hist_0["densitas"], label=f"Kelas 0 Bukan (n={stats['kelas_0']['count']:,})", color="tab:blue", lw=1.5, alpha=0.7)

    # Garis Otsu
    ax.axvline(t_otsu, color="black", ls=":", lw=2, label=f"Ambang Otsu ({t_otsu:.3f})")

    satelit = "Himawari-9" if "2026" in scene_id else "Himawari-8"
    satuan = k_info["satuan"]
    ax.set_title(f"Histogram Densitas {nama_k} ({k_info['nama']}) | {scene_id} [{satelit}]", fontsize=12, fontweight="bold")
    ax.set_xlabel(f"Nilai Fitur ({satuan})", fontsize=11)
    ax.set_ylabel("Densitas Frekuensi", fontsize=11)
    ax.grid(True, linestyle="--", alpha=0.5)

    # Kotak Teks Anotasi Metrik
    info_text = (
        f"Baseline Otsu:\n"
        f"  Ambang = {t_otsu:.3f} {satuan}\n"
        f"  IoU (ragu=0)  = {iou_i:.4f}\n"
        f"  IoU (ragu abaikan) = {iou_ii:.4f}\n\n"
        f"Jarak Wasserstein-1:\n"
        f"  1 vs 0 = {w1_1v0:.4f} {satuan}\n"
        f"  A vs B = {w1_avb:.4f} {satuan}\n\n"
        f"Median (P10 - P90):\n"
        f"  1 : {stats['kelas_1']['median']:.3f} ({stats['kelas_1']['p10']:.3f} - {stats['kelas_1']['p90']:.3f})\n"
        f"  A : {stats['hanya_A']['median']:.3f} ({stats['hanya_A']['p10']:.3f} - {stats['hanya_A']['p90']:.3f})\n"
        f"  B : {stats['hanya_B']['median']:.3f} ({stats['hanya_B']['p10']:.3f} - {stats['hanya_B']['p90']:.3f})\n"
        f"  0 : {stats['kelas_0']['median']:.3f} ({stats['kelas_0']['p10']:.3f} - {stats['kelas_0']['p90']:.3f})"
    )

    ax.text(
        0.98,
        0.95,
        info_text,
        transform=ax.transAxes,
        fontsize=9,
        verticalalignment="top",
        horizontalalignment="right",
        bbox=dict(boxstyle="round,pad=0.5", facecolor="white", edgecolor="gray", alpha=0.9),
    )

    ax.legend(loc="upper left", fontsize=9)
    plt.tight_layout()
    plt.savefig(str(png_path))
    plt.close(fig)


def hitung_rincian_hanya_b_awan_dingin_per_patch(scene_id, label_dir=DATASET_LABEL_DIR, fisik_dir=DATASET_FISIK_DIR):
    """Menghitung rincian piksel hanya-B yang beririsan dengan cloud_mask == 1 per patch p00-p05."""
    rincian = []
    for idx, (r0, r1, c0, c1) in enumerate(SLICES_KALTENG):
        p_id = f"patch_{scene_id}_kalteng_p{idx:02d}.npz"
        d_lbl = np.load(label_dir / p_id)
        d_fis = np.load(fisik_dir / p_id)

        ma = d_lbl["mask_a"]
        mb = d_lbl["mask_b"]
        lb = d_lbl["luar_bingkai"]
        cloud = d_fis["cloud_mask"]

        hanya_b = (mb == 1) & (ma == 0) & (lb == 0)
        hanya_b_cold = hanya_b & (cloud == 1)

        n_b = int(np.sum(hanya_b))
        n_cold = int(np.sum(hanya_b_cold))
        pct = (float(n_cold) / float(n_b) * 100.0) if n_b > 0 else 0.0

        rincian.append({
            "patch_id": f"p{idx:02d}",
            "row_slice": [r0, r1],
            "col_slice": [c0, c1],
            "hanya_b_total": n_b,
            "hanya_b_cold": n_cold,
            "persen_cold_dari_b": pct,
        })
    return rincian


def buat_overlay_hanya_b_awan_dingin(mozaik, out_dir=HISTOGRAM_OUT_DIR):
    """Membuat gambar overlay PNG di atas citra RGB visual:
    - Kelas 1 Pasti (hijau)
    - Hanya-B biasa (merah)
    - Hanya-B irisan awan dingin (TB13 < 265 K / cloud_mask == 1) (sian terang)
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    scene_id = mozaik["scene_id"]
    out_path = out_dir / f"overlay_hanya_b_awan_dingin_{scene_id}.png"

    feat = mozaik["features"]
    cloud = mozaik["cloud_mask"]
    lbl = mozaik["label"]
    ma = mozaik["mask_a"]
    mb = mozaik["mask_b"]
    lb = mozaik["luar_bingkai"]

    valid = lb == 0

    # Resep render visual RGB dari albedo B03 (Red), B02 (Green), B01 (Blue)
    max_ref = 0.75
    r_c = np.clip(feat[2] / max_ref, 0.0, 1.0) ** (1.0 / 1.2) * 255.0
    g_c = np.clip(feat[1] / max_ref, 0.0, 1.0) ** (1.0 / 1.2) * 255.0
    b_c = np.clip(feat[0] / max_ref, 0.0, 1.0) ** (1.0 / 1.2) * 255.0
    rgb = np.stack([r_c, g_c, b_c], axis=-1).astype(np.uint8)

    # Masker kelas
    mask_1 = (lbl == 1) & valid
    hanya_b = (mb == 1) & (ma == 0) & valid
    hanya_b_cold = hanya_b & (cloud == 1)
    hanya_b_warm = hanya_b & (cloud == 0)

    # Kanvas overlay dengan blending semitransparan
    overlay = rgb.copy()
    alpha = 0.45

    if np.any(hanya_b_warm):
        overlay[hanya_b_warm] = ((1 - alpha) * rgb[hanya_b_warm] + alpha * np.array([255, 60, 60])).astype(np.uint8)
    if np.any(hanya_b_cold):
        overlay[hanya_b_cold] = ((1 - alpha) * rgb[hanya_b_cold] + alpha * np.array([0, 255, 255])).astype(np.uint8)
    if np.any(mask_1):
        overlay[mask_1] = ((1 - alpha) * rgb[mask_1] + alpha * np.array([50, 255, 50])).astype(np.uint8)

    # Outline kontur 1 px untuk hanya_b_cold agar kontras tinggi terlihat
    from scipy.ndimage import binary_dilation
    border_cold = binary_dilation(hanya_b_cold, iterations=1) & (~hanya_b_cold)
    overlay[border_cold] = [0, 255, 255]

    fig, ax = plt.subplots(figsize=(10, 7.5), dpi=150)
    ax.imshow(overlay)
    ax.set_title(
        f"Overlay Hanya-B Irisan Awan Dingin (TB13 < 265 K) | {scene_id}\n"
        f"Hijau=Kelas 1 Pasti ({np.sum(mask_1):,}) | Merah=Hanya-B Biasa ({np.sum(hanya_b_warm):,}) | Sian=Hanya-B Awan Dingin ({np.sum(hanya_b_cold):,})",
        fontsize=11,
        fontweight="bold",
    )
    ax.axis("off")
    plt.tight_layout()
    plt.savefig(str(out_path), bbox_inches="tight")
    plt.close(fig)

    return out_path, int(np.sum(hanya_b)), int(np.sum(hanya_b_cold))


def jalankan_seluruh_analisis():
    """Menjalankan rekonstruksi mozaik dan analisis histogram untuk ketiga adegan pilot."""
    print("=" * 70)
    print("ANALISIS HISTOGRAM PER KELAS LABEL DAN TB13")
    print("=" * 70)

    ringkasan_semua = {}
    rincian_b_cold_14sep = None

    for sc in TARGET_ADEGAN:
        print(f"\n[PROSES] Memuat dan merekonstruksi mozaik adegan: {sc}...")
        mozaik = muat_dan_rekonstruksi_mozaik(sc)
        print(f"  -> Asersi tumpang tindih lulus. Mozaik terisi sempurna 460x640.")

        print(f"[PROSES] Menghitung histogram dan metrik untuk 4 kanal (B01, B03, B04, B13)...")
        hasil = proses_adegan_dan_kanal(mozaik)

        # Buat overlay awan dingin khusus hanya-B (terutama untuk 14 Sep)
        overlay_path, n_b_tot, n_b_cld = buat_overlay_hanya_b_awan_dingin(mozaik)
        hasil["overlay_hanya_b_awan_dingin"] = str(overlay_path)
        print(f"  -> Overlay tersimpan: {overlay_path} (Hanya-B cold={n_b_cld:,} / {n_b_tot:,})")

        if sc == "asap_2019-09-14":
            rincian_b_cold_14sep = hitung_rincian_hanya_b_awan_dingin_per_patch(sc)
            hasil["rincian_hanya_b_cold_per_patch"] = rincian_b_cold_14sep
            print(f"  -> Rincian Hanya-B Cold 14 Sep per patch dihitung: {len(rincian_b_cold_14sep)} patch.")

        ringkasan_semua[sc] = hasil

        pk = hasil["jumlah_piksel_kelas"]
        print(f"  -> Piksel Kelas: Pasti(1)={pk['kelas_1']:,}, Hanya-A={pk['hanya_A']:,}, Hanya-B={pk['hanya_B']:,}, Kelas-0={pk['kelas_0']:,}")
        for k in ["B01", "B03", "B04", "B13"]:
            m = hasil["kanal"][k]
            ot = m["baseline_otsu"]
            w1 = m["jarak_wasserstein"]["1_vs_0"]
            print(f"  -> Kanal {k} ({m['satuan']}): W1(1 vs 0)={w1:.4f}, Otsu={ot['ambang_otsu']:.3f}, IoU(ragu=0)={ot['iou_skenario_i_ragu_bukan']:.4f}, IoU(abaikan)={ot['iou_skenario_ii_ragu_diabaikan']:.4f}")

    global_file = HISTOGRAM_OUT_DIR / "ringkasan_semua_adegan.json"
    with open(global_file, "w", encoding="utf-8") as f:
        json.dump(ringkasan_semua, f, indent=2)
    print(f"\n[SUKSES] Ringkasan global tersimpan di: {global_file}")
    return ringkasan_semua



if __name__ == "__main__":
    jalankan_seluruh_analisis()
