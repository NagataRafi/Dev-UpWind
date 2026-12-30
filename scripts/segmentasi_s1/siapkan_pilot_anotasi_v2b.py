# -*- coding: utf-8 -*-
"""Pembuat paket pilot anotasi buta v2b terpisah per penanda (A, B, C, D, E).

Aturan keselamatan:
- HANYA memproses 6 adegan latih/val yang diverifikasi TIDAK ada di config/split_s1/uji_v1.json.
- TIDAK menyentuh D:\\upwind_data\\anotasi_uji_gel1 maupun berkas terkunci.
- TIDAK mengunduh apa pun (murni dari cache_t0, cache_latar, dan cache FIRMS lokal).
- TIDAK menyebut kata "asap" pada nama/judul lapisan v2b.
- Menghasilkan GeoTIFF EPSG:4326 standar (tanpa ketergantungan GDAL/rasterio),
  lapisan vektor GeoJSON, proyek QGIS portabel (.qgs jalur relatif), templat waktu & keyakinan.
"""
from __future__ import annotations

import argparse
import csv
import json
import struct
import sys
import uuid
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "pipeline"))
sys.path.insert(0, str(REPO_ROOT / "scripts" / "segmentasi_s1"))

from pipeline.config import get_data_dir  # noqa: E402
from pembuat_dataset import KOTAK_GRID  # noqa: E402
from siapkan_anotasi import PRJ_CONTENT  # noqa: E402
from buat_quicklook import COAST_PATH, buat_rgb_tetap  # noqa: E402
from buat_quicklook_v2 import (  # noqa: E402
    H9_HANDOVER_DATE,
    filter_median_nan,
    hitung_anomali_latar,
    hitung_masker_awan_gabungan,
    hitung_persentil_latar,
    hitung_split_window,
    hitung_std_lokal,
    muat_firms_jendela_lokal,
)

DEFAULT_CACHE_ROOT = get_data_dir() / "quicklook_v2"
DEFAULT_OUT_ROOT = get_data_dir() / "anotasi_pilot_v2b"
DEFAULT_FIRMS_CACHE = get_data_dir() / "kerawanan_cache" / "firms"
UJI_V1_PATH = REPO_ROOT / "config" / "split_s1" / "uji_v1.json"
LATIH_VAL_PATH = REPO_ROOT / "config" / "split_s1" / "latih_val_v1.json"
NODATA_F32 = -9999.0

ADEGAN_PILOT_V2B: List[Dict[str, str]] = [
    {"scene_id": "kalteng_2023-09-25_0700", "region": "kalteng", "date": "2023-09-25", "key_time_utc": "0700"},
    {"scene_id": "kalteng_2023-08-20_0600", "region": "kalteng", "date": "2023-08-20", "key_time_utc": "0600"},
    {"scene_id": "riau_2025-08-02_0700", "region": "riau", "date": "2025-08-02", "key_time_utc": "0700"},
    {"scene_id": "riau_2023-10-14_0100", "region": "riau", "date": "2023-10-14", "key_time_utc": "0100"},
    {"scene_id": "riau_2024-03-09_0200", "region": "riau", "date": "2024-03-09", "key_time_utc": "0200"},
    {"scene_id": "kalteng_2025-04-18_0400", "region": "kalteng", "date": "2025-04-18", "key_time_utc": "0400"},
]


def penugasan_kondisi_penanda() -> Dict[str, Dict[str, str]]:
    """Matriks kondisi buta: (A,B)=lama[1-3]+v2b[4-6]; (C,D)=sebaliknya; E=v2b[1-6]."""
    ids = [s["scene_id"] for s in ADEGAN_PILOT_V2B]
    return {
        "A": {sid: ("lama" if i < 3 else "v2b") for i, sid in enumerate(ids)},
        "B": {sid: ("lama" if i < 3 else "v2b") for i, sid in enumerate(ids)},
        "C": {sid: ("v2b" if i < 3 else "lama") for i, sid in enumerate(ids)},
        "D": {sid: ("v2b" if i < 3 else "lama") for i, sid in enumerate(ids)},
        "E": {sid: "v2b" for sid in ids},
    }


def verifikasi_tidak_di_uji(
    scenes: Sequence[Dict[str, str]],
    uji_path: Path = UJI_V1_PATH,
    latih_val_path: Path = LATIH_VAL_PATH,
) -> None:
    """Tolak keras bila ada adegan di uji_v1.json atau tidak terdaftar di latih_val_v1.json."""
    uji_ids = {x["scene_id"] for x in json.loads(uji_path.read_text(encoding="utf-8")).get("adegan", [])}
    lv_ids = {x["scene_id"] for x in json.loads(latih_val_path.read_text(encoding="utf-8")).get("adegan", [])}
    for sc in scenes:
        sid = sc["scene_id"]
        if sid in uji_ids:
            raise ValueError(f"PELANGGARAN PEMISAHAN: {sid} ada di uji_v1.json!")
        if sid not in lv_ids:
            raise ValueError(f"Adegan {sid} tidak ditemukan di latih_val_v1.json!")


def tulis_geotiff_epsg4326(
    path: Path,
    arr: np.ndarray,
    bbox: Tuple[float, float, float, float],
    nodata: Optional[float] = None,
) -> Path:
    """Tulis GeoTIFF uncompressed EPSG:4326 murni stdlib+numpy (+ sidecar .tfw & .prj).

    Mendukung:
    - (H, W) float32 (grayscale / nilai fisik)
    - (H, W, 3) uint8 (RGB)
    - (H, W, 4) uint8 (RGBA)
    """
    ltu, lsl, lob, lot = bbox
    a = np.asarray(arr)
    if a.ndim == 2:
        h, w = a.shape
        spp = 1
        if a.dtype == np.uint8:
            bits = 8
            sample_fmt = 1
            photo = 1
            data_bytes = np.ascontiguousarray(a, dtype=np.uint8).tobytes()
        else:
            bits = 32
            sample_fmt = 3
            photo = 1
            f32 = np.ascontiguousarray(a, dtype=np.float32)
            if nodata is not None:
                f32 = np.where(np.isfinite(f32), f32, np.float32(nodata))
            data_bytes = f32.tobytes()
    elif a.ndim == 3 and a.shape[2] in (3, 4):
        h, w, spp = a.shape
        bits = 8
        sample_fmt = 1
        photo = 2
        data_bytes = np.ascontiguousarray(a, dtype=np.uint8).tobytes()
    else:
        raise ValueError(f"Bentuk larik GeoTIFF tak didukung: {a.shape}")

    dx = (lot - lob) / float(w)
    dy = (ltu - lsl) / float(h)

    entries: List[Tuple[int, int, int, bytes]] = []
    extra = bytearray()

    def _add_inline_or_ext(tag: int, ttype: int, count: int, payload: bytes) -> None:
        if len(payload) <= 4:
            entries.append((tag, ttype, count, payload.ljust(4, b"\x00")))
        else:
            entries.append((tag, ttype, count, payload))

    # Bangun daftar tag dalam urutan ID menaik (wajib spesifikasi TIFF 6.0)
    _add_inline_or_ext(254, 4, 1, struct.pack("<I", 0))
    _add_inline_or_ext(256, 4, 1, struct.pack("<I", w))
    _add_inline_or_ext(257, 4, 1, struct.pack("<I", h))
    _add_inline_or_ext(258, 3, spp, struct.pack(f"<{spp}H", *([bits] * spp)))
    _add_inline_or_ext(259, 3, 1, struct.pack("<H", 1))  # tanpa kompresi
    _add_inline_or_ext(262, 3, 1, struct.pack("<H", photo))
    idx_strip_off = len(entries)
    _add_inline_or_ext(273, 4, 1, struct.pack("<I", 0))  # diisi sesudah offset diketahui
    _add_inline_or_ext(277, 3, 1, struct.pack("<H", spp))
    _add_inline_or_ext(278, 4, 1, struct.pack("<I", h))
    _add_inline_or_ext(279, 4, 1, struct.pack("<I", len(data_bytes)))
    _add_inline_or_ext(284, 3, 1, struct.pack("<H", 1))  # chunky
    if spp == 4:
        _add_inline_or_ext(338, 3, 1, struct.pack("<H", 2))  # unassociated alpha
    _add_inline_or_ext(339, 3, spp, struct.pack(f"<{spp}H", *([sample_fmt] * spp)))
    _add_inline_or_ext(33550, 12, 3, struct.pack("<3d", dx, dy, 0.0))
    _add_inline_or_ext(33922, 12, 6, struct.pack("<6d", 0.0, 0.0, 0.0, lob, ltu, 0.0))
    geokeys = (
        1, 1, 0, 3,
        1024, 0, 1, 2,      # GTModelTypeGeoKey = Geographic
        1025, 0, 1, 1,      # GTRasterTypeGeoKey = RasterPixelIsArea
        2048, 0, 1, 4326,   # GeographicTypeGeoKey = WGS 84
    )
    _add_inline_or_ext(34735, 3, len(geokeys), struct.pack(f"<{len(geokeys)}H", *geokeys))
    ascii_crs = b"WGS 84|\x00"
    _add_inline_or_ext(34737, 2, len(ascii_crs), ascii_crs)
    if nodata is not None:
        nd_txt = f"{nodata:g}\x00".encode("ascii")
        _add_inline_or_ext(42113, 2, len(nd_txt), nd_txt)

    ifd_offset = 8
    ifd_size = 2 + 12 * len(entries) + 4
    ext_base = ifd_offset + ifd_size
    final_entries: List[bytes] = []
    for i, (tag, ttype, count, payload) in enumerate(entries):
        if i == idx_strip_off:
            val_field = struct.pack("<I", 0)
        elif len(payload) <= 4:
            val_field = payload
        else:
            if len(extra) % 2 == 1:
                extra.append(0)
            ptr = ext_base + len(extra)
            extra.extend(payload)
            val_field = struct.pack("<I", ptr)
        final_entries.append(struct.pack("<HHI", tag, ttype, count) + val_field)

    if len(extra) % 2 == 1:
        extra.append(0)
    strip_offset = ext_base + len(extra)
    final_entries[idx_strip_off] = struct.pack("<HHII", 273, 4, 1, strip_offset)

    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as f:
        f.write(b"II" + struct.pack("<HI", 42, ifd_offset))
        f.write(struct.pack("<H", len(final_entries)))
        for ent in final_entries:
            f.write(ent)
        f.write(struct.pack("<I", 0))
        f.write(extra)
        f.write(data_bytes)

    # Sidecar world file (.tfw) & .prj untuk kompatibilitas lintas perangkat
    tfw = f"{dx:.10f}\n0.0\n0.0\n{-dy:.10f}\n{lob + 0.5 * dx:.10f}\n{ltu - 0.5 * dy:.10f}\n"
    path.with_suffix(".tfw").write_text(tfw, encoding="utf-8")
    path.with_suffix(".prj").write_text(PRJ_CONTENT, encoding="utf-8")
    return path


def _potong_garis_pantai_geojson(bbox: Tuple[float, float, float, float], coast_path: Path = COAST_PATH) -> Dict[str, Any]:
    ltu, lsl, lob, lot = bbox
    feats: List[Dict[str, Any]] = []
    if coast_path.is_file():
        data = json.loads(coast_path.read_text(encoding="utf-8"))
        for ft in data.get("features", []):
            geom = ft.get("geometry") or {}
            gt = geom.get("type")
            coords = geom.get("coordinates") or []
            lines = [coords] if gt == "LineString" else coords if gt == "MultiLineString" else []
            for ln in lines:
                arr = np.asarray(ln, dtype=np.float64)
                if arr.ndim != 2 or arr.shape[0] < 2:
                    continue
                if arr[:, 0].max() < lob - 0.3 or arr[:, 0].min() > lot + 0.3 or arr[:, 1].max() < lsl - 0.3 or arr[:, 1].min() > ltu + 0.3:
                    continue
                feats.append({"type": "Feature", "properties": {}, "geometry": {"type": "LineString", "coordinates": ln}})
    return {
        "type": "FeatureCollection",
        "name": "garis_pantai",
        "crs": {"type": "name", "properties": {"name": "urn:ogc:def:crs:OGC:1.3:CRS84"}},
        "features": feats,
    }


def _template_anotasi_geojson(scene_id: str) -> Dict[str, Any]:
    return {
        "type": "FeatureCollection",
        "name": f"anotasi_{scene_id}",
        "crs": {"type": "name", "properties": {"name": "urn:ogc:def:crs:OGC:1.3:CRS84"}},
        "features": [],
    }


def _firms_geojson(pts: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    feats = [
        {
            "type": "Feature",
            "properties": {"dt_utc": p.get("dt_utc", ""), "sumber": p.get("sumber", "")},
            "geometry": {"type": "Point", "coordinates": [float(p["lon"]), float(p["lat"])]},
        }
        for p in pts
    ]
    return {
        "type": "FeatureCollection",
        "name": "firms_pm3h",
        "crs": {"type": "name", "properties": {"name": "urn:ogc:def:crs:OGC:1.3:CRS84"}},
        "features": feats,
    }


def _muat_data_adegan_cache(
    sc: Dict[str, str],
    cache_root: Path,
    firms_cache: Path,
    half_window_days: int = 14,
) -> Dict[str, Any]:
    sid = sc["scene_id"]
    reg = sc["region"]
    d_str = sc["date"]
    kt = sc["key_time_utc"]
    bbox = KOTAK_GRID[reg]["bbox"]
    dt_utc = datetime.strptime(f"{d_str} {kt}", "%Y-%m-%d %H%M").replace(tzinfo=timezone.utc)
    npz = np.load(cache_root / "cache_t0" / f"{sid}_t0.npz", allow_pickle=False)
    bands = {f"B{b:02d}": npz[f"B{b:02d}"].astype(np.float32) for b in (1, 2, 3, 7, 13, 14, 15) if f"B{b:02d}" in npz}

    bg_dir = cache_root / "cache_latar" / "B01" / reg
    d0 = date.fromisoformat(d_str)
    bg_arrays: List[np.ndarray] = []
    for off in range(-half_window_days, half_window_days + 1):
        if off == 0:
            continue
        dd = d0 + timedelta(days=off)
        dd_sat = "noaa-himawari9" if dd >= H9_HANDOVER_DATE else "noaa-himawari8"
        fp = bg_dir / f"{dd_sat}_{dd.isoformat()}_{kt}_B01.npy"
        if fp.is_file():
            bg_arrays.append(np.load(fp, allow_pickle=False))

    if len(bg_arrays) >= 3:
        p20 = hitung_persentil_latar(np.stack(bg_arrays, axis=0), persentil=20.0, min_valid=3)
        anom_raw = hitung_anomali_latar(bands["B01"], p20)
    else:
        anom_raw = np.full_like(bands["B01"], np.nan, dtype=np.float32)

    anom_med3 = filter_median_nan(anom_raw, jendela=3)
    mask_info = hitung_masker_awan_gabungan(bands["B13"], bands["B07"], ambang_dingin_k=265.0, ambang_btd_k=20.0)
    std_b01 = hitung_std_lokal(bands["B01"], jendela=5)
    halus_non_awan = np.isfinite(std_b01) & (std_b01 <= 0.020) & (~mask_info["gabungan"])
    anom_halus = np.where(halus_non_awan, anom_med3, np.nan).astype(np.float32)
    sw, sw_lbl = hitung_split_window(bands["B13"], tb15=bands.get("B15"), tb14=bands.get("B14"))
    firms_pts = muat_firms_jendela_lokal(firms_cache, reg, dt_utc, bbox, setengah_jam=3.0)

    return {
        "bbox": bbox,
        "dt_utc": dt_utc,
        "bands": bands,
        "anom_med3": anom_med3,
        "anom_halus": anom_halus,
        "mask_info": mask_info,
        "sw": sw,
        "sw_lbl": sw_lbl,
        "firms_pts": firms_pts,
        "bg_ok": len(bg_arrays),
    }


def _tulis_lapisan_adegan(sc: Dict[str, str], kondisi: str, data: Dict[str, Any], sdir: Path) -> List[Dict[str, Any]]:
    """Tulis berkas georeferensi hanya untuk kondisi yang ditugaskan (blind)."""
    sid = sc["scene_id"]
    bbox = data["bbox"]
    bands = data["bands"]
    mask_info = data["mask_info"]
    sdir.mkdir(parents=True, exist_ok=True)
    layers: List[Dict[str, Any]] = []

    if kondisi == "lama":
        rgb_lama = (np.clip(buat_rgb_tetap(bands["B01"], bands["B02"], bands["B03"], max_ref=0.75, gamma=1.2), 0, 1) * 255).astype(np.uint8)
        tulis_geotiff_epsg4326(sdir / "rgb_lama.tif", rgb_lama, bbox)
        layers.append({"name": "RGB biasa (B03/B02/B01)", "src": f"{sid}/rgb_lama.tif", "kind": "rgb", "checked": True})

        tulis_geotiff_epsg4326(sdir / "b13_tb.tif", bands["B13"], bbox, nodata=NODATA_F32)
        layers.append({"name": "B13 TB (K, dingin terang)", "src": f"{sid}/b13_tb.tif", "kind": "gray_inv", "vmin": 200.0, "vmax": 310.0, "checked": False})

        tulis_geotiff_epsg4326(sdir / "b07_minus_b13.tif", bands["B07"] - bands["B13"], bbox, nodata=NODATA_F32)
        layers.append({"name": "B07 − B13 (K)", "src": f"{sid}/b07_minus_b13.tif", "kind": "gray", "vmin": 0.0, "vmax": 35.0, "checked": False})

        h, w = bands["B13"].shape
        ov_cold = np.zeros((h, w, 4), dtype=np.uint8)
        ov_cold[mask_info["dingin"]] = (50, 215, 255, 130)
        tulis_geotiff_epsg4326(sdir / "awan_dingin.tif", ov_cold, bbox)
        layers.append({"name": "Awan dingin (TB13 < 265 K)", "src": f"{sid}/awan_dingin.tif", "kind": "rgba", "checked": False})
    else:
        rgb_kuat = (np.clip(buat_rgb_tetap(bands["B01"], bands["B02"], bands["B03"], max_ref=0.35, gamma=0.80), 0, 1) * 255).astype(np.uint8)
        tulis_geotiff_epsg4326(sdir / "rgb_kuat.tif", rgb_kuat, bbox)
        layers.append({"name": "RGB kuat (max=0.35, γ=0.80)", "src": f"{sid}/rgb_kuat.tif", "kind": "rgb", "checked": True})

        tulis_geotiff_epsg4326(sdir / "anomali_b01_med3.tif", data["anom_med3"], bbox, nodata=NODATA_F32)
        layers.append({"name": "ΔB01 − p20 (median 3×3)", "src": f"{sid}/anomali_b01_med3.tif", "kind": "rdbu", "vmin": -0.15, "vmax": 0.15, "checked": False})

        tulis_geotiff_epsg4326(sdir / "anomali_b01_halus_nonawan.tif", data["anom_halus"], bbox, nodata=NODATA_F32)
        layers.append({"name": "ΔB01 halus non-awan (bukan label)", "src": f"{sid}/anomali_b01_halus_nonawan.tif", "kind": "rdbu", "vmin": -0.15, "vmax": 0.15, "checked": False})

        tulis_geotiff_epsg4326(sdir / "b13_minus_b15_0_10k.tif", data["sw"], bbox, nodata=NODATA_F32)
        layers.append({"name": f"{data['sw_lbl']} (tetap 0–10 K)", "src": f"{sid}/b13_minus_b15_0_10k.tif", "kind": "rdbu", "vmin": 0.0, "vmax": 10.0, "checked": False})

        h, w = bands["B13"].shape
        ov_v2b = np.zeros((h, w, 4), dtype=np.uint8)
        only_c = mask_info["dingin"] & (~mask_info["btd_tinggi"])
        only_b = mask_info["btd_tinggi"] & (~mask_info["dingin"])
        both = mask_info["dingin"] & mask_info["btd_tinggi"]
        ov_v2b[only_c] = (51, 217, 255, 130)
        ov_v2b[only_b] = (255, 166, 26, 130)
        ov_v2b[both] = (242, 64, 217, 130)
        tulis_geotiff_epsg4326(sdir / "awan_dingin_btd.tif", ov_v2b, bbox)
        layers.append({"name": "Awan (<265K) / BTD (>20K)", "src": f"{sid}/awan_dingin_btd.tif", "kind": "rgba", "checked": False})

        if data["firms_pts"]:
            (sdir / "firms_pm3h.geojson").write_text(json.dumps(_firms_geojson(data["firms_pts"]), ensure_ascii=False), encoding="utf-8")
            layers.append({"name": f"Titik FIRMS ±3 jam (n={len(data['firms_pts'])})", "src": f"{sid}/firms_pm3h.geojson", "kind": "firms_pts", "checked": True})

    # Garis pantai & templat keluaran poligon (ada di kedua kondisi)
    (sdir / "garis_pantai.geojson").write_text(json.dumps(_potong_garis_pantai_geojson(bbox), ensure_ascii=False), encoding="utf-8")
    layers.append({"name": "Garis pantai", "src": f"{sid}/garis_pantai.geojson", "kind": "coast", "checked": True})

    anot_p = sdir / f"anotasi_{sid}.geojson"
    if not anot_p.exists():
        anot_p.write_text(json.dumps(_template_anotasi_geojson(sid), indent=2, ensure_ascii=False), encoding="utf-8")
    layers.append({"name": f"ANOTASI_{sid} (kelas: jelas|tidak_yakin)", "src": f"{sid}/anotasi_{sid}.geojson", "kind": "poly_out", "checked": True})
    return layers


def _crs_xml(parent: ET.Element, tag: str) -> None:
    crs = ET.SubElement(parent, tag)
    srs = ET.SubElement(crs, "spatialrefsys")
    ET.SubElement(srs, "wkt").text = PRJ_CONTENT
    ET.SubElement(srs, "proj4").text = "+proj=longlat +datum=WGS84 +no_defs"
    ET.SubElement(srs, "srsid").text = "3452"
    ET.SubElement(srs, "srid").text = "4326"
    ET.SubElement(srs, "authid").text = "EPSG:4326"
    ET.SubElement(srs, "description").text = "WGS 84"
    ET.SubElement(srs, "isgeographic").text = "true"


def _add_rdbu_renderer(pipe: ET.Element, vmin: float, vmax: float) -> None:
    rr = ET.SubElement(pipe, "rasterrenderer", type="singlebandpseudocolor", band="1", opacity="1", alphaBand="-1", classificationMin=str(vmin), classificationMax=str(vmax))
    rshader = ET.SubElement(rr, "rastershader")
    cs = ET.SubElement(rshader, "colorrampshader", colorRampType="INTERPOLATED", classificationMode="1", clip="0", minimumValue=str(vmin), maximumValue=str(vmax))
    stops = [
        (0.00, "#053061"), (0.25, "#4393c3"), (0.50, "#f7f7f7"),
        (0.75, "#d6604d"), (1.00, "#67001f"),
    ]
    for frac, hex_c in stops:
        val = vmin + frac * (vmax - vmin)
        ET.SubElement(cs, "item", alpha="255", value=f"{val:.4f}", label=f"{val:.2f}", color=hex_c)


def _add_gray_renderer(pipe: ET.Element, vmin: float, vmax: float, invert: bool = False) -> None:
    grad = "WhiteToBlack" if invert else "BlackToWhite"
    rr = ET.SubElement(pipe, "rasterrenderer", type="singlebandgray", grayBand="1", gradient=grad, opacity="1", alphaBand="-1")
    ce = ET.SubElement(rr, "contrastEnhancement")
    ET.SubElement(ce, "minValue").text = str(vmin)
    ET.SubElement(ce, "maxValue").text = str(vmax)
    ET.SubElement(ce, "algorithm").text = "StretchToMinimumMaximum"


def _add_simple_line_renderer(ml: ET.Element, color_rgba: str, width: str, dash: bool = False) -> None:
    rn = ET.SubElement(ml, "renderer-v2", type="singleSymbol")
    syms = ET.SubElement(rn, "symbols")
    sym = ET.SubElement(syms, "symbol", type="line", name="0", alpha="1")
    ly = ET.SubElement(sym, "layer", class_="SimpleLine" if False else "SimpleLine", enabled="1", locked="0")
    ly.attrib.pop("class_", None)
    ly.set("class", "SimpleLine")
    opts = {"line_color": color_rgba, "line_width": width, "line_style": "dash" if dash else "solid"}
    opt = ET.SubElement(ly, "Option", type="Map")
    for k, v in opts.items():
        ET.SubElement(opt, "Option", name=k, type="QString", value=v)


def _add_firms_point_renderer(ml: ET.Element) -> None:
    rn = ET.SubElement(ml, "renderer-v2", type="singleSymbol")
    syms = ET.SubElement(rn, "symbols")
    sym = ET.SubElement(syms, "symbol", type="marker", name="0", alpha="0.9")
    ly = ET.SubElement(sym, "layer", {"class": "SimpleMarker", "enabled": "1", "locked": "0"})
    opt = ET.SubElement(ly, "Option", type="Map")
    for k, v in {"color": "255,40,40,235", "outline_color": "0,0,0,180", "outline_width": "0.15", "size": "1.6", "name": "circle"}.items():
        ET.SubElement(opt, "Option", name=k, type="QString", value=v)


def _add_poly_output_renderer_and_widget(ml: ET.Element) -> None:
    rn = ET.SubElement(ml, "renderer-v2", type="categorizedSymbol", attr="kelas")
    cats = ET.SubElement(rn, "categories")
    ET.SubElement(cats, "category", value="jelas", label="jelas", symbol="0", render="true")
    ET.SubElement(cats, "category", value="tidak_yakin", label="tidak_yakin", symbol="1", render="true")
    ET.SubElement(cats, "category", value="", label="belum diisi", symbol="2", render="true")
    syms = ET.SubElement(rn, "symbols")
    for idx, (col_fill, col_line, style) in enumerate([
        ("255,50,50,45", "255,0,0,255", "solid"),
        ("255,190,0,45", "255,165,0,255", "dash"),
        ("180,180,180,30", "180,180,180,255", "solid"),
    ]):
        sym = ET.SubElement(syms, "symbol", type="fill", name=str(idx), alpha="1")
        ly = ET.SubElement(sym, "layer", {"class": "SimpleFill", "enabled": "1", "locked": "0"})
        opt = ET.SubElement(ly, "Option", type="Map")
        for k, v in {"color": col_fill, "outline_color": col_line, "outline_width": "0.55", "outline_style": style}.items():
            ET.SubElement(opt, "Option", name=k, type="QString", value=v)
    fc = ET.SubElement(ml, "fieldConfiguration")
    fd = ET.SubElement(fc, "field", name="kelas")
    ew = ET.SubElement(fd, "editWidget", type="ValueMap")
    cfg = ET.SubElement(ew, "config")
    om = ET.SubElement(cfg, "Option", type="Map")
    ol = ET.SubElement(om, "Option", name="map", type="List")
    for lbl in ("jelas", "tidak_yakin"):
        item = ET.SubElement(ol, "Option", type="Map")
        ET.SubElement(item, "Option", name=lbl, type="QString", value=lbl)


def tulis_proyek_qgs(penanda: str, qgs_path: Path, scene_entries: Sequence[Dict[str, Any]]) -> Path:
    """Bangun proyek QGIS XML (.qgs) jalur relatif & terkelompok per adegan."""
    root = ET.Element("qgis", version="3.34.0-Prizren", projectname=f"Pilot Anotasi v2b — Penanda {penanda}")
    ET.SubElement(root, "title").text = f"Pilot Anotasi v2b — Penanda {penanda}"
    props = ET.SubElement(root, "properties")
    paths = ET.SubElement(props, "Paths")
    ET.SubElement(paths, "Absolute", type="bool").text = "false"

    mc = ET.SubElement(root, "mapcanvas", name="theMapCanvas")
    ET.SubElement(mc, "units").text = "degrees"
    ext = ET.SubElement(mc, "extent")
    ET.SubElement(ext, "xmin").text = "97.0"
    ET.SubElement(ext, "ymin").text = "-5.2"
    ET.SubElement(ext, "xmax").text = "116.7"
    ET.SubElement(ext, "ymax").text = "2.9"
    _crs_xml(mc, "destinationsrs")
    _crs_xml(root, "projectCrs")

    ltg = ET.SubElement(root, "layer-tree-group")
    ET.SubElement(ltg, "customproperties")
    proj_layers = ET.SubElement(root, "projectlayers")

    for sc_e in scene_entries:
        sid = sc_e["scene_id"]
        kond = sc_e["kondisi"]
        grp = ET.SubElement(ltg, "layer-tree-group", name=f"{sc_e['urutan']}_{sid} [{kond.upper()}]", checked="Qt::Checked" if sc_e["urutan"] == 1 else "Qt::Unchecked", expanded="1" if sc_e["urutan"] == 1 else "0")
        # Tampilkan lapisan teratas (anotasi, pantai, firms) dulu di panel QGIS
        for lay in reversed(sc_e["layers"]):
            lid = f"{sid}_{uuid.uuid5(uuid.NAMESPACE_URL, penanda + '/' + lay['src']).hex[:12]}"
            is_vec = lay["src"].endswith(".geojson")
            provider = "ogr" if is_vec else "gdal"
            ds = f"./{lay['src']}"
            ET.SubElement(grp, "layer-tree-layer", id=lid, name=lay["name"], source=ds, providerKey=provider, checked="Qt::Checked" if lay["checked"] else "Qt::Unchecked")

            ml = ET.SubElement(proj_layers, "maplayer", type="vector" if is_vec else "raster")
            ET.SubElement(ml, "id").text = lid
            ET.SubElement(ml, "datasource").text = ds
            ET.SubElement(ml, "layername").text = lay["name"]
            ET.SubElement(ml, "provider").text = provider
            _crs_xml(ml, "srs")
            if is_vec:
                if lay["kind"] == "coast":
                    _add_simple_line_renderer(ml, "255,209,26,240", "0.35")
                elif lay["kind"] == "firms_pts":
                    _add_firms_point_renderer(ml)
                elif lay["kind"] == "poly_out":
                    _add_poly_output_renderer_and_widget(ml)
            else:
                pipe = ET.SubElement(ml, "pipe")
                if lay["kind"] == "rdbu":
                    _add_rdbu_renderer(pipe, lay["vmin"], lay["vmax"])
                elif lay["kind"] == "gray":
                    _add_gray_renderer(pipe, lay["vmin"], lay["vmax"], invert=False)
                elif lay["kind"] == "gray_inv":
                    _add_gray_renderer(pipe, lay["vmin"], lay["vmax"], invert=True)
                elif lay["kind"] == "rgb":
                    ET.SubElement(pipe, "rasterrenderer", type="multibandcolor", redBand="1", greenBand="2", blueBand="3", opacity="1", alphaBand="-1")
                elif lay["kind"] == "rgba":
                    ET.SubElement(pipe, "rasterrenderer", type="multibandcolor", redBand="1", greenBand="2", blueBand="3", opacity="1", alphaBand="4")

    ET.indent(root, space="  ")
    qgs_path.parent.mkdir(parents=True, exist_ok=True)
    ET.ElementTree(root).write(qgs_path, encoding="utf-8", xml_declaration=True)
    return qgs_path


def _tulis_catatan_csv_dan_readme(penanda: str, pdir: Path, scene_entries: Sequence[Dict[str, Any]]) -> None:
    csv_p = pdir / f"catatan_waktu_dan_keyakinan_{penanda}.csv"
    if not csv_p.exists():
        with csv_p.open("w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["penanda", "scene_id", "kondisi", "jam_mulai_wib", "jam_selesai_wib", "keyakinan_1_5", "ada_plume", "catatan"])
            for sc_e in scene_entries:
                w.writerow([penanda, sc_e["scene_id"], sc_e["kondisi"], "", "", "", "", ""])

    baris_adegan = "\n".join(
        f"- `{e['urutan']}. {e['scene_id']}` — tampilan **`{e['kondisi']}`** (simpan poligon di `{e['scene_id']}/anotasi_{e['scene_id']}.geojson`)"
        for e in scene_entries
    )
    readme = f"""# Paket Pilot Anotasi Buta v2b — Penanda {penanda}

**Jangan berdiskusi atau membuka folder penanda lain sebelum selesai dan dikumpulkan.**

## Cara Membuka
1. Buka berkas **`proyek_penanda_{penanda}.qgs`** di QGIS (semua jalur bersifat relatif; folder ini dapat dipindah utuh).
2. Kerjakan adegan satu per satu sesuai urutan (centang/buka grup adegan di panel *Layers*):
{baris_adegan}

## Aturan Menggambar Poligon
- Aktifkan lapisan **`ANOTASI_<scene_id>`** → *Toggle Editing* → *Add Polygon Feature*.
- Isi atribut **`kelas`** dengan salah satu nilai persis:
  - **`jelas`**: batas terlihat tegas.
  - **`tidak_yakin`**: samar, tepi kabur, atau ragu apakah awan/permukaan.
  - Area di luar poligon otomatis dianggap **tidak ada**.
- Jika tidak terlihat sama sekali, biarkan berkas GeoJSON tetap kosong lalu simpan.
- Lapisan bantu pada tampilan `v2b` (**termasuk `ΔB01 halus non-awan`**) **bukan label** — tetap nilai sendiri secara independen.
- Wajib **Save Layer Edits** setelah selesai setiap adegan.

## Catatan Waktu & Keyakinan
Isi **`catatan_waktu_dan_keyakinan_{penanda}.csv`**: `jam_mulai_wib`, `jam_selesai_wib`, `keyakinan_1_5` (`1`=sangat ragu, `5`=sangat yakin), `ada_plume` (`ya`/`tidak`/`ragu`), dan catatan singkat bila ada kendala.

## Berkas yang Dikembalikan
Seluruh subfolder `anotasi_<scene_id>.geojson` dan `catatan_waktu_dan_keyakinan_{penanda}.csv`.
"""
    (pdir / "README_PENANDA.md").write_text(readme, encoding="utf-8")


def bangun_paket_pilot_v2b(
    cache_root: Path = DEFAULT_CACHE_ROOT,
    out_root: Path = DEFAULT_OUT_ROOT,
    firms_cache: Path = DEFAULT_FIRMS_CACHE,
    scenes: Sequence[Dict[str, str]] = ADEGAN_PILOT_V2B,
    uji_path: Path = UJI_V1_PATH,
    latih_val_path: Path = LATIH_VAL_PATH,
) -> Dict[str, Any]:
    """Bangun seluruh salinan terpisah penanda A..E dari cache lokal (0 byte jaringan)."""
    verifikasi_tidak_di_uji(scenes, uji_path=uji_path, latih_val_path=latih_val_path)
    matriks = penugasan_kondisi_penanda()

    data_per_scene: Dict[str, Dict[str, Any]] = {}
    for sc in scenes:
        data_per_scene[sc["scene_id"]] = _muat_data_adegan_cache(sc, cache_root=cache_root, firms_cache=firms_cache)

    ringkasan: Dict[str, Any] = {
        "dibuat_pada": datetime.now().astimezone().isoformat(),
        "bytes_diunduh": 0,
        "adegan": [],
        "penanda": {},
    }
    for sc in scenes:
        sid = sc["scene_id"]
        d = data_per_scene[sid]
        ringkasan["adegan"].append({
            "scene_id": sid,
            "region": sc["region"],
            "bg_ok": d["bg_ok"],
            "n_firms_pm3h": len(d["firms_pts"]),
            "sw_label": d["sw_lbl"],
        })

    for penanda, peta_kond in matriks.items():
        pdir = out_root / f"penanda_{penanda}"
        entries = []
        for idx, sc in enumerate(scenes, 1):
            sid = sc["scene_id"]
            kond = peta_kond[sid]
            layers = _tulis_lapisan_adegan(sc, kond, data_per_scene[sid], pdir / sid)
            entries.append({"urutan": idx, "scene_id": sid, "kondisi": kond, "layers": layers})
        qgs_p = tulis_proyek_qgs(penanda, pdir / f"proyek_penanda_{penanda}.qgs", entries)
        _tulis_catatan_csv_dan_readme(penanda, pdir, entries)
        tot_b = sum(f.stat().st_size for f in pdir.rglob("*") if f.is_file())
        tot_f = sum(1 for f in pdir.rglob("*") if f.is_file())
        ringkasan["penanda"][penanda] = {
            "folder": str(pdir),
            "proyek_qgs": str(qgs_p),
            "jumlah_berkas": tot_f,
            "total_bytes": tot_b,
            "kondisi": peta_kond,
        }

    out_root.mkdir(parents=True, exist_ok=True)
    (out_root / "manifest_pilot_v2b.json").write_text(json.dumps(ringkasan, indent=2, ensure_ascii=False), encoding="utf-8")
    return ringkasan


def main() -> int:
    parser = argparse.ArgumentParser(description="Bangun paket pilot anotasi buta v2b terpisah per penanda (A-E).")
    parser.add_argument("--cache-root", default=str(DEFAULT_CACHE_ROOT))
    parser.add_argument("--out", default=str(DEFAULT_OUT_ROOT))
    parser.add_argument("--firms-cache", default=str(DEFAULT_FIRMS_CACHE))
    args = parser.parse_args()
    res = bangun_paket_pilot_v2b(
        cache_root=Path(args.cache_root),
        out_root=Path(args.out),
        firms_cache=Path(args.firms_cache),
    )
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
