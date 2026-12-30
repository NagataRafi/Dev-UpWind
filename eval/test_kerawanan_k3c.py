# -*- coding: utf-8 -*-
"""
Tes unit tahap K3c (skoring prospektif harian, penyegelan data uji >= 2026-12-31,
verifikasi SHA-256 wajib, append-only & hitung_ulang tanpa menimpa, celah_skor.jsonl,
jendela FIRMS NRT ketat < t, mode ringkas riwayat_h0, dan Amendemen SEKUNDER A-SEC-006).

Seluruh pengujian memakai data sintetis terisolasi di `tmp_path` — nol data titik api 2026,
nol akses ke `.env`/`firms.env`, dan nol gangguan pada arsip berjalan/produksi.
"""

from __future__ import annotations

import gzip
import hashlib
import io
import json
import math
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
import pytest

from pipeline.config import get_data_dir
from scripts.kerawanan_k2.fitur_dan_varian_k2b import (
    hitung_hujan_14h_dan_cdd_matriks,
    hitung_kernel_spasial_waktu_hotspot,
)
from scripts.kerawanan_k3.arsip_ifs_prospektif import (
    STEPS_H0_RIWAYAT,
    _param_diperlukan_riwayat_h0,
    _tulis_npz_atomik,
    _tulis_teks_atomik,
    catat_manifes_sha256,
    turunkan_harian_dari_potongan_ifs,
    unduh_riwayat_h0_run_00z,
)
from scripts.kerawanan_k3.kalibrasi_kuantil_ifs import terapkan_peta_kuantil_41 as terapkan_q41_k3b
from scripts.kerawanan_k3.skor_prospektif_harian import (
    DEFAULT_SUBDIR_ARSIP_PENUH,
    DEFAULT_SUBDIR_ARSIP_SKOR,
    DEFAULT_SUBDIR_KALIBRASI,
    DEFAULT_SUBDIR_MATRIKS,
    DEFAULT_SUBDIR_PARAM_BEKU,
    DEFAULT_SUBDIR_RIWAYAT_H0,
    HASH_B2_BEKU_NPZ,
    HASH_GRID_DARAT_NPZ,
    HASH_KALIBRASI_KUANTIL_JSON,
    HASH_PARAM_BEKU_JSON,
    PULAU_URUTAN,
    TOTAL_SEL_DARAT_WAJIB,
    TOTAL_SEL_VALID_PERMANEN_WAJIB,
    ambil_riwayat_hotspot_nrt_30h,
    boleh_catat_celah_cuaca,
    hitung_hujan_14h_dan_cdd_dari_seri,
    hitung_riwayat_hotspot_7x7_log1p,
    hitung_sha256_berkas,
    jalankan_skor_terbaru,
    jalankan_skoring_satu_tanggal,
    klasifikasi_skor,
    samarkan_kunci_teks,
    terapkan_peta_kuantil_41,
    validasi_tanggal_segel_skoring,
)

REPO_ROOT = Path(__file__).resolve().parent.parent


class _FakeResp:
    def __init__(self, body: bytes):
        self._buf = body

    def read(self) -> bytes:
        return self._buf

    def __enter__(self) -> "_FakeResp":
        return self

    def __exit__(self, *_args: Any) -> None:
        return None


def _bangun_grid_sintetis_11484() -> Dict[str, np.ndarray]:
    """Membangun kisi sintetis tepat 11.484 sel (3.842 / 4.333 / 3.309) di 3 pulau terpisah."""
    specs = [
        (0, 3842, -5.0, 96.0, 70),
        (1, 4333, -4.0, 109.0, 70),
        (2, 3309, -8.0, 130.0, 60),
    ]
    pids, lats, lons = [], [], []
    for pid, n_sel, lat0, lon0, n_col in specs:
        for k in range(n_sel):
            r, c = divmod(k, n_col)
            pids.append(pid)
            lats.append(round(lat0 + r * 0.1, 2))
            lons.append(round(lon0 + c * 0.1, 2))
    return {
        "pulau_id": np.array(pids, dtype=np.int8),
        "lat": np.array(lats, dtype=np.float64),
        "lon": np.array(lons, dtype=np.float64),
    }


def _siapkan_lingkungan_sintetis(tmp_path: Path, run_date: str = "2026-12-31") -> Dict[str, Any]:
    """Membuat artefak beku sintetis + 1 arsip penuh t + 13 riwayat_h0 di tmp_path."""
    grid = _bangun_grid_sintetis_11484()
    pid = grid["pulau_id"]
    lat = grid["lat"]
    lon = grid["lon"]

    # 179 sel permanen NaN (50 Sumatra + 60 Kalimantan + 69 Papua = 179 -> 11.305 valid)
    sel_valid = np.ones(TOTAL_SEL_DARAT_WAJIB, dtype=np.bool_)
    sel_valid[:50] = False
    sel_valid[3842 : 3842 + 60] = False
    sel_valid[8175 : 8175 + 69] = False
    assert int(np.sum(sel_valid)) == TOTAL_SEL_VALID_PERMANEN_WAJIB

    # Grid npz
    mat_dir = tmp_path / DEFAULT_SUBDIR_MATRIKS
    mat_dir.mkdir(parents=True, exist_ok=True)
    grid_p = mat_dir / "grid_sel_darat_v2.npz"
    np.savez_compressed(grid_p, pulau_id=pid, lat=lat, lon=lon, era5_lat=lat, era5_lon=lon)

    # Param & B2 beku
    beku_dir = tmp_path / DEFAULT_SUBDIR_PARAM_BEKU
    beku_dir.mkdir(parents=True, exist_ok=True)
    b2_p = beku_dir / "b2_klimatologi_2019_2025.npz"
    b2_arrays: Dict[str, np.ndarray] = {}
    for p_i, p_name in enumerate(PULAU_URUTAN):
        si = np.nonzero((pid == p_i) & sel_valid)[0].astype(np.int32)
        b2_arrays[f"sel_indices_{p_name}"] = si
        b2_arrays[f"b2_{p_name}"] = np.full((12, si.size), 0.01, dtype=np.float32)
    np.savez_compressed(b2_p, **b2_arrays)

    param_obj = {
        "varian_terpilih_per_pulau": {"sumatra": "V4", "kalimantan": "V2", "papua": "V0"},
        "rujukan_terkunci": {"IZINKAN_EVAL_UJI_SATU_KALI": False},
        "V0_global_3_pulau": {
            "bobot": [0.2, 0.2, 0.2, 0.2, 0.2],
            "p01": [0.0, 0.0, 0.1, 20.0, 0.0],
            "p99": [200.0, 14.0, 0.6, 36.0, 5.0],
            "ambang_kelas": {"sedang_min": 0.40, "tinggi_min": 0.55},
        },
        "per_pulau": {
            "sumatra": {
                "parameter_terpilih": {
                    "varian": "V4",
                    "p01_per_bulan": {str(m): [0.0, 0.0, 0.1, 20.0, 0.0] for m in range(1, 13)},
                    "p99_per_bulan": {str(m): [200.0, 14.0, 0.6, 36.0, 5.0] for m in range(1, 13)},
                    "bobot": [0.15, 0.20, 0.15, 0.15, 0.35],
                    "ambang_kelas": {"sedang_min": 0.35, "tinggi_min": 0.50},
                }
            },
            "kalimantan": {
                "parameter_terpilih": {
                    "varian": "V2",
                    "p01": [0.0, 0.0, 0.1, 20.0, 0.0],
                    "p99": [200.0, 14.0, 0.6, 36.0, 5.0],
                    "bobot": [0.15, 0.20, 0.15, 0.15, 0.35],
                    "ambang_kelas": {"sedang_min": 0.32, "tinggi_min": 0.48},
                }
            },
            "papua": {"parameter_terpilih": {"varian": "V0"}},
        },
    }
    param_p = beku_dir / "parameter_operasional_beku_2019_2025.json"
    param_p.write_text(json.dumps(param_obj), encoding="utf-8")

    # Peta kuantil 41 simpul: hanya Sumatra suhu_maks_c yang menggeser +2 C (untuk uji penerapan selektif)
    # serta precip_sum_mm diberi pergeseran ekstrem +500 mm (membuktikan precip_sum_mm TIDAK diterapkan!).
    probs = np.linspace(0.0, 1.0, 41).tolist()
    ident_h14 = np.linspace(0.0, 300.0, 41).tolist()
    ident_tm = np.linspace(15.0, 40.0, 41).tolist()
    shift_tm = np.linspace(17.0, 42.0, 41).tolist()
    ident_sm = np.linspace(0.05, 0.60, 41).tolist()
    bad_precip = np.linspace(500.0, 800.0, 41).tolist()

    cal_root: Dict[str, Any] = {}
    for p_name in PULAU_URUTAN:
        cal_root[p_name] = {
            "hujan_14h_mm": {"status": "LULUS_DIKALIBRASI", "peta_41_simpul": {"probabilitas": probs, "simpul_sumber": ident_h14, "simpul_acuan": ident_h14}},
            "precip_sum_mm": {"status": "LULUS_DIKALIBRASI", "peta_41_simpul": {"probabilitas": probs, "simpul_sumber": ident_h14, "simpul_acuan": bad_precip}},
            "cdd_hari": {"status": "TIDAK_DIKALIBRASI", "peta_41_simpul": None},
            "suhu_maks_c": {
                "status": "LULUS_DIKALIBRASI",
                "peta_41_simpul": {"probabilitas": probs, "simpul_sumber": ident_tm, "simpul_acuan": shift_tm if p_name == "sumatra" else ident_tm},
            },
            "soil_moisture_0_7cm_m3m3": (
                {"status": "LULUS_DIKALIBRASI", "peta_41_simpul": {"probabilitas": probs, "simpul_sumber": ident_sm, "simpul_acuan": ident_sm}}
                if p_name != "papua"
                else {"status": "TIDAK_DIKALIBRASI", "peta_41_simpul": None}
            ),
        }
    cal_dir = tmp_path / DEFAULT_SUBDIR_KALIBRASI
    cal_dir.mkdir(parents=True, exist_ok=True)
    cal_p = cal_dir / "hasil_kalibrasi_kuantil_ifs_2022_2025.json"
    cal_p.write_text(json.dumps({"peta_kuantil_41_simpul_final": cal_root}), encoding="utf-8")

    exp_hashes = {
        "param_beku_json": hitung_sha256_berkas(param_p),
        "b2_beku_npz": hitung_sha256_berkas(b2_p),
        "kalibrasi_kuantil_json": hitung_sha256_berkas(cal_p),
        "grid_darat_npz": hitung_sha256_berkas(grid_p),
    }

    def _tulis_cuaca_npz(path: Path, steps: List[int], tp_per_step_m: float, mx_k: float, t2_k: float, vsw: float) -> None:
        arrs: Dict[str, np.ndarray] = {"steps_jam": np.array(steps, dtype=np.int16)}
        n_st = len(steps)
        for p_i, p_name in enumerate(PULAU_URUTAN):
            m = pid == p_i
            u_lat = np.unique(np.round(lat[m], 2))[::-1].astype(np.float32)
            u_lon = np.unique(np.round(lon[m], 2)).astype(np.float32)
            ny, nx = u_lat.size, u_lon.size
            arrs[f"lat_{p_name}"] = u_lat
            arrs[f"lon_{p_name}"] = u_lon
            tp_a = np.zeros((n_st, ny, nx), dtype=np.float32)
            for si, st in enumerate(steps):
                tp_a[si] = (st / 24.0) * tp_per_step_m
            arrs[f"{p_name}_tp"] = tp_a
            arrs[f"{p_name}_mx2t3"] = np.full((n_st, ny, nx), mx_k, dtype=np.float32)
            arrs[f"{p_name}_2t"] = np.full((n_st, ny, nx), t2_k, dtype=np.float32)
            arrs[f"{p_name}_vsw_l1"] = np.full((n_st, ny, nx), vsw, dtype=np.float32)
        path.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(path, **arrs)
        meta = {
            "mode_arsip": "riwayat_h0" if len(steps) == 9 else "arsip_penuh",
            "dihitung_sebagai_arsip_penuh": len(steps) > 9,
            "steps_jam": steps,
            "sha256_npz": hitung_sha256_berkas(path),
            "diambil_terlambat": {"status": False},
        }
        meta_p = path.with_name(path.name.replace(".npz", ".meta.json"))
        _tulis_teks_atomik(meta_p, json.dumps(meta))
        # Daftarkan ke manifes sesuai jenis arsip (wajib sejak K3c-patch agar lolos baca berbasis manifes)
        if len(steps) == 9:
            mf = tmp_path / DEFAULT_SUBDIR_RIWAYAT_H0 / "manifest_sha256_riwayat_h0.jsonl"
            catat_manifes_sha256(mf, path, path.name.split("_")[-2], "00z", jenis="riwayat_h0_npz")
            catat_manifes_sha256(mf, meta_p, path.name.split("_")[-2], "00z", jenis="riwayat_h0_meta_json")
        else:
            mf = tmp_path / DEFAULT_SUBDIR_ARSIP_PENUH / "manifest_sha256.jsonl"
            catat_manifes_sha256(mf, path, path.name.split("_")[-2], "00z", jenis="potongan_mentah_npz")
            catat_manifes_sha256(mf, meta_p, path.name.split("_")[-2], "00z", jenis="metadata_json")

    d_t = date.fromisoformat(run_date)
    # Run t (arsip penuh 0..96h): set 2t sangat dingin (223.15 K = -50 C) dan mx2t3 hangat (306.15 K = 33 C)
    # untuk membuktikan skor WAJIB memakai mx2t3, bukan 2t!
    yt, mt, dt_s = run_date.split("-")
    p_t = tmp_path / DEFAULT_SUBDIR_ARSIP_PENUH / yt / mt / f"ifs_0p1_mentah_{yt}{mt}{dt_s}_00z.npz"
    _tulis_cuaca_npz(p_t, list(range(0, 97, 3)), tp_per_step_m=0.002, mx_k=306.15, t2_k=223.15, vsw=0.28)

    # 13 hari sebelumnya dalam mode riwayat_h0 (0..24h, 9 step)
    for off in range(13, 0, -1):
        dp = (d_t - timedelta(days=off)).isoformat()
        py, pm, pd_s = dp.split("-")
        p_h0 = tmp_path / DEFAULT_SUBDIR_RIWAYAT_H0 / py / pm / f"ifs_0p1_riwayat_h0_{py}{pm}{pd_s}_00z.npz"
        _tulis_cuaca_npz(p_h0, list(STEPS_H0_RIWAYAT), tp_per_step_m=0.002, mx_k=303.15, t2_k=299.15, vsw=0.30)

    return {"grid": grid, "exp_hashes": exp_hashes, "param_path": param_p, "run_t_path": p_t}


def _buat_fake_firms_opener(run_date: str, sisip_hari_t_bocor: bool = False):
    """Mock urlopen FIRMS: kembalikan CSV nominal+high, low, duplikat, serta opsi baris bocor hari t."""
    d_t = date.fromisoformat(run_date)

    def _opener(req: Any, timeout: float = 45.0) -> _FakeResp:
        url = req.full_url if hasattr(req, "full_url") else str(req)
        parts = url.rstrip("/").split("/")
        start_s = parts[-1]
        n_days = int(parts[-2])
        d0 = date.fromisoformat(start_s)
        lines = ["latitude,longitude,acq_date,acq_time,satellite,confidence"]
        # Isi 1 deteksi nominal pada hari pertama chunk di Sumatra (lat=-5.0, lon=96.5 -> sel valid)
        # + 1 duplikat identik + 1 low yang wajib dibuang
        lines.append(f"-5.00,96.50,{d0.isoformat()},0530,N20,n")
        lines.append(f"-5.00,96.50,{d0.isoformat()},0530,N20,n")
        lines.append(f"-5.00,96.60,{d0.isoformat()},0540,N20,l")
        if sisip_hari_t_bocor:
            lines.append(f"-4.00,109.50,{d_t.isoformat()},0600,N20,h")
        # Validasi tanggal akhir chunk
        end_d = d0 + timedelta(days=n_days - 1)
        assert end_d < d_t
        return _FakeResp(("\n".join(lines) + "\n").encode("utf-8"))

    return _opener


def test_penyegelan_data_uji_dan_penyamaran_kunci(tmp_path: Path):
    with pytest.raises(ValueError, match="PENYEGELAN DATA UJI"):
        validasi_tanggal_segel_skoring("2026-12-30", mode_sintetis=False)
    assert validasi_tanggal_segel_skoring("2026-12-31", mode_sintetis=False).isoformat() == "2026-12-31"
    assert validasi_tanggal_segel_skoring("2025-08-15", mode_sintetis=True).isoformat() == "2025-08-15"

    # skor-terbaru sebelum 2026-12-31 keluar bersih tanpa mencatat celah palsu
    res = jalankan_skor_terbaru(
        jumlah_hari=3,
        data_dir=tmp_path,
        sekarang_utc=datetime(2026, 12, 28, 12, 0, tzinfo=timezone.utc),
    )
    assert res["status"] == "MENUNGGU_TANGGAL_MULAI_2026_12_31"
    assert not (tmp_path / DEFAULT_SUBDIR_ARSIP_SKOR / "celah_skor.jsonl").exists()

    # Penyamaran kunci FIRMS pada URL dan pesan galat
    raw = "HTTPError https://firms.modaps.eosdis.nasa.gov/api/area/csv/SECRETKEY123/VIIRS_NOAA20_NRT/95,-6,109,6/5/2026-12-01 key=SECRETKEY123"
    masked = samarkan_kunci_teks(raw, "SECRETKEY123")
    assert "SECRETKEY123" not in masked and "***" in masked


def test_ekuivalensi_numerik_dengan_k2b_dan_k3b():
    rng = np.random.default_rng(123)
    hujan = rng.uniform(0.0, 8.0, size=(17, 12)).astype(np.float32)
    hujan[5, 3] = np.nan
    h14_ref, cdd_ref = hitung_hujan_14h_dan_cdd_matriks(hujan, jendela_hari=14, ambang_hujan_mm=1.0)
    h14_new, cdd_new = hitung_hujan_14h_dan_cdd_dari_seri(hujan, jendela_hari=14, ambang_hujan_mm=1.0)
    np.testing.assert_allclose(h14_new, h14_ref[13:17], atol=1e-5, equal_nan=True)
    np.testing.assert_allclose(cdd_new, cdd_ref[13:17], atol=1e-5, equal_nan=True)

    # Ekuivalensi kernel 7x7 log1p
    lat = np.array([-5.0, -5.0, -4.9, -4.5, 0.0], dtype=np.float64)
    lon = np.array([96.0, 96.3, 96.1, 96.0, 110.0], dtype=np.float64)
    hp_mat = np.zeros((31, 5), dtype=np.int16)
    hp_mat[1:30, 0] = 1
    hp_mat[15, 1] = 4
    hp_mat[30, 2] = 99  # hari t -> WAJIB tidak dihitung (ketat < t)
    k_ref = hitung_kernel_spasial_waktu_hotspot(hp_mat, lat, lon, jendela_hari=30, radius_sel=3)[30]
    k_new = hitung_riwayat_hotspot_7x7_log1p(np.sum(hp_mat[:30], axis=0), lat, lon, radius_sel=3)
    np.testing.assert_allclose(k_new, k_ref, atol=1e-6)

    # Ekuivalensi peta kuantil 41 simpul
    probs = np.linspace(0.0, 1.0, 41).tolist()
    peta = {"probabilitas": probs, "simpul_sumber": np.linspace(0.0, 40.0, 41).tolist(), "simpul_acuan": np.linspace(2.0, 44.0, 41).tolist()}
    x = np.array([-5.0, 10.0, 25.0, 50.0, np.nan], dtype=np.float32)
    y_ref, fr_ref = terapkan_q41_k3b(x, peta)
    y_new, n_luar, fr_new = terapkan_peta_kuantil_41(x, peta)
    np.testing.assert_allclose(y_new, y_ref, atol=1e-6, equal_nan=True)
    assert n_luar == 2 and fr_new == fr_ref

    # Klasifikasi batas ambang
    assert klasifikasi_skor(np.array([0.39, 0.40, 0.54, 0.55, np.nan]), 0.40, 0.55) == [
        "rendah", "sedang", "sedang", "tinggi", "tidak_ada_data"
    ]


def test_skoring_penuh_sintetis_mx2t3_hash_gagal_append_only_hitung_ulang_dan_celah(tmp_path: Path):
    env = _siapkan_lingkungan_sintetis(tmp_path, run_date="2026-12-31")
    opener = _buat_fake_firms_opener("2026-12-31")

    # 1. Verifikasi hash gagal -> langsung berhenti tanpa menulis skor
    bad_hashes = dict(env["exp_hashes"])
    bad_hashes["param_beku_json"] = "0" * 64
    with pytest.raises(RuntimeError, match="PELANGGARAN INTEGRITAS SHA-256"):
        jalankan_skoring_satu_tanggal(
            run_date="2026-12-31",
            data_dir=tmp_path,
            expected_hashes=bad_hashes,
            firms_api_key="DUMMY_TEST_KEY",
            firms_opener=opener,
        )
    assert not (tmp_path / DEFAULT_SUBDIR_ARSIP_SKOR / "2026").exists()

    # 2. Run normal t=2026-12-31 (seluruh 13 hari riwayat_h0 + 1 arsip penuh + mock FIRMS)
    res1 = jalankan_skoring_satu_tanggal(
        run_date="2026-12-31",
        data_dir=tmp_path,
        expected_hashes=env["exp_hashes"],
        firms_api_key="DUMMY_TEST_KEY",
        firms_opener=opener,
    )
    assert res1["status"] == "BERHASIL"
    out_gz = Path(res1["skor_path"])
    assert out_gz.exists()
    orig_bytes = out_gz.read_bytes()

    with gzip.open(out_gz, "rt", encoding="utf-8") as gz:
        payload = json.load(gz)
    meta = payload["metadata"]
    assert meta["metrik_evaluasi_dihitung"] is False
    assert meta["sumber_suhu_maks"] == "mx2t3_24_jam_penuh"
    assert meta["dihitung_ulang"] is False
    assert meta["jendela_hotspot_nrt"]["mulai"] == "2026-12-01"
    assert meta["jendela_hotspot_nrt"]["akhir"] == "2026-12-30"
    assert meta["jendela_hotspot_nrt"]["duplikat_bbox_dibuang"] == 42  # 3 pulau x 6 chunk: 6 unik + 6 low unik, 42 duplikat lintas-bbox
    assert meta["jendela_hotspot_nrt"]["dibuang_confidence_low"] == 6
    assert meta["jendela_hotspot_nrt"]["lolos_nominal_high"] == 6
    assert len(payload["grid_sel"]["pulau"]) == TOTAL_SEL_DARAT_WAJIB
    assert payload["grid_sel"]["total_tidak_ada_data_permanen"] == 179
    # Cek 179 sel permanen ditandai tidak_ada_data & mx2t3 (33 C + 2 C kalibrasi Sumatra = 35 C) dipakai, BUKAN 2t (-50 C)
    h0 = payload["hasil_per_horizon"]["0"]
    assert h0["kelas_terpilih"][0] == "tidak_ada_data"
    assert h0["skor_terpilih"][0] is None
    # Sumatra indeks 60 (valid, jauh dari hotspot) -> suhu dikalibrasi 35 C (norm=(35-20)/16=0.9375)
    # -> skor jauh di atas bila 2t=-50 C (norm=0.0)
    assert h0["skor_terpilih"][60] > 0.30
    assert h0["skor_v0"][60] > 0.30
    # Pastikan precip_sum_mm (bad_precip 500..800) TIDAK diterapkan ke hujan_14h_mm
    assert "precip_sum_mm" not in meta["kalibrasi_diterapkan"]["sumatra"]
    assert meta["kalibrasi_diterapkan"]["papua"]["soil_moisture_0_7cm_m3m3"]["status"] == "TIDAK_DIKALIBRASI"
    # Sumber 13 hari seluruhnya tercatat riwayat_h0
    assert all(x["sumber"] == "riwayat_h0" for x in meta["riwayat_cuaca_13h_sumber"])

    # 3. Idempoten append-only: panggil ulang tanpa --hitung-ulang tidak menimpa & tidak menduplikasi manifes
    manifes_p = tmp_path / DEFAULT_SUBDIR_ARSIP_SKOR / "manifest_sha256_skor.jsonl"
    n_lines_1 = len(manifes_p.read_text(encoding="utf-8").splitlines())
    res2 = jalankan_skoring_satu_tanggal(
        run_date="2026-12-31",
        data_dir=tmp_path,
        expected_hashes=env["exp_hashes"],
        firms_api_key="DUMMY_TEST_KEY",
        firms_opener=opener,
    )
    assert res2["status"] == "SUDAH_ADA_TERVERIFIKASI"
    assert out_gz.read_bytes() == orig_bytes
    assert len(manifes_p.read_text(encoding="utf-8").splitlines()) == n_lines_1

    # 4. --hitung-ulang menulis ke folder terpisah `dihitung_ulang/` tanpa menimpa berkas asli
    res_ulang = jalankan_skoring_satu_tanggal(
        run_date="2026-12-31",
        data_dir=tmp_path,
        hitung_ulang=True,
        alasan_hitung_ulang="uji_non_overwrite",
        expected_hashes=env["exp_hashes"],
        firms_api_key="DUMMY_TEST_KEY",
        firms_opener=opener,
    )
    assert res_ulang["status"] == "BERHASIL_DIHITUNG_ULANG"
    assert "dihitung_ulang" in res_ulang["skor_path"]
    assert out_gz.read_bytes() == orig_bytes
    assert res_ulang["skor_path"] != res1["skor_path"]

    # 5. Celah tercatat bila cuaca hilang SETELAH pemicu terakhir 22:10 WIB (2027-01-05 tanpa arsip pada 2027-01-06)
    res_gap_w = jalankan_skoring_satu_tanggal(
        run_date="2027-01-05",
        data_dir=tmp_path,
        expected_hashes=env["exp_hashes"],
        firms_api_key="DUMMY_TEST_KEY",
        firms_opener=opener,
        sekarang_utc=datetime(2027, 1, 6, 1, 0, tzinfo=timezone.utc),
    )
    assert res_gap_w["status"] == "GAGAL_DICATAT_SEBAGAI_CELAH"
    assert res_gap_w["celah"]["kode_alasan"] == "CUACA_RUN_T_TIDAK_TERSEDIA"

    celah_p = tmp_path / DEFAULT_SUBDIR_ARSIP_SKOR / "celah_skor.jsonl"
    assert celah_p.exists()
    celah_rows = [json.loads(x) for x in celah_p.read_text(encoding="utf-8").splitlines()]
    assert len(celah_rows) == 1 and celah_rows[0]["status"] == "CELAH_SKOR_TANPA_BACKFILL"

    # Celah bila 1 hari riwayat cuaca hilang (hapus riwayat_h0 2026-12-20 pada run t=2026-12-31 --hitung-ulang setelah 22:10 WIB)
    (tmp_path / DEFAULT_SUBDIR_RIWAYAT_H0 / "2026" / "12" / "ifs_0p1_riwayat_h0_20261220_00z.npz").unlink()
    res_gap_13 = jalankan_skoring_satu_tanggal(
        run_date="2026-12-31",
        data_dir=tmp_path,
        hitung_ulang=True,
        expected_hashes=env["exp_hashes"],
        firms_api_key="DUMMY_TEST_KEY",
        firms_opener=opener,
        sekarang_utc=datetime(2026, 12, 31, 15, 15, tzinfo=timezone.utc),  # 22:15 WIB
    )
    assert res_gap_13["status"] == "GAGAL_DICATAT_SEBAGAI_CELAH"
    assert res_gap_13["celah"]["kode_alasan"] == "RIWAYAT_CUACA_13H_TIDAK_LENGKAP"
    assert "2026-12-20" in res_gap_13["celah"]["rincian"]["hari_hilang"]

    # Berkas asli 2026-12-31 tetap utuh pasca-celah
    assert out_gz.read_bytes() == orig_bytes

    # 6. Anti-timpa bila berkas skor lama rusak (SHA-256 tidak cocok -> RuntimeError, bukan overwrite)
    out_gz.write_bytes(b"korup-sengaja")
    with pytest.raises(RuntimeError, match="PELANGGARAN INTEGRITAS berkas skor lama"):
        jalankan_skoring_satu_tanggal(
            run_date="2026-12-31",
            data_dir=tmp_path,
            expected_hashes=env["exp_hashes"],
            firms_api_key="DUMMY_TEST_KEY",
            firms_opener=opener,
        )
    assert out_gz.read_bytes() == b"korup-sengaja"


def test_mode_riwayat_h0_25_pesan_dan_skip_arsip_penuh(tmp_path: Path):
    # Pastikan tepat 25 pesan optimal untuk h=0 (0..24h)
    total_msgs = sum(len(_param_diperlukan_riwayat_h0(s)) for s in STEPS_H0_RIWAYAT)
    assert total_msgs == 25
    assert _param_diperlukan_riwayat_h0(0) == ("vsw_l1", "2t")
    assert _param_diperlukan_riwayat_h0(24) == ("mx2t3", "tp")

    # turunkan_harian_dari_potongan_ifs(..., horizons=(0,)) bekerja untuk 9 step 0..24h
    shape = (len(STEPS_H0_RIWAYAT), 2, 2)
    tp = np.zeros(shape, dtype=np.float32)
    tp[-1] = 0.015  # 15 mm
    d_param = {
        "tp": tp,
        "mx2t3": np.full(shape, 305.15, dtype=np.float32),
        "2t": np.full(shape, 300.15, dtype=np.float32),
        "vsw_l1": np.full(shape, 0.35, dtype=np.float32),
    }
    out = turunkan_harian_dari_potongan_ifs(d_param, STEPS_H0_RIWAYAT, horizons=(0,))
    assert list(out.keys()) == [0]
    assert math.isclose(float(out[0]["precip_mm"][0, 0]), 15.0, abs_tol=1e-4)
    assert out[0]["mx2t3_cakupan_penuh_24j"] is True

    # Bila arsip penuh sudah ada & cocok SHA-256 -> riwayat_h0 otomatis dilewati tanpa unduh
    full_dir = tmp_path / DEFAULT_SUBDIR_ARSIP_PENUH / "2026" / "12"
    full_dir.mkdir(parents=True, exist_ok=True)
    f_npz = full_dir / "ifs_0p1_mentah_20261227_00z.npz"
    f_npz.write_bytes(b"arsip-penuh-dummy")
    f_meta = full_dir / "ifs_0p1_mentah_20261227_00z.meta.json"
    f_meta.write_text(json.dumps({"sha256_npz": hitung_sha256_berkas(f_npz)}), encoding="utf-8")
    res = unduh_riwayat_h0_run_00z("2026-12-27", data_dir=tmp_path)
    assert res["status"] == "SUDAH_ADA_ARSIP_PENUH"


def test_firms_cache_tanpa_api_key_mencatat_celah_dan_kunci_terjaga(tmp_path: Path):
    grid = _bangun_grid_sintetis_11484()
    res = ambil_riwayat_hotspot_nrt_30h("2026-12-31", tmp_path, grid, api_key="")
    assert res["ok"] is False
    assert res["kode_alasan"] == "FIRMS_MAP_KEY_TIDAK_TERSEDIA"

    # CSV kosong (header saja, 0 titik api — lazim di musim basah) wajib dianggap VALID (bukan celah)
    def _empty_opener(_req: Any, timeout: float = 45.0) -> _FakeResp:
        return _FakeResp(b"latitude,longitude,acq_date,acq_time,satellite,confidence\n")

    res_empty = ambil_riwayat_hotspot_nrt_30h(
        "2026-12-31", tmp_path / "empty_ok", grid, api_key="DUMMY", opener=_empty_opener, jeda_min_detik=0.0
    )
    assert res_empty["ok"] is True
    assert res_empty["ringkasan_hotspot"]["lolos_nominal_high"] == 0
    assert res_empty["ringkasan_hotspot"]["jumlah_sel_dengan_riwayat_positif_7x7"] == 0

    # Baris bocor acq_date == run_date di cache wajib memicu RuntimeError anti-kebocoran
    leak_csv = tmp_path / "empty_ok" / "kerawanan" / "cache_firms_nrt_prospektif" / "sumatra" / "noaa20_nrt_sumatra_2026-12-30.csv"
    leak_meta = leak_csv.with_name(leak_csv.name.replace(".csv", ".meta.json"))
    leak_csv.write_text("latitude,longitude,acq_date,acq_time,satellite,confidence\n-5.0,96.5,2026-12-31,0100,N20,h\n", encoding="utf-8")
    leak_meta.write_text(json.dumps({"sha256_csv": hitung_sha256_berkas(leak_csv)}), encoding="utf-8")
    with pytest.raises(RuntimeError, match="PELANGGARAN ANTI-KEBOCORAN FIRMS"):
        ambil_riwayat_hotspot_nrt_30h(
            "2026-12-31", tmp_path / "empty_ok", grid, api_key="DUMMY", opener=_empty_opener, jeda_min_detik=0.0
        )


def test_celah_palsu_menunggu_arsip_baca_parsial_manifes_dan_flock(tmp_path: Path):
    env = _siapkan_lingkungan_sintetis(tmp_path, run_date="2026-12-31")
    opener = _buat_fake_firms_opener("2026-12-31")

    # 1. Batas waktu celah palsu: sebelum 22:10 WIB (15:10 UTC) = False, tepat/sesudah 22:10 WIB = True
    assert boleh_catat_celah_cuaca("2026-12-31", datetime(2026, 12, 31, 11, 10, tzinfo=timezone.utc)) is False  # 18:10 WIB
    assert boleh_catat_celah_cuaca("2026-12-31", datetime(2026, 12, 31, 15, 9, 59, tzinfo=timezone.utc)) is False  # 22:09:59 WIB
    assert boleh_catat_celah_cuaca("2026-12-31", datetime(2026, 12, 31, 15, 10, 0, tzinfo=timezone.utc)) is True  # 22:10:00 WIB
    assert boleh_catat_celah_cuaca("2026-12-31", datetime(2027, 1, 2, 1, 0, tzinfo=timezone.utc)) is True

    # Arsip run t=2027-01-05 belum ada pada pukul 18:10 WIB -> MENUNGGU_ARSIP tanpa menulis celah_skor.jsonl
    res_wait = jalankan_skoring_satu_tanggal(
        run_date="2027-01-05",
        data_dir=tmp_path,
        expected_hashes=env["exp_hashes"],
        firms_api_key="DUMMY_TEST_KEY",
        firms_opener=opener,
        sekarang_utc=datetime(2027, 1, 5, 11, 10, tzinfo=timezone.utc),
    )
    assert res_wait["status"] == "MENUNGGU_ARSIP"
    assert res_wait["kode_alasan"] == "CUACA_RUN_T_TIDAK_TERSEDIA"
    assert not (tmp_path / DEFAULT_SUBDIR_ARSIP_SKOR / "celah_skor.jsonl").exists()

    # Pada 22:12 WIB (setelah pemicu terakhir 22:10 WIB) -> baru dicatat di celah_skor.jsonl
    res_gap = jalankan_skoring_satu_tanggal(
        run_date="2027-01-05",
        data_dir=tmp_path,
        expected_hashes=env["exp_hashes"],
        firms_api_key="DUMMY_TEST_KEY",
        firms_opener=opener,
        sekarang_utc=datetime(2027, 1, 5, 15, 12, tzinfo=timezone.utc),
    )
    assert res_gap["status"] == "GAGAL_DICATAT_SEBAGAI_CELAH"
    assert (tmp_path / DEFAULT_SUBDIR_ARSIP_SKOR / "celah_skor.jsonl").exists()

    # 2. Baca parsial: berkas .npz + .meta.json ADA di disk tapi BELUM tercantum di manifest_sha256.jsonl
    mf_full = tmp_path / DEFAULT_SUBDIR_ARSIP_PENUH / "manifest_sha256.jsonl"
    mf_backup = mf_full.read_text(encoding="utf-8")
    mf_full.write_text("", encoding="utf-8")  # kosongkan manifes seolah arsip belum selesai append manifes
    res_unlisted_wait = jalankan_skoring_satu_tanggal(
        run_date="2026-12-31",
        data_dir=tmp_path,
        expected_hashes=env["exp_hashes"],
        firms_api_key="DUMMY_TEST_KEY",
        firms_opener=opener,
        sekarang_utc=datetime(2026, 12, 31, 11, 10, tzinfo=timezone.utc),
    )
    assert res_unlisted_wait["status"] == "MENUNGGU_ARSIP"
    assert res_unlisted_wait["kode_alasan"] == "CUACA_RUN_T_BELUM_DI_MANIFES"

    # Kembalikan manifes lalu rusak 1 byte berkas run t -> wajib ditolak seketika (tidak menunggu)
    mf_full.write_text(mf_backup, encoding="utf-8")
    Path(env["run_t_path"]).write_bytes(b"rusak-baca-parsial")
    res_corrupt = jalankan_skoring_satu_tanggal(
        run_date="2026-12-31",
        data_dir=tmp_path,
        expected_hashes=env["exp_hashes"],
        firms_api_key="DUMMY_TEST_KEY",
        firms_opener=opener,
        sekarang_utc=datetime(2026, 12, 31, 11, 10, tzinfo=timezone.utc),
    )
    assert res_corrupt["status"] == "GAGAL_DICATAT_SEBAGAI_CELAH"
    assert res_corrupt["celah"]["kode_alasan"] == "CUACA_RUN_T_TIDAK_VALID"

    # 3. Tulis atomik _tulis_npz_atomik tidak meninggalkan berkas sementara .tmp
    at_dir = tmp_path / "uji_atomik"
    target_npz = at_dir / "contoh.npz"
    _tulis_npz_atomik(target_npz, {"a": np.arange(5, dtype=np.int32)})
    assert target_npz.exists()
    assert not any(p.name.endswith(".tmp") or p.name.endswith(".tmp.npz") for p in at_dir.iterdir())

    # 4. Koordinasi flock bersama (.kerawanan_arsip_skor.lock) + anggaran TimeoutStartSec (K3d-ARSIP)
    svc_arsip = (REPO_ROOT / "scripts/kerawanan_k3/systemd/upwind-kerawanan-arsip.service").read_text(encoding="utf-8")
    svc_skor = (REPO_ROOT / "scripts/kerawanan_k3/systemd/upwind-kerawanan-skor.service").read_text(encoding="utf-8")
    lock_path = "/home/tarica/upwind_data/kerawanan/.kerawanan_arsip_skor.lock"
    assert "/usr/bin/flock -w 1200" in svc_arsip and lock_path in svc_arsip
    assert "TimeoutStartSec=10800" in svc_arsip
    assert "--max-workers 4" in svc_arsip and "--budget-detik 9000" in svc_arsip
    assert "upwind-heavy -w 4" in svc_arsip
    assert "/usr/bin/flock" not in svc_skor  # diakuisisi di dalam skor_prospektif_harian.py (fcntl.flock)
    assert "--lock-wait-detik 7200" in svc_skor
    assert "TimeoutStartSec=9000" in svc_skor
    assert "After=network-online.target upwind-kerawanan-arsip.service" in svc_skor


def test_k3d_skor_flock_sibuk_menunggu_sebelum_2210_dan_celah_sesudah_2210(tmp_path: Path):
    import fcntl
    from scripts.kerawanan_k3.skor_prospektif_harian import (
        NAMA_BERKAS_KUNCI_FLOCK,
        jalankan_skor_terbaru,
        main as skor_main,
    )

    lock_p = tmp_path / "kerawanan" / NAMA_BERKAS_KUNCI_FLOCK
    lock_p.parent.mkdir(parents=True, exist_ok=True)
    holder = lock_p.open("a+", encoding="utf-8")
    fcntl.flock(holder.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    try:
        # 18:10 WIB (11:10 UTC) sebelum pemicu terakhir 22:10 WIB -> status MENUNGGU, TANPA celah!
        res_wait = jalankan_skoring_satu_tanggal(
            run_date="2027-01-05",
            data_dir=tmp_path,
            lock_wait_detik=0.05,
            lock_path=lock_p,
            sekarang_utc=datetime(2027, 1, 5, 11, 10, tzinfo=timezone.utc),
        )
        assert res_wait["status"] == "MENUNGGU"
        assert res_wait["kode_alasan"] == "KUNCI_FLOCK_SIBUK"
        assert not (tmp_path / DEFAULT_SUBDIR_ARSIP_SKOR / "celah_skor.jsonl").exists()

        # skor-terbaru saat flock sibuk sebelum 22:10 WIB -> MENUNGGU, TANPA celah
        res_batch = jalankan_skor_terbaru(
            jumlah_hari=3,
            data_dir=tmp_path,
            lock_wait_detik=0.05,
            lock_path=lock_p,
            sekarang_utc=datetime(2027, 1, 5, 11, 10, tzinfo=timezone.utc),
        )
        assert res_batch["status"] == "MENUNGGU"
        assert res_batch["kode_alasan"] == "KUNCI_FLOCK_SIBUK"
        assert not (tmp_path / DEFAULT_SUBDIR_ARSIP_SKOR / "celah_skor.jsonl").exists()

        # 22:15 WIB (15:15 UTC) sesudah pemicu terakhir 22:10 WIB -> baru dicatat di celah_skor.jsonl
        res_gap = jalankan_skoring_satu_tanggal(
            run_date="2027-01-05",
            data_dir=tmp_path,
            lock_wait_detik=0.05,
            lock_path=lock_p,
            sekarang_utc=datetime(2027, 1, 5, 15, 15, tzinfo=timezone.utc),
        )
        assert res_gap["status"] == "GAGAL_DICATAT_SEBAGAI_CELAH"
        assert res_gap["celah"]["kode_alasan"] == "KUNCI_FLOCK_TIMEOUT"
        assert (tmp_path / DEFAULT_SUBDIR_ARSIP_SKOR / "celah_skor.jsonl").exists()
    finally:
        fcntl.flock(holder.fileno(), fcntl.LOCK_UN)
        holder.close()

    # Pastikan CLI main() mengembalikan exit code 0 untuk status MENUNGGU
    holder2 = lock_p.open("a+", encoding="utf-8")
    fcntl.flock(holder2.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    try:
        rc = skor_main(["skor", "--run-date", "2099-01-05", "--data-dir", str(tmp_path), "--lock-wait-detik", "0.02", "--lock-path", str(lock_p)])
        assert rc == 0
    finally:
        fcntl.flock(holder2.fileno(), fcntl.LOCK_UN)
        holder2.close()


def test_a_sec_007_dan_catatan_kode_terpisah_konsisten():
    """
    Memastikan SEKUNDER telah dibekukan (2.0.0, TERKUNCI via 'sekunder dibekukan'),
    hash/versi skrip terpisah di docs/CATATAN_KODE_KERAWANAN_PROSPEKTIF.md, dan isi substantif utuh.
    """
    s_cfg_p = REPO_ROOT / "config" / "kerawanan_protokol_v2_sekunder.json"
    s_md_p = REPO_ROOT / "docs" / "protokol_kerawanan_v2_sekunder.md"
    catatan_p = REPO_ROOT / "docs" / "CATATAN_KODE_KERAWANAN_PROSPEKTIF.md"
    assert catatan_p.exists()

    s_cfg = json.loads(s_cfg_p.read_text(encoding="utf-8"))
    assert s_cfg["status_protokol"] == "TERKUNCI"
    assert s_cfg["config_version"] == "2.0.0"
    assert s_cfg["persetujuan_pengguna"] == "sekunder dibekukan"
    assert hashlib.sha256(s_cfg_p.read_bytes()).hexdigest() == "2cdbd7038e46d4c57eff2dc419ae9b2f6c304ffea8ade9f97c68a9d07e0701ec"
    assert hashlib.sha256(s_md_p.read_bytes()).hexdigest() == "1adac31bd9b6d3544ec9f9fa5e2a5bd241ee94247371a2f3cd19233e90d84c4c"

    u27 = s_cfg["uji_prospektif_2027_rencana"]
    assert u27["aturan_evaluasi_sementara_nrt"]["label_wajib"] == "SEMENTARA_NRT_BUKAN_FINAL"
    assert u27["aturan_evaluasi_final_sp"]["batas_waktu_tunggu_sp"] == "2028-06-30"
    assert u27["aturan_pembekuan_selama_2027"]["varian_dikunci_2027"] == {"sumatra": "V4", "kalimantan": "V2", "papua": "V0"}

    impl = u27["implementasi_k3c"]
    assert impl["rujukan_catatan_kode"] == "docs/CATATAN_KODE_KERAWANAN_PROSPEKTIF.md"
    assert "sha256_skrip_skoring" not in impl
    assert "sha256_skrip_arsip" not in impl
    assert "versi_skrip_skoring" not in impl
    assert impl["catchup_riwayat_h0_nyata"]["gagal_atau_celah"] == 0

    cat_txt = catatan_p.read_text(encoding="utf-8")
    for rel in (
        "scripts/kerawanan_k3/arsip_ifs_prospektif.py",
        "scripts/kerawanan_k3/skor_prospektif_harian.py",
        "scripts/kerawanan_k3/systemd/upwind-kerawanan-arsip.service",
        "scripts/kerawanan_k3/systemd/upwind-kerawanan-skor.service",
        "scripts/kerawanan_k3/systemd/upwind-kerawanan-skor.timer",
    ):
        sha_aktual = hashlib.sha256((REPO_ROOT / rel).read_bytes()).hexdigest()
        assert sha_aktual in cat_txt, f"SHA-256 aktif {rel} ({sha_aktual}) belum tercatat di CATATAN_KODE!"
