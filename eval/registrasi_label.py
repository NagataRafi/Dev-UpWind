# -*- coding: utf-8 -*-
r"""
Modul Registrasi Citra Anotasi (P vs N) dan Pemindahan Label Konsensus ke Patch Dataset (Fase P3b/P4).

Alur:
1. N vs D: Evaluasi keselarasan citra render baru (N) vs rakitan patch dataset v3 (D) pada (0,0).
2. P vs N: Estimasi transformasi spasial citra anotasi lama (P, commit 5064f3c) ke render baru (N)
   menggunakan registrasi berbasis jendela (grid 4x4, NCC, pencarian +/-20 px, interpolasi sub-piksel parabolik,
   fit kuadrat terkecil robust).
3. Uji sintetis: Pemulihan transformasi buatan (skala 1,02, geser (5, -7)) dengan galat < 0,3 piksel.
4. Pemindahan label: Jika N vs D >= 0,99 dan korelasi sesudah affine >= 0,95, warp mask A dan B (nearest,
   nilai luar bingkai = 255), bentuk label konsensus terregistrasi, simpan ke konsensus_terregistrasi/,
   serta iris ke potongan 256x256 di dataset_p3a_label_v1/ beserta kunci luar_bingkai dan manifest.json.
5. Visual pemeriksaan: Membuat gambar registrasi 3 kolom dan grid patch 2x3 dengan batas kelas di registrasi_cek/.
"""

import os
import sys
import io
import json
import subprocess
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import map_coordinates, binary_dilation, binary_erosion

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
from pipeline.config import get_data_dir

ANOTASI_DIR = REPO_ROOT / "docs" / "anotasi" / "kalteng"
_DATA_DIR = get_data_dir()
RENDER_BARU_DIR = _DATA_DIR / "anotasi_pilot" / "render_baru_20261107"
DATASET_V3_DIR = _DATA_DIR / "dataset_p3a_fisik_v3"
KONSENSUS_TERREGISTRASI_DIR = _DATA_DIR / "anotasi_pilot" / "konsensus_terregistrasi"
DATASET_LABEL_V1_DIR = _DATA_DIR / "dataset_p3a_label_v1"
REGISTRASI_CEK_DIR = _DATA_DIR / "anotasi_pilot" / "registrasi_cek"

TARGET_ADEGAN = [
    "asap_2019-09-05",
    "asap_2019-09-14",
    "terkini_2026-10-23",
]

SLICES_KALTENG = [
    (0, 256, 0, 256),
    (0, 256, 192, 448),
    (0, 256, 384, 640),
    (204, 460, 0, 256),
    (204, 460, 192, 448),
    (204, 460, 384, 640),
]

H_GRID, W_GRID = 460, 640


def warp_affine_nearest(arr_source, sx, tx, sy, ty, H=H_GRID, W=W_GRID, cval=255):
    """Warp array 2D dari ruang sumber P ke target N dengan nearest-neighbor.

    Pemetaan koordinat balik (pull):
      c_p = round(sx * c_n + tx)
      r_p = round(sy * r_n + ty)
    """
    r_N, c_N = np.mgrid[0:H, 0:W]
    c_p = np.round(sx * c_N + tx).astype(int)
    r_p = np.round(sy * r_N + ty).astype(int)
    valid_P = (c_p >= 0) & (c_p < W) & (r_p >= 0) & (r_p < H)
    out = np.full((H, W), cval, dtype=arr_source.dtype)
    out[valid_P] = arr_source[r_p[valid_P], c_p[valid_P]]
    return out, valid_P


def warp_affine_bilinear(arr_source, sx, tx, sy, ty, H=H_GRID, W=W_GRID):
    """Warp citra kontinu 2D dari ruang sumber P ke target N dengan interpolasi bilinear.

    Pemetaan koordinat balik (pull):
      c_p = sx * c_n + tx
      r_p = sy * r_n + ty
    """
    r_N, c_N = np.mgrid[0:H, 0:W]
    c_p = sx * c_N + tx
    r_p = sy * r_N + ty
    valid_P = (c_p >= 0) & (c_p < W) & (r_p >= 0) & (r_p < H)
    warped = map_coordinates(arr_source, [r_p, c_p], order=1, mode="nearest")
    return warped, valid_P


def muat_citra_P_dari_git(scene_id, commit="5064f3c"):
    """Memuat citra rgb.png dari commit historis git 5064f3c (versi penganotasi)."""
    rel_path = f"docs/anotasi/kalteng/{scene_id}/rgb.png"
    cmd = ["git", "show", f"{commit}:{rel_path}"]
    data = subprocess.check_output(cmd)
    img = Image.open(io.BytesIO(data))
    return img


def muat_citra_N(scene_id, render_dir=RENDER_BARU_DIR):
    """Memuat citra rgb.png hasil render baru pipeline sekarang."""
    p1 = render_dir / scene_id / "rgb.png"
    p2 = render_dir / "kalteng" / scene_id / "rgb.png"
    path = p1 if p1.exists() else p2
    if not path.exists():
        raise FileNotFoundError(f"Citra render baru tidak ditemukan di {p1} atau {p2}")
    return Image.open(path)


def rakit_citra_D_dari_dataset_v3(scene_id, dataset_dir=DATASET_V3_DIR):
    """Merakit komposit visual RGB dan luminans dari patch dataset v3."""
    full_feat = np.zeros((15, H_GRID, W_GRID), dtype=np.float32)
    for idx, (r0, r1, c0, c1) in enumerate(SLICES_KALTENG):
        p_path = dataset_dir / f"patch_{scene_id}_kalteng_p{idx:02d}.npz"
        if not p_path.exists():
            raise FileNotFoundError(f"Patch dataset v3 tidak ditemukan: {p_path}")
        feat = np.load(p_path)["features"]
        full_feat[:, r0:r1, c0:c1] = feat

    max_ref = 0.75
    r_D = np.clip(full_feat[2] / max_ref, 0.0, 1.0) ** (1.0 / 1.2) * 255.0
    g_D = np.clip(full_feat[1] / max_ref, 0.0, 1.0) ** (1.0 / 1.2) * 255.0
    b_D = np.clip(full_feat[0] / max_ref, 0.0, 1.0) ** (1.0 / 1.2) * 255.0
    arr_D = np.stack([r_D, g_D, b_D], axis=-1)
    img_D = Image.fromarray(np.round(arr_D).astype(np.uint8))
    return img_D, arr_D


def evaluasi_4a_N_vs_D(scene_id):
    """Evaluasi keselarasan spasial N vs D pada pergeseran (0,0)."""
    img_N = muat_citra_N(scene_id)
    arr_N = np.asarray(img_N, dtype=np.float32)
    lum_N = np.asarray(img_N.convert("L"), dtype=np.float32)

    img_D, arr_D = rakit_citra_D_dari_dataset_v3(scene_id)
    lum_D = np.asarray(img_D.convert("L"), dtype=np.float32)

    corr_00 = float(np.corrcoef(lum_N.flatten(), lum_D.flatten())[0, 1])

    diff_r = np.abs(arr_N[:, :, 0] - arr_D[:, :, 0])
    diff_g = np.abs(arr_N[:, :, 1] - arr_D[:, :, 1])
    diff_b = np.abs(arr_N[:, :, 2] - arr_D[:, :, 2])

    return {
        "scene_id": scene_id,
        "corr_00": corr_00,
        "diff_r_max": float(diff_r.max()),
        "diff_r_mean": float(diff_r.mean()),
        "diff_g_max": float(diff_g.max()),
        "diff_g_mean": float(diff_g.mean()),
        "diff_b_max": float(diff_b.max()),
        "diff_b_mean": float(diff_b.mean()),
    }


def ncc_window(T, C):
    """Normalized cross correlation antara template T dan candidate C."""
    T_z = T - np.mean(T)
    C_z = C - np.mean(C)
    denom = np.sqrt(np.sum(T_z ** 2) * np.sum(C_z ** 2))
    return float(np.sum(T_z * C_z) / denom) if denom > 0 else -1.0


def cari_subpixel_ncc(arr_N, arr_P, xc, yc, hw=30, search_r=20):
    """Mencari titik korespondensi di P untuk jendela N berpusat (xc, yc) dengan interpolasi parabolik sub-piksel."""
    T = arr_N[yc - hw : yc + hw, xc - hw : xc + hw]
    best_ncc = -2.0
    best_dx, best_dy = 0, 0
    grid_ncc = np.zeros((2 * search_r + 1, 2 * search_r + 1))

    for dy_idx, dy in enumerate(range(-search_r, search_r + 1)):
        for dx_idx, dx in enumerate(range(-search_r, search_r + 1)):
            C = arr_P[yc + dy - hw : yc + dy + hw, xc + dx - hw : xc + dx + hw]
            val = ncc_window(T, C)
            grid_ncc[dy_idx, dx_idx] = val
            if val > best_ncc:
                best_ncc = val
                best_dx, best_dy = dx, dy

    # Interpolasi parabolik 1D independen pada puncak
    iy = best_dy + search_r
    ix = best_dx + search_r
    delta_x, delta_y = 0.0, 0.0

    if 0 < ix < 2 * search_r:
        c_l, c_c, c_r = grid_ncc[iy, ix - 1], grid_ncc[iy, ix], grid_ncc[iy, ix + 1]
        denom = 2 * (c_l - 2 * c_c + c_r)
        if abs(denom) > 1e-6:
            d = (c_l - c_r) / denom
            if abs(d) <= 1.0:
                delta_x = d

    if 0 < iy < 2 * search_r:
        c_u, c_c, c_d = grid_ncc[iy - 1, ix], grid_ncc[iy, ix], grid_ncc[iy + 1, ix]
        denom = 2 * (c_u - 2 * c_c + c_d)
        if abs(denom) > 1e-6:
            d = (c_u - c_d) / denom
            if abs(d) <= 1.0:
                delta_y = d

    return best_dx + delta_x, best_dy + delta_y, best_ncc


def estimasi_transformasi_P_ke_N(arr_N, arr_P, hw=30, search_r=20):
    """Estimasi transformasi spasial P ke N menggunakan grid jendela 4x4.

    Model Affine:
      c' = s_x * c + t_x
      r' = s_y * r + t_y
    di mana (c, r) adalah koordinat di N dan (c', r') adalah koordinat bersesuaian di P.
    """
    x_centers = [80, 240, 400, 560]
    y_centers = [58, 172, 288, 402]

    pts_N = []
    pts_P = []
    ncc_list = []

    for yc in y_centers:
        for xc in x_centers:
            dx, dy, ncc = cari_subpixel_ncc(arr_N, arr_P, xc, yc, hw=hw, search_r=search_r)
            pts_N.append([xc, yc])
            pts_P.append([xc + dx, yc + dy])
            ncc_list.append(ncc)

    pts_N = np.array(pts_N, dtype=np.float64)  # (16, 2)
    pts_P = np.array(pts_P, dtype=np.float64)  # (16, 2)

    # 1. Translasi saja
    tx_trans = float(np.mean(pts_P[:, 0] - pts_N[:, 0]))
    ty_trans = float(np.mean(pts_P[:, 1] - pts_N[:, 1]))
    res_trans = np.sqrt(
        (pts_P[:, 0] - (pts_N[:, 0] + tx_trans)) ** 2
        + (pts_P[:, 1] - (pts_N[:, 1] + ty_trans)) ** 2
    )

    # 2. Affine (skala x dan y, geser)
    A_x = np.column_stack([pts_N[:, 0], np.ones(16)])
    sx, tx = np.linalg.lstsq(A_x, pts_P[:, 0], rcond=None)[0]

    A_y = np.column_stack([pts_N[:, 1], np.ones(16)])
    sy, ty = np.linalg.lstsq(A_y, pts_P[:, 1], rcond=None)[0]

    pred_P = np.column_stack([sx * pts_N[:, 0] + tx, sy * pts_N[:, 1] + ty])
    res_aff = np.sqrt(np.sum((pts_P - pred_P) ** 2, axis=1))

    # Resampling bilinear P ke N menggunakan fungsi standar
    P_warped, valid = warp_affine_bilinear(arr_P, sx, tx, sy, ty, H=H_GRID, W=W_GRID)

    corr_sebelum = float(np.corrcoef(arr_N.flatten(), arr_P.flatten())[0, 1])
    corr_sesudah = float(np.corrcoef(arr_N[valid].flatten(), P_warped[valid].flatten())[0, 1])

    return {
        "translasi": {
            "tx": tx_trans,
            "ty": ty_trans,
            "res_mean": float(np.mean(res_trans)),
            "res_max": float(np.max(res_trans)),
        },
        "affine": {
            "sx": float(sx),
            "tx": float(tx),
            "sy": float(sy),
            "ty": float(ty),
            "res_mean": float(np.mean(res_aff)),
            "res_max": float(np.max(res_aff)),
        },
        "corr_sebelum": corr_sebelum,
        "corr_sesudah": corr_sesudah,
        "pts_N": pts_N,
        "pts_P": pts_P,
        "ncc_list": ncc_list,
    }


def uji_sintetis_4c():
    """Uji unit sintetis: pemulihan transformasi buatan (skala 1,02, geser (5, -7)) < 0,3 px."""
    np.random.seed(42)
    H, W = H_GRID, W_GRID
    x = np.linspace(0, 10, W)
    y = np.linspace(0, 10, H)
    xx, yy = np.meshgrid(x, y)
    N_syn = (
        np.sin(xx) * np.cos(yy)
        + 0.5 * np.sin(2.3 * xx + 1.2 * yy)
        + 0.2 * np.random.randn(H, W)
    )

    sx_true, tx_true = 1.02, 5.0
    sy_true, ty_true = 1.02, -7.0

    r_p_grid, c_p_grid = np.mgrid[0:H, 0:W]
    c_n_grid = (c_p_grid - tx_true) / sx_true
    r_n_grid = (r_p_grid - ty_true) / sy_true

    P_syn = map_coordinates(N_syn, [r_n_grid, c_n_grid], order=3, mode="reflect")

    res = estimasi_transformasi_P_ke_N(N_syn, P_syn, hw=30, search_r=20)
    aff = res["affine"]

    pts_N = res["pts_N"]
    pts_P_pred = np.column_stack([aff["sx"] * pts_N[:, 0] + aff["tx"], aff["sy"] * pts_N[:, 1] + aff["ty"]])
    pts_P_true = np.column_stack([sx_true * pts_N[:, 0] + tx_true, sy_true * pts_N[:, 1] + ty_true])
    point_errors = np.sqrt(np.sum((pts_P_pred - pts_P_true) ** 2, axis=1))
    max_err = float(np.max(point_errors))

    assert max_err < 0.3, f"Galat uji sintetis {max_err:.4f} px melebihi ambang 0,3 px"
    return {
        "status": "LULUS",
        "sx_est": aff["sx"],
        "tx_est": aff["tx"],
        "sy_est": aff["sy"],
        "ty_est": aff["ty"],
        "max_point_error": max_err,
    }


def warp_mask_dan_bentuk_konsensus(scene_id, aff_params, out_png_dir=KONSENSUS_TERREGISTRASI_DIR):
    """Warp mask A dan B 640x460 dari bingkai P ke N (nearest, luar bingkai = 255),
    memisahkan kunci luar_bingkai dan 4 fraksi kelas.
    """
    from eval.konsensus import muat_mask_pasti_dan_ragu, simpan_label_png

    path_a = ANOTASI_DIR / scene_id / "hasil_anotasi_kalteng.geojson"
    path_b = ANOTASI_DIR / scene_id / "penganotasi_B" / "hasil_anotasi_kalteng_B.geojson"
    path_pgw = ANOTASI_DIR / scene_id / "rgb.pgw"

    a_pasti, a_ragu = muat_mask_pasti_dan_ragu(str(path_a), str(path_pgw), W_GRID, H_GRID)
    b_pasti, b_ragu = muat_mask_pasti_dan_ragu(str(path_b), str(path_pgw), W_GRID, H_GRID)

    mask_a_orig = (a_pasti | a_ragu).astype(np.uint8)
    mask_b_orig = (b_pasti | b_ragu).astype(np.uint8)

    sx, tx = aff_params["sx"], aff_params["tx"]
    sy, ty = aff_params["sy"], aff_params["ty"]

    # Warp mask A dan B dengan fungsi nearest terstandar
    mask_a_warp, valid_P_a = warp_affine_nearest(mask_a_orig, sx, tx, sy, ty, H=H_GRID, W=W_GRID, cval=255)
    mask_b_warp, valid_P_b = warp_affine_nearest(mask_b_orig, sx, tx, sy, ty, H=H_GRID, W=W_GRID, cval=255)
    valid_P = valid_P_a & valid_P_b

    luar_bingkai = (~valid_P).astype(np.uint8)

    # Warp komponen pasti dan ragu untuk menghitung konsensus secara presisi
    a_pasti_w, _ = warp_affine_nearest(a_pasti.astype(np.uint8), sx, tx, sy, ty, H=H_GRID, W=W_GRID, cval=0)
    a_ragu_w, _ = warp_affine_nearest(a_ragu.astype(np.uint8), sx, tx, sy, ty, H=H_GRID, W=W_GRID, cval=0)
    b_pasti_w, _ = warp_affine_nearest(b_pasti.astype(np.uint8), sx, tx, sy, ty, H=H_GRID, W=W_GRID, cval=0)
    b_ragu_w, _ = warp_affine_nearest(b_ragu.astype(np.uint8), sx, tx, sy, ty, H=H_GRID, W=W_GRID, cval=0)

    # Label warp: default 255
    lbl_warp = np.full((H_GRID, W_GRID), 255, dtype=np.uint8)

    # Di dalam bingkai P yang valid:
    # 1 = Pasti (disepakati keduanya, tidak ada tanda ragu)
    # 0 = Bukan asap (di luar seluruh poligon A dan B)
    # 255 = Ragu_sejati (hanya salah satu penganotasi, atau poligon bertanda ragu)
    is_ragu_fitur = (a_ragu_w == 1) | (b_ragu_w == 1)
    is_pasti = valid_P & (a_pasti_w == 1) & (b_pasti_w == 1) & (~is_ragu_fitur)
    is_bukan = valid_P & (a_pasti_w == 0) & (a_ragu_w == 0) & (b_pasti_w == 0) & (b_ragu_w == 0)

    lbl_warp[is_pasti] = 1
    lbl_warp[is_bukan] = 0
    # Piksel valid_P lainnya bernilai 255 (ragu_sejati)

    # Simpan PNG terregistrasi
    out_png_dir.mkdir(parents=True, exist_ok=True)
    out_png_path = out_png_dir / f"label_terregistrasi_{scene_id}.png"
    simpan_label_png(lbl_warp, str(out_png_path))

    # Total piksel
    total_px = H_GRID * W_GRID

    # Konsensus sebelum warp (asli P):
    # Seluruh piksel berada di dalam bingkai P, sehingga luar_bingkai = 0
    ragu_orig_fitur = a_ragu | b_ragu
    pasti_orig = a_pasti & b_pasti & (~ragu_orig_fitur)
    bukan_orig = (~a_pasti) & (~a_ragu) & (~b_pasti) & (~b_ragu)
    ragu_sejati_orig = (~pasti_orig) & (~bukan_orig)

    n_p_sblm = int(np.sum(pasti_orig))
    n_b_sblm = int(np.sum(bukan_orig))
    n_rs_sblm = int(np.sum(ragu_sejati_orig))
    n_lb_sblm = 0

    stats_sebelum = {
        "n_pasti": n_p_sblm,
        "n_bukan": n_b_sblm,
        "n_ragu_sejati": n_rs_sblm,
        "n_luar_bingkai": n_lb_sblm,
        "fraksi_pasti": float(n_p_sblm) / total_px,
        "fraksi_bukan": float(n_b_sblm) / total_px,
        "fraksi_ragu_sejati": float(n_rs_sblm) / total_px,
        "fraksi_luar_bingkai": 0.0,
    }

    # Sesudah warp (di ruang N):
    n_p_ssdh = int(np.sum(lbl_warp == 1))
    n_b_ssdh = int(np.sum(lbl_warp == 0))
    n_lb_ssdh = int(np.sum(luar_bingkai == 1))
    n_rs_ssdh = int(np.sum((lbl_warp == 255) & (luar_bingkai == 0)))

    stats_sesudah = {
        "n_pasti": n_p_ssdh,
        "n_bukan": n_b_ssdh,
        "n_ragu_sejati": n_rs_ssdh,
        "n_luar_bingkai": n_lb_ssdh,
        "fraksi_pasti": float(n_p_ssdh) / total_px,
        "fraksi_bukan": float(n_b_ssdh) / total_px,
        "fraksi_ragu_sejati": float(n_rs_ssdh) / total_px,
        "fraksi_luar_bingkai": float(n_lb_ssdh) / total_px,
    }

    return (
        lbl_warp,
        mask_a_warp,
        mask_b_warp,
        luar_bingkai,
        out_png_path,
        stats_sebelum,
        stats_sesudah,
    )


def potong_ke_patch_dataset(
    scene_id,
    lbl_warp,
    mask_a_warp,
    mask_b_warp,
    luar_bingkai,
    out_dir=DATASET_LABEL_V1_DIR,
):
    """Mengiris label terregistrasi, mask A/B, dan kunci luar_bingkai ke potongan 256x256."""
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest_entries = []

    for p_idx, (r0, r1, c0, c1) in enumerate(SLICES_KALTENG):
        patch_id = f"patch_{scene_id}_kalteng_p{p_idx:02d}"
        patch_lbl = lbl_warp[r0:r1, c0:c1].copy()
        patch_ma = mask_a_warp[r0:r1, c0:c1].copy()
        patch_mb = mask_b_warp[r0:r1, c0:c1].copy()
        patch_lb = luar_bingkai[r0:r1, c0:c1].copy()

        out_npz = out_dir / f"{patch_id}.npz"
        np.savez_compressed(
            str(out_npz),
            label=patch_lbl,
            mask_a=patch_ma,
            mask_b=patch_mb,
            luar_bingkai=patch_lb,
        )

        n_p = int(np.sum(patch_lbl == 1))
        n_b = int(np.sum(patch_lbl == 0))
        n_lb = int(np.sum(patch_lb == 1))
        n_rs = int(np.sum((patch_lbl == 255) & (patch_lb == 0)))
        tot = 256 * 256

        meta = {
            "patch_id": patch_id,
            "scene_id": scene_id,
            "region": "kalteng",
            "patch_idx": p_idx,
            "row_slice": [r0, r1],
            "col_slice": [c0, c1],
            "shape": [256, 256],
            "n_pasti": n_p,
            "n_bukan": n_b,
            "n_ragu_sejati": n_rs,
            "n_luar_bingkai": n_lb,
            "fraksi_pasti": round(float(n_p) / tot, 4),
            "fraksi_bukan": round(float(n_b) / tot, 4),
            "fraksi_ragu_sejati": round(float(n_rs) / tot, 4),
            "fraksi_luar_bingkai": round(float(n_lb) / tot, 4),
        }
        manifest_entries.append(meta)

    return manifest_entries


def buat_outline_2px(mask_biner):
    """Menghasilkan masker outline setebal 2 px dari masker boolean biner."""
    if not np.any(mask_biner):
        return np.zeros_like(mask_biner, dtype=bool)
    dil = binary_dilation(mask_biner, iterations=1)
    ero = binary_erosion(mask_biner, iterations=1)
    return dil & (~ero)


def buat_gambar_registrasi_3_kolom(scene_id, aff_params, out_dir=REGISTRASI_CEK_DIR):
    """Membuat visual pemeriksaan per adegan 3 kolom (masing-masing 480x345).

    Kolom 1: P dengan outline poligon A (kuning) dan B (merah) sebelum warp.
    Kolom 2: N dengan outline sama tanpa warp.
    Kolom 3: N dengan outline sesudah warp.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"registrasi_{scene_id}.png"

    from eval.konsensus import muat_mask_pasti_dan_ragu

    path_a = ANOTASI_DIR / scene_id / "hasil_anotasi_kalteng.geojson"
    path_b = ANOTASI_DIR / scene_id / "penganotasi_B" / "hasil_anotasi_kalteng_B.geojson"
    path_pgw = ANOTASI_DIR / scene_id / "rgb.pgw"

    a_p, a_r = muat_mask_pasti_dan_ragu(str(path_a), str(path_pgw), W_GRID, H_GRID)
    b_p, b_r = muat_mask_pasti_dan_ragu(str(path_b), str(path_pgw), W_GRID, H_GRID)
    mask_a_orig = (a_p | a_r).astype(bool)
    mask_b_orig = (b_p | b_r).astype(bool)

    img_P = muat_citra_P_dari_git(scene_id).convert("RGB")
    arr_P = np.asarray(img_P).copy()

    img_N = muat_citra_N(scene_id).convert("RGB")
    arr_N = np.asarray(img_N).copy()

    # Outline sebelum warp (pada koordinat P)
    out_a_orig = buat_outline_2px(mask_a_orig)
    out_b_orig = buat_outline_2px(mask_b_orig)

    # 1. Overlay pada P
    arr_col1 = arr_P.copy()
    arr_col1[out_a_orig] = [255, 255, 0]  # Kuning
    arr_col1[out_b_orig] = [255, 0, 0]    # Merah
    img_col1 = Image.fromarray(arr_col1).resize((480, 345), Image.Resampling.LANCZOS)

    # 2. Overlay pada N tanpa warp
    arr_col2 = arr_N.copy()
    arr_col2[out_a_orig] = [255, 255, 0]  # Kuning
    arr_col2[out_b_orig] = [255, 0, 0]    # Merah
    img_col2 = Image.fromarray(arr_col2).resize((480, 345), Image.Resampling.LANCZOS)

    # 3. Overlay pada N sesudah warp
    sx, tx = aff_params["sx"], aff_params["tx"]
    sy, ty = aff_params["sy"], aff_params["ty"]
    mask_a_warp, _ = warp_affine_nearest(mask_a_orig.astype(np.uint8), sx, tx, sy, ty, cval=0)
    mask_b_warp, _ = warp_affine_nearest(mask_b_orig.astype(np.uint8), sx, tx, sy, ty, cval=0)

    out_a_warp = buat_outline_2px(mask_a_warp == 1)
    out_b_warp = buat_outline_2px(mask_b_warp == 1)

    arr_col3 = arr_N.copy()
    arr_col3[out_a_warp] = [255, 255, 0]  # Kuning
    arr_col3[out_b_warp] = [255, 0, 0]    # Merah
    img_col3 = Image.fromarray(arr_col3).resize((480, 345), Image.Resampling.LANCZOS)

    # Gabungkan 3 kolom ke dalam satu kanvas lebar 1440 x 380 (dengan header 35 px)
    header_h = 35
    total_w = 480 * 3
    total_h = 345 + header_h

    canvas = Image.new("RGB", (total_w, total_h), (30, 30, 30))
    draw = ImageDraw.Draw(canvas)

    titles = [
        "Kolom 1: P (Anotasi Asli P) - A=Kuning, B=Merah",
        "Kolom 2: N (Render Baru) + Anotasi Tanpa Warp",
        "Kolom 3: N (Render Baru) + Anotasi Sesudah Warp Affine",
    ]

    for idx, (img_c, tit) in enumerate(zip([img_col1, img_col2, img_col3], titles)):
        x_offset = idx * 480
        draw.text((x_offset + 10, 8), tit, fill=(255, 255, 255))
        canvas.paste(img_c, (x_offset, header_h))

    canvas.save(str(out_path))
    return out_path, os.path.getsize(out_path)


def buat_gambar_patch_cek_2x3(scene_id, out_dir=REGISTRASI_CEK_DIR):
    """Membuat visual pemeriksaan per adegan berisi 6 patch Kalteng dalam grid 2x3.

    Batas kelas:
    - Kelas 1 (pasti): Hijau (0, 255, 0)
    - Ragu sejati: Oranye (255, 165, 0)
    - Luar bingkai: Biru (0, 100, 255)
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"patch_cek_{scene_id}.png"

    header_h = 30
    grid_w = 256 * 3
    grid_h = 256 * 2 + header_h

    canvas = Image.new("RGB", (grid_w, grid_h), (25, 25, 25))
    draw = ImageDraw.Draw(canvas)

    draw.text(
        (10, 6),
        f"Patch Kalteng {scene_id} [Grid 2x3] | Hijau=Pasti(1), Oranye=Ragu Sejati, Biru=Luar Bingkai",
        fill=(255, 255, 255),
    )

    for p_idx in range(6):
        r_grid = p_idx // 3
        c_grid = p_idx % 3
        x_pos = c_grid * 256
        y_pos = header_h + r_grid * 256

        # Muat visual komposit D dari dataset v3
        v3_path = DATASET_V3_DIR / f"patch_{scene_id}_kalteng_p{p_idx:02d}.npz"
        lbl_path = DATASET_LABEL_V1_DIR / f"patch_{scene_id}_kalteng_p{p_idx:02d}.npz"

        feat = np.load(v3_path)["features"]
        max_ref = 0.75
        r_c = np.clip(feat[2] / max_ref, 0.0, 1.0) ** (1.0 / 1.2) * 255.0
        g_c = np.clip(feat[1] / max_ref, 0.0, 1.0) ** (1.0 / 1.2) * 255.0
        b_c = np.clip(feat[0] / max_ref, 0.0, 1.0) ** (1.0 / 1.2) * 255.0
        arr_patch = np.stack([r_c, g_c, b_c], axis=-1).astype(np.uint8)

        lbl_data = np.load(lbl_path)
        label = lbl_data["label"]
        luar_bingkai = lbl_data["luar_bingkai"]

        mask_pasti = label == 1
        mask_luar = luar_bingkai == 1
        mask_ragu_sejati = (label == 255) & (~mask_luar)

        out_pasti = buat_outline_2px(mask_pasti)
        out_ragu_sejati = buat_outline_2px(mask_ragu_sejati)
        out_luar = buat_outline_2px(mask_luar)

        arr_patch[out_pasti] = [0, 255, 0]        # Hijau
        arr_patch[out_ragu_sejati] = [255, 165, 0] # Oranye
        arr_patch[out_luar] = [0, 100, 255]       # Biru

        img_p = Image.fromarray(arr_patch)
        draw_p = ImageDraw.Draw(img_p)
        draw_p.text((6, 6), f"p{p_idx:02d}", fill=(255, 255, 255))

        canvas.paste(img_p, (x_pos, y_pos))

    canvas.save(str(out_path))
    return out_path, os.path.getsize(out_path)


def jalankan_seluruh_alur():
    """Menjalankan seluruh alur verifikasi, registrasi, pemindahan label, dan visualisasi."""
    print("=" * 70)
    print("ALUR REGISTRASI CITRA DAN PEMINDAHAN LABEL KONSENSUS KE PATCH")
    print("=" * 70)

    # 1. Uji Sintetis 4c
    print("\n[LANGKAH 4c] Menjalankan Uji Sintetis Affine...")
    res_syn = uji_sintetis_4c()
    print(f"  -> Uji Sintetis Status: {res_syn['status']}")
    print(f"  -> Max Point Error    : {res_syn['max_point_error']:.4f} px (< 0.3 px)")

    # 2. Langkah 4a (N vs D)
    print("\n[LANGKAH 4a] Evaluasi Keselarasan N (Render Baru) vs D (Patch v3)...")
    res_4a = {}
    syarat_4a_lolos = True
    for sc in TARGET_ADEGAN:
        r4a = evaluasi_4a_N_vs_D(sc)
        res_4a[sc] = r4a
        print(f"  Adegan: {sc}")
        print(f"    Korelasi (0,0): {r4a['corr_00']:.6f}")
        print(f"    Diff Red   : max={r4a['diff_r_max']:.1f}, mean={r4a['diff_r_mean']:.4f}")
        print(f"    Diff Green : max={r4a['diff_g_max']:.1f}, mean={r4a['diff_g_mean']:.4f}")
        print(f"    Diff Blue  : max={r4a['diff_b_max']:.1f}, mean={r4a['diff_b_mean']:.4f}")
        if r4a["corr_00"] < 0.99:
            syarat_4a_lolos = False

    # 3. Langkah 4b (P vs N)
    print("\n[LANGKAH 4b] Estimasi Transformasi P (Anotasi 5064f3c) ke N (Render Baru)...")
    res_4b = {}
    syarat_4b_lolos = True
    for sc in TARGET_ADEGAN:
        img_P = muat_citra_P_dari_git(sc)
        arr_P = np.asarray(img_P.convert("L"), dtype=np.float64)
        img_N = muat_citra_N(sc)
        arr_N = np.asarray(img_N.convert("L"), dtype=np.float64)

        r4b = estimasi_transformasi_P_ke_N(arr_N, arr_P, hw=30, search_r=20)
        res_4b[sc] = r4b

        tr = r4b["translasi"]
        af = r4b["affine"]
        print(f"  Adegan: {sc}")
        print(f"    (i) Translasi: tx={tr['tx']:.3f}, ty={tr['ty']:.3f}, res_mean={tr['res_mean']:.3f} px, res_max={tr['res_max']:.3f} px")
        print(f"    (ii) Affine  : sx={af['sx']:.6f}, tx={af['tx']:.3f}, sy={af['sy']:.6f}, ty={af['ty']:.3f}")
        print(f"         Residual: mean={af['res_mean']:.3f} px, max={af['res_max']:.3f} px")
        print(f"         Korelasi Global: sebelum={r4b['corr_sebelum']:.4f} -> sesudah={r4b['corr_sesudah']:.4f}")

        if r4b["corr_sesudah"] < 0.95:
            syarat_4b_lolos = False

    # 4. Langkah 5 (Pemindahan Label)
    print("\n[LANGKAH 5] Keputusan Pemindahan Label:")
    print(f"  Syarat 4a (N vs D >= 0.99)        : {'TERPENUHI' if syarat_4a_lolos else 'GAGAL'}")
    print(f"  Syarat 4b (Korelasi Affine >= 0.95): {'TERPENUHI' if syarat_4b_lolos else 'GAGAL'}")

    semua_manifest = []
    hasil_langkah_5 = {}
    ringkasan_adegan = {}

    if syarat_4a_lolos and syarat_4b_lolos:
        print("\n  -> Menjalankan Pemindahan Label ke Patch...")
        for sc in TARGET_ADEGAN:
            aff = res_4b[sc]["affine"]
            (
                lbl_w,
                ma_w,
                mb_w,
                lb_w,
                png_path,
                st_sblm,
                st_ssdh,
            ) = warp_mask_dan_bentuk_konsensus(sc, aff)
            manifest_sc = potong_ke_patch_dataset(sc, lbl_w, ma_w, mb_w, lb_w)
            semua_manifest.extend(manifest_sc)

            ringkasan_adegan[sc] = {
                "stats_sebelum": st_sblm,
                "stats_sesudah": st_ssdh,
            }

            hasil_langkah_5[sc] = {
                "png_path": str(png_path),
                "stats_sebelum": st_sblm,
                "stats_sesudah": st_ssdh,
            }
            print(f"  Adegan {sc}:")
            print(f"    PNG tersimpan: {png_path}")
            print(f"    Pasti       : sebelum={st_sblm['fraksi_pasti']*100:.2f}% -> sesudah={st_ssdh['fraksi_pasti']*100:.2f}%")
            print(f"    Bukan       : sebelum={st_sblm['fraksi_bukan']*100:.2f}% -> sesudah={st_ssdh['fraksi_bukan']*100:.2f}%")
            print(f"    Ragu Sejati : sebelum={st_sblm['fraksi_ragu_sejati']*100:.2f}% -> sesudah={st_ssdh['fraksi_ragu_sejati']*100:.2f}%")
            print(f"    Luar Bingkai: sebelum={st_sblm['fraksi_luar_bingkai']*100:.2f}% -> sesudah={st_ssdh['fraksi_luar_bingkai']*100:.2f}%")

        # Simpan manifest.json (dengan struktur patch dan ringkasan adegan)
        manifest_payload = {
            "versi": "dataset_p3a_label_v1",
            "keterangan": "Label konsensus terregistrasi ke kisi patch dataset v3",
            "ringkasan_adegan": ringkasan_adegan,
            "patches": semua_manifest,
        }
        manifest_file = DATASET_LABEL_V1_DIR / "manifest.json"
        with open(manifest_file, "w", encoding="utf-8") as f:
            json.dump(manifest_payload, f, indent=2)
        print(f"\n  -> Manifest berhasil ditulis: {manifest_file} ({len(semua_manifest)} patch)")

        # 5. Visualisasi Pemeriksaan
        print("\n[LANGKAH 6] Membuat Visual Pemeriksaan di registrasi_cek/...")
        visual_files = []
        for sc in TARGET_ADEGAN:
            aff = res_4b[sc]["affine"]
            p_reg, s_reg = buat_gambar_registrasi_3_kolom(sc, aff)
            p_pat, s_pat = buat_gambar_patch_cek_2x3(sc)
            visual_files.append((str(p_reg), s_reg))
            visual_files.append((str(p_pat), s_pat))
            print(f"  -> {p_reg} ({s_reg:,} bytes)")
            print(f"  -> {p_pat} ({s_pat:,} bytes)")
    else:
        print("\n  -> TIDAK DIKERJAKAN karena syarat tidak terpenuhi.")

    return {
        "res_4a": res_4a,
        "res_4b": res_4b,
        "res_syn": res_syn,
        "hasil_langkah_5": hasil_langkah_5,
        "semua_manifest": semua_manifest,
    }


if __name__ == "__main__":
    jalankan_seluruh_alur()
