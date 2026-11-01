# -*- coding: utf-8 -*-
"""Uji penyaring piksel sentinel 65534/65535 pada pembuat dataset P3a."""
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                "pipeline"))
from pembuat_dataset import saring_sentinel  # noqa: E402


class UjiSaringSentinel(unittest.TestCase):
    def test_sentinel_jadi_nan(self):
        info = {"count_out": 65534, "count_err": 65535}
        counts = np.array([[0, 100, 65534], [65535, 255, 65533]], dtype=np.uint16)
        c, n = saring_sentinel(info, counts)
        self.assertEqual(n, 2)
        self.assertTrue(np.isnan(c[0, 2]))
        self.assertTrue(np.isnan(c[1, 0]))
        self.assertFalse(np.isnan(c[1, 2]))  # 65533 masih valid
        self.assertEqual(c[0, 1], 100.0)
        self.assertEqual(c.dtype, np.float32)

    def test_tanpa_header_sentinel_murni_float(self):
        counts = np.array([[1, 65535]], dtype=np.uint16)
        c, n = saring_sentinel({}, counts)
        self.assertEqual(n, 0)
        self.assertEqual(c[0, 1], 65535.0)

    def test_header_kosong_tak_dipakai(self):
        counts = np.array([[65534, 0]], dtype=np.uint16)
        c, n = saring_sentinel({"count_out": None, "count_err": 0}, counts)
        self.assertEqual(n, 0)

    def test_batas_minimum_header(self):
        # bila satu nilai sentinel hilang, pakai nilai yang tersedia
        c, n = saring_sentinel({"count_out": 65534, "count_err": None},
                               np.array([[65534, 10]], dtype=np.uint16))
        self.assertEqual(n, 1)
        self.assertTrue(np.isnan(c[0, 0]))

    def test_nan_rambat_resize_pil(self):
        # kebijakan NaN diteruskan resampling Pillow (terdokumentasi di
        # pembuat_dataset): BOX lokal, BILINEAR merambat +-1 piksel
        from PIL import Image
        a = np.full((8, 8), 2.0, dtype=np.float32)
        a[3, 3] = np.nan
        self.assertTrue(np.isnan(np.asarray(
            Image.fromarray(a).resize((8, 8), Image.Resampling.BOX))[3, 3]))


if __name__ == "__main__":
    unittest.main()
