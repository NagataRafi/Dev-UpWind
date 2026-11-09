"""
Modul alur pelatihan dan evaluasi untuk pilot Colab Upwind:
1. Fungsi loss gabungan BCE + Dice dengan dukungan ignore_index (255)
2. Mekanisme simpan dan resume checkpoint per epoch
3. Pembuatan manifest run komprehensif (seed, commit hash, manifest label hash, versi lib, GPU, waktu)
"""

import os
import json
import time
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Union
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

from pilot.metrik import rakit_mosaik_prediksi_460x640, rakit_mosaik_label_460x640, evaluasi_mosaik_dua_skenario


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
