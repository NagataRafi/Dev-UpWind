# -*- coding: utf-8 -*-
"""Uji unit ringan untuk artefak fase S1 (offline, tanpa jaringan/data besar)."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "pipeline"))
sys.path.insert(0, str(REPO_ROOT / "scripts" / "segmentasi_s1"))

from pembuat_dataset import (  # noqa: E402
    BAND_REFLEKTAN,
    KANAL_DESKRIPSI,
    KANAL_DESKRIPSI_V2,
    bangun_urutan_kanal,
)
from kerangka_dan_split import cek_jarak_min_lintas, kategori_awan_b13  # noqa: E402
from buat_quicklook import simpan_quicklook_dan_paket  # noqa: E402
from qc_anotasi_s1 import periksa_satu_adegan_geojson  # noqa: E402
from iaa_s1 import hitung_iaa_daftar  # noqa: E402


def _kotak_geojson(lon0, lat0, lon1, lat1, cls_id=1, ragu=0):
    return {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {"id": cls_id, "ragu": ragu},
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[[lon0, lat0], [lon1, lat0], [lon1, lat1], [lon0, lat1], [lon0, lat0]]],
                },
            }
        ],
    }


class TestSegmentasiS1(unittest.TestCase):
    def test_skema_kanal_v1_utuh_dan_v2_28(self):
        u1, n1 = bangun_urutan_kanal("0300", "0250", "0230", "0220", "v1_15")
        self.assertEqual(len(u1), 15)
        self.assertEqual(n1, KANAL_DESKRIPSI)

        u2, n2 = bangun_urutan_kanal("0300", "0250", "0230", "0220", "v2_28")
        self.assertEqual(len(u2), 28)
        self.assertEqual(n2, KANAL_DESKRIPSI_V2)
        for b in (1, 2, 3, 4, 5, 6):
            self.assertIn(b, BAND_REFLEKTAN)
            self.assertIn(("0300", b), u2)
        for b in (7, 13, 14, 15):
            self.assertNotIn(b, BAND_REFLEKTAN)
            self.assertIn(("0300", b), u2)
        # Beda waktu memuat B05, B07, B13, B15
        for tm in ("0250", "0230", "0220"):
            for b in (3, 4, 5, 7, 13, 15):
                self.assertIn((tm, b), u2)

    def test_kategori_awan_dan_jarak_episode(self):
        self.assertEqual(kategori_awan_b13(0.30, 0.10), "awan_dingin")
        self.assertEqual(kategori_awan_b13(0.10, 0.30), "awan_hangat")
        self.assertEqual(kategori_awan_b13(0.10, 0.10), "bersih")
        gap, pair = cek_jarak_min_lintas(["2023-08-01", "2023-09-10"], ["2023-08-09", "2023-10-01"])
        self.assertEqual(gap, 8)
        self.assertEqual(pair, ("2023-08-01", "2023-08-09"))

    def test_quicklook_sintetis_dan_qc_awan_dingin(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "ql"
            h, w = 460, 640
            bands = {
                "t0_B01_albedo": np.full((h, w), 0.2, dtype=np.float32),
                "t0_B02_albedo": np.full((h, w), 0.2, dtype=np.float32),
                "t0_B03_albedo": np.full((h, w), 0.15, dtype=np.float32),
                "t0_B07_TB_kelvin": np.full((h, w), 302.0, dtype=np.float32),
                "t0_B13_TB_kelvin": np.full((h, w), 295.0, dtype=np.float32),
            }
            bands["t0_B13_TB_kelvin"][:50, :50] = 240.0
            res = simpan_quicklook_dan_paket(
                "uji_sintetis", "kalteng", bands, out,
                dt_utc=datetime(2023, 9, 1, 3, 0, tzinfo=timezone.utc), export_qgis=True,
            )
            self.assertTrue(Path(res["quicklook_png"]).is_file())
            self.assertTrue((out / "awan_dingin.png").is_file())
            self.assertTrue((out / "b07_minus_b13.png").is_file())
            self.assertTrue((out / "template_anotasi_kalteng.geojson").is_file())

            # QC: poligon menimpa awan dingin di sudut barat laut -> harus memicu peringatan
            pgw = [0.01, 0.0, 0.0, -0.01, 109.805, -0.205]
            cold = np.asarray(Image.open(out / "awan_dingin.png").convert("L")) > 127
            gp_bad = out / "hasil_bad.geojson"
            gp_bad.write_text(json.dumps(_kotak_geojson(109.85, -0.25, 110.2, -0.55, 1, 0)), encoding="utf-8")
            qc_bad = periksa_satu_adegan_geojson(gp_bad, pgw, "kalteng", "uji_sintetis", cold_mask=cold)
            self.assertTrue(any("tumpang_tindih_awan_dingin_tinggi" in p for p in qc_bad["peringatan"]))

            # QC: GeoJSON kosong -> negatif_terkonfirmasi tanpa peringatan
            gp_empty = out / "hasil_kosong.geojson"
            gp_empty.write_text(json.dumps({"type": "FeatureCollection", "features": []}), encoding="utf-8")
            qc_ok = periksa_satu_adegan_geojson(gp_empty, pgw, "kalteng", "uji_sintetis", cold_mask=cold)
            self.assertEqual(qc_ok["status_adegan"], "negatif_terkonfirmasi")
            self.assertEqual(qc_ok["peringatan"], [])

    def test_iaa_s1_sintetis(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            da = root / "A" / "kalteng" / "s1"
            db = root / "B" / "kalteng" / "s1"
            da.mkdir(parents=True)
            db.mkdir(parents=True)
            pgw_txt = "0.01\n0.0\n0.0\n-0.01\n109.805\n-0.205\n"
            (da / "rgb.pgw").write_text(pgw_txt, encoding="utf-8")
            (db / "rgb.pgw").write_text(pgw_txt, encoding="utf-8")
            (da / "a.geojson").write_text(json.dumps(_kotak_geojson(111.0, -1.0, 112.0, -2.0, 1, 0)), encoding="utf-8")
            (db / "b.geojson").write_text(json.dumps(_kotak_geojson(111.0, -1.0, 112.0, -2.0, 1, 0)), encoding="utf-8")
            res = hitung_iaa_daftar(root / "A", root / "B", [("kalteng", "s1")], out_dir=root / "out")
            self.assertEqual(res["n_selesai"], 1)
            self.assertAlmostEqual(res["rata_rata_positif"]["iou_mean"], 1.0, places=5)
            self.assertAlmostEqual(res["rata_rata_positif"]["cohens_kappa_mean"], 1.0, places=5)


if __name__ == "__main__":
    unittest.main()
