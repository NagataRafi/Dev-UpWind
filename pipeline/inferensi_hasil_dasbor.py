# -*- coding: utf-8 -*-
"""
Skrip inferensi model terlatih untuk dasbor web Upwind.
Menghasilkan probabilitas mosaik 460x640 untuk 18 run (A/B x fold x seed),
memverifikasi gerbang reproduksi terhadap metrik pilot, dan
menerbitkan artefak JSON SmokeFrame serta overlay PNG RGBA ke D:\\upwind_data\\dasbor_hasil\\.
"""

import os
import sys
from pathlib import Path

# Pastikan akar repositori ada dalam sys.path
AKAR_REPO = Path(__file__).resolve().parent.parent
if str(AKAR_REPO) not in sys.path:
    sys.path.insert(0, str(AKAR_REPO))

import json
import math
import hashlib
import struct
import zlib
from typing import Dict, Any, List, Tuple, Optional

import numpy as np
import torch

from pilot.model import get_unet_model
from pilot.dataset import HimawariPilotDataset, SCENES_PILOT, SLICES_KALTENG
from pilot.metrik import (
    rakit_mosaik_prediksi_460x640,
    rakit_mosaik_label_460x640,
    evaluasi_mosaik_dua_skenario,
    hitung_metrik_biner,
    H_GRID,
    W_GRID,
)

# Konfigurasi Jalur Baku
DIR_DATA = Path(os.environ.get("UPWIND_DATA_ROOT", r"D:\upwind_data"))
DIR_FISIK = DIR_DATA / "dataset_p3a_fisik_v3"
DIR_LABEL = DIR_DATA / "dataset_p3a_label_v1"
DIR_PILOT_CKPT = DIR_DATA / "pilot_hasil" / "checkpoints"
DIR_PILOT_MAN = DIR_DATA / "pilot_hasil" / "manifests"
DIR_FASE1B = DIR_DATA / "fase1b_hasil"
DIR_HISTOGRAM = DIR_DATA / "histogram_kelas"
DIR_OUTPUT_DEFAULT = DIR_DATA / "dasbor_hasil"

# Pemetaan Lipatan ke Adegan (Leave-One-Event-Out)
FOLD_SCENE_MAP = {
    0: "asap_2019-09-05",
    1: "asap_2019-09-14",
    2: "terkini_2026-10-23",
}

# Timestamp kanonik per adegan
SCENE_TIMESTAMPS = {
    "asap_2019-09-05": "2019-09-05T03:00:00Z",
    "asap_2019-09-14": "2019-09-14T03:00:00Z",
    "terkini_2026-10-23": "2026-10-23T03:00:00Z",
}

# Batas Geografis Kalimantan Tengah
BBOX_KALTENG = [109.8, -4.8, 116.2, -0.2]  # [min_lon, min_lat, max_lon, max_lat]
PIXEL_SIZE_DEG = 0.01


def hitung_sha256(path: Path) -> str:
    """Menghitung hash SHA256 sebuah berkas."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def hitung_luas_km2_mosaik(mask_biner: np.ndarray) -> float:
    """
    Menghitung luas area km2 dari mask biner 460x640 dengan koreksi cos(lintang).
    Setiap piksel berukuran 0,01 x 0,01 derajat.
    Lintang baris r dihitung dari batas utara -0.20 derajat ke selatan -4.80 derajat.
    Pusat baris r: lat(r) = -0.205 - r * 0.01 derajat.
    """
    R_EARTH_KM = 6371.0
    DEG_TO_RAD = math.pi / 180.0
    km_per_deg_lat = R_EARTH_KM * DEG_TO_RAD  # ~111.195 km
    
    H, W = mask_biner.shape
    r_indices = np.arange(H)
    lat_deg = -0.205 - r_indices * PIXEL_SIZE_DEG
    cos_lat = np.cos(lat_deg * DEG_TO_RAD)
    
    # Luas per baris dalam km2 untuk piksel berukuran 0.01 deg
    pixel_area_row_km2 = (PIXEL_SIZE_DEG * km_per_deg_lat) * (PIXEL_SIZE_DEG * km_per_deg_lat * cos_lat)
    
    # Jumlah piksel positif per baris
    pos_per_row = np.sum(mask_biner > 0, axis=1)
    total_area_km2 = float(np.sum(pos_per_row * pixel_area_row_km2))
    return round(total_area_km2, 2)


def simpan_png_rgba(width: int, height: int, rgba_array: np.ndarray, out_path: Path):
    """
    Menyimpan array uint8 (H, W, 4) sebagai berkas PNG RGBA murni menggunakan zlib & struct.
    """
    out_path.parent.mkdir(parents=True, exist_ok=True)
    raw_bytes = bytearray()
    for y in range(height):
        raw_bytes.append(0)  # filter type 0 (None)
        raw_bytes.extend(rgba_array[y].tobytes())

    def chunk(tag, data):
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    png_header = b"\x89PNG\r\n\x1a\n"
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    idat = zlib.compress(bytes(raw_bytes), 9)

    with open(out_path, "wb") as f:
        f.write(png_header + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b""))


def buat_overlay_pred_biner(pred_biner: np.ndarray) -> np.ndarray:
    """
    Membuat array RGBA 460x640 untuk prediksi biner:
    - Asap (1): Oranye kemerahan semi-transparan (R=239, G=68, B=68, A=190)
    - Bukan asap (0): Transparan (0, 0, 0, 0)
    """
    H, W = pred_biner.shape
    rgba = np.zeros((H, W, 4), dtype=np.uint8)
    mask = pred_biner > 0
    rgba[mask, 0] = 239
    rgba[mask, 1] = 68
    rgba[mask, 2] = 68
    rgba[mask, 3] = 190
    return rgba


def buat_overlay_probabilitas(prob_mosaic: np.ndarray) -> np.ndarray:
    """
    Membuat array RGBA 460x640 untuk probabilitas kontinu:
    - Prob < 0.05: Transparan (0, 0, 0, 0)
    - Gradien Kuning -> Oranye -> Merah pekat
    """
    H, W = prob_mosaic.shape
    rgba = np.zeros((H, W, 4), dtype=np.uint8)
    mask = prob_mosaic >= 0.05
    p = prob_mosaic[mask]
    
    # R: 255
    rgba[mask, 0] = 255
    # G: 220 -> 40
    rgba[mask, 1] = np.clip(220 * (1.0 - p * 0.8), 0, 255).astype(np.uint8)
    # B: 40 -> 0
    rgba[mask, 2] = np.clip(40 * (1.0 - p), 0, 255).astype(np.uint8)
    # Alpha: 120 -> 210
    rgba[mask, 3] = np.clip(120 + p * 90, 0, 210).astype(np.uint8)
    return rgba


def buat_overlay_label_konsensus(lbl_mosaic: np.ndarray) -> np.ndarray:
    """
    Membuat array RGBA 460x640 untuk label konsensus (pasti / kelas 1):
    - Kelas 1 (Pasti): Biru toska kehijauan (R=16, G=185, B=129, A=180)
    - Lainnya: Transparan
    """
    H, W = lbl_mosaic.shape
    rgba = np.zeros((H, W, 4), dtype=np.uint8)
    mask = lbl_mosaic == 1
    rgba[mask, 0] = 16
    rgba[mask, 1] = 185
    rgba[mask, 2] = 129
    rgba[mask, 3] = 180
    return rgba


def buat_overlay_selisih(pred_biner: np.ndarray, lbl_mosaic: np.ndarray, lb_mosaic: np.ndarray) -> np.ndarray:
    """
    Membuat array RGBA 460x640 matriks kesalahan yang aksesibel (ramah buta warna):
    - True Positive (TP, Sepakat Asap): Hijau (#2ca02c, R=44, G=160, B=44, A=230)
    - False Positive (FP, Model Tebak Asap tapi Label Bukan): Oranye (#ff7f0e, R=255, G=127, B=14, A=230)
    - False Negative (FN, Label Asap tapi Model Luput): Biru (#1f77b4, R=31, G=119, B=180, A=230)
    - True Negative / Luar Bingkai: Transparan (0, 0, 0, 0)
    """
    H, W = pred_biner.shape
    rgba = np.zeros((H, W, 4), dtype=np.uint8)
    
    valid = lb_mosaic == 0
    p = (pred_biner > 0) & valid
    t = (lbl_mosaic == 1) & valid
    
    tp = p & t
    fp = p & (~t)
    fn = (~p) & t
    
    # TP: Hijau (#2ca02c)
    rgba[tp, 0] = 44
    rgba[tp, 1] = 160
    rgba[tp, 2] = 44
    rgba[tp, 3] = 230
    
    # FP: Oranye (#ff7f0e)
    rgba[fp, 0] = 255
    rgba[fp, 1] = 127
    rgba[fp, 2] = 14
    rgba[fp, 3] = 230
    
    # FN: Biru (#1f77b4)
    rgba[fn, 0] = 31
    rgba[fn, 1] = 119
    rgba[fn, 2] = 180
    rgba[fn, 3] = 230
    
    return rgba


def muat_baseline_eksternal(scene_id: str, dir_hist: Path = DIR_HISTOGRAM) -> Dict[str, Any]:
    """Memuat baseline Otsu B01/B03 dan prediktor konstan dari berkas histogram_kelas."""
    p = dir_hist / f"metrik_histogram_{scene_id}.json"
    if not p.exists():
        return {}
    with open(p, "r", encoding="utf-8") as f:
        d = json.load(f)
    
    b01_otsu = d.get("kanal", {}).get("B01", {}).get("baseline_otsu", {})
    b03_otsu = d.get("kanal", {}).get("B03", {}).get("baseline_otsu", {})
    
    total_valid = d.get("piksel_sah", 286720)
    kelas_1 = d.get("jumlah_piksel_kelas", {}).get("kelas_1", 0)
    
    iou_semua_1_i = float(kelas_1 / total_valid) if total_valid > 0 else 0.0
    iou_semua_1_ii = float(kelas_1 / (total_valid - d.get("jumlah_piksel_kelas", {}).get("hanya_A", 0) - d.get("jumlah_piksel_kelas", {}).get("hanya_B", 0))) if total_valid > 0 else 0.0
    
    return {
        "sumber_berkas": str(p),
        "otsu_b01": {
            "iou_i": b01_otsu.get("iou_skenario_i_ragu_bukan"),
            "iou_ii": b01_otsu.get("iou_skenario_ii_ragu_diabaikan"),
            "ambang": b01_otsu.get("ambang_otsu"),
        },
        "otsu_b03": {
            "iou_i": b03_otsu.get("iou_skenario_i_ragu_bukan"),
            "iou_ii": b03_otsu.get("iou_skenario_ii_ragu_diabaikan"),
            "ambang": b03_otsu.get("ambang_otsu"),
        },
        "konstan_semua_1": {
            "iou_i": round(iou_semua_1_i, 4),
            "iou_ii": round(iou_semua_1_ii, 4),
        },
        "konstan_semua_0": {
            "iou_i": 0.0,
            "iou_ii": 0.0,
        }
    }


def jalankan_evaluasi_dan_gerbang(
    dir_fisik: Path = DIR_FISIK,
    dir_label: Path = DIR_LABEL,
    dir_ckpt: Path = DIR_PILOT_CKPT,
    dir_man: Path = DIR_PILOT_MAN,
    toleransi: float = 1e-3,
) -> Tuple[bool, List[Dict[str, Any]], str]:
    """
    Mengevaluasi 18 kombinasi run dan memverifikasi terhadap gerbang reproduksi.
    """
    hasil_runs = []
    semua_lulus = True
    laporan_baris = []

    for sc in ["a", "b_finetune"]:
        sc_label = "A" if sc == "a" else "B"
        for fd in range(3):
            scene_id = FOLD_SCENE_MAP[fd]
            patches_scene = [
                {"patch_id": f"patch_{scene_id}_kalteng_p{idx:02d}", "scene_id": scene_id, "patch_idx": idx}
                for idx in range(6)
            ]
            
            ds = HimawariPilotDataset(
                patches_scene,
                label_dir=dir_label,
                fisik_dir=dir_fisik,
                scenario="ragu_bukan",
                augment=False
            )
            
            for sd in range(3):
                run_id = f"skenario_{sc}_fold{fd}_seed{sd}"
                ckpt_path = dir_ckpt / f"{run_id}_final.pt"
                man_path = dir_man / f"manifest_{run_id}.json"
                
                if not ckpt_path.exists():
                    raise FileNotFoundError(f"Checkpoint tidak ditemukan: {ckpt_path}")
                if not man_path.exists():
                    raise FileNotFoundError(f"Manifest pilot tidak ditemukan: {man_path}")
                
                # Baca manifest pilot
                with open(man_path, "r", encoding="utf-8") as f:
                    man_data = json.load(f)
                pilot_iou_i = float(man_data["metrics"]["skenario_i_ragu_bukan"]["iou"])
                
                # SHA256 Checkpoint
                sha256_ckpt = hitung_sha256(ckpt_path)
                
                # Muat model
                model = get_unet_model(encoder_name="resnet18", encoder_weights=None, in_channels=3, classes=1)
                ckpt = torch.load(ckpt_path, map_location="cpu")
                state_dict = ckpt["model_state_dict"] if "model_state_dict" in ckpt else ckpt
                model.load_state_dict(state_dict)
                model.eval()
                
                # Inferensi 6 patch
                patch_probs = []
                patch_labels = []
                patch_lbs = []
                with torch.no_grad():
                    for i in range(len(patches_scene)):
                        p_id = patches_scene[i]["patch_id"]
                        sample = ds[i]
                        img = sample["image"].unsqueeze(0)
                        logits = model(img)
                        probs = torch.sigmoid(logits).squeeze().cpu().numpy()
                        patch_probs.append(probs)
                        
                        npz_lbl = np.load(dir_label / f"{p_id}.npz")
                        patch_labels.append(npz_lbl["label"])
                        patch_lbs.append(npz_lbl["luar_bingkai"])
                
                # Rakit mosaik 460x640
                mosaik_prob = rakit_mosaik_prediksi_460x640(patch_probs)
                lbl_mosaik, lb_mosaik = rakit_mosaik_label_460x640(patch_labels, patch_lbs)
                
                # Evaluasi metrik dua skenario
                eval_res = evaluasi_mosaik_dua_skenario(mosaik_prob, lbl_mosaik, lb_mosaik, threshold=0.5)
                calc_iou_i = float(eval_res["skenario_i_ragu_bukan"]["iou"])
                calc_iou_ii = float(eval_res["skenario_ii_ragu_diabaikan"]["iou"])
                presisi_i = float(eval_res["skenario_i_ragu_bukan"]["presisi"])
                recall_i = float(eval_res["skenario_i_ragu_bukan"]["recall"])
                f1_i = float(eval_res["skenario_i_ragu_bukan"]["dice"])
                tp_i = int(eval_res["skenario_i_ragu_bukan"]["tp"])
                fp_i = int(eval_res["skenario_i_ragu_bukan"]["fp"])
                fn_i = int(eval_res["skenario_i_ragu_bukan"]["fn"])
                tn_i = int(eval_res["skenario_i_ragu_bukan"]["tn"])
                
                # Hitung selisih terhadap IoU(i) pilot
                delta_iou_i = abs(calc_iou_i - pilot_iou_i)
                lulus = delta_iou_i <= toleransi
                if not lulus:
                    semua_lulus = False
                
                # Hitung luas km2 prediksi
                pred_biner = (mosaik_prob >= 0.5).astype(np.uint8)
                area_km2 = hitung_luas_km2_mosaik(pred_biner)
                
                item_info = {
                    "run_id": run_id,
                    "scenario": sc_label,
                    "fold": fd,
                    "seed": sd,
                    "scene_id": scene_id,
                    "timestamp_utc": SCENE_TIMESTAMPS[scene_id],
                    "checkpoint_path": str(ckpt_path),
                    "checkpoint_sha256": sha256_ckpt,
                    "calc_iou_i": calc_iou_i,
                    "pilot_iou_i": pilot_iou_i,
                    "delta_iou_i": delta_iou_i,
                    "calc_iou_ii": calc_iou_ii,
                    "presisi_i": presisi_i,
                    "recall_i": recall_i,
                    "f1_i": f1_i,
                    "tp_i": tp_i,
                    "fp_i": fp_i,
                    "fn_i": fn_i,
                    "tn_i": tn_i,
                    "area_km2": area_km2,
                    "lulus_gerbang": lulus,
                    "mosaik_prob": mosaik_prob,
                    "pred_biner": pred_biner,
                    "lbl_mosaik": lbl_mosaik,
                    "lb_mosaik": lb_mosaik,
                }
                hasil_runs.append(item_info)
                
                status_str = "LULUS" if lulus else "GAGAL"
                laporan_baris.append(
                    f"| {sc_label} | Fold {fd} | Seed {sd} | {scene_id} | {pilot_iou_i:.6f} | {calc_iou_i:.6f} | {delta_iou_i:.2e} | {calc_iou_ii:.6f} | {status_str} |"
                )

    header = (
        "| Skenario | Lipatan | Seed | Kejadian Uji | IoU(i) Pilot | IoU(i) Calc | |ΔIoU(i)| | IoU(ii) Calc | Status Gerbang (<=1e-3) |\n"
        "|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|\n"
    )
    tabel_laporan = header + "\n".join(laporan_baris)
    return semua_lulus, hasil_runs, tabel_laporan


def terbitkan_artefak_dasbor(
    hasil_runs: List[Dict[str, Any]],
    out_dir: Path = DIR_OUTPUT_DEFAULT,
    dir_hist: Path = DIR_HISTOGRAM,
) -> Path:
    """
    Menerbitkan berkas JSON SmokeFrame, overlay PNG, dan index.json ke direktori target.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    overlays_dir = out_dir / "overlays"
    overlays_dir.mkdir(parents=True, exist_ok=True)
    
    daftar_indeks = []
    
    for r in hasil_runs:
        run_id = r["run_id"]
        scene_id = r["scene_id"]
        sc = r["scenario"]
        fd = r["fold"]
        sd = r["seed"]
        
        run_overlay_dir = overlays_dir / run_id
        run_overlay_dir.mkdir(parents=True, exist_ok=True)
        
        # 1. Buat dan Simpan 4 Overlay PNG (640x460 RGBA)
        path_png_biner = run_overlay_dir / "pred_biner.png"
        path_png_prob = run_overlay_dir / "probabilitas.png"
        path_png_lbl = run_overlay_dir / "label_konsensus.png"
        path_png_selisih = run_overlay_dir / "selisih.png"
        
        rgba_biner = buat_overlay_pred_biner(r["pred_biner"])
        rgba_prob = buat_overlay_probabilitas(r["mosaik_prob"])
        rgba_lbl = buat_overlay_label_konsensus(r["lbl_mosaik"])
        rgba_selisih = buat_overlay_selisih(r["pred_biner"], r["lbl_mosaik"], r["lb_mosaik"])
        
        simpan_png_rgba(W_GRID, H_GRID, rgba_biner, path_png_biner)
        simpan_png_rgba(W_GRID, H_GRID, rgba_prob, path_png_prob)
        simpan_png_rgba(W_GRID, H_GRID, rgba_lbl, path_png_lbl)
        simpan_png_rgba(W_GRID, H_GRID, rgba_selisih, path_png_selisih)
        
        # 2. Muat Baseline
        baseline_info = muat_baseline_eksternal(scene_id, dir_hist)
        f1_val = r.get("f1_i", 2 * r["presisi_i"] * r["recall_i"] / (r["presisi_i"] + r["recall_i"]) if (r["presisi_i"] + r["recall_i"]) > 0 else 0.0)
        tp_val = r.get("tp_i", 0)
        fp_val = r.get("fp_i", 0)
        fn_val = r.get("fn_i", 0)
        tn_val = r.get("tn_i", 0)
        
        # 3. Bentuk Objek JSON SmokeFrame
        frame_json = {
            "timestamp_utc": r["timestamp_utc"],
            "processed_utc": "2026-11-24T11:00:00Z",
            "region_id": "kalteng",
            "bbox": BBOX_KALTENG,
            "mask_overlay": f"/hasil-model/overlays/{run_id}/pred_biner.png",
            "probability_overlay": f"/hasil-model/overlays/{run_id}/probabilitas.png",
            "uncertainty_overlay": f"/hasil-model/overlays/{run_id}/selisih.png",
            "consensus_overlay": f"/hasil-model/overlays/{run_id}/label_konsensus.png",
            "area_km2": r["area_km2"],
            "catatan_area": "Luas = jumlah piksel prediksi x luas piksel (koreksi cos lintang); perkiraan, bukan luas terverifikasi.",
            "motion": None,
            "source_frames": [r["timestamp_utc"]],
            "daylight": True,
            "cloud_cover_fraction": None,
            "model_version": f"unet_resnet18_skenario_{sc}_fold{fd}_seed{sd}_steps20",
            "code_version": "upwind-dasbor-model-v0.98",
            "is_mock": False,
            "evaluasi": {
                "skenario": sc,
                "fold": fd,
                "seed": sd,
                "adegan_evaluasi": scene_id,
                "protokol": "LOEO 20 langkah",
                "sumber_evaluasi": r.get("checkpoint_path", ""),
                "sumber_manifest_pilot": str(DIR_PILOT_MAN / f"manifest_skenario_{'a' if sc == 'A' else 'b_finetune'}_fold{fd}_seed{sd}.json"),
                "metrik": {
                    "iou_i": r["calc_iou_i"],
                    "iou_ii": r["calc_iou_ii"],
                    "presisi": r["presisi_i"],
                    "recall": r["recall_i"],
                    "f1": f1_val,
                    "tp": tp_val,
                    "fp": fp_val,
                    "fn": fn_val,
                    "tn": tn_val,
                },
                "baseline": {
                    "otsu_b01": baseline_info.get("otsu_b01"),
                    "otsu_b03": baseline_info.get("otsu_b03"),
                    "konstan_semua_asap": baseline_info.get("konstan_semua_1"),
                    "konstan_semua_bukan": baseline_info.get("konstan_semua_0"),
                },
                "iou_i": r["calc_iou_i"],
                "iou_ii": r["calc_iou_ii"],
                "presisi": r["presisi_i"],
                "recall": r["recall_i"],
                "f1": f1_val,
                "pembanding_otsu_b01": baseline_info.get("otsu_b01", {}),
                "pembanding_otsu_b03": baseline_info.get("otsu_b03", {}),
                "prediktor_konstan_semua_1": baseline_info.get("konstan_semua_1", {}),
                "prediktor_konstan_semua_0": baseline_info.get("konstan_semua_0", {}),
                "sumber_pembanding": baseline_info.get("sumber_berkas", "D:\\upwind_data\\histogram_kelas"),
            }
        }
        
        bundle_json = {
            "frame": frame_json,
            "hotspots": [],
            "wind": [],
            "ranked_sources": [],
        }
        
        json_path = out_dir / f"{run_id}.json"
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(bundle_json, f, indent=2, ensure_ascii=False)
            
        daftar_indeks.append({
            "run_id": run_id,
            "scenario": sc,
            "fold": fd,
            "seed": sd,
            "scene_id": scene_id,
            "timestamp_utc": r["timestamp_utc"],
            "area_km2": r["area_km2"],
            "iou_i": r["calc_iou_i"],
            "iou_ii": r["calc_iou_ii"],
            "checkpoint_sha256": r["checkpoint_sha256"],
            "bundle_file": f"{run_id}.json",
            "evaluasi": {
                "iou_i": r["calc_iou_i"],
                "iou_ii": r["calc_iou_ii"],
                "presisi": r["presisi_i"],
                "recall": r["recall_i"],
                "f1": f1_val,
            },
            "baseline": {
                "otsu_b01": baseline_info.get("otsu_b01"),
                "otsu_b03": baseline_info.get("otsu_b03"),
                "konstan_semua_asap": baseline_info.get("konstan_semua_1"),
                "konstan_semua_bukan": baseline_info.get("konstan_semua_0"),
            },
        })
        
    index_meta = {
        "lingkungan": {
            "torch_version": torch.__version__,
            "smp_version": "0.6.0",
        },
        "runs": daftar_indeks,
    }
    with open(out_dir / "index.json", "w", encoding="utf-8") as f:
        json.dump(index_meta, f, indent=2, ensure_ascii=False)
        
    return out_dir


def main():
    print("=== [LANGKAH 1] Memulai Inferensi dan Verifikasi Gerbang Reproduksi 18 Run ===")
    lulus, hasil_runs, tabel_laporan = jalankan_evaluasi_dan_gerbang()
    print(tabel_laporan)
    
    if not lulus:
        print("\n[PERINGATAN GERBANG] Terdapat run di luar toleransi 1e-3! Berhenti sesuai protokol.")
        sys.exit(1)
        
    print("\n[GERBANG LULUS] Seluruh 18 run lulus reproduksi persis (|selisih| <= 1e-3).")
    print("=== [LANGKAH 2] Menerbitkan Artefak JSON & Overlay PNG ke D:\\upwind_data\\dasbor_hasil\\ ===")
    out_dir = terbitkan_artefak_dasbor(hasil_runs)
    print(f"Sukses menerbitkan seluruh artefak ke {out_dir}")


if __name__ == "__main__":
    main()
