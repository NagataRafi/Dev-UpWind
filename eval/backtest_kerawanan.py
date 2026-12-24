# -*- coding: utf-8 -*-
"""
Evaluasi Backtest dan Kalibrasi Awal Indeks Kerawanan Api (Eksperimental).

Mode (`--mode`):
- `unduh-awal`      : Unduh CDS ERA5 (2018-12..2022-12) dan FIRMS VIIRS_NOAA20_SP ke cache lokal.
- `cek-cds-vs-om`   : Bandingkan turunan harian UTC CDS ERA5 vs Open-Meteo Archive (models=era5)
                      pada 3 sel x 1 bulan (2022-07).
- `cek-bias-2022`   : Langkah 1.0b — bandingkan ERA5 vs Historical Forecast API (models=ecmwf_ifs)
                      pada <= 40 sel di tahun 2022 (periode awal saja); opsional kunci pemetaan kuantil.
- `fit-awal`        : Hitung normalisasi p01-p99, ambang kelas p50/p80 B3, dan klimatologi B2
                      HANYA dari periode awal (2019-2022), lalu simpan ke config/kerawanan.json.
- `unduh-uji`       : Unduh CDS ERA5 & FIRMS periode uji (2023-2025); wajib lolos kunci protokol.
- `uji`             : Jalankan evaluasi periode uji tepat sekali; wajib lolos kunci protokol SHA-256.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

import numpy as np
from scipy.stats import ks_2samp, rankdata

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline.config import DATA_ROOT
from pipeline.kerawanan import (
    DEFAULT_CONFIG_PATH,
    KOMPONEN_MENTAH_MAP,
    KOMPONEN_URUTAN,
    agregasi_hotspot_harian_ke_grid,
    agregasi_jam_ke_harian_utc,
    ambil_open_meteo_hourly_batch,
    baca_netcdf_cds_ke_harian,
    bangun_grid_sel,
    hitung_ambang_kelas,
    hitung_defisit_dan_cdd,
    hitung_klimatologi_b2,
    hitung_parameter_normalisasi,
    hitung_riwayat_hotspot_30h,
    hitung_sha256_konfigurasi,
    hitung_skor_gabungan,
    muat_konfigurasi_kerawanan,
    normalisasi_komponen,
    pelajari_pemetaan_kuantil,
    tetapkan_kelas,
    unduh_cds_era5_bulanan,
    unduh_firms_rentang_bercache,
)

DEFAULT_PROTOCOL_PATH = REPO_ROOT / "docs" / "protokol_backtest_kerawanan.md"
DEFAULT_LAPORAN_LOKAL_DIR = Path(DATA_ROOT) / "laporan_lokal" / "kerawanan"


def _parse_date(val: Any) -> date:
    if isinstance(val, date):
        return val
    return date.fromisoformat(str(val)[:10])


def _iter_tanggal(mulai: Any, akhir: Any) -> List[date]:
    d0 = _parse_date(mulai)
    d1 = _parse_date(akhir)
    return [d0 + timedelta(days=k) for k in range((d1 - d0).days + 1)]


def verifikasi_kunci_protokol(
    config_path: Path = DEFAULT_CONFIG_PATH,
    protocol_path: Path = DEFAULT_PROTOCOL_PATH,
) -> str:
    """
    Memastikan periode uji hanya boleh dijalankan setelah `docs/protokol_backtest_kerawanan.md`
    mencantumkan SHA-256 persis dari `config/kerawanan.json` yang sudah terkunci.
    """
    cfg = muat_konfigurasi_kerawanan(config_path)
    if cfg["normalisasi"].get("parameter") is None:
        raise RuntimeError("Kunci protokol gagal: normalisasi.parameter di config masih null.")
    amb = cfg["kelas"].get("ambang") or {}
    if amb.get("sedang_min") is None or amb.get("tinggi_min") is None:
        raise RuntimeError("Kunci protokol gagal: kelas.ambang di config masih null.")
    if not Path(protocol_path).exists():
        raise RuntimeError(f"Kunci protokol gagal: berkas protokol belum ada ({protocol_path}).")
    sha = hitung_sha256_konfigurasi(config_path)
    teks = Path(protocol_path).read_text(encoding="utf-8")
    if sha not in teks:
        raise RuntimeError(
            f"Kunci protokol gagal: SHA-256 config ({sha}) tidak ditemukan di {protocol_path}."
        )
    return sha


def hitung_roc_auc(y_true: np.ndarray, y_score: np.ndarray) -> Optional[float]:
    """Menghitung ROC-AUC eksak (statistik Mann-Whitney U dengan rata-rata peringkat untuk nilai kembar)."""
    y = np.asarray(y_true, dtype=np.int8)
    s = np.asarray(y_score, dtype=np.float64)
    valid = np.isfinite(s)
    y, s = y[valid], s[valid]
    n_pos = int(np.sum(y == 1))
    n_neg = int(np.sum(y == 0))
    if n_pos == 0 or n_neg == 0:
        return None
    ranks = rankdata(s, method="average")
    u_stat = float(np.sum(ranks[y == 1])) - n_pos * (n_pos + 1) / 2.0
    return float(u_stat / (n_pos * n_neg))


def hitung_pr_auc(y_true: np.ndarray, y_score: np.ndarray) -> Optional[float]:
    """
    Menghitung PR-AUC / Average Precision eksak (pengelompokan skor kembar agar stabil):
    AP = sum_k (R_k - R_{k-1}) * P_k dari ambang skor tinggi ke rendah.
    """
    y = np.asarray(y_true, dtype=np.int8)
    s = np.asarray(y_score, dtype=np.float64)
    valid = np.isfinite(s)
    y, s = y[valid], s[valid]
    n_pos = int(np.sum(y == 1))
    if n_pos == 0 or y.size == 0:
        return None
    order = np.argsort(-s, kind="mergesort")
    y_sorted = y[order]
    s_sorted = s[order]
    distinct_idx = np.where(np.diff(s_sorted) != 0)[0]
    thr_idx = np.r_[distinct_idx, y_sorted.size - 1]
    tps = np.cumsum(y_sorted)[thr_idx].astype(np.float64)
    fps = (1.0 + thr_idx.astype(np.float64)) - tps
    prec = tps / (tps + fps)
    rec = tps / float(n_pos)
    rec_prev = np.r_[0.0, rec[:-1]]
    return float(np.sum((rec - rec_prev) * prec))


def _roc_pr_dari_histogram(pos_h: np.ndarray, neg_h: np.ndarray) -> Tuple[Optional[float], Optional[float]]:
    """Menghitung ROC-AUC dan AP dari histogram skor terurut naik (bin 0..B-1)."""
    n_pos = float(np.sum(pos_h))
    n_neg = float(np.sum(neg_h))
    if n_pos <= 0.0 or n_neg <= 0.0:
        return None, None
    # ROC-AUC Mann-Whitney pada histogram: skor b lebih besar dari semua < b + 0.5 * seri di b
    cum_neg_below = np.cumsum(neg_h) - neg_h
    auc = float(np.sum(pos_h * (cum_neg_below + 0.5 * neg_h)) / (n_pos * n_neg))

    # PR-AUC / AP dari bin tertinggi ke terendah
    p_rev = pos_h[::-1]
    n_rev = neg_h[::-1]
    tp_cum = np.cumsum(p_rev)
    tot_cum = tp_cum + np.cumsum(n_rev)
    mask = p_rev > 0
    prec = tp_cum[mask] / tot_cum[mask]
    rec_diff = p_rev[mask] / n_pos
    ap = float(np.sum(rec_diff * prec))
    return auc, ap


def _buat_histogram_per_blok(
    blok_idx: np.ndarray,
    n_blok: int,
    y_true: np.ndarray,
    y_score: np.ndarray,
    n_bins: int = 4000,
) -> Tuple[np.ndarray, np.ndarray]:
    s = np.clip(np.asarray(y_score, dtype=np.float64), 0.0, 1.0)
    b_idx = np.minimum(n_bins - 1, np.floor(s * n_bins).astype(np.int32))
    pos_h = np.zeros((n_blok, n_bins), dtype=np.float64)
    neg_h = np.zeros((n_blok, n_bins), dtype=np.float64)
    pos_m = y_true == 1
    neg_m = y_true == 0
    np.add.at(pos_h, (blok_idx[pos_m], b_idx[pos_m]), 1.0)
    np.add.at(neg_h, (blok_idx[neg_m], b_idx[neg_m]), 1.0)
    return pos_h, neg_h


def bootstrap_metrik_berpasangan(
    tanggal_arr: np.ndarray,
    y_true: np.ndarray,
    skor_a: np.ndarray,
    skor_b: np.ndarray,
    seed: int = 42,
    n_iter: int = 2000,
    panjang_blok_hari: int = 7,
    n_bins: int = 4000,
) -> Dict[str, Any]:
    """
    Bootstrap blok mingguan berpasangan untuk membandingkan `skor_a` (mis. B3) vs `skor_b` (mis. B1/B2).
    Blok tanggal yang sama disampling ulang bersama untuk kedua skor.
    """
    valid = np.isfinite(skor_a) & np.isfinite(skor_b)
    tgl = tanggal_arr[valid]
    y = y_true[valid].astype(np.int8)
    sa = skor_a[valid].astype(np.float64)
    sb = skor_b[valid].astype(np.float64)
    if y.size == 0 or np.sum(y == 1) == 0 or np.sum(y == 0) == 0:
        return {"n": int(y.size), "roc_a": None, "roc_b": None, "pr_a": None, "pr_b": None}

    # Nilai titik eksak
    roc_a_ex = hitung_roc_auc(y, sa)
    roc_b_ex = hitung_roc_auc(y, sb)
    pr_a_ex = hitung_pr_auc(y, sa)
    pr_b_ex = hitung_pr_auc(y, sb)

    # Indeks blok mingguan berdasarkan offset hari dari tanggal minimum
    ord_days = np.asarray([int(d) for d in tgl], dtype=np.int64)
    b_raw = (ord_days - ord_days.min()) // int(panjang_blok_hari)
    _, blok_idx = np.unique(b_raw, return_inverse=True)
    n_blok = int(blok_idx.max()) + 1

    pa_h, na_h = _buat_histogram_per_blok(blok_idx, n_blok, y, sa, n_bins=n_bins)
    pb_h, nb_h = _buat_histogram_per_blok(blok_idx, n_blok, y, sb, n_bins=n_bins)

    # Cek galat diskretisasi histogram terhadap nilai titik eksak
    roc_a_bin, pr_a_bin = _roc_pr_dari_histogram(pa_h.sum(axis=0), na_h.sum(axis=0))
    galat_bin_roc = None if (roc_a_ex is None or roc_a_bin is None) else abs(roc_a_ex - roc_a_bin)
    galat_bin_pr = None if (pr_a_ex is None or pr_a_bin is None) else abs(pr_a_ex - pr_a_bin)

    rng = np.random.default_rng(int(seed))
    diff_roc: List[float] = []
    diff_pr: List[float] = []
    for _ in range(int(n_iter)):
        idx_sample = rng.integers(0, n_blok, size=n_blok)
        w = np.bincount(idx_sample, minlength=n_blok).astype(np.float64)
        ra, pra = _roc_pr_dari_histogram(w @ pa_h, w @ na_h)
        rb, prb = _roc_pr_dari_histogram(w @ pb_h, w @ nb_h)
        if ra is not None and rb is not None:
            diff_roc.append(ra - rb)
        if pra is not None and prb is not None:
            diff_pr.append(pra - prb)

    def _ci(vals: List[float]) -> Optional[List[float]]:
        if not vals:
            return None
        arr = np.asarray(vals, dtype=np.float64)
        return [round(float(np.quantile(arr, 0.025)), 6), round(float(np.quantile(arr, 0.975)), 6)]

    return {
        "n": int(y.size),
        "n_pos": int(np.sum(y == 1)),
        "base_rate": round(float(np.mean(y)), 6),
        "n_blok_mingguan": n_blok,
        "roc_a": None if roc_a_ex is None else round(roc_a_ex, 6),
        "roc_b": None if roc_b_ex is None else round(roc_b_ex, 6),
        "roc_diff": None if (roc_a_ex is None or roc_b_ex is None) else round(roc_a_ex - roc_b_ex, 6),
        "roc_diff_ci95": _ci(diff_roc),
        "pr_a": None if pr_a_ex is None else round(pr_a_ex, 6),
        "pr_b": None if pr_b_ex is None else round(pr_b_ex, 6),
        "pr_diff": None if (pr_a_ex is None or pr_b_ex is None) else round(pr_a_ex - pr_b_ex, 6),
        "pr_diff_ci95": _ci(diff_pr),
        "galat_histogram_roc": None if galat_bin_roc is None else round(galat_bin_roc, 6),
        "galat_histogram_pr": None if galat_bin_pr is None else round(galat_bin_pr, 6),
    }


def hitung_precision_recall_kelas(
    y_true: np.ndarray,
    kelas_arr: np.ndarray,
) -> Dict[str, Dict[str, Optional[float]]]:
    """Menghitung precision dan recall pada ambang kelas `tinggi` dan `sedang+tinggi`."""
    y = np.asarray(y_true, dtype=np.int8)
    n_pos = int(np.sum(y == 1))
    hasil: Dict[str, Dict[str, Optional[float]]] = {}
    for nama, mask in (
        ("tinggi", kelas_arr == "tinggi"),
        ("sedang_plus_tinggi", (kelas_arr == "sedang") | (kelas_arr == "tinggi")),
    ):
        tp = int(np.sum((y == 1) & mask))
        pred_pos = int(np.sum(mask))
        prec = float(tp / pred_pos) if pred_pos > 0 else None
        rec = float(tp / n_pos) if n_pos > 0 else None
        hasil[nama] = {
            "tp": tp,
            "pred_pos": pred_pos,
            "precision": None if prec is None else round(prec, 6),
            "recall": None if rec is None else round(rec, 6),
        }
    return hasil


def hitung_frekuensi_per_kelas_bootstrap(
    tanggal_ord: np.ndarray,
    y_true: np.ndarray,
    kelas_arr: np.ndarray,
    seed: int = 42,
    n_iter: int = 2000,
    panjang_blok_hari: int = 7,
) -> Dict[str, Dict[str, Any]]:
    """Menghitung frekuensi hotspot teramati per kelas beserta CI 95% bootstrap blok mingguan."""
    b_raw = (tanggal_ord - tanggal_ord.min()) // int(panjang_blok_hari)
    _, blok_idx = np.unique(b_raw, return_inverse=True)
    n_blok = int(blok_idx.max()) + 1
    rng = np.random.default_rng(int(seed))
    w_mat = np.zeros((int(n_iter), n_blok), dtype=np.float64)
    for it in range(int(n_iter)):
        idx_s = rng.integers(0, n_blok, size=n_blok)
        w_mat[it] = np.bincount(idx_s, minlength=n_blok)

    out: Dict[str, Dict[str, Any]] = {}
    for kls in ("rendah", "sedang", "tinggi"):
        m = kelas_arr == kls
        n_tot = int(np.sum(m))
        n_pos = int(np.sum(y_true[m] == 1))
        if n_tot == 0:
            out[kls] = {"n": 0, "n_pos": 0, "freq": None, "ci95": None}
            continue
        tot_per_b = np.bincount(blok_idx[m], minlength=n_blok).astype(np.float64)
        pos_per_b = np.bincount(blok_idx[m & (y_true == 1)], minlength=n_blok).astype(np.float64)
        boot_tot = w_mat @ tot_per_b
        boot_pos = w_mat @ pos_per_b
        valid = boot_tot > 0
        freqs = boot_pos[valid] / boot_tot[valid]
        out[kls] = {
            "n": n_tot,
            "n_pos": n_pos,
            "freq": round(float(n_pos / n_tot), 6),
            "ci95": [round(float(np.quantile(freqs, 0.025)), 6), round(float(np.quantile(freqs, 0.975)), 6)]
            if freqs.size > 0
            else None,
        }
    return out


def hitung_episode_independen(
    sel_aktif_per_tgl: Mapping[str, int],
    min_sel_aktif_harian: int = 5,
    jeda_hari_pisah: int = 7,
) -> Dict[str, Any]:
    """
    Mengidentifikasi episode kebakaran independen pada satu kotak wilayah:
    hari aktif bila jumlah sel berlabel positif >= `min_sel_aktif_harian`.
    Dua klaster dianggap terpisah bila dipisahkan >= `jeda_hari_pisah` hari tenang berturut-turut.
    """
    tgl_sorted = sorted(sel_aktif_per_tgl)
    aktif_tgl = [t for t in tgl_sorted if int(sel_aktif_per_tgl[t]) >= int(min_sel_aktif_harian)]
    if not aktif_tgl:
        return {"jumlah_episode": 0, "episode": []}

    episodes: List[Dict[str, Any]] = []
    cur_start = _parse_date(aktif_tgl[0])
    cur_end = cur_start
    cur_days = [aktif_tgl[0]]

    for ts in aktif_tgl[1:]:
        d = _parse_date(ts)
        gap = (d - cur_end).days - 1
        if gap >= int(jeda_hari_pisah):
            puncak_t = max(cur_days, key=lambda x: sel_aktif_per_tgl[x])
            episodes.append(
                {
                    "mulai": cur_start.isoformat(),
                    "akhir": cur_end.isoformat(),
                    "durasi_hari_aktif": len(cur_days),
                    "puncak_tanggal": puncak_t,
                    "puncak_sel_aktif": int(sel_aktif_per_tgl[puncak_t]),
                }
            )
            cur_start = d
            cur_days = [ts]
        else:
            cur_days.append(ts)
        cur_end = d

    puncak_t = max(cur_days, key=lambda x: sel_aktif_per_tgl[x])
    episodes.append(
        {
            "mulai": cur_start.isoformat(),
            "akhir": cur_end.isoformat(),
            "durasi_hari_aktif": len(cur_days),
            "puncak_tanggal": puncak_t,
            "puncak_sel_aktif": int(sel_aktif_per_tgl[puncak_t]),
        }
    )
    return {"jumlah_episode": len(episodes), "episode": episodes}


def _area_gabung_cds(cfg: Mapping[str, Any]) -> List[float]:
    ws = list(cfg["grid"]["wilayah"].values())
    return [
        max(float(w["lat_max"]) for w in ws),
        min(float(w["lon_min"]) for w in ws),
        min(float(w["lat_min"]) for w in ws),
        max(float(w["lon_max"]) for w in ws),
    ]


def _unduh_cds_gabung(
    tahun: int,
    bulan_list: Sequence[int],
    cfg: Mapping[str, Any],
    cds_dir: Path,
) -> Path:
    import cdsapi  # type: ignore

    cds_dir.mkdir(parents=True, exist_ok=True)
    tag = f"{min(bulan_list):02d}" if len(bulan_list) == 1 else f"{min(bulan_list):02d}-{max(bulan_list):02d}"
    out_file = cds_dir / f"era5_gabung_{tahun}_{tag}.nc"
    if out_file.exists() and out_file.stat().st_size > 0:
        return out_file
    req = {
        "product_type": ["reanalysis"],
        "variable": list(cfg["api"]["cds_variabel"]),
        "year": [f"{int(tahun):04d}"],
        "month": [f"{int(m):02d}" for m in bulan_list],
        "day": [f"{d:02d}" for d in range(1, 32)],
        "time": [f"{h:02d}:00" for h in range(24)],
        "data_format": "netcdf",
        "download_format": "unarchived",
        "area": _area_gabung_cds(cfg),
    }
    tmp_path = out_file.with_suffix(".part")
    client = cdsapi.Client()
    client.retrieve(cfg["api"]["cds_dataset"], req, str(tmp_path))
    tmp_path.replace(out_file)
    return out_file


def _daftar_file_cds_tersedia(
    wilayah: str,
    tahun_list: Sequence[int],
    bulan_2018: Sequence[int],
    cds_dir: Path,
) -> List[Path]:
    nc_paths: List[Path] = []
    if bulan_2018:
        b_tag = f"{min(bulan_2018):02d}"
        p_gab = cds_dir / f"era5_gabung_2018_{b_tag}.nc"
        p_wil = cds_dir / f"era5_{wilayah}_2018_{b_tag}.nc"
        if p_gab.exists():
            nc_paths.append(p_gab)
        elif p_wil.exists():
            nc_paths.append(p_wil)
        else:
            raise FileNotFoundError(f"Berkas cache CDS ERA5 belum ada: {p_gab} / {p_wil}")
    for th in tahun_list:
        p_yr = cds_dir / f"era5_{wilayah}_{th}_01-12.nc"
        p_h1 = cds_dir / f"era5_gabung_{th}_01-06.nc"
        p_h2 = cds_dir / f"era5_gabung_{th}_07-12.nc"
        if p_h1.exists() and p_h2.exists():
            nc_paths.extend([p_h1, p_h2])
        elif p_yr.exists():
            nc_paths.append(p_yr)
        else:
            # Cek apakah potongan bulanan tersedia
            bulanan = [cds_dir / f"era5_gabung_{th}_{m:02d}.nc" for m in range(1, 13)]
            if all(p.exists() for p in bulanan):
                nc_paths.extend(bulanan)
            else:
                raise FileNotFoundError(f"Berkas cache CDS ERA5 tahun {th} belum lengkap di {cds_dir}")
    return nc_paths


def _muat_cuaca_dan_hotspot_wilayah(
    wilayah: str,
    tahun_list: Sequence[int],
    bulan_2018: Sequence[int],
    hp_mulai: str,
    hp_akhir: str,
    cfg: Mapping[str, Any],
    cache_dir: Path,
) -> Tuple[Dict[str, Any], Dict[str, Dict[str, Dict[str, Optional[float]]]], Dict[str, np.ndarray]]:
    grid_info = bangun_grid_sel(cfg, wilayah)
    cds_dir = cache_dir / "cds_era5"
    nc_paths = _daftar_file_cds_tersedia(wilayah, tahun_list, bulan_2018, cds_dir)
    cuaca_harian = baca_netcdf_cds_ke_harian(nc_paths, grid_info, cfg)

    src_hp = cfg["sensor_firms"]["arsip"]
    raw_hp = unduh_firms_rentang_bercache(
        wilayah,
        hp_mulai,
        hp_akhir,
        source=src_hp,
        cfg=cfg,
        cache_dir=cache_dir / "firms" / src_hp / wilayah,
    )
    tgl_semua = [d.isoformat() for d in _iter_tanggal(hp_mulai, hp_akhir)]
    hp_grid = agregasi_hotspot_harian_ke_grid(
        raw_hp,
        grid_info=grid_info,
        confidence_lolos=cfg["sensor_firms"]["confidence_lolos"],
        tanggal_valid=tgl_semua,
    )
    return grid_info, cuaca_harian, hp_grid


def _rakit_dataset_fitur_vektor(
    wilayah_list: Sequence[str],
    tgl_terbit_mulai: str,
    tgl_terbit_akhir: str,
    horizons: Sequence[int],
    cfg: Mapping[str, Any],
    cache_dir: Path,
    tahun_cds: Sequence[int],
    bulan_2018: Sequence[int],
    hp_mulai: str,
    hp_akhir: str,
    klimatologi_b2: Optional[Mapping[str, float]] = None,
) -> Dict[str, Any]:
    """
    Membangun array NumPy fitur, skor B1/B2/B3, ablasi, dan label untuk efisiensi tinggi.
    """
    norm_params = cfg["normalisasi"]["parameter"]
    bobot = cfg["bobot"]
    ambang_kelas = cfg["kelas"]["ambang"]
    j_hujan = int(cfg["jendela"]["hujan_defisit_hari"])
    j_cdd = int(cfg["jendela"]["cdd_maks_hari"])
    j_hp = int(cfg["jendela"]["hotspot_riwayat_hari"])
    amb_hujan = float(cfg["ambang_hujan_berarti_mm"])

    rows_wil: List[str] = []
    rows_cid: List[str] = []
    rows_terbit: List[int] = []
    rows_target: List[int] = []
    rows_target_str: List[str] = []
    rows_h: List[int] = []
    rows_y: List[int] = []
    raw_dict: Dict[str, List[float]] = {
        "hujan_14h_mm": [],
        "cdd_hari": [],
        "soil_moisture_0_7cm_m3m3": [],
        "suhu_maks_c": [],
        "hotspot_30h_log1p": [],
    }
    norm_dict: Dict[str, List[float]] = {k: [] for k in KOMPONEN_URUTAN}
    b2_list: List[float] = []
    sel_aktif_per_wil_tgl: Dict[str, Dict[str, int]] = {}

    terbit_dates = _iter_tanggal(tgl_terbit_mulai, tgl_terbit_akhir)

    for wil in wilayah_list:
        grid_info, cuaca_harian, hp_grid = _muat_cuaca_dan_hotspot_wilayah(
            wilayah=wil,
            tahun_list=tahun_cds,
            bulan_2018=bulan_2018,
            hp_mulai=hp_mulai,
            hp_akhir=hp_akhir,
            cfg=cfg,
            cache_dir=cache_dir,
        )
        n_lat, n_lon = int(grid_info["n_lat"]), int(grid_info["n_lon"])
        sel_list = grid_info["sel"]
        n_sel = len(sel_list)

        # Catat sel aktif harian untuk perhitungan episode independen (h=0 label per tanggal target)
        aktif_map: Dict[str, int] = {}
        for tgl_s, mat in hp_grid.items():
            if tgl_terbit_mulai <= tgl_s <= _parse_date(hp_akhir).isoformat():
                aktif_map[tgl_s] = int(np.sum(mat >= 1))
        sel_aktif_per_wil_tgl[wil] = aktif_map

        # Pre-index cuaca harian per tanggal ke matriks (n_tgl, n_sel) agar cepat
        tgl_cuaca_all = sorted({d for cdict in cuaca_harian.values() for d in cdict})
        d_to_i = {d: i for i, d in enumerate(tgl_cuaca_all)}
        n_d = len(tgl_cuaca_all)
        p_mat = np.full((n_d, n_sel), np.nan, dtype=np.float64)
        t_mat = np.full((n_d, n_sel), np.nan, dtype=np.float64)
        s_mat = np.full((n_d, n_sel), np.nan, dtype=np.float64)
        for si, s in enumerate(sel_list):
            sd = cuaca_harian.get(s["cell_id"], {})
            for d_s, vals in sd.items():
                di = d_to_i[d_s]
                if vals["precip_sum_mm"] is not None:
                    p_mat[di, si] = vals["precip_sum_mm"]
                if vals["tmax_c"] is not None:
                    t_mat[di, si] = vals["tmax_c"]
                if vals["sm_mean_m3m3"] is not None:
                    s_mat[di, si] = vals["sm_mean_m3m3"]

        # Pre-hitung hujan_14h & CDD berakhir pada setiap tanggal cuaca
        rain14_mat = np.full((n_d, n_sel), np.nan, dtype=np.float64)
        cdd_mat = np.full((n_d, n_sel), np.nan, dtype=np.float64)
        for di in range(j_hujan - 1, n_d):
            # Pastikan tanggal berurutan penuh j_hujan hari
            d_end = _parse_date(tgl_cuaca_all[di])
            d_start = _parse_date(tgl_cuaca_all[di - (j_hujan - 1)])
            if (d_end - d_start).days != j_hujan - 1:
                continue
            win = p_mat[di - (j_hujan - 1) : di + 1, :]  # (14, n_sel), kronologis
            valid_win = np.all(np.isfinite(win), axis=0)
            rain14_mat[di, valid_win] = np.sum(win[:, valid_win], axis=0)

            # CDD mundur (di -> di-13)
            rev = win[::-1, :]
            cdd_out = np.zeros(n_sel, dtype=np.float64)
            active = np.ones(n_sel, dtype=bool)
            for k in range(min(j_cdd, j_hujan)):
                vk = rev[k]
                miss = ~np.isfinite(vk) & active
                cdd_out[miss] = np.nan
                active[miss] = False
                wet = np.isfinite(vk) & (vk >= amb_hujan) & active
                active[wet] = False
                dry = np.isfinite(vk) & (vk < amb_hujan) & active
                cdd_out[dry] += 1.0
            cdd_mat[di] = cdd_out

        # Pre-hitung hotspot 30h 3x3 STRICT < t untuk setiap tanggal terbit
        hp30_cache: Dict[str, np.ndarray] = {}
        for dt_t in terbit_dates:
            ts = dt_t.isoformat()
            hp30_cache[ts] = hitung_riwayat_hotspot_30h(
                hp_grid, tanggal_terbit=dt_t, jendela_hari=j_hp, shape=(n_lat, n_lon)
            ).reshape(-1)

        # Iterasi tanggal terbit & horizon
        cids_arr = [s["cell_id"] for s in sel_list]
        for dt_t in terbit_dates:
            ts = dt_t.isoformat()
            t_ord = dt_t.toordinal()
            hp30_vec = hp30_cache[ts]
            hp_log_vec = np.where(np.isfinite(hp30_vec) & (hp30_vec >= 0.0), np.log1p(hp30_vec), np.nan)
            for h in horizons:
                dt_d = dt_t + timedelta(days=int(h))
                ds = dt_d.isoformat()
                if ds not in d_to_i or ds not in hp_grid:
                    continue
                di = d_to_i[ds]
                d_ord = dt_d.toordinal()
                y_vec = (hp_grid[ds].reshape(-1) >= 1).astype(np.int8)
                r14_vec = rain14_mat[di]
                cdd_vec = cdd_mat[di]
                sm_vec = s_mat[di]
                tm_vec = t_mat[di]

                rows_wil.extend([wil] * n_sel)
                rows_cid.extend(cids_arr)
                rows_terbit.extend([t_ord] * n_sel)
                rows_target.extend([d_ord] * n_sel)
                rows_target_str.extend([ds] * n_sel)
                rows_h.extend([int(h)] * n_sel)
                rows_y.extend(y_vec.tolist())

                raw_dict["hujan_14h_mm"].extend(r14_vec.tolist())
                raw_dict["cdd_hari"].extend(cdd_vec.tolist())
                raw_dict["soil_moisture_0_7cm_m3m3"].extend(sm_vec.tolist())
                raw_dict["suhu_maks_c"].extend(tm_vec.tolist())
                raw_dict["hotspot_30h_log1p"].extend(hp_log_vec.tolist())

                if norm_params:
                    for nm in KOMPONEN_URUTAN:
                        km, balik = KOMPONEN_MENTAH_MAP[nm]
                        p = norm_params[km]
                        pl, ph = float(p["p_low"]), float(p["p_high"])
                        span = ph - pl
                        src_v = {
                            "hujan_14h_mm": r14_vec,
                            "cdd_hari": cdd_vec,
                            "soil_moisture_0_7cm_m3m3": sm_vec,
                            "suhu_maks_c": tm_vec,
                            "hotspot_30h_log1p": hp_log_vec,
                        }[km]
                        if span <= 0:
                            nv = np.where(np.isfinite(src_v), 0.0, np.nan)
                        else:
                            nv = (ph - src_v) / span if balik else (src_v - pl) / span
                            nv = np.clip(nv, 0.0, 1.0)
                        norm_dict[nm].extend(nv.tolist())
                if klimatologi_b2 is not None:
                    bln = f"{dt_d.month:02d}"
                    b2_list.extend(
                        [klimatologi_b2.get(f"{wil}|{cid}|{bln}", np.nan) for cid in cids_arr]
                    )

    raw_np = {k: np.asarray(v, dtype=np.float64) for k, v in raw_dict.items()}
    norm_np = {k: np.asarray(v, dtype=np.float64) for k, v in norm_dict.items()} if norm_params else None

    b3 = None
    kelas = None
    if norm_np is not None:
        w_sum = sum(float(bobot[k]) for k in KOMPONEN_URUTAN)
        b3 = np.zeros(len(rows_y), dtype=np.float64)
        valid_all = np.ones(len(rows_y), dtype=bool)
        for k in KOMPONEN_URUTAN:
            valid_all &= np.isfinite(norm_np[k])
            b3 += float(bobot[k]) * np.where(np.isfinite(norm_np[k]), norm_np[k], 0.0)
        b3 = np.where(valid_all, b3 / w_sum, np.nan)
        if ambang_kelas.get("sedang_min") is not None and ambang_kelas.get("tinggi_min") is not None:
            smn = float(ambang_kelas["sedang_min"])
            tmn = float(ambang_kelas["tinggi_min"])
            kelas = np.full(len(rows_y), "tidak_ada_data", dtype=object)
            kelas[valid_all & (b3 < smn)] = "rendah"
            kelas[valid_all & (b3 >= smn) & (b3 < tmn)] = "sedang"
            kelas[valid_all & (b3 >= tmn)] = "tinggi"

    return {
        "wilayah": np.asarray(rows_wil, dtype=object),
        "cell_id": np.asarray(rows_cid, dtype=object),
        "tanggal_terbit_ord": np.asarray(rows_terbit, dtype=np.int64),
        "tanggal_target_ord": np.asarray(rows_target, dtype=np.int64),
        "tanggal_target_str": np.asarray(rows_target_str, dtype=object),
        "horizon": np.asarray(rows_h, dtype=np.int8),
        "y": np.asarray(rows_y, dtype=np.int8),
        "raw": raw_np,
        "norm": norm_np,
        "b3": b3,
        "b2": np.asarray(b2_list, dtype=np.float64) if klimatologi_b2 is not None else None,
        "kelas": kelas,
        "sel_aktif_per_wil_tgl": sel_aktif_per_wil_tgl,
    }


def mode_unduh_awal(cfg: Mapping[str, Any], cache_dir: Path) -> None:
    from concurrent.futures import ThreadPoolExecutor, as_completed

    cds_dir = cache_dir / "cds_era5"
    tugas: List[Tuple[int, List[int]]] = [(2018, [12])]
    for th in range(2019, 2023):
        tugas.append((th, [1, 2, 3, 4, 5, 6]))
        tugas.append((th, [7, 8, 9, 10, 11, 12]))

    print(f"[unduh-awal] Mengunduh {len(tugas)} paket CDS ERA5 gabungan (2018-12..2022-12, max_workers=2)...")
    with ThreadPoolExecutor(max_workers=2) as ex:
        futs = {ex.submit(_unduh_cds_gabung, th, bln, cfg, cds_dir): (th, bln) for th, bln in tugas}
        for fut in as_completed(futs):
            th, bln = futs[fut]
            p = fut.result()
            print(f"  OK {p.name} ({p.stat().st_size} B)")

    src = cfg["sensor_firms"]["arsip"]
    for wil in ("riau", "kalteng"):
        hps = unduh_firms_rentang_bercache(
            wil,
            cfg["pembagian_periode"]["warmup_mulai"],
            cfg["pembagian_periode"]["awal_akhir"],
            source=src,
            cfg=cfg,
            cache_dir=cache_dir / "firms" / src / wil,
        )
        print(f"  OK FIRMS {wil}: {len(hps)} baris mentah")


def mode_cek_cds_vs_om(cfg: Mapping[str, Any], cache_dir: Path, out_dir: Path) -> Dict[str, Any]:
    """Verifikasi kesetaraan CDS ERA5 harian UTC vs Open-Meteo Archive (models=era5) pada 3 sel darat x 1 bulan."""
    sampel = [
        ("kalteng", 5, 8),   # darat Kalteng
        ("kalteng", 10, 12), # darat tengah Kalteng
        ("riau", 8, 8),      # darat Riau
    ]
    start_s, end_s = "2022-07-01", "2022-07-31"
    laporan: Dict[str, Any] = {"periode": f"{start_s}..{end_s}", "sel": [], "ringkasan": {}}
    errs: Dict[str, List[float]] = {"precip_sum_mm": [], "tmax_c": [], "sm_mean_m3m3": []}
    cds_dir = cache_dir / "cds_era5"

    for wil, r, c in sampel:
        gi = bangun_grid_sel(cfg, wil)
        cid = f"r{r:02d}_c{c:02d}"
        s_obj = next(s for s in gi["sel"] if s["cell_id"] == cid)
        lat, lon = float(s_obj["lat"]), float(s_obj["lon"])

        nc_paths = _daftar_file_cds_tersedia(wil, [2022], [], cds_dir)
        cds_data = baca_netcdf_cds_ke_harian(nc_paths, gi, cfg)[cid]

        om_resp = ambil_open_meteo_hourly_batch(
            coords=[(lat, lon)],
            url_base=cfg["api"]["open_meteo_archive_url"],
            cfg=cfg,
            start_date=start_s,
            end_date=end_s,
            model=cfg["api"]["model_archive"],
        )[0]
        hr = om_resp["hourly"]
        om_data = agregasi_jam_ke_harian_utc(
            hr["time"], hr["precipitation"], hr["temperature_2m"], hr["soil_moisture_0_to_7cm"], cfg
        )

        per_var: Dict[str, Any] = {}
        for var in ("precip_sum_mm", "tmax_c", "sm_mean_m3m3"):
            diffs = []
            for d_s in sorted(om_data):
                vc = cds_data.get(d_s, {}).get(var)
                vo = om_data[d_s].get(var)
                if vc is not None and vo is not None:
                    diff = float(vo - vc)
                    diffs.append(diff)
                    errs[var].append(diff)
            if diffs:
                arr = np.asarray(diffs, dtype=np.float64)
                per_var[var] = {
                    "n": int(arr.size),
                    "bias_om_minus_cds": round(float(np.mean(arr)), 5),
                    "mae": round(float(np.mean(np.abs(arr))), 5),
                    "rmse": round(float(np.sqrt(np.mean(arr ** 2))), 5),
                    "max_abs": round(float(np.max(np.abs(arr))), 5),
                }
        laporan["sel"].append(
            {
                "wilayah": wil,
                "cell_id": cid,
                "lat": lat,
                "lon": lon,
                "om_lat_snapped": om_resp.get("latitude"),
                "om_lon_snapped": om_resp.get("longitude"),
                "om_elevation_m": om_resp.get("elevation"),
                "metrik": per_var,
            }
        )

    for var, dlist in errs.items():
        if dlist:
            arr = np.asarray(dlist, dtype=np.float64)
            laporan["ringkasan"][var] = {
                "n": int(arr.size),
                "bias_om_minus_cds": round(float(np.mean(arr)), 5),
                "mae": round(float(np.mean(np.abs(arr))), 5),
                "rmse": round(float(np.sqrt(np.mean(arr ** 2))), 5),
                "max_abs": round(float(np.max(np.abs(arr))), 5),
            }

    out_dir.mkdir(parents=True, exist_ok=True)
    fp = out_dir / "verifikasi_cds_vs_open_meteo_2022_07.json"
    fp.write_text(json.dumps(laporan, indent=2), encoding="utf-8")
    print(json.dumps(laporan, indent=2))
    return laporan


def mode_cek_bias_2022(
    config_path: Path,
    cfg: Mapping[str, Any],
    cache_dir: Path,
    out_dir: Path,
) -> Dict[str, Any]:
    """
    Langkah 1.0b: bandingkan ERA5 (CDS) vs Historical Forecast API (models=ecmwf_ifs)
    pada <= 40 sel DARAT di tahun 2022 (periode awal SAJA). Bila bias material menurut kriteria
    terkunci, pelajari pemetaan kuantil 2022 -> simpan ke config/kerawanan.json.
    """
    sampel_def = [("riau", 15), ("kalteng", 20)]  # total 35 sel <= 40
    start_s, end_s = "2022-01-01", "2022-12-31"
    hf_cache_dir = cache_dir / "om_hf_2022"
    hf_cache_dir.mkdir(parents=True, exist_ok=True)
    cds_dir = cache_dir / "cds_era5"

    pairs: Dict[str, Tuple[List[float], List[float], List[str]]] = {
        "hujan_14h_mm": ([], [], []),
        "soil_moisture_0_7cm_m3m3": ([], [], []),
        "suhu_maks_c": ([], [], []),
        "precip_sum_mm": ([], [], []),
    }
    n_sel_tot = 0

    for wil, target_n in sampel_def:
        gi = bangun_grid_sel(cfg, wil)
        nc_paths = _daftar_file_cds_tersedia(wil, [2022], [], cds_dir)
        cds_all = baca_netcdf_cds_ke_harian(nc_paths, gi, cfg)

        # Pilih target_n sel DARAT (sm_mean_m3m3 valid pada >= 300 hari di 2022)
        kandidat_darat = [
            s
            for s in gi["sel"]
            if sum(1 for v in cds_all[s["cell_id"]].values() if v.get("sm_mean_m3m3") is not None) >= 300
        ]
        idxs = np.linspace(0, len(kandidat_darat) - 1, num=min(target_n, len(kandidat_darat)), dtype=int)
        chosen = [kandidat_darat[i] for i in idxs]
        n_sel_tot += len(chosen)

        cache_fp = hf_cache_dir / f"hf_{wil}_2022_{cfg['api']['model_operasional']}_{target_n}sel.json"
        if cache_fp.exists():
            resps = json.loads(cache_fp.read_text(encoding="utf-8"))
        else:
            coords = [(float(s["lat"]), float(s["lon"])) for s in chosen]
            resps = ambil_open_meteo_hourly_batch(
                coords=coords,
                url_base=cfg["api"]["open_meteo_historical_forecast_url"],
                cfg=cfg,
                start_date=start_s,
                end_date=end_s,
                model=cfg["api"]["model_operasional"],
            )
            cache_fp.write_text(json.dumps(resps), encoding="utf-8")

        for s_obj, resp in zip(chosen, resps):
            cid = s_obj["cell_id"]
            hr = resp["hourly"]
            hf_d = agregasi_jam_ke_harian_utc(
                hr["time"], hr["precipitation"], hr["temperature_2m"], hr["soil_moisture_0_to_7cm"], cfg
            )
            era_d = cds_all[cid]
            p_hf = {tgl: v["precip_sum_mm"] for tgl, v in hf_d.items()}
            p_er = {tgl: v["precip_sum_mm"] for tgl, v in era_d.items()}
            for tgl in sorted(hf_d):
                if tgl not in era_d:
                    continue
                for v_key, p_key in (
                    ("precip_sum_mm", "precip_sum_mm"),
                    ("sm_mean_m3m3", "soil_moisture_0_7cm_m3m3"),
                    ("tmax_c", "suhu_maks_c"),
                ):
                    ve = era_d[tgl].get(v_key)
                    vh = hf_d[tgl].get(v_key)
                    if ve is not None and vh is not None:
                        pairs[p_key][0].append(float(ve))
                        pairs[p_key][1].append(float(vh))
                        pairs[p_key][2].append(tgl)
                r14_e, _ = hitung_defisit_dan_cdd(p_er, tgl, cfg)
                r14_h, _ = hitung_defisit_dan_cdd(p_hf, tgl, cfg)
                if r14_e is not None and r14_h is not None:
                    pairs["hujan_14h_mm"][0].append(float(r14_e))
                    pairs["hujan_14h_mm"][1].append(float(r14_h))
                    pairs["hujan_14h_mm"][2].append(tgl)

    krit = cfg["kalibrasi_operasional"]["kriteria_bias_material"]
    diag: Dict[str, Any] = {}
    ada_bias_material = False
    peta_kuantil: Dict[str, Any] = {}
    for var in ("hujan_14h_mm", "soil_moisture_0_7cm_m3m3", "suhu_maks_c", "precip_sum_mm"):
        ea = np.asarray(pairs[var][0], dtype=np.float64)
        ha = np.asarray(pairs[var][1], dtype=np.float64)
        tgls = pairs[var][2]
        if ea.size < 10:
            diag[var] = {"n": int(ea.size), "material": False}
            continue
        bias = float(np.mean(ha - ea))
        std_e = float(np.std(ea))
        std_h = float(np.std(ha))
        bias_per_std = abs(bias) / std_e if std_e > 0 else 0.0
        rasio_std = (std_h / std_e) if std_e > 0 else 1.0
        ks = float(ks_2samp(ea, ha).statistic)
        is_mat = (
            bias_per_std > float(krit["abs_bias_mean_per_std_era5_lebih_dari"])
            or ks > float(krit["ks_stat_lebih_dari"])
            or rasio_std < float(krit["rasio_std_min"])
            or rasio_std > float(krit["rasio_std_maks"])
        )
        diag[var] = {
            "n": int(ea.size),
            "mean_era5": round(float(np.mean(ea)), 5),
            "mean_hf": round(float(np.mean(ha)), 5),
            "std_era5": round(std_e, 5),
            "std_hf": round(std_h, 5),
            "bias_hf_minus_era5": round(bias, 5),
            "abs_bias_per_std_era5": round(bias_per_std, 4),
            "rasio_std": round(rasio_std, 4),
            "ks_stat": round(ks, 4),
            "bias_material": bool(is_mat),
        }
        if var != "precip_sum_mm" and is_mat:
            ada_bias_material = True
            peta_kuantil[var] = pelajari_pemetaan_kuantil(ha, ea, tgls, cfg)

    cfg_upd = dict(cfg)
    kal = dict(cfg_upd["kalibrasi_operasional"])
    if ada_bias_material:
        kal["status"] = "pemetaan_kuantil_2022"
        kal["catatan"] = (
            "Bias material terdeteksi pada tumpang tindih 2022 (ERA5 vs Historical Forecast "
            f"{cfg['api']['model_operasional']}); pemetaan kuantil dipelajari hanya dari 2022."
        )
        kal["pemetaan_kuantil"] = peta_kuantil
    else:
        kal["status"] = "tidak_perlu_bias_kecil"
        kal["catatan"] = (
            "Tidak ada bias material menurut kriteria terkunci pada tumpang tindih 2022 "
            f"(ERA5 vs Historical Forecast {cfg['api']['model_operasional']})."
        )
        kal["pemetaan_kuantil"] = None
    cfg_upd["kalibrasi_operasional"] = kal
    Path(config_path).write_text(json.dumps(cfg_upd, indent=2) + "\n", encoding="utf-8")

    laporan = {
        "periode": f"{start_s}..{end_s}",
        "model_operasional": cfg["api"]["model_operasional"],
        "jumlah_sel_sampel": n_sel_tot,
        "ada_bias_material": ada_bias_material,
        "status_kalibrasi": kal["status"],
        "diagnostik": diag,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "bias_era5_vs_hf_2022.json").write_text(json.dumps(laporan, indent=2), encoding="utf-8")
    print(json.dumps(laporan, indent=2))
    return laporan


def mode_fit_awal(config_path: Path, cfg: Mapping[str, Any], cache_dir: Path) -> Dict[str, Any]:
    """Fitting normalisasi p01-p99, ambang kelas p50/p80 B3, dan klimatologi B2 HANYA dari 2019-2022."""
    awal_mulai = cfg["pembagian_periode"]["awal_mulai"]
    awal_akhir = cfg["pembagian_periode"]["awal_akhir"]
    hp_mulai = cfg["pembagian_periode"]["warmup_mulai"]

    cfg_tanpa_norm = json.loads(json.dumps(cfg))
    cfg_tanpa_norm["normalisasi"]["parameter"] = None

    ds_raw = _rakit_dataset_fitur_vektor(
        wilayah_list=("riau", "kalteng"),
        tgl_terbit_mulai=awal_mulai,
        tgl_terbit_akhir=awal_akhir,
        horizons=(0,),
        cfg=cfg_tanpa_norm,
        cache_dir=cache_dir,
        tahun_cds=list(range(2019, 2023)),
        bulan_2018=[12],
        hp_mulai=hp_mulai,
        hp_akhir=awal_akhir,
    )

    # Validasi seluruh tanggal unik dengan fungsi fitting resmi
    from pipeline.kerawanan import _tolak_tanggal_uji
    tgl_str = ds_raw["tanggal_target_str"]
    _tolak_tanggal_uji(sorted(set(tgl_str.tolist())), cfg, konteks="mode_fit_awal")

    q_low = float(cfg["normalisasi"]["kuantil_bawah"])
    q_high = float(cfg["normalisasi"]["kuantil_atas"])
    # Hanya sel darat (soil_moisture valid >= ambang_sm_air_m3m3) agar 50 sel laut tidak ikut memengaruhi kuantil p01-p99
    mask_darat = np.isfinite(ds_raw["raw"]["soil_moisture_0_7cm_m3m3"])
    norm_params: Dict[str, Dict[str, Any]] = {}
    for _, (km, _) in KOMPONEN_MENTAH_MAP.items():
        arr = ds_raw["raw"][km]
        valid = arr[mask_darat & np.isfinite(arr)]
        norm_params[km] = {
            "p_low": round(float(np.quantile(valid, q_low)), 6),
            "p_high": round(float(np.quantile(valid, q_high)), 6),
            "n_valid": int(valid.size),
        }

    cfg_upd = json.loads(json.dumps(cfg))
    cfg_upd["normalisasi"]["parameter"] = norm_params

    # Hitung B3 periode awal untuk ambang kelas p50/p80
    bobot = cfg_upd["bobot"]
    w_sum = sum(float(bobot[k]) for k in KOMPONEN_URUTAN)
    b3_awal = np.zeros(ds_raw["y"].size, dtype=np.float64)
    valid_all = np.ones(ds_raw["y"].size, dtype=bool)
    for nm in KOMPONEN_URUTAN:
        km, balik = KOMPONEN_MENTAH_MAP[nm]
        pl = float(norm_params[km]["p_low"])
        ph = float(norm_params[km]["p_high"])
        span = ph - pl
        src_v = ds_raw["raw"][km]
        valid_all &= np.isfinite(src_v)
        nv = np.clip(((ph - src_v) / span) if balik else ((src_v - pl) / span), 0.0, 1.0)
        b3_awal += float(bobot[nm]) * np.where(np.isfinite(nv), nv, 0.0)
    b3_valid = b3_awal[valid_all] / w_sum

    qs = float(cfg_upd["kelas"]["kuantil_sedang"])
    qt = float(cfg_upd["kelas"]["kuantil_tinggi"])
    ambang_kelas = {
        "sedang_min": round(float(np.quantile(b3_valid, qs)), 6),
        "tinggi_min": round(float(np.quantile(b3_valid, qt)), 6),
    }
    cfg_upd["kelas"]["ambang"] = ambang_kelas

    # Klimatologi B2: P(y=1 | wilayah, cell_id, bulan) dari periode awal
    b2_pos: Dict[str, int] = {}
    b2_tot: Dict[str, int] = {}
    for w, cid, ds_t, yv in zip(ds_raw["wilayah"], ds_raw["cell_id"], tgl_str, ds_raw["y"]):
        bln = str(ds_t)[5:7]
        k = f"{w}|{cid}|{bln}"
        b2_tot[k] = b2_tot.get(k, 0) + 1
        b2_pos[k] = b2_pos.get(k, 0) + int(yv)
    klim_b2 = {k: round(float(b2_pos[k] / b2_tot[k]), 6) for k in sorted(b2_tot)}

    b2_fp = cache_dir / "klimatologi_b2_2019_2022.json"
    b2_fp.parent.mkdir(parents=True, exist_ok=True)
    b2_fp.write_text(json.dumps(klim_b2), encoding="utf-8")

    Path(config_path).write_text(json.dumps(cfg_upd, indent=2) + "\n", encoding="utf-8")
    ringkasan = {
        "periode_awal": f"{awal_mulai}..{awal_akhir}",
        "n_baris_valid_b3": int(b3_valid.size),
        "n_baris_darat_sm": int(np.sum(mask_darat)),
        "n_baris_total": int(ds_raw["y"].size),
        "base_rate_awal_darat": round(float(np.mean(ds_raw["y"][valid_all])), 6),
        "base_rate_awal_semua_kotak": round(float(np.mean(ds_raw["y"])), 6),
        "normalisasi_parameter": norm_params,
        "ambang_kelas": ambang_kelas,
        "n_sel_bulan_b2": len(klim_b2),
        "config_sha256_baru": hitung_sha256_konfigurasi(config_path),
    }
    print(json.dumps(ringkasan, indent=2))
    return ringkasan


def mode_unduh_uji(config_path: Path, protocol_path: Path, cfg: Mapping[str, Any], cache_dir: Path) -> None:
    from concurrent.futures import ThreadPoolExecutor, as_completed

    sha = verifikasi_kunci_protokol(config_path, protocol_path)
    cds_dir = cache_dir / "cds_era5"
    tugas: List[Tuple[int, List[int]]] = []
    for th in range(2023, 2026):
        tugas.append((th, [1, 2, 3, 4, 5, 6]))
        tugas.append((th, [7, 8, 9, 10, 11, 12]))

    print(f"[unduh-uji] Kunci protokol TERVERIFIKASI (SHA-256={sha[:12]}...). Mengunduh {len(tugas)} paket CDS uji 2023..2025...")
    with ThreadPoolExecutor(max_workers=2) as ex:
        futs = {ex.submit(_unduh_cds_gabung, th, bln, cfg, cds_dir): (th, bln) for th, bln in tugas}
        for fut in as_completed(futs):
            p = fut.result()
            print(f"  OK {p.name} ({p.stat().st_size} B)")

    src = cfg["sensor_firms"]["arsip"]
    for wil in ("riau", "kalteng"):
        hps = unduh_firms_rentang_bercache(
            wil,
            cfg["pembagian_periode"]["uji_mulai"],
            cfg["pembagian_periode"]["uji_akhir"],
            source=src,
            cfg=cfg,
            cache_dir=cache_dir / "firms" / src / wil,
        )
        print(f"  OK FIRMS uji {wil}: {len(hps)} baris mentah")


def _evaluasi_subset(
    mask: np.ndarray,
    ds: Mapping[str, Any],
    b1: np.ndarray,
    b2: np.ndarray,
    b3: np.ndarray,
    cfg: Mapping[str, Any],
    dengan_bootstrap: bool = True,
) -> Dict[str, Any]:
    y = ds["y"][mask]
    tgl = ds["tanggal_target_ord"][mask]
    kls = ds["kelas"][mask]
    s1, s2, s3 = b1[mask], b2[mask], b3[mask]
    valid_b3 = np.isfinite(s3)
    bs = cfg["bootstrap"]
    if dengan_bootstrap:
        cmp_b3_b1 = bootstrap_metrik_berpasangan(
            tgl, y, s3, s1, seed=int(bs["seed"]), n_iter=int(bs["n_iter"]), panjang_blok_hari=int(bs["panjang_blok_hari"])
        )
        cmp_b3_b2 = bootstrap_metrik_berpasangan(
            tgl, y, s3, s2, seed=int(bs["seed"]), n_iter=int(bs["n_iter"]), panjang_blok_hari=int(bs["panjang_blok_hari"])
        )
        freq_kls = hitung_frekuensi_per_kelas_bootstrap(
            tgl[valid_b3], y[valid_b3], kls[valid_b3], seed=int(bs["seed"]), n_iter=int(bs["n_iter"]), panjang_blok_hari=int(bs["panjang_blok_hari"])
        )
    else:
        cmp_b3_b1 = {
            "n": int(np.sum(valid_b3)),
            "n_pos": int(np.sum(y[valid_b3] == 1)),
            "base_rate": round(float(np.mean(y[valid_b3])), 6) if np.any(valid_b3) else None,
            "roc_a": None if hitung_roc_auc(y, s3) is None else round(hitung_roc_auc(y, s3), 6),
            "roc_b": None if hitung_roc_auc(y, s1) is None else round(hitung_roc_auc(y, s1), 6),
            "pr_a": None if hitung_pr_auc(y, s3) is None else round(hitung_pr_auc(y, s3), 6),
            "pr_b": None if hitung_pr_auc(y, s1) is None else round(hitung_pr_auc(y, s1), 6),
        }
        cmp_b3_b2 = {
            "roc_b": None if hitung_roc_auc(y, s2) is None else round(hitung_roc_auc(y, s2), 6),
            "pr_b": None if hitung_pr_auc(y, s2) is None else round(hitung_pr_auc(y, s2), 6),
        }
        freq_kls = {}
    pr_kls = hitung_precision_recall_kelas(y[valid_b3], kls[valid_b3])
    return {
        "n_total": int(y.size),
        "n_valid_b3": int(np.sum(valid_b3)),
        "n_tidak_ada_data": int(np.sum(~valid_b3)),
        "b3_vs_b1": cmp_b3_b1,
        "b3_vs_b2": cmp_b3_b2,
        "precision_recall_kelas": pr_kls,
        "frekuensi_per_kelas": freq_kls,
    }


def mode_uji(
    config_path: Path,
    protocol_path: Path,
    cfg: Mapping[str, Any],
    cache_dir: Path,
    out_dir: Path,
) -> Dict[str, Any]:
    sha = verifikasi_kunci_protokol(config_path, protocol_path)
    b2_fp = cache_dir / "klimatologi_b2_2019_2022.json"
    if not b2_fp.exists():
        raise FileNotFoundError(f"Klimatologi B2 periode awal belum ada: {b2_fp}")
    klim_b2 = json.loads(b2_fp.read_text(encoding="utf-8"))

    uji_mulai = cfg["pembagian_periode"]["uji_mulai"]
    uji_akhir = cfg["pembagian_periode"]["uji_akhir"]
    # Perlu buffer 30 hari dari 2022-12 untuk fitur hotspot & 14 hari hujan di awal 2023
    hp_mulai = (_parse_date(uji_mulai) - timedelta(days=int(cfg["jendela"]["hotspot_riwayat_hari"]))).isoformat()
    hp_akhir = (_parse_date(uji_akhir) + timedelta(days=max(cfg["jendela"]["horizon_hari"]))).isoformat()
    # Pastikan CDS 2022 + 2023..2025 tersedia (bila uji_akhir + 3 masuk 2026, potong target ke <= uji_akhir)
    ds = _rakit_dataset_fitur_vektor(
        wilayah_list=("riau", "kalteng"),
        tgl_terbit_mulai=uji_mulai,
        tgl_terbit_akhir=uji_akhir,
        horizons=cfg["jendela"]["horizon_hari"],
        cfg=cfg,
        cache_dir=cache_dir,
        tahun_cds=[2022, 2023, 2024, 2025],
        bulan_2018=[],
        hp_mulai=hp_mulai,
        hp_akhir=uji_akhir,
        klimatologi_b2=klim_b2,
    )

    norm_np = ds["norm"]
    b1 = norm_np["riwayat_hotspot"]
    b2 = ds["b2"]
    b3 = ds["b3"]
    w_arr = ds["wilayah"]
    h_arr = ds["horizon"]
    tgl_str = ds["tanggal_target_str"]
    tahun_arr = np.asarray([s[:4] for s in tgl_str], dtype=object)
    bulan_arr = np.asarray([int(s[5:7]) for s in tgl_str], dtype=np.int8)
    bulan_kering = set(int(m) for m in cfg["pembagian_periode"]["bulan_musim_kering"])
    is_kering = np.isin(bulan_arr, list(bulan_kering))

    # Episode independen per kotak wilayah (2023-01-01..2025-12-31, hanya sel darat yang dievaluasi)
    ep_cfg = cfg["episode"]
    episode_wil: Dict[str, Any] = {}
    for wil in ("riau", "kalteng"):
        mw = (h_arr == 0) & (w_arr == wil) & np.isfinite(b3)
        aktif_uji: Dict[str, int] = {}
        for ts_d, yv in zip(tgl_str[mw], ds["y"][mw]):
            aktif_uji[ts_d] = aktif_uji.get(ts_d, 0) + int(yv)
        episode_wil[wil] = hitung_episode_independen(
            aktif_uji,
            min_sel_aktif_harian=int(ep_cfg["min_sel_aktif_harian"]),
            jeda_hari_pisah=int(ep_cfg["jeda_hari_pisah"]),
        )

    # Hasil gabungan per horizon (kunci evaluasi kriteria sukses!)
    per_horizon: Dict[str, Any] = {}
    per_wilayah_horizon: Dict[str, Dict[str, Any]] = {}
    per_tahun: Dict[str, Any] = {}
    per_musim: Dict[str, Any] = {}

    for h in cfg["jendela"]["horizon_hari"]:
        mh = h_arr == int(h)
        per_horizon[f"h{h}"] = _evaluasi_subset(mh, ds, b1, b2, b3, cfg, dengan_bootstrap=True)
        for wil in ("riau", "kalteng"):
            per_wilayah_horizon.setdefault(wil, {})[f"h{h}"] = _evaluasi_subset(
                mh & (w_arr == wil), ds, b1, b2, b3, cfg, dengan_bootstrap=True
            )

    for th in ("2023", "2024", "2025"):
        per_tahun[th] = _evaluasi_subset((h_arr == 0) & (tahun_arr == th), ds, b1, b2, b3, cfg, dengan_bootstrap=True)

    per_musim["kering_jun_okt_h0"] = _evaluasi_subset((h_arr == 0) & is_kering, ds, b1, b2, b3, cfg, dengan_bootstrap=True)
    per_musim["basah_nov_mei_h0"] = _evaluasi_subset((h_arr == 0) & (~is_kering), ds, b1, b2, b3, cfg, dengan_bootstrap=True)

    # Ablasi diagnostik pada h=0 (gabungan, tepat pada baris valid B3)
    ablasi: Dict[str, Any] = {}
    m0 = (h_arr == 0) & np.isfinite(b3)
    y0 = ds["y"][m0]
    bobot = cfg["bobot"]
    for komp in KOMPONEN_URUTAN:
        sc_single = norm_np[komp][m0]
        ablasi[f"tunggal_{komp}"] = {
            "roc_auc": None if hitung_roc_auc(y0, sc_single) is None else round(hitung_roc_auc(y0, sc_single), 6),
            "pr_auc": None if hitung_pr_auc(y0, sc_single) is None else round(hitung_pr_auc(y0, sc_single), 6),
        }
        sisa = [k for k in KOMPONEN_URUTAN if k != komp]
        ws = sum(float(bobot[k]) for k in sisa)
        sc_loo = np.zeros(y0.size, dtype=np.float64)
        ok_loo = np.ones(y0.size, dtype=bool)
        for k in sisa:
            vk = norm_np[k][m0]
            ok_loo &= np.isfinite(vk)
            sc_loo += float(bobot[k]) * np.where(np.isfinite(vk), vk, 0.0)
        sc_loo = np.where(ok_loo, sc_loo / ws, np.nan)
        ablasi[f"tanpa_{komp}"] = {
            "roc_auc": None if hitung_roc_auc(y0, sc_loo) is None else round(hitung_roc_auc(y0, sc_loo), 6),
            "pr_auc": None if hitung_pr_auc(y0, sc_loo) is None else round(hitung_pr_auc(y0, sc_loo), 6),
        }

    # Evaluasi kriteria sukses terkunci (f)
    krit = cfg["kriteria_sukses"]
    roc_ok_semua_h = True
    pr_ok_semua_h = True
    rincian_kriteria: Dict[str, Any] = {}
    for h in cfg["jendela"]["horizon_hari"]:
        c = per_horizon[f"h{h}"]["b3_vs_b1"]
        r_lo = c["roc_diff_ci95"][0] if c.get("roc_diff_ci95") else None
        p_pt = c.get("pr_diff")
        p_lo = c["pr_diff_ci95"][0] if c.get("pr_diff_ci95") else None
        r_pass = r_lo is not None and r_lo > float(krit["roc_auc_b3_minus_b1_ci95_bawah_lebih_dari"])
        p_pass = (
            p_pt is not None
            and p_pt >= float(krit["pr_auc_b3_minus_b1_titik_minimal"])
            and p_lo is not None
            and p_lo >= float(krit["pr_auc_b3_minus_b1_ci95_bawah_minimal"])
        )
        roc_ok_semua_h = roc_ok_semua_h and r_pass
        pr_ok_semua_h = pr_ok_semua_h and p_pass
        rincian_kriteria[f"h{h}"] = {
            "roc_diff": c.get("roc_diff"),
            "roc_diff_ci95": c.get("roc_diff_ci95"),
            "roc_lulus": r_pass,
            "pr_diff": p_pt,
            "pr_diff_ci95": c.get("pr_diff_ci95"),
            "pr_lulus": p_pass,
        }

    b3_menang_b2_roc_semua_h = all(
        (per_horizon[f"h{h}"]["b3_vs_b2"].get("roc_diff_ci95") or [-1])[0] > 0
        for h in cfg["jendela"]["horizon_hari"]
    )

    hasil = {
        "schema_version": cfg["schema_version"],
        "config_version": cfg["config_version"],
        "config_sha256": sha,
        "periode_awal": f"{cfg['pembagian_periode']['awal_mulai']}..{cfg['pembagian_periode']['awal_akhir']}",
        "periode_uji": f"{uji_mulai}..{uji_akhir}",
        "sumber_cuaca_backtest": "Copernicus CDS ERA5 single-levels (reanalisis 0,25 deg)",
        "sumber_hotspot_label_dan_riwayat": f"NASA FIRMS {cfg['sensor_firms']['arsip']} (confidence: {cfg['sensor_firms']['confidence_lolos']})",
        "peringatan_wajib": [
            "Backtest memakai reanalisis ERA5 sehingga hasil cenderung optimistis untuk prakiraan operasional.",
            "Dimensi horizon h=0..3 pada backtest hanya mengukur kebasian riwayat hotspot (< t), bukan galat prakiraan cuaca.",
            "Label hotspot terbatas pada lintasan satelit polar dan dapat terhalang awan/asap tebal.",
            "Kelas rendah/sedang/tinggi relatif terhadap periode awal 2019-2022, bukan risiko absolut atau probabilitas.",
            "Evaluasi dilakukan per kotak wilayah (BBOX_AREAS), bukan batas administrasi provinsi.",
        ],
        "episode_independen": episode_wil,
        "per_horizon_gabungan": per_horizon,
        "per_wilayah_horizon": per_wilayah_horizon,
        "per_tahun_h0": per_tahun,
        "per_musim_h0": per_musim,
        "ablasi_diagnostik_h0": ablasi,
        "kriteria_sukses_terkunci": {
            "lulus_keseluruhan": bool(roc_ok_semua_h and pr_ok_semua_h),
            "roc_lulus_semua_horizon": bool(roc_ok_semua_h),
            "pr_lulus_semua_horizon": bool(pr_ok_semua_h),
            "b3_unggul_b2_roc_ci95_semua_horizon": bool(b3_menang_b2_roc_semua_h),
            "rincian": rincian_kriteria,
        },
        "waktu_eksekusi_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }

    out_dir.mkdir(parents=True, exist_ok=True)
    out_json = out_dir / "hasil_backtest_kerawanan.json"
    out_json.write_text(json.dumps(hasil, indent=2), encoding="utf-8")
    print(f"[uji] Selesai. Laporan JSON lengkap: {out_json}")
    print(json.dumps(hasil["kriteria_sukses_terkunci"], indent=2))
    return hasil


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Backtest & kalibrasi awal Indeks Kerawanan Api.")
    parser.add_argument(
        "--mode",
        required=True,
        choices=["unduh-awal", "cek-cds-vs-om", "cek-bias-2022", "fit-awal", "unduh-uji", "uji"],
    )
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG_PATH)
    parser.add_argument("--protocol", type=Path, default=DEFAULT_PROTOCOL_PATH)
    parser.add_argument("--cache-dir", type=Path, default=None)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_LAPORAN_LOKAL_DIR)
    args = parser.parse_args(argv)

    cfg = muat_konfigurasi_kerawanan(args.config)
    cache_dir = args.cache_dir or (Path(DATA_ROOT) / cfg["cache_subdir"])

    if args.mode == "unduh-awal":
        mode_unduh_awal(cfg, cache_dir)
    elif args.mode == "cek-cds-vs-om":
        mode_cek_cds_vs_om(cfg, cache_dir, args.out_dir)
    elif args.mode == "cek-bias-2022":
        mode_cek_bias_2022(args.config, cfg, cache_dir, args.out_dir)
    elif args.mode == "fit-awal":
        mode_fit_awal(args.config, cfg, cache_dir)
    elif args.mode == "unduh-uji":
        mode_unduh_uji(args.config, args.protocol, cfg, cache_dir)
    elif args.mode == "uji":
        mode_uji(args.config, args.protocol, cfg, cache_dir, args.out_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
