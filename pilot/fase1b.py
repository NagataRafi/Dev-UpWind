"""
Modul Fase 1b Eksploratori Upwind:
1. Evaluasi validasi SmokeViz (E0)
2. Pelatihan Himawari berbasis langkah gradien (E1: 100 dan 300 langkah LOEO)
3. Rekalibrasi statistik BatchNorm (E2a: domain-adapted zero-shot, E2b: transductive zero-shot)
4. Pertukaran buffer BatchNorm (E3: evaluasi hipotesis representasi konvolusional)
5. Pencatatan log loss per epoch dan pembuatan manifest eksekusi Fase 1b
"""

import os
import csv
import json
import time
import hashlib
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from torch.utils.data import DataLoader, Dataset

from pilot.dataset import (
    HimawariPilotDataset,
    SmokeVizDataset,
    get_loeo_folds,
    SCENES_PILOT,
    SLICES_KALTENG,
)
from pilot.model import get_unet_model
from pilot.latih import (
    BCEDiceLoss,
    save_checkpoint,
    load_checkpoint,
    evaluasi_mosaik_adegan,
)
from pilot.metrik import (
    rakit_mosaik_prediksi_460x640,
    rakit_mosaik_label_460x640,
    evaluasi_mosaik_dua_skenario,
)


def get_waktu_utc_iso() -> str:
    """Mengembalikan timestamp UTC dalam format ISO 8601 dengan akhiran Z."""
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def get_git_commit_hash() -> str:
    """Mengambil commit hash git aktif saat ini."""
    try:
        res = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            check=True
        )
        return res.stdout.strip()
    except Exception:
        return "unknown_commit"


def get_hardware_info(device: torch.device) -> Dict[str, Any]:
    """Mendeteksi informasi GPU / hardware yang digunakan."""
    info = {
        "device_type": device.type,
        "cuda_available": torch.cuda.is_available(),
    }
    if device.type == "cuda" and torch.cuda.is_available():
        info["gpu_name"] = torch.cuda.get_device_name(device)
        info["gpu_count"] = torch.cuda.device_count()
        info["cuda_version"] = torch.version.cuda
    else:
        info["gpu_name"] = "CPU"
        info["gpu_count"] = 0
        info["cuda_version"] = None
    return info


# ==============================================================================
# Integritas Modul & Sel Penjaga (Guard Cell)
# ==============================================================================

def hitung_sha256_berkas(file_path: Union[str, Path], normalisasi_crlf: bool = True) -> str:
    """
    Menghitung nilai hash SHA256 dari berkas tertentu.
    Untuk berkas teks (.py, .json, .md, .txt, .csv), bila normalisasi_crlf=True,
    akhiran baris dinormalisasi CRLF -> LF (b'\\r\\n' -> b'\\n') agar nilai hash identik
    antara lingkungan Windows dan Colab/Linux.
    """
    p = Path(file_path)
    if not p.exists():
        raise FileNotFoundError(f"Berkas tidak ditemukan: {p}")
    
    ext = p.suffix.lower()
    is_text = ext in [".py", ".json", ".md", ".txt", ".csv"]
    
    with open(p, "rb") as f:
        data = f.read()
        
    if normalisasi_crlf and is_text:
        data = data.replace(b"\r\n", b"\n")
        
    return hashlib.sha256(data).hexdigest()


def verifikasi_integritas_modul(
    pilot_dir: Union[str, Path],
    expected_hashes: Dict[str, str],
) -> Dict[str, str]:
    """
    Memeriksa keberadaan dan kecocokan SHA256 seluruh modul pilot/*.py di direktori target.
    Melempar FileNotFoundError bila berkas tidak ditemukan, atau RuntimeError bila hash tidak cocok.
    """
    p_dir = Path(pilot_dir)
    if not p_dir.exists():
        raise FileNotFoundError(f"Direktori pilot tidak ditemukan: {p_dir}")

    hasil_verifikasi = {}
    mismatches = []
    missing = []

    for fname, exp_hash in expected_hashes.items():
        fpath = p_dir / fname
        if not fpath.exists():
            missing.append(fname)
            continue
        actual_hash = hitung_sha256_berkas(fpath)
        hasil_verifikasi[fname] = actual_hash
        if actual_hash.lower() != exp_hash.lower():
            mismatches.append(f"{fname} (diharapkan: {exp_hash[:8]}..., aktual: {actual_hash[:8]}...)")

    if missing:
        raise FileNotFoundError(f"Modul pilot hilang di Drive: {missing}. Harap unggah berkas terkait.")
    if mismatches:
        raise RuntimeError(
            f"MODUL TIDAK COCOK DENGAN REPO: {len(mismatches)} berkas tidak cocok SHA256:\n"
            + "\n".join(f"  - {m}" for m in mismatches)
            + "\nUnggah ulang berkas pilot/*.py kanonik dari repo ke Drive!"
        )

    return hasil_verifikasi


def verifikasi_evaluator_ragu_255(evaluator_func=None) -> bool:
    """
    Uji sintetis mandiri pada evaluator dua skenario (evaluasi_mosaik_dua_skenario).
    Memastikan bahwa skenario (ii) mengecualikan piksel 255 dari penyebut dan pembilang.
    Bila skenario (i) dan (ii) menghasilkan nilai sama padahal ada piksel 255 yang diprediksi asap,
    fungsi melempar RuntimeError('MODUL METRIK LAMA').
    """
    if evaluator_func is None:
        evaluator_func = evaluasi_mosaik_dua_skenario

    pred_prob = np.zeros((460, 640), dtype=np.float32)
    lbl = np.zeros((460, 640), dtype=np.uint8)
    lb = np.zeros((460, 640), dtype=np.uint8)

    # 100 piksel label 1 diprediksi probabilitas 0.9 (TP)
    pred_prob[10:20, 10:20] = 0.9
    lbl[10:20, 10:20] = 1

    # 50 piksel label 255 diprediksi probabilitas 0.9 (FP pada skenario i, dikeluarkan pada skenario ii)
    pred_prob[20:25, 10:20] = 0.9
    lbl[20:25, 10:20] = 255

    metrik = evaluator_func(pred_prob, lbl, lb, threshold=0.5)
    iou_i = metrik["skenario_i_ragu_bukan"]["iou"]
    # Handle key nama lama jika ada atau nama resmi
    key_ii = "skenario_ii_ragu_diabaikan" if "skenario_ii_ragu_diabaikan" in metrik else "skenario_ii_ragu_ignore"
    iou_ii = metrik[key_ii]["iou"]

    if np.isclose(iou_i, iou_ii, atol=1e-5):
        raise RuntimeError(
            f"MODUL METRIK LAMA: IoU(i) ({iou_i:.4f}) identik dengan IoU(ii) ({iou_ii:.4f}) "
            "padahal ada piksel ragu (255)! pilot/metrik.py di Drive belum memakai perbaikan PR #26."
        )

    if iou_ii < iou_i:
        raise RuntimeError(
            f"INVARIAN EVALUATOR GAGAL: IoU(ii) ({iou_ii:.4f}) lebih kecil dari IoU(i) ({iou_i:.4f})!"
        )

    return True


# ==============================================================================
# E0: Evaluasi Validasi SmokeViz
# ==============================================================================

def evaluasi_val_smokeviz(
    model_or_ckpt: Union[nn.Module, str, Path],
    shard_paths: Optional[List[Union[str, Path]]] = None,
    dataset: Optional[Dataset] = None,
    batch_size: int = 32,
    device: torch.device = torch.device("cpu"),
    ambang: float = 0.5,
) -> Dict[str, float]:
    """
    Evaluasi model pralatih pada partisi validasi SmokeViz (1.536 patch, tanpa tile kosong >50%).
    Menghitung loss gabungan BCE + Dice, IoU biner, Dice/F1, Presisi, Recall, dan Akurasi.
    """
    if isinstance(model_or_ckpt, (str, Path)):
        ckpt_path = Path(model_or_ckpt)
        if not ckpt_path.exists():
            raise FileNotFoundError(f"Checkpoint tidak ditemukan: {ckpt_path}")
        ckpt_data = torch.load(ckpt_path, map_location=device)
        state_dict = ckpt_data["model_state_dict"] if "model_state_dict" in ckpt_data else ckpt_data
        if "inc.conv.0.weight" in state_dict:
            model = get_unet_model(force_simple=True)
        else:
            model = get_unet_model(encoder_name="resnet18", encoder_weights=None)
        model.load_state_dict(state_dict)
    else:
        model = model_or_ckpt

    model = model.to(device)
    model.eval()

    if dataset is None:
        if shard_paths is None:
            raise ValueError("Harus menyediakan shard_paths jika dataset tidak disediakan.")
        dataset = SmokeVizDataset(shard_paths=shard_paths, split="val", filter_zero_gt50=True)

    loader = DataLoader(dataset, batch_size=batch_size, shuffle=False)
    criterion = BCEDiceLoss(ignore_index=255)

    total_loss = 0.0
    total_samples = 0
    total_tp = 0
    total_fp = 0
    total_fn = 0
    total_tn = 0

    with torch.no_grad():
        for batch in loader:
            imgs = batch["image"].to(device)
            targets = batch["target"].to(device)
            logits = model(imgs)

            loss = criterion(logits, targets)
            bs = imgs.size(0)
            total_loss += loss.item() * bs
            total_samples += bs

            probs = torch.sigmoid(logits.squeeze(1))
            preds = (probs >= ambang).long()

            # Hiraukan 255 jika ada
            valid = (targets != 255)
            p = preds[valid]
            t = targets[valid]

            tp = int(((p == 1) & (t == 1)).sum().item())
            fp = int(((p == 1) & (t == 0)).sum().item())
            fn = int(((p == 0) & (t == 1)).sum().item())
            tn = int(((p == 0) & (t == 0)).sum().item())

            total_tp += tp
            total_fp += fp
            total_fn += fn
            total_tn += tn

    pembilang_iou = total_tp
    penyebut_iou = total_tp + total_fp + total_fn
    iou = float(pembilang_iou / penyebut_iou) if penyebut_iou > 0 else 0.0

    pembilang_dice = 2 * total_tp
    penyebut_dice = 2 * total_tp + total_fp + total_fn
    dice = float(pembilang_dice / penyebut_dice) if penyebut_dice > 0 else 0.0

    presisi = float(total_tp / (total_tp + total_fp)) if (total_tp + total_fp) > 0 else 0.0
    recall = float(total_tp / (total_tp + total_fn)) if (total_tp + total_fn) > 0 else 0.0
    total_pix = total_tp + total_fp + total_fn + total_tn
    akurasi = float((total_tp + total_tn) / total_pix) if total_pix > 0 else 0.0
    avg_loss = float(total_loss / total_samples) if total_samples > 0 else 0.0

    return {
        "loss": round(avg_loss, 4),
        "iou": round(iou, 4),
        "dice": round(dice, 4),
        "presisi": round(presisi, 4),
        "recall": round(recall, 4),
        "akurasi": round(akurasi, 4),
        "total_sampel": total_samples,
        "tp": total_tp,
        "fp": total_fp,
        "fn": total_fn,
        "tn": total_tn,
    }


# ==============================================================================
# E2: Rekalibrasi Statistik BatchNorm
# ==============================================================================

def rekalibrasi_batchnorm(
    model: nn.Module,
    dataloader: DataLoader,
    device: torch.device = torch.device("cpu"),
) -> nn.Module:
    """
    Menghitung ulang statistik BatchNorm (running_mean dan running_var)
    menggunakan data dari dataloader tanpa mengubah bobot (weight dan bias).
    Semua parameter dibekukan (requires_grad = False).
    Mode model diatur ke model.train() saat forward pass, dan dikembalikan ke model.eval().
    """
    model = model.to(device)

    # 1. Pastikan semua parameter dibekukan
    for param in model.parameters():
        param.requires_grad = False

    # 2. Reset running stats dan set momentum = None untuk rata-rata kumulatif sejati
    bn_count = 0
    for m in model.modules():
        if isinstance(m, (nn.BatchNorm1d, nn.BatchNorm2d, nn.BatchNorm3d)):
            m.reset_running_stats()
            m.momentum = None
            bn_count += 1

    if bn_count == 0:
        raise ValueError("Model tidak memiliki lapisan BatchNorm untuk direkalibrasi.")

    # 3. Forward pass tanpa gradien dalam mode train agar BatchNorm mengupdate running stats
    model.train()
    with torch.no_grad():
        for batch in dataloader:
            if isinstance(batch, dict):
                x = batch["image"]
            elif isinstance(batch, (list, tuple)):
                x = batch[0]
            else:
                x = batch
            x = x.to(device)
            _ = model(x)

    # 4. Kembalikan mode ke eval
    model.eval()
    return model


# ==============================================================================
# E3: Pertukaran Buffer BatchNorm
# ==============================================================================

def tukar_buffer_batchnorm(
    model_target: nn.Module,
    model_source: nn.Module,
) -> nn.Module:
    """
    Menyalin buffer BatchNorm (running_mean, running_var, num_batches_tracked)
    dari model_source ke model_target.
    Bobot (weight dan bias) pada model_target TETAP UTUH tanpa perubahan.
    """
    target_modules = dict(model_target.named_modules())
    source_modules = dict(model_source.named_modules())

    copied_count = 0
    for name, m_target in target_modules.items():
        if isinstance(m_target, (nn.BatchNorm1d, nn.BatchNorm2d, nn.BatchNorm3d)):
            m_source = source_modules.get(name)
            if m_source is None:
                raise KeyError(f"Lapisan {name} tidak ditemukan di model_source.")
            if not isinstance(m_source, type(m_target)):
                raise TypeError(f"Tipe lapisan {name} berbeda: {type(m_target)} vs {type(m_source)}.")

            m_target.running_mean.copy_(m_source.running_mean)
            m_target.running_var.copy_(m_source.running_var)
            if m_target.num_batches_tracked is not None and m_source.num_batches_tracked is not None:
                m_target.num_batches_tracked.copy_(m_source.num_batches_tracked)
            copied_count += 1

    if copied_count == 0:
        raise ValueError("Tidak ada lapisan BatchNorm yang ditemukan untuk ditukar.")

    return model_target


# ==============================================================================
# E1: Pelatihan Berbasis Langkah Gradien (100 & 300 Langkah)
# ==============================================================================

def catat_log_loss_epoch(log_csv_path: Union[str, Path], record: Dict[str, Any]) -> None:
    """Menulis rekaman loss per epoch ke berkas CSV."""
    csv_path = Path(log_csv_path)
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = ["epoch", "step", "train_loss", "lr", "timestamp"]
    write_header = not csv_path.exists()
    with open(csv_path, mode="a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        if write_header:
            writer.writeheader()
        writer.writerow(record)


def latih_himawari_langkah(
    scenario: str,
    fold_idx: int,
    seed: int,
    target_steps: int,
    config: Dict[str, Any],
    device: torch.device,
    label_dir: Optional[Union[str, Path]] = None,
    fisik_dir: Optional[Union[str, Path]] = None,
    patch_list: Optional[List[Dict]] = None,
    pretrain_ckpt_path: Optional[Union[str, Path]] = None,
    synthetic_data: Optional[Dict] = None,
) -> Dict[str, Any]:
    """
    Melatih model U-Net pada Himawari berdasarkan target jumlah langkah gradien (misal 100 atau 300).
    Mendukung skenario 'A' (scratch) dan 'B' (fine-tune dari pralatih).
    Mendukung resume per epoch dan skip bila manifest + final checkpoint sudah ada.
    Mencatat log loss per epoch ke CSV dan menghasilkan manifest evaluasi mosaik dua skenario.
    """
    output_dir = Path(config.get("output_dir", "./upwind_fase1b/output"))
    ckpt_dir = Path(config.get("checkpoint_dir", output_dir / "checkpoints"))
    log_dir = Path(config.get("log_dir", output_dir / "logs"))
    manifest_dir = Path(config.get("manifest_dir", output_dir / "manifests"))

    ckpt_dir.mkdir(parents=True, exist_ok=True)
    log_dir.mkdir(parents=True, exist_ok=True)
    manifest_dir.mkdir(parents=True, exist_ok=True)

    run_id = f"skenario_{scenario.lower()}_steps{target_steps}_fold{fold_idx}_seed{seed}"
    final_manifest = manifest_dir / f"manifest_{run_id}.json"
    final_ckpt = ckpt_dir / f"{run_id}_final.pt"

    # Periksa apakah run sudah selesai (skip)
    if final_manifest.exists() and final_ckpt.exists():
        print(f"[SKIP] Run {run_id} sudah selesai sebelumnya (ditemukan {final_manifest.name}). Melewati...")
        with open(final_manifest, "r", encoding="utf-8") as f:
            manifest_data = json.load(f)
        return {
            "run_id": run_id,
            "status": "SKIPPED",
            "manifest": str(final_manifest),
            "final_ckpt": str(final_ckpt),
            "evaluasi": manifest_data.get("evaluasi", {}),
        }

    folds = get_loeo_folds()
    current_fold = next((f for f in folds if f["fold_idx"] == fold_idx), None)
    if current_fold is None:
        raise ValueError(f"Fold index {fold_idx} tidak valid dalam LOEO.")

    test_scene = current_fold["test_scene"]
    train_scenes = current_fold["train_scenes"]

    if patch_list is None:
        patch_list = []
        for scene in SCENES_PILOT:
            for idx in range(6):
                patch_list.append({"patch_id": f"patch_{scene}_kalteng_p0{idx}", "scene_id": scene, "patch_idx": idx})

    torch.manual_seed(seed)
    np.random.seed(seed)

    # Siapkan data latih
    train_patches = [p for p in patch_list if p["scene_id"] in train_scenes]
    batch_size = config.get("batch_size", 16)
    ds_train = HimawariPilotDataset(
        train_patches,
        label_dir=label_dir,
        fisik_dir=fisik_dir,
        scenario="ragu_bukan",
        augment=True,
        synthetic_data=synthetic_data,
    )
    loader_train = DataLoader(ds_train, batch_size=batch_size, shuffle=True)

    # Inisialisasi model
    force_simple = config.get("force_simple", False)
    if scenario.upper() == "A":
        model = get_unet_model(
            encoder_name=config.get("encoder_name", "resnet18"),
            encoder_weights=None,
            force_simple=force_simple,
        )
        lr = config.get("lr_scratch", 1e-3)
    elif scenario.upper() == "B":
        if pretrain_ckpt_path is None:
            pretrain_ckpt_path = ckpt_dir / f"smokeviz_pretrain_seed{seed}_final.pt"
        if not Path(pretrain_ckpt_path).exists():
            raise FileNotFoundError(f"Checkpoint pralatih tidak ditemukan: {pretrain_ckpt_path}")
        ckpt_pt = torch.load(pretrain_ckpt_path, map_location=device)
        st = ckpt_pt["model_state_dict"] if "model_state_dict" in ckpt_pt else ckpt_pt
        if "inc.conv.0.weight" in st:
            model = get_unet_model(force_simple=True)
        else:
            model = get_unet_model(
                encoder_name=config.get("encoder_name", "resnet18"),
                encoder_weights=None,
                force_simple=force_simple,
            )
        model.load_state_dict(st)
        lr = config.get("lr_finetune", 1e-4)
    else:
        raise ValueError(f"Skenario tidak dikenal: {scenario}")

    model = model.to(device)
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)
    criterion = BCEDiceLoss(ignore_index=255)

    # Periksa resume dari latest checkpoint
    latest_ckpt = ckpt_dir / f"{run_id}_latest.pt"
    start_step = 0
    start_epoch = 1

    if latest_ckpt.exists():
        print(f"[RESUME] Memuat status checkpoint terakhir: {latest_ckpt.name}")
        cp_data = torch.load(latest_ckpt, map_location=device)
        model.load_state_dict(cp_data["model_state_dict"])
        if "optimizer_state_dict" in cp_data:
            optimizer.load_state_dict(cp_data["optimizer_state_dict"])
        start_step = cp_data.get("step_count", 0)
        start_epoch = cp_data.get("epoch", 1) + 1
        print(f"[RESUME] Melanjutkan dari step {start_step}, epoch {start_epoch}")

    log_csv_path = log_dir / f"log_loss_epoch_{run_id}.csv"
    t_mulai = time.time()
    waktu_mulai_iso = get_waktu_utc_iso()

    step_count = start_step
    epoch = start_epoch - 1

    # Waktu loop pelatihan murni (tanpa inisialisasi modul, tanpa evaluasi mosaik)
    t_loop_mulai = time.time()

    # Loop pelatihan berbasis langkah
    while step_count < target_steps:
        epoch += 1
        model.train()
        epoch_loss = 0.0
        batches_in_epoch = 0

        for batch in loader_train:
            imgs = batch["image"].to(device)
            targets = batch["target"].to(device)

            optimizer.zero_grad()
            logits = model(imgs)
            loss = criterion(logits, targets)
            loss.backward()
            optimizer.step()

            step_count += 1
            epoch_loss += loss.item()
            batches_in_epoch += 1

            if step_count >= target_steps:
                break

        avg_loss = epoch_loss / batches_in_epoch if batches_in_epoch > 0 else 0.0

        # Catat loss per epoch ke CSV
        catat_log_loss_epoch(
            log_csv_path,
            {
                "epoch": epoch,
                "step": step_count,
                "train_loss": round(avg_loss, 6),
                "lr": optimizer.param_groups[0]["lr"],
                "timestamp": get_waktu_utc_iso(),
            },
        )

        # Simpan latest checkpoint secara atomik via Python file stream
        tmp_latest = latest_ckpt.with_suffix(".tmp")
        with open(tmp_latest, "wb") as f_latest:
            torch.save(
                {
                    "epoch": epoch,
                    "step_count": step_count,
                    "target_steps": target_steps,
                    "model_state_dict": model.state_dict(),
                    "optimizer_state_dict": optimizer.state_dict(),
                    "seed": seed,
                    "fold_idx": fold_idx,
                },
                f_latest,
            )
        os.replace(tmp_latest, latest_ckpt)

    t_loop_selesai = time.time()
    durasi_loop = t_loop_selesai - t_loop_mulai
    langkah_dijalankan = step_count - start_step
    detik_per_langkah = durasi_loop / langkah_dijalankan if langkah_dijalankan > 0 else 0.0

    # Simpan final checkpoint secara atomik via Python file stream
    tmp_final = final_ckpt.with_suffix(".tmp")
    with open(tmp_final, "wb") as f_final:
        torch.save(
            {
                "model_state_dict": model.state_dict(),
                "target_steps": target_steps,
                "total_steps_executed": step_count,
                "total_epochs": epoch,
                "seed": seed,
                "fold_idx": fold_idx,
                "scenario": scenario,
            },
            f_final,
        )
    os.replace(tmp_final, final_ckpt)

    t_selesai = time.time()
    durasi_total = t_selesai - t_mulai
    waktu_selesai_iso = get_waktu_utc_iso()

    # Evaluasi mosaik pada lipatan uji menggunakan fungsi resmi dari pilot.latih
    eval_adegan = evaluasi_mosaik_adegan(
        model=model,
        patch_list=patch_list,
        scene_id=test_scene,
        label_dir=label_dir,
        fisik_dir=fisik_dir,
        device=device,
        threshold=config.get("threshold", 0.5),
        synthetic_data=synthetic_data,
    )

    eval_hasil = {
        "test_scene": test_scene,
        "ambang": config.get("threshold", 0.5),
        "metrik": eval_adegan.get("metrik", {}),
    }

    # Buat manifest run
    manifest_data = {
        "run_id": run_id,
        "fase": "fase1b_eksploratori",
        "scenario": scenario.upper(),
        "fold_idx": fold_idx,
        "test_scene": test_scene,
        "seed": seed,
        "target_steps": target_steps,
        "total_steps_executed": step_count,
        "total_epochs": epoch,
        "batch_size": batch_size,
        "learning_rate": lr,
        "waktu_mulai": waktu_mulai_iso,
        "waktu_selesai": waktu_selesai_iso,
        "durasi_detik": round(durasi_total, 3),
        "durasi_loop_pelatihan_detik": round(durasi_loop, 3),
        "detik_per_langkah_pelatihan": round(detik_per_langkah, 4),
        "catatan_waktu": "durasi_detik mencakup overhead I/O simpan checkpoint dan logging; durasi_loop_pelatihan_detik mengukur loop latih murni; angka lama pada estimasi mencakup overhead I/O dan evaluasi",
        "git_commit": get_git_commit_hash(),
        "manifest_label_hash": config.get("manifest_label_hash", "d5fa1260d3ea6d335485802592591718b23d143d33d5f5253f478d8b797cdc37"),
        "hardware_info": get_hardware_info(device),
        "evaluasi": eval_hasil,
    }

    with open(final_manifest, "w", encoding="utf-8") as f:
        json.dump(manifest_data, f, indent=2)

    return {
        "run_id": run_id,
        "status": "SELESAI",
        "manifest": str(final_manifest),
        "final_ckpt": str(final_ckpt),
        "evaluasi": eval_hasil,
        "durasi_detik": durasi_total,
        "durasi_loop_pelatihan_detik": durasi_loop,
        "detik_per_langkah_pelatihan": detik_per_langkah,
        "langkah_dijalankan": langkah_dijalankan,
    }
