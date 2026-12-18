# -*- coding: utf-8 -*-
"""Unit test untuk eval/histogram_kelas.py."""

import unittest
import numpy as np
from eval.histogram_kelas import (
    hitung_histogram_bin_tetap,
    hitung_wasserstein,
    hitung_bhattacharyya,
    hitung_ambang_otsu,
)


class TestHistogramKelas(unittest.TestCase):
    """Pengujian unit analisis histogram per kelas dan metrik pemisahan."""

    def test_jumlah_histogram_sama_dengan_jumlah_piksel_kelas(self):
        """Memastikan jumlah hitungan histogram bin tetap persis sama dengan jumlah total piksel data."""
        np.random.seed(42)
        # 1. Albedo sintetis
        n_albedo = 1500
        data_albedo = np.random.uniform(-0.1, 1.2, n_albedo)  # Ada underflow dan overflow
        hist_alb = hitung_histogram_bin_tetap(data_albedo, "albedo")

        total_hitung_alb = sum(hist_alb["counts"]) + hist_alb["underflow_count"] + hist_alb["overflow_count"]
        self.assertEqual(
            total_hitung_alb,
            n_albedo,
            f"Jumlah hitungan histogram albedo ({total_hitung_alb}) != total piksel ({n_albedo})",
        )

        # 2. TB13 sintetis
        n_tb = 2500
        data_tb = np.random.uniform(190.0, 340.0, n_tb)  # Ada underflow dan overflow
        hist_tb = hitung_histogram_bin_tetap(data_tb, "TB")

        total_hitung_tb = sum(hist_tb["counts"]) + hist_tb["underflow_count"] + hist_tb["overflow_count"]
        self.assertEqual(
            total_hitung_tb,
            n_tb,
            f"Jumlah hitungan histogram TB13 ({total_hitung_tb}) != total piksel ({n_tb})",
        )

    def test_asersi_tumpang_tindih_mozaik_sintetis(self):
        """Uji asersi konsistensi piksel tumpang tindih pada perakitan mozaik:
        Jika piksel pada irisan tumpang tindih identik, rekonstruksi sukses;
        jika terjadi disparitas/ketidaksesuaian, harus memunculkan AssertionError.
        """
        # Kanvas mozaik mini (20x20)
        H, W = 20, 20
        mozaik = np.zeros((H, W), dtype=np.float32)
        terisi = np.zeros((H, W), dtype=bool)

        # Patch 1: [0:12, 0:12]
        p1 = np.ones((12, 12), dtype=np.float32) * 5.0
        mozaik[0:12, 0:12] = p1
        terisi[0:12, 0:12] = True

        # Patch 2: [8:20, 0:12] -> Overlap pada baris [8:12, 0:12]
        p2_identik = np.ones((12, 12), dtype=np.float32) * 5.0
        overlap_mask = terisi[8:20, 0:12]

        # Kasus 1: Overlap identik -> asersi sukses
        try:
            np.testing.assert_allclose(mozaik[8:20, 0:12][overlap_mask], p2_identik[overlap_mask])
            sukses = True
        except AssertionError:
            sukses = False
        self.assertTrue(sukses, "Asersi tumpang tindih gagal pada data identik")

        # Kasus 2: Overlap berbeda -> asersi harus raise AssertionError
        p2_beda = p2_identik.copy()
        p2_beda[0, 0] = 99.0  # Ubah nilai di area tumpang tindih
        with self.assertRaises(AssertionError):
            np.testing.assert_allclose(mozaik[8:20, 0:12][overlap_mask], p2_beda[overlap_mask])

    def test_wasserstein_distribusi_geseran_delta(self):
        """Wasserstein-1 pada distribusi sintetis yang digeser sejauh delta harus menghasilkan nilai delta."""
        np.random.seed(101)
        u = np.random.normal(loc=0.5, scale=0.08, size=10000)
        delta = 0.150
        v = u + delta

        w1 = hitung_wasserstein(u, v)
        self.assertAlmostEqual(
            w1,
            delta,
            places=3,
            msg=f"Wasserstein-1 {w1:.5f} tidak mendekati pergeseran delta {delta:.5f}",
        )

    def test_bhattacharyya_distribusi_identik(self):
        """Jarak Bhattacharyya pada dua distribusi probabilitas identik harus bernilai tepat 0,0."""
        np.random.seed(202)
        counts = np.random.randint(10, 500, size=50)
        d_b = hitung_bhattacharyya(counts, counts)
        self.assertAlmostEqual(
            d_b,
            0.0,
            places=6,
            msg=f"Jarak Bhattacharyya distribusi identik {d_b} != 0.0",
        )

    def test_ambang_otsu_bimodal_sintetis(self):
        """Memastikan fungsi Otsu numpy mampu menemukan ambang pemisah di antara dua puncak bimodal."""
        np.random.seed(303)
        puncak1 = np.random.normal(0.2, 0.03, 5000)
        puncak2 = np.random.normal(0.8, 0.03, 5000)
        bimodal = np.concatenate([puncak1, puncak2])

        t_otsu = hitung_ambang_otsu(bimodal, nbins=256)
        self.assertGreater(t_otsu, 0.35)
        self.assertLess(t_otsu, 0.65)

    def test_ambang_otsu_toleransi_relatif_bebas_skala(self):
        """Memverifikasi bahwa toleransi relatif murni (rtol=1e-9, atol=0.0) menghasilkan
        ambang pemisah yang invariant/bebas terhadap skala kanal (misal dikalikan faktor 1000).
        """
        np.random.seed(404)
        data_rendah = np.concatenate([np.random.normal(0.1, 0.01, 2000), np.random.normal(0.4, 0.01, 2000)])
        data_tinggi = data_rendah * 1000.0  # Skala seperti TB13 / Kelvin^2

        t_rendah = hitung_ambang_otsu(data_rendah, nbins=256, rtol=1e-9, atol=0.0)
        t_tinggi = hitung_ambang_otsu(data_tinggi, nbins=256, rtol=1e-9, atol=0.0)

        self.assertAlmostEqual(t_tinggi / t_rendah, 1000.0, places=2)

    def test_rincian_hanya_b_awan_dingin_14sep(self):
        """Memverifikasi perhitungan rincian per patch hanya-B yang beririsan dengan cloud_mask."""
        from eval.histogram_kelas import (
            DATASET_FISIK_DIR,
            DATASET_LABEL_DIR,
            hitung_rincian_hanya_b_awan_dingin_per_patch,
        )
        if not (DATASET_LABEL_DIR / "patch_asap_2019-09-14_kalteng_p00.npz").exists() or not (
            DATASET_FISIK_DIR / "patch_asap_2019-09-14_kalteng_p00.npz"
        ).exists():
            self.skipTest("Data lokal dataset_p3a_label_v1 / dataset_p3a_fisik_v3 tidak tersedia.")
        rincian = hitung_rincian_hanya_b_awan_dingin_per_patch("asap_2019-09-14")
        self.assertEqual(len(rincian), 6)
        # Patch p00 harus memuat awan dingin terbanyak
        p00 = [p for p in rincian if p["patch_id"] == "p00"][0]
        self.assertEqual(p00["hanya_b_cold"], 8035)
        self.assertAlmostEqual(p00["persen_cold_dari_b"], 33.42, places=1)


if __name__ == "__main__":
    unittest.main()

