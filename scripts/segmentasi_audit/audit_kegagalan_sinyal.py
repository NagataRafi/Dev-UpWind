# -*- coding: utf-8 -*-
"""Audit S0 Part 2: Error Analysis (Q6-Q7), Signal Probe (Q8-Q10), Sample Size (Q11).

Reads local datasets and cached predictions from audit_inventaris_reproduksi.py.
Saves PNG maps, histograms/boxplots, CSVs, and JSON summary to
D:/upwind_data/laporan_lokal/segmentasi/ (or $UPWIND_DATA_ROOT/...).
"""
from __future__ import annotations

import csv
import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy import ndimage, stats

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.segmentasi_audit.common import (
    DATA_ROOT,
    G1_CTRL_SCENES,
    G1_POS_SCENES,
    G2_ACTIVE_SCENES,
    G2_POS_SCENES,
    OUT_DIR,
    SCENE_TIME_UTC,
    SimpleGBM,
    SimpleLogReg,
    build_land_sea_mask_kalteng,
    cohen_d_np,
    compute_sun_view_angles,
    extract_features,
    load_kalteng_mosaic,
    roc_auc_score_np,
)


def _render_rgb_uint8(feat_mosaic: np.ndarray, max_ref: float = 0.75, gamma: float = 1.2) -> np.ndarray:
    r = np.clip(np.nan_to_num(feat_mosaic[2], nan=0.0) / max_ref, 0.0, 1.0) ** (1.0 / gamma)
    g = np.clip(np.nan_to_num(feat_mosaic[1], nan=0.0) / max_ref, 0.0, 1.0) ** (1.0 / gamma)
    b = np.clip(np.nan_to_num(feat_mosaic[0], nan=0.0) / max_ref, 0.0, 1.0) ** (1.0 / gamma)
    return (np.stack([r, g, b], axis=-1) * 255.0).astype(np.uint8)


def _save_error_map(
    rgb: np.ndarray,
    pred: np.ndarray,
    lbl: Optional[np.ndarray],
    lb: Optional[np.ndarray],
    title: str,
    out_path: Path,
    tb13: np.ndarray,
    land_mask: np.ndarray,
) -> None:
    """Save 3-panel error map: RGB+coastline, TB13 cloud context, TP/FP/FN/ragu overlay."""
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.4), dpi=130)
    coast_edge = ndimage.binary_dilation(land_mask, iterations=1) ^ land_mask

    ax0 = axes[0]
    rgb_c = rgb.copy()
    rgb_c[coast_edge] = [255, 220, 0]
    ax0.imshow(rgb_c)
    ax0.set_title("RGB (B03/B02/B01) + garis pantai")
    ax0.axis("off")

    ax1 = axes[1]
    im = ax1.imshow(tb13, vmin=210, vmax=310, cmap="inferno")
    ax1.contour(tb13 < 265.0, levels=[0.5], colors=["cyan"], linewidths=0.7)
    ax1.set_title("TB13 (K) | kontur <265 K (awan tinggi)")
    ax1.axis("off")
    plt.colorbar(im, ax=ax1, fraction=0.04, pad=0.02)

    ax2 = axes[2]
    ov = rgb.astype(np.float32) * 0.45
    pb = pred >= 0.5
    if lbl is not None and lb is not None:
        valid = lb == 0
        gt = lbl == 1
        ragu = (lbl == 255) & valid
        tp = pb & gt & valid
        fp = pb & (~gt) & (~ragu) & valid
        fn = (~pb) & gt & valid
        ov[tp] = [44, 160, 44]      # green (colorblind-safe Okabe-Ito-like)
        ov[fp] = [255, 127, 14]     # orange
        ov[fn] = [31, 119, 180]     # blue
        ov[ragu] = [210, 180, 50]   # muted yellow for ragu=255
        ov[~valid] = [90, 90, 90]   # gray luar_bingkai
        legend_txt = f"TP={int(tp.sum()):,} (hijau) | FP={int(fp.sum()):,} (oranye) | FN={int(fn.sum()):,} (biru) | ragu={int(ragu.sum()):,} (kuning)"
    else:
        ov[pb] = [255, 127, 14]
        legend_txt = f"Prediksi={int(pb.sum()):,} px (oranye; adegan kontrol tanpa anotasi manusia)"
    ax2.imshow(np.clip(ov, 0, 255).astype(np.uint8))
    ax2.set_title(title, fontsize=9)
    ax2.axis("off")
    fig.suptitle(legend_txt, fontsize=9, y=0.02)
    plt.tight_layout(rect=[0, 0.04, 1, 1])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)


def _surface_strata_stats(
    pred: np.ndarray,
    lbl: Optional[np.ndarray],
    lb: Optional[np.ndarray],
    b01: np.ndarray,
    tb13: np.ndarray,
    land_mask: np.ndarray,
    sza: np.ndarray,
    glint: np.ndarray,
) -> Dict[str, Dict[str, Any]]:
    """Compute FP/FN/TP rates stratified by land/sea, cloud tier, glint, and SZA."""
    valid = (lb == 0) if lb is not None else np.ones_like(land_mask, dtype=bool)
    pb = (pred >= 0.5) & valid
    gt = ((lbl == 1) & valid) if lbl is not None else np.zeros_like(land_mask, dtype=bool)
    ragu = ((lbl == 255) & valid) if lbl is not None else np.zeros_like(land_mask, dtype=bool)
    has_gt = lbl is not None

    strata = {
        "darat": land_mask,
        "laut": ~land_mask,
        "awan_tinggi_tb13_lt265": tb13 < 265.0,
        "awan_rendah_sedang_265_280": (tb13 >= 265.0) & (tb13 < 280.0),
        "permukaan_hangat_cerah_b01_ge035": (tb13 >= 280.0) & (b01 >= 0.35),
        "hangat_b01_lt035": (tb13 >= 280.0) & (b01 < 0.35),
        "laut_glint_lt35": (~land_mask) & (glint < 35.0),
        "laut_nonglint_ge35": (~land_mask) & (glint >= 35.0),
        "sza_lt20": sza < 20.0,
        "sza_20_25": (sza >= 20.0) & (sza < 25.0),
        "sza_ge25": sza >= 25.0,
    }
    out = {}
    for name, sm in strata.items():
        m = sm & valid & (~ragu)
        n = int(np.sum(m))
        if n == 0:
            out[name] = {"n_px": 0, "pred_px": 0, "pred_pct": 0.0}
            continue
        pr_n = int(np.sum(pb & m))
        if has_gt:
            fp_n = int(np.sum(pb & (~gt) & m))
            fn_n = int(np.sum((~pb) & gt & m))
            tp_n = int(np.sum(pb & gt & m))
            gt_n = tp_n + fn_n
            neg_n = n - gt_n
            out[name] = {
                "n_px": n,
                "gt_px": gt_n,
                "tp_px": tp_n,
                "fp_px": fp_n,
                "fn_px": fn_n,
                "pred_pct": round(100.0 * pr_n / n, 3),
                "fpr_pct": round(100.0 * fp_n / neg_n, 3) if neg_n > 0 else None,
                "fnr_pct": round(100.0 * fn_n / gt_n, 3) if gt_n > 0 else None,
            }
        else:
            out[name] = {"n_px": n, "pred_px": pr_n, "pred_pct": round(100.0 * pr_n / n, 3)}
    return out


def _shift_scan_iou(pred: np.ndarray, lbl: np.ndarray, lb: np.ndarray, max_shift: int = 15) -> Dict[str, Any]:
    """Scan integer shifts (dx, dy) of pred vs GT to probe registration/geometry error."""
    valid = lb == 0
    gt = (lbl == 1) & valid
    if int(gt.sum()) == 0:
        return {"is_negatif": True, "iou_0": None, "best_iou": None, "best_dx": 0, "best_dy": 0, "gain": 0.0}
    pb = pred >= 0.5
    h, w = pb.shape

    def eval_shift(dx: int, dy: int) -> float:
        src_y0 = max(0, -dy)
        src_y1 = min(h, h - dy)
        src_x0 = max(0, -dx)
        src_x1 = min(w, w - dx)
        dst_y0 = max(0, dy)
        dst_y1 = min(h, h + dy)
        dst_x0 = max(0, dx)
        dst_x1 = min(w, w + dx)
        shifted = np.zeros_like(pb)
        shifted[dst_y0:dst_y1, dst_x0:dst_x1] = pb[src_y0:src_y1, src_x0:src_x1]
        s_v = shifted & valid
        tp = int(np.sum(s_v & gt))
        union = int(np.sum(s_v | gt))
        return tp / union if union > 0 else 0.0

    iou_0 = eval_shift(0, 0)
    best = (iou_0, 0, 0)
    for dy in range(-max_shift, max_shift + 1):
        for dx in range(-max_shift, max_shift + 1):
            v = eval_shift(dx, dy)
            if v > best[0]:
                best = (v, dx, dy)
    return {
        "is_negatif": False,
        "iou_0": round(iou_0, 6),
        "best_iou": round(best[0], 6),
        "best_dx": int(best[1]),
        "best_dy": int(best[2]),
        "gain": round(best[0] - iou_0, 6),
    }


def _decompose_errors(
    pred: np.ndarray,
    lbl: np.ndarray,
    lb: np.ndarray,
    b01: np.ndarray,
    tb13: np.ndarray,
    boundary_radius: int = 5,
    bright_b01_thr: float = 0.30,
) -> Dict[str, Any]:
    """Mutually exclusive heuristic taxonomy of errors (FP + FN + ragu overlap).

    Priority hierarchy (so proportions sum to 100% of total error pixels):
      (e) Label ambiguity/error: pixels inside ragu=255 where pred=1 (or FN on TB13<265 K cold cloud)
          — NOTE: cold cloud inside GT smoke violates PROTOKOL_ANOTASI (TB13 < 265 K rule!).
      (b) Boundary blur: non-(e) FP or FN within `boundary_radius` px of GT smoke boundary.
      (a) Smoke vs bright cloud: remaining FP with TB13 < 265 K OR (B01 >= bright_b01_thr & TB13 < 285 K)
          OR ANY FP on a negative scene with high brightness (or flagged as cloud/bright background).
      (c) Undetected thin smoke: remaining FN (interior > boundary_radius px from GT edge, not cold cloud).
      (a_alt_bg) Bright non-cloud / land/glint FP: remaining FP not passing cloud proxy (reported alongside (a)).
    """
    valid = lb == 0
    pb = (pred >= 0.5) & valid
    gt = (lbl == 1) & valid
    ragu = (lbl == 255) & valid
    is_neg = int(gt.sum()) == 0

    if not is_neg:
        dil = ndimage.binary_dilation(gt, iterations=boundary_radius)
        ero = ndimage.binary_erosion(gt, iterations=boundary_radius)
        near_boundary = (dil & (~ero)) & valid
    else:
        near_boundary = np.zeros_like(valid)

    # Error pixels (include pred==1 on ragu=255 to measure category (e) explicitly)
    fp_strict = pb & (~gt) & (~ragu)
    fn_strict = (~pb) & gt
    pred_on_ragu = pb & ragu
    cold_inside_gt = gt & (tb13 < 265.0)
    # Count category (e) = pred_on_ragu + fn_on_cold_inside_gt (strict label conflict)
    e_ragu = pred_on_ragu
    e_cold_fn = fn_strict & cold_inside_gt
    e_mask = e_ragu | e_cold_fn

    rem_fp = fp_strict
    rem_fn = fn_strict & (~e_cold_fn)

    # (b) Boundary error within r pixels of GT boundary
    b_fp = rem_fp & near_boundary
    b_fn = rem_fn & near_boundary
    b_mask = b_fp | b_fn
    rem_fp = rem_fp & (~near_boundary)
    rem_fn = rem_fn & (~near_boundary)

    # (a) Bright/cold cloud FP (TB13<265 OR (B01>=bright_b01_thr & TB13<295))
    cloud_proxy = (tb13 < 265.0) | ((b01 >= bright_b01_thr) & (tb13 < 295.0))
    a_cloud_fp = rem_fp & cloud_proxy
    a_other_bright_fp = rem_fp & (~cloud_proxy)

    # (c) Remaining interior FN (thin smoke vs bright/dim missed interior)
    c_fn_thin = rem_fn & (b01 < bright_b01_thr)
    c_fn_other = rem_fn & (b01 >= bright_b01_thr)

    counts = {
        "a_awan_dingin_atau_cerah_fp": int(a_cloud_fp.sum()),
        "a_latar_cerah_lain_atau_glint_fp": int(a_other_bright_fp.sum()),
        "b_batas_kabur_fp": int(b_fp.sum()),
        "b_batas_kabur_fn": int(b_fn.sum()),
        "c_asap_tipis_tak_terdeteksi_fn": int(c_fn_thin.sum()),
        "c_interior_lain_tak_terdeteksi_fn": int(c_fn_other.sum()),
        "e_konflik_label_ragu_pred1": int(e_ragu.sum()),
        "e_konflik_label_awan_dingin_dlm_gt_fn": int(e_cold_fn.sum()),
    }
    total = sum(counts.values())
    pcts = {k: round(100.0 * v / total, 2) if total > 0 else 0.0 for k, v in counts.items()}
    return {
        "is_negatif": is_neg,
        "boundary_radius": boundary_radius,
        "bright_b01_thr": bright_b01_thr,
        "total_error_px_incl_ragu_pred": int(total),
        "total_strict_fp": int(fp_strict.sum()),
        "total_strict_fn": int(fn_strict.sum()),
        "counts": counts,
        "pct": pcts,
        "cold_cloud_inside_gt_total_px": int(cold_inside_gt.sum()),
        "ragu_total_px": int(ragu.sum()),
    }


def _sample_size_paired(delta: float, sd_diff: float, alpha: float = 0.05, power: float = 0.80, two_sided: bool = True) -> int:
    """Iterative exact t-distribution sample size for paired difference test."""
    n = 4
    while n < 5000:
        df = n - 1
        t_a = stats.t.ppf(1.0 - alpha / (2.0 if two_sided else 1.0), df)
        t_b = stats.t.ppf(power, df)
        req = ((t_a + t_b) * sd_diff / delta) ** 2
        if n >= req:
            return int(n)
        n += 1
    return 5000


def _sample_size_two_sample(delta: float, sd: float, alpha: float = 0.05, power: float = 0.80) -> int:
    """Per-group n for independent two-sample t-test (equal variance, two-sided)."""
    n = 3
    while n < 5000:
        df = 2 * n - 2
        t_a = stats.t.ppf(1.0 - alpha / 2.0, df)
        t_b = stats.t.ppf(power, df)
        req = 2.0 * ((t_a + t_b) * sd / delta) ** 2
        if n >= req:
            return int(n)
        n += 1
    return 5000


def _wilson_ci_halfwidth(p: float, n: int, z: float = 1.96) -> Tuple[float, float]:
    denom = 1.0 + z * z / n
    center = (p + z * z / (2.0 * n)) / denom
    half = z * math.sqrt((p * (1.0 - p) + z * z / (4.0 * n)) / n) / denom
    return max(0.0, center - half), min(1.0, center + half)


def _run_loso_probe(
    scene_data: Dict[str, Dict[str, Any]],
    scene_ids: List[str],
    feat_names: List[str],
    tag: str,
    max_train_per_scene: int = 6000,
    seed: int = 42,
) -> Dict[str, Any]:
    """Run Leave-One-Scene-Out probe using L2 LogReg and small depth-2 GBM."""
    rng = np.random.default_rng(seed)
    folds = []
    for hold in scene_ids:
        tr_ids = [s for s in scene_ids if s != hold]
        X_tr_list, y_tr_list = [], []
        for s in tr_ids:
            d = scene_data[s]
            X_s = d["X"]
            y_s = d["y"]
            v_s = d["valid_eval"]
            pos_idx = np.where(v_s & (y_s == 1))[0]
            neg_idx = np.where(v_s & (y_s == 0))[0]
            n_pos_take = min(pos_idx.size, max_train_per_scene // 2)
            n_neg_take = min(neg_idx.size, max_train_per_scene - n_pos_take)
            if pos_idx.size > 0 and n_pos_take > 0:
                chosen_p = rng.choice(pos_idx, size=n_pos_take, replace=False)
                X_tr_list.append(X_s[chosen_p])
                y_tr_list.append(np.ones(n_pos_take, dtype=np.int8))
            if neg_idx.size > 0 and n_neg_take > 0:
                chosen_n = rng.choice(neg_idx, size=n_neg_take, replace=False)
                X_tr_list.append(X_s[chosen_n])
                y_tr_list.append(np.zeros(n_neg_take, dtype=np.int8))

        X_tr = np.vstack(X_tr_list)
        y_tr = np.concatenate(y_tr_list)

        # Evaluate on FULL valid pixels of held-out scene
        dh = scene_data[hold]
        vh = dh["valid_eval"]
        X_te = dh["X"][vh]
        y_te = dh["y"][vh]
        cloud_te = dh["cloud_mask"][vh]
        cold_te = dh["cold_cloud_mask"][vh]
        warm_te = dh["warm_cloud_mask"][vh]
        clear_te = dh["clear_mask"][vh]

        fold_res: Dict[str, Any] = {
            "hold_scene": hold,
            "n_train_pos": int(np.sum(y_tr == 1)),
            "n_train_neg": int(np.sum(y_tr == 0)),
            "n_test_valid": int(y_te.size),
            "n_test_pos": int(np.sum(y_te == 1)),
            "n_test_cloud_neg": int(np.sum((y_te == 0) & cloud_te)),
            "n_test_cold_cloud_neg": int(np.sum((y_te == 0) & cold_te)),
            "n_test_warm_cloud_neg": int(np.sum((y_te == 0) & warm_te)),
            "n_test_clear_neg": int(np.sum((y_te == 0) & clear_te)),
        }

        if int(np.sum(y_tr == 1)) == 0 or int(np.sum(y_tr == 0)) == 0:
            fold_res["skipped"] = "training fold lacks one class"
            folds.append(fold_res)
            continue

        lr = SimpleLogReg(l2=1.0, balanced=True).fit(X_tr, y_tr)
        gbm = SimpleGBM(n_estimators=40, max_depth=2, learning_rate=0.1, min_leaf=40, n_bins=16, balanced=True).fit(X_tr, y_tr)

        for mname, mdl in [("logreg", lr), ("gbm_d2", gbm)]:
            pr = mdl.predict_proba(X_te)
            pb = pr >= 0.5
            is_neg_sc = int(np.sum(y_te == 1)) == 0
            if is_neg_sc:
                fp_all = float(np.mean(pb))
                fp_cld = float(np.mean(pb[cloud_te])) if np.any(cloud_te) else None
                fp_warm = float(np.mean(pb[warm_te])) if np.any(warm_te) else None
                fp_cold = float(np.mean(pb[cold_te])) if np.any(cold_te) else None
                res_m = {
                    "is_negatif": True,
                    "auc_all": None,
                    "auc_smoke_vs_cloud": None,
                    "auc_smoke_vs_warm_cloud": None,
                    "auc_smoke_vs_clear": None,
                    "iou_thr05": None,
                    "fp_rate_pct": round(100.0 * fp_all, 3),
                    "fp_rate_cloud_pct": round(100.0 * fp_cld, 3) if fp_cld is not None else None,
                    "fp_rate_warm_cloud_pct": round(100.0 * fp_warm, 3) if fp_warm is not None else None,
                    "fp_rate_cold_cloud_pct": round(100.0 * fp_cold, 3) if fp_cold is not None else None,
                }
            else:
                tp = int(np.sum(pb & (y_te == 1)))
                fp = int(np.sum(pb & (y_te == 0)))
                fn = int(np.sum((~pb) & (y_te == 1)))
                sc_mask = (y_te == 1) | ((y_te == 0) & cloud_te)
                sw_mask = (y_te == 1) | ((y_te == 0) & warm_te)
                scl_mask = (y_te == 1) | ((y_te == 0) & clear_te)
                fp_cld_s = float(np.mean(pb[(y_te == 0) & cloud_te])) if np.any((y_te == 0) & cloud_te) else None
                fp_warm_s = float(np.mean(pb[(y_te == 0) & warm_te])) if np.any((y_te == 0) & warm_te) else None
                res_m = {
                    "is_negatif": False,
                    "auc_all": round(roc_auc_score_np(y_te, pr), 5),
                    "auc_smoke_vs_cloud": round(roc_auc_score_np(y_te[sc_mask], pr[sc_mask]), 5) if np.any((y_te == 0) & cloud_te) else None,
                    "auc_smoke_vs_warm_cloud": round(roc_auc_score_np(y_te[sw_mask], pr[sw_mask]), 5) if np.any((y_te == 0) & warm_te) else None,
                    "auc_smoke_vs_clear": round(roc_auc_score_np(y_te[scl_mask], pr[scl_mask]), 5) if np.any((y_te == 0) & clear_te) else None,
                    "iou_thr05": round(tp / (tp + fp + fn), 5) if (tp + fp + fn) else 0.0,
                    "prec_thr05": round(tp / (tp + fp), 5) if (tp + fp) else 0.0,
                    "rec_thr05": round(tp / (tp + fn), 5) if (tp + fn) else 0.0,
                    "fp_rate_cloud_pct": round(100.0 * fp_cld_s, 3) if fp_cld_s is not None else None,
                    "fp_rate_warm_cloud_pct": round(100.0 * fp_warm_s, 3) if fp_warm_s is not None else None,
                }
                if np.any((y_te == 0) & cloud_te):
                    yt_sc, pb_sc = y_te[sc_mask], pb[sc_mask]
                    tp_c = int(np.sum(pb_sc & (yt_sc == 1)))
                    fp_c = int(np.sum(pb_sc & (yt_sc == 0)))
                    fn_c = int(np.sum((~pb_sc) & (yt_sc == 1)))
                    res_m["iou_smoke_vs_cloud_thr05"] = round(tp_c / (tp_c + fp_c + fn_c), 5) if (tp_c + fp_c + fn_c) else 0.0
                if np.any((y_te == 0) & warm_te):
                    yt_sw, pb_sw = y_te[sw_mask], pb[sw_mask]
                    tp_w = int(np.sum(pb_sw & (yt_sw == 1)))
                    fp_w = int(np.sum(pb_sw & (yt_sw == 0)))
                    fn_w = int(np.sum((~pb_w) & (yt_sw == 1))) if False else int(np.sum((~pb_sw) & (yt_sw == 1)))
                    res_m["iou_smoke_vs_warm_cloud_thr05"] = round(tp_w / (tp_w + fp_w + fn_w), 5) if (tp_w + fp_w + fn_w) else 0.0
            fold_res[mname] = res_m

        # Record standardized coefficients & GBM feature gains
        fold_res["logreg_abs_coef"] = {fn: round(float(abs(lr.w_[i])), 4) for i, fn in enumerate(feat_names)}
        tot_gain = float(np.sum(gbm.feature_gain_)) or 1.0
        fold_res["gbm_gain_frac"] = {fn: round(float(gbm.feature_gain_[i] / tot_gain), 4) for i, fn in enumerate(feat_names)}
        folds.append(fold_res)

    # Aggregate across positive folds
    agg = {}
    for mname in ["logreg", "gbm_d2"]:
        pos_f = [f[mname] for f in folds if mname in f and not f[mname].get("is_negatif")]
        neg_f = [f[mname] for f in folds if mname in f and f[mname].get("is_negatif")]
        def _m(lst, key):
            vals = [x[key] for x in lst if x.get(key) is not None]
            return round(float(np.mean(vals)), 5) if vals else None
        agg[mname] = {
            "n_pos_folds": len(pos_f),
            "n_neg_folds": len(neg_f),
            "auc_all_mean": _m(pos_f, "auc_all"),
            "auc_smoke_vs_cloud_mean": _m(pos_f, "auc_smoke_vs_cloud"),
            "auc_smoke_vs_warm_cloud_mean": _m(pos_f, "auc_smoke_vs_warm_cloud"),
            "auc_smoke_vs_clear_mean": _m(pos_f, "auc_smoke_vs_clear"),
            "iou_thr05_mean": _m(pos_f, "iou_thr05"),
            "iou_smoke_vs_cloud_thr05_mean": _m(pos_f, "iou_smoke_vs_cloud_thr05"),
            "iou_smoke_vs_warm_cloud_thr05_mean": _m(pos_f, "iou_smoke_vs_warm_cloud_thr05"),
            "neg_fp_rate_pct_mean": _m(neg_f, "fp_rate_pct"),
            "neg_fp_rate_cloud_pct_mean": _m(neg_f, "fp_rate_cloud_pct"),
            "neg_fp_rate_warm_cloud_pct_mean": _m(neg_f, "fp_rate_warm_cloud_pct"),
            "neg_fp_rate_cold_cloud_pct_mean": _m(neg_f, "fp_rate_cold_cloud_pct"),
        }
    return {"tag": tag, "folds": folds, "summary": agg}


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    err_dir = OUT_DIR / "peta_galat"
    fit_dir = OUT_DIR / "fitur"
    pred_dir = OUT_DIR / "prediksi_cache"
    err_dir.mkdir(parents=True, exist_ok=True)
    fit_dir.mkdir(parents=True, exist_ok=True)

    land_mask = build_land_sea_mask_kalteng()
    # Save coastline / land-sea mask diagnostic image
    diag_img = np.zeros((460, 640, 3), dtype=np.uint8)
    diag_img[land_mask] = [80, 140, 80]
    diag_img[~land_mask] = [40, 90, 180]
    plt.imsave(OUT_DIR / "diagnostik_mask_darat_laut.png", diag_img)
    print(f"[0/5] Land/sea mask Kalteng: land={int(land_mask.sum()):,} px ({100*land_mask.mean():.1f}%), sea={int((~land_mask).sum()):,} px ({100*(~land_mask).mean():.1f}%)")

    g1_fisik = DATA_ROOT / "dataset_p3a_fisik_v3"
    g1_label = DATA_ROOT / "dataset_p3a_label_v1"
    g2_fisik = DATA_ROOT / "dataset_g2_v3" / "fisik"
    g2_label = DATA_ROOT / "dataset_g2_v3" / "label"

    print("[1/5] Generating error maps, surface stratification, shift scan, and error taxonomy (Q6-Q7)...")
    strata_rows = []
    error_taxonomy: Dict[str, Any] = {}
    error_taxonomy_sens: Dict[str, Any] = {}
    shift_scans: Dict[str, Any] = {}

    all_cases = (
        [("g2", sid, g2_fisik, g2_label, f"g2_{sid}.npz", ["otsu_b01", "otsu_b03", "c2_argmax"]) for sid in G2_ACTIVE_SCENES]
        + [("g1", sid, g1_fisik, g1_label, f"g1_{sid}.npz", ["otsu_b01", "otsu_b03", "c2_argmax", "skenario_b_20_prob_mean", "skenario_a_20_prob_mean"]) for sid in G1_POS_SCENES]
        + [("g1_ctrl", sid, g1_fisik, None, f"g1_ctrl_{sid}.npz", ["otsu_b01", "otsu_b03", "c2_argmax"]) for sid in G1_CTRL_SCENES]
    )

    scene_features_g2: Dict[str, Dict[str, Any]] = {}
    scene_features_g1: Dict[str, Dict[str, Any]] = {}
    feat_names_probe: Optional[List[str]] = None

    for grp, sid, fdir, ldir, cache_fn, meths in all_cases:
        m = load_kalteng_mosaic(fdir, sid, ldir)
        feat_dict = extract_features(m["features"], SCENE_TIME_UTC[sid], land_mask)
        if feat_names_probe is None:
            # Exclude constant/spatial-proxy-only from classifier probe? Keep SZA_deg, glint_deg, is_land?
            # We will explicitly run ALL physical features INCLUDING SZA/glint/is_land/temporal,
            # plus a spectral+thermal+texture-only ablation so we check shortcut bias!
            feat_names_probe = list(feat_dict.keys())

        rgb = _render_rgb_uint8(m["features"])
        b01 = feat_dict["B01"]
        tb13 = feat_dict["B13_TB"]
        sza = feat_dict["SZA_deg"]
        glint = feat_dict["glint_deg"]
        lbl = m.get("label")
        lb = m.get("luar_bingkai")
        p_npz = np.load(pred_dir / cache_fn, allow_pickle=False)

        # Store features for Q8-Q10
        X_flat = np.stack([np.nan_to_num(feat_dict[k], nan=0.0).ravel() for k in feat_names_probe], axis=1).astype(np.float32)
        cold_cloud_def = (tb13 < 265.0).ravel()
        warm_cloud_def = ((tb13 >= 265.0) & (b01 >= 0.30) & (tb13 < 295.0)).ravel()
        cloud_def = cold_cloud_def | warm_cloud_def
        clear_def = ((tb13 >= 285.0) & (b01 < 0.25)).ravel()
        if lbl is not None and lb is not None:
            y_flat = (lbl == 1).astype(np.int8).ravel()
            v_flat = ((lb == 0) & (lbl != 255) & np.isfinite(b01) & np.isfinite(tb13)).ravel()
        else:
            # Control scenes assumed smoke-free [Asumsi]
            y_flat = np.zeros(b01.size, dtype=np.int8)
            v_flat = (np.isfinite(b01) & np.isfinite(tb13)).ravel()

        entry_f = {
            "X": X_flat,
            "y": y_flat,
            "valid_eval": v_flat,
            "cloud_mask": cloud_def,
            "cold_cloud_mask": cold_cloud_def,
            "warm_cloud_mask": warm_cloud_def,
            "clear_mask": clear_def,
            "is_annotated": lbl is not None,
        }
        if grp == "g2":
            scene_features_g2[sid] = entry_f
        else:
            scene_features_g1[sid] = entry_f

        for meth in meths:
            pr = p_npz[meth]
            _save_error_map(rgb, pr, lbl, lb, f"{grp}:{sid} | {meth}", err_dir / f"{grp}_{sid}_{meth}.png", tb13, land_mask)
            st = _surface_strata_stats(pr, lbl, lb, b01, tb13, land_mask, sza, glint)
            for sname, svals in st.items():
                strata_rows.append({"grup": grp, "adegan": sid, "metode": meth, "strata": sname, **svals})
            if lbl is not None and lb is not None:
                key_em = f"{grp}:{sid}:{meth}"
                error_taxonomy[key_em] = _decompose_errors(pr, lbl, lb, b01, tb13, boundary_radius=5, bright_b01_thr=0.30)
                error_taxonomy_sens[key_em] = {
                    "r3_b030": _decompose_errors(pr, lbl, lb, b01, tb13, boundary_radius=3, bright_b01_thr=0.30)["pct"],
                    "r10_b030": _decompose_errors(pr, lbl, lb, b01, tb13, boundary_radius=10, bright_b01_thr=0.30)["pct"],
                    "r5_b035": _decompose_errors(pr, lbl, lb, b01, tb13, boundary_radius=5, bright_b01_thr=0.35)["pct"],
                }
                if sid in G2_POS_SCENES or sid in G1_POS_SCENES:
                    shift_scans[key_em] = _shift_scan_iou(pr, lbl, lb, max_shift=15)

    # Save surface strata CSV
    csv_strata = OUT_DIR / "statistik_strata_permukaan.csv"
    fieldnames = ["grup", "adegan", "metode", "strata", "n_px", "gt_px", "tp_px", "fp_px", "fn_px", "pred_px", "pred_pct", "fpr_pct", "fnr_pct"]
    with csv_strata.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for r in strata_rows:
            w.writerow({k: r.get(k, "") for k in fieldnames})

    # Q8-Q10: Signal probe (LOSO)
    print("[2/5] Running LOSO signal probes (Q8-Q9)...")
    assert feat_names_probe is not None
    # Feature set A: all physical + geometry + temporal features
    # Feature set B: spectral + thermal + texture only (no SZA/glint/is_land/temporal, to check shortcuts!)
    spec_only = [k for k in feat_names_probe if k not in ("SZA_deg", "glint_deg", "is_land") and not k.startswith(("dB", "abs_dB")) and "temporal" not in k]
    spec_idx = [feat_names_probe.index(k) for k in spec_only]
    no_b13_feats = [k for k in spec_only if "B13" not in k]
    no_b13_idx = [feat_names_probe.index(k) for k in no_b13_feats]
    vis_only_feats = ["B01", "B02", "B03", "B04", "ratio_B01_B03", "ratio_B02_B03", "ratio_B04_B03", "NDI_B03_B01", "NDI_B01_B04", "NDVI_B04_B03", "B01_std3", "B01_std5", "B03_std3", "B01_grad"]
    vis_idx = [feat_names_probe.index(k) for k in vis_only_feats]

    probe_g2_all = _run_loso_probe(scene_features_g2, G2_ACTIVE_SCENES, feat_names_probe, "G2_v3_LOSO_all_features")
    g2_spec = {s: {**d, "X": d["X"][:, spec_idx]} for s, d in scene_features_g2.items()}
    probe_g2_spec = _run_loso_probe(g2_spec, G2_ACTIVE_SCENES, spec_only, "G2_v3_LOSO_spectral_thermal_texture_only")
    g2_nob13 = {s: {**d, "X": d["X"][:, no_b13_idx]} for s, d in scene_features_g2.items()}
    probe_g2_nob13 = _run_loso_probe(g2_nob13, G2_ACTIVE_SCENES, no_b13_feats, "G2_v3_LOSO_no_B13_ablation")
    g2_vis = {s: {**d, "X": d["X"][:, vis_idx]} for s, d in scene_features_g2.items()}
    probe_g2_vis = _run_loso_probe(g2_vis, G2_ACTIVE_SCENES, vis_only_feats, "G2_v3_LOSO_vis_B01_B04_only")

    g1_ids_5 = G1_POS_SCENES + G1_CTRL_SCENES
    probe_g1_all = _run_loso_probe(scene_features_g1, g1_ids_5, feat_names_probe, "G1_pos3_plus_ctrl2_LOSO_all_features")
    g1_spec = {s: {**d, "X": d["X"][:, spec_idx]} for s, d in scene_features_g1.items()}
    probe_g1_spec = _run_loso_probe(g1_spec, g1_ids_5, spec_only, "G1_pos3_plus_ctrl2_LOSO_spectral_thermal_texture_only")
    g1_nob13 = {s: {**d, "X": d["X"][:, no_b13_idx]} for s, d in scene_features_g1.items()}
    probe_g1_nob13 = _run_loso_probe(g1_nob13, g1_ids_5, no_b13_feats, "G1_pos3_plus_ctrl2_LOSO_no_B13_ablation")

    # Cross-dataset transfer probe: train on G1 (3 pos + 2 ctrl), test on G2 v3 (2 pos + 1 neg)
    rng = np.random.default_rng(42)
    X_tr_c, y_tr_c = [], []
    for s in g1_ids_5:
        d = scene_features_g1[s]
        pos_i = np.where(d["valid_eval"] & (d["y"] == 1))[0]
        neg_i = np.where(d["valid_eval"] & (d["y"] == 0))[0]
        kp = min(pos_i.size, 3000)
        kn = min(neg_i.size, 3000)
        if kp:
            cp_ = rng.choice(pos_i, kp, replace=False)
            X_tr_c.append(d["X"][cp_])
            y_tr_c.append(np.ones(kp, dtype=np.int8))
        if kn:
            cn_ = rng.choice(neg_i, kn, replace=False)
            X_tr_c.append(d["X"][cn_])
            y_tr_c.append(np.zeros(kn, dtype=np.int8))
    X_tr_all = np.vstack(X_tr_c)
    y_tr_all = np.concatenate(y_tr_c)
    # Use spectral+thermal+texture only for cross-domain robustness check too
    lr_cross = SimpleLogReg(l2=1.0, balanced=True).fit(X_tr_all[:, spec_idx], y_tr_all)
    gbm_cross = SimpleGBM(n_estimators=40, max_depth=2, learning_rate=0.1, min_leaf=40, n_bins=16, balanced=True).fit(X_tr_all[:, spec_idx], y_tr_all)
    cross_res = {}
    for s in G2_ACTIVE_SCENES:
        d = g2_spec[s]
        v = d["valid_eval"]
        X_te, y_te = d["X"][v], d["y"][v]
        cld, clr = d["cloud_mask"][v], d["clear_mask"][v]
        cross_res[s] = {}
        for mname, mdl in [("logreg", lr_cross), ("gbm_d2", gbm_cross)]:
            pr = mdl.predict_proba(X_te)
            pb = pr >= 0.5
            if int(y_te.sum()) == 0:
                cross_res[s][mname] = {"is_negatif": True, "fp_rate_pct": round(100.0 * float(np.mean(pb)), 3)}
            else:
                sc_m = (y_te == 1) | ((y_te == 0) & cld)
                tp = int(np.sum(pb & (y_te == 1)))
                fp = int(np.sum(pb & (y_te == 0)))
                fn = int(np.sum((~pb) & (y_te == 1)))
                cross_res[s][mname] = {
                    "is_negatif": False,
                    "auc_all": round(roc_auc_score_np(y_te, pr), 5),
                    "auc_smoke_vs_cloud": round(roc_auc_score_np(y_te[sc_m], pr[sc_m]), 5),
                    "iou_thr05": round(tp / (tp + fp + fn), 5),
                }

    # Q10: Univariate feature separability (smoke vs bright cloud vs clear) on G2 v3 (corrected georef) and G1
    print("[3/5] Computing univariate feature separability and class distribution plots (Q10)...")
    def _class_arrays(sdict, sids, max_per_cls=40000):
        rng_c = np.random.default_rng(123)
        X_all = np.vstack([sdict[s]["X"][sdict[s]["valid_eval"]] for s in sids])
        y_all = np.concatenate([sdict[s]["y"][sdict[s]["valid_eval"]] for s in sids])
        c_all = np.concatenate([sdict[s]["cloud_mask"][sdict[s]["valid_eval"]] for s in sids])
        cc_all = np.concatenate([sdict[s]["cold_cloud_mask"][sdict[s]["valid_eval"]] for s in sids])
        wc_all = np.concatenate([sdict[s]["warm_cloud_mask"][sdict[s]["valid_eval"]] for s in sids])
        k_all = np.concatenate([sdict[s]["clear_mask"][sdict[s]["valid_eval"]] for s in sids])
        idx_smoke = np.where(y_all == 1)[0]
        idx_cloud = np.where((y_all == 0) & c_all)[0]
        idx_cold = np.where((y_all == 0) & cc_all)[0]
        idx_warm = np.where((y_all == 0) & wc_all)[0]
        idx_clear = np.where((y_all == 0) & k_all)[0]
        out_c = {}
        for cname, idx in [("asap", idx_smoke), ("awan", idx_cloud), ("awan_dingin", idx_cold), ("awan_hangat", idx_warm), ("bersih", idx_clear)]:
            take = rng_c.choice(idx, size=min(idx.size, max_per_cls), replace=False) if idx.size > max_per_cls else idx
            out_c[cname] = (X_all[take], int(idx.size))
        return out_c

    cls_g2 = _class_arrays(scene_features_g2, G2_ACTIVE_SCENES)
    cls_g1 = _class_arrays(scene_features_g1, g1_ids_5)

    def _rank_features(cls_map, fnames, label_tag):
        rows = []
        Xs, ns = cls_map["asap"]
        Xc, nc = cls_map["awan"]
        Xw, nw = cls_map["awan_hangat"]
        Xk, nk = cls_map["bersih"]
        for i, fn in enumerate(fnames):
            xs, xc, xw, xk = Xs[:, i], Xc[:, i], Xw[:, i], Xk[:, i]
            y_sc = np.concatenate([np.ones(xs.size), np.zeros(xc.size)])
            auc_sc = roc_auc_score_np(y_sc, np.concatenate([xs, xc]))
            auc_dir = max(auc_sc, 1.0 - auc_sc) if auc_sc is not None else None
            y_sw = np.concatenate([np.ones(xs.size), np.zeros(xw.size)])
            auc_sw = roc_auc_score_np(y_sw, np.concatenate([xs, xw])) if xw.size > 0 else None
            auc_sw_dir = max(auc_sw, 1.0 - auc_sw) if auc_sw is not None else None
            y_sk = np.concatenate([np.ones(xs.size), np.zeros(xk.size)])
            auc_sk = roc_auc_score_np(y_sk, np.concatenate([xs, xk]))
            auc_sk_dir = max(auc_sk, 1.0 - auc_sk) if auc_sk is not None else None
            rows.append({
                "dataset": label_tag,
                "fitur": fn,
                "auc_asap_vs_awan_signed": round(auc_sc, 5) if auc_sc is not None else None,
                "auc_asap_vs_awan_sep": round(auc_dir, 5) if auc_dir is not None else None,
                "auc_asap_vs_awan_hangat_sep": round(auc_sw_dir, 5) if auc_sw_dir is not None else None,
                "cohen_d_asap_vs_awan_hangat": round(cohen_d_np(xs, xw), 4) if xw.size > 1 else None,
                "cohen_d_asap_vs_awan": round(cohen_d_np(xs, xc), 4),
                "auc_asap_vs_bersih_sep": round(auc_sk_dir, 5) if auc_sk_dir is not None else None,
                "median_asap": round(float(np.median(xs)), 4),
                "iqr_asap": round(float(np.percentile(xs, 75) - np.percentile(xs, 25)), 4),
                "median_awan": round(float(np.median(xc)), 4),
                "iqr_awan": round(float(np.percentile(xc, 75) - np.percentile(xc, 25)), 4),
                "median_awan_hangat": round(float(np.median(xw)), 4) if xw.size else None,
                "iqr_awan_hangat": round(float(np.percentile(xw, 75) - np.percentile(xw, 25)), 4) if xw.size else None,
                "median_bersih": round(float(np.median(xk)), 4),
                "iqr_bersih": round(float(np.percentile(xk, 75) - np.percentile(xk, 25)), 4),
                "n_asap_total": ns,
                "n_awan_total": nc,
                "n_awan_hangat_total": nw,
                "n_bersih_total": nk,
            })
        rows.sort(key=lambda r: -(r["auc_asap_vs_awan_hangat_sep"] or 0.0))
        return rows

    sep_g2 = _rank_features(cls_g2, feat_names_probe, "G2_v3")
    sep_g1 = _rank_features(cls_g1, feat_names_probe, "G1_pos3_ctrl2")

    with (OUT_DIR / "pemisahan_fitur_g2_v3.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(sep_g2[0].keys()))
        w.writeheader()
        w.writerows(sep_g2)
    with (OUT_DIR / "pemisahan_fitur_g1.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(sep_g1[0].keys()))
        w.writeheader()
        w.writerows(sep_g1)

    # Save boxplot + histogram figures for top 9 separating features vs WARM cloud on G2 v3
    cand_feats = [r["fitur"] for r in sep_g2 if r["fitur"] not in ("SZA_deg", "glint_deg", "is_land")]
    top_feats: List[str] = []
    for must_have in ["B01", "B13_TB", "B07_minus_B13"]:
        if must_have in cand_feats and must_have not in top_feats:
            top_feats.append(must_have)
    for fn in cand_feats:
        if len(top_feats) >= 9:
            break
        if fn not in top_feats:
            top_feats.append(fn)

    def _plot_distributions(cls_map, fnames, sel_feats, out_hist: Path, out_box: Path, suptitle: str):
        classes_show = [("asap", "#d95f02"), ("awan_dingin", "#1f77b4"), ("awan_hangat", "#9467bd"), ("bersih", "#2ca02c")]
        labels_show = ["asap", "awan dingin\n(<265 K)", "awan hangat\n(>=265K, B01>=0.3)", "bersih"]
        fig, axes = plt.subplots(3, 3, figsize=(13.5, 10.2), dpi=130)
        for ax, fn in zip(axes.ravel(), sel_feats):
            i = fnames.index(fn)
            vals = [cls_map[c][0][:, i] for c, _ in classes_show if cls_map[c][0].size > 0]
            allv = np.concatenate(vals)
            lo, hi = np.percentile(allv, [1, 99])
            if hi <= lo:
                hi = lo + 1e-3
            bins = np.linspace(lo, hi, 40)
            for (cname, col), lbl_s in zip(classes_show, labels_show):
                arr = cls_map[cname][0][:, i]
                if arr.size > 0:
                    ax.hist(arr, bins=bins, density=True, alpha=0.40, color=col, label=lbl_s.replace("\n", " "))
            ax.set_title(fn, fontsize=10)
            ax.grid(alpha=0.2)
        axes[0, 0].legend(fontsize=7.2)
        fig.suptitle(suptitle + " (Histogram Densitas, p1-p99)", fontsize=11)
        plt.tight_layout(rect=[0, 0, 1, 0.96])
        fig.savefig(out_hist, bbox_inches="tight")
        plt.close(fig)

        fig2, axes2 = plt.subplots(3, 3, figsize=(13.5, 9.8), dpi=130)
        for ax, fn in zip(axes2.ravel(), sel_feats):
            i = fnames.index(fn)
            vals = [cls_map[c][0][:, i] for c, _ in classes_show]
            bp = ax.boxplot(vals, tick_labels=["asap", "awan\ndingin", "awan\nhangat", "bersih"], showfliers=False, patch_artist=True)
            for patch, (_, col) in zip(bp["boxes"], classes_show):
                patch.set_facecolor(col)
                patch.set_alpha(0.55)
            ax.set_title(fn, fontsize=10)
            ax.grid(axis="y", alpha=0.2)
        fig2.suptitle(suptitle + " (Boxplot Tanpa Outlier Ekstrem)", fontsize=11)
        plt.tight_layout(rect=[0, 0, 1, 0.96])
        fig2.savefig(out_box, bbox_inches="tight")
        plt.close(fig2)

    _plot_distributions(
        cls_g2, feat_names_probe, top_feats,
        fit_dir / "histogram_top9_g2_v3.png",
        fit_dir / "boxplot_top9_g2_v3.png",
        "Distribusi Fitur Fisik G2 v3 (2 Positif + 1 Negatif, Georef Terkoreksi)",
    )
    _plot_distributions(
        cls_g1, feat_names_probe, top_feats,
        fit_dir / "histogram_top9_g1.png",
        fit_dir / "boxplot_top9_g1.png",
        "Distribusi Fitur Fisik G1 (3 Positif + 2 Kontrol, Georef Lama)",
    )

    # Q11: Sample-size estimation to detect delta IoU = 0.05
    print("[4/5] Computing sample size / power analysis (Q11)...")
    repro = json.loads((OUT_DIR / "reproduksi_dan_bootstrap.json").read_text(encoding="utf-8"))
    # Empirical paired diffs across scenes (G2 n=2 & G1 n=3 & combined n=5)
    emp_sd = {}
    for label_p, m1, m2 in [
        ("otsu_b01_vs_otsu_b03", "otsu_b01", "otsu_b03"),
        ("otsu_b01_vs_c2_argmax", "otsu_b01", "c2_argmax"),
        ("otsu_b03_vs_c2_argmax", "otsu_b03", "c2_argmax"),
    ]:
        d_g2 = [repro["repro_g2_v3"][s][m1]["i"]["iou"] - repro["repro_g2_v3"][s][m2]["i"]["iou"] for s in G2_POS_SCENES]
        d_g1 = [repro["repro_g1_pilot"][s][m1]["i"]["iou"] - repro["repro_g1_pilot"][s][m2]["i"]["iou"] for s in G1_POS_SCENES]
        d_all = d_g1 + d_g2
        emp_sd[label_p] = {
            "g2_n2_sd_diff": round(float(np.std(d_g2, ddof=1)), 4),
            "g1_n3_sd_diff": round(float(np.std(d_g1, ddof=1)), 4),
            "g1g2_n5_sd_diff": round(float(np.std(d_all, ddof=1)), 4),
            "n_paired_g1g2_sd": _sample_size_paired(0.05, float(np.std(d_all, ddof=1))),
        }

    # Between-scene single-method SD
    single_sd = {}
    for m in ["otsu_b01", "otsu_b03", "c2_argmax"]:
        v_g2 = [repro["repro_g2_v3"][s][m]["i"]["iou"] for s in G2_POS_SCENES]
        v_g1 = [repro["repro_g1_pilot"][s][m]["i"]["iou"] for s in G1_POS_SCENES]
        v_all = v_g1 + v_g2
        single_sd[m] = {
            "g2_n2_sd": round(float(np.std(v_g2, ddof=1)), 4),
            "g1_n3_sd": round(float(np.std(v_g1, ddof=1)), 4),
            "g1g2_n5_sd": round(float(np.std(v_all, ddof=1)), 4),
        }

    power_grid = []
    for sd_d in [0.05, 0.08, 0.10, 0.12, 0.15, 0.20, 0.25]:
        power_grid.append({
            "sd_selisih_atau_adegan": sd_d,
            "n_paired_2sided_a05_p80": _sample_size_paired(0.05, sd_d, 0.05, 0.80, True),
            "n_paired_2sided_a05_p90": _sample_size_paired(0.05, sd_d, 0.05, 0.90, True),
            "n_paired_1sided_a05_p80": _sample_size_paired(0.05, sd_d, 0.05, 0.80, False),
            "n_paired_attenuated_r067_p80": _sample_size_paired(0.05 * math.sqrt(0.6725), sd_d, 0.05, 0.80, True),
            "n_2samp_per_arm_p80": _sample_size_two_sample(0.05, sd_d, 0.05, 0.80),
        })

    # Negative cloudy scenes needed for scene-level false alarm rate bound (Wilson CI)
    neg_power = []
    for n_neg in [5, 10, 15, 20, 30, 50]:
        lo, hi = _wilson_ci_halfwidth(0.0, n_neg)
        lo1, hi1 = _wilson_ci_halfwidth(1.0 / n_neg, n_neg)
        neg_power.append({
            "n_adegan_negatif": n_neg,
            "wilson_upper_0_alarm_pct": round(100.0 * hi, 1),
            "wilson_upper_1_alarm_pct": round(100.0 * hi1, 1),
        })

    out_json = {
        "features_available_local_bands": ["B01", "B02", "B03", "B04", "B07", "B13"],
        "features_missing_local_bands": ["B05", "B06", "B08", "B09", "B10", "B11", "B12", "B14", "B15", "B16"],
        "land_sea_kalteng": {"land_px": int(land_mask.sum()), "sea_px": int((~land_mask).sum())},
        "error_taxonomy": error_taxonomy,
        "error_taxonomy_sensitivity": error_taxonomy_sens,
        "shift_scans": shift_scans,
        "loso_probes": {
            "g2_all": probe_g2_all,
            "g2_spec_only": probe_g2_spec,
            "g2_no_b13": probe_g2_nob13,
            "g2_vis_only": probe_g2_vis,
            "g1_all": probe_g1_all,
            "g1_spec_only": probe_g1_spec,
            "g1_no_b13": probe_g1_nob13,
            "cross_g1_to_g2_spec_only": cross_res,
        },
        "top10_features_g2_v3": sep_g2[:10],
        "top10_features_g1": sep_g1[:10],
        "all_features_g2_v3_ranked_warm": sep_g2,
        "all_features_g1_ranked_warm": sep_g1,
        "power_analysis": {
            "delta_iou_target": 0.05,
            "empirical_paired_sd": emp_sd,
            "empirical_single_sd": single_sd,
            "power_grid": power_grid,
            "negative_scene_wilson_bounds": neg_power,
        },
    }
    (OUT_DIR / "kegagalan_sinyal_dan_daya.json").write_text(
        json.dumps(out_json, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    print("[5/5] Summary:")
    print("G2 LOSO (all features):", json.dumps(probe_g2_all["summary"], indent=2))
    print("G2 LOSO (spec/thermal/tex only):", json.dumps(probe_g2_spec["summary"], indent=2))
    print("G2 LOSO (no B13 ablation):", json.dumps(probe_g2_nob13["summary"], indent=2))
    print("G2 LOSO (vis B01-B04 only):", json.dumps(probe_g2_vis["summary"], indent=2))
    print("G1+ctrl LOSO (all features):", json.dumps(probe_g1_all["summary"], indent=2))
    print("G1+ctrl LOSO (spec/thermal/tex only):", json.dumps(probe_g1_spec["summary"], indent=2))
    print("G1+ctrl LOSO (no B13 ablation):", json.dumps(probe_g1_nob13["summary"], indent=2))
    print("Cross G1->G2 (spec only):", json.dumps(cross_res, indent=2))
    print("Top 8 vs WARM cloud (G2 v3):", [(r["fitur"], r["auc_asap_vs_awan_hangat_sep"], r["cohen_d_asap_vs_awan_hangat"], r["auc_asap_vs_awan_sep"]) for r in sep_g2[:8]])
    print("Top 8 vs WARM cloud (G1):", [(r["fitur"], r["auc_asap_vs_awan_hangat_sep"], r["cohen_d_asap_vs_awan_hangat"], r["auc_asap_vs_awan_sep"]) for r in sep_g1[:8]])
    print("Empirical paired SD:", json.dumps(emp_sd, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
