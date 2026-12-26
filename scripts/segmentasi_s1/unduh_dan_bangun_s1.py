# -*- coding: utf-8 -*-
"""Pengunduh streaming & pembangun dataset offline S1 (skema v2_28: B01-B07, B13-B15).

- Memakai pipeline/pembuat_dataset.py (skema_kanal="v2_28", region_filter=[region])
  dan pipeline/navigasi_ahi.py untuk seluruh adegan baru.
- Tidak mengubah jalankan_terkini.py maupun pipeline produksi.
- Mendukung --estimasi (ukuran unduhan per adegan & total 125 adegan, kebutuhan disk D:/C:,
  estimasi waktu unduh pada throughput terukur) tanpa mengunduh apa pun.
- Mode unduh menghapus berkas mentah HSD (.DAT.bz2) segera setelah patch .npz jadi
  bila --hapus-mentah diaktifkan (penting karena ruang kosong D: terbatas).
- Juga menyiapkan struktur manifest siap-unggah Kaggle (manifest.json, fisik/, label/).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import shutil
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "pipeline"))
sys.path.insert(0, str(REPO_ROOT / "scripts" / "segmentasi_s1"))
from pipeline.config import get_data_dir  # noqa: E402
from pembuat_dataset import KANAL_DESKRIPSI_V2, KOTAK_GRID, muat_satu_berkas_band, proses_satu_adegan, saring_sentinel  # noqa: E402
from olah_himawari_fm1 import potong_lalo, tb_ir  # noqa: E402
from navigasi_ahi import penjaga_grid_rektifikasi, resampel_ke_grid  # noqa: E402
from siapkan_anotasi import PRJ_CONTENT  # noqa: E402
from gelombang2 import _buat_layer_pantai_wilayah  # noqa: E402
from buat_quicklook import simpan_quicklook_dan_paket  # noqa: E402

# Ukuran empiris terukur langsung dari AWS S3 ListObjectsV2 pada 2026-12-26 [Terukur]
# Multi-segmen (2020-2026, S0510+S0610):
MEASURED_MB_MULTI_SEG_T0 = (
    22.0   # B01 R10
    + 22.1 # B02 R10
    + 84.6 # B03 R05
    + 23.8 # B04 R10
    + 5.5  # B05 R20
    + 5.4  # B06 R20
    + 5.7  # B07 R20
    + 6.1  # B13 R20
    + 6.0  # B14 R20
    + 5.9  # B15 R20
)
MEASURED_MB_MULTI_SEG_CTX = (
    84.6   # B03 R05
    + 23.8 # B04 R10
    + 5.5  # B05 R20
    + 5.7  # B07 R20
    + 6.1  # B13 R20
    + 5.9  # B15 R20
) * 3.0

# Single-segmen (2019 H8, S0101):
MEASURED_MB_SINGLE_SEG_T0 = (
    84.0   # B01 R10
    + 87.0 # B02 R10
    + 86.2 # B03 R10 (bukan R05 339 MB!)
    + 23.1 # B04 R20
    + 22.3 # B05 R20
    + 21.6 # B06 R20
    + 22.9 # B07 R20
    + 23.9 # B13 R20
    + 23.9 # B14 R20
    + 23.3 # B15 R20
)
MEASURED_MB_SINGLE_SEG_CTX = (
    21.9   # B03 R20
    + 23.1 # B04 R20
    + 22.3 # B05 R20
    + 22.9 # B07 R20
    + 23.9 # B13 R20
    + 23.3 # B15 R20
) * 3.0

# Ukuran patch terkompresi v1_15 terukur pada dataset_p3c_fisik_v1: 3.30 MB/patch -> v2_28 ~ 6.16 MB/patch
MEASURED_NPZ_MB_PER_PATCH_V2 = 3.30 * (28.0 / 15.0)

# Ukuran empiris mode --anotasi-minimal (hanya t0: B01, B02, B03, B07, B13) [Terukur AWS S3 2026-12-26]
MEASURED_MB_MINIMAL_MULTI_BOTH = 22.0 + 22.1 + 84.6 + 5.7 + 6.1   # Riau S0510+S0610 = 140.5 MB
MEASURED_MB_MINIMAL_MULTI_S06 = 10.9 + 10.9 + 41.9 + 2.9 + 3.0    # Kalteng S0610 saja = 69.6 MB
MEASURED_MB_MINIMAL_SINGLE = 84.0 + 87.0 + 86.2 + 22.9 + 23.9     # 2019 H8 S0101 (B03 R10) = 304.0 MB
EST_MB_PAKET_ANOTASI_PER_ADEGAN = 1.6  # PNG 4-lapis + quicklook 2x2 + .pgw/.prj/geojson


def hitung_estimasi_anotasi_minimal(
    uji_json: Path,
    limit: int = 0,
    throughput_mbs: float = 1.02,
) -> Dict[str, Any]:
    """Estimasi unduhan, puncak disk, dan waktu untuk mode --anotasi-minimal."""
    data = json.loads(uji_json.read_text(encoding="utf-8"))
    scenes = data["adegan"][:limit] if limit > 0 else data["adegan"]
    n_s06 = sum(1 for s in scenes if s.get("multi_seg", True) and s["region"] == "kalteng")
    n_both = sum(1 for s in scenes if s.get("multi_seg", True) and s["region"] == "riau")
    n_single = sum(1 for s in scenes if not s.get("multi_seg", True))
    total_raw_mb = (
        n_s06 * MEASURED_MB_MINIMAL_MULTI_S06
        + n_both * MEASURED_MB_MINIMAL_MULTI_BOTH
        + n_single * MEASURED_MB_MINIMAL_SINGLE
    )
    paket_mb = len(scenes) * EST_MB_PAKET_ANOTASI_PER_ADEGAN
    # Streaming: 1 adegan raw buffer maks (304 MB) + paket kumulatif
    peak_d_gb = (paket_mb + (MEASURED_MB_MINIMAL_SINGLE if n_single > 0 else MEASURED_MB_MINIMAL_MULTI_BOTH)) / 1000.0
    eta_menit = total_raw_mb / max(throughput_mbs, 0.1) / 60.0
    return {
        "mode": "anotasi_minimal",
        "kanal": ["t0_B01", "t0_B02", "t0_B03", "t0_B07", "t0_B13"],
        "n_adegan": len(scenes),
        "n_kalteng_multi_s06": n_s06,
        "n_riau_multi_s05_s06": n_both,
        "n_single_seg_2019": n_single,
        "n_anotasi_ganda": sum(1 for s in scenes if s.get("anotasi_ganda")),
        "raw_per_adegan_mb": {
            "kalteng_multi_s06": round(MEASURED_MB_MINIMAL_MULTI_S06, 1),
            "riau_multi_s05_s06": round(MEASURED_MB_MINIMAL_MULTI_BOTH, 1),
            "single_seg_2019": round(MEASURED_MB_MINIMAL_SINGLE, 1),
        },
        "total_raw_unduhan_gb": round(total_raw_mb / 1000.0, 2),
        "estimasi_paket_anotasi_mb": round(paket_mb, 1),
        "puncak_disk_d_streaming_gb": round(peak_d_gb, 2),
        "ruang_disk_d_kosong_gb": _ruang_disk_gb(get_data_dir()),
        "ruang_disk_c_kosong_gb": _ruang_disk_gb(Path("C:/")) if sys.platform == "win32" else None,
        "throughput_terukur_mbs": throughput_mbs,
        "estimasi_waktu_menit": round(eta_menit, 1),
    }


def _ruang_disk_gb(path: Path) -> Optional[float]:
    """Mengembalikan ruang kosong (GiB) pada mount induk terdekat lintas OS."""
    cur = path.resolve() if path.exists() else path
    while not cur.exists():
        parent = cur.parent
        if parent == cur:
            return None
        cur = parent
    try:
        return round(shutil.disk_usage(cur).free / (1024**3), 2)
    except OSError:
        return None


def _pilih_objek_band_seg(
    keys: List[str],
    band: int,
    is_multi_seg: bool,
    seg_list: Tuple[str, ...] = ("S0510", "S0610"),
    prefer_r10_for_b03: bool = False,
) -> List[str]:
    cands = [k for k in keys if re.search(rf"_B{band:02d}_FLDK_R\d\d_S\d+\.DAT\.bz2$", k)]
    if not cands:
        return []
    res_order = ("R10", "R20", "R05") if (band == 3 and prefer_r10_for_b03) else ("R05", "R10", "R20")
    chosen_res = next((rr for rr in res_order if any(f"_{rr}_" in k for k in cands)), None)
    if chosen_res is None:
        return []
    by_res = [k for k in cands if f"_{chosen_res}_" in k]
    if is_multi_seg:
        return sorted(k for k in by_res if any(f"_{s}." in k for s in seg_list))
    return sorted(k for k in by_res if "_S0101." in k) or sorted(by_res)


def _unduh_satu_berkas(args: Tuple[str, Path]) -> Tuple[str, int, float]:
    url, dest = args
    if dest.is_file() and dest.stat().st_size > 1000:
        return str(dest), 0, 0.0
    t0 = time.time()
    part = dest.with_suffix(dest.suffix + ".part")
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url, timeout=180) as r, part.open("wb") as f:
                shutil.copyfileobj(r, f, length=1 << 20)
            part.replace(dest)
            return str(dest), int(dest.stat().st_size), time.time() - t0
        except Exception:
            if part.exists():
                part.unlink(missing_ok=True)
            if attempt == 2:
                raise
            time.sleep(2.0 * (attempt + 1))
    raise RuntimeError(f"Gagal mengunduh {url}")


def unduh_satu_adegan_minimal(
    sc_entry: Dict[str, Any],
    raw_tmp_root: Path,
    max_workers: int = 4,
) -> Tuple[Path, int, float]:
    """Mengunduh hanya B01, B02, B03, B07, B13 pada t0 (tanpa konteks/B04/B05/B06/B14/B15)."""
    sat = sc_entry["sat"]
    sid = sc_entry["scene_id"]
    d_str = sc_entry["date"]
    kt = sc_entry["key_time_utc"]
    reg = sc_entry["region"]
    is_multi = bool(sc_entry.get("multi_seg", True))
    seg_list = ("S0610",) if (is_multi and reg == "kalteng") else ("S0510", "S0610")

    target_dir = raw_tmp_root / sat / sid
    target_dir.mkdir(parents=True, exist_ok=True)
    keys = _daftar_objek_s3(sat, d_str, kt)
    jobs: List[Tuple[str, Path]] = []
    for b in (1, 2, 3, 7, 13):
        pilih = _pilih_objek_band_seg(keys, b, is_multi_seg=is_multi, seg_list=seg_list, prefer_r10_for_b03=not is_multi)
        if not pilih:
            raise FileNotFoundError(f"Band B{b:02d} {d_str} {kt} tidak ditemukan di {sat} (seg={seg_list})")
        for k in pilih:
            jobs.append((f"https://{sat}.s3.amazonaws.com/{k}", target_dir / k.split("/")[-1]))

    t0 = time.time()
    total_bytes = 0
    with ThreadPoolExecutor(max_workers=max_workers) as ex:
        for _, nbytes, _ in ex.map(_unduh_satu_berkas, jobs):
            total_bytes += nbytes
    return target_dir, total_bytes, time.time() - t0


def bangun_paket_anotasi_satu_adegan(
    sc_entry: Dict[str, Any],
    raw_tmp_root: Path,
    out_adegan_dir: Path,
    img_pantai_cache: Dict[str, Image.Image],
) -> Dict[str, Any]:
    """Merakit lapisan QGIS terektifikasi navigasi_ahi + quicklook buta 2x2 (tanpa label/model)."""
    sid = sc_entry["scene_id"]
    sat = sc_entry["sat"]
    kt = sc_entry["key_time_utc"]
    reg = sc_entry["region"]
    is_multi = bool(sc_entry.get("multi_seg", True))
    folder = str(raw_tmp_root / sat / sid)

    g_info = KOTAK_GRID[reg]
    ltu, lsl, lob, lot = g_info["bbox"]
    h, w = g_info["grid_shape"]
    pgw_content = f"0.01\n0.0\n0.0\n-0.01\n{lob + 0.005:.3f}\n{ltu - 0.005:.3f}\n"

    # Untuk Kalteng multi-seg (S0610 saja), batas utara dibatasi -0.08 deg agar tetap di dalam S0610
    margin_n = 0.12 if (is_multi and reg == "kalteng") else 0.50
    grid_bands: Dict[int, np.ndarray] = {}
    res_map: Dict[str, str] = {}
    for b in (1, 2, 3, 7, 13):
        _, _, info, plane, res = muat_satu_berkas_band((folder, kt, b))
        if info is None:
            raise FileNotFoundError(f"Band B{b:02d} {kt} hilang di {folder}")
        res_map[f"B{b:02d}"] = res
        box, sub = potong_lalo(info, plane, ltu + margin_n, lsl - 0.50, lob - 0.50, lot + 0.50)
        l0_m, _, c0_m, _ = box
        info_sub = dict(info)
        info_sub["line0"] = float(info.get("line0") or 0.0) + l0_m
        info_sub["coff"] = float(info["coff"]) - c0_m
        info_sub["lines"], info_sub["cols"] = sub.shape
        penjaga_grid_rektifikasi(info_sub, (h, w), (ltu, lsl, lob, lot), ambang_deg=1e-3, label=f"{sid} B{b:02d}")
        sub, _ = saring_sentinel(info_sub, sub)
        if b in (1, 2, 3):
            rad = sub.astype(np.float32) * float(info_sub["gain"]) + float(info_sub["off"])
            c_prime = float(info_sub.get("c_prime", 0.0) or 0.0)
            val = np.maximum(0.0, rad * c_prime).astype(np.float32)
        else:
            val = tb_ir(info_sub, sub).astype(np.float32)
        metode_r = "area" if res == "R05" else "bilinear"
        grid_bands[b] = resampel_ke_grid(info_sub, val, (ltu, lsl, lob, lot), (h, w), metode=metode_r)

    out_adegan_dir.mkdir(parents=True, exist_ok=True)
    max_ref = 0.75
    r = np.clip(np.nan_to_num(grid_bands[3], nan=0.0) / max_ref, 0.0, 1.0) ** (1.0 / 1.2) * 255.0
    g = np.clip(np.nan_to_num(grid_bands[2], nan=0.0) / max_ref, 0.0, 1.0) ** (1.0 / 1.2) * 255.0
    b_ch = np.clip(np.nan_to_num(grid_bands[1], nan=0.0) / max_ref, 0.0, 1.0) ** (1.0 / 1.2) * 255.0
    img_rgb = Image.fromarray(np.stack([r, g, b_ch], axis=-1).astype(np.uint8))

    tb13_u8 = np.clip((np.nan_to_num(grid_bands[13], nan=300.0) - 200.0) / 110.0, 0.0, 1.0) * 255.0
    diff_7_13 = grid_bands[7] - grid_bands[13]
    diff_u8 = np.clip(np.nan_to_num(diff_7_13, nan=0.0) / 35.0, 0.0, 1.0) * 255.0
    cold_mask = np.isfinite(grid_bands[13]) & (grid_bands[13] < 265.0)
    if reg not in img_pantai_cache:
        img_pantai_cache[reg] = _buat_layer_pantai_wilayah((ltu, lsl, lob, lot), (h, w))

    for nama, im in (
        ("rgb", img_rgb),
        ("tb13", Image.fromarray(tb13_u8.astype(np.uint8))),
        ("b07_minus_b13", Image.fromarray(diff_u8.astype(np.uint8))),
        ("awan_dingin", Image.fromarray(cold_mask.astype(np.uint8) * 255)),
        ("garis_pantai", img_pantai_cache[reg]),
    ):
        im.save(out_adegan_dir / f"{nama}.png")
        (out_adegan_dir / f"{nama}.pgw").write_text(pgw_content, encoding="utf-8")
        (out_adegan_dir / f"{nama}.prj").write_text(PRJ_CONTENT, encoding="utf-8")

    tpl = {
        "type": "FeatureCollection",
        "name": f"template_anotasi_{reg}_{sid}",
        "crs": {"type": "name", "properties": {"name": "urn:ogc:def:crs:OGC:1.3:CRS84"}},
        "features": [],
    }
    (out_adegan_dir / f"template_anotasi_{reg}.geojson").write_text(json.dumps(tpl, indent=2), encoding="utf-8")

    dt_utc = datetime.strptime(f"{sc_entry['date']} {kt}", "%Y-%m-%d %H%M").replace(tzinfo=timezone.utc)
    ql_bands = {
        "t0_B01_albedo": grid_bands[1],
        "t0_B02_albedo": grid_bands[2],
        "t0_B03_albedo": grid_bands[3],
        "t0_B07_TB_kelvin": grid_bands[7],
        "t0_B13_TB_kelvin": grid_bands[13],
    }
    simpan_quicklook_dan_paket(sid, reg, ql_bands, out_adegan_dir, dt_utc=dt_utc, export_qgis=False)
    return {
        "resolutions": res_map,
        "f_cold_pct": round(float(np.mean(cold_mask)) * 100.0, 2),
        "glint_deg": sc_entry.get("glint_deg"),
    }


def tulis_berkas_pendamping_paket(
    paket_dir: Path,
    entries: List[Dict[str, Any]],
    log_rows: List[Dict[str, Any]],
    paket_anotator2_dir: Optional[Path] = None,
    split_sha256: str = "",
) -> None:
    """Menulis manifest buta, lembar keputusan adegan CSV, dan README anotator (tanpa nama metode)."""
    paket_dir.mkdir(parents=True, exist_ok=True)
    # 1. Manifest buta (tanpa harapan_awal, tanpa FIRMS, tanpa nama metode)
    mf_items = [
        {
            "no_urut": i + 1,
            "scene_id": e["scene_id"],
            "region": e["region"],
            "date": e["date"],
            "key_time_utc": e["key_time_utc"],
            "sat": e["sat"],
            "glint_deg": e.get("glint_deg"),
            "glint_peringatan": bool(e.get("glint_risiko", False)),
            "anotasi_ganda": bool(e.get("anotasi_ganda", False)),
            "status_label": "belum_dianotasi",
            "folder_relatif": f"{e['region']}/{e['scene_id']}",
        }
        for i, e in enumerate(entries)
    ]
    (paket_dir / "manifest_paket.json").write_text(
        json.dumps(
            {
                "nama_paket": paket_dir.name,
                "sumber_daftar": "uji_v1.json",
                "split_sha256": split_sha256,
                "kanal_tersedia": ["B01", "B02", "B03", "B07", "B13"],
                "waktu": "t0 saja (tanpa bingkai beda-waktu)",
                "jumlah_adegan": len(mf_items),
                "jumlah_anotasi_ganda": sum(1 for x in mf_items if x["anotasi_ganda"]),
                "catatan_buta": "Paket ini sengaja tidak memuat status harapan awal, titik panas, ataupun keluaran otomatis apa pun.",
                "adegan": mf_items,
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    # 2. Lembar keputusan adegan (positif / negatif / ambigu)
    def _tulis_csv(dest: Path, items: List[Dict[str, Any]]) -> None:
        with dest.open("w", newline="", encoding="utf-8") as f:
            wr = csv.DictWriter(
                f,
                fieldnames=[
                    "no_urut", "scene_id", "region", "date", "key_time_utc",
                    "anotasi_ganda", "keputusan_adegan", "catatan_glint_atau_awan", "catatan_bebas",
                ],
            )
            wr.writeheader()
            for x in items:
                wr.writerow({
                    "no_urut": x["no_urut"],
                    "scene_id": x["scene_id"],
                    "region": x["region"],
                    "date": x["date"],
                    "key_time_utc": x["key_time_utc"],
                    "anotasi_ganda": "ya" if x["anotasi_ganda"] else "tidak",
                    "keputusan_adegan": "",  # isi salah satu: positif | negatif | ambigu
                    "catatan_glint_atau_awan": "periksa_glint" if x["glint_peringatan"] else "",
                    "catatan_bebas": "",
                })

    _tulis_csv(paket_dir / "lembar_keputusan_adegan.csv", mf_items)

    # 3. README singkat bebas nama metode apa pun
    readme_txt = (
        "# Panduan Singkat Paket Anotasi Buta (Gelombang 1 — 25 Adegan)\n\n"
        "## Isi Setiap Folder Adegan (`<wilayah>/<scene_id>/`)\n"
        "- `quicklook_<scene_id>_<wilayah>.png`: gambar ringkasan 2x2 (RGB tampak, B13 termal, B07-B13, awan dingin <265 K) dengan garis pantai & lintang-bujur.\n"
        "- `rgb.png`, `tb13.png`, `b07_minus_b13.png`, `awan_dingin.png`, `garis_pantai.png` beserta `.pgw` dan `.prj` (WGS 84 / EPSG:4326).\n"
        "- `template_anotasi_<wilayah>.geojson`: berkas poligon kosong untuk diisi.\n\n"
        "## Cara Membuka di QGIS\n"
        "1. Buka QGIS (proyek baru, CRS `EPSG:4326`).\n"
        "2. Seret masuk `rgb.png`, `tb13.png`, `b07_minus_b13.png`, `awan_dingin.png`, dan `garis_pantai.png`.\n"
        "3. Seret masuk `template_anotasi_<wilayah>.geojson`, lalu **Simpan Sebagai** `hasil_<scene_id>.geojson` di folder adegan yang sama (jangan menimpa template).\n"
        "4. Tambahkan kolom atribut Integer 32-bit: `id` dan `ragu` (jika belum ada), lalu aktifkan *Toggle Editing*.\n\n"
        "## Definisi Kelas (Sesuai PROTOKOL_ANOTASI_v2.md)\n"
        "- **Asap pasti (`ragu=0`):** `id=1` (pekat) atau `id=2` (tipis yang jelas terpisah dari latar). Wajib di luar awan dingin (`TB13 < 265 K`).\n"
        "- **Ragu (`ragu=1`):** tepi difus lebar, kabut tipis ambigu, sirus tipis di atas asap, atau irisan zona pantulan laut terang (*sun glint*).\n"
        "- **Bukan asap:** di luar semua poligon (darat/laut bersih, awan dingin, awan kumulus rendah, bayangan awan, pantulan laut murni).\n"
        "- **Adegan tanpa asap:** tetap simpan `hasil_<scene_id>.geojson` kosong (`features: []`).\n\n"
        "## Lembar Keputusan Adegan\n"
        "Isi kolom `keputusan_adegan` di `lembar_keputusan_adegan.csv` dengan salah satu: `positif`, `negatif`, atau `ambigu`. "
        "Penanganan adegan `ambigu` mengikuti `docs/protokol_segmentasi_v1.md` tanpa mengubah daftar pemisahan.\n\n"
        "## Lokasi Penyimpanan Hasil\n"
        "- Anotator utama: simpan di `<folder_paket>/<wilayah>/<scene_id>/hasil_<scene_id>.geojson`.\n"
        "- Anotator kedua (khusus adegan bertanda `anotasi_ganda: true` pada `manifest_paket.json`): gunakan paket terpisah yang disediakan tanpa melihat hasil anotator utama.\n"
    )
    (paket_dir / "README.md").write_text(readme_txt, encoding="utf-8")

    # 4. Paket terpisah untuk anotator kedua (subset ganda saja)
    if paket_anotator2_dir is not None:
        ganda_items = [x for x in mf_items if x["anotasi_ganda"]]
        paket_anotator2_dir.mkdir(parents=True, exist_ok=True)
        for x in ganda_items:
            src_d = paket_dir / x["folder_relatif"]
            dst_d = paket_anotator2_dir / x["folder_relatif"]
            if src_d.is_dir():
                if dst_d.exists():
                    shutil.rmtree(dst_d)
                shutil.copytree(src_d, dst_d)
        _tulis_csv(paket_anotator2_dir / "lembar_keputusan_adegan_anotator2.csv", ganda_items)
        (paket_anotator2_dir / "manifest_paket_anotator2.json").write_text(
            json.dumps(
                {
                    "nama_paket": paket_anotator2_dir.name,
                    "sumber_daftar": "uji_v1.json (subset anotasi_ganda)",
                    "jumlah_adegan": len(ganda_items),
                    "catatan_buta": "Dikerjakan terpisah dan independen dari anotator utama.",
                    "adegan": ganda_items,
                },
                indent=2,
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        (paket_anotator2_dir / "README.md").write_text(
            "# Paket Anotasi Ganda Independen (Anotator Kedua)\n\n"
            "Ikuti langkah membuka QGIS dan definisi kelas yang sama dengan paket utama. "
            "Simpan setiap berkas hasil sebagai `hasil_<scene_id>.geojson` di folder adegannya masing-masing "
            "dan isi `lembar_keputusan_adegan_anotator2.csv` (`positif` / `negatif` / `ambigu`).\n",
            encoding="utf-8",
        )


def hitung_estimasi_unduhan(
    uji_json: Path,
    lv_json: Path,
    throughput_mbs: float = 1.02,
) -> Dict[str, Any]:
    """Hitung estimasi unduhan, ruang disk, dan waktu untuk 125 adegan S1."""
    scenes: List[Dict[str, Any]] = []
    for p in (uji_json, lv_json):
        if p.is_file():
            scenes.extend(json.loads(p.read_text(encoding="utf-8"))["adegan"])
    n_tot = len(scenes)
    n_single = sum(1 for s in scenes if not s.get("multi_seg", True))
    n_multi = n_tot - n_single
    n_kt = sum(1 for s in scenes if s["region"] == "kalteng")
    n_ri = sum(1 for s in scenes if s["region"] == "riau")

    per_multi_mb = MEASURED_MB_MULTI_SEG_T0 + MEASURED_MB_MULTI_SEG_CTX
    per_single_mb = MEASURED_MB_SINGLE_SEG_T0 + MEASURED_MB_SINGLE_SEG_CTX
    total_raw_gb = (n_multi * per_multi_mb + n_single * per_single_mb) / 1000.0
    total_patches_target_only = n_kt * 6 + n_ri * 8
    total_npz_target_gb = (total_patches_target_only * MEASURED_NPZ_MB_PER_PATCH_V2) / 1000.0
    total_npz_both_gb = (n_tot * 14 * MEASURED_NPZ_MB_PER_PATCH_V2) / 1000.0

    # Kebutuhan disk: C: hanya untuk env/temp Python (<= 0.5 GB); lokasi data untuk npz + 1 adegan raw buffer (~0.9 GB)
    d_free_gb = _ruang_disk_gb(get_data_dir())
    c_free_gb = _ruang_disk_gb(Path("C:/")) if sys.platform == "win32" else None
    eta_hours = (total_raw_gb * 1000.0) / max(throughput_mbs, 0.1) / 3600.0

    return {
        "n_adegan_total": n_tot,
        "n_multi_seg_2020_2026": n_multi,
        "n_single_seg_2019": n_single,
        "n_kalteng": n_kt,
        "n_riau": n_ri,
        "raw_per_adegan_multi_seg_mb": round(per_multi_mb, 1),
        "raw_per_adegan_single_seg_mb": round(per_single_mb, 1),
        "total_raw_unduhan_gb": round(total_raw_gb, 2),
        "total_patch_wilayah_target": total_patches_target_only,
        "total_npz_v2_28_wilayah_target_gb": round(total_npz_target_gb, 2),
        "total_npz_v2_28_dua_wilayah_gb": round(total_npz_both_gb, 2),
        "ruang_disk_d_kosong_gb": d_free_gb,
        "ruang_disk_c_kosong_gb": c_free_gb,
        "puncak_disk_d_mode_streaming_gb": round(total_npz_target_gb + per_single_mb / 1000.0, 2),
        "throughput_terukur_mbs": throughput_mbs,
        "estimasi_waktu_unduh_jam": round(eta_hours, 2),
        "catatan_disk": (
            "Raw 125 adegan (~75-85 GB) TIDAK muat di D: (9.87 GB kosong). "
            "WAJIB memakai mode streaming --hapus-mentah (simpan hanya .npz wilayah target) "
            "atau disk eksternal / Kaggle."
        ),
    }


def _daftar_objek_s3(sat: str, date_str: str, hhmm: str) -> List[str]:
    d_slash = date_str.replace("-", "/")
    pfx = f"AHI-L1b-FLDK/{d_slash}/{hhmm}/"
    u = f"https://{sat}.s3.amazonaws.com/?list-type=2&prefix={urllib.parse.quote(pfx)}&max-keys=300"
    with urllib.request.urlopen(u, timeout=30) as r:
        xml = r.read().decode("utf-8", errors="replace")
    return re.findall(r"<Key>([^<]+)</Key>", xml)


def _pilih_objek_band(keys: List[str], band: int, is_multi_seg: bool, prefer_r10_for_b03: bool = False) -> List[str]:
    cands = [k for k in keys if re.search(rf"_B{band:02d}_FLDK_R\d\d_S\d+\.DAT\.bz2$", k)]
    if not cands:
        return []
    res_order = ("R10", "R20", "R05") if (band == 3 and prefer_r10_for_b03) else ("R05", "R10", "R20")
    chosen_res = None
    for rr in res_order:
        if any(f"_{rr}_" in k for k in cands):
            chosen_res = rr
            break
    if chosen_res is None:
        return []
    by_res = [k for k in cands if f"_{chosen_res}_" in k]
    if is_multi_seg:
        seg = [k for k in by_res if ("_S0510." in k or "_S0610." in k)]
        return sorted(seg)
    return sorted(k for k in by_res if "_S0101." in k) or sorted(by_res)


def unduh_satu_adegan_v2(sc_entry: Dict[str, Any], raw_tmp_root: Path) -> Path:
    """Mengunduh seluruh band skema v2_28 (B01-B07, B13-B15 di t0; B03,04,05,07,13,15 di konteks)."""
    sat = sc_entry["sat"]
    sid = sc_entry["scene_id"]
    d_str = sc_entry["date"]
    kt = sc_entry["key_time_utc"]
    ctx = sc_entry["context_times_utc"]
    is_multi = bool(sc_entry.get("multi_seg", True))

    target_dir = raw_tmp_root / sat / sid
    target_dir.mkdir(parents=True, exist_ok=True)
    rencana = [(kt, (1, 2, 3, 4, 5, 6, 7, 13, 14, 15))] + [(t, (3, 4, 5, 7, 13, 15)) for t in ctx]
    for t_str, bands in rencana:
        keys = _daftar_objek_s3(sat, d_str, t_str)
        for b in bands:
            pilih = _pilih_objek_band(keys, b, is_multi_seg=is_multi, prefer_r10_for_b03=not is_multi)
            if not pilih:
                raise FileNotFoundError(f"Band B{b:02d} {d_str} {t_str} tidak ditemukan di {sat}")
            for k in pilih:
                dest = target_dir / k.split("/")[-1]
                if dest.is_file() and dest.stat().st_size > 1000:
                    continue
                url = f"https://{sat}.s3.amazonaws.com/{k}"
                part = dest.with_suffix(dest.suffix + ".part")
                with urllib.request.urlopen(url, timeout=180) as r, part.open("wb") as f:
                    shutil.copyfileobj(r, f, length=1 << 20)
                part.replace(dest)
    return target_dir


def tulis_manifest_kaggle(out_root: Path, split_name: str, split_sha256: str, patch_meta: List[Dict[str, Any]]) -> Path:
    """Menulis manifest.json kompatibel struktur unggah Kaggle (tanpa token/kunci)."""
    fisik_dir = out_root / "fisik"
    label_dir = out_root / "label"
    fisik_dir.mkdir(parents=True, exist_ok=True)
    label_dir.mkdir(parents=True, exist_ok=True)
    hashes: Dict[str, str] = {}
    for p in sorted(fisik_dir.glob("*.npz")):
        hashes[f"fisik/{p.name}"] = hashlib.sha256(p.read_bytes()).hexdigest()
    mf = {
        "nama_dataset": f"upwind_s1_{split_name}",
        "skema_kanal": "v2_28",
        "channels": list(KANAL_DESKRIPSI_V2),
        "split_sumber": f"{split_name}_v1.json",
        "split_sha256": split_sha256,
        "jumlah_patch_fisik": len(patch_meta),
        "status_label": "belum_dianotasi",
        "sha256": hashes,
        "patches": patch_meta,
    }
    mp = out_root / "manifest.json"
    mp.write_text(json.dumps(mf, indent=2, ensure_ascii=False), encoding="utf-8")
    return mp


def main() -> None:
    parser = argparse.ArgumentParser(description="Pengunduh streaming & pembangun dataset v2_28 offline S1.")
    parser.add_argument("--uji-json", default=str(REPO_ROOT / "config" / "split_s1" / "uji_v1.json"))
    parser.add_argument("--lv-json", default=str(REPO_ROOT / "config" / "split_s1" / "latih_val_v1.json"))
    parser.add_argument("--estimasi", action="store_true", help="Hanya cetak estimasi ukuran & waktu tanpa mengunduh.")
    parser.add_argument("--anotasi-minimal", action="store_true", help="Unduh hanya t0 (B01,B02,B03,B07,B13) & bangun paket QGIS + quicklook buta.")
    parser.add_argument("--split", choices=["uji", "latih_val"], default=None)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--out", default=str(get_data_dir() / "dataset_s1_v2_28"))
    parser.add_argument("--out-anotator2", default=None)
    parser.add_argument("--log-json", default=None)
    parser.add_argument("--raw-tmp", default=str(get_data_dir() / "tmp_raw_s1"))
    parser.add_argument("--hapus-mentah", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    if args.estimasi:
        if args.anotasi_minimal:
            est = hitung_estimasi_anotasi_minimal(Path(args.uji_json), limit=args.limit)
        else:
            est = hitung_estimasi_unduhan(Path(args.uji_json), Path(args.lv_json))
        print(json.dumps(est, indent=2, ensure_ascii=False))
        return
    if args.split is None:
        est = hitung_estimasi_unduhan(Path(args.uji_json), Path(args.lv_json))
        print(json.dumps(est, indent=2, ensure_ascii=False))
        return

    src = Path(args.uji_json if args.split == "uji" else args.lv_json)
    split_sha = hashlib.sha256(src.read_bytes()).hexdigest()
    split_obj = json.loads(src.read_text(encoding="utf-8"))
    if not split_obj.get("terkunci"):
        raise RuntimeError(f"Pemisahan {src} belum berstatus terkunci=true!")

    entries = split_obj["adegan"][args.offset:]
    if args.limit > 0:
        entries = entries[:args.limit]
    raw_tmp = Path(args.raw_tmp)

    if args.anotasi_minimal:
        paket_dir = Path(args.out)
        paket_dir.mkdir(parents=True, exist_ok=True)
        anot2_dir = Path(args.out_anotator2) if args.out_anotator2 else None
        img_pantai_cache: Dict[str, Image.Image] = {}
        log_rows: List[Dict[str, Any]] = []
        t_all = time.time()
        tot_bytes = 0
        peak_tmp_mb = 0.0
        for i, ent in enumerate(entries, 1):
            sid = ent["scene_id"]
            reg = ent["region"]
            out_ad = paket_dir / reg / sid
            print(f"[{i}/{len(entries)}] MINIMAL {sid} ({ent['sat']}, multi={ent['multi_seg']}, ganda={ent.get('anotasi_ganda')})", flush=True)
            if args.dry_run:
                continue
            t0 = time.time()
            tdir, nbytes, dl_sec = unduh_satu_adegan_minimal(ent, raw_tmp, max_workers=4)
            tmp_mb = sum(p.stat().st_size for p in tdir.rglob("*") if p.is_file()) / 1e6
            peak_tmp_mb = max(peak_tmp_mb, tmp_mb)
            tot_bytes += nbytes
            info_ql = bangun_paket_anotasi_satu_adegan(ent, raw_tmp, out_ad, img_pantai_cache)
            if args.hapus_mentah and tdir.is_dir():
                shutil.rmtree(tdir, ignore_errors=True)
            elapsed = time.time() - t0
            print(f"    OK {nbytes/1e6:.1f} MB dl={dl_sec:.1f}s total={elapsed:.1f}s res={info_ql['resolutions']}", flush=True)
            log_rows.append({
                "no_urut": i,
                "scene_id": sid,
                "region": reg,
                "multi_seg": bool(ent.get("multi_seg", True)),
                "anotasi_ganda": bool(ent.get("anotasi_ganda", False)),
                "bytes_unduh": nbytes,
                "mb_unduh": round(nbytes / 1e6, 2),
                "detik_unduh": round(dl_sec, 2),
                "detik_total": round(elapsed, 2),
                "resolutions": info_ql["resolutions"],
                "f_cold_pct": info_ql["f_cold_pct"],
            })
        if not args.dry_run:
            tulis_berkas_pendamping_paket(paket_dir, entries, log_rows, paket_anotator2_dir=anot2_dir, split_sha256=split_sha)
            paket_mb = sum(p.stat().st_size for p in paket_dir.rglob("*") if p.is_file()) / 1e6
            summary = {
                "mode": "anotasi_minimal",
                "split": args.split,
                "split_sha256": split_sha,
                "n_adegan": len(entries),
                "total_unduh_mb": round(tot_bytes / 1e6, 2),
                "total_unduh_gb": round(tot_bytes / 1e9, 3),
                "total_detik": round(time.time() - t_all, 1),
                "total_menit": round((time.time() - t_all) / 60.0, 2),
                "throughput_efektif_mbs": round((tot_bytes / 1e6) / max(sum(r["detik_unduh"] for r in log_rows), 0.1), 2),
                "puncak_tmp_raw_mb": round(peak_tmp_mb, 2),
                "ukuran_paket_utama_mb": round(paket_mb, 2),
                "per_adegan": log_rows,
            }
            if args.log_json:
                lp = Path(args.log_json)
                lp.parent.mkdir(parents=True, exist_ok=True)
                lp.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
            print(json.dumps({k: v for k, v in summary.items() if k != "per_adegan"}, indent=2, ensure_ascii=False))
        return

    out_root = Path(args.out) / args.split
    fisik_dir = out_root / "fisik"
    fisik_dir.mkdir(parents=True, exist_ok=True)

    all_meta: List[Dict[str, Any]] = []
    for i, ent in enumerate(entries, 1):
        print(f"[{i}/{len(entries)}] {ent['scene_id']} ({ent['sat']}, multi_seg={ent['multi_seg']})")
        if args.dry_run:
            continue
        tdir = unduh_satu_adegan_v2(ent, raw_tmp)
        sc_arg = {
            "id": ent["scene_id"],
            "sat": ent["sat"],
            "date": ent["date"].replace("-", "/"),
            "key_time": ent["key_time_utc"],
            "context_times": ent["context_times_utc"],
        }
        metas = proses_satu_adegan(
            sc_arg, str(fisik_dir), b03_efektif="native",
            skema_kanal="v2_28", region_filter=[ent["region"]], raw_dir=str(raw_tmp),
        )
        all_meta.extend(metas)
        if args.hapus_mentah and tdir.is_dir():
            shutil.rmtree(tdir, ignore_errors=True)

    if not args.dry_run:
        mp = tulis_manifest_kaggle(out_root, args.split, split_sha, all_meta)
        print(f"Manifest Kaggle selesai: {mp}")


if __name__ == "__main__":
    main()
