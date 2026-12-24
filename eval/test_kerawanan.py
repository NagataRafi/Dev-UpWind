# -*- coding: utf-8 -*-
"""Pengujian offline sintetis (tanpa jaringan) untuk Indeks Kerawanan Api."""

from __future__ import annotations

import copy
import json
import math
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pytest

from eval.backtest_kerawanan import (
    bootstrap_metrik_berpasangan,
    hitung_episode_independen,
    hitung_pr_auc,
    hitung_precision_recall_kelas,
    hitung_roc_auc,
    verifikasi_kunci_protokol,
)
from pipeline.jalankan_kerawanan import jalankan_kerawanan
from pipeline.kerawanan import (
    DEFAULT_CONFIG_PATH,
    agregasi_hotspot_harian_ke_grid,
    agregasi_jam_ke_harian_utc,
    bangun_grid_sel,
    hitung_ambang_kelas,
    hitung_baris_fitur_sel,
    hitung_defisit_dan_cdd,
    hitung_klimatologi_b2,
    hitung_parameter_normalisasi,
    hitung_riwayat_hotspot_30h,
    hitung_sha256_konfigurasi,
    hitung_skor_gabungan,
    muat_konfigurasi_kerawanan,
    normalisasi_komponen,
    pelajari_pemetaan_kuantil,
    saring_confidence_viirs,
    terapkan_pemetaan_kuantil,
    terapkan_pemetaan_kuantil_berpenanda,
    tetapkan_kelas,
)


def _cfg_sintetis() -> dict:
    cfg = copy.deepcopy(muat_konfigurasi_kerawanan(DEFAULT_CONFIG_PATH))
    cfg["grid"]["wilayah"]["riau"] = {
        "label_tampilan": "Kotak uji",
        "bbox_firms": [100.0, 0.0, 100.5, 0.5],
        "lat_min": 0.0,
        "lat_max": 0.5,
        "lon_min": 100.0,
        "lon_max": 100.5,
    }
    cfg["normalisasi"]["parameter"] = {
        "hujan_14h_mm": {"p_low": 0.0, "p_high": 100.0, "n_valid": 10},
        "cdd_hari": {"p_low": 0.0, "p_high": 14.0, "n_valid": 10},
        "soil_moisture_0_7cm_m3m3": {"p_low": 0.1, "p_high": 0.5, "n_valid": 10},
        "suhu_maks_c": {"p_low": 26.0, "p_high": 36.0, "n_valid": 10},
        "hotspot_30h_log1p": {"p_low": 0.0, "p_high": math.log1p(20.0), "n_valid": 10},
    }
    cfg["kelas"]["ambang"] = {"sedang_min": 0.4, "tinggi_min": 0.7}
    return cfg


def test_grid_sel_pusat_kelipatan_025():
    cfg = muat_konfigurasi_kerawanan(DEFAULT_CONFIG_PATH)
    g_riau = bangun_grid_sel(cfg, "riau")
    g_kalteng = bangun_grid_sel(cfg, "kalteng")
    assert g_riau["n_lat"] * g_riau["n_lon"] == 255
    assert g_kalteng["n_lat"] * g_kalteng["n_lon"] == 378
    assert len(g_riau["sel"]) + len(g_kalteng["sel"]) == 633
    for s in g_riau["sel"] + g_kalteng["sel"]:
        assert abs(s["lat"] * 4 - round(s["lat"] * 4)) < 1e-9
        assert abs(s["lon"] * 4 - round(s["lon"] * 4)) < 1e-9


def test_anti_kebocoran_hotspot_tanggal_t_dan_masa_depan():
    shape = (3, 3)
    t = date(2022, 6, 15)
    hp_map = {(t - timedelta(days=k)).isoformat(): np.zeros(shape, dtype=np.int32) for k in range(1, 31)}
    # Masukkan hotspot hanya pada tanggal t dan t+1 (harus DIABAIKAN)
    hp_map[t.isoformat()] = np.full(shape, 99, dtype=np.int32)
    hp_map[(t + timedelta(days=1)).isoformat()] = np.full(shape, 99, dtype=np.int32)
    hp_map[(t + timedelta(days=2)).isoformat()] = np.full(shape, 99, dtype=np.int32)

    hasil_kosong = hitung_riwayat_hotspot_30h(hp_map, tanggal_terbit=t, jendela_hari=30, shape=shape)
    assert np.all(hasil_kosong == 0.0)

    # Tambahkan 1 hotspot pada t-1 di sudut (0,0) -> sel (0,0) & 3 tetangganya jadi 1
    hp_map[(t - timedelta(days=1)).isoformat()][0, 0] = 1
    hasil_satu = hitung_riwayat_hotspot_30h(hp_map, tanggal_terbit=t, jendela_hari=30, shape=shape)
    assert hasil_satu[0, 0] == 1.0
    assert hasil_satu[0, 1] == 1.0
    assert hasil_satu[1, 1] == 1.0
    assert hasil_satu[2, 2] == 0.0


def test_data_hilang_bukan_nol():
    cfg = _cfg_sintetis()
    t_target = date(2022, 6, 20)
    # 14 hari lengkap kecuali hari ke-3 hilang
    precip = {(t_target - timedelta(days=k)).isoformat(): 0.0 for k in range(14)}
    del precip[(t_target - timedelta(days=3)).isoformat()]
    r14, cdd = hitung_defisit_dan_cdd(precip, t_target, cfg)
    assert r14 is None
    assert cdd is None

    # Bila hujan berarti (2.0 mm) terjadi pada d-1 sebelum celah d-3, CDD tetap 1, tapi r14 tetap None
    precip[(t_target - timedelta(days=1)).isoformat()] = 2.0
    r14_b, cdd_b = hitung_defisit_dan_cdd(precip, t_target, cfg)
    assert r14_b is None
    assert cdd_b == 1

    # Hotspot hilang 1 hari -> matriks NaN
    hp_map = {(t_target - timedelta(days=k)).isoformat(): np.zeros((3, 3), dtype=np.int32) for k in range(1, 30)}
    mat = hitung_riwayat_hotspot_30h(hp_map, tanggal_terbit=t_target, jendela_hari=30, shape=(3, 3))
    assert np.all(np.isnan(mat))

    # Komponen None membuat skor & kelas None (bukan 0 / rendah)
    kn = {"defisit_hujan": None, "cdd": 0.5, "kekeringan_tanah": 0.5, "suhu_maks": 0.5, "riwayat_hotspot": 0.5}
    assert hitung_skor_gabungan(kn, cfg["bobot"]) is None
    assert tetapkan_kelas(None, cfg["kelas"]["ambang"]) is None


def test_rangkaian_hujan_dan_cdd_lintas_tanggal_terbit():
    cfg = _cfg_sintetis()
    # Tanggal terbit t=2022-06-15, target d=2022-06-17 (h=2)
    t_terbit = date(2022, 6, 15)
    t_target = t_terbit + timedelta(days=2)
    precip = {}
    # Amatan sebelum t (< t): kering 12 hari sebelum t
    for k in range(1, 15):
        precip[(t_terbit - timedelta(days=k)).isoformat()] = 0.0
    # Prakiraan mulai t..t+2: hujan pada t=2022-06-15, kering pada t+1 & t+2
    precip[t_terbit.isoformat()] = 5.0
    precip[(t_terbit + timedelta(days=1)).isoformat()] = 0.5  # di bawah ambang 1.0
    precip[(t_terbit + timedelta(days=2)).isoformat()] = 0.0
    r14, cdd = hitung_defisit_dan_cdd(precip, t_target, cfg)
    assert r14 == pytest.approx(5.5)
    assert cdd == 2

    # Ubah ambang hujan berarti di config menjadi 0.4 -> hari t+1 dihitung hujan berarti -> CDD=1
    cfg2 = copy.deepcopy(cfg)
    cfg2["ambang_hujan_berarti_mm"] = 0.4
    _, cdd2 = hitung_defisit_dan_cdd(precip, t_target, cfg2)
    assert cdd2 == 1


def test_normalisasi_dan_fitting_menolak_periode_uji():
    cfg = _cfg_sintetis()
    baris_uji = [
        {
            "wilayah": "riau",
            "cell_id": "r00_c00",
            "tanggal_terbit": "2023-01-01",
            "tanggal_target": "2023-01-01",
            "label": 1,
            "komponen_mentah": {
                "hujan_14h_mm": 0.0,
                "cdd_hari": 14,
                "soil_moisture_0_7cm_m3m3": 0.15,
                "suhu_maks_c": 35.0,
                "hotspot_30h_log1p": 1.0,
            },
        }
    ]
    with pytest.raises(ValueError, match="periode uji"):
        hitung_parameter_normalisasi(baris_uji, cfg)
    with pytest.raises(ValueError, match="periode uji"):
        hitung_ambang_kelas([0.5], ["2023-09-01"], cfg)
    with pytest.raises(ValueError, match="periode uji"):
        hitung_klimatologi_b2(baris_uji, cfg)
    with pytest.raises(ValueError, match="periode uji"):
        pelajari_pemetaan_kuantil(list(range(20)), list(range(20)), ["2023-01-01"] * 20, cfg)


def test_normalisasi_dan_penetapan_kelas_dan_bobot_config():
    cfg = _cfg_sintetis()
    mentah = {
        "hujan_14h_mm": 0.0,              # paling kering -> 1.0
        "cdd_hari": 14,                   # maks -> 1.0
        "soil_moisture_0_7cm_m3m3": 0.1,  # paling kering -> 1.0
        "suhu_maks_c": 36.0,              # maks -> 1.0
        "hotspot_30h_3x3": 20,            # maks -> 1.0
    }
    kn = normalisasi_komponen(mentah, cfg["normalisasi"]["parameter"])
    assert all(v == pytest.approx(1.0) for v in kn.values())
    skor = hitung_skor_gabungan(kn, cfg["bobot"])
    assert skor == pytest.approx(1.0)
    assert tetapkan_kelas(0.39, cfg["kelas"]["ambang"]) == "rendah"
    assert tetapkan_kelas(0.40, cfg["kelas"]["ambang"]) == "sedang"
    assert tetapkan_kelas(0.699, cfg["kelas"]["ambang"]) == "sedang"
    assert tetapkan_kelas(0.70, cfg["kelas"]["ambang"]) == "tinggi"

    # Pastikan perubahan bobot di config mengubah skor (tanpa angka tertanam)
    kn_campur = {"defisit_hujan": 1.0, "cdd": 0.0, "kekeringan_tanah": 0.0, "suhu_maks": 0.0, "riwayat_hotspot": 0.0}
    assert hitung_skor_gabungan(kn_campur, cfg["bobot"]) == pytest.approx(0.2)
    bobot_baru = {"defisit_hujan": 0.6, "cdd": 0.1, "kekeringan_tanah": 0.1, "suhu_maks": 0.1, "riwayat_hotspot": 0.1}
    assert hitung_skor_gabungan(kn_campur, bobot_baru) == pytest.approx(0.6)


def test_filter_confidence_viirs_dan_agregasi_grid():
    cfg = _cfg_sintetis()
    gi = bangun_grid_sel(cfg, "riau")
    hps = [
        {"acq_date": "2022-09-01", "lat": 0.02, "lon": 100.02, "confidence": "l"},
        {"acq_date": "2022-09-01", "lat": 0.02, "lon": 100.02, "confidence": "n"},
        {"acq_date": "2022-09-01", "lat": 0.25, "lon": 100.25, "confidence": "high"},
    ]
    lolos = saring_confidence_viirs(hps, ["nominal", "high"])
    assert len(lolos) == 2
    grid = agregasi_hotspot_harian_ke_grid(hps, gi, ["nominal", "high"], tanggal_valid=["2022-09-01"])
    assert grid["2022-09-01"][0, 0] == 1
    assert grid["2022-09-01"][1, 1] == 1


def test_agregasi_jam_ke_harian_utc_dan_metrik_analitik():
    cfg = _cfg_sintetis()
    times = [f"2022-07-01T{h:02d}:00" for h in range(24)]
    p = [1.0] * 24
    t = [25.0] * 23 + [33.5]
    s = [0.25] * 24
    h_ok = agregasi_jam_ke_harian_utc(times, p, t, s, cfg)
    assert h_ok["2022-07-01"]["precip_sum_mm"] == pytest.approx(24.0)
    assert h_ok["2022-07-01"]["tmax_c"] == pytest.approx(33.5)
    assert h_ok["2022-07-01"]["sm_mean_m3m3"] == pytest.approx(0.25)

    # 1 jam hujan hilang (< 24) -> precip_sum_mm None (bukan 23.0)
    p_kurang = [1.0] * 23 + [None]
    h_kurang = agregasi_jam_ke_harian_utc(times, p_kurang, t, s, cfg)
    assert h_kurang["2022-07-01"]["precip_sum_mm"] is None

    # Sel laut (sm < ambang_sm_air_m3m3 = 0.005) -> sm_mean_m3m3 None (bukan 0.0 / kering maksimal)
    h_laut = agregasi_jam_ke_harian_utc(times, p, t, [0.00001] * 24, cfg)
    assert h_laut["2022-07-01"]["sm_mean_m3m3"] is None

    # ROC-AUC dan PR-AUC eksak
    y = np.array([0, 0, 1, 1])
    sc = np.array([0.1, 0.4, 0.35, 0.8])
    assert hitung_roc_auc(y, sc) == pytest.approx(0.75)
    # Ranking: (1,0.8) p=1 r=0.5; (0,0.4); (1,0.35) p=2/3 r=1.0 -> AP = 0.5*1 + 0.5*(2/3) = 5/6
    assert hitung_pr_auc(y, sc) == pytest.approx(5.0 / 6.0)

    # Episode independen
    aktif = {
        "2023-08-01": 6, "2023-08-02": 10, "2023-08-05": 5,  # jeda 2 hari -> masih 1 episode
        "2023-08-13": 7,  # jeda 7 hari penuh (06..12) -> episode baru
    }
    ep = hitung_episode_independen(aktif, min_sel_aktif_harian=5, jeda_hari_pisah=7)
    assert ep["jumlah_episode"] == 2


def test_cli_jalankan_kerawanan_dan_kunci_protokol(tmp_path: Path, monkeypatch):
    cfg = _cfg_sintetis()
    cfg_path = tmp_path / "kerawanan.json"
    cfg_path.write_text(json.dumps(cfg), encoding="utf-8")
    prot_path = tmp_path / "protokol.md"
    prot_path.write_text("tanpa hash", encoding="utf-8")

    with pytest.raises(RuntimeError, match="SHA-256"):
        verifikasi_kunci_protokol(cfg_path, prot_path)
    sha = hitung_sha256_konfigurasi(cfg_path)
    prot_path.write_text(f"Hash config: {sha}\n", encoding="utf-8")
    assert verifikasi_kunci_protokol(cfg_path, prot_path) == sha

    # Jalankan CLI offline dengan fetcher tiruan
    monkeypatch.setenv("FIRMS_MAP_KEY", "RAHASIA_TEST_XYZ_999")
    tgl_t = date(2026, 12, 23)
    gi = bangun_grid_sel(cfg, "riau")

    def fake_weather(grid_info, cfg):
        out = {}
        for s in grid_info["sel"]:
            sd = {}
            for k in range(-15, 5):
                d_s = (tgl_t + timedelta(days=k)).isoformat()
                sd[d_s] = {"precip_sum_mm": 0.5, "tmax_c": 33.0, "sm_mean_m3m3": 0.25}
            out[s["cell_id"]] = sd
        return out

    def fake_firms(wilayah, mulai, akhir, cfg):
        # Sisipkan 1 titik pada t-1 (valid) dan 1 titik pada t (harus diabaikan oleh hitung_riwayat_hotspot_30h)
        return [
            {"acq_date": (tgl_t - timedelta(days=1)).isoformat(), "lat": 0.0, "lon": 100.0, "confidence": "high"},
            {"acq_date": tgl_t.isoformat(), "lat": 0.5, "lon": 100.5, "confidence": "high"},
        ]

    out_json = tmp_path / "kerawanan_riau.json"
    payload = jalankan_kerawanan(
        wilayah="riau",
        out_path=out_json,
        config_path=cfg_path,
        tanggal_terbit=tgl_t.isoformat(),
        weather_fetcher=fake_weather,
        firms_fetcher=fake_firms,
    )
    teks = out_json.read_text(encoding="utf-8")
    assert "RAHASIA_TEST_XYZ_999" not in teks
    assert payload["schema_version"] == "kerawanan_v1"
    assert payload["is_probability"] is False
    assert payload["is_official_warning"] is False
    assert payload["config_sha256"] == sha
    assert len(payload["horizons"]) == 4
    sel0 = payload["horizons"][0]["sel"][0]
    assert sel0["status"] == "ok"
    assert sel0["komponen_mentah"]["hotspot_30h_3x3"] == 1
    assert sel0["kelas"] in ("rendah", "sedang", "tinggi")
    # Pastikan sel sudut jauh (0.5, 100.5) tidak melihat hotspot tanggal t
    sel_last = payload["horizons"][0]["sel"][-1]
    assert sel_last["komponen_mentah"]["hotspot_30h_3x3"] == 0


def test_pemetaan_kuantil_dan_bootstrap():
    cfg = _cfg_sintetis()
    tgls = ["2022-05-01"] * 50
    peta = pelajari_pemetaan_kuantil(np.linspace(0, 10, 50), np.linspace(5, 15, 50), tgls, cfg)
    assert terapkan_pemetaan_kuantil(0.0, peta) == pytest.approx(5.0, abs=0.2)
    assert terapkan_pemetaan_kuantil(10.0, peta) == pytest.approx(15.0, abs=0.2)
    # Tanpa ekstrapolasi + penanda di_luar_rentang_kalibrasi
    v_lo, flag_lo = terapkan_pemetaan_kuantil_berpenanda(-5.0, peta)
    v_hi, flag_hi = terapkan_pemetaan_kuantil_berpenanda(20.0, peta)
    v_mid, flag_mid = terapkan_pemetaan_kuantil_berpenanda(5.0, peta)
    assert flag_lo is True and v_lo == pytest.approx(5.0, abs=0.2)
    assert flag_hi is True and v_hi == pytest.approx(15.0, abs=0.2)
    assert flag_mid is False and v_mid == pytest.approx(10.0, abs=0.2)

    # Bootstrap blok mingguan berpasangan
    rng = np.random.default_rng(7)
    n_days = 28
    tgl_ord = np.repeat(np.arange(date(2023, 1, 1).toordinal(), date(2023, 1, 1).toordinal() + n_days), 10)
    y = rng.integers(0, 2, size=tgl_ord.size).astype(np.int8)
    s_good = np.clip(0.2 + 0.6 * y + rng.normal(0, 0.05, size=y.size), 0.0, 1.0)
    s_rand = rng.uniform(0.0, 1.0, size=y.size)
    res = bootstrap_metrik_berpasangan(tgl_ord, y, s_good, s_rand, seed=42, n_iter=200, panjang_blok_hari=7)
    assert res["roc_diff"] > 0.3
    assert res["roc_diff_ci95"][0] > 0.0
    assert res["galat_histogram_roc"] < 0.005

    prk = hitung_precision_recall_kelas(np.array([1, 0, 1, 0]), np.array(["tinggi", "tinggi", "sedang", "rendah"]))
    assert prk["tinggi"]["precision"] == pytest.approx(0.5)
    assert prk["sedang_plus_tinggi"]["recall"] == pytest.approx(1.0)
