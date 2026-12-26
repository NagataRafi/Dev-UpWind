# -*- coding: utf-8 -*-
"""Skrip QC anotasi S1: statistik piksel per kelas, berkas kosong, dan tumpang tindih awan dingin.

Memakai ulang validasi geometri & rasterisasi dari eval/validasi_anotasi.py dan eval/konsensus.py.
Tidak mengubah berkas anotasi asli. Menyimpan laporan JSON & CSV ke D:\\upwind_data\\...
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))
from eval.kesepakatan_anotasi import UKURAN_GRID_WILAYAH, validasi_berkas_geojson  # noqa: E402
from eval.konsensus import muat_mask_pasti_dan_ragu  # noqa: E402
from eval.validasi_anotasi import baca_pgw, raster_geometri  # noqa: E402
from pipeline.config import get_data_dir  # noqa: E402


def _muat_awan_dingin_dari_folder(folder_adegan: Path, tinggi: int, lebar: int) -> Optional[np.ndarray]:
    p = folder_adegan / "awan_dingin.png"
    if not p.is_file():
        return None
    arr = np.asarray(Image.open(p).convert("L"))
    if arr.shape != (tinggi, lebar):
        return None
    return arr > 127


def periksa_satu_adegan_geojson(
    geojson_path: Path,
    pgw: List[float],
    region: str,
    scene_id: str,
    cold_mask: Optional[np.ndarray] = None,
    max_cold_pct: float = 1.0,
    max_cold_px: int = 20,
) -> Dict[str, Any]:
    """Periksa satu berkas GeoJSON hasil anotasi dan hitung bendera QC."""
    lebar, tinggi = UKURAN_GRID_WILAYAH[region]
    val = validasi_berkas_geojson(geojson_path, pgw, lebar, tinggi)
    data = json.loads(geojson_path.read_text(encoding="utf-8"))
    features = data.get("features", [])

    mask_pekat = np.zeros((tinggi, lebar), dtype=bool)
    mask_tipis = np.zeros((tinggi, lebar), dtype=bool)
    mask_pasti, mask_ragu = muat_mask_pasti_dan_ragu(data, pgw, lebar=lebar, tinggi=tinggi)
    ragu_null = 0
    for ft in features:
        props = ft.get("properties") or {}
        if "ragu" not in props or props.get("ragu") is None:
            ragu_null += 1
        geom = ft.get("geometry")
        if not geom:
            continue
        m = raster_geometri(geom, pgw, lebar, tinggi)
        cls_id = props.get("id")
        if cls_id in (1, "1"):
            mask_pekat |= m
        elif cls_id in (2, "2"):
            mask_tipis |= m

    n_tot = int(tinggi * lebar)
    n_pasti = int(mask_pasti.sum())
    n_ragu = int(mask_ragu.sum())
    n_bukan = int((~(mask_pasti | mask_ragu)).sum())
    n_cold_overlap = None
    cold_overlap_pct = None
    peringatan: List[str] = []

    if len(features) == 0:
        status_kosong = "negatif_terkonfirmasi"
    else:
        status_kosong = "positif_berisi_poligon"
    if not val["valid_keseluruhan"]:
        peringatan.append("geometri_atau_crs_atau_ukuran_poligon_bermasalah")
    if ragu_null > 0:
        peringatan.append(f"properti_ragu_kosong_pada_{ragu_null}_fitur")

    if cold_mask is not None:
        cm = np.asarray(cold_mask, dtype=bool)
        if cm.shape != (tinggi, lebar):
            raise ValueError(f"Bentuk awan_dingin {cm.shape} != {(tinggi, lebar)}")
        n_cold_overlap = int((mask_pasti & cm).sum())
        cold_overlap_pct = (n_cold_overlap / n_pasti * 100.0) if n_pasti > 0 else 0.0
        if (cold_overlap_pct > max_cold_pct) or (n_cold_overlap > max_cold_px):
            peringatan.append(
                f"tumpang_tindih_awan_dingin_tinggi: {n_cold_overlap} px ({cold_overlap_pct:.2f}% dari asap pasti)"
            )

    return {
        "scene_id": scene_id,
        "region": region,
        "berkas": geojson_path.name,
        "status_adegan": status_kosong,
        "jumlah_fitur": len(features),
        "ragu_null_fitur": ragu_null,
        "piksel_total": n_tot,
        "piksel_asap_pasti": n_pasti,
        "piksel_ragu": n_ragu,
        "piksel_bukan_asap": n_bukan,
        "piksel_id1_pekat_mentah": int(mask_pekat.sum()),
        "piksel_id2_tipis_mentah": int(mask_tipis.sum()),
        "tumpang_tindih_awan_dingin_px": n_cold_overlap,
        "tumpang_tindih_awan_dingin_pct_asap": round(cold_overlap_pct, 3) if cold_overlap_pct is not None else None,
        "valid_format": bool(val["valid_keseluruhan"]),
        "peringatan": peringatan,
    }


def jalankan_qc_paket(
    paket_dir: Path,
    max_cold_pct: float = 1.0,
    max_cold_px: int = 20,
    out_json: Optional[Path] = None,
    out_csv: Optional[Path] = None,
) -> Dict[str, Any]:
    """Pindai struktur <paket_dir>/<region>/<scene_id>/ dan jalankan QC read-only."""
    baris: List[Dict[str, Any]] = []
    for region in ("kalteng", "riau"):
        reg_dir = paket_dir / region
        if not reg_dir.is_dir():
            continue
        lebar, tinggi = UKURAN_GRID_WILAYAH[region]
        for s_dir in sorted(p for p in reg_dir.iterdir() if p.is_dir()):
            sid = s_dir.name
            pgw_p = s_dir / "rgb.pgw"
            if not pgw_p.is_file():
                baris.append({
                    "scene_id": sid, "region": region, "berkas": None,
                    "status_adegan": "pgw_hilang", "peringatan": ["rgb.pgw_tidak_ditemukan"],
                })
                continue
            pgw = baca_pgw(str(pgw_p))
            cold = _muat_awan_dingin_dari_folder(s_dir, tinggi, lebar)
            geojsons = sorted(
                p for p in s_dir.glob("*.geojson")
                if not p.name.lower().startswith("template_")
            )
            if not geojsons:
                baris.append({
                    "scene_id": sid, "region": region, "berkas": None,
                    "status_adegan": "belum_dianotasi_hilang", "peringatan": ["geojson_hasil_belum_ada"],
                })
                continue
            for gp in geojsons:
                baris.append(periksa_satu_adegan_geojson(
                    gp, pgw, region, sid, cold_mask=cold,
                    max_cold_pct=max_cold_pct, max_cold_px=max_cold_px,
                ))

    ringkasan = {
        "ambang_peringatan_awan_dingin_pct": max_cold_pct,
        "ambang_peringatan_awan_dingin_px": max_cold_px,
        "total_entri": len(baris),
        "jumlah_berperingatan": sum(1 for r in baris if r.get("peringatan")),
        "jumlah_kosong_negatif": sum(1 for r in baris if r.get("status_adegan") == "negatif_terkonfirmasi"),
        "hasil": baris,
    }
    if out_json is not None:
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(ringkasan, indent=2, ensure_ascii=False), encoding="utf-8")
    if out_csv is not None and baris:
        out_csv.parent.mkdir(parents=True, exist_ok=True)
        keys = sorted({k for r in baris for k in r.keys()})
        with out_csv.open("w", newline="", encoding="utf-8") as f:
            wr = csv.DictWriter(f, fieldnames=keys)
            wr.writeheader()
            for r in baris:
                row = dict(r)
                if isinstance(row.get("peringatan"), list):
                    row["peringatan"] = "; ".join(row["peringatan"])
                wr.writerow(row)
    return ringkasan


def main() -> None:
    parser = argparse.ArgumentParser(description="QC anotasi S1 (read-only).")
    parser.add_argument("--paket", required=True, help="Akar paket anotasi (<paket>/<region>/<scene_id>/).")
    parser.add_argument("--max-cold-pct", type=float, default=1.0)
    parser.add_argument("--max-cold-px", type=int, default=20)
    parser.add_argument("--out", default=str(get_data_dir() / "laporan_lokal" / "segmentasi_s1" / "qc_anotasi.json"))
    args = parser.parse_args()
    out_j = Path(args.out)
    out_c = out_j.with_suffix(".csv")
    res = jalankan_qc_paket(Path(args.paket), args.max_cold_pct, args.max_cold_px, out_j, out_c)
    print(json.dumps({k: v for k, v in res.items() if k != "hasil"}, indent=2, ensure_ascii=False))
    print(f"Laporan disimpan ke: {out_j} & {out_c}")


if __name__ == "__main__":
    main()
