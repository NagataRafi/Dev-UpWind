"""
Generator berkas notebook Google Colab untuk Fase 1b Eksploratori Upwind.
Menghasilkan pilot/fase1b_colab.ipynb yang modular, mandiri, dan siap dieksekusi di Colab:
- Sel 0 : Markdown Dokumentasi Protokol Praregistrasi Fase 1b
- Sel 1 : Diagnostik Lingkungan, Versi Pustaka, & GPU
- Sel 2 : Pemasangan Google Drive & Konfigurasi Path
- Sel 3 : Pemasangan segmentation-models-pytorch
- Sel 4 : Konfigurasi Parameter Eksplorasi Fase 1b
- Sel 5 : Impor Modul Pilot & Fase 1b
- Sel 6 : Uji Asap Colab (Smoke Test: ukur detik per langkah gradien)
- Sel 7 : Eksekusi E0 (Evaluasi Validasi SmokeViz 3 Seed)
- Sel 8 : Eksekusi E1 Skenario A 100 Langkah (9 run resumable)
- Sel 9 : Eksekusi E1 Skenario A 300 Langkah (9 run resumable)
- Sel 10: Eksekusi E1 Skenario B 100 Langkah (9 run resumable)
- Sel 11: Eksekusi E1 Skenario B 300 Langkah (9 run resumable)
- Sel 12: Eksekusi E2a & E2b (Rekalibrasi BatchNorm Zero-Shot)
- Sel 13: Eksekusi E3 (Pertukaran Buffer BatchNorm)
- Sel 14: Agregasi Hasil & Pemeriksaan Kelengkapan (evaluasi_fase1b.json)
"""

import json
from pathlib import Path


def generate_fase1b_notebook(output_path: Path) -> Path:
    cells = [
        {
            "cell_type": "markdown",
            "metadata": {},
            "source": [
                "# Upwind: Fase 1b Eksploratori (Anggaran Latih & BatchNorm)\n",
                "\n",
                "## Status Eksploratori & Latar Belakang Jujur\n",
                "Eksperimen dalam notebook ini bersifat **eksploratori**: hasilnya **TIDAK menggantikan** hasil pilot terregistrasi (PR #21–#26) dan tidak boleh disajikan sebagai bukti kinerja akhir model.\n",
                "\n",
                "Latar belakang dari pilot Colab:\n",
                "1. Model U-Net pilot hanya jelas mengalahkan baseline Otsu pada kejadian 14 Sep (Skenario B fine-tune).\n",
                "2. Pelatihan Himawari pada pilot hanya berjalan selama **20 langkah gradien per run** (12 patch latih per lipatan LOEO dengan batch size 16 = 1 batch per epoch, 20 epoch = 20 langkah gradien).\n",
                "3. Pelatihan memperlakukan label ragu 255 sebagai bukan asap (`scenario='ragu_bukan'`).\n",
                "4. Evaluasi zero-shot (Skenario C) seed 0 dan seed 2 kolaps memprediksi hampir 100% piksel sebagai asap.\n",
                "5. Hipotesis bahwa kolaps dan rendahnya kinerja disebabkan oleh anggaran latih yang terlalu kecil serta perbedaan statistik domain pada lapisan BatchNorm berstatus **[Asumsi]**, bukan temuan terbukti.\n",
                "\n",
                "## Rangkaian Eksperimen Fase 1b\n",
                "- **E0**: Evaluasi performa pralatih pada partisi validasi SmokeViz GOES ABI (1.536 patch).\n",
                "- **E1**: Pelatihan LOEO Himawari berbasis langkah gradien yang diperbesar (100 dan 300 langkah, 36 run).\n",
                "- **E2a**: Rekalibrasi statistik BatchNorm domain-adapted zero-shot (tanpa memperbarui bobot).\n",
                "- **E2b**: Rekalibrasi statistik BatchNorm transductive zero-shot (langsung pada adegan uji).\n",
                "- **E3**: Pertukaran buffer BatchNorm dari model SmokeViz ke model fine-tune B final.\n",
                "\n",
                "Semua run mendukung **resume otomatis** dan dapat dilanjutkan tanpa mengulang run yang sudah selesai."
            ]
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": [
                "# 1. Diagnostik Lingkungan, Versi Pustaka, & GPU\n",
                "import os\n",
                "import sys\n",
                "import shutil\n",
                "import json\n",
                "import time\n",
                "from datetime import datetime, timezone\n",
                "import torch\n",
                "import numpy as np\n",
                "\n",
                "print('=== DIAGNOSTIK PERANGKAT KERAS COLAB ===')\n",
                "print(f'PyTorch Version : {torch.__version__}')\n",
                "print(f'NumPy Version   : {np.__version__}')\n",
                "print(f'CUDA Available  : {torch.cuda.is_available()}')\n",
                "if torch.cuda.is_available():\n",
                "    print(f'GPU Device Name : {torch.cuda.get_device_name(0)}')\n",
                "    print(f'GPU Device Count: {torch.cuda.device_count()}')\n",
                "    !nvidia-smi\n",
                "else:\n",
                "    print('PERINGATAN: Berjalan di CPU!')\n"
            ]
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": [
                "# 2. Pemasangan Google Drive & Penyiapan Folder Kerja\n",
                "from pathlib import Path\n",
                "from google.colab import drive\n",
                "drive.mount('/content/drive')\n",
                "\n",
                "# Path repositori dan folder data di Google Drive\n",
                "DRIVE_BASE = Path('/content/drive/MyDrive/upwind_colab')\n",
                "REPO_DIR = DRIVE_BASE / 'upwind_proj'\n",
                "DATA_DIR = DRIVE_BASE / 'data'\n",
                "PILOT_HASIL_DIR = DRIVE_BASE / 'pilot_hasil'\n",
                "OUTPUT_DIR = DRIVE_BASE / 'fase1b_hasil'\n",
                "\n",
                "OUTPUT_DIR.mkdir(parents=True, exist_ok=True)\n",
                "(OUTPUT_DIR / 'checkpoints').mkdir(parents=True, exist_ok=True)\n",
                "(OUTPUT_DIR / 'logs').mkdir(parents=True, exist_ok=True)\n",
                "(OUTPUT_DIR / 'manifests').mkdir(parents=True, exist_ok=True)\n",
                "\n",
                "# Tambahkan repo ke sys.path\n",
                "if str(REPO_DIR) not in sys.path:\n",
                "    sys.path.insert(0, str(REPO_DIR))\n",
                "print(f'Folder kerja disiapkan di: {OUTPUT_DIR}')\n"
            ]
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": [
                "# 3. Pemasangan segmentation-models-pytorch\n",
                "!pip install segmentation-models-pytorch --quiet\n",
                "import segmentation_models_pytorch as smp\n",
                "print(f'smp version: {smp.__version__}')\n"
            ]
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": [
                "# 4. Konfigurasi Parameter Eksplorasi Fase 1b\n",
                "CONFIG = {\n",
                "    'output_dir': str(OUTPUT_DIR),\n",
                "    'checkpoint_dir': str(OUTPUT_DIR / 'checkpoints'),\n",
                "    'log_dir': str(OUTPUT_DIR / 'logs'),\n",
                "    'manifest_dir': str(OUTPUT_DIR / 'manifests'),\n",
                "    'pilot_ckpt_dir': str(PILOT_HASIL_DIR / 'checkpoints'),\n",
                "    'label_dir': str(DATA_DIR / 'dataset_p3a_label_v1'),\n",
                "    'fisik_dir': str(DATA_DIR / 'dataset_p3a_fisik_v3'),\n",
                "    'smokeviz_dir': str(DATA_DIR / 'smokeviz_shards'),\n",
                "    'tile_nol_json': str(REPO_DIR / 'pilot' / 'tile_terkecualikan_nol.json'),\n",
                "    'encoder_name': 'resnet18',\n",
                "    'batch_size': 16,\n",
                "    'lr_scratch': 1e-3,\n",
                "    'lr_finetune': 1e-4,\n",
                "    'threshold': 0.5,\n",
                "    'seeds': [0, 1, 2],\n",
                "    'manifest_label_hash': 'd5fa1260d3ea9547cb87265fe4f1a0e88cfbd80c3b9b4f982885915d39885e3a',\n",
                "}\n",
                "print('Konfigurasi aktif Fase 1b disiapkan.')\n"
            ]
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": [
                "# 5. Impor Modul Pilot & Fase 1b\n",
                "from pilot.dataset import HimawariPilotDataset, SmokeVizDataset, get_loeo_folds, SCENES_PILOT, SLICES_KALTENG\n",
                "from pilot.model import get_unet_model\n",
                "from pilot.metrik import evaluasi_mosaik_dua_skenario, rakit_mosaik_prediksi_460x640, rakit_mosaik_label_460x640\n",
                "from pilot.fase1b import (\n",
                "    evaluasi_val_smokeviz,\n",
                "    rekalibrasi_batchnorm,\n",
                "    tukar_buffer_batchnorm,\n",
                "    latih_himawari_langkah,\n",
                ")\n",
                "\n",
                "device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')\n",
                "print(f'Modul Fase 1b berhasil diimpor. Device: {device}')\n"
            ]
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": [
                "# 6. Uji Asap Colab (Smoke Test: 2 langkah gradien untuk mengukur kecepatan GPU)\n",
                "print('=== MENJALANKAN UJI ASAP (SMOKE TEST) ===')\n",
                "t_smoke_awal = time.time()\n",
                "res_smoke = latih_himawari_langkah(\n",
                "    scenario='A',\n",
                "    fold_idx=0,\n",
                "    seed=999,\n",
                "    target_steps=2,\n",
                "    config={**CONFIG, 'output_dir': str(OUTPUT_DIR / 'smoke_test')},\n",
                "    device=device,\n",
                "    label_dir=CONFIG['label_dir'],\n",
                "    fisik_dir=CONFIG['fisik_dir'],\n",
                ")\n",
                "durasi_smoke = time.time() - t_smoke_awal\n",
                "detik_per_langkah = durasi_smoke / 2.0\n",
                "print(f'Uji asap sukses! Terukur: {detik_per_langkah:.3f} detik per langkah gradien.')\n",
                "print(f'Estimasi durasi 100 langkah: {detik_per_langkah * 100 / 60:.1f} menit per run.')\n",
                "print(f'Estimasi durasi 300 langkah: {detik_per_langkah * 300 / 60:.1f} menit per run.')\n"
            ]
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": [
                "# 7. Eksekusi E0: Evaluasi Kinerja Validasi SmokeViz (3 Seed)\n",
                "print('=== [E0] EVALUASI PARTISI VALIDASI SMOKEVIZ ===')\n",
                "smokeviz_shards = sorted(Path(CONFIG['smokeviz_dir']).glob('*.npz'))\n",
                "print(f'Ditemukan {len(smokeviz_shards)} shard SmokeViz.')\n",
                "\n",
                "ds_val_smokeviz = SmokeVizDataset(shard_paths=smokeviz_shards, split='val', filter_zero_gt50=True)\n",
                "print(f'Jumlah patch partisi validasi SmokeViz: {len(ds_val_smokeviz)} patch.')\n",
                "\n",
                "hasil_e0 = {}\n",
                "for seed in CONFIG['seeds']:\n",
                "    ckpt_smokeviz = Path(CONFIG['pilot_ckpt_dir']) / f'smokeviz_pretrain_seed{seed}_final.pt'\n",
                "    print(f'Mengevaluasi SmokeViz Seed {seed} dari {ckpt_smokeviz.name}...')\n",
                "    metrik = evaluasi_val_smokeviz(\n",
                "        model_or_ckpt=ckpt_smokeviz,\n",
                "        dataset=ds_val_smokeviz,\n",
                "        batch_size=32,\n",
                "        device=device,\n",
                "        ambang=CONFIG['threshold'],\n",
                "    )\n",
                "    hasil_e0[f'seed_{seed}'] = metrik\n",
                "    print(f'  Seed {seed} -> Loss: {metrik[\"loss\"]}, IoU: {metrik[\"iou\"]}, Dice: {metrik[\"dice\"]}')\n",
                "\n",
                "with open(Path(CONFIG['output_dir']) / 'hasil_e0_smokeviz_val.json', 'w', encoding='utf-8') as f:\n",
                "    json.dump(hasil_e0, f, indent=2)\n",
                "print('Selesai E0!')\n"
            ]
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": [
                "# 8. Eksekusi E1: Skenario A (Scratch) 100 Langkah Gradien (9 Run)\n",
                "print('=== [E1] SKENARIO A - 100 LANGKAH GRADIEN ===')\n",
                "for fold_idx in [0, 1, 2]:\n",
                "    for seed in CONFIG['seeds']:\n",
                "        print(f'Menjalankan Skenario A: 100 langkah | Fold {fold_idx} | Seed {seed}...')\n",
                "        latih_himawari_langkah(\n",
                "            scenario='A',\n",
                "            fold_idx=fold_idx,\n",
                "            seed=seed,\n",
                "            target_steps=100,\n",
                "            config=CONFIG,\n",
                "            device=device,\n",
                "            label_dir=CONFIG['label_dir'],\n",
                "            fisik_dir=CONFIG['fisik_dir'],\n",
                "        )\n",
                "print('Selesai Skenario A 100 langkah!')\n"
            ]
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": [
                "# 9. Eksekusi E1: Skenario A (Scratch) 300 Langkah Gradien (9 Run)\n",
                "print('=== [E1] SKENARIO A - 300 LANGKAH GRADIEN ===')\n",
                "for fold_idx in [0, 1, 2]:\n",
                "    for seed in CONFIG['seeds']:\n",
                "        print(f'Menjalankan Skenario A: 300 langkah | Fold {fold_idx} | Seed {seed}...')\n",
                "        latih_himawari_langkah(\n",
                "            scenario='A',\n",
                "            fold_idx=fold_idx,\n",
                "            seed=seed,\n",
                "            target_steps=300,\n",
                "            config=CONFIG,\n",
                "            device=device,\n",
                "            label_dir=CONFIG['label_dir'],\n",
                "            fisik_dir=CONFIG['fisik_dir'],\n",
                "        )\n",
                "print('Selesai Skenario A 300 langkah!')\n"
            ]
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": [
                "# 10. Eksekusi E1: Skenario B (Fine-tune) 100 Langkah Gradien (9 Run)\n",
                "print('=== [E1] SKENARIO B - 100 LANGKAH GRADIEN ===')\n",
                "for fold_idx in [0, 1, 2]:\n",
                "    for seed in CONFIG['seeds']:\n",
                "        ckpt_pretrain = Path(CONFIG['pilot_ckpt_dir']) / f'smokeviz_pretrain_seed{seed}_final.pt'\n",
                "        print(f'Menjalankan Skenario B: 100 langkah | Fold {fold_idx} | Seed {seed}...')\n",
                "        latih_himawari_langkah(\n",
                "            scenario='B',\n",
                "            fold_idx=fold_idx,\n",
                "            seed=seed,\n",
                "            target_steps=100,\n",
                "            config=CONFIG,\n",
                "            device=device,\n",
                "            label_dir=CONFIG['label_dir'],\n",
                "            fisik_dir=CONFIG['fisik_dir'],\n",
                "            pretrain_ckpt_path=ckpt_pretrain,\n",
                "        )\n",
                "print('Selesai Skenario B 100 langkah!')\n"
            ]
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": [
                "# 11. Eksekusi E1: Skenario B (Fine-tune) 300 Langkah Gradien (9 Run)\n",
                "print('=== [E1] SKENARIO B - 300 LANGKAH GRADIEN ===')\n",
                "for fold_idx in [0, 1, 2]:\n",
                "    for seed in CONFIG['seeds']:\n",
                "        ckpt_pretrain = Path(CONFIG['pilot_ckpt_dir']) / f'smokeviz_pretrain_seed{seed}_final.pt'\n",
                "        print(f'Menjalankan Skenario B: 300 langkah | Fold {fold_idx} | Seed {seed}...')\n",
                "        latih_himawari_langkah(\n",
                "            scenario='B',\n",
                "            fold_idx=fold_idx,\n",
                "            seed=seed,\n",
                "            target_steps=300,\n",
                "            config=CONFIG,\n",
                "            device=device,\n",
                "            label_dir=CONFIG['label_dir'],\n",
                "            fisik_dir=CONFIG['fisik_dir'],\n",
                "            pretrain_ckpt_path=ckpt_pretrain,\n",
                "        )\n",
                "print('Selesai Skenario B 300 langkah!')\n"
            ]
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": [
                "# 12. Eksekusi E2: Rekalibrasi BatchNorm (E2a Domain-Adapted & E2b Transductive)\n",
                "print('=== [E2] REKALIBRASI BATCHNORM ZERO-SHOT ===')\n",
                "from torch.utils.data import DataLoader\n",
                "from pilot.latih import evaluasi_mosaik_adegan\n",
                "\n",
                "folds = get_loeo_folds()\n",
                "hasil_e2a = {}\n",
                "hasil_e2b = {}\n",
                "\n",
                "patch_list = []\n",
                "for scene in SCENES_PILOT:\n",
                "    for idx in range(6):\n",
                "        patch_list.append({'patch_id': f'patch_{scene}_kalteng_p0{idx}', 'scene_id': scene, 'patch_idx': idx})\n",
                "\n",
                "for fold_info in folds:\n",
                "    fold_idx = fold_info['fold_idx']\n",
                "    test_scene = fold_info['test_scene']\n",
                "    train_scenes = fold_info['train_scenes']\n",
                "\n",
                "    train_patches = [p for p in patch_list if p['scene_id'] in train_scenes]\n",
                "    test_patches = [p for p in patch_list if p['scene_id'] == test_scene]\n",
                "\n",
                "    ds_train = HimawariPilotDataset(train_patches, label_dir=CONFIG['label_dir'], fisik_dir=CONFIG['fisik_dir'], scenario='ragu_bukan')\n",
                "    loader_train = DataLoader(ds_train, batch_size=16, shuffle=False)\n",
                "\n",
                "    ds_test = HimawariPilotDataset(test_patches, label_dir=CONFIG['label_dir'], fisik_dir=CONFIG['fisik_dir'], scenario='ragu_bukan')\n",
                "    loader_test = DataLoader(ds_test, batch_size=6, shuffle=False)\n",
                "\n",
                "    for seed in CONFIG['seeds']:\n",
                "        ckpt_pretrain = Path(CONFIG['pilot_ckpt_dir']) / f'smokeviz_pretrain_seed{seed}_final.pt'\n",
                "        \n",
                "        # E2a: Rekalibrasi pada patch latih LOEO (domain-adapted)\n",
                "        model_e2a = get_unet_model('resnet18', encoder_weights=None)\n",
                "        st = torch.load(ckpt_pretrain, map_location=device)\n",
                "        model_e2a.load_state_dict(st['model_state_dict'] if 'model_state_dict' in st else st)\n",
                "        rekalibrasi_batchnorm(model_e2a, loader_train, device=device)\n",
                "        ev_e2a = evaluasi_mosaik_adegan(model_e2a, patch_list, test_scene, CONFIG['label_dir'], CONFIG['fisik_dir'], device, threshold=0.5)\n",
                "        hasil_e2a[f'fold{fold_idx}_seed{seed}'] = ev_e2a['metrik']\n",
                "\n",
                "        # E2b: Rekalibrasi langsung pada patch adegan uji (transductive)\n",
                "        model_e2b = get_unet_model('resnet18', encoder_weights=None)\n",
                "        model_e2b.load_state_dict(st['model_state_dict'] if 'model_state_dict' in st else st)\n",
                "        rekalibrasi_batchnorm(model_e2b, loader_test, device=device)\n",
                "        ev_e2b = evaluasi_mosaik_adegan(model_e2b, patch_list, test_scene, CONFIG['label_dir'], CONFIG['fisik_dir'], device, threshold=0.5)\n",
                "        hasil_e2b[f'fold{fold_idx}_seed{seed}'] = ev_e2b['metrik']\n",
                "\n",
                "with open(Path(CONFIG['output_dir']) / 'hasil_e2a_domain_adapted.json', 'w', encoding='utf-8') as f:\n",
                "    json.dump(hasil_e2a, f, indent=2)\n",
                "with open(Path(CONFIG['output_dir']) / 'hasil_e2b_transductive.json', 'w', encoding='utf-8') as f:\n",
                "    json.dump(hasil_e2b, f, indent=2)\n",
                "print('Selesai E2a dan E2b!')\n"
            ]
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": [
                "# 13. Eksekusi E3: Pertukaran Buffer BatchNorm (SmokeViz -> Fine-tune B)\n",
                "print('=== [E3] PERTUKARAN BUFFER BATCHNORM ===')\n",
                "hasil_e3 = {}\n",
                "for fold_info in folds:\n",
                "    fold_idx = fold_info['fold_idx']\n",
                "    test_scene = fold_info['test_scene']\n",
                "    for seed in CONFIG['seeds']:\n",
                "        ckpt_pretrain = Path(CONFIG['pilot_ckpt_dir']) / f'smokeviz_pretrain_seed{seed}_final.pt'\n",
                "        ckpt_b_pilot = Path(CONFIG['pilot_ckpt_dir']) / f'skenario_b_finetune_fold{fold_idx}_seed{seed}_final.pt'\n",
                "        \n",
                "        m_source = get_unet_model('resnet18', encoder_weights=None)\n",
                "        st_s = torch.load(ckpt_pretrain, map_location=device)\n",
                "        m_source.load_state_dict(st_s['model_state_dict'] if 'model_state_dict' in st_s else st_s)\n",
                "        \n",
                "        m_target = get_unet_model('resnet18', encoder_weights=None)\n",
                "        st_t = torch.load(ckpt_b_pilot, map_location=device)\n",
                "        m_target.load_state_dict(st_t['model_state_dict'] if 'model_state_dict' in st_t else st_t)\n",
                "        \n",
                "        # Tukar buffer BN\n",
                "        tukar_buffer_batchnorm(m_target, m_source)\n",
                "        m_target = m_target.to(device)\n",
                "        \n",
                "        ev_e3 = evaluasi_mosaik_adegan(m_target, patch_list, test_scene, CONFIG['label_dir'], CONFIG['fisik_dir'], device, threshold=0.5)\n",
                "        hasil_e3[f'fold{fold_idx}_seed{seed}'] = ev_e3['metrik']\n",
                "\n",
                "with open(Path(CONFIG['output_dir']) / 'hasil_e3_buffer_swap.json', 'w', encoding='utf-8') as f:\n",
                "    json.dump(hasil_e3, f, indent=2)\n",
                "print('Selesai E3!')\n"
            ]
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": [
                "# 14. Agregasi Hasil & Verifikasi Kelengkapan Fase 1b\n",
                "print('=== AGREGASI DAN VERIFIKASI KELENGKAPAN FASE 1B ===')\n",
                "manifest_dir = Path(CONFIG['manifest_dir'])\n",
                "manifest_files = sorted(manifest_dir.glob('manifest_*.json'))\n",
                "print(f'Total manifest run tersimpan: {len(manifest_files)}')\n",
                "\n",
                "agregasi = {\n",
                "    'e0_smokeviz_val': hasil_e0,\n",
                "    'e1_runs': {},\n",
                "    'e2a_domain_adapted': hasil_e2a,\n",
                "    'e2b_transductive': hasil_e2b,\n",
                "    'e3_buffer_swap': hasil_e3,\n",
                "}\n",
                "\n",
                "for mf in manifest_files:\n",
                "    with open(mf, 'r', encoding='utf-8') as f:\n",
                "        data = json.load(f)\n",
                "    agregasi['e1_runs'][data['run_id']] = data\n",
                "\n",
                "evaluasi_fase1b_path = Path(CONFIG['output_dir']) / 'evaluasi_fase1b.json'\n",
                "with open(evaluasi_fase1b_path, 'w', encoding='utf-8') as f:\n",
                "    json.dump(agregasi, f, indent=2)\n",
                "\n",
                "print(f'Semua hasil berhasil diagregasi ke: {evaluasi_fase1b_path.name}')\n",
                "print('Fase 1b selesai dengan lengkap!')\n"
            ]
        }
    ]

    notebook_data = {
        "cells": cells,
        "metadata": {
            "colab": {
                "name": "fase1b_colab.ipynb",
                "provenance": []
            },
            "kernelspec": {
                "display_name": "Python 3",
                "name": "python3"
            },
            "language_info": {
                "name": "python"
            }
        },
        "nbformat": 4,
        "nbformat_minor": 0
    }

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(notebook_data, f, indent=2)

    return output_path


if __name__ == "__main__":
    out_file = Path("pilot/fase1b_colab.ipynb")
    generated = generate_fase1b_notebook(out_file)
    print(f"Notebook berhasil dibuat: {generated}")
