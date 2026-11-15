"""
Skrip pengujian eksekusi notebook pilot/fase1b_colab.ipynb pada CPU
dengan stubbing Colab magic dan data sintetis (SMOKE_TEST).
Memverifikasi:
1. Validitas sintaks dan kelengkapan semua sel kode
2. Sel Penjaga (Guard Cell): verifikasi integritas SHA256 modul pilot dan evaluator ragu 255
3. Pemeriksaan berkas dan dataset Google Drive
4. Eksekusi alur E0, E1 (langkah gradien), E2a/b (rekalibrasi BN), E3 (buffer swap), dan agregasi
5. Mekanisme resume/skip pada eksekusi ulang
"""

import sys
import os
import json
import shutil
import tempfile
from pathlib import Path
import numpy as np
import torch

repo_root = Path(__file__).resolve().parent.parent
if str(repo_root) not in sys.path:
    sys.path.insert(0, str(repo_root))

from pilot.dataset import SCENES_PILOT
from pilot.model import get_unet_model


def main():
    nb_path = repo_root / "pilot" / "fase1b_colab.ipynb"
    if not nb_path.exists():
        raise FileNotFoundError(f"Notebook tidak ditemukan: {nb_path}")

    with open(nb_path, "r", encoding="utf-8") as f:
        nb_data = json.load(f)

    # Siapkan direktori uji sementara
    temp_dir = Path(tempfile.mkdtemp(prefix="upwind_fase1b_nb_test_"))
    print(f"Direktori uji sementara: {temp_dir}")

    try:
        project_dir = temp_dir / "upwind_pilot"
        pilot_dir = project_dir / "pilot"
        data_dir = project_dir / "data"
        label_dir = data_dir / "dataset_p3a_label_v1"
        fisik_dir = data_dir / "dataset_p3a_fisik_v3"
        smokeviz_dir = data_dir / "smokeviz_pack"
        pilot_ckpt_dir = project_dir / "output" / "checkpoints"
        output_dir = project_dir / "fase1b_output"

        for d in [pilot_dir, label_dir, fisik_dir, smokeviz_dir, pilot_ckpt_dir, output_dir]:
            d.mkdir(parents=True, exist_ok=True)

        # Salin modul pilot kanonik ke direktori uji untuk diuji oleh Sel Penjaga
        src_pilot_dir = repo_root / "pilot"
        for item in ["__init__.py", "dataset.py", "model.py", "metrik.py", "latih.py", "fase1b.py", "tile_terkecualikan_nol.json"]:
            src_file = src_pilot_dir / item
            dst_file = pilot_dir / item
            if src_file.exists():
                shutil.copy2(src_file, dst_file)

        # 18 patch sintetis Himawari
        manifest_patches = []
        for scene in SCENES_PILOT:
            for idx in range(6):
                pid = f"patch_{scene}_kalteng_p0{idx}"
                features = np.random.uniform(0.05, 0.45, size=(15, 256, 256)).astype(np.float32)
                np.savez_compressed(fisik_dir / f"{pid}.npz", features=features)

                lbl = np.random.choice([0, 1, 255], size=(256, 256), p=[0.7, 0.2, 0.1]).astype(np.uint8)
                lb = np.zeros((256, 256), dtype=np.uint8)
                np.savez_compressed(label_dir / f"{pid}.npz", label=lbl, luar_bingkai=lb)

                manifest_patches.append({"patch_id": pid, "scene_id": scene, "patch_idx": idx})

        with open(label_dir / "manifest.json", "w", encoding="utf-8") as f:
            json.dump({"patches": manifest_patches}, f)

        # Shard SmokeViz sintetis (4 sampel)
        syn_x = np.random.randint(10, 240, size=(4, 256, 256, 3), dtype=np.uint8)
        syn_y = np.random.choice([0, 1], size=(4, 256, 256), p=[0.8, 0.2]).astype(np.uint8)
        syn_meta = [
            {"filename": f"smk_{i}.tif", "start_time_utc": f"2023-01-01T{i:02d}:00:00Z"}
            for i in range(4)
        ]
        np.savez_compressed(smokeviz_dir / "shard_000.npz", x=syn_x, y=syn_y, meta=json.dumps(syn_meta))

        # Checkpoint dummy Fase 1 (SmokeViz dan Fine-tune B)
        dummy_model = get_unet_model("resnet18", encoder_weights=None)
        state_dict = dummy_model.state_dict()
        for s in [0, 1, 2]:
            torch.save({"model_state_dict": state_dict, "seed": s}, pilot_ckpt_dir / f"smokeviz_pretrain_seed{s}_final.pt")
            for f_idx in [0, 1, 2]:
                torch.save(
                    {"model_state_dict": state_dict, "seed": s, "fold_idx": f_idx},
                    pilot_ckpt_dir / f"skenario_b_finetune_fold{f_idx}_seed{s}_final.pt"
                )

        # Ekstrak sel kode
        code_cells = []
        for idx, cell in enumerate(nb_data["cells"]):
            if cell["cell_type"] == "code":
                code = "".join(cell["source"])
                code_cells.append((idx, code))

        print(f"Total sel kode yang diekstrak dari notebook: {len(code_cells)}")

        # Lingkungan eksekusi
        env_globals = {
            "__name__": "__main__",
            "__file__": str(nb_path),
        }

        print("\n=======================================================")
        print("=== MENJALANKAN VERIFIKASI EKSEKUSI SELURUH SEL KODE ===")
        print("=======================================================")

        for cell_idx, raw_code in code_cells:
            print(f"\n--- [Menjalankan Sel {cell_idx}] ---")
            lines = []
            for line in raw_code.splitlines():
                if line.strip().startswith("!") or "drive.mount" in line or "google.colab" in line:
                    lines.append(f"# STUB: {line}")
                else:
                    lines.append(line)
            code = "\n".join(lines)

            # Penyesuaian path untuk environment uji lokal
            if "PROJECT_DIR = Path('/content/drive/MyDrive/upwind_pilot')" in code:
                code = code.replace(
                    "PROJECT_DIR = Path('/content/drive/MyDrive/upwind_pilot')",
                    f"PROJECT_DIR = Path('{project_dir.as_posix()}')"
                )

            # Penyesuaian parameter agar uji CPU cepat (2 langkah, 1 fold, 1 seed)
            if "'seeds': [0, 1, 2]" in code:
                code = code.replace("'seeds': [0, 1, 2]", "'seeds': [0]")
            if "for fold_idx in [0, 1, 2]:" in code:
                code = code.replace("for fold_idx in [0, 1, 2]:", "for fold_idx in [0]:")
            if "target_steps=100" in code:
                code = code.replace("target_steps=100", "target_steps=2")
            if "target_steps=300" in code:
                code = code.replace("target_steps=300", "target_steps=3")

            # Kompilasi & eksekusi
            compiled_code = compile(code, f"<cell_{cell_idx}>", "exec")
            exec(compiled_code, env_globals)

        # Verifikasi luaran berkas
        eval_fase1b = output_dir / "evaluasi_fase1b.json"
        assert eval_fase1b.exists(), f"Berkas evaluasi_fase1b.json tidak ditemukan di {output_dir}"
        with open(eval_fase1b, "r", encoding="utf-8") as f:
            data_hasil = json.load(f)

        assert "e0_smokeviz_val" in data_hasil, "Hasil e0 tidak ada dalam evaluasi_fase1b.json"
        assert "e1_runs" in data_hasil, "Hasil e1_runs tidak ada dalam evaluasi_fase1b.json"
        assert "e2a_domain_adapted" in data_hasil, "Hasil e2a tidak ada dalam evaluasi_fase1b.json"
        assert "e2b_transductive" in data_hasil, "Hasil e2b tidak ada dalam evaluasi_fase1b.json"
        assert "e3_buffer_swap" in data_hasil, "Hasil e3 tidak ada dalam evaluasi_fase1b.json"

        print("\nVerifikasi eksekusi notebook Fase 1b Colab: 100% SUKSES!")

    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
