# -*- coding: utf-8 -*-
"""
Pengunduh & pengarsip prospektif cuaca mentah ECMWF Open Data IFS 0,1 deg (-sfc, run 00z)
untuk 3 pulau (Sumatra, Kalimantan, Papua) — Tahap K3a.

Prioritas utama: tidak ada hari terlewat, tidak menyimpan medan global, potongan MENTAH
per-step & per-parameter disimpan terkompresi (.npz + .meta.json) beserta checksum SHA-256
(manifest_sha256.jsonl append-only), dan kegagalan dicatat di celah_run.jsonl (append-only,
TANPA backfill dari hari/sumber lain).

Sumber resmi identik byte-per-byte:
- Primer : AWS Open Data s3://ecmwf-forecasts (https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com)
- Fallback mirror resmi: ECMWF Open Data Portal (https://data.ecmwf.int/forecasts)
  (hanya dipakai bila AWS S3 mengembalikan HTTP 503 SlowDown/galat jaringan; BUKAN model lain).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

def get_data_dir() -> Path:
    """
    Mengembalikan direktori data Upwind secara mandiri tanpa bergantung pada python-dotenv
    (penting untuk deploy terpin minimal /home/tarica/upwind_kerawanan/.venv).
    """
    for env_key in ("UPWIND_DATA_DIR", "UPWIND_DATA_ROOT", "DATA_ROOT"):
        val = os.environ.get(env_key)
        if val:
            return Path(val)
    try:
        from pipeline.config import get_data_dir as _pipeline_get_data_dir

        return _pipeline_get_data_dir()
    except Exception:
        return Path.home() / "upwind_data"

PULAU_URUTAN: Tuple[str, ...] = ("sumatra", "kalimantan", "papua")

# Bbox kotak 3 pulau dengan margin 0,2 deg di semua sisi melingkupi penuh 11.484 sel darat 0,10 deg PRIMER
BBOX_3_PULAU_0P1: Dict[str, Dict[str, float]] = {
    "sumatra": {"lat_min": -6.1, "lat_max": 6.0, "lon_min": 94.9, "lon_max": 109.0},
    "kalimantan": {"lat_min": -5.0, "lat_max": 4.5, "lon_min": 108.5, "lon_max": 119.2},
    "papua": {"lat_min": -9.2, "lat_max": 0.1, "lon_min": 129.6, "lon_max": 141.1},
}

# Run 00z memiliki step per 3 jam dari 0..144h; untuk h=0..3 (hari t..t+3 UTC) diperlukan 0..96h (33 step)
STEPS_WAJIB_00Z: Tuple[int, ...] = tuple(range(0, 97, 3))

# 4 parameter target di stream -sfc: vsw level 1 (sol), 2t (sfc), mx2t3 (sfc), tp (sfc)
PARAM_KUNCI_URUTAN: Tuple[str, ...] = ("vsw_l1", "2t", "mx2t3", "tp")

MIRROR_RESMI_ECMWF: Tuple[Tuple[str, str], ...] = (
    ("aws_s3", "https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com"),
    ("aws_cloudfront", "https://d2zvc0wgha4k2l.cloudfront.net"),
    ("ecmwf_portal", "https://data.ecmwf.int/forecasts"),
)

# Mirror resmi identik dengan Google Cloud di urutan pertama untuk catch-up tanggal lama
# (bebas throttling HTTP 503 SlowDown pada tanggal >3 hari sebagaimana terverifikasi di Tahap 2 K3b).
MIRROR_RESMI_DENGAN_GCS: Tuple[Tuple[str, str], ...] = (
    ("gcp_gcs", "https://storage.googleapis.com/ecmwf-open-data"),
    ("aws_s3", "https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com"),
    ("aws_cloudfront", "https://d2zvc0wgha4k2l.cloudfront.net"),
    ("ecmwf_portal", "https://data.ecmwf.int/forecasts"),
)

STEPS_H0_RIWAYAT: Tuple[int, ...] = (0, 3, 6, 9, 12, 15, 18, 21, 24)
DEFAULT_SUBDIR_RIWAYAT_H0 = Path("kerawanan") / "arsip_ifs_riwayat_h0"

USER_AGENT = "Upwind-K3a-ArsipIFS/1.2 (non-commercial research; CC-BY-4.0)"
DEFAULT_RUN_CYCLE = "00z"
DEFAULT_SUBDIR_ARSIP = Path("kerawanan") / "arsip_ifs_prospektif"
MAKS_HARI_CATCHUP = 10
DEFAULT_HARI_CATCHUP = 7
JAM_RILIS_00Z_UTC_MENIT = 9 * 60 + 45  # 09:45 UTC (buffer 11 mnt setelah rilis teramati 09:34 UTC)
AMBANG_TERLAMBAT_JAM = 6.0  # > 6 jam setelah waktu rilis teramati -> diambil_terlambat = True


def hitung_sha256_berkas(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def bangun_url_ecmwf_0p1_sfc(
    base_url: str,
    run_date: str,
    step_jam: int,
    ext: str,
    run_cycle: str = DEFAULT_RUN_CYCLE,
) -> str:
    """Membangun URL resmi berkas ECMWF Open Data IFS 0,1 deg stream oper -sfc."""
    yyyymmdd = run_date.replace("-", "")
    if len(yyyymmdd) != 8 or not yyyymmdd.isdigit():
        raise ValueError(f"Format run_date tidak valid (harapkan YYYY-MM-DD): {run_date}")
    hh = run_cycle.rstrip("z").zfill(2)
    return (
        f"{base_url.rstrip('/')}/{yyyymmdd}/{run_cycle}/ifs/0p1/oper/"
        f"{yyyymmdd}{hh}0000-{int(step_jam)}h-oper-fc-sfc.{ext.lstrip('.')}"
    )


def parse_index_ecmwf(teks_index: str, step_jam: int) -> Dict[str, Dict[str, Any]]:
    """
    Mem-parsing berkas `.index` JSON-lines ECMWF Open Data 0,1 deg (-sfc) dan mengambil
    entri HTTP Range untuk 4 parameter target:
      - `vsw_l1`: param=='vsw', levtype=='sol', str(levelist)=='1'
      - `2t`    : param=='2t', levtype=='sfc'
      - `mx2t3` : param=='mx2t3', levtype=='sfc' (tidak wajib pada step==0 karena 224-byte kosong)
      - `tp`    : param=='tp', levtype=='sfc'    (tidak wajib pada step==0 karena 224-byte kosong)
    """
    hasil: Dict[str, Dict[str, Any]] = {}
    for raw_line in teks_index.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        rec = json.loads(line)
        param = str(rec.get("param", ""))
        levtype = str(rec.get("levtype", ""))
        levelist = rec.get("levelist")
        offset = int(rec["_offset"])
        length = int(rec["_length"])

        kunci: Optional[str] = None
        if param == "vsw" and levtype == "sol" and str(levelist) == "1":
            kunci = "vsw_l1"
        elif param == "2t" and levtype == "sfc":
            kunci = "2t"
        elif param == "mx2t3" and levtype == "sfc":
            kunci = "mx2t3"
        elif param == "tp" and levtype == "sfc":
            kunci = "tp"

        if kunci is None:
            continue
        # Pada step=0, tp dan mx2t3 berisi placeholder 224 byte tanpa nilai prakiraan
        if int(step_jam) == 0 and kunci in ("tp", "mx2t3") and length <= 512:
            continue

        hasil[kunci] = {
            "param": param,
            "levtype": levtype,
            "levelist": str(levelist) if levelist is not None else None,
            "step": int(rec.get("step", step_jam)),
            "_offset": offset,
            "_length": length,
        }

    wajib = ("vsw_l1", "2t") if int(step_jam) == 0 else PARAM_KUNCI_URUTAN
    kurang = [k for k in wajib if k not in hasil]
    if kurang:
        raise ValueError(f"Parameter wajib hilang di .index step={step_jam}h: {kurang}")
    return hasil


def petakan_step_ke_horizon_harian(steps_jam: Sequence[int]) -> Dict[int, Dict[str, Any]]:
    """
    Memetakan daftar `steps_jam` (run 00z) ke 4 hari UTC `h=0..3` (t..t+3):
      - `h=0`: 00..24h -> tp = tp[24] - 0; mx2t3 pada {3,6,9,12,15,18,21,24}; 2t & vsw_l1 pada {0,3,6,9,12,15,18,21}
      - `h=1`: 24..48h -> tp = tp[48] - tp[24]; mx2t3 pada {27..48}; 2t & vsw_l1 pada {24..45}
      - `h=2`: 48..72h -> tp = tp[72] - tp[48]; mx2t3 pada {51..72}; 2t & vsw_l1 pada {48..69}
      - `h=3`: 72..96h -> tp = tp[96] - tp[72]; mx2t3 pada {75..96}; 2t & vsw_l1 pada {72..93}
    Juga mencatat `cakupan_jam_mx2t3` (24 jam bila step 3-jaman lengkap; 12 jam parsial bila hanya step 6-jaman).
    """
    s_set = sorted({int(s) for s in steps_jam})
    s_lookup = set(s_set)
    peta: Dict[int, Dict[str, Any]] = {}
    for h in range(4):
        s_awal = h * 24
        s_akhir = (h + 1) * 24
        mx_steps = [s for s in s_set if s_awal < s <= s_akhir]
        inst_steps = [s for s in s_set if s_awal <= s < s_akhir]
        tp_ok = (s_akhir in s_lookup) and (h == 0 or s_awal in s_lookup)
        cakupan_jam_mx2t3 = len(mx_steps) * 3  # tiap mx2t3 mencakup 3 jam terakhir
        peta[h] = {
            "horizon": h,
            "tp_step_awal": None if h == 0 else s_awal,
            "tp_step_akhir": s_akhir,
            "tp_lengkap": tp_ok,
            "mx2t3_steps": mx_steps,
            "cakupan_jam_mx2t3": min(24, cakupan_jam_mx2t3),
            "mx2t3_cakupan_penuh_24j": cakupan_jam_mx2t3 == 24,
            "inst_steps": inst_steps,
        }
    return peta


def turunkan_harian_dari_potongan_ifs(
    data_param: Mapping[str, np.ndarray],
    steps_jam: Sequence[int],
    ambang_sel_air_sm: float = 0.005,
    horizons: Sequence[int] = (0, 1, 2, 3),
) -> Dict[int, Dict[str, Any]]:
    """
    Menurunkan variabel harian UTC (default `h=0..3`; atau `(0,)` untuk mode ringkas `riwayat_h0`)
    dari array potongan MENTAH `(n_steps, n_lat, n_lon)`:
      - `precip_mm`    : `(tp[s_akhir] - tp[s_awal]) * 1000`, dijepit `>= 0`
      - `tmax_mx2t3_c` : `nanmax(mx2t3[s_awal < s <= s_akhir]) - 273,15`
      - `tmax_2t_c`    : `nanmax(2t[s_awal <= s < s_akhir]) - 273,15` (pembanding cuplikan 3-jaman)
      - `sm_mean_m3m3` : `nanmean(vsw_l1[s_awal <= s < s_akhir])`, sel `< 0,005` dijadikan `NaN`
    """
    step_to_idx = {int(s): i for i, s in enumerate(steps_jam)}
    peta = petakan_step_ke_horizon_harian(steps_jam)
    keluaran: Dict[int, Dict[str, Any]] = {}

    tp_arr = data_param["tp"]
    mx_arr = data_param["mx2t3"]
    t2_arr = data_param["2t"]
    sm_arr = data_param["vsw_l1"]

    for h in horizons:
        info = peta[int(h)]
        if not info["tp_lengkap"]:
            raise ValueError(f"Step tp tidak lengkap untuk horizon h={h}: {info}")
        if info["tp_step_awal"] is None:
            tp_diff_m = tp_arr[step_to_idx[info["tp_step_akhir"]]].astype(np.float64)
        else:
            tp_diff_m = (
                tp_arr[step_to_idx[info["tp_step_akhir"]]].astype(np.float64)
                - tp_arr[step_to_idx[info["tp_step_awal"]]].astype(np.float64)
            )
        precip_mm = np.maximum(0.0, tp_diff_m * 1000.0).astype(np.float32)

        mx_idx = [step_to_idx[s] for s in info["mx2t3_steps"]]
        inst_idx = [step_to_idx[s] for s in info["inst_steps"]]
        if not mx_idx or not inst_idx:
            raise ValueError(f"Step suhu/kelembapan kosong untuk horizon h={h}: {info}")

        with np.errstate(all="ignore"):
            tmax_mx2t3_c = (np.nanmax(mx_arr[mx_idx], axis=0) - 273.15).astype(np.float32)
            tmax_2t_c = (np.nanmax(t2_arr[inst_idx], axis=0) - 273.15).astype(np.float32)
            sm_mean = np.nanmean(sm_arr[inst_idx], axis=0).astype(np.float32)
            sm_mean = np.where(sm_mean < ambang_sel_air_sm, np.nan, sm_mean).astype(np.float32)

        keluaran[h] = {
            "precip_mm": precip_mm,
            "tmax_mx2t3_c": tmax_mx2t3_c,
            "tmax_2t_c": tmax_2t_c,
            "sm_mean_m3m3": sm_mean,
            "cakupan_jam_mx2t3": info["cakupan_jam_mx2t3"],
            "mx2t3_cakupan_penuh_24j": info["mx2t3_cakupan_penuh_24j"],
        }
    return keluaran


def ekstrak_indeks_potong_grid_0p1(
    lat0: float,
    lat1: float,
    lon0: float,
    di: float,
    dj: float,
    nj: int,
    ni: int,
    bbox: Mapping[str, float],
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """
    Menghitung indeks baris (`lat`) dan kolom (`lon`) yang tepat pada grid regular 0,1 deg GRIB2
    untuk `bbox = {lat_min, lat_max, lon_min, lon_max}` (mendukung `lon0 = 180.0/-180.0` maupun `0.0`).
    """
    if lat0 >= lat1:
        lats_all = np.round(lat0 - np.arange(nj, dtype=np.float64) * dj, 4)
    else:
        lats_all = np.round(lat0 + np.arange(nj, dtype=np.float64) * dj, 4)

    # Normalisasi lon0: pada ECMWF 0p1 GRIB2 lon0=180.0 berarti -180.0 .. 179.9
    lon_start = -180.0 if abs(lon0 - 180.0) < 1e-6 else float(lon0)
    lons_raw = lon_start + np.arange(ni, dtype=np.float64) * di
    # Konversi ke rentang [-180, 180)
    lons_all = np.round(((lons_raw + 180.0) % 360.0) - 180.0, 4)

    row_idx = np.nonzero((lats_all >= bbox["lat_min"] - 1e-6) & (lats_all <= bbox["lat_max"] + 1e-6))[0]
    col_idx = np.nonzero((lons_all >= bbox["lon_min"] - 1e-6) & (lons_all <= bbox["lon_max"] + 1e-6))[0]
    if row_idx.size == 0 or col_idx.size == 0:
        raise ValueError(f"Irisan bbox kosong pada grid GRIB2: bbox={bbox}")
    return row_idx.astype(np.int32), col_idx.astype(np.int32), lats_all[row_idx], lons_all[col_idx]


def _http_get_dengan_retry(
    url: str,
    byte_range: Optional[Tuple[int, int]] = None,
    timeout_s: float = 35.0,
    max_attempts: int = 4,
    base_delay_s: float = 1.5,
) -> Tuple[bytes, Dict[str, str]]:
    """HTTP GET (opsional Range) dengan retry & exponential backoff untuk HTTP 503/429/galat sementara."""
    headers = {"User-Agent": USER_AGENT}
    if byte_range is not None:
        headers["Range"] = f"bytes={int(byte_range[0])}-{int(byte_range[1])}"

    last_exc: Optional[Exception] = None
    for attempt in range(1, max_attempts + 1):
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout_s) as resp:
                body = resp.read()
                hdrs = {k.lower(): v for k, v in resp.headers.items()}
                if byte_range is not None:
                    expected = int(byte_range[1]) - int(byte_range[0]) + 1
                    if len(body) != expected:
                        raise IOError(f"Panjang Range tidak cocok: dapat {len(body)}, diharapkan {expected}")
                return body, hdrs
        except urllib.error.HTTPError as exc:
            last_exc = exc
            # 404 = berkas memang belum terbit -> jangan buang waktu retry panjang di level pesan
            if exc.code == 404:
                raise
            if attempt < max_attempts:
                time.sleep(base_delay_s * (2 ** (attempt - 1)))
        except Exception as exc:
            last_exc = exc
            if attempt < max_attempts:
                time.sleep(base_delay_s * (2 ** (attempt - 1)))
    assert last_exc is not None
    raise last_exc


def _ambil_index_dan_sumber(
    run_date: str,
    step_jam: int,
    run_cycle: str = DEFAULT_RUN_CYCLE,
    mirror_urutan: Sequence[Tuple[str, str]] = MIRROR_RESMI_ECMWF,
) -> Tuple[str, str, Dict[str, Dict[str, Any]], Optional[str]]:
    """
    Mengambil & mem-parsing `.index` dari mirror resmi berurutan (AWS S3 -> CloudFront -> portal ECMWF).
    Untuk tanggal dalam ~2 hari terakhir, bila AWS S3 503 cepat fallback ke mirror resmi identik;
    untuk tanggal lama (>3 hari, ketika portal ECMWF 404), tetap gigih mencoba AWS S3 & CloudFront.
    """
    err_list: List[str] = []
    for idx_m, (mirror_name, base_url) in enumerate(mirror_urutan):
        idx_url = bangun_url_ecmwf_0p1_sfc(base_url, run_date, step_jam, "index", run_cycle=run_cycle)
        attempts = 2 if idx_m < len(mirror_urutan) - 1 else 3
        try:
            raw, hdrs = _http_get_dengan_retry(idx_url, max_attempts=attempts, base_delay_s=0.6)
            parsed = parse_index_ecmwf(raw.decode("utf-8"), step_jam=step_jam)
            return mirror_name, base_url, parsed, hdrs.get("last-modified")
        except Exception as exc:
            err_list.append(f"{mirror_name}:{exc}")
    raise RuntimeError(f"Gagal ambil .index run={run_date}/{run_cycle} step={step_jam}h -> {'; '.join(err_list)}")


def hitung_status_diambil_terlambat(
    run_date: str,
    downloaded_utc: datetime,
    last_modified_headers: Sequence[str],
    ambang_jam: float = AMBANG_TERLAMBAT_JAM,
) -> Dict[str, Any]:
    """
    Menghitung stempel keterlambatan unduhan terhadap waktu rilis aktual (`Last-Modified` maksimum)
    untuk dicatat secara eksplisit di `.meta.json` (`diambil_terlambat`).
    Bila `Last-Modified` tidak tersedia, memakai rilis nominal `run_date 09:34:00 UTC`.
    """
    dl_utc = downloaded_utc.astimezone(timezone.utc)
    rilis_dt: Optional[datetime] = None
    parsed_dts: List[datetime] = []
    for lm in last_modified_headers:
        try:
            dt = parsedate_to_datetime(lm)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            parsed_dts.append(dt.astimezone(timezone.utc))
        except Exception:
            continue
    if parsed_dts:
        rilis_dt = max(parsed_dts)
        sumber_rilis = "header_last_modified"
    else:
        d_run = date.fromisoformat(run_date)
        rilis_dt = datetime(d_run.year, d_run.month, d_run.day, 9, 34, 0, tzinfo=timezone.utc)
        sumber_rilis = "nominal_0934_utc"

    selisih_jam = (dl_utc - rilis_dt).total_seconds() / 3600.0
    terlambat = bool((selisih_jam > float(ambang_jam)) or (dl_utc.date().isoformat() > run_date))
    return {
        "status": terlambat,
        "run_date": run_date,
        "waktu_rilis_teramati_utc": rilis_dt.isoformat(),
        "sumber_waktu_rilis": sumber_rilis,
        "waktu_unduh_utc": dl_utc.isoformat(),
        "keterlambatan_jam": round(selisih_jam, 3),
        "ambang_terlambat_jam": float(ambang_jam),
    }


def daftar_tanggal_catchup(
    sekarang_utc: datetime,
    jumlah_hari: int = DEFAULT_HARI_CATCHUP,
    sertakan_hari_ini_paksa: bool = False,
) -> List[str]:
    """
    Menghasilkan daftar N tanggal run `00z` terakhir (N dibatasi 1..MAKS_HARI_CATCHUP=10),
    terurut dari terlama ke terbaru agar run yang paling dekat kedaluwarsa diselamatkan lebih dulu.
    Hari ini UTC hanya disertakan jika `sekarang_utc >= 09:45 UTC` (atau `sertakan_hari_ini_paksa=True`)
    agar tidak mencatat celah palsu sebelum run 00z hari ini dirilis (~09:34 UTC).
    """
    n = int(jumlah_hari)
    if n < 1 or n > MAKS_HARI_CATCHUP:
        raise ValueError(f"jumlah_hari catch-up harus dalam [1..{MAKS_HARI_CATCHUP}], diterima: {n}")
    now_u = sekarang_utc.astimezone(timezone.utc)
    menit_hari = now_u.hour * 60 + now_u.minute
    tgl_terbaru = now_u.date() if (sertakan_hari_ini_paksa or menit_hari >= JAM_RILIS_00Z_UTC_MENIT) else (now_u.date() - timedelta(days=1))
    return [(tgl_terbaru - timedelta(days=offset)).isoformat() for offset in range(n - 1, -1, -1)]


def _dekode_pesan_grib2_dan_potong(
    raw_grib_bytes: bytes,
) -> Tuple[Dict[str, np.ndarray], Dict[str, Tuple[np.ndarray, np.ndarray]], Dict[str, Any]]:
    """Mendekode 1 pesan GRIB2 langsung dari buffer memori via eccodes dan memotong ke 3 kotak pulau."""
    import eccodes

    gid = eccodes.codes_new_from_message(raw_grib_bytes)
    try:
        ni = int(eccodes.codes_get(gid, "Ni"))
        nj = int(eccodes.codes_get(gid, "Nj"))
        lat0 = float(eccodes.codes_get(gid, "latitudeOfFirstGridPointInDegrees"))
        lat1 = float(eccodes.codes_get(gid, "latitudeOfLastGridPointInDegrees"))
        lon0 = float(eccodes.codes_get(gid, "longitudeOfFirstGridPointInDegrees"))
        di = float(eccodes.codes_get(gid, "iDirectionIncrementInDegrees"))
        dj = float(eccodes.codes_get(gid, "jDirectionIncrementInDegrees"))
        miss = float(eccodes.codes_get(gid, "missingValue"))
        bitmap = int(eccodes.codes_get(gid, "bitmapPresent"))
        meta_msg = {
            "shortName": str(eccodes.codes_get(gid, "shortName")),
            "stepRange": str(eccodes.codes_get(gid, "stepRange")),
            "stepType": str(eccodes.codes_get(gid, "stepType")),
            "units": str(eccodes.codes_get(gid, "units")),
            "Ni": ni,
            "Nj": nj,
            "lat0": lat0,
            "lat1": lat1,
            "lon0": lon0,
            "di": di,
            "dj": dj,
        }
        vals = eccodes.codes_get_values(gid).reshape((nj, ni)).astype(np.float32)
        if bitmap:
            vals = np.where(vals == np.float32(miss), np.nan, vals)
    finally:
        eccodes.codes_release(gid)

    potongan: Dict[str, np.ndarray] = {}
    koord: Dict[str, Tuple[np.ndarray, np.ndarray]] = {}
    for p_name in PULAU_URUTAN:
        r_idx, c_idx, lats_p, lons_p = ekstrak_indeks_potong_grid_0p1(
            lat0=lat0, lat1=lat1, lon0=lon0, di=di, dj=dj, nj=nj, ni=ni, bbox=BBOX_3_PULAU_0P1[p_name]
        )
        potongan[p_name] = vals[np.ix_(r_idx, c_idx)].copy()
        koord[p_name] = (lats_p, lons_p)
    return potongan, koord, meta_msg


def _fsync_dir(dir_path: Path) -> None:
    try:
        dfd = os.open(str(dir_path), os.O_RDONLY)
        try:
            os.fsync(dfd)
        finally:
            os.close(dfd)
    except OSError:
        pass


def _tulis_npz_atomik(target_path: Path, arrays: Mapping[str, np.ndarray]) -> None:
    """Menulis berkas .npz terkompresi secara atomik (berkas sementara + flush + fsync + os.replace)."""
    target_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = target_path.with_name(target_path.name + ".tmp.npz")
    with tmp_path.open("wb") as f:
        np.savez_compressed(f, **arrays)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp_path, target_path)
    _fsync_dir(target_path.parent)


def _tulis_teks_atomik(target_path: Path, teks: str) -> None:
    """Menulis berkas teks/JSON secara atomik (berkas sementara + flush + fsync + os.replace)."""
    target_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = target_path.with_name(target_path.name + ".tmp")
    with tmp_path.open("w", encoding="utf-8") as f:
        f.write(teks)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp_path, target_path)
    _fsync_dir(target_path.parent)


def catat_manifes_sha256(
    manifes_path: Path,
    file_path: Path,
    run_date: str,
    run_cycle: str,
    jenis: str,
) -> Dict[str, Any]:
    """Menambahkan 1 baris JSON (append-only + fsync) ke `manifest_sha256.jsonl`."""
    manifes_path.parent.mkdir(parents=True, exist_ok=True)
    rec = {
        "recorded_utc": datetime.now(timezone.utc).isoformat(),
        "run_date": run_date,
        "run_cycle": run_cycle,
        "jenis": jenis,
        "file_path": str(file_path),
        "size_bytes": int(file_path.stat().st_size),
        "sha256": hitung_sha256_berkas(file_path),
    }
    with manifes_path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        f.flush()
        os.fsync(f.fileno())
    return rec


def catat_celah_run(
    celah_path: Path,
    run_date: str,
    run_cycle: str,
    jumlah_percobaan: int,
    alasan_gagal: str,
    sumber_dicoba: Sequence[str],
) -> Dict[str, Any]:
    """Mencatat kegagalan run secara append-only (+ fsync) ke `celah_run.jsonl` (TANPA backfill)."""
    celah_path.parent.mkdir(parents=True, exist_ok=True)
    rec = {
        "recorded_utc": datetime.now(timezone.utc).isoformat(),
        "run_date": run_date,
        "run_cycle": run_cycle,
        "status": "CELAH_TERLEWAT_TANPA_BACKFILL",
        "jumlah_percobaan": int(jumlah_percobaan),
        "alasan_gagal": str(alasan_gagal)[:600],
        "sumber_dicoba": list(sumber_dicoba),
    }
    with celah_path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        f.flush()
        os.fsync(f.fileno())
    return rec


def verifikasi_manifes_sha256(manifes_path: Path) -> Dict[str, Any]:
    """Memverifikasi seluruh entri SHA-256 pada `manifest_sha256.jsonl`."""
    if not manifes_path.exists():
        return {"jumlah_entri": 0, "lulus": 0, "gagal": 0, "rincian_gagal": []}
    total = lulus = gagal = 0
    rincian_gagal: List[Dict[str, Any]] = []
    for ln in manifes_path.read_text(encoding="utf-8").splitlines():
        if not ln.strip():
            continue
        rec = json.loads(ln)
        total += 1
        fp = Path(rec["file_path"])
        if not fp.exists():
            gagal += 1
            rincian_gagal.append({"file_path": str(fp), "alasan": "BERKAS_HILANG"})
            continue
        actual = hitung_sha256_berkas(fp)
        if actual != rec["sha256"]:
            gagal += 1
            rincian_gagal.append({"file_path": str(fp), "alasan": "SHA256_TIDAK_COCOK", "diharapkan": rec["sha256"], "aktual": actual})
        else:
            lulus += 1
    return {"jumlah_entri": total, "lulus": lulus, "gagal": gagal, "rincian_gagal": rincian_gagal}


def periksa_tersedia_run_00z(
    tanggal_cek: Optional[Sequence[str]] = None,
    run_cycle: str = DEFAULT_RUN_CYCLE,
) -> Dict[str, Any]:
    """Memeriksa ketersediaan run 00z terbaru (0h, 24h, 96h) dan waktu rilis `Last-Modified`."""
    now_utc = datetime.now(timezone.utc)
    if tanggal_cek is None:
        d_hari_ini = now_utc.date()
        tanggal_cek = [d_hari_ini.isoformat(), (d_hari_ini - timedelta(days=1)).isoformat()]

    hasil_per_tgl: List[Dict[str, Any]] = []
    for tgl in tanggal_cek:
        cek_steps = (0, 24, 96)
        ok_steps: List[int] = []
        last_mods: List[str] = []
        sumber_terpakai: List[str] = []
        err_msg: Optional[str] = None
        for st in cek_steps:
            try:
                m_name, _base, _parsed, lm = _ambil_index_dan_sumber(tgl, st, run_cycle=run_cycle)
                ok_steps.append(st)
                sumber_terpakai.append(m_name)
                if lm:
                    last_mods.append(lm)
            except Exception as exc:
                err_msg = str(exc)
                break
        hasil_per_tgl.append(
            {
                "run_date": tgl,
                "run_cycle": run_cycle,
                "tersedia_0_24_96h": len(ok_steps) == len(cek_steps),
                "step_dicek_ok": ok_steps,
                "last_modified_teramati": sorted(set(last_mods)),
                "mirror_terpakai": sorted(set(sumber_terpakai)),
                "galat": err_msg,
            }
        )

    terbaru_tersedia = next((x["run_date"] for x in hasil_per_tgl if x["tersedia_0_24_96h"]), None)
    return {
        "waktu_cek_utc": now_utc.isoformat(),
        "run_terbaru_tersedia": terbaru_tersedia,
        "rincian": hasil_per_tgl,
    }


def _jalur_arsip_run(arsip_root: Path, run_date: str, run_cycle: str) -> Tuple[Path, Path]:
    yyyy, mm, dd = run_date.split("-")
    subdir = arsip_root / yyyy / mm
    stem = f"ifs_0p1_mentah_{yyyy}{mm}{dd}_{run_cycle}"
    return subdir / f"{stem}.npz", subdir / f"{stem}.meta.json"


def unduh_arsip_mentah_run_00z(
    run_date: str,
    data_dir: Optional[Path] = None,
    run_cycle: str = DEFAULT_RUN_CYCLE,
    dry_run: bool = False,
    max_retries: int = 3,
    retry_delay_s: float = 30.0,
    steps_wajib: Sequence[int] = STEPS_WAJIB_00Z,
) -> Dict[str, Any]:
    """
    Mengunduh potongan MENTAH 3 pulau dari ECMWF Open Data 0,1 deg (`-sfc`, run `00z`) via HTTP Range
    untuk seluruh `steps_wajib` (default 0..96h per 3 jam = 33 step).
    - `dry_run=True`: cek seluruh `.index`, hitung total byte Range, tidak menulis arsip/manifes/celah.
    - Idempoten: jika `.npz` + `.meta.json` sudah ada & cocok SHA-256, kembalikan tanpa unduh ulang.
    - Kegagalan persisten dicatat di `celah_run.jsonl` (append-only, TANPA backfill).
    """
    t0 = time.perf_counter()
    dd = Path(data_dir) if data_dir else get_data_dir()
    arsip_root = dd / DEFAULT_SUBDIR_ARSIP
    npz_path, meta_path = _jalur_arsip_run(arsip_root, run_date, run_cycle)
    manifes_path = arsip_root / "manifest_sha256.jsonl"
    celah_path = arsip_root / "celah_run.jsonl"

    # Cek idempoten bila bukan dry-run
    if not dry_run and npz_path.exists() and meta_path.exists():
        meta_lama = json.loads(meta_path.read_text(encoding="utf-8"))
        if hitung_sha256_berkas(npz_path) == meta_lama.get("sha256_npz"):
            return {
                "status": "SUDAH_ADA_TERVERIFIKASI",
                "run_date": run_date,
                "run_cycle": run_cycle,
                "npz_path": str(npz_path),
                "sha256_npz": meta_lama["sha256_npz"],
                "size_bytes_npz": npz_path.stat().st_size,
            }

    last_error = ""
    sumber_terpakai: set[str] = set()

    for percobaan in range(1, max(1, int(max_retries)) + 1):
        try:
            total_range_bytes = 0
            total_msgs = 0
            index_per_step: Dict[int, Tuple[str, str, Dict[str, Dict[str, Any]], Optional[str]]] = {}
            last_mods: List[str] = []

            for st in steps_wajib:
                m_name, base_url, parsed, lm = _ambil_index_dan_sumber(run_date, int(st), run_cycle=run_cycle)
                sumber_terpakai.add(m_name)
                if lm:
                    last_mods.append(lm)
                index_per_step[int(st)] = (m_name, base_url, parsed, lm)
                for p_info in parsed.values():
                    total_range_bytes += int(p_info["_length"])
                    total_msgs += 1

            if dry_run:
                dur = round(time.perf_counter() - t0, 2)
                return {
                    "status": "DRY_RUN_SIAP",
                    "run_date": run_date,
                    "run_cycle": run_cycle,
                    "jumlah_step": len(steps_wajib),
                    "jumlah_pesan_range": total_msgs,
                    "total_unduh_range_bytes": total_range_bytes,
                    "total_unduh_range_mib": round(total_range_bytes / (1024 * 1024), 2),
                    "mirror_terpakai": sorted(sumber_terpakai),
                    "last_modified_teramati": sorted(set(last_mods)),
                    "durasi_detik": dur,
                }

            # Eksekusi nyata: unduh tiap pesan HTTP Range, dekode langsung di memori, potong ke 3 kotak pulau
            n_steps = len(steps_wajib)
            arrays_simpan: Dict[str, np.ndarray] = {"steps_jam": np.array(steps_wajib, dtype=np.int16)}
            koord_simpan: Dict[str, Tuple[np.ndarray, np.ndarray]] = {}
            jejak_pesan: List[Dict[str, Any]] = []
            meta_grib_contoh: Dict[str, Any] = {}

            for si, st in enumerate(steps_wajib):
                m_name, base_url, parsed, _lm = index_per_step[int(st)]
                grib_url_primary = bangun_url_ecmwf_0p1_sfc(base_url, run_date, int(st), "grib2", run_cycle=run_cycle)

                for pk in PARAM_KUNCI_URUTAN:
                    if pk not in parsed:
                        continue
                    rec = parsed[pk]
                    off, length = int(rec["_offset"]), int(rec["_length"])
                    b_start, b_end = off, off + length - 1

                    # Coba mirror utama untuk step ini; jika gagal, coba mirror resmi lainnya
                    raw_msg: Optional[bytes] = None
                    url_sukses = grib_url_primary
                    for try_m, try_base in [(m_name, base_url)] + [x for x in MIRROR_RESMI_ECMWF if x[0] != m_name]:
                        try_url = bangun_url_ecmwf_0p1_sfc(try_base, run_date, int(st), "grib2", run_cycle=run_cycle)
                        try:
                            raw_msg, _hdr = _http_get_dengan_retry(
                                try_url, byte_range=(b_start, b_end), max_attempts=2, base_delay_s=0.5
                            )
                            url_sukses = try_url
                            sumber_terpakai.add(try_m)
                            break
                        except Exception:
                            continue
                    if raw_msg is None:
                        raise RuntimeError(f"Gagal unduh HTTP Range step={st}h param={pk}")

                    potongan_p, koord_p, meta_msg = _dekode_pesan_grib2_dan_potong(raw_msg)
                    if pk not in meta_grib_contoh:
                        meta_grib_contoh[pk] = meta_msg

                    for p_name in PULAU_URUTAN:
                        arr_key = f"{p_name}_{pk}"
                        if arr_key not in arrays_simpan:
                            ny, nx = potongan_p[p_name].shape
                            arrays_simpan[arr_key] = np.full((n_steps, ny, nx), np.nan, dtype=np.float32)
                        arrays_simpan[arr_key][si] = potongan_p[p_name]
                        if p_name not in koord_simpan:
                            koord_simpan[p_name] = koord_p[p_name]

                    jejak_pesan.append(
                        {
                            "step": int(st),
                            "param_kunci": pk,
                            "offset": off,
                            "length": length,
                            "url": url_sukses,
                        }
                    )

            # Tambahkan koordinat lat/lon asli tiap kotak pulau
            for p_name in PULAU_URUTAN:
                lats_p, lons_p = koord_simpan[p_name]
                arrays_simpan[f"lat_{p_name}"] = lats_p.astype(np.float32)
                arrays_simpan[f"lon_{p_name}"] = lons_p.astype(np.float32)

            # Tulis .npz terkompresi secara atomik (temp + flush + fsync + os.replace)
            _tulis_npz_atomik(npz_path, arrays_simpan)

            sha_npz = hitung_sha256_berkas(npz_path)
            sz_npz = int(npz_path.stat().st_size)

            # Ringkasan QC cepat (rentang nilai fisik + cek penurunan harian h0..h3)
            qc_pulau: Dict[str, Any] = {}
            for p_name in PULAU_URUTAN:
                d_param = {pk: arrays_simpan[f"{p_name}_{pk}"] for pk in PARAM_KUNCI_URUTAN}
                harian = turunkan_harian_dari_potongan_ifs(d_param, steps_wajib)
                qc_pulau[p_name] = {
                    "shape_lat_lon": [int(koord_simpan[p_name][0].size), int(koord_simpan[p_name][1].size)],
                    "h0_precip_mm_max": round(float(np.nanmax(harian[0]["precip_mm"])), 2),
                    "h0_tmax_mx2t3_c_max": round(float(np.nanmax(harian[0]["tmax_mx2t3_c"])), 2),
                    "h0_tmax_2t_c_max": round(float(np.nanmax(harian[0]["tmax_2t_c"])), 2),
                    "h0_sm_mean_m3m3_max": round(float(np.nanmax(harian[0]["sm_mean_m3m3"])), 4),
                    "cakupan_jam_mx2t3_h0_h3": [int(harian[h]["cakupan_jam_mx2t3"]) for h in range(4)],
                }

            dur = round(time.perf_counter() - t0, 2)
            now_dl = datetime.now(timezone.utc)
            info_terlambat = hitung_status_diambil_terlambat(run_date, now_dl, sorted(set(last_mods)))
            meta_obj = {
                "schema_version": "arsip_ifs_mentah_0p1_v1",
                "run_date": run_date,
                "run_cycle": run_cycle,
                "downloaded_utc": now_dl.isoformat(),
                "diambil_terlambat": info_terlambat,
                "mirror_terpakai": sorted(sumber_terpakai),
                "last_modified_teramati": sorted(set(last_mods)),
                "steps_jam": list(steps_wajib),
                "params": list(PARAM_KUNCI_URUTAN),
                "bbox_3_pulau": BBOX_3_PULAU_0P1,
                "meta_grib_per_param": meta_grib_contoh,
                "jumlah_pesan_range": total_msgs,
                "total_unduh_range_bytes": total_range_bytes,
                "total_unduh_range_mib": round(total_range_bytes / (1024 * 1024), 2),
                "npz_path": str(npz_path),
                "size_bytes_npz": sz_npz,
                "size_mib_npz": round(sz_npz / (1024 * 1024), 3),
                "estimasi_tahunan_365h_gib": round((sz_npz * 365.0) / (1024 ** 3), 3),
                "sha256_npz": sha_npz,
                "durasi_detik": dur,
                "ringkasan_qc_3_pulau": qc_pulau,
                "jejak_pesan_range": jejak_pesan,
            }
            _tulis_teks_atomik(meta_path, json.dumps(meta_obj, indent=2, ensure_ascii=False))

            catat_manifes_sha256(manifes_path, npz_path, run_date, run_cycle, jenis="potongan_mentah_npz")
            catat_manifes_sha256(manifes_path, meta_path, run_date, run_cycle, jenis="metadata_json")

            return {
                "status": "BERHASIL",
                "run_date": run_date,
                "run_cycle": run_cycle,
                "npz_path": str(npz_path),
                "meta_path": str(meta_path),
                "sha256_npz": sha_npz,
                "size_bytes_npz": sz_npz,
                "size_mib_npz": meta_obj["size_mib_npz"],
                "estimasi_tahunan_365h_gib": meta_obj["estimasi_tahunan_365h_gib"],
                "total_unduh_range_mib": meta_obj["total_unduh_range_mib"],
                "diambil_terlambat": info_terlambat,
                "mirror_terpakai": meta_obj["mirror_terpakai"],
                "last_modified_teramati": meta_obj["last_modified_teramati"],
                "durasi_detik": dur,
                "ringkasan_qc_3_pulau": qc_pulau,
            }

        except Exception as exc:
            last_error = f"{type(exc).__name__}: {exc}"
            if percobaan < max_retries and not dry_run:
                time.sleep(float(retry_delay_s))

    if not dry_run:
        celah_rec = catat_celah_run(
            celah_path=celah_path,
            run_date=run_date,
            run_cycle=run_cycle,
            jumlah_percobaan=max_retries,
            alasan_gagal=last_error,
            sumber_dicoba=sorted(sumber_terpakai) or [m[0] for m in MIRROR_RESMI_ECMWF],
        )
        return {"status": "GAGAL_DICATAT_SEBAGAI_CELAH", "celah": celah_rec}
    return {"status": "DRY_RUN_GAGAL", "run_date": run_date, "alasan": last_error}


def _jalur_arsip_riwayat_h0(riwayat_root: Path, run_date: str, run_cycle: str) -> Tuple[Path, Path]:
    yyyy, mm, dd = run_date.split("-")
    subdir = riwayat_root / yyyy / mm
    stem = f"ifs_0p1_riwayat_h0_{yyyy}{mm}{dd}_{run_cycle}"
    return subdir / f"{stem}.npz", subdir / f"{stem}.meta.json"


def _param_diperlukan_riwayat_h0(step_jam: int) -> Tuple[str, ...]:
    """
    Hanya 25 pesan GRIB2 optimal untuk h=0 (0..24h):
      - step 0      : vsw_l1, 2t
      - step 3..21  : vsw_l1, 2t, mx2t3
      - step 24     : mx2t3, tp
    """
    s = int(step_jam)
    if s == 0:
        return ("vsw_l1", "2t")
    if s == 24:
        return ("mx2t3", "tp")
    return ("vsw_l1", "2t", "mx2t3")


def unduh_riwayat_h0_run_00z(
    run_date: str,
    data_dir: Optional[Path] = None,
    run_cycle: str = DEFAULT_RUN_CYCLE,
    dry_run: bool = False,
    max_retries: int = 3,
    retry_delay_s: float = 20.0,
    mirror_urutan: Sequence[Tuple[str, str]] = MIRROR_RESMI_DENGAN_GCS,
) -> Dict[str, Any]:
    """
    Mengunduh potongan ringkas mode `"riwayat_h0"` (h=0, 0..24h, 25 pesan GRIB2) untuk
    jendela riwayat cuaca 13 hari sebelum skoring prospektif pertama.
    Disimpan TERPISAH di `kerawanan/arsip_ifs_riwayat_h0/YYYY/MM/` dengan penanda eksplisit
    `mode_arsip="riwayat_h0"` dan `dihitung_sebagai_arsip_penuh=False` di `.meta.json`
    (tidak menyentuh `arsip_ifs_prospektif/manifest_sha256.jsonl` maupun arsip penuh berjalan).
    """
    t0 = time.perf_counter()
    dd = Path(data_dir) if data_dir else get_data_dir()
    full_root = dd / DEFAULT_SUBDIR_ARSIP
    riwayat_root = dd / DEFAULT_SUBDIR_RIWAYAT_H0
    full_npz, full_meta = _jalur_arsip_run(full_root, run_date, run_cycle)
    h0_npz, h0_meta = _jalur_arsip_riwayat_h0(riwayat_root, run_date, run_cycle)
    manifes_path = riwayat_root / "manifest_sha256_riwayat_h0.jsonl"
    celah_path = riwayat_root / "celah_riwayat_h0.jsonl"

    # 1. Lewati jika sudah ada di arsip penuh 0..96h & lolos SHA-256
    if full_npz.exists() and full_meta.exists():
        try:
            meta_f = json.loads(full_meta.read_text(encoding="utf-8"))
            if hitung_sha256_berkas(full_npz) == meta_f.get("sha256_npz"):
                return {
                    "status": "SUDAH_ADA_ARSIP_PENUH",
                    "run_date": run_date,
                    "run_cycle": run_cycle,
                    "npz_path": str(full_npz),
                    "sha256_npz": meta_f["sha256_npz"],
                    "size_bytes_npz": int(full_npz.stat().st_size),
                }
        except Exception:
            pass

    # 2. Lewati jika sudah ada di riwayat_h0 & lolos SHA-256
    if not dry_run and h0_npz.exists() and h0_meta.exists():
        try:
            meta_h = json.loads(h0_meta.read_text(encoding="utf-8"))
            if hitung_sha256_berkas(h0_npz) == meta_h.get("sha256_npz"):
                return {
                    "status": "SUDAH_ADA_RIWAYAT_H0",
                    "run_date": run_date,
                    "run_cycle": run_cycle,
                    "npz_path": str(h0_npz),
                    "sha256_npz": meta_h["sha256_npz"],
                    "size_bytes_npz": int(h0_npz.stat().st_size),
                }
        except Exception:
            pass

    steps = STEPS_H0_RIWAYAT
    last_error = ""
    sumber_terpakai: set[str] = set()

    for percobaan in range(1, max(1, int(max_retries)) + 1):
        try:
            total_range_bytes = 0
            total_msgs = 0
            index_per_step: Dict[int, Tuple[str, str, Dict[str, Dict[str, Any]], Optional[str]]] = {}
            last_mods: List[str] = []

            for st in steps:
                m_name, base_url, parsed, lm = _ambil_index_dan_sumber(
                    run_date, int(st), run_cycle=run_cycle, mirror_urutan=mirror_urutan
                )
                sumber_terpakai.add(m_name)
                if lm:
                    last_mods.append(lm)
                index_per_step[int(st)] = (m_name, base_url, parsed, lm)
                for pk in _param_diperlukan_riwayat_h0(st):
                    if pk not in parsed:
                        raise ValueError(f"Parameter wajib riwayat_h0 hilang di step={st}h: {pk}")
                    total_range_bytes += int(parsed[pk]["_length"])
                    total_msgs += 1

            if dry_run:
                return {
                    "status": "DRY_RUN_SIAP",
                    "mode_arsip": "riwayat_h0",
                    "run_date": run_date,
                    "run_cycle": run_cycle,
                    "jumlah_step": len(steps),
                    "jumlah_pesan_range": total_msgs,
                    "total_unduh_range_bytes": total_range_bytes,
                    "total_unduh_range_mib": round(total_range_bytes / (1024 * 1024), 2),
                    "mirror_terpakai": sorted(sumber_terpakai),
                    "last_modified_teramati": sorted(set(last_mods)),
                    "durasi_detik": round(time.perf_counter() - t0, 2),
                }

            n_steps = len(steps)
            arrays_simpan: Dict[str, np.ndarray] = {"steps_jam": np.array(steps, dtype=np.int16)}
            koord_simpan: Dict[str, Tuple[np.ndarray, np.ndarray]] = {}
            jejak_pesan: List[Dict[str, Any]] = []
            meta_grib_contoh: Dict[str, Any] = {}

            for si, st in enumerate(steps):
                m_name, base_url, parsed, _lm = index_per_step[int(st)]
                for pk in _param_diperlukan_riwayat_h0(st):
                    rec = parsed[pk]
                    off, length = int(rec["_offset"]), int(rec["_length"])
                    b_start, b_end = off, off + length - 1

                    raw_msg: Optional[bytes] = None
                    url_sukses = ""
                    for try_m, try_base in [(m_name, base_url)] + [x for x in mirror_urutan if x[0] != m_name]:
                        try_url = bangun_url_ecmwf_0p1_sfc(try_base, run_date, int(st), "grib2", run_cycle=run_cycle)
                        try:
                            raw_msg, _hdr = _http_get_dengan_retry(
                                try_url, byte_range=(b_start, b_end), max_attempts=2, base_delay_s=0.6
                            )
                            url_sukses = try_url
                            sumber_terpakai.add(try_m)
                            break
                        except Exception:
                            continue
                    if raw_msg is None:
                        raise RuntimeError(f"Gagal unduh HTTP Range riwayat_h0 step={st}h param={pk}")

                    potongan_p, koord_p, meta_msg = _dekode_pesan_grib2_dan_potong(raw_msg)
                    if pk not in meta_grib_contoh:
                        meta_grib_contoh[pk] = meta_msg

                    for p_name in PULAU_URUTAN:
                        arr_key = f"{p_name}_{pk}"
                        if arr_key not in arrays_simpan:
                            ny, nx = potongan_p[p_name].shape
                            arrays_simpan[arr_key] = np.full((n_steps, ny, nx), np.nan, dtype=np.float32)
                        arrays_simpan[arr_key][si] = potongan_p[p_name]
                        if p_name not in koord_simpan:
                            koord_simpan[p_name] = koord_p[p_name]

                    jejak_pesan.append(
                        {"step": int(st), "param_kunci": pk, "offset": off, "length": length, "url": url_sukses}
                    )

            for p_name in PULAU_URUTAN:
                lats_p, lons_p = koord_simpan[p_name]
                arrays_simpan[f"lat_{p_name}"] = lats_p.astype(np.float32)
                arrays_simpan[f"lon_{p_name}"] = lons_p.astype(np.float32)

            _tulis_npz_atomik(h0_npz, arrays_simpan)

            sha_npz = hitung_sha256_berkas(h0_npz)
            sz_npz = int(h0_npz.stat().st_size)

            qc_pulau: Dict[str, Any] = {}
            for p_name in PULAU_URUTAN:
                d_param = {pk: arrays_simpan[f"{p_name}_{pk}"] for pk in PARAM_KUNCI_URUTAN}
                h0_out = turunkan_harian_dari_potongan_ifs(d_param, steps, horizons=(0,))[0]
                qc_pulau[p_name] = {
                    "shape_lat_lon": [int(koord_simpan[p_name][0].size), int(koord_simpan[p_name][1].size)],
                    "h0_precip_mm_max": round(float(np.nanmax(h0_out["precip_mm"])), 2),
                    "h0_tmax_mx2t3_c_max": round(float(np.nanmax(h0_out["tmax_mx2t3_c"])), 2),
                    "h0_tmax_2t_c_max": round(float(np.nanmax(h0_out["tmax_2t_c"])), 2),
                    "h0_sm_mean_m3m3_max": round(float(np.nanmax(h0_out["sm_mean_m3m3"])), 4),
                    "cakupan_jam_mx2t3_h0": int(h0_out["cakupan_jam_mx2t3"]),
                }

            dur = round(time.perf_counter() - t0, 2)
            now_dl = datetime.now(timezone.utc)
            info_terlambat = hitung_status_diambil_terlambat(run_date, now_dl, sorted(set(last_mods)))
            meta_obj = {
                "schema_version": "arsip_ifs_riwayat_h0_0p1_v1",
                "mode_arsip": "riwayat_h0",
                "dihitung_sebagai_arsip_penuh": False,
                "catatan": (
                    "Mode ringkas h=0 (0..24h, 25 pesan GRIB2) khusus jendela riwayat cuaca 13 hari "
                    "sebelum skoring prospektif pertama; TIDAK dihitung sebagai arsip penuh 0..96h."
                ),
                "run_date": run_date,
                "run_cycle": run_cycle,
                "downloaded_utc": now_dl.isoformat(),
                "diambil_terlambat": info_terlambat,
                "mirror_terpakai": sorted(sumber_terpakai),
                "last_modified_teramati": sorted(set(last_mods)),
                "steps_jam": list(steps),
                "params": list(PARAM_KUNCI_URUTAN),
                "bbox_3_pulau": BBOX_3_PULAU_0P1,
                "meta_grib_per_param": meta_grib_contoh,
                "jumlah_pesan_range": total_msgs,
                "total_unduh_range_bytes": total_range_bytes,
                "total_unduh_range_mib": round(total_range_bytes / (1024 * 1024), 2),
                "npz_path": str(h0_npz),
                "size_bytes_npz": sz_npz,
                "size_mib_npz": round(sz_npz / (1024 * 1024), 3),
                "sha256_npz": sha_npz,
                "durasi_detik": dur,
                "ringkasan_qc_3_pulau": qc_pulau,
                "jejak_pesan_range": jejak_pesan,
            }
            _tulis_teks_atomik(h0_meta, json.dumps(meta_obj, indent=2, ensure_ascii=False))

            catat_manifes_sha256(manifes_path, h0_npz, run_date, run_cycle, jenis="riwayat_h0_npz")
            catat_manifes_sha256(manifes_path, h0_meta, run_date, run_cycle, jenis="riwayat_h0_meta_json")

            return {
                "status": "BERHASIL_RIWAYAT_H0",
                "mode_arsip": "riwayat_h0",
                "dihitung_sebagai_arsip_penuh": False,
                "run_date": run_date,
                "run_cycle": run_cycle,
                "npz_path": str(h0_npz),
                "meta_path": str(h0_meta),
                "sha256_npz": sha_npz,
                "size_bytes_npz": sz_npz,
                "size_mib_npz": meta_obj["size_mib_npz"],
                "total_unduh_range_bytes": total_range_bytes,
                "total_unduh_range_mib": meta_obj["total_unduh_range_mib"],
                "diambil_terlambat": info_terlambat,
                "mirror_terpakai": meta_obj["mirror_terpakai"],
                "durasi_detik": dur,
                "ringkasan_qc_3_pulau": qc_pulau,
            }
        except Exception as exc:
            last_error = f"{type(exc).__name__}: {exc}"
            if percobaan < max_retries and not dry_run:
                time.sleep(float(retry_delay_s))

    if not dry_run:
        celah_rec = catat_celah_run(
            celah_path=celah_path,
            run_date=run_date,
            run_cycle=run_cycle,
            jumlah_percobaan=max_retries,
            alasan_gagal=f"[riwayat_h0] {last_error}",
            sumber_dicoba=sorted(sumber_terpakai) or [m[0] for m in mirror_urutan],
        )
        return {"status": "GAGAL_DICATAT_SEBAGAI_CELAH", "mode_arsip": "riwayat_h0", "celah": celah_rec}
    return {"status": "DRY_RUN_GAGAL", "mode_arsip": "riwayat_h0", "run_date": run_date, "alasan": last_error}


def jalankan_kejar_riwayat_h0(
    mulai: str,
    akhir: str,
    data_dir: Optional[Path] = None,
    run_cycle: str = DEFAULT_RUN_CYCLE,
    dry_run: bool = False,
    max_retries: int = 3,
    retry_delay_s: float = 20.0,
) -> Dict[str, Any]:
    """Mengambil rentang tanggal `[mulai..akhir]` dalam mode ringkas `riwayat_h0` (melewati arsip penuh valid)."""
    d0 = date.fromisoformat(mulai)
    d1 = date.fromisoformat(akhir)
    if d1 < d0:
        raise ValueError(f"Rentang tanggal riwayat_h0 tidak valid: {mulai}..{akhir}")

    t_start = time.perf_counter()
    rincian: List[Dict[str, Any]] = []
    n_penuh = n_h0_ada = n_baru = n_dry = n_gagal = 0
    total_range_bytes = 0
    total_npz_bytes = 0

    cur = d0
    while cur <= d1:
        tgl = cur.isoformat()
        res = unduh_riwayat_h0_run_00z(
            run_date=tgl,
            data_dir=data_dir,
            run_cycle=run_cycle,
            dry_run=dry_run,
            max_retries=max_retries,
            retry_delay_s=retry_delay_s,
        )
        st = str(res.get("status", ""))
        if st == "SUDAH_ADA_ARSIP_PENUH":
            n_penuh += 1
        elif st == "SUDAH_ADA_RIWAYAT_H0":
            n_h0_ada += 1
        elif st == "BERHASIL_RIWAYAT_H0":
            n_baru += 1
            total_range_bytes += int(res.get("total_unduh_range_bytes", 0))
            total_npz_bytes += int(res.get("size_bytes_npz", 0))
        elif st == "DRY_RUN_SIAP":
            n_dry += 1
            total_range_bytes += int(res.get("total_unduh_range_bytes", 0))
        else:
            n_gagal += 1
        rincian.append(res)
        print(
            f"[riwayat_h0] {tgl}: {st}"
            + (f" range={res.get('total_unduh_range_mib')} MiB npz={res.get('size_mib_npz')} MiB" if st == "BERHASIL_RIWAYAT_H0" else ""),
            flush=True,
        )
        cur += timedelta(days=1)

    return {
        "mode_arsip": "riwayat_h0",
        "dihitung_sebagai_arsip_penuh": False,
        "rentang": f"{d0.isoformat()}..{d1.isoformat()}",
        "dry_run": bool(dry_run),
        "durasi_total_detik": round(time.perf_counter() - t_start, 2),
        "ringkasan_jumlah": {
            "total_hari": (d1 - d0).days + 1,
            "sudah_ada_arsip_penuh": n_penuh,
            "sudah_ada_riwayat_h0": n_h0_ada,
            "berhasil_unduh_baru": n_baru,
            "dry_run_siap": n_dry,
            "gagal_atau_celah": n_gagal,
        },
        "total_unduh_range_bytes": total_range_bytes,
        "total_unduh_range_mib": round(total_range_bytes / (1024 * 1024), 2),
        "total_simpan_npz_bytes": total_npz_bytes,
        "total_simpan_npz_mib": round(total_npz_bytes / (1024 * 1024), 3),
        "rincian": rincian,
    }


def jalankan_kejar_ketinggalan(
    jumlah_hari: int = DEFAULT_HARI_CATCHUP,
    data_dir: Optional[Path] = None,
    run_cycle: str = DEFAULT_RUN_CYCLE,
    dry_run: bool = False,
    max_retries: int = 3,
    retry_delay_s: float = 60.0,
    sekarang_utc: Optional[datetime] = None,
    sertakan_hari_ini_paksa: bool = False,
    unduh_fn: Any = None,
) -> Dict[str, Any]:
    """
    Memeriksa N tanggal run `00z` terakhir (N <= 10) dan mengambil setiap tanggal yang belum ada
    atau gagal verifikasi SHA-256 dari sumber resmi yang SAMA (AWS S3 / CloudFront / portal ECMWF).
    Hanya mencatat ke `celah_run.jsonl` jika run tidak tersedia di mirror resmi mana pun.
    """
    now_u = sekarang_utc or datetime.now(timezone.utc)
    tgl_daftar = daftar_tanggal_catchup(now_u, jumlah_hari=jumlah_hari, sertakan_hari_ini_paksa=sertakan_hari_ini_paksa)
    dd = Path(data_dir) if data_dir else get_data_dir()
    arsip_root = dd / DEFAULT_SUBDIR_ARSIP
    fn_unduh = unduh_fn or unduh_arsip_mentah_run_00z

    ringkasan: List[Dict[str, Any]] = []
    n_sudah_ada = n_diunduh = n_dry_run_perlu = n_celah = 0

    for tgl in tgl_daftar:
        npz_path, meta_path = _jalur_arsip_run(arsip_root, tgl, run_cycle)
        sudah_valid = False
        if npz_path.exists() and meta_path.exists():
            try:
                meta_lama = json.loads(meta_path.read_text(encoding="utf-8"))
                if hitung_sha256_berkas(npz_path) == meta_lama.get("sha256_npz"):
                    sudah_valid = True
            except Exception:
                sudah_valid = False

        if sudah_valid:
            n_sudah_ada += 1
            ringkasan.append({"run_date": tgl, "status": "SUDAH_ADA_TERVERIFIKASI", "npz_path": str(npz_path)})
            continue

        res = fn_unduh(
            run_date=tgl,
            data_dir=dd,
            run_cycle=run_cycle,
            dry_run=dry_run,
            max_retries=max_retries,
            retry_delay_s=retry_delay_s,
        )
        st = str(res.get("status", ""))
        if st in ("BERHASIL", "SUDAH_ADA_TERVERIFIKASI"):
            n_diunduh += 1
        elif st == "DRY_RUN_SIAP":
            n_dry_run_perlu += 1
        else:
            n_celah += 1
        ringkasan.append({"run_date": tgl, **res})

    return {
        "waktu_jalan_utc": now_u.isoformat(),
        "dry_run": bool(dry_run),
        "jumlah_hari_diperiksa": len(tgl_daftar),
        "tanggal_diperiksa": tgl_daftar,
        "ringkasan_jumlah": {
            "sudah_ada_terverifikasi": n_sudah_ada,
            "berhasil_diunduh": n_diunduh,
            "dry_run_siap_diunduh": n_dry_run_perlu,
            "gagal_atau_celah": n_celah,
        },
        "rincian": ringkasan,
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Arsip prospektif cuaca mentah ECMWF Open Data IFS 0,1 deg (-sfc, run 00z) 3 pulau."
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_cek = sub.add_parser("periksa-tersedia", help="Cek run 00z terbaru yang tersedia & waktu rilis Last-Modified.")
    p_cek.add_argument("--tanggal", nargs="*", default=None, help="Daftar tanggal YYYY-MM-DD (default: hari ini & kemarin UTC).")

    p_unduh = sub.add_parser("unduh", help="Unduh potongan mentah 3 pulau via HTTP Range untuk satu run 00z.")
    p_unduh.add_argument("--run-date", default=None, help="Tanggal run UTC YYYY-MM-DD (default: hari ini UTC).")
    p_unduh.add_argument("--data-dir", type=Path, default=None)
    p_unduh.add_argument("--dry-run", action="store_true", help="Cek .index & ukuran byte saja tanpa menulis berkas.")
    p_unduh.add_argument("--max-retries", type=int, default=4)
    p_unduh.add_argument("--retry-delay-s", type=float, default=60.0)

    p_ver = sub.add_parser("verifikasi-manifes", help="Verifikasi 100%% SHA-256 pada manifest_sha256.jsonl.")
    p_ver.add_argument("--data-dir", type=Path, default=None)

    p_cu = sub.add_parser(
        "kejar-ketinggalan",
        help="Periksa N tanggal run terakhir (maks 10) dan ambil yang belum terarsip/gagal SHA-256.",
    )
    p_cu.add_argument("--jumlah-hari", type=int, default=DEFAULT_HARI_CATCHUP, help="Jumlah hari terakhir (1..10, default 7).")
    p_cu.add_argument("--data-dir", type=Path, default=None)
    p_cu.add_argument("--dry-run", action="store_true", help="Periksa status & .index tanpa menulis berkas.")
    p_cu.add_argument("--max-retries", type=int, default=3)
    p_cu.add_argument("--retry-delay-s", type=float, default=120.0)
    p_cu.add_argument("--sertakan-hari-ini", action="store_true", help="Paksa cek tanggal hari ini UTC meski < 09:45 UTC.")

    p_h0 = sub.add_parser(
        "kejar-riwayat-h0",
        help="Unduh mode ringkas riwayat_h0 (h=0, 0..24h, 25 pesan) untuk riwayat cuaca 13 hari sebelum skoring pertama.",
    )
    p_h0.add_argument("--mulai", required=True, help="Tanggal mulai YYYY-MM-DD (mis. 2026-12-18).")
    p_h0.add_argument("--akhir", required=True, help="Tanggal akhir YYYY-MM-DD (mis. 2026-12-27).")
    p_h0.add_argument("--data-dir", type=Path, default=None)
    p_h0.add_argument("--dry-run", action="store_true", help="Cek .index & ukuran byte saja tanpa menulis berkas.")
    p_h0.add_argument("--max-retries", type=int, default=3)
    p_h0.add_argument("--retry-delay-s", type=float, default=20.0)

    args = parser.parse_args(argv)

    if args.cmd == "periksa-tersedia":
        res = periksa_tersedia_run_00z(tanggal_cek=args.tanggal)
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0

    if args.cmd == "verifikasi-manifes":
        dd = Path(args.data_dir) if args.data_dir else get_data_dir()
        res = verifikasi_manifes_sha256(dd / DEFAULT_SUBDIR_ARSIP / "manifest_sha256.jsonl")
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0 if res["gagal"] == 0 else 1

    if args.cmd == "unduh":
        run_date = args.run_date or datetime.now(timezone.utc).date().isoformat()
        res = unduh_arsip_mentah_run_00z(
            run_date=run_date,
            data_dir=args.data_dir,
            dry_run=bool(args.dry_run),
            max_retries=int(args.max_retries),
            retry_delay_s=float(args.retry_delay_s),
        )
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0 if res.get("status") in ("BERHASIL", "SUDAH_ADA_TERVERIFIKASI", "DRY_RUN_SIAP") else 2

    if args.cmd == "kejar-ketinggalan":
        res = jalankan_kejar_ketinggalan(
            jumlah_hari=int(args.jumlah_hari),
            data_dir=args.data_dir,
            dry_run=bool(args.dry_run),
            max_retries=int(args.max_retries),
            retry_delay_s=float(args.retry_delay_s),
            sertakan_hari_ini_paksa=bool(args.sertakan_hari_ini),
        )
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0 if res["ringkasan_jumlah"]["gagal_atau_celah"] == 0 else 2

    if args.cmd == "kejar-riwayat-h0":
        res = jalankan_kejar_riwayat_h0(
            mulai=str(args.mulai),
            akhir=str(args.akhir),
            data_dir=args.data_dir,
            dry_run=bool(args.dry_run),
            max_retries=int(args.max_retries),
            retry_delay_s=float(args.retry_delay_s),
        )
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0 if res["ringkasan_jumlah"]["gagal_atau_celah"] == 0 else 2

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
