# -*- coding: utf-8 -*-
"""
Tes unit tahap K2b (evaluasi pengembangan kerawanan v2 sesuai PRIMER v2.0.0 TERKUNCI):
1. Perhitungan fitur hujan_14h, cdd, dan kernel spasial-waktu hotspot (7x7 30h & 3x3 7h)
   ketat < t (tanpa kebocoran masa depan) dan cocok dengan referensi brute-force.
2. Pengaman anti-kebocoran: tolak tanggal > 2025-12-31 & tolak tumpang tindih indeks latih/validasi.
3. Optimasi bobot non-negatif simplex L2 (V2/V3/V4) dan klimatologi Laplace B2.
4. Konsistensi histogram ROC-AUC/PR-AUC vs eksak dan aturan seleksi varian PRIMER
   (monotonisitas ketat, margin seri 0,002 + CI95 bawah > 0, parsimoni V0 < V1 < V2 < V3 < V4).
"""

from __future__ import annotations

import hashlib
import json
import math
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pytest

from eval.backtest_kerawanan import hitung_pr_auc, hitung_roc_auc
from scripts.kerawanan_k2.evaluasi_k2b import (
    _roc_pr_batch_dari_histogram,
    bootstrap_agregat_wilayah_bulan,
    hitung_agregat_wilayah_bulan_eksak,
    pilih_varian_per_pulau_sesuai_primer,
)
from scripts.kerawanan_k2.fitur_dan_varian_k2b import (
    bangun_fitur_mentah_k2b,
    fit_bobot_simplex_l2,
    fit_klimatologi_b2_laplace,
    hitung_hujan_14h_dan_cdd_matriks,
    hitung_kernel_spasial_waktu_hotspot,
    latih_semua_model_satu_lipatan,
)


def _buat_tanggal(mulai: date, n_hari: int) -> list[str]:
    return [(mulai + timedelta(days=i)).isoformat() for i in range(n_hari)]


def test_hujan_14h_dan_cdd_cocok_aturan_v1_dan_nan():
    # 20 hari, 3 sel
    hujan = np.zeros((20, 3), dtype=np.float32)
    # Sel 0: hujan 5 mm pada hari ke-10 (idx 10), sisanya 0 -> pada idx 15: h14=5, cdd=5
    hujan[10, 0] = 5.0
    # Sel 1: NaN pada hari ke-12 -> pada idx 15: h14=NaN, cdd=NaN (NaN sebelum hari hujan)
    hujan[12, 1] = np.nan
    # Sel 2: NaN pada hari ke-10, hujan 2 mm pada hari ke-13 -> pada idx 15: h14=NaN, cdd=2
    hujan[10, 2] = np.nan
    hujan[13, 2] = 2.0

    h14, cdd = hitung_hujan_14h_dan_cdd_matriks(hujan, jendela_hari=14, ambang_hujan_mm=1.0)
    assert np.all(np.isnan(h14[:13]))
    assert np.all(np.isnan(cdd[:13]))

    assert math.isclose(float(h14[15, 0]), 5.0, abs_tol=1e-5)
    assert math.isclose(float(cdd[15, 0]), 5.0, abs_tol=1e-5)

    assert np.isnan(h14[15, 1])
    assert np.isnan(cdd[15, 1])

    assert np.isnan(h14[15, 2])
    assert math.isclose(float(cdd[15, 2]), 2.0, abs_tol=1e-5)


def test_kernel_hotspot_ketat_kurang_dari_t_dan_eksak():
    # Kisi kecil 5x5 sel pada resolusi 0,10 deg
    lats, lons = [], []
    for r in range(5):
        for c in range(5):
            lats.append(round(-1.0 + 0.1 * r, 2))
            lons.append(round(101.0 + 0.1 * c, 2))
    lat = np.array(lats, dtype=np.float64)
    lon = np.array(lons, dtype=np.float64)
    n_sel = lat.size
    t_len = 40
    hp = np.zeros((t_len, n_sel), dtype=np.int16)

    # Pasang titik api di pusat (r=2, c=2 -> idx 12) pada t=5 dan t=35
    hp[5, 12] = 3
    hp[35, 12] = 10  # tidak boleh bocor ke t=35!
    # Pasang titik api di tepi (r=0, c=0 -> idx 0) pada t=20 (jarak |dr|=2, |dc|=2 -> masuk 7x7, luar 3x3)
    hp[20, 0] = 4

    res_7x7_30h = hitung_kernel_spasial_waktu_hotspot(hp, lat, lon, jendela_hari=30, radius_sel=3)
    res_3x3_7h = hitung_kernel_spasial_waktu_hotspot(hp, lat, lon, jendela_hari=7, radius_sel=1)

    # Sebelum jendela penuh -> NaN
    assert np.all(np.isnan(res_7x7_30h[:30]))
    assert np.all(np.isnan(res_3x3_7h[:7]))

    # Pada t=35, jendela 30h adalah [5..34] (hp[35,12]=10 TIDAK BOLEH masuk!)
    # Untuk pusat (idx 12): hp[5,12]=3 + hp[20,0]=4 = 7 -> log1p(7)
    assert math.isclose(float(res_7x7_30h[35, 12]), math.log1p(7.0), rel_tol=1e-5)
    # Pada t=36, jendela 30h adalah [6..35]: hp[5,12] keluar, hp[35,12]=10 masuk -> 10 + 4 = 14
    assert math.isclose(float(res_7x7_30h[36, 12]), math.log1p(14.0), rel_tol=1e-5)

    # Pada t=35, jendela 7h adalah [28..34] -> pusat bernilai 0 (hp[35,12] belum masuk)
    assert math.isclose(float(res_3x3_7h[35, 12]), 0.0, abs_tol=1e-6)
    # Pada t=36, jendela 7h adalah [29..35] -> pusat bernilai log1p(10)
    assert math.isclose(float(res_3x3_7h[36, 12]), math.log1p(10.0), rel_tol=1e-5)
    # Pada t=22, jendela 7h [15..21]: idx 0 (r=0,c=0) di luar 3x3 dari pusat (r=2,c=2)
    assert math.isclose(float(res_3x3_7h[22, 12]), 0.0, abs_tol=1e-6)
    # Namun masuk 3x3 untuk tetangganya (r=1,c=1 -> idx 6)
    assert math.isclose(float(res_3x3_7h[22, 6]), math.log1p(4.0), rel_tol=1e-5)


def test_pengaman_anti_kebocoran_2026_dan_tumpang_tindih():
    tgl_bocor = _buat_tanggal(date(2025, 12, 28), 6)  # sampai 2026-01-02
    n_t, n_s = len(tgl_bocor), 3
    with pytest.raises(ValueError, match="TANGGAL_MAKS_PENGEMBANGAN|2025-12-31|2026"):
        bangun_fitur_mentah_k2b(
            tanggal=tgl_bocor,
            pulau_id=np.array([0, 1, 2], dtype=np.int8),
            lat=np.array([0.0, -1.0, -5.0]),
            lon=np.array([101.0, 114.0, 138.0]),
            hujan_mm=np.ones((n_t, n_s), dtype=np.float32),
            tmax_c=np.full((n_t, n_s), 30.0, dtype=np.float32),
            sm_mean_m3m3=np.full((n_t, n_s), 0.35, dtype=np.float32),
            hotspot_count=np.zeros((n_t, n_s), dtype=np.int16),
        )

    # Buat fitur sintetis legal (2024-01-01..2024-03-31) lalu uji tumpang tindih latih/val
    tgl_ok = _buat_tanggal(date(2024, 1, 1), 90)
    n_t2, n_s2 = len(tgl_ok), 6
    rng = np.random.default_rng(7)
    fitur = bangun_fitur_mentah_k2b(
        tanggal=tgl_ok,
        pulau_id=np.array([0, 0, 1, 1, 2, 2], dtype=np.int8),
        lat=np.array([0.0, 0.1, -1.0, -1.1, -5.0, -5.1]),
        lon=np.array([101.0, 101.1, 114.0, 114.1, 138.0, 138.1]),
        hujan_mm=rng.uniform(0.0, 10.0, size=(n_t2, n_s2)).astype(np.float32),
        tmax_c=rng.uniform(28.0, 35.0, size=(n_t2, n_s2)).astype(np.float32),
        sm_mean_m3m3=rng.uniform(0.2, 0.5, size=(n_t2, n_s2)).astype(np.float32),
        hotspot_count=rng.binomial(1, 0.1, size=(n_t2, n_s2)).astype(np.int16),
    )
    with pytest.raises(ValueError, match="ANTI_KEBOCORAN"):
        latih_semua_model_satu_lipatan(
            fitur,
            latih_day_indices=np.arange(35, 70),
            val_day_indices=np.arange(65, 85),
        )


def test_bobot_simplex_l2_dan_b2_laplace():
    rng = np.random.default_rng(123)
    X = rng.uniform(0.0, 1.0, size=(2000, 5))
    logits = -2.5 + 3.0 * X[:, 4] + 1.5 * X[:, 0]
    p = 1.0 / (1.0 + np.exp(-logits))
    y = (rng.uniform(0.0, 1.0, size=2000) < p).astype(np.int8)

    w = fit_bobot_simplex_l2(X, y, l2_lambda=0.01)
    assert w.shape == (5,)
    assert np.all(w >= 0.0)
    assert math.isclose(float(np.sum(w)), 1.0, abs_tol=1e-6)
    # Komponen 4 harus mendapat bobot terbesar
    assert int(np.argmax(w)) == 4

    # B2 Laplace: bulan 1 ada 10 hari, sel 0 punya 2 positif -> (2 + 0.5)/(10 + 1.0) = 2.5/11
    y_2d = np.zeros((10, 2), dtype=np.int8)
    y_2d[:2, 0] = 1
    bln = np.ones(10, dtype=np.int32)
    b2 = fit_klimatologi_b2_laplace(y_2d, bln, alpha=0.5)
    assert math.isclose(float(b2[0, 0]), 2.5 / 11.0, abs_tol=1e-6)
    assert math.isclose(float(b2[0, 1]), 0.5 / 11.0, abs_tol=1e-6)


def test_histogram_bootstrap_cocok_eksak_dan_seleksi_primer():
    rng = np.random.default_rng(99)
    n = 3000
    skor = rng.uniform(0.0, 0.2, size=n)  # skala kecil seperti B2
    y = (rng.uniform(0.0, 1.0, size=n) < (0.02 + 0.5 * skor)).astype(np.int8)
    ym = np.where(np.arange(n) < 1500, 202307, 202308)
    wk = (np.arange(n) // 300).astype(np.int32)
    n_weeks = int(np.max(wk)) + 1

    eksak = hitung_agregat_wilayah_bulan_eksak(y, skor, ym)
    # Bobot bootstrap 1.0 untuk semua minggu -> harus cocok dengan eksak!
    w_ones = np.ones((2, n_weeks), dtype=np.int32)
    boot = bootstrap_agregat_wilayah_bulan(y, {"B2": skor}, ym, wk, w_ones, n_bins=2000)
    assert abs(float(boot["B2"]["pr_auc"][0]) - float(eksak["pr_auc_berbobot"])) < 1e-3
    assert abs(float(boot["B2"]["roc_auc"][0]) - float(eksak["roc_auc_berbobot"])) < 1e-3

    # Uji aturan pemilihan varian PRIMER:
    # V0=0.200, V1=0.2015 (delta 0.0015 <= 0.002 -> SERI, tetap V0),
    # V2=0.210 (delta +0.010 > 0.002 & CI_lo > 0 -> PILIH V2),
    # V3=0.220 tapi gagal monotonisitas -> DIDISKUALIFIKASI,
    # V4=0.215 (delta +0.005 > 0.002 tapi CI_lo = -0.001 <= 0 -> SERI, tetap V2)
    mean_pr = {"V0": 0.200, "V1": 0.2015, "V2": 0.210, "V3": 0.220, "V4": 0.215}
    boot_pr = {
        "V0": np.full(500, 0.200),
        "V1": np.full(500, 0.2015),
        "V2": np.linspace(0.205, 0.215, 500),  # seluruhnya > V0
        "V3": np.full(500, 0.220),
        "V4": np.linspace(0.204, 0.226, 500),  # kadang < V2 -> CI bawah selisih < 0
    }
    mon = {"V0": True, "V1": True, "V2": True, "V3": False, "V4": True}
    sel = pilih_varian_per_pulau_sesuai_primer(mean_pr, boot_pr, mon, margin_seri=0.002)
    assert sel["varian_terpilih"] == "V2"
    assert sel["varian_gagal_monotonisitas"] == ["V3"]


HASH_TAFSIR_K2B_JSON_TERKUNCI = "17ffe1166f432e2b07fa4b67018a7744878fa44a9bf22040daa15b2f3fbea3d8"
HASH_TAFSIR_K2B_MD_TERKUNCI = "cabb2025361d4fe68016982008af5631830224fa69fefb0dcfbb07484cafc17c"


def test_hash_tafsir_k2b_tidak_berubah():
    """
    Pengaman integritas dokumen tafsir pra-uji K2b/K2c:
    wajib GAGAL jika satu byte pun pada config/kerawanan_protokol_v2_tafsir_k2b.json atau
    docs/protokol_kerawanan_v2_tafsir_k2b.md berubah sebelum uji terkunci 2026.
    """
    repo_root = Path(__file__).resolve().parent.parent
    cfg_path = repo_root / "config" / "kerawanan_protokol_v2_tafsir_k2b.json"
    doc_path = repo_root / "docs" / "protokol_kerawanan_v2_tafsir_k2b.md"

    actual_json_sha = hashlib.sha256(cfg_path.read_bytes()).hexdigest()
    actual_md_sha = hashlib.sha256(doc_path.read_bytes()).hexdigest()

    assert actual_json_sha == HASH_TAFSIR_K2B_JSON_TERKUNCI, (
        "PELANGGARAN INTEGRITAS: config/kerawanan_protokol_v2_tafsir_k2b.json berubah! "
        f"Diharapkan {HASH_TAFSIR_K2B_JSON_TERKUNCI}, aktual {actual_json_sha}"
    )
    assert actual_md_sha == HASH_TAFSIR_K2B_MD_TERKUNCI, (
        "PELANGGARAN INTEGRITAS: docs/protokol_kerawanan_v2_tafsir_k2b.md berubah! "
        f"Diharapkan {HASH_TAFSIR_K2B_MD_TERKUNCI}, aktual {actual_md_sha}"
    )

    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    assert cfg["status"] == "TERKUNCI_PRA_UJI"
    assert cfg["rujukan_primer_terkunci"]["primer_diubah"] is False
    assert cfg["rujukan_primer_terkunci"]["IZINKAN_EVAL_UJI_SATU_KALI"] is False
    assert cfg["varian_terpilih_untuk_uji_tunggal_2026"] == {
        "sumatra": "V4",
        "kalimantan": "V2",
        "papua": "V0",
    }

