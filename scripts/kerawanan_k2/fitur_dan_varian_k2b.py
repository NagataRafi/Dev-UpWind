# -*- coding: utf-8 -*-
"""
Pembangunan fitur fisik, normalisasi p01-p99, pelatihan bobot non-negatif L2-simplex,
varian pra-registrasi V0..V4, dan baseline B1/B2/B3_pers7 tahap K2b sesuai Protokol
PRIMER v2.0.0 TERKUNCI (HANYA periode pengembangan 2018-12-01..2025-12-31).

Pengaman keras:
- Seluruh fungsi memvalidasi tanggal <= TANGGAL_MAKS_PENGEMBANGAN (2025-12-31).
- Seluruh parameter normalisasi, ambang kelas p50/p80, bobot V2/V3/V4, dan klimatologi B2
  dipelajari HANYA dari jendela latih lipatan (menolak keras kebocoran tanggal validasi).
- Sel tidak_ada_data (mis. 179 sel pantai NaN dan 2025-12-31 hujan NaN) tetap NaN dan
  tidak diisi nol.
- Gerbang IZINKAN_EVAL_UJI_SATU_KALI tetap False.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np
from scipy.optimize import minimize

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.kerawanan_k2.grid_darat_v2 import PULAU_URUTAN
from scripts.kerawanan_k2.pengaman_k2a import (
    TANGGAL_MAKS_PENGEMBANGAN,
    validasi_tanggal_pengembangan,
)

KOMPONEN_URUTAN_V2: Tuple[str, ...] = (
    "defisit_hujan",     # 0: hujan_14h_mm (dibalik)
    "cdd",               # 1: cdd_hari
    "kekeringan_tanah",  # 2: soil_moisture_0_7cm_m3m3 (dibalik)
    "suhu_maks",         # 3: suhu_maks_c
    "riwayat_hotspot",   # 4: hotspot_30h_log1p
)
KOMPONEN_DIBALIK: Tuple[bool, ...] = (True, False, True, False, False)
VARIAN_URUTAN: Tuple[str, ...] = ("V0", "V1", "V2", "V3", "V4")
BASELINE_URUTAN: Tuple[str, ...] = ("B1", "B2", "B3_pers7")
HORIZON_URUTAN: Tuple[int, ...] = (0, 1, 2, 3)

# Konstanta pra-komitmen konservatif untuk regularisasi L2 V2/V3/V4 (tidak disetel pasca-hasil)
L2_LAMBDA_SIMPLEX_DEFAULT = 0.01


def hitung_hujan_14h_dan_cdd_matriks(
    hujan_mm: np.ndarray,
    jendela_hari: int = 14,
    ambang_hujan_mm: float = 1.0,
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Menghitung `hujan_14h_mm` (jumlah 14 hari [d-13..d]) dan `cdd_hari` (hari berturut-turut
    < ambang_hujan_mm mundur dari d maks 14 hari) secara vektor untuk matriks `(T, N)`.
    Identik dengan aturan `pipeline/kerawanan.py::hitung_defisit_dan_cdd`:
    - Jika ada NaN dalam 14 hari -> `hujan_14h_mm = NaN`.
    - Untuk CDD, jika hari hujan >= 1,0 mm ditemui sebelum NaN -> hitung hari kering sampai hari itu;
      jika NaN ditemui lebih dulu -> `NaN`.
    """
    t_len, n_sel = hujan_mm.shape
    w = int(jendela_hari)
    h14 = np.full((t_len, n_sel), np.nan, dtype=np.float32)
    cdd = np.full((t_len, n_sel), np.nan, dtype=np.float32)

    # 1. Rolling 14-day sum dengan pelacakan NaN eksak
    finite = np.isfinite(hujan_mm)
    vals0 = np.where(finite, hujan_mm.astype(np.float64), 0.0)
    csum = np.vstack([np.zeros((1, n_sel), dtype=np.float64), np.cumsum(vals0, axis=0)])
    ccnt = np.vstack([np.zeros((1, n_sel), dtype=np.int32), np.cumsum(finite.astype(np.int32), axis=0)])

    if t_len >= w:
        s14 = csum[w:] - csum[:-w]
        c14 = ccnt[w:] - ccnt[:-w]
        h14[w - 1 :] = np.where(c14 == w, s14, np.nan).astype(np.float32)

    # 2. CDD vektor (14 langkah ke belakang, O(14 * T * N))
    for d in range(w - 1, t_len):
        cur_cdd = np.zeros(n_sel, dtype=np.float32)
        stopped = np.zeros(n_sel, dtype=np.bool_)
        has_nan = np.zeros(n_sel, dtype=np.bool_)
        for k in range(w):
            v = hujan_mm[d - k]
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
        cdd[d] = cur_cdd

    return h14, cdd


def hitung_kernel_spasial_waktu_hotspot(
    hotspot_count: np.ndarray,
    lat: np.ndarray,
    lon: np.ndarray,
    jendela_hari: int,
    radius_sel: int,
) -> np.ndarray:
    """
    Menghitung `log1p(sum)` jumlah titik api pada jendela waktu STRICT `< t` (`[t - jendela_hari, t - 1]`)
    dan kotak spasial `(2*radius_sel + 1) x (2*radius_sel + 1)` pada kisi 0,10 deg.
    - Untuk `riwayat_hotspot` (PRIMER): `jendela_hari=30, radius_sel=3` (kotak `7x7` = `0,70 x 0,70 deg`).
    - Untuk `B3_pers7` (PRIMER): `jendela_hari=7, radius_sel=1` (kotak `3x3` = `0,30 x 0,30 deg`).
    Hari `t < jendela_hari` bernilai `NaN` (tidak diisi nol).
    Menggunakan scatter ke kisi 2D regular 0,10 deg + jumlah kotak integral 2D (eksak, < 1 detik).
    """
    t_len, n_sel = hotspot_count.shape
    w = int(jendela_hari)
    rad = int(radius_sel)

    # 1. Jumlah temporal ketat [t - w, t - 1]
    csum_t = np.vstack(
        [np.zeros((1, n_sel), dtype=np.int32), np.cumsum(hotspot_count.astype(np.int32), axis=0)]
    )
    # Untuk indeks t >= w: jumlah pada [t-w, t-1] = csum_t[t] - csum_t[t - w]
    temp_sum = np.zeros((t_len, n_sel), dtype=np.int32)
    if t_len > w:
        temp_sum[w:] = csum_t[w:t_len] - csum_t[0 : t_len - w]

    # 2. Konvolusi kotak 2D eksak di atas kisi 0,10 deg (memanfaatkan integral image 2D)
    lat_i = np.round(lat * 10.0).astype(np.int32)
    lon_i = np.round(lon * 10.0).astype(np.int32)
    r_min, c_min = int(np.min(lat_i)), int(np.min(lon_i))
    rows = lat_i - r_min
    cols = lon_i - c_min
    h_grid = int(np.max(rows)) + 1
    w_grid = int(np.max(cols)) + 1

    # Padding sebesar rad di semua sisi agar jendela (2*rad+1) tidak keluar batas
    pad = rad
    grid_h = h_grid + 2 * pad
    grid_w = w_grid + 2 * pad
    r_p = rows + pad
    c_p = cols + pad
    r0, r1 = r_p - rad, r_p + rad + 1
    c0, c1 = c_p - rad, c_p + rad + 1

    hasil = np.full((t_len, n_sel), np.nan, dtype=np.float32)
    grid_buf = np.zeros((grid_h, grid_w), dtype=np.int32)
    ii_buf = np.zeros((grid_h + 1, grid_w + 1), dtype=np.int32)

    for t in range(w, t_len):
        grid_buf.fill(0)
        grid_buf[r_p, c_p] = temp_sum[t]
        np.cumsum(grid_buf, axis=0, out=ii_buf[1:, 1:])
        np.cumsum(ii_buf[1:, 1:], axis=1, out=ii_buf[1:, 1:])
        box_sum = ii_buf[r1, c1] - ii_buf[r0, c1] - ii_buf[r1, c0] + ii_buf[r0, c0]
        hasil[t] = np.log1p(box_sum.astype(np.float64)).astype(np.float32)

    return hasil


def bangun_fitur_mentah_k2b(
    tanggal: Sequence[str],
    pulau_id: np.ndarray,
    lat: np.ndarray,
    lon: np.ndarray,
    hujan_mm: np.ndarray,
    tmax_c: np.ndarray,
    sm_mean_m3m3: np.ndarray,
    hotspot_count: np.ndarray,
) -> Dict[str, Any]:
    """
    Membangun seluruh larik fitur mentah K2b untuk periode pengembangan 2018-12-01..2025-12-31.
    Menolak keras setiap tanggal > TANGGAL_MAKS_PENGEMBANGAN.
    """
    for t in tanggal:
        validasi_tanggal_pengembangan(t, konteks="bangun_fitur_mentah_k2b")

    hujan_14h, cdd_hari = hitung_hujan_14h_dan_cdd_matriks(hujan_mm, jendela_hari=14, ambang_hujan_mm=1.0)
    hp_30h_t = hitung_kernel_spasial_waktu_hotspot(hotspot_count, lat, lon, jendela_hari=30, radius_sel=3)
    b3_pers7_t = hitung_kernel_spasial_waktu_hotspot(hotspot_count, lat, lon, jendela_hari=7, radius_sel=1)
    y_bin = (hotspot_count >= 1).astype(np.int8)

    # Masker sel yang memiliki data ERA5-Land (mengeluarkan 179 sel pantai/air permanen)
    sel_valid_permanen = np.any(np.isfinite(sm_mean_m3m3), axis=0) & np.any(np.isfinite(tmax_c), axis=0)

    return {
        "tanggal": np.asarray(tanggal, dtype="U10"),
        "tahun": np.array([int(str(t)[:4]) for t in tanggal], dtype=np.int32),
        "bulan": np.array([int(str(t)[5:7]) for t in tanggal], dtype=np.int32),
        "pulau_id": np.asarray(pulau_id, dtype=np.int8),
        "lat": np.asarray(lat, dtype=np.float64),
        "lon": np.asarray(lon, dtype=np.float64),
        "hujan_14h_mm": hujan_14h,
        "cdd_hari": cdd_hari,
        "soil_moisture_0_7cm_m3m3": sm_mean_m3m3.astype(np.float32),
        "suhu_maks_c": tmax_c.astype(np.float32),
        "hotspot_30h_log1p_t": hp_30h_t,
        "b3_pers7_t": b3_pers7_t,
        "y_bin": y_bin,
        "sel_valid_permanen": sel_valid_permanen,
    }


def _ambil_matriks_5_fitur_untuk_indeks(
    fitur: Mapping[str, Any],
    day_indices: np.ndarray,
    sel_indices: np.ndarray,
    horizon: int,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Mengambil 5 fitur mentah untuk pasangan `(day_indices, sel_indices)` pada horizon `h`:
    - Cuaca target pada hari `d = day_indices`
    - Riwayat hotspot 30 hari pada tanggal terbit `t = d - h` (ketat `< t`, tanpa kebocoran!)
    Mengembalikan `(X_5, y, valid_mask)` dengan shape `X_5 = (M, 5)`, `y = (M,)`, `valid_mask = (M,)`.
    """
    h = int(horizon)
    if h not in HORIZON_URUTAN:
        raise ValueError(f"Horizon tidak valid: {h}")
    d_idx = np.asarray(day_indices, dtype=np.int64)
    t_idx = d_idx - h
    if np.any(t_idx < 0):
        raise ValueError("Indeks tanggal terbit t = d - h negatif.")

    # Pengaman tanggal keras
    tgl_arr = fitur["tanggal"]
    validasi_tanggal_pengembangan(str(tgl_arr[int(np.max(d_idx))]), konteks=f"ambil_fitur:h{h}")

    f0 = fitur["hujan_14h_mm"][d_idx][:, sel_indices].ravel()
    f1 = fitur["cdd_hari"][d_idx][:, sel_indices].ravel()
    f2 = fitur["soil_moisture_0_7cm_m3m3"][d_idx][:, sel_indices].ravel()
    f3 = fitur["suhu_maks_c"][d_idx][:, sel_indices].ravel()
    f4 = fitur["hotspot_30h_log1p_t"][t_idx][:, sel_indices].ravel()
    y = fitur["y_bin"][d_idx][:, sel_indices].ravel()

    X = np.column_stack([f0, f1, f2, f3, f4]).astype(np.float32)
    valid = np.all(np.isfinite(X), axis=1)
    return X, y, valid


def hitung_param_norm_p01_p99(X: np.ndarray, valid_mask: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """Menghitung kuantil p01 dan p99 untuk 5 fitur dari baris valid saja."""
    Xv = X[valid_mask]
    if Xv.shape[0] < 10:
        raise ValueError("Sampel valid terlalu sedikit untuk menghitung p01-p99.")
    p01 = np.quantile(Xv, 0.01, axis=0).astype(np.float64)
    p99 = np.quantile(Xv, 0.99, axis=0).astype(np.float64)
    return p01, p99


def terapkan_norm_5_fitur(X: np.ndarray, p01: np.ndarray, p99: np.ndarray) -> np.ndarray:
    """Menormalisasi 5 fitur ke [0, 1] dengan membalik defisit_hujan (0) dan kekeringan_tanah (2)."""
    out = np.empty_like(X, dtype=np.float32)
    for k in range(5):
        span = float(p99[k] - p01[k])
        if span <= 0.0:
            out[:, k] = np.where(np.isfinite(X[:, k]), 0.0, np.nan)
        elif KOMPONEN_DIBALIK[k]:
            out[:, k] = np.clip((p99[k] - X[:, k]) / span, 0.0, 1.0)
        else:
            out[:, k] = np.clip((X[:, k] - p01[k]) / span, 0.0, 1.0)
    return out


def fit_bobot_simplex_l2(
    X_norm: np.ndarray,
    y: np.ndarray,
    l2_lambda: float = L2_LAMBDA_SIMPLEX_DEFAULT,
) -> np.ndarray:
    """
    Melatih regresi logistik non-negatif berregularisasi L2:
      min_{b in R, w >= 0} mean(BCE(b + X w, y)) + 0.5 * l2_lambda * ||w||_2^2
    lalu memproyeksikan w ke simplex (w_i >= 0, sum w_i = 1).
    Bila sum(w) <= 1e-9, kembali ke bobot sama rata 0,20.
    """
    X32 = np.asarray(X_norm, dtype=np.float32)
    y32 = np.asarray(y, dtype=np.float32)
    n = X32.shape[0]
    if n < 20 or float(np.sum(y32, dtype=np.float64)) < 2.0 or float(np.sum(1.0 - y32, dtype=np.float64)) < 2.0:
        return np.full(5, 0.20, dtype=np.float64)

    p_base = float(np.clip(np.mean(y32, dtype=np.float64), 1e-6, 1.0 - 1e-6))
    b0 = math.log(p_base / (1.0 - p_base))
    theta0 = np.array([b0, 0.2, 0.2, 0.2, 0.2, 0.2], dtype=np.float64)
    lam = float(l2_lambda)
    inv_n = 1.0 / float(n)

    def _obj_dan_grad(theta: np.ndarray) -> Tuple[float, np.ndarray]:
        b = float(theta[0])
        w = theta[1:].astype(np.float64)
        z = (X32 @ w.astype(np.float32)) + np.float32(b)
        z_clip = np.clip(z, -30.0, 30.0)
        # Stable mean(log(1 + exp(z)) - y * z)
        loss_vec = np.logaddexp(np.float32(0.0), z_clip) - y32 * z_clip
        loss_bce = float(np.mean(loss_vec, dtype=np.float64))
        loss = loss_bce + 0.5 * lam * float(np.dot(w, w))
        # Stable sigmoid
        p = np.float32(1.0) / (np.float32(1.0) + np.exp(-z_clip))
        diff = p - y32
        grad_b = float(np.sum(diff, dtype=np.float64)) * inv_n
        grad_w = (X32.T @ diff).astype(np.float64) * inv_n + lam * w
        return loss, np.concatenate(([grad_b], grad_w))

    bounds = [(None, None)] + [(0.0, None)] * 5
    res = minimize(
        _obj_dan_grad,
        theta0,
        method="L-BFGS-B",
        jac=True,
        bounds=bounds,
        options={"ftol": 1e-7, "maxiter": 60},
    )
    w_raw = np.maximum(0.0, res.x[1:])
    s = float(np.sum(w_raw))
    if not math.isfinite(s) or s <= 1e-9:
        return np.full(5, 0.20, dtype=np.float64)
    return (w_raw / s).astype(np.float64)


def fit_klimatologi_b2_laplace(
    y_latih: np.ndarray,
    bulan_latih: np.ndarray,
    alpha: float = 0.5,
) -> np.ndarray:
    """
    Menghitung B2 = P(y=1 | cell, bulan) HANYA dari data latih dengan penghalusan Laplace ringan:
      (sum_pos + alpha) / (n_obs + 2 * alpha)  (alpha=0,5 -> +0,5 / +1,0).
    Mengembalikan array shape `(12, n_sel)` untuk bulan 1..12 (indeks 0..11).
    """
    n_sel = y_latih.shape[1]
    b2 = np.full((12, n_sel), 0.5, dtype=np.float32)
    a = float(alpha)
    for m in range(1, 13):
        mask = bulan_latih == m
        n_m = int(np.sum(mask))
        if n_m > 0:
            pos_m = np.sum(y_latih[mask], axis=0, dtype=np.float64)
            b2[m - 1] = ((pos_m + a) / (float(n_m) + 2.0 * a)).astype(np.float32)
    return b2


def latih_semua_model_satu_lipatan(
    fitur: Mapping[str, Any],
    latih_day_indices: np.ndarray,
    val_day_indices: np.ndarray,
    l2_lambda: float = L2_LAMBDA_SIMPLEX_DEFAULT,
) -> Dict[str, Any]:
    """
    Melatih parameter V0..V4 dan B1/B2/B3_pers7 HANYA pada `latih_day_indices` (menolak keras
    jika ada tumpang tindih dengan `val_day_indices` atau tanggal > 2025-12-31).
    """
    tgl_arr = fitur["tanggal"]
    latih_idx = np.asarray(latih_day_indices, dtype=np.int64)
    val_idx = np.asarray(val_day_indices, dtype=np.int64)
    if np.intersect1d(latih_idx, val_idx).size > 0:
        raise ValueError("[ANTI_KEBOCORAN] Tumpang tindih indeks tanggal antara latih dan validasi!")
    for idx_check in (int(np.min(latih_idx)), int(np.max(latih_idx)), int(np.min(val_idx)), int(np.max(val_idx))):
        validasi_tanggal_pengembangan(str(tgl_arr[idx_check]), konteks="latih_satu_lipatan")

    sel_valid = fitur["sel_valid_permanen"]
    pulau_id = fitur["pulau_id"]
    bulan_arr = fitur["bulan"]
    sel_all_valid = np.nonzero(sel_valid)[0]

    # 1. V0: normalisasi p01-p99 dan ambang kelas p50/p80 GABUNGAN 3 pulau (h=0 latih)
    X_all, _y_all, m_all = _ambil_matriks_5_fitur_untuk_indeks(fitur, latih_idx, sel_all_valid, horizon=0)
    p01_v0, p99_v0 = hitung_param_norm_p01_p99(X_all, m_all)
    X_all_n = terapkan_norm_5_fitur(X_all[m_all], p01_v0, p99_v0)
    skor_v0_latih = np.mean(X_all_n, axis=1)
    ambang_v0 = {
        "sedang_min": float(np.quantile(skor_v0_latih, 0.50)),
        "tinggi_min": float(np.quantile(skor_v0_latih, 0.80)),
    }
    del X_all, X_all_n, skor_v0_latih

    # 2. Parameter per pulau untuk V1, V2, V3, V4, B1, B2
    per_pulau: Dict[str, Any] = {}
    bulan_latih_hari = bulan_arr[latih_idx]
    mask_kemarau_hari = np.isin(bulan_latih_hari, [6, 7, 8, 9, 10])
    mask_basah_hari = ~mask_kemarau_hari

    for pid, p_name in enumerate(PULAU_URUTAN):
        sel_p = np.nonzero(sel_valid & (pulau_id == pid))[0]
        n_sel_p = int(sel_p.size)
        X_p, y_p, m_p = _ambil_matriks_5_fitur_untuk_indeks(fitur, latih_idx, sel_p, horizon=0)

        # V1: normalisasi per pulau, bobot sama 0,20
        p01_p, p99_p = hitung_param_norm_p01_p99(X_p, m_p)
        X_pn = terapkan_norm_5_fitur(X_p, p01_p, p99_p)
        skor_v1 = np.mean(X_pn[m_p], axis=1)
        ambang_v1 = {
            "sedang_min": float(np.quantile(skor_v1, 0.50)),
            "tinggi_min": float(np.quantile(skor_v1, 0.80)),
        }

        # V2: V1 + bobot non-negatif L2-simplex per pulau
        w_v2 = fit_bobot_simplex_l2(X_pn[m_p], y_p[m_p], l2_lambda=l2_lambda)
        skor_v2 = X_pn[m_p] @ w_v2.astype(np.float32)
        ambang_v2 = {
            "sedang_min": float(np.quantile(skor_v2, 0.50)),
            "tinggi_min": float(np.quantile(skor_v2, 0.80)),
        }

        # V3: V2 + bobot terpisah musim kemarau (Jun-Okt) vs basah (Nov-Mei)
        row_kemarau = np.repeat(mask_kemarau_hari, n_sel_p)
        row_basah = np.repeat(mask_basah_hari, n_sel_p)
        w_v3_kem = fit_bobot_simplex_l2(X_pn[m_p & row_kemarau], y_p[m_p & row_kemarau], l2_lambda=l2_lambda)
        w_v3_bas = fit_bobot_simplex_l2(X_pn[m_p & row_basah], y_p[m_p & row_basah], l2_lambda=l2_lambda)
        skor_v3_all = np.where(
            row_kemarau,
            X_pn @ w_v3_kem.astype(np.float32),
            X_pn @ w_v3_bas.astype(np.float32),
        )
        ambang_v3 = {
            "sedang_min": float(np.quantile(skor_v3_all[m_p], 0.50)),
            "tinggi_min": float(np.quantile(skor_v3_all[m_p], 0.80)),
        }

        # V4: anomali cuaca per pulau-bulan (komponen cuaca 0..3 per bulan, riwayat_hotspot 4 per pulau)
        p01_bln = np.zeros((12, 5), dtype=np.float64)
        p99_bln = np.zeros((12, 5), dtype=np.float64)
        X_v4n = np.empty_like(X_pn, dtype=np.float32)
        X_v4n[:, 4] = X_pn[:, 4]  # riwayat_hotspot tetap normalisasi per pulau
        row_bulan = np.repeat(bulan_latih_hari, n_sel_p)
        for m_num in range(1, 13):
            rm = row_bulan == m_num
            rm_valid = rm & m_p
            if int(np.sum(rm_valid)) >= 10:
                p01_m, p99_m = hitung_param_norm_p01_p99(X_p, rm_valid)
            else:
                p01_m, p99_m = p01_p.copy(), p99_p.copy()
            # Ganti slot 4 dengan per-pulau
            p01_m[4] = p01_p[4]
            p99_m[4] = p99_p[4]
            p01_bln[m_num - 1] = p01_m
            p99_bln[m_num - 1] = p99_m
            X_v4n[rm] = terapkan_norm_5_fitur(X_p[rm], p01_m, p99_m)

        w_v4 = fit_bobot_simplex_l2(X_v4n[m_p], y_p[m_p], l2_lambda=l2_lambda)
        skor_v4 = X_v4n[m_p] @ w_v4.astype(np.float32)
        ambang_v4 = {
            "sedang_min": float(np.quantile(skor_v4, 0.50)),
            "tinggi_min": float(np.quantile(skor_v4, 0.80)),
        }

        # B2: klimatologi sel-bulan Laplace alpha=0,5
        y_latih_2d = fitur["y_bin"][latih_idx][:, sel_p]
        b2_tabel = fit_klimatologi_b2_laplace(y_latih_2d, bulan_latih_hari, alpha=0.5)

        per_pulau[p_name] = {
            "sel_indices": sel_p,
            "p01_per_pulau": p01_p,
            "p99_per_pulau": p99_p,
            "p01_per_bulan": p01_bln,
            "p99_per_bulan": p99_bln,
            "ambang_v1": ambang_v1,
            "w_v2": w_v2,
            "ambang_v2": ambang_v2,
            "w_v3_kemarau": w_v3_kem,
            "w_v3_basah": w_v3_bas,
            "ambang_v3": ambang_v3,
            "w_v4": w_v4,
            "ambang_v4": ambang_v4,
            "b2_tabel": b2_tabel,
        }
        del X_p, y_p, m_p, X_pn, X_v4n, skor_v1, skor_v2, skor_v3_all, skor_v4

    return {
        "p01_v0": p01_v0,
        "p99_v0": p99_v0,
        "ambang_v0": ambang_v0,
        "per_pulau": per_pulau,
        "l2_lambda": l2_lambda,
    }


def skor_semua_model_untuk_pulau_horizon(
    fitur: Mapping[str, Any],
    model_lipatan: Mapping[str, Any],
    pulau: str,
    day_indices: np.ndarray,
    horizon: int,
) -> Dict[str, Any]:
    """
    Menghitung skor semua 5 varian (V0..V4) dan 3 baseline (B1, B2, B3_pers7) beserta
    label biner `y` dan informasi baris valid pada `(pulau, day_indices, horizon)`.
    """
    d_idx = np.asarray(day_indices, dtype=np.int64)
    h = int(horizon)
    t_idx = d_idx - h
    mp = model_lipatan["per_pulau"][pulau]
    sel_p = mp["sel_indices"]
    n_sel_p = int(sel_p.size)

    X, y, valid = _ambil_matriks_5_fitur_untuk_indeks(fitur, d_idx, sel_p, horizon=h)
    b3_raw = fitur["b3_pers7_t"][t_idx][:, sel_p].ravel().astype(np.float32)
    valid &= np.isfinite(b3_raw)

    bulan_hari = fitur["bulan"][d_idx]
    tahun_hari = fitur["tahun"][d_idx]
    row_bulan = np.repeat(bulan_hari, n_sel_p)
    row_tahun = np.repeat(tahun_hari, n_sel_p)
    row_day_pos = np.repeat(np.arange(d_idx.size, dtype=np.int32), n_sel_p)
    row_cell_local = np.tile(np.arange(n_sel_p, dtype=np.int32), d_idx.size)
    row_kemarau = np.isin(row_bulan, [6, 7, 8, 9, 10])

    # V0
    X_v0n = terapkan_norm_5_fitur(X, model_lipatan["p01_v0"], model_lipatan["p99_v0"])
    s_v0 = np.mean(X_v0n, axis=1).astype(np.float32)

    # V1, V2, V3, B1
    X_pn = terapkan_norm_5_fitur(X, mp["p01_per_pulau"], mp["p99_per_pulau"])
    s_v1 = np.mean(X_pn, axis=1).astype(np.float32)
    s_v2 = (X_pn @ mp["w_v2"].astype(np.float32)).astype(np.float32)
    s_v3 = np.where(
        row_kemarau,
        X_pn @ mp["w_v3_kemarau"].astype(np.float32),
        X_pn @ mp["w_v3_basah"].astype(np.float32),
    ).astype(np.float32)
    s_b1 = X_pn[:, 4].astype(np.float32)
    s_b1_raw = X[:, 4].astype(np.float32)

    # V4
    X_v4n = np.empty_like(X_pn, dtype=np.float32)
    for m_num in range(1, 13):
        rm = row_bulan == m_num
        if np.any(rm):
            X_v4n[rm] = terapkan_norm_5_fitur(X[rm], mp["p01_per_bulan"][m_num - 1], mp["p99_per_bulan"][m_num - 1])
    s_v4 = (X_v4n @ mp["w_v4"].astype(np.float32)).astype(np.float32)

    # B2
    s_b2 = mp["b2_tabel"][row_bulan - 1, row_cell_local].astype(np.float32)

    # Saring hanya baris valid
    return {
        "y": y[valid],
        "day_pos": row_day_pos[valid],
        "day_idx": d_idx[row_day_pos[valid]],
        "cell_local": row_cell_local[valid],
        "tahun": row_tahun[valid],
        "bulan": row_bulan[valid],
        "skor": {
            "V0": s_v0[valid],
            "V1": s_v1[valid],
            "V2": s_v2[valid],
            "V3": s_v3[valid],
            "V4": s_v4[valid],
            "B1": s_b1[valid],
            "B1_raw": s_b1_raw[valid],
            "B2": s_b2[valid],
            "B3_pers7": b3_raw[valid],
        },
        "ambang": {
            "V0": model_lipatan["ambang_v0"],
            "V1": mp["ambang_v1"],
            "V2": mp["ambang_v2"],
            "V3": mp["ambang_v3"],
            "V4": mp["ambang_v4"],
        },
    }
