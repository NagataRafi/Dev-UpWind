# -*- coding: utf-8 -*-
import os
import sys
import json
import numpy as np

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "pipeline")))
from config import DATA_ROOT

DIR_DATASET = sys.argv[1] if len(sys.argv) > 1 else os.path.join(DATA_ROOT, "dataset_p3a")

def main(dataset_dir=None):
    if dataset_dir is None:
        dataset_dir = DIR_DATASET
    idx_path = os.path.join(dataset_dir, "dataset_index.json")
    with open(idx_path, "r", encoding="utf-8") as f:
        items = json.load(f)

    print("=" * 70)
    print(f"HASIL PENGUJIAN NILAI FISIK DATASET P3a ({os.path.basename(dataset_dir)})")
    print("=" * 70)
    print(f"Total potongan terdaftar: {len(items)}")

    KANAL_DESKRIPSI = items[0]["channels"]
    mins = np.full(15, np.inf)
    maxs = np.full(15, -np.inf)
    means = np.zeros(15)

    for it in items:
        npz_path = os.path.join(dataset_dir, it["patch_id"] + ".npz")
        data = np.load(npz_path)
        feat = data["features"]
        mask = data["cloud_mask"]
        assert feat.shape == (15, 256, 256)
        assert mask.shape == (256, 256)
        assert feat.dtype == np.float32
        assert mask.dtype == np.uint8
        
        for c in range(15):
            c_min = float(feat[c].min())
            c_max = float(feat[c].max())
            if c_min < mins[c]: mins[c] = c_min
            if c_max > maxs[c]: maxs[c] = c_max
            means[c] += float(feat[c].mean())

    means /= len(items)

    print(f"\n{'No':<3} | {'Nama Kanal':<20} | {'Satuan Fisik':<15} | {'Min':<10} | {'Max':<10} | {'Mean':<10}")
    print("-" * 75)
    for c in range(15):
        satuan = "Reflektansi" if "albedo" in KANAL_DESKRIPSI[c] else "Kelvin (TB)"
        print(f"{c+1:<3} | {KANAL_DESKRIPSI[c]:<20} | {satuan:<15} | {mins[c]:<10.4f} | {maxs[c]:<10.4f} | {means[c]:<10.4f}")
    print("=" * 75)

    # Verifikasi metadata baru
    sample = items[0]
    print("\nVerifikasi Metadata Sampel:")
    print("  - row_offset / col_offset :", sample.get("row_offset"), sample.get("col_offset"))
    print("  - patch_size / grid_shape :", sample.get("patch_size"), sample.get("grid_shape"))
    print("  - b03_efektif             :", sample.get("b03_efektif"))
    print("  - solar_zenith_angle      :", sample.get("solar_zenith_angle"))
    print("  - daylight                :", sample.get("daylight"))
    print("  - source_resolutions      :", sample.get("source_resolutions"))

if __name__ == "__main__":
    main()
