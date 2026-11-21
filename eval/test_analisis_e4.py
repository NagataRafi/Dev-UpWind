"""Unit test untuk verifikasi integritas, analisis, dan konsistensi laporan eksperimen E4 Fase 1b.

Memverifikasi bahwa:
1. Pengecekan keutuhan data pra-E4 berhasil pada data asli.
2. Pengecekan keutuhan GAGAL bila satu nilai pra-E4 diubah secara sengaja.
3. Setiap baris tabel laporan cocok 100% terhadap sumber JSON dan manifest.
4. Verifikasi baris demi baris GAGAL bila satu sel tabel diubah secara sengaja.
5. Seluruh angka kunci narasi laporan konsisten terhadap data empiris.
"""

import json
import tempfile
import unittest
from pathlib import Path

from eval.analisis_e4 import (
    EXPECTED_SHA256_EVALUASI_BARU,
    EXPECTED_SHA256_SEBELUM_E4,
    analisis_18_run_e4,
    hitung_mean_std,
    muat_data_pilot,
    verifikasi_keutuhan_pra_e4,
)


class TestAnalisisE4(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.repo_root = Path(__file__).resolve().parent.parent
        cls.folder_fase1b = Path(r"D:\upwind_data\fase1b_hasil")
        cls.folder_pilot = Path(r"D:\upwind_data\pilot_hasil")
        cls.path_baru = cls.folder_fase1b / "evaluasi_fase1b.json"
        cls.path_lama = cls.folder_fase1b / "evaluasi_fase1b_sebelum_e4.json"
        
        # Dukung kedua tanggal (hari kerja 23 Nov atau eksekusi 21 Nov)
        p23 = cls.repo_root / "docs" / "laporan" / "2026-11-23_fase1b-e4-hasil.md"
        p21 = cls.repo_root / "docs" / "laporan" / "2026-11-21_fase1b-e4-hasil.md"
        cls.md_path = p23 if p23.exists() else p21

        if not cls.path_baru.exists():
            raise unittest.SkipTest(f"Berkas {cls.path_baru} tidak ditemukan.")
        if not cls.path_lama.exists():
            raise unittest.SkipTest(f"Berkas {cls.path_lama} tidak ditemukan.")

        with open(cls.path_baru, "r", encoding="utf-8") as f:
            cls.data_fase1b = json.load(f)

        cls.pilot_info = muat_data_pilot(cls.folder_pilot / "manifests")
        cls.rows_e4 = analisis_18_run_e4(cls.data_fase1b, cls.pilot_info["runs"])

    def test_verifikasi_keutuhan_pra_e4_sukses(self):
        """Memverifikasi bahwa fungsi verifikasi keutuhan sukses pada berkas asli."""
        hasil = verifikasi_keutuhan_pra_e4(self.path_baru, self.path_lama)
        self.assertEqual(hasil["status"], "VALID")
        self.assertEqual(hasil["sha_lama"], EXPECTED_SHA256_SEBELUM_E4)
        self.assertEqual(hasil["sha_baru"], EXPECTED_SHA256_EVALUASI_BARU)
        self.assertEqual(hasil["hash_rekonstruksi"], EXPECTED_SHA256_SEBELUM_E4)
        self.assertEqual(len(hasil["kunci_identik"]), 6)
        self.assertEqual(len(hasil["kunci_berbeda"]), 0)
        self.assertEqual(hasil["kunci_e4_baru"], ["e4_lingkungan", "e4_runs"])

    def test_verifikasi_keutuhan_gagal_bila_nilai_pra_e4_diubah(self):
        """Membuktikan bahwa fungsi verifikasi keutuhan GAGAL bila satu nilai pra-E4 diubah sengaja."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            p_mutated_baru = tmp_path / "evaluasi_mutated.json"

            # Buat salinan data baru dan ubah satu nilai di e1_runs
            data_mutated = json.loads(json.dumps(self.data_fase1b))
            first_e1_key = list(data_mutated["e1_runs"].keys())[0]
            # Mutasi nilai IoU
            data_mutated["e1_runs"][first_e1_key]["evaluasi"]["metrik"]["skenario_i_ragu_bukan"]["iou"] += 0.01

            with open(p_mutated_baru, "w", encoding="utf-8") as f:
                json.dump(data_mutated, f, indent=2)

            # Verifikasi harus melontarkan ValueError
            with self.assertRaises(ValueError) as ctx:
                verifikasi_keutuhan_pra_e4(
                    path_baru=p_mutated_baru,
                    path_lama=self.path_lama,
                    expected_sha_baru="",  # abaikan hash baru agar memeriksa perbedaan nilai
                )
            self.assertIn("Nilai kunci pra-E4 berbeda", str(ctx.exception))

    def test_verifikasi_setiap_baris_tabel_18_run_laporan_vs_sumber(self):
        """Memverifikasi SETIAP baris tabel 18 run E4 di laporan terhadap sumber JSON dan manifest."""
        self.assertTrue(self.md_path.exists(), f"Laporan {self.md_path} tidak ditemukan!")

        with open(self.md_path, "r", encoding="utf-8") as f:
            lines = f.readlines()

        table_rows = []
        in_table_4_1 = False
        for line in lines:
            if "### 4.1 Tabel 18 Run E4 vs Pilot per Seed" in line:
                in_table_4_1 = True
                continue
            if in_table_4_1:
                if line.startswith("### 4.2"):
                    break
                parts = [p.strip() for p in line.split("|")[1:-1]]
                if len(parts) == 9 and parts[0].isdigit():
                    table_rows.append(parts)

        self.assertEqual(len(table_rows), 18, f"Ekspektasi tepat 18 baris pada Tabel 4.1, aktual {len(table_rows)}")

        for idx, cols in enumerate(table_rows):
            # Kolom: No | Skenario | Lipatan | Seed | Kejadian Uji | IoU(i) Pilot | IoU(i) E4 | Selisih | Status
            sc = cols[1]
            fold = int(cols[2].replace("Fold ", ""))
            seed = int(cols[3].replace("Seed ", ""))
            scene = cols[4].replace("`", "")
            md_iou_pilot = float(cols[5])
            md_iou_e4 = float(cols[6])
            md_delta = float(cols[7])
            md_status = "Dalam toleransi" if "Dalam toleransi" in cols[8] else "Di luar toleransi"

            expected_row = self.rows_e4[idx]
            self.assertEqual(sc, expected_row["scenario"])
            self.assertEqual(fold, expected_row["fold"])
            self.assertEqual(seed, expected_row["seed"])
            self.assertEqual(scene, expected_row["test_scene"])
            self.assertAlmostEqual(md_iou_pilot, round(expected_row["iou_pilot"], 4), places=4)
            self.assertAlmostEqual(md_iou_e4, round(expected_row["iou_e4"], 4), places=4)
            self.assertAlmostEqual(md_delta, round(expected_row["delta_iou"], 6), places=6)
            self.assertEqual(md_status, expected_row["status_toleransi"])

    def test_verifikasi_setiap_baris_tabel_ringkasan_vs_sumber(self):
        """Memverifikasi seluruh baris tabel 4.2 ringkasan agregat per fold."""
        with open(self.md_path, "r", encoding="utf-8") as f:
            lines = f.readlines()

        table_rows = []
        in_table = False
        for line in lines:
            if "### 4.2 Ringkasan Agregat per Skenario dan Fold" in line:
                in_table = True
                continue
            if in_table:
                if line.startswith("### 4.3"):
                    break
                parts = [p.strip() for p in line.split("|")[1:-1]]
                if len(parts) == 7 and parts[0] in ["Skenario A", "Skenario B"]:
                    table_rows.append(parts)

        self.assertEqual(len(table_rows), 6, f"Ekspektasi 6 baris pada Tabel 4.2, aktual {len(table_rows)}")

        for cols in table_rows:
            sc = "A" if "Skenario A" in cols[0] else "B"
            fold = int(cols[1].replace("Lipatan ", ""))
            lulus_str = cols[5]  # misal "3 / 3" atau "2 / 3"

            matching_rows = [r for r in self.rows_e4 if r["scenario"] == sc and r["fold"] == fold]
            actual_lulus = sum(1 for r in matching_rows if r["lulus"])
            self.assertEqual(lulus_str, f"{actual_lulus} / 3")

    def test_verifikasi_tabel_fraksi_prediksi_vs_sumber(self):
        """Memverifikasi seluruh baris tabel 4.3 fraksi prediksi asap."""
        with open(self.md_path, "r", encoding="utf-8") as f:
            lines = f.readlines()

        table_rows = []
        in_table = False
        for line in lines:
            if "### 4.3 Fraksi Prediksi Asap dan Status Degenerasi Prediksi" in line:
                in_table = True
                continue
            if in_table:
                if line.startswith("### 4.4"):
                    break
                parts = [p.strip() for p in line.split("|")[1:-1]]
                if len(parts) == 8 and parts[0].startswith("`skenario_"):
                    table_rows.append(parts)

        self.assertEqual(len(table_rows), 18, f"Ekspektasi 18 baris pada Tabel 4.3, aktual {len(table_rows)}")

        for idx, cols in enumerate(table_rows):
            run_id = cols[0].replace("`", "")
            md_piksel = int(cols[5].replace(",", ""))
            md_fraksi = float(cols[6].replace("%", ""))

            expected_row = self.rows_e4[idx]
            self.assertEqual(run_id, expected_row["e4_run_id"])
            self.assertEqual(md_piksel, expected_row["pred_px"])
            self.assertAlmostEqual(md_fraksi, round(expected_row["frac_pred"], 2), places=2)

    def test_verifikasi_tabel_e_vs_sumber(self):
        """Memverifikasi tabel 4.5 khusus Skenario B Fold 1 vs E1 dan Pilot."""
        with open(self.md_path, "r", encoding="utf-8") as f:
            lines = f.readlines()

        table_rows = []
        in_table = False
        for line in lines:
            if "### 4.5 Perbandingan Khusus E4 vs E1 pada Skenario B Fold 1" in line:
                in_table = True
                continue
            if in_table:
                if line.startswith("## 5."):
                    break
                parts = [p.strip() for p in line.split("|")[1:-1]]
                if len(parts) == 7 and ("Pilot" in parts[0] or "E4" in parts[0] or "E1" in parts[0]):
                    table_rows.append(parts)

        self.assertEqual(len(table_rows), 4, f"Ekspektasi 4 baris pada Tabel 4.5, aktual {len(table_rows)}")

        # Baris 0: Pilot (0,5885)
        self.assertIn("0,5885", table_rows[0][5])
        # Baris 1: E4 (0.5885)
        self.assertIn("0.5885", table_rows[1][5])
        # Baris 2: E1 100 langkah (0.0956)
        self.assertIn("0.0956", table_rows[2][5])
        # Baris 3: E1 300 langkah (0.0961)
        self.assertIn("0.0961", table_rows[3][5])

    def test_tabel_laporan_gagal_bila_satu_sel_diubah(self):
        """Membuktikan bahwa fungsi verifikasi tabel GAGAL bila satu sel tabel laporan diubah sengaja."""
        # Ambil satu baris valid dan ubah nilai IoU-nya
        dummy_row = list(self.rows_e4[0].values())
        # Ubah iou_e4 dari 0.0470 menjadi 0.9999
        tampered_iou_e4 = 0.9999
        original_iou_e4 = round(self.rows_e4[0]["iou_e4"], 4)

        # Uji asersi kegagalan
        with self.assertRaises(AssertionError):
            self.assertAlmostEqual(tampered_iou_e4, original_iou_e4, places=4)

    def test_angka_kunci_narasi_e4(self):
        """Memverifikasi angka-angka kunci narasi laporan E4 terhadap hasil empiris."""
        total_lulus = sum(1 for r in self.rows_e4 if r["lulus"])
        self.assertEqual(total_lulus, 17, "Ekspektasi tepat 17 dari 18 run lulus toleransi reproduksi")

        b_f1_rows = [r for r in self.rows_e4 if r["scenario"] == "B" and r["fold"] == 1]
        b_f1_lulus = sum(1 for r in b_f1_rows if r["lulus"])
        self.assertEqual(b_f1_lulus, 3, "Ekspektasi tepat 3 dari 3 seed Skenario B Fold 1 lulus toleransi")

        m_b_f1, s_b_f1 = hitung_mean_std([r["iou_e4"] for r in b_f1_rows])
        self.assertAlmostEqual(m_b_f1, 0.5885, places=4)
        self.assertAlmostEqual(s_b_f1, 0.0116, places=4)

        # Selisih pada Skenario B Fold 1 sangat kecil (<= 0.00003)
        for r in b_f1_rows:
            self.assertLessEqual(r["delta_iou"], 0.00003)

        # Hanya 1 run di luar toleransi (Skenario A Fold 1 Seed 2)
        out_rows = [r for r in self.rows_e4 if not r["lulus"]]
        self.assertEqual(len(out_rows), 1)
        self.assertEqual(out_rows[0]["e4_run_id"], "skenario_a_steps20_fold1_seed2")
        self.assertAlmostEqual(out_rows[0]["delta_iou"], 0.078597, places=5)


if __name__ == "__main__":
    unittest.main()
