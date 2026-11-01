import os
import glob
import random
import struct
import numpy as np
from collections import Counter

def run_test():
    data_dir = r"D:\smokeviz_sampel\data"
    all_files = sorted(glob.glob(os.path.join(data_dir, "**", "*.tif"), recursive=True))
    print(f"Total berkas data tersedia: {len(all_files)}")

    random.seed(42)
    # Temuan reviu putaran 2: sampel tidak boleh melebihi jumlah berkas.
    n_sampel = min(500, len(all_files))
    sample_files = random.sample(all_files, n_sampel)
    print(f"Jumlah berkas diuji (min(500, tersedia)): {n_sampel}")

    def read_tiff_data(fpath):
        with open(fpath, "rb") as f:
            f.seek(288)
            raw = f.read(256 * 256 * 3 * 8)
            return np.frombuffer(raw, dtype="<f8").reshape((256, 256, 3))

    perfect_files = 0
    channel_success = [0, 0, 0]
    d_counts = Counter()
    d_per_channel = [Counter(), Counter(), Counter()]
    failed_cases = []

    for idx, fpath in enumerate(sample_files):
        arr = read_tiff_data(fpath)
        file_ok = True
        for c in range(3):
            ch = arr[:, :, c]
            uvals = np.unique(ch)
            uvals = uvals[uvals > 1e-9]  # abaikan 0
            
            found_d = None
            for d in range(1, 256):
                res = np.abs(uvals * d - np.round(uvals * d))
                if np.all(res <= 1e-7):
                    found_d = d
                    break
            
            if found_d is not None:
                channel_success[c] += 1
                d_counts[found_d] += 1
                d_per_channel[c][found_d] += 1
            else:
                file_ok = False
                best_res = 1.0
                best_d = None
                for d in range(1, 256):
                    max_res = np.max(np.abs(uvals * d - np.round(uvals * d)))
                    if max_res < best_res:
                        best_res = max_res
                        best_d = d
                failed_cases.append({
                    "file": os.path.relpath(fpath, data_dir),
                    "channel": c,
                    "num_uvals": len(uvals),
                    "best_d": best_d,
                    "best_res": float(best_res),
                    "min_val": float(np.min(uvals)),
                    "max_val": float(np.max(uvals))
                })
        
        if file_ok:
            perfect_files += 1

    print("=== HASIL UJI REKONSTRUKSI RASIONAL SMOKEVIZ (%d SAMPEL, SEED 42) ===" % n_sampel)
    print(f"Berkas pulih sempurna (3 kanal sekaligus): {perfect_files} / {n_sampel} ({perfect_files / n_sampel * 100:.2f}%)")
    print(f"Berkas gagal pulih (>= 1 kanal gagal): {n_sampel - perfect_files} / {n_sampel} ({(n_sampel - perfect_files) / n_sampel * 100:.2f}%)")
    print(f"Kanal pulih: Ch0 (Red)={channel_success[0]}/{n_sampel}, Ch1 (Green)={channel_success[1]}/{n_sampel}, Ch2 (Blue)={channel_success[2]}/{n_sampel}")
    total_kanal = 3 * n_sampel
    print(f"Total kanal pulih: {sum(channel_success)} / {total_kanal} ({sum(channel_success) / total_kanal * 100:.2f}%)")
    print("\nDistribusi penyebut d per kanal (Top 15 gabungan):")
    for d, cnt in d_counts.most_common(15):
        print(f"  d = {d:3d} : {cnt:4d} kanal ({cnt / total_kanal * 100:5.2f}%)")
    
    print("\nDistribusi d per masing-masing kanal:")
    for c in range(3):
        nama_ch = ["Red (Ch0)", "Green (Ch1)", "Blue (Ch2)"][c]
        top3 = d_per_channel[c].most_common(5)
        print(f"  {nama_ch}: " + ", ".join([f"d={d} ({n}x)" for d, n in top3]))

    print(f"\nJumlah total kanal gagal: {len(failed_cases)} dari {total_kanal} kanal ({len(failed_cases) / total_kanal * 100:.2f}%)")
    if failed_cases:
        print("Sampel 5 kasus kegagalan rekonstruksi:")
        for fc in failed_cases[:5]:
            print(f"  - Berkas: {fc['file']}, Kanal: {fc['channel']}")
            print(f"    Nilai unik: {fc['num_uvals']}, Rentang: [{fc['min_val']:.6f}, {fc['max_val']:.6f}]")
            print(f"    Penyebut terdekat: d={fc['best_d']} dengan max residual={fc['best_res']:.6e} (> 1e-7)")

if __name__ == "__main__":
    run_test()
