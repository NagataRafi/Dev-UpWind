# -*- coding: utf-8 -*-
"""
K1c/K1e: Uji saniti penurunan curah hujan harian UTC CDS ERA5-Land
(aturan `(d+1)T00:00:00Z * 1000` dengan penjepitan nilai negatif >= 0)
dengan perbandingan tiga arah pada sampel kecil 1 bulan (2024-08) di Kalimantan Tengah
(bbox 1,0 x 1,0 deg, <= 200 MB):
1. CDS `reanalysis-era5-land` (0,10 deg) vs CDS `reanalysis-era5-single-levels` (0,25 deg) [PEMBANDING UTAMA GERBANG]
2. Open-Meteo Archive `models=era5` vs CDS `reanalysis-era5-single-levels` (0,25 deg)
3. CDS `reanalysis-era5-land` (0,10 deg) vs Open-Meteo Archive `models=era5`

Konvensi CDS ERA5 single-levels (`total_precipitation`): akumulasi 1 jam yang berakhir
pada stempel waktu validitas (katalog resmi CDS), sehingga hujan harian UTC hari `d`
(00:00-24:00 UTC) adalah jumlah 24 langkah `dT01:00Z..dT23:00Z + (d+1)T00:00Z` kali 1000.

TIDAK membaca/mencetak `~/.cdsapirc` (dibaca internal oleh `cdsapi.Client()`).
Berkas .nc dan keluaran JSON disimpan di `<UPWIND_DATA_DIR>/era5/saniti_k1c/` (di luar git).
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import tempfile
import time
import urllib.request
import zipfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline.config import get_data_dir
from pipeline.kerawanan import agregasi_jam_ke_harian_utc, muat_konfigurasi_kerawanan

# Bbox kecil 1,0 x 1,0 deg di daratan Kalimantan Tengah (11 x 11 = 121 sel @ 0,1 deg)
# Format area CDS: [North, West, South, East]
BBOX_SANITI_CDS = [-2.0, 113.5, -3.0, 114.5]
# Titik koinsiden tepat antara grid 0,10 deg dan 0,25 deg (kelipatan 0,50 deg)
TITIK_KOINSIDEN: Tuple[Tuple[float, float], ...] = (
    (-2.0, 113.5),
    (-2.0, 114.0),
    (-2.0, 114.5),
    (-2.5, 113.5),
    (-2.5, 114.0),
    (-2.5, 114.5),
    (-3.0, 113.5),
    (-3.0, 114.0),
    (-3.0, 114.5),
)


def _ke_datetime_utc(ts: Any) -> datetime:
    if isinstance(ts, datetime):
        return ts.astimezone(timezone.utc) if ts.tzinfo else ts.replace(tzinfo=timezone.utc)
    s = str(ts).strip().replace("Z", "+00:00")
    dt = datetime.fromisoformat(s)
    return dt.astimezone(timezone.utc) if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def turunkan_harian_era5_land_utc(
    times_utc: Sequence[Any],
    tp_cum_m: Sequence[Optional[float]],
    t2m_k: Sequence[Optional[float]],
    swvl1_m3m3: Sequence[Optional[float]],
    min_jam_suhu: int = 18,
    min_jam_sm: int = 18,
    ambang_sm_air_m3m3: float = 0.005,
) -> Dict[str, Dict[str, Optional[float]]]:
    """
    Menurunkan nilai harian UTC dari deret per jam CDS ERA5-Land untuk satu titik sel:
    - `precip_sum_mm`: berdasarkan konvensi akumulasi 24 jam sejak 00:00 UTC pada
      CDS ERA5-Land, total hujan hari UTC `d` adalah nilai `total_precipitation`
      pada stempel `(d + 1)T00:00:00Z` (step 24) dalam meter dikali `1000.0`,
      dengan nilai negatif kecil (derau numerik) dijepit ke `0.0`.
      Stempel `00:00:00Z` hari `d` adalah total hari `d - 1`, BUKAN hari `d`.
    - `tmax_c`: maksimum 24 jam nilai sesaat `2m_temperature` pada `dT00..dT23`
      (minimal `min_jam_suhu` jam valid) dikurangi `273.15`.
    - `sm_mean_m3m3`: rata-rata 24 jam nilai sesaat `volumetric_soil_water_layer_1`
      pada `dT00..dT23` (minimal `min_jam_sm` jam valid); `< ambang_sm_air_m3m3` -> `None`.
    """
    n = len(times_utc)
    if not (len(tp_cum_m) == n and len(t2m_k) == n and len(swvl1_m3m3) == n):
        raise ValueError("Panjang deret times_utc, tp_cum_m, t2m_k, dan swvl1_m3m3 harus sama.")

    precip_harian: Dict[str, float] = {}
    bucket_t: Dict[str, List[float]] = {}
    bucket_s: Dict[str, List[float]] = {}
    semua_tgl: set[str] = set()

    for idx in range(n):
        dt = _ke_datetime_utc(times_utc[idx])
        tgl_str = dt.date().isoformat()
        semua_tgl.add(tgl_str)

        # Hujan ERA5-Land: stempel 00:00:00Z adalah akumulasi 24 jam penuh hari sebelumnya (d - 1)
        tp_v = tp_cum_m[idx]
        if dt.hour == 0 and dt.minute == 0 and dt.second == 0 and tp_v is not None and math.isfinite(float(tp_v)):
            hari_sebelumnya = (dt.date() - timedelta(days=1)).isoformat()
            mm_val = max(0.0, float(tp_v) * 1000.0)
            precip_harian[hari_sebelumnya] = mm_val

        tv = t2m_k[idx]
        if tv is not None and math.isfinite(float(tv)):
            bucket_t.setdefault(tgl_str, []).append(float(tv) - 273.15)

        sv = swvl1_m3m3[idx]
        if sv is not None and math.isfinite(float(sv)):
            bucket_s.setdefault(tgl_str, []).append(float(sv))

    out: Dict[str, Dict[str, Optional[float]]] = {}
    for tgl in sorted(semua_tgl):
        lt = bucket_t.get(tgl, [])
        ls = bucket_s.get(tgl, [])
        sm_val = float(sum(ls) / len(ls)) if len(ls) >= int(min_jam_sm) else None
        if sm_val is not None and ambang_sm_air_m3m3 > 0.0 and sm_val < ambang_sm_air_m3m3:
            sm_val = None
        out[tgl] = {
            "precip_sum_mm": precip_harian.get(tgl, None),
            "tmax_c": float(max(lt)) if len(lt) >= int(min_jam_suhu) else None,
            "sm_mean_m3m3": sm_val,
        }
    return out


def turunkan_hujan_harian_era5_cds_utc(
    times_utc: Sequence[Any],
    tp_hourly: Sequence[Optional[float]],
    batas_01_00: bool = True,
    skala: float = 1000.0,
    min_jam_hujan: int = 24,
) -> Dict[str, Optional[float]]:
    """
    Menurunkan curah hujan harian UTC (mm) dari deret akumulasi 1-jam CDS
    `reanalysis-era5-single-levels` (`total_precipitation` dalam meter -> `skala=1000.0`,
    atau mm/jam -> `skala=1.0`).

    Sesuai katalog resmi CDS `reanalysis-era5-single-levels`:
    "For the reanalysis, the accumulation period is over the 1 hour ending at the
    validity date and time."
    - Jika `batas_01_00=True` (baku, tepat 00:00-24:00 UTC): hari `d` menjumlahkan
      24 nilai validitas `dT01:00Z..dT23:00Z` dan `(d+1)T00:00Z` (stempel `00:00:00Z`
      adalah akumulasi jam 23:00-24:00 hari `d-1`).
    - Jika `batas_01_00=False` (diagnostik `00..23Z`): hari `d` menjumlahkan
      `dT00:00Z..dT23:00Z`.
    Nilai negatif kecil (derau numerik) dijepit ke `0.0` per langkah.
    Hari dengan jumlah jam valid `< min_jam_hujan` mengembalikan `None`.
    """
    n = len(times_utc)
    if len(tp_hourly) != n:
        raise ValueError("Panjang deret times_utc dan tp_hourly harus sama.")

    bucket: Dict[str, List[float]] = {}
    semua_tgl: set[str] = set()

    for idx in range(n):
        dt = _ke_datetime_utc(times_utc[idx])
        if batas_01_00 and dt.hour == 0 and dt.minute == 0 and dt.second == 0:
            tgl_target = (dt.date() - timedelta(days=1)).isoformat()
        else:
            tgl_target = dt.date().isoformat()
        semua_tgl.add(tgl_target)

        v = tp_hourly[idx]
        if v is not None and math.isfinite(float(v)):
            bucket.setdefault(tgl_target, []).append(max(0.0, float(v) * float(skala)))

    out: Dict[str, Optional[float]] = {}
    for tgl in sorted(semua_tgl):
        vals = bucket.get(tgl, [])
        out[tgl] = float(sum(vals)) if len(vals) >= int(min_jam_hujan) else None
    return out


def _pearson_aman(a: np.ndarray, b: np.ndarray) -> Optional[float]:
    if a.size < 2 or b.size < 2:
        return None
    if float(np.std(a)) == 0.0 or float(np.std(b)) == 0.0:
        return None
    val = float(np.corrcoef(a, b)[0, 1])
    return val if math.isfinite(val) else None


def hitung_perbandingan_hujan_dan_lag(
    seri_a: Mapping[Tuple[float, float], Mapping[str, Optional[float]]],
    seri_b: Mapping[Tuple[float, float], Mapping[str, Optional[float]]],
    titik_list: Sequence[Tuple[float, float]],
    tgl_list: Sequence[str],
    lags: Sequence[int] = (-1, 0, 1),
) -> Dict[str, Any]:
    """
    Menghitung metrik perbandingan curah hujan harian antara sumber A dan sumber B
    pada titik koinsiden:
    - rasio total bulanan (A / B)
    - korelasi Pearson sel-hari (sinkron lag 0)
    - korelasi Pearson rata-rata spasial harian (sinkron lag 0)
    - bias harian rata-rata (A - B, mm/hari) dan MAE (mm/hari)
    - korelasi pergeseran hari untuk setiap `shift` di `lags`:
      memasangkan `A(d)` dengan `B(d + shift hari)`.
    - diagnostik per titik.
    """
    pa: List[float] = []
    pb: List[float] = []
    for pt in titik_list:
        ma = seri_a.get(pt, {})
        mb = seri_b.get(pt, {})
        for tgl in tgl_list:
            va = ma.get(tgl)
            vb = mb.get(tgl)
            if va is not None and vb is not None and math.isfinite(float(va)) and math.isfinite(float(vb)):
                pa.append(float(va))
                pb.append(float(vb))

    arr_a = np.asarray(pa, dtype=np.float64)
    arr_b = np.asarray(pb, dtype=np.float64)
    tot_a = float(np.sum(arr_a)) if arr_a.size else 0.0
    tot_b = float(np.sum(arr_b)) if arr_b.size else 0.0
    rasio = float(tot_a / tot_b) if tot_b > 0.0 else float("nan")
    corr_sel = _pearson_aman(arr_a, arr_b)
    bias = float(np.mean(arr_a - arr_b)) if arr_a.size else float("nan")
    mae = float(np.mean(np.abs(arr_a - arr_b))) if arr_a.size else float("nan")

    # Rata-rata spasial harian pada tanggal di mana semua titik valid
    sp_a: List[float] = []
    sp_b: List[float] = []
    for tgl in tgl_list:
        va_list = [seri_a.get(pt, {}).get(tgl) for pt in titik_list]
        vb_list = [seri_b.get(pt, {}).get(tgl) for pt in titik_list]
        if all(v is not None and math.isfinite(float(v)) for v in va_list) and all(
            v is not None and math.isfinite(float(v)) for v in vb_list
        ):
            sp_a.append(float(np.mean([float(v) for v in va_list])))
            sp_b.append(float(np.mean([float(v) for v in vb_list])))
    corr_spasial = _pearson_aman(np.asarray(sp_a, dtype=np.float64), np.asarray(sp_b, dtype=np.float64))

    # Korelasi pergeseran hari: A(d) vs B(d + shift)
    tgl_set = set(tgl_list)
    korelasi_lag: Dict[str, Dict[str, Any]] = {}
    for shift in lags:
        la: List[float] = []
        lb: List[float] = []
        lsp_a: List[float] = []
        lsp_b: List[float] = []
        for tgl in tgl_list:
            d_obj = date.fromisoformat(tgl)
            tgl_b = (d_obj + timedelta(days=int(shift))).isoformat()
            if tgl_b not in tgl_set:
                continue
            va_h: List[float] = []
            vb_h: List[float] = []
            semua_ok = True
            for pt in titik_list:
                va = seri_a.get(pt, {}).get(tgl)
                vb = seri_b.get(pt, {}).get(tgl_b)
                if va is not None and vb is not None and math.isfinite(float(va)) and math.isfinite(float(vb)):
                    la.append(float(va))
                    lb.append(float(vb))
                    va_h.append(float(va))
                    vb_h.append(float(vb))
                else:
                    semua_ok = False
            if semua_ok and va_h:
                lsp_a.append(float(np.mean(va_h)))
                lsp_b.append(float(np.mean(vb_h)))

        c_sel = _pearson_aman(np.asarray(la, dtype=np.float64), np.asarray(lb, dtype=np.float64))
        c_sp = _pearson_aman(np.asarray(lsp_a, dtype=np.float64), np.asarray(lsp_b, dtype=np.float64))
        kunci = f"{shift:+d}" if shift != 0 else "0"
        korelasi_lag[kunci] = {
            "definisi": f"A(d) vs B(d{shift:+d})" if shift != 0 else "A(d) vs B(d)",
            "n_pasangan_sel_hari": len(la),
            "n_hari_spasial": len(lsp_a),
            "korelasi_pearson_sel_hari": round(c_sel, 4) if c_sel is not None else None,
            "korelasi_pearson_rata_spasial_harian": round(c_sp, 4) if c_sp is not None else None,
        }

    # Diagnostik per titik
    per_titik: List[Dict[str, Any]] = []
    for pt in titik_list:
        ta: List[float] = []
        tb: List[float] = []
        for tgl in tgl_list:
            va = seri_a.get(pt, {}).get(tgl)
            vb = seri_b.get(pt, {}).get(tgl)
            if va is not None and vb is not None and math.isfinite(float(va)) and math.isfinite(float(vb)):
                ta.append(float(va))
                tb.append(float(vb))
        aa = np.asarray(ta, dtype=np.float64)
        ab = np.asarray(tb, dtype=np.float64)
        sa = float(np.sum(aa)) if aa.size else 0.0
        sb = float(np.sum(ab)) if ab.size else 0.0
        cp = _pearson_aman(aa, ab)
        per_titik.append(
            {
                "lat": pt[0],
                "lon": pt[1],
                "n_hari": int(aa.size),
                "total_a_mm": round(sa, 3),
                "total_b_mm": round(sb, 3),
                "rasio_a_per_b": round(sa / sb, 4) if sb > 0.0 else None,
                "korelasi_pearson": round(cp, 4) if cp is not None else None,
                "bias_harian_a_minus_b_mm": round(float(np.mean(aa - ab)), 4) if aa.size else None,
                "mae_harian_mm": round(float(np.mean(np.abs(aa - ab))), 4) if aa.size else None,
            }
        )

    n_pt = max(1, len(titik_list))
    return {
        "n_pasangan_sel_hari": int(arr_a.size),
        "total_bulanan_rata_titik_a_mm": round(tot_a / n_pt, 3),
        "total_bulanan_rata_titik_b_mm": round(tot_b / n_pt, 3),
        "rasio_total_bulanan_a_per_b": round(rasio, 4) if math.isfinite(rasio) else None,
        "korelasi_pearson_sel_hari": round(corr_sel, 4) if corr_sel is not None else None,
        "korelasi_pearson_rata_spasial_harian": round(corr_spasial, 4) if corr_spasial is not None else None,
        "bias_harian_a_minus_b_mm": round(bias, 4) if math.isfinite(bias) else None,
        "mae_harian_mm": round(mae, 4) if math.isfinite(mae) else None,
        "korelasi_lag_hari": korelasi_lag,
        "per_titik": per_titik,
    }


def _ekstrak_netcdf_files(path: Path, tmp_dir: Path) -> List[Path]:
    with open(path, "rb") as f:
        magic = f.read(4)
    if magic[:2] == b"PK":
        hasil: List[Path] = []
        with zipfile.ZipFile(path, "r") as zf:
            for member in zf.namelist():
                if member.endswith(".nc"):
                    hasil.append(Path(zf.extract(member, path=tmp_dir)))
        return hasil
    return [path]


def _baca_era5_land_nc_ke_harian_per_titik(
    nc_paths: Sequence[Path],
    titik_list: Sequence[Tuple[float, float]],
) -> Tuple[Dict[Tuple[float, float], Dict[str, Dict[str, Optional[float]]]], Dict[str, Any]]:
    import netCDF4  # type: ignore

    # Kumpulkan deret waktu tergabung dari satu atau lebih berkas .nc (mis. 2024-08 + 2024-09-01)
    by_ts: Dict[datetime, Dict[str, Tuple[np.ndarray, np.ndarray, np.ndarray]]] = {}
    lats_ref: Optional[np.ndarray] = None
    lons_ref: Optional[np.ndarray] = None

    with tempfile.TemporaryDirectory() as td:
        expanded: List[Path] = []
        for p in nc_paths:
            expanded.extend(_ekstrak_netcdf_files(Path(p), Path(td)))

        for fp in expanded:
            with netCDF4.Dataset(fp, "r") as ds:
                lat_name = "latitude" if "latitude" in ds.variables else "lat"
                lon_name = "longitude" if "longitude" in ds.variables else "lon"
                time_name = "valid_time" if "valid_time" in ds.variables else "time"
                lats = np.asarray(ds.variables[lat_name][:], dtype=np.float64)
                lons = np.asarray(ds.variables[lon_name][:], dtype=np.float64)
                if lats_ref is None:
                    lats_ref, lons_ref = lats, lons
                tvar = ds.variables[time_name]
                dt_list = netCDF4.num2date(tvar[:], tvar.units, getattr(tvar, "calendar", "standard"))

                def _read_var(vname: str) -> Optional[np.ndarray]:
                    if vname not in ds.variables:
                        return None
                    arr = np.ma.filled(ds.variables[vname][:], np.nan).astype(np.float64)
                    return arr

                tp = _read_var("tp")
                if tp is None:
                    tp = _read_var("total_precipitation")
                t2m = _read_var("t2m")
                if t2m is None:
                    t2m = _read_var("2m_temperature")
                sw = _read_var("swvl1")
                if sw is None:
                    sw = _read_var("volumetric_soil_water_layer_1")

                for idx, d_obj in enumerate(dt_list):
                    dt_utc = datetime(
                        d_obj.year, d_obj.month, d_obj.day, d_obj.hour, d_obj.minute, d_obj.second, tzinfo=timezone.utc
                    )
                    cur = by_ts.setdefault(dt_utc, {})
                    if tp is not None:
                        cur["tp"] = (lats, lons, tp[idx])
                    if t2m is not None:
                        cur["t2m"] = (lats, lons, t2m[idx])
                    if sw is not None:
                        cur["sw"] = (lats, lons, sw[idx])

    assert lats_ref is not None and lons_ref is not None
    sorted_ts = sorted(by_ts.keys())

    hasil: Dict[Tuple[float, float], Dict[str, Dict[str, Optional[float]]]] = {}
    cocok_titik: List[Dict[str, float]] = []
    for lat_t, lon_t in titik_list:
        r = int(np.argmin(np.abs(lats_ref - lat_t)))
        c = int(np.argmin(np.abs(lons_ref - lon_t)))
        cocok_titik.append(
            {
                "target_lat": lat_t,
                "target_lon": lon_t,
                "grid_lat": round(float(lats_ref[r]), 5),
                "grid_lon": round(float(lons_ref[c]), 5),
                "jarak_deg": round(float(max(abs(lats_ref[r] - lat_t), abs(lons_ref[c] - lon_t))), 6),
            }
        )
        tp_seq: List[Optional[float]] = []
        t2m_seq: List[Optional[float]] = []
        sw_seq: List[Optional[float]] = []
        for ts in sorted_ts:
            slot = by_ts[ts]
            v_tp = float(slot["tp"][2][r, c]) if "tp" in slot else float("nan")
            v_t2 = float(slot["t2m"][2][r, c]) if "t2m" in slot else float("nan")
            v_sw = float(slot["sw"][2][r, c]) if "sw" in slot else float("nan")
            tp_seq.append(v_tp if math.isfinite(v_tp) else None)
            t2m_seq.append(v_t2 if math.isfinite(v_t2) else None)
            sw_seq.append(v_sw if math.isfinite(v_sw) else None)
        hasil[(lat_t, lon_t)] = turunkan_harian_era5_land_utc(sorted_ts, tp_seq, t2m_seq, sw_seq)
    meta_grid = {
        "n_stempel_waktu": len(sorted_ts),
        "max_jarak_grid_deg": max((x["jarak_deg"] for x in cocok_titik), default=0.0),
        "cocok_titik": cocok_titik,
    }
    return hasil, meta_grid


def _baca_era5_single_nc_ke_hujan_harian_per_titik(
    nc_paths: Sequence[Path],
    titik_list: Sequence[Tuple[float, float]],
) -> Tuple[
    Dict[Tuple[float, float], Dict[str, Optional[float]]],
    Dict[Tuple[float, float], Dict[str, Optional[float]]],
    Dict[str, Any],
]:
    """
    Membaca berkas NetCDF CDS `reanalysis-era5-single-levels` (`total_precipitation`)
    dan menurunkan curah hujan harian UTC dalam dua konvensi:
    - `harian_01_00`: jumlah 24 langkah `dT01..dT23 + (d+1)T00` (konvensi resmi 00:00-24:00 UTC)
    - `harian_00_23`: jumlah 24 langkah `dT00..dT23` (diagnostik pembanding)
    """
    import netCDF4  # type: ignore

    by_ts: Dict[datetime, np.ndarray] = {}
    lats_ref: Optional[np.ndarray] = None
    lons_ref: Optional[np.ndarray] = None

    with tempfile.TemporaryDirectory() as td:
        expanded: List[Path] = []
        for p in nc_paths:
            expanded.extend(_ekstrak_netcdf_files(Path(p), Path(td)))

        for fp in expanded:
            with netCDF4.Dataset(fp, "r") as ds:
                lat_name = "latitude" if "latitude" in ds.variables else "lat"
                lon_name = "longitude" if "longitude" in ds.variables else "lon"
                time_name = "valid_time" if "valid_time" in ds.variables else "time"
                lats = np.asarray(ds.variables[lat_name][:], dtype=np.float64)
                lons = np.asarray(ds.variables[lon_name][:], dtype=np.float64)
                if lats_ref is None:
                    lats_ref, lons_ref = lats, lons
                tvar = ds.variables[time_name]
                dt_list = netCDF4.num2date(tvar[:], tvar.units, getattr(tvar, "calendar", "standard"))

                vname = "tp" if "tp" in ds.variables else "total_precipitation"
                tp = np.ma.filled(ds.variables[vname][:], np.nan).astype(np.float64)

                for idx, d_obj in enumerate(dt_list):
                    dt_utc = datetime(
                        d_obj.year, d_obj.month, d_obj.day, d_obj.hour, d_obj.minute, d_obj.second, tzinfo=timezone.utc
                    )
                    by_ts[dt_utc] = tp[idx]

    assert lats_ref is not None and lons_ref is not None
    sorted_ts = sorted(by_ts.keys())

    harian_01_00: Dict[Tuple[float, float], Dict[str, Optional[float]]] = {}
    harian_00_23: Dict[Tuple[float, float], Dict[str, Optional[float]]] = {}
    cocok_titik: List[Dict[str, float]] = []
    for lat_t, lon_t in titik_list:
        r = int(np.argmin(np.abs(lats_ref - lat_t)))
        c = int(np.argmin(np.abs(lons_ref - lon_t)))
        cocok_titik.append(
            {
                "target_lat": lat_t,
                "target_lon": lon_t,
                "grid_lat": round(float(lats_ref[r]), 5),
                "grid_lon": round(float(lons_ref[c]), 5),
                "jarak_deg": round(float(max(abs(lats_ref[r] - lat_t), abs(lons_ref[c] - lon_t))), 6),
            }
        )
        tp_seq: List[Optional[float]] = []
        for ts in sorted_ts:
            v = float(by_ts[ts][r, c])
            tp_seq.append(v if math.isfinite(v) else None)
        harian_01_00[(lat_t, lon_t)] = turunkan_hujan_harian_era5_cds_utc(
            sorted_ts, tp_seq, batas_01_00=True, skala=1000.0
        )
        harian_00_23[(lat_t, lon_t)] = turunkan_hujan_harian_era5_cds_utc(
            sorted_ts, tp_seq, batas_01_00=False, skala=1000.0
        )
    meta_grid = {
        "n_stempel_waktu": len(sorted_ts),
        "max_jarak_grid_deg": max((x["jarak_deg"] for x in cocok_titik), default=0.0),
        "cocok_titik": cocok_titik,
    }
    return harian_01_00, harian_00_23, meta_grid


def unduh_sampel_cds_era5_land(out_dir: Path, tahun: int = 2024, bulan: int = 8) -> Tuple[List[Path], Dict[str, Any]]:
    """Mengunduh 1 bulan + 1 hari berikutnya (00:00Z untuk step 24 hari terakhir) dari CDS ERA5-Land."""
    import cdsapi  # type: ignore

    out_dir.mkdir(parents=True, exist_ok=True)
    f_bln = out_dir / f"era5_land_kalteng_{tahun}_{bulan:02d}.nc"
    # Hari pertama bulan berikut untuk mendapatkan stempel (d_akhir + 1)T00:00:00Z
    next_y, next_m = (tahun + 1, 1) if bulan == 12 else (tahun, bulan + 1)
    f_next = out_dir / f"era5_land_kalteng_{next_y}_{next_m:02d}_d01.nc"

    client = cdsapi.Client()
    t0 = time.perf_counter()
    if not f_bln.exists() or f_bln.stat().st_size == 0:
        req_bln = {
            "variable": ["total_precipitation", "2m_temperature", "volumetric_soil_water_layer_1"],
            "year": f"{tahun:04d}",
            "month": f"{bulan:02d}",
            "day": [f"{d:02d}" for d in range(1, 32)],
            "time": [f"{h:02d}:00" for h in range(24)],
            "data_format": "netcdf",
            "download_format": "unarchived",
            "area": BBOX_SANITI_CDS,
        }
        tmp = f_bln.with_suffix(".part")
        client.retrieve("reanalysis-era5-land", req_bln, str(tmp))
        tmp.replace(f_bln)

    if not f_next.exists() or f_next.stat().st_size == 0:
        req_next = {
            "variable": ["total_precipitation", "2m_temperature", "volumetric_soil_water_layer_1"],
            "year": f"{next_y:04d}",
            "month": f"{next_m:02d}",
            "day": ["01"],
            "time": ["00:00"],
            "data_format": "netcdf",
            "download_format": "unarchived",
            "area": BBOX_SANITI_CDS,
        }
        tmp2 = f_next.with_suffix(".part")
        client.retrieve("reanalysis-era5-land", req_next, str(tmp2))
        tmp2.replace(f_next)
    t1 = time.perf_counter()

    tot_bytes = f_bln.stat().st_size + f_next.stat().st_size
    if tot_bytes > 200 * 1024 * 1024:
        raise RuntimeError(f"Ukuran sampel ERA5-Land melebihi 200 MB: {tot_bytes} B")

    meta = {
        "dataset": "reanalysis-era5-land",
        "files": [str(f_bln), str(f_next)],
        "ukuran_total_byte": tot_bytes,
        "ukuran_total_mb": round(tot_bytes / (1024**2), 3),
        "waktu_unduh_detik": round(t1 - t0, 2),
    }
    return [f_bln, f_next], meta


def unduh_sampel_cds_era5_single_levels(
    out_dir: Path, tahun: int = 2024, bulan: int = 8
) -> Tuple[List[Path], Dict[str, Any]]:
    """
    Mengunduh 1 bulan + 1 jam pertama bulan berikut (00:00Z untuk jam 23-24 UTC hari terakhir)
    dari CDS `reanalysis-era5-single-levels` (`total_precipitation`, 0,25 deg).
    """
    import cdsapi  # type: ignore

    out_dir.mkdir(parents=True, exist_ok=True)
    f_bln = out_dir / f"era5_single_kalteng_{tahun}_{bulan:02d}.nc"
    next_y, next_m = (tahun + 1, 1) if bulan == 12 else (tahun, bulan + 1)
    f_next = out_dir / f"era5_single_kalteng_{next_y}_{next_m:02d}_d01.nc"

    client = cdsapi.Client()
    t0 = time.perf_counter()
    if not f_bln.exists() or f_bln.stat().st_size == 0:
        req_bln = {
            "product_type": ["reanalysis"],
            "variable": ["total_precipitation"],
            "year": [f"{tahun:04d}"],
            "month": [f"{bulan:02d}"],
            "day": [f"{d:02d}" for d in range(1, 32)],
            "time": [f"{h:02d}:00" for h in range(24)],
            "data_format": "netcdf",
            "download_format": "unarchived",
            "area": BBOX_SANITI_CDS,
        }
        tmp = f_bln.with_suffix(".part")
        client.retrieve("reanalysis-era5-single-levels", req_bln, str(tmp))
        tmp.replace(f_bln)

    if not f_next.exists() or f_next.stat().st_size == 0:
        req_next = {
            "product_type": ["reanalysis"],
            "variable": ["total_precipitation"],
            "year": [f"{next_y:04d}"],
            "month": [f"{next_m:02d}"],
            "day": ["01"],
            "time": ["00:00"],
            "data_format": "netcdf",
            "download_format": "unarchived",
            "area": BBOX_SANITI_CDS,
        }
        tmp2 = f_next.with_suffix(".part")
        client.retrieve("reanalysis-era5-single-levels", req_next, str(tmp2))
        tmp2.replace(f_next)
    t1 = time.perf_counter()

    tot_bytes = f_bln.stat().st_size + f_next.stat().st_size
    if tot_bytes > 200 * 1024 * 1024:
        raise RuntimeError(f"Ukuran sampel ERA5 single-levels melebihi 200 MB: {tot_bytes} B")

    meta = {
        "dataset": "reanalysis-era5-single-levels",
        "files": [str(f_bln), str(f_next)],
        "ukuran_total_byte": tot_bytes,
        "ukuran_total_mb": round(tot_bytes / (1024**2), 3),
        "waktu_unduh_detik": round(t1 - t0, 2),
    }
    return [f_bln, f_next], meta


def _ambil_era5_open_meteo(
    titik_list: Sequence[Tuple[float, float]],
    start_date: str,
    end_date_plus1: str,
    cfg: Mapping[str, Any],
) -> Tuple[
    Dict[Tuple[float, float], Dict[str, Dict[str, Optional[float]]]],
    Dict[Tuple[float, float], Dict[str, Optional[float]]],
    Dict[Tuple[float, float], Dict[str, Optional[float]]],
    Dict[str, Any],
]:
    lats_s = ",".join(f"{lat:.4f}" for lat, _ in titik_list)
    lons_s = ",".join(f"{lon:.4f}" for _, lon in titik_list)
    url = (
        f"{cfg['api']['open_meteo_archive_url']}?latitude={lats_s}&longitude={lons_s}"
        f"&start_date={start_date}&end_date={end_date_plus1}"
        "&hourly=precipitation,temperature_2m,soil_moisture_0_to_7cm&models=era5&timezone=UTC"
    )
    req = urllib.request.Request(url, headers={"User-Agent": "Upwind-Saniti-K1e/1.0"})
    with urllib.request.urlopen(req, timeout=90) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    if not isinstance(payload, list):
        payload = [payload]

    out_v1: Dict[Tuple[float, float], Dict[str, Dict[str, Optional[float]]]] = {}
    out_p_01_00: Dict[Tuple[float, float], Dict[str, Optional[float]]] = {}
    out_p_00_23: Dict[Tuple[float, float], Dict[str, Optional[float]]] = {}
    cocok_titik: List[Dict[str, float]] = []
    for pt, r in zip(titik_list, payload):
        hr = r.get("hourly") or {}
        times = hr.get("time") or []
        precip = hr.get("precipitation") or []
        out_v1[pt] = agregasi_jam_ke_harian_utc(
            times_iso_utc=times,
            precip_mm=precip,
            temp_c=hr.get("temperature_2m") or [],
            sm_m3m3=hr.get("soil_moisture_0_to_7cm") or [],
            cfg=cfg,
        )
        out_p_01_00[pt] = turunkan_hujan_harian_era5_cds_utc(times, precip, batas_01_00=True, skala=1.0)
        out_p_00_23[pt] = turunkan_hujan_harian_era5_cds_utc(times, precip, batas_01_00=False, skala=1.0)
        glat = float(r.get("latitude", pt[0]))
        glon = float(r.get("longitude", pt[1]))
        cocok_titik.append(
            {
                "target_lat": pt[0],
                "target_lon": pt[1],
                "grid_lat": round(glat, 5),
                "grid_lon": round(glon, 5),
                "jarak_deg": round(float(max(abs(glat - pt[0]), abs(glon - pt[1]))), 6),
            }
        )
    meta = {
        "sumber": "Open-Meteo Archive models=era5",
        "max_jarak_grid_deg": max((x["jarak_deg"] for x in cocok_titik), default=0.0),
        "cocok_titik": cocok_titik,
    }
    return out_v1, out_p_01_00, out_p_00_23, meta


def jalankan_uji_saniti(out_dir: Path, tahun: int = 2024, bulan: int = 8) -> Dict[str, Any]:
    cfg = muat_konfigurasi_kerawanan()
    nc_e5l_paths, cds_e5l_meta = unduh_sampel_cds_era5_land(out_dir, tahun=tahun, bulan=bulan)
    nc_e5_paths, cds_e5_meta = unduh_sampel_cds_era5_single_levels(out_dir, tahun=tahun, bulan=bulan)

    tot_semua_cds_bytes = int(cds_e5l_meta["ukuran_total_byte"]) + int(cds_e5_meta["ukuran_total_byte"])
    if tot_semua_cds_bytes > 200 * 1024 * 1024:
        raise RuntimeError(f"Total unduhan CDS melebihi 200 MB: {tot_semua_cds_bytes} B")

    e5l_harian, grid_e5l_meta = _baca_era5_land_nc_ke_harian_per_titik(nc_e5l_paths, TITIK_KOINSIDEN)
    e5_cds_01_00, e5_cds_00_23, grid_e5_meta = _baca_era5_single_nc_ke_hujan_harian_per_titik(
        nc_e5_paths, TITIK_KOINSIDEN
    )

    d_start = date(tahun, bulan, 1)
    next_y, next_m = (tahun + 1, 1) if bulan == 12 else (tahun, bulan + 1)
    d_next = date(next_y, next_m, 1)
    d_end = d_next - timedelta(days=1)
    tgl_list = [(d_start + timedelta(days=k)).isoformat() for k in range((d_end - d_start).days + 1)]

    om_v1, om_01_00, om_00_23, grid_om_meta = _ambil_era5_open_meteo(
        TITIK_KOINSIDEN, d_start.isoformat(), d_next.isoformat(), cfg
    )

    # Ekstrak peta hujan murni dari ERA5-Land
    e5l_precip: Dict[Tuple[float, float], Dict[str, Optional[float]]] = {
        pt: {tgl: e5l_harian[pt].get(tgl, {}).get("precip_sum_mm") for tgl in tgl_list} for pt in TITIK_KOINSIDEN
    }

    # Perbandingan 3 arah utama (konvensi resmi 00:00-24:00 UTC: dT01..dT23 + (d+1)T00)
    cmp_e5l_vs_e5cds = hitung_perbandingan_hujan_dan_lag(e5l_precip, e5_cds_01_00, TITIK_KOINSIDEN, tgl_list)
    cmp_om_vs_e5cds = hitung_perbandingan_hujan_dan_lag(om_01_00, e5_cds_01_00, TITIK_KOINSIDEN, tgl_list)
    cmp_e5l_vs_om = hitung_perbandingan_hujan_dan_lag(e5l_precip, om_01_00, TITIK_KOINSIDEN, tgl_list)

    # Diagnostik sensitivitas konvensi batas jam (00..23Z vs 01..00Z)
    cmp_e5l_vs_e5cds_00_23 = hitung_perbandingan_hujan_dan_lag(e5l_precip, e5_cds_00_23, TITIK_KOINSIDEN, tgl_list)
    cmp_om0023_vs_e5cds0023 = hitung_perbandingan_hujan_dan_lag(om_00_23, e5_cds_00_23, TITIK_KOINSIDEN, tgl_list)
    cmp_e5l_vs_om0023 = hitung_perbandingan_hujan_dan_lag(e5l_precip, om_00_23, TITIK_KOINSIDEN, tgl_list)

    # GERBANG UTAMA (TETAP, TIDAK DILONGGARKAN): CDS ERA5-Land vs CDS ERA5 single-levels
    rasio_utama = cmp_e5l_vs_e5cds["rasio_total_bulanan_a_per_b"]
    corr_utama = cmp_e5l_vs_e5cds["korelasi_pearson_sel_hari"]
    lolos_rasio = bool(rasio_utama is not None and 0.7 <= rasio_utama <= 1.4)
    lolos_korelasi = bool(corr_utama is not None and corr_utama >= 0.80)
    lolos_gerbang = bool(lolos_rasio and lolos_korelasi)

    # Cek tambahan tmax dan sm (ERA5-Land CDS vs Open-Meteo ERA5)
    t_e5l: List[float] = []
    t_om: List[float] = []
    s_e5l: List[float] = []
    s_om: List[float] = []
    for pt in TITIK_KOINSIDEN:
        for tgl in tgl_list:
            rl = e5l_harian[pt].get(tgl, {})
            r5 = om_v1[pt].get(tgl, {})
            if rl.get("tmax_c") is not None and r5.get("tmax_c") is not None:
                t_e5l.append(float(rl["tmax_c"]))
                t_om.append(float(r5["tmax_c"]))
            if rl.get("sm_mean_m3m3") is not None and r5.get("sm_mean_m3m3") is not None:
                s_e5l.append(float(rl["sm_mean_m3m3"]))
                s_om.append(float(r5["sm_mean_m3m3"]))

    hasil = {
        "periode": f"{d_start.isoformat()}..{d_end.isoformat()}",
        "bbox_cds_nwse": BBOX_SANITI_CDS,
        "jumlah_titik_koinsiden": len(TITIK_KOINSIDEN),
        "konvensi_harian_utc": {
            "era5_land_cds": "(d+1)T00:00:00Z * 1000 (step 24, akumulasi 00:00-24:00 UTC), jepit >= 0",
            "era5_single_levels_cds": "jumlah 24 langkah dT01:00Z..dT23:00Z + (d+1)T00:00Z * 1000 (akumulasi 1-jam berakhir pada valid_time), jepit >= 0",
            "open_meteo_era5": "jumlah 24 langkah dT01:00Z..dT23:00Z + (d+1)T00:00Z (utama) dan dT00:00Z..dT23:00Z (diagnostik v1)",
        },
        "cds_meta": {
            "era5_land": cds_e5l_meta,
            "era5_single_levels": cds_e5_meta,
            "total_gabungan_byte": tot_semua_cds_bytes,
            "total_gabungan_mb": round(tot_semua_cds_bytes / (1024**2), 3),
        },
        "pencocokan_grid": {
            "era5_land_cds": grid_e5l_meta,
            "era5_single_levels_cds": grid_e5_meta,
            "open_meteo_era5": grid_om_meta,
        },
        "gerbang_saniti_utama": {
            "pembanding": "CDS ERA5-Land (0,10 deg) vs CDS ERA5 single-levels (0,25 deg)",
            "ambang_rasio": [0.7, 1.4],
            "ambang_korelasi_sel_hari": 0.80,
            "rasio_terukur": rasio_utama,
            "korelasi_sel_hari_terukur": corr_utama,
            "lolos_rasio": lolos_rasio,
            "lolos_korelasi": lolos_korelasi,
            "lolos_gerbang_saniti": lolos_gerbang,
        },
        "perbandingan_tiga_arah_01_00_utc": {
            "era5_land_cds_vs_era5_cds": cmp_e5l_vs_e5cds,
            "open_meteo_era5_vs_era5_cds": cmp_om_vs_e5cds,
            "era5_land_cds_vs_open_meteo_era5": cmp_e5l_vs_om,
        },
        "diagnostik_konvensi_00_23_utc": {
            "era5_land_cds_vs_era5_cds_00_23": {
                "rasio_total_bulanan_a_per_b": cmp_e5l_vs_e5cds_00_23["rasio_total_bulanan_a_per_b"],
                "korelasi_pearson_sel_hari": cmp_e5l_vs_e5cds_00_23["korelasi_pearson_sel_hari"],
                "korelasi_pearson_rata_spasial_harian": cmp_e5l_vs_e5cds_00_23["korelasi_pearson_rata_spasial_harian"],
                "bias_harian_a_minus_b_mm": cmp_e5l_vs_e5cds_00_23["bias_harian_a_minus_b_mm"],
                "mae_harian_mm": cmp_e5l_vs_e5cds_00_23["mae_harian_mm"],
                "korelasi_lag_hari": cmp_e5l_vs_e5cds_00_23["korelasi_lag_hari"],
            },
            "open_meteo_00_23_vs_era5_cds_00_23": {
                "rasio_total_bulanan_a_per_b": cmp_om0023_vs_e5cds0023["rasio_total_bulanan_a_per_b"],
                "korelasi_pearson_sel_hari": cmp_om0023_vs_e5cds0023["korelasi_pearson_sel_hari"],
                "korelasi_pearson_rata_spasial_harian": cmp_om0023_vs_e5cds0023["korelasi_pearson_rata_spasial_harian"],
                "bias_harian_a_minus_b_mm": cmp_om0023_vs_e5cds0023["bias_harian_a_minus_b_mm"],
                "mae_harian_mm": cmp_om0023_vs_e5cds0023["mae_harian_mm"],
                "korelasi_lag_hari": cmp_om0023_vs_e5cds0023["korelasi_lag_hari"],
            },
            "era5_land_cds_vs_open_meteo_00_23": {
                "rasio_total_bulanan_a_per_b": cmp_e5l_vs_om0023["rasio_total_bulanan_a_per_b"],
                "korelasi_pearson_sel_hari": cmp_e5l_vs_om0023["korelasi_pearson_sel_hari"],
                "korelasi_pearson_rata_spasial_harian": cmp_e5l_vs_om0023["korelasi_pearson_rata_spasial_harian"],
                "bias_harian_a_minus_b_mm": cmp_e5l_vs_om0023["bias_harian_a_minus_b_mm"],
                "mae_harian_mm": cmp_e5l_vs_om0023["mae_harian_mm"],
                "korelasi_lag_hari": cmp_e5l_vs_om0023["korelasi_lag_hari"],
            },
        },
        "cek_tambahan_tmax_dan_sm_vs_open_meteo": {
            "n_tmax": len(t_e5l),
            "bias_tmax_e5l_minus_om_c": round(float(np.mean(np.asarray(t_e5l) - np.asarray(t_om))), 4) if t_e5l else None,
            "korelasi_tmax": round(float(np.corrcoef(t_e5l, t_om)[0, 1]), 4) if len(t_e5l) > 1 else None,
            "n_sm": len(s_e5l),
            "bias_sm_e5l_minus_om": round(float(np.mean(np.asarray(s_e5l) - np.asarray(s_om))), 5) if s_e5l else None,
            "korelasi_sm": round(float(np.corrcoef(s_e5l, s_om)[0, 1]), 4) if len(s_e5l) > 1 else None,
        },
    }
    out_json = out_dir / "hasil_saniti_era5_land.json"
    out_json.write_text(json.dumps(hasil, indent=2, ensure_ascii=False), encoding="utf-8")
    return hasil


def main(argv: Sequence[str] | None = None) -> int:
    data_dir = get_data_dir()
    parser = argparse.ArgumentParser(
        description="Uji saniti 3 arah hujan harian UTC: CDS ERA5-Land vs CDS ERA5 single-levels vs Open-Meteo ERA5."
    )
    parser.add_argument("--out-dir", type=Path, default=data_dir / "era5" / "saniti_k1c")
    parser.add_argument("--tahun", type=int, default=2024)
    parser.add_argument("--bulan", type=int, default=8)
    args = parser.parse_args(argv)
    hasil = jalankan_uji_saniti(args.out_dir, tahun=args.tahun, bulan=args.bulan)
    print(json.dumps(hasil, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
