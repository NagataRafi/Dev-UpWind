# -*- coding: utf-8 -*-
"""
Skrip Penyiapan Paket Anotasi QGIS Proyek Upwind (Fase P3b).
Menghasilkan lapisan-lapisan tampilan bergeoreferensi EPSG:4326 pada grid bersama 0,01 derajat
(tanpa ketergantungan pada rasterio atau tifffile, memakai Pillow dan numpy + world file .pgw).

Keluaran per adegan di docs/anotasi/kalteng/<scene_id>/:
1. rgb.png + rgb.pgw + rgb.prj (Peregangan visual TETAP bersama: Red=B03, Green=B02, Blue=B01)
2. tb13.png + tb13.pgw + tb13.prj (Kanal termal B13 suhu kecerahan Kelvin)
3. awan_dingin.png + awan_dingin.pgw + awan_dingin.prj (Topeng biner awan dingin TB13 < 265 K)
4. garis_pantai.png + garis_pantai.pgw + garis_pantai.prj (Lapisan garis pantai terpisah RGBA)
5. template_anotasi_kalteng.geojson (Template GeoJSON poligon KOSONG dengan CRS EPSG:4326)

Verifikasi georeferensi disimpan di docs/laporan/cek_georef_kalteng_<scene_id>.png.
"""

import os
import sys
import re
import json
import math
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config import DATA_ROOT
from olah_himawari_fm1 import baca_hsd, tb_ir, potong_lalo
from penjaga_kotak import penjaga_kotak

PROJ_ROOT = Path(__file__).resolve().parent.parent
ANOTASI_DIR = PROJ_ROOT / "docs" / "anotasi" / "kalteng"
LAPORAN_DIR = PROJ_ROOT / "docs" / "laporan"
PANTAI_PATH = PROJ_ROOT / "data" / "coast_ne10m.geojson"

# Grid bersama Kalteng 0,01 derajat (~1 km)
# Bbox: latN=-0.2, latS=-4.8, lonW=109.8, lonE=116.2 -> H=460, W=640
LTU, LSL, LOB, LOT = -0.2, -4.8, 109.8, 116.2
H, W = 460, 640

# World File (.pgw) untuk grid Kalteng (0.01 deg/px)
# Baris 1: ukuran piksel X (+0.01)
# Baris 2: rotasi Y (0.0)
# Baris 3: rotasi X (0.0)
# Baris 4: ukuran piksel Y (-0.01)
# Baris 5: bujur pusat piksel (0,0) = 109.805
# Baris 6: lintang pusat piksel (0,0) = -0.205
PGW_CONTENT = "0.01\n0.0\n0.0\n-0.01\n109.805\n-0.205\n"

# Definisi proyeksi WKT EPSG:4326 (WGS 84) untuk berkas .prj
PRJ_CONTENT = (
    'GEOGCS["WGS 84",DATUM["WGS_1984",SPHEROID["WGS 84",6378137,298.257223563,'
    'AUTHORITY["EPSG","7030"]],AUTHORITY["EPSG","6326"]],PRIMEM["Greenwich",0,'
    'AUTHORITY["EPSG","8901"]],UNIT["degree",0.0174532925199433,AUTHORITY["EPSG","9122"]],'
    'AUTHORITY["EPSG","4326"]]'
)

def buat_layer_garis_pantai():
    """Merasterisasi garis pantai Natural Earth 10m ke larik RGBA 460x640."""
    img_pantai = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw_pantai = ImageDraw.Draw(img_pantai)

    if not PANTAI_PATH.exists():
        print(f"Peringatan: Berkas garis pantai tidak ditemukan di {PANTAI_PATH}")
        return img_pantai

    with open(PANTAI_PATH, "r", encoding="utf-8") as f:
        coast_geo = json.load(f)

    coast_lines = []
    for feat in coast_geo.get("features", []):
        geom = feat.get("geometry", {})
        gt = geom.get("type")
        coords = geom.get("coordinates", [])
        if gt == "LineString":
            coast_lines.append(coords)
        elif gt == "MultiLineString":
            coast_lines.extend(coords)

    for seg in coast_lines:
        pts = []
        for slo, sla in seg:
            if (LOB - 0.2 <= slo <= LOT + 0.2) and (LSL - 0.2 <= sla <= LTU + 0.2):
                x = (slo - LOB) / 0.01
                y = (LTU - sla) / 0.01
                pts.append((x, y))
            else:
                if len(pts) > 1:
                    draw_pantai.line(pts, fill=(255, 200, 0, 255), width=2)
                pts = []
        if len(pts) > 1:
            draw_pantai.line(pts, fill=(255, 200, 0, 255), width=2)

    return img_pantai

def muat_band_adegan(folder, kt, band):
    """Memuat dan menggabungkan segmen citra Himawari untuk satu band."""
    pola = rf"_B{band:02d}_FLDK_[RR]\d\d_S\d+\.DAT\.bz2$"
    paths = [
        os.path.join(folder, f) for f in os.listdir(folder)
        if re.search(pola, f) and f"_{kt}_" in f
    ]
    if not paths:
        raise FileNotFoundError(f"Band {band} waktu {kt} tidak ditemukan di {folder}")

    byres = {}
    for p in paths:
        m = re.search(rf"_B{band:02d}_FLDK_(R\d\d)_S\d+\.DAT\.bz2$", p)
        if m:
            byres.setdefault(m.group(1), []).append(p)

    for pref in ["R05", "R10", "R20"]:
        if pref in byres and len(byres[pref]) > 0:
            res = pref
            break
    else:
        res = max(byres, key=lambda r: len(byres[r]))

    paths = byres[res]
    infos, tiles = [], []
    for p in paths:
        i, a = baca_hsd(p)
        infos.append(i)
        tiles.append((int(i["seg_first_line"] or 0), a))
    tiles.sort(key=lambda t: t[0])

    info = dict(infos[0])
    info["line0"] = (tiles[0][0] - 1) if int(info["seg_total"] or 1) > 1 else None
    info["lines"] = sum(t[1].shape[0] for t in tiles)
    plane = tiles[0][1] if len(tiles) == 1 else np.vstack([t[1] for t in tiles])
    return info, plane, res

def siapkan_paket_adegan(sid, sat, kt, img_pantai):
    """Menghasilkan satu paket lengkap anotasi QGIS untuk adegan Kalteng."""
    folder = Path(DATA_ROOT) / sat / sid
    out_dir = ANOTASI_DIR / sid
    out_dir.mkdir(parents=True, exist_ok=True)
    print(f"\n[MEMPROSES ANOTASI] {sid} (Key Time: {kt} UTC, Satelit: {sat})")

    # 1. Ekstraksi dan resampling band B01, B02, B03, B13 ke grid (460, 640)
    grid_bands = {}
    for b in [1, 2, 3, 13]:
        info, plane, res = muat_band_adegan(folder, kt, b)
        box, sub = potong_lalo(info, plane, LTU, LSL, LOB, LOT)
        # Penjaga geolokasi sama dengan pembuat dataset (ambang 0.30 utk
        # kurvilinearitas CGMS, lihat catatan di pembuat_dataset).
        penjaga_kotak(info, box, (H, W), (LTU, LSL, LOB, LOT),
                      ambang_deg=0.30, label="%s anotasi B%02d" % (sid, b))
        if b in [1, 2, 3]:
            rad = sub.astype(np.float32) * float(info["gain"]) + float(info["off"])
            c_prime = float(info.get("c_prime", 0.0) or 0.0)
            val = np.maximum(0.0, rad * c_prime).astype(np.float32)
        else:
            val = tb_ir(info, sub).astype(np.float32)

        pil_mode = Image.Resampling.BOX if res == "R05" else Image.Resampling.BILINEAR
        pil_img = Image.fromarray(val).resize((W, H), pil_mode)
        grid_bands[b] = np.asarray(pil_img, dtype=np.float32)
        print(f"  Band {b:02d} ({res}) -> grid min={grid_bands[b].min():.4f}, max={grid_bands[b].max():.4f}")

    # 2. Komposit RGB (Red=B03, Green=B02, Blue=B01) PEREGANGAN TETAP (Fixed Stretch)
    # Reflektansi Albedo rentang tetap: 0.0 s.d. 0.75 dengan gamma 1.2
    max_ref = 0.75
    r = np.clip(grid_bands[3] / max_ref, 0.0, 1.0) ** (1.0 / 1.2) * 255.0
    g = np.clip(grid_bands[2] / max_ref, 0.0, 1.0) ** (1.0 / 1.2) * 255.0
    b = np.clip(grid_bands[1] / max_ref, 0.0, 1.0) ** (1.0 / 1.2) * 255.0
    rgb_arr = np.stack([r, g, b], axis=-1).astype(np.uint8)
    img_rgb = Image.fromarray(rgb_arr)

    # Simpan RGB + World File + PRJ
    img_rgb.save(out_dir / "rgb.png")
    with open(out_dir / "rgb.pgw", "w") as f:
        f.write(PGW_CONTENT)
    with open(out_dir / "rgb.prj", "w") as f:
        f.write(PRJ_CONTENT)

    # 3. TB13 (Grayscale Kelvin 200 K - 310 K)
    tb13_norm = np.clip((grid_bands[13] - 200.0) / (310.0 - 200.0), 0.0, 1.0) * 255.0
    img_tb13 = Image.fromarray(tb13_norm.astype(np.uint8))
    img_tb13.save(out_dir / "tb13.png")
    with open(out_dir / "tb13.pgw", "w") as f:
        f.write(PGW_CONTENT)
    with open(out_dir / "tb13.prj", "w") as f:
        f.write(PRJ_CONTENT)

    # 4. Topeng Awan Dingin (TB13 < 265 K)
    mask_cloud = (grid_bands[13] < 265.0).astype(np.uint8) * 255
    img_cloud = Image.fromarray(mask_cloud)
    img_cloud.save(out_dir / "awan_dingin.png")
    with open(out_dir / "awan_dingin.pgw", "w") as f:
        f.write(PGW_CONTENT)
    with open(out_dir / "awan_dingin.prj", "w") as f:
        f.write(PRJ_CONTENT)

    # 5. Layer Garis Pantai (RGBA terpisah)
    img_pantai.save(out_dir / "garis_pantai.png")
    with open(out_dir / "garis_pantai.pgw", "w") as f:
        f.write(PGW_CONTENT)
    with open(out_dir / "garis_pantai.prj", "w") as f:
        f.write(PRJ_CONTENT)

    # 6. Template GeoJSON poligon KOSONG
    template_geo = {
        "type": "FeatureCollection",
        "name": f"template_anotasi_kalteng_{sid}",
        "crs": {
            "type": "name",
            "properties": {"name": "urn:ogc:def:crs:OGC:1.3:CRS84"}
        },
        "features": []
    }
    with open(out_dir / "template_anotasi_kalteng.geojson", "w", encoding="utf-8") as f:
        json.dump(template_geo, f, indent=2)

    # 7. Verifikasi Georeferensi: Overlay garis pantai pada RGB
    img_cek = img_rgb.convert("RGBA")
    img_cek.paste(img_pantai, (0, 0), img_pantai)
    cek_path = LAPORAN_DIR / f"cek_georef_kalteng_{sid}.png"
    img_cek.save(cek_path)
    print(f"  [OK] Paket anotasi lengkap tersimpan di: {out_dir}")
    print(f"  [OK] Verifikasi overlay garis pantai: {cek_path}")

def main():
    # --out <dir>: tulis paket ke <dir>/kalteng/<scene> (untuk salinan bersih
    # penganotasi B); tanpa --out perilaku lama (docs/anotasi/kalteng).
    out = None
    argv = sys.argv[1:]
    if "--out" in argv:
        out = Path(argv[argv.index("--out") + 1])
        out.mkdir(parents=True, exist_ok=True)
        anotasi_dir = out / "kalteng"
        anotasi_dir.mkdir(parents=True, exist_ok=True)
        global ANOTASI_DIR, LAPORAN_DIR
        ANOTASI_DIR = anotasi_dir
        LAPORAN_DIR = out / "laporan"
    ANOTASI_DIR.mkdir(parents=True, exist_ok=True)
    LAPORAN_DIR.mkdir(parents=True, exist_ok=True)

    print("=" * 70)
    print("PENYIAPAN PAKET ANOTASI QGIS UPWIND (GRID 0.01 DERAJAT)")
    print(f"Direktori Keluaran : {ANOTASI_DIR}")
    print(f"Grid Kalteng       : {H}x{W} (lat: {LSL} s.d. {LTU}, lon: {LOB} s.d. {LOT})")
    print("=" * 70)

    img_pantai = buat_layer_garis_pantai()

    target_adegan = [
        ("asap_2019-09-05", "noaa-himawari8", "0300"),
        ("asap_2019-09-14", "noaa-himawari8", "0300"),
        ("terkini_2026-10-23", "noaa-himawari9", "0300"),
    ]

    for sid, sat, kt in target_adegan:
        siapkan_paket_adegan(sid, sat, kt, img_pantai)

    print("\n" + "=" * 70)
    print("SEMUA PAKET ANOTASI QGIS SELESAI DISIAPKAN DENGAN BERHASIL.")
    print("=" * 70)

if __name__ == "__main__":
    main()
