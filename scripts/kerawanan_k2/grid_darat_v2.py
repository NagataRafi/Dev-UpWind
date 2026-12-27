# -*- coding: utf-8 -*-
"""
Pembangun daftar sel darat kanonik 0,10 deg untuk 3 pulau (Sumatra, Kalimantan, Papua)
yang identik persis dengan hitungan K0 (3.842 / 4.333 / 3.309; total 11.484 sel),
lengkap dengan pemetaan deterministik ke sel CDS ERA5 single-levels 0,25 deg
melalui `scripts/kerawanan_k0/pemetaan_grid_era5.py`.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

import numpy as np
from matplotlib.path import Path as MplPath

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline.config import get_data_dir
from scripts.kerawanan_k0.hitung_grid_3_pulau import muat_poligon_indonesia_ne10m
from scripts.kerawanan_k0.pemetaan_grid_era5 import petakan_sel_010_ke_era5_025
from scripts.kerawanan_k2.pengaman_k2a import hitung_sha256_berkas, tulis_json_atomik

PULAU_URUTAN: Tuple[str, ...] = ("sumatra", "kalimantan", "papua")
JUMLAH_SEL_DARAT_WAJIB: Dict[str, int] = {
    "sumatra": 3842,
    "kalimantan": 4333,
    "papua": 3309,
}
TOTAL_SEL_DARAT_WAJIB = 11484
RESOLUSI_ANALISIS_DEG = 0.10


def ekstrak_koordinat_sel_darat_untuk_rings(
    rings: Sequence[np.ndarray],
    resolusi_deg: float = RESOLUSI_ANALISIS_DEG,
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Menghasilkan larik `(lats, lons)` pusat sel darat pada kelipatan `resolusi_deg`
    menggunakan paritas titik-dalam-poligon yang IDENTIK dengan `hitung_sel_darat_untuk_rings` K0b.
    """
    all_pts = np.vstack(rings)
    lon_min_raw, lat_min_raw = float(np.min(all_pts[:, 0])), float(np.min(all_pts[:, 1]))
    lon_max_raw, lat_max_raw = float(np.max(all_pts[:, 0])), float(np.max(all_pts[:, 1]))

    res = float(resolusi_deg)
    lon0 = math.floor(lon_min_raw / res) * res
    lon1 = math.ceil(lon_max_raw / res) * res
    lat0 = math.floor(lat_min_raw / res) * res
    lat1 = math.ceil(lat_max_raw / res) * res

    n_lon = int(round((lon1 - lon0) / res)) + 1
    n_lat = int(round((lat1 - lat0) / res)) + 1
    lons = np.round(lon0 + np.arange(n_lon, dtype=np.float64) * res, 6)
    lats = np.round(lat0 + np.arange(n_lat, dtype=np.float64) * res, 6)

    lon_grid, lat_grid = np.meshgrid(lons, lats)
    pts = np.column_stack([lon_grid.ravel(), lat_grid.ravel()])

    inside_parity = np.zeros(pts.shape[0], dtype=np.bool_)
    for ring in rings:
        r_lon_min, r_lat_min = float(np.min(ring[:, 0])), float(np.min(ring[:, 1]))
        r_lon_max, r_lat_max = float(np.max(ring[:, 0])), float(np.max(ring[:, 1]))
        bbox_mask = (
            (pts[:, 0] >= r_lon_min)
            & (pts[:, 0] <= r_lon_max)
            & (pts[:, 1] >= r_lat_min)
            & (pts[:, 1] <= r_lat_max)
        )
        if not np.any(bbox_mask):
            continue
        sub_idx = np.nonzero(bbox_mask)[0]
        hits = MplPath(ring).contains_points(pts[sub_idx])
        inside_parity[sub_idx] ^= hits

    darat_pts = pts[inside_parity]
    darat_lons = np.round(darat_pts[:, 0], 4)
    darat_lats = np.round(darat_pts[:, 1], 4)
    return darat_lats, darat_lons


def bangun_tabel_sel_darat_v2(
    ne_zip_path: Path | None = None,
    out_dir: Path | None = None,
) -> Dict[str, Any]:
    """
    Membangun tabel kanonik 11.484 sel darat 0,10 deg (Sumatra=3.842, Kalimantan=4.333, Papua=3.309)
    dan memetakan setiap sel ke pusat sel induk ERA5 0,25 deg tanpa interpolasi.
    """
    data_dir = get_data_dir()
    zip_p = Path(ne_zip_path) if ne_zip_path else (data_dir / "kerawanan" / "batas" / "ne_10m_admin_1_states_provinces.zip")
    if not zip_p.exists():
        raise FileNotFoundError(f"Arsip batas Natural Earth tidak ditemukan: {zip_p}")

    poligon = muat_poligon_indonesia_ne10m(zip_p)

    all_pulau_id: List[np.ndarray] = []
    all_lat: List[np.ndarray] = []
    all_lon: List[np.ndarray] = []
    all_era5_lat: List[np.ndarray] = []
    all_era5_lon: List[np.ndarray] = []
    ringkas_pulau: Dict[str, Any] = {}

    offset = 0
    for pid, pulau in enumerate(PULAU_URUTAN):
        lats, lons = ekstrak_koordinat_sel_darat_untuk_rings(poligon[pulau]["rings"], RESOLUSI_ANALISIS_DEG)
        n = int(lats.size)
        if n != JUMLAH_SEL_DARAT_WAJIB[pulau]:
            raise RuntimeError(
                f"Jumlah sel darat {pulau} ({n}) != hitungan K0 wajib ({JUMLAH_SEL_DARAT_WAJIB[pulau]})!"
            )

        e5_lats = np.empty(n, dtype=np.float64)
        e5_lons = np.empty(n, dtype=np.float64)
        for i in range(n):
            el, en = petakan_sel_010_ke_era5_025(float(lats[i]), float(lons[i]))
            e5_lats[i] = el
            e5_lons[i] = en

        all_pulau_id.append(np.full(n, pid, dtype=np.int8))
        all_lat.append(lats)
        all_lon.append(lons)
        all_era5_lat.append(e5_lats)
        all_era5_lon.append(e5_lons)

        ringkas_pulau[pulau] = {
            "pulau_id": pid,
            "jumlah_sel": n,
            "indeks_mulai": offset,
            "indeks_akhir_eksklusif": offset + n,
            "lat_min": float(np.min(lats)),
            "lat_max": float(np.max(lats)),
            "lon_min": float(np.min(lons)),
            "lon_max": float(np.max(lons)),
            "era5_lat_min": float(np.min(e5_lats)),
            "era5_lat_max": float(np.max(e5_lats)),
            "era5_lon_min": float(np.min(e5_lons)),
            "era5_lon_max": float(np.max(e5_lons)),
            "jumlah_sel_induk_era5_025_unik": len(set(zip(e5_lats.tolist(), e5_lons.tolist()))),
        }
        offset += n

    if offset != TOTAL_SEL_DARAT_WAJIB:
        raise RuntimeError(f"Total sel darat ({offset}) != wajib ({TOTAL_SEL_DARAT_WAJIB})")

    pulau_id_arr = np.concatenate(all_pulau_id)
    lat_arr = np.concatenate(all_lat)
    lon_arr = np.concatenate(all_lon)
    era5_lat_arr = np.concatenate(all_era5_lat)
    era5_lon_arr = np.concatenate(all_era5_lon)

    hasil: Dict[str, Any] = {
        "pulau_urutan": list(PULAU_URUTAN),
        "total_sel": int(offset),
        "per_pulau": ringkas_pulau,
        "pulau_id": pulau_id_arr,
        "lat": lat_arr,
        "lon": lon_arr,
        "era5_lat": era5_lat_arr,
        "era5_lon": era5_lon_arr,
    }

    if out_dir is not None:
        od = Path(out_dir)
        od.mkdir(parents=True, exist_ok=True)
        npz_path = od / "grid_sel_darat_v2.npz"
        np.savez_compressed(
            npz_path,
            pulau_id=pulau_id_arr,
            lat=lat_arr,
            lon=lon_arr,
            era5_lat=era5_lat_arr,
            era5_lon=era5_lon_arr,
        )
        meta_path = od / "grid_sel_darat_v2_meta.json"
        meta = {
            "pulau_urutan": list(PULAU_URUTAN),
            "total_sel": int(offset),
            "per_pulau": ringkas_pulau,
            "npz_path": str(npz_path),
            "npz_sha256": hitung_sha256_berkas(npz_path),
        }
        tulis_json_atomik(meta_path, meta)
        hasil["npz_path"] = str(npz_path)
        hasil["meta_path"] = str(meta_path)
    return hasil
