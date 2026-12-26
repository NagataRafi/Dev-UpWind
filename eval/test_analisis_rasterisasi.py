# -*- coding: utf-8 -*-
"""Unit test untuk verifikasi analisis sensitivitas rasterisasi R0 vs R1.

Memverifikasi:
1. Kasus sintetis analitik (kotak 40x40 dan poligon sempit 60x3).
2. IoU A vs B kanonik di bawah R0 (0.3354 / 0.4685 / 0.6557).
3. Verifikasi baris demi baris seluruh tabel di laporan terhadap luaran program.
4. Bukti bahwa verifikasi GAGAL bila satu nilai sel tabel diubah secara sengaja.
5. Kriteria materialitas terbekukan dievaluasi secara tepat.
"""
import copy
import os
import re
import unittest
from pathlib import Path

from eval.analisis_rasterisasi import (
    ADEGAN,
    BASELINE_R0,
    KANONIK_IOU_AB,
    LABEL_FOLD,
    NAMA_PENDEK,
    hitung_baseline_deterministik_r1,
    hitung_iou_ab,
    hitung_iou_r0_vs_r1_pasti,
    hitung_konsensus_per_adegan,
    hitung_piksel_per_adegan,
    terapkan_kriteria_material,
    verifikasi_sintetis,
)


class TestAnalisisRasterisasi(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.repo_root = Path(__file__).resolve().parent.parent
        cls.md_path = cls.repo_root / "docs" / "laporan" / "2026-11-22_sensitivitas-rasterisasi.md"
        if not cls.md_path.exists():
            raise unittest.SkipTest("Laporan %s tidak ditemukan" % cls.md_path)

        with open(cls.md_path, "r", encoding="utf-8") as f:
            cls.md_teks = f.read()

        # Jalankan komputasi program sekali untuk seluruh tes
        cls.sintetis = verifikasi_sintetis()

        cls.hasil_piksel = {}
        cls.hasil_konsensus = {}
        cls.hasil_iou_ab = {}
        cls.hasil_iou_r0r1 = {}
        for adegan in ADEGAN:
            cls.hasil_piksel[adegan] = {
                "R0": hitung_piksel_per_adegan(adegan, "R0"),
                "R1": hitung_piksel_per_adegan(adegan, "R1"),
            }
            _, s_r0 = hitung_konsensus_per_adegan(adegan, "R0")
            _, s_r1 = hitung_konsensus_per_adegan(adegan, "R1")
            cls.hasil_konsensus[adegan] = {"R0": s_r0, "R1": s_r1}
            cls.hasil_iou_ab[adegan] = {
                "R0": hitung_iou_ab(adegan, "R0"),
                "R1": hitung_iou_ab(adegan, "R1"),
            }
            cls.hasil_iou_r0r1[adegan] = hitung_iou_r0_vs_r1_pasti(adegan)

        cls.baseline_r1 = None
        cls.hasil_lengkap = None
        cls.temuan_material = None

        from pipeline.config import get_data_dir

        data_root = get_data_dir()
        label_manifest = data_root / "dataset_p3a_label_v1" / "manifest.json"
        fisik_dir = data_root / "dataset_p3a_fisik_v3"
        if label_manifest.exists() and fisik_dir.exists():
            try:
                cls.baseline_r1 = {}
                for fold_idx in range(3):
                    cls.baseline_r1[fold_idx] = hitung_baseline_deterministik_r1(fold_idx)

                cls.hasil_lengkap = {
                    "sintetis": cls.sintetis,
                    "piksel": cls.hasil_piksel,
                    "konsensus": cls.hasil_konsensus,
                    "iou_ab": cls.hasil_iou_ab,
                    "iou_r0r1_pasti": cls.hasil_iou_r0r1,
                    "baseline_r0": BASELINE_R0,
                    "baseline_r1": cls.baseline_r1,
                }
                cls.temuan_material = terapkan_kriteria_material(cls.hasil_lengkap)
            except FileNotFoundError:
                cls.baseline_r1 = None
                cls.hasil_lengkap = None
                cls.temuan_material = None

    # -----------------------------------------------------------------------
    # 1. Tes Sintetis
    # -----------------------------------------------------------------------
    def test_sintetis_kotak_40x40(self):
        """Kotak 40x40: R1 = 1600 tepat, R0 = 1681 (+5.06%)."""
        k = self.sintetis["kotak_40x40"]
        self.assertEqual(k["R1"], 1600)
        self.assertEqual(k["R0"], 1681)
        self.assertAlmostEqual(k["delta_persen_R0"], 5.0625, places=3)

    def test_sintetis_sempit_60x3(self):
        """Poligon sempit 60x3: R1 = 180 tepat, R0 = 244 (+35.56%)."""
        s = self.sintetis["sempit_60x3"]
        self.assertEqual(s["R1"], 180)
        self.assertEqual(s["R0"], 244)
        self.assertAlmostEqual(s["delta_persen_R0"], 35.5555555, places=3)

    # -----------------------------------------------------------------------
    # 2. Tes IoU Kanonik R0
    # -----------------------------------------------------------------------
    def test_kanonik_iou_ab_r0(self):
        """IoU A vs B di bawah R0 persis mencocoki nilai kanonik terdahulu."""
        for adegan, kanonik in KANONIK_IOU_AB.items():
            r0_iou = self.hasil_iou_ab[adegan]["R0"]
            self.assertAlmostEqual(r0_iou, kanonik, places=4,
                                   msg="IoU R0 %s harus cocok kanonik %s" % (adegan, kanonik))

    # -----------------------------------------------------------------------
    # 3. Helper pem-parsing tabel markdown
    # -----------------------------------------------------------------------
    def _parse_tabel(self, judul_tabel):
        """Ekstrak baris data (tanpa header dan pemisah) dari tabel markdown."""
        lines = self.md_teks.splitlines()
        in_table = False
        rows = []
        for line in lines:
            if judul_tabel in line:
                in_table = True
                continue
            if in_table:
                # Berhenti bila bertemu heading baru
                if line.startswith("#") or line.strip() == "---":
                    break
                # Lewati baris kosong atau teks sebelum tabel
                if not line.strip().startswith("|"):
                    if rows:
                        break
                    continue
                # Lewati separator |---|---|
                parts = [p.strip() for p in line.split("|")[1:-1]]
                if all(re.match(r"^:?-+:?$", p) for p in parts):
                    continue
                rows.append(parts)
        # Baris pertama biasanya header
        if rows:
            return rows[1:]  # data saja
        return []

    # -----------------------------------------------------------------------
    # 4. Tes Verifikasi Tabel Laporan
    # -----------------------------------------------------------------------
    def _verifikasi_tabel_1(self, rows):
        """Verifikasi baris data Tabel 1."""
        self.assertEqual(len(rows), 3)
        for parts in rows:
            nama_pdk = parts[0]
            adegan = [k for k, v in NAMA_PENDEK.items() if v == nama_pdk][0]
            r0 = self.hasil_piksel[adegan]["R0"]
            r1 = self.hasil_piksel[adegan]["R1"]
            d_a = 100.0 * (r1["A"] - r0["A"]) / r0["A"]
            d_b = 100.0 * (r1["B"] - r0["B"]) / r0["B"]

            self.assertEqual(int(parts[1]), r0["A"])
            self.assertEqual(int(parts[2]), r1["A"])
            self.assertEqual(parts[3], "%+.2f%%" % d_a)
            self.assertEqual(int(parts[4]), r0["B"])
            self.assertEqual(int(parts[5]), r1["B"])
            self.assertEqual(parts[6], "%+.2f%%" % d_b)

    def test_verifikasi_tabel_1_laporan(self):
        """Tabel 1 (piksel per penganotasi) di laporan cocok 100% dengan luaran program."""
        rows = self._parse_tabel("### 4.1 Tabel 1: Piksel Mask per Penganotasi")
        self._verifikasi_tabel_1(rows)

    def test_verifikasi_tabel_2_laporan(self):
        """Tabel 2 (konsensus per kelas) di laporan cocok 100% dengan luaran program."""
        rows = self._parse_tabel("### 4.2 Tabel 2: Konsensus per Kelas")
        self.assertEqual(len(rows), 3)
        for parts in rows:
            nama_pdk = parts[0]
            adegan = [k for k, v in NAMA_PENDEK.items() if v == nama_pdk][0]
            r0 = self.hasil_konsensus[adegan]["R0"]
            r1 = self.hasil_konsensus[adegan]["R1"]
            d_p = 100.0 * (r1["pasti"] - r0["pasti"]) / r0["pasti"]

            self.assertEqual(int(parts[1]), r0["pasti"])
            self.assertEqual(int(parts[2]), r1["pasti"])
            self.assertEqual(parts[3], "%+.2f%%" % d_p)
            self.assertEqual(int(parts[4]), r0["ragu"])
            self.assertEqual(int(parts[5]), r1["ragu"])
            self.assertEqual(int(parts[6]), r0["bukan"])
            self.assertEqual(int(parts[7]), r1["bukan"])

    def test_verifikasi_tabel_3_laporan(self):
        """Tabel 3 (IoU A vs B) di laporan cocok 100% dengan luaran program."""
        rows = self._parse_tabel("### 4.3 Tabel 3: Kesepakatan Penganotasi (IoU A vs B)")
        self.assertEqual(len(rows), 3)
        for parts in rows:
            nama_pdk = parts[0]
            adegan = [k for k, v in NAMA_PENDEK.items() if v == nama_pdk][0]
            r0 = self.hasil_iou_ab[adegan]["R0"]
            r1 = self.hasil_iou_ab[adegan]["R1"]
            delta = r1 - r0

            self.assertAlmostEqual(float(parts[1]), r0, places=6)
            self.assertAlmostEqual(float(parts[2]), r1, places=6)
            self.assertAlmostEqual(float(parts[3]), delta, places=6)

    def test_verifikasi_tabel_4_laporan(self):
        """Tabel 4 (IoU R0-pasti vs R1-pasti) di laporan cocok 100% dengan luaran program."""
        rows = self._parse_tabel("### 4.4 Tabel 4: Konsistensi Antar-Aturan (IoU R0-Pasti vs R1-Pasti)")
        self.assertEqual(len(rows), 3)
        for parts in rows:
            nama_pdk = parts[0]
            adegan = [k for k, v in NAMA_PENDEK.items() if v == nama_pdk][0]
            iou = self.hasil_iou_r0r1[adegan]
            self.assertAlmostEqual(float(parts[1]), iou, places=4)

    def _verifikasi_tabel_5(self, rows):
        """Verifikasi baris data Tabel 5."""
        self.assertEqual(len(rows), 9)  # 3 adegan x 3 baseline
        idx = 0
        for fold_idx in range(3):
            adegan = LABEL_FOLD[fold_idx]
            r0 = BASELINE_R0[fold_idx]
            r1 = self.baseline_r1[fold_idx]
            for bl_nama, k_i, k_ii in [
                ("B01", "B01_i", "B01_ii"),
                ("B03", "B03_i", "B03_ii"),
                ("All-1", "All1_i", "All1_ii"),
            ]:
                parts = rows[idx]
                idx += 1
                self.assertEqual(parts[0], NAMA_PENDEK[adegan])
                self.assertEqual(parts[1], bl_nama)
                self.assertAlmostEqual(float(parts[2]), r0[k_i], places=4)
                self.assertAlmostEqual(float(parts[3]), r1[k_i], places=4)
                self.assertAlmostEqual(float(parts[4]), r1[k_i] - r0[k_i], places=4)
                self.assertAlmostEqual(float(parts[5]), r0[k_ii], places=4)
                self.assertAlmostEqual(float(parts[6]), r1[k_ii], places=4)
                self.assertAlmostEqual(float(parts[7]), r1[k_ii] - r0[k_ii], places=4)

    def test_verifikasi_tabel_5_laporan(self):
        """Tabel 5 (baseline deterministik) di laporan cocok 100% dengan luaran program."""
        if self.baseline_r1 is None:
            self.skipTest("Data lokal dataset_p3a_label_v1 / dataset_p3a_fisik_v3 tidak tersedia.")
        rows = self._parse_tabel("### 4.5 Tabel 5: Baseline Deterministik (R0 vs R1)")
        self._verifikasi_tabel_5(rows)

    def test_verifikasi_tabel_6_laporan(self):
        """Tabel 6 (temuan material) di laporan cocok 100% dengan luaran program."""
        if self.temuan_material is None:
            self.skipTest("Data lokal dataset_p3a_label_v1 / dataset_p3a_fisik_v3 tidak tersedia.")
        rows = self._parse_tabel("### 4.6 Tabel 6: Ringkasan Temuan Material")
        self.assertEqual(len(rows), len(self.temuan_material))
        self.assertEqual(len(rows), 9)

        for i, (parts, t) in enumerate(zip(rows, self.temuan_material), 1):
            self.assertEqual(int(parts[0]), i)
            self.assertEqual(parts[1], t["kriteria"])
            self.assertEqual(parts[2], NAMA_PENDEK[t["adegan"]])

    # -----------------------------------------------------------------------
    # 5. Bukti Kegagalan Mutasi
    # -----------------------------------------------------------------------
    def test_gagal_bila_satu_sel_tabel_1_diubah(self):
        """Membuktikan bahwa fungsi verifikasi GAGAL jika satu sel Tabel 1 diubah."""
        rows = self._parse_tabel("### 4.1 Tabel 1: Piksel Mask per Penganotasi")
        rows_mutated = copy.deepcopy(rows)
        # Ubah satu angka piksel
        rows_mutated[0][1] = str(int(rows_mutated[0][1]) + 999)

        with self.assertRaises(AssertionError):
            self._verifikasi_tabel_1(rows_mutated)

    def test_gagal_bila_satu_sel_tabel_5_diubah(self):
        """Membuktikan bahwa fungsi verifikasi GAGAL jika satu sel Tabel 5 diubah."""
        if self.baseline_r1 is None:
            self.skipTest("Data lokal dataset_p3a_label_v1 / dataset_p3a_fisik_v3 tidak tersedia.")
        rows = self._parse_tabel("### 4.5 Tabel 5: Baseline Deterministik (R0 vs R1)")
        rows_mutated = copy.deepcopy(rows)
        # Ubah satu IoU
        rows_mutated[0][2] = "0.9999"

        with self.assertRaises(AssertionError):
            self._verifikasi_tabel_5(rows_mutated)

    # -----------------------------------------------------------------------
    # 6. Angka-Angka Kunci Kriteria Materialitas
    # -----------------------------------------------------------------------
    def test_temuan_material_lengkap(self):
        """Memverifikasi tepat 9 temuan material dan rinciannya."""
        if self.temuan_material is None:
            self.skipTest("Data lokal dataset_p3a_label_v1 / dataset_p3a_fisik_v3 tidak tersedia.")
        self.assertEqual(len(self.temuan_material), 9)

        # Temuan 1: fraksi kelas pasti 05-Sep turun -8.94%
        t_fraksi = [t for t in self.temuan_material if t["kriteria"] == "fraksi_kelas"]
        self.assertEqual(len(t_fraksi), 1)
        self.assertEqual(t_fraksi[0]["adegan"], "asap_2019-09-05")
        self.assertEqual(t_fraksi[0]["kelas"], "pasti")
        self.assertAlmostEqual(t_fraksi[0]["delta_rel"] * 100, 8.944, places=2)

        # Temuan baseline: 8 temuan (4 di 05-Sep, 4 di 14-Sep)
        t_bl = [t for t in self.temuan_material if t["kriteria"] == "delta_iou_baseline"]
        self.assertEqual(len(t_bl), 8)
        self.assertEqual(sum(1 for t in t_bl if t["adegan"] == "asap_2019-09-05"), 4)
        self.assertEqual(sum(1 for t in t_bl if t["adegan"] == "asap_2019-09-14"), 4)
        self.assertEqual(sum(1 for t in t_bl if t["adegan"] == "terkini_2026-10-23"), 0)

        # Temuan IoU AB: 0 temuan (tidak ada yang >0.02)
        t_ab = [t for t in self.temuan_material if t["kriteria"] == "delta_iou_ab"]
        self.assertEqual(len(t_ab), 0)


if __name__ == "__main__":
    unittest.main()
