# -*- coding: utf-8 -*-
"""
Skoring Prospektif Harian Indeks Kerawanan Api v2 (Tahap K3c).

Prinsip & pengaman keras:
1. HANYA stdlib Python + NumPy (nol dependensi scipy/matplotlib/requests/python-dotenv)
   sehingga dapat berjalan langsung di venv minimal deploy terpin `/home/tarica/upwind_kerawanan/.venv`.
2. Kunci FIRMS HANYA dibaca dari variabel lingkungan `FIRMS_MAP_KEY` (disuplai oleh
   systemd `EnvironmentFile=/home/tarica/.config/upwind/firms.env`); skrip ini TIDAK
   pernah membuka/membaca/mencetak berkas `.env` maupun mencetak nilai kunci.
3. PENYEGELAN DATA UJI: eksekusi skoring nyata DITOLAK keras untuk `run_date < 2026-12-31`
   (jendela riwayat titik api `[t-30, t-1]` mulai `2026-12-01`). Skoring prospektif
   TIDAK menghitung metrik evaluasi apa pun terhadap titik api target `y(t)`.
4. INTEGRITAS SHA-256: pada awal setiap proses, wajib memverifikasi SHA-256 parameter beku
   (`b5892fb4...`), B2 klimatologi beku (`f630d7c1...`), peta kuantil 41 simpul (`74fcc0c6...`),
   dan tabel grid darat (`3c4fdcc3...`); langsung berhenti dengan galat jelas bila berbeda.
5. Operasional WAJIB memakai `mx2t3` (cakupan 24/24 jam penuh; BUKAN `2t` 3-jaman) sesuai A-SEC-005.
6. Peta kuantil 41 simpul diterapkan HANYA pada pasangan `(pulau, fitur)` berstatus
   `LULUS_DIKALIBRASI` di tingkat fitur indeks (dilarang mengkalibrasi ganda `precip_sum_mm`).
7. Keluaran append-only di `UPWIND_DATA_DIR/kerawanan/arsip_skor_prospektif/YYYY/MM/`
   + `manifest_sha256_skor.jsonl`. Hitung ulang (`--hitung-ulang`) TIDAK pernah menimpa:
   ditulis ke `arsip_skor_prospektif/dihitung_ulang/YYYY/MM/` dengan penanda `dihitung_ulang=True`.
8. Hari tanpa arsip cuaca lengkap atau tanpa data FIRMS NRT `[t-30, t-1]` dicatat di
   `celah_skor.jsonl` (append-only, TANPA mengisi dari sumber/model lain).
"""

from __future__ import annotations

import argparse
import csv
import fcntl
import gzip
import hashlib
import io
import json
import math
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections import deque
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np

VERSI_SKRIP = "1.2.0"
SCHEMA_VERSION_SKOR = "kerawanan_v2_skor_prospektif_v1"
REPO_ROOT = Path(__file__).resolve().parent.parent.parent

# Penyegelan data uji: skoring nyata hanya boleh untuk t >= 2026-12-31 ([t-30, t-1] mulai 2026-12-01)
TANGGAL_MIN_SKORING_NYATA = "2026-12-31"
DEFAULT_RUN_CYCLE = "00z"
JAM_RILIS_00Z_UTC_MENIT = 9 * 60 + 45
TZ_WIB = timezone(timedelta(hours=7))
PEMICU_TERAKHIR_HARIAN_WIB_JAM = 22
PEMICU_TERAKHIR_HARIAN_WIB_MENIT = 10
DEFAULT_LOCK_WAIT_DETIK = 7200.0  # 2 jam (menutupi anggaran arsip 2j30m dari pemicu 17:20/21:20 WIB)
NAMA_BERKAS_KUNCI_FLOCK = ".kerawanan_arsip_skor.lock"

# Hash SHA-256 artefak beku (wajib diverifikasi di awal setiap proses)
HASH_PARAM_BEKU_JSON = "b5892fb43e4aa52ce8a347b20156227df22ccb91241b0318a84be5dc25ef079e"
HASH_B2_BEKU_NPZ = "f630d7c1ec69959aa3fea04054325651bcae3f3e7f7a826135a0cf6d9c263a51"
HASH_KALIBRASI_KUANTIL_JSON = "74fcc0c67420d57efe36dc80b3cbee8a0468c2f087670e3a08a1b6a26b644e25"
HASH_GRID_DARAT_NPZ = "3c4fdcc3d044e8db70b9d83f50581f742cf698162a849fd3cbd939ed0913865e"

PULAU_URUTAN: Tuple[str, ...] = ("sumatra", "kalimantan", "papua")
PULAU_ID_KE_NAMA: Dict[int, str] = {0: "sumatra", 1: "kalimantan", 2: "papua"}
TOTAL_SEL_DARAT_WAJIB = 11484
TOTAL_SEL_VALID_PERMANEN_WAJIB = 11305
VARIAN_TERPILIH_WAJIB: Dict[str, str] = {"sumatra": "V4", "kalimantan": "V2", "papua": "V0"}
KOMPONEN_DIBALIK: Tuple[bool, ...] = (True, False, True, False, False)
FITUR_INDEKS_KALIBRASI_BOLEH: Tuple[str, ...] = (
    "hujan_14h_mm",
    "cdd_hari",
    "soil_moisture_0_7cm_m3m3",
    "suhu_maks_c",
)

# Bbox unduh FIRMS sesuai PRIMER v2.0.0 TERKUNCI ([W, S, E, N])
BBOX_FIRMS_3_PULAU: Dict[str, Tuple[float, float, float, float]] = {
    "sumatra": (95.0, -6.0, 109.2, 6.0),
    "kalimantan": (108.6, -4.9, 119.1, 4.4),
    "papua": (129.7, -9.2, 141.0, 1.1),
}
FIRMS_API_BASE = "https://firms.modaps.eosdis.nasa.gov/api/area/csv"
FIRMS_SUMBER_NRT = "VIIRS_NOAA20_NRT"
FIRMS_MAKS_TX_PER_10_MENIT = 900  # ketat <= 1.000/10 mnt (jauh di bawah batas resmi 5.000/10 mnt)
FIRMS_JEDA_MIN_DETIK = 0.75

CONFIDENCE_NORMALIZE = {
    "l": "low",
    "low": "low",
    "n": "nominal",
    "nominal": "nominal",
    "h": "high",
    "high": "high",
}
CONFIDENCE_LOLOS_RESMI = frozenset({"nominal", "high"})
RES_010 = Decimal("0.10")
HALF_010 = Decimal("0.05")
AMBANG_SEL_AIR_SM = 0.005
AMBANG_HUJAN_MM = 1.0

DEFAULT_SUBDIR_ARSIP_PENUH = Path("kerawanan") / "arsip_ifs_prospektif"
DEFAULT_SUBDIR_RIWAYAT_H0 = Path("kerawanan") / "arsip_ifs_riwayat_h0"
DEFAULT_SUBDIR_CACHE_FIRMS = Path("kerawanan") / "cache_firms_nrt_prospektif"
DEFAULT_SUBDIR_ARSIP_SKOR = Path("kerawanan") / "arsip_skor_prospektif"
DEFAULT_SUBDIR_PARAM_BEKU = Path("kerawanan") / "k3b_parameter_beku"
DEFAULT_SUBDIR_KALIBRASI = Path("kerawanan") / "k3b_kalibrasi_ifs"
DEFAULT_SUBDIR_MATRIKS = Path("kerawanan") / "k2a_matriks"

USER_AGENT = "Upwind-K3c-SkorProspektif/1.0 (non-commercial research)"


def get_data_dir() -> Path:
    """Mengembalikan direktori data Upwind dari env tanpa membaca berkas .env."""
    for env_key in ("UPWIND_DATA_DIR", "UPWIND_DATA_ROOT", "DATA_ROOT"):
        val = os.environ.get(env_key, "").strip()
        if val:
            return Path(val)
    return Path.home() / "upwind_data"


def get_firms_map_key_env_only() -> str:
    """Membaca `FIRMS_MAP_KEY` HANYA dari variabel lingkungan proses (tidak pernah membuka berkas)."""
    return os.environ.get("FIRMS_MAP_KEY", "").strip()


def samarkan_kunci_teks(teks: str, kunci: str) -> str:
    """Menyamarkan nilai kunci FIRMS dan segmen `/csv/<key>/` dari log/pesan galat."""
    out = str(teks)
    if kunci:
        out = out.replace(kunci, "***")
    out = re.sub(r"(/api/area/csv/)[^/\s]+(/)", r"\1***\2", out)
    return out


def hitung_sha256_berkas(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def ambil_commit_deploy(repo_root: Path = REPO_ROOT) -> str:
    try:
        proc = subprocess.run(
            ["git", "-C", str(repo_root), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            timeout=5,
            check=True,
        )
        sha = proc.stdout.strip()
        if sha:
            return sha
    except Exception:
        pass
    return "tidak_diketahui"


def validasi_tanggal_segel_skoring(run_date: str, mode_sintetis: bool = False) -> date:
    """Menegakkan penyegelan data uji: skoring nyata wajib `run_date >= 2026-12-31`."""
    try:
        d = date.fromisoformat(str(run_date))
    except ValueError as exc:
        raise ValueError(f"Format run_date tidak valid (harapkan YYYY-MM-DD): {run_date}") from exc
    if not mode_sintetis and d.isoformat() < TANGGAL_MIN_SKORING_NYATA:
        raise ValueError(
            f"PENYEGELAN DATA UJI: skoring prospektif nyata hanya diizinkan untuk tanggal "
            f">= {TANGGAL_MIN_SKORING_NYATA} (diterima: {d.isoformat()}). Untuk tanggal lebih awal "
            "gunakan data sintetis pada pengujian unit."
        )
    return d


def verifikasi_integritas_masukan_beku(
    data_dir: Path,
    expected_hashes: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """
    Memverifikasi SHA-256 keempat artefak beku di awal setiap proses skoring.
    Langsung melempar RuntimeError bila ada berkas yang hilang atau berubah 1 byte pun.
    """
    exp = {
        "param_beku_json": HASH_PARAM_BEKU_JSON,
        "b2_beku_npz": HASH_B2_BEKU_NPZ,
        "kalibrasi_kuantil_json": HASH_KALIBRASI_KUANTIL_JSON,
        "grid_darat_npz": HASH_GRID_DARAT_NPZ,
    }
    if expected_hashes:
        exp.update(expected_hashes)

    paths = {
        "param_beku_json": data_dir / DEFAULT_SUBDIR_PARAM_BEKU / "parameter_operasional_beku_2019_2025.json",
        "b2_beku_npz": data_dir / DEFAULT_SUBDIR_PARAM_BEKU / "b2_klimatologi_2019_2025.npz",
        "kalibrasi_kuantil_json": data_dir / DEFAULT_SUBDIR_KALIBRASI / "hasil_kalibrasi_kuantil_ifs_2022_2025.json",
        "grid_darat_npz": data_dir / DEFAULT_SUBDIR_MATRIKS / "grid_sel_darat_v2.npz",
    }

    aktual: Dict[str, str] = {}
    for nama, fp in paths.items():
        if not fp.exists():
            raise RuntimeError(f"PELANGGARAN INTEGRITAS: berkas beku hilang ({nama}): {fp}")
        sha = hitung_sha256_berkas(fp)
        if sha != exp[nama]:
            raise RuntimeError(
                f"PELANGGARAN INTEGRITAS SHA-256 ({nama}): diharapkan {exp[nama]}, aktual {sha} ({fp})"
            )
        aktual[nama] = sha

    param_obj = json.loads(paths["param_beku_json"].read_text(encoding="utf-8"))
    if param_obj.get("varian_terpilih_per_pulau") != VARIAN_TERPILIH_WAJIB:
        raise RuntimeError(
            f"PELANGGARAN INTEGRITAS: varian_terpilih_per_pulau tidak sesuai kontrak: "
            f"{param_obj.get('varian_terpilih_per_pulau')}"
        )
    if param_obj.get("rujukan_terkunci", {}).get("IZINKAN_EVAL_UJI_SATU_KALI") is not False:
        raise RuntimeError("PELANGGARAN INTEGRITAS: IZINKAN_EVAL_UJI_SATU_KALI bukan False.")

    cal_obj = json.loads(paths["kalibrasi_kuantil_json"].read_text(encoding="utf-8"))
    with np.load(paths["grid_darat_npz"]) as g:
        grid = {k: g[k].copy() for k in g.files}
    with np.load(paths["b2_beku_npz"]) as b:
        b2_data = {k: b[k].copy() for k in b.files}

    if int(grid["lat"].size) != TOTAL_SEL_DARAT_WAJIB:
        raise RuntimeError(f"Jumlah sel grid tidak cocok: {grid['lat'].size} != {TOTAL_SEL_DARAT_WAJIB}")

    sel_valid_mask = np.zeros(TOTAL_SEL_DARAT_WAJIB, dtype=np.bool_)
    for p_name in PULAU_URUTAN:
        sel_valid_mask[b2_data[f"sel_indices_{p_name}"]] = True
    if int(np.sum(sel_valid_mask)) != TOTAL_SEL_VALID_PERMANEN_WAJIB:
        raise RuntimeError(
            f"Jumlah sel valid permanen dari B2 tidak cocok: {int(np.sum(sel_valid_mask))} != {TOTAL_SEL_VALID_PERMANEN_WAJIB}"
        )

    return {
        "hashes": aktual,
        "paths": {k: str(v) for k, v in paths.items()},
        "param_beku": param_obj,
        "kalibrasi": cal_obj,
        "grid": grid,
        "sel_valid_permanen": sel_valid_mask,
    }


def petakan_koordinat_ke_pusat_010(val_deg: float) -> int:
    """Identik dengan `bangun_matriks_dan_qc.py`: interval [c-0,05; c+0,05), pecah seri ke +inf."""
    d = Decimal(f"{float(val_deg):.9f}")
    return int(math.floor((d + HALF_010) / RES_010))


def normalisasi_confidence_viirs(raw_conf: Any) -> str:
    kode = str(raw_conf or "").strip().lower()
    return CONFIDENCE_NORMALIZE.get(kode, kode)


def hitung_hujan_14h_dan_cdd_dari_seri(
    hujan_17_hari: np.ndarray,
    jendela_hari: int = 14,
    ambang_hujan_mm: float = AMBANG_HUJAN_MM,
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Menghitung `hujan_14h_mm` dan `cdd_hari` untuk horizon `h=0..3` dari matriks hujan
    berbentuk `(13 + 4, N)` = `[t-13, ..., t-1, t(h0), t+1(h1), t+2(h2), t+3(h3)]`.
    Mengembalikan `(hujan_14h[4, N], cdd[4, N])` identik dengan `fitur_dan_varian_k2b.py`.
    """
    t_len, n_sel = hujan_17_hari.shape
    w = int(jendela_hari)
    if t_len != w + 3:
        raise ValueError(f"Seri hujan harus sepanjang {w + 3} hari (13 riwayat + 4 horizon), diterima {t_len}")

    h14_out = np.full((4, n_sel), np.nan, dtype=np.float32)
    cdd_out = np.full((4, n_sel), np.nan, dtype=np.float32)
    for h in range(4):
        end_idx = (w - 1) + h  # 13..16
        window = hujan_17_hari[end_idx - w + 1 : end_idx + 1]  # tepat 14 hari [d-13..d]
        finite_w = np.isfinite(window)
        all_ok = np.all(finite_w, axis=0)
        with np.errstate(invalid="ignore"):
            s14 = np.sum(np.where(finite_w, window.astype(np.float64), 0.0), axis=0)
        h14_out[h] = np.where(all_ok, s14, np.nan).astype(np.float32)

        cur_cdd = np.zeros(n_sel, dtype=np.float32)
        stopped = np.zeros(n_sel, dtype=np.bool_)
        has_nan = np.zeros(n_sel, dtype=np.bool_)
        for k in range(w):
            v = hujan_17_hari[end_idx - k]
            active = ~stopped
            if not np.any(active):
                break
            is_nan = active & ~np.isfinite(v)
            has_nan |= is_nan
            stopped |= is_nan
            is_wet = active & np.isfinite(v) & (v >= ambang_hujan_mm)
            stopped |= is_wet
            is_dry = active & np.isfinite(v) & (v < ambang_hujan_mm)
            cur_cdd[is_dry] += 1.0
        cur_cdd[has_nan] = np.nan
        cdd_out[h] = cur_cdd
    return h14_out, cdd_out


def hitung_riwayat_hotspot_7x7_log1p(
    hotspot_30h_sum: np.ndarray,
    lat: np.ndarray,
    lon: np.ndarray,
    radius_sel: int = 3,
) -> np.ndarray:
    """
    Menghitung `log1p(sum)` kotak spasial `(2*rad+1) x (2*rad+1)` (default `7x7` = `0,70 x 0,70 deg`)
    pada kisi darat `0,10 deg` memakai integral image 2D murni NumPy.
    Identik secara eksak dengan `fitur_dan_varian_k2b.py::hitung_kernel_spasial_waktu_hotspot`.
    """
    rad = int(radius_sel)
    lat_i = np.round(lat * 10.0).astype(np.int32)
    lon_i = np.round(lon * 10.0).astype(np.int32)
    r_min, c_min = int(np.min(lat_i)), int(np.min(lon_i))
    rows = lat_i - r_min
    cols = lon_i - c_min
    h_grid = int(np.max(rows)) + 1
    w_grid = int(np.max(cols)) + 1

    grid_buf = np.zeros((h_grid + 2 * rad, w_grid + 2 * rad), dtype=np.int32)
    r_p = rows + rad
    c_p = cols + rad
    grid_buf[r_p, c_p] = np.asarray(hotspot_30h_sum, dtype=np.int32)

    ii = np.zeros((grid_buf.shape[0] + 1, grid_buf.shape[1] + 1), dtype=np.int32)
    np.cumsum(grid_buf, axis=0, out=ii[1:, 1:])
    np.cumsum(ii[1:, 1:], axis=1, out=ii[1:, 1:])

    r0, r1 = r_p - rad, r_p + rad + 1
    c0, c1 = c_p - rad, c_p + rad + 1
    box_sum = ii[r1, c1] - ii[r0, c1] - ii[r1, c0] + ii[r0, c0]
    return np.log1p(box_sum.astype(np.float64)).astype(np.float32)


def terapkan_peta_kuantil_41(x: np.ndarray, peta: Mapping[str, Any]) -> Tuple[np.ndarray, int, float]:
    """
    Replika murni NumPy dari `kalibrasi_kuantil_ifs.py::terapkan_peta_kuantil_41`:
    pemetaan monoton 41 simpul tanpa ekstrapolasi (dijepit ke ujung simpul).
    Mengembalikan `(x_terkoreksi, n_di_luar_rentang, fraksi_di_luar_rentang)`.
    """
    arr = np.asarray(x, dtype=np.float64)
    qs = np.asarray(peta["simpul_sumber"], dtype=np.float64)
    qa = np.asarray(peta["simpul_acuan"], dtype=np.float64)
    valid = np.isfinite(arr)
    if not np.any(valid):
        return arr.astype(np.float32), 0, 0.0

    v = arr[valid]
    di_luar = (v < qs[0] - 1e-6) | (v > qs[-1] + 1e-6)
    n_luar = int(np.sum(di_luar))
    fr_luar = float(n_luar) / float(v.size)

    uniq_s, inv_idx = np.unique(qs, return_inverse=True)
    if uniq_s.size == 1:
        mapped_v = np.full_like(v, float(np.median(qa)))
    else:
        uniq_a = np.array([float(np.mean(qa[inv_idx == k])) for k in range(uniq_s.size)], dtype=np.float64)
        uniq_a = np.maximum.accumulate(uniq_a)
        mapped_v = np.interp(np.clip(v, uniq_s[0], uniq_s[-1]), uniq_s, uniq_a)

    out = np.full_like(arr, np.nan, dtype=np.float64)
    out[valid] = mapped_v
    return out.astype(np.float32), n_luar, round(fr_luar, 6)


def terapkan_norm_5_fitur(X: np.ndarray, p01: Sequence[float], p99: Sequence[float]) -> np.ndarray:
    out = np.empty_like(X, dtype=np.float32)
    for k in range(5):
        span = float(p99[k]) - float(p01[k])
        if span <= 0.0:
            out[:, k] = np.where(np.isfinite(X[:, k]), 0.0, np.nan)
        elif KOMPONEN_DIBALIK[k]:
            out[:, k] = np.clip((float(p99[k]) - X[:, k]) / span, 0.0, 1.0)
        else:
            out[:, k] = np.clip((X[:, k] - float(p01[k])) / span, 0.0, 1.0)
    return out


def klasifikasi_skor(skor_arr: np.ndarray, sedang_min: float, tinggi_min: float) -> List[str]:
    kelas: List[str] = []
    sm = float(sedang_min)
    tm = float(tinggi_min)
    for val in skor_arr.tolist():
        if val is None or not math.isfinite(float(val)):
            kelas.append("tidak_ada_data")
        elif float(val) >= tm:
            kelas.append("tinggi")
        elif float(val) >= sm:
            kelas.append("sedang")
        else:
            kelas.append("rendah")
    return kelas


def ekstrak_cuaca_harian_dari_npz(
    npz_path: Path,
    grid: Mapping[str, np.ndarray],
    horizons: Sequence[int],
    wajib_mx2t3_penuh_24j: bool = True,
) -> Dict[str, Any]:
    """
    Mengekstrak cuaca harian (`precip_mm`, `tmax_mx2t3_c`, `sm_mean_m3m3`) pada 11.484 sel
    darat kanonik untuk `horizons` yang diminta dari satu berkas `.npz` IFS 0,1 deg.
    WAJIB memakai `mx2t3` (bukan `2t`) untuk suhu maksimum sesuai Amendemen A-SEC-005.
    """
    n_sel = int(grid["lat"].size)
    pulau_id = grid["pulau_id"]
    grid_lat = grid["lat"]
    grid_lon = grid["lon"]

    h_list = [int(h) for h in horizons]
    out_precip = np.full((len(h_list), n_sel), np.nan, dtype=np.float32)
    out_tmax = np.full((len(h_list), n_sel), np.nan, dtype=np.float32)
    out_sm = np.full((len(h_list), n_sel), np.nan, dtype=np.float32)
    cakupan_mx: Dict[int, int] = {}

    with np.load(npz_path) as d:
        steps = [int(s) for s in d["steps_jam"].tolist()]
        step_to_idx = {s: i for i, s in enumerate(steps)}
        for hi, h in enumerate(h_list):
            s_awal = h * 24
            s_akhir = (h + 1) * 24
            if s_akhir not in step_to_idx or (h > 0 and s_awal not in step_to_idx):
                raise ValueError(f"Step tp tidak lengkap pada {npz_path.name} untuk h={h}")
            mx_steps = [s for s in steps if s_awal < s <= s_akhir]
            inst_steps = [s for s in steps if s_awal <= s < s_akhir]
            cak_jam = min(24, len(mx_steps) * 3)
            cakupan_mx[h] = cak_jam
            if wajib_mx2t3_penuh_24j and cak_jam != 24:
                raise ValueError(f"Cakupan mx2t3 tidak penuh 24 jam ({cak_jam}j) pada {npz_path.name} h={h}")
            if not mx_steps or not inst_steps:
                raise ValueError(f"Step mx2t3/vsw_l1 kosong pada {npz_path.name} h={h}")

            mx_idx = [step_to_idx[s] for s in mx_steps]
            inst_idx = [step_to_idx[s] for s in inst_steps]

            for pid, p_name in enumerate(PULAU_URUTAN):
                sel_mask = pulau_id == pid
                sel_idx = np.nonzero(sel_mask)[0]
                alat = d[f"lat_{p_name}"]
                alon = d[f"lon_{p_name}"]
                rmap = {int(round(float(v) * 10)): i for i, v in enumerate(alat)}
                cmap = {int(round(float(v) * 10)): j for j, v in enumerate(alon)}
                try:
                    rs = np.array([rmap[int(round(float(grid_lat[k]) * 10))] for k in sel_idx], dtype=np.int32)
                    cs = np.array([cmap[int(round(float(grid_lon[k]) * 10))] for k in sel_idx], dtype=np.int32)
                except KeyError as exc:
                    raise ValueError(f"Koordinat sel darat {p_name} tidak ditemukan di {npz_path.name}: {exc}") from exc

                tp_arr = d[f"{p_name}_tp"]
                mx_arr = d[f"{p_name}_mx2t3"]
                sm_arr = d[f"{p_name}_vsw_l1"]

                if h == 0:
                    tp_diff_m = tp_arr[step_to_idx[s_akhir], rs, cs].astype(np.float64)
                else:
                    tp_diff_m = (
                        tp_arr[step_to_idx[s_akhir], rs, cs].astype(np.float64)
                        - tp_arr[step_to_idx[s_awal], rs, cs].astype(np.float64)
                    )
                out_precip[hi, sel_idx] = np.maximum(0.0, tp_diff_m * 1000.0).astype(np.float32)

                with np.errstate(all="ignore"):
                    mx_sub = mx_arr[mx_idx][:, rs, cs]
                    sm_sub = sm_arr[inst_idx][:, rs, cs]
                    out_tmax[hi, sel_idx] = (np.nanmax(mx_sub, axis=0) - 273.15).astype(np.float32)
                    sm_mean = np.nanmean(sm_sub, axis=0).astype(np.float32)
                    out_sm[hi, sel_idx] = np.where(sm_mean < AMBANG_SEL_AIR_SM, np.nan, sm_mean).astype(np.float32)

    return {
        "precip_mm": out_precip,
        "tmax_mx2t3_c": out_tmax,
        "sm_mean_m3m3": out_sm,
        "cakupan_jam_mx2t3": cakupan_mx,
    }


def boleh_catat_celah_cuaca(run_date: str, sekarang_utc: Optional[datetime] = None) -> bool:
    """
    Mencegah celah palsu: celah arsip cuaca untuk run `t` hanya boleh dicatat setelah
    pemicu terjadwal terakhir hari `t` (`22:10 WIB`) lewat (otomatis True untuk t+1 atau lebih lama).
    """
    now_u = (sekarang_utc or datetime.now(timezone.utc)).astimezone(timezone.utc)
    now_wib = now_u.astimezone(TZ_WIB)
    d_t = date.fromisoformat(str(run_date))
    batas_wib = datetime(
        d_t.year, d_t.month, d_t.day,
        PEMICU_TERAKHIR_HARIAN_WIB_JAM, PEMICU_TERAKHIR_HARIAN_WIB_MENIT, 0,
        tzinfo=TZ_WIB,
    )
    return bool(now_wib >= batas_wib)


def muat_indeks_manifes_sha256(manifes_path: Path) -> Dict[str, str]:
    """
    Memuat indeks `{resolved_file_path: sha256}` dari berkas JSONL manifes arsip cuaca.
    Baris kosong atau baris parsial terakhir yang korup JSON dilewati dengan aman.
    """
    if not manifes_path.exists():
        return {}
    indeks: Dict[str, str] = {}
    for raw_ln in manifes_path.read_text(encoding="utf-8", errors="replace").splitlines():
        ln = raw_ln.strip()
        if not ln:
            continue
        try:
            rec = json.loads(ln)
            fp = rec.get("file_path")
            sha = rec.get("sha256")
            if isinstance(fp, str) and isinstance(sha, str) and len(sha) == 64:
                indeks[str(Path(fp).resolve())] = sha
        except json.JSONDecodeError:
            continue
    return indeks


def _muat_dan_verifikasi_berkas_cuaca(
    npz_path: Path,
    meta_path: Path,
    sumber_label: str,
    indeks_manifes: Mapping[str, str],
) -> Dict[str, Any]:
    """
    Hanya mengizinkan pembacaan berkas cuaca yang:
    1. ada lengkap (`.npz` dan `.meta.json`),
    2. TERCATAT di manifes SHA-256 (`manifest_sha256.jsonl` / `manifest_sha256_riwayat_h0.jsonl`),
    3. lolos verifikasi SHA-256 terhadap manifes untuk `.npz` maupun `.meta.json`,
    4. dan `meta["sha256_npz"]` cocok dengan SHA-256 `.npz`.
    """
    if not (npz_path.exists() and meta_path.exists()):
        raise FileNotFoundError(f"Berkas cuaca belum lengkap: {npz_path}")

    npz_key = str(npz_path.resolve())
    meta_key = str(meta_path.resolve())
    if npz_key not in indeks_manifes or meta_key not in indeks_manifes:
        raise LookupError(f"BELUM_TERCANTUM_DI_MANIFES ({sumber_label}): {npz_path.name}")

    sha_meta_aktual = hitung_sha256_berkas(meta_path)
    if sha_meta_aktual != indeks_manifes[meta_key]:
        raise RuntimeError(
            f"SHA-256 metadata tidak cocok dengan manifes ({sumber_label}) {meta_path.name}: "
            f"manifes {indeks_manifes[meta_key]}, aktual {sha_meta_aktual}"
        )

    sha_npz_aktual = hitung_sha256_berkas(npz_path)
    if sha_npz_aktual != indeks_manifes[npz_key]:
        raise RuntimeError(
            f"SHA-256 npz tidak cocok dengan manifes ({sumber_label}) {npz_path.name}: "
            f"manifes {indeks_manifes[npz_key]}, aktual {sha_npz_aktual}"
        )

    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    sha_meta_field = meta.get("sha256_npz")
    if not sha_meta_field or sha_npz_aktual != sha_meta_field:
        raise RuntimeError(
            f"SHA-256 npz tidak cocok dengan .meta.json ({sumber_label}) {npz_path.name}: "
            f"diharapkan {sha_meta_field}, aktual {sha_npz_aktual}"
        )
    return {"npz_path": npz_path, "meta_path": meta_path, "sha256_npz": sha_npz_aktual, "sumber": sumber_label, "meta": meta}


def kumpulkan_cuaca_run_dan_13h(
    run_date: str,
    data_dir: Path,
    grid: Mapping[str, np.ndarray],
    run_cycle: str = DEFAULT_RUN_CYCLE,
) -> Dict[str, Any]:
    """
    Memuat run `t` (WAJIB arsip penuh `0..96h` di `arsip_ifs_prospektif` & lolos manifes SHA-256)
    dan 13 hari sebelumnya `[t-13..t-1]` (prioritas arsip penuh, fallback `arsip_ifs_riwayat_h0`,
    keduanya WAJIB tercantum & lolos SHA-256 di manifes). Tidak pernah mengisi dari sumber/model lain.
    """
    d_t = date.fromisoformat(run_date)
    full_root = data_dir / DEFAULT_SUBDIR_ARSIP_PENUH
    h0_root = data_dir / DEFAULT_SUBDIR_RIWAYAT_H0
    indeks_full = muat_indeks_manifes_sha256(full_root / "manifest_sha256.jsonl")
    indeks_h0 = muat_indeks_manifes_sha256(h0_root / "manifest_sha256_riwayat_h0.jsonl")

    # 1. Run t wajib dari arsip penuh dan tercantum di manifest_sha256.jsonl
    yyyy, mm, dd_s = run_date.split("-")
    t_npz = full_root / yyyy / mm / f"ifs_0p1_mentah_{yyyy}{mm}{dd_s}_{run_cycle}.npz"
    t_meta = full_root / yyyy / mm / f"ifs_0p1_mentah_{yyyy}{mm}{dd_s}_{run_cycle}.meta.json"
    if not (t_npz.exists() and t_meta.exists()):
        return {
            "ok": False,
            "bisa_menunggu": True,
            "kode_alasan": "CUACA_RUN_T_TIDAK_TERSEDIA",
            "rincian": {"hilang": str(t_npz)},
        }
    try:
        info_t = _muat_dan_verifikasi_berkas_cuaca(t_npz, t_meta, sumber_label="arsip_penuh", indeks_manifes=indeks_full)
        cuaca_t = ekstrak_cuaca_harian_dari_npz(t_npz, grid, horizons=(0, 1, 2, 3), wajib_mx2t3_penuh_24j=True)
    except LookupError as exc:
        return {
            "ok": False,
            "bisa_menunggu": True,
            "kode_alasan": "CUACA_RUN_T_BELUM_DI_MANIFES",
            "rincian": {"galat": str(exc)},
        }
    except Exception as exc:
        return {
            "ok": False,
            "bisa_menunggu": False,
            "kode_alasan": "CUACA_RUN_T_TIDAK_VALID",
            "rincian": {"galat": str(exc)},
        }

    # 2. 13 hari sebelumnya [t-13..t-1]
    n_sel = int(grid["lat"].size)
    precip_17 = np.full((17, n_sel), np.nan, dtype=np.float32)
    sumber_13h: List[Dict[str, str]] = []
    hari_hilang: List[str] = []
    hari_belum_manifes: List[str] = []
    hari_korup: List[Dict[str, str]] = []

    for idx_k, offset in enumerate(range(13, 0, -1)):
        d_prev = (d_t - timedelta(days=offset)).isoformat()
        py, pm, pd_s = d_prev.split("-")
        fp_full = full_root / py / pm / f"ifs_0p1_mentah_{py}{pm}{pd_s}_{run_cycle}.npz"
        fm_full = full_root / py / pm / f"ifs_0p1_mentah_{py}{pm}{pd_s}_{run_cycle}.meta.json"
        fp_h0 = h0_root / py / pm / f"ifs_0p1_riwayat_h0_{py}{pm}{pd_s}_{run_cycle}.npz"
        fm_h0 = h0_root / py / pm / f"ifs_0p1_riwayat_h0_{py}{pm}{pd_s}_{run_cycle}.meta.json"

        info_d: Optional[Dict[str, Any]] = None
        if fp_full.exists() and fm_full.exists():
            try:
                info_d = _muat_dan_verifikasi_berkas_cuaca(
                    fp_full, fm_full, sumber_label="arsip_penuh", indeks_manifes=indeks_full
                )
            except LookupError:
                # Jika berkas penuh belum tercatat di manifes, coba fallback riwayat_h0 yang sah bila ada
                if fp_h0.exists() and fm_h0.exists():
                    try:
                        info_d = _muat_dan_verifikasi_berkas_cuaca(
                            fp_h0, fm_h0, sumber_label="riwayat_h0", indeks_manifes=indeks_h0
                        )
                    except LookupError:
                        hari_belum_manifes.append(d_prev)
                        continue
                    except Exception as exc2:
                        hari_korup.append({"tanggal": d_prev, "sumber": "riwayat_h0", "galat": str(exc2)})
                        continue
                else:
                    hari_belum_manifes.append(d_prev)
                    continue
            except Exception as exc:
                hari_korup.append({"tanggal": d_prev, "sumber": "arsip_penuh", "galat": str(exc)})
                continue
        elif fp_h0.exists() and fm_h0.exists():
            try:
                info_d = _muat_dan_verifikasi_berkas_cuaca(
                    fp_h0, fm_h0, sumber_label="riwayat_h0", indeks_manifes=indeks_h0
                )
            except LookupError:
                hari_belum_manifes.append(d_prev)
                continue
            except Exception as exc:
                hari_korup.append({"tanggal": d_prev, "sumber": "riwayat_h0", "galat": str(exc)})
                continue
        else:
            hari_hilang.append(d_prev)
            continue

        try:
            c_prev = ekstrak_cuaca_harian_dari_npz(info_d["npz_path"], grid, horizons=(0,), wajib_mx2t3_penuh_24j=False)
        except Exception as exc:
            hari_korup.append({"tanggal": d_prev, "sumber": info_d["sumber"], "galat": str(exc)})
            continue

        precip_17[idx_k] = c_prev["precip_mm"][0]
        sumber_13h.append(
            {
                "tanggal": d_prev,
                "sumber": info_d["sumber"],
                "sha256_npz": info_d["sha256_npz"],
            }
        )

    if hari_hilang or hari_belum_manifes or hari_korup:
        return {
            "ok": False,
            "bisa_menunggu": (len(hari_korup) == 0),
            "kode_alasan": "RIWAYAT_CUACA_13H_TIDAK_LENGKAP",
            "rincian": {
                "hari_hilang": hari_hilang,
                "hari_belum_di_manifes": hari_belum_manifes,
                "hari_korup": hari_korup,
            },
        }

    precip_17[13:17] = cuaca_t["precip_mm"]
    hujan_14h, cdd_hari = hitung_hujan_14h_dan_cdd_dari_seri(precip_17, jendela_hari=14, ambang_hujan_mm=AMBANG_HUJAN_MM)

    return {
        "ok": True,
        "run_t_sha256": info_t["sha256_npz"],
        "run_t_meta_diambil_terlambat": info_t["meta"].get("diambil_terlambat"),
        "sumber_13h": sumber_13h,
        "hujan_14h_mm": hujan_14h,
        "cdd_hari": cdd_hari,
        "suhu_maks_c": cuaca_t["tmax_mx2t3_c"],
        "soil_moisture_0_7cm_m3m3": cuaca_t["sm_mean_m3m3"],
        "cakupan_jam_mx2t3": cuaca_t["cakupan_jam_mx2t3"],
    }


def _validasi_csv_firms_nrt(teks: str) -> Tuple[bool, str, List[Dict[str, str]]]:
    """Memvalidasi respons CSV FIRMS (menolak HTML/galat/Invalid MAP_KEY)."""
    stripped = teks.strip()
    if not stripped:
        return True, "", []
    low = stripped.lower()
    if low.startswith("<!doctype") or low.startswith("<html") or "invalid map_key" in low or "error" in low[:80]:
        return False, stripped[:200], []
    baris = stripped.splitlines()
    header = baris[0].lower()
    if "latitude" not in header or "longitude" not in header or "acq_date" not in header:
        return False, baris[0][:200], []
    rows = list(csv.DictReader(io.StringIO(stripped)))
    return True, baris[0], rows


def _kelompokkan_rentang_maks_5_hari(daftar_tgl: Sequence[str]) -> List[Tuple[str, int, List[str]]]:
    """Mengelompokkan tanggal terurut menjadi potongan kontinu 1..5 hari sesuai API FIRMS."""
    if not daftar_tgl:
        return []
    ds = sorted(date.fromisoformat(t) for t in daftar_tgl)
    hasil: List[Tuple[str, int, List[str]]] = []
    cur_group: List[date] = [ds[0]]
    for d in ds[1:]:
        if (d - cur_group[-1]).days == 1 and len(cur_group) < 5:
            cur_group.append(d)
        else:
            hasil.append((cur_group[0].isoformat(), len(cur_group), [x.isoformat() for x in cur_group]))
            cur_group = [d]
    hasil.append((cur_group[0].isoformat(), len(cur_group), [x.isoformat() for x in cur_group]))
    return hasil


def ambil_riwayat_hotspot_nrt_30h(
    run_date: str,
    data_dir: Path,
    grid: Mapping[str, np.ndarray],
    api_key: Optional[str] = None,
    opener: Optional[Callable[..., Any]] = None,
    maks_tx_per_10_menit: int = FIRMS_MAKS_TX_PER_10_MENIT,
    jeda_min_detik: float = FIRMS_JEDA_MIN_DETIK,
) -> Dict[str, Any]:
    """
    Mengumpulkan riwayat titik api `VIIRS_NOAA20_NRT` ketat pada `[t-30, t-1]` UTC (TANPA hari t!).
    - Membaca cache harian per pulau di `cache_firms_nrt_prospektif/<pulau>/`.
    - Untuk tanggal yang belum ada di cache, mengambil dari API FIRMS (kunci HANYA dari env `FIRMS_MAP_KEY`
      atau parameter `api_key` untuk pengujian sintetis; tidak pernah membuka berkas kunci).
    - Menyaring `confidence in {'nominal', 'high'}` & mendeduplikasi lintas bbox pulau.
    - Tidak pernah mengisi hari gagal dengan 0.
    """
    if maks_tx_per_10_menit > 1000:
        raise ValueError(f"Throttle FIRMS wajib <= 1.000/10 mnt, diterima {maks_tx_per_10_menit}")

    d_t = date.fromisoformat(run_date)
    tgl_30 = [(d_t - timedelta(days=offset)).isoformat() for offset in range(30, 0, -1)]
    tgl_set = set(tgl_30)
    cache_root = data_dir / DEFAULT_SUBDIR_CACHE_FIRMS
    key = api_key if api_key is not None else get_firms_map_key_env_only()
    open_fn = opener or urllib.request.urlopen

    tx_times: deque[float] = deque()
    last_req_ts = 0.0
    csv_hashes: Dict[str, str] = {}
    baris_unik_keys: set[Tuple[str, str, str, str, str]] = set()
    n_baris_mentah = 0
    n_duplikat = 0
    n_low = 0
    n_lolos = 0
    n_masuk_darat = 0
    n_luar_darat = 0
    jumlah_req_api = 0

    sel_lats = grid["lat"]
    sel_lons = grid["lon"]
    n_sel = int(sel_lats.size)
    sel_lookup: Dict[Tuple[int, int], int] = {
        (int(round(float(sel_lats[i]) * 10)), int(round(float(sel_lons[i]) * 10))): i for i in range(n_sel)
    }
    hotspot_30h_sum = np.zeros(n_sel, dtype=np.int32)

    for pulau in PULAU_URUTAN:
        p_dir = cache_root / pulau
        p_dir.mkdir(parents=True, exist_ok=True)
        hilang: List[str] = []
        for tgl in tgl_30:
            fp = p_dir / f"noaa20_nrt_{pulau}_{tgl}.csv"
            mp = p_dir / f"noaa20_nrt_{pulau}_{tgl}.meta.json"
            if not (fp.exists() and mp.exists()):
                hilang.append(tgl)

        if hilang:
            if not key:
                return {
                    "ok": False,
                    "kode_alasan": "FIRMS_MAP_KEY_TIDAK_TERSEDIA",
                    "rincian": {"pulau": pulau, "hari_belum_di_cache": len(hilang)},
                }
            bbox = BBOX_FIRMS_3_PULAU[pulau]
            bbox_str = f"{bbox[0]},{bbox[1]},{bbox[2]},{bbox[3]}"
            for start_iso, n_days, group_dates in _kelompokkan_rentang_maks_5_hari(hilang):
                # Throttle ketat <= 900 tx / 10 menit
                now_m = time.monotonic()
                while tx_times and (now_m - tx_times[0]) >= 600.0:
                    tx_times.popleft()
                if len(tx_times) >= maks_tx_per_10_menit:
                    tunggu = 600.0 - (now_m - tx_times[0]) + 0.5
                    if tunggu > 0:
                        time.sleep(tunggu)
                sisa_jeda = float(jeda_min_detik) - (time.monotonic() - last_req_ts)
                if last_req_ts > 0 and sisa_jeda > 0:
                    time.sleep(sisa_jeda)

                url = f"{FIRMS_API_BASE}/{key}/{FIRMS_SUMBER_NRT}/{bbox_str}/{n_days}/{start_iso}"
                teks_resp: Optional[str] = None
                last_err = ""
                for att in range(1, 4):
                    try:
                        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
                        last_req_ts = time.monotonic()
                        tx_times.append(last_req_ts)
                        jumlah_req_api += 1
                        with open_fn(req, timeout=45) as resp:
                            body = resp.read()
                        teks_cand = body.decode("utf-8", errors="replace")
                        ok_csv, msg_csv, _rows_tmp = _validasi_csv_firms_nrt(teks_cand)
                        if not ok_csv:
                            raise RuntimeError(f"Respons CSV FIRMS tidak valid: {samarkan_kunci_teks(msg_csv, key)}")
                        teks_resp = teks_cand
                        break
                    except urllib.error.HTTPError as exc:
                        last_err = samarkan_kunci_teks(f"HTTP_{exc.code}: {exc.reason}", key)
                        if exc.code in (401, 403):
                            break
                        if att < 3:
                            time.sleep(5.0 * att)
                    except Exception as exc:
                        last_err = samarkan_kunci_teks(f"{type(exc).__name__}: {exc}", key)
                        if att < 3:
                            time.sleep(5.0 * att)

                if teks_resp is None:
                    return {
                        "ok": False,
                        "kode_alasan": "FIRMS_NRT_TIDAK_TERSEDIA",
                        "rincian": {"pulau": pulau, "mulai": start_iso, "days": n_days, "galat": last_err},
                    }

                ok_csv, header_str, rows = _validasi_csv_firms_nrt(teks_resp)
                if not ok_csv:
                    return {
                        "ok": False,
                        "kode_alasan": "FIRMS_NRT_CSV_TIDAK_VALID",
                        "rincian": {"pulau": pulau, "mulai": start_iso, "galat": samarkan_kunci_teks(header_str, key)},
                    }

                # Pecah ke berkas harian per tanggal dalam jendela [start_iso..end_iso] ketat < t
                per_hari: Dict[str, List[Dict[str, str]]] = {gd: [] for gd in group_dates}
                fieldnames = list(rows[0].keys()) if rows else [h.strip() for h in header_str.split(",") if h.strip()]
                for r in rows:
                    acq = str(r.get("acq_date", "")).strip()[:10]
                    if acq in per_hari:
                        per_hari[acq].append(r)

                fetched_utc = datetime.now(timezone.utc).isoformat()
                for gd in group_dates:
                    fp = p_dir / f"noaa20_nrt_{pulau}_{gd}.csv"
                    mp = p_dir / f"noaa20_nrt_{pulau}_{gd}.meta.json"
                    tmp_fp = fp.with_suffix(".csv.tmp")
                    with tmp_fp.open("w", encoding="utf-8", newline="") as f_out:
                        if fieldnames:
                            w = csv.DictWriter(f_out, fieldnames=fieldnames)
                            w.writeheader()
                            for rr in per_hari[gd]:
                                w.writerow(rr)
                    os.replace(tmp_fp, fp)
                    sha_csv = hitung_sha256_berkas(fp)
                    meta_csv = {
                        "produk": FIRMS_SUMBER_NRT,
                        "pulau": pulau,
                        "tanggal": gd,
                        "fetched_utc": fetched_utc,
                        "jumlah_baris": len(per_hari[gd]),
                        "sha256_csv": sha_csv,
                    }
                    tmp_mp = mp.with_suffix(".meta.json.tmp")
                    tmp_mp.write_text(json.dumps(meta_csv, indent=2, ensure_ascii=False), encoding="utf-8")
                    os.replace(tmp_mp, mp)

        # Baca & agregasi seluruh 30 hari dari cache (ketat [t-30, t-1])
        for tgl in tgl_30:
            fp = p_dir / f"noaa20_nrt_{pulau}_{tgl}.csv"
            mp = p_dir / f"noaa20_nrt_{pulau}_{tgl}.meta.json"
            if not (fp.exists() and mp.exists()):
                return {
                    "ok": False,
                    "kode_alasan": "FIRMS_NRT_CACHE_HILANG",
                    "rincian": {"pulau": pulau, "tanggal": tgl},
                }
            meta_c = json.loads(mp.read_text(encoding="utf-8"))
            sha_c = hitung_sha256_berkas(fp)
            if sha_c != meta_c.get("sha256_csv"):
                return {
                    "ok": False,
                    "kode_alasan": "FIRMS_NRT_CACHE_SHA256_GAGAL",
                    "rincian": {"pulau": pulau, "tanggal": tgl},
                }
            csv_hashes[f"{pulau}/{tgl}"] = sha_c
            teks_c = fp.read_text(encoding="utf-8", errors="replace").strip()
            if not teks_c:
                continue
            for row in csv.DictReader(io.StringIO(teks_c)):
                lat_s = str(row.get("latitude", "")).strip()
                lon_s = str(row.get("longitude", "")).strip()
                acq_s = str(row.get("acq_date", "")).strip()[:10]
                if not lat_s or not lon_s or not acq_s:
                    continue
                if acq_s >= run_date:
                    raise RuntimeError(f"PELANGGARAN ANTI-KEBOCORAN FIRMS: acq_date={acq_s} >= run_date={run_date}")
                if acq_s not in tgl_set:
                    continue
                n_baris_mentah += 1
                time_s = str(row.get("acq_time", "")).strip().zfill(4)
                sat_s = str(row.get("satellite", "")).strip()
                dkey = (acq_s, time_s, lat_s, lon_s, sat_s)
                if dkey in baris_unik_keys:
                    n_duplikat += 1
                    continue
                baris_unik_keys.add(dkey)

                conf = normalisasi_confidence_viirs(row.get("confidence"))
                if conf not in CONFIDENCE_LOLOS_RESMI:
                    n_low += 1
                    continue
                n_lolos += 1
                klat = petakan_koordinat_ke_pusat_010(float(lat_s))
                klon = petakan_koordinat_ke_pusat_010(float(lon_s))
                ci = sel_lookup.get((klat, klon))
                if ci is None:
                    n_luar_darat += 1
                    continue
                hotspot_30h_sum[ci] += 1
                n_masuk_darat += 1

    riwayat_hp_log1p = hitung_riwayat_hotspot_7x7_log1p(hotspot_30h_sum, sel_lats, sel_lons, radius_sel=3)
    return {
        "ok": True,
        "produk": FIRMS_SUMBER_NRT,
        "jendela_mulai": tgl_30[0],
        "jendela_akhir": tgl_30[-1],
        "jumlah_request_api": jumlah_req_api,
        "ringkasan_hotspot": {
            "baris_mentah": n_baris_mentah,
            "duplikat_bbox_dibuang": n_duplikat,
            "dibuang_confidence_low": n_low,
            "lolos_nominal_high": n_lolos,
            "masuk_11484_sel_darat": n_masuk_darat,
            "di_luar_11484_sel_darat": n_luar_darat,
            "jumlah_sel_dengan_riwayat_positif_7x7": int(np.sum(riwayat_hp_log1p > 0.0)),
        },
        "sha256_daftar_csv_gabungan": hashlib.sha256(
            json.dumps(csv_hashes, sort_keys=True).encode("utf-8")
        ).hexdigest(),
        "jumlah_berkas_csv_cache": len(csv_hashes),
        "riwayat_hotspot_log1p": riwayat_hp_log1p,
    }


def hitung_skor_dan_kelas_4_horizon(
    run_date: str,
    grid: Mapping[str, np.ndarray],
    sel_valid_permanen: np.ndarray,
    param_beku: Mapping[str, Any],
    kalibrasi_obj: Mapping[str, Any],
    cuaca: Mapping[str, Any],
    riwayat_hotspot_log1p: np.ndarray,
) -> Dict[str, Any]:
    """
    Menerapkan peta kuantil 41 simpul (HANYA pasangan `LULUS_DIKALIBRASI`, tanpa kalibrasi ganda
    `precip_sum_mm`) dan menskor seluruh 11.484 sel x h=0..3 untuk:
      - varian terpilih per pulau (`sumatra: V4`, `kalimantan: V2`, `papua: V0`)
      - `V0` global di ketiga pulau sebagai pembanding.
    Sel `tidak_ada_data` (179 permanen atau NaN cuaca harian) ditandai eksplisit.
    TIDAK menghitung metrik evaluasi apa pun.
    """
    d_t = date.fromisoformat(run_date)
    pulau_id = grid["pulau_id"]
    n_sel = int(grid["lat"].size)
    peta_kuantil_root = kalibrasi_obj["peta_kuantil_41_simpul_final"]

    v0_cfg = param_beku["V0_global_3_pulau"]
    p01_v0 = v0_cfg["p01"]
    p99_v0 = v0_cfg["p99"]
    amb_v0 = v0_cfg["ambang_kelas"]

    kal_ringkas: Dict[str, Any] = {p: {} for p in PULAU_URUTAN}
    hasil_per_horizon: Dict[str, Any] = {}
    ringkasan_kelas: Dict[str, Any] = {}

    for h in range(4):
        d_target = d_t + timedelta(days=h)
        bln_key = str(d_target.month)

        # Salin fitur cuaca mentah horizon h
        f_h14 = cuaca["hujan_14h_mm"][h].copy()
        f_cdd = cuaca["cdd_hari"][h].copy()
        f_sm = cuaca["soil_moisture_0_7cm_m3m3"][h].copy()
        f_tm = cuaca["suhu_maks_c"][h].copy()
        f_hp = riwayat_hotspot_log1p.astype(np.float32).copy()

        fitur_map = {
            "hujan_14h_mm": f_h14,
            "cdd_hari": f_cdd,
            "soil_moisture_0_7cm_m3m3": f_sm,
            "suhu_maks_c": f_tm,
        }

        # Terapkan peta kuantil 41 simpul per pulau HANYA pada fitur LULUS_DIKALIBRASI (bukan precip_sum_mm)
        for pid, p_name in enumerate(PULAU_URUTAN):
            mask_p_valid = (pulau_id == pid) & sel_valid_permanen
            p_kals = peta_kuantil_root[p_name]
            for f_name in FITUR_INDEKS_KALIBRASI_BOLEH:
                info_f = p_kals.get(f_name) or {}
                if info_f.get("status") == "LULUS_DIKALIBRASI" and info_f.get("peta_41_simpul"):
                    vals_cal, n_luar, fr_luar = terapkan_peta_kuantil_41(
                        fitur_map[f_name][mask_p_valid], info_f["peta_41_simpul"]
                    )
                    fitur_map[f_name][mask_p_valid] = vals_cal
                    kal_ringkas[p_name].setdefault(f_name, {"status": "LULUS_DIKALIBRASI", "per_horizon": {}})
                    kal_ringkas[p_name][f_name]["per_horizon"][str(h)] = {
                        "n_di_luar_rentang": n_luar,
                        "fraksi_di_luar_rentang": fr_luar,
                    }
                else:
                    kal_ringkas[p_name].setdefault(f_name, {"status": "TIDAK_DIKALIBRASI", "per_horizon": {}})
                    kal_ringkas[p_name][f_name]["per_horizon"][str(h)] = None

        X_all = np.column_stack(
            [fitur_map["hujan_14h_mm"], fitur_map["cdd_hari"], fitur_map["soil_moisture_0_7cm_m3m3"], fitur_map["suhu_maks_c"], f_hp]
        ).astype(np.float32)
        valid_h = sel_valid_permanen & np.all(np.isfinite(X_all), axis=1)

        # V0 global pada seluruh 11.484 sel
        skor_v0 = np.full(n_sel, np.nan, dtype=np.float64)
        if np.any(valid_h):
            Xn_v0 = terapkan_norm_5_fitur(X_all[valid_h], p01_v0, p99_v0)
            skor_v0[valid_h] = np.mean(Xn_v0.astype(np.float64), axis=1)
        kelas_v0 = klasifikasi_skor(skor_v0, amb_v0["sedang_min"], amb_v0["tinggi_min"])

        # Varian terpilih per pulau {sumatra: V4, kalimantan: V2, papua: V0}
        skor_terpilih = np.full(n_sel, np.nan, dtype=np.float64)
        kelas_terpilih = ["tidak_ada_data"] * n_sel
        alasan_tidak_ada: List[Optional[str]] = [
            None if valid_h[i] else ("permanen_pantai_era5_land" if not sel_valid_permanen[i] else "fitur_cuaca_nan")
            for i in range(n_sel)
        ]

        ringkas_h: Dict[str, Any] = {}
        for pid, p_name in enumerate(PULAU_URUTAN):
            var_p = VARIAN_TERPILIH_WAJIB[p_name]
            idx_p = np.nonzero((pulau_id == pid) & valid_h)[0]
            if var_p == "V0":
                skor_terpilih[idx_p] = skor_v0[idx_p]
                for ci in idx_p.tolist():
                    kelas_terpilih[ci] = kelas_v0[ci]
            elif var_p == "V2":
                pt = param_beku["per_pulau"][p_name]["parameter_terpilih"]
                Xn = terapkan_norm_5_fitur(X_all[idx_p], pt["p01"], pt["p99"])
                w = np.asarray(pt["bobot"], dtype=np.float64)
                s_p = Xn.astype(np.float64) @ w
                skor_terpilih[idx_p] = s_p
                kl_p = klasifikasi_skor(s_p, pt["ambang_kelas"]["sedang_min"], pt["ambang_kelas"]["tinggi_min"])
                for ci, kl in zip(idx_p.tolist(), kl_p):
                    kelas_terpilih[ci] = kl
            elif var_p == "V4":
                pt = param_beku["per_pulau"][p_name]["parameter_terpilih"]
                Xn = terapkan_norm_5_fitur(X_all[idx_p], pt["p01_per_bulan"][bln_key], pt["p99_per_bulan"][bln_key])
                w = np.asarray(pt["bobot"], dtype=np.float64)
                s_p = Xn.astype(np.float64) @ w
                skor_terpilih[idx_p] = s_p
                kl_p = klasifikasi_skor(s_p, pt["ambang_kelas"]["sedang_min"], pt["ambang_kelas"]["tinggi_min"])
                for ci, kl in zip(idx_p.tolist(), kl_p):
                    kelas_terpilih[ci] = kl

            # Ringkasan cacah kelas saja (tanpa metrik evaluasi)
            all_p = np.nonzero(pulau_id == pid)[0].tolist()
            cnt_t: Dict[str, int] = {"rendah": 0, "sedang": 0, "tinggi": 0, "tidak_ada_data": 0}
            cnt_v0: Dict[str, int] = {"rendah": 0, "sedang": 0, "tinggi": 0, "tidak_ada_data": 0}
            for ci in all_p:
                cnt_t[kelas_terpilih[ci]] += 1
                cnt_v0[kelas_v0[ci]] += 1
            ringkas_h[p_name] = {"varian_terpilih": var_p, "cacah_terpilih": cnt_t, "cacah_v0": cnt_v0}

        ringkasan_kelas[str(h)] = ringkas_h
        hasil_per_horizon[str(h)] = {
            "tanggal_target": d_target.isoformat(),
            "bulan_target": int(d_target.month),
            "skor_terpilih": [round(float(v), 8) if math.isfinite(float(v)) else None for v in skor_terpilih.tolist()],
            "kelas_terpilih": kelas_terpilih,
            "skor_v0": [round(float(v), 8) if math.isfinite(float(v)) else None for v in skor_v0.tolist()],
            "kelas_v0": kelas_v0,
            "alasan_tidak_ada_data": alasan_tidak_ada,
        }

    return {
        "kalibrasi_diterapkan": kal_ringkas,
        "ringkasan_kelas": ringkasan_kelas,
        "hasil_per_horizon": hasil_per_horizon,
    }


def _fsync_dir(dir_path: Path) -> None:
    try:
        dfd = os.open(str(dir_path), os.O_RDONLY)
        try:
            os.fsync(dfd)
        finally:
            os.close(dfd)
    except OSError:
        pass


def _catat_jsonl(path: Path, rec: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        f.flush()
        os.fsync(f.fileno())


def _peroleh_kunci_flock(lock_path: Path, wait_detik: float, poll_detik: float = 0.5) -> Optional[Any]:
    """
    Mencoba memperoleh kunci eksklusif `flock` non-blocking berulang hingga `wait_detik`.
    Mengembalikan objek berkas terbuka bila berhasil (wajib ditutup oleh pemanggil),
    atau `None` bila batas tunggu habis (agar skoring bisa keluar rapi dengan status `MENUNGGU`).
    """
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    fh = lock_path.open("a+", encoding="utf-8")
    deadline = time.monotonic() + max(0.0, float(wait_detik))
    while True:
        try:
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            return fh
        except BlockingIOError:
            sisa = deadline - time.monotonic()
            if sisa <= 0.0:
                fh.close()
                return None
            time.sleep(min(float(poll_detik), sisa))
        except Exception:
            fh.close()
            raise


def _tangani_flock_sibuk(
    run_date: str,
    run_cycle: str,
    lock_path: Path,
    lock_wait_detik: float,
    celah_path: Path,
    now_cek_utc: datetime,
    dry_run: bool,
) -> Dict[str, Any]:
    """Mengembalikan `MENUNGGU` sebelum 22:10 WIB, atau mencatat celah sesudah 22:10 WIB."""
    if not boleh_catat_celah_cuaca(run_date, now_cek_utc):
        d_t_obj = date.fromisoformat(run_date)
        batas_wib = datetime(
            d_t_obj.year, d_t_obj.month, d_t_obj.day,
            PEMICU_TERAKHIR_HARIAN_WIB_JAM, PEMICU_TERAKHIR_HARIAN_WIB_MENIT, 0,
            tzinfo=TZ_WIB,
        )
        return {
            "status": "MENUNGGU",
            "run_date": run_date,
            "run_cycle": run_cycle,
            "kode_alasan": "KUNCI_FLOCK_SIBUK",
            "rincian": {"lock_path": str(lock_path), "lock_wait_detik": float(lock_wait_detik)},
            "batas_pemicu_terakhir_wib": batas_wib.isoformat(),
            "waktu_cek_wib": now_cek_utc.astimezone(TZ_WIB).isoformat(),
        }
    celah_rec = {
        "recorded_utc": now_cek_utc.isoformat(),
        "run_date": run_date,
        "run_cycle": run_cycle,
        "status": "CELAH_SKOR_TANPA_BACKFILL",
        "kode_alasan": "KUNCI_FLOCK_TIMEOUT",
        "rincian": {"lock_path": str(lock_path), "lock_wait_detik": float(lock_wait_detik)},
        "versi_skrip": VERSI_SKRIP,
    }
    if not dry_run:
        _catat_jsonl(celah_path, celah_rec)
    return {"status": "GAGAL_DICATAT_SEBAGAI_CELAH", "celah": celah_rec}


def jalankan_skoring_satu_tanggal(
    run_date: str,
    data_dir: Optional[Path] = None,
    run_cycle: str = DEFAULT_RUN_CYCLE,
    hitung_ulang: bool = False,
    alasan_hitung_ulang: str = "",
    dry_run: bool = False,
    mode_uji_sintetis: bool = False,
    expected_hashes: Optional[Mapping[str, str]] = None,
    firms_api_key: Optional[str] = None,
    firms_opener: Optional[Callable[..., Any]] = None,
    repo_root: Path = REPO_ROOT,
    sekarang_utc: Optional[datetime] = None,
    lock_wait_detik: float = DEFAULT_LOCK_WAIT_DETIK,
    lock_path: Optional[Path] = None,
    lock_sudah_dipegang: bool = False,
) -> Dict[str, Any]:
    """
    Menjalankan satu siklus skoring prospektif harian secara deterministik dan append-only.
    """
    t0 = time.perf_counter()
    now_cek_utc = (sekarang_utc if sekarang_utc is not None else datetime.now(timezone.utc)).astimezone(timezone.utc)
    validasi_tanggal_segel_skoring(run_date, mode_sintetis=mode_uji_sintetis)

    dd = Path(data_dir) if data_dir else get_data_dir()
    skor_root = dd / DEFAULT_SUBDIR_ARSIP_SKOR
    manifes_path = skor_root / "manifest_sha256_skor.jsonl"
    celah_path = skor_root / "celah_skor.jsonl"
    eff_lock_path = Path(lock_path) if lock_path is not None else (dd / "kerawanan" / NAMA_BERKAS_KUNCI_FLOCK)

    lock_fh = None
    if not lock_sudah_dipegang:
        lock_fh = _peroleh_kunci_flock(eff_lock_path, wait_detik=lock_wait_detik)
        if lock_fh is None:
            now_eff = now_cek_utc if sekarang_utc is not None else datetime.now(timezone.utc)
            return _tangani_flock_sibuk(
                run_date=run_date,
                run_cycle=run_cycle,
                lock_path=eff_lock_path,
                lock_wait_detik=lock_wait_detik,
                celah_path=celah_path,
                now_cek_utc=now_eff,
                dry_run=dry_run,
            )

    try:
        # 1. WAJIB verifikasi SHA-256 artefak beku di awal setiap proses
        return _jalankan_skoring_satu_tanggal_terkunci(
            t0=t0,
            now_cek_utc=now_cek_utc,
            run_date=run_date,
            dd=dd,
            skor_root=skor_root,
            manifes_path=manifes_path,
            celah_path=celah_path,
            run_cycle=run_cycle,
            hitung_ulang=hitung_ulang,
            alasan_hitung_ulang=alasan_hitung_ulang,
            dry_run=dry_run,
            mode_uji_sintetis=mode_uji_sintetis,
            expected_hashes=expected_hashes,
            firms_api_key=firms_api_key,
            firms_opener=firms_opener,
            repo_root=repo_root,
        )
    finally:
        if lock_fh is not None:
            try:
                fcntl.flock(lock_fh.fileno(), fcntl.LOCK_UN)
            finally:
                lock_fh.close()


def _jalankan_skoring_satu_tanggal_terkunci(
    t0: float,
    now_cek_utc: datetime,
    run_date: str,
    dd: Path,
    skor_root: Path,
    manifes_path: Path,
    celah_path: Path,
    run_cycle: str,
    hitung_ulang: bool,
    alasan_hitung_ulang: str,
    dry_run: bool,
    mode_uji_sintetis: bool,
    expected_hashes: Optional[Mapping[str, str]],
    firms_api_key: Optional[str],
    firms_opener: Optional[Callable[..., Any]],
    repo_root: Path,
) -> Dict[str, Any]:
    # 1. WAJIB verifikasi SHA-256 artefak beku di awal setiap proses
    beku = verifikasi_integritas_masukan_beku(dd, expected_hashes=expected_hashes)

    yyyy, mm, dd_s = run_date.split("-")
    normal_dir = skor_root / yyyy / mm
    normal_gz = normal_dir / f"skor_kerawanan_{yyyy}{mm}{dd_s}_{run_cycle}.json.gz"
    normal_meta = normal_dir / f"skor_kerawanan_{yyyy}{mm}{dd_s}_{run_cycle}.meta.json"

    # 2. Penanganan append-only & hitung ulang tanpa menimpa
    if not hitung_ulang and normal_gz.exists():
        if not normal_meta.exists():
            raise RuntimeError(
                f"Berkas skor sudah ada tanpa metadata sidecar (dilarang menimpa): {normal_gz}"
            )
        meta_lama = json.loads(normal_meta.read_text(encoding="utf-8"))
        sha_lama = hitung_sha256_berkas(normal_gz)
        if sha_lama != meta_lama.get("sha256_gz"):
            raise RuntimeError(
                f"PELANGGARAN INTEGRITAS berkas skor lama (dilarang menimpa): {normal_gz} "
                f"diharapkan {meta_lama.get('sha256_gz')}, aktual {sha_lama}"
            )
        return {
            "status": "SUDAH_ADA_TERVERIFIKASI",
            "run_date": run_date,
            "run_cycle": run_cycle,
            "skor_path": str(normal_gz),
            "sha256_gz": sha_lama,
        }

    # 3. Kumpulkan cuaca run t + 13 hari sebelumnya (WAJIB tercantum & lolos SHA-256 di manifes)
    cuaca = kumpulkan_cuaca_run_dan_13h(run_date, dd, beku["grid"], run_cycle=run_cycle)
    if not cuaca["ok"]:
        if cuaca.get("bisa_menunggu") and not boleh_catat_celah_cuaca(run_date, now_cek_utc):
            d_t_obj = date.fromisoformat(run_date)
            batas_wib = datetime(
                d_t_obj.year, d_t_obj.month, d_t_obj.day,
                PEMICU_TERAKHIR_HARIAN_WIB_JAM, PEMICU_TERAKHIR_HARIAN_WIB_MENIT, 0,
                tzinfo=TZ_WIB,
            )
            return {
                "status": "MENUNGGU_ARSIP",
                "run_date": run_date,
                "run_cycle": run_cycle,
                "kode_alasan": cuaca["kode_alasan"],
                "rincian": cuaca["rincian"],
                "batas_pemicu_terakhir_wib": batas_wib.isoformat(),
                "waktu_cek_wib": now_cek_utc.astimezone(TZ_WIB).isoformat(),
            }
        celah_rec = {
            "recorded_utc": now_cek_utc.isoformat(),
            "run_date": run_date,
            "run_cycle": run_cycle,
            "status": "CELAH_SKOR_TANPA_BACKFILL",
            "kode_alasan": cuaca["kode_alasan"],
            "rincian": cuaca["rincian"],
            "versi_skrip": VERSI_SKRIP,
        }
        if not dry_run:
            _catat_jsonl(celah_path, celah_rec)
        return {"status": "GAGAL_DICATAT_SEBAGAI_CELAH", "celah": celah_rec}

    # 4. Kumpulkan riwayat titik api NRT [t-30, t-1]
    hp = ambil_riwayat_hotspot_nrt_30h(
        run_date=run_date,
        data_dir=dd,
        grid=beku["grid"],
        api_key=firms_api_key,
        opener=firms_opener,
    )
    if not hp["ok"]:
        celah_rec = {
            "recorded_utc": datetime.now(timezone.utc).isoformat(),
            "run_date": run_date,
            "run_cycle": run_cycle,
            "status": "CELAH_SKOR_TANPA_BACKFILL",
            "kode_alasan": hp["kode_alasan"],
            "rincian": hp["rincian"],
            "versi_skrip": VERSI_SKRIP,
        }
        if not dry_run:
            _catat_jsonl(celah_path, celah_rec)
        return {"status": "GAGAL_DICATAT_SEBAGAI_CELAH", "celah": celah_rec}

    # 5. Hitung skor kontinu dan kelas (TANPA metrik evaluasi)
    hitung = hitung_skor_dan_kelas_4_horizon(
        run_date=run_date,
        grid=beku["grid"],
        sel_valid_permanen=beku["sel_valid_permanen"],
        param_beku=beku["param_beku"],
        kalibrasi_obj=beku["kalibrasi"],
        cuaca=cuaca,
        riwayat_hotspot_log1p=hp["riwayat_hotspot_log1p"],
    )

    if dry_run:
        return {
            "status": "DRY_RUN_SIAP",
            "run_date": run_date,
            "run_cycle": run_cycle,
            "dihitung_ulang": bool(hitung_ulang),
            "ringkasan_kelas": hitung["ringkasan_kelas"],
            "ringkasan_hotspot": hp["ringkasan_hotspot"],
            "sumber_13h_ringkas": {
                "arsip_penuh": sum(1 for x in cuaca["sumber_13h"] if x["sumber"] == "arsip_penuh"),
                "riwayat_h0": sum(1 for x in cuaca["sumber_13h"] if x["sumber"] == "riwayat_h0"),
            },
            "durasi_detik": round(time.perf_counter() - t0, 2),
        }

    now_utc = datetime.now(timezone.utc)
    if hitung_ulang:
        stamp = now_utc.strftime("%Y%m%dT%H%M%SZ")
        out_dir = skor_root / "dihitung_ulang" / yyyy / mm
        stem = f"skor_kerawanan_{yyyy}{mm}{dd_s}_{run_cycle}_ulang_{stamp}"
        # Pastikan tidak pernah menimpa walau dipanggil dua kali pada detik yang sama
        suffix_i = 1
        while (out_dir / f"{stem}.json.gz").exists():
            suffix_i += 1
            stem = f"skor_kerawanan_{yyyy}{mm}{dd_s}_{run_cycle}_ulang_{stamp}_{suffix_i}"
        out_gz = out_dir / f"{stem}.json.gz"
        out_meta = out_dir / f"{stem}.meta.json"
        jenis_manifes = "skor_dihitung_ulang_json_gz"
        jenis_meta = "skor_dihitung_ulang_meta_json"
    else:
        out_dir = normal_dir
        out_gz = normal_gz
        out_meta = normal_meta
        jenis_manifes = "skor_harian_json_gz"
        jenis_meta = "skor_harian_meta_json"

    deploy_commit = ambil_commit_deploy(repo_root)
    grid = beku["grid"]
    metadata = {
        "schema_version": SCHEMA_VERSION_SKOR,
        "versi_skrip": VERSI_SKRIP,
        "deploy_commit": deploy_commit,
        "waktu_hitung_utc": now_utc.isoformat(),
        "run_date": run_date,
        "run_cycle": run_cycle,
        "dihitung_ulang": bool(hitung_ulang),
        "alasan_hitung_ulang": alasan_hitung_ulang if hitung_ulang else None,
        "mode_uji_sintetis": bool(mode_uji_sintetis),
        "sumber_suhu_maks": "mx2t3_24_jam_penuh",
        "varian_terpilih_per_pulau": VARIAN_TERPILIH_WAJIB,
        "pembanding_global": "V0",
        "metrik_evaluasi_dihitung": False,
        "hash_masukan": {
            **beku["hashes"],
            "cuaca_run_t_npz": cuaca["run_t_sha256"],
            "firms_nrt_30h_csv_gabungan": hp["sha256_daftar_csv_gabungan"],
        },
        "riwayat_cuaca_13h_sumber": cuaca["sumber_13h"],
        "diambil_terlambat_cuaca_run_t": cuaca["run_t_meta_diambil_terlambat"],
        "cakupan_jam_mx2t3_h0_h3": cuaca["cakupan_jam_mx2t3"],
        "jendela_hotspot_nrt": {
            "produk": hp["produk"],
            "mulai": hp["jendela_mulai"],
            "akhir": hp["jendela_akhir"],
            "jumlah_request_api": hp["jumlah_request_api"],
            "jumlah_berkas_csv_cache": hp["jumlah_berkas_csv_cache"],
            **hp["ringkasan_hotspot"],
        },
        "kalibrasi_diterapkan": hitung["kalibrasi_diterapkan"],
        "ringkasan_kelas": hitung["ringkasan_kelas"],
        "durasi_detik": round(time.perf_counter() - t0, 2),
    }

    payload = {
        "metadata": metadata,
        "grid_sel": {
            "total_sel": TOTAL_SEL_DARAT_WAJIB,
            "total_valid_permanen": TOTAL_SEL_VALID_PERMANEN_WAJIB,
            "total_tidak_ada_data_permanen": TOTAL_SEL_DARAT_WAJIB - TOTAL_SEL_VALID_PERMANEN_WAJIB,
            "pulau": [PULAU_ID_KE_NAMA[int(x)] for x in grid["pulau_id"].tolist()],
            "lat": [round(float(x), 2) for x in grid["lat"].tolist()],
            "lon": [round(float(x), 2) for x in grid["lon"].tolist()],
            "valid_permanen": [bool(x) for x in beku["sel_valid_permanen"].tolist()],
        },
        "hasil_per_horizon": hitung["hasil_per_horizon"],
    }

    out_dir.mkdir(parents=True, exist_ok=True)
    tmp_gz = out_gz.with_name(out_gz.name + ".tmp")
    with tmp_gz.open("wb") as raw_f:
        with gzip.GzipFile(fileobj=raw_f, mode="wb") as gz_bin:
            gz_bin.write(json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))
        raw_f.flush()
        os.fsync(raw_f.fileno())
    os.replace(tmp_gz, out_gz)
    _fsync_dir(out_dir)

    sha_gz = hitung_sha256_berkas(out_gz)
    sz_gz = int(out_gz.stat().st_size)

    meta_sidecar = {
        **metadata,
        "skor_path": str(out_gz),
        "size_bytes_gz": sz_gz,
        "sha256_gz": sha_gz,
    }
    tmp_meta = out_meta.with_name(out_meta.name + ".tmp")
    with tmp_meta.open("w", encoding="utf-8") as mf:
        mf.write(json.dumps(meta_sidecar, indent=2, ensure_ascii=False))
        mf.flush()
        os.fsync(mf.fileno())
    os.replace(tmp_meta, out_meta)
    _fsync_dir(out_dir)

    sha_meta = hitung_sha256_berkas(out_meta)
    _catat_jsonl(
        manifes_path,
        {
            "recorded_utc": datetime.now(timezone.utc).isoformat(),
            "run_date": run_date,
            "run_cycle": run_cycle,
            "jenis": jenis_manifes,
            "dihitung_ulang": bool(hitung_ulang),
            "deploy_commit": deploy_commit,
            "versi_skrip": VERSI_SKRIP,
            "file_path": str(out_gz),
            "size_bytes": sz_gz,
            "sha256": sha_gz,
        },
    )
    _catat_jsonl(
        manifes_path,
        {
            "recorded_utc": datetime.now(timezone.utc).isoformat(),
            "run_date": run_date,
            "run_cycle": run_cycle,
            "jenis": jenis_meta,
            "dihitung_ulang": bool(hitung_ulang),
            "deploy_commit": deploy_commit,
            "versi_skrip": VERSI_SKRIP,
            "file_path": str(out_meta),
            "size_bytes": int(out_meta.stat().st_size),
            "sha256": sha_meta,
        },
    )

    return {
        "status": "BERHASIL_DIHITUNG_ULANG" if hitung_ulang else "BERHASIL",
        "run_date": run_date,
        "run_cycle": run_cycle,
        "dihitung_ulang": bool(hitung_ulang),
        "skor_path": str(out_gz),
        "meta_path": str(out_meta),
        "size_bytes_gz": sz_gz,
        "sha256_gz": sha_gz,
        "deploy_commit": deploy_commit,
        "ringkasan_kelas": hitung["ringkasan_kelas"],
        "durasi_detik": metadata["durasi_detik"],
    }


def jalankan_skor_terbaru(
    jumlah_hari: int = 3,
    data_dir: Optional[Path] = None,
    dry_run: bool = False,
    sekarang_utc: Optional[datetime] = None,
    lock_wait_detik: float = DEFAULT_LOCK_WAIT_DETIK,
    lock_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Mode timer idempoten: memeriksa N tanggal terakhir (maks 7) yang `>= 2026-12-31`.
    Jika belum mencapai `2026-12-31`, keluar bersih tanpa menulis celah palsu.
    Jika kunci `flock` arsip/skor tidak diperoleh dalam `lock_wait_detik`, mengembalikan
    status `MENUNGGU` (exit 0) sebelum pemicu terakhir 22:10 WIB, atau mencatat celah sesudahnya.
    """
    now_u = (sekarang_utc if sekarang_utc is not None else datetime.now(timezone.utc)).astimezone(timezone.utc)
    n = max(1, min(7, int(jumlah_hari)))
    menit = now_u.hour * 60 + now_u.minute
    tgl_akhir = now_u.date() if menit >= JAM_RILIS_00Z_UTC_MENIT else (now_u.date() - timedelta(days=1))
    kandidat = [
        (tgl_akhir - timedelta(days=off)).isoformat()
        for off in range(n - 1, -1, -1)
        if (tgl_akhir - timedelta(days=off)).isoformat() >= TANGGAL_MIN_SKORING_NYATA
    ]
    if not kandidat:
        return {
            "status": "MENUNGGU_TANGGAL_MULAI_2026_12_31",
            "waktu_jalan_utc": now_u.isoformat(),
            "jumlah_diperiksa": 0,
            "rincian": [],
        }

    dd = Path(data_dir) if data_dir else get_data_dir()
    eff_lock_path = Path(lock_path) if lock_path is not None else (dd / "kerawanan" / NAMA_BERKAS_KUNCI_FLOCK)
    celah_path = dd / DEFAULT_SUBDIR_ARSIP_SKOR / "celah_skor.jsonl"
    lock_fh = _peroleh_kunci_flock(eff_lock_path, wait_detik=lock_wait_detik)
    if lock_fh is None:
        now_eff = now_u if sekarang_utc is not None else datetime.now(timezone.utc)
        res_busy = _tangani_flock_sibuk(
            run_date=kandidat[-1],
            run_cycle=DEFAULT_RUN_CYCLE,
            lock_path=eff_lock_path,
            lock_wait_detik=lock_wait_detik,
            celah_path=celah_path,
            now_cek_utc=now_eff,
            dry_run=dry_run,
        )
        if res_busy["status"] == "MENUNGGU":
            return {
                **res_busy,
                "waktu_jalan_utc": now_eff.isoformat(),
                "tanggal_diperiksa": kandidat,
            }
        return {
            "status": "SELESAI_DENGAN_CELAH",
            "waktu_jalan_utc": now_eff.isoformat(),
            "tanggal_diperiksa": kandidat,
            "jumlah_menunggu_arsip": 0,
            "jumlah_gagal_atau_celah": 1,
            "rincian": [res_busy],
        }

    try:
        rincian: List[Dict[str, Any]] = []
        n_gagal = 0
        n_menunggu = 0
        for tgl in kandidat:
            res = jalankan_skoring_satu_tanggal(
                run_date=tgl,
                data_dir=dd,
                dry_run=dry_run,
                sekarang_utc=now_u,
                lock_sudah_dipegang=True,
            )
            rincian.append(res)
            st = res.get("status")
            if st in ("MENUNGGU_ARSIP", "MENUNGGU"):
                n_menunggu += 1
            elif st not in ("BERHASIL", "SUDAH_ADA_TERVERIFIKASI", "DRY_RUN_SIAP"):
                n_gagal += 1
        if n_gagal > 0:
            status_akhir = "SELESAI_DENGAN_CELAH"
        elif n_menunggu == len(kandidat):
            status_akhir = "MENUNGGU_ARSIP"
        else:
            status_akhir = "SELESAI"
        return {
            "status": status_akhir,
            "waktu_jalan_utc": now_u.isoformat(),
            "tanggal_diperiksa": kandidat,
            "jumlah_menunggu_arsip": n_menunggu,
            "jumlah_gagal_atau_celah": n_gagal,
            "rincian": rincian,
        }
    finally:
        try:
            fcntl.flock(lock_fh.fileno(), fcntl.LOCK_UN)
        finally:
            lock_fh.close()


def verifikasi_manifes_skor(manifes_path: Path) -> Dict[str, Any]:
    if not manifes_path.exists():
        return {"jumlah_entri": 0, "lulus": 0, "gagal": 0, "rincian_gagal": []}
    total = lulus = gagal = 0
    rincian_gagal: List[Dict[str, Any]] = []
    for ln in manifes_path.read_text(encoding="utf-8").splitlines():
        if not ln.strip():
            continue
        rec = json.loads(ln)
        total += 1
        fp = Path(rec["file_path"])
        if not fp.exists():
            gagal += 1
            rincian_gagal.append({"file_path": str(fp), "alasan": "BERKAS_HILANG"})
            continue
        actual = hitung_sha256_berkas(fp)
        if actual != rec["sha256"]:
            gagal += 1
            rincian_gagal.append(
                {"file_path": str(fp), "alasan": "SHA256_TIDAK_COCOK", "diharapkan": rec["sha256"], "aktual": actual}
            )
        else:
            lulus += 1
    return {"jumlah_entri": total, "lulus": lulus, "gagal": gagal, "rincian_gagal": rincian_gagal}


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Skoring prospektif harian Indeks Kerawanan Api v2 (Tahap K3c; tanpa metrik evaluasi)."
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_skor = sub.add_parser("skor", help="Jalankan skoring prospektif untuk satu tanggal t >= 2026-12-31.")
    p_skor.add_argument("--run-date", required=True, help="Tanggal run UTC YYYY-MM-DD (>= 2026-12-31).")
    p_skor.add_argument("--data-dir", type=Path, default=None)
    p_skor.add_argument("--hitung-ulang", action="store_true", help="Tulis ke folder dihitung_ulang/ tanpa menimpa.")
    p_skor.add_argument("--alasan", default="hitung_ulang_manual", help="Alasan tertulis saat --hitung-ulang.")
    p_skor.add_argument("--dry-run", action="store_true")
    p_skor.add_argument("--lock-wait-detik", type=float, default=DEFAULT_LOCK_WAIT_DETIK, help="Batas tunggu kunci flock detik (default 7200).")
    p_skor.add_argument("--lock-path", type=Path, default=None, help="Jalur berkas kunci flock (default: UPWIND_DATA_DIR/kerawanan/.kerawanan_arsip_skor.lock).")

    p_auto = sub.add_parser("skor-terbaru", help="Mode timer idempoten untuk N tanggal terakhir (>= 2026-12-31).")
    p_auto.add_argument("--jumlah-hari", type=int, default=3)
    p_auto.add_argument("--data-dir", type=Path, default=None)
    p_auto.add_argument("--dry-run", action="store_true")
    p_auto.add_argument("--lock-wait-detik", type=float, default=DEFAULT_LOCK_WAIT_DETIK, help="Batas tunggu kunci flock detik (default 7200).")
    p_auto.add_argument("--lock-path", type=Path, default=None, help="Jalur berkas kunci flock (default: UPWIND_DATA_DIR/kerawanan/.kerawanan_arsip_skor.lock).")

    p_ver = sub.add_parser("verifikasi-manifes", help="Verifikasi 100%% SHA-256 manifest_sha256_skor.jsonl.")
    p_ver.add_argument("--data-dir", type=Path, default=None)

    args = parser.parse_args(argv)
    if args.cmd == "verifikasi-manifes":
        dd = Path(args.data_dir) if args.data_dir else get_data_dir()
        res = verifikasi_manifes_skor(dd / DEFAULT_SUBDIR_ARSIP_SKOR / "manifest_sha256_skor.jsonl")
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0 if res["gagal"] == 0 else 1

    if args.cmd == "skor":
        res = jalankan_skoring_satu_tanggal(
            run_date=str(args.run_date),
            data_dir=args.data_dir,
            hitung_ulang=bool(args.hitung_ulang),
            alasan_hitung_ulang=str(args.alasan),
            dry_run=bool(args.dry_run),
            lock_wait_detik=float(args.lock_wait_detik),
            lock_path=args.lock_path,
        )
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0 if res.get("status") in ("BERHASIL", "BERHASIL_DIHITUNG_ULANG", "SUDAH_ADA_TERVERIFIKASI", "DRY_RUN_SIAP", "MENUNGGU_ARSIP", "MENUNGGU") else 2

    if args.cmd == "skor-terbaru":
        res = jalankan_skor_terbaru(
            jumlah_hari=int(args.jumlah_hari),
            data_dir=args.data_dir,
            dry_run=bool(args.dry_run),
            lock_wait_detik=float(args.lock_wait_detik),
            lock_path=args.lock_path,
        )
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0 if res.get("status") in ("SELESAI", "MENUNGGU_ARSIP", "MENUNGGU", "MENUNGGU_TANGGAL_MULAI_2026_12_31") else 2

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
