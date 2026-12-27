# -*- coding: utf-8 -*-
"""
Tes unit tahap K3a (arsip prospektif cuaca mentah ECMWF Open Data IFS 0,1 deg -sfc):
1. Parsing .index JSON-lines (step 0 placeholder vs step 3..96h, filter vsw level 1).
2. Pemetaan step 3-jaman penuh (24/24 jam mx2t3) vs skenario step 6-jaman parsial (12/24 jam).
3. Penurunan harian UTC (tp kumulatif + jepit negatif, tmax mx2t3 vs 2t, filter sel air vsw < 0,005).
4. Pemotongan grid 0,1 deg untuk konvensi lon0=180.0 (-180..179.9) maupun lon0=0.0.
5. Penanganan celah append-only (celah_run.jsonl, tanpa backfill) & verifikasi manifest_sha256.jsonl.
6. Verifikasi berkas templat unit systemd terpisah (Nice=10, IOSchedulingClass=idle, Persistent=true).
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pytest

from scripts.kerawanan_k3.arsip_ifs_prospektif import (
    BBOX_3_PULAU_0P1,
    STEPS_WAJIB_00Z,
    catat_celah_run,
    catat_manifes_sha256,
    ekstrak_indeks_potong_grid_0p1,
    parse_index_ecmwf,
    petakan_step_ke_horizon_harian,
    turunkan_harian_dari_potongan_ifs,
    verifikasi_manifes_sha256,
)

REPO_ROOT = Path(__file__).resolve().parent.parent


def _buat_teks_index(step_jam: int, placeholder_step0: bool = True) -> str:
    rows = [
        {"param": "vsw", "levtype": "sol", "levelist": "1", "step": str(step_jam), "_offset": 0, "_length": 1465000},
        {"param": "vsw", "levtype": "sol", "levelist": "2", "step": str(step_jam), "_offset": 1465000, "_length": 1500000},
        {"param": "2t", "levtype": "sfc", "step": str(step_jam), "_offset": 2965000, "_length": 1360000},
        {"param": "mx2t3", "levtype": "sfc", "step": str(step_jam), "_offset": 4325000, "_length": 224 if (step_jam == 0 and placeholder_step0) else 1310000},
        {"param": "tp", "levtype": "sfc", "step": str(step_jam), "_offset": 5635000, "_length": 224 if (step_jam == 0 and placeholder_step0) else 1340000},
        {"param": "msl", "levtype": "sfc", "step": str(step_jam), "_offset": 7000000, "_length": 1200000},
    ]
    return "\n".join(json.dumps(r) for r in rows)


def test_parse_index_ecmwf_step0_dan_step_normal():
    # step=0: hanya vsw_l1 dan 2t (tp & mx2t3 placeholder 224 B dilewati)
    p0 = parse_index_ecmwf(_buat_teks_index(0), step_jam=0)
    assert set(p0.keys()) == {"vsw_l1", "2t"}
    assert p0["vsw_l1"]["levelist"] == "1"
    assert p0["vsw_l1"]["_length"] == 1465000

    # step=6: keempat parameter wajib hadir, vsw level 2 dan msl diabaikan
    p6 = parse_index_ecmwf(_buat_teks_index(6), step_jam=6)
    assert set(p6.keys()) == {"vsw_l1", "2t", "mx2t3", "tp"}
    assert p6["tp"]["_length"] == 1340000

    # Hilang parameter wajib -> ValueError
    teks_kurang = "\n".join(ln for ln in _buat_teks_index(6).splitlines() if '"tp"' not in ln)
    with pytest.raises(ValueError, match="hilang"):
        parse_index_ecmwf(teks_kurang, step_jam=6)


def test_petakan_step_ke_horizon_harian_3jam_vs_6jam():
    # Step 3-jaman lengkap 0..96h -> cakupan mx2t3 24/24 jam penuh di semua h=0..3
    peta_3j = petakan_step_ke_horizon_harian(STEPS_WAJIB_00Z)
    for h in range(4):
        assert peta_3j[h]["tp_lengkap"] is True
        assert peta_3j[h]["cakupan_jam_mx2t3"] == 24
        assert peta_3j[h]["mx2t3_cakupan_penuh_24j"] is True
        assert len(peta_3j[h]["mx2t3_steps"]) == 8
        assert len(peta_3j[h]["inst_steps"]) == 8
    assert peta_3j[0]["tp_step_awal"] is None and peta_3j[0]["tp_step_akhir"] == 24
    assert peta_3j[1]["tp_step_awal"] == 24 and peta_3j[1]["tp_step_akhir"] == 48

    # Skenario step 6-jaman (0, 6, 12, ..., 96) -> cakupan mx2t3 hanya 12/24 jam (parsial!)
    peta_6j = petakan_step_ke_horizon_harian(list(range(0, 97, 6)))
    for h in range(4):
        assert peta_6j[h]["tp_lengkap"] is True
        assert peta_6j[h]["cakupan_jam_mx2t3"] == 12
        assert peta_6j[h]["mx2t3_cakupan_penuh_24j"] is False


def test_turunkan_harian_dari_potongan_ifs_tp_kumulatif_mx2t3_sm():
    steps = list(STEPS_WAJIB_00Z)  # 33 step (0..96h)
    n_s = len(steps)
    # 2 titik: (0,0)=darat, (0,1)=laut (vsw=0)
    tp = np.zeros((n_s, 1, 2), dtype=np.float32)
    mx = np.full((n_s, 1, 2), 300.15, dtype=np.float32)  # 27 C dasar
    t2 = np.full((n_s, 1, 2), 299.15, dtype=np.float32)  # 26 C dasar
    sm = np.full((n_s, 1, 2), 0.35, dtype=np.float32)
    sm[:, 0, 1] = 0.0  # laut -> harus jadi NaN

    # Akumulasi tp kumulatif: h0=10mm (0.010m), h1=-0.0001m derau (0.0099m -> dijepit 0mm), h2=5mm (0.0149m), h3=0mm
    s_idx = {s: i for i, s in enumerate(steps)}
    tp[s_idx[24], 0, 0] = 0.0100
    tp[s_idx[48], 0, 0] = 0.0099  # penurunan tipis akibat kompresi -> jepit >= 0
    tp[s_idx[72], 0, 0] = 0.0149
    tp[s_idx[96], 0, 0] = 0.0149

    # Puncak suhu siang h0 pada step 6h (06:00Z): mx2t3 = 307.15 K (34 C), 2t = 305.15 K (32 C)
    mx[s_idx[6], 0, 0] = 307.15
    t2[s_idx[6], 0, 0] = 305.15

    res = turunkan_harian_dari_potongan_ifs({"tp": tp, "mx2t3": mx, "2t": t2, "vsw_l1": sm}, steps)
    assert math.isclose(float(res[0]["precip_mm"][0, 0]), 10.0, abs_tol=1e-4)
    assert math.isclose(float(res[1]["precip_mm"][0, 0]), 0.0, abs_tol=1e-6)
    assert math.isclose(float(res[2]["precip_mm"][0, 0]), 5.0, abs_tol=1e-3)
    assert math.isclose(float(res[3]["precip_mm"][0, 0]), 0.0, abs_tol=1e-6)

    assert math.isclose(float(res[0]["tmax_mx2t3_c"][0, 0]), 34.0, abs_tol=1e-4)
    assert math.isclose(float(res[0]["tmax_2t_c"][0, 0]), 32.0, abs_tol=1e-4)
    assert math.isclose(float(res[0]["sm_mean_m3m3"][0, 0]), 0.35, abs_tol=1e-4)
    assert np.isnan(res[0]["sm_mean_m3m3"][0, 1])  # sel air difilter NaN


def test_ekstrak_indeks_potong_grid_0p1_lon180_dan_lon0():
    # Konvensi aktual ECMWF 0p1 GRIB2: lat 90..-90 (1801), lon0=180.0 (-180..179.9, 3600)
    r_idx, c_idx, lats, lons = ekstrak_indeks_potong_grid_0p1(
        lat0=90.0, lat1=-90.0, lon0=180.0, di=0.1, dj=0.1, nj=1801, ni=3600, bbox=BBOX_3_PULAU_0P1["kalimantan"]
    )
    assert lats.min() >= -5.0 - 1e-6 and lats.max() <= 4.5 + 1e-6
    assert lons.min() >= 108.5 - 1e-6 and lons.max() <= 119.2 + 1e-6
    assert r_idx.size == 96 and c_idx.size == 108

    # Konvensi lon0=0.0 (0..359.9) harus menghasilkan titik lat/lon yang sama persis
    r2, c2, lats2, lons2 = ekstrak_indeks_potong_grid_0p1(
        lat0=90.0, lat1=-90.0, lon0=0.0, di=0.1, dj=0.1, nj=1801, ni=3600, bbox=BBOX_3_PULAU_0P1["kalimantan"]
    )
    assert np.allclose(lats, lats2)
    assert np.allclose(lons, lons2)


def test_penanganan_celah_dan_manifes_sha256_append_only(tmp_path: Path):
    celah_p = tmp_path / "celah_run.jsonl"
    catat_celah_run(celah_p, "2027-01-05", "00z", 4, "HTTP 404 belum terbit", ["aws_s3", "ecmwf_portal"])
    catat_celah_run(celah_p, "2027-01-06", "00z", 4, "Timeout jaringan", ["aws_s3"])
    baris = [json.loads(x) for x in celah_p.read_text(encoding="utf-8").splitlines() if x.strip()]
    assert len(baris) == 2
    assert baris[0]["status"] == "CELAH_TERLEWAT_TANPA_BACKFILL"
    assert baris[1]["run_date"] == "2027-01-06"

    # Manifes append-only + deteksi korupsi 1 byte
    f1 = tmp_path / "contoh.npz"
    f1.write_bytes(b"data_arsip_mentah_v1")
    man_p = tmp_path / "manifest_sha256.jsonl"
    catat_manifes_sha256(man_p, f1, "2027-01-07", "00z", "potongan_mentah_npz")
    ver_ok = verifikasi_manifes_sha256(man_p)
    assert ver_ok["lulus"] == 1 and ver_ok["gagal"] == 0

    # Ubah 1 byte -> verifikasi wajib gagal
    f1.write_bytes(b"data_arsip_mentah_v2")
    ver_fail = verifikasi_manifes_sha256(man_p)
    assert ver_fail["gagal"] == 1
    assert ver_fail["rincian_gagal"][0]["alasan"] == "SHA256_TIDAK_COCOK"


def test_unit_systemd_arsip_terpisah_dan_nice_idle():
    svc = (REPO_ROOT / "scripts" / "kerawanan_k3" / "systemd" / "upwind-kerawanan-arsip.service").read_text(encoding="utf-8")
    tmr = (REPO_ROOT / "scripts" / "kerawanan_k3" / "systemd" / "upwind-kerawanan-arsip.timer").read_text(encoding="utf-8")
    assert "Nice=10" in svc
    assert "IOSchedulingClass=idle" in svc
    assert "upwind-terkini" not in svc
    assert "Persistent=true" in tmr
    assert "17:20:00" in tmr
    assert "upwind-kerawanan-arsip.service" in tmr


def test_amendemen_sekunder_a_sec_003_berhash_dan_memenuhi_target_disk():
    import hashlib

    s_cfg_path = REPO_ROOT / "config" / "kerawanan_protokol_v2_sekunder.json"
    s_doc_path = REPO_ROOT / "docs" / "protokol_kerawanan_v2_sekunder.md"
    s_cfg = json.loads(s_cfg_path.read_text(encoding="utf-8"))
    assert s_cfg["config_version"] == "2.0.0-draft.6"
    a3 = [a for a in s_cfg["kebijakan_amendemen"]["riwayat_amendemen"] if a["id"] == "A-SEC-003"]
    assert len(a3) == 1
    arsip = s_cfg["rantai_operasional_harian_rencana"]["arsip_potongan_mentah_3_kotak_pulau_a_sec_003"]
    assert arsip["jumlah_titik_3_kotak_pulau"] == 38596
    assert arsip["pengukuran_nyata_run_2026_12_27_00z"]["memenuhi_target_3_gib_per_tahun"] is True
    assert arsip["pengukuran_nyata_run_2026_12_27_00z"]["estimasi_tahunan_365h_npz_gib"] < 3.0
    sha_s = hashlib.sha256(s_cfg_path.read_bytes()).hexdigest()
    assert sha_s in s_doc_path.read_text(encoding="utf-8")

