# -*- coding: utf-8 -*-
"""Unit test untuk eval/uji_registrasi_png_patch.py."""

import os
import sys
from pathlib import Path
import unittest
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from eval.uji_registrasi_png_patch import (
    hitung_korelasi_geseran,
    cuplik_m2_nearest,
    uji_sintetis,
)


class TestUjiRegistrasiPngPatch(unittest.TestCase):
    """Pengujian verifikasi algoritma registrasi citra vs patch."""

    def test_uji_sintetis_mandiri(self):
        """Uji sintetis bawaan modul harus lulus tanpa galat."""
        self.assertTrue(uji_sintetis())

    def test_pemulihan_geseran_sintetis(self):
        """Adegan sintetis yang digeser 3 px ke kanan dan 2 px ke bawah harus pulih tepat."""
        np.random.seed(123)
        base = np.random.rand(460, 640).astype(np.float64)

        shifted = np.zeros_like(base)
        shifted[2:, 3:] = base[:-2, :-3]

        hasil = hitung_korelasi_geseran(base, shifted, rentang=8)
        self.assertEqual(hasil["best_shift"], (3, 2))
        self.assertAlmostEqual(hasil["best_corr"], 1.0, places=5)

    def test_m1_data_identik(self):
        """M1 pada data identik harus berkorelasi 1,0 pada (0, 0)."""
        np.random.seed(456)
        base = np.random.rand(460, 640).astype(np.float64)

        hasil = hitung_korelasi_geseran(base, base, rentang=8)
        self.assertEqual(hasil["best_shift"], (0, 0))
        self.assertAlmostEqual(hasil["corr_00"], 1.0, places=5)
        self.assertAlmostEqual(hasil["best_corr"], 1.0, places=5)

    def test_m2_data_identik(self):
        """M2 pada data identik dengan koordinat sinkron harus berkorelasi 1,0."""
        np.random.seed(789)
        base = np.random.rand(460, 640).astype(np.float64)
        pgw = [0.01, 0.0, 0.0, -0.01, 109.805, -0.205]

        r_coords = np.arange(460)[:, None]
        c_coords = np.arange(640)[None, :]
        lon_grid = 109.805 + c_coords * 0.01
        lat_grid = -0.205 - r_coords * 0.01

        cuplikan = cuplik_m2_nearest(base, lon_grid, lat_grid, pgw)
        corr = float(np.corrcoef(base.flatten(), cuplikan.flatten())[0, 1])
        self.assertAlmostEqual(corr, 1.0, places=5)


if __name__ == "__main__":
    unittest.main()
