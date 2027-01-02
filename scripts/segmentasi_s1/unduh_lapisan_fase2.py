# -*- coding: utf-8 -*-
"""Pengunduh streaming lapisan Fase 2 (Batch d = uji 26-50 TANPA usulan agen; Batch e = latih_val sisa).

Aturan keselamatan:
- Tidak membuat usulan agen untuk adegan uji 26-50 (Batch d HANYA menyiapkan lapisan raster).
- Pengaman ruang disk D: < 3.0 GiB menghentikan eksekusi seketika.
- Resumable per adegan: lewati bila cache_t0 & PNG sudah ada.
- Tidak mengubah berkas terkunci dan tidak membaca anotasi manusia.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Sequence

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "pipeline"))
sys.path.insert(0, str(REPO_ROOT / "scripts" / "segmentasi_s1"))

from agen_anotasi_util import (  # noqa: E402
    DEFAULT_QLV2_ROOT,
    DEFAULT_TMP_RAW,
    simpan_panel_ringan,
)
from buat_quicklook_v2 import (  # noqa: E402
    H9_HANDOVER_DATE,
    MIN_FREE_D_GIB,
    _unduh_resampel_dan_hapus,
    hitung_anomali_latar,
    hitung_persentil_latar,
    periksa_ruang_disk_aman,
    simpan_quicklook_v2b,
)
from pembuat_dataset import KOTAK_GRID  # noqa: E402
from pipeline.config import get_data_dir  # noqa: E402

PILOT_A_IDS = {
    "kalteng_2023-09-25_0700",
    "kalteng_2023-08-20_0600",
    "riau_2025-08-02_0700",
    "riau_2023-10-14_0100",
    "riau_2024-03-09_0200",
    "kalteng_2025-04-18_0400",
}


def adalah_kandidat_v2b(sc: Dict[str, Any]) -> bool:
    return sc.get("season") == "kering" and sc.get("firms_bin") == "tinggi"


def pilih_daftar_batch(batch: str) -> List[Dict[str, Any]]:
    if batch == "d":
        uj = json.loads((REPO_ROOT / "config" / "split_s1" / "uji_v1.json").read_text(encoding="utf-8"))["adegan"]
        return list(uj[25:])
    if batch == "e":
        lv = json.loads((REPO_ROOT / "config" / "split_s1" / "latih_val_v1.json").read_text(encoding="utf-8"))["adegan"]
        return [s for s in lv if s["scene_id"] not in PILOT_A_IDS]
    raise ValueError(f"Batch tidak dikenal: {batch!r} (gunakan 'd' atau 'e')")


def jalankan_batch_lapisan(
    batch: str,
    out_root: Path = DEFAULT_QLV2_ROOT,
    tmp_root: Path = DEFAULT_TMP_RAW,
    log_path: Path | None = None,
    half_window_days: int = 14,
    min_free_gib: float = MIN_FREE_D_GIB,
    limit: int = 0,
) -> Dict[str, Any]:
    scenes = pilih_daftar_batch(batch)
    if limit > 0:
        scenes = scenes[:limit]

    panel_dir = out_root / "panel_ringan"
    v2b_dir = out_root / "v2b"
    t0_dir = out_root / "cache_t0"
    panel_dir.mkdir(parents=True, exist_ok=True)
    v2b_dir.mkdir(parents=True, exist_ok=True)
    t0_dir.mkdir(parents=True, exist_ok=True)

    tot_bytes = 0
    tot_sec = 0.0
    hasil = []
    for idx, sc in enumerate(scenes, 1):
        sid = sc["scene_id"]
        reg = sc["region"]
        d_str = sc["date"]
        kt = sc["key_time_utc"]
        sat0 = sc["sat"]
        is_multi0 = bool(sc.get("multi_seg", int(d_str[:4]) >= 2020))
        is_v2b = adalah_kandidat_v2b(sc)
        bbox = KOTAK_GRID[reg]["bbox"]
        dt_utc = datetime.strptime(f"{d_str} {kt}", "%Y-%m-%d %H%M").replace(tzinfo=timezone.utc)

        t0_cache = t0_dir / f"{sid}_t0.npz"
        png_out = (v2b_dir / f"quicklook_v2b_{sid}.png") if is_v2b else (panel_dir / f"panel_{sid}.png")
        if t0_cache.is_file() and png_out.is_file():
            hasil.append({"scene_id": sid, "mode": "v2b" if is_v2b else "ringan", "status": "skip_sudah_ada", "bytes": 0, "sec": 0.0})
            continue

        t_s = time.perf_counter()
        bytes_dl = 0
        periksa_ruang_disk_aman(out_root, min_free_gib)

        need_bands = (1, 2, 3, 7, 13, 14, 15) if is_v2b else (1, 2, 3, 7, 13)
        if t0_cache.is_file():
            npz = np.load(t0_cache, allow_pickle=False)
            bands = {f"B{b:02d}": npz[f"B{b:02d}"] for b in need_bands if f"B{b:02d}" in npz}
        else:
            got, nb, _ = _unduh_resampel_dan_hapus(sat0, d_str, kt, reg, need_bands, is_multi0, tmp_root, sid, min_free_gib)
            bytes_dl += nb
            bands = {f"B{b:02d}": arr for b, arr in got.items()}
            np.savez_compressed(t0_cache, **bands)

        bg_ok = None
        bg_miss = 0
        if is_v2b:
            d0 = date.fromisoformat(d_str)
            bg_dir = out_root / "cache_latar" / "B01" / reg
            bg_dir.mkdir(parents=True, exist_ok=True)
            bg_arrays: List[np.ndarray] = []
            for off in range(-half_window_days, half_window_days + 1):
                if off == 0:
                    continue
                dd = d0 + timedelta(days=off)
                dd_sat = "noaa-himawari9" if dd >= H9_HANDOVER_DATE else "noaa-himawari8"
                dd_multi = dd.year >= 2020
                fp = bg_dir / f"{dd_sat}_{dd.isoformat()}_{kt}_B01.npy"
                if fp.is_file():
                    bg_arrays.append(np.load(fp, allow_pickle=False))
                    continue
                try:
                    got_b, nb, _ = _unduh_resampel_dan_hapus(dd_sat, dd.isoformat(), kt, reg, (1,), dd_multi, tmp_root, f"bg_{sid}", min_free_gib)
                    bytes_dl += nb
                    np.save(fp, got_b[1])
                    bg_arrays.append(got_b[1])
                except RuntimeError:
                    raise
                except Exception as exc:
                    bg_miss += 1
                    if log_path:
                        log_path.parent.mkdir(parents=True, exist_ok=True)
                        with log_path.open("a", encoding="utf-8") as lf:
                            lf.write(f"[{datetime.now().strftime('%H:%M:%S')}] WARN {sid} latar {dd.isoformat()}: {type(exc).__name__}: {exc}\n")
            bg_ok = len(bg_arrays)
            if bg_ok >= 3:
                p20 = hitung_persentil_latar(np.stack(bg_arrays, axis=0), persentil=20.0, min_valid=3)
                anom = hitung_anomali_latar(bands["B01"], p20)
            else:
                anom = np.full_like(bands["B01"], np.nan, dtype=np.float32)
            simpan_quicklook_v2b(
                sid, reg, dt_utc, bbox, bands, anom, "B01", half_window_days,
                [], png_out, out_sw_banding=None,
                max_ref=0.35, gamma=0.80, median_anom=3, std_window=5, ambang_std_halus=0.020,
            )
        else:
            simpan_panel_ringan(sid, reg, dt_utc, bbox, bands, png_out)

        dt_e = time.perf_counter() - t_s
        tot_bytes += bytes_dl
        tot_sec += dt_e
        free_d = round(periksa_ruang_disk_aman(out_root, min_free_gib), 2)
        rec = {
            "idx": idx,
            "scene_id": sid,
            "mode": "v2b" if is_v2b else "ringan",
            "status": "ok",
            "bg_ok": bg_ok,
            "bg_miss": bg_miss,
            "bytes": bytes_dl,
            "sec": round(dt_e, 1),
            "free_d_gib": free_d,
        }
        hasil.append(rec)
        print(f"[batch-{batch} {idx}/{len(scenes)}] {sid} ({rec['mode']}): bg={bg_ok} miss={bg_miss} {bytes_dl/1e6:.1f} MB / {dt_e:.1f}s free_D={free_d} GiB", flush=True)
        if log_path:
            log_path.parent.mkdir(parents=True, exist_ok=True)
            with log_path.open("a", encoding="utf-8") as lf:
                lf.write(json.dumps(rec, ensure_ascii=False) + "\n")

    ringkas = {
        "batch": batch,
        "target": len(scenes),
        "selesai": sum(1 for h in hasil if h["status"] in ("ok", "skip_sudah_ada")),
        "bytes_total": tot_bytes,
        "sec_total": round(tot_sec, 1),
        "speed_mb_s": round(tot_bytes / 1e6 / max(tot_sec, 1e-6), 3) if tot_sec > 0 else None,
        "free_d_gib_akhir": round(periksa_ruang_disk_aman(out_root, min_free_gib), 2),
        "adegan": hasil,
    }
    sum_p = get_data_dir() / "laporan_lokal" / "agen_anotasi" / f"ringkasan_unduh_batch_{batch}.json"
    sum_p.parent.mkdir(parents=True, exist_ok=True)
    sum_p.write_text(json.dumps(ringkas, indent=2, ensure_ascii=False), encoding="utf-8")
    return ringkas


def main() -> int:
    parser = argparse.ArgumentParser(description="Unduh & siapkan lapisan Fase 2 (Batch d atau e).")
    parser.add_argument("--batch", choices=["d", "e"], required=True)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--min-free-d-gib", type=float, default=MIN_FREE_D_GIB)
    args = parser.parse_args()
    log_p = get_data_dir() / "laporan_lokal" / "agen_anotasi" / f"unduh_batch_{args.batch}.log"
    res = jalankan_batch_lapisan(args.batch, log_path=log_p, min_free_gib=args.min_free_d_gib, limit=args.limit)
    print(f"BATCH_{args.batch.upper()}_DONE: {res['selesai']}/{res['target']} | {res['bytes_total']/1e9:.3f} GB | {res['sec_total']/3600:.2f} h | free_D={res['free_d_gib_akhir']} GiB", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
