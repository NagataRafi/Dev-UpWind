# -*- coding: utf-8 -*-
"""
Tahap K3b Butir 3 — Uji Kesetaraan Tahap 2 (ECMWF Open Data 0,1 deg GRIB vs Open-Meteo ecmwf_ifs).

KETAT:
- HANYA variabel CUACA (tanpa titik api 2026 apa pun!).
- Subsampel deterministik setiap hari ke-3 dari 2026-10-21..2026-12-26 (23 hari), horizon h=0 (0..24h).
- Pada 180 sel berstrata yang SAMA dengan kalibrasi kuantil Butir 2.
- Mengunduh HTTP Range 34 pesan/hari (steps 0,3,6,9,12,15,18,21,24h) dari mirror resmi ECMWF
  (AWS S3 / CloudFront / data.ecmwf.int), resumable per tanggal, tanpa menulis GRIB global ke disk.
- Membandingkan:
  1. precip_sum_mm (GRIB tp[24]*1000 vs Open-Meteo sum 24h precipitation)
  2. tmax_c: (a) GRIB mx2t3 (24/24h) vs Open-Meteo max(hourly temperature_2m)
             (b) GRIB 2t (3-jaman) vs Open-Meteo max(hourly temperature_2m)
  3. sm_mean_m3m3 (GRIB mean vsw_l1[0..21] vs Open-Meteo mean hourly soil_moisture_0_to_7cm)
"""

from __future__ import annotations

import argparse
import gzip
import json
import os
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Mapping, Sequence, Tuple

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline.config import get_data_dir
from scripts.kerawanan_k2.grid_darat_v2 import PULAU_URUTAN
from scripts.kerawanan_k2.pengaman_k2a import hitung_sha256_berkas, tulis_json_atomik
from scripts.kerawanan_k3.arsip_ifs_prospektif import (
    MIRROR_RESMI_ECMWF,
    PARAM_KUNCI_URUTAN,
    _ambil_index_dan_sumber,
    _http_get_dengan_retry,
    bangun_url_ecmwf_0p1_sfc,
)
from scripts.kerawanan_k3.kalibrasi_kuantil_ifs import (
    agregasi_harian_open_meteo_utc,
    cek_bias_material,
    hitung_statistik_distribusi,
    unduh_open_meteo_resumable,
)

STEPS_H0_0_24H: Tuple[int, ...] = (0, 3, 6, 9, 12, 15, 18, 21, 24)
TANGGAL_MULAI_TAHAP2 = "2026-10-21"
TANGGAL_AKHIR_TAHAP2 = "2026-12-26"
LANGKAH_SUBSAMPEL_HARI = 3


def daftar_tanggal_subsampel_tahap2(
    mulai: str = TANGGAL_MULAI_TAHAP2,
    akhir: str = TANGGAL_AKHIR_TAHAP2,
    langkah_hari: int = LANGKAH_SUBSAMPEL_HARI,
) -> List[str]:
    """Menghasilkan tepat 23 tanggal: 2026-10-21, 2026-10-24, ..., 2026-12-26."""
    d0 = date.fromisoformat(mulai)
    d1 = date.fromisoformat(akhir)
    out: List[str] = []
    cur = d0
    while cur <= d1:
        out.append(cur.isoformat())
        cur += timedelta(days=int(langkah_hari))
    return out


def _ekstrak_180_titik_dari_grib2(raw_grib_bytes: bytes, lats_180: np.ndarray, lons_180: np.ndarray) -> np.ndarray:
    import eccodes

    gid = eccodes.codes_new_from_message(raw_grib_bytes)
    try:
        ni = int(eccodes.codes_get(gid, "Ni"))
        nj = int(eccodes.codes_get(gid, "Nj"))
        lat0 = float(eccodes.codes_get(gid, "latitudeOfFirstGridPointInDegrees"))
        lon0 = float(eccodes.codes_get(gid, "longitudeOfFirstGridPointInDegrees"))
        di = float(eccodes.codes_get(gid, "iDirectionIncrementInDegrees"))
        dj = float(eccodes.codes_get(gid, "jDirectionIncrementInDegrees"))
        miss = float(eccodes.codes_get(gid, "missingValue"))
        bitmap = int(eccodes.codes_get(gid, "bitmapPresent"))
        vals = eccodes.codes_get_values(gid).reshape((nj, ni)).astype(np.float32)
        if bitmap:
            vals = np.where(vals == np.float32(miss), np.nan, vals)
    finally:
        eccodes.codes_release(gid)

    lon_start = -180.0 if abs(lon0 - 180.0) < 1e-6 else float(lon0)
    rows = np.round((lat0 - lats_180) / dj).astype(np.int32)
    cols = np.round(((lons_180 - lon_start) % 360.0) / di).astype(np.int32) % ni
    return vals[rows, cols].astype(np.float32)


MIRROR_TAHAP2_RESMI: Tuple[Tuple[str, str], ...] = (
    ("gcp_gcs", "https://storage.googleapis.com/ecmwf-open-data"),
    ("aws_s3", "https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com"),
    ("aws_cloudfront", "https://d2zvc0wgha4k2l.cloudfront.net"),
    ("ecmwf_portal", "https://data.ecmwf.int/forecasts"),
)


def _ambil_index_gigih(run_date: str, step_jam: int) -> Tuple[str, str, Dict[str, Dict[str, Any]]]:
    """Mengambil `.index` dari mirror resmi ECMWF (GCP GCS -> AWS S3 -> CloudFront -> portal ECMWF)."""
    last_err = ""
    for round_i in range(3):
        try:
            m_name, base_url, parsed, _lm = _ambil_index_dan_sumber(
                run_date, step_jam, run_cycle="00z", mirror_urutan=MIRROR_TAHAP2_RESMI
            )
            return m_name, base_url, parsed
        except Exception as exc:
            last_err = str(exc)
            time.sleep(2.0 * (round_i + 1))
    raise RuntimeError(f"Gagal ambil .index {run_date} step={step_jam}h setelah retry: {last_err}")


def unduh_grib_h0_180_sel_satu_hari(
    run_date: str,
    lats_180: np.ndarray,
    lons_180: np.ndarray,
    cache_dir: Path,
) -> Dict[str, Any]:
    """Mengunduh h=0 (0..24h = 9 step, 34 pesan HTTP Range) untuk 1 tanggal dan ekstrak 180 sel."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    fp = cache_dir / f"grib_h0_180sel_{run_date.replace('-', '')}.json"
    if fp.exists() and fp.stat().st_size > 100:
        return json.loads(fp.read_text(encoding="utf-8"))

    t0 = time.perf_counter()
    n_s = int(lats_180.size)
    tp_24 = np.full(n_s, np.nan, dtype=np.float32)
    mx_steps = np.full((8, n_s), np.nan, dtype=np.float32)
    t2_steps = np.full((8, n_s), np.nan, dtype=np.float32)
    sm_steps = np.full((8, n_s), np.nan, dtype=np.float32)
    bytes_total = 0
    mirrors_used: set[str] = set()

    for st in STEPS_H0_0_24H:
        # Step 0 hanya butuh vsw_l1 & 2t; step 3..21 butuh mx2t3, 2t, vsw_l1; step 24 butuh tp & mx2t3
        if st == 0:
            butuh = ("vsw_l1", "2t")
        elif st == 24:
            butuh = ("tp", "mx2t3")
        else:
            butuh = ("vsw_l1", "2t", "mx2t3")

        m_name, base_url, parsed = _ambil_index_gigih(run_date, st)
        mirrors_used.add(m_name)

        for pk in butuh:
            rec = parsed[pk]
            off, length = int(rec["_offset"]), int(rec["_length"])
            b_start, b_end = off, off + length - 1
            raw_msg = None
            for round_i in range(3):
                for try_m, try_base in [(m_name, base_url)] + [x for x in MIRROR_TAHAP2_RESMI if x[0] != m_name]:
                    try_url = bangun_url_ecmwf_0p1_sfc(try_base, run_date, st, "grib2", run_cycle="00z")
                    try:
                        raw_msg, _hdr = _http_get_dengan_retry(
                            try_url, byte_range=(b_start, b_end), max_attempts=2, base_delay_s=0.8
                        )
                        mirrors_used.add(try_m)
                        break
                    except Exception:
                        continue
                if raw_msg is not None:
                    break
                time.sleep(2.5 * (round_i + 1))

            if raw_msg is None:
                raise RuntimeError(f"Gagal unduh GRIB Range {run_date} step={st}h param={pk}")

            bytes_total += len(raw_msg)
            v180 = _ekstrak_180_titik_dari_grib2(raw_msg, lats_180, lons_180)
            if pk == "tp" and st == 24:
                tp_24 = np.maximum(0.0, v180.astype(np.float64) * 1000.0).astype(np.float32)
            elif pk == "mx2t3" and 3 <= st <= 24:
                mx_steps[(st // 3) - 1] = v180 - np.float32(273.15)
            elif pk == "2t" and 0 <= st <= 21:
                t2_steps[st // 3] = v180 - np.float32(273.15)
            elif pk == "vsw_l1" and 0 <= st <= 21:
                sm_steps[st // 3] = v180

    with np.errstate(all="ignore"):
        tmax_mx2t3 = np.nanmax(mx_steps, axis=0)
        tmax_2t = np.nanmax(t2_steps, axis=0)
        sm_mean = np.nanmean(sm_steps, axis=0)
        sm_mean = np.where(sm_mean < 0.005, np.nan, sm_mean)

    obj = {
        "run_date": run_date,
        "bytes_unduh_range": int(bytes_total),
        "durasi_detik": round(time.perf_counter() - t0, 2),
        "mirror_terpakai": sorted(mirrors_used),
        "precip_mm": [None if not np.isfinite(x) else round(float(x), 4) for x in tp_24.tolist()],
        "tmax_mx2t3_c": [None if not np.isfinite(x) else round(float(x), 4) for x in tmax_mx2t3.tolist()],
        "tmax_2t_c": [None if not np.isfinite(x) else round(float(x), 4) for x in tmax_2t.tolist()],
        "sm_mean_m3m3": [None if not np.isfinite(x) else round(float(x), 5) for x in sm_mean.tolist()],
    }
    tulis_json_atomik(fp, obj)
    return obj


def jalankan_uji_kesetaraan_tahap2(data_dir: Path | None = None) -> Dict[str, Any]:
    t0 = time.perf_counter()
    dd = Path(data_dir) if data_dir else get_data_dir()
    sampel_path = dd / "kerawanan" / "k3b_kalibrasi_ifs" / "sampel_180_sel_berstrata.json"
    s180 = json.loads(sampel_path.read_text(encoding="utf-8"))
    daftar_sel = s180["sel"]
    lats_180 = np.array([float(s["lat"]) for s in daftar_sel], dtype=np.float64)
    lons_180 = np.array([float(s["lon"]) for s in daftar_sel], dtype=np.float64)
    pulau_sel = [str(s["pulau"]) for s in daftar_sel]

    base_dir = dd / "kerawanan" / "k3b_tahap2_kesetaraan"
    base_dir.mkdir(parents=True, exist_ok=True)
    tgl_23 = daftar_tanggal_subsampel_tahap2()

    # 1. Unduh Open-Meteo ecmwf_ifs 2026-10-21..2026-12-27 (hanya CUACA, ~900 call berbobot!)
    print("[K3b-Tahap2] Mengunduh Open-Meteo ecmwf_ifs 2026-10-21..2026-12-27 (hanya cuaca, 180 sel)...", flush=True)
    om_status = unduh_open_meteo_resumable(
        daftar_sel=daftar_sel,
        start_date="2026-10-21",
        end_date="2026-12-27",
        cache_dir=base_dir / "om_cache_tahap2",
        izin_2026_cuaca_saja=True,
        batch_size=10,
        target_calls_per_hour=2400.0,
        max_calls_sesi=2000.0,
    )
    if om_status["sisa_belum_diunduh"] > 0:
        raise RuntimeError(f"Unduhan Open-Meteo Tahap 2 belum lengkap: {om_status}")

    # 2. Unduh GRIB h=0 (0..24h, 27 pesan unik yang dipakai per hari) untuk 23 tanggal subsampel
    print(f"[K3b-Tahap2] Mengunduh GRIB 0,1 deg h=0 untuk {len(tgl_23)} tanggal subsampel (setiap hari ke-3)...", flush=True)
    grib_cache = base_dir / "grib_cache_h0"
    grib_per_tgl: Dict[str, Dict[str, Any]] = {}
    gagal_tgl: List[Dict[str, str]] = []
    tot_bytes_grib = 0

    for idx_d, tgl in enumerate(tgl_23, 1):
        try:
            g_obj = unduh_grib_h0_180_sel_satu_hari(tgl, lats_180, lons_180, grib_cache)
            grib_per_tgl[tgl] = g_obj
            tot_bytes_grib += int(g_obj["bytes_unduh_range"])
            print(f"[K3b-Tahap2]   [{idx_d:02d}/{len(tgl_23)}] {tgl} OK ({g_obj['bytes_unduh_range']/1e6:.2f} MB, {g_obj['durasi_detik']}s)", flush=True)
        except Exception as exc:
            gagal_tgl.append({"tanggal": tgl, "galat": str(exc)})
            print(f"[K3b-Tahap2]   [{idx_d:02d}/{len(tgl_23)}] {tgl} GAGAL: {exc}", flush=True)

    # Susun matriks pasangan (n_hari_ok, 180)
    tgl_ok = [t for t in tgl_23 if t in grib_per_tgl]
    n_d = len(tgl_ok)
    n_s = len(daftar_sel)

    om_prec = np.full((n_d, n_s), np.nan, dtype=np.float32)
    om_tmax = np.full((n_d, n_s), np.nan, dtype=np.float32)
    om_sm = np.full((n_d, n_s), np.nan, dtype=np.float32)

    for j, s in enumerate(daftar_sel):
        fp = base_dir / "om_cache_tahap2" / f"sel_{int(s['cell_idx'])}.json.gz"
        with gzip.open(fp, "rt", encoding="utf-8") as gz:
            obj = json.load(gz)
        hr = (obj.get("data") or {}).get("hourly") or {}
        ag = agregasi_harian_open_meteo_utc(
            hourly_time=hr.get("time") or [],
            hourly_precip=hr.get("precipitation") or [],
            hourly_t2m=hr.get("temperature_2m") or [],
            hourly_sm=hr.get("soil_moisture_0_to_7cm") or [],
            tanggal_target=tgl_ok,
        )
        om_prec[:, j] = ag["precip_sum_mm"]
        om_tmax[:, j] = ag["tmax_c"]
        om_sm[:, j] = ag["sm_mean_m3m3"]

    def _to_arr(key: str) -> np.ndarray:
        arr = np.full((n_d, n_s), np.nan, dtype=np.float32)
        for i, tgl in enumerate(tgl_ok):
            vals = grib_per_tgl[tgl][key]
            arr[i] = np.array([np.nan if v is None else float(v) for v in vals], dtype=np.float32)
        return arr

    gr_prec = _to_arr("precip_mm")
    gr_mx2t3 = _to_arr("tmax_mx2t3_c")
    gr_t2m = _to_arr("tmax_2t_c")
    gr_sm = _to_arr("sm_mean_m3m3")

    pasangan = {
        "precip_sum_mm": (gr_prec, om_prec),
        "tmax_grib_mx2t3_vs_om_tmax": (gr_mx2t3, om_tmax),
        "tmax_grib_2t_vs_om_tmax": (gr_t2m, om_tmax),
        "sm_mean_m3m3": (gr_sm, om_sm),
    }

    per_wilayah: Dict[str, Any] = {}
    for w_nama in ("gabungan_3_pulau",) + PULAU_URUTAN:
        if w_nama == "gabungan_3_pulau":
            cols = np.arange(n_s, dtype=np.int32)
        else:
            cols = np.array([j for j, pn in enumerate(pulau_sel) if pn == w_nama], dtype=np.int32)
        res_w: Dict[str, Any] = {}
        for p_key, (g_arr, o_arr) in pasangan.items():
            st = hitung_statistik_distribusi(g_arr[:, cols], o_arr[:, cols])
            res_w[p_key] = {**st, "bias_material": cek_bias_material(st)}
        per_wilayah[w_nama] = res_w

    hasil = {
        "dibuat_utc": datetime.now(timezone.utc).isoformat(),
        "catatan_anti_kebocoran": "HANYA CUACA 2026-10-21..2026-12-26 (tanpa hotspot 2026); murni diagnostik kesetaraan GRIB 0,1 deg vs Open-Meteo ecmwf_ifs.",
        "jumlah_tanggal_target": len(tgl_23),
        "jumlah_tanggal_berhasil": len(tgl_ok),
        "tanggal_gagal": gagal_tgl,
        "tanggal_berhasil": tgl_ok,
        "total_unduh_grib_range_mib": round(tot_bytes_grib / (1024 * 1024), 2),
        "status_unduh_open_meteo": om_status,
        "durasi_total_detik": round(time.perf_counter() - t0, 2),
        "perbandingan_per_wilayah": per_wilayah,
    }
    out_path = base_dir / "hasil_uji_kesetaraan_tahap2.json"
    tulis_json_atomik(out_path, hasil)
    man_path = base_dir / "manifest_sha256_tahap2.json"
    tulis_json_atomik(
        man_path,
        {
            "dibuat_utc": datetime.now(timezone.utc).isoformat(),
            "berkas": [{"nama": out_path.name, "path": str(out_path), "size_byte": out_path.stat().st_size, "sha256": hitung_sha256_berkas(out_path)}],
        },
    )
    return {"output_path": str(out_path), "sha256": hitung_sha256_berkas(out_path), "ringkasan_gabungan": per_wilayah["gabungan_3_pulau"], "durasi_detik": hasil["durasi_total_detik"]}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="K3b Butir 3: Uji Kesetaraan Tahap 2 (23 hari, h=0, 180 sel, cuaca saja).")
    parser.add_argument("--data-dir", type=Path, default=None)
    args = parser.parse_args(argv)
    res = jalankan_uji_kesetaraan_tahap2(args.data_dir)
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
