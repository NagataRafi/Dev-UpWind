# -*- coding: utf-8 -*-
"""
Tahap K3b Butir 2 — Sampel Berstrata 180 Sel Unik, Unduhan Resumable Open-Meteo
Historical Forecast (ecmwf_ifs, 2022-2025), Kalibrasi Kuantil 41 Simpul, & Validasi LOYO 4 Lipatan.

Mengikuti SEKUNDER A-SEC-002 & A-SEC-004:
- 60 sel darat 0,10 deg per pulau (180 sel total), berstrata dan wajib menempati
  60 sel induk ERA5 0,25 deg UNIK per pulau (180 sel induk unik) dengan seed tetap.
- Sumber IFS historis: Open-Meteo Historical Forecast API (`models=ecmwf_ifs`, 9 km),
  periode ketat 2022-01-01..2025-12-31 (0 data >= 2026-01-01; anti-kebocoran aktif).
- Throttle jauh di bawah batas Free API (<= 5.000/jam, <= 600/menit; target <= 2.400/jam),
  resumable dengan cache lokal per sel, menghormati batas harian 10.000 call (berhenti bersih
  pada batas harian atau HTTP 429; tidak mengakali kuota).
- Acuan: hujan (hujan_14h_mm, precip_sum_mm, cdd_hari) terhadap CDS ERA5 0,25 deg (matriks K2a);
  suhu maks (suhu_maks_c) dan kelembapan tanah (soil_moisture_0_7cm_m3m3) terhadap CDS ERA5-Land 0,10 deg.
- Pemetaan kuantil monoton 41 simpul (0,00; 0,025; ...; 1,00) per (pulau, variabel) tanpa ekstrapolasi.
- Validasi LOYO 4 lipatan (2022..2025): lulus hanya bila menurunkan KS dan |bias|/std OOS pada >= 3/4 tahun
  serta tidak menurunkan PR-AUC indeks > 0,005; variabel yang gagal ditandai TIDAK_DIKALIBRASI.
"""

from __future__ import annotations

import argparse
import gzip
import json
import math
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np
from scipy.stats import ks_2samp

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from eval.backtest_kerawanan import hitung_pr_auc
from pipeline.config import get_data_dir
from scripts.kerawanan_k0.pemetaan_grid_era5 import petakan_sel_010_ke_era5_025
from scripts.kerawanan_k2.fitur_dan_varian_k2b import (
    KOMPONEN_DIBALIK,
    bangun_fitur_mentah_k2b,
    hitung_hujan_14h_dan_cdd_matriks,
    terapkan_norm_5_fitur,
)
from scripts.kerawanan_k2.grid_darat_v2 import PULAU_URUTAN
from scripts.kerawanan_k2.pengaman_k2a import (
    hitung_sha256_berkas,
    tulis_json_atomik,
    validasi_tanggal_pengembangan,
)

SEED_SAMPEL_180 = 20261228
N_SEL_PER_PULAU = 60
N_SIMPUL_KUANTIL = 41
SIMPUL_PROBABILITAS = np.linspace(0.0, 1.0, N_SIMPUL_KUANTIL, dtype=np.float64)

OM_HIST_FORECAST_URL = "https://historical-forecast-api.open-meteo.com/v1/forecast"
USER_AGENT = "Upwind-K3b-KalibrasiIFS/1.0 (non-commercial research; CC-BY-4.0)"

VARIABEL_KALIBRASI_URUTAN: Tuple[str, ...] = (
    "hujan_14h_mm",
    "precip_sum_mm",
    "cdd_hari",
    "suhu_maks_c",
    "soil_moisture_0_7cm_m3m3",
)

ACUAN_PER_VARIABEL: Dict[str, str] = {
    "hujan_14h_mm": "CDS_ERA5_0.25deg",
    "precip_sum_mm": "CDS_ERA5_0.25deg",
    "cdd_hari": "CDS_ERA5_0.25deg",
    "suhu_maks_c": "CDS_ERA5_Land_0.10deg",
    "soil_moisture_0_7cm_m3m3": "CDS_ERA5_Land_0.10deg",
}


def pilih_180_sel_berstrata(
    matriks: Mapping[str, np.ndarray],
    n_per_pulau: int = N_SEL_PER_PULAU,
    seed: int = SEED_SAMPEL_180,
) -> Dict[str, Any]:
    """
    Memilih tepat `n_per_pulau` (60) sel darat 0,10 deg per pulau (180 total) secara deterministik:
    - Hanya sel valid permanen (bukan 179 sel pantai/air NaN).
    - Setiap sel menempati sel induk ERA5 0,25 deg yang UNIK (`<= 1` sel/induk 0,25 deg).
    - Berstrata menurut 4 strata (aktivitas api 2019-2025 & iklim hujan: 0-api kering, 0-api basah,
      api sedang, api tinggi) agar spektrum kering-basah & rawan api terwakili seimbang.
    """
    tgl = [str(x) for x in matriks["tanggal"].tolist()]
    years = np.array([int(t[:4]) for t in tgl], dtype=np.int32)
    m_dev = (years >= 2019) & (years <= 2025)

    pid = matriks["pulau_id"]
    lat = matriks["lat"]
    lon = matriks["lon"]
    sm = matriks["sm_mean_m3m3"]
    tmax = matriks["tmax_c"]
    hujan = matriks["hujan_mm"]
    hp = matriks["hotspot_count"]

    sel_valid = np.any(np.isfinite(sm), axis=0) & np.any(np.isfinite(tmax), axis=0)
    rng = np.random.default_rng(int(seed))

    daftar_terpilih: List[Dict[str, Any]] = []
    ringkas_pulau: Dict[str, Any] = {}

    for p_idx, p_name in enumerate(PULAU_URUTAN):
        sel_p = np.nonzero(sel_valid & (pid == p_idx))[0]
        # Kelompokkan sel 0,10 deg berdasarkan sel induk ERA5 0,25 deg
        per_induk: Dict[Tuple[float, float], List[int]] = {}
        for c_i in sel_p.tolist():
            induk = petakan_sel_010_ke_era5_025(float(lat[c_i]), float(lon[c_i]))
            per_induk.setdefault(induk, []).append(c_i)

        if len(per_induk) < n_per_pulau:
            raise ValueError(f"Sel induk ERA5 0,25 deg unik di {p_name} ({len(per_induk)}) < {n_per_pulau}")

        # Untuk tiap sel induk, pilih 1 kandidat 0,10 deg terdekat ke pusat 0,25 deg (tie-break: indeks terkecil)
        kandidat: List[Dict[str, Any]] = []
        for induk_key in sorted(per_induk.keys()):
            c_list = per_induk[induk_key]
            c_best = min(
                c_list,
                key=lambda ci: ((float(lat[ci]) - induk_key[0]) ** 2 + (float(lon[ci]) - induk_key[1]) ** 2, ci),
            )
            hp_tot = int(np.sum(hp[m_dev, c_best]))
            huj_mean = float(np.nanmean(hujan[m_dev, c_best]))
            kandidat.append(
                {
                    "cell_idx": int(c_best),
                    "pulau": p_name,
                    "pulau_id": int(p_idx),
                    "lat": round(float(lat[c_best]), 4),
                    "lon": round(float(lon[c_best]), 4),
                    "era5_induk_lat": round(float(induk_key[0]), 4),
                    "era5_induk_lon": round(float(induk_key[1]), 4),
                    "hotspot_total_2019_2025": hp_tot,
                    "hujan_mean_mm_hari_2019_2025": round(huj_mean, 3),
                }
            )

        # Stratifikasi 4 kuota (15 per strata = 60):
        # - S0: tanpa/sangat rendah api & lebih kering (bawah median hujan)
        # - S1: tanpa/sangat rendah api & lebih basah (atas median hujan)
        # - S2: api aktif sedang (bawah median aktif)
        # - S3: api aktif tinggi (atas median aktif)
        aktif = [k for k in kandidat if k["hotspot_total_2019_2025"] > 0]
        nol_api = [k for k in kandidat if k["hotspot_total_2019_2025"] == 0]
        med_hp = float(np.median([k["hotspot_total_2019_2025"] for k in aktif])) if aktif else 1.0
        med_huj = float(np.median([k["hujan_mean_mm_hari_2019_2025"] for k in nol_api])) if nol_api else 5.0

        strata_pools: Dict[str, List[Dict[str, Any]]] = {
            "nol_api_kering": [k for k in nol_api if k["hujan_mean_mm_hari_2019_2025"] <= med_huj],
            "nol_api_basah": [k for k in nol_api if k["hujan_mean_mm_hari_2019_2025"] > med_huj],
            "api_sedang": [k for k in aktif if k["hotspot_total_2019_2025"] <= med_hp],
            "api_tinggi": [k for k in aktif if k["hotspot_total_2019_2025"] > med_hp],
        }
        kuota_base = n_per_pulau // 4
        terpilih_p: List[Dict[str, Any]] = []
        terpakai_idx: set[int] = set()
        strata_counts: Dict[str, int] = {}

        for s_nama, pool in strata_pools.items():
            pool_urut = sorted(pool, key=lambda x: x["cell_idx"])
            k_ambil = min(kuota_base, len(pool_urut))
            if k_ambil > 0:
                pil = rng.choice(len(pool_urut), size=k_ambil, replace=False)
                for pi in sorted(pil.tolist()):
                    item = dict(pool_urut[pi])
                    item["strata"] = s_nama
                    terpilih_p.append(item)
                    terpakai_idx.add(item["cell_idx"])
            strata_counts[s_nama] = k_ambil

        # Jika ada strata yang lebih kecil dari kuota_base, lengkapi deterministik dari sisa kandidat unik
        if len(terpilih_p) < n_per_pulau:
            sisa = sorted([k for k in kandidat if k["cell_idx"] not in terpakai_idx], key=lambda x: x["cell_idx"])
            need = n_per_pulau - len(terpilih_p)
            pil_sisa = rng.choice(len(sisa), size=need, replace=False)
            for pi in sorted(pil_sisa.tolist()):
                item = dict(sisa[pi])
                item["strata"] = "tambahan_penyeimbang"
                terpilih_p.append(item)
                terpakai_idx.add(item["cell_idx"])
            strata_counts["tambahan_penyeimbang"] = need

        # Verifikasi ketat keunikan sel induk ERA5 0,25 deg
        induk_set = {(x["era5_induk_lat"], x["era5_induk_lon"]) for x in terpilih_p}
        assert len(terpilih_p) == n_per_pulau
        assert len(induk_set) == n_per_pulau

        terpilih_p.sort(key=lambda x: x["cell_idx"])
        daftar_terpilih.extend(terpilih_p)
        ringkas_pulau[p_name] = {
            "total_sel_induk_era5_tersedia": len(per_induk),
            "jumlah_terpilih": len(terpilih_p),
            "jumlah_sel_induk_unik": len(induk_set),
            "sebaran_strata": strata_counts,
        }

    return {
        "seed": int(seed),
        "n_per_pulau": int(n_per_pulau),
        "total_sel": len(daftar_terpilih),
        "ringkasan_per_pulau": ringkas_pulau,
        "sel": daftar_terpilih,
    }


def hitung_bobot_call_open_meteo(
    n_sel: int,
    start_date: str,
    end_date: str,
    n_variabel: int = 3,
    n_model: int = 1,
) -> float:
    """
    Menghitung bobot API call Open-Meteo sesuai kalkulator resmi
    (https://open-meteo.com/en/pricing, diverifikasi live lewat header `X-RateLimit-Cost`):
      n = (n_variabel * max(1, n_model)) / 10
      t = n_hari / 14
      bobot = n_sel * max(1.0, max(n, t * n))
    """
    d0 = date.fromisoformat(start_date)
    d1 = date.fromisoformat(end_date)
    n_hari = (d1 - d0).days + 1
    if n_hari <= 0:
        raise ValueError(f"Rentang tanggal tidak valid: {start_date}..{end_date}")
    n_var_faktor = (float(n_variabel) * max(1, int(n_model))) / 10.0
    t_faktor = float(n_hari) / 14.0
    r = max(n_var_faktor, t_faktor * n_var_faktor)
    return float(int(n_sel) * max(1.0, r))


def agregasi_harian_open_meteo_utc(
    hourly_time: Sequence[str],
    hourly_precip: Sequence[Optional[float]],
    hourly_t2m: Sequence[Optional[float]],
    hourly_sm: Sequence[Optional[float]],
    tanggal_target: Sequence[str],
    ambang_sel_air_sm: float = 0.005,
) -> Dict[str, np.ndarray]:
    """
    Menurunkan harian UTC dari seri per-jam Open-Meteo `ecmwf_ifs`:
    - `precip_sum_mm`: jumlah 24 jam (d)T01:00..(d+1)T00:00 (jika 01..00 tersedia >= 24 jam; fallback 00..23
      untuk hari terakhir rentang jika (d+1)T00 tidak diminta), dijepit >= 0.
    - `tmax_c`: maksimum jam 00..23 UTC (>= 18 jam valid).
    - `sm_mean_m3m3`: rata-rata jam 00..23 UTC (>= 18 jam valid), < 0,005 -> NaN.
    """
    t_to_idx = {str(t): i for i, t in enumerate(tanggal_target)}
    n_t = len(tanggal_target)
    prec_sum_01_00 = np.zeros(n_t, dtype=np.float64)
    prec_cnt_01_00 = np.zeros(n_t, dtype=np.int32)
    prec_sum_00_23 = np.zeros(n_t, dtype=np.float64)
    prec_cnt_00_23 = np.zeros(n_t, dtype=np.int32)

    tmax_arr = np.full(n_t, -np.inf, dtype=np.float64)
    tmax_cnt = np.zeros(n_t, dtype=np.int32)
    sm_sum = np.zeros(n_t, dtype=np.float64)
    sm_cnt = np.zeros(n_t, dtype=np.int32)

    for ts, pr, tt, sv in zip(hourly_time, hourly_precip, hourly_t2m, hourly_sm):
        d_str = ts[:10]
        hh = int(ts[11:13])

        # Untuk 00..23 UTC pada hari d_str
        idx = t_to_idx.get(d_str)
        if idx is not None:
            if pr is not None and math.isfinite(float(pr)):
                prec_sum_00_23[idx] += max(0.0, float(pr))
                prec_cnt_00_23[idx] += 1
            if tt is not None and math.isfinite(float(tt)):
                val_t = float(tt)
                if val_t > tmax_arr[idx]:
                    tmax_arr[idx] = val_t
                tmax_cnt[idx] += 1
            if sv is not None and math.isfinite(float(sv)):
                sm_sum[idx] += float(sv)
                sm_cnt[idx] += 1

        # Untuk 01..00 UTC: jam 00:00 milik hari sebelumnya (d - 1)
        if pr is not None and math.isfinite(float(pr)):
            if hh == 0:
                prev_d = (date.fromisoformat(d_str) - timedelta(days=1)).isoformat()
                p_idx = t_to_idx.get(prev_d)
            else:
                p_idx = idx
            if p_idx is not None:
                prec_sum_01_00[p_idx] += max(0.0, float(pr))
                prec_cnt_01_00[p_idx] += 1

    # Pilih 01..00 bila lengkap 24 jam, fallback 00..23 bila >= 24 jam (hari akhir rentang)
    precip_out = np.where(
        prec_cnt_01_00 >= 24,
        prec_sum_01_00,
        np.where(prec_cnt_00_23 >= 24, prec_sum_00_23, np.nan),
    ).astype(np.float32)
    tmax_out = np.where(tmax_cnt >= 18, tmax_arr, np.nan).astype(np.float32)
    with np.errstate(divide="ignore", invalid="ignore"):
        sm_raw = np.where(sm_cnt >= 18, sm_sum / np.maximum(1, sm_cnt), np.nan)
    sm_out = np.where(sm_raw < ambang_sel_air_sm, np.nan, sm_raw).astype(np.float32)

    return {
        "precip_sum_mm": precip_out,
        "tmax_c": tmax_out,
        "sm_mean_m3m3": sm_out,
    }


def unduh_open_meteo_resumable(
    daftar_sel: Sequence[Mapping[str, Any]],
    start_date: str,
    end_date: str,
    cache_dir: Path,
    izin_2026_cuaca_saja: bool = False,
    batch_size: int = 4,
    target_calls_per_hour: float = 2400.0,
    max_calls_sesi: float = 8500.0,
) -> Dict[str, Any]:
    """
    Mengunduh seri per-jam Open-Meteo Historical Forecast (`models=ecmwf_ifs`) secara resumable
    dengan cache per sel (`sel_<cell_idx>.json.gz`), throttle ketat <= 2.400 call/jam (<< 5.000/jam
    dan << 600/menit), dan berhenti bersih saat batas sesi atau HTTP 429 (tidak mengakali kuota).
    """
    if not izin_2026_cuaca_saja:
        validasi_tanggal_pengembangan(start_date, konteks="unduh_om_kalibrasi:start")
        validasi_tanggal_pengembangan(end_date, konteks="unduh_om_kalibrasi:end")

    cache_dir.mkdir(parents=True, exist_ok=True)
    bobot_1_sel = hitung_bobot_call_open_meteo(1, start_date, end_date, n_variabel=3)

    # Saring sel yang belum ada di cache
    sudah_cache = 0
    antrean: List[Mapping[str, Any]] = []
    for s in daftar_sel:
        fp = cache_dir / f"sel_{int(s['cell_idx'])}.json.gz"
        if fp.exists() and fp.stat().st_size > 100:
            sudah_cache += 1
        else:
            antrean.append(s)

    t0 = time.perf_counter()
    call_terpakai_sesi = 0.0
    call_header_aktual_sesi = 0.0
    diunduh_sesi = 0
    stop_alasan = "SELESAI_SEMUA" if not antrean else "SELESAI_BATCH"
    http_429_pesan: Optional[str] = None
    status_path = cache_dir.parent / "status_unduh_om_2022_2025.json"

    i = 0
    while i < len(antrean):
        batch = antrean[i : i + max(1, int(batch_size))]
        bobot_batch = bobot_1_sel * len(batch)
        if call_terpakai_sesi > 0 and (call_terpakai_sesi + bobot_batch) > float(max_calls_sesi):
            stop_alasan = "BATAS_KUOTA_SESI_TERCAPAI"
            break

        lats_q = ",".join(f"{float(s['lat']):.2f}" for s in batch)
        lons_q = ",".join(f"{float(s['lon']):.2f}" for s in batch)
        url = (
            f"{OM_HIST_FORECAST_URL}?latitude={lats_q}&longitude={lons_q}"
            f"&start_date={start_date}&end_date={end_date}"
            f"&hourly=precipitation,temperature_2m,soil_moisture_0_to_7cm"
            f"&models=ecmwf_ifs&timezone=UTC"
        )
        t_req0 = time.perf_counter()
        sukses_batch = False
        cost_header_batch = bobot_batch
        for att in range(1, 4):
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            try:
                with urllib.request.urlopen(req, timeout=60) as resp:
                    hdr_cost = resp.headers.get("X-RateLimit-Cost")
                    if hdr_cost is not None:
                        try:
                            cost_header_batch = float(hdr_cost)
                        except ValueError:
                            cost_header_batch = bobot_batch
                    payload = json.loads(resp.read().decode("utf-8"))
                items = payload if isinstance(payload, list) else [payload]
                if len(items) != len(batch):
                    raise RuntimeError(f"Jumlah respons Open-Meteo ({len(items)}) != batch ({len(batch)})")
                for s_obj, item in zip(batch, items):
                    fp = cache_dir / f"sel_{int(s_obj['cell_idx'])}.json.gz"
                    tmp_fp = fp.with_suffix(".gz.tmp")
                    with gzip.open(tmp_fp, "wt", encoding="utf-8") as gz:
                        json.dump({"cell_idx": int(s_obj["cell_idx"]), "lat": s_obj["lat"], "lon": s_obj["lon"], "data": item}, gz)
                    os.replace(tmp_fp, fp)
                sukses_batch = True
                break
            except urllib.error.HTTPError as exc:
                err_body = exc.read().decode("utf-8", errors="replace")[:300]
                if exc.code == 429:
                    http_429_pesan = err_body
                    if "daily" in err_body.lower():
                        stop_alasan = "HTTP_429_BATAS_HARIAN"
                        break
                    if "hourly" in err_body.lower():
                        stop_alasan = "HTTP_429_BATAS_PER_JAM"
                        break
                    # Minutely -> tunggu 65 detik lalu coba sekali lagi
                    if att < 3:
                        time.sleep(65.0)
                        continue
                    stop_alasan = "HTTP_429_LAINNYA"
                    break
                if att < 3:
                    time.sleep(5.0 * att)
                else:
                    stop_alasan = f"HTTP_{exc.code}: {err_body}"
            except Exception as exc:
                if att < 3:
                    time.sleep(5.0 * att)
                else:
                    stop_alasan = f"ERR: {exc}"

        if not sukses_batch:
            break

        bobot_efektif = max(bobot_batch, cost_header_batch)
        call_terpakai_sesi += bobot_efektif
        call_header_aktual_sesi += cost_header_batch
        diunduh_sesi += len(batch)
        i += len(batch)
        total_now = sudah_cache + diunduh_sesi
        print(
            f"[K3b-OM] Progres cache: {total_now}/{len(daftar_sel)} sel "
            f"(sesi +{diunduh_sesi}, cost_hdr={call_header_aktual_sesi:.1f}, batch_hdr={cost_header_batch:.2f})",
            flush=True,
        )
        tulis_json_atomik(
            status_path,
            {
                "status": "BERJALAN" if total_now < len(daftar_sel) else "LENGKAP_100_PERSEN",
                "total_sel_target": len(daftar_sel),
                "sudah_di_cache_sebelumnya": sudah_cache,
                "diunduh_sesi_ini": diunduh_sesi,
                "total_siap_di_cache": total_now,
                "sisa_belum_diunduh": len(daftar_sel) - total_now,
                "estimasi_call_sesi_ini": round(call_terpakai_sesi, 2),
                "call_aktual_header_sesi_ini": round(call_header_aktual_sesi, 2),
                "bobot_call_per_sel": round(bobot_1_sel, 4),
                "durasi_sesi_detik": round(time.perf_counter() - t0, 2),
                "pesan_http_429": http_429_pesan,
            },
        )

        # Jeda throttle ketat <= target_calls_per_hour (dan <= 480/menit) hanya jika masih ada batch berikutnya
        jeda_target_s = max(
            (bobot_efektif / float(target_calls_per_hour)) * 3600.0,
            (bobot_efektif / 480.0) * 60.0,
            1.5,
        )
        if i < len(antrean) and (call_terpakai_sesi + bobot_1_sel) <= float(max_calls_sesi):
            elapsed = time.perf_counter() - t_req0
            sisa_jeda = jeda_target_s - elapsed
            if sisa_jeda > 0:
                time.sleep(sisa_jeda)

    total_siap = sudah_cache + diunduh_sesi
    if total_siap == len(daftar_sel):
        stop_alasan = "LENGKAP_100_PERSEN"

    return {
        "status": stop_alasan,
        "total_sel_target": len(daftar_sel),
        "sudah_di_cache_sebelumnya": sudah_cache,
        "diunduh_sesi_ini": diunduh_sesi,
        "total_siap_di_cache": total_siap,
        "sisa_belum_diunduh": len(daftar_sel) - total_siap,
        "estimasi_call_sesi_ini": round(call_terpakai_sesi, 2),
        "call_aktual_header_sesi_ini": round(call_header_aktual_sesi, 2),
        "bobot_call_per_sel": round(bobot_1_sel, 4),
        "durasi_sesi_detik": round(time.perf_counter() - t0, 2),
        "pesan_http_429": http_429_pesan,
    }


def bangun_peta_kuantil_41_simpul(x_sumber: np.ndarray, x_acuan: np.ndarray) -> Dict[str, Any]:
    """
    Membangun pemetaan kuantil monoton 41 simpul (0,00; 0,025; ...; 1,00) dari `x_sumber` (IFS)
    ke `x_acuan` (CDS ERA5 / ERA5-Land) tanpa ekstrapolasi.
    """
    m = np.isfinite(x_sumber) & np.isfinite(x_acuan)
    xs = np.asarray(x_sumber[m], dtype=np.float64)
    xa = np.asarray(x_acuan[m], dtype=np.float64)
    if xs.size < 50:
        raise ValueError(f"Sampel valid terlalu sedikit untuk peta kuantil 41 simpul: {xs.size}")
    q_s = np.quantile(xs, SIMPUL_PROBABILITAS)
    q_a = np.quantile(xa, SIMPUL_PROBABILITAS)
    # Pastikan monoton non-decreasing
    q_s = np.maximum.accumulate(q_s)
    q_a = np.maximum.accumulate(q_a)
    return {
        "n_sampel_latih": int(xs.size),
        "probabilitas": [round(float(p), 4) for p in SIMPUL_PROBABILITAS.tolist()],
        "simpul_sumber": [round(float(v), 6) for v in q_s.tolist()],
        "simpul_acuan": [round(float(v), 6) for v in q_a.tolist()],
    }


def terapkan_peta_kuantil_41(x: np.ndarray, peta: Mapping[str, Any]) -> Tuple[np.ndarray, float]:
    """
    Menerapkan pemetaan kuantil monoton 41 simpul tanpa ekstrapolasi (dijepit ke simpul ujung)
    dan mengembalikan `(x_terkoreksi, fraksi_di_luar_rentang_kalibrasi)`.
    """
    arr = np.asarray(x, dtype=np.float64)
    qs = np.asarray(peta["simpul_sumber"], dtype=np.float64)
    qa = np.asarray(peta["simpul_acuan"], dtype=np.float64)
    valid = np.isfinite(arr)
    if not np.any(valid):
        return arr.astype(np.float32), 0.0

    v = arr[valid]
    di_luar = (v < qs[0] - 1e-6) | (v > qs[-1] + 1e-6)
    fraksi_luar = float(np.mean(di_luar))

    # Tangani simpul sumber datar (tie, mis. 0 mm hujan di beberapa kuantil awal) secara deterministik:
    # np.interp memetakan nilai tie ke nilai acuan pada indeks terakhir atau rata-rata;
    # di sini kita kompres nilai sumber unik dengan rata-rata nilai acuan yang bersesuaian agar stabil.
    uniq_s, inv_idx = np.unique(qs, return_inverse=True)
    if uniq_s.size == 1:
        mapped_v = np.full_like(v, float(np.median(qa)))
    else:
        uniq_a = np.array([float(np.mean(qa[inv_idx == k])) for k in range(uniq_s.size)], dtype=np.float64)
        uniq_a = np.maximum.accumulate(uniq_a)
        mapped_v = np.interp(np.clip(v, uniq_s[0], uniq_s[-1]), uniq_s, uniq_a)

    out = np.full_like(arr, np.nan, dtype=np.float64)
    out[valid] = mapped_v
    return out.astype(np.float32), round(fraksi_luar, 6)


def hitung_statistik_distribusi(x_sumber: np.ndarray, x_acuan: np.ndarray) -> Dict[str, Optional[float]]:
    """Menghitung bias, |bias|/std, KS-stat, rasio std, MAE, dan korelasi Pearson."""
    m = np.isfinite(x_sumber) & np.isfinite(x_acuan)
    xs = np.asarray(x_sumber[m], dtype=np.float64)
    xa = np.asarray(x_acuan[m], dtype=np.float64)
    n = int(xs.size)
    if n < 10:
        return {"n": n, "bias": None, "abs_bias_per_std": None, "ks_stat": None, "rasio_std": None, "mae": None, "pearson_r": None}
    diff = xs - xa
    bias = float(np.mean(diff))
    mae = float(np.mean(np.abs(diff)))
    std_a = float(np.std(xa))
    std_s = float(np.std(xs))
    abs_bias_per_std = abs(bias) / std_a if std_a > 1e-12 else 0.0
    rasio_std = (std_s / std_a) if std_a > 1e-12 else 1.0
    ks_val = float(ks_2samp(xs, xa).statistic)
    r_val = float(np.corrcoef(xs, xa)[0, 1]) if (std_s > 1e-12 and std_a > 1e-12) else None
    return {
        "n": n,
        "bias": round(bias, 5),
        "abs_bias_per_std": round(abs_bias_per_std, 5),
        "ks_stat": round(ks_val, 5),
        "rasio_std": round(rasio_std, 5),
        "mae": round(mae, 5),
        "pearson_r": round(r_val, 5) if r_val is not None and math.isfinite(r_val) else None,
    }


def cek_bias_material(stat: Mapping[str, Any]) -> bool:
    """Kriteria bias material SEKUNDER: |bias|/std > 0,25 ATAU KS > 0,15 ATAU rasio_std di luar [0,8; 1,25]."""
    if stat.get("n", 0) < 10 or stat.get("ks_stat") is None:
        return False
    return bool(
        float(stat["abs_bias_per_std"]) > 0.25
        or float(stat["ks_stat"]) > 0.15
        or float(stat["rasio_std"]) < 0.80
        or float(stat["rasio_std"]) > 1.25
    )


def _skor_indeks_dari_param_beku_180_sel(
    pulau: str,
    param_beku: Mapping[str, Any],
    h14: np.ndarray,
    cdd: np.ndarray,
    sm: np.ndarray,
    tmax: np.ndarray,
    hp30: np.ndarray,
    bulan_arr: np.ndarray,
) -> np.ndarray:
    """Menghitung skor varian terpilih (Sumatra V4, Kalimantan V2, Papua V0) memakai parameter beku."""
    n_t, n_s = h14.shape
    X = np.column_stack([h14.ravel(), cdd.ravel(), sm.ravel(), tmax.ravel(), hp30.ravel()]).astype(np.float32)
    varian = param_beku["varian_terpilih_per_pulau"][pulau]
    if varian == "V0":
        p01 = np.asarray(param_beku["V0_global_3_pulau"]["p01"], dtype=np.float64)
        p99 = np.asarray(param_beku["V0_global_3_pulau"]["p99"], dtype=np.float64)
        Xn = terapkan_norm_5_fitur(X, p01, p99)
        skor = np.mean(Xn, axis=1)
    elif varian == "V2":
        pt = param_beku["per_pulau"][pulau]["parameter_terpilih"]
        p01 = np.asarray(pt["p01"], dtype=np.float64)
        p99 = np.asarray(pt["p99"], dtype=np.float64)
        w = np.asarray(pt["bobot"], dtype=np.float32)
        Xn = terapkan_norm_5_fitur(X, p01, p99)
        skor = Xn @ w
    else:  # V4 (Sumatra)
        pt = param_beku["per_pulau"][pulau]["parameter_terpilih"]
        w = np.asarray(pt["bobot"], dtype=np.float32)
        row_bln = np.repeat(bulan_arr, n_s)
        Xn = np.full_like(X, np.nan, dtype=np.float32)
        for m_num in range(1, 13):
            rm = row_bln == m_num
            if np.any(rm):
                p01 = np.asarray(pt["p01_per_bulan"][str(m_num)], dtype=np.float64)
                p99 = np.asarray(pt["p99_per_bulan"][str(m_num)], dtype=np.float64)
                Xn[rm] = terapkan_norm_5_fitur(X[rm], p01, p99)
        skor = Xn @ w
    return skor.reshape((n_t, n_s)).astype(np.float32)


def evaluasi_loyo_dan_bangun_kalibrasi(
    matriks: Mapping[str, np.ndarray],
    sampel_180: Mapping[str, Any],
    om_cache_dir: Path,
    param_beku: Mapping[str, Any],
) -> Dict[str, Any]:
    """
    Membaca seluruh 180 sel cache Open-Meteo `2022-01-01..2025-12-31`, membandingkan dengan acuan CDS
    (matriks K2a), menjalankan validasi LOYO 4 lipatan (2022..2025) sesuai SEKUNDER A-SEC-002,
    menentukan lulus/tidaknya tiap `(pulau, variabel)`, dan menghasilkan peta kuantil 41 simpul final
    untuk variabel yang LULUS saja (yang gagal ditandai `TIDAK_DIKALIBRASI`).
    """
    tgl_k2a = [str(x) for x in matriks["tanggal"].tolist()]
    years_k2a = np.array([int(t[:4]) for t in tgl_k2a], dtype=np.int32)
    bulan_k2a = np.array([int(t[5:7]) for t in tgl_k2a], dtype=np.int32)
    m_22_25 = (years_k2a >= 2022) & (years_k2a <= 2025)
    tgl_22_25 = [tgl_k2a[i] for i in np.nonzero(m_22_25)[0].tolist()]
    years_22_25 = years_k2a[m_22_25]
    bulan_22_25 = bulan_k2a[m_22_25]

    # Bangun fitur mentah K2a untuk mendapatkan hujan_14h, cdd, hotspot_30h_log1p_t acuan
    fitur_k2a = bangun_fitur_mentah_k2b(
        tanggal=tgl_k2a,
        pulau_id=matriks["pulau_id"],
        lat=matriks["lat"],
        lon=matriks["lon"],
        hujan_mm=matriks["hujan_mm"],
        tmax_c=matriks["tmax_c"],
        sm_mean_m3m3=matriks["sm_mean_m3m3"],
        hotspot_count=matriks["hotspot_count"],
    )

    daftar_sel = sampel_180["sel"]
    cell_indices = np.array([int(s["cell_idx"]) for s in daftar_sel], dtype=np.int32)
    pulau_sel = [str(s["pulau"]) for s in daftar_sel]
    n_t = len(tgl_22_25)
    n_s = len(daftar_sel)

    # Muat seri harian Open-Meteo dari cache untuk seluruh 180 sel
    om_precip = np.full((n_t, n_s), np.nan, dtype=np.float32)
    om_tmax = np.full((n_t, n_s), np.nan, dtype=np.float32)
    om_sm = np.full((n_t, n_s), np.nan, dtype=np.float32)

    hilang_cache = []
    for j, s in enumerate(daftar_sel):
        fp = om_cache_dir / f"sel_{int(s['cell_idx'])}.json.gz"
        if not fp.exists():
            hilang_cache.append(int(s["cell_idx"]))
            continue
        with gzip.open(fp, "rt", encoding="utf-8") as gz:
            obj = json.load(gz)
        hr = (obj.get("data") or {}).get("hourly") or {}
        ag = agregasi_harian_open_meteo_utc(
            hourly_time=hr.get("time") or [],
            hourly_precip=hr.get("precipitation") or [],
            hourly_t2m=hr.get("temperature_2m") or [],
            hourly_sm=hr.get("soil_moisture_0_to_7cm") or [],
            tanggal_target=tgl_22_25,
        )
        om_precip[:, j] = ag["precip_sum_mm"]
        om_tmax[:, j] = ag["tmax_c"]
        om_sm[:, j] = ag["sm_mean_m3m3"]

    if hilang_cache:
        raise FileNotFoundError(f"Cache Open-Meteo belum lengkap: {len(hilang_cache)} sel masih hilang (mis. {hilang_cache[:5]})")

    om_h14, om_cdd = hitung_hujan_14h_dan_cdd_matriks(om_precip, jendela_hari=14, ambang_hujan_mm=1.0)

    # Siapkan acuan CDS dari matriks K2a pada 180 sel yang sama (2022-2025)
    cds_dict = {
        "precip_sum_mm": matriks["hujan_mm"][m_22_25][:, cell_indices].astype(np.float32),
        "hujan_14h_mm": fitur_k2a["hujan_14h_mm"][m_22_25][:, cell_indices].astype(np.float32),
        "cdd_hari": fitur_k2a["cdd_hari"][m_22_25][:, cell_indices].astype(np.float32),
        "suhu_maks_c": matriks["tmax_c"][m_22_25][:, cell_indices].astype(np.float32),
        "soil_moisture_0_7cm_m3m3": matriks["sm_mean_m3m3"][m_22_25][:, cell_indices].astype(np.float32),
    }
    om_dict = {
        "precip_sum_mm": om_precip,
        "hujan_14h_mm": om_h14,
        "cdd_hari": om_cdd,
        "suhu_maks_c": om_tmax,
        "soil_moisture_0_7cm_m3m3": om_sm,
    }
    hp30_22_25 = fitur_k2a["hotspot_30h_log1p_t"][m_22_25][:, cell_indices].astype(np.float32)
    y_22_25 = fitur_k2a["y_bin"][m_22_25][:, cell_indices]

    hasil_pulau: Dict[str, Any] = {}
    peta_kuantil_final: Dict[str, Dict[str, Any]] = {}

    for p_name in PULAU_URUTAN:
        cols_p = np.array([j for j, pn in enumerate(pulau_sel) if pn == p_name], dtype=np.int32)
        hasil_var: Dict[str, Any] = {}
        peta_kuantil_final[p_name] = {}

        # Skor baseline IFS tanpa kalibrasi per tahun untuk cek dampak PR-AUC
        skor_raw_p = _skor_indeks_dari_param_beku_180_sel(
            p_name,
            param_beku,
            om_dict["hujan_14h_mm"][:, cols_p],
            om_dict["cdd_hari"][:, cols_p],
            om_dict["soil_moisture_0_7cm_m3m3"][:, cols_p],
            om_dict["suhu_maks_c"][:, cols_p],
            hp30_22_25[:, cols_p],
            bulan_22_25,
        )
        y_p = y_22_25[:, cols_p]

        for var_name in VARIABEL_KALIBRASI_URUTAN:
            xs_p = om_dict[var_name][:, cols_p]
            xa_p = cds_dict[var_name][:, cols_p]

            stat_penuh_sebelum = hitung_statistik_distribusi(xs_p, xa_p)
            bias_mat = cek_bias_material(stat_penuh_sebelum)

            loyo_rincian: Dict[str, Any] = {}
            tahun_membaik_ks_dan_bias = 0
            tahun_pr_aman = 0
            delta_pr_list: List[float] = []
            fraksi_luar_list: List[float] = []

            for y_val in (2022, 2023, 2024, 2025):
                m_tr = years_22_25 != y_val
                m_va = years_22_25 == y_val
                peta_fold = bangun_peta_kuantil_41_simpul(xs_p[m_tr], xa_p[m_tr])
                xs_va_cal, fr_luar = terapkan_peta_kuantil_41(xs_p[m_va], peta_fold)
                fraksi_luar_list.append(fr_luar)

                st_bef = hitung_statistik_distribusi(xs_p[m_va], xa_p[m_va])
                st_aft = hitung_statistik_distribusi(xs_va_cal, xa_p[m_va])
                ks_turun = bool(st_aft["ks_stat"] is not None and st_bef["ks_stat"] is not None and st_aft["ks_stat"] < st_bef["ks_stat"])
                bias_turun = bool(st_aft["abs_bias_per_std"] is not None and st_bef["abs_bias_per_std"] is not None and st_aft["abs_bias_per_std"] < st_bef["abs_bias_per_std"])
                if ks_turun and bias_turun:
                    tahun_membaik_ks_dan_bias += 1

                # Hitung dampak PR-AUC indeks pada tahun OOS (substitusi 1 variabel ini dengan versi terkalibrasi)
                d_h14 = om_dict["hujan_14h_mm"][m_va][:, cols_p].copy()
                d_cdd = om_dict["cdd_hari"][m_va][:, cols_p].copy()
                d_sm = om_dict["soil_moisture_0_7cm_m3m3"][m_va][:, cols_p].copy()
                d_tm = om_dict["suhu_maks_c"][m_va][:, cols_p].copy()
                if var_name == "hujan_14h_mm":
                    d_h14 = xs_va_cal
                elif var_name == "cdd_hari":
                    d_cdd = xs_va_cal
                elif var_name == "soil_moisture_0_7cm_m3m3":
                    d_sm = xs_va_cal
                elif var_name == "suhu_maks_c":
                    d_tm = xs_va_cal
                elif var_name == "precip_sum_mm":
                    # Turunkan ulang hujan_14h & cdd dari precip terkalibrasi (butuh 14 hari sebelum tahun val; pakai full 22-25)
                    p_full_cal, _ = terapkan_peta_kuantil_41(xs_p, peta_fold)
                    h14_c, cdd_c = hitung_hujan_14h_dan_cdd_matriks(p_full_cal, jendela_hari=14, ambang_hujan_mm=1.0)
                    d_h14 = h14_c[m_va]
                    d_cdd = cdd_c[m_va]

                skor_cal_va = _skor_indeks_dari_param_beku_180_sel(
                    p_name, param_beku, d_h14, d_cdd, d_sm, d_tm, hp30_22_25[m_va][:, cols_p], bulan_22_25[m_va]
                )
                skor_raw_va = skor_raw_p[m_va]
                yv = y_p[m_va]
                mv = np.isfinite(skor_raw_va) & np.isfinite(skor_cal_va)
                pr_bef = hitung_pr_auc(yv[mv], skor_raw_va[mv])
                pr_aft = hitung_pr_auc(yv[mv], skor_cal_va[mv])
                d_pr = (pr_aft - pr_bef) if (pr_bef is not None and pr_aft is not None) else 0.0
                delta_pr_list.append(round(float(d_pr), 6))
                pr_ok = bool(d_pr >= -0.005)
                if pr_ok:
                    tahun_pr_aman += 1

                loyo_rincian[str(y_val)] = {
                    "sebelum": st_bef,
                    "sesudah": st_aft,
                    "ks_dan_bias_membaik": bool(ks_turun and bias_turun),
                    "pr_auc_sebelum": round(pr_bef, 6) if pr_bef is not None else None,
                    "pr_auc_sesudah": round(pr_aft, 6) if pr_aft is not None else None,
                    "delta_pr_auc": round(float(d_pr), 6),
                    "pr_auc_aman_ge_minus_0_005": pr_ok,
                    "fraksi_di_luar_rentang": fr_luar,
                }

            # Syarat terima SEKUNDER A-SEC-002:
            # menurunkan KS & |bias|/std pada >= 3/4 tahun LOYO DAN tidak menurunkan PR-AUC > 0,005 pada tahun ditahan
            lulus = bool((tahun_membaik_ks_dan_bias >= 3) and (tahun_pr_aman == 4))
            status_kal = "LULUS_DIKALIBRASI" if lulus else "TIDAK_DIKALIBRASI"

            if lulus:
                peta_final = bangun_peta_kuantil_41_simpul(xs_p, xa_p)
                peta_kuantil_final[p_name][var_name] = {
                    "status": status_kal,
                    "acuan_cds": ACUAN_PER_VARIABEL[var_name],
                    "peta_41_simpul": peta_final,
                }
            else:
                peta_kuantil_final[p_name][var_name] = {
                    "status": status_kal,
                    "acuan_cds": ACUAN_PER_VARIABEL[var_name],
                    "alasan_tidak_dikalibrasi": (
                        f"membaik_ks_bias={tahun_membaik_ks_dan_bias}/4 (syarat >=3/4), "
                        f"pr_auc_aman={tahun_pr_aman}/4 (syarat 4/4 >= -0,005)"
                    ),
                    "peta_41_simpul": None,
                }

            hasil_var[var_name] = {
                "acuan_cds": ACUAN_PER_VARIABEL[var_name],
                "stat_penuh_2022_2025_sebelum": stat_penuh_sebelum,
                "bias_material_terdeteksi": bias_mat,
                "tahun_membaik_ks_dan_bias_dari_4": tahun_membaik_ks_dan_bias,
                "tahun_pr_auc_aman_dari_4": tahun_pr_aman,
                "rata_delta_pr_auc_loyo": round(float(np.mean(delta_pr_list)), 6),
                "min_delta_pr_auc_loyo": round(float(np.min(delta_pr_list)), 6),
                "rata_fraksi_di_luar_rentang": round(float(np.mean(fraksi_luar_list)), 6),
                "status_kalibrasi": status_kal,
                "loyo_per_tahun": loyo_rincian,
            }
        hasil_pulau[p_name] = hasil_var

    return {
        "dibuat_utc": datetime.now(timezone.utc).isoformat(),
        "periode_kalibrasi": "2022-01-01..2025-12-31",
        "seed_sampel_180": sampel_180["seed"],
        "ringkasan_loyo_per_pulau": hasil_pulau,
        "peta_kuantil_41_simpul_final": peta_kuantil_final,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="K3b Butir 2: Sampel 180 sel, unduh Open-Meteo 2022-2025, kalibrasi kuantil & LOYO.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_sel = sub.add_parser("pilih-sampel", help="Pilih 180 sel berstrata (60/pulau, sel induk ERA5 0,25 unik) secara deterministik.")
    p_sel.add_argument("--data-dir", type=Path, default=None)

    p_dl = sub.add_parser("unduh-om", help="Unduh Open-Meteo Historical Forecast ecmwf_ifs 2022-2025 (resumable, throttle aman).")
    p_dl.add_argument("--data-dir", type=Path, default=None)
    p_dl.add_argument("--batch-size", type=int, default=4)
    p_dl.add_argument("--target-calls-per-hour", type=float, default=2400.0)
    p_dl.add_argument("--max-calls-sesi", type=float, default=8500.0)

    p_cal = sub.add_parser("kalibrasi-loyo", help="Hitung peta kuantil 41 simpul & validasi LOYO 4 lipatan 2022..2025.")
    p_cal.add_argument("--data-dir", type=Path, default=None)

    args = parser.parse_args(argv)
    dd = Path(args.data_dir) if args.data_dir else get_data_dir()
    base_dir = dd / "kerawanan" / "k3b_kalibrasi_ifs"
    base_dir.mkdir(parents=True, exist_ok=True)
    sampel_path = base_dir / "sampel_180_sel_berstrata.json"
    matriks_path = dd / "kerawanan" / "k2a_matriks" / "matriks_harian_k2a_2018_2025.npz"

    if args.cmd == "pilih-sampel":
        with np.load(matriks_path) as m:
            matriks = {k: m[k] for k in m.files}
        s180 = pilih_180_sel_berstrata(matriks, n_per_pulau=N_SEL_PER_PULAU, seed=SEED_SAMPEL_180)
        tulis_json_atomik(sampel_path, s180)
        print(json.dumps({"path": str(sampel_path), "sha256": hitung_sha256_berkas(sampel_path), "ringkasan": s180["ringkasan_per_pulau"]}, indent=2))
        return 0

    if args.cmd == "unduh-om":
        s180 = json.loads(sampel_path.read_text(encoding="utf-8"))
        res = unduh_open_meteo_resumable(
            daftar_sel=s180["sel"],
            start_date="2022-01-01",
            end_date="2025-12-31",
            cache_dir=base_dir / "om_cache_2022_2025",
            izin_2026_cuaca_saja=False,
            batch_size=int(args.batch_size),
            target_calls_per_hour=float(args.target_calls_per_hour),
            max_calls_sesi=float(args.max_calls_sesi),
        )
        tulis_json_atomik(base_dir / "status_unduh_om_2022_2025.json", res)
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0 if res["sisa_belum_diunduh"] == 0 else 3

    if args.cmd == "kalibrasi-loyo":
        s180 = json.loads(sampel_path.read_text(encoding="utf-8"))
        param_beku = json.loads((dd / "kerawanan" / "k3b_parameter_beku" / "parameter_operasional_beku_2019_2025.json").read_text(encoding="utf-8"))
        with np.load(matriks_path) as m:
            matriks = {k: m[k] for k in m.files}
        res = evaluasi_loyo_dan_bangun_kalibrasi(matriks, s180, base_dir / "om_cache_2022_2025", param_beku)
        out_path = base_dir / "hasil_kalibrasi_kuantil_ifs_2022_2025.json"
        tulis_json_atomik(out_path, res)
        man_path = base_dir / "manifest_sha256_kalibrasi_ifs.json"
        man = {
            "dibuat_utc": datetime.now(timezone.utc).isoformat(),
            "berkas": [
                {"nama": sampel_path.name, "path": str(sampel_path), "size_byte": sampel_path.stat().st_size, "sha256": hitung_sha256_berkas(sampel_path)},
                {"nama": out_path.name, "path": str(out_path), "size_byte": out_path.stat().st_size, "sha256": hitung_sha256_berkas(out_path)},
            ],
        }
        tulis_json_atomik(man_path, man)
        ringkas = {
            p: {v: res["ringkasan_loyo_per_pulau"][p][v]["status_kalibrasi"] for v in VARIABEL_KALIBRASI_URUTAN}
            for p in PULAU_URUTAN
        }
        print(json.dumps({"manifest": man, "ringkasan_kelulusan": ringkas}, indent=2, ensure_ascii=False))
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
