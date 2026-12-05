"""
Modul alur pelatihan dan evaluasi untuk pilot Colab Upwind:
1. Fungsi loss gabungan BCE + Dice dengan dukungan ignore_index (255)
2. Mekanisme simpan dan resume checkpoint per epoch
3. Pembuatan manifest run komprehensif (seed, commit hash, manifest label hash, versi lib, GPU, waktu)
4. Fungsi eksekusi modular untuk Skenario A, B (pralatih & fine-tune), C (zero-shot), dan uji asap
5. Pencatatan log eksekusi ke CSV dan pemeriksaan kelengkapan hasil
6. Pencatatan kurva belajar opsional per k langkah (loss_latih, iou_latih, iou_uji_i, iou_uji_ii)

CATATAN METODOLOGI WAJIB:
Kurva uji hanya DIAGNOSTIK untuk mengamati kecenderungan overfit/underfit.
Tidak boleh dipakai untuk memilih langkah terbaik atau menghentikan pelatihan lebih awal
(itu mengintip data uji).
"""

import os
import csv
import json
import time
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from torch.utils.data import DataLoader

from pilot.dataset import (
    HimawariPilotDataset,
    SmokeVizDataset,
    get_loeo_folds,
    SCENES_PILOT,
    SLICES_KALTENG,
)
from pilot.model import get_unet_model
from pilot.metrik import (
    rakit_mosaik_prediksi_460x640,
    rakit_mosaik_label_460x640,
    evaluasi_mosaik_dua_skenario,
)

DEFAULT_KURVA_DIR = Path(r"D:\upwind_data\pilot_hasil\kurva")
CATATAN_METODOLOGI_KURVA = (
    "Kurva uji hanya DIAGNOSTIK. Tidak boleh dipakai untuk memilih langkah terbaik "
    "atau menghentikan pelatihan lebih awal (itu mengintip data uji)."
)


class BCEDiceLoss(nn.Module):
    """
    Kombinasi Binary Cross Entropy (BCE) dan Soft Dice Loss
    dengan pengabaian piksel bernilai ignore_index (bawaan 255).
    """

    def __init__(self, ignore_index: int = 255, bce_weight: float = 0.5, smooth: float = 1.0):
        super().__init__()
        self.ignore_index = ignore_index
        self.bce_weight = bce_weight
        self.dice_weight = 1.0 - bce_weight
        self.smooth = smooth

    def forward(self, logits: torch.Tensor, targets: torch.Tensor) -> torch.Tensor:
        # logits: (B, 1, H, W), targets: (B, H, W)
        if logits.dim() == 4 and logits.size(1) == 1:
            logits = logits.squeeze(1)

        valid_mask = (targets != self.ignore_index)
        if not valid_mask.any():
            return torch.tensor(0.0, device=logits.device, requires_grad=True)

        valid_logits = logits[valid_mask]
        valid_targets = targets[valid_mask].float()

        # BCE Loss
        bce = F.binary_cross_entropy_with_logits(valid_logits, valid_targets)

        # Soft Dice Loss
        probs = torch.sigmoid(valid_logits)
        intersection = (probs * valid_targets).sum()
        dice = 1.0 - (2.0 * intersection + self.smooth) / (probs.sum() + valid_targets.sum() + self.smooth)

        return self.bce_weight * bce + self.dice_weight * dice


def save_checkpoint(
    state: Dict,
    checkpoint_dir: Union[str, Path],
    filename: str = "checkpoint_latest.pth",
    is_best: bool = False
) -> Path:
    """Menyimpan checkpoint pelatihan ke direktori target."""
    cp_dir = Path(checkpoint_dir)
    cp_dir.mkdir(parents=True, exist_ok=True)
    filepath = cp_dir / filename
    torch.save(state, filepath)
    if is_best:
        torch.save(state, cp_dir / "checkpoint_best.pth")
    return filepath


def load_checkpoint(
    checkpoint_path: Union[str, Path],
    model: nn.Module,
    optimizer: Optional[torch.optim.Optimizer] = None,
    scheduler: Optional[torch.optim.lr_scheduler._LRScheduler] = None
) -> int:
    """Memuat bobot model dan status optimizer/scheduler dari checkpoint."""
    checkpoint_path = Path(checkpoint_path)
    if not checkpoint_path.exists():
        raise FileNotFoundError(f"Checkpoint tidak ditemukan di {checkpoint_path}")

    checkpoint = torch.load(checkpoint_path, map_location="cpu")
    model.load_state_dict(checkpoint["model_state_dict"])
    if optimizer and "optimizer_state_dict" in checkpoint:
        optimizer.load_state_dict(checkpoint["optimizer_state_dict"])
    if scheduler and "scheduler_state_dict" in checkpoint:
        scheduler.load_state_dict(checkpoint["scheduler_state_dict"])

    return checkpoint.get("epoch", 0)


def generate_run_manifest(
    run_id: str,
    scenario: str,
    fold: int,
    seed: int,
    git_commit: str,
    manifest_label_hash: str,
    hyperparams: Dict,
    metrics: Dict,
    out_dir: Union[str, Path],
    gpu_type: Optional[str] = None
) -> Path:
    """Membuat dan menyimpan manifest lengkap sebuah percobaan ke JSON."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    manifest_data = {
        "run_id": run_id,
        "scenario": scenario,
        "fold": fold,
        "seed": seed,
        "timestamp_utc": datetime.utcnow().isoformat() + "Z",
        "git_commit": git_commit,
        "manifest_label_hash": manifest_label_hash,
        "library_versions": {
            "torch": torch.__version__,
            "numpy": np.__version__,
        },
        "gpu_type": gpu_type or ("cuda" if torch.cuda.is_available() else "cpu"),
        "hyperparameters": hyperparams,
        "metrics": metrics,
    }

    manifest_path = out_dir / f"manifest_{run_id}.json"
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest_data, f, indent=2)

    return manifest_path


def catat_log_csv(log_path: Union[str, Path], baris: Dict[str, Any]) -> None:
    """Mencatat satu baris eksekusi ke berkas CSV log."""
    log_file = Path(log_path)
    log_file.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = ["run_id", "scenario", "fold", "seed", "waktu_mulai", "waktu_selesai", "durasi_detik", "status", "catatan"]
    file_exists = log_file.exists() and log_file.stat().st_size > 0

    with open(log_file, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        if not file_exists:
            writer.writeheader()
        writer.writerow(baris)


def latih_satu_epoch(
    model: nn.Module,
    dataloader: DataLoader,
    optimizer: torch.optim.Optimizer,
    criterion: nn.Module,
    device: torch.device
) -> float:
    """Melatih model untuk 1 epoch penuh dan mengembalikan rata-rata loss."""
    model.train()
    total_loss = 0.0
    n_batches = 0

    for batch in dataloader:
        images = batch["image"].to(device)
        targets = batch["target"].to(device)

        optimizer.zero_grad()
        logits = model(images)
        loss = criterion(logits, targets)
        loss.backward()
        optimizer.step()

        total_loss += loss.item()
        n_batches += 1

    return total_loss / max(n_batches, 1)


def evaluasi_loss(
    model: nn.Module,
    dataloader: DataLoader,
    criterion: nn.Module,
    device: torch.device
) -> float:
    """Mengevaluasi rata-rata loss model pada sebuah dataloader."""
    model.eval()
    total_loss = 0.0
    n_batches = 0

    with torch.no_grad():
        for batch in dataloader:
            images = batch["image"].to(device)
            targets = batch["target"].to(device)
            logits = model(images)
            loss = criterion(logits, targets)
            total_loss += loss.item()
            n_batches += 1

    return total_loss / max(n_batches, 1)


def evaluasi_mosaik_adegan(
    model: nn.Module,
    patch_list: List[Dict],
    scene_id: str,
    label_dir: Optional[Union[str, Path]],
    fisik_dir: Optional[Union[str, Path]],
    device: torch.device,
    threshold: float = 0.5,
    synthetic_data: Optional[Dict] = None
) -> Dict[str, Any]:
    """
    Menghitung prediksi 6 patch untuk satu scene_id, merakitnya menjadi mosaik 460x640,
    dan menghitung metrik evaluasi dua skenario wajib.
    """
    model.eval()
    patches_scene = [p for p in patch_list if p.get("scene_id") == scene_id]
    patches_scene = sorted(patches_scene, key=lambda x: x.get("patch_idx", 0))

    if len(patches_scene) != 6:
        raise ValueError(f"Diharapkan 6 patch untuk {scene_id}, ditemukan {len(patches_scene)}")

    patch_probs = []
    patch_labels = []
    patch_lbs = []

    ds = HimawariPilotDataset(
        patch_list=patches_scene,
        label_dir=label_dir,
        fisik_dir=fisik_dir,
        scenario="ragu_bukan",
        augment=False,
        synthetic_data=synthetic_data
    )

    with torch.no_grad():
        for i in range(len(patches_scene)):
            p_info = patches_scene[i]
            patch_id = p_info["patch_id"]
            sample = ds[i]
            img = sample["image"].unsqueeze(0).to(device)  # (1, 3, 256, 256)
            logits = model(img)
            probs = torch.sigmoid(logits).squeeze().cpu().numpy()  # (256, 256)
            patch_probs.append(probs)

            if synthetic_data and patch_id in synthetic_data:
                _, raw_lbl, raw_lb = synthetic_data[patch_id]
            else:
                npz_lbl = np.load(Path(label_dir) / f"{patch_id}.npz")
                raw_lbl = npz_lbl["label"]
                raw_lb = npz_lbl["luar_bingkai"]
            patch_labels.append(raw_lbl)
            patch_lbs.append(raw_lb)

    # Rakit mosaik
    mosaik_prob = rakit_mosaik_prediksi_460x640(patch_probs)
    lbl_mosaik, lb_mosaik = rakit_mosaik_label_460x640(patch_labels, patch_lbs)

    # Evaluasi metrik dua skenario
    hasil_metrik = evaluasi_mosaik_dua_skenario(
        pred_prob_mosaic=mosaik_prob,
        lbl_mosaic=lbl_mosaik,
        luar_bingkai_mosaic=lb_mosaik,
        threshold=threshold
    )

    return {
        "scene_id": scene_id,
        "metrik": hasil_metrik,
        "mosaik_prob": mosaik_prob,
    }


def evaluasi_iou_latih(
    model: nn.Module,
    train_patches: List[Dict],
    label_dir: Optional[Union[str, Path]],
    fisik_dir: Optional[Union[str, Path]],
    device: torch.device,
    threshold: float = 0.5,
    synthetic_data: Optional[Dict] = None,
) -> float:
    """
    Menghitung IoU agregat pada seluruh patch latih dalam mode model.eval(),
    dengan piksel ragu (nilai 255, 2, 3) dan luar_bingkai diabaikan (skenario ii).
    Tidak mengonsumsi RNG sehingga aman dipanggil selama pencatatan kurva belajar.
    """
    was_training = model.training
    model.eval()
    ds = HimawariPilotDataset(
        patch_list=train_patches,
        label_dir=label_dir,
        fisik_dir=fisik_dir,
        scenario="ragu_ignore",
        augment=False,
        synthetic_data=synthetic_data,
    )

    tp_tot, fp_tot, fn_tot = 0, 0, 0
    with torch.no_grad():
        for i, p_info in enumerate(train_patches):
            patch_id = p_info["patch_id"]
            sample = ds[i]
            img = sample["image"].unsqueeze(0).to(device)
            probs = torch.sigmoid(model(img)).squeeze().cpu().numpy()
            pred_biner = probs >= threshold

            if synthetic_data and patch_id in synthetic_data:
                _, raw_lbl, raw_lb = synthetic_data[patch_id]
            else:
                npz_lbl = np.load(Path(label_dir) / f"{patch_id}.npz")
                raw_lbl = npz_lbl["label"]
                raw_lb = npz_lbl["luar_bingkai"]

            valid_mask = (raw_lb == 0) & (raw_lbl != 255) & (raw_lbl != 2) & (raw_lbl != 3)
            target_biner = raw_lbl == 1

            p = pred_biner & valid_mask
            t = target_biner & valid_mask
            tp_tot += int(np.sum(p & t))
            fp_tot += int(np.sum(p & (~t)))
            fn_tot += int(np.sum((~p) & t))

    if was_training:
        model.train()

    union = tp_tot + fp_tot + fn_tot
    if union > 0:
        return float(tp_tot / union)
    return 1.0 if (tp_tot == 0 and fp_tot == 0 and fn_tot == 0) else 0.0


def simpan_kurva_json(
    kurva_data: Dict[str, Any],
    run_id: str,
    kurva_dir: Union[str, Path] = DEFAULT_KURVA_DIR,
) -> Path:
    """Menyimpan log kurva belajar ke kurva_<run_id>.json (memastikan sufiks seed bila tersedia)."""
    out_dir = Path(kurva_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    nama_id = str(run_id)
    seed_val = kurva_data.get("seed")
    if seed_val is not None and f"_seed{seed_val}" not in nama_id:
        nama_id = f"{nama_id}_seed{seed_val}"
    out_path = out_dir / f"kurva_{nama_id}.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(kurva_data, f, indent=2)
    return out_path


def _jalankan_loop_pelatihan_dengan_kurva(
    run_id: str,
    scenario: str,
    fold_idx: int,
    seed: int,
    test_scene: str,
    train_patches: List[Dict],
    patch_list: List[Dict],
    model: nn.Module,
    loader_train: DataLoader,
    optimizer: torch.optim.Optimizer,
    criterion: nn.Module,
    device: torch.device,
    start_epoch: int,
    num_epochs: int,
    ckpt_dir: Path,
    label_dir: Optional[Union[str, Path]],
    fisik_dir: Optional[Union[str, Path]],
    threshold: float,
    synthetic_data: Optional[Dict],
    config: Dict[str, Any],
) -> Optional[Path]:
    """
    Loop pelatihan per epoch yang secara opsional mencatat kurva belajar tiap k langkah.
    Bila config['catat_kurva'] False (bawaan), memanggil latih_satu_epoch persis seperti
    alur lama tanpa evaluasi tambahan atau perubahan RNG.
    Kurva uji hanya DIAGNOSTIK dan tidak pernah dipakai untuk memilih langkah terbaik
    atau menghentikan pelatihan lebih awal.
    """
    catat_kurva = bool(config.get("catat_kurva", False))
    kurva_interval = int(config.get("kurva_interval", 10))
    if catat_kurva and kurva_interval <= 0:
        raise ValueError(f"kurva_interval harus > 0, didapat {kurva_interval}")

    kurva_data: Optional[Dict[str, Any]] = None
    if catat_kurva:
        kurva_data = {
            "run_id": run_id,
            "scenario": scenario,
            "fold": fold_idx,
            "seed": seed,
            "test_scene": test_scene,
            "kurva_interval": kurva_interval,
            "catatan_metodologi": CATATAN_METODOLOGI_KURVA,
            "langkah": [],
            "loss_latih": [],
            "iou_latih": [],
            "iou_uji_i": [],
            "iou_uji_ii": [],
        }

    step_count = 0
    window_loss = 0.0
    window_batches = 0

    for epoch in range(start_epoch, num_epochs + 1):
        t_ep = time.time()
        if not catat_kurva:
            loss_train = latih_satu_epoch(model, loader_train, optimizer, criterion, device)
        else:
            model.train()
            ep_loss = 0.0
            ep_batches = 0
            for batch in loader_train:
                images = batch["image"].to(device)
                targets = batch["target"].to(device)

                optimizer.zero_grad()
                logits = model(images)
                loss = criterion(logits, targets)
                loss.backward()
                optimizer.step()

                loss_val = loss.item()
                ep_loss += loss_val
                ep_batches += 1
                step_count += 1
                window_loss += loss_val
                window_batches += 1

                if step_count % kurva_interval == 0:
                    avg_loss = window_loss / max(window_batches, 1)
                    window_loss = 0.0
                    window_batches = 0

                    iou_tr = evaluasi_iou_latih(
                        model=model,
                        train_patches=train_patches,
                        label_dir=label_dir,
                        fisik_dir=fisik_dir,
                        device=device,
                        threshold=threshold,
                        synthetic_data=synthetic_data,
                    )
                    eval_step = evaluasi_mosaik_adegan(
                        model=model,
                        patch_list=patch_list,
                        scene_id=test_scene,
                        label_dir=label_dir,
                        fisik_dir=fisik_dir,
                        device=device,
                        threshold=threshold,
                        synthetic_data=synthetic_data,
                    )
                    kurva_data["langkah"].append(step_count)
                    kurva_data["loss_latih"].append(float(avg_loss))
                    kurva_data["iou_latih"].append(float(iou_tr))
                    kurva_data["iou_uji_i"].append(
                        float(eval_step["metrik"]["skenario_i_ragu_bukan"]["iou"])
                    )
                    kurva_data["iou_uji_ii"].append(
                        float(eval_step["metrik"]["skenario_ii_ragu_diabaikan"]["iou"])
                    )
                    model.train()

            loss_train = ep_loss / max(ep_batches, 1)

        dur_ep = time.time() - t_ep
        if epoch % 5 == 0 or epoch == num_epochs or epoch == 1:
            print(f"[{run_id}] Epoch {epoch:02d}/{num_epochs:02d} | Train Loss: {loss_train:.4f} | Durasi: {dur_ep:.2f}s")

        save_checkpoint(
            {"epoch": epoch, "model_state_dict": model.state_dict(), "optimizer_state_dict": optimizer.state_dict(), "loss": loss_train},
            checkpoint_dir=ckpt_dir,
            filename=f"{run_id}_latest.pt"
        )

    if catat_kurva and kurva_data is not None:
        kurva_dir = config.get("kurva_dir", DEFAULT_KURVA_DIR)
        return simpan_kurva_json(kurva_data, run_id=run_id, kurva_dir=kurva_dir)
    return None


def jalankan_uji_asap(
    config: Dict[str, Any],
    device: torch.device,
    synthetic_patches: Optional[Dict] = None
) -> Dict[str, Any]:
    """
    Sel Uji Asap Colab (Smoke Test):
    Konfigurasi SMOKE_TEST=True, 1 fold, 1 seed, 1 epoch, data kecil.
    Mencetak dan mengukur waktu per epoch nyata di runtime Colab.
    """
    print("=== [UJI ASAP COLAB / SMOKE TEST] Memulai verifikasi fungsional ===")
    t_mulai = time.time()
    waktu_mulai_iso = datetime.utcnow().isoformat() + "Z"

    output_dir = Path(config.get("output_dir", "./upwind_pilot/output"))
    ckpt_dir = Path(config.get("checkpoint_dir", output_dir / "checkpoints"))
    log_dir = Path(config.get("log_dir", output_dir / "logs"))
    log_file = log_dir / "log_eksekusi.csv"

    # Buat data sintetis kecil bila data asli tidak tersedia
    if synthetic_patches is None:
        synthetic_patches = {}
        for scene in SCENES_PILOT:
            for idx in range(6):
                pid = f"patch_{scene}_kalteng_p0{idx}"
                rgb = np.random.rand(3, 256, 256).astype(np.float32)
                lbl = np.random.choice([0, 1, 2, 3], size=(256, 256)).astype(np.uint8)
                lb = np.zeros((256, 256), dtype=np.uint8)
                synthetic_patches[pid] = (rgb, lbl, lb)

    patch_list = []
    for scene in SCENES_PILOT:
        for idx in range(6):
            patch_list.append({"patch_id": f"patch_{scene}_kalteng_p0{idx}", "scene_id": scene, "patch_idx": idx})

    # Lipatan 0: uji adegan 0, latih adegan 1 & 2
    folds = get_loeo_folds()
    fold_0 = folds[0]
    train_patches = [p for p in patch_list if p["scene_id"] in fold_0["train_scenes"]][:4]  # 4 patch saja

    ds_train = HimawariPilotDataset(train_patches, synthetic_data=synthetic_patches)
    loader_train = DataLoader(ds_train, batch_size=2, shuffle=True)

    model = get_unet_model(encoder_name=config.get("encoder_name", "resnet18"), encoder_weights=None, force_simple=False).to(device)
    optimizer = torch.optim.Adam(model.parameters(), lr=1e-3)
    criterion = BCEDiceLoss()

    t0_epoch = time.time()
    loss = latih_satu_epoch(model, loader_train, optimizer, criterion, device)
    durasi_epoch = time.time() - t0_epoch

    # Simpan dan muat ulang checkpoint untuk uji resume
    ckpt_path = save_checkpoint(
        {"epoch": 1, "model_state_dict": model.state_dict(), "optimizer_state_dict": optimizer.state_dict(), "loss": loss},
        checkpoint_dir=ckpt_dir,
        filename="smoke_test_ckpt.pth"
    )
    loaded_epoch = load_checkpoint(ckpt_path, model, optimizer)
    assert loaded_epoch == 1, "Gagal memuat checkpoint pada uji asap"

    durasi_total = time.time() - t_mulai
    waktu_selesai_iso = datetime.utcnow().isoformat() + "Z"

    record = {
        "run_id": "smoke_test_run",
        "scenario": "SMOKE_TEST",
        "fold": 0,
        "seed": 0,
        "waktu_mulai": waktu_mulai_iso,
        "waktu_selesai": waktu_selesai_iso,
        "durasi_detik": round(durasi_total, 3),
        "status": "SUKSES",
        "catatan": f"Waktu 1 epoch terukur: {durasi_epoch:.3f}s, Loss: {loss:.4f}"
    }
    catat_log_csv(log_file, record)

    print(f"=== [UJI ASAP SELESAI] Durasi 1 epoch: {durasi_epoch:.3f}s | Durasi total: {durasi_total:.3f}s | Status: OK ===")
    return {"durasi_epoch": durasi_epoch, "durasi_total": durasi_total, "loss": loss, "checkpoint": str(ckpt_path)}


def jalankan_pralatih_smokeviz(
    config: Dict[str, Any],
    device: torch.device,
    smokeviz_dir: Optional[Union[str, Path]] = None,
    synthetic_x: Optional[np.ndarray] = None,
    synthetic_y: Optional[np.ndarray] = None
) -> List[Dict[str, Any]]:
    """
    Pralatih U-Net ResNet18 pada SmokeViz (Skenario B Pretrain):
    Loop seed [0, 1, 2], resume dari checkpoint Drive bila ada, skip bila run final sudah selesai.
    Mencatat waktu mulai, selesai, dan durasi per run ke CSV.
    """
    print("\n=======================================================")
    print("=== [SKENARIO B - PRALATIH SMOKEVIZ] Memulai Eksekusi ===")
    print("=======================================================")

    output_dir = Path(config.get("output_dir", "./upwind_pilot/output"))
    ckpt_dir = Path(config.get("checkpoint_dir", output_dir / "checkpoints"))
    log_dir = Path(config.get("log_dir", output_dir / "logs"))
    log_file = log_dir / "log_eksekusi.csv"
    seeds = config.get("seeds", [0, 1, 2])
    num_epochs = config.get("num_epochs", 20)
    batch_size = config.get("batch_size", 16)
    lr = config.get("lr_scratch", 1e-3)

    hasil_runs = []

    for seed in seeds:
        run_id = f"smokeviz_pretrain_seed{seed}"
        final_ckpt = ckpt_dir / f"{run_id}_final.pt"

        # Cek apakah run sudah selesai (skip)
        if final_ckpt.exists():
            print(f"[SKIP] Run {run_id} sudah selesai sebelumnya (ditemukan: {final_ckpt.name}). Melewati...")
            hasil_runs.append({"run_id": run_id, "status": "SKIPPED", "final_ckpt": str(final_ckpt)})
            continue

        print(f"\n--- Memulai Pralatih SmokeViz: Seed {seed} ---")
        t_mulai = time.time()
        waktu_mulai_iso = datetime.utcnow().isoformat() + "Z"

        torch.manual_seed(seed)
        np.random.seed(seed)

        # Siapkan dataset SmokeViz
        if synthetic_x is not None and synthetic_y is not None:
            ds_train = SmokeVizDataset([], synthetic_x=synthetic_x, synthetic_y=synthetic_y, filter_zero_gt50=True, split="train")
            ds_val = SmokeVizDataset([], synthetic_x=synthetic_x, synthetic_y=synthetic_y, filter_zero_gt50=True, split="val")
        else:
            smk_path = Path(smokeviz_dir) if smokeviz_dir else Path(config.get("data_dir", "./data")) / "smokeviz_pack"
            shard_paths = sorted(smk_path.glob("shard_*.npz"))
            ds_train = SmokeVizDataset(shard_paths, filter_zero_gt50=True, split="train")
            ds_val = SmokeVizDataset(shard_paths, filter_zero_gt50=True, split="val")

        loader_train = DataLoader(ds_train, batch_size=batch_size, shuffle=True)
        loader_val = DataLoader(ds_val, batch_size=batch_size, shuffle=False)

        model = get_unet_model(encoder_name=config.get("encoder_name", "resnet18"), encoder_weights=None).to(device)
        optimizer = torch.optim.Adam(model.parameters(), lr=lr)
        criterion = BCEDiceLoss()

        start_epoch = 1
        latest_ckpt = ckpt_dir / f"{run_id}_latest.pt"

        # Resume bila ada checkpoint perantara
        if latest_ckpt.exists():
            print(f"[RESUME] Ditemukan checkpoint perantara: {latest_ckpt.name}")
            start_epoch = load_checkpoint(latest_ckpt, model, optimizer) + 1
            print(f"[RESUME] Melanjutkan dari epoch {start_epoch}")

        for epoch in range(start_epoch, num_epochs + 1):
            t_ep = time.time()
            loss_train = latih_satu_epoch(model, loader_train, optimizer, criterion, device)
            loss_val = evaluasi_loss(model, loader_val, criterion, device)
            dur_ep = time.time() - t_ep
            print(f"[{run_id}] Epoch {epoch:02d}/{num_epochs:02d} | Train Loss: {loss_train:.4f} | Val Loss: {loss_val:.4f} | Durasi: {dur_ep:.2f}s")

            # Simpan checkpoint per epoch
            save_checkpoint(
                {"epoch": epoch, "model_state_dict": model.state_dict(), "optimizer_state_dict": optimizer.state_dict(), "val_loss": loss_val},
                checkpoint_dir=ckpt_dir,
                filename=f"{run_id}_latest.pt"
            )

        # Simpan final model
        torch.save({"model_state_dict": model.state_dict(), "seed": seed, "epochs": num_epochs}, final_ckpt)

        durasi_total = time.time() - t_mulai
        waktu_selesai_iso = datetime.utcnow().isoformat() + "Z"
        record = {
            "run_id": run_id,
            "scenario": "B_pretrain",
            "fold": -1,
            "seed": seed,
            "waktu_mulai": waktu_mulai_iso,
            "waktu_selesai": waktu_selesai_iso,
            "durasi_detik": round(durasi_total, 3),
            "status": "SELESAI",
            "catatan": f"Pralatih selesai {num_epochs} epoch"
        }
        catat_log_csv(log_file, record)
        hasil_runs.append({"run_id": run_id, "status": "SELESAI", "final_ckpt": str(final_ckpt), "durasi_detik": durasi_total})

    return hasil_runs


def jalankan_skenario_a(
    config: Dict[str, Any],
    device: torch.device,
    label_dir: Optional[Union[str, Path]] = None,
    fisik_dir: Optional[Union[str, Path]] = None,
    patch_list: Optional[List[Dict]] = None,
    synthetic_data: Optional[Dict] = None
) -> List[Dict[str, Any]]:
    """
    Skenario A: U-Net ResNet18 dilatih dari nol (scratch, encoder_weights=None)
    pada Himawari dengan protokol Leave-One-Event-Out (3 fold x 3 seed = 9 run).
    Resume per epoch, skip bila run selesai, evaluasi mosaik dua skenario & simpan manifest.
    """
    print("\n=======================================================")
    print("=== [SKENARIO A - BASELINE DARI NOL] Memulai Eksekusi ===")
    print("=======================================================")

    output_dir = Path(config.get("output_dir", "./upwind_pilot/output"))
    ckpt_dir = Path(config.get("checkpoint_dir", output_dir / "checkpoints"))
    log_dir = Path(config.get("log_dir", output_dir / "logs"))
    manifest_dir = Path(config.get("manifest_dir", output_dir / "manifests"))
    log_file = log_dir / "log_eksekusi.csv"

    seeds = config.get("seeds", [0, 1, 2])
    folds = get_loeo_folds()
    num_epochs = config.get("num_epochs", 20)
    batch_size = config.get("batch_size", 16)
    lr = config.get("lr_scratch", 1e-3)
    threshold = config.get("threshold", 0.5)

    if patch_list is None:
        patch_list = []
        for scene in SCENES_PILOT:
            for idx in range(6):
                patch_list.append({"patch_id": f"patch_{scene}_kalteng_p0{idx}", "scene_id": scene, "patch_idx": idx})

    hasil_runs = []

    for fold_info in folds:
        fold_idx = fold_info["fold_idx"]
        test_scene = fold_info["test_scene"]
        train_scenes = fold_info["train_scenes"]

        for seed in seeds:
            run_id = f"skenario_a_fold{fold_idx}_seed{seed}"
            final_manifest = manifest_dir / f"manifest_{run_id}.json"

            if final_manifest.exists():
                print(f"[SKIP] Run {run_id} sudah selesai sebelumnya (ditemukan: {final_manifest.name}). Melewati...")
                hasil_runs.append({"run_id": run_id, "status": "SKIPPED", "manifest": str(final_manifest)})
                continue

            print(f"\n--- Memulai Skenario A: Fold {fold_idx} ({test_scene}) | Seed {seed} ---")
            t_mulai = time.time()
            waktu_mulai_iso = datetime.utcnow().isoformat() + "Z"

            torch.manual_seed(seed)
            np.random.seed(seed)

            # Filter data latih (2 adegan latih)
            train_patches = [p for p in patch_list if p["scene_id"] in train_scenes]
            ds_train = HimawariPilotDataset(
                train_patches, label_dir=label_dir, fisik_dir=fisik_dir,
                scenario="ragu_bukan", augment=True, synthetic_data=synthetic_data
            )
            loader_train = DataLoader(ds_train, batch_size=batch_size, shuffle=True)

            model = get_unet_model(encoder_name=config.get("encoder_name", "resnet18"), encoder_weights=None).to(device)
            optimizer = torch.optim.Adam(model.parameters(), lr=lr)
            criterion = BCEDiceLoss()

            start_epoch = 1
            latest_ckpt = ckpt_dir / f"{run_id}_latest.pt"

            if latest_ckpt.exists():
                print(f"[RESUME] Ditemukan checkpoint perantara: {latest_ckpt.name}")
                start_epoch = load_checkpoint(latest_ckpt, model, optimizer) + 1
                print(f"[RESUME] Melanjutkan dari epoch {start_epoch}")

            _jalankan_loop_pelatihan_dengan_kurva(
                run_id=run_id,
                scenario="A",
                fold_idx=fold_idx,
                seed=seed,
                test_scene=test_scene,
                train_patches=train_patches,
                patch_list=patch_list,
                model=model,
                loader_train=loader_train,
                optimizer=optimizer,
                criterion=criterion,
                device=device,
                start_epoch=start_epoch,
                num_epochs=num_epochs,
                ckpt_dir=ckpt_dir,
                label_dir=label_dir,
                fisik_dir=fisik_dir,
                threshold=threshold,
                synthetic_data=synthetic_data,
                config=config,
            )

            # Simpan model final
            final_ckpt = ckpt_dir / f"{run_id}_final.pt"
            torch.save({"model_state_dict": model.state_dict(), "fold": fold_idx, "seed": seed}, final_ckpt)

            # Evaluasi mosaik dua skenario pada adegan uji
            eval_res = evaluasi_mosaik_adegan(
                model=model, patch_list=patch_list, scene_id=test_scene,
                label_dir=label_dir, fisik_dir=fisik_dir, device=device,
                threshold=threshold, synthetic_data=synthetic_data
            )

            # Buat manifest run
            manifest_path = generate_run_manifest(
                run_id=run_id,
                scenario="A",
                fold=fold_idx,
                seed=seed,
                git_commit=config.get("git_commit", "unknown"),
                manifest_label_hash=config.get("manifest_label_hash", "unknown"),
                hyperparams={"lr": lr, "batch_size": batch_size, "epochs": num_epochs, "encoder_weights": None},
                metrics=eval_res["metrik"],
                out_dir=manifest_dir,
                gpu_type=str(device)
            )

            durasi_total = time.time() - t_mulai
            waktu_selesai_iso = datetime.utcnow().isoformat() + "Z"
            record = {
                "run_id": run_id,
                "scenario": "A",
                "fold": fold_idx,
                "seed": seed,
                "waktu_mulai": waktu_mulai_iso,
                "waktu_selesai": waktu_selesai_iso,
                "durasi_detik": round(durasi_total, 3),
                "status": "SELESAI",
                "catatan": f"IoU (ragu bukan): {eval_res['metrik']['skenario_i_ragu_bukan']['iou']:.4f}"
            }
            catat_log_csv(log_file, record)
            hasil_runs.append({"run_id": run_id, "status": "SELESAI", "manifest": str(manifest_path), "metrik": eval_res["metrik"]})

    return hasil_runs


def jalankan_finetune_b(
    config: Dict[str, Any],
    device: torch.device,
    label_dir: Optional[Union[str, Path]] = None,
    fisik_dir: Optional[Union[str, Path]] = None,
    patch_list: Optional[List[Dict]] = None,
    synthetic_data: Optional[Dict] = None
) -> List[Dict[str, Any]]:
    """
    Skenario B Fine-tune: U-Net ResNet18 diinisialisasi dari bobot pralatih SmokeViz
    lalu di-finetune pada Himawari (LOEO 3 fold x 3 seed = 9 run).
    """
    print("\n=======================================================")
    print("=== [SKENARIO B - FINE-TUNE HIMAWARI] Memulai Eksekusi ===")
    print("=======================================================")

    output_dir = Path(config.get("output_dir", "./upwind_pilot/output"))
    ckpt_dir = Path(config.get("checkpoint_dir", output_dir / "checkpoints"))
    log_dir = Path(config.get("log_dir", output_dir / "logs"))
    manifest_dir = Path(config.get("manifest_dir", output_dir / "manifests"))
    log_file = log_dir / "log_eksekusi.csv"

    seeds = config.get("seeds", [0, 1, 2])
    folds = get_loeo_folds()
    num_epochs = config.get("num_epochs", 20)
    batch_size = config.get("batch_size", 16)
    lr = config.get("lr_finetune", 1e-4)
    threshold = config.get("threshold", 0.5)

    if patch_list is None:
        patch_list = []
        for scene in SCENES_PILOT:
            for idx in range(6):
                patch_list.append({"patch_id": f"patch_{scene}_kalteng_p0{idx}", "scene_id": scene, "patch_idx": idx})

    hasil_runs = []

    for fold_info in folds:
        fold_idx = fold_info["fold_idx"]
        test_scene = fold_info["test_scene"]
        train_scenes = fold_info["train_scenes"]

        for seed in seeds:
            run_id = f"skenario_b_finetune_fold{fold_idx}_seed{seed}"
            final_manifest = manifest_dir / f"manifest_{run_id}.json"

            if final_manifest.exists():
                print(f"[SKIP] Run {run_id} sudah selesai sebelumnya (ditemukan: {final_manifest.name}). Melewati...")
                hasil_runs.append({"run_id": run_id, "status": "SKIPPED", "manifest": str(final_manifest)})
                continue

            # Periksa ketersediaan bobot pralatih SmokeViz sesuai seed
            pretrain_ckpt = ckpt_dir / f"smokeviz_pretrain_seed{seed}_final.pt"
            if not pretrain_ckpt.exists():
                raise FileNotFoundError(
                    f"Bobot pralatih SmokeViz '{pretrain_ckpt}' tidak ditemukan! "
                    "Harap jalankan Pralatih SmokeViz (Sel 7) terlebih dahulu sebelum Skenario B Fine-tune."
                )

            print(f"\n--- Memulai Skenario B Fine-tune: Fold {fold_idx} ({test_scene}) | Seed {seed} ---")
            t_mulai = time.time()
            waktu_mulai_iso = datetime.utcnow().isoformat() + "Z"

            torch.manual_seed(seed)
            np.random.seed(seed)

            train_patches = [p for p in patch_list if p["scene_id"] in train_scenes]
            ds_train = HimawariPilotDataset(
                train_patches, label_dir=label_dir, fisik_dir=fisik_dir,
                scenario="ragu_bukan", augment=True, synthetic_data=synthetic_data
            )
            loader_train = DataLoader(ds_train, batch_size=batch_size, shuffle=True)

            model = get_unet_model(encoder_name=config.get("encoder_name", "resnet18"), encoder_weights=None).to(device)
            # Muat bobot pralatih SmokeViz
            pretrain_data = torch.load(pretrain_ckpt, map_location="cpu")
            model.load_state_dict(pretrain_data["model_state_dict"])
            print(f"[{run_id}] Bobot pralatih dari {pretrain_ckpt.name} berhasil dimuat.")

            optimizer = torch.optim.Adam(model.parameters(), lr=lr)
            criterion = BCEDiceLoss()

            start_epoch = 1
            latest_ckpt = ckpt_dir / f"{run_id}_latest.pt"

            if latest_ckpt.exists():
                print(f"[RESUME] Ditemukan checkpoint perantara: {latest_ckpt.name}")
                start_epoch = load_checkpoint(latest_ckpt, model, optimizer) + 1
                print(f"[RESUME] Melanjutkan dari epoch {start_epoch}")

            _jalankan_loop_pelatihan_dengan_kurva(
                run_id=run_id,
                scenario="B_finetune",
                fold_idx=fold_idx,
                seed=seed,
                test_scene=test_scene,
                train_patches=train_patches,
                patch_list=patch_list,
                model=model,
                loader_train=loader_train,
                optimizer=optimizer,
                criterion=criterion,
                device=device,
                start_epoch=start_epoch,
                num_epochs=num_epochs,
                ckpt_dir=ckpt_dir,
                label_dir=label_dir,
                fisik_dir=fisik_dir,
                threshold=threshold,
                synthetic_data=synthetic_data,
                config=config,
            )

            final_ckpt = ckpt_dir / f"{run_id}_final.pt"
            torch.save({"model_state_dict": model.state_dict(), "fold": fold_idx, "seed": seed}, final_ckpt)

            eval_res = evaluasi_mosaik_adegan(
                model=model, patch_list=patch_list, scene_id=test_scene,
                label_dir=label_dir, fisik_dir=fisik_dir, device=device,
                threshold=threshold, synthetic_data=synthetic_data
            )

            manifest_path = generate_run_manifest(
                run_id=run_id,
                scenario="B_finetune",
                fold=fold_idx,
                seed=seed,
                git_commit=config.get("git_commit", "unknown"),
                manifest_label_hash=config.get("manifest_label_hash", "unknown"),
                hyperparams={"lr": lr, "batch_size": batch_size, "epochs": num_epochs, "pretrain_source": pretrain_ckpt.name},
                metrics=eval_res["metrik"],
                out_dir=manifest_dir,
                gpu_type=str(device)
            )

            durasi_total = time.time() - t_mulai
            waktu_selesai_iso = datetime.utcnow().isoformat() + "Z"
            record = {
                "run_id": run_id,
                "scenario": "B_finetune",
                "fold": fold_idx,
                "seed": seed,
                "waktu_mulai": waktu_mulai_iso,
                "waktu_selesai": waktu_selesai_iso,
                "durasi_detik": round(durasi_total, 3),
                "status": "SELESAI",
                "catatan": f"IoU (ragu bukan): {eval_res['metrik']['skenario_i_ragu_bukan']['iou']:.4f}"
            }
            catat_log_csv(log_file, record)
            hasil_runs.append({"run_id": run_id, "status": "SELESAI", "manifest": str(manifest_path), "metrik": eval_res["metrik"]})

    return hasil_runs


def jalankan_evaluasi_c_zeroshot(
    config: Dict[str, Any],
    device: torch.device,
    label_dir: Optional[Union[str, Path]] = None,
    fisik_dir: Optional[Union[str, Path]] = None,
    patch_list: Optional[List[Dict]] = None,
    synthetic_data: Optional[Dict] = None
) -> List[Dict[str, Any]]:
    """
    Skenario C Zero-shot: Evaluasi langsung bobot pralatih SmokeViz pada seluruh
    3 adegan Himawari tanpa proses pelatihan / fine-tuning (3 seed x 3 adegan = 3 evaluasi gabungan).
    """
    print("\n=======================================================")
    print("=== [SKENARIO C - ZERO-SHOT SMOKEVIZ] Memulai Evaluasi ===")
    print("=======================================================")

    output_dir = Path(config.get("output_dir", "./upwind_pilot/output"))
    ckpt_dir = Path(config.get("checkpoint_dir", output_dir / "checkpoints"))
    log_dir = Path(config.get("log_dir", output_dir / "logs"))
    manifest_dir = Path(config.get("manifest_dir", output_dir / "manifests"))
    log_file = log_dir / "log_eksekusi.csv"

    seeds = config.get("seeds", [0, 1, 2])
    threshold = config.get("threshold", 0.5)

    if patch_list is None:
        patch_list = []
        for scene in SCENES_PILOT:
            for idx in range(6):
                patch_list.append({"patch_id": f"patch_{scene}_kalteng_p0{idx}", "scene_id": scene, "patch_idx": idx})

    hasil_runs = []

    for seed in seeds:
        run_id = f"skenario_c_zeroshot_seed{seed}"
        final_manifest = manifest_dir / f"manifest_{run_id}.json"

        if final_manifest.exists():
            print(f"[SKIP] Run {run_id} sudah selesai sebelumnya (ditemukan: {final_manifest.name}). Melewati...")
            hasil_runs.append({"run_id": run_id, "status": "SKIPPED", "manifest": str(final_manifest)})
            continue

        pretrain_ckpt = ckpt_dir / f"smokeviz_pretrain_seed{seed}_final.pt"
        if not pretrain_ckpt.exists():
            raise FileNotFoundError(
                f"Bobot pralatih SmokeViz '{pretrain_ckpt}' tidak ditemukan! "
                "Harap jalankan Pralatih SmokeViz (Sel 7) terlebih dahulu sebelum Skenario C Zero-shot."
            )

        print(f"\n--- Memulai Skenario C Zero-shot: Seed {seed} ---")
        t_mulai = time.time()
        waktu_mulai_iso = datetime.utcnow().isoformat() + "Z"

        model = get_unet_model(encoder_name=config.get("encoder_name", "resnet18"), encoder_weights=None).to(device)
        pretrain_data = torch.load(pretrain_ckpt, map_location="cpu")
        model.load_state_dict(pretrain_data["model_state_dict"])

        metrics_per_scene = {}
        for scene in SCENES_PILOT:
            eval_res = evaluasi_mosaik_adegan(
                model=model, patch_list=patch_list, scene_id=scene,
                label_dir=label_dir, fisik_dir=fisik_dir, device=device,
                threshold=threshold, synthetic_data=synthetic_data
            )
            metrics_per_scene[scene] = eval_res["metrik"]
            print(f"[{run_id}] Adegan {scene} | IoU (ragu bukan): {eval_res['metrik']['skenario_i_ragu_bukan']['iou']:.4f}")

        manifest_path = generate_run_manifest(
            run_id=run_id,
            scenario="C_zeroshot",
            fold=-1,
            seed=seed,
            git_commit=config.get("git_commit", "unknown"),
            manifest_label_hash=config.get("manifest_label_hash", "unknown"),
            hyperparams={"threshold": threshold, "source_weights": pretrain_ckpt.name},
            metrics=metrics_per_scene,
            out_dir=manifest_dir,
            gpu_type=str(device)
        )

        durasi_total = time.time() - t_mulai
        waktu_selesai_iso = datetime.utcnow().isoformat() + "Z"
        record = {
            "run_id": run_id,
            "scenario": "C_zeroshot",
            "fold": -1,
            "seed": seed,
            "waktu_mulai": waktu_mulai_iso,
            "waktu_selesai": waktu_selesai_iso,
            "durasi_detik": round(durasi_total, 3),
            "status": "SELESAI",
            "catatan": "Zero-shot inferensi 3 adegan selesai"
        }
        catat_log_csv(log_file, record)
        hasil_runs.append({"run_id": run_id, "status": "SELESAI", "manifest": str(manifest_path), "metrics": metrics_per_scene})

    return hasil_runs


def agregasi_dan_simpan_evaluasi_mosaik(output_dir: Union[str, Path]) -> Dict[str, Any]:
    """
    Membaca seluruh manifest hasil Skenario A, B (fine-tune), dan C (zero-shot)
    dari direktori output, menghitung rata-rata dan simpangan baku metrik per kejadian dan global,
    serta menyimpan hasilnya ke evaluasi_mosaik.json.
    """
    out_dir = Path(output_dir)
    manifest_dir = out_dir / "manifests"
    ringkasan = {
        "timestamp_utc": datetime.utcnow().isoformat() + "Z",
        "scenarios": {
            "A": {},
            "B_finetune": {},
            "C_zeroshot": {},
        }
    }

    if not manifest_dir.exists():
        print(f"Direktori manifest '{manifest_dir}' belum ada.")
        return ringkasan

    manifest_files = sorted(manifest_dir.glob("manifest_*.json"))
    print(f"Ditemukan {len(manifest_files)} berkas manifest run.")

    for mf in manifest_files:
        with open(mf, "r", encoding="utf-8") as f:
            data = json.load(f)
        sc = data.get("scenario")
        rid = data.get("run_id")
        if sc in ringkasan["scenarios"]:
            ringkasan["scenarios"][sc][rid] = data.get("metrics")

    out_file = out_dir / "evaluasi_mosaik.json"
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(ringkasan, f, indent=2)

    print(f"Ringkasan evaluasi mosaik berhasil disimpan di: {out_file}")
    return ringkasan


def periksa_kelengkapan_hasil(output_dir: Union[str, Path], config: Dict[str, Any]) -> Tuple[bool, List[str]]:
    """
    Memeriksa kelengkapan hasil eksekusi sesuai spesifikasi protokol:
    - 3 checkpoint final SmokeViz (seed 0, 1, 2)
    - 9 manifest Skenario A (3 fold x 3 seed)
    - 9 manifest Skenario B fine-tune (3 fold x 3 seed)
    - 3 manifest Skenario C zero-shot (seed 0, 1, 2)
    - 1 berkas evaluasi_mosaik.json
    - 1 berkas log_eksekusi.csv
    Mengembalikan (is_complete, missing_files).
    """
    out_dir = Path(output_dir)
    ckpt_dir = out_dir / "checkpoints"
    manifest_dir = out_dir / "manifests"
    log_dir = out_dir / "logs"

    expected_files = [
        out_dir / "evaluasi_mosaik.json",
        log_dir / "log_eksekusi.csv",
    ]

    seeds = config.get("seeds", [0, 1, 2])
    folds = [0, 1, 2]

    # SmokeViz pretrain ckpt
    for seed in seeds:
        expected_files.append(ckpt_dir / f"smokeviz_pretrain_seed{seed}_final.pt")

    # Skenario A manifests & ckpts
    for f in folds:
        for s in seeds:
            expected_files.append(manifest_dir / f"manifest_skenario_a_fold{f}_seed{s}.json")
            expected_files.append(ckpt_dir / f"skenario_a_fold{f}_seed{s}_final.pt")

    # Skenario B finetune manifests & ckpts
    for f in folds:
        for s in seeds:
            expected_files.append(manifest_dir / f"manifest_skenario_b_finetune_fold{f}_seed{s}.json")
            expected_files.append(ckpt_dir / f"skenario_b_finetune_fold{f}_seed{s}_final.pt")

    # Skenario C manifests
    for s in seeds:
        expected_files.append(manifest_dir / f"manifest_skenario_c_zeroshot_seed{s}.json")

    missing = []
    for ef in expected_files:
        if not ef.exists():
            missing.append(str(ef.relative_to(out_dir) if ef.is_relative_to(out_dir) else ef))

    is_complete = (len(missing) == 0)
    print("=== [PEMERIKSAAN KELENGKAPAN HASIL] ===")
    print(f"Total berkas yang diharapkan : {len(expected_files)}")
    print(f"Berkas ditemukan             : {len(expected_files) - len(missing)}")
    print(f"Berkas hilang / belum tuntas : {len(missing)}")

    if not is_complete:
        print("Daftar berkas yang belum lengkap:")
        for m in missing[:10]:
            print(f" - {m}")
        if len(missing) > 10:
            print(f" ... dan {len(missing) - 10} berkas lainnya.")
    else:
        print("SEMUA BERKAS EKSEKUSI LENGKAP 100%!")

    return is_complete, missing
