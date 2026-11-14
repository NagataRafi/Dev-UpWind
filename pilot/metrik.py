"""
Modul evaluasi metrik untuk pilot Colab Upwind:
1. Rekonstruksi mozaik 460x640 bebas tumpang tindih
2. Perhitungan metrik biner (IoU, Dice, Presisi, Recall) pada ambang tetap 0.5
3. Evaluasi dua skenario wajib:
   - Skenario (i) : ragu dianggap bukan asap (kelas 1 = 1, kelas 2/3 = 0)
   - Skenario (ii): ragu diabaikan (kelas 2/3 tidak dihitung dalam metrik)
   Piksel luar_bingkai selalu diabaikan pada kedua skenario.
"""

from typing import Dict, List, Optional, Tuple, Union
import numpy as np

SLICES_KALTENG = [
    (0, 256, 0, 256),      # p00
    (0, 256, 192, 448),    # p01
    (0, 256, 384, 640),    # p02
    (204, 460, 0, 256),    # p03
    (204, 460, 192, 448),  # p04
    (204, 460, 384, 640),  # p05
]

H_GRID, W_GRID = 460, 640


def hitung_metrik_biner(
    pred_biner: np.ndarray,
    target_biner: np.ndarray,
    valid_mask: Optional[np.ndarray] = None
) -> Dict[str, float]:
    """
    Menghitung IoU (Jaccard), Dice (F1), Presisi, dan Recall pada piksel valid.
    """
    if valid_mask is None:
        valid_mask = np.ones_like(target_biner, dtype=bool)
    else:
        valid_mask = valid_mask.astype(bool)

    p = (pred_biner > 0) & valid_mask
    t = (target_biner > 0) & valid_mask

    tp = int(np.sum(p & t))
    fp = int(np.sum(p & (~t)))
    fn = int(np.sum((~p) & t))
    tn = int(np.sum((~p) & (~t)))

    union = tp + fp + fn
    iou = float(tp / union) if union > 0 else (1.0 if (tp == 0 and fn == 0 and fp == 0) else 0.0)

    denom_dice = 2 * tp + fp + fn
    dice = float((2 * tp) / denom_dice) if denom_dice > 0 else (1.0 if union == 0 else 0.0)

    denom_prec = tp + fp
    presisi = float(tp / denom_prec) if denom_prec > 0 else 0.0

    denom_rec = tp + fn
    recall = float(tp / denom_rec) if denom_rec > 0 else 0.0

    return {
        "iou": iou,
        "dice": dice,
        "presisi": presisi,
        "recall": recall,
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "total_valid": int(np.sum(valid_mask)),
    }


def rakit_mosaik_prediksi_460x640(
    patch_probs: List[np.ndarray],
    slices: Optional[List[Tuple[int, int, int, int]]] = None
) -> np.ndarray:
    """
    Merakit 6 patch probabilitas prediksi (256x256) menjadi mozaik penuh 460x640
    dengan perataan lembut (probabilitas rata-rata) di area tumpang tindih.
    Menghasilkan larik probabilitas kontinu 460x640 bebas bias duplikasi piksel.
    """
    if slices is None:
        slices = SLICES_KALTENG

    if len(patch_probs) != len(slices):
        raise ValueError(f"Diharapkan {len(slices)} patch, didapat {len(patch_probs)}")

    canvas_sum = np.zeros((H_GRID, W_GRID), dtype=np.float32)
    canvas_count = np.zeros((H_GRID, W_GRID), dtype=np.float32)

    for p_prob, (r0, r1, c0, c1) in zip(patch_probs, slices):
        canvas_sum[r0:r1, c0:c1] += p_prob
        canvas_count[r0:r1, c0:c1] += 1.0

    mosaik_prob = canvas_sum / np.maximum(canvas_count, 1.0)
    return mosaik_prob


def rakit_mosaik_label_460x640(
    patch_labels: List[np.ndarray],
    patch_luar_bingkai: List[np.ndarray],
    slices: Optional[List[Tuple[int, int, int, int]]] = None
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Merakit 6 patch label dasar dan luar_bingkai menjadi mozaik 460x640.
    """
    if slices is None:
        slices = SLICES_KALTENG

    lbl_canvas = np.zeros((H_GRID, W_GRID), dtype=np.uint8)
    lb_canvas = np.zeros((H_GRID, W_GRID), dtype=np.uint8)

    for lbl, lb, (r0, r1, c0, c1) in zip(patch_labels, patch_luar_bingkai, slices):
        lbl_canvas[r0:r1, c0:c1] = lbl
        lb_canvas[r0:r1, c0:c1] = lb

    return lbl_canvas, lb_canvas


def evaluasi_mosaik_dua_skenario(
    pred_prob_mosaic: np.ndarray,
    lbl_mosaic: np.ndarray,
    luar_bingkai_mosaic: np.ndarray,
    threshold: float = 0.5
) -> Dict[str, Dict[str, float]]:
    """
    Mengevaluasi hasil prediksi pada mozaik 460x640 dengan ambang tetap (0.5)
    untuk dua skenario evaluasi wajib Upwind:
      - Skenario (i)  : ragu = bukan asap (kelas 1 = 1, kelas 255/0 = 0)
      - Skenario (ii) : ragu diabaikan (kelas 255 dikeluarkan dari penyebut dan pembilang)
    Piksel luar_bingkai (1) selalu diabaikan di kedua skenario.
    """
    pred_biner = (pred_prob_mosaic >= threshold).astype(np.uint8)

    # 1. Skenario (i): ragu = bukan asap
    target_i = (lbl_mosaic == 1).astype(np.uint8)
    valid_i = (luar_bingkai_mosaic == 0)
    metrik_i = hitung_metrik_biner(pred_biner, target_i, valid_i)

    # 2. Skenario (ii): ragu diabaikan (label 255 dikeluarkan dari penyebut dan pembilang)
    target_ii = (lbl_mosaic == 1).astype(np.uint8)
    ragu_mask = (lbl_mosaic == 255)
    valid_ii = (luar_bingkai_mosaic == 0) & (~ragu_mask)
    metrik_ii = hitung_metrik_biner(pred_biner, target_ii, valid_ii)

    return {
        "skenario_i_ragu_bukan": metrik_i,
        "skenario_ii_ragu_diabaikan": metrik_ii,
    }
