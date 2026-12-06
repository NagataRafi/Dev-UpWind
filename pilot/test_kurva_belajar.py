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


def _tulis_kurva_sintetis(kurva_dir: Path, sken: str, sc_name: str, fold: int, seed: int, langkah, iou_latih, iou_uji_i, iou_uji_ii):
    run_id = f"skenario_{sken}_fold{fold}_seed{seed}"
    payload = {
        "run_id": run_id,
        "scenario": sc_name,
        "fold": fold,
        "seed": seed,
        "langkah": list(langkah),
        "loss_latih": [0.5] * len(langkah),
        "iou_latih": list(iou_latih),
        "iou_uji_i": list(iou_uji_i),
        "iou_uji_ii": list(iou_uji_ii),
    }
    (kurva_dir / f"kurva_{run_id}.json").write_text(json.dumps(payload), encoding="utf-8")


def test_multiseed_tiga_seed_pita_dan_sd_manual(tmp_path, monkeypatch):
    """(a) 3 seed -> pita ada dan rata-rata serta SD cocok dengan hitung manual."""
    import matplotlib.pyplot as plt
    from matplotlib.collections import PolyCollection

    kurva_dir = tmp_path / "kurva"
    kurva_dir.mkdir(parents=True, exist_ok=True)
    # Seed 2 punya langkah ekstra 40 yang tidak ada di seed 0 & 1 -> harus diiris ke [10, 20]
    _tulis_kurva_sintetis(kurva_dir, "a", "A", 0, 0, [10, 20], [0.2, 0.4], [0.1, 0.2], [0.1, 0.3])
    _tulis_kurva_sintetis(kurva_dir, "a", "A", 0, 1, [10, 20], [0.4, 0.6], [0.2, 0.3], [0.3, 0.5])
    _tulis_kurva_sintetis(kurva_dir, "a", "A", 0, 2, [10, 20, 40], [0.6, 0.8, 0.9], [0.3, 0.4], [0.5, 0.7, 0.8])

    records = muat_semua_kurva(kurva_dir)
    agregat = agregasi_kurva_per_fold_skenario(records)
    stat = agregat[(0, "A")]
    assert stat["n_seeds"] == 3
    assert list(stat["langkah"]) == [10, 20]
    # Manual: [0.2, 0.4, 0.6] -> mean=0.4, var=((0.2)^2 + 0 + (0.2)^2)/3 = 0.08/3 -> sd=sqrt(0.08/3)
    expected_sd = np.sqrt(((0.2 - 0.4) ** 2 + (0.4 - 0.4) ** 2 + (0.6 - 0.4) ** 2) / 3.0)
    assert np.allclose(stat["iou_latih_mean"], [0.4, 0.6])
    assert np.allclose(stat["iou_latih_sd"], [expected_sd, expected_sd])
    assert np.allclose(stat["iou_uji_ii_mean"], [0.3, 0.5])
    assert np.allclose(stat["iou_uji_ii_sd"], [expected_sd, expected_sd])

    captured = {}
    orig_close = plt.close

    def _capture_close(fig):
        captured["axes"] = list(fig.axes)
        orig_close(fig)

    monkeypatch.setattr(plt, "close", _capture_close)
    out_png = tmp_path / "grid3.png"
    plot_kurva_grid(kurva_dir=kurva_dir, out_png=out_png)
    assert out_png.exists()

    ax0 = captured["axes"][0]
    polys = [c for c in ax0.collections if isinstance(c, PolyCollection)]
    assert len(polys) == 2  # 1 pita latih + 1 pita uji
    legend_texts = [t.get_text() for t in ax0.get_legend().get_texts()]
    assert any("n=3" in t for t in legend_texts)


def test_satu_seed_tanpa_pita(tmp_path, monkeypatch):
    """(b) 1 seed -> tidak menggambar pita SD (PolyCollection == 0)."""
    import matplotlib.pyplot as plt
    from matplotlib.collections import PolyCollection

    kurva_dir = tmp_path / "kurva"
    kurva_dir.mkdir(parents=True, exist_ok=True)
    _tulis_kurva_sintetis(kurva_dir, "a", "A", 0, 0, [10, 20], [0.2, 0.4], [0.1, 0.2], [0.15, 0.35])

    captured = {}
    orig_close = plt.close

    def _capture_close(fig):
        captured["axes"] = list(fig.axes)
        orig_close(fig)

    monkeypatch.setattr(plt, "close", _capture_close)
    out_png = tmp_path / "grid1.png"
    plot_kurva_grid(kurva_dir=kurva_dir, out_png=out_png)
    assert out_png.exists()

    ax0 = captured["axes"][0]
    polys = [c for c in ax0.collections if isinstance(c, PolyCollection)]
    assert len(polys) == 0
    legend_texts = [t.get_text() for t in ax0.get_legend().get_texts()]
    assert any("n=1" in t for t in legend_texts)


def test_garis_referensi_otsu_tergambar(tmp_path, monkeypatch):
    """(c) Garis referensi horizontal Otsu mengikuti metrik_uji (i vs ii) dan tanpa garis jika tak dikenal."""
    import matplotlib.pyplot as plt
    import pytest

    kurva_dir = tmp_path / "kurva"
    kurva_dir.mkdir(parents=True, exist_ok=True)
    for fold in range(3):
        _tulis_kurva_sintetis(kurva_dir, "a", "A", fold, 0, [10, 20], [0.2, 0.4], [0.1, 0.2], [0.15, 0.35])

    captured = {}
    orig_close = plt.close

    def _capture_close(fig):
        captured["axes"] = list(fig.axes)
        orig_close(fig)

    monkeypatch.setattr(plt, "close", _capture_close)

    # 1. metrik_uji = "iou_uji_i" -> nilai Skenario (i) & label "Otsu (i) (B01/B03)"
    plot_kurva_grid(kurva_dir=kurva_dir, out_png=tmp_path / "grid_otsu_i.png", metrik_uji="iou_uji_i")
    expected_i = {0: 0.0770, 1: 0.4802, 2: 0.4718}
    for fold, expected_y in expected_i.items():
        ax = captured["axes"][fold]
        ref_lines = [ln for ln in ax.get_lines() if ln.get_label() == "Otsu (i) (B01/B03)"]
        assert len(ref_lines) == 1
        assert np.allclose(ref_lines[0].get_ydata(), [expected_y, expected_y])

    # 2. metrik_uji = "iou_uji_ii" (default) -> nilai Skenario (ii) & label "Otsu (ii) (B01/B03)"
    plot_kurva_grid(kurva_dir=kurva_dir, out_png=tmp_path / "grid_otsu_ii.png", metrik_uji="iou_uji_ii")
    expected_ii = {0: 0.0821, 1: 0.6438, 2: 0.5447}
    for fold, expected_y in expected_ii.items():
        ax = captured["axes"][fold]
        ref_lines = [ln for ln in ax.get_lines() if ln.get_label() == "Otsu (ii) (B01/B03)"]
        assert len(ref_lines) == 1
        assert np.allclose(ref_lines[0].get_ydata(), [expected_y, expected_y])

    # 3. metrik_uji tak dikenal -> beri peringatan UserWarning dan tanpa garis referensi Otsu
    with pytest.warns(UserWarning, match="tidak dikenal"):
        plot_kurva_grid(kurva_dir=kurva_dir, out_png=tmp_path / "grid_otsu_unknown.png", metrik_uji="iou_uji_tak_dikenal")
    for fold in range(3):
        ax = captured["axes"][fold]
        ref_lines = [ln for ln in ax.get_lines() if "Otsu" in ln.get_label()]
        assert len(ref_lines) == 0


def test_seed_berbeda_tidak_saling_menimpa(tmp_path):
    """(d) Seed 0, 1, 2 menghasilkan berkas terpisah dan kompatibel dengan berkas seed 0 lama."""
    kurva_dir = tmp_path / "kurva"
    paths = []
    for seed in (0, 1, 2):
        p = latih_mod.simpan_kurva_json(
            {
                "scenario": "A",
                "fold": 0,
                "seed": seed,
                "langkah": [10],
                "loss_latih": [0.5],
                "iou_latih": [0.3 + 0.1 * seed],
                "iou_uji_i": [0.2],
                "iou_uji_ii": [0.25],
            },
            run_id="skenario_a_fold0",
            kurva_dir=kurva_dir,
        )
        paths.append(p)

    assert len({p.name for p in paths}) == 3
    assert [p.name for p in paths] == [
        "kurva_skenario_a_fold0_seed0.json",
        "kurva_skenario_a_fold0_seed1.json",
        "kurva_skenario_a_fold0_seed2.json",
    ]
    # Kompatibilitas dengan run_id yang sudah menyertakan _seed0
    p_compat = latih_mod.simpan_kurva_json(
        {"scenario": "A", "fold": 1, "seed": 0, "langkah": [10], "loss_latih": [0.4], "iou_latih": [0.3], "iou_uji_i": [0.2], "iou_uji_ii": [0.25]},
        run_id="skenario_a_fold1_seed0",
        kurva_dir=kurva_dir,
    )
    assert p_compat.name == "kurva_skenario_a_fold1_seed0.json"
    records = muat_semua_kurva(kurva_dir)
    assert len(records) == 4
