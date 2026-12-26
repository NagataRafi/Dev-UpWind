# -*- coding: utf-8 -*-
"""
Evaluasi Skenario C2: zero-shot model U-Net 4-kelas milik rekan (EfficientNet-B4)
pada 18 patch berlabel Kalimantan Tengah (3 adegan pilot).

Tidak ada pelatihan dan tidak ada penyetelan ambang/varian pada data uji.
"""

import argparse
import io
import json
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import torch

from pilot.dataset import SCENES_PILOT, SLICES_KALTENG, render_himawari_rgb
from pilot.metrik import (
    evaluasi_mosaik_dua_skenario,
    rakit_mosaik_label_460x640,
    rakit_mosaik_prediksi_460x640,
)
from pipeline.config import get_data_dir

DEFAULT_CKPT_PATH = Path(r"D:\best_unet_smokeviz\best_unet_smokeviz")
_DATA_DIR = get_data_dir()
DEFAULT_LABEL_DIR = _DATA_DIR / "dataset_p3a_label_v1"
DEFAULT_FISIK_DIR = _DATA_DIR / "dataset_p3a_fisik_v3"
DEFAULT_RAW_OUT = _DATA_DIR / "laporan_lokal" / "c2" / "hasil_c2_model_rekan.json"


def muat_checkpoint_aman(checkpoint_path: Path = DEFAULT_CKPT_PATH) -> Dict[str, Any]:
    """
    Memuat checkpoint dengan `torch.load(..., map_location='cpu', weights_only=True)`.
    Mendukung berkas `.pt`/`.pth` maupun direktori hasil ekstraksi arsip zip PyTorch
    (dikemas di memori secara read-only tanpa mengubah sumber).
    """
    p = Path(checkpoint_path)
    if not p.exists():
        raise FileNotFoundError(f"Checkpoint tidak ditemukan: {p}")

    if p.is_file():
        return torch.load(str(p), map_location="cpu", weights_only=True)

    buf = io.BytesIO()
    prefix = p.name
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_STORED) as zf:
        for fp in sorted(p.rglob("*")):
            if fp.is_file():
                arcname = f"{prefix}/{fp.relative_to(p).as_posix()}"
                zf.writestr(arcname, fp.read_bytes())
    buf.seek(0)
    return torch.load(buf, map_location="cpu", weights_only=True)


def bangun_dan_muat_model_c2(ckpt: Dict[str, Any]) -> Tuple[torch.nn.Module, Dict[str, Any]]:
    """Membangun `smp.Unet(efficientnet-b4, in_channels=3, classes=4)` dan memuat bobot `strict=True`."""
    import segmentation_models_pytorch as smp

    model = smp.Unet(
        encoder_name="efficientnet-b4",
        encoder_weights=None,
        in_channels=3,
        classes=4,
        activation=None,
    )
    sd = ckpt.get("model_state_dict") or ckpt.get("state_dict") or ckpt
    incompatible = model.load_state_dict(sd, strict=True)
    model.eval()
    info = {
        "smp_version": getattr(smp, "__version__", "unknown"),
        "strict": True,
        "missing_keys": list(incompatible.missing_keys),
        "unexpected_keys": list(incompatible.unexpected_keys),
        "epoch": ckpt.get("epoch"),
        "encoder_name": ckpt.get("encoder_name"),
        "num_classes": ckpt.get("num_classes"),
        "class_names": ckpt.get("class_names"),
        "best_val_loss": ckpt.get("best_val_loss"),
    }
    return model, info


def konversi_logit_ke_varian_c2(logits: np.ndarray) -> Dict[str, Any]:
    """
    Mengonversi logit 4 kelas `(4, H, W)` menjadi dua varian prediksi biner:
    - `argmax_biner` (utama): `argmax` kelas 1, 2, 3 -> 1.0; kelas 0 -> 0.0.
    - `prob_asap` (sekunder): `P(1) + P(2) + P(3)` via softmax.
    Juga mengembalikan histogram piksel per kelas `0..3`.
    """
    arr = np.asarray(logits, dtype=np.float32)
    if arr.ndim == 4 and arr.shape[0] == 1:
        arr = arr[0]
    if arr.ndim != 3 or arr.shape[0] != 4:
        raise ValueError(f"Logits harus berbentuk (4, H, W), didapat {arr.shape}")

    pred_kelas = np.argmax(arr, axis=0).astype(np.uint8)
    argmax_biner = (pred_kelas >= 1).astype(np.float32)

    # Softmax stabil secara numerik
    shifted = arr - np.max(arr, axis=0, keepdims=True)
    exps = np.exp(shifted)
    probs = exps / np.sum(exps, axis=0, keepdims=True)
    prob_asap = (probs[1] + probs[2] + probs[3]).astype(np.float32)

    hist_kelas = {str(c): int(np.sum(pred_kelas == c)) for c in range(4)}
    return {
        "pred_kelas": pred_kelas,
        "argmax_biner": argmax_biner,
        "prob_asap": prob_asap,
        "hist_kelas": hist_kelas,
    }


def _sanitasi_adegan_negatif(metrik_dict: Dict[str, Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """Jika tidak ada piksel positif pada ground truth (`tp + fn == 0`), IoU/Dice/Recall tak terdefinisi."""
    out: Dict[str, Dict[str, Any]] = {}
    for sken_key, m in metrik_dict.items():
        m_copy = dict(m)
        if (m_copy.get("tp", 0) + m_copy.get("fn", 0)) == 0:
            m_copy["iou"] = None
            m_copy["dice"] = None
            m_copy["presisi"] = None
            m_copy["recall"] = None
            m_copy["adegan_negatif"] = True
        else:
            m_copy["adegan_negatif"] = False
        out[sken_key] = m_copy
    return out


def evaluasi_c2_pada_kalteng(
    model: torch.nn.Module,
    label_dir: Path = DEFAULT_LABEL_DIR,
    fisik_dir: Path = DEFAULT_FISIK_DIR,
) -> Dict[str, Any]:
    """Menjalankan inferensi C2 pada 18 patch Kalteng dan menghitung metrik mozaik (i) & (ii)."""
    hasil_adegan: Dict[str, Any] = {}

    for scene_id in SCENES_PILOT:
        argmax_patches: List[np.ndarray] = []
        prob_patches: List[np.ndarray] = []
        lbl_patches: List[np.ndarray] = []
        lb_patches: List[np.ndarray] = []
        hist_total = {"0": 0, "1": 0, "2": 0, "3": 0}

        for p_idx in range(len(SLICES_KALTENG)):
            pid = f"patch_{scene_id}_kalteng_p0{p_idx}"
            fisik_npz = np.load(Path(fisik_dir) / f"{pid}.npz")
            lbl_npz = np.load(Path(label_dir) / f"{pid}.npz")

            rgb = render_himawari_rgb(fisik_npz["features"], max_ref=0.75, gamma=1.2)
            x_tensor = torch.from_numpy(rgb).unsqueeze(0)
            with torch.no_grad():
                logits = model(x_tensor).squeeze(0).cpu().numpy()

            conv = konversi_logit_ke_varian_c2(logits)
            argmax_patches.append(conv["argmax_biner"])
            prob_patches.append(conv["prob_asap"])
            lbl_patches.append(lbl_npz["label"].astype(np.uint8))
            lb_patches.append(lbl_npz["luar_bingkai"].astype(np.uint8))
            for k in hist_total:
                hist_total[k] += conv["hist_kelas"][k]

        lbl_mosaic, lb_mosaic = rakit_mosaik_label_460x640(lbl_patches, lb_patches)
        argmax_mosaic = rakit_mosaik_prediksi_460x640(argmax_patches)
        prob_mosaic = rakit_mosaik_prediksi_460x640(prob_patches)

        metrik_argmax = _sanitasi_adegan_negatif(
            evaluasi_mosaik_dua_skenario(argmax_mosaic, lbl_mosaic, lb_mosaic, threshold=0.5)
        )
        metrik_prob = _sanitasi_adegan_negatif(
            evaluasi_mosaik_dua_skenario(prob_mosaic, lbl_mosaic, lb_mosaic, threshold=0.5)
        )

        total_px = sum(hist_total.values())
        hist_pct = {k: round(100.0 * v / total_px, 4) if total_px else 0.0 for k, v in hist_total.items()}

        hasil_adegan[scene_id] = {
            "hist_kelas_patch_sum": hist_total,
            "hist_kelas_pct": hist_pct,
            "varian_utama_argmax": metrik_argmax,
            "varian_sekunder_prob_gt_05": metrik_prob,
        }

    # Rata-rata lintas adegan (hanya adegan dengan IoU terdefinisi)
    ringkasan: Dict[str, Any] = {}
    for var_key in ("varian_utama_argmax", "varian_sekunder_prob_gt_05"):
        ringkasan[var_key] = {}
        for sken_key in ("skenario_i_ragu_bukan", "skenario_ii_ragu_diabaikan"):
            vals = {m: [] for m in ("iou", "dice", "presisi", "recall")}
            for sc in SCENES_PILOT:
                md = hasil_adegan[sc][var_key][sken_key]
                if md.get("iou") is not None:
                    for m in vals:
                        vals[m].append(float(md[m]))
            ringkasan[var_key][sken_key] = {
                f"{m}_mean": round(float(np.mean(v)), 6) if v else None for m, v in vals.items()
            }

    return {"per_adegan": hasil_adegan, "rata_rata": ringkasan}


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Evaluasi Skenario C2 zero-shot model rekan pada 18 patch Kalteng.")
    parser.add_argument("--ckpt", type=Path, default=DEFAULT_CKPT_PATH, help="Jalur checkpoint model rekan.")
    parser.add_argument("--label-dir", type=Path, default=DEFAULT_LABEL_DIR, help="Direktori dataset_p3a_label_v1.")
    parser.add_argument("--fisik-dir", type=Path, default=DEFAULT_FISIK_DIR, help="Direktori dataset_p3a_fisik_v3.")
    parser.add_argument("--out-json", type=Path, default=DEFAULT_RAW_OUT, help="Jalur JSON hasil mentah (di luar git).")
    args = parser.parse_args(argv)

    ckpt = muat_checkpoint_aman(args.ckpt)
    model, model_info = bangun_dan_muat_model_c2(ckpt)
    eval_res = evaluasi_c2_pada_kalteng(model, label_dir=args.label_dir, fisik_dir=args.fisik_dir)

    payload = {
        "skenario": "C2_zero_shot_model_rekan",
        "model_info": model_info,
        "praproses": {
            "komposit": "R=B03, G=B02, B=B01 (max_ref=0.75, gamma=1.2) [Asumsi]",
            "patch_size": [256, 256],
        },
        **eval_res,
    }
    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Evaluasi C2 selesai. Hasil mentah disimpan ke: {args.out_json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
