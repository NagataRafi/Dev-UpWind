# -*- coding: utf-8 -*-
"""Pembuat paket anotasi MANUSIA DARI NOL untuk 50 adegan uji_v1.json (blind penuh).

Aturan ketat:
- TANPA usulan agen apa pun (D:\\upwind_data\\anotasi_agen\\uji_TERSEGEL tidak disentuh).
- TANPA kata "asap" pada nama lapisan QGIS atau nama berkas yang dilihat penanda.
- TANPA kolom metadata strata (firms_24h, firms_bin, musim/season, b13_f_cold, harapan_awal)
  pada atribut GeoJSON, CSV, README, maupun nama berkas penanda.
- TANPA titik FIRMS pada layar kerja penanda (mencegah bias konfirmasi).
- penanda_A (Nagata) = seluruh 50 adegan; penanda_R1..R5 = masing-masing 10 adegan berbeda
  melalui penugasan acak berstrata dengan seed tetap (seluruh 50 tercakup tepat sekali).
- Tabel penugasan disimpan TERPISAH di luar paket penanda.
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import shutil
import sys
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "pipeline"))
sys.path.insert(0, str(REPO_ROOT / "scripts" / "segmentasi_s1"))

from buat_quicklook import buat_rgb_tetap  # noqa: E402
from buat_quicklook_v2 import (  # noqa: E402
    H9_HANDOVER_DATE,
    filter_median_nan,
    hitung_anomali_latar,
    hitung_masker_awan_gabungan,
    hitung_persentil_latar,
    hitung_split_window,
    hitung_std_lokal,
)
from pembuat_dataset import KOTAK_GRID  # noqa: E402
from pipeline.config import get_data_dir  # noqa: E402
from siapkan_pilot_anotasi_v2b import (  # noqa: E402
    NODATA_F32,
    _crs_xml,
    _potong_garis_pantai_geojson,
    _template_anotasi_geojson,
    tulis_geotiff_epsg4326,
    tulis_proyek_qgs,
)

SEED_PENUGASAN_DEFAULT = 20270101
REKAN_IDS = ("R1", "R2", "R3", "R4", "R5")
DEFAULT_OUT_ROOT = get_data_dir() / "anotasi_uji_blind_50"
DEFAULT_TABEL_DIR = get_data_dir() / "laporan_lokal" / "anotasi_uji_blind_50"
DEFAULT_QLV2_ROOT = get_data_dir() / "quicklook_v2"
DEFAULT_GEL1_ROOT = get_data_dir() / "anotasi_uji_gel1"


def buat_penugasan_berstrata_rekan(
    adegan_uji: Sequence[Dict[str, Any]],
    rekan_ids: Sequence[str] = REKAN_IDS,
    seed: int = SEED_PENUGASAN_DEFAULT,
) -> Dict[str, List[str]]:
    """Bagi 50 adegan uji tepat sekali ke 5 rekan (10/rekan), berstrata (kandidat positif vs negatif)."""
    n_rekan = len(rekan_ids)
    if len(adegan_uji) % n_rekan != 0:
        raise ValueError(f"Jumlah adegan ({len(adegan_uji)}) harus habis dibagi {n_rekan}")
    target_per = len(adegan_uji) // n_rekan
    rng = random.Random(seed)

    # Kelompokkan berdasarkan (harapan_awal, region) agar tiap rekan mendapat campuran seimbang
    strata: Dict[Tuple[str, str], List[str]] = {}
    for sc in adegan_uji:
        key = (str(sc.get("harapan_awal", "lain")), str(sc.get("region", "lain")))
        strata.setdefault(key, []).append(sc["scene_id"])

    pool: List[str] = []
    for k in sorted(strata.keys()):
        lst = list(strata[k])
        rng.shuffle(lst)
        pool.extend(lst)

    hasil: Dict[str, List[str]] = {r: [] for r in rekan_ids}
    # Round-robin menyebar merata lintas strata
    for idx, sid in enumerate(pool):
        r = rekan_ids[idx % n_rekan]
        hasil[r].append(sid)

    # Urutkan secara acak per rekan agar urutan tampilan tidak membocorkan strata!
    for r in rekan_ids:
        rng.shuffle(hasil[r])
        assert len(hasil[r]) == target_per

    flat = [s for lst in hasil.values() for s in lst]
    assert len(flat) == len(adegan_uji) and len(set(flat)) == len(adegan_uji)
    return hasil


def _salin_atau_bangun_lapisan_uji(
    sc: Dict[str, Any],
    sdir: Path,
    qlv2_root: Path,
    gel1_root: Path,
) -> Optional[List[Dict[str, Any]]]:
    """Bangun lapisan netral EPSG:4326 tanpa kata 'asap' & tanpa FIRMS/metadata strata.

    Mengembalikan None bila sumber citra lokal (cache_t0 maupun gel1) belum tersedia.
    """
    sid = sc["scene_id"]
    reg = sc["region"]
    d_str = sc["date"]
    kt = sc["key_time_utc"]
    bbox = KOTAK_GRID[reg]["bbox"]
    t0_cache = qlv2_root / "cache_t0" / f"{sid}_t0.npz"
    gel1_dir = gel1_root / reg / sid
    is_v2b_kandidat = (sc.get("season") == "kering" and sc.get("firms_bin") == "tinggi")
    layers: List[Dict[str, Any]] = []

    if t0_cache.is_file():
        sdir.mkdir(parents=True, exist_ok=True)
        npz = np.load(t0_cache, allow_pickle=False)
        bands = {k: npz[k].astype(np.float32) for k in npz.files}
        rgb_kuat = (np.clip(buat_rgb_tetap(bands["B01"], bands["B02"], bands["B03"], max_ref=0.35, gamma=0.80), 0, 1) * 255).astype(np.uint8)
        tulis_geotiff_epsg4326(sdir / "rgb_kuat.tif", rgb_kuat, bbox)
        layers.append({"name": "RGB tampak (peregangan kuat)", "src": f"{sid}/rgb_kuat.tif", "kind": "rgb", "checked": True})

        tulis_geotiff_epsg4326(sdir / "b13_tb.tif", bands["B13"], bbox, nodata=NODATA_F32)
        layers.append({"name": "B13 TB (K, dingin terang)", "src": f"{sid}/b13_tb.tif", "kind": "gray_inv", "vmin": 200.0, "vmax": 310.0, "checked": False})

        btd = bands["B07"] - bands["B13"]
        tulis_geotiff_epsg4326(sdir / "b07_minus_b13.tif", btd, bbox, nodata=NODATA_F32)
        layers.append({"name": "B07 − B13 (K)", "src": f"{sid}/b07_minus_b13.tif", "kind": "gray", "vmin": 0.0, "vmax": 35.0, "checked": False})

        mask_info = hitung_masker_awan_gabungan(bands["B13"], bands["B07"], ambang_dingin_k=265.0, ambang_btd_k=20.0)
        h, w = bands["B13"].shape
        ov = np.zeros((h, w, 4), dtype=np.uint8)
        ov[mask_info["dingin"] & (~mask_info["btd_tinggi"])] = (51, 217, 255, 130)
        ov[mask_info["btd_tinggi"] & (~mask_info["dingin"])] = (255, 166, 26, 130)
        ov[mask_info["dingin"] & mask_info["btd_tinggi"]] = (242, 64, 217, 130)
        tulis_geotiff_epsg4326(sdir / "masker_awan.tif", ov, bbox)
        layers.append({"name": "Awan (<265K) / BTD (>20K)", "src": f"{sid}/masker_awan.tif", "kind": "rgba", "checked": False})

        if is_v2b_kandidat and ("B15" in bands or "B14" in bands):
            sw, sw_lbl = hitung_split_window(bands["B13"], tb15=bands.get("B15"), tb14=bands.get("B14"))
            tulis_geotiff_epsg4326(sdir / "split_window_0_10k.tif", sw, bbox, nodata=NODATA_F32)
            layers.append({"name": f"{sw_lbl} (0–10 K)", "src": f"{sid}/split_window_0_10k.tif", "kind": "rdbu", "vmin": 0.0, "vmax": 10.0, "checked": False})

            d0 = date.fromisoformat(d_str)
            bg_dir = qlv2_root / "cache_latar" / "B01" / reg
            bg_arrs = []
            for off in range(-14, 15):
                if off == 0:
                    continue
                dd = d0 + timedelta(days=off)
                dd_sat = "noaa-himawari9" if dd >= H9_HANDOVER_DATE else "noaa-himawari8"
                fp = bg_dir / f"{dd_sat}_{dd.isoformat()}_{kt}_B01.npy"
                if fp.is_file():
                    bg_arrs.append(np.load(fp, allow_pickle=False))
            if len(bg_arrs) >= 3:
                p20 = hitung_persentil_latar(np.stack(bg_arrs, axis=0), persentil=20.0, min_valid=3)
                anom_m = filter_median_nan(hitung_anomali_latar(bands["B01"], p20), jendela=3)
                std_b01 = hitung_std_lokal(bands["B01"], jendela=5)
                anom_h = np.where(np.isfinite(std_b01) & (std_b01 <= 0.020) & (~mask_info["gabungan"]), anom_m, np.nan).astype(np.float32)
                tulis_geotiff_epsg4326(sdir / "delta_b01_med3.tif", anom_m, bbox, nodata=NODATA_F32)
                layers.append({"name": "ΔB01 − p20 (median 3×3)", "src": f"{sid}/delta_b01_med3.tif", "kind": "rdbu", "vmin": -0.15, "vmax": 0.15, "checked": False})
                tulis_geotiff_epsg4326(sdir / "delta_b01_halus.tif", anom_h, bbox, nodata=NODATA_F32)
                layers.append({"name": "ΔB01 halus non-awan (bukan label)", "src": f"{sid}/delta_b01_halus.tif", "kind": "rdbu", "vmin": -0.15, "vmax": 0.15, "checked": False})
    elif gel1_dir.is_dir() and (gel1_dir / "rgb.png").is_file():
        sdir.mkdir(parents=True, exist_ok=True)
        for base_nm, disp, kind, extra in [
            ("rgb", "RGB tampak", "rgb", {}),
            ("tb13", "B13 TB (dingin terang)", "gray", {"vmin": 0.0, "vmax": 255.0}),
            ("b07_minus_b13", "B07 − B13 (K)", "rgb", {}),
            ("awan_dingin", "Awan dingin (TB13 < 265 K)", "gray", {"vmin": 0.0, "vmax": 255.0}),
        ]:
            for ext in (".png", ".pgw", ".prj"):
                src = gel1_dir / f"{base_nm}{ext}"
                if src.is_file():
                    shutil.copy2(src, sdir / f"{base_nm}{ext}")
            if (sdir / f"{base_nm}.png").is_file():
                layers.append({"name": disp, "src": f"{sid}/{base_nm}.png", "kind": kind, "checked": base_nm == "rgb", **extra})
    else:
        return None

    (sdir / "garis_pantai.geojson").write_text(json.dumps(_potong_garis_pantai_geojson(bbox), ensure_ascii=False), encoding="utf-8")
    layers.append({"name": "Garis pantai", "src": f"{sid}/garis_pantai.geojson", "kind": "coast", "checked": True})

    anot_p = sdir / f"anotasi_{sid}.geojson"
    if not anot_p.exists():
        anot_p.write_text(json.dumps(_template_anotasi_geojson(sid), indent=2, ensure_ascii=False), encoding="utf-8")
    # Nama lapisan netral: TANPA kata 'asap' dan TANPA kolom strata!
    layers.append({"name": f"POLIGON_{sid} (jelas|tidak_yakin)", "src": f"{sid}/anotasi_{sid}.geojson", "kind": "poly_out", "checked": True})
    return layers


def bangun_paket_uji_blind_50(
    out_root: Path = DEFAULT_OUT_ROOT,
    tabel_dir: Path = DEFAULT_TABEL_DIR,
    qlv2_root: Path = DEFAULT_QLV2_ROOT,
    gel1_root: Path = DEFAULT_GEL1_ROOT,
    uji_json_path: Path = REPO_ROOT / "config" / "split_s1" / "uji_v1.json",
    seed: int = SEED_PENUGASAN_DEFAULT,
    penanda_filter: Optional[Sequence[str]] = None,
) -> Dict[str, Any]:
    """Bangun paket blind manusia-dari-nol untuk penanda_A (50) dan penanda_R1..R5 (10 masing-masing)."""
    adegan_uji = json.loads(uji_json_path.read_text(encoding="utf-8"))["adegan"]
    by_id = {s["scene_id"]: s for s in adegan_uji}
    penugasan_rekan = buat_penugasan_berstrata_rekan(adegan_uji, REKAN_IDS, seed=seed)

    # Simpan tabel penugasan di LUAR folder paket penanda!
    tabel_dir.mkdir(parents=True, exist_ok=True)
    rng_a = random.Random(seed + 99)
    urutan_a = [s["scene_id"] for s in adegan_uji]
    rng_a.shuffle(urutan_a)

    tabel_rahasia = {
        "seed": seed,
        "dibuat_pada": datetime.now().astimezone().isoformat(),
        "catatan": "Simpan di luar paket penanda. Jangan kirimkan berkas ini ke penanda.",
        "penanda_A": urutan_a,
        "rekan": penugasan_rekan,
        "ringkasan_strata_rekan": {
            r: {
                "n": len(sids),
                "positif_diharapkan": sum(1 for s in sids if by_id[s].get("harapan_awal") == "positif_diharapkan"),
                "negatif_berawan_diharapkan": sum(1 for s in sids if by_id[s].get("harapan_awal") == "negatif_berawan_diharapkan"),
                "riau": sum(1 for s in sids if by_id[s].get("region") == "riau"),
                "kalteng": sum(1 for s in sids if by_id[s].get("region") == "kalteng"),
            }
            for r, sids in penugasan_rekan.items()
        },
    }
    (tabel_dir / "tabel_penugasan_rahasia.json").write_text(json.dumps(tabel_rahasia, indent=2, ensure_ascii=False), encoding="utf-8")
    with (tabel_dir / "tabel_penugasan_rahasia.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["rekan", "scene_id", "region", "harapan_awal"])
        for r, sids in penugasan_rekan.items():
            for sid in sids:
                w.writerow([r, sid, by_id[sid]["region"], by_id[sid].get("harapan_awal", "")])

    # Bangun folder terisolasi untuk A dan R1..R5 (tanpa strata, tanpa kata 'asap', tanpa usulan agen)
    semua_penanda = {"A": urutan_a, **{r: sids for r, sids in penugasan_rekan.items()}}
    if penanda_filter:
        semua_penanda = {k: v for k, v in semua_penanda.items() if k in set(penanda_filter)}

    status_paket: Dict[str, Any] = {}
    for pn, sids in semua_penanda.items():
        pdir = out_root / f"penanda_{pn}"
        pdir.mkdir(parents=True, exist_ok=True)
        entries = []
        belum_siap = []
        urutan = 0
        for sid in sids:
            sc = by_id[sid]
            lays = _salin_atau_bangun_lapisan_uji(sc, pdir / sid, qlv2_root=qlv2_root, gel1_root=gel1_root)
            if lays is None:
                belum_siap.append(sid)
                continue
            urutan += 1
            entries.append({"urutan": urutan, "scene_id": sid, "kondisi": "blind", "layers": lays})

        if entries:
            tulis_proyek_qgs(pn, pdir / f"proyek_penanda_{pn}.qgs", entries)
        csv_p = pdir / f"catatan_waktu_keyakinan_{pn}.csv"
        if not csv_p.exists():
            with csv_p.open("w", encoding="utf-8", newline="") as f:
                w = csv.writer(f)
                w.writerow(["penanda", "scene_id", "jam_mulai_wib", "jam_selesai_wib", "keyakinan_1_5", "ada_plume", "catatan"])
                for sid in sids:
                    w.writerow([pn, sid, "", "", "", "", ""])

        readme = (
            f"# Paket Anotasi Mandiri — Penanda {pn}\n\n"
            "**Kerjakan sendiri dari nol.** Jangan berdiskusi atau membuka folder penanda lain sebelum dikumpulkan.\n\n"
            f"1. Buka `proyek_penanda_{pn}.qgs` di QGIS.\n"
            "2. Kerjakan setiap grup adegan berurutan. Aktifkan lapisan **`POLIGON_<scene_id>`** → *Toggle Editing* → *Add Polygon Feature*.\n"
            "3. Isi atribut **`kelas`** persis:\n"
            "   - **`jelas`**: batas tegas.\n"
            "   - **`tidak_yakin`**: samar, tepi kabur, atau ragu terhadap awan/permukaan/pantulan laut.\n"
            "   - Area di luar poligon dianggap **tidak ada**. Biarkan GeoJSON kosong bila tidak terlihat apa pun lalu tetap simpan.\n"
            f"4. Isi **`catatan_waktu_keyakinan_{pn}.csv`** (`jam_mulai_wib`, `jam_selesai_wib`, `keyakinan_1_5`, `ada_plume`: ya/tidak/ragu).\n"
            "5. Kembalikan seluruh `anotasi_<scene_id>.geojson` dan CSV ini.\n"
        )
        (pdir / "README_PENANDA.md").write_text(readme, encoding="utf-8")
        status_paket[pn] = {
            "target": len(sids),
            "siap": len(entries),
            "belum_siap": len(belum_siap),
            "contoh_belum_siap": belum_siap[:5],
            "folder": str(pdir),
        }

    return {
        "out_root": str(out_root),
        "tabel_rahasia": str(tabel_dir / "tabel_penugasan_rahasia.json"),
        "ringkasan_strata_rekan": tabel_rahasia["ringkasan_strata_rekan"],
        "paket": status_paket,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Bangun paket anotasi manusia-dari-nol 50 adegan uji (A + R1..R5).")
    parser.add_argument("--out", default=str(DEFAULT_OUT_ROOT))
    parser.add_argument("--tabel-dir", default=str(DEFAULT_TABEL_DIR))
    parser.add_argument("--seed", type=int, default=SEED_PENUGASAN_DEFAULT)
    args = parser.parse_args()
    res = bangun_paket_uji_blind_50(out_root=Path(args.out), tabel_dir=Path(args.tabel_dir), seed=args.seed)
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
