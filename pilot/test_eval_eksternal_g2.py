# -*- coding: utf-8 -*-
"""Tes offline mode latih semua G1 + evaluasi eksternal dataset_g2_v3."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import numpy as np
import pytest
import torch

from pilot.dataset import SCENES_PILOT
from pilot.latih import (
    SCENES_G2_AKTIF,
    jalankan_skenario_a_eksternal_g2,
    muat_pembanding_g2_dari_laporan,
)
from pilot.plot_kurva import plot_perbandingan_eksternal_g2


def _buat_patch_sintetis(base_dir: Path, scenes, is_g2=False):
    fisik_dir = base_dir / "fisik" if is_g2 else base_dir / "fisik_g1"
    label_dir = base_dir / "label" if is_g2 else base_dir / "label_g1"
    fisik_dir.mkdir(parents=True, exist_ok=True)
    label_dir.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(42)

    patches = []
    for sc in scenes:
        is_neg = (sc == "kalteng_2019-10-18")
        for idx in range(6):
            pid = f"patch_{sc}_kalteng_p0{idx}"
            feats = rng.uniform(0.05, 0.45, size=(15, 256, 256)).astype(np.float32)
            lbl = np.zeros((256, 256), dtype=np.uint8)
            if not is_neg:
                lbl[20:60, 20:60] = 1
                lbl[60:80, 20:60] = 255
            lb = np.zeros((256, 256), dtype=np.uint8)
            np.savez_compressed(fisik_dir / f"{pid}.npz", features=feats)
            np.savez_compressed(label_dir / f"{pid}.npz", label=lbl, luar_bingkai=lb)
            patches.append({"patch_id": pid, "scene_id": sc, "patch_idx": idx})
    return fisik_dir, label_dir, patches


def test_eksternal_g2_tanpa_kebocoran_hash_utuh_dan_negatif(tmp_path):
    fis_g1, lbl_g1, patches_g1 = _buat_patch_sintetis(tmp_path, SCENES_PILOT, is_g2=False)
    manifest_path = lbl_g1 / "manifest.json"
    manifest_bytes = json.dumps({"patches": patches_g1}, sort_keys=True).encode("utf-8")
    manifest_path.write_bytes(manifest_bytes)
    hash_awal = hashlib.sha256(manifest_bytes).hexdigest()

    g2_dir = tmp_path / "dataset_g2_v3"
    _buat_patch_sintetis(g2_dir, SCENES_G2_AKTIF, is_g2=True)

    # Uji penyaringan kebocoran: meskipun patch G2 disisipkan ke patch_list, tidak boleh masuk data latih
    patch_list_campur = patches_g1 + [
        {"patch_id": "patch_kalteng_2019-09-24_kalteng_p00", "scene_id": "kalteng_2019-09-24", "patch_idx": 0}
    ]
    out_dir = tmp_path / "out_eksternal"
    config = {
        "output_dir": str(out_dir),
        "checkpoint_dir": str(out_dir / "checkpoints"),
        "label_dir": str(lbl_g1),
        "fisik_dir": str(fis_g1),
        "g2_dir": str(g2_dir),
        "manifest_label_hash": hash_awal,
        "seeds": [0, 1],
        "target_steps": 4,
        "langkah_diagnostik": [2, 4],
        "batch_size": 16,
    }

    ringkasan = jalankan_skenario_a_eksternal_g2(
        config=config,
        device=torch.device("cpu"),
        patch_list=patch_list_campur,
    )

    # 1. Hash manifest Gelombang 1 tidak berubah sebelum/sesudah pelatihan
    assert hashlib.sha256(manifest_path.read_bytes()).hexdigest() == hash_awal
    assert ringkasan["manifest_label_hash"] == hash_awal

    # 2. Tidak ada kebocoran adegan G2 ke data latih (harus tetap 18 patch dari SCENES_PILOT)
    for seed in (0, 1):
        seed_data = json.loads((out_dir / f"eksternal_g2_skenario_a_seed{seed}.json").read_text(encoding="utf-8"))
        assert seed_data["jumlah_patch_latih"] == 18
        assert set(seed_data["adegan_latih"]) == set(SCENES_PILOT)
        assert set(seed_data["adegan_latih"]).isdisjoint(SCENES_G2_AKTIF)
        assert "2" in seed_data["diagnostik_per_langkah"]
        assert "4" in seed_data["diagnostik_per_langkah"]

    # 3. Adegan negatif (kalteng_2019-10-18) tidak menghasilkan IoU
    neg = ringkasan["agregasi_per_adegan"]["kalteng_2019-10-18"]
    assert neg["is_negatif"] is True
    assert neg["iou"] is None
    assert neg["dice"] is None
    assert "positif_palsu_px" in neg and "persen_positif_palsu" in neg

    # 4. Plot batang perbandingan terbuat valid
    png_path = plot_perbandingan_eksternal_g2(ringkasan, out_png=out_dir / "plot_g2.png")
    assert png_path.is_file() and png_path.stat().st_size > 0


def test_muat_pembanding_g2_dari_laporan():
    ref = muat_pembanding_g2_dari_laporan()
    assert ref["Otsu B01"]["kalteng_2019-09-24"]["skenario_i"]["iou"] == pytest.approx(0.0329)
    assert ref["Otsu B01"]["kalteng_2019-09-24"]["skenario_ii"]["iou"] == pytest.approx(0.0331)
    assert ref["Otsu B01"]["kalteng_2019-10-18"]["positif_palsu_px"] == 81582
    assert ref["C2 (argmax)"]["rata_rata_positif"]["skenario_ii"]["iou"] == pytest.approx(0.0607)


def test_notebook_kaggle_eksternal_g2_valid_ast():
    import ast
    nb_path = Path(__file__).resolve().parent / "eval_eksternal_g2_kaggle.ipynb"
    nb = json.loads(nb_path.read_text(encoding="utf-8"))
    code_cells = 0
    for cell in nb["cells"]:
        if cell["cell_type"] == "code":
            lines = [ln if not ln.strip().startswith(("!", "%")) else "# " + ln for ln in "".join(cell["source"]).splitlines()]
            ast.parse("\n".join(lines))
            code_cells += 1
    assert code_cells == 5
