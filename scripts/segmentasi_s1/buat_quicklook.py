# -*- coding: utf-8 -*-
"""Pembuat quicklook anotasi blind untuk fase S1 segmentasi asap Himawari.

Menghasilkan panel 2x2 TANPA label, TANPA keluaran model, dan TANPA petunjuk
strata (positif/negatif/FIRMS/CAMS):
  1. Komposit RGB tampak (R=B03, G=B02, B=B01, peregangan tetap max_ref=0.75, gamma=1.2)
  2. Komposit IR suhu kecerahan B13 (200-310 K, skala abu-abu terbalik: dingin terang)
  3. Selisih IR B07 - B13 (0-35 K; awan air rendah siang umumnya lebih tinggi dari asap)
  4. Peta awan dingin (TB13 < 265 K) di atas latar RGB redup
Semua panel memuat kontur garis pantai (data/coast_ne10m.geojson) dan kisi lintang-bujur.

Juga dapat menulis lapisan QGIS bergeoreferensi (PNG + .pgw + .prj + template GeoJSON kosong)
dengan gaya kompatibel paket anotasi pilot.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "pipeline"))
from pembuat_dataset import KANAL_DESKRIPSI, KANAL_DESKRIPSI_V2, KOTAK_GRID  # noqa: E402
from siapkan_anotasi import PRJ_CONTENT  # noqa: E402

COAST_PATH = REPO_ROOT / "data" / "coast_ne10m.geojson"
HIMAWARI_SSP_LON = 140.7
HIMAWARI_DIST_KM = 42164.17
EARTH_RADIUS_KM = 6378.137


def hitung_sudut_glint_min_laut(dt_utc: datetime, bbox: Tuple[float, float, float, float]) -> float:
    """Hitung sudut glint matahari minimum aproksimasi pada titik kisi kotak (derajat)."""
    ltu, lsl, lob, lot = bbox
    lats = np.linspace(lsl, ltu, 20)[:, None]
    lons = np.linspace(lob, lot, 20)[None, :]
    doy = dt_utc.timetuple().tm_yday
    jam = dt_utc.hour + dt_utc.minute / 60.0 + dt_utc.second / 3600.0
    gamma = 2.0 * math.pi / 365.0 * (doy - 1 + (jam - 12.0) / 24.0)
    eqtime = 229.18 * (
        0.000075 + 0.001868 * math.cos(gamma) - 0.032077 * math.sin(gamma)
        - 0.014615 * math.cos(2 * gamma) - 0.040849 * math.sin(2 * gamma)
    )
    decl = (
        0.006918 - 0.399912 * math.cos(gamma) + 0.070257 * math.sin(gamma)
        - 0.006758 * math.cos(2 * gamma) + 0.000907 * math.sin(2 * gamma)
        - 0.002697 * math.cos(3 * gamma) + 0.00148 * math.sin(3 * gamma)
    )
    tst = jam * 60.0 + eqtime + 4.0 * lons
    ha = np.radians(tst / 4.0 - 180.0)
    phi = np.radians(lats)
    cos_sza = np.clip(np.sin(phi) * math.sin(decl) + np.cos(phi) * math.cos(decl) * np.cos(ha), -1.0, 1.0)
    sza = np.arccos(cos_sza)
    # Vektor matahari ENU (E, N, U)
    sin_sza = np.sin(sza)
    s_e = -np.cos(decl) * np.sin(ha)
    s_n = np.cos(phi) * math.sin(decl) - np.sin(phi) * math.cos(decl) * np.cos(ha)
    s_u = cos_sza
    # Vektor satelit ENU aproksimasi bola
    dlon = np.radians(HIMAWARI_SSP_LON - lons)
    x_sat = HIMAWARI_DIST_KM * np.cos(dlon)
    y_sat = HIMAWARI_DIST_KM * np.sin(dlon)
    z_sat = 0.0
    x_p = EARTH_RADIUS_KM * np.cos(phi) * np.cos(0.0)
    y_p = EARTH_RADIUS_KM * np.cos(phi) * np.sin(0.0)
    z_p = EARTH_RADIUS_KM * np.sin(phi)
    dx, dy, dz = x_sat - x_p, y_sat - y_p, z_sat - z_p
    v_n = -np.sin(phi) * dx + np.cos(phi) * dz
    v_e = dy
    v_u = np.cos(phi) * dx + np.sin(phi) * dz
    vnrm = np.maximum(np.sqrt(v_e * v_e + v_n * v_n + v_u * v_u), 1e-9)
    v_e, v_n, v_u = v_e / vnrm, v_n / vnrm, v_u / vnrm
    # Pantulan spekular matahari: (-s_e, -s_n, s_u)
    snrm = np.maximum(np.sqrt(s_e * s_e + s_n * s_n + s_u * s_u), 1e-9)
    dot = np.clip((-s_e * v_e - s_n * v_n + s_u * v_u) / snrm, -1.0, 1.0)
    glint_deg = np.degrees(np.arccos(dot))
    return float(np.nanmin(glint_deg))


def _muat_garis_pantai(bbox: Tuple[float, float, float, float], coast_path: Path = COAST_PATH) -> List[Tuple[np.ndarray, np.ndarray]]:
    ltu, lsl, lob, lot = bbox
    segs: List[Tuple[np.ndarray, np.ndarray]] = []
    if not coast_path.exists():
        return segs
    data = json.loads(coast_path.read_text(encoding="utf-8"))
    for feat in data.get("features", []):
        geom = feat.get("geometry") or {}
        gt = geom.get("type")
        coords = geom.get("coordinates") or []
        lines = [coords] if gt == "LineString" else coords if gt == "MultiLineString" else []
        for ln in lines:
            arr = np.asarray(ln, dtype=np.float64)
            if arr.ndim != 2 or arr.shape[0] < 2:
                continue
            lo, la = arr[:, 0], arr[:, 1]
            if (lo.max() < lob - 0.5) or (lo.min() > lot + 0.5) or (la.max() < lsl - 0.5) or (la.min() > ltu + 0.5):
                continue
            segs.append((lo, la))
    return segs


def rakit_mosaik_dari_npz(fisik_dir: Path, scene_id: str, region: str) -> Tuple[Dict[str, np.ndarray], Dict]:
    """Merakit mosaik 2D kanal t0 (B01, B02, B03, B07, B13) dari patch 256x256."""
    g_info = KOTAK_GRID[region]
    h, w = g_info["grid_shape"]
    slices = g_info["slices"]

    idx_path = fisik_dir / "dataset_index.json"
    ch_names: Optional[List[str]] = None
    if idx_path.is_file():
        items = json.loads(idx_path.read_text(encoding="utf-8"))
        for it in items:
            if it.get("scene_id") == scene_id and it.get("region") == region:
                ch_names = list(it.get("channels", []))
                break

    first_p = fisik_dir / f"patch_{scene_id}_{region}_p00.npz"
    if not first_p.is_file():
        raise FileNotFoundError(f"Patch tidak ditemukan: {first_p}")
    n_ch = int(np.load(first_p, allow_pickle=False)["features"].shape[0])
    if ch_names is None or len(ch_names) != n_ch:
        ch_names = list(KANAL_DESKRIPSI_V2) if n_ch == 28 else list(KANAL_DESKRIPSI)

    stack_sum = np.zeros((n_ch, h, w), dtype=np.float64)
    cnt = np.zeros((h, w), dtype=np.int32)
    for p_idx, (r0, r1, c0, c1) in enumerate(slices):
        pf = fisik_dir / f"patch_{scene_id}_{region}_p{p_idx:02d}.npz"
        arr = np.load(pf, allow_pickle=False)["features"].astype(np.float64)
        valid = np.isfinite(arr)
        stack_sum[:, r0:r1, c0:c1] += np.where(valid, arr, 0.0)
        cnt[r0:r1, c0:c1] += np.all(valid, axis=0).astype(np.int32)

    denom = np.maximum(cnt, 1)[None, :, :]
    mosaic = np.where(cnt[None, :, :] > 0, stack_sum / denom, np.nan).astype(np.float32)
    bands = {name: mosaic[i] for i, name in enumerate(ch_names)}
    meta = {"region": region, "bbox": g_info["bbox"], "grid_shape": g_info["grid_shape"], "channels": ch_names}
    return bands, meta


def buat_rgb_tetap(b01: np.ndarray, b02: np.ndarray, b03: np.ndarray, max_ref: float = 0.75, gamma: float = 1.2) -> np.ndarray:
    """Peregangan visual tetap gaya pilot (R=B03, G=B02, B=B01)."""
    r = np.clip(np.nan_to_num(b03, nan=0.0) / max_ref, 0.0, 1.0) ** (1.0 / gamma)
    g = np.clip(np.nan_to_num(b02, nan=0.0) / max_ref, 0.0, 1.0) ** (1.0 / gamma)
    b = np.clip(np.nan_to_num(b01, nan=0.0) / max_ref, 0.0, 1.0) ** (1.0 / gamma)
    return np.stack([r, g, b], axis=-1).astype(np.float32)


def simpan_quicklook_dan_paket(
    scene_id: str,
    region: str,
    bands: Dict[str, np.ndarray],
    out_dir: Path,
    dt_utc: Optional[datetime] = None,
    export_qgis: bool = True,
    coast_path: Path = COAST_PATH,
) -> Dict[str, str]:
    """Membuat PNG quicklook 2x2 blind (+ opsional paket layer QGIS)."""
    g_info = KOTAK_GRID[region]
    ltu, lsl, lob, lot = g_info["bbox"]
    h, w = g_info["grid_shape"]
    extent = [lob, lot, lsl, ltu]

    b01 = bands["t0_B01_albedo"]
    b02 = bands["t0_B02_albedo"]
    b03 = bands["t0_B03_albedo"]
    b07 = bands["t0_B07_TB_kelvin"]
    b13 = bands["t0_B13_TB_kelvin"]
    diff_7_13 = b07 - b13
    rgb = buat_rgb_tetap(b01, b02, b03)
    cold = np.isfinite(b13) & (b13 < 265.0)
    f_cold = float(np.mean(cold)) * 100.0

    glint_txt = ""
    if dt_utc is not None:
        gmin = hitung_sudut_glint_min_laut(dt_utc, g_info["bbox"])
        if gmin < 35.0:
            glint_txt = f" | PERINGATAN SUN GLINT ({gmin:.1f} deg)"
        else:
            glint_txt = f" | glint min {gmin:.1f} deg"

    segs = _muat_garis_pantai(g_info["bbox"], coast_path=coast_path)

    def _overlay(ax):
        for lo, la in segs:
            ax.plot(lo, la, color="#ffd000", linewidth=0.75, alpha=0.9)
        ax.set_xlim(lob, lot)
        ax.set_ylim(lsl, ltu)
        ax.set_xticks(np.arange(math.ceil(lob), math.floor(lot) + 0.1, 1.0))
        ax.set_yticks(np.arange(math.ceil(lsl), math.floor(ltu) + 0.1, 1.0))
        ax.grid(color="white", alpha=0.35, linestyle="--", linewidth=0.5)
        ax.tick_params(labelsize=7)

    fig, axes = plt.subplots(2, 2, figsize=(12.0, 8.6), constrained_layout=True)
    waktu_str = dt_utc.strftime("%Y-%m-%d %H:%M UTC") if dt_utc else scene_id
    fig.suptitle(
        f"QUICKLOOK BLIND S1 — {scene_id} ({region.upper()}) | {waktu_str}{glint_txt}\n"
        f"Tanpa label & tanpa prediksi model | Fraksi awan dingin (TB13<265K): {f_cold:.1f}%",
        fontsize=10.5,
        fontweight="bold",
    )

    axes[0, 0].imshow(rgb, extent=extent, origin="upper")
    axes[0, 0].set_title("1. RGB Tampak (B03/B02/B01, max_ref=0.75, gamma=1.2)", fontsize=9)
    _overlay(axes[0, 0])

    im1 = axes[0, 1].imshow(b13, extent=extent, origin="upper", cmap="gray_r", vmin=200.0, vmax=310.0)
    axes[0, 1].set_title("2. IR Termal B13 (TB K, 200-310; dingin=terang)", fontsize=9)
    _overlay(axes[0, 1])
    plt.colorbar(im1, ax=axes[0, 1], fraction=0.04, pad=0.02, label="K")

    im2 = axes[1, 0].imshow(diff_7_13, extent=extent, origin="upper", cmap="inferno", vmin=0.0, vmax=35.0)
    axes[1, 0].set_title("3. Selisih IR B07 - B13 (K, 0-35; awan rendah tinggi)", fontsize=9)
    _overlay(axes[1, 0])
    plt.colorbar(im2, ax=axes[1, 0], fraction=0.04, pad=0.02, label="K")

    dim_bg = (rgb * 0.65).copy()
    dim_bg[cold] = np.array([0.0, 0.85, 1.0], dtype=np.float32)
    axes[1, 1].imshow(dim_bg, extent=extent, origin="upper")
    axes[1, 1].set_title("4. Peta Awan Dingin (cyan: TB13 < 265 K) + Pantai", fontsize=9)
    _overlay(axes[1, 1])

    out_dir.mkdir(parents=True, exist_ok=True)
    ql_path = out_dir / f"quicklook_{scene_id}_{region}.png"
    fig.savefig(ql_path, dpi=130)
    plt.close(fig)

    hasil = {"quicklook_png": str(ql_path)}
    if export_qgis:
        pgw_content = f"0.01\n0.0\n0.0\n-0.01\n{lob + 0.005:.3f}\n{ltu - 0.005:.3f}\n"
        Image.fromarray((rgb * 255.0).astype(np.uint8)).save(out_dir / "rgb.png")
        tb13_u8 = np.clip((np.nan_to_num(b13, nan=300.0) - 200.0) / 110.0, 0.0, 1.0) * 255.0
        Image.fromarray(tb13_u8.astype(np.uint8)).save(out_dir / "tb13.png")
        d_u8 = np.clip(np.nan_to_num(diff_7_13, nan=0.0) / 35.0, 0.0, 1.0) * 255.0
        Image.fromarray(d_u8.astype(np.uint8)).save(out_dir / "b07_minus_b13.png")
        Image.fromarray(cold.astype(np.uint8) * 255).save(out_dir / "awan_dingin.png")
        for stem in ("rgb", "tb13", "b07_minus_b13", "awan_dingin"):
            (out_dir / f"{stem}.pgw").write_text(pgw_content, encoding="utf-8")
            (out_dir / f"{stem}.prj").write_text(PRJ_CONTENT, encoding="utf-8")
        tpl = {
            "type": "FeatureCollection",
            "name": f"template_anotasi_{region}_{scene_id}",
            "crs": {"type": "name", "properties": {"name": "urn:ogc:def:crs:OGC:1.3:CRS84"}},
            "features": [],
        }
        tpl_path = out_dir / f"template_anotasi_{region}.geojson"
        tpl_path.write_text(json.dumps(tpl, indent=2), encoding="utf-8")
        hasil["template_geojson"] = str(tpl_path)
    return hasil


def main() -> None:
    parser = argparse.ArgumentParser(description="Buat quicklook blind S1 (tanpa label/model) dari folder .npz.")
    parser.add_argument("--fisik", required=True, help="Folder berisi patch_<scene_id>_<region>_p0X.npz")
    parser.add_argument("--scene-id", required=True)
    parser.add_argument("--region", required=True, choices=["kalteng", "riau"])
    parser.add_argument("--waktu-utc", default=None, help="ISO UTC mis. 2023-10-02T03:00:00Z")
    parser.add_argument("--out", required=True, help="Folder keluaran di D:\\upwind_data\\...")
    parser.add_argument("--tanpa-qgis", action="store_true")
    args = parser.parse_args()

    dt_utc = None
    if args.waktu_utc:
        dt_utc = datetime.fromisoformat(args.waktu_utc.replace("Z", "+00:00")).astimezone(timezone.utc)
    bands, _ = rakit_mosaik_dari_npz(Path(args.fisik), args.scene_id, args.region)
    res = simpan_quicklook_dan_paket(
        args.scene_id, args.region, bands, Path(args.out), dt_utc=dt_utc, export_qgis=not args.tanpa_qgis
    )
    print(json.dumps(res, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
