# -*- coding: utf-8 -*-
"""
Modul pembangun label konsensus antar-penganotasi A dan B [Usulan desain].

Menggabungkan anotasi poligon A dan B menjadi larik (array) uint8:
- 1 = asap pasti (disepakati oleh A dan B tanpa keraguan)
- 0 = bukan asap (di luar poligon A dan B)
- 255 = ragu (hanya salah satu penganotasi, atau poligon bertanda ragu=1)

Hanya menggunakan pustaka standar Python, numpy, dan Pillow.
"""
import os
import sys
import json
import argparse
import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from eval.validasi_anotasi import baca_pgw, raster_geometri


def baca_pgw_fleksibel(pgw_input):
    """Membaca parameter .pgw baik dari jalur berkas string maupun list/tuple/dict langsung."""
    if isinstance(pgw_input, (str, bytes, os.PathLike)):
        return baca_pgw(str(pgw_input))
    elif isinstance(pgw_input, (list, tuple)) and len(pgw_input) == 6:
        return [float(x) for x in pgw_input]
    elif isinstance(pgw_input, dict):
        dx = float(pgw_input.get("dx", 1.0))
        dy = float(pgw_input.get("dy", -1.0))
        x0 = float(pgw_input.get("x0", 0.0))
        y0 = float(pgw_input.get("y0", 0.0))
        return [dx, 0.0, 0.0, dy, x0, y0]
    else:
        raise ValueError("Parameter pgw_input tidak dikenali: %s" % type(pgw_input))


def muat_mask_pasti_dan_ragu(geojson_path, pgw, lebar=640, tinggi=460):
    """Memuat fitur GeoJSON dan memisahkan ke dalam dua masker boolean:
    - mask_pasti: fitur dengan ragu != 1 (dan ragu bukan True / '1')
    - mask_ragu: fitur dengan ragu == 1 (atau True / '1')

    Jika berkas tidak ada, bernilai None, atau fitur kosong, kembalikan dua masker False.
    """
    mask_pasti = np.zeros((tinggi, lebar), dtype=bool)
    mask_ragu = np.zeros((tinggi, lebar), dtype=bool)

    if not geojson_path:
        return mask_pasti, mask_ragu

    # Bisa menerima dict data geojson langsung (untuk pengujian unit sintetis)
    if isinstance(geojson_path, dict):
        data = geojson_path
    elif os.path.isfile(str(geojson_path)):
        with open(str(geojson_path), "r", encoding="utf-8") as f:
            data = json.load(f)
    else:
        return mask_pasti, mask_ragu

    features = data.get("features", [])
    pgw_params = baca_pgw_fleksibel(pgw)

    for ft in features:
        props = ft.get("properties") or {}
        val_ragu = props.get("ragu")
        is_ragu = val_ragu in (1, "1", True)

        geom = ft.get("geometry")
        if not geom:
            continue

        mask_ft = raster_geometri(geom, pgw_params, lebar, tinggi)
        if is_ragu:
            mask_ragu |= mask_ft
        else:
            mask_pasti |= mask_ft

    return mask_pasti, mask_ragu


def bangun_label_konsensus(path_a, path_b, path_pgw, lebar=640, tinggi=460):
    """Membangun larik uint8 label konsensus dari dua rujukan anotasi A dan B.

    Aturan pelabelan:
    - 1   : Asap pasti (disepakati A dan B, tidak ada tanda ragu)
    - 255 : Ragu (hanya salah satu penganotasi, atau fitur bertanda ragu=1 di A atau B)
    - 0   : Bukan asap (di luar seluruh poligon A dan B)

    Parameter:
    - path_a: jalur berkas GeoJSON penganotasi A (atau dict GeoJSON)
    - path_b: jalur berkas GeoJSON penganotasi B (atau dict GeoJSON)
    - path_pgw: jalur berkas .pgw (atau dict/tuple koefisien)
    - lebar, tinggi: dimensi larik luaran (default 640x460)

    Mengembalikan:
    - label_array: np.ndarray uint8 dengan bentuk (tinggi, lebar) bernilai {0, 1, 255}
    - stats: kamus metrik piksel dan fraksi terhadap total luas grid
    """
    a_pasti, a_ragu = muat_mask_pasti_dan_ragu(path_a, path_pgw, lebar, tinggi)
    b_pasti, b_ragu = muat_mask_pasti_dan_ragu(path_b, path_pgw, lebar, tinggi)

    # 1. Seluruh area poligon bertanda ragu dari salah satu atau kedua penganotasi
    ragu_fitur = a_ragu | b_ragu

    # 2. Area pasti: disepakati keduanya tanpa ada tanda ragu
    mask_pasti = (a_pasti & b_pasti) & (~ragu_fitur)

    # 3. Area ketidaksepakatan (hanya salah satu penganotasi)
    hanya_a = a_pasti & (~b_pasti) & (~ragu_fitur)
    hanya_b = b_pasti & (~a_pasti) & (~ragu_fitur)

    # 4. Total ragu: perselisihan atau tanda ragu eksplisit
    mask_ragu_total = hanya_a | hanya_b | ragu_fitur

    # 5. Bukan asap: di luar gabungan seluruh poligon A dan B
    mask_bukan_asap = ~(a_pasti | a_ragu | b_pasti | b_ragu)

    # Bangun larik uint8 konsensus
    label_array = np.zeros((tinggi, lebar), dtype=np.uint8)
    label_array[mask_pasti] = 1
    label_array[mask_ragu_total] = 255
    # area mask_bukan_asap bernilai 0

    total_px = int(tinggi * lebar)
    px_pasti = int(np.sum(mask_pasti))
    px_ragu_total = int(np.sum(mask_ragu_total))
    px_bukan_asap = int(np.sum(mask_bukan_asap))
    px_hanya_a = int(np.sum(hanya_a))
    px_hanya_b = int(np.sum(hanya_b))
    px_ragu_fitur = int(np.sum(ragu_fitur))

    stats = {
        "dimensi": [tinggi, lebar],
        "total_piksel": total_px,
        "kelas_1_asap_pasti": {
            "piksel": px_pasti,
            "fraksi": (px_pasti / total_px) if total_px > 0 else 0.0,
        },
        "kelas_255_ragu_total": {
            "piksel": px_ragu_total,
            "fraksi": (px_ragu_total / total_px) if total_px > 0 else 0.0,
            "rincian": {
                "hanya_a": {
                    "piksel": px_hanya_a,
                    "fraksi": (px_hanya_a / total_px) if total_px > 0 else 0.0,
                },
                "hanya_b": {
                    "piksel": px_hanya_b,
                    "fraksi": (px_hanya_b / total_px) if total_px > 0 else 0.0,
                },
                "ragu_fitur": {
                    "piksel": px_ragu_fitur,
                    "fraksi": (px_ragu_fitur / total_px) if total_px > 0 else 0.0,
                },
            },
        },
        "kelas_0_bukan_asap": {
            "piksel": px_bukan_asap,
            "fraksi": (px_bukan_asap / total_px) if total_px > 0 else 0.0,
        },
    }

    return label_array, stats


def simpan_label_png(label_array, out_png_path):
    """Menyimpan larik uint8 sebagai berkas citra PNG skala abu-abu 8-bit (mode L)."""
    os.makedirs(os.path.dirname(os.path.abspath(out_png_path)), exist_ok=True)
    img = Image.fromarray(label_array, mode="L")
    img.save(out_png_path)
    return out_png_path


def jalankan_konsensus_adegan(adegan_dir, out_dir):
    """Memproses seluruh adegan pilot yang tersedia di adegan_dir dan menyimpan ke out_dir."""
    adegan_list = [
        "asap_2019-09-05",
        "asap_2019-09-14",
        "terkini_2026-10-23",
    ]

    os.makedirs(out_dir, exist_ok=True)
    ringkasan = {}

    for adegan in adegan_list:
        sub_dir = os.path.join(adegan_dir, adegan)
        path_a = os.path.join(sub_dir, "hasil_anotasi_kalteng.geojson")
        path_b = os.path.join(sub_dir, "penganotasi_B", "hasil_anotasi_kalteng_B.geojson")
        path_pgw = os.path.join(sub_dir, "rgb.pgw")

        if not os.path.isfile(path_a) or not os.path.isfile(path_b) or not os.path.isfile(path_pgw):
            continue

        label_arr, stats = bangun_label_konsensus(path_a, path_b, path_pgw)
        out_png = os.path.join(out_dir, "label_%s.png" % adegan)
        simpan_label_png(label_arr, out_png)

        stats["jalur_png"] = out_png
        ringkasan[adegan] = stats

    json_path = os.path.join(out_dir, "ringkasan_konsensus.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(ringkasan, f, indent=2, ensure_ascii=False)

    return ringkasan


def main():
    parser = argparse.ArgumentParser(description="Pembangun label konsensus A dan B [Usulan desain]")
    parser.add_argument("--a", default=None, help="Jalur berkas GeoJSON A")
    parser.add_argument("--b", default=None, help="Jalur berkas GeoJSON B")
    parser.add_argument("--pgw", default=None, help="Jalur berkas .pgw")
    parser.add_argument("--out-png", default=None, help="Jalur simpan label PNG")
    parser.add_argument("--adegan-dir", default="docs/anotasi/kalteng", help="Direktori kumpulan adegan kanonik")
    from pipeline.config import get_data_dir

    parser.add_argument("--out-dir", default=str(get_data_dir() / "anotasi_pilot" / "konsensus"), help="Direktori keluaran konsensus")
    args = parser.parse_args()

    if args.a and args.b and args.pgw:
        arr, stats = bangun_label_konsensus(args.a, args.b, args.pgw)
        if args.out_png:
            simpan_label_png(arr, args.out_png)
        print(json.dumps(stats, indent=2, ensure_ascii=False))
    else:
        ringkasan = jalankan_konsensus_adegan(args.adegan_dir, args.out_dir)
        print(json.dumps(ringkasan, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
