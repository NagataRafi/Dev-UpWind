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
import hashlib
import json
import re
import shutil
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "pipeline"))
from pembuat_dataset import KANAL_DESKRIPSI_V2, proses_satu_adegan  # noqa: E402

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

    # Kebutuhan disk: C: hanya untuk env/temp Python (<= 0.5 GB); D: untuk npz + 1 adegan raw buffer (~0.9 GB)
    d_free_gb = round(shutil.disk_usage("D:/").free / (1024**3), 2)
    c_free_gb = round(shutil.disk_usage("C:/").free / (1024**3), 2)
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
    parser.add_argument("--split", choices=["uji", "latih_val"], default=None)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--out", default=r"D:\upwind_data\dataset_s1_v2_28")
    parser.add_argument("--raw-tmp", default=r"D:\upwind_data\tmp_raw_s1")
    parser.add_argument("--hapus-mentah", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    if args.estimasi or args.split is None:
        est = hitung_estimasi_unduhan(Path(args.uji_json), Path(args.lv_json))
        print(json.dumps(est, indent=2, ensure_ascii=False))
        return

    src = Path(args.uji_json if args.split == "uji" else args.lv_json)
    split_sha = hashlib.sha256(src.read_bytes()).hexdigest()
    split_obj = json.loads(src.read_text(encoding="utf-8"))
    if not split_obj.get("terkunci"):
        raise RuntimeError(f"Pemisahan {src} belum berstatus terkunci=true!")

    entries = split_obj["adegan"][: args.limit] if args.limit > 0 else split_obj["adegan"]
    out_root = Path(args.out) / args.split
    fisik_dir = out_root / "fisik"
    fisik_dir.mkdir(parents=True, exist_ok=True)
    raw_tmp = Path(args.raw_tmp)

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
