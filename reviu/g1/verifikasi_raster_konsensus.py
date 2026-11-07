#!/usr/bin/env python3
"""
Skrip independen reviu G1: Rasterisasi GeoJSON dan Konsensus 4-Kelas.
Tidak mengimpor modul apapun dari eval/ (eval.konsensus, eval.kesepakatan, dll).
"""

import json
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

SCENES = ["asap_2019-09-05", "asap_2019-09-14", "terkini_2026-10-23"]
GRID_HEIGHT = 460
GRID_WIDTH = 640
X0 = 109.805
Y0 = -0.205
DX = 0.01
DY = 0.01

LAPORAN_METRIK = {
    "asap_2019-09-05": {"iou": 0.3354, "dice": 0.5023},
    "asap_2019-09-14": {"iou": 0.4685, "dice": 0.6380},
    "terkini_2026-10-23": {"iou": 0.6557, "dice": 0.7921},
}


def muat_poligon(geojson_path):
    """Mengekstrak poligon fitur id 1 dan 2 dari berkas GeoJSON."""
    with open(geojson_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    poligon_list = []
    for feat in data.get("features", []):
        props = feat.get("properties", {})
        fid = props.get("id")
        if fid not in (1, 2):
            continue
        geom = feat.get("geometry", {})
        gtype = geom.get("type")
        coords = geom.get("coordinates", [])
        if gtype == "Polygon":
            poligon_list.append(coords)
        elif gtype == "MultiPolygon":
            for p in coords:
                poligon_list.append(p)
    return poligon_list


def rasterisasi(poligon_list, konvensi="center"):
    """
    Rasterisasi poligon ke array uint8 berukuran 460x640.
    konvensi:
      - 'corner': (c, r) = ((lon - x0)/dx, (y0 - lat)/dy)
      - 'center': (c, r) = ((lon - x0)/dx + 0.5, (y0 - lat)/dy + 0.5)
    """
    img = Image.new("L", (GRID_WIDTH, GRID_HEIGHT), 0)
    draw = ImageDraw.Draw(img)

    for poly in poligon_list:
        if not poly:
            continue
        ext = poly[0]
        pts = []
        for lon, lat in ext:
            if konvensi == "center":
                c = (lon - X0) / DX + 0.5
                r = (Y0 - lat) / DY + 0.5
            elif konvensi == "corner":
                c = (lon - X0) / DX
                r = (Y0 - lat) / DY
            else:
                raise ValueError(f"Konvensi tidak dikenal: {konvensi}")
            pts.append((c, r))

        if len(pts) >= 3:
            draw.polygon(pts, outline=1, fill=1)

        for hole in poly[1:]:
            hpts = []
            for lon, lat in hole:
                if konvensi == "center":
                    c = (lon - X0) / DX + 0.5
                    r = (Y0 - lat) / DY + 0.5
                elif konvensi == "corner":
                    c = (lon - X0) / DX
                    r = (Y0 - lat) / DY
                hpts.append((c, r))
            if len(hpts) >= 3:
                draw.polygon(hpts, outline=0, fill=0)

    return np.array(img, dtype=np.uint8)


def hitung_iou_dice(mask_a, mask_b):
    pasti = (mask_a == 1) & (mask_b == 1)
    union = (mask_a == 1) | (mask_b == 1)
    a_sum = np.sum(mask_a == 1)
    b_sum = np.sum(mask_b == 1)
    pasti_sum = np.sum(pasti)
    union_sum = np.sum(union)

    iou = float(pasti_sum / union_sum) if union_sum > 0 else 0.0
    dice = float((2 * pasti_sum) / (a_sum + b_sum)) if (a_sum + b_sum) > 0 else 0.0
    return iou, dice, int(pasti_sum), int(union_sum)


def main():
    repo_root = Path("C:/Users/ADMIN/reviu_g1")
    out_dir = Path("D:/upwind_data/reviu_g1")
    out_dir.mkdir(parents=True, exist_ok=True)

    ringkasan_ref_path = Path("D:/upwind_data/anotasi_pilot/konsensus/ringkasan_konsensus.json")
    with open(ringkasan_ref_path, "r", encoding="utf-8") as f:
        ringkasan_ref = json.load(f)

    hasil_keseluruhan = {}

    for scene in SCENES:
        path_a = repo_root / f"docs/anotasi/kalteng/{scene}/hasil_anotasi_kalteng.geojson"
        path_b = repo_root / f"docs/anotasi/kalteng/{scene}/penganotasi_B/hasil_anotasi_kalteng_B.geojson"

        polys_a = muat_poligon(path_a)
        polys_b = muat_poligon(path_b)

        # 1. Hitung dengan kedua konvensi
        mask_a_corner = rasterisasi(polys_a, "corner")
        mask_b_corner = rasterisasi(polys_b, "corner")
        iou_corner, dice_corner, pasti_corner, union_corner = hitung_iou_dice(mask_a_corner, mask_b_corner)

        mask_a_center = rasterisasi(polys_a, "center")
        mask_b_center = rasterisasi(polys_b, "center")
        iou_center, dice_center, pasti_center, union_center = hitung_iou_dice(mask_a_center, mask_b_center)

        # 2. Bangun 4 kelas di grid P (corner convention yang dipakai pipeline)
        pasti_px = int(np.sum((mask_a_corner == 1) & (mask_b_corner == 1)))
        hanya_a_px = int(np.sum((mask_a_corner == 1) & (mask_b_corner == 0)))
        hanya_b_px = int(np.sum((mask_a_corner == 0) & (mask_b_corner == 1)))
        bukan_asap_px = int(np.sum((mask_a_corner == 0) & (mask_b_corner == 0)))
        total_px = pasti_px + hanya_a_px + hanya_b_px + bukan_asap_px

        ref_s = ringkasan_ref[scene]
        ref_pasti = ref_s["kelas_1_asap_pasti"]["piksel"]
        ref_hanya_a = ref_s["kelas_255_ragu_total"]["rincian"]["hanya_a"]["piksel"]
        ref_hanya_b = ref_s["kelas_255_ragu_total"]["rincian"]["hanya_b"]["piksel"]
        ref_bukan = ref_s["kelas_0_bukan_asap"]["piksel"]

        cocok_ref = (
            (pasti_px == ref_pasti) and
            (hanya_a_px == ref_hanya_a) and
            (hanya_b_px == ref_hanya_b) and
            (bukan_asap_px == ref_bukan)
        )

        lap_iou = LAPORAN_METRIK[scene]["iou"]
        lap_dice = LAPORAN_METRIK[scene]["dice"]

        hasil_keseluruhan[scene] = {
            "corner": {
                "iou": iou_corner,
                "dice": dice_corner,
                "pasti_px": pasti_corner,
                "union_px": union_corner,
            },
            "center": {
                "iou": iou_center,
                "dice": dice_center,
                "pasti_px": pasti_center,
                "union_px": union_center,
            },
            "selisih_sensitivitas": {
                "delta_iou": iou_center - iou_corner,
                "delta_dice": dice_center - dice_corner,
            },
            "perbandingan_laporan": {
                "laporan_iou": lap_iou,
                "laporan_dice": lap_dice,
                "selisih_corner_vs_laporan_iou": iou_corner - lap_iou,
                "selisih_corner_vs_laporan_dice": dice_corner - lap_dice,
            },
            "empat_kelas_grid_p": {
                "pasti": pasti_px,
                "hanya_a": hanya_a_px,
                "hanya_b": hanya_b_px,
                "bukan_asap": bukan_asap_px,
                "total": total_px,
                "referensi_pasti": ref_pasti,
                "referensi_hanya_a": ref_hanya_a,
                "referensi_hanya_b": ref_hanya_b,
                "referensi_bukan": ref_bukan,
                "cocok_sempurna": cocok_ref,
            }
        }

    out_file = out_dir / "hasil_raster_konsensus.json"
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(hasil_keseluruhan, f, indent=2)

    print(f"Hasil verifikasi tersimpan di {out_file}")
    for sc, res in hasil_keseluruhan.items():
        print(f"\nAdegan: {sc}")
        print(f"  Corner IoU: {res['corner']['iou']:.6f} (Laporan: {res['perbandingan_laporan']['laporan_iou']})")
        print(f"  Corner Dice: {res['corner']['dice']:.6f} (Laporan: {res['perbandingan_laporan']['laporan_dice']})")
        print(f"  Center IoU: {res['center']['iou']:.6f}, Center Dice: {res['center']['dice']:.6f}")
        print(f"  Delta Sensitivitas (Center - Corner): dIoU={res['selisih_sensitivitas']['delta_iou']:+.6f}, dDice={res['selisih_sensitivitas']['delta_dice']:+.6f}")
        print(f"  Cocok 4 Kelas vs ringkasan_konsensus.json: {res['empat_kelas_grid_p']['cocok_sempurna']}")


if __name__ == "__main__":
    main()
