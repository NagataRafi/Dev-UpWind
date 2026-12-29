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
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "pipeline"))
sys.path.insert(0, str(REPO_ROOT / "scripts" / "segmentasi_s1"))

from pipeline.config import get_data_dir  # noqa: E402
from buat_quicklook import _muat_garis_pantai, buat_rgb_tetap  # noqa: E402  (read-only reuse)

H9_HANDOVER_DATE = date(2022, 12, 13)

# Ukuran terukur AWS S3 ListObjectsV2 (2026-12-26) [Terukur] pada MB desimal
BAND_MB_MULTI_RIAU = {1: 22.0, 2: 22.1, 3: 84.6, 7: 5.7, 13: 6.1, 14: 6.0, 15: 5.9}  # S0510+S0610
BAND_MB_MULTI_KALTENG = {1: 10.9, 2: 10.9, 3: 41.9, 7: 2.9, 13: 3.0, 14: 3.0, 15: 2.95}  # S0610
BAND_MB_SINGLE_2019 = {1: 84.0, 2: 87.0, 3: 86.2, 7: 22.9, 13: 23.9, 14: 23.9, 15: 23.3}  # S0101 (B03 R10)

DEFAULT_OUT_DIR = get_data_dir() / "quicklook_v2"
DEFAULT_FIRMS_CACHE = get_data_dir() / "kerawanan_cache" / "firms"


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


def buat_animasi_rgb_gif(frames_rgb: Sequence[np.ndarray], out_gif: Path, duration_ms: int = 500) -> Path:
    """Simpan 3-5 frame RGB berurutan menjadi GIF animasi ringan."""
    if not frames_rgb:
        raise ValueError("Daftar frame kosong")
    imgs = [Image.fromarray(np.clip(fr * 255.0, 0, 255).astype(np.uint8)) for fr in frames_rgb]
    out_gif.parent.mkdir(parents=True, exist_ok=True)
    imgs[0].save(out_gif, save_all=True, append_images=imgs[1:], duration=duration_ms, loop=0)
    return out_gif


def main() -> int:
    parser = argparse.ArgumentParser(description="Quicklook v2 buta (mode --estimasi tidak mengunduh apa pun).")
    parser.add_argument("--daftar-json", default=str(REPO_ROOT / "config" / "split_s1" / "latih_val_v1.json"))
    parser.add_argument("--estimasi", action="store_true", help="Hanya hitung biaya unduh tanpa mengunduh.")
    parser.add_argument("--half-window", type=int, default=14)
    parser.add_argument("--stride", type=int, default=1)
    parser.add_argument("--bg-band", choices=["b01_b03", "b03", "b01"], default="b01_b03")
    parser.add_argument("--tanpa-cache-bersama", action="store_true")
    parser.add_argument("--throughput-mbs", type=float, default=0.65)
    parser.add_argument("--max-ref", type=float, default=0.35)
    parser.add_argument("--gamma", type=float, default=0.8)
    parser.add_argument("--out", default=str(DEFAULT_OUT_DIR))
    parser.add_argument("--firms-cache", default=str(DEFAULT_FIRMS_CACHE))
    parser.add_argument("--unduh", action="store_true", help="Flag eksplisit wajib sebelum mengunduh dari AWS S3.")
    args = parser.parse_args()

    if args.estimasi or not args.unduh:
        data = json.loads(Path(args.daftar_json).read_text(encoding="utf-8"))
        scenes = data.get("adegan", data if isinstance(data, list) else [])
        bg_b = (1, 3) if args.bg_band == "b01_b03" else ((3,) if args.bg_band == "b03" else (1,))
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

    raise SystemExit(
        "Pengunduhan jaringan (--unduh) belum diaktifkan pada tahap estimasi ini. "
        "Tunggu persetujuan biaya pengguna sebelum menambahkan langkah streaming AWS S3."
    )


if __name__ == "__main__":
    raise SystemExit(main())
