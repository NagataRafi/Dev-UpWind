# -*- coding: utf-8 -*-
"""Tes unit utilitas anotasi agen, manifest SHA-256 append-only, paket validasi, & Fleiss kappa."""
import json
from pathlib import Path

import numpy as np
import pytest

from scripts.segmentasi_s1.agen_anotasi_util import (
    folder_usulan_agen,
    mask_ke_fitur_geojson,
    simpan_usulan_agen,
)
from scripts.segmentasi_s1.banding_validasi_agen import banding_n_peninjau, hitung_fleiss_kappa
from scripts.segmentasi_s1.siapkan_validasi_agen import bangun_paket_validasi_peninjau


def test_usulan_agen_append_only_dan_segel_uji(tmp_path):
    m = np.zeros((30, 40), dtype=bool)
    m[5:12, 8:18] = True
    feats = mask_ke_fitur_geojson(m, (-0.2, -4.8, 109.8, 116.2), "jelas")
    assert len(feats) == 1

    # Uji wajib tersimpan di uji_TERSEGEL
    sdir_u = folder_usulan_agen(tmp_path, "uji", "kalteng_2019-10-25_0500")
    assert "uji_TERSEGEL" in sdir_u.parts

    e1 = simpan_usulan_agen(
        tmp_path, "uji", "kalteng_2019-10-25_0500", "b", feats,
        status_adegan="ada_asap", keyakinan_1_5=3, alasan="visual contoh",
        metode="inspeksi_visual_agen", lapisan_ditinjau=["rgb_kuat", "b13"],
    )
    assert len(e1["geojson_sha256"]) == 64

    # Menimpa usulan beku wajib ditolak
    with pytest.raises(FileExistsError):
        simpan_usulan_agen(
            tmp_path, "uji", "kalteng_2019-10-25_0500", "b", [],
            status_adegan="tidak_ada_asap", keyakinan_1_5=5, alasan="ubah",
            metode="inspeksi_visual_agen", lapisan_ditinjau=["rgb_kuat"],
        )

    # tidak_ada_asap wajib GeoJSON kosong
    with pytest.raises(ValueError):
        simpan_usulan_agen(
            tmp_path, "latih_val", "riau_2024-03-09_0200", "a", feats,
            status_adegan="tidak_ada_asap", keyakinan_1_5=4, alasan="salah",
            metode="inspeksi_visual_agen", lapisan_ditinjau=["rgb"],
        )


def test_tolak_uji_tersegel_di_paket_peninjau(tmp_path):
    sealed = tmp_path / "anotasi_agen" / "uji_TERSEGEL"
    sealed.mkdir(parents=True)
    with pytest.raises(PermissionError):
        bangun_paket_validasi_peninjau(sealed, tmp_path / "out", ["R1", "R2"], [], {})


def test_fleiss_kappa_dan_banding_n_peninjau(tmp_path):
    # Contoh sepakat sempurna: 4 item, 3 penilai, 2 kelas
    perfect = np.array([[3, 0], [0, 3], [3, 0], [0, 3]], dtype=np.float64)
    assert np.isclose(hitung_fleiss_kappa(perfect), 1.0)
    # Contoh tidak sepakat penuh simetris (pe = 0.5, p_bar = 0 -> -1.0)
    mixed = np.array([[1, 1], [1, 1]], dtype=np.float64)
    assert np.isclose(hitung_fleiss_kappa(mixed), -1.0)
    mixed3 = np.array([[3, 0, 0], [1, 1, 1], [0, 2, 1]], dtype=np.float64)
    fk = hitung_fleiss_kappa(mixed3)
    assert fk is not None and -1.0 <= fk <= 1.0

    # End-to-end: usulan agen -> paket validasi R1, R2 -> simulasi koreksi -> banding_n_peninjau
    agen_lv = tmp_path / "agen" / "latih_val"
    sid = "kalteng_2023-09-25_0700"
    poly_a = {
        "type": "Feature",
        "properties": {"kelas": "jelas"},
        "geometry": {"type": "Polygon", "coordinates": [[[111.0, -3.0], [111.5, -3.0], [111.5, -2.5], [111.0, -2.5], [111.0, -3.0]]]},
    }
    simpan_usulan_agen(
        tmp_path / "agen", "latih_val", sid, "a", [poly_a],
        status_adegan="ada_asap", keyakinan_1_5=4, alasan="sintetis",
        metode="inspeksi_visual_agen", lapisan_ditinjau=["v2b"],
    )
    out_val = tmp_path / "val_paket"
    bangun_paket_validasi_peninjau(agen_lv, out_val, ["R1", "R2"], [sid], {sid: "kalteng"})

    # R1 menerima poligon agen; R2 menandai dihapus (0 px) + menambah 1 poligon tidak_yakin
    p1 = out_val / "peninjau_R1" / sid / f"validasi_R1_{sid}.geojson"
    d1 = json.loads(p1.read_text(encoding="utf-8"))
    d1["features"][0]["properties"]["status_poligon"] = "diterima"
    p1.write_text(json.dumps(d1), encoding="utf-8")

    p2 = out_val / "peninjau_R2" / sid / f"validasi_R2_{sid}.geojson"
    d2 = json.loads(p2.read_text(encoding="utf-8"))
    d2["features"][0]["properties"]["status_poligon"] = "dihapus"
    d2["features"].append({
        "type": "Feature",
        "properties": {"kelas": "tidak_yakin", "status_poligon": "ditambah", "asal": "manusia"},
        "geometry": {"type": "Polygon", "coordinates": [[[112.0, -3.0], [112.4, -3.0], [112.4, -2.6], [112.0, -2.6], [112.0, -3.0]]]},
    })
    p2.write_text(json.dumps(d2), encoding="utf-8")

    res = banding_n_peninjau(agen_lv, out_val, ["R1", "R2"], {sid: "kalteng"})
    assert res["n_adegan"] == 1
    assert res["statistik_per_peninjau"]["R1"]["diterima"] == 1
    assert res["statistik_per_peninjau"]["R2"]["dihapus"] == 1
    assert res["statistik_per_peninjau"]["R2"]["ditambah"] == 1
    assert res["per_adegan"][0]["agen_vs_manusia"]["agen_vs_R1"]["iou_i_jelas"] == 1.0
    assert res["per_adegan"][0]["agen_vs_manusia"]["agen_vs_R2"]["iou_i_jelas"] == 0.0
    assert res["per_adegan"][0]["fleiss_kappa_3kelas"] is not None
