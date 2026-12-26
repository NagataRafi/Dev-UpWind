"""Modul Pembuat Galeri Anotasi dan Prediksi Model Upwind.

Menghasilkan artefak visual berdampingan (640x460) dan grid 18 patch (256x256)
dengan palet ramah buta warna berlabel teks eksplisit ke D:\\upwind_data\\dasbor_hasil\\galeri\\.
"""

import json
import os
import sys
from pathlib import Path
from typing import Dict, Any, List, Tuple

import numpy as np
from PIL import Image

# Pastikan akar repositori ada dalam sys.path
AKAR_REPO = Path(__file__).resolve().parent.parent
if str(AKAR_REPO) not in sys.path:
    sys.path.insert(0, str(AKAR_REPO))

from eval.metrik import hitung_metrik_biner
from eval.registrasi_label import SLICES_KALTENG
from pilot.dataset import render_himawari_rgb
from pipeline.config import get_data_dir

_DATA_DIR = get_data_dir()
DIR_OUTPUT_DEFAULT = Path(os.environ.get("UPWIND_HASIL_DIR") or (_DATA_DIR / "dasbor_hasil"))
DIR_GALERI = DIR_OUTPUT_DEFAULT / "galeri"
DIR_LABEL_V1 = _DATA_DIR / "dataset_p3a_label_v1"
DIR_FISIK_V3 = _DATA_DIR / "dataset_p3a_fisik_v3"

ADEGAN_INFO = [
    {
        "fold": 0,
        "scene_id": "asap_2019-09-05",
        "label": "05 Sep 2019 (Fold 0 - Asap Pekat)",
        "iou_ab": 0.3354,
    },
    {
        "fold": 1,
        "scene_id": "asap_2019-09-14",
        "label": "14 Sep 2019 (Fold 1 - Puncak Karhutla)",
        "iou_ab": 0.4685,
    },
    {
        "fold": 2,
        "scene_id": "terkini_2026-10-23",
        "label": "23 Okt 2026 (Fold 2 - Hujan/Bersih)",
        "iou_ab": 0.6557,
    },
]

# Palet warna ramah buta warna RGBA (0-255)
WARNA_TRANSPARAN = (0, 0, 0, 0)
WARNA_PASTI = (217, 72, 1, 230)       # Oranye-merah (#d94801)
WARNA_RAGU = (230, 180, 0, 220)       # Kuning (#e6b400)
WARNA_LUAR = (120, 120, 120, 200)     # Abu-abu (#787878)
WARNA_PRED = (214, 51, 132, 230)      # Magenta (#d63384)
WARNA_ANOTASI_A = (31, 119, 180, 220) # Biru (#1f77b4)
WARNA_ANOTASI_B = (32, 178, 170, 220) # Hijau-kebiruan / LightSeaGreen (#20b2aa)

# Selisih: TP (Hijau), FP (Oranye), FN (Biru)
WARNA_TP = (44, 160, 44, 230)
WARNA_FP = (255, 127, 14, 230)
WARNA_FN = (31, 119, 180, 230)


def simpan_gambar_rgba(array_rgba: np.ndarray, path: Path):
    """Menyimpan array uint8 RGBA (H, W, 4) sebagai berkas PNG."""
    path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.fromarray(array_rgba.astype(np.uint8), mode="RGBA")
    img.save(path, format="PNG", optimize=True)


def buat_overlay_konsensus(label_arr: np.ndarray, luar_bingkai_arr: np.ndarray) -> np.ndarray:
    """Membuat citra RGBA untuk konsensus (pasti, ragu, luar bingkai)."""
    h, w = label_arr.shape
    rgba = np.zeros((h, w, 4), dtype=np.uint8)
    
    # Bukan asap (0) tetap transparan
    # Luar bingkai (255 pada luar_bingkai_arr atau label==255 dengan luar)
    is_luar = (luar_bingkai_arr > 0)
    rgba[is_luar] = WARNA_LUAR
    
    # Ragu (label==255 tetapi bukan luar bingkai)
    is_ragu = (label_arr == 255) & (~is_luar)
    rgba[is_ragu] = WARNA_RAGU
    
    # Pasti (label==1)
    is_pasti = (label_arr == 1)
    rgba[is_pasti] = WARNA_PASTI
    
    return rgba


def buat_overlay_biner(mask_arr: np.ndarray, warna_rgba: Tuple[int, int, int, int]) -> np.ndarray:
    """Membuat citra RGBA biner (pos=warna, neg=transparan)."""
    h, w = mask_arr.shape
    rgba = np.zeros((h, w, 4), dtype=np.uint8)
    rgba[mask_arr == 1] = warna_rgba
    return rgba


def buat_overlay_selisih(pred_arr: np.ndarray, label_arr: np.ndarray) -> np.ndarray:
    """Membuat overlay selisih TP, FP, FN terhadap label pasti (1)."""
    h, w = pred_arr.shape
    rgba = np.zeros((h, w, 4), dtype=np.uint8)
    
    p = (pred_arr == 1)
    y = (label_arr == 1)
    
    tp = p & y
    fp = p & (~y)
    fn = (~p) & y
    
    rgba[tp] = WARNA_TP
    rgba[fp] = WARNA_FP
    rgba[fn] = WARNA_FN
    return rgba


def hasilkan_galeri_semua(out_base: Path = DIR_GALERI):
    """Menghasilkan galeri 3 adegan dan grid 18 patch."""
    out_base.mkdir(parents=True, exist_ok=True)
    dir_adegan = out_base / "adegan"
    dir_patch = out_base / "patch"
    dir_adegan.mkdir(parents=True, exist_ok=True)
    dir_patch.mkdir(parents=True, exist_ok=True)
    
    meta_galeri = {
        "keterangan_wajib": [
            "Anotasi manual dua anotator, bukan kebenaran mutlak; kesepakatan A-B ditampilkan",
            "Komposit B03/B02/B01 bukan warna alami",
            "Prediksi: uji di luar sampel (LOEO), model pilot satu bingkai 20 langkah",
            "Anotasi dirasterisasi dengan aturan R0 (tepi inklusif Pillow); aturan pusat piksel R1 menyusutkan luas asap pasti 1-9%."
        ],
        "legenda_warna": {
            "pasti": {"label": "Asap pasti", "warna": "#d94801 (Oranye-merah)"},
            "ragu": {"label": "Ragu", "warna": "#e6b400 (Kuning)"},
            "luar_bingkai": {"label": "Luar bingkai", "warna": "#787878 (Abu-abu)"},
            "prediksi": {"label": "Prediksi model", "warna": "#d63384 (Magenta)"},
            "anotasi_a": {"label": "Anotasi A", "warna": "#1f77b4 (Biru)"},
            "anotasi_b": {"label": "Anotasi B", "warna": "#20b2aa (Hijau-kebiruan)"},
            "tp": {"label": "Benar Positif (TP)", "warna": "#2ca02c (Hijau)"},
            "fp": {"label": "Salah Positif (FP)", "warna": "#ff7f0e (Oranye)"},
            "fn": {"label": "Salah Negatif (FN)", "warna": "#1f77b4 (Biru)"}
        },
        "adegan": [],
        "patches": []
    }
    
    # 1. Galeri per adegan
    for adg in ADEGAN_INFO:
        sc_id = adg["scene_id"]
        fold = adg["fold"]
        
        # Mosaik kanonikal 460x640
        mosaik_rgb = np.zeros((460, 640, 4), dtype=np.uint8)
        mosaik_a = np.zeros((460, 640), dtype=np.uint8)
        mosaik_b = np.zeros((460, 640), dtype=np.uint8)
        mosaik_label = np.zeros((460, 640), dtype=np.uint8)
        mosaik_luar = np.zeros((460, 640), dtype=np.uint8)
        
        # Patch data
        for idx, sl in enumerate(SLICES_KALTENG):
            r0, r1, c0, c1 = sl
            # Muat fisik untuk rgb
            npz_f = DIR_FISIK_V3 / f"patch_{sc_id}_kalteng_p{idx:02d}.npz"
            if npz_f.exists():
                f_data = np.load(npz_f)
                rgb_arr = render_himawari_rgb(f_data["features"])  # (3, 256, 256) 0..1
                # Ubah ke uint8 RGBA
                rgb_uint8 = (np.clip(rgb_arr, 0, 1) * 255).astype(np.uint8)
                rgba_patch = np.zeros((256, 256, 4), dtype=np.uint8)
                rgba_patch[..., 0] = rgb_uint8[0]
                rgba_patch[..., 1] = rgb_uint8[1]
                rgba_patch[..., 2] = rgb_uint8[2]
                rgba_patch[..., 3] = 255
                mosaik_rgb[r0:r1, c0:c1] = rgba_patch
                
            # Muat label v1
            npz_l = DIR_LABEL_V1 / f"patch_{sc_id}_kalteng_p{idx:02d}.npz"
            if npz_l.exists():
                l_data = np.load(npz_l)
                mosaik_a[r0:r1, c0:c1] = l_data["mask_a"]
                mosaik_b[r0:r1, c0:c1] = l_data["mask_b"]
                mosaik_label[r0:r1, c0:c1] = l_data["label"]
                mosaik_luar[r0:r1, c0:c1] = l_data["luar_bingkai"]
                
        # Simpan panel adegan: citra, anotasi_a, anotasi_b, konsensus
        adg_folder = dir_adegan / sc_id
        adg_folder.mkdir(parents=True, exist_ok=True)
        
        simpan_gambar_rgba(mosaik_rgb, adg_folder / "citra_rgb.png")
        simpan_gambar_rgba(buat_overlay_biner(mosaik_a, WARNA_ANOTASI_A), adg_folder / "anotasi_a.png")
        simpan_gambar_rgba(buat_overlay_biner(mosaik_b, WARNA_ANOTASI_B), adg_folder / "anotasi_b.png")
        simpan_gambar_rgba(buat_overlay_konsensus(mosaik_label, mosaik_luar), adg_folder / "konsensus.png")
        
        adg_item = {
            "scene_id": sc_id,
            "fold": fold,
            "label": adg["label"],
            "iou_ab": adg["iou_ab"],
            "panels": {
                "citra_rgb": f"galeri/adegan/{sc_id}/citra_rgb.png",
                "anotasi_a": f"galeri/adegan/{sc_id}/anotasi_a.png",
                "anotasi_b": f"galeri/adegan/{sc_id}/anotasi_b.png",
                "konsensus": f"galeri/adegan/{sc_id}/konsensus.png"
            }
        }
        meta_galeri["adegan"].append(adg_item)

    # 2. Grid 18 patch (Citra | Konsensus | Prediksi per run B seed 0)
    # Muat checkpoint Skenario B fold k seed 0 untuk prediksi patch dari file PNG overlay yang sudah terverifikasi
    preds_b_seed0 = {}
    for fold in range(3):
        p_overlay = DIR_OUTPUT_DEFAULT / "overlays" / f"skenario_b_finetune_fold{fold}_seed0" / "pred_biner.png"
        im = Image.open(p_overlay)
        arr = np.array(im)
        # piksel > 0 pada channel R/Alpha adalah kelas prediksi 1
        preds_b_seed0[fold] = (arr[..., 3] > 0).astype(np.uint8)
            
    for adg in ADEGAN_INFO:
        sc_id = adg["scene_id"]
        fold = adg["fold"]
        pred_full = preds_b_seed0[fold]
        
        for idx in range(6):
            patch_name = f"patch_{sc_id}_kalteng_p{idx:02d}"
            r0, r1, c0, c1 = SLICES_KALTENG[idx]
            
            # 1. Citra RGB patch
            npz_f = DIR_FISIK_V3 / f"{patch_name}.npz"
            f_data = np.load(npz_f)
            rgb_arr = render_himawari_rgb(f_data["features"])
            rgb_uint8 = (np.clip(rgb_arr, 0, 1) * 255).astype(np.uint8)
            rgba_patch = np.zeros((256, 256, 4), dtype=np.uint8)
            rgba_patch[..., 0] = rgb_uint8[0]
            rgba_patch[..., 1] = rgb_uint8[1]
            rgba_patch[..., 2] = rgb_uint8[2]
            rgba_patch[..., 3] = 255
            
            # 2. Konsensus patch
            npz_l = DIR_LABEL_V1 / f"{patch_name}.npz"
            l_data = np.load(npz_l)
            lbl = l_data["label"]
            luar = l_data["luar_bingkai"]
            konsensus_rgba = buat_overlay_konsensus(lbl, luar)
            
            # 3. Prediksi patch
            pred_patch = pred_full[r0:r1, c0:c1]
            pred_rgba = buat_overlay_biner(pred_patch, WARNA_PRED)
            
            # Hitung IoU patch
            valid_mask = (lbl != 255) | (luar == 0)
            pasti_label = (lbl == 1)
            pasti_pred = (pred_patch == 1)
            
            if pasti_label.sum() == 0 and pasti_pred.sum() == 0:
                iou_patch_str = "tidak terdefinisi"
                iou_patch_val = None
            elif pasti_label.sum() == 0:
                iou_patch_str = "0.0000"
                iou_patch_val = 0.0
            else:
                inter = np.logical_and(pasti_pred, pasti_label).sum()
                union = np.logical_or(pasti_pred, pasti_label).sum()
                iou_val = float(inter) / float(union) if union > 0 else 0.0
                iou_patch_val = round(iou_val, 4)
                iou_patch_str = f"{iou_val:.4f}"
                
            patch_folder = dir_patch / sc_id
            patch_folder.mkdir(parents=True, exist_ok=True)
            
            simpan_gambar_rgba(rgba_patch, patch_folder / f"p{idx:02d}_citra.png")
            simpan_gambar_rgba(konsensus_rgba, patch_folder / f"p{idx:02d}_konsensus.png")
            simpan_gambar_rgba(pred_rgba, patch_folder / f"p{idx:02d}_prediksi.png")
            
            meta_galeri["patches"].append({
                "patch_id": patch_name,
                "scene_id": sc_id,
                "fold": fold,
                "patch_idx": idx,
                "iou_patch_str": iou_patch_str,
                "iou_patch_val": iou_patch_val,
                "panels": {
                    "citra": f"galeri/patch/{sc_id}/p{idx:02d}_citra.png",
                    "konsensus": f"galeri/patch/{sc_id}/p{idx:02d}_konsensus.png",
                    "prediksi": f"galeri/patch/{sc_id}/p{idx:02d}_prediksi.png"
                }
            })
            
    # Tulis index_galeri.json
    with open(out_base / "index_galeri.json", "w", encoding="utf-8") as f:
        json.dump(meta_galeri, f, indent=2, ensure_ascii=False)
        
    print(f"Sukses menghasilkan galeri ke {out_base}")
    return out_base


if __name__ == "__main__":
    hasilkan_galeri_semua()
