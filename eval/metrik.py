# -*- coding: utf-8 -*-
"""
Modul Metrik Evaluasi Segmentasi Asap (Upwind - Fase P3).
Sumber kebenaran: ARSITEKTUR.md, docs/PROTOKOL_ANOTASI.md, docs/KONTRAK_DATA.md.

ATURAN KEJUJURAN & INTEGRITAS:
- Dilarang membuat angka metrik buatan atau memilih seed/kejadian terbaik (cherry-picking).
- Hari tanpa asap: IoU dan F1 dikembalikan sebagai None dengan alasan eksplisit (bukan 0 dan bukan NaN diam-diam).
- Laju luas positif palsu tetap dihitung untuk hari tanpa asap.
- Topeng 'ragu' opsional mengeksklusi piksel dari seluruh metrik (protokol ambiguitas).
- Penggabungan patch tumpang tindih (overlap) dirakit via rata-rata probabilitas agar piksel tidak dihitung ganda.
"""

from typing import Dict, Any, List, Optional, Tuple, Union
import math

try:
    import numpy as np
except ImportError:
    np = None  # Fallback gracefully if numpy is not installed yet


def hitung_metrik_biner(
    y_pred: Any,
    y_true: Any,
    threshold: float = 0.5,
    ragu_mask: Optional[Any] = None,
    valid_mask: Optional[Any] = None,
) -> Dict[str, Any]:
    """
    Menghitung metrik segmentasi biner per piksel.

    Parameter:
    - y_pred: Array probabilitas float [0.0, 1.0] atau array biner {0, 1}.
    - y_true: Array ground truth biner {0, 1}.
    - threshold: Ambang batas probabilitas untuk binerisasi (default 0.5).
    - ragu_mask: Boolean/biner array di mana True/1 menandakan piksel ragu (dieksklusi).
    - valid_mask: Boolean/biner array di mana False/0 menandakan piksel tidak valid/awan dingin (dieksklusi).

    Mengembalikan kamus metrik dengan penanganan jujur untuk hari tanpa asap.
    """
    if np is not None and isinstance(y_pred, np.ndarray):
        pred_arr = (y_pred >= threshold).astype(bool)
        true_arr = (y_true > 0).astype(bool)

        if pred_arr.shape != true_arr.shape:
            raise ValueError(f"Dimensi y_pred {pred_arr.shape} tidak cocok dengan y_true {true_arr.shape}")

        aktif = np.ones(pred_arr.shape, dtype=bool)

        if ragu_mask is not None:
            ragu_arr = (np.asarray(ragu_mask) > 0).astype(bool)
            aktif = aktif & (~ragu_arr)

        if valid_mask is not None:
            valid_arr = (np.asarray(valid_mask) > 0).astype(bool)
            aktif = aktif & valid_arr

        tp = int(np.sum(pred_arr & true_arr & aktif))
        fp = int(np.sum(pred_arr & (~true_arr) & aktif))
        tn = int(np.sum((~pred_arr) & (~true_arr) & aktif))
        fn = int(np.sum((~pred_arr) & true_arr & aktif))
        total_valid = int(np.sum(aktif))
    else:
        # Fallback larik 2D/1D murni Python
        def flatten(lst):
            res = []
            for item in lst:
                if isinstance(item, (list, tuple)):
                    res.extend(flatten(item))
                else:
                    res.append(item)
            return res

        pred_flat = [float(v) >= threshold for v in flatten(y_pred)]
        true_flat = [float(v) > 0 for v in flatten(y_true)]

        if len(pred_flat) != len(true_flat):
            raise ValueError("Panjang elemen y_pred tidak cocok dengan y_true")

        ragu_flat = [bool(v) for v in flatten(ragu_mask)] if ragu_mask is not None else [False] * len(pred_flat)
        valid_flat = [bool(v) for v in flatten(valid_mask)] if valid_mask is not None else [True] * len(pred_flat)

        tp, fp, tn, fn = 0, 0, 0, 0
        total_valid = 0
        for p, t, r, v in zip(pred_flat, true_flat, ragu_flat, valid_flat):
            if not v or r:
                continue
            total_valid += 1
            if p and t:
                tp += 1
            elif p and not t:
                fp += 1
            elif not p and not t:
                tn += 1
            elif not p and t:
                fn += 1

    ground_truth_positives = tp + fn
    pred_positives = tp + fp

    # Laju luas positif palsu (False Positive Area Rate)
    # Area positif prediksi yang salah dibagi total luas valid
    laju_fp = (fp / total_valid) if total_valid > 0 else 0.0

    # Evaluasi kondisi hari tanpa asap (Ground-Truth Positives == 0)
    if ground_truth_positives == 0:
        alasan = "Hari tanpa asap: ground-truth positif = 0. Metrik IoU, F1, recall, dan galat luas relatif tidak terdefinisi secara matematis (pembagian nol)."
        return {
            "iou": None,
            "f1": None,
            "presisi": 0.0 if pred_positives > 0 else 1.0,
            "recall": None,
            "galat_luas_relatif": None,
            "laju_luas_positif_palsu": laju_fp,
            "tp": tp,
            "fp": fp,
            "tn": tn,
            "fn": fn,
            "total_piksel_valid": total_valid,
            "is_hari_tanpa_asap": True,
            "alasan": alasan,
        }

    # Hari berasap (Ground-Truth Positives > 0)
    penyebut_iou = tp + fp + fn
    iou = (tp / penyebut_iou) if penyebut_iou > 0 else 0.0

    penyebut_f1 = (2 * tp) + fp + fn
    f1 = ((2 * tp) / penyebut_f1) if penyebut_f1 > 0 else 0.0

    presisi = (tp / pred_positives) if pred_positives > 0 else 0.0
    recall = (tp / ground_truth_positives) if ground_truth_positives > 0 else 0.0

    # Galat luas relatif: (Luas_Pred - Luas_True) / Luas_True
    galat_luas_relatif = (pred_positives - ground_truth_positives) / ground_truth_positives

    return {
        "iou": float(iou),
        "f1": float(f1),
        "presisi": float(presisi),
        "recall": float(recall),
        "galat_luas_relatif": float(galat_luas_relatif),
        "laju_luas_positif_palsu": float(laju_fp),
        "tp": tp,
        "fp": fp,
        "tn": tn,
        "fn": fn,
        "total_piksel_valid": total_valid,
        "is_hari_tanpa_asap": False,
        "alasan": None,
    }


def rakit_mosaik_adegan(
    patch_list: List[Dict[str, Any]],
    scene_shape: Tuple[int, int],
    default_fill: float = 0.0,
) -> Dict[str, Any]:
    """
    Merakit potongan (patch) tumpang tindih ke mosaik adegan penuh memakai offset baris/kolom.
    Daerah tumpang tindih dirata-ratakan nilai probabilitasnya untuk menghindari piksel ganda.

    Parameter:
    - patch_list: Daftar dict per patch:
        {
            "pred_prob": array 2D probabilitas float,
            "row_offset": int (baris awal di koordinat mosaik),
            "col_offset": int (kolom awal di koordinat mosaik),
            "true_label": array 2D opsional,
            "ragu_mask": array 2D opsional,
            "valid_mask": array 2D opsional
        }
    - scene_shape: Tuple (H_mosaik, W_mosaik).
    - default_fill: Nilai untuk area mosaik yang tidak tertutup oleh patch mana pun.

    Mengembalikan kamus:
    - "mosaik_prob": Array 2D probabilitas rata-rata adegan.
    - "count_map": Array 2D jumlah patch yang melingkupi tiap piksel.
    - "mosaik_true": Array 2D ground-truth (bila ada di patch).
    - "mosaik_ragu": Array 2D topeng ragu (True bila piksel ragu di patch mana pun).
    """
    h_scene, w_scene = scene_shape

    if np is not None:
        prob_sum = np.zeros((h_scene, w_scene), dtype=np.float64)
        count_map = np.zeros((h_scene, w_scene), dtype=np.int32)
        true_sum = np.zeros((h_scene, w_scene), dtype=np.float64)
        has_true = False
        ragu_map = np.zeros((h_scene, w_scene), dtype=bool)
        has_ragu = False

        for patch in patch_list:
            prob = np.asarray(patch["pred_prob"], dtype=np.float64)
            r = patch["row_offset"]
            c = patch["col_offset"]
            hp, wp = prob.shape

            r_end = min(r + hp, h_scene)
            c_end = min(c + wp, w_scene)
            sub_h = r_end - r
            sub_w = c_end - c

            if sub_h <= 0 or sub_w <= 0:
                continue

            prob_sum[r:r_end, c:c_end] += prob[:sub_h, :sub_w]
            count_map[r:r_end, c:c_end] += 1

            if "true_label" in patch and patch["true_label"] is not None:
                has_true = True
                t_arr = np.asarray(patch["true_label"], dtype=np.float64)
                true_sum[r:r_end, c:c_end] += t_arr[:sub_h, :sub_w]

            if "ragu_mask" in patch and patch["ragu_mask"] is not None:
                has_ragu = True
                ragu_arr = np.asarray(patch["ragu_mask"], dtype=bool)
                ragu_map[r:r_end, c:c_end] |= ragu_arr[:sub_h, :sub_w]

        mosaik_prob = np.where(count_map > 0, prob_sum / np.maximum(count_map, 1), default_fill)
        mosaik_true = np.where(count_map > 0, (true_sum / np.maximum(count_map, 1)) >= 0.5, False) if has_true else None
        mosaik_ragu = ragu_map if has_ragu else None

        return {
            "mosaik_prob": mosaik_prob,
            "count_map": count_map,
            "mosaik_true": mosaik_true,
            "mosaik_ragu": mosaik_ragu,
        }
    else:
        # Fallback matriks Python murni
        prob_sum = [[0.0] * w_scene for _ in range(h_scene)]
        count_map = [[0] * w_scene for _ in range(h_scene)]

        for patch in patch_list:
            prob = patch["pred_prob"]
            r = patch["row_offset"]
            c = patch["col_offset"]
            hp = len(prob)
            wp = len(prob[0]) if hp > 0 else 0

            for i in range(hp):
                ri = r + i
                if 0 <= ri < h_scene:
                    for j in range(wp):
                        cj = c + j
                        if 0 <= cj < w_scene:
                            prob_sum[ri][cj] += float(prob[i][j])
                            count_map[ri][cj] += 1

        mosaik_prob = [
            [
                (prob_sum[i][j] / count_map[i][j]) if count_map[i][j] > 0 else default_fill
                for j in range(w_scene)
            ]
            for i in range(h_scene)
        ]

        return {
            "mosaik_prob": mosaik_prob,
            "count_map": count_map,
            "mosaik_true": None,
            "mosaik_ragu": None,
        }


def _hitung_statistik(nilai_list: List[float]) -> Dict[str, Optional[float]]:
    """Menghitung rerata dan deviasi standar sampel secara objektif."""
    valid_vals = [v for v in nilai_list if v is not None and not (isinstance(v, float) and math.isnan(v))]
    if not valid_vals:
        return {"mean": None, "std": None, "n": 0}
    n = len(valid_vals)
    mean = sum(valid_vals) / n
    if n > 1:
        variance = sum((x - mean) ** 2 for x in valid_vals) / (n - 1)
        std = math.sqrt(variance)
    else:
        std = 0.0
    return {"mean": round(mean, 6), "std": round(std, 6), "n": n}


def rekap_metrik_per_seed(hasil_per_seed: Dict[Union[int, str], Dict[str, Any]]) -> Dict[str, Any]:
    """
    Melaporkan ringkasan metrik lintas beberapa seed acak (mean dan standard deviation)
    tanpa memilih angka tertinggi/terbaik secara sepihak.
    """
    kunci_metrik = ["iou", "f1", "presisi", "recall", "galat_luas_relatif", "laju_luas_positif_palsu"]
    rekap: Dict[str, Any] = {
        "jumlah_seed": len(hasil_per_seed),
        "detail_per_seed": hasil_per_seed,
        "ringkasan_statistik": {},
    }

    for k in kunci_metrik:
        vals = [hasil_per_seed[s].get(k) for s in hasil_per_seed]
        rekap["ringkasan_statistik"][k] = _hitung_statistik(vals)

    return rekap


def rekap_metrik_per_kejadian(hasil_per_kejadian: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    """
    Melaporkan metrik per kejadian (hari asap vs hari tanpa asap)
    dengan pemisahan kategori yang transparan dan jujur.
    """
    kejadian_berasap = {}
    kejadian_tanpa_asap = {}

    for event_id, res in hasil_per_kejadian.items():
        if res.get("is_hari_tanpa_asap", False):
            kejadian_tanpa_asap[event_id] = res
        else:
            kejadian_berasap[event_id] = res

    kunci_metrik = ["iou", "f1", "presisi", "recall", "galat_luas_relatif", "laju_luas_positif_palsu"]

    stat_berasap: Dict[str, Any] = {}
    for k in kunci_metrik:
        vals = [kejadian_berasap[ev].get(k) for ev in kejadian_berasap]
        stat_berasap[k] = _hitung_statistik(vals)

    stat_tanpa_asap: Dict[str, Any] = {
        "laju_luas_positif_palsu": _hitung_statistik([kejadian_tanpa_asap[ev].get("laju_luas_positif_palsu") for ev in kejadian_tanpa_asap]),
        "catatan": "IoU dan F1 bernilai None pada hari tanpa asap sesuai aturan integritas.",
    }

    return {
        "total_kejadian": len(hasil_per_kejadian),
        "jumlah_kejadian_berasap": len(kejadian_berasap),
        "jumlah_kejadian_tanpa_asap": len(kejadian_tanpa_asap),
        "statistik_kejadian_berasap": stat_berasap,
        "statistik_kejadian_tanpa_asap": stat_tanpa_asap,
        "detail_per_kejadian": hasil_per_kejadian,
    }
