# -*- coding: utf-8 -*-
"""
Modul Navigasi & Rektifikasi Geostasioner AHI Himawari-8/9 (NumPy Murni).

Mengimplementasikan persamaan proyeksi geostasioner ternormalisasi (Normalized
Geostationary Projection) sesuai dokumen resmi:
- JMA Himawari Standard Data User's Guide (v1.3, 3 Juli 2017, Section 3):
  https://www.data.jma.go.jp/mscweb/en/himawari89/space_segment/hsd_sample/HS_D_users_guide_en_v13.pdf
- CGMS LRIT/HRIT Global Specification (Issue 2.8, 30 Okt 2013, Section 4.4.3.2):
  https://cgms-info.org/wp-content/uploads/2021/10/cgms-lrit-hrit-global-specification-(v2-8-of-30-oct-2013).pdf

Konvensi indeks:
- Di header HSD, COFF dan LOFF bernilai 1-berbasis (mis. 2750.5 untuk 5500 px).
- Fungsi di modul ini memakai indeks 0-berbasis pada `plane` (0..cols-1,
  0..lines-1), di mana line_abs = line_plane + line0 (line0 = seg_first_line - 1
  untuk segmen multi-bagian, atau 0 untuk full disk tunggal).
"""

import numpy as np


def latlon_ke_col_line(info: dict, lat, lon):
    """Memetakan koordinat geodetik (lat, lon) [derajat] -> (col_plane, line_plane, valid).

    Implementasi NumPy murni sesuai JMA HSD User's Guide / CGMS Section 4.4:
    1. Lintang geodetik -> lintang geosentrik (ellipsoid WGS84/GRS80 dari header).
    2. Radius geosentrik lokal r_e dan vektor pengamatan (r1, r2, r3) dari satelit.
    3. Sudut pandang (x_deg, y_deg) -> (col, line) 0-berbasis pada plane.
    """
    lat_arr = np.asarray(lat, dtype=np.float64)
    lon_arr = np.asarray(lon, dtype=np.float64)

    r_eq = float(info["a"]) * 1000.0
    r_pol = float(info["b"]) * 1000.0
    r_sat = float(info["dist_center"]) * 1000.0
    sub_lon = float(info["proj_sub_lon"])

    e2 = (r_eq * r_eq - r_pol * r_pol) / (r_eq * r_eq)
    rpol2_req2 = (r_pol * r_pol) / (r_eq * r_eq)

    phi = np.radians(lat_arr)
    lam = np.radians(lon_arr - sub_lon)

    phi_g = np.arctan(rpol2_req2 * np.tan(phi))
    cos_g = np.cos(phi_g)
    sin_g = np.sin(phi_g)
    r_e = r_pol / np.sqrt(1.0 - e2 * cos_g * cos_g)

    px = r_e * cos_g * np.cos(lam)
    py = r_e * cos_g * np.sin(lam)
    pz = r_e * sin_g

    # Vektor dari satelit S=(r_sat, 0, 0) ke titik permukaan P=(px, py, pz)
    r1 = r_sat - px
    r2 = -py
    r3 = pz

    # Uji visibilitas cakram bumi: P . (S - P) > 0
    vis = (px * r1 - py * py - pz * pz) > 0.0
    r_n = np.sqrt(r1 * r1 + r2 * r2 + r3 * r3)

    x_rad = np.arctan2(-r2, r1)
    y_rad = np.arcsin(np.clip(-r3 / np.maximum(r_n, 1e-12), -1.0, 1.0))

    x_deg = np.degrees(x_rad)
    y_deg = np.degrees(y_rad)

    cfac = float(info["cfac"])
    lfac = float(info["lfac"])
    coff = float(info["coff"])
    loff = float(info["loff"])
    line0 = float(info.get("line0") or 0.0)

    # Indeks 1-berbasis CGMS = COFF + x_deg * 2^-16 * CFAC; dikurangi 1 -> 0-berbasis
    col_0 = (coff - 1.0) + x_deg * cfac / 65536.0
    line_abs_0 = (loff - 1.0) + y_deg * lfac / 65536.0
    line_plane = line_abs_0 - line0

    valid = (
        vis
        & (col_0 >= 0.0)
        & (col_0 <= float(info["cols"]) - 1.0)
        & (line_plane >= 0.0)
        & (line_plane <= float(info["lines"]) - 1.0)
    )
    return col_0, line_plane, valid


def col_line_ke_latlon(info: dict, col, line):
    """Memetakan (col_plane, line_plane) [0-berbasis] -> (lat, lon, valid) [derajat].

    Implementasi vektorisasi proyeksi maju CGMS LRIT/HRIT Section 4.4.
    """
    col_arr = np.asarray(col, dtype=np.float64)
    line_arr = np.asarray(line, dtype=np.float64)

    r_eq = float(info["a"]) * 1000.0
    r_pol = float(info["b"]) * 1000.0
    h_sat = float(info["dist_center"]) * 1000.0
    sub_lon = float(info["proj_sub_lon"])

    cfac = float(info["cfac"])
    lfac = float(info["lfac"])
    coff = float(info["coff"])
    loff = float(info["loff"])
    line0 = float(info.get("line0") or 0.0)

    x_rad = np.radians((col_arr - (coff - 1.0)) * 65536.0 / cfac)
    y_rad = np.radians(((line_arr + line0) - (loff - 1.0)) * 65536.0 / lfac)

    cos_x = np.cos(x_rad)
    sin_x = np.sin(x_rad)
    cos_y = np.cos(y_rad)
    sin_y = np.sin(y_rad)

    req2_rpol2 = (r_eq * r_eq) / (r_pol * r_pol)
    a_coef = sin_x * sin_x + cos_x * cos_x * (cos_y * cos_y + req2_rpol2 * sin_y * sin_y)
    b_coef = -2.0 * h_sat * cos_x * cos_y
    c_coef = h_sat * h_sat - r_eq * r_eq

    disc = b_coef * b_coef - 4.0 * a_coef * c_coef
    valid = disc >= 0.0
    sd = np.sqrt(np.maximum(disc, 0.0))
    sn = (-b_coef - sd) / (2.0 * a_coef)

    s1 = h_sat - sn * cos_x * cos_y
    s2 = sn * sin_x * cos_y
    s3 = -sn * sin_y

    lon_rad = np.arctan2(s2, s1)
    lat_rad = np.arctan(req2_rpol2 * s3 / np.sqrt(np.maximum(s1 * s1 + s2 * s2, 1e-12)))

    lat = np.where(valid, np.degrees(lat_rad), np.nan)
    lon = np.where(valid, sub_lon + np.degrees(lon_rad), np.nan)
    return lat, lon, valid


def _sample_bilinear(plane: np.ndarray, col: np.ndarray, line: np.ndarray, valid: np.ndarray) -> np.ndarray:
    """Interpolasi bilinear NumPy murni pada koordinat kontinu (col, line)."""
    H_src, W_src = plane.shape
    c0 = np.floor(col).astype(np.int64)
    l0 = np.floor(line).astype(np.int64)
    dc = col - c0
    dl = line - l0

    c0_c = np.clip(c0, 0, W_src - 1)
    c1_c = np.clip(c0 + 1, 0, W_src - 1)
    l0_c = np.clip(l0, 0, H_src - 1)
    l1_c = np.clip(l0 + 1, 0, H_src - 1)

    v00 = plane[l0_c, c0_c].astype(np.float64)
    v01 = plane[l0_c, c1_c].astype(np.float64)
    v10 = plane[l1_c, c0_c].astype(np.float64)
    v11 = plane[l1_c, c1_c].astype(np.float64)

    w00 = (1.0 - dl) * (1.0 - dc)
    w01 = (1.0 - dl) * dc
    w10 = dl * (1.0 - dc)
    w11 = dl * dc

    out = w00 * v00 + w01 * v01 + w10 * v10 + w11 * v11
    return np.where(valid, out, np.nan).astype(np.float32)


def _sample_nearest(plane: np.ndarray, col: np.ndarray, line: np.ndarray, valid: np.ndarray) -> np.ndarray:
    """Sampling tetangga terdekat (nearest-neighbor) untuk kanal kategorikal/penjaga."""
    H_src, W_src = plane.shape
    ci = np.clip(np.round(col).astype(np.int64), 0, W_src - 1)
    li = np.clip(np.round(line).astype(np.int64), 0, H_src - 1)
    out = plane[li, ci].astype(np.float32)
    return np.where(valid, out, np.nan).astype(np.float32)


def resampel_ke_grid(
    info: dict,
    plane: np.ndarray,
    bbox: tuple,
    grid_shape: tuple,
    metode: str = "bilinear",
) -> np.ndarray:
    """Merectifikasi raster native (plane) ke grid lat/lon seragam (H_target, W_target).

    Pusat piksel grid target (r, c):
      lat[r] = latN - (r + 0.5) * (latN - latS) / H_target
      lon[c] = lonW + (c + 0.5) * (lonE - lonW) / W_target

    metode:
      - "nearest": tetangga terdekat (untuk data kategorikal)
      - "bilinear": interpolasi bilinear (untuk R10/R20)
      - "area" / "box": rata-rata sub-piksel 2x2 per sel grid target (untuk R05 0,5 km -> 1 km)
    """
    ltu, lsl, lob, lot = bbox
    H_t, W_t = grid_shape
    dlat = (ltu - lsl) / H_t
    dlon = (lot - lob) / W_t

    lats_1d = ltu - (np.arange(H_t, dtype=np.float64) + 0.5) * dlat
    lons_1d = lob + (np.arange(W_t, dtype=np.float64) + 0.5) * dlon
    lon_grid, lat_grid = np.meshgrid(lons_1d, lats_1d)

    if metode in ("area", "box"):
        # Sub-sampling 2x2 di dalam tiap sel 0,01 deg (~0,5 km per sub-titik)
        acc = np.zeros((H_t, W_t), dtype=np.float64)
        cnt = np.zeros((H_t, W_t), dtype=np.float64)
        for oy in (-0.25 * dlat, 0.25 * dlat):
            for ox in (-0.25 * dlon, 0.25 * dlon):
                col, line, valid = latlon_ke_col_line(info, lat_grid + oy, lon_grid + ox)
                sub_val = _sample_bilinear(plane, col, line, valid).astype(np.float64)
                ok = valid & np.isfinite(sub_val)
                acc[ok] += sub_val[ok]
                cnt[ok] += 1.0
        return np.where(cnt > 0, acc / np.maximum(cnt, 1.0), np.nan).astype(np.float32)

    col, line, valid = latlon_ke_col_line(info, lat_grid, lon_grid)
    if metode == "nearest":
        return _sample_nearest(plane, col, line, valid)
    return _sample_bilinear(plane, col, line, valid)


def penjaga_grid_rektifikasi(
    info: dict,
    grid_shape: tuple,
    bbox: tuple,
    ambang_deg: float = 0.01,
    label: str = "",
) -> dict:
    """Memverifikasi akurasi pemetaan maju-mundur pada 4 sudut dan pusat grid rektifikasi."""
    ltu, lsl, lob, lot = bbox
    H_t, W_t = grid_shape
    dlat = (ltu - lsl) / H_t
    dlon = (lot - lob) / W_t

    titik_cek = [
        (0, 0),
        (0, W_t - 1),
        (H_t - 1, 0),
        (H_t - 1, W_t - 1),
        (H_t // 2, W_t // 2),
    ]
    dlat_maks = 0.0
    dlon_maks = 0.0
    for r, c in titik_cek:
        lat_t = ltu - (r + 0.5) * dlat
        lon_t = lob + (c + 0.5) * dlon
        col, line, vis = latlon_ke_col_line(info, lat_t, lon_t)
        lat_b, lon_b, vis_b = col_line_ke_latlon(info, col, line)
        if not (bool(vis) and bool(vis_b)):
            raise RuntimeError(f"[PENJAGA_REKTIFIKASI_GAGAL] {label}: titik ({r},{c}) di luar cakram")
        dlat_e = abs(float(lat_b) - lat_t)
        dlon_e = abs(float(lon_b) - lon_t)
        dlat_maks = max(dlat_maks, dlat_e)
        dlon_maks = max(dlon_maks, dlon_e)
        if dlat_e > ambang_deg or dlon_e > ambang_deg:
            raise RuntimeError(
                f"[PENJAGA_REKTIFIKASI_GAGAL] {label}: galat maju-mundur "
                f"dlat={dlat_e:.6f}, dlon={dlon_e:.6f} > {ambang_deg}"
            )
    return {"dlat_maks": dlat_maks, "dlon_maks": dlon_maks}
