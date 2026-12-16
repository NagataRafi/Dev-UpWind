# -*- coding: utf-8 -*-
"""Uji offline murni (tanpa jaringan) untuk pipeline/jalankan_terkini.py."""

import io
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from pipeline.jalankan_terkini import (
    PERINGATAN_KUALITAS_OTSU,
    cari_scene_terbaru_h9,
    jalankan_terkini,
    saring_hotspot_24_jam,
)


class _FakeResp:
    def __init__(self, status_code: int, text: str) -> None:
        self.status_code = status_code
        self.text = text
        self.content = text.encode("utf-8")


def _xml_s3_keys(keys):
    items = "".join(f"<Contents><Key>{k}</Key></Contents>" for k in keys)
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<ListBucketResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/">'
        "<Name>noaa-himawari9</Name><Prefix>AHI-L1b-FLDK/</Prefix>"
        f"<KeyCount>{len(keys)}</KeyCount>"
        "<IsTruncated>false</IsTruncated>"
        f"{items}</ListBucketResult>"
    )


def test_cari_scene_terbaru_h9_lengkap_dan_fallback():
    now = datetime(2026, 12, 16, 3, 20, tzinfo=timezone.utc)
    # Jam 03: hanya slot 0300 masih kurang segmen B03_S06; jam 02 punya slot 0250 lengkap B01/B02/B03 S05/S06
    def fake_get(url, timeout=20, headers=None):
        if "/2026/12/16/03" in url:
            xml = _xml_s3_keys([
                "AHI-L1b-FLDK/2026/12/16/03/0300/HS_H09_20261216_0300_B01_FLDK_R10_S0510.DAT.bz2",
                "AHI-L1b-FLDK/2026/12/16/03/0300/HS_H09_20261216_0300_B01_FLDK_R10_S0610.DAT.bz2",
            ])
            return _FakeResp(200, xml)
        if "/2026/12/16/02" in url:
            keys = [
                f"AHI-L1b-FLDK/2026/12/16/02/0250/HS_H09_20261216_0250_B{b:02d}_FLDK_R10_S{s:02d}10.DAT.bz2"
                for b in (1, 2, 3)
                for s in (5, 6)
            ]
            return _FakeResp(200, _xml_s3_keys(keys))
        return _FakeResp(200, _xml_s3_keys([]))

    dt, meta = cari_scene_terbaru_h9(now_utc=now, http_get=fake_get)
    assert dt == datetime(2026, 12, 16, 2, 50, tzinfo=timezone.utc)
    assert meta["jam_mundur"] == 1


def test_jalankan_terkini_offline_lengkap_dan_urutan_langkah(tmp_path):
    now = datetime(2026, 12, 16, 3, 30, tzinfo=timezone.utc)
    dt_scene = datetime(2026, 12, 16, 3, 10, tzinfo=timezone.utc)
    langkah = []

    def fake_finder(now_utc=None, http_get=None):
        langkah.append("1_cari_scene")
        return dt_scene, {"status": "ok"}

    def fake_downloader(dt, band_list, seg_list, raw_dir):
        langkah.append("2_unduh_h9")
        return str(tmp_path), [("dummy.bz2", "unduh sukses")]

    def fake_processor(folder, wilayah, dt):
        langkah.append("3_olah_otsu")
        mask = np.zeros((460, 640), dtype=np.uint8)
        mask[200:220, 300:320] = 1
        return {
            "mask_biner": mask,
            "ambang_otsu_b01": 0.25,
            "fraksi_area_asap": float(np.mean(mask)),
            "smoke_pixels": int(np.sum(mask)),
            "rgb_mean": [0.1, 0.2, 0.3],
        }

    def fake_wind(lat, lon):
        langkah.append("4_angin")
        return {
            "wind_speed_kmh": 12.0,
            "wind_direction_from_deg": 270.0,
            "time_utc": "2026-12-16T03:00:00Z",
            "source": "Open-Meteo Forecast",
        }

    def fake_firms(region_id, date_str, days=1):
        langkah.append("5_firms")
        return [
            {
                "id": "hp_n20_1",
                "time_utc": "2026-12-16T02:00:00Z",
                "lat": -2.3,
                "lon": 112.6,  # Di barat tepi hulu (~20-30 km dari tepi)
                "source": "NASA_FIRMS_VIIRS_NOAA20_NRT",
                "satellite": "NOAA-20",
                "confidence": "high",
                "frp": 18.5,
                "is_peat": False,
                "is_mock": False,
            }
        ]

    out_json = tmp_path / "terkini.json"
    payload = jalankan_terkini(
        wilayah="kalteng",
        out_path=out_json,
        raw_dir=tmp_path / "raw",
        now_utc=now,
        scene_finder=fake_finder,
        scene_downloader=fake_downloader,
        scene_processor=fake_processor,
        wind_fetcher=fake_wind,
        firms_fetcher=fake_firms,
    )
    assert langkah == ["1_cari_scene", "2_unduh_h9", "3_olah_otsu", "4_angin", "5_firms"]
    assert out_json.exists()
    sc = payload["scenes"][0]
    m = sc["metadata"]
    assert m["status"] == "ok"
    assert m["latensi_citra_menit"] == 20.0
    assert m["peringatan_kualitas"] == PERINGATAN_KUALITAS_OTSU
    assert m["label"] == "EKSPERIMENTAL"
    assert m["jumlah_lolos"] == 1
    assert sc["ranked_sources"][0]["hotspot_id"] == "hp_n20_1"


def test_jalankan_terkini_tanpa_kunci_dan_tanpa_bocor_rahasia(tmp_path, monkeypatch, capsys):
    rahasia_uji = "RAHASIA_KUNCI_FIRMS_TIDAK_BOLEH_BOCOR_999"
    monkeypatch.setenv("FIRMS_MAP_KEY", rahasia_uji)

    dt_scene = datetime(2026, 12, 16, 3, 0, tzinfo=timezone.utc)
    mask = np.zeros((460, 640), dtype=np.uint8)
    mask[200:210, 300:310] = 1

    def fake_firms_gagal(region_id, date_str, days=1):
        raise RuntimeError(f"HTTP 500 saat panggil /csv/{rahasia_uji}/VIIRS_NOAA20_NRT")

    out_json = tmp_path / "terkini_gagal.json"
    payload = jalankan_terkini(
        wilayah="kalteng",
        out_path=out_json,
        raw_dir=tmp_path / "raw",
        now_utc=datetime(2026, 12, 16, 3, 25, tzinfo=timezone.utc),
        scene_finder=lambda now_utc=None, http_get=None: (dt_scene, {"status": "ok"}),
        scene_downloader=lambda dt, band_list, seg_list, raw_dir: (str(tmp_path), [("a", "ok")]),
        scene_processor=lambda f, w, dt: {
            "mask_biner": mask,
            "ambang_otsu_b01": 0.2,
            "fraksi_area_asap": 0.0003,
            "smoke_pixels": 100,
        },
        wind_fetcher=lambda lat, lon: {
            "wind_speed_kmh": 8.0,
            "wind_direction_from_deg": 120.0,
            "time_utc": "2026-12-16T03:00:00Z",
            "source": "Open-Meteo",
        },
        firms_fetcher=fake_firms_gagal,
    )

    m = payload["scenes"][0]["metadata"]
    assert m["status"] == "data tidak lengkap"
    assert m["status_komponen"]["firms"] == "gagal"
    assert payload["scenes"][0]["hotspots"] == []
    assert payload["scenes"][0]["ranked_sources"] == []

    isi_teks = out_json.read_text(encoding="utf-8")
    captured = capsys.readouterr()
    assert rahasia_uji not in isi_teks
    assert rahasia_uji not in captured.err
    assert rahasia_uji not in captured.out
    assert "***" in isi_teks


def test_saring_hotspot_24_jam_dan_days2(tmp_path):
    now = datetime(2026, 12, 16, 12, 0, tzinfo=timezone.utc)
    dt_scene = datetime(2026, 12, 16, 11, 40, tzinfo=timezone.utc)

    # Fixture sintetis berdasar acq_date + acq_time UTC:
    # - 30 jam lalu: 2026-12-15 06:00 UTC -> dibuang
    # - 24 jam + 1 menit lalu: 2026-12-15 11:59 UTC -> dibuang
    # - tepat 24 jam lalu: 2026-12-15 12:00 UTC -> dipakai (inklusif)
    # - 5 jam lalu: 2026-12-16 07:00 UTC -> dipakai
    fixture_firms = [
        {"id": "hp_30j", "acq_date": "2026-12-15", "acq_time": "600", "time_utc": "2026-12-15T06:00:00Z", "lat": -2.3, "lon": 112.6, "frp": 50.0},
        {"id": "hp_24j1m", "acq_date": "2026-12-15", "acq_time": "1159", "time_utc": "2026-12-15T11:59:00Z", "lat": -2.3, "lon": 112.6, "frp": 40.0},
        {"id": "hp_24j_tepat", "acq_date": "2026-12-15", "acq_time": "1200", "time_utc": "2026-12-15T12:00:00Z", "lat": -2.3, "lon": 112.6, "frp": 12.0},
        {"id": "hp_5j", "acq_date": "2026-12-16", "acq_time": "700", "time_utc": "2026-12-16T07:00:00Z", "lat": -2.3, "lon": 112.6, "frp": 20.0},
    ]

    tersaring = saring_hotspot_24_jam(fixture_firms, now, jam_maks=24.0)
    assert [h["id"] for h in tersaring] == ["hp_24j_tepat", "hp_5j"]

    panggilan_firms = []
    mask = np.zeros((460, 640), dtype=np.uint8)
    mask[200:210, 300:310] = 1

    def fake_firms_days2(region_id, date_str, days=1):
        panggilan_firms.append((region_id, date_str, days))
        return fixture_firms

    out_json = tmp_path / "terkini_days2.json"
    payload = jalankan_terkini(
        wilayah="kalteng",
        out_path=out_json,
        raw_dir=tmp_path / "raw",
        now_utc=now,
        scene_finder=lambda now_utc=None, http_get=None: (dt_scene, {"status": "ok"}),
        scene_downloader=lambda dt, band_list, seg_list, raw_dir: (str(tmp_path), [("a", "ok")]),
        scene_processor=lambda f, w, dt: {
            "mask_biner": mask,
            "ambang_otsu_b01": 0.2,
            "fraksi_area_asap": 0.0003,
            "smoke_pixels": 100,
        },
        wind_fetcher=lambda lat, lon: {
            "wind_speed_kmh": 8.0,
            "wind_direction_from_deg": 120.0,
            "time_utc": "2026-12-16T11:45:00Z",
            "source": "Open-Meteo",
        },
        firms_fetcher=fake_firms_days2,
    )

    # Memastikan pemanggilan FIRMS memakai tanggal UTC kemarin dan days=2
    assert panggilan_firms == [("kalteng", "2026-12-15", 2)]
    m = payload["scenes"][0]["metadata"]
    assert m["total_hotspot_mentah_days2"] == 4
    assert m["total_hotspot_masukan"] == 2
    assert m["parameter_terkunci"]["jendela_waktu_jam"] == 12.0
