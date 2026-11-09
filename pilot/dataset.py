"""
Modul dataset untuk pilot Colab Upwind:
1. Pemuat dataset Himawari RGB True Color & Label Konsensus 4-Kelas
2. Pemuat dataset SmokeViz GOES ABI (pralatih / zero-shot)
3. Pembagi lipatan Leave-One-Event-Out (LOEO) 3 kejadian tanpa bocor
"""

import json
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Union
import numpy as np
import torch
from torch.utils.data import Dataset

SLICES_KALTENG = [
    (0, 256, 0, 256),      # p00
    (0, 256, 192, 448),    # p01
    (0, 256, 384, 640),    # p02
    (204, 460, 0, 256),    # p03
    (204, 460, 192, 448),  # p04
    (204, 460, 384, 640),  # p05
]

SCENES_PILOT = [
    "asap_2019-09-05",
    "asap_2019-09-14",
    "terkini_2026-10-23",
]


def render_himawari_rgb(
    features: np.ndarray,
    max_ref: float = 0.75,
    gamma: float = 1.2
) -> np.ndarray:
    """
    Konversi kanal fisik Himawari (B03 Red di indeks 2, B02 Green di indeks 1,
    B01 Blue di indeks 0) ke format citra RGB normalisasi [0.0, 1.0].
    Resep resmi pipeline: albedo peregangan tetap 0.0 s.d. max_ref (0.75) dengan koreksi gamma 1.2.
    """
    b03 = np.clip(features[2] / max_ref, 0.0, 1.0) ** (1.0 / gamma)
    b02 = np.clip(features[1] / max_ref, 0.0, 1.0) ** (1.0 / gamma)
    b01 = np.clip(features[0] / max_ref, 0.0, 1.0) ** (1.0 / gamma)
    rgb = np.stack([b03, b02, b01], axis=0).astype(np.float32)
    return rgb


def get_loeo_folds(scenes: Optional[List[str]] = None) -> List[Dict[str, Union[str, List[str]]]]:
    """
    Menghasilkan 3 lipatan LOEO (Leave-One-Event-Out).
    Setiap lipatan memegang tepat 1 kejadian uji dan 2 kejadian latih.
    Semua patch suatu kejadian selalu berada dalam partisi yang sama (tanpa bocor).
    """
    if scenes is None:
        scenes = list(SCENES_PILOT)

    folds = []
    for i, test_scene in enumerate(scenes):
        train_scenes = [s for j, s in enumerate(scenes) if j != i]
        folds.append({
            "fold_idx": i,
            "test_scene": test_scene,
            "train_scenes": train_scenes,
        })
    return folds


class HimawariPilotDataset(Dataset):
    """
    Dataset PyTorch untuk patch Himawari (256x256) RGB.
    Mendukung dua skenario target label:
      - 'ragu_bukan' : kelas 1 -> 1, kelas 0/2/3 -> 0, luar_bingkai -> ignore (255)
      - 'ragu_ignore': kelas 1 -> 1, kelas 0 -> 0, kelas 2/3/luar_bingkai -> ignore (255)
    """

    def __init__(
        self,
        patch_list: List[Dict],
        label_dir: Optional[Union[str, Path]] = None,
        fisik_dir: Optional[Union[str, Path]] = None,
        scenario: str = "ragu_bukan",
        augment: bool = False,
        synthetic_data: Optional[Dict[str, Tuple[np.ndarray, np.ndarray, np.ndarray]]] = None,
    ):
        self.patch_list = patch_list
        self.label_dir = Path(label_dir) if label_dir is not None else None
        self.fisik_dir = Path(fisik_dir) if fisik_dir is not None else None
        self.scenario = scenario
        self.augment = augment
        self.synthetic_data = synthetic_data or {}

        if scenario not in ("ragu_bukan", "ragu_ignore"):
            raise ValueError(f"Skenario tidak dikenal: {scenario}. Pilih 'ragu_bukan' atau 'ragu_ignore'.")

    def __len__(self) -> int:
        return len(self.patch_list)

    def __getitem__(self, idx: int) -> Dict[str, torch.Tensor]:
        patch_info = self.patch_list[idx]
        patch_id = patch_info["patch_id"]

        if patch_id in self.synthetic_data:
            rgb, lbl, lb = self.synthetic_data[patch_id]
        else:
            npz_lbl = np.load(self.label_dir / f"{patch_id}.npz")
            npz_fis = np.load(self.fisik_dir / f"{patch_id}.npz")
            rgb = render_himawari_rgb(npz_fis["features"])
            lbl = npz_lbl["label"]
            lb = npz_lbl["luar_bingkai"]

        # Siapkan target biner sesuai skenario
        target = np.zeros_like(lbl, dtype=np.int64)
        if self.scenario == "ragu_bukan":
            # Kelas 1 (pasti) = 1, sisanya 0
            target[lbl == 1] = 1
            # Luar bingkai diabaikan
            target[lb == 1] = 255
        elif self.scenario == "ragu_ignore":
            # Kelas 1 (pasti) = 1, kelas 0 = 0
            target[lbl == 1] = 1
            target[lbl == 0] = 0
            # Ragu (hanya-A = 2, hanya-B = 3) dan luar bingkai diabaikan
            target[(lbl == 2) | (lbl == 3) | (lb == 1)] = 255

        # Augmentasi ringan saat pelatihan (flip & rotasi 90 derajat)
        if self.augment:
            if np.random.rand() > 0.5:
                rgb = np.flip(rgb, axis=2).copy()
                target = np.flip(target, axis=1).copy()
            if np.random.rand() > 0.5:
                rgb = np.flip(rgb, axis=1).copy()
                target = np.flip(target, axis=0).copy()
            k = np.random.randint(0, 4)
            if k > 0:
                rgb = np.rot90(rgb, k=k, axes=(1, 2)).copy()
                target = np.rot90(target, k=k, axes=(0, 1)).copy()

        return {
            "image": torch.from_numpy(rgb).float(),
            "target": torch.from_numpy(target).long(),
            "patch_id": patch_id,
            "scene_id": patch_info.get("scene_id", ""),
            "patch_idx": patch_info.get("patch_idx", 0),
        }


class SmokeVizDataset(Dataset):
    """
    Dataset PyTorch untuk memuat shard SmokeViz GOES ABI (uint8 RGB).
    Target asap biner: y > 0 (menggabungkan semua tingkat kepadatan asap).
    """

    def __init__(
        self,
        shard_paths: List[Union[str, Path]],
        max_samples: Optional[int] = None,
        synthetic_x: Optional[np.ndarray] = None,
        synthetic_y: Optional[np.ndarray] = None,
    ):
        self.samples = []
        if synthetic_x is not None and synthetic_y is not None:
            for i in range(len(synthetic_x)):
                self.samples.append((synthetic_x[i], synthetic_y[i]))
        else:
            for sp in shard_paths:
                data = np.load(sp)
                x = data["x"]  # (N, 256, 256, 3) uint8
                y = data["y"]  # (N, 256, 256) uint8
                for i in range(x.shape[0]):
                    self.samples.append((x[i], y[i]))
                    if max_samples and len(self.samples) >= max_samples:
                        break
                if max_samples and len(self.samples) >= max_samples:
                    break

    def __len__(self) -> int:
        return len(self.samples)

    def __getitem__(self, idx: int) -> Dict[str, torch.Tensor]:
        x, y = self.samples[idx]
        # x: (256, 256, 3) uint8 -> (3, 256, 256) float32 [0.0, 1.0]
        img = (x.transpose(2, 0, 1).astype(np.float32)) / 255.0
        # y: kumulatif mask -> biner 0/1
        target = (y > 0).astype(np.int64)

        return {
            "image": torch.from_numpy(img).float(),
            "target": torch.from_numpy(target).long(),
        }
