# -*- coding: utf-8 -*-
"""Pembanding validasi N peninjau terhadap usulan agen: statistik poligon, IoU, Cohen's & Fleiss' kappa."""
from __future__ import annotations

import argparse
import json
import sys
from itertools import combinations
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "pipeline"))
sys.path.insert(0, str(REPO_ROOT / "scripts" / "segmentasi_s1"))

from eval.validasi_anotasi import raster_geometri  # noqa: E402
from banding_pilot_anotasi_v2b import _iou, _kappa_kecuali_tidak_yakin, pgw_dari_kotak  # noqa: E402


def hitung_fleiss_kappa(counts_nk: np.ndarray) -> Optional[float]:
    """Hitung Fleiss' kappa dari matriks hitungan [N_item, K_kelas] dengan jumlah penilai konstan n."""
    mat = np.asarray(counts_nk, dtype=np.float64)
    if mat.ndim != 2 or mat.shape[0] == 0 or mat.shape[1] < 2:
        return None
    row_sums = mat.sum(axis=1)
    n_raters = row_sums[0]
    if n_raters < 2 or not np.allclose(row_sums, n_raters):
        return None
    N = mat.shape[0]
    p_j = mat.sum(axis=0) / (N * n_raters)
    p_e = float(np.sum(p_j * p_j))
    p_i = (np.sum(mat * mat, axis=1) - n_raters) / (n_raters * (n_raters - 1.0))
    p_bar = float(np.mean(p_i))
    if p_e >= 1.0 - 1e-12:
        return None
    return float((p_bar - p_e) / (1.0 - p_e))


def raster_validasi_manusia(geojson_path: Path, region: str) -> Tuple[np.ndarray, np.ndarray, Dict[str, int]]:
    """Rasterisasi hasil koreksi peninjau (mengabaikan status_poligon='dihapus') & hitung statistik status."""
    pgw, w, h = pgw_dari_kotak(region)
    mask_j = np.zeros((h, w), dtype=bool)
    mask_ty = np.zeros((h, w), dtype=bool)
    stats = {"diterima": 0, "diubah": 0, "dihapus": 0, "ditambah": 0, "lain": 0}
    data = json.loads(geojson_path.read_text(encoding="utf-8"))
    for ft in data.get("features", []):
        props = ft.get("properties") or {}
        st = str(props.get("status_poligon", "")).strip().lower()
        if st in stats:
            stats[st] += 1
        else:
            stats["lain"] += 1
        if st == "dihapus":
            continue  # tidak masuk masker akhir peninjau
        geom = ft.get("geometry")
        if not geom:
            continue
        m = raster_geometri(geom, pgw, w, h)
        kl = str(props.get("kelas", "")).strip().lower()
        if kl == "jelas":
            mask_j |= m
        elif kl == "tidak_yakin":
            mask_ty |= m
    return mask_j, mask_ty, stats


def raster_agen(geojson_path: Path, region: str) -> Tuple[np.ndarray, np.ndarray]:
    pgw, w, h = pgw_dari_kotak(region)
    mask_j = np.zeros((h, w), dtype=bool)
    mask_ty = np.zeros((h, w), dtype=bool)
    data = json.loads(geojson_path.read_text(encoding="utf-8"))
    for ft in data.get("features", []):
        geom = ft.get("geometry")
        if not geom:
            continue
        kl = str((ft.get("properties") or {}).get("kelas", "")).strip().lower()
        m = raster_geometri(geom, pgw, w, h)
        if kl == "jelas":
            mask_j |= m
        elif kl == "tidak_yakin":
            mask_ty |= m
    return mask_j, mask_ty


def banding_n_peninjau(
    agen_dir: Path,
    validasi_dir: Path,
    peninjau_list: Sequence[str],
    scene_region_map: Dict[str, str],
) -> Dict[str, Any]:
    """Bandingkan usulan agen dan N peninjau manusia (IoU/kappa manusia-manusia, agen-manusia, Fleiss kappa)."""
    per_adegan: List[Dict[str, Any]] = []
    agg_status: Dict[str, Dict[str, int]] = {
        pj: {"diterima": 0, "diubah": 0, "dihapus": 0, "ditambah": 0, "lain": 0}
        for pj in peninjau_list
    }
    hh_ious: List[float] = []
    hh_kappas: List[float] = []
    ah_ious: List[float] = []
    ah_kappas: List[float] = []
    fk_list: List[float] = []

    for sid, reg in sorted(scene_region_map.items()):
        ag_p = agen_dir / sid / f"anotasi_agen_{sid}.geojson"
        if not ag_p.is_file():
            continue
        ag_j, ag_ty = raster_agen(ag_p, reg)
        hum: Dict[str, Tuple[np.ndarray, np.ndarray]] = {}
        st_scene: Dict[str, Dict[str, int]] = {}
        for pj in peninjau_list:
            vp = validasi_dir / f"peninjau_{pj}" / sid / f"validasi_{pj}_{sid}.geojson"
            if not vp.is_file():
                continue
            hj, hty, st = raster_validasi_manusia(vp, reg)
            hum[pj] = (hj, hty)
            st_scene[pj] = st
            for k in agg_status[pj]:
                agg_status[pj][k] += st[k]

        if not hum:
            continue

        ah_pairs: Dict[str, Any] = {}
        for pj, (hj, hty) in hum.items():
            iu = _iou(ag_j, hj)
            iu2 = _iou(ag_j | ag_ty, hj | hty)
            kp = _kappa_kecuali_tidak_yakin(ag_j, ag_ty, hj, hty)
            ah_pairs[f"agen_vs_{pj}"] = {
                "iou_i_jelas": round(iu, 4) if iu is not None else None,
                "iou_ii_jelas_ty": round(iu2, 4) if iu2 is not None else None,
                "kappa_tanpa_ty": round(kp, 4) if kp is not None else None,
            }
            if iu is not None:
                ah_ious.append(iu)
            if kp is not None:
                ah_kappas.append(kp)

        hh_pairs: Dict[str, Any] = {}
        for p1, p2 in combinations(sorted(hum.keys()), 2):
            iu = _iou(hum[p1][0], hum[p2][0])
            iu2 = _iou(hum[p1][0] | hum[p1][1], hum[p2][0] | hum[p2][1])
            kp = _kappa_kecuali_tidak_yakin(hum[p1][0], hum[p1][1], hum[p2][0], hum[p2][1])
            hh_pairs[f"{p1}_vs_{p2}"] = {
                "iou_i_jelas": round(iu, 4) if iu is not None else None,
                "iou_ii_jelas_ty": round(iu2, 4) if iu2 is not None else None,
                "kappa_tanpa_ty": round(kp, 4) if kp is not None else None,
            }
            if iu is not None:
                hh_ious.append(iu)
            if kp is not None:
                hh_kappas.append(kp)

        fk_scene = None
        if len(hum) >= 2:
            # 3 kelas: 0=tidak_ada, 1=jelas, 2=tidak_yakin (tanpa tumpang tindih: jelas mengalahkan tidak_yakin)
            r_list = []
            for pj in sorted(hum.keys()):
                hj, hty = hum[pj]
                cls = np.zeros(hj.size, dtype=np.int8)
                cls[hty.ravel()] = 2
                cls[hj.ravel()] = 1
                r_list.append(cls)
            stacked = np.stack(r_list, axis=0)
            counts = np.stack([(stacked == c).sum(axis=0) for c in (0, 1, 2)], axis=1)
            fk_scene = hitung_fleiss_kappa(counts)
            if fk_scene is not None:
                fk_list.append(fk_scene)

        per_adegan.append({
            "scene_id": sid,
            "region": reg,
            "status_poligon": st_scene,
            "agen_vs_manusia": ah_pairs,
            "manusia_vs_manusia": hh_pairs,
            "fleiss_kappa_3kelas": round(fk_scene, 4) if fk_scene is not None else None,
        })

    def _m(v: List[float]) -> Optional[float]:
        return round(float(np.mean(v)), 4) if v else None

    return {
        "n_adegan": len(per_adegan),
        "statistik_per_peninjau": agg_status,
        "ringkasan": {
            "rerata_iou_i_agen_manusia": _m(ah_ious),
            "rerata_kappa_agen_manusia": _m(ah_kappas),
            "rerata_iou_i_manusia_manusia": _m(hh_ious),
            "rerata_kappa_manusia_manusia": _m(hh_kappas),
            "rerata_fleiss_kappa_3kelas": _m(fk_list),
        },
        "per_adegan": per_adegan,
        "catatan_bias": "Peninjau melihat usulan agen yang sama sehingga kesepakatan manusia-manusia mengandung bias penjangkaran (anchoring); bukan IAA independen buta.",
    }


def banding_uji_blind_50(
    paket_uji_root: Path,
    tabel_penugasan_json: Path,
    agen_tersegel_dir: Optional[Path],
    scene_region_map: Dict[str, str],
) -> Dict[str, Any]:
    """Evaluasi pasca-anotasi set uji blind 50 (manusia A vs R, agen vs manusia, & FP negatif).

    Catatan: usulan agen tersegel (25 adegan gel1) HANYA dibaca di sini setelah anotasi
    manusia selesai, tidak pernah dipakai sebagai label set uji.
    """
    tbl = json.loads(tabel_penugasan_json.read_text(encoding="utf-8"))
    rekan_map: Dict[str, List[str]] = tbl["rekan"]
    scene_to_rekan: Dict[str, str] = {sid: r for r, sids in rekan_map.items() for sid in sids}

    baris: List[Dict[str, Any]] = []
    ar_ious: List[float] = []
    ar_kappas: List[float] = []
    ag_a_ious: List[float] = []
    ag_a_kappas: List[float] = []
    ag_fp_neg: List[Dict[str, Any]] = []
    r_fp_neg: List[Dict[str, Any]] = []

    for sid, reg in sorted(scene_region_map.items()):
        rekan = scene_to_rekan.get(sid)
        pa = paket_uji_root / "penanda_A" / sid / f"anotasi_{sid}.geojson"
        pr = (paket_uji_root / f"penanda_{rekan}" / sid / f"anotasi_{sid}.geojson") if rekan else None
        if not pa.is_file() or pr is None or not pr.is_file():
            continue
        aj, aty = raster_agen(pa, reg)
        rj, rty = raster_agen(pr, reg)
        n_grid = int(aj.size)

        iou_ar_i = _iou(aj, rj)
        iou_ar_ii = _iou(aj | aty, rj | rty)
        kap_ar = _kappa_kecuali_tidak_yakin(aj, aty, rj, rty)
        if iou_ar_i is not None:
            ar_ious.append(iou_ar_i)
        if kap_ar is not None:
            ar_kappas.append(kap_ar)

        # Negatif menurut A (0 px jelas & 0 px tidak_yakin): hitung luas FP rekan R terhadap A
        is_neg_a = (int(np.sum(aj)) == 0 and int(np.sum(aty)) == 0)
        is_neg_ar = is_neg_a and (int(np.sum(rj)) == 0 and int(np.sum(rty)) == 0)
        r_fp_px = int(np.sum(rj & (~aj) & (~aty))) if is_neg_a else None
        if is_neg_a and r_fp_px is not None:
            r_fp_neg.append({"scene_id": sid, "rekan": rekan, "fp_px": r_fp_px, "fp_pct_grid": round(100.0 * r_fp_px / n_grid, 3)})

        ag_info = None
        if agen_tersegel_dir is not None:
            ag_p = agen_tersegel_dir / sid / f"anotasi_agen_{sid}.geojson"
            if ag_p.is_file():
                gj, gty = raster_agen(ag_p, reg)
                iu_ga = _iou(gj, aj)
                iu_gr = _iou(gj, rj)
                kp_ga = _kappa_kecuali_tidak_yakin(gj, gty, aj, aty)
                if iu_ga is not None:
                    ag_a_ious.append(iu_ga)
                if kp_ga is not None:
                    ag_a_kappas.append(kp_ga)
                ag_fp_px = int(np.sum(gj)) if is_neg_ar else None
                ag_fp_ty_px = int(np.sum(gj | gty)) if is_neg_ar else None
                if is_neg_ar and ag_fp_px is not None:
                    ag_fp_neg.append({
                        "scene_id": sid,
                        "fp_jelas_px": ag_fp_px,
                        "fp_jelas_pct_grid": round(100.0 * ag_fp_px / n_grid, 3),
                        "fp_union_ty_px": ag_fp_ty_px,
                    })
                ag_info = {
                    "iou_i_agen_vs_A": round(iu_ga, 4) if iu_ga is not None else None,
                    "iou_i_agen_vs_R": round(iu_gr, 4) if iu_gr is not None else None,
                    "kappa_agen_vs_A": round(kp_ga, 4) if kp_ga is not None else None,
                    "fp_jelas_px_pada_negatif_AR": ag_fp_px,
                }

        baris.append({
            "scene_id": sid,
            "region": reg,
            "rekan": rekan,
            "px_A_jelas": int(np.sum(aj)),
            "px_A_ty": int(np.sum(aty)),
            "px_R_jelas": int(np.sum(rj)),
            "px_R_ty": int(np.sum(rty)),
            "iou_i_A_vs_R": round(iou_ar_i, 4) if iou_ar_i is not None else None,
            "iou_ii_A_vs_R": round(iou_ar_ii, 4) if iou_ar_ii is not None else None,
            "kappa_A_vs_R": round(kap_ar, 4) if kap_ar is not None else None,
            "fp_R_vs_A_negatif_px": r_fp_px,
            "agen_tersegel": ag_info,
        })

    def _m(v: List[float]) -> Optional[float]:
        return round(float(np.mean(v)), 4) if v else None

    return {
        "mode": "evaluasi_uji_blind_50_independen",
        "n_adegan_berpasangan": len(baris),
        "ringkasan": {
            "rerata_iou_i_manusia_A_vs_R": _m(ar_ious),
            "rerata_kappa_manusia_A_vs_R": _m(ar_kappas),
            "rerata_iou_i_agen_vs_A": _m(ag_a_ious),
            "rerata_kappa_agen_vs_A": _m(ag_a_kappas),
            "n_negatif_A_cek_FP_R": len(r_fp_neg),
            "n_negatif_AR_cek_FP_agen": len(ag_fp_neg),
        },
        "fp_R_pada_negatif_A": r_fp_neg,
        "fp_agen_pada_negatif_AR": ag_fp_neg,
        "per_adegan": baris,
        "catatan": "Anotasi manusia A dan R1..R5 dikerjakan independen dari nol tanpa usulan agen; usulan agen tersegel hanya dibandingkan pasca-anotasi dan tidak dipakai sebagai label uji.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Hitung metrik validasi N peninjau atau uji blind 50.")
    parser.add_argument("--mode", choices=["latih_val", "uji_blind_50"], default="latih_val")
    parser.add_argument("--agen-dir", default="")
    parser.add_argument("--validasi-dir", default="")
    parser.add_argument("--paket-uji", default="")
    parser.add_argument("--tabel-penugasan", default="")
    parser.add_argument("--agen-tersegel-dir", default="")
    parser.add_argument("--peninjau", nargs="+", default=["R1", "R2"])
    parser.add_argument("--daftar-json", required=True)
    parser.add_argument("--out-json", default="")
    args = parser.parse_args()
    items = json.loads(Path(args.daftar_json).read_text(encoding="utf-8")).get("adegan", [])
    rmap = {x["scene_id"]: x["region"] for x in items}
    if args.mode == "uji_blind_50":
        res = banding_uji_blind_50(
            Path(args.paket_uji),
            Path(args.tabel_penugasan),
            Path(args.agen_tersegel_dir) if args.agen_tersegel_dir else None,
            rmap,
        )
    else:
        res = banding_n_peninjau(Path(args.agen_dir), Path(args.validasi_dir), args.peninjau, rmap)
    if args.out_json:
        Path(args.out_json).write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
