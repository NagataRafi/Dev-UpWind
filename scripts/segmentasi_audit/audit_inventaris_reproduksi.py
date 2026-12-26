# -*- coding: utf-8 -*-
"""Audit S0 Part 1: Inventory (Q1-Q3), Reproduction (Q4), and Bootstrap CIs (Q5).

Read-only against all datasets and checkpoints. Writes CSV/JSON outputs to
D:/upwind_data/laporan_lokal/segmentasi/ (or $UPWIND_DATA_ROOT/...).
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import torch

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from eval.evaluasi_c2 import bangun_dan_muat_model_c2, konversi_logit_ke_varian_c2, muat_checkpoint_aman
from eval.histogram_kelas import hitung_ambang_otsu
from eval.kesepakatan_anotasi import evaluasi_paket_gelombang2, muat_daftar_pengecualian
from eval.metrik import hitung_metrik_biner
from pilot.dataset import SCENES_PILOT, render_himawari_rgb
from pilot.metrik import rakit_mosaik_prediksi_460x640
from pilot.model import get_unet_model
from scripts.segmentasi_audit.common import (
    DATA_ROOT,
    G1_CTRL_SCENES,
    G1_POS_SCENES,
    G2_ACTIVE_SCENES,
    G2_POS_SCENES,
    OUT_DIR,
    SLICES_KALTENG,
    load_kalteng_mosaic,
)


def _bin_stats(pred: np.ndarray, lbl: np.ndarray, lb: np.ndarray) -> Dict[str, Any]:
    """Compute Skenario (i) and (ii) metrics + neg FP using eval.metrik."""
    y_true = (lbl == 1).astype(np.uint8)
    valid_i = (lb == 0).astype(np.uint8)
    ragu_ii = (lbl == 255).astype(np.uint8)
    mi = hitung_metrik_biner(pred, y_true, threshold=0.5, ragu_mask=None, valid_mask=valid_i)
    mii = hitung_metrik_biner(pred, y_true, threshold=0.5, ragu_mask=ragu_ii, valid_mask=valid_i)
    return {
        "is_negatif": bool(mi["is_hari_tanpa_asap"]),
        "i": {
            "iou": mi["iou"],
            "dice": mi["f1"],
            "presisi": mi["presisi"],
            "recall": mi["recall"],
            "tp": mi["tp"],
            "fp": mi["fp"],
            "fn": mi["fn"],
            "tn": mi["tn"],
            "valid": mi["total_piksel_valid"],
            "fp_rate_pct": round(mi["laju_luas_positif_palsu"] * 100.0, 4),
        },
        "ii": {
            "iou": mii["iou"],
            "dice": mii["f1"],
            "presisi": mii["presisi"],
            "recall": mii["recall"],
            "tp": mii["tp"],
            "fp": mii["fp"],
            "fn": mii["fn"],
            "tn": mii["tn"],
            "valid": mii["total_piksel_valid"],
            "fp_rate_pct": round(mii["laju_luas_positif_palsu"] * 100.0, 4),
        },
    }


def _bootstrap_pixel_iou(
    pred: np.ndarray,
    y_true: np.ndarray,
    valid: np.ndarray,
    n_boot: int = 2000,
    seed: int = 42,
) -> Dict[str, Any]:
    """Parametric-free multinomial bootstrap over pixel confusion-matrix counts.

    Exact equivalent to resampling individual pixels i.i.d. with replacement,
    using O(n_boot) multinomial draws instead of allocating millions of indices.
    """
    p = (pred >= 0.5) & valid
    t = (y_true > 0) & valid
    tp = int(np.sum(p & t))
    fp = int(np.sum(p & (~t)))
    fn = int(np.sum((~p) & t))
    tn = int(np.sum((~p) & (~t)))
    n = tp + fp + fn + tn
    if tp + fn == 0 or n == 0:
        return {"iou": None, "ci_low": None, "ci_high": None, "n_pixels": n}

    rng = np.random.default_rng(seed)
    probs = np.array([tp, fp, fn, tn], dtype=np.float64) / n
    draws = rng.multinomial(n, probs, size=n_boot)
    union = draws[:, 0] + draws[:, 1] + draws[:, 2]
    ious = np.where(union > 0, draws[:, 0] / np.maximum(union, 1), np.nan)
    lo, hi = np.nanpercentile(ious, [2.5, 97.5])
    return {
        "iou": float(tp / (tp + fp + fn)),
        "ci_low": float(lo),
        "ci_high": float(hi),
        "width": float(hi - lo),
        "n_pixels": n,
        "n_boot": n_boot,
    }


def _bootstrap_block_iou(
    pred: np.ndarray,
    y_true: np.ndarray,
    valid: np.ndarray,
    block_size: int = 32,
    n_boot: int = 2000,
    seed: int = 42,
) -> Dict[str, Any]:
    """Secondary spatial block bootstrap (non-overlapping 32x32 px blocks)."""
    h, w = pred.shape
    p = (pred >= 0.5) & valid
    t = (y_true > 0) & valid
    tps, fps, fns = [], [], []
    for r0 in range(0, h, block_size):
        for c0 in range(0, w, block_size):
            sl = (slice(r0, min(r0 + block_size, h)), slice(c0, min(c0 + block_size, w)))
            if np.any(valid[sl]):
                tps.append(int(np.sum(p[sl] & t[sl])))
                fps.append(int(np.sum(p[sl] & (~t[sl]))))
                fns.append(int(np.sum((~p[sl]) & t[sl])))
    tps = np.asarray(tps, dtype=np.float64)
    fps = np.asarray(fps, dtype=np.float64)
    fns = np.asarray(fns, dtype=np.float64)
    n_blk = tps.size
    if np.sum(tps + fns) == 0 or n_blk == 0:
        return {"iou": None, "ci_low": None, "ci_high": None, "n_blocks": n_blk}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n_blk, size=(n_boot, n_blk))
    tp_b = tps[idx].sum(axis=1)
    fp_b = fps[idx].sum(axis=1)
    fn_b = fns[idx].sum(axis=1)
    union = tp_b + fp_b + fn_b
    ious = np.where(union > 0, tp_b / np.maximum(union, 1.0), np.nan)
    lo, hi = np.nanpercentile(ious, [2.5, 97.5])
    return {
        "iou": float(tps.sum() / (tps.sum() + fps.sum() + fns.sum())),
        "ci_low": float(lo),
        "ci_high": float(hi),
        "width": float(hi - lo),
        "n_blocks": int(n_blk),
        "block_size": block_size,
        "n_boot": n_boot,
    }


def _bootstrap_scene_iou(
    scene_ious: List[float],
    n_boot: int = 5000,
    seed: int = 42,
) -> Dict[str, Any]:
    """Cluster bootstrap over scenes (exact enumeration when n <= 5, else Monte Carlo)."""
    vals = np.asarray(scene_ious, dtype=np.float64)
    n = vals.size
    if n == 0:
        return {"mean_iou": None, "sd_scene": None, "ci_low": None, "ci_high": None, "n_scenes": 0}
    mean_v = float(np.mean(vals))
    sd_v = float(np.std(vals, ddof=1)) if n >= 2 else 0.0
    if n <= 5:
        import itertools
        all_means = [float(np.mean(c)) for c in itertools.product(vals, repeat=n)]
        exact_lo, exact_hi = float(np.percentile(all_means, 2.5)), float(np.percentile(all_means, 97.5))
        return {
            "mode": f"exact_all_{n**n}_resamples",
            "n_scenes": int(n),
            "scene_ious": [round(float(x), 6) for x in vals],
            "mean_iou": round(mean_v, 6),
            "sd_scene": round(sd_v, 6),
            "ci_low": round(exact_lo, 6),
            "ci_high": round(exact_hi, 6),
            "width": round(exact_hi - exact_lo, 6),
            "exact_resample_means_unique": sorted({round(x, 6) for x in all_means}),
        }
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(n_boot, n))
    means = vals[idx].mean(axis=1)
    lo, hi = np.percentile(means, [2.5, 97.5])
    return {
        "mode": f"mc_{n_boot}",
        "n_scenes": int(n),
        "scene_ious": [round(float(x), 6) for x in vals],
        "mean_iou": round(mean_v, 6),
        "sd_scene": round(sd_v, 6),
        "ci_low": round(float(lo), 6),
        "ci_high": round(float(hi), 6),
        "width": round(float(hi - lo), 6),
    }


def _bootstrap_pixel_pooled(
    preds: List[np.ndarray],
    ys: List[np.ndarray],
    valids: List[np.ndarray],
    n_boot: int = 2000,
    seed: int = 42,
) -> Dict[str, Any]:
    tp = fp = fn = tn = 0
    for pr, yt, vm in zip(preds, ys, valids):
        p = (pr >= 0.5) & vm
        t = (yt > 0) & vm
        tp += int(np.sum(p & t))
        fp += int(np.sum(p & (~t)))
        fn += int(np.sum((~p) & t))
        tn += int(np.sum((~p) & (~t)))
    n = tp + fp + fn + tn
    rng = np.random.default_rng(seed)
    probs = np.array([tp, fp, fn, tn], dtype=np.float64) / n
    draws = rng.multinomial(n, probs, size=n_boot)
    ious = draws[:, 0] / np.maximum(draws[:, 0] + draws[:, 1] + draws[:, 2], 1)
    lo, hi = np.percentile(ious, [2.5, 97.5])
    return {
        "pooled_iou": round(float(tp / (tp + fp + fn)), 6),
        "ci_low": round(float(lo), 6),
        "ci_high": round(float(hi), 6),
        "width": round(float(hi - lo), 6),
        "n_pixels": n,
    }


def run_c2_inference(model: torch.nn.Module, fisik_dir: Path, scene_id: str) -> Tuple[np.ndarray, np.ndarray, Dict[str, int]]:
    argmax_patches, prob_patches = [], []
    hist_total = {"0": 0, "1": 0, "2": 0, "3": 0}
    for p_idx in range(len(SLICES_KALTENG)):
        pid = f"patch_{scene_id}_kalteng_p{p_idx:02d}.npz"
        feat = np.load(fisik_dir / pid, allow_pickle=False)["features"]
        rgb = render_himawari_rgb(feat, max_ref=0.75, gamma=1.2)
        with torch.no_grad():
            logits = model(torch.from_numpy(rgb).unsqueeze(0)).squeeze(0).cpu().numpy()
        conv = konversi_logit_ke_varian_c2(logits)
        argmax_patches.append(conv["argmax_biner"])
        prob_patches.append(conv["prob_asap"])
        for k in hist_total:
            hist_total[k] += conv["hist_kelas"][k]
    return rakit_mosaik_prediksi_460x640(argmax_patches), rakit_mosaik_prediksi_460x640(prob_patches), hist_total


def run_pilot_ckpt_inference(ckpt_path: Path, fisik_dir: Path, scene_id: str) -> np.ndarray:
    model = get_unet_model(encoder_name="resnet18", in_channels=3, classes=1, encoder_weights=None)
    ckpt = torch.load(str(ckpt_path), map_location="cpu", weights_only=False)
    sd = ckpt.get("model_state_dict") or ckpt.get("state_dict") or ckpt
    model.load_state_dict(sd, strict=True)
    model.eval()
    patches = []
    for p_idx in range(len(SLICES_KALTENG)):
        pid = f"patch_{scene_id}_kalteng_p{p_idx:02d}.npz"
        feat = np.load(fisik_dir / pid, allow_pickle=False)["features"]
        rgb = render_himawari_rgb(feat, max_ref=0.75, gamma=1.2)
        with torch.no_grad():
            probs = torch.sigmoid(model(torch.from_numpy(rgb).unsqueeze(0))).squeeze().cpu().numpy()
        patches.append(probs.astype(np.float32))
    return rakit_mosaik_prediksi_460x640(patches)


def collect_inventory() -> Dict[str, Any]:
    inv: Dict[str, Any] = {"datasets": [], "checkpoints_local": []}
    for name in [
        "dataset_p3a",
        "dataset_p3a_old_selip",
        "dataset_p3a_fisik",
        "dataset_p3a_fisik_v2",
        "dataset_p3a_fisik_v3",
        "dataset_p3a_label_v1",
        "dataset_p3b_fisik_v1",
        "dataset_p3c_fisik_v1",
        "dataset_g2_v3",
        "dataset_upwind_kaggle",
    ]:
        p = DATA_ROOT / name
        if not p.exists():
            continue
        npzs = list(p.rglob("*.npz"))
        entry: Dict[str, Any] = {"name": name, "exists": True, "n_npz": len(npzs)}
        idx_p = p / "dataset_index.json"
        man_p = p / "manifest.json"
        if idx_p.is_file():
            data = json.loads(idx_p.read_text(encoding="utf-8"))
            scenes = sorted({x["scene_id"] for x in data})
            regs = sorted({x["region"] for x in data})
            entry["scenes"] = scenes
            entry["n_scenes"] = len(scenes)
            entry["regions"] = regs
            entry["n_channels"] = len(data[0].get("channels", [])) if data else None
        elif man_p.is_file():
            man = json.loads(man_p.read_text(encoding="utf-8"))
            entry["manifest_keys"] = sorted(man.keys())
            if "adegan_aktif" in man:
                entry["scenes"] = man["adegan_aktif"]
                entry["n_scenes"] = len(man["adegan_aktif"])
                entry["excluded"] = man.get("daftar_pengecualian", [])
            elif "ringkasan_adegan" in man:
                entry["scenes"] = sorted(man["ringkasan_adegan"].keys())
                entry["n_scenes"] = len(entry["scenes"])
            elif "patch_counts" in man:
                entry["patch_counts"] = man["patch_counts"]
        inv["datasets"].append(entry)

    # Check local checkpoints (no binary reading unless needed)
    for ck in [
        Path(r"D:\best_unet_smokeviz\best_unet_smokeviz"),
        DATA_ROOT / "SmokeViz_UNet_2020.pth",
    ]:
        inv["checkpoints_local"].append({"path": str(ck), "exists": ck.exists(), "is_dir": ck.is_dir()})
    pilot_ckpt_dir = DATA_ROOT / "pilot_hasil" / "checkpoints"
    if pilot_ckpt_dir.is_dir():
        pts = sorted(f.name for f in pilot_ckpt_dir.glob("*_final.pt"))
        inv["pilot_final_checkpoints"] = pts
        inv["n_pilot_final_checkpoints"] = len(pts)

    # Search if any Skenario A G2 Kaggle output JSON exists
    inv["g2_skenario_a_kaggle_ckpt_found"] = False
    return inv


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    pred_dir = OUT_DIR / "prediksi_cache"
    pred_dir.mkdir(parents=True, exist_ok=True)

    print("[1/5] Collecting inventory...")
    inv = collect_inventory()
    (OUT_DIR / "inventaris.json").write_text(json.dumps(inv, indent=2, ensure_ascii=False), encoding="utf-8")

    print("[2/5] Reproducing inter-annotator agreement (G2 v2 & v3, G1)...")
    excl_g2 = muat_daftar_pengecualian(REPO_ROOT / "eval" / "daftar_pengecualian_g2.json")
    iaa_g2_v3 = evaluasi_paket_gelombang2(DATA_ROOT / "anotasi_gelombang2_v3", kecualikan=excl_g2, perlakukan_ragu_sebagai_asap=False)
    iaa_g2_v2_ragu_asap = evaluasi_paket_gelombang2(DATA_ROOT / "anotasi_gelombang2_v2", kecualikan=None, perlakukan_ragu_sebagai_asap=True)
    iaa_g2_v2_ragu_255 = evaluasi_paket_gelombang2(DATA_ROOT / "anotasi_gelombang2_v2", kecualikan=None, perlakukan_ragu_sebagai_asap=False)

    # G1 inter-annotator agreement directly from dataset_p3a_label_v1 mask_a / mask_b (old grid)
    g1_fisik = DATA_ROOT / "dataset_p3a_fisik_v3"
    g1_label = DATA_ROOT / "dataset_p3a_label_v1"
    g2_fisik = DATA_ROOT / "dataset_g2_v3" / "fisik"
    g2_label = DATA_ROOT / "dataset_g2_v3" / "label"

    iaa_g1_registered = {}
    for sid in G1_POS_SCENES:
        m = load_kalteng_mosaic(g1_fisik, sid, g1_label)
        valid = m["luar_bingkai"] == 0
        ma = (m["mask_a"] > 0) & valid
        mb = (m["mask_b"] > 0) & valid
        inter = int(np.sum(ma & mb))
        union = int(np.sum(ma | mb))
        iaa_g1_registered[sid] = {
            "a_px": int(np.sum(ma)),
            "b_px": int(np.sum(mb)),
            "inter_px": inter,
            "union_px": union,
            "iou": round(inter / union, 6) if union else None,
            "dice": round(2 * inter / (int(np.sum(ma)) + int(np.sum(mb))), 6) if (ma.sum() + mb.sum()) else None,
        }

    # Also reproduce raw G1 GeoJSON agreement via eval.kesepakatan_anotasi helper
    from eval.kesepakatan import muat_mask_geojson
    from eval.validasi_anotasi import baca_pgw
    from eval.kesepakatan_anotasi import hitung_ringkasan_kesepakatan
    iaa_g1_raw = {}
    for sid in G1_POS_SCENES:
        base = REPO_ROOT / "docs" / "anotasi" / "kalteng" / sid
        pgw = baca_pgw(str(base / "rgb.pgw"))
        ma = muat_mask_geojson(str(base / "hasil_anotasi_kalteng.geojson"), pgw, 640, 460, abaikan_ragu=False)
        mb = muat_mask_geojson(str(base / "penganotasi_B" / "hasil_anotasi_kalteng_B.geojson"), pgw, 640, 460, abaikan_ragu=False)
        iaa_g1_raw[sid] = hitung_ringkasan_kesepakatan(ma, mb)

    print("[3/5] Loading C2 model and evaluating G2 v3 + G1 (+ G1 controls)...")
    ckpt_c2 = muat_checkpoint_aman(Path(r"D:\best_unet_smokeviz\best_unet_smokeviz"))
    model_c2, info_c2 = bangun_dan_muat_model_c2(ckpt_c2)

    repro_g2: Dict[str, Any] = {}
    repro_g1: Dict[str, Any] = {}
    g1_ctrl_fp: Dict[str, Any] = {}
    cached_preds: Dict[str, Dict[str, np.ndarray]] = {}

    for sid in G2_ACTIVE_SCENES:
        m = load_kalteng_mosaic(g2_fisik, sid, g2_label)
        b01 = m["features"][0]
        b03 = m["features"][2]
        thr_b01 = float(hitung_ambang_otsu(b01[np.isfinite(b01)]))
        thr_b03 = float(hitung_ambang_otsu(b03[np.isfinite(b03)]))
        p_b01 = (b01 >= thr_b01).astype(np.float32)
        p_b03 = (b03 >= thr_b03).astype(np.float32)
        p_c2_arg, p_c2_prob, hist_c2 = run_c2_inference(model_c2, g2_fisik, sid)

        np.savez_compressed(
            pred_dir / f"g2_{sid}.npz",
            otsu_b01=p_b01.astype(np.uint8),
            otsu_b03=p_b03.astype(np.uint8),
            c2_argmax=(p_c2_arg >= 0.5).astype(np.uint8),
            c2_prob=p_c2_prob.astype(np.float32),
        )
        repro_g2[sid] = {
            "label_counts": {
                "asap_1": int(np.sum(m["label"] == 1)),
                "bukan_0": int(np.sum(m["label"] == 0)),
                "ragu_255": int(np.sum(m["label"] == 255)),
                "luar_bingkai": int(np.sum(m["luar_bingkai"] == 1)),
            },
            "otsu_b01": {"ambang": round(thr_b01, 6), **_bin_stats(p_b01, m["label"], m["luar_bingkai"])},
            "otsu_b03": {"ambang": round(thr_b03, 6), **_bin_stats(p_b03, m["label"], m["luar_bingkai"])},
            "c2_argmax": {"hist_kelas": hist_c2, **_bin_stats(p_c2_arg, m["label"], m["luar_bingkai"])},
            "c2_prob_gt_05": _bin_stats((p_c2_prob >= 0.5).astype(np.float32), m["label"], m["luar_bingkai"]),
        }
        cached_preds[f"g2:{sid}"] = {
            "otsu_b01": p_b01, "otsu_b03": p_b03, "c2_argmax": p_c2_arg,
            "label": m["label"], "lb": m["luar_bingkai"],
        }

    # G2 means for 2 positives
    g2_means = {}
    for meth in ["otsu_b01", "otsu_b03", "c2_argmax", "c2_prob_gt_05"]:
        g2_means[meth] = {}
        for sk in ["i", "ii"]:
            g2_means[meth][sk] = {
                k: round(float(np.mean([repro_g2[s][meth][sk][k] for s in G2_POS_SCENES])), 6)
                for k in ["iou", "dice", "presisi", "recall"]
            }

    print("[4/5] Reproducing G1 (Otsu, C2, and pilot 20-step checkpoints A/B/C)...")
    ckpt_dir = DATA_ROOT / "pilot_hasil" / "checkpoints"
    for fold_idx, sid in enumerate(G1_POS_SCENES):
        m = load_kalteng_mosaic(g1_fisik, sid, g1_label)
        valid = m["luar_bingkai"] == 0
        b01 = m["features"][0]
        b03 = m["features"][2]
        thr_b01 = float(hitung_ambang_otsu(b01[valid & np.isfinite(b01)]))
        thr_b03 = float(hitung_ambang_otsu(b03[valid & np.isfinite(b03)]))
        p_b01 = (b01 >= thr_b01).astype(np.float32)
        p_b03 = (b03 >= thr_b03).astype(np.float32)
        p_c2_arg, p_c2_prob, hist_c2 = run_c2_inference(model_c2, g1_fisik, sid)

        pilot_res = {}
        pilot_maps = {}
        for grp, tmpl in [
            ("skenario_a_20", f"skenario_a_fold{fold_idx}_seed{{s}}_final.pt"),
            ("skenario_b_20", f"skenario_b_finetune_fold{fold_idx}_seed{{s}}_final.pt"),
            ("skenario_c_zs", "smokeviz_pretrain_seed{s}_final.pt"),
        ]:
            seed_stats = []
            seed_probs = []
            for s in (0, 1, 2):
                cp = ckpt_dir / tmpl.format(s=s)
                if cp.is_file():
                    pr = run_pilot_ckpt_inference(cp, g1_fisik, sid)
                    seed_probs.append(pr)
                    st = _bin_stats(pr, m["label"], m["luar_bingkai"])
                    seed_stats.append({"seed": s, **st})
            if seed_stats:
                pilot_res[grp] = {
                    "per_seed": seed_stats,
                    "i_iou_mean": round(float(np.mean([x["i"]["iou"] for x in seed_stats])), 6),
                    "i_iou_sd": round(float(np.std([x["i"]["iou"] for x in seed_stats], ddof=1)), 6),
                    "ii_iou_mean": round(float(np.mean([x["ii"]["iou"] for x in seed_stats])), 6),
                    "ii_iou_sd": round(float(np.std([x["ii"]["iou"] for x in seed_stats], ddof=1)), 6),
                }
                pilot_maps[f"{grp}_s0"] = (seed_probs[0] >= 0.5).astype(np.uint8)
                pilot_maps[f"{grp}_prob_mean"] = np.mean(seed_probs, axis=0).astype(np.float32)

        np.savez_compressed(
            pred_dir / f"g1_{sid}.npz",
            otsu_b01=p_b01.astype(np.uint8),
            otsu_b03=p_b03.astype(np.uint8),
            c2_argmax=(p_c2_arg >= 0.5).astype(np.uint8),
            c2_prob=p_c2_prob.astype(np.float32),
            **pilot_maps,
        )
        repro_g1[sid] = {
            "otsu_b01": {"ambang": round(thr_b01, 6), **_bin_stats(p_b01, m["label"], m["luar_bingkai"])},
            "otsu_b03": {"ambang": round(thr_b03, 6), **_bin_stats(p_b03, m["label"], m["luar_bingkai"])},
            "c2_argmax": {"hist_kelas": hist_c2, **_bin_stats(p_c2_arg, m["label"], m["luar_bingkai"])},
            "c2_prob_gt_05": _bin_stats((p_c2_prob >= 0.5).astype(np.float32), m["label"], m["luar_bingkai"]),
            **pilot_res,
        }
        cached_preds[f"g1:{sid}"] = {
            "otsu_b01": p_b01, "otsu_b03": p_b03, "c2_argmax": p_c2_arg,
            "skenario_b_20_mean": (pilot_maps["skenario_b_20_prob_mean"] >= 0.5).astype(np.float32),
            "skenario_a_20_mean": (pilot_maps["skenario_a_20_prob_mean"] >= 0.5).astype(np.float32),
            "label": m["label"], "lb": m["luar_bingkai"],
        }

    # Unannotated G1 control scenes (awan_2019-01-15, bersih_2019-10-15) FP probe
    for sid in G1_CTRL_SCENES:
        m = load_kalteng_mosaic(g1_fisik, sid, None)
        b01 = m["features"][0]
        b03 = m["features"][2]
        thr_b01 = float(hitung_ambang_otsu(b01[np.isfinite(b01)]))
        thr_b03 = float(hitung_ambang_otsu(b03[np.isfinite(b03)]))
        p_b01 = (b01 >= thr_b01).astype(np.float32)
        p_b03 = (b03 >= thr_b03).astype(np.float32)
        p_c2_arg, p_c2_prob, hist_c2 = run_c2_inference(model_c2, g1_fisik, sid)
        np.savez_compressed(
            pred_dir / f"g1_ctrl_{sid}.npz",
            otsu_b01=p_b01.astype(np.uint8),
            otsu_b03=p_b03.astype(np.uint8),
            c2_argmax=(p_c2_arg >= 0.5).astype(np.uint8),
            c2_prob=p_c2_prob.astype(np.float32),
        )
        n_tot = int(b01.size)
        g1_ctrl_fp[sid] = {
            "catatan": "Adegan kontrol belum beranotasi poligon manusia; diasumsikan 0 asap [Asumsi]",
            "otsu_b01_ambang": round(thr_b01, 6),
            "otsu_b01_fp_pct": round(100.0 * float(np.sum(p_b01 >= 0.5)) / n_tot, 4),
            "otsu_b03_ambang": round(thr_b03, 6),
            "otsu_b03_fp_pct": round(100.0 * float(np.sum(p_b03 >= 0.5)) / n_tot, 4),
            "c2_argmax_fp_pct": round(100.0 * float(np.sum(p_c2_arg >= 0.5)) / n_tot, 4),
            "c2_hist": hist_c2,
        }

    # Check Skenario A G2 reported numbers arithmetic only (no local checkpoint)
    reported_sken_a_g2 = {
        "kalteng_2019-09-24": {"i_iou": 0.1112, "i_sd_seed": 0.0917, "ii_iou": 0.1120, "ii_sd_seed": 0.0927},
        "kalteng_2023-10-02": {"i_iou": 0.0291, "i_sd_seed": 0.0381, "ii_iou": 0.0301, "ii_sd_seed": 0.0399},
        "kalteng_2019-10-18": {"fp_px_mean": 58906.3, "fp_px_sd": 49966.9, "reported_fp_pct": 20.01,
                               "recomputed_fp_pct_from_px": round(58906.3 / 294400.0 * 100.0, 4)},
        "mean_2_pos_reported": {"i_iou": 0.0701, "i_sd": 0.0387, "ii_iou": 0.0711, "ii_sd": 0.0388},
        "mean_2_pos_arith_check": {
            "i_iou": round((0.1112 + 0.0291) / 2.0, 5),
            "ii_iou": round((0.1120 + 0.0301) / 2.0, 5),
        },
        "reproducible_from_local_weights": False,
        "alasan": "Bobot/prediksi Kaggle Skenario A (18 patch G1, 300 langkah, 3 seed) tidak tersedia di disk lokal.",
    }

    print("[5/5] Computing pixel, block, and scene bootstrap 95% CIs (Q5)...")
    boot_results: Dict[str, Any] = {"g2_per_scene": {}, "g2_summary": {}, "g1_per_scene": {}, "g1_plus_g2_summary": {}}
    for sid in G2_POS_SCENES:
        cp = cached_preds[f"g2:{sid}"]
        valid_i = cp["lb"] == 0
        valid_ii = valid_i & (cp["label"] != 255)
        yt = (cp["label"] == 1).astype(np.uint8)
        boot_results["g2_per_scene"][sid] = {}
        for meth in ["otsu_b01", "otsu_b03", "c2_argmax"]:
            boot_results["g2_per_scene"][sid][meth] = {
                "pixel_boot_i": _bootstrap_pixel_iou(cp[meth], yt, valid_i),
                "block32_boot_i": _bootstrap_block_iou(cp[meth], yt, valid_i, block_size=32),
                "pixel_boot_ii": _bootstrap_pixel_iou(cp[meth], yt, valid_ii),
            }

    for meth in ["otsu_b01", "otsu_b03", "c2_argmax"]:
        ious_i = [repro_g2[s][meth]["i"]["iou"] for s in G2_POS_SCENES]
        ious_ii = [repro_g2[s][meth]["ii"]["iou"] for s in G2_POS_SCENES]
        pooled_px_i = _bootstrap_pixel_pooled(
            [cached_preds[f"g2:{s}"][meth] for s in G2_POS_SCENES],
            [(cached_preds[f"g2:{s}"]["label"] == 1).astype(np.uint8) for s in G2_POS_SCENES],
            [cached_preds[f"g2:{s}"]["lb"] == 0 for s in G2_POS_SCENES],
        )
        boot_results["g2_summary"][meth] = {
            "pixel_boot_pooled_i": pooled_px_i,
            "scene_boot_i": _bootstrap_scene_iou(ious_i),
            "scene_boot_ii": _bootstrap_scene_iou(ious_ii),
        }

    # Exact scene bootstrap for reported Skenario A G2 (2 scene means only)
    boot_results["g2_summary"]["skenario_a_300_reported_only"] = {
        "scene_boot_i": _bootstrap_scene_iou([0.1112, 0.0291]),
        "scene_boot_ii": _bootstrap_scene_iou([0.1120, 0.0301]),
        "note": "Dihitung dari mean antar-seed per adegan pada laporan 2026-12-15 (bobot tidak ada di disk lokal).",
    }

    # Combined descriptive G1 (n=3, old georef) + G2 (n=2, corrected georef) — clearly caveated!
    for sid in G1_POS_SCENES:
        cp = cached_preds[f"g1:{sid}"]
        valid_i = cp["lb"] == 0
        yt = (cp["label"] == 1).astype(np.uint8)
        boot_results["g1_per_scene"][sid] = {
            meth: {
                "pixel_boot_i": _bootstrap_pixel_iou(cp[meth], yt, valid_i),
                "block32_boot_i": _bootstrap_block_iou(cp[meth], yt, valid_i, block_size=32),
            }
            for meth in ["otsu_b01", "otsu_b03", "c2_argmax", "skenario_b_20_mean"]
        }

    for meth in ["otsu_b01", "otsu_b03", "c2_argmax"]:
        ious_all = [repro_g1[s][meth]["i"]["iou"] for s in G1_POS_SCENES] + [repro_g2[s][meth]["i"]["iou"] for s in G2_POS_SCENES]
        ious_g1 = [repro_g1[s][meth]["i"]["iou"] for s in G1_POS_SCENES]
        boot_results["g1_plus_g2_summary"][meth] = {
            "g1_only_n3_scene_boot_i": _bootstrap_scene_iou(ious_g1),
            "g1_plus_g2_n5_scene_boot_i": _bootstrap_scene_iou(ious_all),
            "caveat": "G1 (georef lama) dan G2 (georef terkoreksi) digabung hanya sebagai ilustrasi lebar CI pada n=5.",
        }

    # Report comparison JSON
    summary = {
        "model_c2_info": info_c2,
        "iaa_g2_v3": iaa_g2_v3,
        "iaa_g2_v2_ragu_sebagai_asap": iaa_g2_v2_ragu_asap,
        "iaa_g2_v2_ragu_255": iaa_g2_v2_ragu_255,
        "iaa_g1_raw_geojson": iaa_g1_raw,
        "iaa_g1_registered_valid": iaa_g1_registered,
        "repro_g2_v3": repro_g2,
        "repro_g2_v3_means_2pos": g2_means,
        "reported_skenario_a_g2_arith": reported_sken_a_g2,
        "repro_g1_pilot": repro_g1,
        "g1_ctrl_unannotated_fp": g1_ctrl_fp,
        "bootstrap_cis": boot_results,
    }
    (OUT_DIR / "reproduksi_dan_bootstrap.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    # Flat CSV table for reproduction vs reported G2
    csv_path = OUT_DIR / "tabel_reproduksi_g2.csv"
    reported_map = {
        ("Otsu B01", "kalteng_2019-09-24"): (0.0329, 0.0331, None),
        ("Otsu B01", "kalteng_2023-10-02"): (0.1793, 0.2024, None),
        ("Otsu B01", "rata2_2pos"): (0.1061, 0.1177, None),
        ("Otsu B01", "kalteng_2019-10-18"): (None, None, 27.7113),
        ("Otsu B03", "kalteng_2019-09-24"): (0.0262, 0.0264, None),
        ("Otsu B03", "kalteng_2023-10-02"): (0.1594, 0.1723, None),
        ("Otsu B03", "rata2_2pos"): (0.0928, 0.0994, None),
        ("Otsu B03", "kalteng_2019-10-18"): (None, None, 29.8057),
        ("C2 argmax", "kalteng_2019-09-24"): (0.0367, 0.0370, None),
        ("C2 argmax", "kalteng_2023-10-02"): (0.0785, 0.0845, None),
        ("C2 argmax", "rata2_2pos"): (0.0576, 0.0607, None),
        ("C2 argmax", "kalteng_2019-10-18"): (None, None, 26.2313),
    }
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["metode", "adegan", "lap_iou_i", "repro_iou_i", "selisih_i", "lap_iou_ii", "repro_iou_ii", "selisih_ii", "lap_fp_pct", "repro_fp_pct", "selisih_fp_pct"])
        for label_m, key_m in [("Otsu B01", "otsu_b01"), ("Otsu B03", "otsu_b03"), ("C2 argmax", "c2_argmax")]:
            for sid in G2_ACTIVE_SCENES:
                ri, rii, rfp = reported_map[(label_m, sid)]
                d = repro_g2[sid][key_m]
                if d["is_negatif"]:
                    w.writerow([label_m, sid, "", "", "", "", "", "", rfp, d["i"]["fp_rate_pct"], round(d["i"]["fp_rate_pct"] - rfp, 4)])
                else:
                    w.writerow([
                        label_m, sid,
                        ri, round(d["i"]["iou"], 4), round(d["i"]["iou"] - ri, 4),
                        rii, round(d["ii"]["iou"], 4), round(d["ii"]["iou"] - rii, 4),
                        "", "", "",
                    ])
            ri, rii, _ = reported_map[(label_m, "rata2_2pos")]
            dm = g2_means[key_m]
            w.writerow([
                label_m, "rata2_2pos",
                ri, round(dm["i"]["iou"], 4), round(dm["i"]["iou"] - ri, 4),
                rii, round(dm["ii"]["iou"], 4), round(dm["ii"]["iou"] - rii, 4),
                "", "", "",
            ])

    print("=== REPRODUKSI G2 v3 SELESAI ===")
    print("IAA G2 v3 mean:", iaa_g2_v3["rata_rata_positif"])
    for k in ["otsu_b01", "otsu_b03", "c2_argmax"]:
        print(f"G2 {k}: mean_i={g2_means[k]['i']['iou']:.4f}, mean_ii={g2_means[k]['ii']['iou']:.4f}, neg_fp={repro_g2['kalteng_2019-10-18'][k]['i']['fp_rate_pct']:.4f}%")
        sb = boot_results["g2_summary"][k]["scene_boot_i"]
        pb = boot_results["g2_summary"][k]["pixel_boot_pooled_i"]
        print(f"   pixel pooled CI95=[{pb['ci_low']:.4f}, {pb['ci_high']:.4f}] (w={pb['width']:.4f}) | scene exact CI95=[{sb['ci_low']:.4f}, {sb['ci_high']:.4f}] (w={sb['width']:.4f})")
    print("G1 ctrl unannotated FP:", json.dumps(g1_ctrl_fp, indent=2))
    print(f"Saved outputs under {OUT_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
