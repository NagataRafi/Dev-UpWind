# -*- coding: utf-8 -*-
"""Uji offline untuk skrip audit K0, uji saniti ERA5-Land, dan draf protokol v2 (PRIMER & SEKUNDER)."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

from scripts.kerawanan_k0.analisis_firms_k0 import (
    estimasi_unduhan_firms_3_pulau,
    hitung_batas_analitik_resolusi,
)
from scripts.kerawanan_k0.hitung_grid_3_pulau import hitung_sel_darat_untuk_rings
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

    # Status tetap DRAF dan gerbang uji tetap terkunci false
    assert p_cfg["status_protokol"] == "DRAF_BELUM_TERKUNCI"
    assert p_cfg["IZINKAN_EVAL_UJI_SATU_KALI"] is False
    assert s_cfg["status_protokol"] == "DRAF_BELUM_TERKUNCI"
    assert s_cfg["kebijakan_amendemen"]["boleh_diamendemen_sampai"] == "2027-01-01"

    # Aturan primer inti (periode, batas waktu SP 2027-03-31, skala fisik, 5 varian, 11.484 sel)
    assert p_cfg["pembagian_periode"]["pengembangan_akhir"] == "2025-12-31"
    assert p_cfg["pembagian_periode"]["uji_terkunci_mulai"] == "2026-01-01"
    assert p_cfg["pembagian_periode"]["uji_terkunci_akhir"] == "2026-11-30"
    assert p_cfg["aturan_waktu_uji_firms"]["batas_waktu_tunggu_sp"] == "2027-03-31"
    assert len(p_cfg["varian_praregistrasi"]) == 5
    assert p_cfg["varian_praregistrasi"][0]["nama"] == "v1 diperluas, skala disamakan"
    assert p_cfg["aturan_pemilihan_varian"]["aturan_seri"]["margin_seri_pr_auc"] == 0.002
    assert p_cfg["skala_komponen_fisik"]["komponen"]["riwayat_hotspot"]["skala_v2_deg"] == 0.7
    assert sum(w["sel_darat"] for w in p_cfg["grid"]["wilayah"].values()) == p_cfg["grid"]["total_sel_darat"] == 11484

    # Verifikasi temuan IFS historis dan kebijakan A-SEC-001 di sekunder
    ecmwf = s_cfg["verifikasi_sumber_ifs_historis"]["ecmwf_open_data_0_1_deg"]
    assert ecmwf["mencakup_2022_2025"] is False
    assert ecmwf["verifikasi_swvl1_di_stream_sfc"]["tersedia"] is True
    assert ecmwf["verifikasi_swvl1_di_stream_sfc"]["param_grib"] == "vsw"
    oper = s_cfg["rantai_operasional_harian_rencana"]
    assert oper["kebijakan_penyimpanan_potongan_3_pulau"]["simpan_medan_global"] is False
    assert oper["kebijakan_penyimpanan_potongan_3_pulau"]["jumlah_sel_disimpan"] == 11484
    assert oper["kebijakan_run_terlewat_celah"]["isi_ulang_backfill_diizinkan"] is False
    assert oper["verifikasi_checksum_arsip"]["algoritma"] == "SHA-256"
    assert len(s_cfg["kebijakan_amendemen"]["riwayat_amendemen"]) >= 1

    # Hash SHA-256 PRIMER dan SEKUNDER berbeda dan cocok di semua dokumen & indeks
    p_sha = hashlib.sha256(p_cfg_path.read_bytes()).hexdigest()
    s_sha = hashlib.sha256(s_cfg_path.read_bytes()).hexdigest()
    assert p_sha != s_sha
    assert p_sha in p_doc_path.read_text(encoding="utf-8")
    assert s_sha in s_doc_path.read_text(encoding="utf-8")
    assert idx["primer"]["sha256_config_draf"] == p_sha
    assert idx["sekunder"]["sha256_config_draf"] == s_sha
    assert p_sha in idx_doc_path.read_text(encoding="utf-8")
    assert s_sha in idx_doc_path.read_text(encoding="utf-8")
