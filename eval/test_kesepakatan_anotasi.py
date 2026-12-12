# -*- coding: utf-8 -*-
"""Tes offline untuk eval/kesepakatan_anotasi.py menggunakan topeng & GeoJSON sintetis."""
from __future__ import annotations

import json
import numpy as np

from eval.kesepakatan_anotasi import (
    KODE_ASAP,
    KODE_BUKAN_ASAP,
    KODE_RAGU,
    bangun_mask_konsensus,
    hitung_cohens_kappa,
    hitung_ringkasan_kesepakatan,
    muat_daftar_pengecualian,
    validasi_berkas_geojson,
)


def test_kesepakatan_penuh():
    ma = np.zeros((10, 10), dtype=bool)
    ma[2:5, 3:7] = True
    mb = ma.copy()

    res = hitung_ringkasan_kesepakatan(ma, mb)
    assert res["is_adegan_negatif"] is False
    assert res["iou"] == 1.0
    assert res["dice"] == 1.0
    assert res["cohens_kappa"] == 1.0
    assert res["tidak_sepakat_px"] == 0
    assert res["konsensus_asap_px"] == 12
    assert res["konsensus_bukan_px"] == 88

    kons = bangun_mask_konsensus(ma, mb)
    assert np.all(kons[ma] == KODE_ASAP)
    assert np.all(kons[~ma] == KODE_BUKAN_ASAP)


def test_tak_sepakat_total():
    ma = np.zeros((10, 10), dtype=bool)
    mb = np.zeros((10, 10), dtype=bool)
    ma[0:5, :] = True
    mb[5:10, :] = True

    res = hitung_ringkasan_kesepakatan(ma, mb)
    assert res["is_adegan_negatif"] is False
    assert res["iou"] == 0.0
    assert res["dice"] == 0.0
    assert res["tidak_sepakat_px"] == 100
    assert res["konsensus_asap_px"] == 0
    assert res["konsensus_ragu_px"] == 100
    assert hitung_cohens_kappa(ma, mb) < 0.0

    kons = bangun_mask_konsensus(ma, mb)
    assert np.all(kons == KODE_RAGU)


def test_adegan_negatif_dan_positif_palsu(tmp_path):
    # GeoJSON kosong harus sah sebagai adegan negatif
    gj = tmp_path / "kosong.geojson"
    gj.write_text(json.dumps({"type": "FeatureCollection", "features": []}), encoding="utf-8")
    pgw = [0.01, 0.0, 0.0, -0.01, 109.805, -0.205]
    val = validasi_berkas_geojson(gj, pgw, lebar=640, tinggi=460)
    assert val["is_negatif"] is True
    assert val["valid_keseluruhan"] is True

    # Adegan negatif (A=0, B=15 px) -> IoU tak terdefinisi (None), positif palsu = 15
    ma = np.zeros((10, 10), dtype=bool)
    mb = np.zeros((10, 10), dtype=bool)
    mb[1:4, 2:7] = True
    res = hitung_ringkasan_kesepakatan(ma, mb)
    assert res["is_adegan_negatif"] is True
    assert res["iou"] is None
    assert res["dice"] is None
    assert res["cohens_kappa"] is None
    assert res["piksel_positif_palsu"] == 15


def test_geometri_di_luar_grid(tmp_path):
    pgw = [0.01, 0.0, 0.0, -0.01, 109.805, -0.205]
    # Batas kalteng: lon [109.8, 116.2], lat [-4.8, -0.2]. Titik lat -4.9 berada di luar grid.
    geojson = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {"id": 1},
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[
                        [110.0, -4.7],
                        [110.2, -4.7],
                        [110.2, -4.9],
                        [110.0, -4.9],
                        [110.0, -4.7],
                    ]],
                },
            }
        ],
    }
    gj = tmp_path / "luar_grid.geojson"
    gj.write_text(json.dumps(geojson), encoding="utf-8")
    val = validasi_berkas_geojson(gj, pgw, lebar=640, tinggi=460)
    assert val["valid_keseluruhan"] is False
    assert len(val["di_luar_batas"]) == 1


def test_muat_daftar_pengecualian(tmp_path):
    p = tmp_path / "kecuali.json"
    p.write_text(json.dumps({
        "pengecualian": [
            {"adegan": "riau_2019-08-12", "status": "dikecualikan"},
            {"adegan": "kalteng_2023-10-02", "status": "aktif"},
        ]
    }), encoding="utf-8")
    assert muat_daftar_pengecualian(p) == {"riau_2019-08-12"}


def test_konvensi_ragu_proyek_vs_lama(tmp_path):
    from eval.kesepakatan_anotasi import evaluasi_paket_gelombang2

    pgw_txt = "0.01\n0.0\n0.0\n-0.01\n109.805\n-0.205\n"
    poly_pasti = {
        "type": "Feature",
        "properties": {"name": "1", "ragu": 0},
        "geometry": {"type": "Polygon", "coordinates": [[[110.0, -1.0], [110.2, -1.0], [110.2, -1.2], [110.0, -1.2], [110.0, -1.0]]]},
    }
    poly_ragu = {
        "type": "Feature",
        "properties": {"name": "2", "ragu": 1},
        "geometry": {"type": "Polygon", "coordinates": [[[111.0, -1.0], [111.2, -1.0], [111.2, -1.2], [111.0, -1.2], [111.0, -1.0]]]},
    }
    for ann, feats in (("penganotasi_A", [poly_pasti]), ("penganotasi_B", [poly_pasti, poly_ragu])):
        d = tmp_path / ann / "kalteng" / "kalteng_2019-09-24"
        d.mkdir(parents=True)
        (d / "rgb.pgw").write_text(pgw_txt, encoding="utf-8")
        (d / "anotasi.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": feats}), encoding="utf-8")

    # Konvensi proyek (default): poly_ragu dipisah sebagai 255, sehingga IoU asap pasti = 1.0
    res_baru = evaluasi_paket_gelombang2(tmp_path, perlakukan_ragu_sebagai_asap=False)
    k_baru = res_baru["adegan"][0]["kesepakatan"]
    assert k_baru["iou"] == 1.0
    assert k_baru["ragu_fitur_px"] > 0
    assert k_baru["konsensus_ragu_px"] == k_baru["ragu_fitur_px"]

    # Opsi lama: poly_ragu dianggap asap, sehingga IoU turun drastis
    res_lama = evaluasi_paket_gelombang2(tmp_path, perlakukan_ragu_sebagai_asap=True)
    k_lama = res_lama["adegan"][0]["kesepakatan"]
    assert k_lama["iou"] < 0.6
