"""Uji Unit untuk Modul Analisis Hasil Fase 1b (eval/analisis_fase1b.py).

Menguji fungsi kalkulasi statistik, aggregasi, verifikasi konsistensi metrik,
dan pembuatan tabel menggunakan data sintetis kecil.
"""

import json
import math
import os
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

    def test_angka_kunci_narasi_fase1b(self):
        """Memeriksa angka-angka kunci narasi laporan Fase 1b terhadap evaluasi_fase1b.json.

        Angka yang diuji:
        1. E2a fold 0, 1, 2 IoU(i) per seed (9 nilai).
        2. E3 fold 1 dan fold 2 IoU(i) per seed (6 nilai).
        3. Fraksi prediksi positif Skenario B fold 1 mean pada 100 dan 300 langkah (2 nilai).
        Toleransi: 4 desimal (places=4).
        """
        from pipeline.config import get_data_dir

        json_path = get_data_dir() / "fase1b_hasil" / "evaluasi_fase1b.json"
        if not json_path.exists():
            raise unittest.SkipTest(
                f"Berkas data {json_path} tidak ditemukan; melewatkan tes angka kunci narasi."
            )

        with open(json_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        # 1. E2a IoU(i) per seed (9 nilai)
        expected_e2a = {
            "fold0_seed0": 0.0419,
            "fold0_seed1": 0.0525,
            "fold0_seed2": 0.0427,
            "fold1_seed0": 0.5040,
            "fold1_seed1": 0.5513,
            "fold1_seed2": 0.5291,
            "fold2_seed0": 0.2357,
            "fold2_seed1": 0.2486,
            "fold2_seed2": 0.1683,
        }
        for k, exp in expected_e2a.items():
            actual = data["e2a_domain_adapted"][k]["skenario_i_ragu_bukan"]["iou"]
            self.assertAlmostEqual(
                actual,
                exp,
                places=4,
                msg=f"E2a IoU(i) untuk {k} ({actual:.4f}) tidak cocok dengan narasi ({exp:.4f})",
            )

        # 2. E3 IoU(i) per seed untuk fold 1 dan fold 2 (6 nilai)
        expected_e3 = {
            "fold1_seed0": 0.2160,
            "fold1_seed1": 0.5331,
            "fold1_seed2": 0.2132,
            "fold2_seed0": 0.2441,
            "fold2_seed1": 0.2443,
            "fold2_seed2": 0.2441,
        }
        for k, exp in expected_e3.items():
            actual = data["e3_buffer_swap"][k]["skenario_i_ragu_bukan"]["iou"]
            self.assertAlmostEqual(
                actual,
                exp,
                places=4,
                msg=f"E3 IoU(i) untuk {k} ({actual:.4f}) tidak cocok dengan narasi ({exp:.4f})",
            )

        # 3. Fraksi prediksi positif B fold 1 mean pada 100 dan 300 langkah
        expected_b_frac_mean = {
            100: 0.0495,
            300: 0.0535,
        }
        for steps, exp_mean in expected_b_frac_mean.items():
            fracs = []
            for seed in [0, 1, 2]:
                r = data["e1_runs"][f"skenario_b_steps{steps}_fold1_seed{seed}"]
                m = r["evaluasi"]["metrik"]["skenario_i_ragu_bukan"]
                fracs.append((m["tp"] + m["fp"]) / m["total_valid"])
            actual_mean = sum(fracs) / len(fracs)
            self.assertAlmostEqual(
                actual_mean,
                exp_mean,
                places=4,
                msg=f"Fraksi prediksi B steps{steps} fold 1 mean ({actual_mean:.4f}) tidak cocok dengan narasi ({exp_mean:.4f})",
            )

    def test_verifikasi_setiap_baris_tabel_laporan_fase1b_vs_sumber(self):
        """Memverifikasi SETIAP baris tabel 36 run E1 dan tabel log loss di laporan terhadap data sumber asli.

        Sumber data:
        1. D:/upwind_data/fase1b_hasil/evaluasi_fase1b.json
        2. D:/upwind_data/fase1b_hasil/logs/log_loss_epoch_*.csv
        Target markdown:
        docs/laporan/2026-11-19_fase1b-hasil.md
        """
        import csv
        repo_root = Path(__file__).resolve().parent.parent
        md_path = repo_root / "docs" / "laporan" / "2026-11-19_fase1b-hasil.md"
        from pipeline.config import get_data_dir

        data_fase1b = get_data_dir() / "fase1b_hasil"
        json_path = data_fase1b / "evaluasi_fase1b.json"
        logs_dir = data_fase1b / "logs"

        if not json_path.exists():
            raise unittest.SkipTest(f"Berkas JSON sumber {json_path} tidak ditemukan; uji dilewati.")
        if not logs_dir.exists():
            raise unittest.SkipTest(f"Direktori log loss {logs_dir} tidak ditemukan; uji dilewati.")
        if not md_path.exists():
            self.fail(f"Berkas laporan {md_path} tidak ditemukan!")

        with open(json_path, "r", encoding="utf-8") as f:
            runs_json = json.load(f)["e1_runs"]

        with open(md_path, "r", encoding="utf-8") as f:
            lines = f.readlines()

        # 1. Verifikasi 12 baris tabel agregat E1 (2.2)
        table_agg_rows = []
        for line in lines:
            parts = [c.strip() for c in line.split("|")[1:-1]]
            if len(parts) == 9 and parts[0].startswith("Skenario "):
                table_agg_rows.append(parts)

        self.assertEqual(len(table_agg_rows), 12, f"Ekspektasi 12 baris tabel agregat E1, aktual {len(table_agg_rows)}")
        for cols in table_agg_rows:
            cfg = cols[0]
            fold_str = cols[1]
            runtuh_str = cols[8]
            if "Skenario A (300 langkah)" in cfg and "Lipatan 0" in fold_str:
                self.assertEqual(runtuh_str, "2 / 3", f"Ekspektasi 2 / 3 runtuh pada {cfg} {fold_str}, aktual {runtuh_str}")
            else:
                self.assertEqual(runtuh_str, "0 / 3", f"Ekspektasi 0 / 3 runtuh pada {cfg} {fold_str}, aktual {runtuh_str}")

        # 2. Verifikasi 36 baris tabel rincian E1 (2.3)
        table_e1_rows = []
        for line in lines:
            parts = [c.strip() for c in line.split("|")[1:-1]]
            if len(parts) == 12 and "skenario_" in parts[0]:
                table_e1_rows.append(parts)

        self.assertEqual(len(table_e1_rows), 36, f"Ekspektasi 36 baris tabel E1, aktual {len(table_e1_rows)}")

        for cols in table_e1_rows:
            run_id = cols[0].replace("`", "")
            md_iou_i = float(cols[5])
            md_dice_i = float(cols[6])
            md_iou_ii = float(cols[7])
            md_dice_ii = float(cols[8])
            md_piksel = int(cols[9].replace(",", "").replace(".", ""))
            md_fraksi = float(cols[10].replace("%", ""))
            md_status = cols[11]

            self.assertIn(run_id, runs_json, f"Run ID {run_id} tidak ada di JSON!")
            jr = runs_json[run_id]
            m_i = jr["evaluasi"]["metrik"]["skenario_i_ragu_bukan"]
            m_ii = jr["evaluasi"]["metrik"]["skenario_ii_ragu_diabaikan"]

            j_iou_i = round(m_i["iou"], 4)
            j_dice_i = round(m_i["dice"], 4)
            j_iou_ii = round(m_ii["iou"], 4)
            j_dice_ii = round(m_ii["dice"], 4)
            j_piksel = m_i["tp"] + m_i["fp"]
            j_fraksi = round(j_piksel / m_i["total_valid"] * 100.0, 2)

            self.assertAlmostEqual(md_iou_i, j_iou_i, places=4, msg=f"IoU(i) mismatch pada {run_id}")
            self.assertAlmostEqual(md_dice_i, j_dice_i, places=4, msg=f"Dice(i) mismatch pada {run_id}")
            self.assertAlmostEqual(md_iou_ii, j_iou_ii, places=4, msg=f"IoU(ii) mismatch pada {run_id}")
            self.assertAlmostEqual(md_dice_ii, j_dice_ii, places=4, msg=f"Dice(ii) mismatch pada {run_id}")
            self.assertEqual(md_piksel, j_piksel, msg=f"Piksel prediksi mismatch pada {run_id}")
            self.assertAlmostEqual(md_fraksi, j_fraksi, places=2, msg=f"Fraksi prediksi mismatch pada {run_id}")

            # Verifikasi konsistensi status degenerasi
            if j_fraksi > 99.0:
                self.assertEqual(md_status, "Mendekati Semua 1", msg=f"Status mismatch pada {run_id}")
            elif j_fraksi < 0.5:
                self.assertEqual(md_status, "Kolaps Mendekati Nol", msg=f"Status mismatch pada {run_id}")
            elif j_fraksi > 60.0:
                self.assertEqual(md_status, "Prediksi Positif Berlebih", msg=f"Status mismatch pada {run_id}")
            else:
                self.assertEqual(md_status, "Normal", msg=f"Status mismatch pada {run_id}")

        # 2. Verifikasi 36 baris tabel lampiran log loss
        table_loss_rows = []
        for line in lines:
            parts = [c.strip() for c in line.split("|")[1:-1]]
            if len(parts) == 5 and "skenario_" in parts[0]:
                table_loss_rows.append(parts)

        self.assertEqual(len(table_loss_rows), 36, f"Ekspektasi 36 baris tabel loss, aktual {len(table_loss_rows)}")

        for parts in table_loss_rows:
            run_id = parts[0].replace("`", "")
            md_loss_awal = float(parts[1])
            md_loss_akhir = float(parts[2])
            md_loss_avg10 = float(parts[3])
            md_arah = parts[4]

            csv_path = logs_dir / f"log_loss_epoch_{run_id}.csv"
            self.assertTrue(csv_path.exists(), f"CSV log {csv_path} tidak ditemukan!")

            with open(csv_path, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                losses = [float(r["train_loss"]) for r in reader]

            csv_loss_awal = round(losses[0], 4)
            csv_loss_akhir = round(losses[-1], 4)
            csv_loss_avg10 = round(sum(losses[-10:]) / 10.0, 4)
            csv_arah = "Turun" if csv_loss_akhir < csv_loss_awal else "Naik"

            self.assertAlmostEqual(md_loss_awal, csv_loss_awal, places=4, msg=f"Loss awal mismatch pada {run_id}")
            self.assertAlmostEqual(md_loss_akhir, csv_loss_akhir, places=4, msg=f"Loss akhir mismatch pada {run_id}")
            self.assertAlmostEqual(md_loss_avg10, csv_loss_avg10, places=4, msg=f"Loss avg10 mismatch pada {run_id}")
            self.assertEqual(md_arah, csv_arah, msg=f"Arah tren mismatch pada {run_id}")


if __name__ == "__main__":
    unittest.main()
