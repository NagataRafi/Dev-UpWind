"""
Generator deterministik untuk notebook pilot Colab Upwind (pilot/pilot_colab.ipynb).
Skrip ini membangun berkas notebook JSON tanpa dependensi eksternal,
memastikan notebook dapat direproduksi dan dilacak perubahannya melalui kode sumber Python.
"""

import json
from pathlib import Path


def build_notebook() -> dict:
    cells = [
        {
            "cell_type": "markdown",
            "metadata": {},
            "source": [
                "# Pilot Colab Upwind: Pelatihan Model Segmentasi Asap (Fase P3b)\n",
                "\n",
                "Notebook ini disiapkan secara modular dan mandiri (*self-contained*) untuk eksperimen pilot Colab:\n",
                "- **Skenario A**: Pelatihan dari nol (*from scratch*, `encoder_weights=None`) pada dataset RGB Himawari-8/9.\n",
                "- **Skenario B**: Pralatih pada SmokeViz (GOES ABI True Color, `encoder_weights=None`) lalu fine-tune pada Himawari.\n",
                "- **Skenario C**: Zero-shot inferensi dari model SmokeViz langsung ke Himawari (ambang tetap 0.5 tanpa penyetelan).\n",
                "\n",
                "**Aturan Keras Eksekusi:**\n",
                "1. Gunakan satu akun Google resmi yang ditentukan pemilik (tanpa trik multi-akun atau keep-alive).\n",
                "2. Jalankan seluruh sel dengan menu **Runtime > Run all**.\n",
                "3. Checkpoint disimpan otomatis tiap epoch ke Google Drive dengan fitur resume otomatis bila kuota/waktu terputus.\n",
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
                "import torchvision\n",
                "import PIL\n",
                "import numpy as np\n",
                "\n",
                "print('=== DIAGNOSTIK LINGKUNGAN PERANGKAT KERAS ===')\n",
                "print(f'PyTorch Version     : {torch.__version__}')\n",
                "print(f'Torchvision Version : {torchvision.__version__}')\n",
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
                "CHECKPOINT_DIR = os.path.join(PROJECT_DIR, 'checkpoints')\n",
                "\n",
                "for d in [DATA_DIR, OUTPUT_DIR, CHECKPOINT_DIR]:\n",
                "    os.makedirs(d, exist_ok=True)\n",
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
                "    'scenario': 'A',              # 'A' (Scratch), 'B' (Fine-tune SmokeViz), 'C' (Zero-shot)\n",
                "    'fold': 0,                    # 0 (Uji 2019-09-05), 1 (Uji 2019-09-14), 2 (Uji 2026-10-23)\n",
                "    'seeds': [0, 1, 2],\n",
                "    'batch_size': 16,\n",
                "    'lr_scratch': 1e-3,\n",
                "    'lr_finetune': 1e-4,\n",
                "    'num_epochs': 20,\n",
                "    'encoder_name': 'resnet18',\n",
                "    'encoder_weights': None,      # Wajib None (tanpa bobot ImageNet) untuk SEMUA skenario\n",
                "    'manifest_label_hash': 'd5fa1260d3ea6d335485802592591718b23d143d33d5f5253f478d8b797cdc37',\n",
                "    'threshold': 0.5,             # Ambang tetap 0.5 (tanpa penyetelan ambang)\n",
                "}\n",
                "print('Konfigurasi aktif:', json.dumps(CONFIG, indent=2))"
            ]
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": [
                "# 5. Impor Modul Pilot Upwind\n",
                "from pilot.dataset import HimawariPilotDataset, SmokeVizDataset, get_loeo_folds, SCENES_PILOT, SLICES_KALTENG\n",
                "from pilot.model import get_unet_model\n",
                "from pilot.metrik import evaluasi_mosaik_dua_skenario, rakit_mosaik_prediksi_460x640, rakit_mosaik_label_460x640\n",
                "from pilot.latih import BCEDiceLoss, save_checkpoint, load_checkpoint, generate_run_manifest\n",
                "print('Modul pilot Upwind berhasil diimpor.')"
            ]
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": [
                "# 6. Alur Pelatihan / Eksekusi Eksperimen per Seed dengan Resume Checkpoint\n",
                "device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')\n",
                "print(f'Menggunakan perangkat: {device}')\n",
                "\n",
                "# Catatan: Eksekusi nyata dilakukan saat Fase 1 dimulai oleh instruksi pemilik proyek.\n",
                "print('Paket pilot Fase 0 siap. Menunggu perintah resmi pemilik proyek untuk memulai pelatihan Fase 1.')"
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
    return nb


def main():
    repo_root = Path(__file__).resolve().parent.parent
    nb_path = repo_root / "pilot" / "pilot_colab.ipynb"
    nb = build_notebook()
    with open(nb_path, "w", encoding="utf-8") as f:
        json.dump(nb, f, indent=1)
    print(f"Notebook berhasil dibuat secara deterministik di: {nb_path}")


if __name__ == "__main__":
    main()
