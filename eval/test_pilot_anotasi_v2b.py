# -*- coding: utf-8 -*-
"""Tes unit sintetis paket & pembanding pilot anotasi buta v2b (tanpa jaringan)."""
import json
import struct
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from scripts.segmentasi_s1.banding_pilot_anotasi_v2b import (
    banding_satu_pasangan,
    evaluasi_pilot_v2b,
    raster_kelas_pilot,
)
from scripts.segmentasi_s1.siapkan_pilot_anotasi_v2b import (
    ADEGAN_PILOT_V2B,
    penugasan_kondisi_penanda,
    tulis_geotiff_epsg4326,
    tulis_proyek_qgs,
    verifikasi_tidak_di_uji,
)


def _poly(lon0, lat0, lon1, lat1, kelas):
    return {
        "type": "Feature",
        "properties": {"kelas": kelas},
        "geometry": {
            "type": "Polygon",
            "coordinates": [[[lon0, lat0], [lon1, lat0], [lon1, lat1], [lon0, lat1], [lon0, lat0]]],
        },
    }


def test_split_aman_dan_penugasan_seimbang():
    verifikasi_tidak_di_uji(ADEGAN_PILOT_V2B)
    with pytest.raises(ValueError):
        uji = json.loads(Path("config/split_s1/uji_v1.json").read_text(encoding="utf-8"))["adegan"][0]
        verifikasi_tidak_di_uji([{"scene_id": uji["scene_id"]}])

    m = penugasan_kondisi_penanda()
    ids = [s["scene_id"] for s in ADEGAN_PILOT_V2B]
    assert [m["A"][s] for s in ids] == ["lama", "lama", "lama", "v2b", "v2b", "v2b"]
    assert [m["B"][s] for s in ids] == ["lama", "lama", "lama", "v2b", "v2b", "v2b"]
    assert [m["C"][s] for s in ids] == ["v2b", "v2b", "v2b", "lama", "lama", "lama"]
    assert [m["D"][s] for s in ids] == ["v2b", "v2b", "v2b", "lama", "lama", "lama"]
    assert all(m["E"][s] == "v2b" for s in ids)


def test_geotiff_epsg4326_dan_proyek_qgs(tmp_path):
    bbox = (-0.2, -4.8, 109.8, 116.2)
    rgb = np.full((16, 20, 3), 120, dtype=np.uint8)
    p_rgb = tulis_geotiff_epsg4326(tmp_path / "rgb.tif", rgb, bbox)
    assert p_rgb.is_file() and p_rgb.with_suffix(".tfw").is_file() and p_rgb.with_suffix(".prj").is_file()
    assert Image.open(p_rgb).size == (20, 16)

    f32 = np.full((16, 20), 2.5, dtype=np.float32)
    f32[0, 0] = np.nan
    p_f32 = tulis_geotiff_epsg4326(tmp_path / "val.tif", f32, bbox, nodata=-9999.0)
    raw = p_f32.read_bytes()
    assert raw[:2] == b"II" and struct.unpack("<H", raw[2:4])[0] == 42
    ifd_off = struct.unpack("<I", raw[4:8])[0]
    n_ent = struct.unpack("<H", raw[ifd_off:ifd_off + 2])[0]
    tags = [struct.unpack("<H", raw[ifd_off + 2 + 12 * i:ifd_off + 4 + 12 * i])[0] for i in range(n_ent)]
    assert tags == sorted(tags)  # TIFF 6.0 wajib urut menaik
    for req in (33550, 33922, 34735, 34737, 42113):
        assert req in tags

    qgs = tulis_proyek_qgs(
        "A", tmp_path / "proyek_A.qgs",
        [{"urutan": 1, "scene_id": "kalteng_2023-09-25_0700", "kondisi": "lama", "layers": [
            {"name": "RGB", "src": "s/rgb.tif", "kind": "rgb", "checked": True},
            {"name": "ANOT", "src": "s/anot.geojson", "kind": "poly_out", "checked": True},
        ]}],
    )
    root = ET.parse(qgs).getroot()
    assert root.find(".//Paths/Absolute").text == "false"
    assert root.find(".//editWidget").attrib["type"] == "ValueMap"


def test_pembanding_iou_dan_kappa_tanpa_tidak_yakin(tmp_path):
    j1 = np.zeros((10, 10), dtype=bool)
    ty1 = np.zeros((10, 10), dtype=bool)
    j2 = np.zeros((10, 10), dtype=bool)
    ty2 = np.zeros((10, 10), dtype=bool)

    j1[1:4, 1:4] = True      # 9 px
    j2[1:4, 1:4] = True      # 9 px sepakat
    ty1[5:7, 5:7] = True     # 4 px ragu penanda 1
    j2[5:7, 5:7] = True      # 4 px jelas penanda 2

    m = banding_satu_pasangan(j1, ty1, j2, ty2)
    assert m["iou_i_jelas"] == round(9 / 13, 4)
    assert m["iou_ii_jelas_plus_ty"] == 1.0
    assert m["px_dikeluarkan_ty"] == 4
    assert m["kappa_tanpa_ty"] == 1.0  # setelah 4 px tidak_yakin dikeluarkan, sepakat sempurna!

    # Uji end-to-end evaluasi_pilot_v2b pada folder sintetis
    for p in ("A", "B", "C", "D", "E"):
        for sc in ADEGAN_PILOT_V2B:
            sid = sc["scene_id"]
            d = tmp_path / f"penanda_{p}" / sid
            d.mkdir(parents=True)
            feats = []
            if sid == "kalteng_2023-09-25_0700":
                feats = [_poly(111.0, -3.0, 111.5, -2.5, "jelas")]
            (d / f"anotasi_{sid}.geojson").write_text(
                json.dumps({"type": "FeatureCollection", "features": feats}), encoding="utf-8",
            )
    res = evaluasi_pilot_v2b(tmp_path)
    assert res["ringkasan_kondisi_pasangan_utama"]["lama"]["rerata_iou_i_jelas"] == 1.0
    assert res["ringkasan_kondisi_pasangan_utama"]["v2b"]["rerata_iou_i_jelas"] == 1.0
    assert res["rujukan_gelombang2"]["v3_kurasi"]["iou_rata"] == 0.6725

    # Cek penolakan atribut kelas tak sah
    bad = tmp_path / "bad.geojson"
    bad.write_text(json.dumps({"type": "FeatureCollection", "features": [_poly(111, -3, 112, -2, "salah")]}), encoding="utf-8")
    with pytest.raises(ValueError):
        raster_kelas_pilot(bad, "kalteng")
