#!/usr/bin/env python3
"""
Skrip independen reviu G1: Verifikasi Registrasi Affine P ke N.
Tidak mengimpor eval.registrasi_label.
Metode: Optimasi korelasi global Pearson langsung (direct global correlation optimization via Powell)
dengan interpolasi bilinear scipy.ndimage.map_coordinates.
"""

import json
from pathlib import Path
import numpy as np
from PIL import Image
from scipy.ndimage import map_coordinates
from scipy.optimize import minimize

SCENES = ["asap_2019-09-05", "asap_2019-09-14", "terkini_2026-10-23"]

LAPORAN_AFFINE = {
    "asap_2019-09-05": {
        "sx": 0.980034, "tx": 0.950,
        "sy": 1.021766, "ty": 1.834,
        "corr_sebelum": 0.6246,
        "corr_sesudah": 0.9926,
    },
    "asap_2019-09-14": {
        "sx": 0.980365, "tx": 0.907,
        "sy": 1.021934, "ty": 1.901,
        "corr_sebelum": 0.8143,
        "corr_sesudah": 0.9965,
    },
    "terkini_2026-10-23": {
        "sx": 0.980519, "tx": 0.785,
        "sy": 1.022676, "ty": 1.720,
        "corr_sebelum": 0.9039,
        "corr_sesudah": 0.9984,
    },
}


def evaluasi_korelasi(P, N, sx, tx, sy, ty, margin=20):
    """Menghitung korelasi Pearson antara N dan P yang dipetakan dengan affine."""
    H, W = N.shape
    r_n, c_n = np.meshgrid(np.arange(H), np.arange(W), indexing="ij")
    valid = (r_n >= margin) & (r_n < H - margin) & (c_n >= margin) & (c_n < W - margin)
    n_vals = N[valid]

    coords = np.array([sy * r_n[valid] + ty, sx * c_n[valid] + tx])
    p_sampled = map_coordinates(P, coords, order=1, mode="nearest")

    std_p = np.std(p_sampled)
    std_n = np.std(n_vals)
    if std_p < 1e-6 or std_n < 1e-6:
        return 0.0
    return float(np.corrcoef(n_vals, p_sampled)[0, 1])


def optimasi_affine(P, N, init_params=(0.98, 0.9, 1.02, 1.8), margin=20):
    """Optimasi numerik langsung parameter affine untuk memaksimalkan korelasi."""
    H, W = N.shape
    r_n, c_n = np.meshgrid(np.arange(H), np.arange(W), indexing="ij")
    valid = (r_n >= margin) & (r_n < H - margin) & (c_n >= margin) & (c_n < W - margin)
    n_vals = N[valid]

    def loss(p):
        sx, tx, sy, ty = p
        coords = np.array([sy * r_n[valid] + ty, sx * c_n[valid] + tx])
        p_sampled = map_coordinates(P, coords, order=1, mode="nearest")
        std_p = np.std(p_sampled)
        if std_p < 1e-6:
            return 0.0
        return -float(np.corrcoef(n_vals, p_sampled)[0, 1])

    res = minimize(loss, list(init_params), method="Powell", options={"xtol": 1e-5, "ftol": 1e-6})
    return res.x, -float(res.fun)


def hitung_selisih_piksel_koordinat(sx_indep, tx_indep, sy_indep, ty_indep,
                                    sx_lap, tx_lap, sy_lap, ty_lap,
                                    H=460, W=640):
    """
    Menghitung selisih koordinat (cP, rP) antara estimasi independen dan laporan
    pada 4 sudut dan titik tengah bingkai 460x640.
    """
    titik_uji = [
        ("kiri_atas", 0, 0),
        ("kanan_atas", 0, W - 1),
        ("kiri_bawah", H - 1, 0),
        ("kanan_bawah", H - 1, W - 1),
        ("tengah", H // 2, W // 2),
    ]

    hasil_titik = {}
    delta_maks_c = 0.0
    delta_maks_r = 0.0
    delta_maks_euklid = 0.0

    for nama, r, c in titik_uji:
        c_lap = sx_lap * c + tx_lap
        r_lap = sy_lap * r + ty_lap

        c_ind = sx_indep * c + tx_indep
        r_ind = sy_indep * r + ty_indep

        dc = abs(c_ind - c_lap)
        dr = abs(r_ind - r_lap)
        de = np.sqrt(dc**2 + dr**2)

        hasil_titik[nama] = {
            "r_n": r, "c_n": c,
            "c_lap": float(c_lap), "r_lap": float(r_lap),
            "c_indep": float(c_ind), "r_indep": float(r_ind),
            "delta_c": float(dc), "delta_r": float(dr),
            "delta_euklid": float(de),
        }

        delta_maks_c = max(delta_maks_c, dc)
        delta_maks_r = max(delta_maks_r, dr)
        delta_maks_euklid = max(delta_maks_euklid, de)

    return hasil_titik, float(delta_maks_c), float(delta_maks_r), float(delta_maks_euklid)


def main():
    repo_root = Path("C:/Users/ADMIN/reviu_g1")
    n_dir = Path("D:/upwind_data/anotasi_pilot/render_baru_20261107")
    out_dir = Path("D:/upwind_data/reviu_g1")
    out_dir.mkdir(parents=True, exist_ok=True)

    hasil_registrasi = {}

    for scene in SCENES:
        p_path = repo_root / f"docs/anotasi/kalteng/{scene}/rgb.png"
        n_path = n_dir / f"{scene}/rgb.png"

        img_p = Image.open(p_path).convert("L")
        img_n = Image.open(n_path).convert("L")

        arr_p = np.array(img_p, dtype=np.float64)
        arr_n = np.array(img_n, dtype=np.float64)

        # 1. Korelasi sebelum (identity: sx=1, tx=0, sy=1, ty=0)
        corr_sebelum_indep = evaluasi_korelasi(arr_p, arr_n, 1.0, 0.0, 1.0, 0.0)

        # 2. Korelasi dengan parameter laporan
        lap = LAPORAN_AFFINE[scene]
        corr_laporan_dihitung = evaluasi_korelasi(arr_p, arr_n, lap["sx"], lap["tx"], lap["sy"], lap["ty"])

        # 3. Estimasi independen dengan Powell
        params_opt, corr_opt = optimasi_affine(arr_p, arr_n, init_params=(lap["sx"], lap["tx"], lap["sy"], lap["ty"]))
        sx_ind, tx_ind, sy_ind, ty_ind = params_opt

        # 4. Selisih koordinat dalam piksel
        titik, maks_dc, maks_dr, maks_de = hitung_selisih_piksel_koordinat(
            sx_ind, tx_ind, sy_ind, ty_ind,
            lap["sx"], lap["tx"], lap["sy"], lap["ty"]
        )

        hasil_registrasi[scene] = {
            "parameter_laporan": lap,
            "parameter_independen": {
                "sx": float(sx_ind), "tx": float(tx_ind),
                "sy": float(sy_ind), "ty": float(ty_ind),
                "corr_sebelum": float(corr_sebelum_indep),
                "corr_sesudah": float(corr_opt),
            },
            "evaluasi_parameter_laporan_pada_korelasi_kita": float(corr_laporan_dihitung),
            "selisih_parameter": {
                "delta_sx": float(sx_ind - lap["sx"]),
                "delta_tx": float(tx_ind - lap["tx"]),
                "delta_sy": float(sy_ind - lap["sy"]),
                "delta_ty": float(ty_ind - lap["ty"]),
            },
            "selisih_koordinat_piksel": {
                "titik_uji": titik,
                "maks_delta_kolom_px": maks_dc,
                "maks_delta_baris_px": maks_dr,
                "maks_delta_euklid_px": maks_de,
            }
        }

    out_file = out_dir / "hasil_registrasi_affine.json"
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(hasil_registrasi, f, indent=2)

    print(f"Hasil verifikasi registrasi tersimpan di {out_file}")
    for sc, res in hasil_registrasi.items():
        print(f"\nAdegan: {sc}")
        lap = res["parameter_laporan"]
        ind = res["parameter_independen"]
        sel = res["selisih_koordinat_piksel"]
        print(f"  Laporan: sx={lap['sx']:.6f}, tx={lap['tx']:.3f}, sy={lap['sy']:.6f}, ty={lap['ty']:.3f}")
        print(f"           Korelasi: {lap['corr_sebelum']:.4f} -> {lap['corr_sesudah']:.4f}")
        print(f"  Indepen: sx={ind['sx']:.6f}, tx={ind['tx']:.3f}, sy={ind['sy']:.6f}, ty={ind['ty']:.3f}")
        print(f"           Korelasi: {ind['corr_sebelum']:.4f} -> {ind['corr_sesudah']:.4f}")
        print(f"  Beda Koordinat Maksimal dalam Piksel: {sel['maks_delta_euklid_px']:.3f} px (kolom: {sel['maks_delta_kolom_px']:.3f} px, baris: {sel['maks_delta_baris_px']:.3f} px)")


if __name__ == "__main__":
    main()
