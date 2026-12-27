# -*- coding: utf-8 -*-
"""
Uji unit offline tahap K2a:
- Pengaman tanggal keras (`TANGGAL_MAKS_PENGEMBANGAN = 2025-12-31`) pada semua fungsi unduh/baca/ekstrak.
- Pembuatan jendela FIRMS & validasi throttle <= 1.000/10 mnt & penolakan CSV tanggal >= 2026-01-01.
- Ekstraksi sintetis NetCDF CDS ERA5 single-levels (01..00 UTC + batas 00Z awal) dan
  CDS ERA5-Land (tmax_c >= 18/24 jam, sm_mean >= 0,005 -> null sel air), serta penolakan NetCDF >= 2026.
"""

from __future__ import annotations

import tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import netCDF4
import numpy as np
import pytest

from scripts.kerawanan_k2.bangun_matriks_dan_qc import (
    agregasi_firms_csv_ke_matriks_harian,
    petakan_koordinat_ke_pusat_010,
)
from scripts.kerawanan_k2.pengaman_k2a import (
    TANGGAL_MAKS_PENGEMBANGAN,
    TANGGAL_MIN_PENGEMBANGAN,
    daftar_tahun_bulan_pengembangan,
    daftar_tanggal_pengembangan,
    validasi_rentang_pengembangan,
    validasi_tahun_bulan_pengembangan,
    validasi_tanggal_pengembangan,
    verifikasi_primer_terkunci,
)
from scripts.kerawanan_k2.unduh_k2a import (
    _validasi_csv_firms_teks,
    buat_daftar_jendela_firms,
    daftar_potongan_era5_sl_k2a,
    ekstrak_era5_land_nc_ke_harian_sel,
    ekstrak_era5_sl_nc_ke_harian_sel,
    unduh_firms_k2a,
)


def test_pengaman_tanggal_maks_pengembangan_menolak_2026():
    assert TANGGAL_MIN_PENGEMBANGAN == date(2018, 12, 1)
    assert TANGGAL_MAKS_PENGEMBANGAN == date(2025, 12, 31)

    # Tanggal valid di batas bawah & atas
    assert validasi_tanggal_pengembangan("2018-12-01") == date(2018, 12, 1)
    assert validasi_tanggal_pengembangan("2025-12-31") == date(2025, 12, 31)
    assert validasi_rentang_pengembangan("2018-12-01", "2025-12-31") == (date(2018, 12, 1), date(2025, 12, 31))
    assert validasi_tahun_bulan_pengembangan(2025, 12) == (2025, 12)

    # Semua tanggal >= 2026-01-01 dan < 2018-12-01 WAJIB ditolak
    for tgl_terlarang in ("2026-01-01", "2026-06-15", "2026-11-30", date(2026, 1, 1), "2018-11-30"):
        with pytest.raises(ValueError, match="PENGAMAN_K2A_DITOLAK"):
            validasi_tanggal_pengembangan(tgl_terlarang, konteks="uji_unit")

    with pytest.raises(ValueError, match="PENGAMAN_K2A_DITOLAK"):
        validasi_rentang_pengembangan("2025-12-20", "2026-01-01", konteks="uji_rentang")
    with pytest.raises(ValueError, match="PENGAMAN_K2A_DITOLAK"):
        validasi_tahun_bulan_pengembangan(2026, 1, konteks="uji_bulan")
    with pytest.raises(ValueError, match="PENGAMAN_K2A_DITOLAK"):
        buat_daftar_jendela_firms("2025-12-25", "2026-01-02")

    # Jumlah hari & bulan pengembangan
    tgl_all = daftar_tanggal_pengembangan()
    assert len(tgl_all) == 2588
    assert tgl_all[0] == "2018-12-01" and tgl_all[-1] == "2025-12-31"
    bln_all = daftar_tahun_bulan_pengembangan()
    assert len(bln_all) == 85
    assert bln_all[0] == (2018, 12) and bln_all[-1] == (2025, 12)


def test_firms_jendela_throttle_dan_tolak_csv_2026():
    jendela = buat_daftar_jendela_firms("2018-12-01", "2025-12-31", day_range=5)
    assert len(jendela) == 518
    assert jendela[0] == ("2018-12-01", 5, "2018-12-05")
    assert jendela[-1] == ("2025-12-29", 3, "2025-12-31")

    csv_ok = "latitude,longitude,acq_date,acq_time,confidence,frp\n-2.1,113.6,2025-12-31,0530,n,12.5\n"
    ok, n_r = _validasi_csv_firms_teks(csv_ok)
    assert ok is True and n_r == 1

    csv_2026 = "latitude,longitude,acq_date,acq_time,confidence,frp\n-2.1,113.6,2026-01-01,0530,n,12.5\n"
    with pytest.raises(ValueError, match="PENGAMAN_K2A_DITOLAK"):
        _validasi_csv_firms_teks(csv_2026)

    # Throttle > 1.000/10 mnt dan tanggal > 2025-12-31 harus ditolak sebelum jaringan
    primer = verifikasi_primer_terkunci()
    with tempfile.TemporaryDirectory() as td:
        with pytest.raises(ValueError, match="PENGAMAN_K2A_DITOLAK"):
            unduh_firms_k2a(Path(td), primer, mulai="2025-12-25", akhir="2026-01-01")
        with pytest.raises(ValueError, match="<= 1.000"):
            unduh_firms_k2a(Path(td), primer, mulai="2025-12-25", akhir="2025-12-31", maks_tx_per_10_menit=1500)


def test_ekstrak_era5_sl_dan_era5_land_sintetis_serta_tolak_2026():
    chunks = daftar_potongan_era5_sl_k2a()
    assert len(chunks) == 8
    assert chunks[0]["label"] == "2018_12" and chunks[-1]["label"] == "2025"

    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        # 1. NetCDF sintetis ERA5 single-levels (2 hari: 2024-08-01..2024-08-02)
        nc_sl = root / "sl.nc"
        t0 = datetime(2024, 8, 1, 0, 0, tzinfo=timezone.utc)
        hours = [t0 + timedelta(hours=h) for h in range(48)]
        with netCDF4.Dataset(nc_sl, "w") as ds:
            ds.createDimension("valid_time", len(hours))
            ds.createDimension("latitude", 2)
            ds.createDimension("longitude", 2)
            tv = ds.createVariable("valid_time", "i8", ("valid_time",))
            tv.units = "seconds since 1970-01-01 00:00:00"
            tv[:] = [int(dt.timestamp()) for dt in hours]
            ds.createVariable("latitude", "f8", ("latitude",))[:] = [-2.0, -2.25]
            ds.createVariable("longitude", "f8", ("longitude",))[:] = [113.5, 113.75]
            tp = ds.createVariable("tp", "f4", ("valid_time", "latitude", "longitude"))
            arr = np.full((len(hours), 2, 2), 0.001, dtype=np.float32)  # 1 mm/jam
            arr[0, :, :] = 0.004  # 2024-08-01T00:00Z -> batas_awal_00z_mm = 4,0 mm (untuk 2024-07-31)
            arr[24, 0, 0] = 0.002  # 2024-08-02T00:00Z -> menutup 2024-08-01 (23*1 + 2 = 25 mm)
            arr[25, 0, 0] = -1e-6  # derau negatif dijepit 0
            tp[:] = arr

        out_sl = root / "sl_out.npz"
        titik = [(-2.0, 113.5), (-2.1, 113.6), (-2.2, 113.7)]  # 2 pertama ke (-2.0, 113.5), ke-3 ke (-2.25, 113.75)
        ekstrak_era5_sl_nc_ke_harian_sel(nc_sl, titik, "2024-08-01", "2024-08-02", out_sl)
        d_sl = np.load(out_sl)
        assert abs(float(d_sl["batas_awal_00z_mm"][0]) - 4.0) < 1e-5
        assert int(d_sl["jam_valid"][0, 0]) == 24
        assert abs(float(d_sl["precip_sum_parsial_mm"][0, 0]) - 25.0) < 1e-5
        assert abs(float(d_sl["precip_sum_parsial_mm"][0, 1]) - 25.0) < 1e-5  # (-2.1, 113.6) ke sel (-2.0, 113.5)
        assert abs(float(d_sl["precip_sum_parsial_mm"][0, 2]) - 24.0) < 1e-5  # (-2.2, 113.7) ke sel (-2.25, 113.75)
        assert int(d_sl["jam_valid"][1, 0]) == 23  # hari terakhir potongan butuh 00Z potongan berikut
        assert abs(float(d_sl["precip_sum_parsial_mm"][1, 0]) - 22.0) < 1e-5  # 22*1 + 0 (negatif dijepit)

        # 2. NetCDF sintetis ERA5-Land (2024-08, uji 1 hari penuh + sel air swvl1=0,001 -> NaN)
        nc_el = root / "el.nc"
        t_el = [datetime(2024, 8, 1, h, 0, tzinfo=timezone.utc) for h in range(24)]
        with netCDF4.Dataset(nc_el, "w") as ds:
            ds.createDimension("valid_time", 24)
            ds.createDimension("latitude", 2)
            ds.createDimension("longitude", 2)
            tv = ds.createVariable("valid_time", "i8", ("valid_time",))
            tv.units = "seconds since 1970-01-01 00:00:00"
            tv[:] = [int(dt.timestamp()) for dt in t_el]
            ds.createVariable("latitude", "f8", ("latitude",))[:] = [-2.0, -2.1]
            ds.createVariable("longitude", "f8", ("longitude",))[:] = [113.5, 113.6]
            t2m = ds.createVariable("t2m", "f4", ("valid_time", "latitude", "longitude"))
            sw = ds.createVariable("swvl1", "f4", ("valid_time", "latitude", "longitude"))
            t2m[:] = np.full((24, 2, 2), 303.15, dtype=np.float32)  # 30,0 C
            sw_arr = np.full((24, 2, 2), 0.35, dtype=np.float32)
            sw_arr[:, 1, 1] = 0.001  # sel air (< 0,005) -> NaN
            sw[:] = sw_arr

        out_el = root / "el_out.npz"
        ekstrak_era5_land_nc_ke_harian_sel(
            nc_el, np.array([-2.0, -2.1]), np.array([113.5, 113.6]), 2024, 8, out_el
        )
        d_el = np.load(out_el)
        assert abs(float(d_el["tmax_c"][0, 0]) - 30.0) < 1e-4
        assert abs(float(d_el["sm_mean_m3m3"][0, 0]) - 0.35) < 1e-4
        assert np.isnan(float(d_el["sm_mean_m3m3"][0, 1]))  # sel air -> NaN
        assert np.isnan(float(d_el["tmax_c"][1, 0]))  # hari tanpa jam valid -> NaN

        # 3. NetCDF yang menyelipkan stempel 2026-01-01 WAJIB ditolak
        nc_bad = root / "bad_2026.nc"
        with netCDF4.Dataset(nc_bad, "w") as ds:
            ds.createDimension("valid_time", 1)
            ds.createDimension("latitude", 1)
            ds.createDimension("longitude", 1)
            tv = ds.createVariable("valid_time", "i8", ("valid_time",))
            tv.units = "seconds since 1970-01-01 00:00:00"
            tv[:] = [int(datetime(2026, 1, 1, 0, 0, tzinfo=timezone.utc).timestamp())]
            ds.createVariable("latitude", "f8", ("latitude",))[:] = [-2.0]
            ds.createVariable("longitude", "f8", ("longitude",))[:] = [113.5]
            ds.createVariable("tp", "f4", ("valid_time", "latitude", "longitude"))[:] = np.zeros((1, 1, 1))

        with pytest.raises(ValueError, match="PENGAMAN_K2A_DITOLAK"):
            ekstrak_era5_sl_nc_ke_harian_sel(nc_bad, [(-2.0, 113.5)], "2025-12-31", "2025-12-31", root / "bad.npz")


def test_agregasi_firms_filter_confidence_dedup_dan_tolak_2026():
    """
    Memastikan agregasi FIRMS K2a:
    - Menyaring hanya confidence nominal & high (membuang low).
    - Mendeduplikasi deteksi identik yang muncul di 2 berkas CSV (tumpang tindih bbox).
    - Memetakan titik ke sel 0,10 deg deterministik.
    - Menolak keras baris CSV tanggal >= 2026-01-01.
    """
    assert petakan_koordinat_ke_pusat_010(-2.04) == -20
    assert petakan_koordinat_ke_pusat_010(-2.05) == -20  # batas [c-0,05; c+0,05) -> utara
    assert petakan_koordinat_ke_pusat_010(113.55) == 1136  # batas -> timur

    grid_mini = {
        "lat": np.array([-2.0, -2.1], dtype=np.float64),
        "lon": np.array([113.5, 113.6], dtype=np.float64),
    }
    tgl_list = ["2024-08-01", "2024-08-02"]

    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        # 2 berkas CSV dengan 1 deteksi duplikat (tumpang tindih bbox) + 1 low + 1 high
        csv1 = (
            "latitude,longitude,acq_date,acq_time,satellite,confidence,frp\n"
            "-2.01,113.52,2024-08-01,0530,N20,n,10.0\n"
            "-2.02,113.51,2024-08-01,0531,N20,l,5.0\n"
            "-2.11,113.62,2024-08-02,0600,N20,h,25.0\n"
        )
        csv2 = (
            "latitude,longitude,acq_date,acq_time,satellite,confidence,frp\n"
            "-2.01,113.52,2024-08-01,0530,N20,n,10.0\n"  # duplikat persis
        )
        (root / "sumatra.csv").write_text(csv1, encoding="utf-8")
        (root / "kalimantan.csv").write_text(csv2, encoding="utf-8")

        counts, _v1_hp, meta = agregasi_firms_csv_ke_matriks_harian(root, grid_mini, tgl_list)
        assert meta["duplikat_tumpang_tindih_bbox_dibuang"] == 1
        assert meta["dibuang_confidence_low"] == 1
        assert meta["lolos_confidence_nominal_high"] == 2
        assert int(counts[0, 0]) == 1  # 2024-08-01 sel (-2.0, 113.5): hanya 1 nominal (dedup & low dibuang)
        assert int(counts[1, 1]) == 1  # 2024-08-02 sel (-2.1, 113.6): 1 high

        # Baris 2026-01-01 harus memicu galat keras
        (root / "bocor.csv").write_text(
            "latitude,longitude,acq_date,acq_time,satellite,confidence,frp\n"
            "-2.01,113.52,2026-01-01,0530,N20,n,10.0\n",
            encoding="utf-8",
        )
        with pytest.raises(ValueError, match="PENGAMAN_K2A_DITOLAK"):
            agregasi_firms_csv_ke_matriks_harian(root, grid_mini, tgl_list)
