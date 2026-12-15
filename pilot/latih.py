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
from eval.metrik import hitung_metrik_biner

SCENES_G2_AKTIF: Tuple[str, ...] = (
    "kalteng_2019-09-24",
    "kalteng_2019-10-18",
    "kalteng_2023-10-02",
)
LANGKAH_DIAGNOSTIK_G2: Tuple[int, ...] = (50, 100, 200, 300)
DEFAULT_LAPORAN_G2_V3 = Path(__file__).resolve().parent.parent / "docs" / "laporan" / "2026-12-12_dataset-g2-v3.md"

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


def _parse_angka_id(teks: str) -> float:
    """Konversi angka desimal format koma/titik & pemisah ribuan titik menjadi float."""
    bersih = teks.strip().replace("`", "").replace("*", "").replace("%", "").strip()
    if "," in bersih:
        bersih = bersih.replace(".", "").replace(",", ".")
    return float(bersih)


def _parse_int_id(teks: str) -> int:
    bersih = teks.strip().replace("`", "").replace("*", "").replace(".", "").replace(",", "").strip()
    return int(bersih)


def muat_pembanding_g2_dari_laporan(
    laporan_path: Union[str, Path] = DEFAULT_LAPORAN_G2_V3,
) -> Dict[str, Any]:
    """Membaca angka baseline Otsu B01/B03 dan C2 (argmax) dari laporan dataset-g2-v3."""
    path = Path(laporan_path)
    if not path.is_file():
        raise FileNotFoundError(f"Berkas laporan pembanding tidak ditemukan: {path}")

    hasil: Dict[str, Any] = {
        "sumber_laporan": path.name,
        "Otsu B01": {},
        "Otsu B03": {},
        "C2 (argmax)": {},
    }
    alias = {
        "Otsu B01": "Otsu B01",
        "Otsu B03": "Otsu B03",
        "C2 (`argmax`)": "C2 (argmax)",
        "C2 (argmax)": "C2 (argmax)",
    }

    bagian = ""
    for line in path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if s.startswith("### 2.1"):
            bagian = "positif"
            continue
        if s.startswith("### 2.2"):
            bagian = "negatif"
            continue
        if s.startswith("### 2.3") or s.startswith("## 3."):
            bagian = ""
            continue
        if not s.startswith("|") or s.startswith("| :---") or s.startswith("| Metode"):
            continue
        cols = [c.strip() for c in s.strip("|").split("|")]
        if bagian == "positif" and len(cols) >= 11:
            metode_raw = cols[0].replace("**", "").strip()
            metode = alias.get(metode_raw)
            if not metode:
                continue
            adegan_raw = cols[1].replace("**", "").replace("`", "").strip()
            kunci = "rata_rata_positif" if "Rata-rata" in adegan_raw else adegan_raw
            hasil[metode][kunci] = {
                "skenario_i": {
                    "iou": _parse_angka_id(cols[3]),
                    "dice": _parse_angka_id(cols[4]),
                    "presisi": _parse_angka_id(cols[5]),
                    "recall": _parse_angka_id(cols[6]),
                },
                "skenario_ii": {
                    "iou": _parse_angka_id(cols[7]),
                    "dice": _parse_angka_id(cols[8]),
                    "presisi": _parse_angka_id(cols[9]),
                    "recall": _parse_angka_id(cols[10]),
                },
            }
        elif bagian == "negatif" and len(cols) >= 5:
            metode_raw = cols[0].replace("**", "").strip()
            metode = alias.get(metode_raw)
            if not metode:
                continue
            hasil[metode]["kalteng_2019-10-18"] = {
                "is_negatif": True,
                "positif_palsu_px": _parse_int_id(cols[2]),
                "total_piksel": _parse_int_id(cols[3]),
                "persen_positif_palsu": _parse_angka_id(cols[4]),
                "iou": None,
                "dice": None,
            }
    return hasil


def _rangkum_seed_g2(vals: List[float]) -> Dict[str, float]:
    """Hitung mean dan SD sampel (ddof=1 bila n>=2) antar-seed."""
    if not vals:
        return {"mean": 0.0, "sd": 0.0, "n": 0}
    arr = np.asarray(vals, dtype=np.float64)
    sd = float(np.std(arr, ddof=1)) if len(vals) >= 2 else 0.0
    return {"mean": round(float(np.mean(arr)), 4), "sd": round(sd, 4), "n": len(vals)}


def evaluasi_eksternal_g2(
    model: nn.Module,
    g2_dir: Optional[Union[str, Path]],
    device: torch.device,
    threshold: float = 0.5,
    scenes: Tuple[str, ...] = SCENES_G2_AKTIF,
    synthetic_g2: Optional[Dict[str, Tuple[np.ndarray, np.ndarray, np.ndarray]]] = None,
) -> Dict[str, Any]:
    """
    Evaluasi model pada dataset_g2_v3 (3 adegan Kalteng aktif; Riau dikecualikan)
    menggunakan `eval.metrik.hitung_metrik_biner` untuk skenario (i) dan (ii).
    Adegan negatif hanya melaporkan piksel positif palsu dan persentasenya (tanpa IoU).
    """
    from pilot.dataset import render_himawari_rgb

    model.eval()
    g2_path = Path(g2_dir) if g2_dir is not None else None
    fisik_g2 = (g2_path / "fisik") if g2_path is not None else None
    label_g2 = (g2_path / "label") if g2_path is not None else None

    per_adegan: Dict[str, Any] = {}
    pos_sids: List[str] = []

    with torch.no_grad():
        for scene_id in scenes:
            patch_probs: List[np.ndarray] = []
            patch_labels: List[np.ndarray] = []
            patch_lbs: List[np.ndarray] = []

            for idx in range(6):
                pid = f"patch_{scene_id}_kalteng_p0{idx}"
                if synthetic_g2 and pid in synthetic_g2:
                    arr_img, raw_lbl, raw_lb = synthetic_g2[pid]
                    if arr_img.shape[0] == 15:
                        rgb = render_himawari_rgb(arr_img)
                    else:
                        rgb = arr_img.astype(np.float32)
                else:
                    if fisik_g2 is None or label_g2 is None:
                        raise ValueError("g2_dir wajib diisi bila synthetic_g2 tidak disediakan.")
                    npz_fis = np.load(fisik_g2 / f"{pid}.npz", allow_pickle=False)
                    npz_lbl = np.load(label_g2 / f"{pid}.npz", allow_pickle=False)
                    rgb = render_himawari_rgb(npz_fis["features"])
                    raw_lbl = npz_lbl["label"]
                    raw_lb = npz_lbl["luar_bingkai"]

                x = torch.from_numpy(rgb).float().unsqueeze(0).to(device)
                logits = model(x)
                probs = torch.sigmoid(logits).squeeze().cpu().numpy()
                patch_probs.append(probs)
                patch_labels.append(raw_lbl)
                patch_lbs.append(raw_lb)

            mosaik_prob = rakit_mosaik_prediksi_460x640(patch_probs)
            lbl_mosaik, lb_mosaik = rakit_mosaik_label_460x640(patch_labels, patch_lbs)

            y_true = (lbl_mosaik == 1).astype(np.uint8)
            valid_mask = (lb_mosaik == 0).astype(np.uint8)
            ragu_mask_ii = ((lbl_mosaik == 255) | (lbl_mosaik == 2) | (lbl_mosaik == 3)).astype(np.uint8)

            met_i = hitung_metrik_biner(
                mosaik_prob, y_true, threshold=threshold, ragu_mask=None, valid_mask=valid_mask
            )
            met_ii = hitung_metrik_biner(
                mosaik_prob, y_true, threshold=threshold, ragu_mask=ragu_mask_ii, valid_mask=valid_mask
            )

            if met_i["iou"] is None:
                per_adegan[scene_id] = {
                    "is_negatif": True,
                    "positif_palsu_px": int(met_i["fp"]),
                    "total_piksel_valid": int(met_i["total_piksel_valid"]),
                    "persen_positif_palsu": round(float(met_i["laju_luas_positif_palsu"]) * 100.0, 4),
                    "iou": None,
                    "dice": None,
                }
            else:
                pos_sids.append(scene_id)
                per_adegan[scene_id] = {
                    "is_negatif": False,
                    "skenario_i": {
                        "iou": round(float(met_i["iou"]), 4),
                        "dice": round(float(met_i["f1"]), 4),
                        "presisi": round(float(met_i["presisi"]), 4),
                        "recall": round(float(met_i["recall"]), 4),
                    },
                    "skenario_ii": {
                        "iou": round(float(met_ii["iou"]), 4),
                        "dice": round(float(met_ii["f1"]), 4),
                        "presisi": round(float(met_ii["presisi"]), 4),
                        "recall": round(float(met_ii["recall"]), 4),
                    },
                }

    rata_rata_positif: Dict[str, Any] = {}
    if pos_sids:
        for sk in ("skenario_i", "skenario_ii"):
            rata_rata_positif[sk] = {
                m: round(float(np.mean([per_adegan[s][sk][m] for s in pos_sids])), 4)
                for m in ("iou", "dice", "presisi", "recall")
            }

    return {
        "per_adegan": per_adegan,
        "rata_rata_positif": rata_rata_positif,
        "adegan_positif": pos_sids,
    }


def jalankan_skenario_a_eksternal_g2(
    config: Dict[str, Any],
    device: torch.device,
    label_dir: Optional[Union[str, Path]] = None,
    fisik_dir: Optional[Union[str, Path]] = None,
    g2_dir: Optional[Union[str, Path]] = None,
    patch_list: Optional[List[Dict]] = None,
    synthetic_train: Optional[Dict[str, Tuple[np.ndarray, np.ndarray, np.ndarray]]] = None,
    synthetic_g2: Optional[Dict[str, Tuple[np.ndarray, np.ndarray, np.ndarray]]] = None,
    laporan_pembanding: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """
    Latih Skenario A (U-Net ResNet18 scratch) pada SELURUH 18 patch berlabel Gelombang 1
    (tanpa validasi atau pemilihan langkah) lalu evaluasi eksternal pada dataset_g2_v3.

    ANGKA UTAMA = langkah terakhir (`target_steps`, bawaan 300).
    Metrik di `langkah_diagnostik` (50/100/200/300) hanya DIAGNOSTIK saja.
    """
    import hashlib

    output_dir = Path(config.get("output_dir", "./upwind_pilot/eksternal_g2"))
    ckpt_dir = Path(config.get("checkpoint_dir", output_dir / "checkpoints"))
    output_dir.mkdir(parents=True, exist_ok=True)
    ckpt_dir.mkdir(parents=True, exist_ok=True)

    lbl_path = Path(label_dir or config.get("label_dir", "")) if (label_dir or config.get("label_dir")) else None
    fis_path = Path(fisik_dir or config.get("fisik_dir", "")) if (fisik_dir or config.get("fisik_dir")) else None
    ext_path = Path(g2_dir or config.get("g2_dir", "")) if (g2_dir or config.get("g2_dir")) else None

    expected_hash = str(config.get("manifest_label_hash", "d5fa1260d3ea6d335485802592591718b23d143d33d5f5253f478d8b797cdc37"))
    if lbl_path is not None and (lbl_path / "manifest.json").is_file():
        actual_hash = hashlib.sha256((lbl_path / "manifest.json").read_bytes()).hexdigest()
        if actual_hash.lower() != expected_hash.lower():
            raise RuntimeError(
                f"SHA256 manifest label Gelombang 1 ({actual_hash}) tidak cocok dengan manifest_label_hash ({expected_hash})!"
            )

    if patch_list is None:
        patch_list = [
            {"patch_id": f"patch_{scene}_kalteng_p0{idx}", "scene_id": scene, "patch_idx": idx}
            for scene in SCENES_PILOT
            for idx in range(6)
        ]

    # Pastikan TIDAK ADA adegan G2 yang bocor ke data latih (hanya SCENES_PILOT Gelombang 1)
    set_g2 = set(SCENES_G2_AKTIF) | {"riau_2019-08-12"}
    train_patches = [p for p in patch_list if p.get("scene_id") in SCENES_PILOT]
    bocor = [p for p in train_patches if p.get("scene_id") in set_g2]
    if bocor or not train_patches:
        raise ValueError(f"Kebocoran/kekosongan data latih Gelombang 1 terdeteksi: bocor={bocor}, total={len(train_patches)}")

    seeds = [int(s) for s in config.get("seeds", [0, 1, 2])]
    target_steps = int(config.get("target_steps", config.get("num_epochs", 300)))
    batch_size = int(config.get("batch_size", 16))
    lr = float(config.get("lr_scratch", 1e-3))
    threshold = float(config.get("threshold", 0.5))
    encoder_name = str(config.get("encoder_name", "resnet18"))
    langkah_diag = tuple(sorted(set(int(s) for s in config.get("langkah_diagnostik", LANGKAH_DIAGNOSTIK_G2) if int(s) <= target_steps)))

    per_seed: Dict[str, Any] = {}
    for seed in seeds:
        torch.manual_seed(seed)
        np.random.seed(seed)

        ds_train = HimawariPilotDataset(
            train_patches,
            label_dir=lbl_path,
            fisik_dir=fis_path,
            scenario="ragu_bukan",
            augment=True,
            synthetic_data=synthetic_train,
        )
        loader_train = DataLoader(ds_train, batch_size=batch_size, shuffle=True)

        model = get_unet_model(encoder_name=encoder_name, encoder_weights=None).to(device)
        optimizer = torch.optim.Adam(model.parameters(), lr=lr)
        criterion = BCEDiceLoss()

        step_count = 0
        epoch = 0
        diagnostik_per_langkah: Dict[str, Any] = {}
        t_mulai = time.time()

        while step_count < target_steps:
            epoch += 1
            model.train()
            for batch in loader_train:
                images = batch["image"].to(device)
                targets = batch["target"].to(device)
                optimizer.zero_grad()
                logits = model(images)
                loss = criterion(logits, targets)
                loss.backward()
                optimizer.step()
                step_count += 1

                if step_count in langkah_diag:
                    diag_ev = evaluasi_eksternal_g2(
                        model=model, g2_dir=ext_path, device=device, threshold=threshold, synthetic_g2=synthetic_g2
                    )
                    diag_ev["catatan"] = "DIAGNOSTIK SAJA — dilarang dipakai untuk memilih langkah terbaik"
                    diagnostik_per_langkah[str(step_count)] = diag_ev

                if step_count >= target_steps:
                    break

        eval_akhir = (
            diagnostik_per_langkah[str(target_steps)]
            if str(target_steps) in diagnostik_per_langkah
            else evaluasi_eksternal_g2(model=model, g2_dir=ext_path, device=device, threshold=threshold, synthetic_g2=synthetic_g2)
        )

        final_ckpt = ckpt_dir / f"skenario_a_g1_semua_steps{target_steps}_seed{seed}_final.pt"
        torch.save({"model_state_dict": model.state_dict(), "seed": seed, "target_steps": target_steps, "epochs": epoch}, final_ckpt)

        seed_payload = {
            "mode": "latih_g1_semua_evaluasi_eksternal_g2",
            "scenario": "A",
            "seed": seed,
            "jumlah_patch_latih": len(train_patches),
            "adegan_latih": list(SCENES_PILOT),
            "adegan_uji_g2": list(SCENES_G2_AKTIF),
            "manifest_label_hash": expected_hash,
            "hyperparams": {"encoder_name": encoder_name, "encoder_weights": None, "lr": lr, "batch_size": batch_size, "target_steps": target_steps, "epochs_tercapai": epoch, "threshold": threshold},
            "durasi_detik": round(time.time() - t_mulai, 3),
            "angka_utama_langkah_akhir": eval_akhir,
            "diagnostik_per_langkah": diagnostik_per_langkah,
            "catatan_metodologi": "ANGKA UTAMA = langkah terakhir. Metrik langkah 50/100/200/300 hanya DIAGNOSTIK.",
        }
        seed_json = output_dir / f"eksternal_g2_skenario_a_seed{seed}.json"
        seed_json.write_text(json.dumps(seed_payload, indent=2, ensure_ascii=False), encoding="utf-8")
        per_seed[str(seed)] = seed_payload

    # Agregasi antar-seed pada angka utama (langkah akhir)
    agregasi_per_adegan: Dict[str, Any] = {}
    for sid in SCENES_G2_AKTIF:
        samp_first = per_seed[str(seeds[0])]["angka_utama_langkah_akhir"]["per_adegan"][sid]
        if samp_first["is_negatif"]:
            fp_vals = [per_seed[str(s)]["angka_utama_langkah_akhir"]["per_adegan"][sid]["positif_palsu_px"] for s in seeds]
            pct_vals = [per_seed[str(s)]["angka_utama_langkah_akhir"]["per_adegan"][sid]["persen_positif_palsu"] for s in seeds]
            agregasi_per_adegan[sid] = {
                "is_negatif": True,
                "positif_palsu_px": _rangkum_seed_g2([float(x) for x in fp_vals]),
                "persen_positif_palsu": _rangkum_seed_g2(pct_vals),
                "iou": None,
                "dice": None,
            }
        else:
            agregasi_per_adegan[sid] = {"is_negatif": False}
            for sk in ("skenario_i", "skenario_ii"):
                agregasi_per_adegan[sid][sk] = {
                    m: _rangkum_seed_g2([per_seed[str(s)]["angka_utama_langkah_akhir"]["per_adegan"][sid][sk][m] for s in seeds])
                    for m in ("iou", "dice", "presisi", "recall")
                }

    agregasi_rata_positif: Dict[str, Any] = {}
    for sk in ("skenario_i", "skenario_ii"):
        agregasi_rata_positif[sk] = {
            m: _rangkum_seed_g2([per_seed[str(s)]["angka_utama_langkah_akhir"]["rata_rata_positif"][sk][m] for s in seeds])
            for m in ("iou", "dice", "presisi", "recall")
        }

    pembanding = None
    lap_path = Path(laporan_pembanding) if laporan_pembanding else DEFAULT_LAPORAN_G2_V3
    if lap_path.is_file():
        pembanding = muat_pembanding_g2_dari_laporan(lap_path)

    ringkasan = {
        "mode": "latih_g1_semua_evaluasi_eksternal_g2",
        "target_steps": target_steps,
        "seeds": seeds,
        "manifest_label_hash": expected_hash,
        "catatan_sd": "SD (ddof=1) hanya mencerminkan variansi antar-seed, bukan variansi adegan.",
        "agregasi_per_adegan": agregasi_per_adegan,
        "agregasi_rata_positif": agregasi_rata_positif,
        "pembanding_dari_laporan": pembanding,
        "berkas_per_seed": [f"eksternal_g2_skenario_a_seed{s}.json" for s in seeds],
    }
    (output_dir / "eksternal_g2_ringkasan.json").write_text(json.dumps(ringkasan, indent=2, ensure_ascii=False), encoding="utf-8")

    # Tulis tabel Markdown ringkas
    baris_md = [
        "# Ringkasan Evaluasi Eksternal `dataset_g2_v3` (Skenario A G1 Semua, Langkah Akhir)",
        "",
        "| Adegan | Skenario A IoU (i) (mean ± SD) | Skenario A IoU (ii) (mean ± SD) | Otsu B01 (i) / (ii) | C2 argmax (i) / (ii) |",
        "| :--- | :---: | :---: | :---: | :---: |",
    ]
    for sid in SCENES_G2_AKTIF:
        ad = agregasi_per_adegan[sid]
        ob1 = pembanding["Otsu B01"].get(sid, {}) if pembanding else {}
        c2v = pembanding["C2 (argmax)"].get(sid, {}) if pembanding else {}
        if ad["is_negatif"]:
            fp_m = ad["positif_palsu_px"]
            pc_m = ad["persen_positif_palsu"]
            o_str = f"{ob1.get('positif_palsu_px', '-')} px ({ob1.get('persen_positif_palsu', '-')}%)" if ob1 else "-"
            c_str = f"{c2v.get('positif_palsu_px', '-')} px ({c2v.get('persen_positif_palsu', '-')}%)" if c2v else "-"
            baris_md.append(f"| `{sid}` *(negatif)* | FP: {fp_m['mean']:.1f} ± {fp_m['sd']:.1f} px ({pc_m['mean']:.2f}%) | FP: sama (IoU tak terdefinisi) | FP: {o_str} | FP: {c_str} |")
        else:
            s1, s2 = ad["skenario_i"]["iou"], ad["skenario_ii"]["iou"]
            o_str = f"{ob1['skenario_i']['iou']:.4f} / {ob1['skenario_ii']['iou']:.4f}" if "skenario_i" in ob1 else "-"
            c_str = f"{c2v['skenario_i']['iou']:.4f} / {c2v['skenario_ii']['iou']:.4f}" if "skenario_i" in c2v else "-"
            baris_md.append(f"| `{sid}` | {s1['mean']:.4f} ± {s1['sd']:.4f} | {s2['mean']:.4f} ± {s2['sd']:.4f} | {o_str} | {c_str} |")
    r1, r2 = agregasi_rata_positif["skenario_i"]["iou"], agregasi_rata_positif["skenario_ii"]["iou"]
    ro = pembanding["Otsu B01"].get("rata_rata_positif", {}) if pembanding else {}
    rc = pembanding["C2 (argmax)"].get("rata_rata_positif", {}) if pembanding else {}
    ro_str = f"{ro['skenario_i']['iou']:.4f} / {ro['skenario_ii']['iou']:.4f}" if "skenario_i" in ro else "-"
    rc_str = f"{rc['skenario_i']['iou']:.4f} / {rc['skenario_ii']['iou']:.4f}" if "skenario_i" in rc else "-"
    baris_md.append(f"| **Rata-rata (2 positif)** | **{r1['mean']:.4f} ± {r1['sd']:.4f}** | **{r2['mean']:.4f} ± {r2['sd']:.4f}** | {ro_str} | {rc_str} |")
    (output_dir / "eksternal_g2_tabel.md").write_text("\n".join(baris_md) + "\n", encoding="utf-8")

    return ringkasan
