# -*- coding: utf-8 -*-
"""Uji unit offline fase S1b: mode anotasi minimal, paket buta, dan kerangka Kaggle CPU."""
from __future__ import annotations

import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts" / "segmentasi_s1"))
import unduh_dan_bangun_s1 as u_mod  # noqa: E402

FORBIDDEN_METHOD_WORDS = (
    "otsu", "u-net", "unet", "resnet", "efficientnet", "smokeviz",
    "logreg", "gbm", "random forest", "c2",
)


class TestSegmentasiS1b(unittest.TestCase):
    def test_estimasi_minimal_50_dan_25(self):
        uji_p = REPO_ROOT / "config" / "split_s1" / "uji_v1.json"
        e50 = u_mod.hitung_estimasi_anotasi_minimal(uji_p, limit=0)
        e25 = u_mod.hitung_estimasi_anotasi_minimal(uji_p, limit=25)
        self.assertEqual(e50["n_adegan"], 50)
        self.assertEqual(e50["n_anotasi_ganda"], 10)
        self.assertEqual(e50["kanal"], ["t0_B01", "t0_B02", "t0_B03", "t0_B07", "t0_B13"])
        self.assertEqual(e25["n_adegan"], 25)
        self.assertLess(e25["total_raw_unduhan_gb"], e50["total_raw_unduhan_gb"])
        self.assertLess(e50["puncak_disk_d_streaming_gb"], 1.0)

    def test_pilih_objek_band_seg_kalteng_s06_saja(self):
        keys = [
            "AHI-L1b-FLDK/2021/06/15/0300/HS_H08_20210615_0300_B01_FLDK_R10_S0510.DAT.bz2",
            "AHI-L1b-FLDK/2021/06/15/0300/HS_H08_20210615_0300_B01_FLDK_R10_S0610.DAT.bz2",
        ]
        self.assertEqual(len(u_mod._pilih_objek_band_seg(keys, 1, True, seg_list=("S0610",))), 1)
        self.assertEqual(len(u_mod._pilih_objek_band_seg(keys, 1, True, seg_list=("S0510", "S0610"))), 2)

    def test_berkas_pendamping_buta_tanpa_nama_metode_dan_paket_anotator2(self):
        entries = [
            {
                "scene_id": "kalteng_2021-05-01_0300", "region": "kalteng", "date": "2021-05-01",
                "key_time_utc": "0300", "sat": "noaa-himawari8", "glint_deg": 48.0,
                "glint_risiko": False, "anotasi_ganda": True,
                "harapan_awal": "positif_diharapkan", "firms_24h": 999,
            },
            {
                "scene_id": "riau_2021-06-01_0600", "region": "riau", "date": "2021-06-01",
                "key_time_utc": "0600", "sat": "noaa-himawari8", "glint_deg": 18.0,
                "glint_risiko": True, "anotasi_ganda": False,
                "harapan_awal": "negatif_berawan_diharapkan", "firms_24h": 0,
            },
        ]
        with tempfile.TemporaryDirectory() as td:
            p1 = Path(td) / "utama"
            p2 = Path(td) / "anot2"
            (p1 / "kalteng" / "kalteng_2021-05-01_0300").mkdir(parents=True)
            (p1 / "kalteng" / "kalteng_2021-05-01_0300" / "dummy.txt").write_text("ok", encoding="utf-8")
            u_mod.tulis_berkas_pendamping_paket(p1, entries, [], paket_anotator2_dir=p2, split_sha256="abc")

            for fn in (p1 / "manifest_paket.json", p1 / "lembar_keputusan_adegan.csv", p1 / "README.md",
                       p2 / "manifest_paket_anotator2.json", p2 / "lembar_keputusan_adegan_anotator2.csv", p2 / "README.md"):
                txt = fn.read_text(encoding="utf-8").lower()
                self.assertNotIn("harapan_awal", txt)
                self.assertNotIn("firms", txt)
                for bad in FORBIDDEN_METHOD_WORDS:
                    self.assertIsNone(re.search(rf"\b{re.escape(bad)}\b", txt), f"Found {bad!r} in {fn}")

            mf2 = json.loads((p2 / "manifest_paket_anotator2.json").read_text(encoding="utf-8"))
            self.assertEqual(mf2["jumlah_adegan"], 1)
            self.assertTrue((p2 / "kalteng" / "kalteng_2021-05-01_0300" / "dummy.txt").is_file())

    def test_kerangka_notebook_kaggle_cpu_valid_dan_tanpa_token(self):
        nb_p = REPO_ROOT / "pilot" / "s1b_bangun_dataset_kaggle_cpu_kerangka.ipynb"
        nb = json.loads(nb_p.read_text(encoding="utf-8"))
        self.assertEqual(nb["nbformat"], 4)
        raw = nb_p.read_text(encoding="utf-8")
        self.assertIn("JALANKAN_UNDUHAN = False", raw)
        self.assertNotRegex(raw, r"(?:KAGGLE_KEY|MAP_KEY|API_KEY|TOKEN|SECRET)\s*[:=]\s*['\"]?[A-Za-z0-9]{12,}")


if __name__ == "__main__":
    unittest.main()
