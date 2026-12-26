# -*- coding: utf-8 -*-
"""
Pengujian unit untuk modul inferensi dan artefak dasbor hasil model (Langkah 1 & 2):
1. Verifikasi fold k hanya dipasangkan dengan adegan k (LOEO).
2. Verifikasi ukuran (640x460), mode kanal (RGBA), dan transparansi (alpha 0) berkas PNG.
3. Verifikasi bounding box georeferensi [109.8, -4.8, 116.2, -0.2] dan piksel 0.01 derajat.
4. Verifikasi rumus perhitungan luas km2 dengan koreksi cos(lintang).
5. Verifikasi integritas kontrak SmokeFrame pada 18 berkas JSON hasil inferensi.
"""

import json
import math
import os
import struct
from pathlib import Path
import numpy as np
import pytest

from pipeline.inferensi_hasil_dasbor import (
    FOLD_SCENE_MAP,
    BBOX_KALTENG,
    PIXEL_SIZE_DEG,
    H_GRID,
    W_GRID,
    hitung_luas_km2_mosaik,
    buat_overlay_pred_biner,
    buat_overlay_probabilitas,
    buat_overlay_label_konsensus,
    buat_overlay_selisih,
    DIR_OUTPUT_DEFAULT,
)


def baca_dimensi_png(path: Path) -> tuple[int, int, int]:
    """Membaca lebar, tinggi, dan bit-depth/color-type dari header IHDR PNG."""
    with open(path, "rb") as f:
        header = f.read(30)
    assert header[:8] == b"\x89PNG\r\n\x1a\n", "Bukan berkas PNG valid"
    width, height, bit_depth, color_type = struct.unpack(">IIBB", header[16:26])
    return width, height, color_type


def test_fold_k_hanya_dipasangkan_dengan_adegan_k():
    """Memastikan aturan LOEO ketat: fold k hanya dipasangkan dengan adegan k."""
    assert FOLD_SCENE_MAP[0] == "asap_2019-09-05"
    assert FOLD_SCENE_MAP[1] == "asap_2019-09-14"
    assert FOLD_SCENE_MAP[2] == "terkini_2026-10-23"

    # Verifikasi isi index.json bila sudah diterbitkan
    index_file = DIR_OUTPUT_DEFAULT / "index.json"
    if index_file.exists():
        with open(index_file, "r", encoding="utf-8") as f:
            data = json.load(f)
        runs = data["runs"]
        assert len(runs) == 18
        for r in runs:
            fd = r["fold"]
            expected_scene = FOLD_SCENE_MAP[fd]
            assert r["scene_id"] == expected_scene, f"Fold {fd} salah dipasangkan dengan {r['scene_id']}"


def test_bounds_geografis_dan_resolusi():
    """Memastikan bounds geografis tepat dan konsisten dengan grid 460x640."""
    min_lon, min_lat, max_lon, max_lat = BBOX_KALTENG
    assert min_lon == 109.8
    assert min_lat == -4.8
    assert max_lon == 116.2
    assert max_lat == -0.2

    # Verifikasi ukuran span bujur dan lintang
    span_lon = max_lon - min_lon  # 6.4 derajat
    span_lat = max_lat - min_lat  # 4.6 derajat

    assert math.isclose(span_lon, W_GRID * PIXEL_SIZE_DEG, rel_tol=1e-6)
    assert math.isclose(span_lat, H_GRID * PIXEL_SIZE_DEG, rel_tol=1e-6)


def test_rumus_luas_cos_lintang():
    """Memastikan perhitungan luas km2 memperhitungkan kelengkungan cos(lintang)."""
    # 1. Mask nol -> luas harus 0.0
    mask_nol = np.zeros((H_GRID, W_GRID), dtype=np.uint8)
    assert hitung_luas_km2_mosaik(mask_nol) == 0.0

    # 2. Satu piksel di baris 0 (lintang ~ -0.205 deg) vs baris 459 (lintang ~ -4.795 deg)
    mask_utara = np.zeros((H_GRID, W_GRID), dtype=np.uint8)
    mask_utara[0, 0] = 1
    luas_utara = hitung_luas_km2_mosaik(mask_utara)

    mask_selatan = np.zeros((H_GRID, W_GRID), dtype=np.uint8)
    mask_selatan[459, 0] = 1
    luas_selatan = hitung_luas_km2_mosaik(mask_selatan)

    # Karena |lintang selatan| (4.795 deg) > |lintang utara| (0.205 deg),
    # cos(4.795 deg) < cos(0.205 deg), sehingga luas_selatan harus lebih kecil dari luas_utara
    assert luas_utara > 0.0
    assert luas_selatan > 0.0
    assert luas_selatan < luas_utara


def test_ukuran_dan_alpha_overlay_png():
    """Memastikan berkas overlay PNG memiliki ukuran 640x460 dan alpha transparan untuk non-asap."""
    pred_biner = np.zeros((H_GRID, W_GRID), dtype=np.uint8)
    pred_biner[100:150, 100:150] = 1

    rgba = buat_overlay_pred_biner(pred_biner)
    assert rgba.shape == (H_GRID, W_GRID, 4)
    # Area bukan asap harus alpha = 0
    assert np.all(rgba[0:50, 0:50, 3] == 0)
    # Area asap harus alpha > 0
    assert np.all(rgba[100:150, 100:150, 3] == 190)

    # Probabilitas
    prob = np.zeros((H_GRID, W_GRID), dtype=np.float32)
    prob[100:150, 100:150] = 0.85
    rgba_prob = buat_overlay_probabilitas(prob)
    assert rgba_prob.shape == (H_GRID, W_GRID, 4)
    assert np.all(rgba_prob[0:50, 0:50, 3] == 0)
    assert np.all(rgba_prob[100:150, 100:150, 3] > 0)

    # Selisih matriks kesalahan (aksesibel / ramah buta warna)
    lbl = np.zeros((H_GRID, W_GRID), dtype=np.uint8)
    lbl[120:170, 120:170] = 1
    lb = np.zeros((H_GRID, W_GRID), dtype=np.uint8)
    rgba_selisih = buat_overlay_selisih(pred_biner, lbl, lb)
    assert rgba_selisih.shape == (H_GRID, W_GRID, 4)
    # TP (120..150, 120..150) -> Hijau #2ca02c (44, 160, 44, 230)
    assert np.all(rgba_selisih[125:145, 125:145, :3] == [44, 160, 44])
    # FP (100..120, 100..120) -> Oranye #ff7f0e (255, 127, 14, 230)
    assert np.all(rgba_selisih[105:115, 105:115, :3] == [255, 127, 14])
    # FN (150..170, 150..170) -> Biru #1f77b4 (31, 119, 180, 230)
    assert np.all(rgba_selisih[155:165, 155:165, :3] == [31, 119, 180])


def test_warna_selisih_saling_berbeda_dan_bukan_prediksi():
    """
    Memastikan warna TP, FP, dan FN saling berbeda satu sama lain,
    berbeda dari warna prediksi biner [239, 68, 68], dan berbeda dari label konsensus.
    """
    p = np.array([[1, 1, 0]], dtype=np.uint8)
    y = np.array([[1, 0, 1]], dtype=np.uint8)
    lb = np.array([[0, 0, 0]], dtype=np.uint8)
    
    selisih = buat_overlay_selisih(p, y, lb)
    warna_tp = tuple(selisih[0, 0, :3])
    warna_fp = tuple(selisih[0, 1, :3])
    warna_fn = tuple(selisih[0, 2, :3])
    
    pred_biner = buat_overlay_pred_biner(np.array([[1]], dtype=np.uint8))
    warna_pred = tuple(pred_biner[0, 0, :3])
    
    lbl_konsensus = buat_overlay_label_konsensus(np.array([[1]], dtype=np.uint8))
    warna_label = tuple(lbl_konsensus[0, 0, :3])
    
    # 1. Ketiga kelas selisih saling berbeda
    assert warna_tp != warna_fp
    assert warna_tp != warna_fn
    assert warna_fp != warna_fn
    
    # 2. Tidak ada yang sama dengan warna prediksi biner
    assert warna_tp != warna_pred
    assert warna_fp != warna_pred, f"Warna FP {warna_fp} tidak boleh sama dengan prediksi {warna_pred}"
    assert warna_fn != warna_pred
    
    # 3. Tidak ada yang sama dengan warna label konsensus
    assert warna_tp != warna_label
    assert warna_fp != warna_label
    assert warna_fn != warna_label


def test_metrik_18_run_konsisten_dan_positif():
    """
    Memverifikasi bahwa presisi, recall, dan F1 untuk semua 18 run bundel SmokeFrame:
    1. Bernilai > 0 jika model memprediksi ada asap (n_pos_pred > 0).
    2. Konsisten secara matematis: IoU(i) <= min(Presisi, Recall) + 1e-6.
    3. Konsisten secara matematis: F1 = 2*P*R / (P+R) dengan toleransi 1e-4.
    4. Baseline Otsu B01 dan B03 cocok dengan metrik histogram kanonikal.
    """
    out_dir = DIR_OUTPUT_DEFAULT
    if not (out_dir / "index.json").exists():
        pytest.skip("index.json belum diterbitkan ke dasbor_hasil")
        
    with open(out_dir / "index.json", "r", encoding="utf-8") as f:
        meta = json.load(f)
        
    runs = meta["runs"]
    assert len(runs) == 18
    
    from pipeline.config import get_data_dir

    dir_hist = get_data_dir() / "histogram_kelas"
    
    for r in runs:
        bundle_p = out_dir / r["bundle_file"]
        assert bundle_p.exists(), f"Bundel {bundle_p} tidak ditemukan"
        with open(bundle_p, "r", encoding="utf-8") as f:
            b = json.load(f)
            
        ev = b["frame"]["evaluasi"]
        metrik = ev.get("metrik", ev)
        
        iou_i = float(metrik["iou_i"])
        presisi = float(metrik["presisi"])
        recall = float(metrik["recall"])
        f1 = float(metrik["f1"])
        
        # Jika ada prediksi (>0 piksel), maka jika ada TP, presisi dan recall harus > 0
        if iou_i > 0:
            assert presisi > 0.0, f"Presisi pada {r['run_id']} harus > 0"
            assert recall > 0.0, f"Recall pada {r['run_id']} harus > 0"
            assert f1 > 0.0, f"F1 pada {r['run_id']} harus > 0"
            
            # IoU(i) <= min(P, R)
            assert iou_i <= min(presisi, recall) + 1e-6, (
                f"Pelanggaran matematis pada {r['run_id']}: IoU={iou_i} > min(P={presisi}, R={recall})"
            )
            
            # F1 == 2PR / (P+R)
            expected_f1 = (2.0 * presisi * recall) / (presisi + recall)
            assert abs(f1 - expected_f1) <= 1e-4, (
                f"F1 tidak cocok pada {r['run_id']}: tercatat={f1}, hitung={expected_f1}"
            )
            
        # Cocokkan baseline Otsu terhadap metrik histogram kanonikal
        scene_id = r["scene_id"]
        hist_p = dir_hist / f"metrik_histogram_{scene_id}.json"
        if hist_p.exists():
            with open(hist_p, "r", encoding="utf-8") as hf:
                hdata = json.load(hf)
            b01_expected = hdata["kanal"]["B01"]["baseline_otsu"]["iou_skenario_i_ragu_bukan"]
            b03_expected = hdata["kanal"]["B03"]["baseline_otsu"]["iou_skenario_i_ragu_bukan"]
            
            b_info = ev.get("baseline", {})
            b01_recorded = b_info.get("otsu_b01", {}).get("iou_i")
            b03_recorded = b_info.get("otsu_b03", {}).get("iou_i")
            
            assert b01_recorded is not None
            assert b03_recorded is not None
            assert abs(b01_recorded - b01_expected) <= 1e-5, f"Otsu B01 mismatch pada {scene_id}"
            assert abs(b03_recorded - b03_expected) <= 1e-5, f"Otsu B03 mismatch pada {scene_id}"


def test_verifikasi_artefak_fisik_output_dasbor():
    """Memverifikasi bahwa 18 berkas JSON dan 72 berkas PNG di dasbor_hasil valid."""
    out_dir = DIR_OUTPUT_DEFAULT
    index_path = out_dir / "index.json"
    if not index_path.exists():
        pytest.skip(f"Data lokal dasbor_hasil tidak ditemukan: {index_path}")

    with open(index_path, "r", encoding="utf-8") as f:
        meta = json.load(f)

    assert "lingkungan" in meta
    assert "torch_version" in meta["lingkungan"]
    runs = meta["runs"]
    assert len(runs) == 18

    for r in runs:
        json_file = out_dir / r["bundle_file"]
        assert json_file.exists(), f"Berkas bundel {json_file} tidak ditemukan"

        with open(json_file, "r", encoding="utf-8") as f:
            b = json.load(f)

        frame = b["frame"]
        assert frame["is_mock"] is False
        assert frame["region_id"] == "kalteng"
        assert frame["bbox"] == BBOX_KALTENG
        assert frame["motion"] is None
        assert frame["daylight"] is True
        assert frame["cloud_cover_fraction"] is None
        assert "perkiraan" in frame["catatan_area"]
        assert "evaluasi" in frame
        assert "iou_i" in frame["evaluasi"]
        assert "iou_ii" in frame["evaluasi"]

        # Periksa 4 file overlay PNG
        run_id = r["run_id"]
        run_overlay = out_dir / "overlays" / run_id
        for png_name in ["pred_biner.png", "probabilitas.png", "label_konsensus.png", "selisih.png"]:
            png_p = run_overlay / png_name
            assert png_p.exists(), f"PNG {png_p} tidak ditemukan"
            w, h, ctype = baca_dimensi_png(png_p)
            assert w == 640
            assert h == 460
            assert ctype == 6  # Color type 6 = RGBA
