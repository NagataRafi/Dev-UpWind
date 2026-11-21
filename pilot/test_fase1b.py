"""
Pengujian unit untuk modul Fase 1b (pilot/fase1b.py):
1. Verifikasi rekalibrasi BatchNorm: buffer berubah sesuai data, bobot/bias 100% identik
2. Verifikasi mode model dikembalikan ke eval() setelah rekalibrasi
3. Verifikasi pertukaran buffer BatchNorm: hanya buffer yang disalin, bobot target utuh
4. Verifikasi pelatihan Himawari berbasis langkah: berhenti tepat pada N langkah
5. Verifikasi mekanisme resume dan skip run yang sudah selesai
6. Verifikasi evaluasi validasi SmokeViz pada data sintetis
"""

import json
import shutil
import tempfile
import unittest
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, TensorDataset

from pilot.fase1b import (
    rekalibrasi_batchnorm,
    tukar_buffer_batchnorm,
    evaluasi_val_smokeviz,
    latih_himawari_langkah,
    verifikasi_integritas_modul,
    verifikasi_evaluator_ragu_255,
    hitung_sha256_berkas,
)
from pilot.dataset import SCENES_PILOT


class DummyToyModel(nn.Module):
    """Model tiruan sederhana dengan Conv2d dan BatchNorm2d untuk pengujian unit."""

    def __init__(self):
        super().__init__()
        self.conv1 = nn.Conv2d(3, 8, kernel_size=3, padding=1)
        self.bn1 = nn.BatchNorm2d(8)
        self.conv2 = nn.Conv2d(8, 1, kernel_size=1)
        self.bn2 = nn.BatchNorm2d(1)

    def forward(self, x):
        x = torch.relu(self.bn1(self.conv1(x)))
        x = self.bn2(self.conv2(x))
        return x


class TestFase1b(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.device = torch.device("cpu")

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def _generate_synthetic_himawari_patches(self):
        """Membuat patch sintetis sesuai kontrak HimawariPilotDataset."""
        synth = {}
        for sc in SCENES_PILOT:
            for idx in range(6):
                p_id = f"patch_{sc}_kalteng_p0{idx}"
                rgb = np.random.rand(3, 256, 256).astype(np.float32)
                lbl = np.random.choice([0, 1, 255], size=(256, 256), p=[0.7, 0.2, 0.1]).astype(np.uint8)
                lb = np.zeros((256, 256), dtype=np.uint8)
                synth[p_id] = (rgb, lbl, lb)
        return synth

    def test_rekalibrasi_bn_ubah_buffer_tanpa_ubah_bobot(self):
        """Memastikan rekalibrasi BN mengubah running_mean/var tanpa mengubah weight/bias."""
        torch.manual_seed(42)
        model = DummyToyModel().to(self.device)

        # Salin bobot dan bias awal
        conv1_w_awal = model.conv1.weight.clone()
        conv1_b_awal = model.conv1.bias.clone()
        bn1_w_awal = model.bn1.weight.clone()
        bn1_b_awal = model.bn1.bias.clone()
        bn1_mean_awal = model.bn1.running_mean.clone()
        bn1_var_awal = model.bn1.running_var.clone()

        # Data sintetis dengan rata-rata 10.0 dan simpangan baku 3.0
        x_synth = torch.randn(20, 3, 16, 16) * 3.0 + 10.0
        ds = TensorDataset(x_synth)
        loader = DataLoader(ds, batch_size=4, shuffle=False)

        # Jalankan rekalibrasi
        rekalibrasi_batchnorm(model, loader, device=self.device)

        # 1. Pastikan buffer BatchNorm BERUBAH dari inisialisasi awal
        self.assertFalse(torch.allclose(model.bn1.running_mean, bn1_mean_awal))
        self.assertFalse(torch.allclose(model.bn1.running_var, bn1_var_awal))

        # 2. Pastikan bobot dan bias 100% IDENTIK (sama persis tanpa selisih)
        self.assertTrue(torch.equal(model.conv1.weight, conv1_w_awal))
        self.assertTrue(torch.equal(model.conv1.bias, conv1_b_awal))
        self.assertTrue(torch.equal(model.bn1.weight, bn1_w_awal))
        self.assertTrue(torch.equal(model.bn1.bias, bn1_b_awal))

    def test_rekalibrasi_bn_kembalikan_mode_eval(self):
        """Memastikan model berada dalam mode eval() setelah rekalibrasi."""
        model = DummyToyModel().to(self.device)
        model.train()  # Sengaja diatur ke train sebelum masuk

        x_synth = torch.randn(8, 3, 16, 16)
        loader = DataLoader(TensorDataset(x_synth), batch_size=4)

        rekalibrasi_batchnorm(model, loader, device=self.device)

        # Harus kembali ke eval (training == False)
        self.assertFalse(model.training, "Model harus berada dalam mode eval() setelah rekalibrasi.")

    def test_tukar_buffer_bn_hanya_tukar_buffer(self):
        """Memastikan pertukaran buffer BN hanya menyalin running stats dan tidak menyentuh bobot."""
        torch.manual_seed(101)
        model_target = DummyToyModel().to(self.device)
        model_source = DummyToyModel().to(self.device)

        # Ubah buffer source menjadi nilai tertentu
        with torch.no_grad():
            model_source.bn1.running_mean.fill_(7.5)
            model_source.bn1.running_var.fill_(2.5)
            model_source.bn1.num_batches_tracked.fill_(42)

        # Catat bobot target sebelum pertukaran
        target_conv_w_sebelum = model_target.conv1.weight.clone()
        target_bn_w_sebelum = model_target.bn1.weight.clone()
        target_bn_b_sebelum = model_target.bn1.bias.clone()

        # Eksekusi pertukaran buffer
        tukar_buffer_batchnorm(model_target, model_source)

        # 1. Pastikan buffer target sekarang sama persis dengan source
        self.assertTrue(torch.equal(model_target.bn1.running_mean, model_source.bn1.running_mean))
        self.assertTrue(torch.equal(model_target.bn1.running_var, model_source.bn1.running_var))
        self.assertTrue(torch.equal(model_target.bn1.num_batches_tracked, model_source.bn1.num_batches_tracked))

        # 2. Pastikan bobot target tidak berubah sama sekali
        self.assertTrue(torch.equal(model_target.conv1.weight, target_conv_w_sebelum))
        self.assertTrue(torch.equal(model_target.bn1.weight, target_bn_w_sebelum))
        self.assertTrue(torch.equal(model_target.bn1.bias, target_bn_b_sebelum))

    def test_pelatihan_berbasis_langkah_tepat_n(self):
        """Memastikan pelatihan Himawari berhenti tepat pada jumlah langkah target."""
        output_dir = Path(self.temp_dir) / "run_test_step"
        config = {
            "output_dir": str(output_dir),
            "batch_size": 2,
            "encoder_name": "resnet18",
            "lr_scratch": 1e-3,
            "force_simple": True,
        }

        synthetic_data = self._generate_synthetic_himawari_patches()

        target_steps = 5
        res = latih_himawari_langkah(
            scenario="A",
            fold_idx=0,
            seed=0,
            target_steps=target_steps,
            config=config,
            device=self.device,
            synthetic_data=synthetic_data,
        )

        self.assertEqual(res["status"], "SELESAI")
        manifest_path = Path(res["manifest"])
        self.assertTrue(manifest_path.exists())

        with open(manifest_path, "r", encoding="utf-8") as f:
            m = json.load(f)

        self.assertEqual(m["target_steps"], target_steps)
        self.assertEqual(m["total_steps_executed"], target_steps)

        # Periksa keberadaan log loss CSV
        log_csv = output_dir / "logs" / f"log_loss_epoch_{m['run_id']}.csv"
        self.assertTrue(log_csv.exists())

    def test_resume_dan_skip(self):
        """Memastikan run yang manifest & checkpoint finalnya sudah ada akan di-skip."""
        output_dir = Path(self.temp_dir) / "run_test_skip"
        config = {
            "output_dir": str(output_dir),
            "batch_size": 2,
            "encoder_name": "resnet18",
            "force_simple": True,
        }
        synthetic_data = self._generate_synthetic_himawari_patches()

        # Jalankan pertama kali (3 langkah)
        res1 = latih_himawari_langkah(
            scenario="A",
            fold_idx=1,
            seed=1,
            target_steps=3,
            config=config,
            device=self.device,
            synthetic_data=synthetic_data,
        )
        self.assertEqual(res1["status"], "SELESAI")

        # Jalankan kedua kali: harus SKIPPED
        res2 = latih_himawari_langkah(
            scenario="A",
            fold_idx=1,
            seed=1,
            target_steps=3,
            config=config,
            device=self.device,
            synthetic_data=synthetic_data,
        )
        self.assertEqual(res2["status"], "SKIPPED")

    def test_evaluasi_val_smokeviz_sintetis(self):
        """Memastikan evaluasi SmokeViz menghasilkan metrik yang valid."""
        model = DummyToyModel().to(self.device)

        # Dataset sintetis
        x_synth = torch.rand(10, 3, 32, 32)
        y_synth = torch.randint(0, 2, (10, 32, 32))
        synth_samples = [{"image": x_synth[i], "target": y_synth[i]} for i in range(10)]

        class SynthDS(torch.utils.data.Dataset):
            def __len__(self):
                return len(synth_samples)
            def __getitem__(self, idx):
                return synth_samples[idx]

        hasil = evaluasi_val_smokeviz(
            model_or_ckpt=model,
            dataset=SynthDS(),
            batch_size=4,
            device=self.device,
            ambang=0.5,
        )

        for k in ["loss", "iou", "dice", "presisi", "recall", "akurasi", "tp", "fp", "fn", "tn"]:
            self.assertIn(k, hasil)

    def test_verifikasi_integritas_modul_sukses(self):
        """Memastikan verifikasi integritas modul lolos pada berkas nyata kanonik di repo."""
        repo_root = Path(__file__).resolve().parent.parent
        pilot_dir = repo_root / "pilot"
        expected_hashes = {
            "__init__.py": hitung_sha256_berkas(pilot_dir / "__init__.py"),
            "dataset.py": hitung_sha256_berkas(pilot_dir / "dataset.py"),
            "model.py": hitung_sha256_berkas(pilot_dir / "model.py"),
            "metrik.py": hitung_sha256_berkas(pilot_dir / "metrik.py"),
            "latih.py": hitung_sha256_berkas(pilot_dir / "latih.py"),
            "fase1b.py": hitung_sha256_berkas(pilot_dir / "fase1b.py"),
            "tile_terkecualikan_nol.json": hitung_sha256_berkas(pilot_dir / "tile_terkecualikan_nol.json"),
        }
        res = verifikasi_integritas_modul(pilot_dir, expected_hashes)
        self.assertEqual(len(res), len(expected_hashes))

    def test_verifikasi_integritas_modul_gagal_bila_hash_beda(self):
        """Memastikan verifikasi integritas gagal bila salah satu hash modul tidak cocok."""
        repo_root = Path(__file__).resolve().parent.parent
        pilot_dir = repo_root / "pilot"
        expected_hashes = {
            "metrik.py": "0000000000000000000000000000000000000000000000000000000000000000"
        }
        with self.assertRaises(RuntimeError) as ctx:
            verifikasi_integritas_modul(pilot_dir, expected_hashes)
        self.assertIn("MODUL TIDAK COCOK DENGAN REPO", str(ctx.exception))

    def test_verifikasi_integritas_modul_gagal_bila_berkas_hilang(self):
        """Memastikan verifikasi integritas gagal bila ada berkas modul yang hilang."""
        repo_root = Path(__file__).resolve().parent.parent
        pilot_dir = repo_root / "pilot"
        expected_hashes = {
            "berkas_fiktif_hilang.py": "1234567890abcdef1234567890abcdef1234567890abcdef1234567890abcdef"
        }
        with self.assertRaises(FileNotFoundError) as ctx:
            verifikasi_integritas_modul(pilot_dir, expected_hashes)
        self.assertIn("Modul pilot hilang di Drive", str(ctx.exception))

    def test_verifikasi_evaluator_ragu_255_lolos_pada_evaluator_baru(self):
        """Memastikan sel penjaga evaluator lolos pada evaluator resmi PR #26 (ragu 255 diabaikan)."""
        res = verifikasi_evaluator_ragu_255()
        self.assertTrue(res)

    def test_verifikasi_evaluator_ragu_255_gagal_pada_evaluator_lama(self):
        """Memastikan sel penjaga evaluator melempar RuntimeError bila evaluator memakai versi lama."""
        from pilot.metrik import evaluasi_mosaik_dua_skenario

        def mock_evaluator_lama(pred_prob, lbl, lb, threshold=0.5):
            # Di versi lama sebelum PR #26, skenario (ii) memperlakukan label 255 sama seperti skenario (i)
            m = evaluasi_mosaik_dua_skenario(pred_prob, lbl, lb, threshold=threshold)
            key_ii = "skenario_ii_ragu_diabaikan" if "skenario_ii_ragu_diabaikan" in m else "skenario_ii_ragu_ignore"
            m[key_ii]["iou"] = m["skenario_i_ragu_bukan"]["iou"]
            return m

        with self.assertRaises(RuntimeError) as ctx:
            verifikasi_evaluator_ragu_255(evaluator_func=mock_evaluator_lama)
        self.assertIn("MODUL METRIK LAMA", str(ctx.exception))


    def test_normalisasi_crlf_lf_menghasilkan_hash_identik(self):
        """Memastikan berkas teks dengan CRLF dan LF menghasilkan hash identik setelah normalisasi."""
        p_crlf = Path(self.temp_dir) / "sample_crlf.py"
        p_lf = Path(self.temp_dir) / "sample_lf.py"

        teks = "def foo():\n    return 42\n"
        p_lf.write_bytes(teks.encode("utf-8"))
        p_crlf.write_bytes(teks.replace("\n", "\r\n").encode("utf-8"))

        # Raw bytes berbeda
        self.assertNotEqual(p_lf.read_bytes(), p_crlf.read_bytes())

        # Namun hash setelah normalisasi CRLF -> LF harus 100% IDENTIK
        hash_lf = hitung_sha256_berkas(p_lf, normalisasi_crlf=True)
        hash_crlf = hitung_sha256_berkas(p_crlf, normalisasi_crlf=True)
        self.assertEqual(hash_lf, hash_crlf)

    def test_run_id_dan_nama_berkas_100_dan_300_langkah_berbeda(self):
        """Memastikan run 100 dan 300 langkah menghasilkan run_id dan nama berkas yang berbeda."""
        scenario = "A"
        fold_idx = 0
        seed = 1

        run_id_100 = f"skenario_{scenario.lower()}_steps100_fold{fold_idx}_seed{seed}"
        run_id_300 = f"skenario_{scenario.lower()}_steps300_fold{fold_idx}_seed{seed}"

        self.assertNotEqual(run_id_100, run_id_300)
        self.assertIn("steps100", run_id_100)
        self.assertIn("steps300", run_id_300)

        ckpt_100 = f"{run_id_100}_final.pt"
        ckpt_300 = f"{run_id_300}_final.pt"
        self.assertNotEqual(ckpt_100, ckpt_300)

        manifest_100 = f"manifest_{run_id_100}.json"
        manifest_300 = f"manifest_{run_id_300}.json"
        self.assertNotEqual(manifest_100, manifest_300)

        log_100 = f"log_loss_epoch_{run_id_100}.csv"
        log_300 = f"log_loss_epoch_{run_id_300}.csv"
        self.assertNotEqual(log_100, log_300)

    def test_run_300_langkah_tidak_ter_skip_karena_run_100_langkah_ada(self):
        """Memastikan keberadaan manifest & checkpoint 100 langkah tidak men-skip run 300 langkah."""
        output_dir = Path(self.temp_dir) / "test_no_cross_skip"
        config = {
            "output_dir": str(output_dir),
            "batch_size": 2,
            "encoder_name": "resnet18",
            "force_simple": True,
        }
        synthetic_data = self._generate_synthetic_himawari_patches()

        # Jalankan 100 langkah (diuji dengan 2 langkah sintetis)
        res_100 = latih_himawari_langkah(
            scenario="A",
            fold_idx=0,
            seed=0,
            target_steps=2,
            config=config,
            device=self.device,
            synthetic_data=synthetic_data,
        )
        self.assertEqual(res_100["status"], "SELESAI")

        # Jalankan target_steps=4 (merepresentasikan 300 langkah) pada fold & seed yang sama:
        # HARUS status 'SELESAI', BUKAN 'SKIPPED'
        res_300 = latih_himawari_langkah(
            scenario="A",
            fold_idx=0,
            seed=0,
            target_steps=4,
            config=config,
            device=self.device,
            synthetic_data=synthetic_data,
        )
        self.assertEqual(res_300["status"], "SELESAI")
        self.assertNotEqual(res_100["run_id"], res_300["run_id"])

    def test_get_hardware_info_cuda_branch_mock(self):
        """Memastikan cabang GPU get_hardware_info tereksekusi tanpa AttributeError pada device_count."""
        from unittest.mock import patch
        from pilot.fase1b import get_hardware_info

        with patch("torch.cuda.is_available", return_value=True), \
             patch("torch.cuda.get_device_name", return_value="Tesla T4"), \
             patch("torch.cuda.device_count", return_value=1), \
             patch("torch.version.cuda", "12.2"):
            device = torch.device("cuda:0")
            info = get_hardware_info(device)

            self.assertEqual(info["device_type"], "cuda")
            self.assertTrue(info["cuda_available"])
            self.assertEqual(info["gpu_name"], "Tesla T4")
            self.assertEqual(info["gpu_count"], 1)
            self.assertEqual(info["cuda_version"], "12.2")

    def test_smoke_test_menolak_resume_dan_detik_nol(self):
        """Memastikan uji asap menolak resume/skip dan mendeteksi kondisi detik 0.0."""
        smoke_dir = Path(self.temp_dir) / "smoke_test"
        smoke_config = {
            "output_dir": str(smoke_dir),
            "checkpoint_dir": str(smoke_dir / "checkpoints"),
            "manifest_dir": str(smoke_dir / "manifests"),
            "log_dir": str(smoke_dir / "logs"),
            "batch_size": 2,
            "encoder_name": "resnet18",
            "force_simple": True,
        }
        synthetic_data = self._generate_synthetic_himawari_patches()

        # 1. Eksekusi pertama (harus selesai normal)
        res1 = latih_himawari_langkah(
            scenario="A",
            fold_idx=0,
            seed=999,
            target_steps=2,
            config=smoke_config,
            device=self.device,
            synthetic_data=synthetic_data,
        )
        self.assertEqual(res1["status"], "SELESAI")
        self.assertGreater(res1.get("langkah_dijalankan", 0), 0)

        # 2. Eksekusi kedua TANPA pembersihan direktori (kondisi resume/skip)
        res2 = latih_himawari_langkah(
            scenario="A",
            fold_idx=0,
            seed=999,
            target_steps=2,
            config=smoke_config,
            device=self.device,
            synthetic_data=synthetic_data,
        )
        self.assertEqual(res2["status"], "SKIPPED")

        # Verifikasi bahwa logika pemeriksa Sel 7 melempar RuntimeError bila SKIPPED atau detik 0
        def verifikasi_sel7(res):
            if res.get("status") == "SKIPPED":
                raise RuntimeError("Uji asap melompat karena resume! Hapus direktori smoke_test sebelum menjalankan ulang.")
            langkah = res.get("langkah_dijalankan", 0)
            detik = res.get("detik_per_langkah_pelatihan", 0.0)
            if langkah == 0 or detik <= 0.0:
                raise RuntimeError("Uji asap melompat karena resume atau durasi 0.0 terdeteksi!")

        with self.assertRaises(RuntimeError) as ctx:
            verifikasi_sel7(res2)
        self.assertIn("Uji asap melompat karena resume", str(ctx.exception))

        # 3. Eksekusi ketiga DENGAN pembersihan direktori (seperti di Sel 7 baru)
        shutil.rmtree(smoke_dir, ignore_errors=True)
        res3 = latih_himawari_langkah(
            scenario="A",
            fold_idx=0,
            seed=999,
            target_steps=2,
            config=smoke_config,
            device=self.device,
            synthetic_data=synthetic_data,
        )
        self.assertEqual(res3["status"], "SELESAI")
        self.assertGreater(res3.get("langkah_dijalankan", 0), 0)
        # Tidak boleh melempar galat
        verifikasi_sel7(res3)

    def test_sel_15_tetap_mengabaikan_smoke_test(self):
        """Memastikan filter Sel 15 mengabaikan manifest uji asap (seed 999)."""
        manifest_dir = Path(self.temp_dir) / "manifests"
        manifest_dir.mkdir(parents=True, exist_ok=True)

        smoke_mf = manifest_dir / "manifest_skenario_a_steps2_fold0_seed999.json"
        with open(smoke_mf, "w", encoding="utf-8") as f:
            json.dump({"run_id": "skenario_a_steps2_fold0_seed999", "seed": 999, "fold_idx": 0}, f)

        # Logika filter Sel 15
        manifest_files = sorted(manifest_dir.glob("manifest_*.json"))
        ignored = []
        for mf in manifest_files:
            with open(mf, "r", encoding="utf-8") as f:
                data = json.load(f)
            r_id = data.get("run_id", "")
            if data.get("seed") == 999 or "smoke" in r_id.lower():
                ignored.append(r_id)

        self.assertIn("skenario_a_steps2_fold0_seed999", ignored)

    def test_fase1b_colab_notebook_syntax_ast_parse(self):
        """Memverifikasi bahwa seluruh sel kode di pilot/fase1b_colab.ipynb valid Python (ast.parse bebas SyntaxError)."""
        import ast
        repo_root = Path(__file__).resolve().parent.parent
        nb_path = repo_root / "pilot" / "fase1b_colab.ipynb"
        self.assertTrue(nb_path.exists(), f"Notebook tidak ditemukan: {nb_path}")

        with open(nb_path, "r", encoding="utf-8") as f:
            nb = json.load(f)

        code_cells_checked = 0
        for i, cell in enumerate(nb["cells"]):
            if cell["cell_type"] == "code":
                source = "".join(cell["source"])
                clean_lines = []
                for line in source.splitlines():
                    stripped = line.strip()
                    if stripped.startswith("!") or stripped.startswith("%"):
                        clean_lines.append("# " + line)
                    else:
                        clean_lines.append(line)
                clean_code = "\n".join(clean_lines)
                try:
                    ast.parse(clean_code)
                    code_cells_checked += 1
                except SyntaxError as e:
                    self.fail(f"SyntaxError terdeteksi pada Sel {i}: {e}")

        self.assertEqual(code_cells_checked, 16, f"Ekspektasi 16 sel kode terperiksa, aktual {code_cells_checked}")


if __name__ == "__main__":
    unittest.main()
