# -*- coding: utf-8 -*-
"""Uji unit modul navigasi geostasioner CGMS/JMA (pipeline/navigasi_ahi.py)."""

import glob
import os
import sys
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "pipeline"))
from navigasi_ahi import latlon_ke_col_line, col_line_ke_latlon, resampel_ke_grid, penjaga_grid_rektifikasi


def _header_h8_r20():
    return {
        "cols": 5500,
        "lines": 5500,
        "proj_sub_lon": 140.7,
        "cfac": 20466275,
        "lfac": 20466275,
        "coff": 2750.5,
        "loff": 2750.5,
        "dist_center": 42164.0,
        "a": 6378.137,
        "b": 6356.7523,
        "line0": 0,
    }


def test_titik_sub_satelit_ke_coff_loff():
    """(a) Titik sub-satelit (0.0, proj_sub_lon) memetakan tepat ke (COFF, LOFF) 1-berbasis."""
    info = _header_h8_r20()
    col0, line0, valid = latlon_ke_col_line(info, 0.0, info["proj_sub_lon"])
    assert bool(valid) is True
    assert abs(float(col0) + 1.0 - info["coff"]) < 1e-9
    assert abs(float(line0) + 1.0 - info["loff"]) < 1e-9


def test_konsistensi_maju_mundur_indonesia():
    """(b) Konsistensi maju-mundur (lat/lon -> col/line -> lat/lon) < 1e-3 derajat."""
    info = _header_h8_r20()
    lats = np.linspace(-8.0, 6.0, 15)
    lons = np.linspace(95.0, 141.0, 20)
    lon_g, lat_g = np.meshgrid(lons, lats)

    col, line, v1 = latlon_ke_col_line(info, lat_g, lon_g)
    lat_back, lon_back, v2 = col_line_ke_latlon(info, col, line)

    assert np.all(v1)
    assert np.all(v2)
    max_dlat = float(np.max(np.abs(lat_back - lat_g)))
    max_dlon = float(np.max(np.abs(lon_back - lon_g)))
    assert max_dlat < 1e-3, f"Galat lat terlalu besar: {max_dlat}"
    assert max_dlon < 1e-3, f"Galat lon terlalu besar: {max_dlon}"


def test_adegan_nyata_dan_penjaga():
    """(c) Uji pada satu adegan nyata jika tersedia di D:\\upwind_data."""
    from pipeline.config import get_data_dir

    data_root = get_data_dir()
    pola = str(data_root / "noaa-himawari8" / "asap_2019-09-05" / "*_0300_B04_*.DAT.bz2")
    berkas = sorted(glob.glob(pola))
    if not berkas:
        return  # Lewati bila data lokal tidak terpasang
    from olah_himawari_fm1 import baca_hsd
    info, plane = baca_hsd(berkas[0])
    bbox = (-0.2, -4.8, 109.8, 116.2)
    gshape = (460, 640)
    res_penjaga = penjaga_grid_rektifikasi(info, gshape, bbox, ambang_deg=1e-3, label="test_nyata")
    assert res_penjaga["dlat_maks"] < 1e-3
    assert res_penjaga["dlon_maks"] < 1e-3
    grid = resampel_ke_grid(info, plane, bbox, gshape, metode="bilinear")
    assert grid.shape == gshape
    assert np.all(np.isfinite(grid))
