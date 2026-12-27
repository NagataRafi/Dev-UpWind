# -*- coding: utf-8 -*-
"""
Pemetaan deterministik sel analisis 0,10 deg ke sel CDS ERA5 single-levels 0,25 deg
(tanpa interpolasi spasial), sesuai Protokol Kerawanan Api v2 PRIMER (2.0.0-draft.4).

Aturan batas sel ERA5 0,25 deg:
- Pusat sel ERA5 berada pada kelipatan tepat 0,25 deg: (0,25 * i, 0,25 * j), i, j in Z.
- Cakupan satu sel ERA5 berpusat di c adalah interval setengah terbuka:
    [c - 0,125 deg, c + 0,125 deg)
  (tertutup di batas bawah selatan/barat, terbuka di batas atas utara/timur).
- Titik yang jatuh TEPAT di perbatasan (x = (m + 0,5) * 0,25, mis. 0,125 atau -0,125)
  dipetakan secara deterministik ke sel arah utara/timur (+inf), yakni:
    idx = floor((x + 0,125) / 0,25)
    c   = idx * 0,25
  dievaluasi dengan aritmetika desimal eksak agar bebas galat biner IEEE-754.
"""

from __future__ import annotations

import math
from decimal import Decimal
from typing import Dict, Sequence, Tuple

import numpy as np

RESOLUSI_ERA5_DEG = Decimal("0.25")
SETENGAH_SEL_ERA5_DEG = Decimal("0.125")


def _ke_decimal_eksak(nilai: float | int | str | Decimal) -> Decimal:
    if isinstance(nilai, Decimal):
        return nilai
    if isinstance(nilai, int):
        return Decimal(nilai)
    if isinstance(nilai, str):
        return Decimal(nilai.strip())
    # Pembulatan 9 digit desimal menghilangkan derau float biner seperti 0.30000000000000004
    return Decimal(f"{float(nilai):.9f}")


def petakan_koordinat_1d_ke_era5_025(nilai_deg: float | int | str | Decimal) -> float:
    """
    Memetakan satu koordinat lintang atau bujur (derajat) ke pusat sel ERA5 0,25 deg
    yang memuatnya secara deterministik tanpa interpolasi:
    interval sel [c - 0,125; c + 0,125), pecah seri perbatasan ke arah +inf (utara/timur).
    """
    d = _ke_decimal_eksak(nilai_deg)
    rasio = (d + SETENGAH_SEL_ERA5_DEG) / RESOLUSI_ERA5_DEG
    idx = math.floor(rasio)
    return float(Decimal(idx) * RESOLUSI_ERA5_DEG)


def petakan_sel_010_ke_era5_025(
    lat_deg: float | int | str | Decimal,
    lon_deg: float | int | str | Decimal,
) -> Tuple[float, float]:
    """
    Memetakan titik tengah sel analisis 0,10 deg (lat_deg, lon_deg) ke pusat sel
    CDS ERA5 single-levels 0,25 deg (lat_era5, lon_era5) yang memuatnya (tanpa interpolasi).
    """
    return (
        petakan_koordinat_1d_ke_era5_025(lat_deg),
        petakan_koordinat_1d_ke_era5_025(lon_deg),
    )


def petakan_daftar_sel_ke_indeks_grid_era5(
    titik_sel_010: Sequence[Tuple[float, float]],
    era5_lats: Sequence[float],
    era5_lons: Sequence[float],
    toleransi_deg: float = 1e-6,
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Memetakan daftar titik tengah sel 0,10 deg ke pasangan indeks (baris_lat, kolom_lon)
    pada larik koordinat grid ERA5 0,25 deg (era5_lats, era5_lons).
    Melempar ValueError jika pusat sel ERA5 target tidak ditemukan pada grid (di luar bbox).
    """
    lat_map: Dict[int, int] = {}
    for i, v in enumerate(era5_lats):
        k = int(round(float(v) * 100))
        if abs(float(v) - k / 100.0) > toleransi_deg:
            raise ValueError(f"Koordinat lintang ERA5 tidak pada kelipatan 0,25 deg: {v}")
        lat_map[k] = i

    lon_map: Dict[int, int] = {}
    for j, v in enumerate(era5_lons):
        k = int(round(float(v) * 100))
        if abs(float(v) - k / 100.0) > toleransi_deg:
            raise ValueError(f"Koordinat bujur ERA5 tidak pada kelipatan 0,25 deg: {v}")
        lon_map[k] = j

    rows = np.empty(len(titik_sel_010), dtype=np.int64)
    cols = np.empty(len(titik_sel_010), dtype=np.int64)
    for idx, (lat_t, lon_t) in enumerate(titik_sel_010):
        lat_e5, lon_e5 = petakan_sel_010_ke_era5_025(lat_t, lon_t)
        klat = int(round(lat_e5 * 100))
        klon = int(round(lon_e5 * 100))
        if klat not in lat_map or klon not in lon_map:
            raise ValueError(
                f"Sel target ERA5 0,25 deg ({lat_e5}, {lon_e5}) untuk titik ({lat_t}, {lon_t}) "
                "berada di luar cakupan grid ERA5 yang disediakan."
            )
        rows[idx] = lat_map[klat]
        cols[idx] = lon_map[klon]
    return rows, cols
