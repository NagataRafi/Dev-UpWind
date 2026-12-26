# -*- coding: utf-8 -*-
"""Tabel statistik laut per satelit (H8 vs H9) untuk pembandingrin pemahaman.

Metode:
- Laut ditentukan dari garis pantai Natural Earth 10m (data/coast_ne10m.geojson)
  dirasterisasi ke grid kalteng 0,01 derajat; wilayah laut = selatan garis
  pantai dalam kotak lat -4,6..-4,0, lon 113,8..115,9 (patch kalteng p05).
- B01 laut = median t0_B01_albedo; TB13 laut cerah = median t0_B13_TB_kelvin
  untuk piksel ber-TB13 > 280 K (cerah).
- Tanpa kesimpulan sebab; perbandingan lintas satelit HANYA statistik
  deskriptif (kalibrasi, geometri matahari, sunglint belum diuji).

Jalankan: python -m eval.tabel_statistik_p3a <dir_dataset> <out_md>
"""
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

KOTAK_LAUT = (115.8, -4.6, 113.8, -4.0)  # lonE, latS, lonB, latN kira-kira
AMBANG_TB_CERAH = 280.0


def laut_mask(pantai_path, dpp=0.01):
    """Maske laut dari garis pantai NE10m: piksel dalam kotak yang jauh dari
    garis daratan (garis pantai 10m digambar lalu di-'dilasi' 2 piksel)."""
    data = json.load(open(pantai_path, encoding="utf-8"))

    lat_n, lon_b, lat_s, lon_t = -4.0, 113.8, -4.6, 115.9
    tinggi = int(round((lat_n - lat_s) / dpp))
    lebar = int(round((lon_t - lon_b) / dpp))
    img = Image.new("L", (lebar, tinggi), 0)
    gambar = ImageDraw.Draw(img)
    for ft in data["features"]:
        garis = ft["geometry"]["coordinates"]
        sekuens = [((lon - lon_b) / dpp, (lat_n - lat) / dpp)
                   for lon, lat in garis]
        gambar.line(sekuens, fill=255, width=6)
    darat_dilereng = np.asarray(img) > 0

    # laut = bukan daratan-dilereng (pantai + 2 piksel)
    laut = ~darat_dilereng
    # buang pinggir kotak agar cekanan tepi tidak membatasi median
    laut[:2, :] = False
    laut[-2:, :] = False
    laut[:, :2] = False
    laut[:, -2:] = False
    return laut, (lon_b, lat_s, lon_t, lat_n), (lebar, tinggi)


def tabel_dari_dataset(dir_ds, pantai_path):
    idx = json.load(open(os.path.join(dir_ds, "dataset_index.json"),
                         encoding="utf-8"))
    mask_l, kotak, ukuran = laut_mask(pantai_path)
    baris = []
    dpp = 0.01
    lat_n_grid, lon_b_grid = -0.2, 109.8
    # peta: baris mask (lat -4.0..-4.6) & kolom (lon 113.8..115.9)
    for sid in sorted({m["scene_id"] for m in idx}):
        p05 = [m for m in idx if m["scene_id"] == sid
               and m["patch_id"].endswith("kalteng_p05")]
        if not p05:
            continue
        p = p05[0]
        r0, c0 = p["row_offset"], p["col_offset"]
        npz = np.load(os.path.join(dir_ds, p["patch_id"] + ".npz"))
        b01 = npz["features"][0]
        tb13 = npz["features"][5]
        r_box = int(round((lat_n_grid - (-4.0)) / dpp))   # baris grid penuh utk lat -4.0
        c_box = int(round((113.8 - lon_b_grid) / dpp))
        # irisan dalam patch: baris r_lo..r_hi grid penuh -> patch index rr-a r_box-r0
        r_lo, r_hi = r_box - r0, r_box - r0 + mask_l.shape[0]
        c_lo, c_hi = c_box - c0, c_box - c0 + mask_l.shape[1]
        sl = (slice(max(0, r_lo), min(256, r_hi)),
              slice(max(0, c_lo), min(256, c_hi)))
        b01_l = b01[sl]
        tb_l = tb13[sl]
        off_r = max(0, r_lo) - r_lo if r_lo < 0 else 0
        off_c = max(0, c_lo) - c_lo if c_lo < 0 else 0
        m = mask_l[off_r:off_r + b01_l.shape[0], off_c:off_c + b01_l.shape[1]]
        cerah = m & (tb_l > AMBANG_TB_CERAH) & np.isfinite(tb_l) & np.isfinite(b01_l)
        val_b01 = b01_l[m & np.isfinite(b01_l)]
        val_tb = tb_l[cerah]
        baris.append({
            "scene_id": sid,
            "sat": p["sat"],
            "b01_median": round(float(np.median(val_b01)), 4) if val_b01.size else None,
            "tb13_median_cerah": round(float(np.median(val_tb)), 2) if val_tb.size else None,
            "n_laut": int(m.sum()),
            "n_cerah": int(cerah.sum()),
        })
    return baris


def tulis_md(rows, path):
    lines = [
        "# Tabel statistik laut per satelit (H8 vs H9) — dataset P3a fisik",
        "",
        "Sumber: piksel laut (garis pantai NE10m, tilereng 2 piksel) dalam kotak"
        " lat -4,0..-4,6, lon 113,8..115,9 (patch kalteng p05). B01 = median"
        " t0_B01_albedo; TB13 = median t0_B13_TB_kelvin hanya piksel TB13 > 280 K"
        " (cerah).",
        "",
        "**Peringatan**: statistik deskriptif saja. Sebab perbedaan (kalibrasi,"
        " geometri matahari, sunglint) **belum diuji**. Ini bukan klaim"
        " kesetaraan/identitas lintas satelit.",
        "",
        "| adegan | satelit | B01 laut (median) | TB13 laut cerah (median K) | n piksel laut | n cerah |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for r in rows:
        lines.append("| %s | %s | %s | %s | %d | %d |" % (
            r["scene_id"], r["sat"].replace("noaa-himawari", "H"),
            None if r["b01_median"] is None else r["b01_median"],
            None if r["tb13_median_cerah"] is None else r["tb13_median_cerah"],
            r["n_laut"], r["n_cerah"]))
    lines.append("")
    lines.append("[Asumsi] pilih kotak laut selatan Kalimantan Tengah memakai"
                 " garis pantai NE10m; tidak ada verifikasi lapangan.")
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def main():
    from pipeline.config import get_data_dir

    dir_ds = sys.argv[1] if len(sys.argv) > 1 else \
        str(get_data_dir() / "dataset_p3a_fisik_v2")
    out = sys.argv[2] if len(sys.argv) > 2 else \
        "docs/laporan/2026-10-31_tabel-statistik-laut-p3a.md"
    pantai = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                          "data", "coast_ne10m.geojson")
    rows = tabel_dari_dataset(dir_ds, pantai)
    for r in rows:
        print(r)
    tulis_md(rows, out)
    print("tabel ditulis:", out)


if __name__ == "__main__":
    main()
