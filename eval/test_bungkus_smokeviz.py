# -*- coding: utf-8 -*-
"""
Uji Unit Pengemasan SmokeViz (eval/test_bungkus_smokeviz.py).
HANYA menggunakan data larik sintetis berlabel 'sintetis'.
"""

import unittest
import numpy as np
import os
import sys

# Tambahkan pipeline ke sys.path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "pipeline"))
from bungkus_smokeviz import (
    parse_filename_meta,
    quantize_channel_rational,
    pack_truth_bitmask,
    unpack_truth_bitmask,
    reconstruct_data_float
)

class TestBungkusSmokeVizSintetis(unittest.TestCase):
    
    def test_parse_filename_meta_sintetis(self):
        """Uji parsing nama berkas sintetis dan validasi tanggal Julian Day."""
        # Sampel sintetis 1: G18 Julian day 214 tahun 2023 (2 Agustus 2023)
        path_sintetis_1 = "2023/Heavy/G18_s20232141300222_e20232141309530_1.tif"
        meta1 = parse_filename_meta(path_sintetis_1)
        self.assertEqual(meta1["satellite"], "G18")
        self.assertEqual(meta1["year"], 2023)
        self.assertEqual(meta1["julian_day"], 214)
        self.assertEqual(meta1["density"], "Heavy")
        self.assertEqual(meta1["tile_id"], 1)
        self.assertEqual(meta1["start_time_utc"], "2023-08-02T13:00:22.200000+00:00")
        self.assertEqual(meta1["end_time_utc"], "2023-08-02T13:09:53+00:00")
        self.assertEqual(meta1["scan_id"], "G18_s2023214130022")
        
        # Sampel sintetis 2: G16 Julian day 001 tahun 2023 (1 Januari 2023)
        path_sintetis_2 = "2023/Light/G16_s20230010000000_e20230010010000_42.tif"
        meta2 = parse_filename_meta(path_sintetis_2)
        self.assertEqual(meta2["satellite"], "G16")
        self.assertEqual(meta2["start_time_utc"], "2023-01-01T00:00:00+00:00")
        self.assertEqual(meta2["tile_id"], 42)

    def test_quantize_channel_rational_sintetis_d255(self):
        """Uji kuantisasi larik sintetis dengan penyebut d=255 murni."""
        rng = np.random.RandomState(42)
        # Larik sintetis nilai integer 0..255 dibagi 255
        raw_k = rng.randint(0, 256, size=(64, 64), dtype=np.uint8)
        # Pastikan ada nilai dengan gcd = 1
        raw_k[0, 0] = 1
        raw_k[0, 1] = 255
        arr_sintetis = raw_k.astype(np.float64) / 255.0
        
        k, d, flag = quantize_channel_rational(arr_sintetis)
        self.assertEqual(flag, 0, "Larik sintetis d=255 harus lossless (flag=0)")
        self.assertEqual(d, 255, "Penyebut harus terdeteksi d=255")
        np.testing.assert_array_equal(k, raw_k)
        
        # Uji rekonstruksi
        rec = reconstruct_data_float(k, np.full_like(k, d, dtype=np.uint16))
        max_err = np.max(np.abs(rec - arr_sintetis))
        self.assertLessEqual(max_err, 1e-12, "Galat rekonstruksi sintetis harus <= 1e-12")

    def test_quantize_channel_rational_sintetis_d_arbitrer(self):
        """Uji kuantisasi larik sintetis dengan penyebut dinamis d=180."""
        d_asli = 180
        raw_k = np.array([[0, 15, 30], [45, 120, 180], [7, 50, 179]], dtype=np.uint8)
        arr_sintetis = raw_k.astype(np.float64) / float(d_asli)
        
        k, d, flag = quantize_channel_rational(arr_sintetis)
        self.assertEqual(flag, 0, "Larik sintetis d=180 harus lossless (flag=0)")
        self.assertEqual(d, d_asli, f"Penyebut harus terdeteksi {d_asli}")
        np.testing.assert_array_equal(k, raw_k)
        
        rec = reconstruct_data_float(k, np.full_like(k, d, dtype=np.uint16))
        max_err = np.max(np.abs(rec - arr_sintetis))
        self.assertLessEqual(max_err, 1e-12)

    def test_quantize_channel_rational_sintetis_nol(self):
        """Uji kanal sintetis semua-nol ditandai berflag."""
        arr_sintetis_nol = np.zeros((32, 32), dtype=np.float64)
        k, d, flag = quantize_channel_rational(arr_sintetis_nol)
        self.assertEqual(flag, 1, "Kanal semua-nol sintetis harus berflag=1")
        self.assertEqual(d, 255)
        self.assertTrue(np.all(k == 0))

    def test_quantize_channel_rational_sintetis_konstan(self):
        """Uji kanal sintetis konstan ditandai berflag."""
        arr_sintetis_konstan = np.full((32, 32), 0.5, dtype=np.float64)
        k, d, flag = quantize_channel_rational(arr_sintetis_konstan)
        self.assertEqual(flag, 1, "Kanal konstan sintetis harus berflag=1")
        self.assertEqual(d, 255)

    def test_quantize_channel_rational_sintetis_gcd(self):
        """Uji kanal sintetis dengan gcd > 1 ditandai berflag ambigu."""
        # Misal k bernilai {10, 20, 30} dengan d = 100 -> gcd(k) = 10
        # Nilai floatnya adalah {0.1, 0.2, 0.3}. Penyebut terkecil d=10 menghasilkan k={1,2,3} gcd=1
        # Tetapi jika kita buat himpunan di mana d terkecil yang valid memiliki k dengan gcd > 1:
        # Contoh: float values 2/7, 4/7, 6/7. Penyebut terkecil d=7, k={2,4,6}. gcd(2,4,6) = 2 > 1.
        arr_sintetis_gcd = np.array([[2.0/7.0, 4.0/7.0], [6.0/7.0, 2.0/7.0]], dtype=np.float64)
        k, d, flag = quantize_channel_rational(arr_sintetis_gcd)
        self.assertEqual(flag, 1, "Kanal sintetis dengan gcd(k) > 1 harus berflag=1 (ambigu)")

    def test_quantize_channel_rational_sintetis_irasional(self):
        """Uji kanal sintetis kontinu irasional (gagal rasional d<=255)."""
        # Nilai acak kontinu murni antara 0 dan 1 dengan 500 nilai unik
        rng = np.random.RandomState(99)
        arr_sintetis_acak = rng.uniform(0.01, 0.99, size=(64, 64)).astype(np.float64)
        k, d, flag = quantize_channel_rational(arr_sintetis_acak)
        self.assertEqual(flag, 1, "Larik sintetis acak irasional harus berflag=1")
        self.assertEqual(d, 255)

    def test_pack_unpack_truth_bitmask_sintetis(self):
        """Uji bitmasking truth sintetis dan verifikasi subset kumulatif."""
        shape = (32, 32)
        # Skenario 1: Subset kumulatif valid (ch0 <= ch1 <= ch2)
        ch0_sintetis = np.zeros(shape, dtype=np.int32)
        ch1_sintetis = np.zeros(shape, dtype=np.int32)
        ch2_sintetis = np.zeros(shape, dtype=np.int32)
        
        ch2_sintetis[5:25, 5:25] = 1   # Light+
        ch1_sintetis[10:20, 10:20] = 1 # Medium+
        ch0_sintetis[12:15, 12:15] = 1 # Heavy
        
        truth_sintetis_valid = np.stack([ch0_sintetis, ch1_sintetis, ch2_sintetis], axis=-1)
        bitmask, is_valid = pack_truth_bitmask(truth_sintetis_valid)
        self.assertTrue(is_valid, "Subset kumulatif sintetis harus valid")
        
        # Unpack dan bandingkan
        unpacked = unpack_truth_bitmask(bitmask)
        np.testing.assert_array_equal(unpacked, truth_sintetis_valid, "Truth sintetis unpack harus identik 100%")
        
        # Skenario 2: Pelanggaran subset kumulatif (ch0 = 1 tetapi ch1 = 0)
        ch0_sintetis[0, 0] = 1
        truth_sintetis_invalid = np.stack([ch0_sintetis, ch1_sintetis, ch2_sintetis], axis=-1)
        _, is_valid_inv = pack_truth_bitmask(truth_sintetis_invalid)
        self.assertFalse(is_valid_inv, "Pelanggaran subset kumulatif sintetis harus terdeteksi False")

if __name__ == "__main__":
    unittest.main()
