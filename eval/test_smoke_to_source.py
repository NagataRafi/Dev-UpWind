# -*- coding: utf-8 -*-
"""Uji offline murni (tanpa jaringan) untuk modul pipeline/smoke_to_source.py."""

import numpy as np

from pipeline.smoke_to_source import (
    DEFAULT_PGW_KALTENG,
    PARAMETER_HULU_DEFAULT,
    arah_gerak_asap_deg,
    bangun_json_dasbor_hulu,
    cari_tepi_hulu,
    ekstrak_titik_asap_dari_geojson,
    ekstrak_titik_asap_dari_topeng,
    jarak_dan_bearing_wgs84,
    parse_waktu_firms_utc,
    peringkat_hotspot_hulu,
    selisih_sudut_deg,
)


def test_angin_barat_peringkat_barat_abaikan_timur():
    # Asap di sekitar (-2.5, 113.0); angin dari Barat (270 deg) -> asap bergerak ke Timur (90 deg)
    assert arah_gerak_asap_deg(270.0) == 90.0
    tepi = [(-2.5, 112.95), (-2.5, 113.05)]
    sentroid = (-2.5, 113.0)
    # tepi hulu harus titik paling barat (112.95)
    assert cari_tepi_hulu(tepi, sentroid, 270.0) == (-2.5, 112.95)

    hotspots = [
        {
            "id": "hp_barat_dekat",
            "lat": -2.5,
            "lon": 112.85,  # ~11.1 km di barat tepi hulu
            "frp": 25.0,
            "acq_date": "2023-10-02",
            "acq_time": "0300",
            "confidence": "h",
            "satellite": "VIIRS_SNPP_SP",
        },
        {
            "id": "hp_barat_jauh",
            "lat": -2.5,
            "lon": 112.50,  # ~50 km di barat tepi hulu
            "frp": 50.0,
            "acq_date": "2023-10-02",
            "acq_time": "0315",
            "confidence": "n",
            "satellite": "VIIRS_SNPP_SP",
        },
        {
            "id": "hp_timur_hilir",
            "lat": -2.5,
            "lon": 113.30,  # di timur -> hilir, wajib gagal
            "frp": 200.0,
            "acq_date": "2023-10-02",
            "acq_time": "0300",
            "confidence": "h",
            "satellite": "VIIRS_SNPP_SP",
        },
    ]

    hasil = peringkat_hotspot_hulu(
        titik_tepi_asap=tepi,
        sentroid_asap=sentroid,
        waktu_citra_utc="2023-10-02T03:00:00Z",
        hotspots=hotspots,
        wind_speed_kmh=10.0,  # d_maks = 120 km
        wind_direction_from_deg=270.0,
    )
    ranked = hasil["ranked_sources"]
    ids_lolos = [r["hotspot_id"] for r in ranked]
    assert set(ids_lolos) == {"hp_barat_dekat", "hp_barat_jauh"}
    assert "hp_timur_hilir" not in ids_lolos
    assert ranked[0]["rank"] == 1
    assert ranked[0]["is_mock"] is False
    assert ranked[0]["factors"]["distance_to_upwind_edge_km"] > 0.0
    assert hasil["metadata"]["parameter_terkunci"]["delta_theta_deg"] == 45.0


def test_asap_kosong_mengembalikan_daftar_kosong():
    mask_kosong = np.zeros((20, 20), dtype=np.uint8)
    s, t = ekstrak_titik_asap_dari_topeng(mask_kosong, DEFAULT_PGW_KALTENG)
    assert s is None and t == []

    hasil = peringkat_hotspot_hulu(
        titik_tepi_asap=t,
        sentroid_asap=s,
        waktu_citra_utc="2023-10-02T03:00:00Z",
        hotspots=[
            {
                "id": "hp_1",
                "lat": -2.5,
                "lon": 112.9,
                "frp": 10.0,
                "acq_date": "2023-10-02",
                "acq_time": "0300",
            }
        ],
        wind_speed_kmh=10.0,
        wind_direction_from_deg=270.0,
    )
    assert hasil["ranked_sources"] == []
    assert hasil["metadata"]["status"] == "area_asap_kosong"


def test_hotspot_di_luar_jarak_maksimum_ditolak():
    # Kecepatan 5 km/jam * 12 jam -> d_maks = 60 km
    tepi = [(-2.5, 113.0)]
    hasil = peringkat_hotspot_hulu(
        titik_tepi_asap=tepi,
        sentroid_asap=(-2.5, 113.0),
        waktu_citra_utc="2023-10-02T03:00:00Z",
        hotspots=[
            {
                "id": "hp_terlalu_jauh",
                "lat": -2.5,
                "lon": 112.0,  # ~111 km > 60 km
                "frp": 90.0,
                "acq_date": "2023-10-02",
                "acq_time": "0300",
            }
        ],
        wind_speed_kmh=5.0,
        wind_direction_from_deg=270.0,
    )
    assert hasil["ranked_sources"] == []
    ev = hasil["semua_hotspot_dievaluasi"][0]
    assert not ev["lolos"]
    assert "luar_jarak_maks" in ev["alasan"]


def test_wrap_around_sudut_0_360():
    assert selisih_sudut_deg(355.0, 5.0) == 10.0
    assert selisih_sudut_deg(2.0, 358.0) == 4.0

    # Angin dari 355 deg (Utara agak Barat); hotspot sedikit ke Utara-Timur laut (~5 deg bearing)
    tepi = [(-2.5, 113.0)]
    sentroid = (-2.5, 113.0)
    # Titik ~11 km hampir tepat Utara-Timur Laut (bearing ~5 deg)
    jarak, brg = jarak_dan_bearing_wgs84(-2.5, 113.0, -2.4, 113.0087)
    assert 0.0 <= brg <= 15.0

    hasil = peringkat_hotspot_hulu(
        titik_tepi_asap=tepi,
        sentroid_asap=sentroid,
        waktu_citra_utc="2023-10-02T03:00:00Z",
        hotspots=[
            {
                "id": "hp_utara_wrap",
                "lat": -2.4,
                "lon": 113.0087,
                "frp": 30.0,
                "acq_date": "2023-10-02",
                "acq_time": "0300",
            }
        ],
        wind_speed_kmh=10.0,
        wind_direction_from_deg=355.0,
    )
    assert len(hasil["ranked_sources"]) == 1
    assert hasil["ranked_sources"][0]["factors"]["angle_difference_deg"] < 15.0


def test_kecepatan_angin_nol_menghasilkan_nol_kandidat():
    hasil = peringkat_hotspot_hulu(
        titik_tepi_asap=[(-2.5, 113.0)],
        sentroid_asap=(-2.5, 113.0),
        waktu_citra_utc="2023-10-02T03:00:00Z",
        hotspots=[
            {
                "id": "hp_dekat",
                "lat": -2.5,
                "lon": 112.95,
                "frp": 40.0,
                "acq_date": "2023-10-02",
                "acq_time": "0300",
            }
        ],
        wind_speed_kmh=0.0,
        wind_direction_from_deg=270.0,
    )
    assert hasil["ranked_sources"] == []
    assert hasil["metadata"]["d_maks_km"] == 0.0
    assert "kecepatan_angin_nol_d_maks_0" in hasil["semua_hotspot_dievaluasi"][0]["alasan"]


def test_filter_jendela_waktu_utc():
    dt = parse_waktu_firms_utc("2023-10-02", 709)
    assert dt.hour == 7 and dt.minute == 9

    tepi = [(-2.5, 113.0)]
    hasil = peringkat_hotspot_hulu(
        titik_tepi_asap=tepi,
        sentroid_asap=(-2.5, 113.0),
        waktu_citra_utc="2023-10-02T12:00:00Z",
        hotspots=[
            {
                "id": "hp_dalam_jendela",
                "lat": -2.5,
                "lon": 112.9,
                "frp": 15.0,
                "acq_date": "2023-10-02",
                "acq_time": "0030",  # -11.5 jam -> lolos
            },
            {
                "id": "hp_luar_jendela_sebelum",
                "lat": -2.5,
                "lon": 112.9,
                "frp": 50.0,
                "acq_date": "2023-10-01",
                "acq_time": "2300",  # -13 jam -> gagal
            },
            {
                "id": "hp_luar_jendela_sesudah",
                "lat": -2.5,
                "lon": 112.9,
                "frp": 50.0,
                "acq_date": "2023-10-03",
                "acq_time": "0100",  # +13 jam -> gagal
            },
        ],
        wind_speed_kmh=10.0,
        wind_direction_from_deg=270.0,
    )
    assert [r["hotspot_id"] for r in hasil["ranked_sources"]] == ["hp_dalam_jendela"]


def test_ekstraksi_topeng_geojson_dan_skema_dasbor():
    mask = np.zeros((10, 10), dtype=np.uint8)
    mask[3:6, 4:7] = 1
    sentroid, tepi = ekstrak_titik_asap_dari_topeng(mask, DEFAULT_PGW_KALTENG)
    assert sentroid is not None and len(tepi) == 8

    gj = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {"ragu": 0},
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [
                        [
                            [113.0, -2.5],
                            [113.2, -2.5],
                            [113.2, -2.7],
                            [113.0, -2.7],
                            [113.0, -2.5],
                        ]
                    ],
                },
            },
            {
                "type": "Feature",
                "properties": {"ragu": 1},
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[[110.0, -1.0], [110.5, -1.0], [110.5, -1.5], [110.0, -1.0]]],
                },
            },
        ],
    }
    gs, gt = ekstrak_titik_asap_dari_geojson(gj, abaikan_ragu=True)
    assert gs is not None and abs(gs[0] - (-2.6)) < 1e-6 and abs(gs[1] - 113.1) < 1e-6
    assert len(gt) == 5

    hasil = peringkat_hotspot_hulu(
        titik_tepi_asap=gt,
        sentroid_asap=gs,
        waktu_citra_utc="2023-10-02T03:00:00Z",
        hotspots=[
            {
                "id": "hp_barat",
                "lat": -2.6,
                "lon": 112.9,
                "frp": 20.0,
                "acq_date": "2023-10-02",
                "acq_time": "0300",
            }
        ],
        wind_speed_kmh=10.0,
        wind_direction_from_deg=270.0,
    )
    js = bangun_json_dasbor_hulu([{"scene_id": "uji", **hasil}], {"param": PARAMETER_HULU_DEFAULT})
    assert js["is_mock"] is False
    assert "EKSPERIMENTAL" in js["label"]
    assert js["scenes"][0]["ranked_sources"][0]["rank"] == 1
