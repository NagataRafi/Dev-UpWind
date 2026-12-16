# -*- coding: utf-8 -*-
"""Uji offline kecil untuk fungsi bantu analisis sensitivitas hulu asap."""

from eval.sensitivitas_hulu import (
    evaluasi_sensitivitas_adegan,
    hitung_jaccard_top_k,
    hitung_spearman_peringkat,
)


def test_jaccard_top_k_dan_spearman():
    ra = [{"hotspot_id": f"h{i}", "rank": i} for i in range(1, 7)]
    rb_identik = [{"hotspot_id": f"h{i}", "rank": i} for i in range(1, 7)]
    assert hitung_jaccard_top_k(ra, rb_identik, k=5) == 1.0
    assert hitung_spearman_peringkat(ra, rb_identik) == 1.0

    # Balik urutan top-5 -> Jaccard top-5 = 1.0, Spearman = -1.0
    rb_balik = [
        {"hotspot_id": "h5", "rank": 1},
        {"hotspot_id": "h4", "rank": 2},
        {"hotspot_id": "h3", "rank": 3},
        {"hotspot_id": "h2", "rank": 4},
        {"hotspot_id": "h1", "rank": 5},
    ]
    assert hitung_jaccard_top_k(ra, rb_balik, k=5) == 1.0
    assert hitung_spearman_peringkat(ra, rb_balik) == -1.0

    # Himpunan kosong vs terisi & kurang dari 2 bersama
    assert hitung_jaccard_top_k([], [], k=5) == 1.0
    assert hitung_jaccard_top_k([], ra, k=5) == 0.0
    assert hitung_spearman_peringkat(ra[:1], ra[:1]) is None


def test_evaluasi_sensitivitas_adegan_sintetis_wrap_dan_angin_lemah():
    # Asap di (-2.5, 113.0); angin dari 355 deg (wrap-around 0/360) kecepatan 10 km/h
    tepi = [(-2.5, 113.0)]
    sentroid = (-2.5, 113.0)
    hotspots = [
        {
            "id": "hp_dekat_utara",
            "lat": -2.4,  # ~11.1 km Utara -> lolos angin 10 km/h (d_maks 120 km) dan lemah 50% (60 km)
            "lon": 113.0,
            "frp": 20.0,
            "acq_date": "2023-10-02",
            "acq_time": "0300",
        },
        {
            "id": "hp_menengah_utara",
            "lat": -1.78,  # ~80 km Utara -> lolos d_maks=120, gagal pada angin lemah 50% (d_maks=60)
            "lon": 113.0,
            "frp": 80.0,
            "acq_date": "2023-10-02",
            "acq_time": "0300",
        },
        {
            "id": "hp_lebar_40deg",
            "lat": -2.35,  # ~16.6 km pada bearing ~40 deg dari tepi -> gagal saat delta_theta=30, lolos 45/60
            "lon": 113.12,
            "frp": 30.0,
            "acq_date": "2023-10-02",
            "acq_time": "0300",
        },
    ]

    res = evaluasi_sensitivitas_adegan(
        titik_tepi_asap=tepi,
        sentroid_asap=sentroid,
        waktu_citra_utc="2023-10-02T03:00:00Z",
        hotspots=hotspots,
        wind_speed_kmh=10.0,
        wind_direction_from_deg=355.0,
    )
    rows = {r["nama"]: r for r in res["variasi"]}
    assert res["default_summary"]["jumlah_kandidat"] == 3
    assert rows["delta_theta=30"]["jumlah_kandidat"] == 2
    assert rows["delta_theta=60"]["jumlah_kandidat"] == 3
    assert rows["angin_lemah_50pct"]["jumlah_kandidat"] == 2
    assert rows["T=6"]["jumlah_kandidat"] == 2
