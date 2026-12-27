# -*- coding: utf-8 -*-
"""
K1c Butir 4: Uji saniti penurunan curah hujan harian UTC CDS ERA5-Land
(aturan `(d+1)T00:00:00Z * 1000` dengan penjepitan nilai negatif >= 0)
terhadap curah hujan harian ERA5 0,25 deg (Open-Meteo Archive `models=era5`)
pada sampel kecil 1 bulan (2024-08) di Kalimantan Tengah (bbox 1,0 x 1,0 deg, <= 200 MB).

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
) -> Dict[Tuple[float, float], Dict[str, Dict[str, Optional[float]]]]:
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
    for lat_t, lon_t in titik_list:
        r = int(np.argmin(np.abs(lats_ref - lat_t)))
        c = int(np.argmin(np.abs(lons_ref - lon_t)))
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
    return hasil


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
        raise RuntimeError(f"Ukuran sampel melebihi 200 MB: {tot_bytes} B")

    meta = {
        "files": [str(f_bln), str(f_next)],
        "ukuran_total_byte": tot_bytes,
        "ukuran_total_mb": round(tot_bytes / (1024**2), 3),
        "waktu_unduh_detik": round(t1 - t0, 2),
    }
    return [f_bln, f_next], meta


def _ambil_era5_open_meteo(
    titik_list: Sequence[Tuple[float, float]],
    start_date: str,
    end_date: str,
    cfg: Mapping[str, Any],
) -> Dict[Tuple[float, float], Dict[str, Dict[str, Optional[float]]]]:
    lats_s = ",".join(f"{lat:.4f}" for lat, _ in titik_list)
    lons_s = ",".join(f"{lon:.4f}" for _, lon in titik_list)
    url = (
        f"{cfg['api']['open_meteo_archive_url']}?latitude={lats_s}&longitude={lons_s}"
        f"&start_date={start_date}&end_date={end_date}"
        "&hourly=precipitation,temperature_2m,soil_moisture_0_to_7cm&models=era5&timezone=UTC"
    )
    req = urllib.request.Request(url, headers={"User-Agent": "Upwind-Saniti-K1c/1.0"})
    with urllib.request.urlopen(req, timeout=90) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    if not isinstance(payload, list):
        payload = [payload]

    out: Dict[Tuple[float, float], Dict[str, Dict[str, Optional[float]]]] = {}
    for pt, r in zip(titik_list, payload):
        hr = r.get("hourly") or {}
        out[pt] = agregasi_jam_ke_harian_utc(
            times_iso_utc=hr.get("time") or [],
            precip_mm=hr.get("precipitation") or [],
            temp_c=hr.get("temperature_2m") or [],
            sm_m3m3=hr.get("soil_moisture_0_to_7cm") or [],
            cfg=cfg,
        )
    return out


def jalankan_uji_saniti(out_dir: Path, tahun: int = 2024, bulan: int = 8) -> Dict[str, Any]:
    cfg = muat_konfigurasi_kerawanan()
    nc_paths, cds_meta = unduh_sampel_cds_era5_land(out_dir, tahun=tahun, bulan=bulan)
    e5l_harian = _baca_era5_land_nc_ke_harian_per_titik(nc_paths, TITIK_KOINSIDEN)

    d_start = date(tahun, bulan, 1)
    next_y, next_m = (tahun + 1, 1) if bulan == 12 else (tahun, bulan + 1)
    d_end = date(next_y, next_m, 1) - timedelta(days=1)
    tgl_list = [(d_start + timedelta(days=k)).isoformat() for k in range((d_end - d_start).days + 1)]

    e5_harian = _ambil_era5_open_meteo(TITIK_KOINSIDEN, d_start.isoformat(), d_end.isoformat(), cfg)

    p_e5l: List[float] = []
    p_e5: List[float] = []
    t_e5l: List[float] = []
    t_e5: List[float] = []
    s_e5l: List[float] = []
    s_e5: List[float] = []
    for pt in TITIK_KOINSIDEN:
        for tgl in tgl_list:
            rl = e5l_harian[pt].get(tgl, {})
            r5 = e5_harian[pt].get(tgl, {})
            if rl.get("precip_sum_mm") is not None and r5.get("precip_sum_mm") is not None:
                p_e5l.append(float(rl["precip_sum_mm"]))
                p_e5.append(float(r5["precip_sum_mm"]))
            if rl.get("tmax_c") is not None and r5.get("tmax_c") is not None:
                t_e5l.append(float(rl["tmax_c"]))
                t_e5.append(float(r5["tmax_c"]))
            if rl.get("sm_mean_m3m3") is not None and r5.get("sm_mean_m3m3") is not None:
                s_e5l.append(float(rl["sm_mean_m3m3"]))
                s_e5.append(float(r5["sm_mean_m3m3"]))

    arr_l = np.asarray(p_e5l, dtype=np.float64)
    arr_5 = np.asarray(p_e5, dtype=np.float64)
    corr_p = float(np.corrcoef(arr_l, arr_5)[0, 1]) if arr_l.size > 1 else float("nan")
    tot_l = float(np.sum(arr_l))
    tot_5 = float(np.sum(arr_5))
    rasio_tot = float(tot_l / tot_5) if tot_5 > 0 else float("nan")
    bias_p = float(np.mean(arr_l - arr_5))
    mae_p = float(np.mean(np.abs(arr_l - arr_5)))

    # Rata-rata spasial harian (9 titik koinsiden)
    hari_l = np.array([np.mean([e5l_harian[pt][tgl]["precip_sum_mm"] for pt in TITIK_KOINSIDEN]) for tgl in tgl_list])
    hari_5 = np.array([np.mean([e5_harian[pt][tgl]["precip_sum_mm"] for pt in TITIK_KOINSIDEN]) for tgl in tgl_list])
    corr_spasial = float(np.corrcoef(hari_l, hari_5)[0, 1])

    lolos_saniti = bool(0.7 <= rasio_tot <= 1.4 and corr_p >= 0.8)

    hasil = {
        "periode": f"{d_start.isoformat()}..{d_end.isoformat()}",
        "bbox_cds_nwse": BBOX_SANITI_CDS,
        "jumlah_titik_koinsiden": len(TITIK_KOINSIDEN),
        "cds_meta": cds_meta,
        "hujan_harian_era5_land_vs_era5": {
            "n_pasangan_sel_hari": int(arr_l.size),
            "total_bulanan_rata_titik_era5_land_mm": round(tot_l / len(TITIK_KOINSIDEN), 3),
            "total_bulanan_rata_titik_era5_mm": round(tot_5 / len(TITIK_KOINSIDEN), 3),
            "rasio_total_bulanan_e5l_per_e5": round(rasio_tot, 4),
            "korelasi_pearson_sel_hari": round(corr_p, 4),
            "korelasi_pearson_rata_spasial_harian": round(corr_spasial, 4),
            "bias_harian_e5l_minus_e5_mm": round(bias_p, 4),
            "mae_harian_mm": round(mae_p, 4),
            "lolos_gerbang_saniti": lolos_saniti,
        },
        "cek_tambahan_tmax_dan_sm": {
            "n_tmax": len(t_e5l),
            "bias_tmax_e5l_minus_e5_c": round(float(np.mean(np.asarray(t_e5l) - np.asarray(t_e5))), 4) if t_e5l else None,
            "korelasi_tmax": round(float(np.corrcoef(t_e5l, t_e5)[0, 1]), 4) if len(t_e5l) > 1 else None,
            "n_sm": len(s_e5l),
            "bias_sm_e5l_minus_e5": round(float(np.mean(np.asarray(s_e5l) - np.asarray(s_e5))), 5) if s_e5l else None,
            "korelasi_sm": round(float(np.corrcoef(s_e5l, s_e5)[0, 1]), 4) if len(s_e5l) > 1 else None,
        },
    }
    out_json = out_dir / "hasil_saniti_era5_land.json"
    out_json.write_text(json.dumps(hasil, indent=2, ensure_ascii=False), encoding="utf-8")
    return hasil


def main(argv: Sequence[str] | None = None) -> int:
    data_dir = get_data_dir()
    parser = argparse.ArgumentParser(description="Uji saniti hujan harian UTC CDS ERA5-Land vs ERA5 0,25 deg.")
    parser.add_argument("--out-dir", type=Path, default=data_dir / "era5" / "saniti_k1c")
    parser.add_argument("--tahun", type=int, default=2024)
    parser.add_argument("--bulan", type=int, default=8)
    args = parser.parse_args(argv)
    hasil = jalankan_uji_saniti(args.out_dir, tahun=args.tahun, bulan=args.bulan)
    print(json.dumps(hasil, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
