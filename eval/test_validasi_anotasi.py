# -*- coding: utf-8 -*-
"""Uji unit eval/validasi_anotasi.py dengan GeoJSON sintetis.

Luas yang diketahui diukur dengan semantik rasterisasi Pillow yang
inklusif terhadap koordinat batas (diprobe, bukan ditebak).
"""
import json
import os
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from eval.validasi_anotasi import (  # noqa: E402
    analisis_adengan,
    baca_kelas_protokol,
    batas_adengan,
    baca_pgw,
    geometri_valid,
    hitung_iou_mask,
    muat_mask_png,
    periksa_kemiripan_geometri_adegan,
    raster_geometri,
)


def persegi(x0, y0, x1, y1):
    """Ring tertutup persegi (urutan titik bebas untuk uji)."""
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]]


PGW_SINTETIS = [1.0, 0.0, 0.0, 1.0, 0.0, 0.0]  # [A,D,B,C,E,F]: dunia = indeks piksel


class UjiGeometri(unittest.TestCase):
    def test_persegi_berlubang_luas_diketahui(self):
        # persegi (1,1)-(9,9) berlubang (3,3)-(7,7); Pillow inklusif batas:
        # persegi 9x9 = 81, lubang 5x5 = 25 -> 56 piksel.
        geom = {
            "type": "Polygon",
            "coordinates": [persegi(1, 1, 9, 9), persegi(3, 3, 7, 7)],
        }
        mask = raster_geometri(geom, PGW_SINTETIS, 10, 10)
        self.assertEqual(int(mask.sum()), 56, "luas persegi berlubang")

    def test_persegi_tanpa_lubang(self):
        geom = {"type": "Polygon", "coordinates": [persegi(1, 1, 9, 9)]}
        mask = raster_geometri(geom, PGW_SINTETIS, 10, 10)
        self.assertEqual(int(mask.sum()), 81)

    def test_multipolygon_dua_bagian(self):
        geom = {
            "type": "MultiPolygon",
            "coordinates": [
                [persegi(1, 1, 3, 3)],
                [persegi(6, 6, 8, 8)],
            ],
        }
        mask = raster_geometri(geom, PGW_SINTETIS, 10, 10)
        # masing-masing 3x3 = 9, bersebelahan tanpa tumpang tindih -> 18
        self.assertEqual(int(mask.sum()), 18)

    def test_geometri_valid(self):
        ok, _ = geometri_valid({"type": "Polygon",
                                "coordinates": [persegi(0, 0, 5, 5)]})
        self.assertTrue(ok)
        ring_terbuka = [[0, 0], [9, 0], [9, 9], [0, 9]]  # tidak tertutup, 4 titik
        ok, pel = geometri_valid({"type": "Polygon", "coordinates": [ring_terbuka]})
        self.assertFalse(ok)
        self.assertIn("tidak tertutup", " ".join(pel))
        ok, pel = geometri_valid({"type": "Polygon",
                                  "coordinates": [[[0, 0], [9, 0], [0, 0]]]})
        self.assertFalse(ok)  # kurang dari 4 titik
        ring_nan = [[0, 0], [9, 0], [9, 9], [float("nan"), 9], [0, 0]]
        ok, pel = geometri_valid({"type": "Polygon", "coordinates": [ring_nan]})
        self.assertFalse(ok)
        self.assertIn("NaN", " ".join(pel))

    def test_baca_pgw_batas(self):
        pgw = baca_pgw(os.path.join(os.path.dirname(__file__), "perangkat_uji",
                                    "uji.pgw"))
        self.assertEqual(pgw, PGW_SINTETIS)
        batas = batas_adengan(pgw, 10, 10)
        self.assertEqual(batas, (-0.5, -0.5, 9.5, 9.5))


PROTOKOL_MD_SINTETIS = """# Protokol uji

| Kelas | Kode | Kriteria |
| --- | --- | --- |
| **Asap Pekat** | `1` | uji |
| **Asap Tipis / Kabur** | `2` | uji |
| **Asap di Bawah Awan** | `3` (Terhalang) | uji |
"""


class UjiAdenganSintetis(unittest.TestCase):
    """Adengan sintetis lengkap: pgw, PNG maske, hasil*.geojson, protokol."""

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.folder = os.path.join(self.dir.name, "adengan_uji")
        os.makedirs(self.folder)
        from PIL import Image as pil

        pgw = PGW_SINTETIS
        with open(os.path.join(self.folder, "rgb.pgw"), "w") as f:
            f.write("\n".join(repr(v) for v in pgw))

        # rgb.png hanya untuk ukuran grid
        pil.new("RGB", (10, 10), (0, 0, 0)).save(
            os.path.join(self.folder, "rgb.png"))

        # awan_dingin: piksel (4,4)-(6,6) terisi? gunakan koordinat batas
        k = pil.new("L", (10, 10), 0)
        ImageDraw.Draw(k).polygon([(3, 3), (6, 3), (6, 6), (3, 6), (3, 3)], fill=255)
        k.save(os.path.join(self.folder, "awan_dingin.png"))

        # garis_pantai RGBA: kolom 0 terisi
        k = pil.new("RGBA", (10, 10), (0, 0, 0, 0))
        ImageDraw.Draw(k).polygon([(0, 0), (0, 9), (1, 9), (1, 0)], fill=(255, 0, 0, 255))
        k.save(os.path.join(self.folder, "garis_pantai.png"))

        # hasil: asap pekat 1 poligon menutupi grid (5,5)-(8,8) -> 4x4 = 16
        geojson = {
            "type": "FeatureCollection",
            "features": [
                {"type": "Feature", "properties": {"id": 1, "ragu": None},
                 "geometry": {"type": "Polygon",
                              "coordinates": [persegi(5, 5, 8, 8)]}},
            ],
        }
        with open(os.path.join(self.folder, "hasil_uji.geojson"), "w") as f:
            json.dump(geojson, f)

        protokol = os.path.join(self.dir.name, "protokol.md")
        with open(protokol, "w", encoding="utf-8") as f:
            f.write(PROTOKOL_MD_SINTETIS)
        self.protokol = protokol

    def tearDown(self):
        self.dir.cleanup()

    def test_analisis_adengan_sintetis(self):
        kelas = baca_kelas_protokol(self.protokol)
        self.assertEqual(kelas[1], "Asap Pekat")
        self.assertEqual(kelas[2], "Asap Tipis / Kabur")
        a = analisis_adengan(self.folder, kelas)
        self.assertEqual(a["jumlah_fitur_per_kelas"], {"Asap Pekat": 1})
        self.assertEqual(a["asap_piksel"], 16)
        self.assertAlmostEqual(a["asap_persen_adegan"], 16.0)
        # awan sintetis (3,3)-(6,6) tidak menumpuk asap (5,5)-(8,8)? PIL
        # inklusif batas -> irisan piksel (5,5),(6,6)... diukur:
        mask_awan = muat_mask_png(os.path.join(self.folder, "awan_dingin.png"))
        self.assertEqual(int(mask_awan.sum()), 16)  # 4x4, koordinat 3..6
        self.assertFalse(a["pelanggaran_format"])
        self.assertFalse(a["koordinat_diluar_batas"])
        self.assertFalse(a["poligon_kecil_lt5px"])

    def test_mask_png_rgba(self):
        mask = muat_mask_png(os.path.join(self.folder, "garis_pantai.png"))
        self.assertEqual(int(mask.sum()), 20)  # kolom 0-1 x 10 baris (PIL inklusif)

    def _tulis_hasil(self, nama, fitur):
        with open(os.path.join(self.folder, nama), "w") as f:
            json.dump({"type": "FeatureCollection", "features": fitur}, f)

    def test_iterasi_semua_hasil_bukan_only_pertama(self):
        kelas = baca_kelas_protokol(self.protokol)
        # berkas pertama sudah ada di setUp (asap (5,5)-(8,8), 16 px).
        # berkas kedua: asap tipis id 2 (0,0)-(2,2) = 9 px.
        self._tulis_hasil("hasil_kedua.geojson", [
            {"type": "Feature", "properties": {"id": 2, "ragu": None},
             "geometry": {"type": "Polygon",
                          "coordinates": [persegi(0, 0, 2, 2)]}},
        ])
        a = analisis_adengan(self.folder, kelas)
        self.assertEqual(len(a["berkas_geojson_dipakai"]), 2,
                         "kedua berkas hasil* harus diiterasi")
        self.assertEqual(set(a["jumlah_fitur_per_kelas"]),
                         {"Asap Pekat", "Asap Tipis / Kabur"})
        # union asap 16 + 9 (tak tumpang tindih) = 25
        self.assertEqual(a["asap_piksel"], 25)
        self.assertEqual(a["jumlah_fitur_per_kelas"]["Asap Tipis / Kabur"], 1)

    def test_geojson_paths_eksplisit(self):
        kelas = baca_kelas_protokol(self.protokol)
        kedua = os.path.join(self.folder, "hasil_kedua.geojson")
        self._tulis_hasil("hasil_kedua.geojson", [
            {"type": "Feature", "properties": {"id": 2, "ragu": None},
             "geometry": {"type": "Polygon",
                          "coordinates": [persegi(0, 0, 2, 2)]}},
        ])
        a = analisis_adengan(self.folder, kelas, geojson_paths=[kedua])
        self.assertEqual(a["berkas_geojson_dipakai"], ["hasil_kedua.geojson"])
        self.assertEqual(a["jumlah_fitur_per_kelas"], {"Asap Tipis / Kabur": 1})
        self.assertEqual(a["asap_piksel"], 9)
        tidak_ada = analisis_adengan(self.folder, kelas,
                                     geojson_paths=[os.path.join(self.folder, "takada.geojson")])
        self.assertIn("berkas tidak ada", tidak_ada["adhagan"])

    def test_ragu_null_berarti_belum_ditandai(self):
        kelas = baca_kelas_protokol(self.protokol)
        a = analisis_adengan(self.folder, kelas)
        self.assertFalse(a["ragu"]["terisi"])
        self.assertEqual(a["ragu"]["belum_ditandai"], 1)
        # tidak ada ragu=True: skenario 2 identik skenario 1
        self.assertEqual(a["asap_piksel_skenario_2_tanpa_ragu"], a["asap_piksel"])
        self.assertEqual(a["ragu"]["fraksi_ragu_poligon_asap"], 0.0)

    def test_ragu_berniali_aksi_skenario_dua(self):
        kelas = baca_kelas_protokol(self.protokol)
        # tambah poligon asap id 1 dengan ragu=True (0,0)-(1,1) = 4 px
        self._tulis_hasil("hasil_ragu.geojson", [
            {"type": "Feature", "properties": {"id": 1, "ragu": True},
             "geometry": {"type": "Polygon",
                          "coordinates": [persegi(0, 0, 1, 1)]}},
        ])
        a = analisis_adengan(self.folder, kelas)
        self.assertTrue(a["ragu"]["terisi"])
        self.assertEqual(a["ragu"]["bernilai_ragu"], 1)
        self.assertEqual(a["ragu"]["belum_ditandai"], 1)  # poligon di setUp
        self.assertAlmostEqual(a["ragu"]["fraksi_ragu_poligon_asap"], 0.5)
        # skenario 1: union semua asap = 16 + 4 = 20 (tumpang tidak)
        self.assertEqual(a["asap_piksel"], 20)
        # skenario 2: ragu=bukan asap -> hanya 16
        self.assertEqual(a["asap_piksel_skenario_2_tanpa_ragu"], 16)

    def test_ragu_false_tidak_kurangi_asap(self):
        kelas = baca_kelas_protokol(self.protokol)
        self._tulis_hasil("hasil_tidak_ragu.geojson", [
            {"type": "Feature", "properties": {"id": 1, "ragu": False},
             "geometry": {"type": "Polygon",
                          "coordinates": [persegi(0, 0, 1, 1)]}},
        ])
        a = analisis_adengan(self.folder, kelas)
        self.assertTrue(a["ragu"]["terisi"])
        self.assertEqual(a["ragu"]["bernilai_tidak_ragu"], 1)
        self.assertEqual(a["asap_piksel_skenario_2_tanpa_ragu"], 20)

    def test_ragu_integer_0_dan_1(self):
        kelas = baca_kelas_protokol(self.protokol)
        # 1 fitur ragu=0 (tidak ragu), 1 fitur ragu=1 (ragu), setUp punya ragu=None (belum)
        self._tulis_hasil("hasil_int.geojson", [
            {"type": "Feature", "properties": {"id": 1, "ragu": 0},
             "geometry": {"type": "Polygon", "coordinates": [persegi(0, 0, 1, 1)]}},
            {"type": "Feature", "properties": {"id": 2, "ragu": 1},
             "geometry": {"type": "Polygon", "coordinates": [persegi(2, 2, 3, 3)]}},
        ])
        a = analisis_adengan(self.folder, kelas)
        self.assertTrue(a["ragu"]["terisi"])
        self.assertEqual(a["ragu"]["bernilai_tidak_ragu"], 1)
        self.assertEqual(a["ragu"]["bernilai_ragu"], 1)
        self.assertEqual(a["ragu"]["belum_ditandai"], 1)
        self.assertEqual(len(a["pelanggaran_format"]), 0)

    def test_ragu_nilai_tidak_dikenal_pelanggaran_format(self):
        kelas = baca_kelas_protokol(self.protokol)
        self._tulis_hasil("hasil_aneh.geojson", [
            {"type": "Feature", "properties": {"id": 1, "ragu": 2},
             "geometry": {"type": "Polygon", "coordinates": [persegi(0, 0, 1, 1)]}},
        ])
        a = analisis_adengan(self.folder, kelas)
        self.assertTrue(any("nilai ragu" in p for p in a["pelanggaran_format"]))

    def test_kemiripan_antar_adegan_iou_hampir_sama_warning(self):
        # Buat dua mask hampir sama (persegi 5x5 dan 5x5 identik -> IoU = 1.0)
        m1 = np.zeros((10, 10), dtype=bool)
        m2 = np.zeros((10, 10), dtype=bool)
        m1[2:7, 2:7] = True
        m2[2:7, 2:7] = True
        a1 = {"folder": "adegan_A", "_asap_mask": m1}
        a2 = {"folder": "adegan_B", "_asap_mask": m2}
        peringatan = periksa_kemiripan_geometri_adegan([a1, a2], ambang_iou=0.9)
        self.assertEqual(len(peringatan), 1)
        self.assertAlmostEqual(peringatan[0]["iou"], 1.0)
        self.assertIn("PERINGATAN", peringatan[0]["peringatan"])

    def test_kemiripan_antar_adegan_iou_rendah_tanpa_warning(self):
        # Buat dua mask dengan geometri berbeda (irisan kecil / IoU < 0.9)
        m1 = np.zeros((10, 10), dtype=bool)
        m2 = np.zeros((10, 10), dtype=bool)
        m1[0:3, 0:3] = True
        m2[5:8, 5:8] = True
        a1 = {"folder": "adegan_A", "_asap_mask": m1}
        a2 = {"folder": "adegan_B", "_asap_mask": m2}
        peringatan = periksa_kemiripan_geometri_adegan([a1, a2], ambang_iou=0.9)
        self.assertEqual(len(peringatan), 0)


if __name__ == "__main__":
    unittest.main()
