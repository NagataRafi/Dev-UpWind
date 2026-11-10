"""
Generator berkas notebook Google Colab untuk Pilot Upwind (Fase P3b).
Menghasilkan pilot_colab.ipynb yang modular, mandiri, dan siap dieksekusi secara nyata:
- Sel 0 : Markdown Dokumentasi & Protokol Resmi
- Sel 1 : Diagnostik Lingkungan, Versi Pustaka, & GPU
- Sel 2 : Pemasangan Google Drive & Penyiapan Folder
- Sel 3 : Instalasi segmentation-models-pytorch
- Sel 4 : Konfigurasi Hiperparameter Patokan
- Sel 5 : Impor Modul Fungsional Pilot
- Sel 6 : Sel Uji Asap di Colab (SMOKE_TEST=True, 1 fold, 1 seed, 1 epoch, ukur waktu)
- Sel 7 : Pralatih SmokeViz (Skenario B, 3 seed, checkpoint & resume)
- Sel 8 : Skenario A (Baseline LOEO dari nol, 3 fold x 3 seed = 9 run)
- Sel 9 : Skenario B Fine-tune (3 fold x 3 seed = 9 run, bobot SmokeViz)
- Sel 10: Skenario C Zero-shot (3 seed x 3 adegan, tanpa pelatihan)
- Sel 11: Agregasi Evaluasi Mosaik Dua Skenario (simpan evaluasi_mosaik.json)
- Sel 12: Pemeriksaan Kelengkapan Hasil (assert 21 run + 3 zero-shot)
"""

import json
from pathlib import Path


def generate_colab_notebook(output_path: Path) -> Path:
    cells = [
        {
            "cell_type": "markdown",
            "metadata": {},
            "source": [
                "# Pilot Colab Upwind: Pelatihan Model Segmentasi Asap (Fase P3b)\n",
                "\n",
                "Notebook ini disiapkan secara modular dan mandiri (*self-contained*) untuk eksperimen pilot Colab:\n",
                "- **Skenario A**: Pelatihan dari nol (*from scratch*, `encoder_weights=None`) pada dataset RGB Himawari-8/9 (LOEO 3 fold x 3 seed = 9 run).\n",
                "- **Skenario B**: Pralatih pada SmokeViz (GOES ABI True Color, `encoder_weights=None`, 3 seed) lalu fine-tune pada Himawari (LOEO 3 fold x 3 seed = 9 run).\n",
                "- **Skenario C**: Zero-shot inferensi dari model SmokeViz langsung ke Himawari (ambang tetap 0.5 tanpa penyetelan).\n",
                "\n",
                "**Aturan Keras Eksekusi:**\n",
                "1. Gunakan satu akun Google resmi yang ditentukan pemilik (tanpa trik multi-akun atau keep-alive).\n",
                "2. Jalankan sel berurutan. Sel 6 (uji asap) menguji fungsionalitas dan mencatat waktu nyata sebelum menjalankan sel penuh.\n",
                "3. Checkpoint disimpan otomatis tiap epoch ke Google Drive dengan fitur resume otomatis bila sesi terputus.\n",
                "4. Dilarang mendistribusikan data mentah maupun bobot terlatih SmokeViz ke pihak luar / publik."
            ]
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": [
                "# 1. Diagnostik Lingkungan, Versi Pustaka, & Ruang Google Drive\n",
                "import os\n",
                "import sys\n",
                "import shutil\n",
                "import json\n",
                "import time\n",
                "from datetime import datetime\n",
                "import torch\n",
                "try:\n",
                "    import torchvision\n",
                "    tv_version = torchvision.__version__\n",
                "except ImportError:\n",
                "    tv_version = 'tersedia bawaan di Colab'\n",
                "import PIL\n",
                "import numpy as np\n",
                "\n",
                "print('=== DIAGNOSTIK LINGKUNGAN PERANGKAT KERAS ===')\n",
                "print(f'PyTorch Version     : {torch.__version__}')\n",
                "print(f'Torchvision Version : {tv_version}')\n",
                "print(f'Pillow Version      : {PIL.__version__}')\n",
                "print(f'NumPy Version       : {np.__version__}')\n",
                "print(f'CUDA Available      : {torch.cuda.is_available()}')\n",
                "if torch.cuda.is_available():\n",
                "    print(f'GPU Device Name     : {torch.cuda.get_device_name(0)}')\n",
                "    print(f'GPU Device Count    : {torch.cuda.device_count()}')\n",
                "    !nvidia-smi\n",
                "else:\n",
                "    print('PERINGATAN: CUDA tidak aktif, berjalan pada CPU!')\n",
                "\n",
                "# Periksa ruang penyimpanan Google Drive\n",
                "drive_path = '/content/drive'\n",
                "if os.path.exists(drive_path):\n",
                "    total, used, free = shutil.disk_usage(drive_path)\n",
                "    print(f'Google Drive Total  : {total / (1024**3):.2f} GB')\n",
                "    print(f'Google Drive Free   : {free / (1024**3):.2f} GB')\n",
                "else:\n",
                "    print('Drive belum di-mount. Akan dihubungkan pada sel berikutnya.')"
            ]
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": [
                "# 2. Pemasangan Google Drive & Penyiapan Jalur Direktori Proyek\n",
                "try:\n",
                "    from google.colab import drive\n",
                "    drive.mount('/content/drive')\n",
                "    PROJECT_DIR = '/content/drive/MyDrive/upwind_pilot'\n",
                "except ImportError:\n",
                "    PROJECT_DIR = './upwind_pilot'\n",
                "\n",
                "DATA_DIR = os.path.join(PROJECT_DIR, 'data')\n",
                "OUTPUT_DIR = os.path.join(PROJECT_DIR, 'output')\n",
                "CHECKPOINT_DIR = os.path.join(OUTPUT_DIR, 'checkpoints')\n",
                "LOG_DIR = os.path.join(OUTPUT_DIR, 'logs')\n",
                "MANIFEST_DIR = os.path.join(OUTPUT_DIR, 'manifests')\n",
                "\n",
                "for d in [DATA_DIR, OUTPUT_DIR, CHECKPOINT_DIR, LOG_DIR, MANIFEST_DIR]:\n",
                "    os.makedirs(d, exist_ok=True)\n",
                "\n",
                "if PROJECT_DIR not in sys.path:\n",
                "    sys.path.insert(0, PROJECT_DIR)\n",
                "\n",
                "print(f'Direktori Basis Proyek: {PROJECT_DIR}')"
            ]
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": [
                "# 3. Instalasi Dependensi Eksternal (segmentation_models_pytorch MIT)\n",
                "!pip install -q segmentation-models-pytorch"
            ]
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": [
                "# 4. Parameter Konfigurasi Patokan Protokol Pilot Upwind\n",
                "CONFIG = {\n",
                "    'seeds': [0, 1, 2],\n",
                "    'batch_size': 16,\n",
                "    'lr_scratch': 1e-3,\n",
                "    'lr_finetune': 1e-4,\n",
                "    'num_epochs': 20,\n",
                "    'encoder_name': 'resnet18',\n",
                "    'encoder_weights': None,      # Wajib None (tanpa bobot ImageNet) untuk SEMUA skenario\n",
                "    'manifest_label_hash': 'd5fa1260d3ea6d335485802592591718b23d143d33d5f5253f478d8b797cdc37',\n",
                "    'threshold': 0.5,             # Ambang tetap 0.5 (tanpa penyetelan ambang)\n",
                "    'project_dir': PROJECT_DIR,\n",
                "    'data_dir': DATA_DIR,\n",
                "    'output_dir': OUTPUT_DIR,\n",
                "    'checkpoint_dir': CHECKPOINT_DIR,\n",
                "    'log_dir': LOG_DIR,\n",
                "    'manifest_dir': MANIFEST_DIR,\n",
                "}\n",
                "print('Konfigurasi aktif:', json.dumps({k: str(v) for k, v in CONFIG.items()}, indent=2))"
            ]
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": [
                "# 5. Impor Modul Fungsional Pilot Upwind\n",
                "from pilot.dataset import HimawariPilotDataset, SmokeVizDataset, get_loeo_folds, SCENES_PILOT, SLICES_KALTENG\n",
                "from pilot.model import get_unet_model\n",
                "from pilot.metrik import evaluasi_mosaik_dua_skenario, rakit_mosaik_prediksi_460x640, rakit_mosaik_label_460x640\n",
                "from pilot.latih import (\n",
                "    BCEDiceLoss,\n",
                "    save_checkpoint,\n",
                "    load_checkpoint,\n",
                "    generate_run_manifest,\n",
                "    jalankan_uji_asap,\n",
                "    jalankan_pralatih_smokeviz,\n",
                "    jalankan_skenario_a,\n",
                "    jalankan_finetune_b,\n",
                "    jalankan_evaluasi_c_zeroshot,\n",
                "    agregasi_dan_simpan_evaluasi_mosaik,\n",
                "    periksa_kelengkapan_hasil,\n",
                ")\n",
                "\n",
                "device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')\n",
                "print(f'Modul pilot Upwind berhasil diimpor. Perangkat aktif: {device}')"
            ]
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": [
                "# 6. Sel Uji Asap di Colab (SMOKE_TEST=True, 1 fold, 1 seed, 1 epoch)\n",
                "# Menguji fungsionalitas pipeline dan mengukur durasi 1 epoch nyata sebelum pelatihan penuh\n",
                "print('Menjalankan uji asap...')\n",
                "hasil_smoke = jalankan_uji_asap(CONFIG, device)\n",
                "print(f\"Uji asap berhasil! Waktu terukur 1 epoch: {hasil_smoke['durasi_epoch']:.2f} detik.\")"
            ]
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": [
                "# 7. Skenario B: Pralatih U-Net ResNet18 pada SmokeViz (GOES ABI, 3 Seed)\n",
                "# Loop seed [0, 1, 2], simpan checkpoint per epoch, resume otomatis bila terputus\n",
                "smokeviz_dir = os.path.join(DATA_DIR, 'smokeviz_pack')\n",
                "hasil_pretrain = jalankan_pralatih_smokeviz(CONFIG, device, smokeviz_dir=smokeviz_dir)\n",
                "print('Pralatih SmokeViz tuntas untuk seluruh seed.')"
            ]
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": [
                "# 8. Skenario A: Pelatihan Mandiri dari Nol (Scratch) pada Himawari LOEO\n",
                "# Loop 3 fold x 3 seed = 9 run, simpan checkpoint per epoch, resume/skip, evaluasi mosaik\n",
                "label_dir = os.path.join(DATA_DIR, 'dataset_p3a_label_v1')\n",
                "fisik_dir = os.path.join(DATA_DIR, 'dataset_p3a_fisik_v3')\n",
                "hasil_a = jalankan_skenario_a(CONFIG, device, label_dir=label_dir, fisik_dir=fisik_dir)\n",
                "print('Skenario A selesai untuk seluruh lipatan dan seed.')"
            ]
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": [
                "# 9. Skenario B: Fine-tuning pada Himawari dengan Inisialisasi Bobot SmokeViz\n",
                "# Loop 3 fold x 3 seed = 9 run, memuat bobot dari seed pralatih yang sesuai\n",
                "label_dir = os.path.join(DATA_DIR, 'dataset_p3a_label_v1')\n",
                "fisik_dir = os.path.join(DATA_DIR, 'dataset_p3a_fisik_v3')\n",
                "hasil_b = jalankan_finetune_b(CONFIG, device, label_dir=label_dir, fisik_dir=fisik_dir)\n",
                "print('Skenario B Fine-tune selesai untuk seluruh lipatan dan seed.')"
            ]
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": [
                "# 10. Skenario C: Evaluasi Zero-shot Bobot SmokeViz pada Himawari (Tanpa Pelatihan)\n",
                "# Evaluasi langsung 3 seed pada seluruh 3 adegan uji Himawari\n",
                "label_dir = os.path.join(DATA_DIR, 'dataset_p3a_label_v1')\n",
                "fisik_dir = os.path.join(DATA_DIR, 'dataset_p3a_fisik_v3')\n",
                "hasil_c = jalankan_evaluasi_c_zeroshot(CONFIG, device, label_dir=label_dir, fisik_dir=fisik_dir)\n",
                "print('Skenario C Zero-shot selesai dievaluasi.')"
            ]
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": [
                "# 11. Agregasi Evaluasi Mosaik Dua Skenario & Pembuatan evaluasi_mosaik.json\n",
                "ringkasan_mosaik = agregasi_dan_simpan_evaluasi_mosaik(OUTPUT_DIR)\n",
                "print('Evaluasi mosaik berhasil dirangkum.')"
            ]
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": [
                "# 12. Pemeriksaan Kelengkapan Hasil (Assert Seluruh Berkas & Run Selesai)\n",
                "is_lengkap, berkas_hilang = periksa_kelengkapan_hasil(OUTPUT_DIR, CONFIG)\n",
                "if not is_lengkap:\n",
                "    print(f'PERINGATAN: Ada {len(berkas_hilang)} berkas yang belum tuntas.')\n",
                "else:\n",
                "    print('VERIFIKASI SUKSES: Seluruh 21 run pelatihan dan 3 evaluasi zero-shot tuntas 100%!')"
            ]
        }
    ]

    nb = {
        "cells": cells,
        "metadata": {
            "language_info": {
                "name": "python",
                "version": "3"
            }
        },
        "nbformat": 4,
        "nbformat_minor": 4
    }

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(nb, f, indent=1)

    print(f"Notebook Colab berhasil digenerasi di: {output_path}")
    return output_path


def main():
    repo_root = Path(__file__).resolve().parent.parent
    nb_path = repo_root / "pilot" / "pilot_colab.ipynb"
    generate_colab_notebook(nb_path)


if __name__ == "__main__":
    main()
