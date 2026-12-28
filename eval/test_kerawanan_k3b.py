# -*- coding: utf-8 -*-
"""
Tes unit tahap K3b (pembekuan parameter operasional 2019-2025, sampel berstrata 180 sel unik,
peta kuantil 41 simpul, agregasi harian Open-Meteo, subsampel Tahap 2, dan pengaman hash).
"""

from __future__ import annotations

import hashlib
import json
import math
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pytest

from pipeline.config import get_data_dir
from scripts.kerawanan_k3.kalibrasi_kuantil_ifs import (
    agregasi_harian_open_meteo_utc,
    bangun_peta_kuantil_41_simpul,
    cek_bias_material,
    hitung_bobot_call_open_meteo,
    hitung_statistik_distribusi,
    pilih_180_sel_berstrata,
    terapkan_peta_kuantil_41,
    unduh_open_meteo_resumable,
)
from scripts.kerawanan_k3.uji_kesetaraan_tahap2 import daftar_tanggal_subsampel_tahap2

HASH_PARAM_BEKU_JSON_TERKUNCI = "b5892fb43e4aa52ce8a347b20156227df22ccb91241b0318a84be5dc25ef079e"
HASH_B2_BEKU_NPZ_TERKUNCI = "f630d7c1ec69959aa3fea04054325651bcae3f3e7f7a826135a0cf6d9c263a51"
HASH_SAMPEL_180_TERKUNCI = "6e28e8580b4f52a81ae75f9209589e4c523c04d5f0df880956e19e51eb4c5735"
HASH_KALIBRASI_IFS_TERKUNCI = "74fcc0c67420d57efe36dc80b3cbee8a0468c2f087670e3a08a1b6a26b644e25"
HASH_TAHAP2_KESETARAAN_TERKUNCI = "05d58cb13c77f879a45cfa7c0b198e0ef89460eba0c847a33b38e7a556fc1b7a"
HASH_SEKUNDER_A_SEC_007_JSON = "a7863ea720caf35f1a40ee5f95506bfa094c52b498ebace1af240152de01f108"
HASH_SEKUNDER_A_SEC_007_MD = "e6bfd36a4c6e44e865f743260a564cdac4e7202c39c0c25e07113c7774bf902f"


def test_hash_parameter_operasional_beku_tidak_berubah():
    """
    Wajib GAGAL jika berkas parameter operasional beku 2019-2025 atau B2 klimatologi
    pada UPWIND_DATA_DIR berubah 1 byte pun setelah pembekuan K3b.
    """
    beku_dir = get_data_dir() / "kerawanan" / "k3b_parameter_beku"
    param_p = beku_dir / "parameter_operasional_beku_2019_2025.json"
    b2_p = beku_dir / "b2_klimatologi_2019_2025.npz"
    if not param_p.exists():
        pytest.skip("Direktori UPWIND_DATA_DIR lokal tidak memuat k3b_parameter_beku.")

    sha_param = hashlib.sha256(param_p.read_bytes()).hexdigest()
    sha_b2 = hashlib.sha256(b2_p.read_bytes()).hexdigest()
    assert sha_param == HASH_PARAM_BEKU_JSON_TERKUNCI, (
        f"PELANGGARAN INTEGRITAS parameter_operasional_beku_2019_2025.json: "
        f"diharapkan {HASH_PARAM_BEKU_JSON_TERKUNCI}, aktual {sha_param}"
    )
    assert sha_b2 == HASH_B2_BEKU_NPZ_TERKUNCI, (
        f"PELANGGARAN INTEGRITAS b2_klimatologi_2019_2025.npz: "
        f"diharapkan {HASH_B2_BEKU_NPZ_TERKUNCI}, aktual {sha_b2}"
    )

    cfg = json.loads(param_p.read_text(encoding="utf-8"))
    assert cfg["status"] == "BEKU_OPERASIONAL_DAN_UJI"
    assert cfg["varian_terpilih_per_pulau"] == {"sumatra": "V4", "kalimantan": "V2", "papua": "V0"}
    assert cfg["jendela_latih"]["l2_lambda"] == 0.01
    assert cfg["rujukan_terkunci"]["IZINKAN_EVAL_UJI_SATU_KALI"] is False


def test_pilih_sel_berstrata_deterministik_dan_induk_era5_unik():
    # Bangun matriks sintetis kecil dengan 12 sel induk ERA5 0,25 deg unik per pulau (n_per_pulau=4)
    rng = np.random.default_rng(7)
    lats, lons, pids = [], [], []
    for p_idx, (lat_base, lon_base) in enumerate([(0.0, 101.0), (-2.0, 113.0), (-5.0, 136.0)]):
        for r in range(6):
            for c in range(4):
                # Jarak 0,25 deg -> 24 sel induk unik per pulau, plus duplikat 0,10 deg di induk yang sama
                lats.append(round(lat_base + r * 0.25, 2))
                lons.append(round(lon_base + c * 0.25, 2))
                pids.append(p_idx)
                lats.append(round(lat_base + r * 0.25 + 0.05, 2))
                lons.append(round(lon_base + c * 0.25 + 0.05, 2))
                pids.append(p_idx)

    n_sel = len(lats)
    tgl = np.array(["2019-08-01", "2020-08-01", "2021-08-01", "2022-08-01"], dtype="U10")
    mat = {
        "tanggal": tgl,
        "pulau_id": np.array(pids, dtype=np.int8),
        "lat": np.array(lats, dtype=np.float64),
        "lon": np.array(lons, dtype=np.float64),
        "hujan_mm": rng.uniform(0.0, 15.0, size=(4, n_sel)).astype(np.float32),
        "tmax_c": rng.uniform(28.0, 34.0, size=(4, n_sel)).astype(np.float32),
        "sm_mean_m3m3": rng.uniform(0.2, 0.45, size=(4, n_sel)).astype(np.float32),
        "hotspot_count": rng.binomial(2, 0.25, size=(4, n_sel)).astype(np.int16),
    }
    s1 = pilih_180_sel_berstrata(mat, n_per_pulau=8, seed=20261228)
    s2 = pilih_180_sel_berstrata(mat, n_per_pulau=8, seed=20261228)
    assert s1["total_sel"] == 24
    assert [x["cell_idx"] for x in s1["sel"]] == [x["cell_idx"] for x in s2["sel"]]
    for p_name in ("sumatra", "kalimantan", "papua"):
        assert s1["ringkasan_per_pulau"][p_name]["jumlah_sel_induk_unik"] == 8


def test_peta_kuantil_41_simpul_menurunkan_bias_dan_kliping_ujung():
    rng = np.random.default_rng(42)
    xa = rng.normal(loc=30.0, scale=2.0, size=5000)
    xs = xa * 1.15 + 2.5  # bias positif + dispersi lebih lebar

    st_bef = hitung_statistik_distribusi(xs, xa)
    assert cek_bias_material(st_bef) is True

    peta = bangun_peta_kuantil_41_simpul(xs, xa)
    assert len(peta["simpul_sumber"]) == 41
    assert len(peta["simpul_acuan"]) == 41

    xs_cal, fr_luar = terapkan_peta_kuantil_41(xs, peta)
    assert fr_luar == 0.0
    st_aft = hitung_statistik_distribusi(xs_cal, xa)
    assert abs(st_aft["bias"]) < 0.05
    assert st_aft["ks_stat"] < 0.02

    # Uji nilai ekstrem di luar rentang -> dijepit tanpa ekstrapolasi + dihitung fraksinya
    ekstrem = np.array([-100.0, 35.0, 200.0], dtype=np.float32)
    mapped, fr_ek = terapkan_peta_kuantil_41(ekstrem, peta)
    assert math.isclose(fr_ek, 2.0 / 3.0, abs_tol=1e-4)
    assert mapped[0] >= peta["simpul_acuan"][0] - 1e-4
    assert mapped[2] <= peta["simpul_acuan"][-1] + 1e-4


def test_agregasi_open_meteo_dan_subsampel_23_hari_serta_anti_kebocoran(tmp_path: Path):
    # 1. Subsampel setiap hari ke-3 dari 2026-10-21..2026-12-26 harus tepat 23 hari
    tgl23 = daftar_tanggal_subsampel_tahap2()
    assert len(tgl23) == 23
    assert tgl23[0] == "2026-10-21" and tgl23[-1] == "2026-12-26"

    # 2. Bobot call Open-Meteo (sesuai kalkulator resmi open-meteo.com/en/pricing & header X-RateLimit-Cost)
    assert math.isclose(
        hitung_bobot_call_open_meteo(180, "2022-01-01", "2025-12-31", n_variabel=3),
        180.0 * (1461.0 / 14.0) * 0.3,
        rel_tol=1e-6,
    )
    assert math.isclose(
        hitung_bobot_call_open_meteo(180, "2026-10-21", "2026-12-26", n_variabel=3),
        180.0 * (67.0 / 14.0) * 0.3,
        rel_tol=1e-6,
    )
    # Contoh resmi: 14 hari x 15 variabel = 1,5 call; 28 hari x 15 variabel = 3,0 call
    assert math.isclose(hitung_bobot_call_open_meteo(1, "2024-01-01", "2024-01-14", n_variabel=15), 1.5, rel_tol=1e-6)
    assert math.isclose(hitung_bobot_call_open_meteo(1, "2024-01-01", "2024-01-28", n_variabel=15), 3.0, rel_tol=1e-6)

    # 3. Agregasi harian UTC 01..00 untuk hujan & 00..23 untuk tmax/sm
    t0 = datetime(2024, 8, 1, 0, 0, tzinfo=timezone.utc)
    times = [(t0 + timedelta(hours=h)).strftime("%Y-%m-%dT%H:00") for h in range(49)]
    # 2024-08-01T00 = 5 mm (milik 07-31), 01..23 = 1 mm/jam (23 mm), 08-02T00 = 2 mm -> total 08-01 = 25 mm
    pr = [5.0] + [1.0] * 23 + [2.0] + [0.0] * 24
    tt = [28.0] * 12 + [34.5] + [29.0] * 36
    sm = [0.30] * 24 + [0.001] * 25  # hari kedua < 0.005 -> NaN

    ag = agregasi_harian_open_meteo_utc(times, pr, tt, sm, ["2024-08-01", "2024-08-02"])
    assert math.isclose(float(ag["precip_sum_mm"][0]), 25.0, abs_tol=1e-4)
    assert math.isclose(float(ag["tmax_c"][0]), 34.5, abs_tol=1e-4)
    assert math.isclose(float(ag["sm_mean_m3m3"][0]), 0.30, abs_tol=1e-4)
    assert np.isnan(ag["sm_mean_m3m3"][1])

    # 4. Pengaman anti-kebocoran: tanpa izin_2026_cuaca_saja, tanggal >= 2026-01-01 wajib ditolak
    with pytest.raises(ValueError, match="2025-12-31|2026"):
        unduh_open_meteo_resumable(
            [{"cell_idx": 0, "lat": 0.0, "lon": 101.0}],
            "2025-12-01",
            "2026-01-15",
            tmp_path,
            izin_2026_cuaca_saja=False,
        )


def test_hash_artefak_k3b_dan_amendemen_a_sec_007_konsisten():
    """
    Memastikan integritas SHA-256 artefak luar-git K3b (sampel 180 sel, peta kuantil 41 simpul,
    hasil Uji Kesetaraan Tahap 2) serta konsistensi Amendemen SEKUNDER A-SEC-007 (2.0.0-draft.10).
    """
    repo_root = Path(__file__).resolve().parent.parent
    s_cfg_p = repo_root / "config" / "kerawanan_protokol_v2_sekunder.json"
    s_md_p = repo_root / "docs" / "protokol_kerawanan_v2_sekunder.md"
    assert hashlib.sha256(s_cfg_p.read_bytes()).hexdigest() == HASH_SEKUNDER_A_SEC_007_JSON
    assert hashlib.sha256(s_md_p.read_bytes()).hexdigest() == HASH_SEKUNDER_A_SEC_007_MD

    s_cfg = json.loads(s_cfg_p.read_text(encoding="utf-8"))
    assert s_cfg["config_version"] == "2.0.0-draft.10"
    assert s_cfg["status_protokol"] == "DRAF_BELUM_TERKUNCI"
    assert s_cfg["pembekuan_parameter_operasional_k3b"]["manifes_sha256"]["parameter_operasional_beku_2019_2025.json"] == HASH_PARAM_BEKU_JSON_TERKUNCI
    assert s_cfg["pembekuan_parameter_operasional_k3b"]["manifes_sha256"]["b2_klimatologi_2019_2025.npz"] == HASH_B2_BEKU_NPZ_TERKUNCI
    assert s_cfg["hasil_kalibrasi_kuantil_tahap_1_k3b"]["manifes_sha256"]["hasil_kalibrasi_kuantil_ifs_2022_2025.json"] == HASH_KALIBRASI_IFS_TERKUNCI
    assert s_cfg["hasil_uji_kesetaraan_tahap_2_k3b"]["manifes_sha256"]["hasil_uji_kesetaraan_tahap2.json"] == HASH_TAHAP2_KESETARAAN_TERKUNCI
    assert s_cfg["uji_prospektif_2027_rencana"]["aturan_evaluasi_sementara_nrt"]["label_wajib"] == "SEMENTARA_NRT_BUKAN_FINAL"
    assert s_cfg["uji_prospektif_2027_rencana"]["aturan_evaluasi_final_sp"]["produk_wajib"].startswith("VIIRS_NOAA20_SP")

    # Cek hash artefak luar-git bila UPWIND_DATA_DIR lokal memuat keluaran K3b
    dd = get_data_dir() / "kerawanan"
    checks = [
        (dd / "k3b_kalibrasi_ifs" / "sampel_180_sel_berstrata.json", HASH_SAMPEL_180_TERKUNCI),
        (dd / "k3b_kalibrasi_ifs" / "hasil_kalibrasi_kuantil_ifs_2022_2025.json", HASH_KALIBRASI_IFS_TERKUNCI),
        (dd / "k3b_tahap2_kesetaraan" / "hasil_uji_kesetaraan_tahap2.json", HASH_TAHAP2_KESETARAAN_TERKUNCI),
    ]
    for fp, exp_sha in checks:
        if fp.exists():
            got = hashlib.sha256(fp.read_bytes()).hexdigest()
            assert got == exp_sha, f"PELANGGARAN INTEGRITAS {fp.name}: diharapkan {exp_sha}, aktual {got}"
