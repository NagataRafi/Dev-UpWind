# -*- coding: utf-8 -*-
"""Skrip pembanding pilot anotasi buta v2b (TIDAK menimpa alat lama).

Menghitung per adegan & per pasangan penanda:
- (i)   IoU kelas `jelas` saja
- (ii)  IoU gabungan `jelas` + `tidak_yakin`
- (iii) Cohen's kappa piksel dengan piksel `tidak_yakin` (di salah satu penanda) dikeluarkan
Ringkasan per kondisi (`lama` vs `v2b`) dan perbandingan indikatif dengan Gelombang-2 (PR #61 / v0.122 & kurasi v3 / v0.125).
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "pipeline"))
sys.path.insert(0, str(REPO_ROOT / "scripts" / "segmentasi_s1"))

from eval.validasi_anotasi import raster_geometri  # noqa: E402
from pembuat_dataset import KOTAK_GRID  # noqa: E402
from siapkan_pilot_anotasi_v2b import ADEGAN_PILOT_V2B, DEFAULT_OUT_ROOT, penugasan_kondisi_penanda  # noqa: E402

# Rujukan historis Gelombang-2 (diverifikasi dari Changelog.md v0.122 / PR #61 & v0.125 / docs/laporan/2026-12-12_kurasi-anotasi-g2.md)
RUJUKAN_GELOMBANG2 = {
    "pr61_v2_mentah": {
        "sumber": "PR #61 / Changelog v0.122 (3 adegan positif mentah)",
        "iou_rata": 0.1951,
        "dice_rata": 0.2671,
        "kappa_rata": 0.2250,
    },
    "v3_kurasi": {
        "sumber": "Changelog v0.125 / 2026-12-12_kurasi-anotasi-g2.md (2 adegan positif kurasi: kalteng_2019-09-24 & kalteng_2023-10-02)",
        "iou_2019_09_24": 0.8174,
        "iou_2023_10_02": 0.5276,
        "iou_rata": 0.6725,
        "kappa_rata": 0.7782,
    },
    "catatan": "Adegan, wilayah, dan jumlah penanda berbeda — perbandingan HANYA indikatif (n adegan kecil; tanpa kesimpulan statistik berlebihan).",
}


def pgw_dari_kotak(region: str) -> Tuple[List[float], int, int]:
    g = KOTAK_GRID[region]
    ltu, lsl, lob, lot = g["bbox"]
    h, w = g["grid_shape"]
    dx = (lot - lob) / float(w)
    dy = (ltu - lsl) / float(h)
    return [dx, 0.0, 0.0, -dy, lob + 0.5 * dx, ltu - 0.5 * dy], w, h


def raster_kelas_pilot(geojson_path: Path, region: str) -> Tuple[np.ndarray, np.ndarray]:
    """Kembalikan (mask_jelas, mask_tidak_yakin) boolean (H, W) dari GeoJSON kelas jelas|tidak_yakin."""
    pgw, w, h = pgw_dari_kotak(region)
    mask_jelas = np.zeros((h, w), dtype=bool)
    mask_ty = np.zeros((h, w), dtype=bool)
    if not geojson_path.is_file():
        raise FileNotFoundError(f"GeoJSON tidak ditemukan: {geojson_path}")
    data = json.loads(geojson_path.read_text(encoding="utf-8"))
    for ft in data.get("features", []):
        geom = ft.get("geometry")
        if not geom:
            continue
        props = ft.get("properties") or {}
        kelas = str(props.get("kelas", "")).strip().lower()
        m = raster_geometri(geom, pgw, w, h)
        if kelas == "jelas":
            mask_jelas |= m
        elif kelas == "tidak_yakin":
            mask_ty |= m
        else:
            raise ValueError(f"Nilai atribut kelas tak dikenal pada {geojson_path.name}: {kelas!r} (wajib: 'jelas' atau 'tidak_yakin')")
    return mask_jelas, mask_ty


def _iou(a: np.ndarray, b: np.ndarray) -> Optional[float]:
    union = int(np.sum(a | b))
    if union == 0:
        return None
    return float(np.sum(a & b)) / float(union)


def _kappa_kecuali_tidak_yakin(
    j1: np.ndarray, ty1: np.ndarray,
    j2: np.ndarray, ty2: np.ndarray,
) -> Optional[float]:
    valid = ~(ty1 | ty2)
    n = int(np.sum(valid))
    if n == 0:
        return None
    a = j1[valid]
    b = j2[valid]
    tp = int(np.sum(a & b))
    tn = int(np.sum((~a) & (~b)))
    fp = int(np.sum((~a) & b))
    fn = int(np.sum(a & (~b)))
    po = (tp + tn) / float(n)
    pa1 = (tp + fn) / float(n)
    pb1 = (tp + fp) / float(n)
    pe = pa1 * pb1 + (1.0 - pa1) * (1.0 - pb1)
    if pe >= 1.0 - 1e-12:
        return None
    return float((po - pe) / (1.0 - pe))


def banding_satu_pasangan(
    j1: np.ndarray, ty1: np.ndarray,
    j2: np.ndarray, ty2: np.ndarray,
) -> Dict[str, Any]:
    """Hitung metrik (i) jelas, (ii) jelas+tidak_yakin, (iii) kappa tanpa tidak_yakin."""
    iou_i = _iou(j1, j2)
    iou_ii = _iou(j1 | ty1, j2 | ty2)
    kappa = _kappa_kecuali_tidak_yakin(j1, ty1, j2, ty2)
    return {
        "px_jelas_1": int(np.sum(j1)),
        "px_ty_1": int(np.sum(ty1)),
        "px_jelas_2": int(np.sum(j2)),
        "px_ty_2": int(np.sum(ty2)),
        "px_dikeluarkan_ty": int(np.sum(ty1 | ty2)),
        "iou_i_jelas": round(iou_i, 4) if iou_i is not None else None,
        "iou_ii_jelas_plus_ty": round(iou_ii, 4) if iou_ii is not None else None,
        "kappa_tanpa_ty": round(kappa, 4) if kappa is not None else None,
    }


def _ringkas_kondisi(baris: Sequence[Dict[str, Any]], kondisi: str) -> Dict[str, Any]:
    sub = [b for b in baris if b.get("kondisi_pasangan") == kondisi]
    def _mean(key: str) -> Optional[float]:
        vals = [b[key] for b in sub if b.get(key) is not None]
        return round(float(np.mean(vals)), 4) if vals else None
    def _cnt(key: str) -> int:
        return sum(1 for b in sub if b.get(key) is not None)
    return {
        "n_baris": len(sub),
        "n_iou_i_terdefinisi": _cnt("iou_i_jelas"),
        "rerata_iou_i_jelas": _mean("iou_i_jelas"),
        "n_iou_ii_terdefinisi": _cnt("iou_ii_jelas_plus_ty"),
        "rerata_iou_ii_jelas_plus_ty": _mean("iou_ii_jelas_plus_ty"),
        "n_kappa_terdefinisi": _cnt("kappa_tanpa_ty"),
        "rerata_kappa_tanpa_ty": _mean("kappa_tanpa_ty"),
    }


def evaluasi_pilot_v2b(
    paket_root: Path = DEFAULT_OUT_ROOT,
    pasangan_utama: Sequence[Tuple[str, str]] = (("A", "B"), ("C", "D")),
    sertakan_e: bool = True,
) -> Dict[str, Any]:
    matriks = penugasan_kondisi_penanda()
    pasangan_uji = list(pasangan_utama)
    if sertakan_e:
        pasangan_uji.extend([("A", "E"), ("B", "E"), ("C", "E"), ("D", "E")])

    baris_utama: List[Dict[str, Any]] = []
    baris_lintas_e: List[Dict[str, Any]] = []

    for sc in ADEGAN_PILOT_V2B:
        sid = sc["scene_id"]
        reg = sc["region"]
        cache_m: Dict[str, Tuple[np.ndarray, np.ndarray]] = {}
        for p in ("A", "B", "C", "D", "E"):
            gp = paket_root / f"penanda_{p}" / sid / f"anotasi_{sid}.geojson"
            if gp.is_file():
                cache_m[p] = raster_kelas_pilot(gp, reg)
        for p1, p2 in pasangan_uji:
            if p1 not in cache_m or p2 not in cache_m:
                continue
            met = banding_satu_pasangan(*cache_m[p1], *cache_m[p2])
            k1 = matriks[p1][sid]
            k2 = matriks[p2][sid]
            kond_pas = k1 if k1 == k2 else f"{k1}_vs_{k2}"
            rec = {"scene_id": sid, "pasangan": f"{p1}_vs_{p2}", "kondisi_1": k1, "kondisi_2": k2, "kondisi_pasangan": kond_pas, **met}
            if (p1, p2) in pasangan_utama:
                baris_utama.append(rec)
            else:
                baris_lintas_e.append(rec)

    return {
        "pasangan_utama": baris_utama,
        "pasangan_lintas_E": baris_lintas_e,
        "ringkasan_kondisi_pasangan_utama": {
            "lama": _ringkas_kondisi(baris_utama, "lama"),
            "v2b": _ringkas_kondisi(baris_utama, "v2b"),
        },
        "rujukan_gelombang2": RUJUKAN_GELOMBANG2,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Pembanding kesepakatan pilot anotasi buta v2b.")
    parser.add_argument("--paket", default=str(DEFAULT_OUT_ROOT))
    parser.add_argument("--out-json", default="")
    parser.add_argument("--out-csv", default="")
    args = parser.parse_args()

    res = evaluasi_pilot_v2b(Path(args.paket))
    if args.out_json:
        Path(args.out_json).write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    if args.out_csv:
        all_rows = res["pasangan_utama"] + res["pasangan_lintas_E"]
        if all_rows:
            with Path(args.out_csv).open("w", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, fieldnames=list(all_rows[0].keys()))
                w.writeheader()
                w.writerows(all_rows)
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
