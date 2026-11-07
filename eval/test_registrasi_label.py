# -*- coding: utf-8 -*-
"""Unit test untuk eval/registrasi_label.py."""

import unittest
import numpy as np
from eval.registrasi_label import uji_sintetis_4c, ncc_window


class TestRegistrasiLabel(unittest.TestCase):
    """Pengujian unit modul registrasi dan estimasi transformasi affine."""

    def test_ncc_window_identik(self):
        """NCC pada jendela identik harus bernilai 1,0."""
        np.random.seed(123)
        w = np.random.rand(30, 30)
        self.assertAlmostEqual(ncc_window(w, w), 1.0, places=5)

    def test_uji_sintetis_affine_4c(self):
        """Uji sintetis pemulihan parameter affine (skala 1,02, geser (5, -7)) harus lulus < 0,3 px."""
        res = uji_sintetis_4c()
        self.assertEqual(res["status"], "LULUS")
        self.assertLess(res["max_point_error"], 0.3)


if __name__ == "__main__":
    unittest.main()
