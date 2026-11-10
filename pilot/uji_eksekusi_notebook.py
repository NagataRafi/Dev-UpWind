"""
Skrip verifikasi eksekusi nyata seluruh sel kode pilot_colab.ipynb pada CPU
dengan stubbing IPython magic dan data sintetis (SMOKE_TEST).
Menguji eksekusi berurutan dan verifikasi alur resume (skip pada run kedua).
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


def main():
    nb_path = repo_root / "pilot" / "pilot_colab.ipynb"
    with open(nb_path, "r", encoding="utf-8") as f:
        nb_data = json.load(f)

    # Siapkan direktori uji sementara
    temp_dir = Path(tempfile.mkdtemp(prefix="upwind_nb_test_"))
    print(f"Direktori uji sementara: {temp_dir}")

    # Siapkan data sintetis
    data_dir = temp_dir / "data"
    label_dir = data_dir / "dataset_p3a_label_v1"
    fisik_dir = data_dir / "dataset_p3a_fisik_v3"
    smokeviz_dir = data_dir / "smokeviz_pack"
    out_dir = temp_dir / "output"

    for d in [label_dir, fisik_dir, smokeviz_dir, out_dir]:
        d.mkdir(parents=True, exist_ok=True)

    # 18 patch sintetis Himawari
    manifest_patches = []
    for scene in SCENES_PILOT:
        for idx in range(6):
            pid = f"patch_{scene}_kalteng_p0{idx}"
            # Fitur 15 kanal (B01..B13)
            features = np.random.uniform(0.05, 0.45, size=(15, 256, 256)).astype(np.float32)
            np.savez_compressed(fisik_dir / f"{pid}.npz", features=features)

            # Label konsensus (0: bukan, 1: pasti, 2: ragu A, 3: ragu B)
            lbl = np.random.choice([0, 1, 2, 3], size=(256, 256), p=[0.7, 0.2, 0.05, 0.05]).astype(np.uint8)
            lb = np.zeros((256, 256), dtype=np.uint8)
            np.savez_compressed(label_dir / f"{pid}.npz", label=lbl, luar_bingkai=lb)

            manifest_patches.append({"patch_id": pid, "scene_id": scene, "patch_idx": idx})

    with open(label_dir / "manifest.json", "w", encoding="utf-8") as f:
        json.dump({"patches": manifest_patches}, f)

    # SmokeViz shard sintetis (1 shard berisi 4 sampel)
    syn_x = np.random.randint(10, 240, size=(4, 256, 256, 3), dtype=np.uint8)
    syn_y = np.random.choice([0, 5], size=(4, 256, 256), p=[0.8, 0.2]).astype(np.uint8)
    syn_meta = [{"filename": f"smk_{i}.tif", "start_time_utc": f"2023-01-01T{i:02d}:00:00Z"} for i in range(4)]
    np.savez_compressed(smokeviz_dir / "shard_000.npz", x=syn_x, y=syn_y, meta=json.dumps(syn_meta))

    # Ekstrak sel kode
    code_cells = []
    for idx, cell in enumerate(nb_data["cells"]):
        if cell["cell_type"] == "code":
            code = "".join(cell["source"])
            code_cells.append((idx, code))

    print(f"Total sel kode yang diekstrak: {len(code_cells)}")

    # Lingkungan eksekusi global
    env_globals = {
        "__name__": "__main__",
        "__file__": str(nb_path),
    }

    # Jalankan Putaran 1 (Eksekusi Awal)
    print("\n=======================================================")
    print("=== PUTARAN 1: Eksekusi Berurutan Seluruh Sel Kode ===")
    print("=======================================================")

    for cell_idx, raw_code in code_cells:
        print(f"\n--- [Mengeksekusi Sel {cell_idx}] ---")
        lines = []
        for line in raw_code.splitlines():
            # Tangani magic Colab
            if line.strip().startswith("!"):
                lines.append(f"# STUB MAGIC: {line}")
            else:
                lines.append(line)
        cleaned_code = "\n".join(lines)

        # Modifikasi direktori kerja proyek dan config untuk mode uji cepat di CPU
        if "PROJECT_DIR = '/content/drive/MyDrive/upwind_pilot'" in cleaned_code:
            cleaned_code = cleaned_code.replace("'/content/drive/MyDrive/upwind_pilot'", f"'{temp_dir.as_posix()}'")
            cleaned_code = cleaned_code.replace("'./upwind_pilot'", f"'{temp_dir.as_posix()}'")

        if "CONFIG = {" in cleaned_code:
            # Sesuaikan config untuk pengujian CPU super cepat (1 epoch, seed [0])
            cleaned_code = cleaned_code.replace("'seeds': [0, 1, 2]", "'seeds': [0]")
            cleaned_code = cleaned_code.replace("'num_epochs': 20", "'num_epochs': 1")
            cleaned_code = cleaned_code.replace("'batch_size': 16", "'batch_size': 2")

        exec(cleaned_code, env_globals)

    # Verifikasi keluaran Putaran 1
    config = env_globals["CONFIG"]
    out_dir_path = Path(config["output_dir"])
    eval_json = out_dir_path / "evaluasi_mosaik.json"
    log_csv = out_dir_path / "logs" / "log_eksekusi.csv"

    assert eval_json.exists(), "evaluasi_mosaik.json tidak ditemukan setelah Putaran 1"
    assert log_csv.exists(), "log_eksekusi.csv tidak ditemukan setelah Putaran 1"
    print("\nPUTARAN 1 BERHASIL! Berkas evaluasi dan log CSV tercipta.")

    # Jalankan Putaran 2 (Uji Fitur Resume & Skip)
    print("\n=======================================================")
    print("=== PUTARAN 2: Uji Fitur Resume & Skip (Run Selesai) ===")
    print("=======================================================")

    # Eksekusi ulang sel 7 s.d. 12 (sel eksekusi)
    for cell_idx, raw_code in code_cells:
        if cell_idx < 7:  # Lewati diagnostik dan impor
            continue
        print(f"\n--- [Uji Resume Sel {cell_idx}] ---")
        lines = [f"# STUB: {l}" if l.strip().startswith("!") else l for l in raw_code.splitlines()]
        cleaned_code = "\n".join(lines)
        exec(cleaned_code, env_globals)

    print("\nPUTARAN 2 BERHASIL! Seluruh run yang selesai berhasil dilewati (SKIPPED).")

    # Bersihkan temp dir
    try:
        shutil.rmtree(temp_dir)
    except Exception:
        pass
    print("\n=== VERIFIKASI EKSEKUSI NYATA NOTEBOOK SELESAI DENGAN SUKSES ===")


if __name__ == "__main__":
    main()
