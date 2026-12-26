# -*- coding: utf-8 -*-
"""Uji offline untuk skrip audit K0 dan validitas draf protokol K1/K1b kerawanan v2."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np

from scripts.kerawanan_k0.analisis_firms_k0 import (
    estimasi_unduhan_firms_3_pulau,
    hitung_batas_analitik_resolusi,
)
from scripts.kerawanan_k0.hitung_grid_3_pulau import hitung_sel_darat_untuk_rings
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


def test_draf_protokol_v2_terkunci_aman_dan_hash_cocok():
    cfg_path = REPO_ROOT / "config" / "kerawanan_protokol_v2.json"
    doc_path = REPO_ROOT / "docs" / "protokol_kerawanan_v2.md"
    assert cfg_path.exists()
    assert doc_path.exists()

    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    assert cfg["status_protokol"] == "DRAF_BELUM_TERKUNCI"
    assert cfg["IZINKAN_EVAL_UJI_SATU_KALI"] is False
    assert len(cfg["varian_praregistrasi"]) <= 5
    assert cfg["varian_praregistrasi"][0]["id"] == "V0"
    assert cfg["varian_praregistrasi"][0]["nama"] == "v1 diperluas, skala disamakan"
    assert cfg["pembagian_periode"]["zona_waktu"] == "UTC"
    assert cfg["pembagian_periode"]["pengembangan_akhir"] == "2025-12-31"
    assert cfg["pembagian_periode"]["uji_terkunci_mulai"] == "2026-01-01"
    assert cfg["pembagian_periode"]["uji_terkunci_akhir"] == "2026-11-30"

    # Pastikan aturan pemilihan varian, skala fisik, variabel CDS, koreksi kuantil & rencana uji prospektif ada
    assert cfg["aturan_pemilihan_varian"]["aturan_seri"]["margin_seri_pr_auc"] == 0.002
    assert cfg["skala_komponen_fisik"]["komponen"]["riwayat_hotspot"]["skala_v2_deg"] == 0.7
    vars_cds = cfg["sumber_data"]["cuaca_latih_dan_backtest"]["variabel_resmi_cds"]
    assert vars_cds["curah_hujan"]["nama_api"] == "total_precipitation"
    assert vars_cds["suhu_2m"]["nama_api"] == "2m_temperature"
    assert vars_cds["kelembapan_tanah_lapisan_1"]["nama_api"] == "volumetric_soil_water_layer_1"
    assert cfg["koreksi_kuantil_ifs_vs_era5_land"]["status"] == "BAGIAN_TERINTEGRASI_PROTOKOL_PRAREGISTRASI"
    assert cfg["rencana_uji_prospektif_sekunder"]["status"] == "HANYA_RENCANA_BELUM_DIBANGUN"

    wil = cfg["grid"]["wilayah"]
    tot_010 = sum(w["sel_darat_0_10_deg"] for w in wil.values())
    assert tot_010 == cfg["grid"]["total_sel_darat_0_10_deg"] == 11484

    sha = hashlib.sha256(cfg_path.read_bytes()).hexdigest()
    assert sha in doc_path.read_text(encoding="utf-8")
