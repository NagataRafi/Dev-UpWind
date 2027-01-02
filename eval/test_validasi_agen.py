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
from scripts.segmentasi_s1.banding_validasi_agen import (
    banding_n_peninjau,
    banding_uji_blind_50,
    hitung_fleiss_kappa,
)
from scripts.segmentasi_s1.siapkan_uji_blind_50 import (
    bangun_paket_uji_blind_50,
    buat_penugasan_berstrata_rekan,
)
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


def test_penugasan_berstrata_50_dan_bebas_bocor(tmp_path):
    uj = json.loads(Path("config/split_s1/uji_v1.json").read_text(encoding="utf-8"))["adegan"]
    asgn = buat_penugasan_berstrata_rekan(uj, ("R1", "R2", "R3", "R4", "R5"), seed=20270101)
    assert all(len(v) == 10 for v in asgn.values())
    semua = [s for v in asgn.values() for s in v]
    assert len(semua) == 50 and len(set(semua)) == 50  # tepat sekali setiap adegan

    # Tiap rekan mendapat campuran positif_diharapkan & negatif_berawan_diharapkan
    by_id = {x["scene_id"]: x for x in uj}
    for r, sids in asgn.items():
        pos = sum(1 for s in sids if by_id[s]["harapan_awal"] == "positif_diharapkan")
        neg = sum(1 for s in sids if by_id[s]["harapan_awal"] == "negatif_berawan_diharapkan")
        assert pos >= 5 and neg >= 3

    # Bangun 1 adegan sintetis di gel1 palsu -> pastikan tak ada kata 'asap' atau kolom strata
    sid0 = uj[0]["scene_id"]
    reg0 = uj[0]["region"]
    gdir = tmp_path / "gel1" / reg0 / sid0
    gdir.mkdir(parents=True)
    from PIL import Image
    Image.new("RGB", (20, 16), (50, 60, 70)).save(gdir / "rgb.png")
    (gdir / "rgb.pgw").write_text("0.01\n0\n0\n-0.01\n109.805\n-0.205\n", encoding="utf-8")

    out_p = tmp_path / "blind50"
    tab_d = tmp_path / "tabel_luar"
    bangun_paket_uji_blind_50(out_root=out_p, tabel_dir=tab_d, qlv2_root=tmp_path / "ql", gel1_root=tmp_path / "gel1")
    # Tabel rahasia berada di luar paket penanda
    assert (tab_d / "tabel_penugasan_rahasia.json").is_file()
    assert not any("tabel_penugasan" in p.name for p in out_p.rglob("*"))
    # Cek proyek QGS & CSV penanda_A bebas kata 'asap' dan strata
    qgs_a = (out_p / "penanda_A" / "proyek_penanda_A.qgs").read_text(encoding="utf-8").lower()
    for terlarang in ("asap", "firms_24h", "firms_bin", "b13_f_cold", "harapan_awal", "kering", "basah", "usulan_agen"):
        assert terlarang not in qgs_a
    csv_a = (out_p / "penanda_A" / "catatan_waktu_keyakinan_A.csv").read_text(encoding="utf-8").lower()
    for terlarang in ("firms_24h", "musim", "b13_f_cold", "harapan_awal", "asap"):
        assert terlarang not in csv_a


def test_banding_uji_blind_50_dan_fp_negatif(tmp_path):
    s_pos = "kalteng_2019-10-25_0500"
    s_neg = "kalteng_2019-03-04_0600"
    tab = tmp_path / "tab.json"
    tab.write_text(json.dumps({"rekan": {"R1": [s_pos, s_neg]}}), encoding="utf-8")

    poly_p = {
        "type": "Feature",
        "properties": {"kelas": "jelas"},
        "geometry": {"type": "Polygon", "coordinates": [[[111.0, -3.0], [111.5, -3.0], [111.5, -2.5], [111.0, -2.5], [111.0, -3.0]]]},
    }
    def _wr(p, feats):
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"type": "FeatureCollection", "features": feats}), encoding="utf-8")

    pkt = tmp_path / "pkt"
    seg = tmp_path / "seg"
    _wr(pkt / "penanda_A" / s_pos / f"anotasi_{s_pos}.geojson", [poly_p])
    _wr(pkt / "penanda_R1" / s_pos / f"anotasi_{s_pos}.geojson", [poly_p])
    _wr(pkt / "penanda_A" / s_neg / f"anotasi_{s_neg}.geojson", [])
    _wr(pkt / "penanda_R1" / s_neg / f"anotasi_{s_neg}.geojson", [])
    _wr(seg / s_pos / f"anotasi_agen_{s_pos}.geojson", [poly_p])
    _wr(seg / s_neg / f"anotasi_agen_{s_neg}.geojson", [poly_p])  # agen positif palsu pada negatif!

    res = banding_uji_blind_50(pkt, tab, seg, {s_pos: "kalteng", s_neg: "kalteng"})
    assert res["n_adegan_berpasangan"] == 2
    assert res["ringkasan"]["rerata_iou_i_manusia_A_vs_R"] == 1.0
    assert res["ringkasan"]["rerata_iou_i_agen_vs_A"] == 0.5  # 1.0 pada pos, 0.0 pada neg
    assert len(res["fp_agen_pada_negatif_AR"]) == 1
    assert res["fp_agen_pada_negatif_AR"][0]["fp_jelas_px"] > 0
    assert res["fp_R_pada_negatif_A"][0]["fp_px"] == 0
