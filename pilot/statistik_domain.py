"""
Modul analisis statistik perbandingan domain SmokeViz (GOES ABI) vs Himawari-8/9:
1. Menghitung statistik distribusi (rerata, std, p5, p50, p95) per kanal R, G, B
   untuk kelas asap dan latar belakang.
2. Menghitung jarak Wasserstein-1 antar-domain per kelas.
3. Menghitung fraksi piksel asap (smoke pixel rate).
4. Menyimpan panel visualisasi 8 sampel acak SmokeViz dan 3 mosaik Himawari
   ke direktori target (D:\\upwind_data\\pilot_hasil\\domain\\).
"""

import os
import json
from pathlib import Path
from typing import Dict, List, Tuple, Optional
import numpy as np
import scipy.stats
from PIL import Image

from pilot.dataset import render_himawari_rgb, SLICES_KALTENG, SCENES_PILOT
from pilot.metrik import H_GRID, W_GRID


def hitung_statistik_larik(val: np.ndarray) -> Dict[str, float]:
    """Menghitung rerata, standar deviasi, dan persentil 5, 50, 95."""
    if len(val) == 0:
        return {"mean": 0.0, "std": 0.0, "p5": 0.0, "p50": 0.0, "p95": 0.0}
    return {
        "mean": float(np.mean(val)),
        "std": float(np.std(val)),
        "p5": float(np.percentile(val, 5)),
        "p50": float(np.percentile(val, 50)),
        "p95": float(np.percentile(val, 95)),
    }


def hitung_fraksi_kelas(lbl: np.ndarray, lb: np.ndarray) -> Dict[str, float]:
    """
    Menghitung fraksi piksel pasti (label 1), ragu sejati (label 255 / 2 / 3),
    dan total asap (pasti + ragu) dari penyebut piksel sah (luar_bingkai == 0).
    """
    valid = (lb == 0)
    pasti = (lbl == 1) & valid
    ragu = ((lbl == 255) | (lbl == 2) | (lbl == 3)) & valid
    latar = (lbl == 0) & valid

    n_valid = int(np.sum(valid))
    n_pasti = int(np.sum(pasti))
    n_ragu = int(np.sum(ragu))
    n_latar = int(np.sum(latar))

    return {
        "fraksi_pasti": float(n_pasti / n_valid) if n_valid > 0 else 0.0,
        "fraksi_ragu": float(n_ragu / n_valid) if n_valid > 0 else 0.0,
        "fraksi_total_asap": float((n_pasti + n_ragu) / n_valid) if n_valid > 0 else 0.0,
        "n_valid": n_valid,
        "n_pasti": n_pasti,
        "n_ragu": n_ragu,
        "n_latar": n_latar,
    }


def hitung_wasserstein(u: np.ndarray, v: np.ndarray, max_subsample: int = 100000, seed: int = 0) -> float:
    """Menghitung jarak Wasserstein-1 dengan batas subsampel efisien."""
    if len(u) == 0 or len(v) == 0:
        return 0.0
    rng = np.random.RandomState(seed)
    if len(u) > max_subsample:
        u = rng.choice(u, size=max_subsample, replace=False)
    if len(v) > max_subsample:
        v = rng.choice(v, size=max_subsample, replace=False)
    return float(scipy.stats.wasserstein_distance(u, v))


def ekstrak_piksel_himawari(
    label_dir: Path,
    fisik_dir: Path
) -> Tuple[Dict[str, Dict[str, np.ndarray]], Dict[str, float]]:
    """Mengekstrak nilai piksel RGB Himawari per kelas (latar kelas 0 dan pasti kelas 1)."""
    with open(label_dir / "manifest.json", "r", encoding="utf-8") as f:
        meta = json.load(f)

    r_latar, g_latar, b_latar = [], [], []
    r_pasti, g_pasti, b_pasti = [], [], []

    n_valid = 0
    n_pasti = 0
    n_ragu = 0

    for p in meta["patches"]:
        pid = p["patch_id"]
        npz_lbl = np.load(label_dir / f"{pid}.npz")
        npz_fis = np.load(fisik_dir / f"{pid}.npz")

        rgb = render_himawari_rgb(npz_fis["features"])  # (3, 256, 256) [0.0, 1.0]
        lbl = npz_lbl["label"]
        lb = npz_lbl["luar_bingkai"]

        valid = (lb == 0)
        pasti = (lbl == 1) & valid
        latar = (lbl == 0) & valid
        ragu = ((lbl == 255) | (lbl == 2) | (lbl == 3)) & valid

        n_valid += int(np.sum(valid))
        n_pasti += int(np.sum(pasti))
        n_ragu += int(np.sum(ragu))

        r_latar.append(rgb[0][latar])
        g_latar.append(rgb[1][latar])
        b_latar.append(rgb[2][latar])

        r_pasti.append(rgb[0][pasti])
        g_pasti.append(rgb[1][pasti])
        b_pasti.append(rgb[2][pasti])

    hima_data = {
        "latar": {
            "R": np.concatenate(r_latar) if r_latar else np.array([]),
            "G": np.concatenate(g_latar) if g_latar else np.array([]),
            "B": np.concatenate(b_latar) if b_latar else np.array([]),
        },
        "asap": {
            "R": np.concatenate(r_pasti) if r_pasti else np.array([]),
            "G": np.concatenate(g_pasti) if g_pasti else np.array([]),
            "B": np.concatenate(b_pasti) if b_pasti else np.array([]),
        }
    }

    fraksi = {
        "fraksi_pasti": float(n_pasti / n_valid) if n_valid > 0 else 0.0,
        "fraksi_ragu": float(n_ragu / n_valid) if n_valid > 0 else 0.0,
        "fraksi_total_asap": float((n_pasti + n_ragu) / n_valid) if n_valid > 0 else 0.0,
        "n_valid": n_valid,
        "n_pasti": n_pasti,
        "n_ragu": n_ragu,
    }

    return hima_data, fraksi


def ekstrak_piksel_smokeviz(
    pack_dir: Path,
    n_samples: int = 1000,
    seed: int = 0
) -> Tuple[Dict[str, Dict[str, np.ndarray]], Dict[str, float], List[Dict]]:
    """Mengekstrak nilai piksel subsampel acak SmokeViz per kelas (latar y==0 dan asap y>0)."""
    with open(pack_dir / "index.json", "r", encoding="utf-8") as f:
        meta_idx = json.load(f)

    total_samples = meta_idx["total_samples"]
    rng = np.random.RandomState(seed)
    n_pick = min(n_samples, total_samples)
    chosen_indices = set(rng.choice(total_samples, size=n_pick, replace=False))

    r_latar, g_latar, b_latar = [], [], []
    r_asap, g_asap, b_asap = [], [], []

    n_total_px = 0
    n_asap_px = 0
    collected_meta = []

    global_idx = 0
    shards = sorted(list(pack_dir.glob("shard_*.npz")))

    for sp in shards:
        data = np.load(sp)
        x = data["x"]  # (N, 256, 256, 3) uint8
        y = data["y"]  # (N, 256, 256) uint8
        meta_list = json.loads(str(data["meta"]))

        for i in range(x.shape[0]):
            if global_idx in chosen_indices:
                img = (x[i].transpose(2, 0, 1).astype(np.float32)) / 255.0  # (3, 256, 256)
                lbl = y[i]
                mask_asap = (lbl > 0)
                mask_latar = (lbl == 0)

                n_total_px += 256 * 256
                n_asap_px += int(np.sum(mask_asap))

                r_latar.append(img[0][mask_latar])
                g_latar.append(img[1][mask_latar])
                b_latar.append(img[2][mask_latar])

                if np.any(mask_asap):
                    r_asap.append(img[0][mask_asap])
                    g_asap.append(img[1][mask_asap])
                    b_asap.append(img[2][mask_asap])

                collected_meta.append(meta_list[i])

            global_idx += 1

    smk_data = {
        "latar": {
            "R": np.concatenate(r_latar) if r_latar else np.array([]),
            "G": np.concatenate(g_latar) if g_latar else np.array([]),
            "B": np.concatenate(b_latar) if b_latar else np.array([]),
        },
        "asap": {
            "R": np.concatenate(r_asap) if r_asap else np.array([]),
            "G": np.concatenate(g_asap) if g_asap else np.array([]),
            "B": np.concatenate(b_asap) if b_asap else np.array([]),
        }
    }

    fraksi = {
        "fraksi_asap": float(n_asap_px / n_total_px) if n_total_px > 0 else 0.0,
        "n_total_px": n_total_px,
        "n_asap_px": n_asap_px,
    }

    return smk_data, fraksi, collected_meta


def rakit_dan_simpan_panel(
    pack_dir: Path,
    label_dir: Path,
    fisik_dir: Path,
    out_dir: Path,
    seed: int = 0
):
    """Menyimpan 8 contoh SmokeViz dan 3 mosaik Himawari ke out_dir."""
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. Panel 8 Contoh SmokeViz
    # Pilih 8 contoh dengan asap
    rng = np.random.RandomState(seed)
    shards = sorted(list(pack_dir.glob("shard_*.npz")))
    contoh_smk = []

    for sp in shards:
        data = np.load(sp)
        x = data["x"]
        y = data["y"]
        for i in range(x.shape[0]):
            if np.sum(y[i] > 0) > 500:  # punya asap yang cukup
                contoh_smk.append((x[i], y[i]))
                if len(contoh_smk) >= 30:
                    break
        if len(contoh_smk) >= 30:
            break

    idx_8 = rng.choice(len(contoh_smk), size=8, replace=False)
    panel_smk = Image.new("RGB", (256 * 4, 256 * 2))

    for idx, sample_i in enumerate(idx_8):
        img_np, mask_np = contoh_smk[sample_i]
        # Overlay warna merah transparan pada area asap
        img_pil = Image.fromarray(img_np)
        overlay = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
        # Masker asap
        mask_arr = np.zeros((256, 256, 4), dtype=np.uint8)
        mask_arr[mask_np > 0] = [255, 60, 60, 100]  # merah transparan
        overlay = Image.fromarray(mask_arr, "RGBA")

        img_pil = img_pil.convert("RGBA")
        combined = Image.alpha_composite(img_pil, overlay).convert("RGB")

        col = idx % 4
        row = idx // 4
        panel_smk.paste(combined, (col * 256, row * 256))

    smk_panel_path = out_dir / "panel_smokeviz_8_contoh.png"
    panel_smk.save(smk_panel_path)
    print(f"Panel 8 contoh SmokeViz disimpan ke: {smk_panel_path}")

    # 2. Panel 3 Mosaik Himawari (460x640)
    with open(label_dir / "manifest.json", "r", encoding="utf-8") as f:
        meta_hima = json.load(f)

    # Susun panel 3 baris atau 3 kolom
    # 3 kolom 640 x 460 -> 1920 x 460
    panel_hima = Image.new("RGB", (640 * 3, 460))

    for s_idx, scene_id in enumerate(SCENES_PILOT):
        patches_sc = [p for p in meta_hima["patches"] if p["scene_id"] == scene_id]
        patches_sc.sort(key=lambda x: x["patch_idx"])

        rgb_canvas = np.zeros((3, H_GRID, W_GRID), dtype=np.float32)
        count_canvas = np.zeros((H_GRID, W_GRID), dtype=np.float32)
        lbl_canvas = np.zeros((H_GRID, W_GRID), dtype=np.uint8)

        for p in patches_sc:
            pid = p["patch_id"]
            r0, r1 = p["row_slice"]
            c0, c1 = p["col_slice"]

            npz_fis = np.load(fisik_dir / f"{pid}.npz")
            npz_lbl = np.load(label_dir / f"{pid}.npz")

            p_rgb = render_himawari_rgb(npz_fis["features"])
            rgb_canvas[:, r0:r1, c0:c1] += p_rgb
            count_canvas[r0:r1, c0:c1] += 1.0
            lbl_canvas[r0:r1, c0:c1] = npz_lbl["label"]

        rgb_mosaic = rgb_canvas / np.maximum(count_canvas, 1.0)
        rgb_uint8 = np.clip(rgb_mosaic * 255.0, 0, 255).astype(np.uint8).transpose(1, 2, 0)

        im_pil = Image.fromarray(rgb_uint8).convert("RGBA")
        overlay = np.zeros((H_GRID, W_GRID, 4), dtype=np.uint8)
        # Warna pasti: cyan transparan
        overlay[lbl_canvas == 1] = [0, 220, 255, 120]
        # Warna ragu: kuning transparan (label 255 atau 2/3)
        overlay[(lbl_canvas == 255) | (lbl_canvas == 2) | (lbl_canvas == 3)] = [255, 220, 0, 100]

        combined = Image.alpha_composite(im_pil, Image.fromarray(overlay, "RGBA")).convert("RGB")

        # Simpan adegan individual
        scene_path = out_dir / f"mosaik_himawari_{scene_id}.png"
        combined.save(scene_path)

        panel_hima.paste(combined, (s_idx * 640, 0))

    hima_panel_path = out_dir / "panel_himawari_3_mosaik.png"
    panel_hima.save(hima_panel_path)
    print(f"Panel 3 mosaik Himawari disimpan ke: {hima_panel_path}")

    return str(smk_panel_path), str(hima_panel_path)


def main():
    label_dir = Path(r"D:\upwind_data\dataset_p3a_label_v1")
    fisik_dir = Path(r"D:\upwind_data\dataset_p3a_fisik_v3")
    pack_dir = Path(r"D:\smokeviz_pack")
    out_dir = Path(r"D:\upwind_data\pilot_hasil\domain")

    print("================================================================")
    print("ANALISIS STATISTIK PERBANDINGAN DOMAIN SMOKEVIZ VS HIMAWARI")
    print("================================================================\n")

    print("1. Mengekstrak 18 patch Himawari...")
    hima_data, hima_fraksi = ekstrak_piksel_himawari(label_dir, fisik_dir)

    print("2. Mengekstrak 1.000 subsampel SmokeViz (seed 0)...")
    smk_data, smk_fraksi, smk_meta = ekstrak_piksel_smokeviz(pack_dir, n_samples=1000, seed=0)

    print("\n--- LAJU PIKSEL ASAP (SMOKE PIXEL RATE) ---")
    print(f"SmokeViz (y > 0)                         : {smk_fraksi['fraksi_asap']:.4f} ({smk_fraksi['fraksi_asap']*100:.2f}%)")
    print(f"Himawari Pasti (label == 1)               : {hima_fraksi['fraksi_pasti']:.4f} ({hima_fraksi['fraksi_pasti']*100:.2f}%)")
    print(f"Himawari Ragu Sejati (label == 255)       : {hima_fraksi['fraksi_ragu']:.4f} ({hima_fraksi['fraksi_ragu']*100:.2f}%)")
    print(f"Himawari Total (Pasti + Ragu)             : {hima_fraksi['fraksi_total_asap']:.4f} ({hima_fraksi['fraksi_total_asap']*100:.2f}%)")

    # Metadata SmokeViz (rentang temporal dan satelit)
    sats = sorted(list(set(m.get("satellite", "") for m in smk_meta)))
    years = sorted(list(set(m.get("year", 0) for m in smk_meta)))
    days = [m.get("julian_day", 0) for m in smk_meta]
    print("\n--- METADATA SMOKEVIZ ---")
    print(f"Satelit GOES     : {sats}")
    print(f"Tahun            : {years}")
    print(f"Rentang Julian Day: {min(days)} s.d. {max(days)}")
    print("Koordinat lat/lon: Tidak tercatat dalam metadata JSON per tile (hanya nama file, tanggal/jam scan, dan ID tile).")

    # Statistik per kanal R, G, B
    print("\n--- DISTRIBUSI KANAL R, G, B & JARAK WASSERSTEIN-1 ---")
    hasil_stat = {}

    for kelas in ["latar", "asap"]:
        label_hima = "pasti" if kelas == "asap" else "latar"
        label_smk = "y > 0" if kelas == "asap" else "y == 0"
        hasil_stat[kelas] = {}

        print(f"\n[KELAS: {kelas.upper()} | SmokeViz: {label_smk} vs Himawari: {label_hima}]")
        print(f"{'Kanal':<6} | {'Domain':<10} | {'Rerata':<8} | {'Std':<8} | {'p5':<8} | {'p50':<8} | {'p95':<8} | {'W1 (Wasserstein-1)':<18}")
        print("-" * 88)

        for ch in ["R", "G", "B"]:
            vals_smk = smk_data[kelas][ch]
            vals_hima = hima_data[kelas][ch]

            st_smk = hitung_statistik_larik(vals_smk)
            st_hima = hitung_statistik_larik(vals_hima)

            w1 = hitung_wasserstein(vals_smk, vals_hima, max_subsample=100000, seed=0)

            hasil_stat[kelas][ch] = {
                "smokeviz": st_smk,
                "himawari": st_hima,
                "wasserstein_1": w1,
            }

            print(f"{ch:<6} | {'SmokeViz':<10} | {st_smk['mean']:<8.4f} | {st_smk['std']:<8.4f} | {st_smk['p5']:<8.4f} | {st_smk['p50']:<8.4f} | {st_smk['p95']:<8.4f} | {w1:<18.4f}")
            print(f"{'':<6} | {'Himawari':<10} | {st_hima['mean']:<8.4f} | {st_hima['std']:<8.4f} | {st_hima['p5']:<8.4f} | {st_hima['p50']:<8.4f} | {st_hima['p95']:<8.4f} |")

    # 3. Buat Panel Gambar
    print("\n3. Menyusun panel visualisasi gambar...")
    smk_path, hima_path = rakit_dan_simpan_panel(pack_dir, label_dir, fisik_dir, out_dir, seed=0)

    # Simpan ringkasan statistik ke JSON
    out_json = out_dir / "statistik_domain.json"
    ringkasan = {
        "smokeviz_fraksi_asap": smk_fraksi["fraksi_asap"],
        "himawari_fraksi_pasti": hima_fraksi["fraksi_pasti"],
        "himawari_fraksi_ragu": hima_fraksi["fraksi_ragu"],
        "himawari_fraksi_total_asap": hima_fraksi["fraksi_total_asap"],
        "statistik_kanal": hasil_stat,
        "panel_smokeviz": smk_path,
        "panel_himawari": hima_path,
    }
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(ringkasan, f, indent=2)

    print(f"\nRingkasan statistik domain disimpan ke: {out_json}")
    print("Selesai.")


if __name__ == "__main__":
    main()
