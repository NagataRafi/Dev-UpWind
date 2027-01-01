# -*- coding: utf-8 -*-
"""Utilitas anotasi agen (append-only manifest SHA-256, penyegelan uji, & streaming batch).

Aturan keselamatan:
- Tidak membaca .env, PSReadLine, .gemini, maupun label manusia saat membuat usulan.
- Usulan asli yang sudah dibekukan (ada di manifest SHA-256) TIDAK BOLEH ditimpa.
- Usulan adegan uji WAJIB disimpan di D:\\upwind_data\\anotasi_agen\\uji_TERSEGEL\\<scene_id>\\.
- Pengaman ruang disk D: < 3.0 GiB menghentikan unduhan seketika.
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import cv2
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "pipeline"))
sys.path.insert(0, str(REPO_ROOT / "scripts" / "segmentasi_s1"))

from pipeline.config import get_data_dir  # noqa: E402
from pembuat_dataset import KOTAK_GRID  # noqa: E402
from buat_quicklook import _muat_garis_pantai, buat_rgb_tetap, hitung_sudut_glint_min_laut  # noqa: E402
from buat_quicklook_v2 import (  # noqa: E402
    H9_HANDOVER_DATE,
    MIN_FREE_D_GIB,
    _unduh_resampel_dan_hapus,
    hitung_anomali_latar,
    hitung_masker_awan_gabungan,
    hitung_persentil_latar,
    hitung_split_window,
    hitung_std_lokal,
    filter_median_nan,
    periksa_ruang_disk_aman,
    simpan_quicklook_v2b,
)

DEFAULT_AGEN_ROOT = get_data_dir() / "anotasi_agen"
DEFAULT_QLV2_ROOT = get_data_dir() / "quicklook_v2"
DEFAULT_TMP_RAW = get_data_dir() / "tmp_raw_agen"


def sha256_berkas(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def folder_usulan_agen(agen_root: Path, split: str, scene_id: str) -> Path:
    if split == "uji":
        return agen_root / "uji_TERSEGEL" / scene_id
    if split == "latih_val":
        return agen_root / "latih_val" / scene_id
    if split == "pilot_gratis":
        return agen_root / "pilot_gratis" / scene_id
    raise ValueError(f"Split tidak dikenal: {split!r}")


def _manifest_path(agen_root: Path, split: str) -> Path:
    if split == "uji":
        return agen_root / "uji_TERSEGEL" / "manifest_sha256_append_only.jsonl"
    return agen_root / split / "manifest_sha256_append_only.jsonl"


def catat_manifest_append_only(
    agen_root: Path,
    split: str,
    scene_id: str,
    geojson_path: Path,
    catatan_path: Path,
    batch: str,
    status_adegan: str,
) -> Dict[str, Any]:
    """Tambahkan satu baris JSONL SHA-256 (append-only; tolak duplikat scene_id jika sudah beku)."""
    mp = _manifest_path(agen_root, split)
    mp.parent.mkdir(parents=True, exist_ok=True)
    if mp.exists():
        for line in mp.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            if row.get("scene_id") == scene_id:
                raise FileExistsError(f"Usulan {split}/{scene_id} sudah dibekukan di {mp.name}; tidak boleh ditimpa!")
    entry = {
        "ts_utc": datetime.now(timezone.utc).isoformat(),
        "split": split,
        "batch": batch,
        "scene_id": scene_id,
        "status_adegan": status_adegan,
        "geojson": geojson_path.name,
        "geojson_sha256": sha256_berkas(geojson_path),
        "geojson_bytes": geojson_path.stat().st_size,
        "catatan": catatan_path.name,
        "catatan_sha256": sha256_berkas(catatan_path),
        "catatan_bytes": catatan_path.stat().st_size,
    }
    with mp.open("a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return entry


def mask_ke_fitur_geojson(
    mask_bool: np.ndarray,
    bbox: Tuple[float, float, float, float],
    kelas: str,
    sumber: str = "agen",
    catatan_fitur: str = "",
    min_px: int = 12,
    epsilon_px: float = 1.2,
) -> List[Dict[str, Any]]:
    """Konversi masker biner (H, W) menjadi daftar fitur Polygon GeoJSON (EPSG:4326)."""
    if kelas not in ("jelas", "tidak_yakin"):
        raise ValueError(f"Kelas tidak sah: {kelas!r}")
    ltu, lsl, lob, lot = bbox
    h, w = mask_bool.shape
    dx = (lot - lob) / float(w)
    dy = (ltu - lsl) / float(h)
    u8 = (mask_bool.astype(np.uint8) * 255)
    contours, hierarchy = cv2.findContours(u8, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    if hierarchy is None or len(contours) == 0:
        return []
    hier = hierarchy[0]
    feats: List[Dict[str, Any]] = []

    def _px_to_ring(cnt: np.ndarray) -> Optional[List[List[float]]]:
        approx = cv2.approxPolyDP(cnt, epsilon_px, True)
        pts = approx.reshape(-1, 2)
        if pts.shape[0] < 3:
            return None
        ring = []
        for x, y in pts:
            lon = float(np.clip(lob + (float(x) + 0.5) * dx, lob, lot))
            lat = float(np.clip(ltu - (float(y) + 0.5) * dy, lsl, ltu))
            ring.append([round(lon, 5), round(lat, 5)])
        if ring[0] != ring[-1]:
            ring.append(list(ring[0]))
        return ring if len(ring) >= 4 else None

    for i, cnt in enumerate(contours):
        if hier[i][3] != -1:
            continue  # lubang diproses di induknya
        if cv2.contourArea(cnt) < min_px:
            continue
        outer = _px_to_ring(cnt)
        if outer is None:
            continue
        rings = [outer]
        child = hier[i][2]
        while child != -1:
            if cv2.contourArea(contours[child]) >= min_px:
                hole = _px_to_ring(contours[child])
                if hole is not None:
                    rings.append(hole)
            child = hier[child][0]
        feats.append({
            "type": "Feature",
            "properties": {
                "kelas": kelas,
                "sumber": sumber,
                "status_poligon": "usulan_agen",
                "asal": "agen",
                "catatan": catatan_fitur,
            },
            "geometry": {"type": "Polygon", "coordinates": rings},
        })
    return feats


def simpan_usulan_agen(
    agen_root: Path,
    split: str,
    scene_id: str,
    batch: str,
    features: List[Dict[str, Any]],
    status_adegan: str,
    keyakinan_1_5: int,
    alasan: str,
    metode: str,
    lapisan_ditinjau: Sequence[str],
    catatan_tambahan: str = "",
) -> Dict[str, Any]:
    """Simpan GeoJSON + catatan_agen.json + entri manifest SHA-256 append-only (tolak timpa!)."""
    if status_adegan not in ("ada_asap", "tidak_ada_asap", "ambigu"):
        raise ValueError(f"status_adegan tidak sah: {status_adegan!r}")
    if status_adegan == "tidak_ada_asap" and len(features) != 0:
        raise ValueError("Adegan 'tidak_ada_asap' wajib menyimpan GeoJSON kosong!")
    if not (1 <= int(keyakinan_1_5) <= 5):
        raise ValueError("keyakinan_1_5 wajib 1..5")

    sdir = folder_usulan_agen(agen_root, split, scene_id)
    gj_path = sdir / f"anotasi_agen_{scene_id}.geojson"
    ct_path = sdir / "catatan_agen.json"
    if gj_path.exists() or ct_path.exists():
        raise FileExistsError(f"Berkas usulan sudah ada di {sdir}; tidak boleh ditimpa!")
    sdir.mkdir(parents=True, exist_ok=True)

    fc = {
        "type": "FeatureCollection",
        "name": f"anotasi_agen_{scene_id}",
        "crs": {"type": "name", "properties": {"name": "urn:ogc:def:crs:OGC:1.3:CRS84"}},
        "features": features,
    }
    gj_path.write_text(json.dumps(fc, ensure_ascii=False), encoding="utf-8")

    n_jelas = sum(1 for ft in features if (ft.get("properties") or {}).get("kelas") == "jelas")
    n_ty = sum(1 for ft in features if (ft.get("properties") or {}).get("kelas") == "tidak_yakin")
    ct = {
        "scene_id": scene_id,
        "split": split,
        "batch": batch,
        "status_adegan": status_adegan,
        "jumlah_fitur": len(features),
        "jumlah_jelas": n_jelas,
        "jumlah_tidak_yakin": n_ty,
        "keyakinan_1_5": int(keyakinan_1_5),
        "alasan": alasan,
        "metode": metode,
        "lapisan_ditinjau": list(lapisan_ditinjau),
        "dibuat_utc": datetime.now(timezone.utc).isoformat(),
        "catatan_tambahan": catatan_tambahan,
        "label_semi_otomatis_agen": True,
        "tervalidasi_manusia": False,
    }
    ct_path.write_text(json.dumps(ct, indent=2, ensure_ascii=False), encoding="utf-8")
    return catat_manifest_append_only(agen_root, split, scene_id, gj_path, ct_path, batch=batch, status_adegan=status_adegan)


def simpan_overlay_verifikasi(
    rgb: np.ndarray,
    mask_jelas: np.ndarray,
    mask_ty: np.ndarray,
    bbox: Tuple[float, float, float, float],
    scene_id: str,
    out_png: Path,
) -> Path:
    """Render overlay kontur usulan agen di atas RGB untuk verifikasi visual sebelum pembekuan."""
    ltu, lsl, lob, lot = bbox
    extent = [lob, lot, lsl, ltu]
    segs = _muat_garis_pantai(bbox)
    fig, ax = plt.subplots(figsize=(7.2, 5.2), facecolor="white")
    ax.imshow(np.clip(rgb, 0, 1), extent=extent, origin="upper", interpolation="nearest")
    for lo, la in segs:
        ax.plot(lo, la, color="#ffd11a", linewidth=0.65, alpha=0.85)
    if np.any(mask_jelas):
        ax.contour(mask_jelas.astype(float), levels=[0.5], colors=["#ff2020"], linewidths=1.2, extent=extent, origin="upper")
    if np.any(mask_ty):
        ax.contour(mask_ty.astype(float), levels=[0.5], colors=["#ffae00"], linewidths=1.0, linestyles="--", extent=extent, origin="upper")
    ax.set_xlim(lob, lot)
    ax.set_ylim(lsl, ltu)
    pj = 100.0 * float(np.mean(mask_jelas))
    pt = 100.0 * float(np.mean(mask_ty))
    ax.set_title(f"VERIFIKASI {scene_id} | jelas={pj:.2f}% (merah) | tdk_yakin={pt:.2f}% (oranye)", fontsize=9.5, fontweight="bold")
    ax.grid(color="white", alpha=0.3, linestyle="--", linewidth=0.4)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(out_png, dpi=130)
    plt.close(fig)
    return out_png


def simpan_panel_ringan(
    scene_id: str,
    region: str,
    dt_utc: datetime,
    bbox: Tuple[float, float, float, float],
    bands: Dict[str, np.ndarray],
    out_png: Path,
) -> Path:
    """Render panel ringan 2x2 (RGB kuat, B13, B07-B13, awan dingin) tanpa anomali latar."""
    ltu, lsl, lob, lot = bbox
    extent = [lob, lot, lsl, ltu]
    segs = _muat_garis_pantai(bbox)
    rgb = buat_rgb_tetap(bands["B01"], bands["B02"], bands["B03"], max_ref=0.35, gamma=0.80)
    b13 = bands["B13"]
    btd = bands["B07"] - b13
    mask_c = np.isfinite(b13) & (b13 < 265.0)
    mask_b = np.isfinite(btd) & (btd > 20.0)
    glint = hitung_sudut_glint_min_laut(dt_utc, bbox)

    fig, axes = plt.subplots(2, 2, figsize=(12.2, 8.2), facecolor="white")
    ax = axes.ravel()
    fig.suptitle(f"PANEL RINGAN — {scene_id} ({region.upper()}) | {dt_utc.strftime('%Y-%m-%d %H:%M UTC')} | glint_min={glint:.1f}°", fontsize=11.5, fontweight="bold", y=0.975)

    def _h(a, t):
        for lo, la in segs:
            a.plot(lo, la, color="#ffd11a", linewidth=0.7, alpha=0.9)
        a.set_xlim(lob, lot); a.set_ylim(lsl, ltu)
        a.grid(color="white", alpha=0.3, linestyle="--", linewidth=0.4)
        a.set_title(t, fontsize=9.5, fontweight="bold", loc="left")
        a.tick_params(labelsize=7.5)

    ax[0].imshow(rgb, extent=extent, origin="upper", interpolation="nearest")
    _h(ax[0], "(a) RGB kuat (max=0.35, γ=0.80)")
    im1 = ax[1].imshow(b13, extent=extent, origin="upper", cmap="gray_r", vmin=200.0, vmax=310.0, interpolation="nearest")
    _h(ax[1], "(b) B13 TB (K, dingin terang)")
    fig.colorbar(im1, ax=ax[1], fraction=0.042, pad=0.02)
    im2 = ax[2].imshow(btd, extent=extent, origin="upper", cmap="inferno", vmin=0.0, vmax=35.0, interpolation="nearest")
    _h(ax[2], "(c) B07 − B13 (K)")
    fig.colorbar(im2, ax=ax[2], fraction=0.042, pad=0.02)
    dim = (rgb * 0.42).copy()
    dim[mask_c & ~mask_b] = (0.20, 0.85, 1.00)
    dim[mask_b & ~mask_c] = (1.00, 0.65, 0.10)
    dim[mask_c & mask_b] = (0.95, 0.25, 0.85)
    ax[3].imshow(dim, extent=extent, origin="upper", interpolation="nearest")
    _h(ax[3], f"(d) Awan <265K ({100*mask_c.mean():.1f}%) / BTD>20K ({100*mask_b.mean():.1f}%)")

    fig.tight_layout(rect=[0, 0, 1, 0.945])
    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png, dpi=130)
    plt.close(fig)
    return out_png


def unduh_batch_v2b_streaming(
    scenes: Sequence[Dict[str, Any]],
    out_root: Path = DEFAULT_QLV2_ROOT,
    tmp_root: Path = DEFAULT_TMP_RAW,
    log_path: Optional[Path] = None,
    half_window_days: int = 14,
    min_free_gib: float = MIN_FREE_D_GIB,
) -> List[Dict[str, Any]]:
    """Unduh streaming t0 (7 kanal) + latar B01 +-14h untuk adegan v2b yang belum ter-cache, lalu render v2b PNG."""
    hasil = []
    for sc in scenes:
        sid = sc["scene_id"]
        reg = sc["region"]
        d_str = sc["date"]
        kt = sc["key_time_utc"]
        sat0 = sc["sat"]
        is_multi0 = bool(sc.get("multi_seg", int(d_str[:4]) >= 2020))
        bbox = KOTAK_GRID[reg]["bbox"]
        dt_utc = datetime.strptime(f"{d_str} {kt}", "%Y-%m-%d %H%M").replace(tzinfo=timezone.utc)
        png_out = out_root / "v2b" / f"quicklook_v2b_{sid}.png"
        t0_cache = out_root / "cache_t0" / f"{sid}_t0.npz"
        if png_out.is_file() and t0_cache.is_file():
            hasil.append({"scene_id": sid, "status": "skip_sudah_ada", "bytes": 0, "sec": 0.0})
            continue

        t_s = time.perf_counter()
        bytes_dl = 0
        periksa_ruang_disk_aman(out_root, min_free_gib)

        if t0_cache.is_file():
            npz = np.load(t0_cache, allow_pickle=False)
            bands = {f"B{b:02d}": npz[f"B{b:02d}"] for b in (1, 2, 3, 7, 13, 14, 15) if f"B{b:02d}" in npz}
        else:
            t0_cache.parent.mkdir(parents=True, exist_ok=True)
            got, nb, _ = _unduh_resampel_dan_hapus(sat0, d_str, kt, reg, (1, 2, 3, 7, 13, 14, 15), is_multi0, tmp_root, sid, min_free_gib)
            bytes_dl += nb
            bands = {f"B{b:02d}": arr for b, arr in got.items()}
            np.savez_compressed(t0_cache, **bands)

        from datetime import date as _date, timedelta as _td
        d0 = _date.fromisoformat(d_str)
        bg_dir = out_root / "cache_latar" / "B01" / reg
        bg_dir.mkdir(parents=True, exist_ok=True)
        bg_arrays: List[np.ndarray] = []
        bg_miss = 0
        for off in range(-half_window_days, half_window_days + 1):
            if off == 0:
                continue
            dd = d0 + _td(days=off)
            dd_sat = "noaa-himawari9" if dd >= H9_HANDOVER_DATE else "noaa-himawari8"
            dd_multi = dd.year >= 2020
            fp = bg_dir / f"{dd_sat}_{dd.isoformat()}_{kt}_B01.npy"
            if fp.is_file():
                bg_arrays.append(np.load(fp, allow_pickle=False))
                continue
            try:
                got_b, nb, _ = _unduh_resampel_dan_hapus(dd_sat, dd.isoformat(), kt, reg, (1,), dd_multi, tmp_root, f"bg_{sid}", min_free_gib)
                bytes_dl += nb
                np.save(fp, got_b[1])
                bg_arrays.append(got_b[1])
            except RuntimeError:
                raise
            except Exception as exc:
                bg_miss += 1
                if log_path:
                    log_path.parent.mkdir(parents=True, exist_ok=True)
                    with log_path.open("a", encoding="utf-8") as lf:
                        lf.write(f"[{datetime.now().strftime('%H:%M:%S')}] WARN {sid} latar {dd.isoformat()}: {type(exc).__name__}: {exc}\n")

        if len(bg_arrays) >= 3:
            p20 = hitung_persentil_latar(np.stack(bg_arrays, axis=0), persentil=20.0, min_valid=3)
            anom = hitung_anomali_latar(bands["B01"], p20)
        else:
            anom = np.full_like(bands["B01"], np.nan, dtype=np.float32)

        simpan_quicklook_v2b(
            sid, reg, dt_utc, bbox, bands, anom, "B01", half_window_days,
            [], png_out, out_sw_banding=None,
            max_ref=0.35, gamma=0.80, median_anom=3, std_window=5, ambang_std_halus=0.020,
        )
        dt_e = time.perf_counter() - t_s
        rec = {
            "scene_id": sid, "status": "ok", "bg_ok": len(bg_arrays), "bg_miss": bg_miss,
            "bytes": bytes_dl, "sec": round(dt_e, 1),
            "free_d_gib": round(periksa_ruang_disk_aman(out_root, min_free_gib), 2),
        }
        hasil.append(rec)
        print(f"[dl-v2b] {sid}: bg={len(bg_arrays)}/28 miss={bg_miss} {bytes_dl/1e6:.1f} MB / {dt_e:.1f}s free_D={rec['free_d_gib']} GiB", flush=True)
        if log_path:
            log_path.parent.mkdir(parents=True, exist_ok=True)
            with log_path.open("a", encoding="utf-8") as lf:
                lf.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return hasil
