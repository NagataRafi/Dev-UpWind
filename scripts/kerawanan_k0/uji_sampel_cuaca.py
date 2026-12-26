# -*- coding: utf-8 -*-
"""
K0c-bias & K0d: Uji sampel kecil cuaca (1 bulan x 1 wilayah kecil 25 sel darat 0,1 deg)
tanpa kunci API menggunakan Open-Meteo (Archive ERA5-Land, Archive ERA5, dan Historical
Forecast ECMWF IFS 9 km) untuk mengukur:
1. Waktu unduh, ukuran byte mentah & terkompresi, serta waktu olah harian UTC.
2. Bias antar-sumber antara data latih (ERA5-Land 0,1 deg) vs prakiraan operasional
   (ECMWF IFS 9 km) dan perbandingan terhadap ERA5 0,25 deg.
3. Ekstrapolasi kebutuhan ruang disk, jumlah panggilan API, dan waktu unduh penuh
   (2015-2026 & 2019-2026) untuk 3 pulau terhadap anggaran disk <= 40 GiB.

Keluaran mentah disimpan di `<UPWIND_DATA_DIR>/kerawanan/sampel_k0/` (di luar git).
"""

from __future__ import annotations

import argparse
import gzip
import json
import math
import sys
import time
import urllib.request
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np
from scipy.stats import ks_2samp

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline.config import get_data_dir
from pipeline.kerawanan import agregasi_jam_ke_harian_utc, hitung_defisit_dan_cdd, muat_konfigurasi_kerawanan

# Sub-wilayah kecil daratan gambut/dataran rendah Kalimantan Tengah (5 x 5 = 25 sel @ 0,1 deg)
SAMPEL_LATS: Tuple[float, ...] = (-2.6, -2.5, -2.4, -2.3, -2.2)
SAMPEL_LONS: Tuple[float, ...] = (113.8, 113.9, 114.0, 114.1, 114.2)
SAMPEL_COORDS: List[Tuple[float, float]] = [(lat, lon) for lat in SAMPEL_LATS for lon in SAMPEL_LONS]

VARS_HOURLY = ("precipitation", "temperature_2m", "soil_moisture_0_to_7cm")


def _ambil_open_meteo_terukur(
    coords: Sequence[Tuple[float, float]],
    url_base: str,
    start_date: str,
    end_date: str,
    model: str,
    opener: Optional[Callable[..., Any]] = None,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    lats_s = ",".join(f"{lat:.4f}" for lat, _ in coords)
    lons_s = ",".join(f"{lon:.4f}" for _, lon in coords)
    vars_s = ",".join(VARS_HOURLY)
    url = (
        f"{url_base}?latitude={lats_s}&longitude={lons_s}"
        f"&start_date={start_date}&end_date={end_date}"
        f"&hourly={vars_s}&models={model}&timezone=UTC"
    )
    req = urllib.request.Request(url, headers={"User-Agent": "Upwind-Kerawanan-K0/1.0"})
    open_fn = opener or urllib.request.urlopen

    t0 = time.perf_counter()
    with open_fn(req, timeout=90) as resp:
        raw_bytes = resp.read()
    t1 = time.perf_counter()

    gz_bytes = gzip.compress(raw_bytes, compresslevel=6)
    payload = json.loads(raw_bytes.decode("utf-8"))
    if not isinstance(payload, list):
        payload = [payload]

    metrik = {
        "model": model,
        "url_base": url_base,
        "n_sel": len(coords),
        "start_date": start_date,
        "end_date": end_date,
        "waktu_unduh_detik": round(t1 - t0, 4),
        "ukuran_json_byte": len(raw_bytes),
        "ukuran_gzip_byte": len(gz_bytes),
        "kecepatan_unduh_kbps": round((len(raw_bytes) / 1024.0) / max(t1 - t0, 1e-6), 2),
    }
    return payload, metrik


def olah_payload_ke_harian_dan_14h(
    payloads: Sequence[Mapping[str, Any]],
    cfg: Mapping[str, Any],
    tgl_eval_mulai: str,
    tgl_eval_akhir: str,
) -> Tuple[Dict[int, Dict[str, Dict[str, Optional[float]]]], float]:
    t0 = time.perf_counter()
    d0 = date.fromisoformat(tgl_eval_mulai)
    d1 = date.fromisoformat(tgl_eval_akhir)
    tgl_list = [(d0 + timedelta(days=k)).isoformat() for k in range((d1 - d0).days + 1)]

    hasil: Dict[int, Dict[str, Dict[str, Optional[float]]]] = {}
    for idx, r in enumerate(payloads):
        hr = r.get("hourly") or {}
        harian = agregasi_jam_ke_harian_utc(
            times_iso_utc=hr.get("time") or [],
            precip_mm=hr.get("precipitation") or [],
            temp_c=hr.get("temperature_2m") or [],
            sm_m3m3=hr.get("soil_moisture_0_to_7cm") or [],
            cfg=cfg,
        )
        precip_map = {t: v["precip_sum_mm"] for t, v in harian.items()}
        per_tgl: Dict[str, Dict[str, Optional[float]]] = {}
        for t in tgl_list:
            row = harian.get(t, {"precip_sum_mm": None, "tmax_c": None, "sm_mean_m3m3": None})
            h14, cdd = hitung_defisit_dan_cdd(precip_map, t, cfg)
            per_tgl[t] = {
                "precip_sum_mm": row["precip_sum_mm"],
                "hujan_14h_mm": h14,
                "cdd_hari": float(cdd) if cdd is not None else None,
                "tmax_c": row["tmax_c"],
                "sm_mean_m3m3": row["sm_mean_m3m3"],
            }
        hasil[idx] = per_tgl
    t1 = time.perf_counter()
    return hasil, round(t1 - t0, 4)


def hitung_bias_pasangan(
    acuan: Mapping[int, Mapping[str, Mapping[str, Optional[float]]]],
    sumber: Mapping[int, Mapping[str, Mapping[str, Optional[float]]]],
) -> Dict[str, Dict[str, Any]]:
    variabel = ("precip_sum_mm", "hujan_14h_mm", "cdd_hari", "tmax_c", "sm_mean_m3m3")
    out: Dict[str, Dict[str, Any]] = {}
    for var in variabel:
        a_vals: List[float] = []
        s_vals: List[float] = []
        n_null_acuan = 0
        n_null_sumber = 0
        for idx, per_tgl in acuan.items():
            for tgl, row_a in per_tgl.items():
                va = row_a.get(var)
                vs = sumber.get(idx, {}).get(tgl, {}).get(var)
                if va is None:
                    n_null_acuan += 1
                if vs is None:
                    n_null_sumber += 1
                if va is not None and vs is not None and math.isfinite(va) and math.isfinite(vs):
                    a_vals.append(float(va))
                    s_vals.append(float(vs))
        if not a_vals:
            out[var] = {"n": 0, "n_null_acuan": n_null_acuan, "n_null_sumber": n_null_sumber}
            continue
        a_arr = np.asarray(a_vals, dtype=np.float64)
        s_arr = np.asarray(s_vals, dtype=np.float64)
        diff = s_arr - a_arr
        std_a = float(np.std(a_arr, ddof=1)) if a_arr.size > 1 else 0.0
        std_s = float(np.std(s_arr, ddof=1)) if s_arr.size > 1 else 0.0
        bias = float(np.mean(diff))
        mae = float(np.mean(np.abs(diff)))
        ks = float(ks_2samp(a_arr, s_arr).statistic) if a_arr.size >= 2 else 0.0
        out[var] = {
            "n": int(a_arr.size),
            "n_null_acuan": n_null_acuan,
            "n_null_sumber": n_null_sumber,
            "mean_acuan": round(float(np.mean(a_arr)), 5),
            "mean_sumber": round(float(np.mean(s_arr)), 5),
            "std_acuan": round(std_a, 5),
            "std_sumber": round(std_s, 5),
            "bias_sumber_minus_acuan": round(bias, 5),
            "mae": round(mae, 5),
            "abs_bias_per_std_acuan": round(abs(bias) / std_a, 4) if std_a > 0 else None,
            "rasio_std": round(std_s / std_a, 4) if std_a > 0 else None,
            "ks_stat": round(ks, 4),
        }
    return out


def estimasi_skala_penuh(
    sel_darat_per_res: Mapping[str, int],
    sel_bbox_per_res: Mapping[str, int],
    metrik_om_era5_land: Mapping[str, Any],
    hari_per_rentang: Mapping[str, int],
) -> Dict[str, Any]:
    """
    Mengekstrapolasi kebutuhan ruang disk dan panggilan API untuk 3 pulau berdasarkan:
    - Sampel terukur Open-Meteo (byte per sel-hari)
    - Struktur biner kompak harian float32 (3 variabel x 4 byte = 12 byte/sel-hari, ~6 byte/sel-hari terkompresi)
    - Struktur NetCDF-4 CDS ERA5-Land per jam (3 variabel x 24 jam x 2 byte int16 packed x rasio kompresi ~0,45 pada bbox 3 pulau)
    """
    n_sel_sampel = int(metrik_om_era5_land["n_sel"])
    # Sampel mengambil 45 hari (14 hari warm-up + 31 hari bulan target)
    d0 = date.fromisoformat(metrik_om_era5_land["start_date"])
    d1 = date.fromisoformat(metrik_om_era5_land["end_date"])
    n_hari_sampel = (d1 - d0).days + 1
    byte_json_per_sel_hari = metrik_om_era5_land["ukuran_json_byte"] / (n_sel_sampel * n_hari_sampel)
    byte_gz_per_sel_hari = metrik_om_era5_land["ukuran_gzip_byte"] / (n_sel_sampel * n_hari_sampel)
    detik_per_sel_hari = metrik_om_era5_land["waktu_unduh_detik"] / (n_sel_sampel * n_hari_sampel)

    out: Dict[str, Any] = {
        "basis_sampel_terukur": {
            "n_sel_sampel": n_sel_sampel,
            "n_hari_sampel": n_hari_sampel,
            "byte_json_per_sel_hari": round(byte_json_per_sel_hari, 2),
            "byte_gz_per_sel_hari": round(byte_gz_per_sel_hari, 2),
            "detik_unduh_per_sel_hari": round(detik_per_sel_hari, 6),
        },
        "skenario": {},
    }

    for tag_rentang, n_hari in hari_per_rentang.items():
        n_tahun = n_hari / 365.25
        n_bulan = int(round(n_tahun * 12))
        per_res: Dict[str, Any] = {}
        for res_k, n_darat in sel_darat_per_res.items():
            n_bbox = sel_bbox_per_res[res_k]
            # 1) Panggilan berbobot Open-Meteo Archive (aturan resmi: 1 call per lokasi per 14 hari bila <=10 variabel)
            om_weighted_calls = int(math.ceil(n_darat * (n_hari / 14.0)))
            om_hari_kuota_10k = round(om_weighted_calls / 10000.0, 2)
            # 2) Ukuran biner harian terolah (float32 x 3 var = 12 B/sel-hari tak terkompresi)
            harian_npz_gib = (n_darat * n_hari * 12.0) / (1024**3)
            # 3) Ukuran JSON gzip bila seluruh per-jam Open-Meteo disimpan mentah
            om_hourly_gz_gib = (n_darat * n_hari * byte_gz_per_sel_hari) / (1024**3)
            # 4) Ukuran CDS NetCDF-4 per jam (3 bbox pulau, 3 var x 24 jam x 2 B int16 packed x 0,5 kompresi deflate)
            cds_nc_hourly_gib = (n_bbox * n_hari * 24.0 * 3.0 * 2.0 * 0.50) / (1024**3)
            cds_nc_uncompressed_gib = (n_bbox * n_hari * 24.0 * 3.0 * 4.0) / (1024**3)
            # 5) Jumlah request CDS bulanan (3 bbox pulau x n_bulan, atau 3 pulau x n_tahun bila 1-3 bln/req)
            cds_req_bulanan = 3 * n_bulan
            per_res[res_k] = {
                "sel_darat": n_darat,
                "sel_bbox_total": n_bbox,
                "open_meteo_weighted_calls": om_weighted_calls,
                "open_meteo_hari_pada_10k_per_hari": om_hari_kuota_10k,
                "simpan_harian_float32_gib": round(harian_npz_gib, 3),
                "simpan_hourly_om_gzip_gib": round(om_hourly_gz_gib, 3),
                "cds_nc_hourly_estimasi_kompres_gib": round(cds_nc_hourly_gib, 2),
                "cds_nc_hourly_tanpa_kompres_f32_gib": round(cds_nc_uncompressed_gib, 2),
                "cds_request_bulanan_3_pulau": cds_req_bulanan,
                "mode_streaming_puncak_disk_gib": round(harian_npz_gib + (cds_nc_hourly_gib / max(n_bulan, 1)) * 3, 3),
            }
        out["skenario"][tag_rentang] = {"n_hari": n_hari, "n_bulan_perkiraan": n_bulan, "per_resolusi": per_res}
    return out


def jalankan_uji_sampel(
    grid_json_path: Path,
    out_dir: Path,
    bulan_mulai: str = "2024-08-01",
    bulan_akhir: str = "2024-08-31",
) -> Dict[str, Any]:
    cfg = muat_konfigurasi_kerawanan()
    # Tambah 13 hari sebelumnya agar jendela 14 hari hujan lengkap untuk 1..31 bulan target
    d_start_fetch = (date.fromisoformat(bulan_mulai) - timedelta(days=13)).isoformat()

    out_dir.mkdir(parents=True, exist_ok=True)
    archive_url = cfg["api"]["open_meteo_archive_url"]
    hf_url = cfg["api"]["open_meteo_historical_forecast_url"]

    p_e5l, m_e5l = _ambil_open_meteo_terukur(SAMPEL_COORDS, archive_url, d_start_fetch, bulan_akhir, "era5_land")
    time.sleep(0.5)
    p_e5, m_e5 = _ambil_open_meteo_terukur(SAMPEL_COORDS, archive_url, d_start_fetch, bulan_akhir, "era5")
    time.sleep(0.5)
    p_ifs, m_ifs = _ambil_open_meteo_terukur(SAMPEL_COORDS, hf_url, d_start_fetch, bulan_akhir, "ecmwf_ifs")

    h_e5l, t_proc_e5l = olah_payload_ke_harian_dan_14h(p_e5l, cfg, bulan_mulai, bulan_akhir)
    h_e5, t_proc_e5 = olah_payload_ke_harian_dan_14h(p_e5, cfg, bulan_mulai, bulan_akhir)
    h_ifs, t_proc_ifs = olah_payload_ke_harian_dan_14h(p_ifs, cfg, bulan_mulai, bulan_akhir)

    m_e5l["waktu_olah_detik"] = t_proc_e5l
    m_e5["waktu_olah_detik"] = t_proc_e5
    m_ifs["waktu_olah_detik"] = t_proc_ifs

    bias_ifs_vs_e5l = hitung_bias_pasangan(h_e5l, h_ifs)
    bias_ifs_vs_e5 = hitung_bias_pasangan(h_e5, h_ifs)
    bias_e5l_vs_e5 = hitung_bias_pasangan(h_e5, h_e5l)

    ekstrapolasi: Dict[str, Any] = {}
    if grid_json_path.exists():
        gdata = json.loads(grid_json_path.read_text(encoding="utf-8"))
        sel_darat = {k: v["sel_darat"] for k, v in gdata["total_3_pulau"].items()}
        sel_bbox = {k: v["sel_bbox_total"] for k, v in gdata["total_3_pulau"].items()}
        # Hitung hari eksak 2015-01-01..2026-11-30 dan 2019-01-01..2026-11-30 (+31 hari warm-up)
        n_2015_2026 = (date(2026, 11, 30) - date(2015, 1, 1)).days + 1
        n_2019_2026 = (date(2026, 11, 30) - date(2018, 12, 1)).days + 1
        ekstrapolasi = estimasi_skala_penuh(
            sel_darat_per_res=sel_darat,
            sel_bbox_per_res=sel_bbox,
            metrik_om_era5_land=m_e5l,
            hari_per_rentang={
                "2015-01-01..2026-11-30": n_2015_2026,
                "2018-12-01..2026-11-30": n_2019_2026,
            },
        )

    hasil = {
        "wilayah_sampel": "Sub-kotak 5x5 sel darat (0,1 deg) Kalimantan Tengah (-2.6..-2.2, 113.8..114.2)",
        "periode_fetch": f"{d_start_fetch}..{bulan_akhir}",
        "periode_evaluasi": f"{bulan_mulai}..{bulan_akhir}",
        "metrik_unduh_dan_olah": {
            "open_meteo_era5_land": m_e5l,
            "open_meteo_era5": m_e5,
            "open_meteo_ecmwf_ifs_hf": m_ifs,
        },
        "bias_ecmwf_ifs_vs_era5_land": bias_ifs_vs_e5l,
        "bias_ecmwf_ifs_vs_era5": bias_ifs_vs_e5,
        "bias_era5_land_vs_era5": bias_e5l_vs_e5,
        "ekstrapolasi_3_pulau": ekstrapolasi,
    }
    out_file = out_dir / "hasil_uji_sampel_cuaca.json"
    out_file.write_text(json.dumps(hasil, indent=2, ensure_ascii=False), encoding="utf-8")
    return hasil


def main(argv: Sequence[str] | None = None) -> int:
    data_dir = get_data_dir()
    parser = argparse.ArgumentParser(description="Uji sampel cuaca kecil K0c/K0d tanpa kunci API.")
    parser.add_argument("--grid-json", type=Path, default=data_dir / "kerawanan" / "k0_grid_3_pulau.json")
    parser.add_argument("--out-dir", type=Path, default=data_dir / "kerawanan" / "sampel_k0")
    parser.add_argument("--mulai", default="2024-08-01")
    parser.add_argument("--akhir", default="2024-08-31")
    args = parser.parse_args(argv)
    hasil = jalankan_uji_sampel(args.grid_json, args.out_dir, args.mulai, args.akhir)
    print(json.dumps(hasil, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
