# -*- coding: utf-8 -*-
"""
Modul perhitungan kesepakatan antar-penganotasi (A vs B).
Menggunakan ulang fungsi rasterisasi dari eval.validasi_anotasi.
Hanya menggunakan stdlib, numpy, dan Pillow.
"""
import os
import sys
import json
import argparse
import numpy as np
from PIL import Image, ImageFilter

# Gunakan ulang fungsi dari eval.validasi_anotasi
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from eval.validasi_anotasi import baca_pgw, batas_adengan, raster_geometri


def muat_mask_geojson(geojson_path, pgw, lebar=640, tinggi=460, filter_id=None, abaikan_ragu=False):
    """Rasterisasi seluruh fitur dalam GeoJSON ke grid boolean (tinggi, lebar).

    filter_id: jika int atau str, hanya fitur dengan properties['id'] == filter_id
               yang dirasterisasi.
    abaikan_ragu: jika True, fitur dengan ragu == 1 atau ragu == True diabaikan.
    """
    if not os.path.isfile(geojson_path):
        raise FileNotFoundError("Berkas GeoJSON tidak ditemukan: %s" % geojson_path)

    with open(geojson_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    mask_total = np.zeros((tinggi, lebar), dtype=bool)
    features = data.get("features", [])

    for ft in features:
        props = ft.get("properties") or {}

        # Saring ID jika ditentukan
        if filter_id is not None:
            val_id = props.get("id")
            if val_id is None or str(val_id) != str(filter_id):
                continue

        # Saring ragu jika ditentukan
        if abaikan_ragu:
            val_ragu = props.get("ragu")
            if val_ragu in (1, "1", True):
                continue

        geom = ft.get("geometry")
        if not geom:
            continue

        mask_ft = raster_geometri(geom, pgw, lebar, tinggi)
        mask_total |= mask_ft

    return mask_total


def hitung_metrik_kesepakatan(mask_a, mask_b):
    """Hitung metrik kesepakatan biner antara dua masker boolean.

    Metrik yang tidak terdefinisi (mis. pembagi 0) dikembalikan sebagai None.
    """
    luas_a = int(np.sum(mask_a))
    luas_b = int(np.sum(mask_b))
    irisan = int(np.sum(mask_a & mask_b))
    gabungan = int(np.sum(mask_a | mask_b))

    iou = (irisan / gabungan) if gabungan > 0 else None
    dice = ((2.0 * irisan) / (luas_a + luas_b)) if (luas_a + luas_b) > 0 else None

    # Presisi dan Recall B terhadap A (memperlakukan A sebagai rujukan)
    presisi_b_thd_a = (irisan / luas_b) if luas_b > 0 else None
    recall_b_thd_a = (irisan / luas_a) if luas_a > 0 else None

    # Presisi dan Recall A terhadap B (memperlakukan B sebagai rujukan)
    presisi_a_thd_b = (irisan / luas_a) if luas_a > 0 else None
    recall_a_thd_b = (irisan / luas_b) if luas_b > 0 else None

    selisih_luas_px = luas_b - luas_a
    selisih_luas_relatif_persen = ((luas_b - luas_a) / luas_a * 100.0) if luas_a > 0 else None

    return {
        "luas_a": luas_a,
        "luas_b": luas_b,
        "irisan": irisan,
        "gabungan": gabungan,
        "iou": iou,
        "dice": dice,
        "presisi_b_thd_a": presisi_b_thd_a,
        "recall_b_thd_a": recall_b_thd_a,
        "presisi_a_thd_b": presisi_a_thd_b,
        "recall_a_thd_b": recall_a_thd_b,
        "selisih_luas_px": selisih_luas_px,
        "selisih_luas_relatif_persen": selisih_luas_relatif_persen,
    }


def geser_mask(mask, dx, dy):
    """Geser masker boolean sebesar dx (horizontal/kolom) dan dy (vertikal/baris).

    Piksel yang keluar dari grid dibuang (tanpa wrap-around, tidak memakai np.roll).
    Piksel baru yang masuk diisi False (0).
    dx > 0: geser ke kanan
    dx < 0: geser ke kiri
    dy > 0: geser ke bawah
    dy < 0: geser ke atas
    """
    h, w = mask.shape
    hasil = np.zeros_like(mask, dtype=bool)

    r_src_start = max(0, -dy)
    r_src_end = min(h, h - dy)
    c_src_start = max(0, -dx)
    c_src_end = min(w, w - dx)

    r_dst_start = max(0, dy)
    r_dst_end = min(h, h + dy)
    c_dst_start = max(0, dx)
    c_dst_end = min(w, w + dx)

    if r_src_end > r_src_start and c_src_end > c_src_start:
        hasil[r_dst_start:r_dst_end, c_dst_start:c_dst_end] = mask[r_src_start:r_src_end, c_src_start:c_src_end]

    return hasil


def cari_geseran_terbaik(mask_a, mask_b, rentang=12):
    """Mencari geseran integer (dx, dy) di [-rentang, rentang] yang memaksimalkan IoU.

    Menggeser mask_b sebesar (dx, dy) terhadap mask_a (rujukan tetap).
    Piksel yang keluar grid dibuang tanpa wrap-around.
    Mengembalikan:
      - iou_dasar: IoU pada (0, 0)
      - iou_maks: IoU tertinggi yang dicapai
      - dx_terbaik: pergeseran horizontal yang diterapkan pada B
      - dy_terbaik: pergeseran vertikal yang diterapkan pada B
      - ofset_b_thd_a: estimasi simpangan awal B relatif terhadap A (-dx, -dy)
    """
    u0 = np.sum(mask_a | mask_b)
    iou_nol = (float(np.sum(mask_a & mask_b)) / u0) if u0 > 0 else 0.0

    best_iou = -1.0
    best_shift = (0, 0)

    for dy in range(-rentang, rentang + 1):
        for dx in range(-rentang, rentang + 1):
            b_geser = geser_mask(mask_b, dx, dy)
            gabungan = np.sum(mask_a | b_geser)
            if gabungan == 0:
                iou = 0.0
            else:
                iou = float(np.sum(mask_a & b_geser)) / float(gabungan)

            if iou > best_iou:
                best_iou = iou
                best_shift = (dx, dy)

    return {
        "label": "uji_sensitivitas_geseran",
        "rentang_pencarian_px": rentang,
        "iou_dasar": iou_nol,
        "iou_maks": best_iou,
        "dx_terbaik": int(best_shift[0]),
        "dy_terbaik": int(best_shift[1]),
        "ofset_b_thd_a": (-int(best_shift[0]), -int(best_shift[1])),
    }


def hitung_sensitivitas_toleransi(mask_a, mask_b, filter_size=5):
    """Ukur sensitivitas batas dengan mendilatasi masker (ImageFilter.MaxFilter).

    RUMUS PERSIS:
    Toleransi batas dihitung dengan memperluas batas masker menggunakan filter maksimum
    persegi filter_size x filter_size (radius toleransi r = filter_size // 2, default 2 px):
      dilasi_a = MaxFilter(mask_a, 5)
      dilasi_b = MaxFilter(mask_b, 5)

    Metrik satu arah:
      - a_dilasi vs b: dilasi_a & mask_b (menguji apakah piksel B berada dalam jarak <= 2 px dari A)
      - a vs b_dilasi: mask_a & dilasi_b (menguji apakah piksel A berada dalam jarak <= 2 px dari B)

    Metrik toleransi dua arah (symmetric boundary tolerance):
      irisan_toleransi = (dilasi_a & mask_b) | (mask_a & dilasi_b)
      gabungan_dasar   = mask_a | mask_b
      iou_toleransi_dua_arah = |irisan_toleransi| / |gabungan_dasar|

    Penyebut menggunakan gabungan asli (|A U B|) tanpa dilasi agar nilai terikat dalam [0, 1].
    Catatan: Ini adalah ukuran heuristik sensitivitas batas difus, bukan ukuran kesepakatan
    probabilistik standar.
    """
    im_a = Image.fromarray((mask_a * 255).astype(np.uint8))
    im_b = Image.fromarray((mask_b * 255).astype(np.uint8))

    dilasi_a = np.asarray(im_a.filter(ImageFilter.MaxFilter(filter_size))) > 0
    dilasi_b = np.asarray(im_b.filter(ImageFilter.MaxFilter(filter_size))) > 0

    metrik_a_dil = hitung_metrik_kesepakatan(dilasi_a, mask_b)
    metrik_b_dil = hitung_metrik_kesepakatan(mask_a, dilasi_b)

    # Toleransi batas dua arah
    irisan_toleransi = (dilasi_a & mask_b) | (mask_a & dilasi_b)
    gabungan_dasar = mask_a | mask_b
    n_irisan_tol = int(np.sum(irisan_toleransi))
    n_gabungan = int(np.sum(gabungan_dasar))
    iou_toleransi_gabungan = (n_irisan_tol / n_gabungan) if n_gabungan > 0 else None

    return {
        "toleransi_radius_px": filter_size // 2,
        "iou_setelah_a_didilasi": metrik_a_dil["iou"],
        "iou_setelah_b_didilasi": metrik_b_dil["iou"],
        "iou_toleransi_dua_arah": iou_toleransi_gabungan,
        "presisi_b_thd_a_dilasi": metrik_a_dil["presisi_b_thd_a"],
        "recall_b_thd_a_dilasi": metrik_b_dil["recall_b_thd_a"],
    }


def buat_peta_ketidaksepakatan(mask_a, mask_b, out_png_path):
    """Buat peta visualisasi perbandingan PNG (ukuran 640x460):

    - Latar belakang (keduanya bukan asap): Hitam/Slate (20, 24, 33)
    - Keduanya sepakat asap (A dan B): Hijau terang / Emerald (0, 230, 115)
    - Hanya A (A tanpa B): Amber / Oranye (255, 170, 0)
    - Hanya B (B tanpa A): Merah terang (255, 60, 60)
    """
    tinggi, lebar = mask_a.shape
    rgb = np.zeros((tinggi, lebar, 3), dtype=np.uint8)

    # Latar belakang
    rgb[:, :] = [20, 24, 33]

    hanya_a = mask_a & (~mask_b)
    hanya_b = (~mask_a) & mask_b
    keduanya = mask_a & mask_b

    rgb[hanya_a] = [255, 170, 0]   # Amber / Oranye
    rgb[hanya_b] = [255, 60, 60]    # Merah
    rgb[keduanya] = [0, 230, 115]   # Hijau / Emerald

    im = Image.fromarray(rgb, "RGB")
    os.makedirs(os.path.dirname(os.path.abspath(out_png_path)), exist_ok=True)
    im.save(out_png_path)
    return out_png_path


def analisis_kesepakatan(path_a, path_b, path_pgw, out_png_path=None, label=""):
    """Analisis kesepakatan komprehensif antara berkas GeoJSON A dan B."""
    pgw = baca_pgw(path_pgw)
    lebar, tinggi = 640, 460

    # 1. Biner Ada Asap (seluruh poligon digabung)
    mask_a_biner = muat_mask_geojson(path_a, pgw, lebar, tinggi)
    mask_b_biner = muat_mask_geojson(path_b, pgw, lebar, tinggi)
    metrik_biner = hitung_metrik_kesepakatan(mask_a_biner, mask_b_biner)
    sensitivitas = hitung_sensitivitas_toleransi(mask_a_biner, mask_b_biner, filter_size=5)
    analisis_geser = cari_geseran_terbaik(mask_a_biner, mask_b_biner, rentang=12)

    # 2. Skenario Ragu
    mask_a_ragu_filter = muat_mask_geojson(path_a, pgw, lebar, tinggi, abaikan_ragu=True)
    mask_b_ragu_filter = muat_mask_geojson(path_b, pgw, lebar, tinggi, abaikan_ragu=True)
    metrik_ragu_filter = hitung_metrik_kesepakatan(mask_a_ragu_filter, mask_b_ragu_filter)

    # 3. Analisis Per-ID
    mask_a_id1 = muat_mask_geojson(path_a, pgw, lebar, tinggi, filter_id=1)
    mask_b_id1 = muat_mask_geojson(path_b, pgw, lebar, tinggi, filter_id=1)
    metrik_id1 = hitung_metrik_kesepakatan(mask_a_id1, mask_b_id1)

    mask_a_id2 = muat_mask_geojson(path_a, pgw, lebar, tinggi, filter_id=2)
    mask_b_id2 = muat_mask_geojson(path_b, pgw, lebar, tinggi, filter_id=2)
    metrik_id2 = hitung_metrik_kesepakatan(mask_a_id2, mask_b_id2)

    # Matriks silang (confusion matrix) antar ID
    irisan_a1_b1 = int(np.sum(mask_a_id1 & mask_b_id1))
    irisan_a1_b2 = int(np.sum(mask_a_id1 & mask_b_id2))
    irisan_a2_b1 = int(np.sum(mask_a_id2 & mask_b_id1))
    irisan_a2_b2 = int(np.sum(mask_a_id2 & mask_b_id2))

    # Peta PNG
    peta_path = None
    if out_png_path:
        peta_path = buat_peta_ketidaksepakatan(mask_a_biner, mask_b_biner, out_png_path)

    return {
        "label": label,
        "path_a": path_a,
        "path_b": path_b,
        "path_pgw": path_pgw,
        "peta_png": peta_path,
        "biner": metrik_biner,
        "sensitivitas_toleransi": sensitivitas,
        "sensitivitas_geseran": analisis_geser,
        "skenario_ragu": {
            "metrik": metrik_ragu_filter,
            "alasan": "A memiliki ragu = 0 semua; B tanpa kolom ragu (null) atau terisi 0; tidak ada poligon bernilai ragu=1 pada kedua penganotasi, sehingga masker penapisan ragu identik 100% dengan masker biner.",
        },
        "per_id_asumsi": {
            "catatan": "[Asumsi] arti id B belum dikonfirmasi secara resmi",
            "id_1": metrik_id1,
            "id_2": metrik_id2,
            "matriks_silang": {
                "A1_B1": irisan_a1_b1,
                "A1_B2": irisan_a1_b2,
                "A2_B1": irisan_a2_b1,
                "A2_B2": irisan_a2_b2,
            },
        },
    }


def main():
    parser = argparse.ArgumentParser(description="Hitung kesepakatan anotasi A vs B")
    parser.add_argument("--a", required=True, help="Jalur berkas GeoJSON A")
    parser.add_argument("--b", required=True, help="Jalur berkas GeoJSON B")
    parser.add_argument("--pgw", required=True, help="Jalur berkas .pgw adegan")
    parser.add_argument("--out-png", default=None, help="Jalur keluaran peta ketidaksepakatan PNG")
    parser.add_argument("--label", default="", help="Label adegan")
    args = parser.parse_args()

    hasil = analisis_kesepakatan(args.a, args.b, args.pgw, args.out_png, args.label)
    print(json.dumps(hasil, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
