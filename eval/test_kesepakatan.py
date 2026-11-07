# -*- coding: utf-8 -*-
"""
Unit test untuk modul eval.kesepakatan.
Menguji kasus sintetis:
1. Dua persegi dengan IoU dan Dice analitik.
2. Kasus lubang (donut / polygon with holes).
3. Kasus tidak ada asap (metrik dilaporkan sebagai None, bukan 0 atau 1).
4. Kasus identik A = B menghasilkan IoU 1.0.
5. Uji sensitivitas toleransi pelebaran 2 piksel (analitik).
6. Uji pergeseran masker dan pemulihan sintetis (persegi digeser dx=3, dy=2 pulih IoU 1.0).
7. Uji pembuatan peta ketidaksepakatan PNG.
"""
import os
import sys
import unittest
import tempfile
import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from eval.kesepakatan import (
    hitung_metrik_kesepakatan,
    hitung_sensitivitas_toleransi,
    buat_peta_ketidaksepakatan,
    muat_mask_geojson,
    geser_mask,
    cari_geseran_terbaik,
)


class TestKesepakatan(unittest.TestCase):

    def test_dua_persegi_analitik(self):
        """Dua persegi 100x100 dengan overlap 50x100:

        Luas A = 10000, Luas B = 10000, Irisan = 5000, Gabungan = 15000.
        IoU analitik = 5000 / 15000 = 1/3 ~ 0.333333.
        Dice analitik = 10000 / 20000 = 0.5.
        """
        mask_a = np.zeros((460, 640), dtype=bool)
        mask_b = np.zeros((460, 640), dtype=bool)

        mask_a[50:150, 50:150] = True   # 100 x 100 = 10000 px
        mask_b[50:150, 100:200] = True  # 100 x 100 = 10000 px

        res = hitung_metrik_kesepakatan(mask_a, mask_b)

        self.assertEqual(res["luas_a"], 10000)
        self.assertEqual(res["luas_b"], 10000)
        self.assertEqual(res["irisan"], 5000)
        self.assertEqual(res["gabungan"], 15000)
        self.assertAlmostEqual(res["iou"], 1.0 / 3.0, places=6)
        self.assertAlmostEqual(res["dice"], 0.5, places=6)
        self.assertAlmostEqual(res["presisi_b_thd_a"], 0.5, places=6)
        self.assertAlmostEqual(res["recall_b_thd_a"], 0.5, places=6)
        self.assertAlmostEqual(res["presisi_a_thd_b"], 0.5, places=6)
        self.assertAlmostEqual(res["recall_a_thd_b"], 0.5, places=6)
        self.assertEqual(res["selisih_luas_px"], 0)
        self.assertAlmostEqual(res["selisih_luas_relatif_persen"], 0.0, places=6)

    def test_kasus_a_sama_dengan_b(self):
        """Jika A == B (luas > 0), IoU dan Dice harus tepat 1.0."""
        mask = np.zeros((460, 640), dtype=bool)
        mask[100:200, 100:200] = True

        res = hitung_metrik_kesepakatan(mask, mask)

        self.assertEqual(res["luas_a"], 10000)
        self.assertEqual(res["luas_b"], 10000)
        self.assertEqual(res["irisan"], 10000)
        self.assertEqual(res["gabungan"], 10000)
        self.assertEqual(res["iou"], 1.0)
        self.assertEqual(res["dice"], 1.0)
        self.assertEqual(res["presisi_b_thd_a"], 1.0)
        self.assertEqual(res["recall_b_thd_a"], 1.0)
        self.assertEqual(res["selisih_luas_px"], 0)
        self.assertEqual(res["selisih_luas_relatif_persen"], 0.0)

    def test_kasus_tidak_ada_asap(self):
        """Jika kedua masker kosong, metrik tak terdefinisi harus None, bukan 0 atau 1."""
        mask_kosong_a = np.zeros((460, 640), dtype=bool)
        mask_kosong_b = np.zeros((460, 640), dtype=bool)

        res = hitung_metrik_kesepakatan(mask_kosong_a, mask_kosong_b)

        self.assertEqual(res["luas_a"], 0)
        self.assertEqual(res["luas_b"], 0)
        self.assertEqual(res["irisan"], 0)
        self.assertEqual(res["gabungan"], 0)
        self.assertIsNone(res["iou"])
        self.assertIsNone(res["dice"])
        self.assertIsNone(res["presisi_b_thd_a"])
        self.assertIsNone(res["recall_b_thd_a"])
        self.assertIsNone(res["presisi_a_thd_b"])
        self.assertIsNone(res["recall_a_thd_b"])
        self.assertEqual(res["selisih_luas_px"], 0)
        self.assertIsNone(res["selisih_luas_relatif_persen"])

    def test_kasus_satu_kosong_satu_ada(self):
        """Jika satu masker kosong dan satu berisi, IoU = 0.0, pembagian 0 jadi None."""
        mask_ada = np.zeros((460, 640), dtype=bool)
        mask_ada[10:20, 10:20] = True
        mask_kosong = np.zeros((460, 640), dtype=bool)

        # A ada, B kosong
        res = hitung_metrik_kesepakatan(mask_ada, mask_kosong)
        self.assertEqual(res["luas_a"], 100)
        self.assertEqual(res["luas_b"], 0)
        self.assertEqual(res["irisan"], 0)
        self.assertEqual(res["gabungan"], 100)
        self.assertEqual(res["iou"], 0.0)
        self.assertEqual(res["dice"], 0.0)
        self.assertIsNone(res["presisi_b_thd_a"]) # pembagi luas_b = 0
        self.assertEqual(res["recall_b_thd_a"], 0.0)
        self.assertEqual(res["presisi_a_thd_b"], 0.0)
        self.assertIsNone(res["recall_a_thd_b"]) # pembagi luas_b = 0
        self.assertEqual(res["selisih_luas_px"], -100)
        self.assertEqual(res["selisih_luas_relatif_persen"], -100.0)

    def test_kasus_lubang(self):
        """Persegi A 100x100 memiliki lubang 40x40 di tengah:

        Luas A = 10000 - 1600 = 8400.
        Persegi B adalah persegi penuh 100x100 (luas 10000).
        Irisan = 8400, Gabungan = 10000.
        IoU = 8400 / 10000 = 0.84.
        Dice = 16800 / 18400 ~ 0.913043.
        """
        mask_a = np.zeros((460, 640), dtype=bool)
        mask_a[50:150, 50:150] = True
        mask_a[80:120, 80:120] = False  # Lubang 40x40

        mask_b = np.zeros((460, 640), dtype=bool)
        mask_b[50:150, 50:150] = True   # Persegi penuh 100x100

        res = hitung_metrik_kesepakatan(mask_a, mask_b)

        self.assertEqual(res["luas_a"], 8400)
        self.assertEqual(res["luas_b"], 10000)
        self.assertEqual(res["irisan"], 8400)
        self.assertEqual(res["gabungan"], 10000)
        self.assertAlmostEqual(res["iou"], 0.84, places=6)
        self.assertAlmostEqual(res["dice"], 2.0 * 8400 / 18400, places=6)
        self.assertAlmostEqual(res["presisi_b_thd_a"], 0.84, places=6)
        self.assertEqual(res["recall_b_thd_a"], 1.0)

    def test_sensitivitas_toleransi_analitik(self):
        """Uji nilai analitik toleransi dua arah radius 2 piksel (filter_size=5).

        Kasus 1: Persegi 10x10 digeser 1 px ke kanan.
        A: [10:20, 10:20], B: [10:20, 11:21].
        Luas A = 100, Luas B = 100.
        Irisan dasar = 90, Gabungan dasar = 110. IoU dasar = 90/110 ~ 0.818182.
        Karena simpangan 1 px <= toleransi 2 px:
        dilasi(A) melingkupi seluruh B (100 px), dan dilasi(B) melingkupi seluruh A (100 px).
        irisan_toleransi = A U B = 110 px.
        IoU toleransi dua arah analitik = 110 / 110 = 1.0.

        Kasus 2: Persegi 10x10 digeser 3 px ke kanan.
        A: [10:20, 10:20], B: [10:20, 13:23].
        Irisan dasar = 70, Gabungan dasar = 130. IoU dasar = 70/130 ~ 0.538462.
        dilasi_2(A) menjangkau kolom 8..21 -> mengiris B pada kolom 13..21 (9 kolom x 10 baris = 90 px).
        dilasi_2(B) menjangkau kolom 11..24 -> mengiris A pada kolom 11..19 (9 kolom x 10 baris = 90 px).
        irisan_toleransi = kolom 11..21 (11 kolom x 10 baris = 110 px).
        IoU toleransi dua arah analitik = 110 / 130 = 11 / 13 ~ 0.846154.
        """
        # Kasus 1 (selisih 1 px)
        m_a1 = np.zeros((50, 50), dtype=bool)
        m_b1 = np.zeros((50, 50), dtype=bool)
        m_a1[10:20, 10:20] = True
        m_b1[10:20, 11:21] = True

        res1 = hitung_sensitivitas_toleransi(m_a1, m_b1, filter_size=5)
        self.assertAlmostEqual(res1["iou_toleransi_dua_arah"], 1.0, places=6)

        # Kasus 2 (selisih 3 px)
        m_a2 = np.zeros((50, 50), dtype=bool)
        m_b2 = np.zeros((50, 50), dtype=bool)
        m_a2[10:20, 10:20] = True
        m_b2[10:20, 13:23] = True

        res2 = hitung_sensitivitas_toleransi(m_a2, m_b2, filter_size=5)
        self.assertAlmostEqual(res2["iou_toleransi_dua_arah"], 11.0 / 13.0, places=6)

    def test_geser_mask_dan_pulihkan_sintetis(self):
        """Uji pemulihan pergeseran sintetis:

        Persegi A di [20:40, 30:50] (luas 400).
        Persegi B adalah A yang digeser 3 px ke kanan (dx=3) dan 2 px ke bawah (dy=2).
        Pencarian di rentang [-12, 12] harus menemukan pergeseran optimal pada B
        sebesar dx=-3, dy=-2 dengan IoU maks tepat 1.0.
        """
        m_a = np.zeros((100, 100), dtype=bool)
        m_a[20:40, 30:50] = True

        m_b = geser_mask(m_a, dx=3, dy=2)
        self.assertEqual(np.sum(m_b), 400)

        res = cari_geseran_terbaik(m_a, m_b, rentang=12)
        self.assertLess(res["iou_dasar"], 1.0)
        self.assertAlmostEqual(res["iou_maks"], 1.0, places=6)
        self.assertEqual(res["dx_terbaik"], -3)
        self.assertEqual(res["dy_terbaik"], -2)
        self.assertEqual(res["ofset_b_thd_a"], (3, 2))

    def test_buat_peta_ketidaksepakatan(self):
        """Uji pembentukan citra PNG ketidaksepakatan."""
        mask_a = np.zeros((460, 640), dtype=bool)
        mask_b = np.zeros((460, 640), dtype=bool)

        mask_a[10:30, 10:30] = True   # [10:20, 10:30] hanya A
        mask_b[20:40, 10:30] = True   # [20:30, 10:30] keduanya, [30:40, 10:30] hanya B

        with tempfile.TemporaryDirectory() as td:
            png_out = os.path.join(td, "peta_test.png")
            buat_peta_ketidaksepakatan(mask_a, mask_b, png_out)
            self.assertTrue(os.path.isfile(png_out))

            im = Image.open(png_out)
            self.assertEqual(im.size, (640, 460))
            self.assertEqual(im.mode, "RGB")
            arr = np.asarray(im)

            # Piksel latar (0, 0)
            np.testing.assert_array_equal(arr[0, 0], [20, 24, 33])
            # Piksel hanya A (15, 15) -> Amber
            np.testing.assert_array_equal(arr[15, 15], [255, 170, 0])
            # Piksel keduanya (25, 15) -> Hijau
            np.testing.assert_array_equal(arr[25, 15], [0, 230, 115])
            # Piksel hanya B (35, 15) -> Merah
            np.testing.assert_array_equal(arr[35, 15], [255, 60, 60])


if __name__ == "__main__":
    unittest.main()
