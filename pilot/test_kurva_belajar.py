# -*- coding: utf-8 -*-
"""
Uji unit pencatatan kurva belajar (pilot/latih.py) dan visualisasi (pilot/plot_kurva.py).
"""

import json
from pathlib import Path
import numpy as np
import torch

import pilot.latih as latih_mod
from pilot.dataset import SCENES_PILOT
from pilot.model import get_unet_model
from pilot.plot_kurva import agregasi_kurva_per_fold_skenario, muat_semua_kurva, plot_kurva_grid


def _buat_synthetic_patches(seed: int = 123):
    rng = np.random.default_rng(seed)
    synthetic = {}
    patch_list = []
    for scene in SCENES_PILOT:
        for idx in range(6):
            pid = f"patch_{scene}_kalteng_p0{idx}"
            rgb = rng.random((3, 256, 256), dtype=np.float32)
            lbl = rng.choice([0, 1, 2, 3, 255], size=(256, 256), p=[0.6, 0.25, 0.05, 0.05, 0.05]).astype(np.uint8)
            lb = np.zeros((256, 256), dtype=np.uint8)
            synthetic[pid] = (rgb, lbl, lb)
            patch_list.append({"patch_id": pid, "scene_id": scene, "patch_idx": idx})
    return patch_list, synthetic


def test_pencatatan_tidak_mengubah_bobot_akhir_dan_format_json(tmp_path, monkeypatch):
    """
    Memverifikasi:
    1. Pencatatan kurva belajar tidak mengubah bobot akhir model untuk seed yang sama.
    2. Berkas kurva_<run_id>.json memiliki kunci wajib dan panjang konsisten.
    """
    monkeypatch.setattr(
        latih_mod,
        "get_unet_model",
        lambda encoder_name="resnet18", encoder_weights=None, force_simple=False: get_unet_model(
            encoder_name=encoder_name, encoder_weights=None, force_simple=True
        ),
    )

    patch_list, synthetic = _buat_synthetic_patches(seed=42)
    device = torch.device("cpu")

    out_off = tmp_path / "run_off"
    cfg_off = {
        "output_dir": str(out_off),
        "seeds": [0],
        "num_epochs": 2,
        "batch_size": 4,
        "lr_scratch": 1e-3,
        "catat_kurva": False,
    }
    res_off = latih_mod.jalankan_skenario_a(
        config=cfg_off,
        device=device,
        patch_list=patch_list,
        synthetic_data=synthetic,
    )

    out_on = tmp_path / "run_on"
    kurva_dir = out_on / "kurva"
    cfg_on = {
        "output_dir": str(out_on),
        "seeds": [0],
        "num_epochs": 2,
        "batch_size": 4,
        "lr_scratch": 1e-3,
        "catat_kurva": True,
        "kurva_interval": 3,
        "kurva_dir": str(kurva_dir),
    }
    res_on = latih_mod.jalankan_skenario_a(
        config=cfg_on,
        device=device,
        patch_list=patch_list,
        synthetic_data=synthetic,
    )

    assert len(res_off) == 3
    assert len(res_on) == 3
    assert not (out_off / "kurva").exists()

    for fold_idx in range(3):
        ckpt_off = torch.load(out_off / "checkpoints" / f"skenario_a_fold{fold_idx}_seed0_final.pt", map_location="cpu")
        ckpt_on = torch.load(out_on / "checkpoints" / f"skenario_a_fold{fold_idx}_seed0_final.pt", map_location="cpu")

        sd_off = ckpt_off["model_state_dict"]
        sd_on = ckpt_on["model_state_dict"]
        assert sd_off.keys() == sd_on.keys()
        for k in sd_off:
            assert torch.equal(sd_off[k], sd_on[k]), f"Bobot {k} berbeda pada fold {fold_idx}!"

        kurva_file = kurva_dir / f"kurva_skenario_a_fold{fold_idx}_seed0.json"
        assert kurva_file.exists(), f"Berkas kurva tidak ditemukan: {kurva_file}"
        data = json.loads(kurva_file.read_text(encoding="utf-8"))

        for kunci in ("langkah", "loss_latih", "iou_latih", "iou_uji_i", "iou_uji_ii"):
            assert kunci in data
            assert isinstance(data[kunci], list)
        # 12 patch latih / batch_size 4 = 3 langkah/epoch * 2 epoch = 6 langkah -> interval 3 => [3, 6]
        assert data["langkah"] == [3, 6]
        for kunci in ("loss_latih", "iou_latih", "iou_uji_i", "iou_uji_ii"):
            assert len(data[kunci]) == len(data["langkah"])
        assert "DIAGNOSTIK" in data["catatan_metodologi"]


def test_plot_kurva_membaca_berkas_contoh_dan_simpan_png(tmp_path):
    """
    Memverifikasi pilot/plot_kurva.py membaca kurva_*.json (3 fold x A & B x 3 seed),
    menghitung agregasi mean/SD, dan menyimpan PNG grid 3 fold.
    """
    kurva_dir = tmp_path / "kurva"
    kurva_dir.mkdir(parents=True, exist_ok=True)
    langkah = [10, 20, 30]

    for fold in range(3):
        for sken, sc_name, base in [("a", "A", 0.2), ("b_finetune", "B_finetune", 0.35)]:
            for seed in range(3):
                run_id = f"skenario_{sken}_fold{fold}_seed{seed}"
                payload = {
                    "run_id": run_id,
                    "scenario": sc_name,
                    "fold": fold,
                    "seed": seed,
                    "langkah": langkah,
                    "loss_latih": [0.8 - 0.1 * i + 0.01 * seed for i in range(3)],
                    "iou_latih": [base + 0.15 * i + 0.02 * seed for i in range(3)],
                    "iou_uji_i": [base - 0.05 + 0.08 * i + 0.01 * seed for i in range(3)],
                    "iou_uji_ii": [base + 0.02 + 0.10 * i + 0.015 * seed for i in range(3)],
                }
                (kurva_dir / f"kurva_{run_id}.json").write_text(json.dumps(payload), encoding="utf-8")

    records = muat_semua_kurva(kurva_dir)
    assert len(records) == 18

    agregat = agregasi_kurva_per_fold_skenario(records)
    assert len(agregat) == 6
    assert agregat[(0, "A")]["n_seeds"] == 3
    assert agregat[(2, "B")]["n_seeds"] == 3

    out_png = tmp_path / "out" / "kurva_grid.png"
    res_png = plot_kurva_grid(kurva_dir=kurva_dir, out_png=out_png)
    assert Path(res_png).exists()
    assert Path(res_png).stat().st_size > 1000
