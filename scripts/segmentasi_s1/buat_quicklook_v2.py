# -*- coding: utf-8 -*-
"""Generator quicklook v2 (bantuan visual buta untuk anotator, TANPA label/prediksi).

Catatan:
- Tidak mengubah scripts/segmentasi_s1/buat_quicklook.py, pipeline/, maupun berkas terkunci.
- TIDAK mengunduh apa pun secara bawaan; unduhan jaringan hanya berjalan bila pengguna
  menjalankan dengan bendera eksplisit `--unduh` setelah menyetujui estimasi biaya (`--estimasi`).
- Tidak membaca berkas .env, PSReadLine, maupun anotasi uji (.geojson/.csv).
- Tidak mencetak kunci FIRMS bila `FIRMS_MAP_KEY` tersedia di lingkungan.

Panel (2x3, satu slot terakhir untuk legenda & catatan batas metode):
  (a) Komposit RGB tampak (R=B03, G=B02, B=B01) peregangan kuat (bawaan max_ref=0,35; gamma=0,8)
  (b) Anomali reflektansi B03 (atau B01) terhadap persentil ke-20 latar (jam UTC sama, skala diverging)
  (c) Split-window IR: TB13 - TB15 (fallback TB13 - TB14 bila B15 tidak tersedia)
  (d) Masker awan gabungan: awan dingin (TB13 < ambang) ATAU BTD tinggi (B07 - B13 > ambang)
  (e) Titik hotspot FIRMS +-3 jam (titik kecil, bukan poligon) dari cache lokal / env API
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import shutil
import sys
import time
import urllib.parse
import urllib.request
import warnings
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np
from PIL import Image, ImageDraw
from numpy.lib.stride_tricks import sliding_window_view

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "pipeline"))
sys.path.insert(0, str(REPO_ROOT / "scripts" / "segmentasi_s1"))

from pipeline.config import get_data_dir  # noqa: E402
from buat_quicklook import _muat_garis_pantai, buat_rgb_tetap, hitung_sudut_glint_min_laut  # noqa: E402  (read-only reuse)
from navigasi_ahi import penjaga_grid_rektifikasi, resampel_ke_grid  # noqa: E402
from olah_himawari_fm1 import potong_lalo, tb_ir  # noqa: E402
from pembuat_dataset import KOTAK_GRID, muat_satu_berkas_band, saring_sentinel  # noqa: E402
from unduh_dan_bangun_s1 import _daftar_objek_s3, _pilih_objek_band_seg, _unduh_satu_berkas  # noqa: E402

H9_HANDOVER_DATE = date(2022, 12, 13)

# Ukuran terukur AWS S3 ListObjectsV2 (2026-12-26) [Terukur] pada MB desimal
BAND_MB_MULTI_RIAU = {1: 22.0, 2: 22.1, 3: 84.6, 7: 5.7, 13: 6.1, 14: 6.0, 15: 5.9}  # S0510+S0610
BAND_MB_MULTI_KALTENG = {1: 10.9, 2: 10.9, 3: 41.9, 7: 2.9, 13: 3.0, 14: 3.0, 15: 2.95}  # S0610
BAND_MB_SINGLE_2019 = {1: 84.0, 2: 87.0, 3: 86.2, 7: 22.9, 13: 23.9, 14: 23.9, 15: 23.3}  # S0101 (B03 R10)

DEFAULT_OUT_DIR = get_data_dir() / "quicklook_v2"
DEFAULT_LOG_DIR = get_data_dir() / "laporan_lokal" / "quicklook_v2"
DEFAULT_TMP_RAW = get_data_dir() / "tmp_raw_qlv2"
DEFAULT_FIRMS_CACHE = get_data_dir() / "kerawanan_cache" / "firms"
MIN_FREE_D_GIB = 3.0

# Daftar tetap 11 adegan batch pilot quicklook v2 sesuai urutan persetujuan pengguna
PILOT_V2_SCENES: List[Dict[str, Any]] = [
    {"scene_id": "kalteng_2023-09-25_0700", "region": "kalteng", "date": "2023-09-25", "key_time_utc": "0700", "sat": "noaa-himawari9", "multi_seg": True, "kelompok": "kering_pilot", "buat_gif": True},
    {"scene_id": "kalteng_2023-08-20_0600", "region": "kalteng", "date": "2023-08-20", "key_time_utc": "0600", "sat": "noaa-himawari9", "multi_seg": True, "kelompok": "kering_pilot", "buat_gif": True},
    {"scene_id": "riau_2025-08-02_0700", "region": "riau", "date": "2025-08-02", "key_time_utc": "0700", "sat": "noaa-himawari9", "multi_seg": True, "kelompok": "kering_pilot", "buat_gif": True},
    {"scene_id": "riau_2023-10-14_0100", "region": "riau", "date": "2023-10-14", "key_time_utc": "0100", "sat": "noaa-himawari9", "multi_seg": True, "kelompok": "kering_pilot", "buat_gif": False},
    {"scene_id": "riau_2024-03-09_0200", "region": "riau", "date": "2024-03-09", "key_time_utc": "0200", "sat": "noaa-himawari9", "multi_seg": True, "kelompok": "negatif_basah_pengganti", "buat_gif": False},
    {"scene_id": "kalteng_2025-04-18_0400", "region": "kalteng", "date": "2025-04-18", "key_time_utc": "0400", "sat": "noaa-himawari9", "multi_seg": True, "kelompok": "negatif_basah_pengganti", "buat_gif": False},
    {"scene_id": "riau_2020-08-21_0600", "region": "riau", "date": "2020-08-21", "key_time_utc": "0600", "sat": "noaa-himawari8", "multi_seg": True, "kelompok": "pembanding", "buat_gif": False},
    {"scene_id": "riau_2022-04-18_0600", "region": "riau", "date": "2022-04-18", "key_time_utc": "0600", "sat": "noaa-himawari8", "multi_seg": True, "kelompok": "pembanding", "buat_gif": False},
    {"scene_id": "riau_2022-07-04_0300", "region": "riau", "date": "2022-07-04", "key_time_utc": "0300", "sat": "noaa-himawari8", "multi_seg": True, "kelompok": "pembanding", "buat_gif": False},
    {"scene_id": "kalteng_2019-10-25_0500", "region": "kalteng", "date": "2019-10-25", "key_time_utc": "0500", "sat": "noaa-himawari8", "multi_seg": False, "kelompok": "pembanding", "buat_gif": False},
    {"scene_id": "kalteng_2020-02-17_0400", "region": "kalteng", "date": "2020-02-17", "key_time_utc": "0400", "sat": "noaa-himawari8", "multi_seg": True, "kelompok": "pembanding", "buat_gif": False},
]


def hitung_persentil_latar(stack_ref: np.ndarray, persentil: float = 20.0, min_valid: int = 3) -> np.ndarray:
    """Hitung latar persentil (bawaan p20) per piksel dari tumpukan [N, H, W].

    Piksel dengan jumlah observasi valid < min_valid dikembalikan sebagai NaN
    agar tidak menipu anotator dengan latar satu-dua hari saja.
    """
    arr = np.asarray(stack_ref, dtype=np.float32)
    if arr.ndim != 3:
        raise ValueError(f"Harapkan tumpukan 3D [N, H, W], diterima {arr.shape}")
    if arr.shape[0] == 0:
        raise ValueError("Tumpukan latar kosong")
    n_valid = np.sum(np.isfinite(arr), axis=0)
    out = np.full(arr.shape[1:], np.nan, dtype=np.float32)
    ok = n_valid >= min_valid
    if np.any(ok):
        vals = np.nanpercentile(arr[:, ok], persentil, axis=0)
        out[ok] = vals.astype(np.float32)
    return out


def hitung_anomali_latar(
    target_ref: np.ndarray,
    latar_p: np.ndarray,
    offset_geometri: Tuple[int, int] = (0, 0),
) -> np.ndarray:
    """Hitung anomali reflektansi (target - latar), dengan opsi geseran integer (dy, dx)."""
    tgt = np.asarray(target_ref, dtype=np.float32)
    bg = np.asarray(latar_p, dtype=np.float32)
    dy, dx = offset_geometri
    if dy != 0 or dx != 0:
        shifted = np.full_like(bg, np.nan)
        h, w = bg.shape
        src_y0 = max(0, -dy)
        src_y1 = min(h, h - dy)
        dst_y0 = max(0, dy)
        dst_y1 = min(h, h + dy)
        src_x0 = max(0, -dx)
        src_x1 = min(w, w - dx)
        dst_x0 = max(0, dx)
        dst_x1 = min(w, w + dx)
        if src_y1 > src_y0 and src_x1 > src_x0:
            shifted[dst_y0:dst_y1, dst_x0:dst_x1] = bg[src_y0:src_y1, src_x0:src_x1]
        bg = shifted
    return (tgt - bg).astype(np.float32)


def hitung_split_window(
    tb13: np.ndarray,
    tb15: Optional[np.ndarray] = None,
    tb14: Optional[np.ndarray] = None,
) -> Tuple[np.ndarray, str]:
    """Hitung selisih split-window TB13 - TB15, fallback ke TB13 - TB14 bila B15 absen."""
    t13 = np.asarray(tb13, dtype=np.float32)
    if tb15 is not None:
        return (t13 - np.asarray(tb15, dtype=np.float32)).astype(np.float32), "B13 − B15"
    if tb14 is not None:
        return (t13 - np.asarray(tb14, dtype=np.float32)).astype(np.float32), "B13 − B14"
    return np.full_like(t13, np.nan, dtype=np.float32), "B13 − B15/B14 (tidak tersedia)"


def hitung_masker_awan_gabungan(
    tb13: np.ndarray,
    tb07: np.ndarray,
    ambang_dingin_k: float = 265.0,
    ambang_btd_k: float = 20.0,
) -> Dict[str, np.ndarray]:
    """Masker awan dingin (TB13 < ambang) dan BTD siang tinggi (B07 - B13 > ambang)."""
    t13 = np.asarray(tb13, dtype=np.float32)
    t07 = np.asarray(tb07, dtype=np.float32)
    btd = t07 - t13
    dingin = np.isfinite(t13) & (t13 < ambang_dingin_k)
    btd_tinggi = np.isfinite(btd) & (btd > ambang_btd_k)
    return {
        "dingin": dingin,
        "btd_tinggi": btd_tinggi,
        "gabungan": dingin | btd_tinggi,
        "btd_k": btd.astype(np.float32),
    }


def hitung_std_lokal(arr: np.ndarray, jendela: int = 5) -> np.ndarray:
    """Simpangan baku lokal nan-safe pada jendela persegi ganjil (bawaan 5x5)."""
    if jendela < 1 or jendela % 2 == 0:
        raise ValueError(f"Ukuran jendela harus ganjil >= 1, diterima {jendela}")
    data = np.asarray(arr, dtype=np.float32)
    h, w = data.shape
    pad = jendela // 2
    padded = np.pad(data, pad, mode="constant", constant_values=np.nan)
    s = np.zeros((h, w), dtype=np.float64)
    s2 = np.zeros((h, w), dtype=np.float64)
    cnt = np.zeros((h, w), dtype=np.int32)
    for dy in range(jendela):
        for dx in range(jendela):
            sub = padded[dy:dy + h, dx:dx + w]
            fin = np.isfinite(sub)
            v = np.where(fin, sub, 0.0).astype(np.float64)
            s += v
            s2 += v * v
            cnt += fin.astype(np.int32)
    out = np.full((h, w), np.nan, dtype=np.float32)
    ok = cnt >= 2
    if np.any(ok):
        mean = s[ok] / cnt[ok]
        var = np.maximum(0.0, (s2[ok] / cnt[ok]) - mean * mean)
        out[ok] = np.sqrt(var).astype(np.float32)
    return out


def filter_median_nan(arr: np.ndarray, jendela: int = 3) -> np.ndarray:
    """Filter median 2D nan-safe pada jendela persegi ganjil (<=1 berarti tanpa filter)."""
    data = np.asarray(arr, dtype=np.float32)
    if jendela is None or jendela <= 1:
        return data.copy()
    if jendela % 2 == 0:
        raise ValueError(f"Ukuran jendela median harus ganjil >= 1, diterima {jendela}")
    pad = jendela // 2
    padded = np.pad(data, pad, mode="constant", constant_values=np.nan)
    win = sliding_window_view(padded, (jendela, jendela))
    has_fin = np.isfinite(win).any(axis=(-2, -1))
    out = np.full(data.shape, np.nan, dtype=np.float32)
    if np.any(has_fin):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            out[has_fin] = np.nanmedian(win[has_fin], axis=(-2, -1)).astype(np.float32)
    return out


def hitung_rentang_persentil(
    arr: np.ndarray,
    p_bawah: float = 2.0,
    p_atas: float = 98.0,
    fallback: Tuple[float, float] = (0.0, 8.0),
) -> Tuple[float, float]:
    """Hitung batas warna (p_bawah, p_atas) adegan dengan fallback bila tak valid."""
    fin = np.asarray(arr, dtype=np.float32)
    fin = fin[np.isfinite(fin)]
    if fin.size == 0:
        return fallback
    lo, hi = np.percentile(fin, [p_bawah, p_atas])
    if (not np.isfinite(lo)) or (not np.isfinite(hi)) or hi <= lo:
        return fallback
    return float(lo), float(hi)


def _parse_firms_dt(acq_date: str, acq_time: str) -> Optional[datetime]:
    t = str(acq_time).strip().zfill(4)
    if len(acq_date) < 10 or len(t) != 4 or not t.isdigit():
        return None
    try:
        return datetime(
            int(acq_date[0:4]), int(acq_date[5:7]), int(acq_date[8:10]),
            int(t[0:2]), int(t[2:4]), tzinfo=timezone.utc,
        )
    except ValueError:
        return None


def muat_firms_jendela_lokal(
    cache_root: Path,
    region: str,
    dt_utc: datetime,
    bbox: Tuple[float, float, float, float],
    setengah_jam: float = 3.0,
) -> List[Dict[str, Any]]:
    """Baca titik FIRMS +-3 jam dari cache CSV lokal (tanpa jaringan & tanpa baca .env)."""
    ltu, lsl, lob, lot = bbox
    t_min = dt_utc - timedelta(hours=setengah_jam)
    t_max = dt_utc + timedelta(hours=setengah_jam)
    seen = set()
    pts: List[Dict[str, Any]] = []
    if not cache_root.exists():
        return pts

    # Cari semua CSV milik region yang mungkin mencakup tanggal target (+-1 hari UTC)
    months = {t_min.strftime("%Y-%m"), dt_utc.strftime("%Y-%m"), t_max.strftime("%Y-%m")}
    dates = {t_min.strftime("%Y-%m-%d"), dt_utc.strftime("%Y-%m-%d"), t_max.strftime("%Y-%m-%d")}
    csv_files: List[Path] = []
    for prod in sorted(cache_root.iterdir()):
        reg_dir = prod / region
        if not reg_dir.is_dir():
            continue
        for fp in sorted(reg_dir.glob("*.csv")):
            nm = fp.name
            m_date = re.search(r"(\d{4}-\d{2}-\d{2})", nm)
            if m_date:
                try:
                    fd = date.fromisoformat(m_date.group(1))
                except ValueError:
                    fd = None
                if fd is not None:
                    m_span = re.search(r"_(\d+)d\.csv$", nm)
                    span_days = int(m_span.group(1)) if m_span else 1
                    fd_end = fd + timedelta(days=max(span_days, 1) - 1)
                    if fd <= t_max.date() and fd_end >= t_min.date():
                        csv_files.append(fp)
                    continue
            if any(m in nm for m in months) or any(d in nm for d in dates):
                csv_files.append(fp)

    for fp in csv_files:
        try:
            with fp.open("r", encoding="utf-8", errors="replace", newline="") as f:
                for row in csv.DictReader(f):
                    ad = row.get("acq_date", "")
                    at = row.get("acq_time", "")
                    dt_r = _parse_firms_dt(ad, at)
                    if dt_r is None or not (t_min <= dt_r <= t_max):
                        continue
                    try:
                        lat = float(row["latitude"])
                        lon = float(row["longitude"])
                    except (KeyError, ValueError):
                        continue
                    if not (lsl <= lat <= ltu and lob <= lon <= lot):
                        continue
                    key = (round(lat, 5), round(lon, 5), ad, at.zfill(4))
                    if key in seen:
                        continue
                    seen.add(key)
                    pts.append({"lat": lat, "lon": lon, "dt_utc": dt_r.isoformat(), "sumber": fp.parent.parent.name})
        except OSError:
            continue
    return pts


def estimasi_biaya_latar(
    scenes: Sequence[Dict[str, Any]],
    half_window_days: int = 14,
    stride: int = 1,
    bg_bands: Tuple[int, ...] = (1, 3),
    include_t0: bool = True,
    shared_cache: bool = True,
    throughput_mbs: float = 0.65,
) -> Dict[str, Any]:
    """Hitung estimasi jumlah berkas, GB mentah, dan menit unduh tanpa koneksi jaringan."""
    seen = set()
    bg_files = 0
    bg_mb = 0.0
    t0_files = 0
    t0_mb = 0.0

    for sc in scenes:
        d0 = date.fromisoformat(sc["date"])
        reg = sc["region"]
        hr = sc["key_time_utc"]
        is_multi0 = bool(sc.get("multi_seg", d0.year >= 2020))

        if include_t0:
            tbl = BAND_MB_SINGLE_2019 if not is_multi0 else (BAND_MB_MULTI_RIAU if reg == "riau" else BAND_MB_MULTI_KALTENG)
            n_seg = 2 if (is_multi0 and reg == "riau") else 1
            for b in (1, 2, 3, 7, 13, 14, 15):
                t0_files += n_seg
                t0_mb += tbl[b]

        for off in range(-half_window_days, half_window_days + 1, stride):
            if off == 0:
                continue
            dt = d0 + timedelta(days=off)
            sat = "noaa-himawari9" if dt >= H9_HANDOVER_DATE else "noaa-himawari8"
            is_multi = dt.year >= 2020
            if not is_multi:
                segs = ("S0101",)
                tbl = BAND_MB_SINGLE_2019
            elif reg == "riau":
                segs = ("S0510", "S0610")
                tbl = BAND_MB_MULTI_RIAU
            else:
                segs = ("S0610",)
                tbl = BAND_MB_MULTI_KALTENG
            for b in bg_bands:
                per_seg = tbl[b] / len(segs)
                for seg in segs:
                    k = (sat, dt.isoformat(), hr, b, seg)
                    if (not shared_cache) or (k not in seen):
                        seen.add(k)
                        bg_files += 1
                        bg_mb += per_seg

    tot_files = bg_files + t0_files
    tot_mb = bg_mb + t0_mb
    return {
        "n_adegan": len(scenes),
        "half_window_days": half_window_days,
        "stride": stride,
        "bg_bands": list(bg_bands),
        "shared_cache": shared_cache,
        "bg_files": bg_files,
        "bg_gb": round(bg_mb / 1000.0, 3),
        "bg_menit_pada_laju": round(bg_mb / max(throughput_mbs, 1e-6) / 60.0, 1),
        "t0_files": t0_files,
        "t0_gb": round(t0_mb / 1000.0, 3),
        "t0_menit_pada_laju": round(t0_mb / max(throughput_mbs, 1e-6) / 60.0, 1),
        "total_files": tot_files,
        "total_gb": round(tot_mb / 1000.0, 3),
        "total_menit_pada_laju": round(tot_mb / max(throughput_mbs, 1e-6) / 60.0, 1),
        "throughput_mbs": throughput_mbs,
    }


def simpan_quicklook_v2(
    scene_id: str,
    region: str,
    dt_utc: datetime,
    bbox: Tuple[float, float, float, float],
    bands: Dict[str, np.ndarray],
    anomali: np.ndarray,
    anomali_band: str,
    half_window_days: int,
    firms_pts: Sequence[Dict[str, Any]],
    out_path: Path,
    max_ref: float = 0.35,
    gamma: float = 0.8,
    anom_vmin: float = -0.15,
    anom_vmax: float = 0.15,
    ambang_dingin_k: float = 265.0,
    ambang_btd_k: float = 20.0,
    sw_vmin: float = -1.0,
    sw_vmax: float = 5.0,
    firms_sumber_label: str = "",
) -> Path:
    """Render panel 2x3 quicklook v2 buta (TANPA label, TANPA prediksi model)."""
    ltu, lsl, lob, lot = bbox
    extent = [lob, lot, lsl, ltu]
    segs = _muat_garis_pantai(bbox)

    rgb = buat_rgb_tetap(bands["B01"], bands["B02"], bands["B03"], max_ref=max_ref, gamma=gamma)
    sw_arr, sw_lbl = hitung_split_window(bands["B13"], tb15=bands.get("B15"), tb14=bands.get("B14"))
    mask_info = hitung_masker_awan_gabungan(bands["B13"], bands["B07"], ambang_dingin_k=ambang_dingin_k, ambang_btd_k=ambang_btd_k)

    fig, axes = plt.subplots(2, 3, figsize=(15.0, 8.6), facecolor="white")
    ax_list = axes.ravel()
    judul_waktu = dt_utc.strftime("%Y-%m-%d %H:%M UTC")
    fig.suptitle(
        f"QUICKLOOK v2 (BUTA) — {scene_id} ({region.upper()}) | {judul_waktu}",
        fontsize=12.5, fontweight="bold", y=0.975,
    )

    def _hias(ax, title: str) -> None:
        for lo, la in segs:
            ax.plot(lo, la, color="#ffd11a", linewidth=0.75, alpha=0.95, zorder=4)
        ax.set_xlim(lob, lot)
        ax.set_ylim(lsl, ltu)
        ax.grid(color="white", alpha=0.35, linestyle="--", linewidth=0.5, zorder=3)
        ax.set_title(title, fontsize=10.0, fontweight="bold", loc="left", pad=4)
        ax.tick_params(labelsize=8.0)

    # (a) RGB peregangan kuat
    ax_list[0].imshow(rgb, extent=extent, origin="upper", interpolation="nearest", zorder=1)
    _hias(ax_list[0], f"(a) RGB kuat (max_ref={max_ref:.2f}, gamma={gamma:.2f})")

    # (b) Anomali reflektansi terhadap p20 latar (diverging)
    im_b = ax_list[1].imshow(
        anomali, extent=extent, origin="upper",
        cmap="RdBu_r", vmin=anom_vmin, vmax=anom_vmax, interpolation="nearest", zorder=1,
    )
    _hias(ax_list[1], f"(b) Anomali {anomali_band} − p20 (±{half_window_days}h)")
    cb_b = fig.colorbar(im_b, ax=ax_list[1], fraction=0.042, pad=0.02, extend="both")
    cb_b.set_label(f"Δ reflektansi {anomali_band}", fontsize=8.0)
    cb_b.ax.tick_params(labelsize=7.5)

    # (c) Split-window B13-B15 (fallback B13-B14)
    im_c = ax_list[2].imshow(
        sw_arr, extent=extent, origin="upper",
        cmap="RdBu_r", vmin=sw_vmin, vmax=sw_vmax, interpolation="nearest", zorder=1,
    )
    _hias(ax_list[2], f"(c) Split-window {sw_lbl} (K)")
    cb_c = fig.colorbar(im_c, ax=ax_list[2], fraction=0.042, pad=0.02, extend="both")
    cb_c.set_label("TB (K)", fontsize=8.0)
    cb_c.ax.tick_params(labelsize=7.5)

    # (d) Penutup awan gabungan (dingin + BTD tinggi)
    dim = (rgb * 0.42).copy()
    only_cold = mask_info["dingin"] & (~mask_info["btd_tinggi"])
    only_btd = mask_info["btd_tinggi"] & (~mask_info["dingin"])
    both = mask_info["dingin"] & mask_info["btd_tinggi"]
    dim[only_cold] = np.array([0.20, 0.85, 1.00], dtype=np.float32)
    dim[only_btd] = np.array([1.00, 0.65, 0.10], dtype=np.float32)
    dim[both] = np.array([0.95, 0.25, 0.85], dtype=np.float32)
    ax_list[3].imshow(dim, extent=extent, origin="upper", interpolation="nearest", zorder=1)
    _hias(ax_list[3], f"(d) Awan dingin (<{ambang_dingin_k:.0f}K) / BTD (>{ambang_btd_k:.0f}K)")
    f_c = 100.0 * float(np.mean(mask_info["dingin"]))
    f_b = 100.0 * float(np.mean(mask_info["btd_tinggi"]))
    f_u = 100.0 * float(np.mean(mask_info["gabungan"]))
    ax_list[3].legend(
        handles=[
            mpatches.Patch(color=(0.20, 0.85, 1.00), label=f"TB13<{ambang_dingin_k:.0f}K ({f_c:.1f}%)"),
            mpatches.Patch(color=(1.00, 0.65, 0.10), label=f"B07−B13>{ambang_btd_k:.0f}K ({f_b:.1f}%)"),
            mpatches.Patch(color=(0.95, 0.25, 0.85), label=f"Keduanya (gab={f_u:.1f}%)"),
        ],
        loc="lower right", fontsize=7.5, framealpha=0.90,
    )

    # (e) Titik hotspot FIRMS +-3 jam (titik kecil, bukan poligon)
    ax_list[4].imshow(rgb * 0.65, extent=extent, origin="upper", interpolation="nearest", zorder=1)
    if firms_pts:
        lons_p = [p["lon"] for p in firms_pts]
        lats_p = [p["lat"] for p in firms_pts]
        ax_list[4].scatter(lons_p, lats_p, s=6.0, c="#ff2a2a", edgecolors="none", alpha=0.9, zorder=5, label=f"n={len(firms_pts)}")
        ax_list[4].legend(loc="lower right", fontsize=8.0, framealpha=0.90)
    else:
        ax_list[4].text(
            0.5, 0.5, "Titik FIRMS ±3 jam\ntidak tersedia",
            transform=ax_list[4].transAxes, ha="center", va="center",
            fontsize=9.5, color="white", bbox=dict(facecolor="black", alpha=0.55, boxstyle="round"),
            zorder=6,
        )
    lbl_e = f"(e) Hotspot FIRMS ±3 jam (n={len(firms_pts)})"
    if firms_sumber_label:
        lbl_e += f" [{firms_sumber_label}]"
    _hias(ax_list[4], lbl_e)

    # Panel ke-6: catatan batas metode (tanpa prediksi/label)
    ax_list[5].axis("off")
    catatan = (
        "CATATAN PENGGUNAAN (BANTUAN VISUAL BUTA)\n\n"
        "• Tanpa label dan tanpa keluaran model.\n"
        f"• Anomali (b) dihitung terhadap p20 ±{half_window_days} hari\n"
        "  pada jam UTC yang sama (tahan awan, bukan\n"
        "  jaminan bebas awan).\n"
        "• Keterbatasan:\n"
        "  - Awan & glint juga menaikkan anomali.\n"
        "  - Lapisan tipis di permukaan terang sulit\n"
        "    dibedakan dari latar.\n"
        "  - Titik FIRMS hanya referensi ±3 jam,\n"
        "    bukan batas piksel.\n"
    )
    ax_list[5].text(
        0.04, 0.94, catatan, transform=ax_list[5].transAxes,
        va="top", ha="left", fontsize=9.0, family="DejaVu Sans",
        bbox=dict(facecolor="#f6f8fa", edgecolor="#cccccc", boxstyle="round,pad=0.6"),
    )

    plt.tight_layout(rect=[0.0, 0.0, 1.0, 0.945])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    return out_path


def simpan_quicklook_v2b(
    scene_id: str,
    region: str,
    dt_utc: datetime,
    bbox: Tuple[float, float, float, float],
    bands: Dict[str, np.ndarray],
    anomali: np.ndarray,
    anomali_band: str,
    half_window_days: int,
    firms_pts: Sequence[Dict[str, Any]],
    out_path: Path,
    out_sw_banding: Optional[Path] = None,
    max_ref: float = 0.35,
    gamma: float = 0.8,
    anom_vmin: float = -0.15,
    anom_vmax: float = 0.15,
    median_anom: int = 3,
    std_window: int = 5,
    ambang_std_halus: float = 0.020,
    std_vmax: float = 0.10,
    ambang_dingin_k: float = 265.0,
    ambang_btd_k: float = 20.0,
    sw_p_bawah: float = 2.0,
    sw_p_atas: float = 98.0,
    sw_tetap_vmin: float = 0.0,
    sw_tetap_vmax: float = 8.0,
    firms_sumber_label: str = "",
) -> Dict[str, Any]:
    """Render quicklook v2b (2x4) + pembanding split-window p2-p98 vs 0-8 K tanpa label/prediksi."""
    ltu, lsl, lob, lot = bbox
    extent = [lob, lot, lsl, ltu]
    segs = _muat_garis_pantai(bbox)

    rgb = buat_rgb_tetap(bands["B01"], bands["B02"], bands["B03"], max_ref=max_ref, gamma=gamma)
    sw_arr, sw_lbl = hitung_split_window(bands["B13"], tb15=bands.get("B15"), tb14=bands.get("B14"))
    sw_lo, sw_hi = hitung_rentang_persentil(sw_arr, sw_p_bawah, sw_p_atas, fallback=(sw_tetap_vmin, sw_tetap_vmax))
    sw_med = float(np.nanmedian(sw_arr)) if np.any(np.isfinite(sw_arr)) else float("nan")
    mask_info = hitung_masker_awan_gabungan(bands["B13"], bands["B07"], ambang_dingin_k=ambang_dingin_k, ambang_btd_k=ambang_btd_k)

    anom_tampil = filter_median_nan(anomali, median_anom) if (median_anom and median_anom > 1) else np.asarray(anomali, dtype=np.float32)
    std_lokal = hitung_std_lokal(bands["B01"], jendela=std_window)
    halus = np.isfinite(std_lokal) & (std_lokal <= ambang_std_halus)
    halus_non_awan = halus & (~mask_info["gabungan"])
    anom_halus = np.where(halus_non_awan, anom_tampil, np.nan).astype(np.float32)

    fig, axes = plt.subplots(2, 4, figsize=(19.6, 8.9), facecolor="white")
    ax_list = axes.ravel()
    judul_waktu = dt_utc.strftime("%Y-%m-%d %H:%M UTC")
    med_tag = f" | median {median_anom}×{median_anom}" if (median_anom and median_anom > 1) else ""
    fig.suptitle(
        f"QUICKLOOK v2b (BUTA) — {scene_id} ({region.upper()}) | {judul_waktu}{med_tag}",
        fontsize=13.0, fontweight="bold", y=0.975,
    )

    def _hias(ax, title: str) -> None:
        for lo, la in segs:
            ax.plot(lo, la, color="#ffd11a", linewidth=0.7, alpha=0.95, zorder=4)
        ax.set_xlim(lob, lot)
        ax.set_ylim(lsl, ltu)
        ax.grid(color="white", alpha=0.35, linestyle="--", linewidth=0.5, zorder=3)
        ax.set_title(title, fontsize=9.4, fontweight="bold", loc="left", pad=4)
        ax.tick_params(labelsize=7.5)

    # (a) RGB peregangan kuat
    ax_list[0].imshow(rgb, extent=extent, origin="upper", interpolation="nearest", zorder=1)
    _hias(ax_list[0], f"(a) RGB kuat (max={max_ref:.2f}, γ={gamma:.2f})")

    # (b) Anomali reflektansi terhadap p20 latar (opsional median 3x3)
    im_b = ax_list[1].imshow(
        anom_tampil, extent=extent, origin="upper",
        cmap="RdBu_r", vmin=anom_vmin, vmax=anom_vmax, interpolation="nearest", zorder=1,
    )
    lbl_b = f"(b) Anomali {anomali_band}−p20 (±{half_window_days}h)"
    if median_anom and median_anom > 1:
        lbl_b += f" [med {median_anom}×{median_anom}]"
    _hias(ax_list[1], lbl_b)
    cb_b = fig.colorbar(im_b, ax=ax_list[1], fraction=0.042, pad=0.02, extend="both")
    cb_b.set_label(f"Δ reflektansi {anomali_band}", fontsize=7.8)
    cb_b.ax.tick_params(labelsize=7.2)

    # (c) Split-window B13-B15 skala persentil adegan p2-p98
    im_c = ax_list[2].imshow(
        sw_arr, extent=extent, origin="upper",
        cmap="RdBu_r", vmin=sw_lo, vmax=sw_hi, interpolation="nearest", zorder=1,
    )
    _hias(ax_list[2], f"(c) {sw_lbl} (p{sw_p_bawah:.0f}–p{sw_p_atas:.0f}: {sw_lo:.1f}–{sw_hi:.1f} K)")
    cb_c = fig.colorbar(im_c, ax=ax_list[2], fraction=0.042, pad=0.02, extend="both")
    cb_c.set_label(f"TB (K) [p50={sw_med:.2f} K]", fontsize=7.8)
    cb_c.ax.tick_params(labelsize=7.2)

    # (d) Penutup awan gabungan
    dim = (rgb * 0.42).copy()
    only_cold = mask_info["dingin"] & (~mask_info["btd_tinggi"])
    only_btd = mask_info["btd_tinggi"] & (~mask_info["dingin"])
    both = mask_info["dingin"] & mask_info["btd_tinggi"]
    dim[only_cold] = np.array([0.20, 0.85, 1.00], dtype=np.float32)
    dim[only_btd] = np.array([1.00, 0.65, 0.10], dtype=np.float32)
    dim[both] = np.array([0.95, 0.25, 0.85], dtype=np.float32)
    ax_list[3].imshow(dim, extent=extent, origin="upper", interpolation="nearest", zorder=1)
    _hias(ax_list[3], f"(d) Awan (<{ambang_dingin_k:.0f}K) / BTD (>{ambang_btd_k:.0f}K)")
    f_c = 100.0 * float(np.mean(mask_info["dingin"]))
    f_b = 100.0 * float(np.mean(mask_info["btd_tinggi"]))
    f_u = 100.0 * float(np.mean(mask_info["gabungan"]))
    ax_list[3].legend(
        handles=[
            mpatches.Patch(color=(0.20, 0.85, 1.00), label=f"TB13<{ambang_dingin_k:.0f}K ({f_c:.1f}%)"),
            mpatches.Patch(color=(1.00, 0.65, 0.10), label=f"B07−B13>{ambang_btd_k:.0f}K ({f_b:.1f}%)"),
            mpatches.Patch(color=(0.95, 0.25, 0.85), label=f"Keduanya (gab={f_u:.1f}%)"),
        ],
        loc="lower right", fontsize=7.0, framealpha=0.90,
    )

    # (e) Titik hotspot FIRMS +-3 jam
    ax_list[4].imshow(rgb * 0.65, extent=extent, origin="upper", interpolation="nearest", zorder=1)
    if firms_pts:
        ax_list[4].scatter(
            [p["lon"] for p in firms_pts], [p["lat"] for p in firms_pts],
            s=5.5, c="#ff2a2a", edgecolors="none", alpha=0.9, zorder=5, label=f"n={len(firms_pts)}",
        )
        ax_list[4].legend(loc="lower right", fontsize=7.5, framealpha=0.90)
    else:
        ax_list[4].text(
            0.5, 0.5, "Titik FIRMS ±3 jam\ntidak tersedia",
            transform=ax_list[4].transAxes, ha="center", va="center",
            fontsize=9.0, color="white", bbox=dict(facecolor="black", alpha=0.55, boxstyle="round"),
            zorder=6,
        )
    lbl_e = f"(e) Hotspot FIRMS ±3 jam (n={len(firms_pts)})"
    if firms_sumber_label:
        lbl_e += f" [{firms_sumber_label}]"
    _hias(ax_list[4], lbl_e)

    # (f) Kehalusan lokal: simpangan baku B01 jendela 5x5
    im_f = ax_list[5].imshow(
        std_lokal, extent=extent, origin="upper",
        cmap="viridis", vmin=0.0, vmax=std_vmax, interpolation="nearest", zorder=1,
    )
    pct_halus = 100.0 * float(np.mean(halus))
    _hias(ax_list[5], f"(f) std B01 ({std_window}×{std_window}) [≤{ambang_std_halus:.3f}: {pct_halus:.1f}%]")
    cb_f = fig.colorbar(im_f, ax=ax_list[5], fraction=0.042, pad=0.02, extend="max")
    cb_f.set_label("std reflektansi B01", fontsize=7.8)
    cb_f.ax.tick_params(labelsize=7.2)

    # (g) Anomali B01 hanya di piksel halus & non-awan dingin/BTD tinggi (bukan label)
    latar_abu = np.full(rgb.shape, 0.78, dtype=np.float32)
    ax_list[6].imshow(latar_abu, extent=extent, origin="upper", interpolation="nearest", zorder=0)
    im_g = ax_list[6].imshow(
        anom_halus, extent=extent, origin="upper",
        cmap="RdBu_r", vmin=anom_vmin, vmax=anom_vmax, interpolation="nearest", zorder=1,
    )
    pct_g = 100.0 * float(np.mean(halus_non_awan))
    _hias(ax_list[6], f"(g) Δ{anomali_band} halus non-awan ({pct_g:.1f}%; bukan label)")
    cb_g = fig.colorbar(im_g, ax=ax_list[6], fraction=0.042, pad=0.02, extend="both")
    cb_g.set_label(f"Δ reflektansi {anomali_band}", fontsize=7.8)
    cb_g.ax.tick_params(labelsize=7.2)

    # Slot ke-8: catatan parameter & batas metode (tanpa prediksi/label)
    ax_list[7].axis("off")
    catatan = (
        "CATATAN BANTUAN VISUAL BUTA (v2b)\n\n"
        "• Tanpa label dan tanpa keluaran model.\n"
        f"• Panel (c) memakai p{sw_p_bawah:.0f}–p{sw_p_atas:.0f} adegan;\n"
        f"  pembanding tetap {sw_tetap_vmin:.0f}–{sw_tetap_vmax:.0f} K disimpan terpisah.\n"
        f"• Filter median anomali: {median_anom}×{median_anom} (opsional).\n"
        f"• Panel (f)/(g): std B01 {std_window}×{std_window} ≤ {ambang_std_halus:.3f}\n"
        f"  dan bukan awan dingin/BTD tinggi.\n\n"
        "• Keterbatasan:\n"
        "  - Latar p20 tercemar kabut/emisi persisten\n"
        "    memunculkan anomali negatif palsu.\n"
        "  - Bayangan & tepi kumulus lolos/menipu.\n"
        "  - Glint laut menaikkan reflektansi & ΔB01.\n"
        "  - Awan berlapis rata juga punya std rendah."
    )
    ax_list[7].text(
        0.03, 0.95, catatan, transform=ax_list[7].transAxes,
        va="top", ha="left", fontsize=8.4, family="DejaVu Sans",
        bbox=dict(facecolor="#f6f8fa", edgecolor="#cccccc", boxstyle="round,pad=0.55"),
    )

    plt.tight_layout(rect=[0.0, 0.0, 1.0, 0.945])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=150)
    plt.close(fig)

    # Gambar pembanding split-window: p2-p98 vs tetap 0-8 K
    if out_sw_banding is not None:
        fig2, ax2 = plt.subplots(1, 2, figsize=(12.6, 5.0), facecolor="white")
        fig2.suptitle(
            f"PEMBANDING SPLIT-WINDOW {sw_lbl} (K) — {scene_id} | {judul_waktu}",
            fontsize=11.5, fontweight="bold", y=0.97,
        )
        im_l = ax2[0].imshow(sw_arr, extent=extent, origin="upper", cmap="RdBu_r", vmin=sw_lo, vmax=sw_hi, interpolation="nearest", zorder=1)
        _hias(ax2[0], f"Skala adegan p{sw_p_bawah:.0f}–p{sw_p_atas:.0f} ({sw_lo:.2f}–{sw_hi:.2f} K, p50={sw_med:.2f})")
        cb_l = fig2.colorbar(im_l, ax=ax2[0], fraction=0.042, pad=0.02, extend="both")
        cb_l.set_label("TB (K)", fontsize=8.2)
        im_r = ax2[1].imshow(sw_arr, extent=extent, origin="upper", cmap="RdBu_r", vmin=sw_tetap_vmin, vmax=sw_tetap_vmax, interpolation="nearest", zorder=1)
        _hias(ax2[1], f"Skala tetap {sw_tetap_vmin:.0f}–{sw_tetap_vmax:.0f} K")
        cb_r = fig2.colorbar(im_r, ax=ax2[1], fraction=0.042, pad=0.02, extend="both")
        cb_r.set_label("TB (K)", fontsize=8.2)
        plt.tight_layout(rect=[0.0, 0.0, 1.0, 0.93])
        out_sw_banding.parent.mkdir(parents=True, exist_ok=True)
        fig2.savefig(out_sw_banding, dpi=150)
        plt.close(fig2)

    raw_fin = anomali[np.isfinite(anomali)]
    med_fin = anom_tampil[np.isfinite(anom_tampil)]
    hal_fin = anom_halus[np.isfinite(anom_halus)]
    return {
        "sw_label": sw_lbl,
        "sw_p2_k": round(sw_lo, 3),
        "sw_p50_k": round(sw_med, 3) if np.isfinite(sw_med) else None,
        "sw_p98_k": round(sw_hi, 3),
        "std_halus_pct": round(pct_halus, 2),
        "halus_non_awan_pct": round(pct_g, 2),
        "anom_raw_p50": round(float(np.median(raw_fin)), 4) if raw_fin.size else None,
        "anom_raw_p95": round(float(np.percentile(raw_fin, 95)), 4) if raw_fin.size else None,
        "anom_raw_gt05_pct": round(100.0 * float(np.mean(raw_fin > 0.05)), 2) if raw_fin.size else None,
        "anom_med_p50": round(float(np.median(med_fin)), 4) if med_fin.size else None,
        "anom_med_p95": round(float(np.percentile(med_fin, 95)), 4) if med_fin.size else None,
        "anom_med_gt05_pct": round(100.0 * float(np.mean(med_fin > 0.05)), 2) if med_fin.size else None,
        "anom_halus_p50": round(float(np.median(hal_fin)), 4) if hal_fin.size else None,
        "anom_halus_p95": round(float(np.percentile(hal_fin, 95)), 4) if hal_fin.size else None,
        "anom_halus_gt05_pct": round(100.0 * float(np.mean(hal_fin > 0.05)), 2) if hal_fin.size else None,
        "anom_halus_lt_neg02_pct": round(100.0 * float(np.mean(hal_fin < -0.02)), 2) if hal_fin.size else None,
        "png_bytes": out_path.stat().st_size,
        "sw_banding_bytes": out_sw_banding.stat().st_size if out_sw_banding and out_sw_banding.is_file() else None,
    }


def render_v2b_dari_cache(
    sc: Dict[str, Any],
    cache_root: Path,
    out_v2b_dir: Path,
    firms_cache: Path,
    half_window_days: int = 14,
    bg_band: int = 1,
    max_ref: float = 0.35,
    gamma: float = 0.8,
    median_anom: int = 3,
    std_window: int = 5,
    ambang_std_halus: float = 0.020,
    ambang_dingin_k: float = 265.0,
    ambang_btd_k: float = 20.0,
) -> Dict[str, Any]:
    """Render ulang satu adegan ke v2b murni dari cache lokal (0 byte jaringan)."""
    t0 = time.perf_counter()
    sid = sc["scene_id"]
    reg = sc["region"]
    d_str = sc["date"]
    kt = sc["key_time_utc"]
    bbox = KOTAK_GRID[reg]["bbox"]
    dt_utc = datetime.strptime(f"{d_str} {kt}", "%Y-%m-%d %H%M").replace(tzinfo=timezone.utc)

    t0_cache = cache_root / "cache_t0" / f"{sid}_t0.npz"
    if not t0_cache.is_file():
        raise FileNotFoundError(f"Cache t0 tidak ditemukan: {t0_cache}")
    npz = np.load(t0_cache, allow_pickle=False)
    bands_t0 = {f"B{b:02d}": npz[f"B{b:02d}"] for b in (1, 2, 3, 7, 13, 14, 15) if f"B{b:02d}" in npz}

    bg_lbl = f"B{bg_band:02d}"
    bg_dir = cache_root / "cache_latar" / bg_lbl / reg
    d0 = date.fromisoformat(d_str)
    bg_arrays: List[np.ndarray] = []
    bg_sat_set = set()
    for off in range(-half_window_days, half_window_days + 1):
        if off == 0:
            continue
        dd = d0 + timedelta(days=off)
        dd_sat = "noaa-himawari9" if dd >= H9_HANDOVER_DATE else "noaa-himawari8"
        bg_fp = bg_dir / f"{dd_sat}_{dd.isoformat()}_{kt}_{bg_lbl}.npy"
        if bg_fp.is_file():
            bg_arrays.append(np.load(bg_fp, allow_pickle=False))
            bg_sat_set.add(dd_sat)

    if len(bg_arrays) >= 3:
        latar_p20 = hitung_persentil_latar(np.stack(bg_arrays, axis=0), persentil=20.0, min_valid=3)
        anomali = hitung_anomali_latar(bands_t0[bg_lbl], latar_p20)
    else:
        anomali = np.full_like(bands_t0[bg_lbl], np.nan, dtype=np.float32)

    firms_pts = muat_firms_jendela_lokal(firms_cache, reg, dt_utc, bbox, setengah_jam=3.0)
    firms_src = ",".join(sorted({p["sumber"] for p in firms_pts})) if firms_pts else ""
    glint_min = hitung_sudut_glint_min_laut(dt_utc, bbox)

    out_png = out_v2b_dir / f"quicklook_v2b_{sid}.png"
    out_sw = out_v2b_dir / f"sw_banding_{sid}.png"
    stats = simpan_quicklook_v2b(
        sid, reg, dt_utc, bbox, bands_t0, anomali, bg_lbl, half_window_days,
        firms_pts, out_png, out_sw_banding=out_sw,
        max_ref=max_ref, gamma=gamma, median_anom=median_anom,
        std_window=std_window, ambang_std_halus=ambang_std_halus,
        ambang_dingin_k=ambang_dingin_k, ambang_btd_k=ambang_btd_k,
        firms_sumber_label=firms_src,
    )
    elapsed = time.perf_counter() - t0
    return {
        "scene_id": sid,
        "region": reg,
        "kelompok": sc.get("kelompok"),
        "sat_latar": sorted(bg_sat_set),
        "bg_ok": len(bg_arrays),
        "n_firms_pm3h": len(firms_pts),
        "glint_min_deg": round(glint_min, 2),
        "elapsed_sec": round(elapsed, 2),
        "png_path": str(out_png),
        "sw_banding_path": str(out_sw),
        **stats,
    }


def buat_animasi_rgb_gif(
    frames_rgb: Sequence[np.ndarray],
    out_gif: Path,
    duration_ms: int = 550,
    labels: Optional[Sequence[str]] = None,
) -> Path:
    """Simpan 3-5 frame RGB berurutan menjadi GIF animasi ringan (dengan label UTC opsional)."""
    if not frames_rgb:
        raise ValueError("Daftar frame kosong")
    imgs: List[Image.Image] = []
    for idx, fr in enumerate(frames_rgb):
        im = Image.fromarray(np.clip(fr * 255.0, 0, 255).astype(np.uint8))
        if labels and idx < len(labels):
            draw = ImageDraw.Draw(im)
            txt = str(labels[idx])
            draw.rectangle([6, 6, 6 + 8 * len(txt) + 12, 26], fill=(0, 0, 0))
            draw.text((12, 10), txt, fill=(255, 255, 255))
        imgs.append(im)
    out_gif.parent.mkdir(parents=True, exist_ok=True)
    imgs[0].save(out_gif, save_all=True, append_images=imgs[1:], duration=duration_ms, loop=0)
    return out_gif


def periksa_ruang_disk_aman(path: Path, min_free_gib: float = MIN_FREE_D_GIB) -> float:
    """Hentikan eksekusi bila ruang kosong mount data < min_free_gib GiB."""
    cur = path if path.exists() else path.parent
    while not cur.exists() and cur.parent != cur:
        cur = cur.parent
    free_gib = shutil.disk_usage(cur).free / (1024**3)
    if free_gib < min_free_gib:
        raise RuntimeError(
            f"Pengaman disk terpicu: ruang kosong {cur} = {free_gib:.2f} GiB < batas {min_free_gib:.2f} GiB."
        )
    return free_gib


def _resampel_band_lokal(
    folder_raw: Path,
    region: str,
    hhmm: str,
    band: int,
    is_multi: bool,
    label: str,
) -> np.ndarray:
    """Muat, kalibrasi, rektifikasi navigasi_ahi, dan resampel 1 band ke grid wilayah."""
    g_info = KOTAK_GRID[region]
    ltu, lsl, lob, lot = g_info["bbox"]
    h, w = g_info["grid_shape"]
    margin_n = 0.12 if (is_multi and region == "kalteng") else 0.50

    _, _, info, plane, res = muat_satu_berkas_band((str(folder_raw), hhmm, band))
    if info is None or plane is None:
        raise FileNotFoundError(f"Band B{band:02d} {hhmm} tidak ditemukan di {folder_raw}")
    box, sub = potong_lalo(info, plane, ltu + margin_n, lsl - 0.50, lob - 0.50, lot + 0.50)
    l0_m, _, c0_m, _ = box
    info_sub = dict(info)
    info_sub["line0"] = float(info.get("line0") or 0.0) + l0_m
    info_sub["coff"] = float(info["coff"]) - c0_m
    info_sub["lines"], info_sub["cols"] = sub.shape
    penjaga_grid_rektifikasi(info_sub, (h, w), (ltu, lsl, lob, lot), ambang_deg=1e-3, label=f"{label} B{band:02d}")
    sub, _ = saring_sentinel(info_sub, sub)
    if band in (1, 2, 3):
        rad = sub.astype(np.float32) * float(info_sub["gain"]) + float(info_sub["off"])
        c_prime = float(info_sub.get("c_prime", 0.0) or 0.0)
        val = np.maximum(0.0, rad * c_prime).astype(np.float32)
    else:
        val = tb_ir(info_sub, sub).astype(np.float32)
    metode_r = "area" if res == "R05" else "bilinear"
    return resampel_ke_grid(info_sub, val, (ltu, lsl, lob, lot), (h, w), metode=metode_r).astype(np.float32)


def _unduh_resampel_dan_hapus(
    sat: str,
    date_str: str,
    hhmm: str,
    region: str,
    bands: Sequence[int],
    is_multi: bool,
    tmp_root: Path,
    label: str,
    min_free_gib: float = MIN_FREE_D_GIB,
) -> Tuple[Dict[int, np.ndarray], int, float]:
    """Unduh segmen minimum per band secara berurutan, resampel, lalu hapus .DAT.bz2 segera."""
    periksa_ruang_disk_aman(tmp_root, min_free_gib)
    seg_list = ("S0610",) if (is_multi and region == "kalteng") else ("S0510", "S0610")
    t0 = time.perf_counter()
    keys: List[str] = []
    for attempt in range(3):
        try:
            keys = _daftar_objek_s3(sat, date_str, hhmm)
            break
        except Exception:
            if attempt == 2:
                raise
            time.sleep(3.0 * (attempt + 1))
    slot_dir = tmp_root / f"{label}_{date_str}_{hhmm}"
    slot_dir.mkdir(parents=True, exist_ok=True)
    out: Dict[int, np.ndarray] = {}
    tot_bytes = 0
    try:
        for b in bands:
            periksa_ruang_disk_aman(tmp_root, min_free_gib)
            pilih = _pilih_objek_band_seg(keys, b, is_multi_seg=is_multi, seg_list=seg_list, prefer_r10_for_b03=not is_multi)
            if not pilih:
                raise FileNotFoundError(f"Band B{b:02d} {date_str} {hhmm} absen di {sat} (seg={seg_list})")
            for b_try in range(3):
                downloaded = []
                try:
                    for k in pilih:
                        dest = slot_dir / k.split("/")[-1]
                        nb = 0
                        for dl_try in range(3):
                            try:
                                _, nb, _ = _unduh_satu_berkas((f"https://{sat}.s3.amazonaws.com/{k}", dest))
                                break
                            except Exception:
                                if dl_try == 2:
                                    raise
                                time.sleep(5.0 * (dl_try + 1))
                        tot_bytes += nb
                        downloaded.append(dest)
                    out[b] = _resampel_band_lokal(slot_dir, region, hhmm, b, is_multi, label=f"{label}_{date_str}_{hhmm}")
                    break
                except (ValueError, OSError):
                    if b_try == 2:
                        raise
                    time.sleep(5.0 * (b_try + 1))
                finally:
                    for dp in downloaded:
                        dp.unlink(missing_ok=True)
    finally:
        shutil.rmtree(slot_dir, ignore_errors=True)
    return out, tot_bytes, time.perf_counter() - t0


def _log_qlv2(log_path: Path, msg: str) -> None:
    line = f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {msg}"
    print(line, flush=True)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def proses_satu_adegan_streaming(
    sc: Dict[str, Any],
    out_dir: Path,
    log_dir: Path,
    tmp_root: Path,
    firms_cache: Path,
    half_window_days: int = 14,
    bg_band: int = 1,
    max_ref: float = 0.35,
    gamma: float = 0.8,
    min_free_gib: float = MIN_FREE_D_GIB,
) -> Dict[str, Any]:
    """Unduh streaming, simpan cache grid ringkas (resumable), buat PNG (dan GIF opsional)."""
    sid = sc["scene_id"]
    reg = sc["region"]
    d_str = sc["date"]
    kt = sc["key_time_utc"]
    sat0 = sc["sat"]
    is_multi0 = bool(sc.get("multi_seg", True))
    g_info = KOTAK_GRID[reg]
    bbox = g_info["bbox"]
    dt_utc = datetime.strptime(f"{d_str} {kt}", "%Y-%m-%d %H%M").replace(tzinfo=timezone.utc)

    log_path = log_dir / "progres_quicklook_v2.log"
    meta_p = log_dir / f"meta_{sid}.json"
    png_out = out_dir / f"quicklook_v2_{sid}.png"
    gif_out = out_dir / f"anim_{sid}.gif"
    want_gif = bool(sc.get("buat_gif", False))

    if png_out.is_file() and meta_p.is_file() and ((not want_gif) or gif_out.is_file()):
        _log_qlv2(log_path, f"SKIP {sid}: PNG{' + GIF' if want_gif else ''} & metadata sudah ada.")
        return json.loads(meta_p.read_text(encoding="utf-8"))

    t_start = time.perf_counter()
    bytes_dl = 0
    _log_qlv2(log_path, f"=== MULAI {sid} (reg={reg}, sat={sat0}, multi={is_multi0}, gif={want_gif}, free_D={periksa_ruang_disk_aman(out_dir, min_free_gib):.2f} GiB) ===")

    # 1. t0 (B01, B02, B03, B07, B13, B14, B15)
    t0_cache = out_dir / "cache_t0" / f"{sid}_t0.npz"
    t0_cache.parent.mkdir(parents=True, exist_ok=True)
    if t0_cache.is_file():
        npz = np.load(t0_cache, allow_pickle=False)
        bands_t0 = {f"B{b:02d}": npz[f"B{b:02d}"] for b in (1, 2, 3, 7, 13, 14, 15) if f"B{b:02d}" in npz}
        _log_qlv2(log_path, f"  t0 cache ditemukan: {t0_cache.name}")
    else:
        got_t0, nb, dt_s = _unduh_resampel_dan_hapus(
            sat0, d_str, kt, reg, (1, 2, 3, 7, 13, 14, 15), is_multi0, tmp_root, sid, min_free_gib,
        )
        bytes_dl += nb
        bands_t0 = {f"B{b:02d}": arr for b, arr in got_t0.items()}
        np.savez_compressed(t0_cache, **bands_t0)
        _log_qlv2(log_path, f"  t0 selesai: {nb/1e6:.1f} MB dalam {dt_s:.1f}s ({nb/1e6/max(dt_s,1e-6):.2f} MB/s)")

    # 2. Latar +-half_window_days (B01 saja, jam UTC sama, streaming + cache grid)
    bg_dir = out_dir / "cache_latar" / f"B{bg_band:02d}" / reg
    bg_dir.mkdir(parents=True, exist_ok=True)
    d0 = date.fromisoformat(d_str)
    bg_arrays: List[np.ndarray] = []
    bg_ok = 0
    bg_miss = 0
    bg_sat_set = set()
    for off in range(-half_window_days, half_window_days + 1):
        if off == 0:
            continue
        dd = d0 + timedelta(days=off)
        dd_str = dd.isoformat()
        dd_sat = "noaa-himawari9" if dd >= H9_HANDOVER_DATE else "noaa-himawari8"
        dd_multi = dd.year >= 2020
        bg_fp = bg_dir / f"{dd_sat}_{dd_str}_{kt}_B{bg_band:02d}.npy"
        if bg_fp.is_file():
            bg_arrays.append(np.load(bg_fp, allow_pickle=False))
            bg_ok += 1
            bg_sat_set.add(dd_sat)
            continue
        try:
            got_bg, nb, dt_s = _unduh_resampel_dan_hapus(
                dd_sat, dd_str, kt, reg, (bg_band,), dd_multi, tmp_root, f"bg_{sid}", min_free_gib,
            )
            bytes_dl += nb
            arr = got_bg[bg_band]
            np.save(bg_fp, arr)
            bg_arrays.append(arr)
            bg_ok += 1
            bg_sat_set.add(dd_sat)
            _log_qlv2(log_path, f"    latar {dd_str} {kt} ({dd_sat}): {nb/1e6:.1f} MB / {dt_s:.1f}s [{bg_ok}/{2*half_window_days}]")
        except FileNotFoundError as exc:
            bg_miss += 1
            _log_qlv2(log_path, f"    latar {dd_str} {kt} dilewati (tidak ada di S3): {exc}")
        except RuntimeError:
            raise
        except Exception as exc:
            bg_miss += 1
            _log_qlv2(log_path, f"    latar {dd_str} {kt} galat dilewati: {type(exc).__name__}: {exc}")

    bg_lbl = f"B{bg_band:02d}"
    if len(bg_arrays) >= 3:
        latar_p20 = hitung_persentil_latar(np.stack(bg_arrays, axis=0), persentil=20.0, min_valid=3)
        anomali = hitung_anomali_latar(bands_t0[bg_lbl], latar_p20)
    else:
        anomali = np.full_like(bands_t0[bg_lbl], np.nan, dtype=np.float32)

    # 3. FIRMS +-3 jam dari cache lokal (tanpa baca .env)
    firms_pts = muat_firms_jendela_lokal(firms_cache, reg, dt_utc, bbox, setengah_jam=3.0)
    firms_src = ",".join(sorted({p["sumber"] for p in firms_pts})) if firms_pts else ""

    # 4. Render PNG quicklook v2 segera
    glint_min = hitung_sudut_glint_min_laut(dt_utc, bbox)
    simpan_quicklook_v2(
        sid, reg, dt_utc, bbox, bands_t0, anomali, bg_lbl, half_window_days,
        firms_pts, png_out, max_ref=max_ref, gamma=gamma, firms_sumber_label=firms_src,
    )
    _log_qlv2(log_path, f"  PNG disimpan: {png_out} ({png_out.stat().st_size} B, n_bg={bg_ok}, miss={bg_miss}, n_firms={len(firms_pts)}, glint_min={glint_min:.1f} deg)")

    # 5. GIF opsional 5 frame (+-1 jam, kadens 30 mnt pada slot 10 mnt)
    gif_frames_meta: List[str] = []
    if want_gif:
        offsets_min = (-60, -30, 0, 30, 60)
        gif_dir = out_dir / "cache_gif" / sid
        gif_dir.mkdir(parents=True, exist_ok=True)
        frames_rgb: List[np.ndarray] = []
        frame_labels: List[str] = []
        for om in offsets_min:
            ft = dt_utc + timedelta(minutes=om)
            f_dstr = ft.strftime("%Y-%m-%d")
            f_hhmm = ft.strftime("%H%M")
            gif_frames_meta.append(ft.strftime("%Y-%m-%d %H:%M UTC"))
            frame_labels.append(ft.strftime("%Y-%m-%d %H:%M UTC"))
            if om == 0:
                frames_rgb.append(buat_rgb_tetap(bands_t0["B01"], bands_t0["B02"], bands_t0["B03"], max_ref=max_ref, gamma=gamma))
                continue
            f_cache = gif_dir / f"{f_dstr}_{f_hhmm}_rgb.npy"
            if f_cache.is_file():
                frames_rgb.append(np.load(f_cache, allow_pickle=False))
                continue
            got_f, nb, dt_s = _unduh_resampel_dan_hapus(
                sat0, f_dstr, f_hhmm, reg, (1, 2, 3), is_multi0, tmp_root, f"gif_{sid}", min_free_gib,
            )
            bytes_dl += nb
            rgb_f = buat_rgb_tetap(got_f[1], got_f[2], got_f[3], max_ref=max_ref, gamma=gamma)
            np.save(f_cache, rgb_f)
            frames_rgb.append(rgb_f)
            _log_qlv2(log_path, f"    GIF frame {f_hhmm} UTC: {nb/1e6:.1f} MB / {dt_s:.1f}s")
        buat_animasi_rgb_gif(frames_rgb, gif_out, duration_ms=550, labels=frame_labels)
        _log_qlv2(log_path, f"  GIF disimpan: {gif_out} ({gif_out.stat().st_size} B)")

    dt_tot = time.perf_counter() - t_start
    meta = {
        "scene_id": sid,
        "region": reg,
        "kelompok": sc.get("kelompok"),
        "waktu_utc": dt_utc.isoformat(),
        "sat_t0": sat0,
        "sat_latar": sorted(bg_sat_set),
        "bg_band": bg_lbl,
        "half_window_days": half_window_days,
        "bg_ok": bg_ok,
        "bg_missing": bg_miss,
        "n_firms_pm3h": len(firms_pts),
        "firms_sumber": firms_src,
        "glint_min_deg": round(glint_min, 2),
        "b13_cold_pct": round(100.0 * float(np.mean(np.isfinite(bands_t0["B13"]) & (bands_t0["B13"] < 265.0))), 2),
        "btd_gt20_pct": round(100.0 * float(np.mean(np.isfinite(bands_t0["B07"] - bands_t0["B13"]) & ((bands_t0["B07"] - bands_t0["B13"]) > 20.0))), 2),
        "anom_p50": round(float(np.nanmedian(anomali)), 4) if np.any(np.isfinite(anomali)) else None,
        "anom_p95": round(float(np.nanpercentile(anomali, 95)), 4) if np.any(np.isfinite(anomali)) else None,
        "bytes_downloaded_this_run": bytes_dl,
        "elapsed_sec": round(dt_tot, 1),
        "speed_mb_s": round(bytes_dl / 1e6 / max(dt_tot, 1e-6), 3),
        "png_path": str(png_out),
        "png_bytes": png_out.stat().st_size,
        "gif_path": str(gif_out) if want_gif and gif_out.is_file() else None,
        "gif_bytes": gif_out.stat().st_size if want_gif and gif_out.is_file() else None,
        "gif_frames_utc": gif_frames_meta if want_gif else [],
        "free_d_gib_after": round(shutil.disk_usage(out_dir).free / (1024**3), 2),
    }
    meta_p.parent.mkdir(parents=True, exist_ok=True)
    meta_p.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    _log_qlv2(log_path, f"=== SELESAI {sid}: {bytes_dl/1e6:.1f} MB, {dt_tot:.1f}s ({meta['speed_mb_s']:.3f} MB/s), free_D={meta['free_d_gib_after']:.2f} GiB ===")
    return meta


def main() -> int:
    parser = argparse.ArgumentParser(description="Quicklook v2 buta (mode --estimasi tidak mengunduh apa pun).")
    parser.add_argument("--daftar-json", default=str(REPO_ROOT / "config" / "split_s1" / "latih_val_v1.json"))
    parser.add_argument("--pilot-v2", action="store_true", help="Gunakan daftar tetap 11 adegan pilot quicklook v2 yang disetujui.")
    parser.add_argument("--estimasi", action="store_true", help="Hanya hitung biaya unduh tanpa mengunduh.")
    parser.add_argument("--half-window", type=int, default=14)
    parser.add_argument("--stride", type=int, default=1)
    parser.add_argument("--bg-band", choices=["b01_b03", "b03", "b01"], default="b01")
    parser.add_argument("--tanpa-cache-bersama", action="store_true")
    parser.add_argument("--throughput-mbs", type=float, default=0.65)
    parser.add_argument("--max-ref", type=float, default=0.35)
    parser.add_argument("--gamma", type=float, default=0.8)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--out", default=str(DEFAULT_OUT_DIR))
    parser.add_argument("--log-dir", default=str(DEFAULT_LOG_DIR))
    parser.add_argument("--raw-tmp", default=str(DEFAULT_TMP_RAW))
    parser.add_argument("--firms-cache", default=str(DEFAULT_FIRMS_CACHE))
    parser.add_argument("--min-free-d-gib", type=float, default=MIN_FREE_D_GIB)
    parser.add_argument("--render-v2b-dari-cache", action="store_true", help="Render ulang v2b dari cache_t0/cache_latar tanpa unduhan.")
    parser.add_argument("--out-v2b", default="", help="Folder keluaran v2b (bawaan: <out>/v2b).")
    parser.add_argument("--median-anom", type=int, default=3, help="Ukuran filter median opsional pada anomali (0/1=nonaktif, bawaan=3).")
    parser.add_argument("--std-window", type=int, default=5, help="Ukuran jendela simpangan baku lokal B01 (bawaan=5).")
    parser.add_argument("--ambang-std-halus", type=float, default=0.020, help="Ambang simpangan baku B01 piksel halus (bawaan=0.020).")
    parser.add_argument("--unduh", action="store_true", help="Flag eksplisit wajib untuk streaming AWS S3.")
    args = parser.parse_args()

    if args.pilot_v2:
        scenes = list(PILOT_V2_SCENES)
    else:
        data = json.loads(Path(args.daftar_json).read_text(encoding="utf-8"))
        scenes = data.get("adegan", data if isinstance(data, list) else [])
    if args.limit > 0:
        scenes = scenes[:args.limit]

    bg_b = (1, 3) if args.bg_band == "b01_b03" else ((3,) if args.bg_band == "b03" else (1,))
    if args.render_v2b_dari_cache:
        if len(bg_b) != 1:
            raise SystemExit("Mode --render-v2b-dari-cache mendukung satu band latar (--bg-band b01 atau b03).")
        cache_root = Path(args.out)
        out_v2b_dir = Path(args.out_v2b) if args.out_v2b else (cache_root / "v2b")
        log_dir = Path(args.log_dir)
        firms_cache = Path(args.firms_cache)
        out_v2b_dir.mkdir(parents=True, exist_ok=True)
        log_dir.mkdir(parents=True, exist_ok=True)
        t_all = time.perf_counter()
        hasil_v2b = []
        for sc in scenes:
            m = render_v2b_dari_cache(
                sc, cache_root=cache_root, out_v2b_dir=out_v2b_dir, firms_cache=firms_cache,
                half_window_days=args.half_window, bg_band=bg_b[0],
                max_ref=args.max_ref, gamma=args.gamma,
                median_anom=args.median_anom, std_window=args.std_window,
                ambang_std_halus=args.ambang_std_halus,
            )
            hasil_v2b.append(m)
            print(
                f"[v2b] {m['scene_id']}: {m['elapsed_sec']:.2f}s | sw p2-p98={m['sw_p2_k']:.2f}-{m['sw_p98_k']:.2f} K "
                f"(p50={m['sw_p50_k']}) | halus={m['std_halus_pct']:.1f}% | halus_non_awan={m['halus_non_awan_pct']:.1f}%",
                flush=True,
            )
        ringkas = {
            "mode": "render_v2b_dari_cache",
            "bytes_diunduh": 0,
            "selesai": len(hasil_v2b),
            "target": len(scenes),
            "elapsed_total_sec": round(time.perf_counter() - t_all, 2),
            "parameter": {
                "bg_band": f"B{bg_b[0]:02d}",
                "half_window_days": args.half_window,
                "max_ref": args.max_ref,
                "gamma": args.gamma,
                "anom_vmin": -0.15,
                "anom_vmax": 0.15,
                "median_anom": args.median_anom,
                "std_window": args.std_window,
                "ambang_std_halus": args.ambang_std_halus,
                "ambang_dingin_k": 265.0,
                "ambang_btd_k": 20.0,
                "sw_persentil": [2.0, 98.0],
                "sw_tetap_k": [0.0, 8.0],
            },
            "adegan": hasil_v2b,
        }
        (log_dir / "ringkasan_v2b.json").write_text(json.dumps(ringkas, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"[v2b] SELESAI {len(hasil_v2b)}/{len(scenes)} adegan dalam {ringkas['elapsed_total_sec']:.2f}s -> {out_v2b_dir}", flush=True)
        return 0

    if args.estimasi or not args.unduh:
        est = estimasi_biaya_latar(
            scenes,
            half_window_days=args.half_window,
            stride=args.stride,
            bg_bands=bg_b,
            shared_cache=not args.tanpa_cache_bersama,
            throughput_mbs=args.throughput_mbs,
        )
        est["catatan"] = "Mode baca-saja (--estimasi / tanpa --unduh). Tidak ada berkas yang diunduh."
        print(json.dumps(est, indent=2, ensure_ascii=False))
        return 0

    if len(bg_b) != 1:
        raise SystemExit("Mode --unduh streaming saat ini mendukung satu band latar (--bg-band b01 atau b03).")

    out_dir = Path(args.out)
    log_dir = Path(args.log_dir)
    tmp_root = Path(args.raw_tmp)
    firms_cache = Path(args.firms_cache)
    out_dir.mkdir(parents=True, exist_ok=True)
    log_dir.mkdir(parents=True, exist_ok=True)

    metas = []
    for sc in scenes:
        meta = proses_satu_adegan_streaming(
            sc, out_dir=out_dir, log_dir=log_dir, tmp_root=tmp_root,
            firms_cache=firms_cache, half_window_days=args.half_window,
            bg_band=bg_b[0], max_ref=args.max_ref, gamma=args.gamma,
            min_free_gib=args.min_free_d_gib,
        )
        metas.append(meta)
        (log_dir / "ringkasan_pilot_v2.json").write_text(
            json.dumps({"selesai": len(metas), "target": len(scenes), "adegan": metas}, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
