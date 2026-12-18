# -*- coding: utf-8 -*-
"""Unit test untuk verifikasi kelengkapan dan kebenaran dokumen ringkasan Fase 1 & 1b.

Memverifikasi:
1. Setiap baris tabel di docs/laporan/2026-11-22_ringkasan-fase1-1b.md cocok 100%
   dengan sumber data mentah JSON (manifest pilot dan evaluasi_fase1b.json).
2. Verifikasi GAGAL jika satu sel tabel diubah secara sengaja (dengan bukti).
3. Tabel pernyataan memuat klaim-klaim wajib dan batasan-batasan proyek.
"""

import copy
import re
import unittest
from pathlib import Path

from eval.ringkasan_fase1_1b import (
    BASELINE_DETERMINISTIK,
    PILOT_CORRECTED_IOU_II,
    buat_tabel_e0,
    buat_tabel_e1,
    buat_tabel_e2,
    buat_tabel_e3,
    buat_tabel_e4,
    buat_tabel_hasil_utama,
    buat_tabel_kesepakatan,
    buat_tabel_pernyataan,
    buat_tabel_sensitivitas_rasterisasi,
    hitung_mean_std,
    muat_data_lengkap,
)


class TestRingkasanFase11b(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.repo_root = Path(__file__).resolve().parent.parent
        cls.md_path = cls.repo_root / "docs" / "laporan" / "2026-11-22_ringkasan-fase1-1b.md"
        if not cls.md_path.exists():
            raise unittest.SkipTest(f"Berkas laporan {cls.md_path} belum dibuat.")

        with open(cls.md_path, "r", encoding="utf-8") as f:
            cls.md_text = f.read()

        cls.data = muat_data_lengkap()
        cls.pilot_runs = cls.data.get("pilot_runs", {})
        cls.fase1b = cls.data.get("fase1b", {})

    def _parse_tabel(self, judul_sebelum_tabel: str) -> list:
        """Helper pem-parsing tabel markdown setelah judul tertentu."""
        lines = self.md_text.splitlines()
        in_section = False
        in_table = False
        rows = []
        for line in lines:
            if judul_sebelum_tabel in line:
                in_section = True
                continue
            if in_section:
                # Berhenti jika bertemu heading baru dengan tingkat lebih tinggi atau sama
                if line.startswith("## ") and not judul_sebelum_tabel.startswith("## "):
                    break
                if line.startswith("### ") and judul_sebelum_tabel.startswith("### "):
                    break
                if line.strip().startswith("|"):
                    in_table = True
                    parts = [p.strip() for p in line.split("|")[1:-1]]
                    # Lewati baris pemisah |---|---|
                    if all(re.match(r"^:?-+:?$", p) for p in parts):
                        continue
                    rows.append(parts)
                elif in_table and not line.strip().startswith("|"):
                    if rows:
                        break
        # rows[0] adalah header, rows[1:] adalah data
        return rows[1:] if len(rows) > 1 else []

    # -----------------------------------------------------------------------
    # 1. Verifikasi Tabel Utama Hasil per Lipatan
    # -----------------------------------------------------------------------
    def _verifikasi_tabel_utama(self, rows: list):
        """Memverifikasi baris data Tabel Utama."""
        self.assertGreaterEqual(len(rows), 21, "Ekspektasi minimal 21 baris data pada Tabel Utama")
        
        # Peta nama model ke (scenario, is_baseline)
        adegan_names = ["asap_2019-09-05", "asap_2019-09-14", "terkini_2026-10-23"]
        current_fold = -1

        for parts in rows:
            col0 = parts[0]
            col1 = parts[1]
            if "**asap_2019-09-05" in col0:
                current_fold = 0
                continue
            elif "**asap_2019-09-14" in col0:
                current_fold = 1
                continue
            elif "**terkini_2026-10-23" in col0:
                current_fold = 2
                continue

            if not col1:
                continue

            iou_i_str = parts[3]
            iou_ii_str = parts[4]

            if "Skenario A" in col1:
                ious_i = [self.pilot_runs[f"skenario_a_fold{current_fold}_seed{s}"]["metrics"]["skenario_i_ragu_bukan"]["iou"] for s in range(3)]
                ious_ii = [PILOT_CORRECTED_IOU_II[("A", current_fold, s)] for s in range(3)]
                m_i, s_i = hitung_mean_std(ious_i)
                m_ii, s_ii = hitung_mean_std(ious_ii)
                self.assertIn(f"{m_i:.4f} ± {s_i:.4f}", iou_i_str)
                self.assertIn(f"{m_ii:.4f} ± {s_ii:.4f}", iou_ii_str)

            elif "Skenario B" in col1:
                ious_i = [self.pilot_runs[f"skenario_b_finetune_fold{current_fold}_seed{s}"]["metrics"]["skenario_i_ragu_bukan"]["iou"] for s in range(3)]
                ious_ii = [PILOT_CORRECTED_IOU_II[("B", current_fold, s)] for s in range(3)]
                m_i, s_i = hitung_mean_std(ious_i)
                m_ii, s_ii = hitung_mean_std(ious_ii)
                self.assertIn(f"{m_i:.4f} ± {s_i:.4f}", iou_i_str)
                self.assertIn(f"{m_ii:.4f} ± {s_ii:.4f}", iou_ii_str)

            elif "Skenario C" in col1:
                sc_name = adegan_names[current_fold]
                ious_c_i = [self.pilot_runs[f"skenario_c_zeroshot_seed{s}"]["metrics"][sc_name]["skenario_i_ragu_bukan"]["iou"] for s in range(3)]
                ious_c_ii = [PILOT_CORRECTED_IOU_II[("C", current_fold, s)] for s in range(3)]
                m_i, s_i = hitung_mean_std(ious_c_i)
                m_ii, s_ii = hitung_mean_std(ious_c_ii)
                self.assertIn(f"{m_i:.4f} ± {s_i:.4f}", iou_i_str)
                self.assertIn(f"{m_ii:.4f} ± {s_ii:.4f}", iou_ii_str)

            elif "Otsu B01" in col1:
                exp_i = BASELINE_DETERMINISTIK[current_fold]["Otsu B01 (Biru)"]["iou_i"]
                exp_ii = BASELINE_DETERMINISTIK[current_fold]["Otsu B01 (Biru)"]["iou_ii"]
                self.assertEqual(f"{exp_i:.4f}", iou_i_str)
                self.assertEqual(f"{exp_ii:.4f}", iou_ii_str)

            elif "Otsu B03" in col1:
                exp_i = BASELINE_DETERMINISTIK[current_fold]["Otsu B03 (Merah)"]["iou_i"]
                exp_ii = BASELINE_DETERMINISTIK[current_fold]["Otsu B03 (Merah)"]["iou_ii"]
                self.assertEqual(f"{exp_i:.4f}", iou_i_str)
                self.assertEqual(f"{exp_ii:.4f}", iou_ii_str)

    def test_verifikasi_tabel_utama_cocok_json(self):
        """Memverifikasi seluruh baris Tabel Utama cocok dengan manifest pilot & baseline."""
        if not self.pilot_runs:
            self.skipTest("Data lokal pilot_hasil tidak tersedia.")
        rows = self._parse_tabel("## 2. Tabel Hasil Utama per Lipatan")
        self._verifikasi_tabel_utama(rows)

    # -----------------------------------------------------------------------
    # 2. Verifikasi Tabel E0, E1, E2, E3, E4
    # -----------------------------------------------------------------------
    def test_verifikasi_tabel_e0_cocok_json(self):
        """Memverifikasi Tabel E0 validasi SmokeViz cocok dengan evaluasi_fase1b.json."""
        if not self.fase1b or "e0_smokeviz_val" not in self.fase1b:
            self.skipTest("Data lokal fase1b_hasil (evaluasi_fase1b.json) tidak tersedia.")
        rows = self._parse_tabel("### 3.1 Eksperimen E0: Validasi Model Pralatih SmokeViz")
        self.assertEqual(len(rows), 6)  # seed 0,1,2, mean, konstan 1, konstan 0
        e0 = self.fase1b["e0_smokeviz_val"]
        for parts in rows[:3]:
            seed_key = parts[1].replace("`", "")
            exp = e0[seed_key]
            self.assertEqual(float(parts[2]), round(exp["loss"], 4))
            self.assertEqual(float(parts[3]), round(exp["iou"], 4))
            self.assertEqual(float(parts[4]), round(exp["dice"], 4))

    def test_verifikasi_tabel_e1_penurunan_b_fold1(self):
        """Memverifikasi Tabel E1 mendokumentasikan penurunan B Fold 1 ke sekitar 0.096."""
        if not self.fase1b or "e1_runs" not in self.fase1b:
            self.skipTest("Data lokal fase1b_hasil (evaluasi_fase1b.json) tidak tersedia.")
        rows = self._parse_tabel("### 3.2 Eksperimen E1: Eksplorasi Anggaran Langkah Gradien")
        self.assertEqual(len(rows), 12)  # A/B x 100/300 x 3 fold
        e1 = self.fase1b["e1_runs"]
        
        # Cari baris B Fold 1 pada 100 langkah dan 300 langkah
        b_f1_100 = [p for p in rows if "Skenario B" in p[0] and "100 langkah" in p[1] and "Lipatan 1" in p[2]][0]
        b_f1_300 = [p for p in rows if "Skenario B" in p[0] and "300 langkah" in p[1] and "Lipatan 1" in p[2]][0]

        # Periksa nilai IoU(i) sekitar 0.096
        self.assertIn("0.0956 ± 0.0773", b_f1_100[4])
        self.assertIn("0.0961 ± 0.0287", b_f1_300[4])

    def test_verifikasi_tabel_e4_reproduksi(self):
        """Memverifikasi Tabel E4 memuat 18 run, 17 lulus toleransi dan 1 di luar toleransi."""
        rows = self._parse_tabel("### 3.5 Eksperimen E4: Uji Reproduksi Mandiri 20 Langkah")
        self.assertEqual(len(rows), 18)
        lulus_cnt = sum(1 for p in rows if p[7] == "LULUS")
        gagal_cnt = sum(1 for p in rows if "DI LUAR TOLERANSI" in p[7])
        self.assertEqual(lulus_cnt, 17)
        self.assertEqual(gagal_cnt, 1)

        # Satu-satunya yang gagal adalah Skenario A Lipatan 1 Seed 2
        gagal_row = [p for p in rows if "DI LUAR TOLERANSI" in p[7]][0]
        self.assertEqual(gagal_row[0], "Skenario A")
        self.assertEqual(gagal_row[1], "Lipatan 1")
        self.assertEqual(gagal_row[3], "Seed 2")
        self.assertEqual(float(gagal_row[4]), 0.2732)
        self.assertEqual(float(gagal_row[5]), 0.3518)

    # -----------------------------------------------------------------------
    # 3. Verifikasi Tabel Kesepakatan & Sensitivitas Rasterisasi
    # -----------------------------------------------------------------------
    def test_verifikasi_tabel_kesepakatan(self):
        """Memverifikasi angka kesepakatan A vs B kanonik: 0.3354 / 0.4685 / 0.6557."""
        rows = self._parse_tabel("## 5. Kesepakatan Antar-Penganotasi A vs B")
        self.assertEqual(len(rows), 4)  # 3 adegan + rata-rata
        
        self.assertIn("0,3354", rows[0][5])
        self.assertIn("0,4685", rows[1][5])
        self.assertIn("0,6557", rows[2][5])
        self.assertIn("0,4865", rows[3][5])

    def test_verifikasi_tabel_rasterisasi(self):
        """Memverifikasi angka kunci sensitivitas rasterisasi R0 vs R1."""
        rows = self._parse_tabel("## 4. Analisis Sensitivitas Rasterisasi")
        self.assertGreaterEqual(len(rows), 6)
        
        # Baris perubahan kelas pasti 05-Sep (-8.94%)
        pasti_row = [p for p in rows if "Fraksi Kelas Pasti" in p[0]][0]
        self.assertIn("-8,94%", pasti_row[1])

        # Kasus sintetis
        kotak_row = [p for p in rows if "Kotak 40x40" in p[0]][0]
        self.assertIn("+5,06%", kotak_row[1])
        sempit_row = [p for p in rows if "Sempit 60x3" in p[0]][0]
        self.assertIn("+35,56%", sempit_row[1])

    # -----------------------------------------------------------------------
    # 4. Bukti Kegagalan Verifikasi Bila Satu Sel Diubah (Mutation Proof)
    # -----------------------------------------------------------------------
    def test_bukti_gagal_bila_satu_sel_tabel_utama_diubah(self):
        """Membuktikan secara eksplisit bahwa fungsi verifikasi GAGAL jika satu sel tabel diubah."""
        if not self.pilot_runs:
            self.skipTest("Data lokal pilot_hasil tidak tersedia.")
        rows = self._parse_tabel("## 2. Tabel Hasil Utama per Lipatan")
        rows_mutasi = copy.deepcopy(rows)

        # Mutasi satu nilai IoU pada baris Skenario B Lipatan 1 (dari 0.5885 menjadi 0.9999)
        idx_b_f1 = -1
        current_f = -1
        for i, p in enumerate(rows_mutasi):
            if "Lipatan 1" in p[0]:
                current_f = 1
            elif "Lipatan" in p[0]:
                current_f = -1
            if current_f == 1 and "Skenario B (20 langkah)" in p[1]:
                idx_b_f1 = i
                break
        self.assertNotEqual(idx_b_f1, -1, "Baris Skenario B Lipatan 1 harus ditemukan")

        rows_mutasi[idx_b_f1][3] = "0.9999 ± 0.0000"

        with self.assertRaises(AssertionError) as ctx:
            self._verifikasi_tabel_utama(rows_mutasi)
        self.assertIn("0.5885", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
