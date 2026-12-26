# -*- coding: utf-8 -*-
"""
K0b: Menghitung jumlah sel darat nyata untuk Sumatra, Kalimantan (Indonesia),
dan Papua (bagian Indonesia) pada resolusi 0,25 deg, 0,10 deg, dan 0,05 deg
menggunakan batas administrasi resmi Natural Earth 1:10m Admin 1 (Public Domain).

Keluaran disimpan ke `<UPWIND_DATA_DIR>/kerawanan/k0_grid_3_pulau.json` (di luar git).
"""

from __future__ import annotations

import argparse
import io
import json
import math
import struct
import sys
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Mapping, Sequence, Tuple

import numpy as np
from matplotlib.path import Path as MplPath

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline.config import get_data_dir

RESOLUSI_DEFAULT: Tuple[float, ...] = (0.25, 0.10, 0.05)

# Pemetaan nama provinsi di Natural Earth 1:10m Admin 1 (admin == "Indonesia")
# Catatan: NE 10m v5.1 memakai batas 34 provinsi (Papua + Papua Barat mencakup
# seluruh daratan Pulau Papua bagian Indonesia, setara 6 provinsi pasca-pemekaran 2022;
# Kalimantan Timur + Kalimantan Utara bila digabung/dipisah tetap mencakup seluruh
# daratan Kalimantan bagian Indonesia).
PROVINSI_PER_PULAU: Dict[str, Tuple[str, ...]] = {
    "sumatra": (
        "Aceh",
        "Sumatera Utara",
        "Sumatera Barat",
        "Riau",
        "Kepulauan Riau",
        "Jambi",
        "Sumatera Selatan",
        "Bangka-Belitung",
        "Kepulauan Bangka Belitung",
        "Bengkulu",
        "Lampung",
    ),
    "kalimantan": (
        "Kalimantan Barat",
        "Kalimantan Tengah",
        "Kalimantan Selatan",
        "Kalimantan Timur",
        "Kalimantan Utara",
    ),
    "papua": (
        "Papua",
        "Papua Barat",
        "Papua Barat Daya",
        "Papua Tengah",
        "Papua Pegunungan",
        "Papua Selatan",
        "Irian Jaya Barat",
    ),
}


def baca_dbf_bytes(raw: bytes) -> List[Dict[str, str]]:
    """Membaca berkas DBF (ESRI Shapefile attributes) tanpa pustaka eksternal."""
    num_records = struct.unpack("<I", raw[4:8])[0]
    header_len = struct.unpack("<H", raw[8:10])[0]
    record_len = struct.unpack("<H", raw[10:12])[0]

    fields: List[Tuple[str, int]] = []
    pos = 32
    while pos < header_len - 1 and raw[pos] != 0x0D:
        name = raw[pos : pos + 11].split(b"\x00", 1)[0].decode("utf-8", errors="replace").strip()
        length = raw[pos + 16]
        fields.append((name, length))
        pos += 32

    records: List[Dict[str, str]] = []
    offset = header_len
    for _ in range(num_records):
        rec = raw[offset : offset + record_len]
        offset += record_len
        if not rec or rec[0:1] == b"*":
            records.append({})
            continue
        p = 1
        row: Dict[str, str] = {}
        for fname, flen in fields:
            val = rec[p : p + flen].decode("utf-8", errors="replace").replace("\x00", "").strip()
            row[fname] = val
            p += flen
        records.append(row)
    return records


def baca_shp_poligon_bytes(raw: bytes) -> List[List[np.ndarray]]:
    """
    Membaca geometri Polygon (tipe 5) dari berkas .shp ESRI Shapefile.
    Mengembalikan daftar fitur; tiap fitur berisi daftar ring `np.ndarray(N, 2)` (lon, lat).
    """
    pos = 100
    n = len(raw)
    fitur: List[List[np.ndarray]] = []
    while pos + 8 <= n:
        _rec_num, content_words = struct.unpack(">II", raw[pos : pos + 8])
        pos += 8
        content_len = content_words * 2
        chunk = raw[pos : pos + content_len]
        pos += content_len
        if len(chunk) < 4:
            fitur.append([])
            continue
        shape_type = struct.unpack("<I", chunk[0:4])[0]
        if shape_type == 0:
            fitur.append([])
            continue
        if shape_type not in (5, 15, 25):
            fitur.append([])
            continue
        num_parts, num_points = struct.unpack("<II", chunk[36:44])
        parts = list(struct.unpack(f"<{num_parts}I", chunk[44 : 44 + 4 * num_parts]))
        pts_offset = 44 + 4 * num_parts
        pts = np.frombuffer(chunk, dtype="<f8", count=num_points * 2, offset=pts_offset).reshape((num_points, 2))
        rings: List[np.ndarray] = []
        for i in range(num_parts):
            i0 = parts[i]
            i1 = parts[i + 1] if i + 1 < num_parts else num_points
            if i1 - i0 >= 3:
                rings.append(pts[i0:i1].copy())
        fitur.append(rings)
    return fitur


def muat_poligon_indonesia_ne10m(zip_path: Path) -> Dict[str, Dict[str, Any]]:
    """Memuat poligon daratan 3 pulau Indonesia dari arsip zip Natural Earth 10m Admin-1."""
    with zipfile.ZipFile(zip_path, "r") as zf:
        dbf_name = next(n for n in zf.namelist() if n.endswith(".dbf"))
        shp_name = next(n for n in zf.namelist() if n.endswith(".shp"))
        ver_name = next((n for n in zf.namelist() if n.endswith("VERSION.txt")), None)
        ne_version = zf.read(ver_name).decode("utf-8", errors="replace").strip() if ver_name else "unknown"
        recs = baca_dbf_bytes(zf.read(dbf_name))
        polys = baca_shp_poligon_bytes(zf.read(shp_name))

    if len(recs) != len(polys):
        raise RuntimeError(f"Jumlah catatan DBF ({len(recs)}) != SHP ({len(polys)})")

    target_lookup: Dict[str, str] = {}
    for pulau, names in PROVINSI_PER_PULAU.items():
        for nm in names:
            target_lookup[nm.lower()] = pulau

    hasil: Dict[str, Dict[str, Any]] = {
        p: {"provinsi": [], "rings": [], "ne_version": ne_version} for p in PROVINSI_PER_PULAU
    }
    provinsi_indonesia_lain: List[str] = []

    for rec, rings in zip(recs, polys):
        if rec.get("iso_a2", "").strip() != "ID" and rec.get("admin", "").strip() != "Indonesia":
            continue
        nama = rec.get("name", "").strip()
        pulau = target_lookup.get(nama.lower())
        if pulau is not None:
            hasil[pulau]["provinsi"].append(nama)
            hasil[pulau]["rings"].extend(rings)
        else:
            provinsi_indonesia_lain.append(nama)

    for pulau, info in hasil.items():
        info["provinsi"] = sorted(set(info["provinsi"]))
        info["provinsi_indonesia_non_target_count"] = len(set(provinsi_indonesia_lain))
    return hasil


def hitung_sel_darat_untuk_rings(
    rings: Sequence[np.ndarray],
    resolusi_deg: float,
) -> Dict[str, Any]:
    """
    Menghitung jumlah sel darat pada grid teratur kelipatan `resolusi_deg`
    yang pusat selnya jatuh di dalam poligon darat (paritas ganjil-genap untuk ring + lubang).
    """
    all_pts = np.vstack(rings)
    lon_min_raw, lat_min_raw = float(np.min(all_pts[:, 0])), float(np.min(all_pts[:, 1]))
    lon_max_raw, lat_max_raw = float(np.max(all_pts[:, 0])), float(np.max(all_pts[:, 1]))

    res = float(resolusi_deg)
    # Pusat sel tepat pada kelipatan `res` (selaras grid ERA5/ERA5-Land)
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

    # Paritas titik-dalam-poligon (ring luar & lubang pada ESRI Shapefile)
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

    n_darat = int(np.sum(inside_parity))
    n_bbox = int(n_lat * n_lon)
    # Estimasi luas efektif menggunakan cos(lat) pada pusat sel darat (cek kewajaran)
    darat_lats = pts[inside_parity, 1]
    km_per_deg = 111.32
    luas_sel_km2 = (res * km_per_deg) ** 2 * np.cos(np.radians(darat_lats))
    luas_est_km2 = float(np.sum(luas_sel_km2)) if n_darat > 0 else 0.0

    return {
        "resolusi_deg": res,
        "bbox_poligon": [round(lon_min_raw, 4), round(lat_min_raw, 4), round(lon_max_raw, 4), round(lat_max_raw, 4)],
        "grid_lon_min": round(float(lons[0]), 6),
        "grid_lon_max": round(float(lons[-1]), 6),
        "grid_lat_min": round(float(lats[0]), 6),
        "grid_lat_max": round(float(lats[-1]), 6),
        "n_lat": n_lat,
        "n_lon": n_lon,
        "sel_bbox_total": n_bbox,
        "sel_darat": n_darat,
        "fraksi_darat_di_bbox": round(n_darat / n_bbox, 4) if n_bbox > 0 else 0.0,
        "estimasi_luas_darat_km2": round(luas_est_km2, 1),
    }


def jalankan_audit_grid(
    zip_path: Path,
    resolusi_list: Sequence[float] = RESOLUSI_DEFAULT,
    out_path: Path | None = None,
) -> Dict[str, Any]:
    poligon = muat_poligon_indonesia_ne10m(zip_path)
    hasil: Dict[str, Any] = {
        "sumber_batas": "Natural Earth 1:10m Admin 1 - States, Provinces (Public Domain)",
        "berkas_zip": str(zip_path),
        "ne_version": next(iter(poligon.values()))["ne_version"],
        "resolusi_deg": list(resolusi_list),
        "wilayah": {},
        "total_3_pulau": {},
    }
    for pulau, info in poligon.items():
        per_res: Dict[str, Any] = {}
        for res in resolusi_list:
            k = f"{res:.2f}"
            per_res[k] = hitung_sel_darat_untuk_rings(info["rings"], res)
        hasil["wilayah"][pulau] = {
            "provinsi_tercakup": info["provinsi"],
            "jumlah_ring_poligon": len(info["rings"]),
            "per_resolusi": per_res,
        }

    for res in resolusi_list:
        k = f"{res:.2f}"
        hasil["total_3_pulau"][k] = {
            "sel_darat": sum(hasil["wilayah"][p]["per_resolusi"][k]["sel_darat"] for p in poligon),
            "sel_bbox_total": sum(hasil["wilayah"][p]["per_resolusi"][k]["sel_bbox_total"] for p in poligon),
            "estimasi_luas_darat_km2": round(
                sum(hasil["wilayah"][p]["per_resolusi"][k]["estimasi_luas_darat_km2"] for p in poligon), 1
            ),
        }

    if out_path is not None:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(hasil, indent=2, ensure_ascii=False), encoding="utf-8")
    return hasil


def main(argv: Sequence[str] | None = None) -> int:
    data_dir = get_data_dir()
    parser = argparse.ArgumentParser(description="Hitung jumlah sel darat 3 pulau Indonesia (K0b).")
    parser.add_argument(
        "--ne-zip",
        type=Path,
        default=data_dir / "kerawanan" / "batas" / "ne_10m_admin_1_states_provinces.zip",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=data_dir / "kerawanan" / "k0_grid_3_pulau.json",
    )
    args = parser.parse_args(argv)
    hasil = jalankan_audit_grid(args.ne_zip, out_path=args.out)
    print(json.dumps(hasil, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
