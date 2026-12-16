# -*- coding: utf-8 -*-
"""Validasi paket anotasi gelombang 2 (read-only) dan perhitungan kesepakatan A vs B.

Menggunakan ulang fungsi validasi dan rasterisasi dari ``eval.validasi_anotasi``
serta metrik biner dari ``eval.kesepakatan`` tanpa mengubah aturan yang ada.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any

import numpy as np

from eval.kesepakatan import hitung_metrik_kesepakatan, muat_mask_geojson
from eval.konsensus import bangun_label_konsensus, muat_mask_pasti_dan_ragu
from eval.validasi_anotasi import (
    baca_pgw,
    batas_adengan,
    geometri_dalam_batas,
    geometri_valid,
    raster_geometri,
)

# Grid resmi per wilayah (mengacu pada KOTAK_GRID di pipeline/pembuat_dataset.py)
UKURAN_GRID_WILAYAH: dict[str, tuple[int, int]] = {
    "kalteng": (640, 460),  # (lebar, tinggi)
    "riau": (900, 500),
}

ADEGAN_GELOMBANG2: list[tuple[str, str]] = [
    ("kalteng", "kalteng_2019-09-24"),
    ("kalteng", "kalteng_2019-10-18"),
    ("kalteng", "kalteng_2023-10-02"),
    ("riau", "riau_2019-08-12"),
]

# Nilai kode pada masker konsensus (sesuai konvensi proyek: 0=bukan, 1=asap, 255=ragu)
KODE_BUKAN_ASAP = 0
KODE_ASAP = 1
KODE_RAGU = 255


def _crs_sesuai(crs_obj: Any) -> bool:
    """Periksa apakah objek CRS GeoJSON sesuai WGS 84 / CRS84."""
    if crs_obj is None:
        return True  # RFC 7946: default WGS 84 / CRS84
    if isinstance(crs_obj, dict):
        nama = str((crs_obj.get("properties") or {}).get("name", "")).upper()
        return any(k in nama for k in ("CRS84", "4326", "WGS84", "WGS 84"))
    return False


def validasi_berkas_geojson(
    geojson_path: str | Path,
    pgw: list[float],
    lebar: int,
    tinggi: int,
    batas: tuple[float, float, float, float] | None = None,
    min_piksel: int = 4,
) -> dict[str, Any]:
    """Validasi satu berkas GeoJSON terhadap geometri, batas grid, ukuran poligon, dan CRS.

    GeoJSON kosong (``features == []``) dianggap sebagai adegan negatif yang sah.
    """
    path = Path(geojson_path)
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)

    if batas is None:
        batas = batas_adengan(pgw, lebar, tinggi)

    features = data.get("features", [])
    crs_obj = data.get("crs")
    crs_ok = _crs_sesuai(crs_obj)

    geometri_tak_valid: list[dict[str, Any]] = []
    di_luar_batas: list[dict[str, Any]] = []
    poligon_kecil: list[dict[str, Any]] = []

    for idx, ft in enumerate(features):
        geom = ft.get("geometry")
        if not geom:
            geometri_tak_valid.append({"indeks": idx, "galat": ["geometri kosong/None"]})
            continue
        ok, errs = geometri_valid(geom)
        if not ok:
            geometri_tak_valid.append({"indeks": idx, "galat": errs})
        keluar = geometri_dalam_batas(geom, batas)
        if keluar:
            di_luar_batas.append({"indeks": idx, "jumlah_titik": len(keluar), "contoh": keluar[:3]})
        mask_ft = raster_geometri(geom, pgw, lebar, tinggi)
        px = int(np.sum(mask_ft))
        if px < min_piksel:
            poligon_kecil.append({"indeks": idx, "piksel": px})

    return {
        "berkas": path.name,
        "ukuran_byte": path.stat().st_size,
        "jumlah_fitur": len(features),
        "is_negatif": len(features) == 0,
        "crs": crs_obj,
        "crs_sesuai": crs_ok,
        "geometri_tak_valid": geometri_tak_valid,
        "di_luar_batas": di_luar_batas,
        "poligon_kecil": poligon_kecil,
        "valid_keseluruhan": (
            crs_ok
            and len(geometri_tak_valid) == 0
            and len(di_luar_batas) == 0
            and len(poligon_kecil) == 0
        ),
    }


def bangun_mask_konsensus(mask_a: np.ndarray, mask_b: np.ndarray) -> np.ndarray:
    """Bangun topeng konsensus uint8: 1=asap (A&B), 0=bukan (~A&~B), 255=ragu (A^B)."""
    ma = np.asarray(mask_a, dtype=bool)
    mb = np.asarray(mask_b, dtype=bool)
    if ma.shape != mb.shape:
        raise ValueError(f"Bentuk topeng berbeda: {ma.shape} vs {mb.shape}")

    hasil = np.full(ma.shape, KODE_BUKAN_ASAP, dtype=np.uint8)
    hasil[ma & mb] = KODE_ASAP
    hasil[ma ^ mb] = KODE_RAGU
    return hasil


def hitung_cohens_kappa(mask_a: np.ndarray, mask_b: np.ndarray) -> float | None:
    """Hitung Cohen's kappa antara dua topeng biner; None jika pembagi 0."""
    ma = np.asarray(mask_a, dtype=bool)
    mb = np.asarray(mask_b, dtype=bool)
    n_tot = int(ma.size)
    if n_tot == 0:
        return None
    tp = int(np.sum(ma & mb))
    tn = int(np.sum(~ma & ~mb))
    la = int(np.sum(ma))
    lb = int(np.sum(mb))
    po = (tp + tn) / n_tot
    pe = ((la * lb) + ((n_tot - la) * (n_tot - lb))) / (n_tot * n_tot)
    denom = 1.0 - pe
    if denom <= 0.0:
        return None
    return (po - pe) / denom


def hitung_ringkasan_kesepakatan(mask_a: np.ndarray, mask_b: np.ndarray) -> dict[str, Any]:
    """Hitung metrik kesepakatan A vs B dan statistik topeng konsensus.

    Untuk adegan negatif (salah satu penganotasi memiliki 0 piksel asap),
    IoU/Dice/kappa tidak didefinisikan (``None``) dan ``piksel_positif_palsu``
    dilaporkan terhadap penganotasi lainnya.
    """
    ma = np.asarray(mask_a, dtype=bool)
    mb = np.asarray(mask_b, dtype=bool)
    konsensus = bangun_mask_konsensus(ma, mb)
    n_tot = int(ma.size)
    luas_a = int(np.sum(ma))
    luas_b = int(np.sum(mb))
    tidak_sepakat = int(np.sum(konsensus == KODE_RAGU))
    asap_konsensus = int(np.sum(konsensus == KODE_ASAP))
    bukan_konsensus = int(np.sum(konsensus == KODE_BUKAN_ASAP))

    is_negatif = (luas_a == 0) or (luas_b == 0)
    if is_negatif:
        iou = None
        dice = None
        kappa = None
        positif_palsu = tidak_sepakat
    else:
        met = hitung_metrik_kesepakatan(ma, mb)
        iou = met["iou"]
        dice = met["dice"]
        kappa = hitung_cohens_kappa(ma, mb)
        positif_palsu = None

    return {
        "total_piksel": n_tot,
        "luas_a_px": luas_a,
        "luas_b_px": luas_b,
        "persen_asap_a": (luas_a / n_tot * 100.0) if n_tot > 0 else 0.0,
        "persen_asap_b": (luas_b / n_tot * 100.0) if n_tot > 0 else 0.0,
        "tidak_sepakat_px": tidak_sepakat,
        "konsensus_asap_px": asap_konsensus,
        "konsensus_bukan_px": bukan_konsensus,
        "konsensus_ragu_px": tidak_sepakat,
        "is_adegan_negatif": is_negatif,
        "piksel_positif_palsu": positif_palsu,
        "iou": iou,
        "dice": dice,
        "cohens_kappa": kappa,
    }


def _cari_geojson_anotasi(akar_paket: Path, penganotasi: str, wilayah: str, adegan: str) -> tuple[Path | None, str]:
    """Cari berkas GeoJSON anotasi (bukan template_) di folder adegan atau induk wilayah."""
    dir_adegan = akar_paket / penganotasi / wilayah / adegan
    if dir_adegan.is_dir():
        kandidat = sorted(
            p for p in dir_adegan.iterdir()
            if p.is_file() and p.suffix.lower() == ".geojson" and not p.name.lower().startswith("template_")
        )
        if kandidat:
            return kandidat[0], "folder_adegan"
    dir_wilayah = akar_paket / penganotasi / wilayah
    bagian_tanggal = adegan.split("_", 1)[1] if "_" in adegan else adegan
    if dir_wilayah.is_dir():
        kandidat2 = sorted(
            p for p in dir_wilayah.iterdir()
            if p.is_file() and p.suffix.lower() == ".geojson" and bagian_tanggal in p.name
        )
        if kandidat2:
            return kandidat2[0], "folder_induk_wilayah"
    return None, "tidak_ditemukan"


def muat_daftar_pengecualian(path_json: str | Path) -> set[str]:
    """Baca daftar ID adegan yang dikecualikan dari berkas JSON standar."""
    with Path(path_json).open("r", encoding="utf-8") as f:
        data = json.load(f)
    hasil: set[str] = set()
    for entri in data.get("pengecualian", data.get("daftar_pengecualian", [])):
        if entri.get("status") == "dikecualikan" and entri.get("adegan"):
            hasil.add(str(entri["adegan"]))
    return hasil


def evaluasi_paket_gelombang2(
    akar_paket: str | Path,
    dir_keluaran: str | Path | None = None,
    kecualikan: set[str] | None = None,
    perlakukan_ragu_sebagai_asap: bool = False,
) -> dict[str, Any]:
    """Jalankan inventaris, validasi, rasterisasi, dan perhitungan kesepakatan (read-only).

    Secara bawaan mengikuti konvensi proyek (``eval.konsensus``): fitur ``ragu=1``
    dipisahkan dari asap pasti dan diberi kode ``255`` pada topeng konsensus.
    Set ``perlakukan_ragu_sebagai_asap=True`` hanya untuk mereproduksi angka lama.
    """
    akar = Path(akar_paket)
    out_dir = Path(dir_keluaran) if dir_keluaran else None
    if out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)
    set_kecuali = set(kecualikan) if kecualikan else set()

    ada_readme = any((akar / n).exists() for n in ("README.md", "README.txt", "manifest.json"))
    hasil_adegan: list[dict[str, Any]] = []

    for wilayah, adegan in ADEGAN_GELOMBANG2:
        if adegan in set_kecuali:
            hasil_adegan.append({
                "wilayah": wilayah,
                "adegan": adegan,
                "status": "dikecualikan",
                "kesepakatan": None,
            })
            continue
        lebar, tinggi = UKURAN_GRID_WILAYAH[wilayah]
        info_ann: dict[str, Any] = {}
        masker_ann: dict[str, np.ndarray] = {}
        masker_ragu: dict[str, np.ndarray] = {}
        jalur_geojson: dict[str, Path] = {}
        pgw_aktif: list[float] | None = None

        for ann in ("penganotasi_A", "penganotasi_B"):
            pgw_path = akar / ann / wilayah / adegan / "rgb.pgw"
            geojson_path, lokasi = _cari_geojson_anotasi(akar, ann, wilayah, adegan)
            if geojson_path is None or not pgw_path.is_file():
                info_ann[ann] = {"status": "tidak_ditemukan", "lokasi": lokasi}
                continue

            pgw = baca_pgw(str(pgw_path))
            pgw_aktif = pgw
            jalur_geojson[ann] = geojson_path
            val = validasi_berkas_geojson(geojson_path, pgw, lebar, tinggi)
            val["lokasi_berkas"] = lokasi
            val["pgw"] = pgw
            if perlakukan_ragu_sebagai_asap:
                mask = muat_mask_geojson(str(geojson_path), pgw, lebar=lebar, tinggi=tinggi, abaikan_ragu=False)
                ragu_m = np.zeros((tinggi, lebar), dtype=bool)
            else:
                mask, ragu_m = muat_mask_pasti_dan_ragu(str(geojson_path), pgw, lebar=lebar, tinggi=tinggi)
            masker_ann[ann] = mask
            masker_ragu[ann] = ragu_m
            val["piksel_asap"] = int(np.sum(mask))
            val["piksel_ragu"] = int(np.sum(ragu_m))
            val["persen_asap"] = float(np.sum(mask) / (lebar * tinggi) * 100.0)
            info_ann[ann] = val

        kesepakatan = None
        if "penganotasi_A" in masker_ann and "penganotasi_B" in masker_ann:
            ma = masker_ann["penganotasi_A"]
            mb = masker_ann["penganotasi_B"]
            kesepakatan = hitung_ringkasan_kesepakatan(ma, mb)
            if perlakukan_ragu_sebagai_asap:
                kons_arr = bangun_mask_konsensus(ma, mb)
            else:
                kons_arr, _ = bangun_label_konsensus(
                    str(jalur_geojson["penganotasi_A"]),
                    str(jalur_geojson["penganotasi_B"]),
                    pgw_aktif,
                    lebar=lebar,
                    tinggi=tinggi,
                )
                kesepakatan["konsensus_asap_px"] = int(np.sum(kons_arr == KODE_ASAP))
                kesepakatan["konsensus_bukan_px"] = int(np.sum(kons_arr == KODE_BUKAN_ASAP))
                kesepakatan["konsensus_ragu_px"] = int(np.sum(kons_arr == KODE_RAGU))
                kesepakatan["ragu_fitur_px"] = int(np.sum(masker_ragu["penganotasi_A"] | masker_ragu["penganotasi_B"]))
            if out_dir is not None:
                np.savez_compressed(
                    out_dir / f"{adegan}_topeng.npz",
                    mask_a=ma.astype(np.uint8),
                    mask_b=mb.astype(np.uint8),
                    konsensus=kons_arr,
                )

        hasil_adegan.append({
            "wilayah": wilayah,
            "adegan": adegan,
            "lebar": lebar,
            "tinggi": tinggi,
            "penganotasi": info_ann,
            "kesepakatan": kesepakatan,
        })

    # Rata-rata hanya pada adegan non-negatif yang memiliki IoU terdefinisi
    positif = [h["kesepakatan"] for h in hasil_adegan if h["kesepakatan"] and not h["kesepakatan"]["is_adegan_negatif"]]
    rata_rata = None
    if positif:
        rata_rata = {
            "jumlah_adegan_positif": len(positif),
            "iou_mean": float(np.mean([p["iou"] for p in positif])),
            "dice_mean": float(np.mean([p["dice"] for p in positif])),
            "cohens_kappa_mean": float(np.mean([p["cohens_kappa"] for p in positif])),
        }

    ringkasan = {
        "ada_readme_atau_manifest": ada_readme,
        "adegan": hasil_adegan,
        "rata_rata_positif": rata_rata,
    }
    if out_dir is not None:
        with (out_dir / "ringkasan_kesepakatan_g2.json").open("w", encoding="utf-8") as f:
            json.dump(ringkasan, f, indent=2, ensure_ascii=False)
    return ringkasan


def main() -> None:
    parser = argparse.ArgumentParser(description="Validasi & kesepakatan anotasi gelombang 2 (read-only).")
    parser.add_argument("--paket", required=True, help="Folder paket anotasi gelombang 2 (read-only).")
    parser.add_argument("--out", default=None, help="Folder keluaran hasil mentah di luar git.")
    args = parser.parse_args()
    res = evaluasi_paket_gelombang2(args.paket, args.out)
    print(json.dumps(res, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
