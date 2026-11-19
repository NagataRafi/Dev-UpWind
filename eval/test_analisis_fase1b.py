"""Uji Unit untuk Modul Analisis Hasil Fase 1b (eval/analisis_fase1b.py).

Menguji fungsi kalkulasi statistik, aggregasi, verifikasi konsistensi metrik,
dan pembuatan tabel menggunakan data sintetis kecil.
"""

import math
import sys
import unittest
from pathlib import Path

# Pastikan root direktori proyek masuk sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from eval.analisis_fase1b import (
    hitung_mean_std,
    verifikasi_konsistensi_iou,
    buat_tabel_e0,
    buat_tabel_e1_agregat,
    buat_tabel_e1_detail,
    buat_tabel_pembanding_pilot_fase1b,
    buat_tabel_e2,
    buat_tabel_e3,
    buat_tabel_durasi,
)


class TestAnalisisFase1b(unittest.TestCase):
    """Pengujian unit analisis Fase 1b berbasis data sintetis."""

    def test_hitung_mean_std(self):
        # Empty
        m, s = hitung_mean_std([])
        self.assertEqual(m, 0.0)
        self.assertEqual(s, 0.0)

        # Single item
        m, s = hitung_mean_std([5.0])
        self.assertEqual(m, 5.0)
        self.assertEqual(s, 0.0)

        # 3 items with ddof=1
        vals = [2.0, 4.0, 6.0]
        m, s = hitung_mean_std(vals, ddof=1)
        self.assertAlmostEqual(m, 4.0)
        self.assertAlmostEqual(s, 2.0)

        # 3 items with ddof=0
        m, s_p = hitung_mean_std(vals, ddof=0)
        self.assertAlmostEqual(m, 4.0)
        self.assertAlmostEqual(s_p, math.sqrt(8.0 / 3.0))

    def test_verifikasi_konsistensi_iou(self):
        # Valid data: IoU(ii) >= IoU(i)
        data_valid = {
            "run_1": {
                "evaluasi": {
                    "metrik": {
                        "skenario_i_ragu_bukan": {"iou": 0.10},
                        "skenario_ii_ragu_diabaikan": {"iou": 0.12},
                    }
                }
            },
            "run_2": {
                "evaluasi": {
                    "metrik": {
                        "skenario_i_ragu_bukan": {"iou": 0.50},
                        "skenario_ii_ragu_diabaikan": {"iou": 0.50},
                    }
                }
            },
        }
        pelanggaran = verifikasi_konsistensi_iou(data_valid)
        self.assertEqual(len(pelanggaran), 0)

        # Invalid data: IoU(ii) < IoU(i)
        data_invalid = {
            "run_bad": {
                "evaluasi": {
                    "metrik": {
                        "skenario_i_ragu_bukan": {"iou": 0.40},
                        "skenario_ii_ragu_diabaikan": {"iou": 0.35},
                    }
                }
            }
        }
        pelanggaran = verifikasi_konsistensi_iou(data_invalid)
        self.assertEqual(len(pelanggaran), 1)
        self.assertIn("run_bad", pelanggaran[0])

    def test_buat_tabel_e0(self):
        sintetis_e0 = {
            "seed_0": {
                "loss": 0.65,
                "iou": 0.34,
                "dice": 0.50,
                "presisi": 0.43,
                "recall": 0.61,
                "tp": 100,
                "fp": 200,
                "fn": 50,
                "tn": 650,
            },
            "seed_1": {
                "loss": 0.66,
                "iou": 0.15,
                "dice": 0.26,
                "presisi": 0.56,
                "recall": 0.17,
                "tp": 50,
                "fp": 50,
                "fn": 200,
                "tn": 700,
            },
            "seed_2": {
                "loss": 0.60,
                "iou": 0.33,
                "dice": 0.49,
                "presisi": 0.51,
                "recall": 0.47,
                "tp": 120,
                "fp": 100,
                "fn": 80,
                "tn": 700,
            },
        }
        tbl = buat_tabel_e0(sintetis_e0)
        self.assertIn("seed_0", tbl)
        self.assertIn("seed_1", tbl)
        self.assertIn("seed_2", tbl)
        self.assertIn("Prediktor Konstan (Semua 1)", tbl)
        self.assertIn("0,2341", tbl)

    def test_buat_tabel_e1_agregat_dan_detail(self):
        sintetis_runs = {}
        for s in range(3):
            r_id = f"skenario_a_steps100_fold0_seed{s}"
            sintetis_runs[r_id] = {
                "scenario": "A",
                "target_steps": 100,
                "fold_idx": 0,
                "seed": s,
                "evaluasi": {
                    "metrik": {
                        "skenario_i_ragu_bukan": {
                            "iou": 0.10 + 0.01 * s,
                            "dice": 0.18 + 0.01 * s,
                            "tp": 100,
                            "fp": 900,
                            "total_valid": 10000,
                        },
                        "skenario_ii_ragu_diabaikan": {
                            "iou": 0.12 + 0.01 * s,
                            "dice": 0.20 + 0.01 * s,
                        },
                    }
                },
            }

        tbl_agg = buat_tabel_e1_agregat(sintetis_runs)
        self.assertIn("Skenario A (100 langkah)", tbl_agg)
        self.assertIn("Lipatan 0", tbl_agg)
        self.assertIn("0.1100 ± 0.0100", tbl_agg)

        tbl_det = buat_tabel_e1_detail(sintetis_runs)
        self.assertIn("skenario_a_steps100_fold0_seed0", tbl_det)
        self.assertIn("skenario_a_steps100_fold0_seed1", tbl_det)

    def test_buat_tabel_e2(self):
        e2a_dict = {}
        e2b_dict = {}
        for f in range(3):
            for s in range(3):
                k = f"fold{f}_seed{s}"
                e2a_dict[k] = {
                    "skenario_i_ragu_bukan": {
                        "iou": 0.05,
                        "tp": 10,
                        "fp": 90,
                        "total_valid": 1000,
                    }
                }
                e2b_dict[k] = {
                    "skenario_i_ragu_bukan": {
                        "iou": 0.06,
                        "tp": 15,
                        "fp": 85,
                        "total_valid": 1000,
                    }
                }
        tbl = buat_tabel_e2(e2a_dict, e2b_dict)
        self.assertIn("Lipatan 0", tbl)
        self.assertIn("Transduktif", tbl)
        self.assertIn("E2b Transduktif*", tbl)

    def test_buat_tabel_e3(self):
        e3_dict = {}
        for f in range(3):
            for s in range(3):
                k = f"fold{f}_seed{s}"
                e3_dict[k] = {
                    "skenario_i_ragu_bukan": {
                        "iou": 0.02,
                        "tp": 20,
                        "fp": 980,
                        "total_valid": 1000,
                    },
                    "skenario_ii_ragu_diabaikan": {
                        "iou": 0.025,
                    },
                }
        tbl = buat_tabel_e3(e3_dict)
        self.assertIn("Lipatan 0", tbl)
        self.assertIn("E3 Buffer Swap", tbl)

    def test_buat_tabel_durasi(self):
        sintetis_runs = {
            "run_0": {
                "scenario": "A",
                "target_steps": 100,
                "fold_idx": 0,
                "durasi_detik": 250.0,
                "durasi_loop_pelatihan_detik": 248.0,
                "detik_per_langkah_pelatihan": 2.48,
            },
            "run_1": {
                "scenario": "A",
                "target_steps": 100,
                "fold_idx": 0,
                "durasi_detik": 260.0,
                "durasi_loop_pelatihan_detik": 258.0,
                "detik_per_langkah_pelatihan": 2.58,
            },
        }
        tbl = buat_tabel_durasi(sintetis_runs)
        self.assertIn("Skenario A (100 lk)", tbl)
        self.assertIn("Lipatan 0", tbl)
        self.assertIn("2.5300 ± 0.0707", tbl)


if __name__ == "__main__":
    unittest.main()
