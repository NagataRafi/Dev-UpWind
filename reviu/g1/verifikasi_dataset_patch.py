#!/usr/bin/env python3
"""
Skrip independen reviu G1: Verifikasi Dataset Label Patch v1 dan Konsensus Terregistrasi.
Memeriksa struktur npz, konsistensi kelas, asersi tumpang tindih mozaik,
kecocokan manifest.json, dan perbandingan dengan label_terregistrasi_*.png.
"""

import json
from pathlib import Path
import numpy as np
from PIL import Image

SCENES = ["asap_2019-09-05", "asap_2019-09-14", "terkini_2026-10-23"]

# 6 irisan kalteng: (r0, r1, c0, c1)
SLICES = [
    (0, 256, 0, 256),
    (0, 256, 192, 448),
    (0, 256, 384, 640),
    (204, 460, 0, 256),
    (204, 460, 192, 448),
    (204, 460, 384, 640),
]

EXPECTED_KEYS = {"label", "mask_a", "mask_b", "luar_bingkai"}


def main():
    patch_dir = Path("D:/upwind_data/dataset_p3a_label_v1")
    terreg_dir = Path("D:/upwind_data/anotasi_pilot/konsensus_terregistrasi")
    out_dir = Path("D:/upwind_data/reviu_g1")
    out_dir.mkdir(parents=True, exist_ok=True)

    manifest_path = patch_dir / "manifest.json"
    with open(manifest_path, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    hasil_laporan = {}

    for scene in SCENES:
        scene_info = {
            "patch_checks": [],
            "tumpang_tindih_identik": True,
            "manifest_cocok": False,
            "png_terregistrasi_cocok": False,
            "jumlah_kelas_valid": 0,
            "jumlah_luar_bingkai": 0,
            "total_piksel": 0,
        }

        # Kanvas mozaik 460x640
        mozaik_label = np.full((460, 640), 255, dtype=np.uint8)
        mozaik_mask_a = np.zeros((460, 640), dtype=np.uint8)
        mozaik_mask_b = np.zeros((460, 640), dtype=np.uint8)
        mozaik_luar = np.zeros((460, 640), dtype=np.uint8)
        terisi = np.zeros((460, 640), dtype=bool)

        for p_idx, (r0, r1, c0, c1) in enumerate(SLICES):
            p_name = f"patch_{scene}_kalteng_p{p_idx:02d}.npz"
            p_path = patch_dir / p_name
            if not p_path.exists():
                raise FileNotFoundError(f"Berkas patch tidak ditemukan: {p_path}")

            npz = np.load(p_path)
            keys = set(npz.files)
            assert keys == EXPECTED_KEYS, f"Kunci patch tidak cocok di {p_name}: {keys}"

            lbl = npz["label"]
            ma = npz["mask_a"]
            mb = npz["mask_b"]
            lb = npz["luar_bingkai"]

            # Pemeriksaan tipe dan bentuk
            for k, arr in [("label", lbl), ("mask_a", ma), ("mask_b", mb), ("luar_bingkai", lb)]:
                assert arr.dtype == np.uint8, f"dtype {k} bukan uint8 di {p_name}"
                assert arr.shape == (256, 256), f"shape {k} bukan (256, 256) di {p_name}"

            # Aturan logika kelas per patch
            # 1. label == 1 tepat bila mask_a & mask_b & bukan luar_bingkai
            aturan_1 = np.all((lbl == 1) == ((ma == 1) & (mb == 1) & (lb == 0)))
            # 2. label == 255 tepat bila luar_bingkai == 1 ATAU (mask_a != mask_b & bukan luar_bingkai)
            aturan_255 = np.all((lbl == 255) == ((lb == 1) | ((ma != mb) & (lb == 0))))
            # 3. label == 0 tepat bila mask_a == 0 & mask_b == 0 & bukan luar_bingkai
            aturan_0 = np.all((lbl == 0) == ((ma == 0) & (mb == 0) & (lb == 0)))

            assert aturan_1, f"Pelanggaran aturan kelas 1 di {p_name}"
            assert aturan_255, f"Pelanggaran aturan kelas 255 di {p_name}"
            assert aturan_0, f"Pelanggaran aturan kelas 0 di {p_name}"

            # Asersi tumpang tindih pada wilayah yang sudah terisi
            wilayah_terisi = terisi[r0:r1, c0:c1]
            if np.any(wilayah_terisi):
                cocok_lbl = np.array_equal(mozaik_label[r0:r1, c0:c1][wilayah_terisi], lbl[wilayah_terisi])
                cocok_ma = np.array_equal(mozaik_mask_a[r0:r1, c0:c1][wilayah_terisi], ma[wilayah_terisi])
                cocok_mb = np.array_equal(mozaik_mask_b[r0:r1, c0:c1][wilayah_terisi], mb[wilayah_terisi])
                cocok_lb = np.array_equal(mozaik_luar[r0:r1, c0:c1][wilayah_terisi], lb[wilayah_terisi])
                if not (cocok_lbl and cocok_ma and cocok_mb and cocok_lb):
                    scene_info["tumpang_tindih_identik"] = False

            # Tempatkan ke kanvas
            mozaik_label[r0:r1, c0:c1] = lbl
            mozaik_mask_a[r0:r1, c0:c1] = ma
            mozaik_mask_b[r0:r1, c0:c1] = mb
            mozaik_luar[r0:r1, c0:c1] = lb
            terisi[r0:r1, c0:c1] = True

            scene_info["patch_checks"].append({
                "patch": p_name,
                "slice": [r0, r1, c0, c1],
                "unique_label": [int(x) for x in np.unique(lbl)],
                "unique_mask_a": [int(x) for x in np.unique(ma)],
                "unique_mask_b": [int(x) for x in np.unique(mb)],
                "unique_luar": [int(x) for x in np.unique(lb)],
                "aturan_1_ok": bool(aturan_1),
                "aturan_255_ok": bool(aturan_255),
                "aturan_0_ok": bool(aturan_0),
            })

        # Seluruh grid harus terisi penuh
        assert np.all(terisi), f"Ada piksel yang tidak tercakup irisan di {scene}"

        # Hitung statistik mozaik
        n_pasti = int(np.sum(mozaik_label == 1))
        n_bukan = int(np.sum(mozaik_label == 0))
        n_ragu_sejati = int(np.sum((mozaik_label == 255) & (mozaik_luar == 0)))
        n_luar = int(np.sum(mozaik_luar == 1))
        n_hanya_a = int(np.sum((mozaik_mask_a == 1) & (mozaik_mask_b == 0) & (mozaik_luar == 0)))
        n_hanya_b = int(np.sum((mozaik_mask_a == 0) & (mozaik_mask_b == 1) & (mozaik_luar == 0)))
        total_valid = n_pasti + n_bukan + n_ragu_sejati
        total_semua = total_valid + n_luar

        scene_info["jumlah_kelas_valid"] = total_valid
        scene_info["jumlah_luar_bingkai"] = n_luar
        scene_info["total_piksel"] = total_semua
        scene_info["rincian_piksel"] = {
            "pasti": n_pasti,
            "bukan": n_bukan,
            "ragu_sejati": n_ragu_sejati,
            "hanya_a": n_hanya_a,
            "hanya_b": n_hanya_b,
            "luar_bingkai": n_luar,
        }

        # Verifikasi syarat 286.720 per adegan
        assert total_valid == 286720, f"Total kelas valid {total_valid} != 286.720 di {scene}"
        assert n_luar == 7680, f"Total luar bingkai {n_luar} != 7.680 di {scene}"
        assert total_semua == 294400, f"Total piksel {total_semua} != 294.400 di {scene}"

        # Periksa kecocokan dengan manifest.json
        mf_scene = manifest["ringkasan_adegan"][scene]["stats_sesudah"]
        manifest_cocok = (
            (mf_scene["n_pasti"] == n_pasti) and
            (mf_scene["n_bukan"] == n_bukan) and
            (mf_scene["n_ragu_sejati"] == n_ragu_sejati) and
            (mf_scene["n_luar_bingkai"] == n_luar)
        )
        scene_info["manifest_cocok"] = bool(manifest_cocok)

        # 2e. Bandingkan dengan label_terregistrasi_*.png
        png_path = terreg_dir / f"label_terregistrasi_{scene}.png"
        img_png = Image.open(png_path)
        arr_png = np.array(img_png, dtype=np.uint8)
        png_cocok = np.array_equal(mozaik_label, arr_png)
        scene_info["png_terregistrasi_cocok"] = bool(png_cocok)

        hasil_laporan[scene] = scene_info

    out_file = out_dir / "hasil_dataset_patch.json"
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(hasil_laporan, f, indent=2)

    print(f"Hasil verifikasi dataset patch tersimpan di {out_file}")
    for sc, res in hasil_laporan.items():
        print(f"\nAdegan: {sc}")
        print(f"  Tumpang tindih 6 irisan identik: {res['tumpang_tindih_identik']}")
        print(f"  Total kelas valid: {res['jumlah_kelas_valid']} (Target: 286720)")
        print(f"  Luar bingkai: {res['jumlah_luar_bingkai']} (Target: 7680)")
        print(f"  Manifest cocok: {res['manifest_cocok']}")
        print(f"  PNG terregistrasi identik bit-for-bit: {res['png_terregistrasi_cocok']}")


if __name__ == "__main__":
    main()
