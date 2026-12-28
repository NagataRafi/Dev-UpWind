# -*- coding: utf-8 -*-
"""
Pembangun matriks harian kerawanan v2 (2018-12-01..2025-12-31, 11.484 sel darat 0,10 deg)
dan audit kualitas (QC) tahap K2a.

KETAT:
- HANYA periode pengembangan 2018-12-01..2025-12-31 (menolak tanggal > 2025-12-31).
- TIDAK menghitung indeks kerawanan, kelas, varian, bobot, atau metrik evaluasi (itu K2b).
- Keluaran .npz, QC JSON, dan manifes SHA-256 disimpan di luar git (`UPWIND_DATA_DIR`).
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import sys
import urllib.request
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline.config import get_data_dir
from pipeline.kerawanan import (
    agregasi_hotspot_harian_ke_grid,
    agregasi_jam_ke_harian_utc,
    bangun_grid_sel,
    hitung_defisit_dan_cdd,
    muat_konfigurasi_kerawanan,
    normalisasi_confidence_viirs,
)
from scripts.kerawanan_k2.grid_darat_v2 import (
    JUMLAH_SEL_DARAT_WAJIB,
    PULAU_URUTAN,
    TOTAL_SEL_DARAT_WAJIB,
    bangun_tabel_sel_darat_v2,
)
from scripts.kerawanan_k2.pengaman_k2a import (
    TANGGAL_MAKS_PENGEMBANGAN,
    TANGGAL_MIN_PENGEMBANGAN,
    daftar_tahun_bulan_pengembangan,
    daftar_tanggal_pengembangan,
    hitung_sha256_berkas,
    tulis_json_atomik,
    validasi_tanggal_pengembangan,
    verifikasi_primer_terkunci,
)
from scripts.kerawanan_k2.unduh_k2a import daftar_potongan_era5_sl_k2a

CONFIDENCE_LOLOS_RESMI = frozenset({"nominal", "high"})
RES_010 = Decimal("0.10")
HALF_010 = Decimal("0.05")


def petakan_koordinat_ke_pusat_010(val_deg: float) -> int:
    """
    Memetakan koordinat lintang/bujur hotspot ke pusat sel 0,10 deg (dikali 10 sebagai integer)
    dengan interval setengah terbuka [c - 0,05; c + 0,05) dan pecah seri ke arah +inf.
    """
    d = Decimal(f"{float(val_deg):.9f}")
    return int(math.floor((d + HALF_010) / RES_010))


def gabung_era5_sl_harian(
    era5_sl_dir: Path,
    tgl_list: Sequence[str],
    n_sel: int,
) -> Tuple[np.ndarray, Dict[str, Any]]:
    """
    Menggabungkan 8 potongan harian CDS ERA5 single-levels (`2018_12`, `2019`..`2025`),
    menutup hari terakhir tiap potongan (Y-12-31 untuk Y=2018..2024) dengan `batas_awal_00z_mm`
    potongan tahun berikut ((Y+1)-01-01T00:00Z). Hari dengan `jam_valid < 24` (termasuk
    `2025-12-31` karena `2026-01-01T00:00Z` terlarang di K2a) menjadi `NaN`.
    """
    for t in tgl_list:
        validasi_tanggal_pengembangan(t, konteks="gabung_era5_sl_harian")

    n_hari = len(tgl_list)
    tgl_to_idx = {t: i for i, t in enumerate(tgl_list)}
    sum_mm = np.full((n_hari, n_sel), np.nan, dtype=np.float64)
    jam_valid = np.zeros((n_hari, n_sel), dtype=np.int16)

    chunks = daftar_potongan_era5_sl_k2a()
    npz_dir = Path(era5_sl_dir) / "harian_chunk"
    batas_00z_map: Dict[str, np.ndarray] = {}
    manifes_chunk: List[Dict[str, Any]] = []

    for ch in chunks:
        fp = npz_dir / f"era5_sl_{ch['label']}.npz"
        if not fp.exists():
            raise FileNotFoundError(f"Potongan harian ERA5-SL belum ada: {fp}")
        manifes_chunk.append(
            {"file": str(fp), "size_byte": fp.stat().st_size, "sha256": hitung_sha256_berkas(fp)}
        )
        with np.load(fp) as d:
            t_arr = [str(x) for x in d["tanggal"].tolist()]
            p_arr = d["precip_sum_parsial_mm"].astype(np.float64)
            j_arr = d["jam_valid"].astype(np.int16)
            b_tgl = str(d["batas_awal_tanggal"].item())
            b_mm = d["batas_awal_00z_mm"].astype(np.float64)

        batas_00z_map[b_tgl] = b_mm
        for k, t_str in enumerate(t_arr):
            validasi_tanggal_pengembangan(t_str, konteks="gabung_era5_sl_harian:tanggal")
            di = tgl_to_idx[t_str]
            sum_mm[di] = p_arr[k]
            jam_valid[di] = j_arr[k]

    # Tutup setiap 31 Desember (2018..2024) memakai 00:00Z tanggal 1 Januari tahun berikutnya
    hari_ditutup_lintas_potongan: List[str] = []
    for y in range(2018, 2025):
        tgl_dec31 = f"{y:04d}-12-31"
        tgl_jan01 = f"{y + 1:04d}-01-01"
        if tgl_dec31 in tgl_to_idx and tgl_jan01 in batas_00z_map:
            di = tgl_to_idx[tgl_dec31]
            b_vals = batas_00z_map[tgl_jan01]
            ok = np.isfinite(b_vals) & np.isfinite(sum_mm[di])
            sum_mm[di] = np.where(ok, sum_mm[di] + b_vals, sum_mm[di])
            jam_valid[di] = np.where(ok, jam_valid[di] + 1, jam_valid[di])
            hari_ditutup_lintas_potongan.append(tgl_dec31)

    # Aturan ketat PRIMER: wajib 24/24 jam valid, kurang -> NaN
    hujan_mm = np.where((jam_valid == 24) & np.isfinite(sum_mm), sum_mm, np.nan).astype(np.float32)
    meta = {
        "hari_ditutup_lintas_potongan": hari_ditutup_lintas_potongan,
        "hari_kurang_24_jam": [tgl_list[i] for i in range(n_hari) if int(np.min(jam_valid[i])) < 24],
        "manifes_chunk": manifes_chunk,
    }
    return hujan_mm, meta


def gabung_era5_land_harian(
    era5_land_dir: Path,
    tgl_list: Sequence[str],
    n_sel: int,
) -> Tuple[np.ndarray, np.ndarray, Dict[str, Any]]:
    """Menggabungkan 85 berkas harian bulanan CDS ERA5-Land (`2018_12..2025_12`)."""
    for t in tgl_list:
        validasi_tanggal_pengembangan(t, konteks="gabung_era5_land_harian")

    n_hari = len(tgl_list)
    tgl_to_idx = {t: i for i, t in enumerate(tgl_list)}
    tmax_c = np.full((n_hari, n_sel), np.nan, dtype=np.float32)
    sm_mean = np.full((n_hari, n_sel), np.nan, dtype=np.float32)

    npz_dir = Path(era5_land_dir) / "harian_bulan"
    manifes_bulan: List[Dict[str, Any]] = []
    for y, m in daftar_tahun_bulan_pengembangan():
        fp = npz_dir / f"era5_land_{y:04d}_{m:02d}.npz"
        if not fp.exists():
            raise FileNotFoundError(f"Berkas harian ERA5-Land belum ada: {fp}")
        manifes_bulan.append(
            {"file": str(fp), "size_byte": fp.stat().st_size, "sha256": hitung_sha256_berkas(fp)}
        )
        with np.load(fp) as d:
            t_arr = [str(x) for x in d["tanggal"].tolist()]
            t2 = d["tmax_c"].astype(np.float32)
            sm = d["sm_mean_m3m3"].astype(np.float32)
        for k, t_str in enumerate(t_arr):
            validasi_tanggal_pengembangan(t_str, konteks="gabung_era5_land_harian:tanggal")
            di = tgl_to_idx[t_str]
            tmax_c[di] = t2[k]
            sm_mean[di] = sm[k]

    return tmax_c, sm_mean, {"jumlah_bulan": len(manifes_bulan), "manifes_bulan": manifes_bulan}


def agregasi_firms_csv_ke_matriks_harian(
    firms_dir: Path,
    grid_darat: Mapping[str, Any],
    tgl_list: Sequence[str],
) -> Tuple[np.ndarray, List[Dict[str, Any]], Dict[str, Any]]:
    """
    Membaca seluruh CSV `VIIRS_NOAA20_SP` (2018-12-01..2025-12-31), menolak keras setiap
    baris dengan `acq_date > 2025-12-31`, menyaring `confidence in {'nominal', 'high'}`
    (identik dengan kerawanan v1), mendeduplikasi deteksi identik pada tumpang tindih
    bbox Sumatra/Kalimantan, dan mengagregasi cacah harian ke 11.484 sel darat 0,10 deg.
    """
    for t in tgl_list:
        validasi_tanggal_pengembangan(t, konteks="agregasi_firms")

    n_hari = len(tgl_list)
    tgl_to_idx = {t: i for i, t in enumerate(tgl_list)}
    sel_lats = np.asarray(grid_darat["lat"], dtype=np.float64)
    sel_lons = np.asarray(grid_darat["lon"], dtype=np.float64)
    n_sel = int(sel_lats.size)

    # Peta cepat (round(lat*10), round(lon*10)) -> indeks sel darat (0..11483)
    sel_lookup: Dict[Tuple[int, int], int] = {
        (int(round(float(sel_lats[i]) * 10)), int(round(float(sel_lons[i]) * 10))): i for i in range(n_sel)
    }
    counts = np.zeros((n_hari, n_sel), dtype=np.int32)

    csv_files = sorted(Path(firms_dir).rglob("*.csv"))
    if not csv_files:
        raise FileNotFoundError(f"Tidak ada berkas CSV FIRMS di {firms_dir}")

    seen_dedup: set[Tuple[str, str, str, str, str]] = set()
    n_baris_mentah = 0
    n_duplikat_bbox = 0
    n_conf_low_dibuang = 0
    n_conf_lolos = 0
    n_di_sel_darat_3_pulau = 0
    n_di_luar_daratan_3_pulau = 0
    conf_dist: Dict[str, int] = {}

    # Simpan ringkas hotspot yang masuk kotak Riau/Kalteng v1 untuk cek silang & laju dasar 0,25 deg
    cfg_v1 = muat_konfigurasi_kerawanan()
    b_riau = cfg_v1["grid"]["wilayah"]["riau"]["bbox_firms"]
    b_kalteng = cfg_v1["grid"]["wilayah"]["kalteng"]["bbox_firms"]
    hotspots_v1_area: List[Dict[str, Any]] = []

    for fp in csv_files:
        with fp.open("r", encoding="utf-8", errors="replace") as f:
            for row in csv.DictReader(f):
                lat_s = str(row.get("latitude", "")).strip()
                lon_s = str(row.get("longitude", "")).strip()
                acq_s = str(row.get("acq_date", "")).strip()[:10]
                if not lat_s or not lon_s or not acq_s:
                    continue
                validasi_tanggal_pengembangan(acq_s, konteks="agregasi_firms:csv_row")
                n_baris_mentah += 1

                time_s = str(row.get("acq_time", "")).strip().zfill(4)
                sat_s = str(row.get("satellite", "")).strip()
                dedup_key = (acq_s, time_s, lat_s, lon_s, sat_s)
                if dedup_key in seen_dedup:
                    n_duplikat_bbox += 1
                    continue
                seen_dedup.add(dedup_key)

                conf = normalisasi_confidence_viirs(row.get("confidence"))
                conf_dist[conf] = conf_dist.get(conf, 0) + 1
                if conf not in CONFIDENCE_LOLOS_RESMI:
                    n_conf_low_dibuang += 1
                    continue
                n_conf_lolos += 1

                lat = float(lat_s)
                lon = float(lon_s)
                if (b_riau[0] <= lon <= b_riau[2] and b_riau[1] <= lat <= b_riau[3]) or (
                    b_kalteng[0] <= lon <= b_kalteng[2] and b_kalteng[1] <= lat <= b_kalteng[3]
                ):
                    hotspots_v1_area.append({"acq_date": acq_s, "lat": lat, "lon": lon, "confidence": conf})

                di = tgl_to_idx.get(acq_s)
                if di is None:
                    continue
                klat = petakan_koordinat_ke_pusat_010(lat)
                klon = petakan_koordinat_ke_pusat_010(lon)
                ci = sel_lookup.get((klat, klon))
                if ci is None:
                    n_di_luar_daratan_3_pulau += 1
                    continue
                counts[di, ci] += 1
                n_di_sel_darat_3_pulau += 1

    meta = {
        "jumlah_berkas_csv": len(csv_files),
        "baris_mentah_terbaca": n_baris_mentah,
        "duplikat_tumpang_tindih_bbox_dibuang": n_duplikat_bbox,
        "distribusi_confidence_unik": conf_dist,
        "filter_confidence_dipakai": sorted(CONFIDENCE_LOLOS_RESMI),
        "dibuang_confidence_low": n_conf_low_dibuang,
        "lolos_confidence_nominal_high": n_conf_lolos,
        "masuk_11484_sel_darat_3_pulau": n_di_sel_darat_3_pulau,
        "di_luar_daratan_3_pulau_id": n_di_luar_daratan_3_pulau,
    }
    return counts, hotspots_v1_area, meta


def _ringkas_kuantil(arr: np.ndarray) -> Dict[str, Optional[float]]:
    valid = arr[np.isfinite(arr)]
    if valid.size == 0:
        return {"n_valid": 0, "min": None, "p01": None, "p50": None, "p99": None, "max": None, "mean": None}
    q = np.quantile(valid, [0.01, 0.50, 0.99])
    return {
        "n_valid": int(valid.size),
        "min": round(float(np.min(valid)), 4),
        "p01": round(float(q[0]), 4),
        "p50": round(float(q[1]), 4),
        "p99": round(float(q[2]), 4),
        "max": round(float(np.max(valid)), 4),
        "mean": round(float(np.mean(valid)), 4),
    }


def _cek_silang_v1_riau_kalteng(
    hujan_mm: np.ndarray,
    hotspot_count: np.ndarray,
    hotspots_v1_area: Sequence[Mapping[str, Any]],
    grid_darat: Mapping[str, Any],
    tgl_list: Sequence[str],
) -> Dict[str, Any]:
    """
    Cek silang K2a terhadap kerawanan v1 (Riau & Kalteng):
    1. Laju sel-hari ber-api empiris pada kotak Riau & Kalteng v1 di 0,25 deg vs 0,10 deg
       untuk 2019-2022 dan 2023-2025 (mengisi penyimpangan K0 yang tertunda & membandingkan
       dengan angka terkunci v1 di config/kerawanan.json & hasil_backtest_kerawanan.json).
    2. Perbandingan sel-hari `hujan_14h_mm` dan `cdd_hari` pada 6 titik koinsiden Riau/Kalteng
       (2023-08 & 2024-08) antara matriks K2a (CDS ERA5 single-levels) dan Open-Meteo `models=era5`
       (sumber cuaca backtest v1).
    """
    cfg_v1 = muat_konfigurasi_kerawanan()
    tgl_to_idx = {t: i for i, t in enumerate(tgl_list)}

    # 1. Laju dasar empiris Riau & Kalteng pada 0,25 deg (kotak v1) vs 0,10 deg
    laju_v1_emp: Dict[str, Any] = {}
    for label_per, d_mulai, d_akhir in (
        ("2019_2022", "2019-01-01", "2022-12-31"),
        ("2023_2025", "2023-01-01", "2025-12-31"),
    ):
        sub_tgl = [t for t in tgl_list if d_mulai <= t <= d_akhir]
        sub_hp = [h for h in hotspots_v1_area if d_mulai <= str(h["acq_date"])[:10] <= d_akhir]
        laju_v1_emp[label_per] = {}
        for res in (0.25, 0.10):
            cfg_tmp = json.loads(json.dumps(cfg_v1))
            cfg_tmp["grid"]["resolusi_deg"] = res
            tot_pos = 0
            tot_sel_hari = 0
            per_w: Dict[str, Any] = {}
            for w in ("riau", "kalteng"):
                g_w = bangun_grid_sel(cfg_tmp, w)
                peta = agregasi_hotspot_harian_ke_grid(
                    hotspots=sub_hp,
                    grid_info=g_w,
                    confidence_lolos=cfg_v1["sensor_firms"]["confidence_lolos"],
                    tanggal_valid=sub_tgl,
                )
                n_sel_w = int(g_w["n_lat"] * g_w["n_lon"])
                pos_w = sum(int(np.sum(peta[t] > 0)) for t in sub_tgl)
                tot_w = n_sel_w * len(sub_tgl)
                tot_pos += pos_w
                tot_sel_hari += tot_w
                per_w[w] = {
                    "n_sel_kotak": n_sel_w,
                    "sel_hari_positif": pos_w,
                    "sel_hari_total": tot_w,
                    "fraksi_ber_api_kotak": round(pos_w / tot_w, 6) if tot_w > 0 else 0.0,
                }
            per_w["gabungan_riau_kalteng"] = {
                "sel_hari_positif": tot_pos,
                "sel_hari_total": tot_sel_hari,
                "fraksi_ber_api_kotak": round(tot_pos / tot_sel_hari, 6) if tot_sel_hari > 0 else 0.0,
            }
            laju_v1_emp[label_per][f"{res:.2f}"] = per_w

    # 2. Cek silang hujan_14h_mm & cdd_hari pada 6 titik koinsiden (3 Riau, 3 Kalteng)
    #    periode 2023-08-01..2023-08-31 dan 2024-08-01..2024-08-31 (dengan warm-up 14h sebelumnya)
    titik_cek = [
        ("riau", 0.5, 101.5),
        ("riau", 1.0, 102.0),
        ("riau", 0.0, 102.5),
        ("kalteng", -2.0, 113.5),
        ("kalteng", -2.5, 114.0),
        ("kalteng", -1.5, 114.5),
    ]
    sel_lats = np.asarray(grid_darat["lat"], dtype=np.float64)
    sel_lons = np.asarray(grid_darat["lon"], dtype=np.float64)
    sel_lookup = {
        (int(round(float(sel_lats[i]) * 10)), int(round(float(sel_lons[i]) * 10))): i for i in range(sel_lats.size)
    }

    pasangan_h14_k2: List[float] = []
    pasangan_h14_v1: List[float] = []
    pasangan_cdd_k2: List[float] = []
    pasangan_cdd_v1: List[float] = []
    sampel_baris: List[Dict[str, Any]] = []
    error_om: Optional[str] = None

    try:
        lats_s = ",".join(f"{lat:.4f}" for _, lat, _ in titik_cek)
        lons_s = ",".join(f"{lon:.4f}" for _, _, lon in titik_cek)
        for periode_lbl, s_dl, e_dl, s_eval, e_eval in (
            ("2023-08", "2023-07-15", "2023-08-31", "2023-08-01", "2023-08-31"),
            ("2024-08", "2024-07-15", "2024-08-31", "2024-08-01", "2024-08-31"),
        ):
            url = (
                f"{cfg_v1['api']['open_meteo_archive_url']}?latitude={lats_s}&longitude={lons_s}"
                f"&start_date={s_dl}&end_date={e_dl}&hourly=precipitation&models=era5&timezone=UTC"
            )
            req = urllib.request.Request(url, headers={"User-Agent": "Upwind-K2a-QC/1.0"})
            with urllib.request.urlopen(req, timeout=60) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
            if not isinstance(payload, list):
                payload = [payload]

            tgl_eval = [t for t in tgl_list if s_eval <= t <= e_eval]
            for (wil, lat, lon), rec in zip(titik_cek, payload):
                ci = sel_lookup.get((int(round(lat * 10)), int(round(lon * 10))))
                if ci is None:
                    continue
                hr = rec.get("hourly") or {}
                times = hr.get("time") or []
                p_hr = hr.get("precipitation") or []
                om_daily = agregasi_jam_ke_harian_utc(
                    times, p_hr, [None] * len(times), [None] * len(times), cfg_v1
                )
                om_p_map = {t: v["precip_sum_mm"] for t, v in om_daily.items()}
                k2_p_map = {
                    t: (float(hujan_mm[tgl_to_idx[t], ci]) if np.isfinite(hujan_mm[tgl_to_idx[t], ci]) else None)
                    for t in tgl_list
                    if s_dl <= t <= e_dl
                }
                for t in tgl_eval:
                    h14_k2, cdd_k2 = hitung_defisit_dan_cdd(k2_p_map, t, cfg_v1)
                    h14_v1, cdd_v1 = hitung_defisit_dan_cdd(om_p_map, t, cfg_v1)
                    if h14_k2 is not None and h14_v1 is not None:
                        pasangan_h14_k2.append(h14_k2)
                        pasangan_h14_v1.append(h14_v1)
                    if cdd_k2 is not None and cdd_v1 is not None:
                        pasangan_cdd_k2.append(float(cdd_k2))
                        pasangan_cdd_v1.append(float(cdd_v1))
                    if t.endswith("-15"):
                        sampel_baris.append(
                            {
                                "wilayah": wil,
                                "lat": lat,
                                "lon": lon,
                                "tanggal": t,
                                "hujan_14h_k2a_mm": round(h14_k2, 2) if h14_k2 is not None else None,
                                "hujan_14h_v1_om_mm": round(h14_v1, 2) if h14_v1 is not None else None,
                                "cdd_k2a": cdd_k2,
                                "cdd_v1_om": cdd_v1,
                                "hotspot_sel_010_k2a": int(hotspot_count[tgl_to_idx[t], ci]),
                            }
                        )
    except Exception as exc:
        error_om = str(exc)

    a_h14 = np.asarray(pasangan_h14_k2, dtype=np.float64)
    b_h14 = np.asarray(pasangan_h14_v1, dtype=np.float64)
    a_cdd = np.asarray(pasangan_cdd_k2, dtype=np.float64)
    b_cdd = np.asarray(pasangan_cdd_v1, dtype=np.float64)

    return {
        "laju_dasar_empiris_kotak_v1_riau_kalteng": laju_v1_emp,
        "rujukan_v1_terkunci": {
            "gabungan_2019_2022_025_darat_v1": 0.035843,
            "riau_2023_2025_025_darat_v1": 0.0274,
            "kalteng_2023_2025_025_darat_v1": 0.0429,
            "gabungan_2023_2025_025_darat_v1": 0.0372,
            "catatan": "Angka rujukan v1 mengeluarkan 50 sel laut (sm < 0,005) dari kotak bbox, sedangkan tabel empiris di atas mencakup seluruh kotak bbox (termasuk sel laut -> fraksi kotak sedikit lebih rendah dari fraksi darat saja).",
        },
        "cek_silang_hujan_14h_dan_cdd_vs_open_meteo_era5": {
            "error": error_om,
            "n_pasangan_sel_hari": int(a_h14.size),
            "hujan_14h_korelasi": round(float(np.corrcoef(a_h14, b_h14)[0, 1]), 4) if a_h14.size > 1 else None,
            "hujan_14h_bias_k2a_minus_v1_mm": round(float(np.mean(a_h14 - b_h14)), 3) if a_h14.size else None,
            "hujan_14h_mae_mm": round(float(np.mean(np.abs(a_h14 - b_h14))), 3) if a_h14.size else None,
            "cdd_korelasi": round(float(np.corrcoef(a_cdd, b_cdd)[0, 1]), 4) if a_cdd.size > 1 else None,
            "cdd_bias_k2a_minus_v1_hari": round(float(np.mean(a_cdd - b_cdd)), 3) if a_cdd.size else None,
            "cdd_mae_hari": round(float(np.mean(np.abs(a_cdd - b_cdd))), 3) if a_cdd.size else None,
            "cdd_fraksi_tepat_sama": round(float(np.mean(a_cdd == b_cdd)), 4) if a_cdd.size else None,
            "sampel_tengah_bulan": sampel_baris,
        },
    }


def bangun_matriks_dan_qc_k2a(data_dir: Path | None = None) -> Dict[str, Any]:
    verifikasi_primer_terkunci()
    dd = Path(data_dir) if data_dir else get_data_dir()
    out_dir = dd / "kerawanan" / "k2a_matriks"
    out_dir.mkdir(parents=True, exist_ok=True)

    grid_darat = bangun_tabel_sel_darat_v2(out_dir=out_dir)
    n_sel = int(grid_darat["total_sel"])
    assert n_sel == TOTAL_SEL_DARAT_WAJIB
    for p, wajib in JUMLAH_SEL_DARAT_WAJIB.items():
        assert int(grid_darat["per_pulau"][p]["jumlah_sel"]) == wajib

    tgl_list = daftar_tanggal_pengembangan(TANGGAL_MIN_PENGEMBANGAN, TANGGAL_MAKS_PENGEMBANGAN)
    n_hari = len(tgl_list)

    hujan_mm, meta_sl = gabung_era5_sl_harian(dd / "era5" / "k2a_era5_sl_tp", tgl_list, n_sel)
    tmax_c, sm_mean, meta_el = gabung_era5_land_harian(dd / "era5" / "k2a_era5_land_t2m_swvl1", tgl_list, n_sel)
    hotspot_count, hotspots_v1_area, meta_firms = agregasi_firms_csv_ke_matriks_harian(
        dd / "cache_firms" / "k2a_noaa20_sp", grid_darat, tgl_list
    )

    # Simpan matriks harian terkompresi (di luar git)
    matriks_path = out_dir / "matriks_harian_k2a_2018_2025.npz"
    tmp_m = matriks_path.with_suffix(".tmp.npz")
    np.savez_compressed(
        tmp_m,
        tanggal=np.asarray(tgl_list, dtype="U10"),
        pulau_id=grid_darat["pulau_id"],
        lat=grid_darat["lat"],
        lon=grid_darat["lon"],
        era5_lat=grid_darat["era5_lat"],
        era5_lon=grid_darat["era5_lon"],
        hujan_mm=hujan_mm,
        tmax_c=tmax_c,
        sm_mean_m3m3=sm_mean,
        hotspot_count=hotspot_count,
    )
    tmp_m.replace(matriks_path)
    matriks_sha = hitung_sha256_berkas(matriks_path)

    # ---- AUDIT KUALITAS (QC) — TANPA INDEKS, KELAS, VARIAN, ATAU METRIK ----
    pulau_id = grid_darat["pulau_id"]
    years = np.array([int(t[:4]) for t in tgl_list], dtype=np.int32)
    months = np.array([int(t[5:7]) for t in tgl_list], dtype=np.int32)
    mask_dev_2019_2025 = years >= 2019

    # 1. Fraksi nilai hilang per variabel & per tahun
    hilang_per_tahun: Dict[str, Dict[str, float]] = {}
    for label_y, mask_y in [("2018_warmup", years == 2018)] + [(str(y), years == y) for y in range(2019, 2026)] + [
        ("semua_2018_2025", np.ones(n_hari, dtype=bool))
    ]:
        hilang_per_tahun[label_y] = {
            "hujan_mm": round(float(np.mean(~np.isfinite(hujan_mm[mask_y]))), 6),
            "tmax_c": round(float(np.mean(~np.isfinite(tmax_c[mask_y]))), 6),
            "sm_mean_m3m3": round(float(np.mean(~np.isfinite(sm_mean[mask_y]))), 6),
        }

    # Sel air / pantai permanen (sm_mean_m3m3 selalu NaN atau tmax selalu NaN pada ERA5-Land)
    sel_sm_selalu_nan = np.all(~np.isfinite(sm_mean), axis=0)
    sel_tmax_selalu_nan = np.all(~np.isfinite(tmax_c), axis=0)
    sel_hujan_selalu_nan = np.all(~np.isfinite(hujan_mm), axis=0)

    # 2. Rentang nilai fisik & sel hilang per pulau
    fisik_per_pulau: Dict[str, Any] = {}
    for pid, p_name in enumerate(PULAU_URUTAN):
        pm = pulau_id == pid
        fisik_per_pulau[p_name] = {
            "jumlah_sel": int(np.sum(pm)),
            "sel_sm_selalu_nan_air_atau_pantai": int(np.sum(sel_sm_selalu_nan & pm)),
            "sel_tmax_selalu_nan_pantai": int(np.sum(sel_tmax_selalu_nan & pm)),
            "sel_hujan_selalu_nan": int(np.sum(sel_hujan_selalu_nan & pm)),
            "sel_hari_tmax_di_atas_40c": int(np.sum(tmax_c[:, pm] > 40.0)),
            "sel_hari_hujan_di_atas_250mm": int(np.sum(hujan_mm[:, pm] > 250.0)),
            "hujan_mm": _ringkas_kuantil(hujan_mm[:, pm]),
            "tmax_c": _ringkas_kuantil(tmax_c[:, pm]),
            "sm_mean_m3m3": _ringkas_kuantil(sm_mean[:, pm]),
        }

    # 3. Titik api per pulau-tahun & laju dasar empiris 0,10 deg vs 0,25 deg (3 pulau)
    # Buat pemetaan sel 0,10 deg -> sel induk unik 0,25 deg per pulau
    e5_lats = grid_darat["era5_lat"]
    e5_lons = grid_darat["era5_lon"]
    hotspot_per_pulau_tahun: Dict[str, Dict[str, Any]] = {}
    laju_dasar_3_pulau: Dict[str, Any] = {}

    for pid, p_name in enumerate(PULAU_URUTAN):
        pm = pulau_id == pid
        idx_p = np.nonzero(pm)[0]
        # Kelompokkan sel 0,10 ke sel induk unik 0,25
        parent_keys = [(float(e5_lats[i]), float(e5_lons[i])) for i in idx_p]
        unique_parents = sorted(set(parent_keys))
        parent_to_col = {k: j for j, k in enumerate(unique_parents)}
        col_map = np.array([parent_to_col[k] for k in parent_keys], dtype=np.int32)
        n_par = len(unique_parents)

        # Agregasi harian biner/cacah ke sel induk 0,25 deg
        hp_p_010 = hotspot_count[:, idx_p]
        hp_p_025 = np.zeros((n_hari, n_par), dtype=np.int32)
        for local_i, par_j in enumerate(col_map):
            hp_p_025[:, par_j] += hp_p_010[:, local_i]

        per_th: Dict[str, Any] = {}
        for lbl_y, mask_y in [("2018_12", years == 2018)] + [(str(y), years == y) for y in range(2019, 2026)]:
            sub_10 = hp_p_010[mask_y]
            sub_25 = hp_p_025[mask_y]
            per_th[lbl_y] = {
                "total_deteksi": int(np.sum(sub_10)),
                "sel_hari_ber_api_010": int(np.sum(sub_10 > 0)),
                "fraksi_ber_api_010": round(float(np.mean(sub_10 > 0)), 6),
                "sel_hari_ber_api_025": int(np.sum(sub_25 > 0)),
                "fraksi_ber_api_025": round(float(np.mean(sub_25 > 0)), 6),
            }
        hotspot_per_pulau_tahun[p_name] = per_th

        # Ringkas periode 2019-2025, 2019-2022, 2023-2025
        laju_dasar_3_pulau[p_name] = {}
        for lbl_r, mask_r in (
            ("2019_2025", (years >= 2019) & (years <= 2025)),
            ("2019_2022", (years >= 2019) & (years <= 2022)),
            ("2023_2025", (years >= 2023) & (years <= 2025)),
        ):
            r10 = float(np.mean(hp_p_010[mask_r] > 0))
            r25 = float(np.mean(hp_p_025[mask_r] > 0))
            laju_dasar_3_pulau[p_name][lbl_r] = {
                "n_sel_010": int(idx_p.size),
                "n_sel_induk_025": n_par,
                "fraksi_ber_api_010": round(r10, 6),
                "fraksi_ber_api_025": round(r25, 6),
                "rasio_010_per_025": round(r10 / r25, 4) if r25 > 0 else None,
            }

    # 4. Sebaran musiman per pulau (2019-2025: kemarau Jun-Okt vs basah Nov-Mei)
    mask_kemarau = mask_dev_2019_2025 & np.isin(months, [6, 7, 8, 9, 10])
    mask_basah = mask_dev_2019_2025 & np.isin(months, [11, 12, 1, 2, 3, 4, 5])
    musiman_per_pulau: Dict[str, Any] = {}
    for pid, p_name in enumerate(PULAU_URUTAN):
        pm = pulau_id == pid
        musiman_per_pulau[p_name] = {}
        for m_lbl, m_mask in (("kemarau_jun_okt", mask_kemarau), ("basah_nov_mei", mask_basah)):
            musiman_per_pulau[p_name][m_lbl] = {
                "n_hari": int(np.sum(m_mask)),
                "hujan_mean_mm": round(float(np.nanmean(hujan_mm[m_mask][:, pm])), 3),
                "tmax_mean_c": round(float(np.nanmean(tmax_c[m_mask][:, pm])), 3),
                "sm_mean_m3m3": round(float(np.nanmean(sm_mean[m_mask][:, pm])), 4),
                "total_deteksi_hotspot": int(np.sum(hotspot_count[m_mask][:, pm])),
                "fraksi_sel_hari_ber_api_010": round(float(np.mean(hotspot_count[m_mask][:, pm] > 0)), 6),
            }

    # 5. Cek silang Riau/Kalteng terhadap v1
    cek_v1 = _cek_silang_v1_riau_kalteng(hujan_mm, hotspot_count, hotspots_v1_area, grid_darat, tgl_list)

    qc = {
        "tahap": "K2a_MATRIKS_DAN_QC",
        "dibuat_utc": datetime.now(timezone.utc).isoformat(),
        "rentang_tanggal": f"{tgl_list[0]}..{tgl_list[-1]}",
        "jumlah_hari": n_hari,
        "jumlah_sel_total": n_sel,
        "jumlah_sel_per_pulau": {p: int(grid_darat["per_pulau"][p]["jumlah_sel"]) for p in PULAU_URUTAN},
        "matriks_npz": {
            "path": str(matriks_path),
            "ukuran_byte": matriks_path.stat().st_size,
            "ukuran_mb": round(matriks_path.stat().st_size / (1024**2), 3),
            "sha256": matriks_sha,
        },
        "catatan_batas_2025_12_31_era5_sl": {
            "hari_kurang_24_jam": meta_sl["hari_kurang_24_jam"],
            "alasan": "Sesuai aturan keras K2a (dilarang mengunduh/membaca tanggal >= 2026-01-01), langkah 2026-01-01T00:00Z tidak diunduh sehingga 2025-12-31 memiliki 23/24 jam pada ERA5 single-levels dan ditetapkan sebagai NaN/null sesuai syarat 24/24 jam PRIMER.",
        },
        "fraksi_nilai_hilang_per_tahun": hilang_per_tahun,
        "ringkasan_fisik_per_pulau": fisik_per_pulau,
        "ringkasan_firms_agregasi": meta_firms,
        "hotspot_per_pulau_tahun": hotspot_per_pulau_tahun,
        "laju_dasar_empiris_3_pulau_010_vs_025": laju_dasar_3_pulau,
        "sebaran_musiman_2019_2025": musiman_per_pulau,
        "cek_silang_v1_riau_kalteng": cek_v1,
    }

    qc_path = out_dir / "qc_matriks_k2a.json"
    tulis_json_atomik(qc_path, qc)

    # Manifes SHA-256 komprehensif (berkas matriks + grid + QC + potongan harian)
    manifes = {
        "dibuat_utc": datetime.now(timezone.utc).isoformat(),
        "berkas_utama": [
            {"nama": "matriks_harian_k2a_2018_2025.npz", "path": str(matriks_path), "size_byte": matriks_path.stat().st_size, "sha256": matriks_sha},
            {"nama": "grid_sel_darat_v2.npz", "path": grid_darat["npz_path"], "size_byte": Path(grid_darat["npz_path"]).stat().st_size, "sha256": hitung_sha256_berkas(Path(grid_darat["npz_path"]))},
            {"nama": "qc_matriks_k2a.json", "path": str(qc_path), "size_byte": qc_path.stat().st_size, "sha256": hitung_sha256_berkas(qc_path)},
        ],
        "potongan_era5_sl": meta_sl["manifes_chunk"],
        "potongan_era5_land": meta_el["manifes_bulan"],
    }
    manifes_path = out_dir / "manifest_sha256_k2a.json"
    tulis_json_atomik(manifes_path, manifes)
    qc["manifest_sha256_path"] = str(manifes_path)
    return qc


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Bangun matriks harian K2a dan jalankan audit QC (tanpa evaluasi).")
    parser.add_argument("--data-dir", type=Path, default=None)
    args = parser.parse_args(argv)
    qc = bangun_matriks_dan_qc_k2a(args.data_dir)
    print(json.dumps(qc, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
