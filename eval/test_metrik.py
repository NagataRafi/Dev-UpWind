# -*- coding: utf-8 -*-
"""
Uji Unit untuk Modul Metrik Evaluasi Segmentasi Asap (Upwind - Fase P3).
PERINGATAN INTEGRITAS: Seluruh data uji di bawah adalah DATA SINTETIS untuk
memverifikasi kebenaran matematika fungsi metrik, BUKAN hasil inferensi model riil.
"""

import unittest
import math
from eval.metrik import (
    hitung_metrik_biner,
    rakit_mosaik_adegan,
    rekap_metrik_per_seed,
    rekap_metrik_per_kejadian,
)


class TestMetrikSegmentasiSintetis(unittest.TestCase):

    def test_hari_berasap_sintetis(self):
        """Uji perhitungan metrik pada data sintetis hari berasap."""
        # Matriks sintetis 4x4 (16 piksel)
        # Ground-truth sintetis: 5 piksel asap
        # Prediksi sintetis: 5 piksel asap (4 TP, 1 FP, 1 FN, 10 TN)
        y_true_sintetis = [
            [1, 1, 0, 0],
            [1, 1, 1, 0],
            [0, 0, 0, 0],
            [0, 0, 0, 0],
        ]
        y_pred_sintetis = [
            [0.9, 0.8, 0.1, 0.0],
            [0.8, 0.7, 0.2, 0.0],  # (1, 2) adalah FN (true=1, pred=0.2)
            [0.6, 0.0, 0.0, 0.0],  # (2, 0) adalah FP (true=0, pred=0.6)
            [0.0, 0.0, 0.0, 0.0],
        ]

        hasil = hitung_metrik_biner(y_pred_sintetis, y_true_sintetis, threshold=0.5)

        self.assertFalse(hasil["is_hari_tanpa_asap"])
        self.assertIsNone(hasil["alasan"])
        self.assertEqual(hasil["tp"], 4)
        self.assertEqual(hasil["fp"], 1)
        self.assertEqual(hasil["fn"], 1)
        self.assertEqual(hasil["tn"], 10)
        self.assertEqual(hasil["total_piksel_valid"], 16)

        # IoU = 4 / (4 + 1 + 1) = 4/6 = 0.666667
        self.assertAlmostEqual(hasil["iou"], 4.0 / 6.0, places=5)
        # F1 = (2 * 4) / (8 + 1 + 1) = 8/10 = 0.8
        self.assertAlmostEqual(hasil["f1"], 0.8, places=5)
        # Presisi = 4 / (4 + 1) = 0.8
        self.assertAlmostEqual(hasil["presisi"], 0.8, places=5)
        # Recall = 4 / (4 + 1) = 0.8
        self.assertAlmostEqual(hasil["recall"], 0.8, places=5)
        # Galat luas relatif = (5 - 5) / 5 = 0.0
        self.assertAlmostEqual(hasil["galat_luas_relatif"], 0.0, places=5)
        # Laju positif palsu = 1 / 16 = 0.0625
        self.assertAlmostEqual(hasil["laju_luas_positif_palsu"], 1.0 / 16.0, places=5)

    def test_hari_tanpa_asap_sintetis(self):
        """Uji perlakuan khusus hari tanpa asap sintetis (IoU & F1 harus None dengan alasan)."""
        # Matriks sintetis 4x4 tanpa asap (semua ground-truth 0)
        y_true_sintetis_bersih = [
            [0, 0, 0, 0],
            [0, 0, 0, 0],
            [0, 0, 0, 0],
            [0, 0, 0, 0],
        ]
        # Prediksi menghasilkan 2 piksel positif palsu
        y_pred_sintetis_alarm_palsu = [
            [0.7, 0.0, 0.0, 0.0],
            [0.0, 0.6, 0.0, 0.0],
            [0.0, 0.0, 0.0, 0.0],
            [0.0, 0.0, 0.0, 0.0],
        ]

        hasil = hitung_metrik_biner(y_pred_sintetis_alarm_palsu, y_true_sintetis_bersih, threshold=0.5)

        self.assertTrue(hasil["is_hari_tanpa_asap"])
        self.assertIsNone(hasil["iou"], "IoU wajib None pada hari tanpa asap, bukan 0 atau NaN")
        self.assertIsNone(hasil["f1"], "F1 wajib None pada hari tanpa asap, bukan 0 atau NaN")
        self.assertIsNone(hasil["recall"], "Recall wajib None pada hari tanpa asap")
        self.assertIsNone(hasil["galat_luas_relatif"], "Galat luas relatif wajib None jika luas true = 0")
        self.assertIsNotNone(hasil["alasan"])
        self.assertIn("Hari tanpa asap", hasil["alasan"])

        # Laju positif palsu tetap wajib terhitung: 2 FP / 16 piksel valid = 0.125
        self.assertAlmostEqual(hasil["laju_luas_positif_palsu"], 2.0 / 16.0, places=5)
        self.assertEqual(hasil["fp"], 2)
        self.assertEqual(hasil["tn"], 14)
        self.assertEqual(hasil["tp"], 0)
        self.assertEqual(hasil["fn"], 0)

    def test_topeng_ragu_sintetis(self):
        """Uji eksklusi piksel oleh topeng 'ragu' sintetis."""
        y_true_sintetis = [
            [1, 0],
            [0, 0],
        ]
        # Prediksi memiliki 1 FP di (0, 1)
        y_pred_sintetis = [
            [0.9, 0.8],
            [0.1, 0.0],
        ]
        # Bila (0, 1) ditandai ragu:
        ragu_mask_sintetis = [
            [0, 1],
            [0, 0],
        ]

        hasil_tanpa_ragu = hitung_metrik_biner(y_pred_sintetis, y_true_sintetis, threshold=0.5)
        hasil_dengan_ragu = hitung_metrik_biner(y_pred_sintetis, y_true_sintetis, threshold=0.5, ragu_mask=ragu_mask_sintetis)

        # Tanpa ragu: TP=1, FP=1 -> IoU = 1/2 = 0.5
        self.assertEqual(hasil_tanpa_ragu["fp"], 1)
        self.assertAlmostEqual(hasil_tanpa_ragu["iou"], 0.5, places=5)

        # Dengan ragu: FP di (0, 1) dieksklusi -> TP=1, FP=0 -> IoU = 1/1 = 1.0
        self.assertEqual(hasil_dengan_ragu["fp"], 0)
        self.assertEqual(hasil_dengan_ragu["tp"], 1)
        self.assertEqual(hasil_dengan_ragu["total_piksel_valid"], 3)
        self.assertAlmostEqual(hasil_dengan_ragu["iou"], 1.0, places=5)

    def test_perakitan_mosaik_tumpang_tindih_sintetis(self):
        """Uji perakitan potongan (patch) tumpang tindih ke mosaik adegan penuh."""
        # Adegan ukuran 4x4
        # Patch 1 ukuran 3x3 di offset (0, 0) dengan nilai konstan 0.8
        # Patch 2 ukuran 3x3 di offset (1, 1) dengan nilai konstan 0.4
        patch1_sintetis = {
            "pred_prob": [
                [0.8, 0.8, 0.8],
                [0.8, 0.8, 0.8],
                [0.8, 0.8, 0.8],
            ],
            "row_offset": 0,
            "col_offset": 0,
        }
        patch2_sintetis = {
            "pred_prob": [
                [0.4, 0.4, 0.4],
                [0.4, 0.4, 0.4],
                [0.4, 0.4, 0.4],
            ],
            "row_offset": 1,
            "col_offset": 1,
        }

        mosaik = rakit_mosaik_adegan([patch1_sintetis, patch2_sintetis], scene_shape=(4, 4))
        prob_arr = mosaik["mosaik_prob"]
        count_arr = mosaik["count_map"]

        # Titik (0, 0): hanya tertutup patch 1 -> count=1, prob=0.8
        self.assertEqual(count_arr[0][0], 1)
        self.assertAlmostEqual(prob_arr[0][0], 0.8, places=5)

        # Titik (3, 3): hanya tertutup patch 2 -> count=1, prob=0.4
        self.assertEqual(count_arr[3][3], 1)
        self.assertAlmostEqual(prob_arr[3][3], 0.4, places=5)

        # Titik (1, 1) s.d. (2, 2): daerah tumpang tindih -> count=2, prob rata-rata = (0.8 + 0.4)/2 = 0.6
        for r in (1, 2):
            for c in (1, 2):
                self.assertEqual(count_arr[r][c], 2, f"Piksel ({r}, {c}) harus terhitung oleh 2 patch")
                self.assertAlmostEqual(prob_arr[r][c], 0.6, places=5, msg=f"Piksel ({r}, {c}) harus rata-rata 0.6")

    def test_rekap_multi_seed_sintetis(self):
        """Uji pelaporan statistik rerata dan deviasi standar multi-seed secara jujur."""
        hasil_seed_sintetis = {
            42: {"iou": 0.60, "f1": 0.75, "laju_luas_positif_palsu": 0.02},
            43: {"iou": 0.64, "f1": 0.77, "laju_luas_positif_palsu": 0.03},
            44: {"iou": 0.62, "f1": 0.76, "laju_luas_positif_palsu": 0.01},
        }

        rekap = rekap_metrik_per_seed(hasil_seed_sintetis)
        self.assertEqual(rekap["jumlah_seed"], 3)

        stat_iou = rekap["ringkasan_statistik"]["iou"]
        self.assertAlmostEqual(stat_iou["mean"], 0.62, places=4)
        self.assertAlmostEqual(stat_iou["std"], 0.02, places=4)

    def test_rekap_per_kejadian_sintetis(self):
        """Uji pelaporan metrik per kejadian sintetis memisahkan hari asap dan tanpa asap."""
        kejadian_sintetis = {
            "kasus_asap_1": {
                "is_hari_tanpa_asap": False,
                "iou": 0.70,
                "f1": 0.82,
                "laju_luas_positif_palsu": 0.01,
            },
            "kasus_asap_2": {
                "is_hari_tanpa_asap": False,
                "iou": 0.74,
                "f1": 0.84,
                "laju_luas_positif_palsu": 0.02,
            },
            "kasus_bersih_1": {
                "is_hari_tanpa_asap": True,
                "iou": None,
                "f1": None,
                "laju_luas_positif_palsu": 0.005,
            },
        }

        rekap = rekap_metrik_per_kejadian(kejadian_sintetis)
        self.assertEqual(rekap["jumlah_kejadian_berasap"], 2)
        self.assertEqual(rekap["jumlah_kejadian_tanpa_asap"], 1)

        stat_asap = rekap["statistik_kejadian_berasap"]
        self.assertAlmostEqual(stat_asap["iou"]["mean"], 0.72, places=4)
        self.assertAlmostEqual(stat_asap["f1"]["mean"], 0.83, places=4)

        stat_bersih = rekap["statistik_kejadian_tanpa_asap"]
        self.assertAlmostEqual(stat_bersih["laju_luas_positif_palsu"]["mean"], 0.005, places=5)


if __name__ == "__main__":
    unittest.main()
