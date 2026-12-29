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
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pytest

from scripts.kerawanan_k3.arsip_ifs_prospektif import (
    BBOX_3_PULAU_0P1,
    MAKS_HARI_CATCHUP,
    MAKS_WORKERS_UNDUH,
    MIRROR_RESMI_ECMWF,
    STEPS_WAJIB_00Z,
    LoggerArsip,
    _jalur_cache_pesan,
    _jalur_parsial_run,
    catat_celah_run,
    catat_manifes_sha256,
    daftar_tanggal_catchup,
    ekstrak_indeks_potong_grid_0p1,
    hitung_sha256_berkas,
    hitung_status_diambil_terlambat,
    jalankan_kejar_ketinggalan,
    main as arsip_main,
    parse_index_ecmwf,
    petakan_step_ke_horizon_harian,
    turunkan_harian_dari_potongan_ifs,
    unduh_arsip_mentah_run_00z,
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
    assert "WorkingDirectory=/home/tarica/upwind_kerawanan" in svc
    assert "/home/tarica/upwind_kerawanan/.venv/bin/python" in svc
    assert "upwind_proj_dev" not in svc
    assert "kejar-ketinggalan" in svc
    assert "upwind-terkini" not in svc
    assert "Persistent=true" in tmr
    assert "17:20:00" in tmr
    assert "upwind-kerawanan-arsip.service" in tmr


def test_kejar_ketinggalan_daftar_tanggal_dan_diambil_terlambat():
    # Sebelum 09:45 UTC (mis. 01:00 UTC): hari ini 2026-12-28 BELUM dimasukkan, terbaru 2026-12-27 (urut terbaru -> terlama)
    d_pagi = daftar_tanggal_catchup(datetime(2026, 12, 28, 1, 0, tzinfo=timezone.utc), jumlah_hari=3)
    assert d_pagi == ["2026-12-27", "2026-12-26", "2026-12-25"]

    # Setelah 09:45 UTC (mis. 10:20 UTC): hari ini 2026-12-28 dimasukkan di urutan PERTAMA
    d_sore = daftar_tanggal_catchup(datetime(2026, 12, 28, 10, 20, tzinfo=timezone.utc), jumlah_hari=3)
    assert d_sore == ["2026-12-28", "2026-12-27", "2026-12-26"]

    # Batas keras maks 10 hari
    with pytest.raises(ValueError):
        daftar_tanggal_catchup(datetime(2026, 12, 28, 10, 20, tzinfo=timezone.utc), jumlah_hari=MAKS_HARI_CATCHUP + 1)

    # Tepat waktu (10:20 UTC vs rilis 09:34 UTC -> 0,77 jam <= 6 jam)
    st_ok = hitung_status_diambil_terlambat(
        "2026-12-28",
        datetime(2026, 12, 28, 10, 20, tzinfo=timezone.utc),
        ["Mon, 28 Dec 2026 09:34:30 GMT"],
    )
    assert st_ok["status"] is False
    assert 0.5 < st_ok["keterlambatan_jam"] < 1.0

    # Terlambat (besoknya 01:00 UTC -> 15,4 jam > 6 jam)
    st_late = hitung_status_diambil_terlambat(
        "2026-12-27",
        datetime(2026, 12, 28, 1, 0, tzinfo=timezone.utc),
        ["Sun, 27 Dec 2026 09:34:30 GMT"],
    )
    assert st_late["status"] is True
    assert st_late["keterlambatan_jam"] > 15.0


def test_jalankan_kejar_ketinggalan_skip_valid_ulang_korup_dan_celah(tmp_path: Path):
    # Siapkan 3 hari: 2026-12-25 (sudah ada & SHA cocok -> skip), 2026-12-26 (SHA korup -> unduh ulang), 2026-12-27 (belum ada -> gagal/celah)
    sub_dir = tmp_path / "kerawanan" / "arsip_ifs_prospektif" / "2026" / "12"
    sub_dir.mkdir(parents=True)

    f25 = sub_dir / "ifs_0p1_mentah_20261225_00z.npz"
    f25.write_bytes(b"valid_25")
    (sub_dir / "ifs_0p1_mentah_20261225_00z.meta.json").write_text(
        json.dumps({"sha256_npz": hitung_sha256_berkas(f25)}), encoding="utf-8"
    )

    f26 = sub_dir / "ifs_0p1_mentah_20261226_00z.npz"
    f26.write_bytes(b"korup_26")
    (sub_dir / "ifs_0p1_mentah_20261226_00z.meta.json").write_text(
        json.dumps({"sha256_npz": "0" * 64}), encoding="utf-8"
    )

    dipanggil = []

    def fake_unduh(run_date, data_dir, run_cycle, dry_run, max_retries, retry_delay_s):
        dipanggil.append(run_date)
        if run_date == "2026-12-26":
            return {"status": "BERHASIL", "diambil_terlambat": {"status": True}}
        celah_p = Path(data_dir) / "kerawanan" / "arsip_ifs_prospektif" / "celah_run.jsonl"
        rec = catat_celah_run(celah_p, run_date, run_cycle, max_retries, "404 semua mirror", ["aws_s3", "ecmwf_portal"])
        return {"status": "GAGAL_DICATAT_SEBAGAI_CELAH", "celah": rec}

    res = jalankan_kejar_ketinggalan(
        jumlah_hari=3,
        data_dir=tmp_path,
        sekarang_utc=datetime(2026, 12, 28, 1, 0, tzinfo=timezone.utc),
        unduh_fn=fake_unduh,
    )
    assert dipanggil == ["2026-12-27", "2026-12-26"]  # prioritas terbaru dulu; 2026-12-25 di-skip!
    assert res["status"] == "SELESAI_DENGAN_CELAH"
    assert res["prioritas_urutan"] == "terbaru_ke_terlama"
    assert res["ringkasan_jumlah"]["sudah_ada_terverifikasi"] == 1
    assert res["ringkasan_jumlah"]["berhasil_diunduh"] == 1
    assert res["ringkasan_jumlah"]["gagal_atau_celah"] == 1
    celah_lines = (tmp_path / "kerawanan" / "arsip_ifs_prospektif" / "celah_run.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(celah_lines) == 1 and "2026-12-27" in celah_lines[0]


def test_k3d_mirror_gcs_pertama_dan_log_arsip_flush(tmp_path: Path):
    assert MIRROR_RESMI_ECMWF[0][0] == "gcp_gcs"
    nama_mirror = [m[0] for m in MIRROR_RESMI_ECMWF]
    assert set(nama_mirror) == {"gcp_gcs", "ecmwf_portal", "aws_s3", "aws_cloudfront"}

    log_dir = tmp_path / "log_arsip"
    lg = LoggerArsip(log_dir=log_dir, aktif=True)
    assert lg.log_path is not None and lg.log_path.parent == log_dir
    lg.tulis("MULAI_UJI", "baris pertama di-flush", run_date="2026-12-29")
    isi = lg.log_path.read_text(encoding="utf-8")
    assert "[MULAI_UJI]" in isi
    assert "[run=2026-12-29]" in isi
    assert "baris pertama di-flush" in isi


def test_k3d_parsial_resume_korup_sha256_paralel_dan_budget_sebagian(tmp_path: Path, monkeypatch):
    import scripts.kerawanan_k3.arsip_ifs_prospektif as mod

    steps_mini = (0, 24)  # 2 pesan di step 0 (vsw_l1, 2t) + 4 pesan di step 24 = 6 pesan total
    peta_idx = {
        0: parse_index_ecmwf(_buat_teks_index(0), step_jam=0),
        24: parse_index_ecmwf(_buat_teks_index(24), step_jam=24),
    }

    def fake_ambil_index(run_date, step_jam, run_cycle="00z", mirror_urutan=MIRROR_RESMI_ECMWF):
        return "gcp_gcs", "https://storage.googleapis.com/ecmwf-open-data", peta_idx[int(step_jam)], "Mon, 28 Dec 2026 09:34:40 GMT"

    # Buat payload palsu dengan panjang tepat sesuai _length di _buat_teks_index
    panjang_map = {
        (0, "vsw_l1"): 1465000,
        (0, "2t"): 1360000,
        (24, "vsw_l1"): 1465000,
        (24, "2t"): 1360000,
        (24, "mx2t3"): 1310000,
        (24, "tp"): 1340000,
    }
    panggilan_http = []
    fake_clock = [100.0]

    def fake_http_get(url, byte_range=None, timeout_s=35.0, max_attempts=4, base_delay_s=1.5):
        assert byte_range is not None
        length = int(byte_range[1]) - int(byte_range[0]) + 1
        panggilan_http.append((url, byte_range, length))
        return (b"X" * length), {}

    def fake_dekode(raw_bytes):
        arr = np.full((1, 2), 300.15, dtype=np.float32)
        if len(raw_bytes) == 1465000:
            arr = np.full((1, 2), 0.35, dtype=np.float32)
        elif len(raw_bytes) == 1340000:
            arr = np.full((1, 2), 0.01, dtype=np.float32)
        pot = {p: arr.copy() for p in ("sumatra", "kalimantan", "papua")}
        koord = {p: (np.array([0.0], dtype=np.float32), np.array([100.0, 100.1], dtype=np.float32)) for p in ("sumatra", "kalimantan", "papua")}
        return pot, koord, {"shortName": "mock", "stepRange": "0", "stepType": "instant", "units": "mock"}

    monkeypatch.setattr(mod, "_ambil_index_dan_sumber", fake_ambil_index)
    monkeypatch.setattr(mod, "_http_get_dengan_retry", fake_http_get)
    monkeypatch.setattr(mod, "_dekode_pesan_grib2_dan_potong", fake_dekode)

    # Skenario 1: budget habis tepat sesudah 2 pesan (memakai max_workers=1 & monotonic palsu)
    def fake_http_budget(url, byte_range=None, timeout_s=35.0, max_attempts=4, base_delay_s=1.5):
        res = fake_http_get(url, byte_range=byte_range, timeout_s=timeout_s, max_attempts=max_attempts, base_delay_s=base_delay_s)
        if len(panggilan_http) >= 2:
            fake_clock[0] += 500.0  # melampaui budget -> keluar rapi SEBAGIAN
        return res

    monkeypatch.setattr(mod, "_http_get_dengan_retry", fake_http_budget)
    monkeypatch.setattr(mod.time, "monotonic", lambda: fake_clock[0])

    res_seb = unduh_arsip_mentah_run_00z(
        run_date="2026-12-28",
        data_dir=tmp_path,
        steps_wajib=steps_mini,
        max_workers=1,
        budget_detik=100.0,
    )
    assert res_seb["status"] == "SEBAGIAN"
    assert res_seb["alasan"] == "ANGGARAN_WAKTU_HABIS"
    assert res_seb["pesan_selesai_cache"] == 2
    assert res_seb["pesan_total"] == 6

    arsip_root = tmp_path / "kerawanan" / "arsip_ifs_prospektif"
    parsial_dir = _jalur_parsial_run(arsip_root, "2026-12-28", "00z")
    assert parsial_dir.exists()
    assert (parsial_dir / "index_cache.json").exists()
    assert not (arsip_root / "celah_run.jsonl").exists()  # budget habis BUKAN celah!
    assert res_seb["log_path"] and Path(res_seb["log_path"]).exists()

    # Skenario 2: rusak 1 berkas cache (step=0, param=vsw_l1) -> wajib dideteksi KORUP_SHA256 & diunduh ulang;
    # pesan cache valid lain (step=0, param=2t) wajib HIT tanpa diunduh ulang!
    g0_vsw, _ = _jalur_cache_pesan(parsial_dir, 0, "vsw_l1")
    assert g0_vsw.exists()
    g0_vsw.write_bytes(b"Y" * panjang_map[(0, "vsw_l1")])  # korupsi 100% tanpa ubah ukuran!

    panggilan_http.clear()
    monkeypatch.setattr(mod, "_http_get_dengan_retry", fake_http_get)
    # Jangan panggil turunkan_harian penuh karena steps_mini hanya (0, 24)
    monkeypatch.setattr(
        mod,
        "turunkan_harian_dari_potongan_ifs",
        lambda *_a, **_kw: {
            h: {
                "precip_mm": np.zeros((1, 2), dtype=np.float32),
                "tmax_mx2t3_c": np.full((1, 2), 27.0, dtype=np.float32),
                "tmax_2t_c": np.full((1, 2), 26.0, dtype=np.float32),
                "sm_mean_m3m3": np.full((1, 2), 0.35, dtype=np.float32),
                "cakupan_jam_mx2t3": 24,
                "mx2t3_cakupan_penuh_24j": True,
            }
            for h in range(4)
        },
    )

    res_ok = unduh_arsip_mentah_run_00z(
        run_date="2026-12-28",
        data_dir=tmp_path,
        steps_wajib=steps_mini,
        max_workers=99,  # wajib dijepit <= MAKS_WORKERS_UNDUH (4)
        budget_detik=1000.0,
    )
    assert MAKS_WORKERS_UNDUH == 4
    assert res_ok["status"] == "BERHASIL"
    assert res_ok["pesan_cache_hit"] == 1  # step=0, param=2t di-resume!
    assert res_ok["pesan_diunduh_baru"] == 5  # 1 korup + 4 belum ada
    assert len(panggilan_http) == 5
    assert not parsial_dir.exists()  # wajib dibersihkan setelah sukses!
    assert verifikasi_manifes_sha256(arsip_root / "manifest_sha256.jsonl")["lulus"] == 2
    assert "KORUP_SHA256" in Path(res_ok["log_path"]).read_text(encoding="utf-8")


def test_k3d_kejar_ketinggalan_budget_sebagian_exit_0(tmp_path: Path, monkeypatch):
    import scripts.kerawanan_k3.arsip_ifs_prospektif as mod

    # 2026-12-25 sudah valid; 2026-12-27 berhenti SEBAGIAN -> 2026-12-26 masuk sisa_tunggakan, exit 0!
    sub_dir = tmp_path / "kerawanan" / "arsip_ifs_prospektif" / "2026" / "12"
    sub_dir.mkdir(parents=True)
    f25 = sub_dir / "ifs_0p1_mentah_20261225_00z.npz"
    f25.write_bytes(b"valid_25")
    (sub_dir / "ifs_0p1_mentah_20261225_00z.meta.json").write_text(
        json.dumps({"sha256_npz": hitung_sha256_berkas(f25)}), encoding="utf-8"
    )

    def fake_sebagian(**kwargs):
        return {"status": "SEBAGIAN", "alasan": "ANGGARAN_WAKTU_HABIS"}

    res = jalankan_kejar_ketinggalan(
        jumlah_hari=3,
        data_dir=tmp_path,
        sekarang_utc=datetime(2026, 12, 28, 1, 0, tzinfo=timezone.utc),
        unduh_fn=fake_sebagian,
    )
    assert res["status"] == "SEBAGIAN"
    assert res["sisa_tunggakan"] == ["2026-12-27", "2026-12-26"]
    assert res["ringkasan_jumlah"]["sebagian_atau_ditunda"] == 2
    assert res["ringkasan_jumlah"]["gagal_atau_celah"] == 0
    assert not (tmp_path / "kerawanan" / "arsip_ifs_prospektif" / "celah_run.jsonl").exists()

    # Pastikan CLI main() mengembalikan exit code 0 untuk status SEBAGIAN
    monkeypatch.setattr(mod, "jalankan_kejar_ketinggalan", lambda **_kw: {"status": "SEBAGIAN", "sisa_tunggakan": ["2026-12-28"]})
    rc = arsip_main(["kejar-ketinggalan", "--jumlah-hari", "3", "--data-dir", str(tmp_path)])
    assert rc == 0


def test_amendemen_sekunder_a_sec_003_dan_004_berhash():
    import hashlib

    s_cfg_path = REPO_ROOT / "config" / "kerawanan_protokol_v2_sekunder.json"
    s_doc_path = REPO_ROOT / "docs" / "protokol_kerawanan_v2_sekunder.md"
    s_cfg = json.loads(s_cfg_path.read_text(encoding="utf-8"))
    assert s_cfg["config_version"] == "2.0.0"
    assert s_cfg["status_protokol"] == "TERKUNCI"
    amend_ids = [a["id"] for a in s_cfg["kebijakan_amendemen"]["riwayat_amendemen"]]
    assert all(x in amend_ids for x in ("A-SEC-003", "A-SEC-004", "A-SEC-005", "A-SEC-006", "A-SEC-007"))
    arsip = s_cfg["rantai_operasional_harian_rencana"]["arsip_potongan_mentah_3_kotak_pulau_a_sec_003"]
    assert arsip["jumlah_titik_3_kotak_pulau"] == 38596
    assert arsip["pengukuran_nyata_run_2026_12_27_00z"]["memenuhi_target_3_gib_per_tahun"] is True
    kebijakan = s_cfg["rantai_operasional_harian_rencana"]["kebijakan_run_terlewat_celah"]
    assert kebijakan["pengambilan_terlambat_sumber_resmi_sama_diizinkan"] is True
    assert kebijakan["isi_ulang_backfill_sumber_lain_diizinkan"] is False
    assert kebijakan["maks_hari_catchup"] == 10
    t2 = s_cfg["koreksi_kuantil_ifs_vs_acuan_cds"]["strategi_kalibrasi_realistis"]["tahap_2_verifikasi_kesetaraan_grib_0p1"]
    assert "LAYAK_DIJALANKAN" in t2["status_kelayakan_k3b_a_sec_004"]
    sha_s = hashlib.sha256(s_cfg_path.read_bytes()).hexdigest()
    assert sha_s in s_doc_path.read_text(encoding="utf-8")

