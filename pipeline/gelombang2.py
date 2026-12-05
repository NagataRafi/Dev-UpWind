# -*- coding: utf-8 -*-
"""
Pipeline Gelombang 2 Adegan Anotasi Upwind (Fase P3b):
1. Mengunduh 4 adegan baru menggunakan modul pipeline/unduh_pilot_8_adegan.py.
2. Membuat dataset fisik 15 kanal ke D:\\upwind_data\\dataset_p3b_fisik_v1
   menggunakan pipeline/pembuat_dataset.py (tanpa menimpa dataset_p3a_*).
3. Menyiapkan paket anotasi QGIS terpisah untuk Penganotasi A dan B di
   D:\\upwind_data\\anotasi_gelombang2\\ (serta template GeoJSON kosong di repo).
"""

import os
import sys
import json
import shutil
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config import DATA_ROOT
import unduh_pilot_8_adegan as unduh_mod
import pembuat_dataset as ds_mod
from olah_himawari_fm1 import tb_ir, potong_lalo
from penjaga_kotak import penjaga_kotak
from navigasi_ahi import resampel_ke_grid, penjaga_grid_rektifikasi
from siapkan_anotasi import muat_band_adegan, PRJ_CONTENT, PANTAI_PATH

PROJ_ROOT = Path(__file__).resolve().parent.parent

GELOMBANG2_SCENES = [
    {
        "id": "kalteng_2023-10-02",
        "sat": "noaa-himawari9",
        "date": "2023/10/02",
        "key_time": "0300",
        "context_times": ["0220", "0230", "0250"],
        "region": "kalteng",
    },
    {
        "id": "kalteng_2019-09-24",
        "sat": "noaa-himawari8",
        "date": "2019/09/24",
        "key_time": "0300",
        "context_times": ["0220", "0230", "0250"],
        "region": "kalteng",
    },
    {
        "id": "kalteng_2019-10-18",
        "sat": "noaa-himawari8",
        "date": "2019/10/18",
        "key_time": "0300",
        "context_times": ["0220", "0230", "0250"],
        "region": "kalteng",
    },
    {
        "id": "riau_2019-08-12",
        "sat": "noaa-himawari8",
        "date": "2019/08/12",
        "key_time": "0400",
        "context_times": ["0320", "0330", "0350"],
        "region": "riau",
    },
]


def _buat_layer_pantai_wilayah(bbox, grid_shape):
    ltu, lsl, lob, lot = bbox
    h, w = grid_shape
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    if not PANTAI_PATH.exists():
        return img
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
            if (lob - 0.2 <= slo <= lot + 0.2) and (lsl - 0.2 <= sla <= ltu + 0.2):
                x = (slo - lob) / 0.01 - 0.5
                y = (ltu - sla) / 0.01 - 0.5
                pts.append((x, y))
            else:
                if len(pts) > 1:
                    draw.line(pts, fill=(255, 200, 0, 255), width=2)
                pts = []
        if len(pts) > 1:
            draw.line(pts, fill=(255, 200, 0, 255), width=2)
    return img


def siapkan_paket_anotasi_wilayah(sc: dict, out_root: Path) -> Path:
    """Menyiapkan paket QGIS (PNG + PGW + PRJ + template GeoJSON kosong) untuk A dan B terpisah."""
    sid = sc["id"]
    sat = sc["sat"]
    kt = sc["key_time"]
    reg = sc["region"]
    g_info = ds_mod.KOTAK_GRID[reg]
    ltu, lsl, lob, lot = g_info["bbox"]
    h, w = g_info["grid_shape"]

    pgw_content = f"0.01\n0.0\n0.0\n-0.01\n{lob + 0.005:.3f}\n{ltu - 0.005:.3f}\n"
    folder = Path(DATA_ROOT) / sat / sid
    dir_a = out_root / "penganotasi_A" / reg / sid
    dir_b = out_root / "penganotasi_B" / reg / sid
    dir_lap = out_root / "laporan"
    dir_a.mkdir(parents=True, exist_ok=True)
    dir_b.mkdir(parents=True, exist_ok=True)
    dir_lap.mkdir(parents=True, exist_ok=True)

    grid_bands = {}
    for b in [1, 2, 3, 4, 13]:
        info, plane, res = muat_band_adegan(str(folder), kt, b)
        box, sub = potong_lalo(info, plane, ltu + 0.5, lsl - 0.5, lob - 0.5, lot + 0.5)
        l0_m, _, c0_m, _ = box
        info_sub = dict(info)
        info_sub["line0"] = float(info.get("line0") or 0.0) + l0_m
        info_sub["coff"] = float(info["coff"]) - c0_m
        info_sub["lines"], info_sub["cols"] = sub.shape
        penjaga_grid_rektifikasi(info_sub, (h, w), (ltu, lsl, lob, lot),
                                 ambang_deg=1e-3, label=f"{sid} anotasi B{b:02d}")
        if b in [1, 2, 3, 4]:
            rad = sub.astype(np.float32) * float(info_sub["gain"]) + float(info_sub["off"])
            c_prime = float(info_sub.get("c_prime", 0.0) or 0.0)
            val = np.maximum(0.0, rad * c_prime).astype(np.float32)
        else:
            val = tb_ir(info_sub, sub).astype(np.float32)
        metode_r = "area" if res == "R05" else "bilinear"
        grid_bands[b] = resampel_ke_grid(info_sub, val, (ltu, lsl, lob, lot), (h, w), metode=metode_r)

    max_ref = 0.75
    r = np.clip(grid_bands[3] / max_ref, 0.0, 1.0) ** (1.0 / 1.2) * 255.0
    g = np.clip(grid_bands[2] / max_ref, 0.0, 1.0) ** (1.0 / 1.2) * 255.0
    b_ch = np.clip(grid_bands[1] / max_ref, 0.0, 1.0) ** (1.0 / 1.2) * 255.0
    img_rgb = Image.fromarray(np.stack([r, g, b_ch], axis=-1).astype(np.uint8))

    tb13_norm = np.clip((grid_bands[13] - 200.0) / (310.0 - 200.0), 0.0, 1.0) * 255.0
    img_tb13 = Image.fromarray(tb13_norm.astype(np.uint8))
    img_cloud = Image.fromarray(((grid_bands[13] < 265.0).astype(np.uint8) * 255))
    img_pantai = _buat_layer_pantai_wilayah((ltu, lsl, lob, lot), (h, w))

    lapisan = [
        ("rgb", img_rgb),
        ("tb13", img_tb13),
        ("awan_dingin", img_cloud),
        ("garis_pantai", img_pantai),
    ]
    for nama, im in lapisan:
        im.save(dir_a / f"{nama}.png")
        (dir_a / f"{nama}.pgw").write_text(pgw_content, encoding="utf-8")
        (dir_a / f"{nama}.prj").write_text(PRJ_CONTENT, encoding="utf-8")

    tpl_name = f"template_anotasi_{reg}.geojson"
    template_geo = {
        "type": "FeatureCollection",
        "name": f"template_anotasi_{reg}_{sid}",
        "crs": {"type": "name", "properties": {"name": "urn:ogc:def:crs:OGC:1.3:CRS84"}},
        "features": [],
    }
    (dir_a / tpl_name).write_text(json.dumps(template_geo, indent=2), encoding="utf-8")

    # Salin ke folder penganotasi_B secara terpisah
    for fpath in dir_a.iterdir():
        shutil.copy2(fpath, dir_b / fpath.name)

    # Simpan juga template kosong saja di repo: docs/anotasi/<wilayah>/<adegan>/
    repo_tpl_dir = PROJ_ROOT / "docs" / "anotasi" / reg / sid
    repo_tpl_dir.mkdir(parents=True, exist_ok=True)
    (repo_tpl_dir / tpl_name).write_text(json.dumps(template_geo, indent=2) + "\n", encoding="utf-8")

    img_cek = img_rgb.convert("RGBA")
    img_cek.paste(img_pantai, (0, 0), img_pantai)
    img_cek.save(dir_lap / f"cek_georef_{reg}_{sid}.png")

    b04_gray = (np.clip(grid_bands[4] / 0.50, 0.0, 1.0) * 255.0).astype(np.uint8)
    img_b04_cek = Image.fromarray(b04_gray).convert("RGBA")
    img_b04_cek.paste(img_pantai, (0, 0), img_pantai)
    img_b04_cek.save(dir_lap / f"cek_georef_b04_{reg}_{sid}.png")
    return dir_a


def jalankan_gelombang2() -> dict:
    """Menjalankan unduhan, pembuatan dataset_p3b_fisik_v1, dan paket anotasi A/B."""
    unduh_mod.PILOT_SCENES = GELOMBANG2_SCENES
    items = unduh_mod.buat_daftar_unduhan()
    head_cache = unduh_mod.muat_atau_ambil_cache_head(items)

    hasil_unduh = []
    def _pekerja(args):
        idx, it = args
        return it["scene_id"], unduh_mod.unduh_dan_verifikasi_satu(it, head_cache.get(it["url"]), idx + 1, len(items))

    with ThreadPoolExecutor(max_workers=unduh_mod.MAX_PARALEL) as ex:
        for sid, res in ex.map(_pekerja, enumerate(items)):
            hasil_unduh.append((sid, res))

    gagal = [x for x in hasil_unduh if x[1][0] not in ("SUDAH_LENGKAP", "VERIFIKASI_OK")]
    if gagal:
        raise RuntimeError(f"Ada berkas gagal unduh/verifikasi: {gagal}")

    out_ds = os.path.join(DATA_ROOT, "dataset_p3c_fisik_v1")
    os.makedirs(out_ds, exist_ok=True)
    semua_meta = []
    for sc in GELOMBANG2_SCENES:
        semua_meta.extend(ds_mod.proses_satu_adegan(sc, out_ds, b03_efektif="native"))
    with open(os.path.join(out_ds, "dataset_index.json"), "w", encoding="utf-8") as f:
        json.dump(semua_meta, f, indent=2, ensure_ascii=False)

    anot_root = Path(DATA_ROOT) / "anotasi_gelombang2_v2"
    paket_dirs = [str(siapkan_paket_anotasi_wilayah(sc, anot_root)) for sc in GELOMBANG2_SCENES]
    return {"total_berkas": len(items), "total_patch": len(semua_meta), "paket_dirs": paket_dirs}


def main():
    ringkasan = jalankan_gelombang2()
    print("SELESAI GELOMBANG 2:", json.dumps(ringkasan, indent=2))


if __name__ == "__main__":
    main()
