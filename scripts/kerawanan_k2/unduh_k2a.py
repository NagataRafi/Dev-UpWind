# -*- coding: utf-8 -*-
"""
Pengunduh resumable dan ekstraktor streaming tahap K2a (HANYA periode pengembangan
2018-12-01..2025-12-31; menolak keras tanggal >= 2026-01-01):
  (a) CDS `reanalysis-era5-single-levels` (`total_precipitation`, 0,25 deg)
  (b) CDS `reanalysis-era5-land` (`2m_temperature`, `volumetric_soil_water_layer_1`, 0,10 deg; paralel <= 2)
  (c) NASA FIRMS `VIIRS_NOAA20_SP` (jendela 10 hari x 3 pulau, throttle <= 1.000 transaksi/10 menit)

TIDAK pernah membaca/mencetak `.env` atau `~/.cdsapirc` (kunci FIRMS lewat `get_firms_map_key()`,
CDS lewat `cdsapi.Client()`). Seluruh data & berkas status ditulis di luar git (`UPWIND_DATA_DIR`).
"""

from __future__ import annotations

import argparse
import calendar
import csv
import io
import json
import math
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
import zipfile
from collections import deque
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline.config import get_data_dir, get_firms_map_key
from scripts.kerawanan_k0.pemetaan_grid_era5 import petakan_daftar_sel_ke_indeks_grid_era5
from scripts.kerawanan_k2.grid_darat_v2 import PULAU_URUTAN, bangun_tabel_sel_darat_v2
from scripts.kerawanan_k2.pengaman_k2a import (
    TANGGAL_MAKS_PENGEMBANGAN,
    TANGGAL_MIN_PENGEMBANGAN,
    daftar_tahun_bulan_pengembangan,
    hitung_sha256_berkas,
    tulis_json_atomik,
    validasi_rentang_pengembangan,
    validasi_tahun_bulan_pengembangan,
    validasi_tanggal_pengembangan,
    verifikasi_primer_terkunci,
)
from tools.uji_api.uji_api import samarkan_kunci

# Bbox gabungan 3 pulau (format area CDS: [North, West, South, East])
# Memuat 100% seluruh bbox 3 pulau pada PRIMER; memangkas antrean CDS 3x tanpa mengubah nilai sel.
BBOX_UNION_CDS_025 = [6.0, 95.0, -9.25, 141.0]
BBOX_UNION_CDS_010 = [6.0, 95.0, -9.2, 141.0]

# Throttle FIRMS: jauh di bawah batas resmi 5.000 transaksi / 10 menit
FIRMS_MAKS_TX_PER_10_MENIT = 900  # ketat <= 1.000 / 10 mnt (<= 18% kuota resmi)
FIRMS_JEDA_MIN_DETIK = 0.75
CDS_MAKS_PARALEL = 2
# libhdf5/libnetcdf tidak thread-safe: serialisasi pembacaan NetCDF4 di dalam thread pool
_HDF5_LOCK = threading.Lock()


def _ekstrak_nc_dari_berkas(path: Path, tmp_dir: Path) -> List[Path]:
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


def _cocokkan_koordinat_010_ke_indeks(
    sel_lats: np.ndarray,
    sel_lons: np.ndarray,
    nc_lats: np.ndarray,
    nc_lons: np.ndarray,
    toleransi_deg: float = 1e-4,
) -> Tuple[np.ndarray, np.ndarray]:
    """Memetakan 11.484 pusat sel 0,10 deg secara eksak ke indeks grid NetCDF ERA5-Land 0,10 deg."""
    lat_map = {int(round(float(v) * 1000)): i for i, v in enumerate(nc_lats)}
    lon_map = {int(round(float(v) * 1000)): j for j, v in enumerate(nc_lons)}
    rows = np.empty(sel_lats.size, dtype=np.int64)
    cols = np.empty(sel_lons.size, dtype=np.int64)
    for k in range(sel_lats.size):
        kl = int(round(float(sel_lats[k]) * 1000))
        kn = int(round(float(sel_lons[k]) * 1000))
        if kl not in lat_map or kn not in lon_map:
            raise ValueError(
                f"Pusat sel 0,10 deg ({sel_lats[k]}, {sel_lons[k]}) tidak ditemukan di grid NetCDF ERA5-Land."
            )
        r = lat_map[kl]
        c = lon_map[kn]
        if abs(float(nc_lats[r]) - float(sel_lats[k])) > toleransi_deg or abs(
            float(nc_lons[c]) - float(sel_lons[k])
        ) > toleransi_deg:
            raise ValueError("Selisih koordinat grid ERA5-Land melampaui toleransi.")
        rows[k] = r
        cols[k] = c
    return rows, cols


# ---------------------------------------------------------------------------
# (c) FIRMS VIIRS_NOAA20_SP (resumable, throttle <= 1.000 transaksi / 10 mnt)
# ---------------------------------------------------------------------------

def buat_daftar_jendela_firms(
    mulai: Any = TANGGAL_MIN_PENGEMBANGAN,
    akhir: Any = TANGGAL_MAKS_PENGEMBANGAN,
    day_range: int = 5,
) -> List[Tuple[str, int, str]]:
    """
    Menghasilkan daftar jendela (start_iso, days, end_iso) ketat <= TANGGAL_MAKS_PENGEMBANGAN.
    API FIRMS /api/area/csv mewajibkan day_range dalam [1..5].
    """
    d0, d1 = validasi_rentang_pengembangan(mulai, akhir, konteks="buat_daftar_jendela_firms")
    step = int(day_range)
    if not (1 <= step <= 5):
        raise ValueError(f"day_range FIRMS harus 1..5 (sesuai API FIRMS), diterima: {step}")

    jendela: List[Tuple[str, int, str]] = []
    cur = d0
    while cur <= d1:
        sisa = (d1 - cur).days + 1
        days = min(step, sisa)
        end_d = cur + timedelta(days=days - 1)
        validasi_tanggal_pengembangan(end_d, konteks="buat_daftar_jendela_firms:end")
        jendela.append((cur.isoformat(), days, end_d.isoformat()))
        cur = end_d + timedelta(days=1)
    return jendela


def _validasi_csv_firms_teks(teks: str) -> Tuple[bool, int]:
    """
    Memvalidasi respons CSV FIRMS (bukan halaman error HTML/Invalid MAP_KEY)
    serta menolak keras jika ada baris dengan `acq_date > TANGGAL_MAKS_PENGEMBANGAN`.
    """
    stripped = teks.strip()
    if not stripped:
        return True, 0
    low = stripped.lower()
    if low.startswith("<!doctype") or low.startswith("<html") or "invalid map_key" in low or "error" in low[:60]:
        return False, 0
    baris = stripped.splitlines()
    header = baris[0].lower()
    if "latitude" not in header or "longitude" not in header or "acq_date" not in header:
        return False, 0
    reader = csv.DictReader(io.StringIO(stripped))
    n_row = 0
    for row in reader:
        acq = str(row.get("acq_date", "")).strip()
        if acq:
            validasi_tanggal_pengembangan(acq, konteks="validasi_csv_firms")
        n_row += 1
    return True, n_row


def unduh_firms_k2a(
    out_dir: Path,
    primer_cfg: Mapping[str, Any],
    mulai: Any = TANGGAL_MIN_PENGEMBANGAN,
    akhir: Any = TANGGAL_MAKS_PENGEMBANGAN,
    day_range: int = 5,
    maks_tx_per_10_menit: int = FIRMS_MAKS_TX_PER_10_MENIT,
    jeda_min_detik: float = FIRMS_JEDA_MIN_DETIK,
    opener: Optional[Callable[..., Any]] = None,
) -> Dict[str, Any]:
    """
    Mengunduh VIIRS_NOAA20_SP untuk 3 pulau (Sumatra, Kalimantan, Papua) pada periode
    pengembangan 2018-12-01..2025-12-31 secara resumable dan ter-throttle.
    """
    d0, d1 = validasi_rentang_pengembangan(mulai, akhir, konteks="unduh_firms_k2a")
    if maks_tx_per_10_menit > 1000:
        raise ValueError(f"Throttle FIRMS wajib <= 1.000 transaksi/10 menit, diterima: {maks_tx_per_10_menit}")

    key = get_firms_map_key()
    if not key:
        raise RuntimeError("FIRMS_MAP_KEY tidak tersedia untuk unduh_firms_k2a.")

    out_root = Path(out_dir)
    out_root.mkdir(parents=True, exist_ok=True)
    status_path = out_root / "status_unduh_firms.json"

    jendela = buat_daftar_jendela_firms(d0, d1, day_range=day_range)
    source = "VIIRS_NOAA20_SP"
    open_fn = opener or urllib.request.urlopen

    tx_times: deque[float] = deque()
    t_mulai = time.perf_counter()
    n_total = len(PULAU_URUTAN) * len(jendela)
    n_lewat_cache = 0
    n_unduh_baru = 0
    n_retry = 0
    total_baris = 0
    total_bytes = 0
    per_pulau_ringkas: Dict[str, Dict[str, int]] = {
        p: {"jendela_selesai": 0, "baris_csv": 0, "ukuran_byte": 0} for p in PULAU_URUTAN
    }

    def _simpan_status(selesai: bool) -> Dict[str, Any]:
        st = {
            "tahap": "K2a_FIRMS_VIIRS_NOAA20_SP",
            "produk": source,
            "rentang": f"{d0.isoformat()}..{d1.isoformat()}",
            "day_range": day_range,
            "throttle_maks_tx_per_10_menit": maks_tx_per_10_menit,
            "jeda_min_detik": jeda_min_detik,
            "status": "SELESAI" if selesai else "BERJALAN",
            "diperbarui_utc": datetime.now(timezone.utc).isoformat(),
            "total_jendela": n_total,
            "selesai_jendela": n_lewat_cache + n_unduh_baru,
            "dari_cache": n_lewat_cache,
            "unduh_baru": n_unduh_baru,
            "jumlah_retry": n_retry,
            "total_baris_csv": total_baris,
            "total_ukuran_byte": total_bytes,
            "total_ukuran_mb": round(total_bytes / (1024**2), 3),
            "durasi_detik": round(time.perf_counter() - t_mulai, 2),
            "per_pulau": per_pulau_ringkas,
        }
        tulis_json_atomik(status_path, st)
        return st

    last_req_ts = 0.0
    for pulau in PULAU_URUTAN:
        w_cfg = primer_cfg["grid"]["wilayah"][pulau]
        bbox = w_cfg["bbox_unduh"]  # [W, S, E, N]
        bbox_str = f"{bbox[0]},{bbox[1]},{bbox[2]},{bbox[3]}"
        p_dir = out_root / pulau
        p_dir.mkdir(parents=True, exist_ok=True)

        for start_iso, days, end_iso in jendela:
            validasi_rentang_pengembangan(start_iso, end_iso, konteks=f"unduh_firms_k2a:{pulau}")
            fp = p_dir / f"noaa20_sp_{pulau}_{start_iso}_{days:02d}d.csv"
            if fp.exists() and fp.stat().st_size > 0:
                teks_ada = fp.read_text(encoding="utf-8", errors="replace")
                ok, n_r = _validasi_csv_firms_teks(teks_ada)
                if ok:
                    sz = fp.stat().st_size
                    n_lewat_cache += 1
                    total_baris += n_r
                    total_bytes += sz
                    per_pulau_ringkas[pulau]["jendela_selesai"] += 1
                    per_pulau_ringkas[pulau]["baris_csv"] += n_r
                    per_pulau_ringkas[pulau]["ukuran_byte"] += sz
                    continue

            # Throttle ketat: jendela geser 10 menit <= maks_tx_per_10_menit + jeda minimal
            while True:
                now = time.monotonic()
                while tx_times and (now - tx_times[0]) >= 600.0:
                    tx_times.popleft()
                if len(tx_times) < maks_tx_per_10_menit:
                    break
                tunggu = 600.0 - (now - tx_times[0]) + 1.0
                time.sleep(max(1.0, tunggu))

            elapsed_last = time.monotonic() - last_req_ts
            if last_req_ts > 0.0 and elapsed_last < jeda_min_detik:
                time.sleep(jeda_min_detik - elapsed_last)

            url = f"https://firms.modaps.eosdis.nasa.gov/api/area/csv/{key}/{source}/{bbox_str}/{days}/{start_iso}"
            req = urllib.request.Request(url, headers={"User-Agent": "Upwind-K2a/1.0"})

            teks_ok: Optional[str] = None
            n_row_ok = 0
            for percobaan in range(1, 6):
                tx_times.append(time.monotonic())
                last_req_ts = time.monotonic()
                try:
                    with open_fn(req, timeout=90) as resp:
                        raw_txt = resp.read().decode("utf-8", errors="replace")
                    ok, n_r = _validasi_csv_firms_teks(raw_txt)
                    if ok:
                        teks_ok = raw_txt
                        n_row_ok = n_r
                        break
                    raise RuntimeError(f"Respons CSV FIRMS tidak valid untuk {pulau} {start_iso}")
                except urllib.error.HTTPError as he:
                    if he.code in (401, 403):
                        raise RuntimeError(
                            f"HTTP {he.code} dari FIRMS saat mengunduh {pulau} {start_iso} (cek MAP_KEY)."
                        ) from None
                    n_retry += 1
                    if percobaan == 5:
                        raise RuntimeError(
                            f"Gagal unduh FIRMS {pulau} {start_iso} setelah 5x coba: "
                            f"{samarkan_kunci(str(he), key)}"
                        ) from None
                    time.sleep(min(120.0, 5.0 * (2 ** (percobaan - 1))))
                except Exception as exc:
                    n_retry += 1
                    if percobaan == 5:
                        raise RuntimeError(
                            f"Gagal unduh FIRMS {pulau} {start_iso} setelah 5x coba: "
                            f"{samarkan_kunci(str(exc), key)}"
                        ) from None
                    time.sleep(min(120.0, 5.0 * (2 ** (percobaan - 1))))

            assert teks_ok is not None
            tmp = fp.with_suffix(".csv.part")
            tmp.write_text(teks_ok, encoding="utf-8")
            tmp.replace(fp)

            sz = fp.stat().st_size
            n_unduh_baru += 1
            total_baris += n_row_ok
            total_bytes += sz
            per_pulau_ringkas[pulau]["jendela_selesai"] += 1
            per_pulau_ringkas[pulau]["baris_csv"] += n_row_ok
            per_pulau_ringkas[pulau]["ukuran_byte"] += sz

            if (n_lewat_cache + n_unduh_baru) % 25 == 0:
                st = _simpan_status(selesai=False)
                print(
                    f"[FIRMS] {st['selesai_jendela']}/{st['total_jendela']} jendela "
                    f"(baru={st['unduh_baru']}, cache={st['dari_cache']}, baris={st['total_baris_csv']}, "
                    f"{st['total_ukuran_mb']} MB, {st['durasi_detik']} dtk)",
                    flush=True,
                )

    return _simpan_status(selesai=True)


# ---------------------------------------------------------------------------
# (a) CDS reanalysis-era5-single-levels (total_precipitation, 0,25 deg)
# ---------------------------------------------------------------------------

def daftar_potongan_era5_sl_k2a() -> List[Dict[str, Any]]:
    """
    8 potongan pengembangan ketat <= 2025-12-31: 2018-12 (1 bln) dan 2019..2025 (per tahun).
    """
    chunks: List[Dict[str, Any]] = [
        {"label": "2018_12", "year": "2018", "months": ["12"], "mulai": "2018-12-01", "akhir": "2018-12-31"}
    ]
    for y in range(2019, 2026):
        chunks.append(
            {
                "label": f"{y:04d}",
                "year": f"{y:04d}",
                "months": [f"{m:02d}" for m in range(1, 13)],
                "mulai": f"{y:04d}-01-01",
                "akhir": f"{y:04d}-12-31",
            }
        )
    for ch in chunks:
        validasi_rentang_pengembangan(ch["mulai"], ch["akhir"], konteks=f"era5_sl_chunk:{ch['label']}")
    return chunks


def ekstrak_era5_sl_nc_ke_harian_sel(
    nc_path: Path,
    sel_titik_010: Sequence[Tuple[float, float]],
    mulai_iso: str,
    akhir_iso: str,
    out_npz_path: Path,
) -> Dict[str, Any]:
    """
    Mengekstrak berkas NetCDF CDS `reanalysis-era5-single-levels` (`total_precipitation`, 0,25 deg)
    menjadi curah hujan harian UTC pada 11.484 sel darat (dipetakan deterministik tanpa interpolasi
    via `petakan_daftar_sel_ke_indeks_grid_era5`).

    Konvensi resmi CDS (01:00..23:00Z + (d+1)T00:00Z):
    - Hari-hari internal dalam potongan memiliki 24/24 jam penuh.
    - Stempel `00:00:00Z` hari pertama potongan (`batas_awal_00z_mm`) disimpan terpisah
      untuk menutup jam 23:00-24:00 UTC hari terakhir potongan sebelumnya.
    - Hari terakhir potongan memiliki `jam_valid = 23` sampai digabungkan dengan
      `batas_awal_00z_mm` potongan berikutnya (untuk `2025-12-31` tetap 23 < 24 -> NaN).
    """
    import netCDF4  # type: ignore

    d0, d1 = validasi_rentang_pengembangan(mulai_iso, akhir_iso, konteks="ekstrak_era5_sl")
    n_days = (d1 - d0).days + 1
    tgl_list = [(d0 + timedelta(days=k)).isoformat() for k in range(n_days)]
    tgl_to_idx = {t: i for i, t in enumerate(tgl_list)}
    n_sel = len(sel_titik_010)

    sum_mm = np.zeros((n_days, n_sel), dtype=np.float64)
    jam_valid = np.zeros((n_days, n_sel), dtype=np.int16)
    batas_awal_00z_mm = np.full((n_sel,), np.nan, dtype=np.float32)
    batas_awal_tgl = d0.isoformat()

    with tempfile.TemporaryDirectory() as td:
        expanded = _ekstrak_nc_dari_berkas(Path(nc_path), Path(td))
        for fp in expanded:
            with netCDF4.Dataset(fp, "r") as ds:
                lat_name = "latitude" if "latitude" in ds.variables else "lat"
                lon_name = "longitude" if "longitude" in ds.variables else "lon"
                time_name = "valid_time" if "valid_time" in ds.variables else "time"
                lats = np.asarray(ds.variables[lat_name][:], dtype=np.float64)
                lons = np.asarray(ds.variables[lon_name][:], dtype=np.float64)
                rows, cols = petakan_daftar_sel_ke_indeks_grid_era5(sel_titik_010, lats.tolist(), lons.tolist())

                tvar = ds.variables[time_name]
                dt_list = netCDF4.num2date(tvar[:], tvar.units, getattr(tvar, "calendar", "standard"))
                vname = "tp" if "tp" in ds.variables else "total_precipitation"
                tp_var = ds.variables[vname]

                n_t = len(dt_list)
                # Baca per blok besar (selaras chunk HDF5 ~2920) agar ~500x lebih cepat
                blok_t = 2920
                for b0 in range(0, n_t, blok_t):
                    b1 = min(n_t, b0 + blok_t)
                    slab_all = np.ma.filled(tp_var[b0:b1, :, :], np.nan).astype(np.float64)
                    # Langsung iris 11.484 sel darat: shape (b1-b0, n_sel)
                    vals_m_blk = slab_all[:, rows, cols]
                    del slab_all
                    for loc_i in range(b1 - b0):
                        d_obj = dt_list[b0 + loc_i]
                        dt_utc = datetime(
                            d_obj.year,
                            d_obj.month,
                            d_obj.day,
                            d_obj.hour,
                            d_obj.minute,
                            d_obj.second,
                            tzinfo=timezone.utc,
                        )
                        validasi_tanggal_pengembangan(dt_utc.date(), konteks="ekstrak_era5_sl:nc_timestamp")

                        vals_m = vals_m_blk[loc_i]
                        finite_mask = np.isfinite(vals_m)
                        vals_mm = np.where(finite_mask, np.maximum(0.0, vals_m * 1000.0), 0.0)

                        if dt_utc.hour == 0 and dt_utc.minute == 0 and dt_utc.second == 0:
                            if dt_utc.date() == d0:
                                batas_awal_00z_mm = np.where(finite_mask, vals_mm, np.nan).astype(np.float32)
                                continue
                            tgl_target = (dt_utc.date() - timedelta(days=1)).isoformat()
                        else:
                            tgl_target = dt_utc.date().isoformat()

                        di = tgl_to_idx.get(tgl_target)
                        if di is None:
                            continue
                        sum_mm[di] += vals_mm
                        jam_valid[di] += finite_mask.astype(np.int16)

    out_npz_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_npz = out_npz_path.with_suffix(".tmp.npz")
    np.savez_compressed(
        tmp_npz,
        tanggal=np.asarray(tgl_list, dtype="U10"),
        precip_sum_parsial_mm=sum_mm.astype(np.float32),
        jam_valid=jam_valid,
        batas_awal_tanggal=np.asarray(batas_awal_tgl, dtype="U10"),
        batas_awal_00z_mm=batas_awal_00z_mm,
    )
    tmp_npz.replace(out_npz_path)

    return {
        "npz_path": str(out_npz_path),
        "npz_size_byte": out_npz_path.stat().st_size,
        "npz_sha256": hitung_sha256_berkas(out_npz_path),
        "n_hari": n_days,
        "jam_valid_min_hari_internal": int(np.min(jam_valid[:-1])) if n_days > 1 else int(np.min(jam_valid)),
        "jam_valid_hari_terakhir": int(np.min(jam_valid[-1])),
    }


def unduh_era5_single_levels_k2a(
    out_dir: Path,
    grid_darat: Mapping[str, Any],
    maks_paralel: int = CDS_MAKS_PARALEL,
    hapus_nc_mentah: bool = True,
) -> Dict[str, Any]:
    """Mengunduh & mengekstrak streaming CDS ERA5 single-levels (`total_precipitation`) 2018-12..2025-12."""
    import cdsapi  # type: ignore

    workers = max(1, min(int(maks_paralel), CDS_MAKS_PARALEL))
    out_root = Path(out_dir)
    nc_dir = out_root / "raw_nc"
    npz_dir = out_root / "harian_chunk"
    nc_dir.mkdir(parents=True, exist_ok=True)
    npz_dir.mkdir(parents=True, exist_ok=True)
    status_path = out_root / "status_unduh_era5_sl.json"

    sel_titik = list(zip(grid_darat["lat"].tolist(), grid_darat["lon"].tolist()))
    chunks = daftar_potongan_era5_sl_k2a()
    t_mulai = time.perf_counter()
    lock = threading.Lock()
    hasil_chunks: Dict[str, Any] = {}
    if status_path.exists():
        try:
            prev = json.loads(status_path.read_text(encoding="utf-8"))
            hasil_chunks.update(prev.get("chunks") or {})
        except Exception:
            pass

    def _simpan_status(selesai: bool, catatan_error: Optional[str] = None) -> Dict[str, Any]:
        tot_nc_bytes = sum(int(v.get("raw_nc_byte", 0)) for v in hasil_chunks.values())
        tot_npz_bytes = sum(int(v.get("npz_size_byte", 0)) for v in hasil_chunks.values())
        st = {
            "tahap": "K2a_CDS_ERA5_SINGLE_LEVELS_TP",
            "dataset": "reanalysis-era5-single-levels",
            "variabel": ["total_precipitation"],
            "bbox_union_nwse": BBOX_UNION_CDS_025,
            "mode_streaming_hapus_nc": hapus_nc_mentah,
            "maks_paralel": workers,
            "status": "SELESAI" if selesai else ("GALAT" if catatan_error else "BERJALAN"),
            "catatan_error": catatan_error,
            "diperbarui_utc": datetime.now(timezone.utc).isoformat(),
            "total_chunk": len(chunks),
            "selesai_chunk": sum(1 for ch in chunks if (npz_dir / f"era5_sl_{ch['label']}.npz").exists()),
            "total_unduh_nc_byte": tot_nc_bytes,
            "total_unduh_nc_mb": round(tot_nc_bytes / (1024**2), 3),
            "total_harian_npz_byte": tot_npz_bytes,
            "total_harian_npz_mb": round(tot_npz_bytes / (1024**2), 3),
            "durasi_detik": round(time.perf_counter() - t_mulai, 2),
            "chunks": hasil_chunks,
        }
        tulis_json_atomik(status_path, st)
        return st

    def _proses_satu(ch: Dict[str, Any]) -> Tuple[str, Dict[str, Any]]:
        label = ch["label"]
        validasi_rentang_pengembangan(ch["mulai"], ch["akhir"], konteks=f"unduh_era5_sl:{label}")
        npz_p = npz_dir / f"era5_sl_{label}.npz"
        if npz_p.exists() and npz_p.stat().st_size > 0:
            info = hasil_chunks.get(label) or {}
            info.setdefault("npz_path", str(npz_p))
            info["npz_size_byte"] = npz_p.stat().st_size
            info.setdefault("npz_sha256", hitung_sha256_berkas(npz_p))
            info["dari_cache"] = True
            return label, info

        nc_p = nc_dir / f"era5_sl_tp_{label}.nc"
        t0 = time.perf_counter()
        if not nc_p.exists() or nc_p.stat().st_size == 0:
            client = cdsapi.Client(quiet=True)
            req = {
                "product_type": ["reanalysis"],
                "variable": ["total_precipitation"],
                "year": [ch["year"]],
                "month": ch["months"],
                "day": [f"{d:02d}" for d in range(1, 32)],
                "time": [f"{h:02d}:00" for h in range(24)],
                "data_format": "netcdf",
                "download_format": "unarchived",
                "area": BBOX_UNION_CDS_025,
            }
            tmp_nc = nc_p.with_suffix(".nc.part")
            client.retrieve("reanalysis-era5-single-levels", req, str(tmp_nc))
            tmp_nc.replace(nc_p)
        t_dl = time.perf_counter() - t0
        raw_sz = nc_p.stat().st_size

        t1 = time.perf_counter()
        with _HDF5_LOCK:
            meta_ext = ekstrak_era5_sl_nc_ke_harian_sel(nc_p, sel_titik, ch["mulai"], ch["akhir"], npz_p)
        t_ext = time.perf_counter() - t1

        if hapus_nc_mentah and nc_p.exists():
            nc_p.unlink()

        meta_ext["raw_nc_byte"] = raw_sz
        meta_ext["waktu_unduh_detik"] = round(t_dl, 2)
        meta_ext["waktu_ekstrak_detik"] = round(t_ext, 2)
        meta_ext["dari_cache"] = False
        return label, meta_ext

    try:
        with ThreadPoolExecutor(max_workers=workers) as ex:
            futs = [ex.submit(_proses_satu, ch) for ch in chunks]
            for fut in as_completed(futs):
                label, info = fut.result()
                with lock:
                    hasil_chunks[label] = info
                    st = _simpan_status(selesai=False)
                    print(
                        f"[ERA5-SL] {st['selesai_chunk']}/{st['total_chunk']} ({label}) "
                        f"raw={info.get('raw_nc_byte', 0)/1024**2:.1f} MB, "
                        f"npz={info.get('npz_size_byte', 0)/1024**2:.1f} MB, "
                        f"dl={info.get('waktu_unduh_detik', 0)} dtk",
                        flush=True,
                    )
    except Exception as exc:
        _simpan_status(selesai=False, catatan_error=str(exc))
        raise

    return _simpan_status(selesai=True)


# ---------------------------------------------------------------------------
# (b) CDS reanalysis-era5-land (2m_temperature + volumetric_soil_water_layer_1, 0,10 deg)
# ---------------------------------------------------------------------------

def ekstrak_era5_land_nc_ke_harian_sel(
    nc_path: Path,
    sel_lats: np.ndarray,
    sel_lons: np.ndarray,
    tahun: int,
    bulan: int,
    out_npz_path: Path,
    min_jam_suhu: int = 18,
    min_jam_sm: int = 18,
    ambang_sm_air_m3m3: float = 0.005,
) -> Dict[str, Any]:
    """
    Mengekstrak berkas NetCDF bulanan CDS `reanalysis-era5-land` (`2m_temperature` +
    `volumetric_soil_water_layer_1`) menjadi `tmax_c` dan `sm_mean_m3m3` harian UTC
    pada 11.484 sel darat 0,10 deg sesuai aturan PRIMER (`>= 18/24` jam valid;
    `sm_mean < 0,005 -> NaN`).
    """
    import netCDF4  # type: ignore

    y, m = validasi_tahun_bulan_pengembangan(tahun, bulan, konteks="ekstrak_era5_land")
    n_days = calendar.monthrange(y, m)[1]
    d0 = date(y, m, 1)
    tgl_list = [(d0 + timedelta(days=k)).isoformat() for k in range(n_days)]
    tgl_to_idx = {t: i for i, t in enumerate(tgl_list)}
    n_sel = int(sel_lats.size)

    tmax_k = np.full((n_days, n_sel), -np.inf, dtype=np.float64)
    n_t = np.zeros((n_days, n_sel), dtype=np.int16)
    sm_sum = np.zeros((n_days, n_sel), dtype=np.float64)
    n_s = np.zeros((n_days, n_sel), dtype=np.int16)

    with tempfile.TemporaryDirectory() as td:
        expanded = _ekstrak_nc_dari_berkas(Path(nc_path), Path(td))
        for fp in expanded:
            with netCDF4.Dataset(fp, "r") as ds:
                lat_name = "latitude" if "latitude" in ds.variables else "lat"
                lon_name = "longitude" if "longitude" in ds.variables else "lon"
                time_name = "valid_time" if "valid_time" in ds.variables else "time"
                lats = np.asarray(ds.variables[lat_name][:], dtype=np.float64)
                lons = np.asarray(ds.variables[lon_name][:], dtype=np.float64)
                rows, cols = _cocokkan_koordinat_010_ke_indeks(sel_lats, sel_lons, lats, lons)

                tvar = ds.variables[time_name]
                dt_list = netCDF4.num2date(tvar[:], tvar.units, getattr(tvar, "calendar", "standard"))
                t2m_var = ds.variables["t2m"] if "t2m" in ds.variables else ds.variables.get("2m_temperature")
                sw_var = (
                    ds.variables["swvl1"]
                    if "swvl1" in ds.variables
                    else ds.variables.get("volumetric_soil_water_layer_1")
                )

                n_tot_t = len(dt_list)
                # Validasi semua stempel waktu dulu (pengaman keras anti-2026)
                di_per_step: List[Optional[int]] = []
                for d_obj in dt_list:
                    dt_utc = datetime(
                        d_obj.year, d_obj.month, d_obj.day, d_obj.hour, d_obj.minute, d_obj.second, tzinfo=timezone.utc
                    )
                    validasi_tanggal_pengembangan(dt_utc.date(), konteks="ekstrak_era5_land:nc_timestamp")
                    di_per_step.append(tgl_to_idx.get(dt_utc.date().isoformat()))

                # Baca per blok penuh (1 bulan <= 744 langkah) agar selaras chunk HDF5
                blok_t = 744
                for b0 in range(0, n_tot_t, blok_t):
                    b1 = min(n_tot_t, b0 + blok_t)
                    if t2m_var is not None:
                        slab_t = np.ma.filled(t2m_var[b0:b1, :, :], np.nan).astype(np.float64)[:, rows, cols]
                        for loc_i in range(b1 - b0):
                            di = di_per_step[b0 + loc_i]
                            if di is None:
                                continue
                            sl_t = slab_t[loc_i]
                            ok_t = np.isfinite(sl_t)
                            tmax_k[di] = np.where(ok_t, np.maximum(tmax_k[di], sl_t), tmax_k[di])
                            n_t[di] += ok_t.astype(np.int16)
                        del slab_t

                    if sw_var is not None:
                        slab_s = np.ma.filled(sw_var[b0:b1, :, :], np.nan).astype(np.float64)[:, rows, cols]
                        for loc_i in range(b1 - b0):
                            di = di_per_step[b0 + loc_i]
                            if di is None:
                                continue
                            sl_s = slab_s[loc_i]
                            ok_s = np.isfinite(sl_s)
                            sm_sum[di] += np.where(ok_s, sl_s, 0.0)
                            n_s[di] += ok_s.astype(np.int16)
                        del slab_s

    tmax_c = np.where((n_t >= int(min_jam_suhu)) & np.isfinite(tmax_k), tmax_k - 273.15, np.nan).astype(np.float32)
    with np.errstate(divide="ignore", invalid="ignore"):
        sm_raw = np.where(n_s >= int(min_jam_sm), sm_sum / np.maximum(1, n_s), np.nan)
    sm_mean = np.where(np.isfinite(sm_raw) & (sm_raw >= float(ambang_sm_air_m3m3)), sm_raw, np.nan).astype(np.float32)

    out_npz_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_npz = out_npz_path.with_suffix(".tmp.npz")
    np.savez_compressed(
        tmp_npz,
        tanggal=np.asarray(tgl_list, dtype="U10"),
        tmax_c=tmax_c,
        sm_mean_m3m3=sm_mean,
    )
    tmp_npz.replace(out_npz_path)

    return {
        "npz_path": str(out_npz_path),
        "npz_size_byte": out_npz_path.stat().st_size,
        "npz_sha256": hitung_sha256_berkas(out_npz_path),
        "n_hari": n_days,
        "fraksi_nan_tmax": round(float(np.mean(~np.isfinite(tmax_c))), 6),
        "fraksi_nan_sm": round(float(np.mean(~np.isfinite(sm_mean))), 6),
    }


def unduh_era5_land_k2a(
    out_dir: Path,
    grid_darat: Mapping[str, Any],
    maks_paralel: int = CDS_MAKS_PARALEL,
    hapus_nc_mentah: bool = True,
) -> Dict[str, Any]:
    """Mengunduh & mengekstrak streaming CDS ERA5-Land (`2m_temperature` + `swvl1`) 2018-12..2025-12."""
    import cdsapi  # type: ignore

    workers = max(1, min(int(maks_paralel), CDS_MAKS_PARALEL))
    out_root = Path(out_dir)
    nc_dir = out_root / "raw_nc"
    npz_dir = out_root / "harian_bulan"
    nc_dir.mkdir(parents=True, exist_ok=True)
    npz_dir.mkdir(parents=True, exist_ok=True)
    status_path = out_root / "status_unduh_era5_land.json"

    sel_lats = np.asarray(grid_darat["lat"], dtype=np.float64)
    sel_lons = np.asarray(grid_darat["lon"], dtype=np.float64)
    bulan_list = daftar_tahun_bulan_pengembangan()

    t_mulai = time.perf_counter()
    lock = threading.Lock()
    hasil_bulan: Dict[str, Any] = {}
    if status_path.exists():
        try:
            prev = json.loads(status_path.read_text(encoding="utf-8"))
            hasil_bulan.update(prev.get("bulan") or {})
        except Exception:
            pass

    def _simpan_status(selesai: bool, catatan_error: Optional[str] = None) -> Dict[str, Any]:
        tot_nc_bytes = sum(int(v.get("raw_nc_byte", 0)) for v in hasil_bulan.values())
        tot_npz_bytes = sum(int(v.get("npz_size_byte", 0)) for v in hasil_bulan.values())
        st = {
            "tahap": "K2a_CDS_ERA5_LAND_T2M_SWVL1",
            "dataset": "reanalysis-era5-land",
            "variabel": ["2m_temperature", "volumetric_soil_water_layer_1"],
            "bbox_union_nwse": BBOX_UNION_CDS_010,
            "mode_streaming_hapus_nc": hapus_nc_mentah,
            "maks_paralel": workers,
            "status": "SELESAI" if selesai else ("GALAT" if catatan_error else "BERJALAN"),
            "catatan_error": catatan_error,
            "diperbarui_utc": datetime.now(timezone.utc).isoformat(),
            "total_bulan": len(bulan_list),
            "selesai_bulan": sum(
                1 for y, m in bulan_list if (npz_dir / f"era5_land_{y:04d}_{m:02d}.npz").exists()
            ),
            "total_unduh_nc_byte": tot_nc_bytes,
            "total_unduh_nc_mb": round(tot_nc_bytes / (1024**2), 3),
            "total_harian_npz_byte": tot_npz_bytes,
            "total_harian_npz_mb": round(tot_npz_bytes / (1024**2), 3),
            "durasi_detik": round(time.perf_counter() - t_mulai, 2),
            "bulan": hasil_bulan,
        }
        tulis_json_atomik(status_path, st)
        return st

    def _proses_satu(ym: Tuple[int, int]) -> Tuple[str, Dict[str, Any]]:
        y, m = validasi_tahun_bulan_pengembangan(ym[0], ym[1], konteks="unduh_era5_land")
        key = f"{y:04d}_{m:02d}"
        npz_p = npz_dir / f"era5_land_{key}.npz"
        if npz_p.exists() and npz_p.stat().st_size > 0:
            info = hasil_bulan.get(key) or {}
            info.setdefault("npz_path", str(npz_p))
            info["npz_size_byte"] = npz_p.stat().st_size
            info.setdefault("npz_sha256", hitung_sha256_berkas(npz_p))
            info["dari_cache"] = True
            return key, info

        nc_p = nc_dir / f"era5_land_t2m_swvl1_{key}.nc"
        t0 = time.perf_counter()
        if not nc_p.exists() or nc_p.stat().st_size == 0:
            client = cdsapi.Client(quiet=True)
            req = {
                "variable": ["2m_temperature", "volumetric_soil_water_layer_1"],
                "year": f"{y:04d}",
                "month": f"{m:02d}",
                "day": [f"{d:02d}" for d in range(1, 32)],
                "time": [f"{h:02d}:00" for h in range(24)],
                "data_format": "netcdf",
                "download_format": "unarchived",
                "area": BBOX_UNION_CDS_010,
            }
            tmp_nc = nc_p.with_suffix(".nc.part")
            client.retrieve("reanalysis-era5-land", req, str(tmp_nc))
            tmp_nc.replace(nc_p)
        t_dl = time.perf_counter() - t0
        raw_sz = nc_p.stat().st_size

        t1 = time.perf_counter()
        with _HDF5_LOCK:
            meta_ext = ekstrak_era5_land_nc_ke_harian_sel(nc_p, sel_lats, sel_lons, y, m, npz_p)
        t_ext = time.perf_counter() - t1

        if hapus_nc_mentah and nc_p.exists():
            nc_p.unlink()

        meta_ext["raw_nc_byte"] = raw_sz
        meta_ext["waktu_unduh_detik"] = round(t_dl, 2)
        meta_ext["waktu_ekstrak_detik"] = round(t_ext, 2)
        meta_ext["dari_cache"] = False
        return key, meta_ext

    try:
        with ThreadPoolExecutor(max_workers=workers) as ex:
            futs = [ex.submit(_proses_satu, ym) for ym in bulan_list]
            for fut in as_completed(futs):
                key, info = fut.result()
                with lock:
                    hasil_bulan[key] = info
                    st = _simpan_status(selesai=False)
                    print(
                        f"[ERA5-Land] {st['selesai_bulan']}/{st['total_bulan']} ({key}) "
                        f"raw={info.get('raw_nc_byte', 0)/1024**2:.1f} MB, "
                        f"npz={info.get('npz_size_byte', 0)/1024:.0f} KiB, "
                        f"dl={info.get('waktu_unduh_detik', 0)} dtk",
                        flush=True,
                    )
    except Exception as exc:
        _simpan_status(selesai=False, catatan_error=str(exc))
        raise

    return _simpan_status(selesai=True)


def main(argv: Sequence[str] | None = None) -> int:
    primer_cfg = verifikasi_primer_terkunci()
    data_dir = get_data_dir()

    parser = argparse.ArgumentParser(description="Unduhan resumable tahap K2a (2018-12-01..2025-12-31).")
    parser.add_argument(
        "--komponen",
        choices=("firms", "era5_sl", "era5_land", "semua"),
        default="semua",
    )
    parser.add_argument("--paralel-cds", type=int, default=2)
    args = parser.parse_args(argv)

    grid_dir = data_dir / "kerawanan" / "k2a_matriks"
    grid_darat = bangun_tabel_sel_darat_v2(out_dir=grid_dir)

    ringkas: Dict[str, Any] = {}
    if args.komponen in ("firms", "semua"):
        ringkas["firms"] = unduh_firms_k2a(data_dir / "cache_firms" / "k2a_noaa20_sp", primer_cfg)
    if args.komponen in ("era5_sl", "semua"):
        ringkas["era5_sl"] = unduh_era5_single_levels_k2a(
            data_dir / "era5" / "k2a_era5_sl_tp", grid_darat, maks_paralel=args.paralel_cds
        )
    if args.komponen in ("era5_land", "semua"):
        ringkas["era5_land"] = unduh_era5_land_k2a(
            data_dir / "era5" / "k2a_era5_land_t2m_swvl1", grid_darat, maks_paralel=args.paralel_cds
        )

    print(json.dumps(ringkas, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
