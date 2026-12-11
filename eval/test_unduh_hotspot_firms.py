# -*- coding: utf-8 -*-
"""Uji offline (tanpa jaringan) untuk pipeline/unduh_hotspot_firms.py."""

import io
import json

import pytest

from pipeline import unduh_hotspot_firms as firms_mod


class _DummyResp:
    def __init__(self, text: str):
        self._bytes = text.encode("utf-8")

    def read(self) -> bytes:
        return self._bytes

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


def test_pilih_sumber_berdasarkan_tanggal_dan_availability():
    # Sebelum 2025 -> VIIRS_SNPP_SP
    assert firms_mod.pilih_sumber_firms("2019-09-14") == ["VIIRS_SNPP_SP"]
    # Masa transisi 2025..sebelum 2026-11-02 -> NOAA-20 & NOAA-21 NRT
    assert firms_mod.pilih_sumber_firms("2026-10-23") == ["VIIRS_NOAA20_NRT", "VIIRS_NOAA21_NRT"]
    # Sesudah 2026-11-02 -> NOAA-20 & NOAA-21 NRT (tidak pernah VIIRS_SNPP_NRT)
    s_nov = firms_mod.pilih_sumber_firms("2026-12-06")
    assert s_nov == ["VIIRS_NOAA20_NRT", "VIIRS_NOAA21_NRT"]
    assert "VIIRS_SNPP_NRT" not in s_nov

    # Dengan availability tiruan
    avail = {
        "VIIRS_NOAA20_SP": ("2018-04-01", "2026-06-30"),
        "VIIRS_SNPP_SP": ("2012-01-20", "2026-06-30"),
    }
    assert firms_mod.pilih_sumber_firms("2023-10-02", availability=avail) == ["VIIRS_NOAA20_SP", "VIIRS_SNPP_SP"]
    # Override eksplisit
    assert firms_mod.pilih_sumber_firms("2026-12-06", source="VIIRS_NOAA20_NRT") == ["VIIRS_NOAA20_NRT"]


def test_unduh_multisat_tanpa_dedup_kompatibel_dan_tidak_timpa_cache(tmp_path, monkeypatch):
    secret = "RAHASIA_FIRMS_9876543210"
    monkeypatch.setenv("FIRMS_MAP_KEY", secret)

    csv_n20 = (
        "latitude,longitude,bright_ti4,scan,track,acq_date,acq_time,satellite,confidence,frp\n"
        "-1.10000,113.90000,320.0,0.4,0.4,2026-12-06,0610,N20,h,15.5\n"
    )
    csv_n21 = (
        "latitude,longitude,bright_ti4,scan,track,acq_date,acq_time,satellite,confidence,frp\n"
        "-1.10000,113.90000,318.0,0.4,0.4,2026-12-06,0645,N21,n,14.2\n"
    )

    def _fake_urlopen(req, timeout=45):
        if "VIIRS_NOAA20_NRT" in req.full_url:
            return _DummyResp(csv_n20)
        return _DummyResp(csv_n21)

    hps = firms_mod.unduh_hotspot_firms(
        "kalteng",
        "2026-12-06",
        out_dir=str(tmp_path),
        opener=_fake_urlopen,
    )
    # Kedua titik dipertahankan (tidak dideduplikasi)
    assert len(hps) == 2
    assert {h["satellite"] for h in hps} == {"NOAA-20", "NOAA-21"}
    assert {h["firms_source"] for h in hps} == {"VIIRS_NOAA20_NRT", "VIIRS_NOAA21_NRT"}

    # Kompatibilitas kunci kontrak data lama
    kunci_lama = {"id", "time_utc", "lat", "lon", "source", "confidence", "frp", "is_peat", "is_mock"}
    for h in hps:
        assert kunci_lama.issubset(h.keys())

    # Cache yang sudah ada tidak ditimpa jika overwrite=False
    cache_file = tmp_path / "hotspot_kalteng_2026-12-06.json"
    cache_file.write_text(json.dumps([{"id": "lama_snpp", "satellite": "SNPP"}]), encoding="utf-8")
    hps_cached = firms_mod.unduh_hotspot_firms("kalteng", "2026-12-06", out_dir=str(tmp_path), overwrite=False)
    assert hps_cached == [{"id": "lama_snpp", "satellite": "SNPP"}]


def test_kunci_api_disamarkan_saat_galat(monkeypatch):
    secret = "KUNCI_SUPER_RAHASIA_XYZ"
    monkeypatch.setenv("FIRMS_MAP_KEY", secret)

    def _boom_open(req, timeout=45):
        raise RuntimeError(f"HTTP error at {req.full_url}")

    with pytest.raises(RuntimeError) as exc_info:
        firms_mod.unduh_hotspot_firms("riau", "2026-12-06", opener=_boom_open)
    assert secret not in str(exc_info.value)
    assert "***KEY***" in str(exc_info.value)
