# -*- coding: utf-8 -*-
"""
Unit test untuk modul eval/konsensus.py.

Menguji logika pembentukan label konsensus A dan B [Usulan desain]
menggunakan kasus sintetis:
1. Dua persegi dengan fraksi analitik yang diketahui persis.
2. Kasus A = B (anotasi identik) tidak menghasilkan piksel ragu (255).
3. Hari tanpa asap (kosong) menghasilkan seluruh piksel bernilai 0 tanpa galat.
4. Fitur dengan ragu = 1 di A atau B otomatis dipetakan ke kelas 255 (ragu).
5. Partisi semesta piksel tepat (jumlah kelas 0, 1, dan 255 sama dengan total piksel).
"""
import unittest
import numpy as np
import tempfile
import os
import json
from eval.konsensus import (
    bangun_label_konsensus,
    muat_mask_pasti_dan_ragu,
    simpan_label_png,
)


class TestKonsensusSintetis(unittest.TestCase):
    """Pengujian analitik dan perilaku modul pembangun konsensus."""

    def setUp(self):
        # Grid sintetis 10x10 piksel (100 px total)
        # Parameter .pgw sintetis 6-elemen: [dx, 0, 0, dy, x0, y0]
        self.lebar = 10
        self.tinggi = 10
        self.total_px = 100
        self.pgw_sintetis = [1.0, 0.0, 0.0, -1.0, 0.0, 0.0]

    def _buat_geojson_persegi(self, col_min, row_min, col_max, row_max, ragu=0):
        """Membuat GeoJSON sintetis poligon persegi dalam koordinat dunia pgw_sintetis."""
        x1, y1 = float(col_min), -float(row_min)
        x2, y2 = float(col_max), -float(row_max)
        coords = [
            [
                [x1, y1],
                [x2, y1],
                [x2, y2],
                [x1, y2],
                [x1, y1],
            ]
        ]
        return {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "properties": {"id": 1, "ragu": ragu},
                    "geometry": {"type": "Polygon", "coordinates": coords},
                }
            ],
        }

    def test_dua_persegi_fraksi_analitik(self):
        """Uji dua persegi dengan fraksi analitik yang dihitung secara eksak."""
        # Persegi A: col [2, 6], row [2, 6] -> rasterisasi mencakup indeks 2,3,4,5,6 (5x5 = 25 px)
        # Persegi B: col [4, 8], row [4, 8] -> rasterisasi mencakup indeks 4,5,6,7,8 (5x5 = 25 px)
        # Irisan pasti (kelas 1): indeks col [4, 6], row [4, 6] (3x3 = 9 px, fraksi 0.09)
        # Hanya A: 25 - 9 = 16 px (fraksi 0.16)
        # Hanya B: 25 - 9 = 16 px (fraksi 0.16)
        # Total ragu (kelas 255): 16 + 16 = 32 px (fraksi 0.32)
        # Bukan asap (kelas 0): 100 - (9 + 32) = 59 px (fraksi 0.59)
        geo_a = self._buat_geojson_persegi(2, 2, 6, 6, ragu=0)
        geo_b = self._buat_geojson_persegi(4, 4, 8, 8, ragu=0)

        label_arr, stats = bangun_label_konsensus(
            geo_a, geo_b, self.pgw_sintetis, lebar=self.lebar, tinggi=self.tinggi
        )

        self.assertEqual(label_arr.shape, (10, 10))
        self.assertEqual(label_arr.dtype, np.uint8)

        # Uji nilai piksel unik hanya dalam {0, 1, 255}
        nilai_unik = set(np.unique(label_arr))
        self.assertTrue(nilai_unik.issubset({0, 1, 255}))

        # Verifikasi angka piksel dan fraksi
        self.assertEqual(stats["kelas_1_asap_pasti"]["piksel"], 9)
        self.assertAlmostEqual(stats["kelas_1_asap_pasti"]["fraksi"], 0.09)

        self.assertEqual(stats["kelas_255_ragu_total"]["piksel"], 32)
        self.assertAlmostEqual(stats["kelas_255_ragu_total"]["fraksi"], 0.32)
        self.assertEqual(stats["kelas_255_ragu_total"]["rincian"]["hanya_a"]["piksel"], 16)
        self.assertAlmostEqual(stats["kelas_255_ragu_total"]["rincian"]["hanya_a"]["fraksi"], 0.16)
        self.assertEqual(stats["kelas_255_ragu_total"]["rincian"]["hanya_b"]["piksel"], 16)
        self.assertAlmostEqual(stats["kelas_255_ragu_total"]["rincian"]["hanya_b"]["fraksi"], 0.16)

        self.assertEqual(stats["kelas_0_bukan_asap"]["piksel"], 59)
        self.assertAlmostEqual(stats["kelas_0_bukan_asap"]["fraksi"], 0.59)

        # Verifikasi partisi semesta piksel
        self.assertEqual(
            stats["kelas_1_asap_pasti"]["piksel"]
            + stats["kelas_255_ragu_total"]["piksel"]
            + stats["kelas_0_bukan_asap"]["piksel"],
            self.total_px,
        )

    def test_a_sama_dengan_b_tidak_menghasilkan_255(self):
        """Ketika A = B secara identik tanpa ragu, tidak ada piksel kelas 255."""
        geo_a = self._buat_geojson_persegi(3, 3, 6, 6, ragu=0)
        geo_b = self._buat_geojson_persegi(3, 3, 6, 6, ragu=0)

        label_arr, stats = bangun_label_konsensus(
            geo_a, geo_b, self.pgw_sintetis, lebar=self.lebar, tinggi=self.tinggi
        )

        # Persegi indeks 3,4,5,6 -> 4x4 = 16 px
        self.assertEqual(stats["kelas_1_asap_pasti"]["piksel"], 16)
        self.assertEqual(stats["kelas_255_ragu_total"]["piksel"], 0)
        self.assertAlmostEqual(stats["kelas_255_ragu_total"]["fraksi"], 0.0)
        self.assertEqual(int(np.sum(label_arr == 255)), 0)
        self.assertEqual(stats["kelas_0_bukan_asap"]["piksel"], 84)

    def test_hari_tanpa_asap_kosong_menghasilkan_semua_nol(self):
        """Ketika GeoJSON A dan B kosong (hari tanpa asap), seluruh grid bernilai 0 tanpa galat."""
        geo_kosong_a = {"type": "FeatureCollection", "features": []}
        geo_kosong_b = {"type": "FeatureCollection", "features": []}

        label_arr, stats = bangun_label_konsensus(
            geo_kosong_a, geo_kosong_b, self.pgw_sintetis, lebar=self.lebar, tinggi=self.tinggi
        )

        self.assertEqual(stats["kelas_1_asap_pasti"]["piksel"], 0)
        self.assertEqual(stats["kelas_255_ragu_total"]["piksel"], 0)
        self.assertEqual(stats["kelas_0_bukan_asap"]["piksel"], 100)
        self.assertAlmostEqual(stats["kelas_0_bukan_asap"]["fraksi"], 1.0)
        self.assertTrue(np.all(label_arr == 0))

    def test_fitur_dengan_ragu_menjadi_255(self):
        """Fitur bertanda ragu = 1 di A atau B otomatis dipetakan ke kelas 255."""
        # A menandai persegi [3, 6] x [3, 6] dengan ragu = 1
        # B menandai persegi sama [3, 6] x [3, 6] dengan ragu = 0 (pasti)
        # Karena A ragu, irisan tidak boleh menjadi kelas 1, melainkan harus kelas 255
        geo_a_ragu = self._buat_geojson_persegi(3, 3, 6, 6, ragu=1)
        geo_b_pasti = self._buat_geojson_persegi(3, 3, 6, 6, ragu=0)

        label_arr, stats = bangun_label_konsensus(
            geo_a_ragu, geo_b_pasti, self.pgw_sintetis, lebar=self.lebar, tinggi=self.tinggi
        )

        self.assertEqual(stats["kelas_1_asap_pasti"]["piksel"], 0)
        self.assertEqual(stats["kelas_255_ragu_total"]["piksel"], 16)
        self.assertEqual(stats["kelas_255_ragu_total"]["rincian"]["ragu_fitur"]["piksel"], 16)
        self.assertEqual(int(np.sum(label_arr == 255)), 16)
        self.assertEqual(int(np.sum(label_arr == 1)), 0)

    def test_simpan_label_png_membaca_kembali_persis(self):
        """Memastikan fungsi simpan_label_png menyimpan berkas PNG uint8 mode L yang terbaca persis."""
        arr_sintetis = np.array([[0, 1], [255, 0]], dtype=np.uint8)
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tf:
            temp_path = tf.name

        try:
            simpan_label_png(arr_sintetis, temp_path)
            from PIL import Image
            img = Image.open(temp_path)
            arr_baca = np.array(img, dtype=np.uint8)
            self.assertTrue(np.array_equal(arr_sintetis, arr_baca))
        finally:
            if os.path.exists(temp_path):
                os.remove(temp_path)


if __name__ == "__main__":
    unittest.main()
