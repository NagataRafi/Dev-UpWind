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
from scripts.kerawanan_k0.saniti_era5_land import turunkan_harian_era5_land_utc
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
