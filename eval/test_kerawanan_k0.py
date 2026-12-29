# -*- coding: utf-8 -*-
"""Uji offline untuk skrip audit K0, uji saniti ERA5-Land, dan draf protokol v2 (PRIMER & SEKUNDER)."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pytest

from scripts.kerawanan_k0.analisis_firms_k0 import (
    estimasi_unduhan_firms_3_pulau,
    hitung_batas_analitik_resolusi,
)
from scripts.kerawanan_k0.hitung_grid_3_pulau import hitung_sel_darat_untuk_rings
from scripts.kerawanan_k0.pemetaan_grid_era5 import (
    petakan_daftar_sel_ke_indeks_grid_era5,
    petakan_koordinat_1d_ke_era5_025,
    petakan_sel_010_ke_era5_025,
)
from scripts.kerawanan_k0.saniti_era5_land import (
    hitung_perbandingan_hujan_dan_lag,
    turunkan_harian_era5_land_utc,
    turunkan_hujan_harian_era5_cds_utc,
)
from scripts.kerawanan_k0.uji_sampel_cuaca import estimasi_skala_penuh, hitung_bias_pasangan

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_hitung_sel_darat_persegi_dengan_lubang():
    outer = np.array([[0.0, 0.0], [0.0, 1.0], [1.0, 1.0], [1.0, 0.0], [0.0, 0.0]])
    hole = np.array([[0.3, 0.3], [0.7, 0.3], [0.7, 0.7], [0.3, 0.7], [0.3, 0.3]])
    tanpa_lubang = hitung_sel_darat_untuk_rings([outer], 0.25)
    dengan_lubang = hitung_sel_darat_untuk_rings([outer, hole], 0.25)
    assert tanpa_lubang["sel_darat"] > dengan_lubang["sel_darat"]
    assert dengan_lubang["sel_darat"] > 0
    assert dengan_lubang["estimasi_luas_darat_km2"] > 0


def test_hitung_bias_pasangan_dan_ekstrapolasi_offline():
    acuan = {
        0: {
            "2024-08-01": {"precip_sum_mm": 2.0, "hujan_14h_mm": 20.0, "cdd_hari": 2.0, "tmax_c": 30.0, "sm_mean_m3m3": 0.30},
            "2024-08-02": {"precip_sum_mm": 4.0, "hujan_14h_mm": 24.0, "cdd_hari": 0.0, "tmax_c": 31.0, "sm_mean_m3m3": 0.32},
        }
    }
    sumber = {
        0: {
            "2024-08-01": {"precip_sum_mm": 3.0, "hujan_14h_mm": 30.0, "cdd_hari": 1.0, "tmax_c": 30.5, "sm_mean_m3m3": 0.29},
            "2024-08-02": {"precip_sum_mm": 5.0, "hujan_14h_mm": 34.0, "cdd_hari": 0.0, "tmax_c": 31.5, "sm_mean_m3m3": 0.31},
        }
    }
    bias = hitung_bias_pasangan(acuan, sumber)
    assert bias["tmax_c"]["n"] == 2
    assert abs(bias["tmax_c"]["bias_sumber_minus_acuan"] - 0.5) < 1e-6
    assert abs(bias["sm_mean_m3m3"]["bias_sumber_minus_acuan"] - (-0.01)) < 1e-6

    ekst = estimasi_skala_penuh(
        sel_darat_per_res={"0.10": 11484},
        sel_bbox_per_res={"0.10": 39123},
        metrik_om_era5_land={
            "n_sel": 25,
            "start_date": "2024-07-19",
            "end_date": "2024-08-31",
            "ukuran_json_byte": 933581,
            "ukuran_gzip_byte": 140199,
            "waktu_unduh_detik": 4.6,
        },
        hari_per_rentang={"test_8th": 2922},
    )
    res10 = ekst["skenario"]["test_8th"]["per_resolusi"]["0.10"]
    assert res10["cds_nc_hourly_estimasi_kompres_gib"] < 40.0
    assert res10["open_meteo_hari_pada_10k_per_hari"] > 100.0


def test_analisis_firms_batas_analitik_dan_estimasi():
    batas = hitung_batas_analitik_resolusi(0.035843)
    assert abs(batas["0.10"]["faktor_jumlah_sel_k"] - 6.25) < 1e-6
    assert batas["0.10"]["batas_bawah_terisolasi"] < batas["0.25"]["batas_bawah_terisolasi"]
    assert batas["0.05"]["batas_bawah_terisolasi"] < batas["0.10"]["batas_bawah_terisolasi"]

    est = estimasi_unduhan_firms_3_pulau()
    assert len(est) == 2
    for v in est.values():
        assert v["total_request_api_3_pulau"] > 1000


def test_turunkan_harian_era5_land_utc_akumulasi_batas_hari_dan_jepit_negatif():
    """
    Uji sintetis penurunan harian UTC ERA5-Land:
    - Hari 1 (2024-08-01): akumulasi meningkat 0,0005 m/jam -> total 24 jam di 2024-08-02T00:00Z = 0,012 m = 12,0 mm
      (memastikan BUKAN penjumlahan 24 langkah yang akan menghasilkan 150 mm).
    - Hari 2 (2024-08-02): derau negatif kecil -1e-6 m pada 2024-08-03T00:00Z dijepit ke 0,0 mm.
    - Hari 3 (2024-08-03): tidak ada 2024-08-04T00:00Z -> precip_sum_mm = None, dan suhu hanya 10 jam -> None.
    - Sel air: swvl1 = 0,001 (< 0,005) pada hari 2 -> sm_mean_m3m3 = None.
    """
    t0 = datetime(2024, 8, 1, 0, 0, tzinfo=timezone.utc)
    times = []
    tp = []
    t2m = []
    sw = []

    # 2024-08-01 00:00..23:00 (24 jam)
    for h in range(24):
        times.append(t0 + timedelta(hours=h))
        # Stempel 00:00Z hari 1 adalah total hari 2024-07-31 (mis. 0,005 m); jam 01..23 akumulasi berjalan hari 1
        tp.append(0.005 if h == 0 else h * 0.0005)
        t2m.append(298.15 + h * 0.25)  # maks pada h=23 -> 25 + 5,75 = 30,75 C
        sw.append(0.30)

    # 2024-08-02 00:00..23:00 (24 jam); 00:00Z = total 24 jam hari 1 = 0,012 m (12,0 mm)
    for h in range(24):
        times.append(t0 + timedelta(days=1, hours=h))
        tp.append(0.012 if h == 0 else 0.0)
        t2m.append(303.15)  # 30,0 C
        sw.append(0.001)  # < 0,005 -> sel air -> None

    # 2024-08-03 00:00..09:00 (10 jam saja; 00:00Z = -1e-6 m untuk hari 2 -> dijepit 0,0 mm)
    for h in range(10):
        times.append(t0 + timedelta(days=2, hours=h))
        tp.append(-1e-6 if h == 0 else 0.001)
        t2m.append(305.15)
        sw.append(0.25)

    hasil = turunkan_harian_era5_land_utc(times, tp, t2m, sw)
    assert abs(hasil["2024-08-01"]["precip_sum_mm"] - 12.0) < 1e-6
    assert abs(hasil["2024-08-01"]["tmax_c"] - 30.75) < 1e-6
    assert abs(hasil["2024-08-01"]["sm_mean_m3m3"] - 0.30) < 1e-6

    assert hasil["2024-08-02"]["precip_sum_mm"] == 0.0
    assert abs(hasil["2024-08-02"]["tmax_c"] - 30.0) < 1e-6
    assert hasil["2024-08-02"]["sm_mean_m3m3"] is None

    assert hasil["2024-08-03"]["precip_sum_mm"] is None
    assert hasil["2024-08-03"]["tmax_c"] is None
    assert hasil["2024-08-03"]["sm_mean_m3m3"] is None


def test_turunkan_hujan_harian_era5_cds_utc_batas_hari_dan_jepit_negatif():
    """
    Uji sintetis penurunan hujan harian UTC dari CDS ERA5 single-levels
    (akumulasi 1-jam berakhir pada valid_time):
    - batas_01_00=True: 2024-08-01 menjumlahkan 01..23Z (23 * 1 mm) + 2024-08-02T00:00Z (2 mm) = 25,0 mm;
      stempel 2024-08-01T00:00Z (5 mm) masuk 2024-07-31 (hanya 1 jam -> None).
    - batas_01_00=False: 2024-08-01 menjumlahkan 00..23Z = 5 + 23 = 28,0 mm.
    - 2024-08-02: nilai negatif kecil -1e-7 m dijepit ke 0,0 (tidak mengurangi total 5,0 mm).
    - 2024-08-03: hanya 10 jam valid (< 24) -> None.
    """
    t0 = datetime(2024, 8, 1, 0, 0, tzinfo=timezone.utc)
    times = []
    tp = []

    # 2024-08-01 00..23Z
    for h in range(24):
        times.append(t0 + timedelta(hours=h))
        tp.append(0.005 if h == 0 else 0.001)

    # 2024-08-02 00..23Z
    for h in range(24):
        times.append(t0 + timedelta(days=1, hours=h))
        if h == 0:
            tp.append(0.002)
        elif h <= 10:
            tp.append(0.0005)  # 10 * 0,5 mm = 5,0 mm
        else:
            tp.append(-1e-7)  # derau negatif dijepit ke 0

    # 2024-08-03 00..10Z (00Z = 0,0 m milik 2024-08-02; 01..10Z = 10 jam saja)
    for h in range(11):
        times.append(t0 + timedelta(days=2, hours=h))
        tp.append(0.0 if h == 0 else 0.001)

    res_01_00 = turunkan_hujan_harian_era5_cds_utc(times, tp, batas_01_00=True, skala=1000.0)
    assert res_01_00["2024-07-31"] is None
    assert abs(res_01_00["2024-08-01"] - 25.0) < 1e-6
    assert abs(res_01_00["2024-08-02"] - 5.0) < 1e-6
    assert res_01_00["2024-08-03"] is None

    res_00_23 = turunkan_hujan_harian_era5_cds_utc(times, tp, batas_01_00=False, skala=1000.0)
    assert abs(res_00_23["2024-08-01"] - 28.0) < 1e-6
    assert abs(res_00_23["2024-08-02"] - 7.0) < 1e-6
    assert res_00_23["2024-08-03"] is None


def test_turunkan_hujan_harian_era5_cds_utc_lintas_batas_tahun():
    """Memastikan hari terakhir tahun (2024-12-31) menjumlahkan 2024-12-31T01..23Z + 2025-01-01T00Z."""
    t0 = datetime(2024, 12, 31, 1, 0, tzinfo=timezone.utc)
    times = [t0 + timedelta(hours=h) for h in range(24)]  # berakhir 2025-01-01T00:00Z
    tp = [0.001] * 23 + [0.003]  # 23 mm + 3 mm = 26 mm
    hasil = turunkan_hujan_harian_era5_cds_utc(times, tp, batas_01_00=True, skala=1000.0)
    assert abs(hasil["2024-12-31"] - 26.0) < 1e-6
    assert "2025-01-01" not in hasil


def test_pemetaan_sel_010_ke_era5_025_deterministik_dan_perbatasan():
    """
    Memastikan aturan pemetaan hujan ERA5 0,25 deg ke sel analisis 0,10 deg:
    - Tanpa interpolasi (nilai sel 0,25 deg yang memuat titik tengah sel 0,10 deg).
    - Batas sel [c - 0,125; c + 0,125) dengan pecah seri perbatasan deterministik ke arah +inf (utara/timur).
    - Pemetaan larik indeks grid ERA5 mengembalikan baris/kolom tepat dan menolak titik di luar bbox.
    """
    # 1. Titik interior 0,10 deg pada kelipatan 0,10 deg (negatif dan positif)
    assert petakan_sel_010_ke_era5_025(-2.0, 113.5) == (-2.0, 113.5)
    assert petakan_sel_010_ke_era5_025(-2.1, 113.6) == (-2.0, 113.5)
    assert petakan_sel_010_ke_era5_025(-2.2, 113.7) == (-2.25, 113.75)
    assert petakan_sel_010_ke_era5_025(-2.3, 113.8) == (-2.25, 113.75)
    assert petakan_sel_010_ke_era5_025(-2.4, 113.9) == (-2.5, 114.0)
    assert petakan_sel_010_ke_era5_025(-2.5, 114.0) == (-2.5, 114.0)

    # 2. Titik TEPAT di perbatasan (m + 0,5) * 0,25 -> deterministik ke utara/timur (+inf)
    assert petakan_koordinat_1d_ke_era5_025(0.125) == 0.25
    assert petakan_koordinat_1d_ke_era5_025(-0.125) == 0.0
    assert petakan_koordinat_1d_ke_era5_025(-2.125) == -2.0
    assert petakan_koordinat_1d_ke_era5_025(-2.375) == -2.25
    assert petakan_koordinat_1d_ke_era5_025(113.375) == 113.5
    assert petakan_koordinat_1d_ke_era5_025(113.625) == 113.75

    # 3. Pemetaan indeks larik grid ERA5 0,25 deg
    era5_lats = [-2.0, -2.25, -2.5]
    era5_lons = [113.5, 113.75, 114.0]
    titik_010 = [(-2.0, 113.5), (-2.1, 113.6), (-2.2, 113.7), (-2.4, 113.9)]
    rows, cols = petakan_daftar_sel_ke_indeks_grid_era5(titik_010, era5_lats, era5_lons)
    assert list(rows) == [0, 0, 1, 2]
    assert list(cols) == [0, 0, 1, 2]

    # 4. Titik di luar bbox ERA5 harus ditolak eksplisit dengan ValueError
    with pytest.raises(ValueError):
        petakan_daftar_sel_ke_indeks_grid_era5([(-3.0, 113.5)], era5_lats, era5_lons)


def test_hitung_perbandingan_hujan_dan_lag_mendeteksi_geser_hari():
    """
    Memastikan fungsi perbandingan tiga arah dan korelasi lag (-1, 0, +1 hari)
    menghitung rasio/bias/MAE dengan tepat serta mendeteksi pergeseran hari +1 dan -1.
    """
    titik = [(-2.0, 113.5), (-2.5, 114.0)]
    tgl_list = [f"2024-08-{d:02d}" for d in range(1, 11)]
    pola_0 = [0.0, 12.0, 1.0, 0.0, 20.0, 3.0, 0.0, 15.0, 2.0, 0.0]
    pola_1 = [5.0, 0.0, 18.0, 2.0, 0.0, 14.0, 1.0, 0.0, 9.0, 4.0]

    seri_b = {
        titik[0]: {t: v for t, v in zip(tgl_list, pola_0)},
        titik[1]: {t: v for t, v in zip(tgl_list, pola_1)},
    }
    # Sinkron: A = 1,2 * B
    seri_a_sync = {
        pt: {t: 1.2 * v for t, v in m.items()} for pt, m in seri_b.items()
    }
    res_sync = hitung_perbandingan_hujan_dan_lag(seri_a_sync, seri_b, titik, tgl_list)
    assert res_sync["n_pasangan_sel_hari"] == 20
    assert abs(res_sync["rasio_total_bulanan_a_per_b"] - 1.2) < 1e-4
    assert abs(res_sync["korelasi_pearson_sel_hari"] - 1.0) < 1e-4
    assert res_sync["korelasi_lag_hari"]["0"]["korelasi_pearson_sel_hari"] == 1.0
    assert res_sync["korelasi_lag_hari"]["+1"]["korelasi_pearson_sel_hari"] < 0.5
    assert res_sync["korelasi_lag_hari"]["-1"]["korelasi_pearson_sel_hari"] < 0.5

    # Geser +1: A(d) = B(d + 1) -> puncak korelasi harus di lag "+1"
    seri_a_plus1 = {
        pt: {tgl_list[i]: seri_b[pt][tgl_list[(i + 1) % len(tgl_list)]] for i in range(len(tgl_list))}
        for pt in titik
    }
    res_p1 = hitung_perbandingan_hujan_dan_lag(seri_a_plus1, seri_b, titik, tgl_list)
    assert res_p1["korelasi_lag_hari"]["+1"]["korelasi_pearson_sel_hari"] == 1.0
    assert res_p1["korelasi_lag_hari"]["0"]["korelasi_pearson_sel_hari"] < 0.5

    # Geser -1: A(d) = B(d - 1) -> puncak korelasi harus di lag "-1"
    seri_a_minus1 = {
        pt: {tgl_list[i]: seri_b[pt][tgl_list[(i - 1) % len(tgl_list)]] for i in range(len(tgl_list))}
        for pt in titik
    }
    res_m1 = hitung_perbandingan_hujan_dan_lag(seri_a_minus1, seri_b, titik, tgl_list)
    assert res_m1["korelasi_lag_hari"]["-1"]["korelasi_pearson_sel_hari"] == 1.0
    assert res_m1["korelasi_lag_hari"]["0"]["korelasi_pearson_sel_hari"] < 0.5


HASH_PRIMER_JSON_TERKUNCI = "13855eb3cc0799c159200fd3d10c7904d3abde7614241c87df09fb591f60a66f"
HASH_PRIMER_MD_TERKUNCI = "607e9cb2ea6789a5a3b0f66ee3059abbeeca478af661789a8e649f046c46fcfa"
HASH_SEKUNDER_JSON_TERKUNCI = "2cdbd7038e46d4c57eff2dc419ae9b2f6c304ffea8ade9f97c68a9d07e0701ec"
HASH_SEKUNDER_MD_TERKUNCI = "1adac31bd9b6d3544ec9f9fa5e2a5bd241ee94247371a2f3cd19233e90d84c4c"


def test_hash_primer_terkunci_tidak_berubah():
    """
    Pengaman integritas protokol PRIMER v2 (pola sama dengan hash terkunci segmentasi):
    wajib GAGAL jika satu byte pun pada config/kerawanan_protokol_v2_primer.json atau
    docs/protokol_kerawanan_v2_primer.md diubah setelah berstatus TERKUNCI.
    """
    p_cfg_path = REPO_ROOT / "config" / "kerawanan_protokol_v2_primer.json"
    p_doc_path = REPO_ROOT / "docs" / "protokol_kerawanan_v2_primer.md"

    actual_json_sha = hashlib.sha256(p_cfg_path.read_bytes()).hexdigest()
    actual_md_sha = hashlib.sha256(p_doc_path.read_bytes()).hexdigest()

    assert actual_json_sha == HASH_PRIMER_JSON_TERKUNCI, (
        "PELANGGARAN INTEGRITAS: config/kerawanan_protokol_v2_primer.json berubah setelah TERKUNCI! "
        f"Diharapkan {HASH_PRIMER_JSON_TERKUNCI}, aktual {actual_json_sha}"
    )
    assert actual_md_sha == HASH_PRIMER_MD_TERKUNCI, (
        "PELANGGARAN INTEGRITAS: docs/protokol_kerawanan_v2_primer.md berubah setelah TERKUNCI! "
        f"Diharapkan {HASH_PRIMER_MD_TERKUNCI}, aktual {actual_md_sha}"
    )


def test_hash_sekunder_terkunci_tidak_berubah():
    """
    Pengaman integritas protokol SEKUNDER v2 (pola sama dengan PRIMER terkunci):
    wajib GAGAL jika satu byte pun pada config/kerawanan_protokol_v2_sekunder.json atau
    docs/protokol_kerawanan_v2_sekunder.md diubah setelah dibekukan ('sekunder dibekukan').
    """
    s_cfg_path = REPO_ROOT / "config" / "kerawanan_protokol_v2_sekunder.json"
    s_doc_path = REPO_ROOT / "docs" / "protokol_kerawanan_v2_sekunder.md"

    actual_json_sha = hashlib.sha256(s_cfg_path.read_bytes()).hexdigest()
    actual_md_sha = hashlib.sha256(s_doc_path.read_bytes()).hexdigest()

    assert actual_json_sha == HASH_SEKUNDER_JSON_TERKUNCI, (
        "PELANGGARAN INTEGRITAS: config/kerawanan_protokol_v2_sekunder.json berubah setelah TERKUNCI! "
        f"Diharapkan {HASH_SEKUNDER_JSON_TERKUNCI}, aktual {actual_json_sha}"
    )
    assert actual_md_sha == HASH_SEKUNDER_MD_TERKUNCI, (
        "PELANGGARAN INTEGRITAS: docs/protokol_kerawanan_v2_sekunder.md berubah setelah TERKUNCI! "
        f"Diharapkan {HASH_SEKUNDER_MD_TERKUNCI}, aktual {actual_md_sha}"
    )
    s_cfg = json.loads(s_cfg_path.read_text(encoding="utf-8"))
    assert s_cfg["status_protokol"] == "TERKUNCI"
    assert s_cfg["config_version"] == "2.0.0"
    assert s_cfg["persetujuan_pengguna"] == "sekunder dibekukan"


def test_protokol_v2_terpisah_primer_dan_sekunder_serta_hash_cocok():
    idx_path = REPO_ROOT / "config" / "kerawanan_protokol_v2.json"
    p_cfg_path = REPO_ROOT / "config" / "kerawanan_protokol_v2_primer.json"
    s_cfg_path = REPO_ROOT / "config" / "kerawanan_protokol_v2_sekunder.json"
    p_doc_path = REPO_ROOT / "docs" / "protokol_kerawanan_v2_primer.md"
    s_doc_path = REPO_ROOT / "docs" / "protokol_kerawanan_v2_sekunder.md"
    idx_doc_path = REPO_ROOT / "docs" / "protokol_kerawanan_v2.md"

    for p in (idx_path, p_cfg_path, s_cfg_path, p_doc_path, s_doc_path, idx_doc_path):
        assert p.exists(), f"Berkas hilang: {p}"

    p_cfg = json.loads(p_cfg_path.read_text(encoding="utf-8"))
    s_cfg = json.loads(s_cfg_path.read_text(encoding="utf-8"))
    idx = json.loads(idx_path.read_text(encoding="utf-8"))

    # PRIMER dan SEKUNDER keduanya sudah TERKUNCI (dibekukan), gerbang uji tetap false
    assert p_cfg["status_protokol"] == "TERKUNCI"
    assert p_cfg["IZINKAN_EVAL_UJI_SATU_KALI"] is False
    assert idx["IZINKAN_EVAL_UJI_SATU_KALI"] is False
    assert s_cfg["status_protokol"] == "TERKUNCI"
    assert s_cfg["kebijakan_amendemen"]["boleh_diamendemen_sampai"] == "2027-01-01"

    # Aturan primer inti (versi final 2.0.0, Opsi Cadangan K1e, Opsi 1 K2, batas waktu SP 2027-03-31, 11.484 sel)
    assert p_cfg["config_version"] == "2.0.0"
    assert p_cfg["pembagian_periode"]["pengembangan_akhir"] == "2025-12-31"
    assert p_cfg["pembagian_periode"]["uji_terkunci_mulai"] == "2026-01-01"
    assert p_cfg["pembagian_periode"]["uji_terkunci_akhir"] == "2026-11-30"
    assert p_cfg["aturan_waktu_uji_firms"]["batas_waktu_tunggu_sp"] == "2027-03-31"
    assert p_cfg["aturan_waktu_uji_firms"]["status_verifikasi_live_terakhir"]["viirs_noaa20_sp_max_date"] == "2026-09-30"
    assert p_cfg["sumber_cuaca_primer"]["koleksi_curah_hujan"]["dataset_cds"] == "reanalysis-era5-single-levels"
    assert p_cfg["sumber_cuaca_primer"]["koleksi_curah_hujan"]["resolusi_efektif_komponen_hujan_deg"] == 0.25
    assert p_cfg["sumber_cuaca_primer"]["koleksi_suhu_dan_kelembapan_tanah"]["dataset_cds"] == "reanalysis-era5-land"
    assert p_cfg["sumber_cuaca_primer"]["koleksi_suhu_dan_kelembapan_tanah"]["catatan_variabel_tidak_dipakai"]["dipakai_di_indeks_v2"] is False
    assert p_cfg["sumber_cuaca_primer"]["pemetaan_hujan_025_ke_sel_010"]["interpolasi_spasial"] is False
    assert p_cfg["sumber_cuaca_primer"]["catatan_uji_saniti_k1e"]["status_gerbang_era5_land_vs_era5"] == "GAGAL_TIDAK_DILONGGARKAN"
    assert p_cfg["rencana_unduhan_dan_kapasitas"]["kebijakan_penahapan_k2_vs_uji_2026"]["larangan_folder_uji_2026_tersegel"] is True
    assert p_cfg["rencana_unduhan_dan_kapasitas"]["puncak_disk_gib"]["memenuhi_batas_40_gib"] is True
    assert p_cfg["rencana_unduhan_dan_kapasitas"]["rencana_firms_viirs_noaa20"]["throttle_maks_transaksi_per_10_menit"] == 1000
    assert len(p_cfg["varian_praregistrasi"]) == 5
    assert p_cfg["varian_praregistrasi"][0]["nama"] == "v1 diperluas, skala disamakan"
    assert p_cfg["aturan_pemilihan_varian"]["aturan_seri"]["margin_seri_pr_auc"] == 0.002
    assert p_cfg["skala_komponen_fisik"]["komponen"]["riwayat_hotspot"]["skala_v2_deg"] == 0.7
    assert sum(w["sel_darat"] for w in p_cfg["grid"]["wilayah"].values()) == p_cfg["grid"]["total_sel_darat"] == 11484

    # Verifikasi temuan IFS historis dan amendemen A-SEC-001..A-SEC-007 di sekunder (telah dibekukan 2.0.0)
    assert s_cfg["config_version"] == "2.0.0"
    ecmwf = s_cfg["verifikasi_sumber_ifs_historis"]["ecmwf_open_data_0_1_deg"]
    assert ecmwf["mencakup_2022_2025"] is False
    assert ecmwf["verifikasi_swvl1_di_stream_sfc"]["tersedia"] is True
    assert ecmwf["verifikasi_swvl1_di_stream_sfc"]["param_grib"] == "vsw"
    kuantil = s_cfg["koreksi_kuantil_ifs_vs_acuan_cds"]["acuan_latih_per_kelompok_variabel"]
    assert "reanalysis-era5-single-levels" in kuantil["curah_hujan"]["acuan_cds"]
    assert "reanalysis-era5-land" in kuantil["suhu_dan_kelembapan_tanah"]["acuan_cds"]
    oper = s_cfg["rantai_operasional_harian_rencana"]
    assert oper["kebijakan_penyimpanan_potongan_3_pulau"]["simpan_medan_global"] is False
    assert oper["kebijakan_penyimpanan_potongan_3_pulau"]["jumlah_sel_disimpan"] == 11484
    assert oper["kebijakan_run_terlewat_celah"]["isi_ulang_backfill_diizinkan"] is False
    assert oper["verifikasi_checksum_arsip"]["algoritma"] == "SHA-256"
    amend_ids = [a["id"] for a in s_cfg["kebijakan_amendemen"]["riwayat_amendemen"]]
    assert all(x in amend_ids for x in ("A-SEC-001", "A-SEC-002", "A-SEC-003", "A-SEC-004", "A-SEC-005", "A-SEC-006", "A-SEC-007"))

    # Hash SHA-256 PRIMER (json + md) dan SEKUNDER cocok di semua dokumen & indeks
    p_sha = hashlib.sha256(p_cfg_path.read_bytes()).hexdigest()
    p_doc_sha = hashlib.sha256(p_doc_path.read_bytes()).hexdigest()
    s_sha = hashlib.sha256(s_cfg_path.read_bytes()).hexdigest()
    s_doc_sha = hashlib.sha256(s_doc_path.read_bytes()).hexdigest()
    assert p_sha == HASH_PRIMER_JSON_TERKUNCI
    assert p_doc_sha == HASH_PRIMER_MD_TERKUNCI
    assert s_sha == HASH_SEKUNDER_JSON_TERKUNCI
    assert s_doc_sha == HASH_SEKUNDER_MD_TERKUNCI
    assert p_sha != s_sha
    assert p_sha in p_doc_path.read_text(encoding="utf-8")
    assert s_sha in s_doc_path.read_text(encoding="utf-8")
    assert idx["primer"]["status"] == "TERKUNCI"
    assert idx["primer"]["sha256_config_terkunci"] == p_sha
    assert idx["primer"]["sha256_doc_terkunci"] == p_doc_sha
    assert idx["sekunder"]["status"] == "TERKUNCI"
    assert idx["sekunder"]["sha256_config_terkunci"] == s_sha
    assert idx["sekunder"]["sha256_doc_terkunci"] == s_doc_sha
    idx_md_txt = idx_doc_path.read_text(encoding="utf-8")
    assert p_sha in idx_md_txt and p_doc_sha in idx_md_txt
    assert s_sha in idx_md_txt and s_doc_sha in idx_md_txt
