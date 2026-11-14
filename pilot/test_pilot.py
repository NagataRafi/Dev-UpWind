"""
Pengujian unit untuk modul pilot Colab Upwind (berjalan di CPU tanpa GPU):
1. test_tensor_shapes: memeriksa bentuk tensor masukan dan keluaran model
2. test_mosaik_tanpa_tumpang_tindih: memeriksa perakitan mozaik 460x640 dari 6 patch
3. test_metrik_dua_skenario_analitik: verifikasi analitik metrik biner untuk skenario (i) dan (ii)
4. test_split_per_kejadian_tanpa_bocor: verifikasi pemisahan 3-fold LOEO bebas kebocoran
"""

import unittest
import numpy as np
import torch

from pilot.dataset import (
    HimawariPilotDataset,
    SmokeVizDataset,
    get_loeo_folds,
    render_himawari_rgb,
    SLICES_KALTENG,
    SCENES_PILOT,
    hitung_fraksi_nol_penuh,
    get_smokeviz_temporal_split,
)
from pilot.model import SimpleUNet, get_unet_model
from pilot.metrik import (
    hitung_metrik_biner,
    rakit_mosaik_prediksi_460x640,
    rakit_mosaik_label_460x640,
    evaluasi_mosaik_dua_skenario,
    H_GRID,
    W_GRID,
)
from pilot.latih import BCEDiceLoss
from pilot.statistik_domain import hitung_statistik_larik, hitung_wasserstein, hitung_fraksi_kelas
from pilot.siapkan_paket_drive import hitung_sha256


class TestPilotColab(unittest.TestCase):

    def test_tensor_shapes(self):
        """Memeriksa bentuk tensor pada dataset sintetis dan luaran model U-Net."""
        # 1. Dataset sintetis Himawari
        syn_rgb = np.random.rand(3, 256, 256).astype(np.float32)
        syn_lbl = np.random.choice([0, 1, 2, 3], size=(256, 256)).astype(np.uint8)
        syn_lb = np.zeros((256, 256), dtype=np.uint8)

        patch_list = [{"patch_id": "test_p00", "scene_id": "scene1", "patch_idx": 0}]
        syn_dict = {"test_p00": (syn_rgb, syn_lbl, syn_lb)}

        ds = HimawariPilotDataset(patch_list, scenario="ragu_bukan", synthetic_data=syn_dict)
        sample = ds[0]
        self.assertEqual(sample["image"].shape, (3, 256, 256))
        self.assertEqual(sample["target"].shape, (256, 256))

        # 2. Model Forward Pass
        model = get_unet_model(force_simple=True)
        model.eval()
        with torch.no_grad():
            inp = sample["image"].unsqueeze(0)  # (1, 3, 256, 256)
            out = model(inp)
            self.assertEqual(out.shape, (1, 1, 256, 256))

        # 3. Dataset sintetis SmokeViz
        syn_x = np.random.randint(0, 256, size=(2, 256, 256, 3), dtype=np.uint8)
        syn_y = np.random.choice([0, 4, 6, 7], size=(2, 256, 256)).astype(np.uint8)
        ds_smk = SmokeVizDataset([], synthetic_x=syn_x, synthetic_y=syn_y)
        self.assertEqual(len(ds_smk), 2)
        smk_sample = ds_smk[0]
        self.assertEqual(smk_sample["image"].shape, (3, 256, 256))
        self.assertEqual(smk_sample["target"].shape, (256, 256))

    def test_mosaik_tanpa_tumpang_tindih(self):
        """Memeriksa bahwa perakitan 6 patch membentuk mozaik 460x640 dengan benar."""
        # Buat 6 patch probabilitas konstan
        patch_probs = [np.full((256, 256), float(i + 1), dtype=np.float32) for i in range(6)]
        mosaik = rakit_mosaik_prediksi_460x640(patch_probs)

        self.assertEqual(mosaik.shape, (H_GRID, W_GRID))

        # Periksa area non-overlap: sudut kiri atas (r=0..204, c=0..192) hanya berasal dari patch 0
        self.assertTrue(np.allclose(mosaik[0:200, 0:190], 1.0))

        # Periksa area overlap horizontal p00 dan p01: (c=192..256, r=0..204)
        # Rata-rata (1.0 + 2.0) / 2 = 1.5
        self.assertTrue(np.allclose(mosaik[0:200, 200:250], 1.5))

    def test_metrik_dua_skenario_analitik(self):
        """
        Pengujian analitik dua skenario pada kasus terkontrol:
        - 100 piksel pasti (kelas 1)
        - 50 piksel ragu A (kelas 2)
        - 50 piksel ragu B (kelas 3)
        - 200 piksel luar bingkai (1)
        - Sisanya bukan asap (kelas 0)
        Prediksi model:
        - 80 piksel pasti terdeteksi (TP=80, FN=20)
        - 20 piksel latar belakang salah terdeteksi (FP_latar=20)
        - 30 piksel ragu terdeteksi
        """
        lbl_mosaic = np.zeros((H_GRID, W_GRID), dtype=np.uint8)
        lb_mosaic = np.zeros((H_GRID, W_GRID), dtype=np.uint8)
        pred_prob = np.zeros((H_GRID, W_GRID), dtype=np.float32)

        # 1. Pasti (kelas 1) di baris 0..99, kolom 0
        lbl_mosaic[0:100, 0] = 1
        # Prediksi mendeteksi 80 piksel pasti (baris 0..79)
        pred_prob[0:80, 0] = 0.9  # TP
        pred_prob[80:100, 0] = 0.1  # FN

        # 2. Ragu sejati (kelas 255) di baris 0..99, kolom 1
        lbl_mosaic[0:100, 1] = 255
        # Prediksi mendeteksi 30 piksel ragu (baris 0..29)
        pred_prob[0:30, 1] = 0.9

        # 3. Latar belakang (kelas 0) dengan 20 false positives
        pred_prob[0:20, 2] = 0.9  # FP

        # 4. Luar bingkai di kolom 3
        lb_mosaic[0:200, 3] = 1

        hasil = evaluasi_mosaik_dua_skenario(pred_prob, lbl_mosaic, lb_mosaic, threshold=0.5)

        # Skenario (i): ragu = bukan asap
        # Target: kelas 1 = 1, sisanya = 0. Ragu yang terdeteksi (30) menjadi FP tambahan!
        # TP = 80, FP = 20 + 30 = 50, FN = 20
        # Union = 80 + 50 + 20 = 150
        # IoU = 80 / 150 = 0.5333...
        # Dice = 160 / (160 + 50 + 20) = 160 / 230 = 0.6956...
        # Presisi = 80 / 130 = 0.6153...
        # Recall = 80 / 100 = 0.8
        met_i = hasil["skenario_i_ragu_bukan"]
        self.assertEqual(met_i["tp"], 80)
        self.assertEqual(met_i["fp"], 50)
        self.assertEqual(met_i["fn"], 20)
        self.assertAlmostEqual(met_i["iou"], 80.0 / 150.0, places=4)
        self.assertAlmostEqual(met_i["dice"], 160.0 / 230.0, places=4)
        self.assertAlmostEqual(met_i["presisi"], 80.0 / 130.0, places=4)
        self.assertAlmostEqual(met_i["recall"], 0.8, places=4)

        # Skenario (ii): ragu diabaikan
        # Ragu dikeluarkan dari valid mask sehingga tidak menjadi FP!
        # TP = 80, FP = 20, FN = 20
        # Union = 80 + 20 + 20 = 120
        # IoU = 80 / 120 = 2/3 = 0.6666...
        # Dice = 160 / 200 = 0.8
        # Presisi = 80 / 100 = 0.8
        # Recall = 80 / 100 = 0.8
        met_ii = hasil["skenario_ii_ragu_diabaikan"]
        self.assertEqual(met_ii["tp"], 80)
        self.assertEqual(met_ii["fp"], 20)
        self.assertEqual(met_ii["fn"], 20)
        self.assertAlmostEqual(met_ii["iou"], 80.0 / 120.0, places=4)
        self.assertAlmostEqual(met_ii["dice"], 0.8, places=4)
        self.assertAlmostEqual(met_ii["presisi"], 0.8, places=4)
        self.assertAlmostEqual(met_ii["recall"], 0.8, places=4)

    def test_evaluasi_ragu_255_skenario_berbeda(self):
        """
        Pengujian sintetis perbedaan Skenario (i) dan (ii) saat ada label 255:
        - Memastikan tes GAGAL bila IoU(i) == IoU(ii) saat terdapat piksel 255 yang diprediksi positif
        - Memastikan invarian matematis bahwa IoU(ii) >= IoU(i)
        - Memastikan piksel luar bingkai (1) diabaikan pada kedua skenario
        """
        lbl_mosaic = np.zeros((H_GRID, W_GRID), dtype=np.uint8)
        lb_mosaic = np.zeros((H_GRID, W_GRID), dtype=np.uint8)
        pred_prob = np.zeros((H_GRID, W_GRID), dtype=np.float32)

        # 50 piksel pasti (kelas 1)
        lbl_mosaic[0:50, 0] = 1
        pred_prob[0:40, 0] = 0.8  # 40 TP, 10 FN

        # 50 piksel ragu (kelas 255)
        lbl_mosaic[0:50, 1] = 255
        pred_prob[0:25, 1] = 0.8  # 25 diprediksi positif -> di (i) jadi FP, di (ii) diabaikan

        # 100 piksel latar belakang (kelas 0)
        # 10 FP murni
        pred_prob[0:10, 2] = 0.8

        # Luar bingkai di kolom 3
        lb_mosaic[0:100, 3] = 1
        pred_prob[0:50, 3] = 0.8  # diprediksi positif tetapi diabaikan karena luar bingkai

        hasil = evaluasi_mosaik_dua_skenario(pred_prob, lbl_mosaic, lb_mosaic, threshold=0.5)
        met_i = hasil["skenario_i_ragu_bukan"]
        met_ii = hasil["skenario_ii_ragu_diabaikan"]

        # 1. Pastikan skenario (i) dan (ii) TIDAK SAMA bila ada piksel 255 yang terprediksi positif
        self.assertNotEqual(
            met_i["iou"],
            met_ii["iou"],
            "IoU skenario (i) dan (ii) tidak boleh sama bila terdapat piksel ragu (255) yang terprediksi positif!"
        )

        # 2. Pastikan invarian IoU(ii) >= IoU(i)
        self.assertGreater(
            met_ii["iou"],
            met_i["iou"],
            f"IoU(ii) harus lebih besar dari IoU(i) saat FP berkurang: {met_ii['iou']} vs {met_i['iou']}"
        )

        # 3. Verifikasi jumlah FP dan total piksel valid
        # Di (i): FP = 10 (latar) + 25 (ragu) = 35. Total valid = total - luar_bingkai.
        # Di (ii): FP = 10 (latar). Total valid = total - luar_bingkai - ragu.
        self.assertEqual(met_i["fp"], 35)
        self.assertEqual(met_ii["fp"], 10)
        self.assertEqual(met_i["tp"], 40)
        self.assertEqual(met_ii["tp"], 40)
        self.assertEqual(met_i["fn"], 10)
        self.assertEqual(met_ii["fn"], 10)

        # IoU(i) = 40 / (40 + 35 + 10) = 40 / 85 = 0.470588...
        # IoU(ii) = 40 / (40 + 10 + 10) = 40 / 60 = 0.666667...
        self.assertAlmostEqual(met_i["iou"], 40.0 / 85.0, places=5)
        self.assertAlmostEqual(met_ii["iou"], 40.0 / 60.0, places=5)

        # 4. Kasus kontrol: bila tidak ada piksel 255 yang diprediksi positif (prediksi 0 pada ragu),
        # maka FP tidak berubah antara (i) dan (ii), sehingga IoU(i) == IoU(ii).
        pred_prob_kontrol = pred_prob.copy()
        pred_prob_kontrol[:, 1] = 0.0  # semua ragu diprediksi 0
        hasil_kontrol = evaluasi_mosaik_dua_skenario(pred_prob_kontrol, lbl_mosaic, lb_mosaic, threshold=0.5)
        self.assertEqual(hasil_kontrol["skenario_i_ragu_bukan"]["iou"], hasil_kontrol["skenario_ii_ragu_diabaikan"]["iou"])

    def test_split_per_kejadian_tanpa_bocor(self):
        """Memeriksa pembagian LOEO 3 lipatan bebas kebocoran antar-kejadian."""
        folds = get_loeo_folds()
        self.assertEqual(len(folds), 3)

        all_scenes_set = set(SCENES_PILOT)

        for fold in folds:
            test_sc = fold["test_scene"]
            train_sc = fold["train_scenes"]

            # 1 kejadian uji, 2 kejadian latih
            self.assertEqual(len(train_sc), 2)
            self.assertIn(test_sc, all_scenes_set)

            # Irisan antara latih dan uji harus KOSONG (bebas bocor)
            self.assertNotIn(test_sc, train_sc)

            # Gabungan harus mencakup ketiga kejadian
            combined = set(train_sc) | {test_sc}
            self.assertEqual(combined, all_scenes_set)

    def test_loss_bce_dice_ignore(self):
        """Memeriksa bahwa BCEDiceLoss mengabaikan piksel berlabel 255."""
        loss_fn = BCEDiceLoss(ignore_index=255)
        logits = torch.randn(2, 1, 32, 32)
        targets = torch.randint(0, 2, (2, 32, 32)).long()

        loss_base = loss_fn(logits, targets)
        self.assertTrue(torch.isfinite(loss_base))

        # Jika seluruh target adalah 255, loss harus 0
        targets_all_ignore = torch.full((2, 32, 32), 255, dtype=torch.long)
        loss_ignore = loss_fn(logits, targets_all_ignore)
        self.assertEqual(loss_ignore.item(), 0.0)

    def test_statistik_larik_dan_wasserstein(self):
        """Memeriksa fungsi kalkulasi statistik dan jarak Wasserstein sintetis."""
        arr = np.array([1.0, 2.0, 3.0, 4.0, 5.0], dtype=np.float32)
        st = hitung_statistik_larik(arr)
        self.assertAlmostEqual(st["mean"], 3.0)
        self.assertAlmostEqual(st["p50"], 3.0)

        # Wasserstein dua distribusi identik adalah 0.0
        w0 = hitung_wasserstein(arr, arr)
        self.assertAlmostEqual(w0, 0.0)

        # Wasserstein dengan pergeseran konstan +2.0 harus mendekati 2.0
        arr_shifted = arr + 2.0
        w2 = hitung_wasserstein(arr, arr_shifted)
        self.assertAlmostEqual(w2, 2.0, places=4)

    def test_laju_asap_ragu_terpisah_gagal_bila_sama(self):
        """
        Memastikan laju pasti, ragu, dan pasti+ragu dihitung terpisah,
        dan tes GAGAL bila pasti+ragu dilaporkan sama dengan pasti saat ada piksel 255.
        """
        # Kanvas 100 piksel sah, 20 piksel luar bingkai
        lbl = np.zeros((120,), dtype=np.uint8)
        lb = np.zeros((120,), dtype=np.uint8)
        lb[100:] = 1  # 20 piksel luar bingkai (dikecualikan)

        # Di antara 100 piksel sah: 20 pasti (1), 15 ragu (255), 65 latar (0)
        lbl[0:20] = 1
        lbl[20:35] = 255
        lbl[35:100] = 0

        fraksi = hitung_fraksi_kelas(lbl, lb)

        # Verifikasi penyebut hanya piksel sah
        self.assertEqual(fraksi["n_valid"], 100)
        self.assertAlmostEqual(fraksi["fraksi_pasti"], 0.20)
        self.assertAlmostEqual(fraksi["fraksi_ragu"], 0.15)
        self.assertAlmostEqual(fraksi["fraksi_total_asap"], 0.35)

        # Wajib: pasti+ragu TIDAK BOLEH sama dengan pasti jika ada piksel ragu (255)
        self.assertNotEqual(
            fraksi["fraksi_total_asap"],
            fraksi["fraksi_pasti"],
            "Pasti+ragu tidak boleh sama dengan pasti jika ada piksel ragu (255)!"
        )
        self.assertGreater(fraksi["fraksi_total_asap"], fraksi["fraksi_pasti"])

    def test_penyaringan_tile_nol_dan_split_temporal(self):
        """
        Memverifikasi aturan penyaringan tile nol SmokeViz:
        1. Operator '>50%' didefinisikan eksplisit: fraksi_nol > 0.50
        2. Tile dengan nol 51% terkecualikan
        3. Tile dengan nol 50% persis tetap masuk (lolos penyaringan)
        4. Split temporal 80/20 tidak bocor (irisan kosong dan urutan kronologis terjaga)
        """
        # Buat 3 tile sintetis (256, 256, 3)
        total_px = 256 * 256
        px_50 = total_px // 2  # 32768 piksel (50.00% persis)
        px_51 = int(0.51 * total_px)  # 33423 piksel (51.00%)
        px_10 = int(0.10 * total_px)  # 6553 piksel (10.00%)

        t_50 = np.full((256, 256, 3), 100, dtype=np.uint8)
        t_50.reshape(-1, 3)[:px_50] = 0

        t_51 = np.full((256, 256, 3), 100, dtype=np.uint8)
        t_51.reshape(-1, 3)[:px_51] = 0

        t_10 = np.full((256, 256, 3), 100, dtype=np.uint8)
        t_10.reshape(-1, 3)[:px_10] = 0

        zf_50 = hitung_fraksi_nol_penuh(t_50)
        zf_51 = hitung_fraksi_nol_penuh(t_51)
        zf_10 = hitung_fraksi_nol_penuh(t_10)

        self.assertAlmostEqual(zf_50, 0.50, places=4)
        self.assertGreater(zf_51, 0.50)
        self.assertLess(zf_10, 0.50)

        # Uji operator eksplisit > 0.50
        self.assertFalse(zf_50 > 0.50, "Tile 50% persis tidak boleh > 0.50!")
        self.assertTrue(zf_51 > 0.50, "Tile 51% harus > 0.50!")

        syn_x = np.stack([t_50, t_51, t_10], axis=0)
        syn_y = np.zeros((3, 256, 256), dtype=np.uint8)
        syn_meta = [
            {"filename": "tile_50.tif", "start_time_utc": "2023-01-01T01:00:00Z"},
            {"filename": "tile_51.tif", "start_time_utc": "2023-01-01T02:00:00Z"},
            {"filename": "tile_10.tif", "start_time_utc": "2023-01-01T03:00:00Z"},
        ]

        # Dataset dengan filter_zero_gt50=True
        ds = SmokeVizDataset([], synthetic_x=syn_x, synthetic_y=syn_y, synthetic_meta=syn_meta, filter_zero_gt50=True)
        # Tile 51% harus dibuang, tile 50% dan 10% harus tetap ada
        self.assertEqual(len(ds), 2)
        filenames_masuk = [ds[i]["meta"]["filename"] for i in range(len(ds))]
        self.assertIn("tile_50.tif", filenames_masuk)
        self.assertIn("tile_10.tif", filenames_masuk)
        self.assertNotIn("tile_51.tif", filenames_masuk)

        # Uji split temporal bebas bocor pada 10 sampel
        syn_10_samples = []
        for i in range(10):
            img = np.full((256, 256, 3), 100, dtype=np.uint8)
            lbl = np.zeros((256, 256), dtype=np.uint8)
            meta = {
                "filename": f"sample_{i:02d}.tif",
                "start_time_utc": f"2023-01-{i+1:02d}T00:00:00Z"
            }
            syn_10_samples.append((img, lbl, meta))

        train_s, val_s = get_smokeviz_temporal_split(syn_10_samples, train_ratio=0.80)
        self.assertEqual(len(train_s), 8)
        self.assertEqual(len(val_s), 2)

        train_files = set(s[2]["filename"] for s in train_s)
        val_files = set(s[2]["filename"] for s in val_s)
        # Irisan harus kosong (bebas bocor)
        self.assertEqual(len(train_files & val_files), 0)

        # Urutan temporal: max train <= min val
        max_train_time = max(s[2]["start_time_utc"] for s in train_s)
        min_val_time = min(s[2]["start_time_utc"] for s in val_s)
        self.assertLess(max_train_time, min_val_time)

    def test_notebook_memanggil_keempat_fungsi_skenario(self):
        """
        Pengujian integritas sel notebook:
        Memastikan pilot/pilot_colab.ipynb secara eksplisit memanggil fungsi eksekusi:
        1. Uji asap (jalankan_uji_asap)
        2. Skenario B Pralatih (jalankan_pralatih_smokeviz)
        3. Skenario A Baseline Scratch (jalankan_skenario_a)
        4. Skenario B Fine-tune (jalankan_finetune_b)
        5. Skenario C Zero-shot (jalankan_evaluasi_c_zeroshot)
        6. Agregasi mosaik (agregasi_dan_simpan_evaluasi_mosaik)
        7. Pemeriksaan kelengkapan (periksa_kelengkapan_hasil)
        """
        import json
        from pathlib import Path

        repo_root = Path(__file__).resolve().parent.parent
        nb_path = repo_root / "pilot" / "pilot_colab.ipynb"
        self.assertTrue(nb_path.exists(), f"Notebook {nb_path} tidak ditemukan")

        with open(nb_path, "r", encoding="utf-8") as f:
            nb_data = json.load(f)

        code_text = ""
        for cell in nb_data["cells"]:
            if cell["cell_type"] == "code":
                code_text += "".join(cell["source"]) + "\n"

        fungsi_wajib = [
            "jalankan_uji_asap",
            "jalankan_pralatih_smokeviz",
            "jalankan_skenario_a",
            "jalankan_finetune_b",
            "jalankan_evaluasi_c_zeroshot",
            "agregasi_dan_simpan_evaluasi_mosaik",
            "periksa_kelengkapan_hasil",
        ]

        for fn in fungsi_wajib:
            self.assertIn(
                fn,
                code_text,
                f"Notebook Colab TIDAK memanggil fungsi wajib '{fn}'!"
            )


if __name__ == "__main__":
    unittest.main()
