# -*- coding: utf-8 -*-
"""Skrip kesepakatan antar-anotator (IAA) yang dapat dijalankan ulang untuk subset ganda S1.

Memakai ulang eval/kesepakatan_anotasi.py & eval/konsensus.py dengan konvensi proyek:
  0 = bukan asap, 1 = asap pasti (A & B tanpa ragu), 255 = ragu (A ^ B atau ragu=1).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))
from eval.kesepakatan_anotasi import (  # noqa: E402
    KODE_ASAP,
    KODE_BUKAN_ASAP,
    KODE_RAGU,
    UKURAN_GRID_WILAYAH,
    hitung_ringkasan_kesepakatan,
    validasi_berkas_geojson,
)
from eval.konsensus import bangun_label_konsensus, muat_mask_pasti_dan_ragu  # noqa: E402
from eval.validasi_anotasi import baca_pgw  # noqa: E402
from pipeline.config import get_data_dir  # noqa: E402


def _cari_hasil(dir_adegan: Path) -> Optional[Path]:
    if not dir_adegan.is_dir():
        return None
    kand = sorted(
        p for p in dir_adegan.glob("*.geojson")
        if not p.name.lower().startswith("template_")
    )
    return kand[0] if kand else None


def hitung_iaa_daftar(
    dir_a: Path,
    dir_b: Path,
    daftar_adegan: List[Tuple[str, str]],
    out_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Hitung IoU, Dice, dan Cohen's kappa untuk daftar pasangan (region, scene_id)."""
    hasil_adegan: List[Dict[str, Any]] = []
    if out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)

    for region, sid in daftar_adegan:
        lebar, tinggi = UKURAN_GRID_WILAYAH[region]
        sa = dir_a / region / sid
        sb = dir_b / region / sid
        ga = _cari_hasil(sa)
        gb = _cari_hasil(sb)
        pgw_p = (sa / "rgb.pgw") if (sa / "rgb.pgw").is_file() else (sb / "rgb.pgw")
        if ga is None or gb is None or not pgw_p.is_file():
            hasil_adegan.append({
                "region": region, "scene_id": sid, "status": "belum_lengkap",
                "ada_a": ga is not None, "ada_b": gb is not None, "ada_pgw": pgw_p.is_file(),
            })
            continue

        pgw = baca_pgw(str(pgw_p))
        val_a = validasi_berkas_geojson(ga, pgw, lebar, tinggi)
        val_b = validasi_berkas_geojson(gb, pgw, lebar, tinggi)
        ma, ra = muat_mask_pasti_dan_ragu(str(ga), pgw, lebar=lebar, tinggi=tinggi)
        mb, rb = muat_mask_pasti_dan_ragu(str(gb), pgw, lebar=lebar, tinggi=tinggi)
        ringk = hitung_ringkasan_kesepakatan(ma, mb)
        kons_arr, _ = bangun_label_konsensus(str(ga), str(gb), pgw, lebar=lebar, tinggi=tinggi)
        ringk["konsensus_asap_px"] = int(np.sum(kons_arr == KODE_ASAP))
        ringk["konsensus_bukan_px"] = int(np.sum(kons_arr == KODE_BUKAN_ASAP))
        ringk["konsensus_ragu_px"] = int(np.sum(kons_arr == KODE_RAGU))
        ringk["ragu_fitur_px"] = int(np.sum(ra | rb))

        if out_dir is not None:
            np.savez_compressed(
                out_dir / f"konsensus_{region}_{sid}.npz",
                mask_a=ma.astype(np.uint8),
                mask_b=mb.astype(np.uint8),
                ragu_a=ra.astype(np.uint8),
                ragu_b=rb.astype(np.uint8),
                konsensus=kons_arr,
            )

        hasil_adegan.append({
            "region": region,
            "scene_id": sid,
            "status": "selesai",
            "valid_a": bool(val_a["valid_keseluruhan"]),
            "valid_b": bool(val_b["valid_keseluruhan"]),
            "kesepakatan": ringk,
        })

    pos = [
        h["kesepakatan"] for h in hasil_adegan
        if h.get("status") == "selesai" and not h["kesepakatan"]["is_adegan_negatif"]
    ]
    neg = [
        h["kesepakatan"] for h in hasil_adegan
        if h.get("status") == "selesai" and h["kesepakatan"]["is_adegan_negatif"]
    ]
    ringkasan = {
        "n_diminta": len(daftar_adegan),
        "n_selesai": sum(1 for h in hasil_adegan if h.get("status") == "selesai"),
        "n_positif": len(pos),
        "n_negatif": len(neg),
        "rata_rata_positif": (
            {
                "iou_mean": float(np.mean([p["iou"] for p in pos])),
                "dice_mean": float(np.mean([p["dice"] for p in pos])),
                "cohens_kappa_mean": float(np.mean([p["cohens_kappa"] for p in pos if p["cohens_kappa"] is not None])),
            }
            if pos else None
        ),
        "negatif_disagreement_px_max": max((n["tidak_sepakat_px"] for n in neg), default=None),
        "adegan": hasil_adegan,
    }
    if out_dir is not None:
        (out_dir / "ringkasan_iaa_s1.json").write_text(
            json.dumps(ringkasan, indent=2, ensure_ascii=False), encoding="utf-8"
        )
    return ringkasan


def main() -> None:
    parser = argparse.ArgumentParser(description="Hitung IAA subset anotasi ganda S1.")
    parser.add_argument("--dir-a", required=True, help="Folder penganotasi A (<dir_a>/<region>/<scene_id>/).")
    parser.add_argument("--dir-b", required=True, help="Folder penganotasi B (<dir_b>/<region>/<scene_id>/).")
    parser.add_argument("--split-json", default=str(REPO_ROOT / "config" / "split_s1" / "uji_v1.json"))
    parser.add_argument("--hanya-ganda", action="store_true", default=True)
    parser.add_argument("--out", default=str(get_data_dir() / "laporan_lokal" / "segmentasi_s1" / "iaa"))
    args = parser.parse_args()

    split = json.loads(Path(args.split_json).read_text(encoding="utf-8"))
    daftar = [
        (s["region"], s["scene_id"]) for s in split["adegan"]
        if (not args.hanya_ganda) or s.get("anotasi_ganda", False)
    ]
    res = hitung_iaa_daftar(Path(args.dir_a), Path(args.dir_b), daftar, Path(args.out))
    print(json.dumps({k: v for k, v in res.items() if k != "adegan"}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
