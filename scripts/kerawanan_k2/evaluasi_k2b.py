# -*- coding: utf-8 -*-
"""
Evaluasi pengembangan tahap K2b (validasi rolling-origin 2023-2025, diagnostik sekunder
2019-2021->2022 & LOYO 7-lipatan, bootstrap blok spasial-mingguan n=2.000 seed=42,
pemilihan 1 varian per pulau sesuai PRIMER v2.0.0 TERKUNCI, serta diagnostik deskriptif
tmax > 40 C, 179 sel tidak_ada_data, dan sub-wilayah Riau/Kalteng).

KETAT:
- HANYA periode pengembangan 2018-12-01..2025-12-31 (menolak keras >= 2026-01-01).
- IZINKAN_EVAL_UJI_SATU_KALI tetap False; TIDAK menyentuh PRIMER atau data 2026.
- Keluaran CSV/JSON penuh & manifes SHA-256 disimpan di luar git (`UPWIND_DATA_DIR`).
"""

from __future__ import annotations

import argparse
import csv
import gc
import json
import math
import sys
import time
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from eval.backtest_kerawanan import hitung_pr_auc, hitung_roc_auc
from pipeline.config import get_data_dir
from pipeline.kerawanan import muat_konfigurasi_kerawanan
from scripts.kerawanan_k2.fitur_dan_varian_k2b import (
    BASELINE_URUTAN,
    HORIZON_URUTAN,
    KOMPONEN_URUTAN_V2,
    L2_LAMBDA_SIMPLEX_DEFAULT,
    VARIAN_URUTAN,
    bangun_fitur_mentah_k2b,
    latih_semua_model_satu_lipatan,
    skor_semua_model_untuk_pulau_horizon,
)
from scripts.kerawanan_k2.grid_darat_v2 import PULAU_URUTAN
from scripts.kerawanan_k2.pengaman_k2a import (
    TANGGAL_MAKS_PENGEMBANGAN,
    hitung_sha256_berkas,
    tulis_json_atomik,
    validasi_tanggal_pengembangan,
    verifikasi_primer_terkunci,
)

SEMUA_MODEL_URUTAN: Tuple[str, ...] = VARIAN_URUTAN + BASELINE_URUTAN + ("B1_raw",)
MIN_POS_BULAN = 10
MIN_NEG_BULAN = 10
BOOTSTRAP_N_ITER = 2000
BOOTSTRAP_SEED = 42
BOOTSTRAP_N_BINS = 1000

LIPATAN_ROLLING_ORIGIN_UTAMA: Tuple[Tuple[str, int, int, int], ...] = (
    ("2019-2022->2023", 2019, 2022, 2023),
    ("2019-2023->2024", 2019, 2023, 2024),
    ("2019-2024->2025", 2019, 2024, 2025),
)


def _roc_pr_batch_dari_histogram(
    pos_h: np.ndarray,
    neg_h: np.ndarray,
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Menghitung ROC-AUC dan PR-AUC (AP) secara vektor untuk batch histogram `(B, K)`
    (bin terurut naik 0..K-1). Baris dengan n_pos < 10 atau n_neg < 10 -> NaN.
    """
    n_pos = np.sum(pos_h, axis=1)
    n_neg = np.sum(neg_h, axis=1)
    ok = (n_pos >= MIN_POS_BULAN) & (n_neg >= MIN_NEG_BULAN)

    roc = np.full(pos_h.shape[0], np.nan, dtype=np.float64)
    pr = np.full(pos_h.shape[0], np.nan, dtype=np.float64)
    if not np.any(ok):
        return roc, pr

    p_ok = pos_h[ok]
    n_ok = neg_h[ok]
    np_ok = n_pos[ok]
    nn_ok = n_neg[ok]

    # ROC-AUC Mann-Whitney
    cum_neg_below = np.cumsum(n_ok, axis=1) - n_ok
    roc[ok] = np.sum(p_ok * (cum_neg_below + 0.5 * n_ok), axis=1) / (np_ok * nn_ok)

    # PR-AUC / AP dari bin tertinggi ke terendah
    p_rev = p_ok[:, ::-1]
    n_rev = n_ok[:, ::-1]
    tp_cum = np.cumsum(p_rev, axis=1)
    tot_cum = tp_cum + np.cumsum(n_rev, axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        prec = np.where(tot_cum > 0.0, tp_cum / tot_cum, 0.0)
    pr[ok] = np.sum((p_rev / np_ok[:, None]) * prec, axis=1)
    return roc, pr


def hitung_agregat_wilayah_bulan_eksak(
    y: np.ndarray,
    skor: np.ndarray,
    ym_code: np.ndarray,
    min_pos: int = MIN_POS_BULAN,
    min_neg: int = MIN_NEG_BULAN,
) -> Dict[str, Any]:
    """
    Menghitung ROC-AUC & PR-AUC eksak per pasangan `(pulau, YYYY-MM)` dengan >= 10 pos
    dan >= 10 neg, lalu merata-ratakan berbobot-positif (utama) dan tak-berbobot (sekunder),
    serta nilai pooled.
    """
    unique_ym = np.unique(ym_code)
    pr_list: List[float] = []
    roc_list: List[float] = []
    pos_list: List[int] = []
    n_bln_total = int(unique_ym.size)

    for ym in unique_ym:
        m = ym_code == ym
        ym_y = y[m]
        n_pos = int(np.sum(ym_y == 1))
        n_neg = int(ym_y.size - n_pos)
        if n_pos < min_pos or n_neg < min_neg:
            continue
        ym_s = skor[m]
        p_val = hitung_pr_auc(ym_y, ym_s)
        r_val = hitung_roc_auc(ym_y, ym_s)
        if p_val is not None and r_val is not None:
            pr_list.append(p_val)
            roc_list.append(r_val)
            pos_list.append(n_pos)

    tot_pos = int(sum(pos_list))
    if tot_pos > 0:
        w = np.asarray(pos_list, dtype=np.float64)
        pr_w = float(np.sum(w * np.asarray(pr_list)) / float(tot_pos))
        roc_w = float(np.sum(w * np.asarray(roc_list)) / float(tot_pos))
        pr_u = float(np.mean(pr_list))
        roc_u = float(np.mean(roc_list))
    else:
        pr_w = roc_w = pr_u = roc_u = float("nan")

    pr_pool = hitung_pr_auc(y, skor)
    roc_pool = hitung_roc_auc(y, skor)
    return {
        "n_sel_hari": int(y.size),
        "n_positif_total": int(np.sum(y == 1)),
        "n_bulan_total": n_bln_total,
        "n_bulan_valid": len(pr_list),
        "pr_auc_berbobot": round(pr_w, 6) if math.isfinite(pr_w) else None,
        "roc_auc_berbobot": round(roc_w, 6) if math.isfinite(roc_w) else None,
        "pr_auc_tak_berbobot": round(pr_u, 6) if math.isfinite(pr_u) else None,
        "roc_auc_tak_berbobot": round(roc_u, 6) if math.isfinite(roc_u) else None,
        "pr_auc_pooled": round(pr_pool, 6) if pr_pool is not None else None,
        "roc_auc_pooled": round(roc_pool, 6) if roc_pool is not None else None,
    }


def hitung_metrik_kelas_varian(
    y: np.ndarray,
    skor: np.ndarray,
    sedang_min: float,
    tinggi_min: float,
) -> Dict[str, Any]:
    """Menghitung frekuensi kelas rendah/sedang/tinggi, monotonisitas, rasio, precision/recall/lift tinggi."""
    n = int(y.size)
    n_pos = int(np.sum(y == 1))
    base_rate = (n_pos / n) if n > 0 else 0.0

    m_tinggi = skor >= float(tinggi_min)
    m_sedang = (skor >= float(sedang_min)) & (~m_tinggi)
    m_rendah = ~m_tinggi & ~m_sedang

    def _freq(mask: np.ndarray) -> Tuple[int, int, Optional[float]]:
        cnt = int(np.sum(mask))
        pos = int(np.sum(y[mask] == 1))
        return cnt, pos, (pos / cnt) if cnt > 0 else None

    n_r, p_r, f_r = _freq(m_rendah)
    n_s, p_s, f_s = _freq(m_sedang)
    n_t, p_t, f_t = _freq(m_tinggi)

    monoton = bool(f_r is not None and f_s is not None and f_t is not None and (f_t > f_s > f_r))
    rasio_tr = (f_t / f_r) if (f_t is not None and f_r is not None and f_r > 0.0) else None
    recall_t = (p_t / n_pos) if n_pos > 0 else None
    lift_t = (f_t / base_rate) if (f_t is not None and base_rate > 0.0) else None
    return {
        "n_rendah": n_r,
        "n_sedang": n_s,
        "n_tinggi": n_t,
        "freq_rendah": round(f_r, 6) if f_r is not None else None,
        "freq_sedang": round(f_s, 6) if f_s is not None else None,
        "freq_tinggi": round(f_t, 6) if f_t is not None else None,
        "monoton_ketat": monoton,
        "rasio_tinggi_per_rendah": round(rasio_tr, 4) if rasio_tr is not None else None,
        "precision_tinggi": round(f_t, 6) if f_t is not None else None,
        "recall_tinggi": round(recall_t, 6) if recall_t is not None else None,
        "lift_tinggi": round(lift_t, 4) if lift_t is not None else None,
    }


def bootstrap_agregat_wilayah_bulan(
    y: np.ndarray,
    skor_map: Mapping[str, np.ndarray],
    ym_code: np.ndarray,
    week_id: np.ndarray,
    week_weights: np.ndarray,
    n_bins: int = BOOTSTRAP_N_BINS,
) -> Dict[str, Dict[str, np.ndarray]]:
    """
    Menghitung distribusi bootstrap `(n_iter,)` untuk PR-AUC & ROC-AUC agregat wilayah-bulan
    berbobot-positif secara serentak & berpasangan pada bobot minggu `week_weights (n_iter, n_weeks)`.
    """
    n_iter, n_weeks = week_weights.shape
    unique_ym = np.unique(ym_code)
    n_ym = int(unique_ym.size)

    # Peta (ym, week) aktif agar komputasi sangat ringkas
    ym_to_weeks: List[Tuple[int, np.ndarray, List[np.ndarray]]] = []
    for ym_i, ym_val in enumerate(unique_ym):
        m_ym = ym_code == ym_val
        w_in_m = np.unique(week_id[m_ym])
        idx_per_w = [np.nonzero(m_ym & (week_id == w))[0] for w in w_in_m]
        ym_to_weeks.append((ym_i, w_in_m, idx_per_w))

    out: Dict[str, Dict[str, np.ndarray]] = {}
    for m_name, skor in skor_map.items():
        s64 = np.asarray(skor, dtype=np.float64)
        # Binning berbasis kuantil agar distribusi miring (B2, B3_pers7) tetap beresolusi penuh
        # dan peringkat tie terjaga (galat histogram < 5e-4).
        uniq_probe = np.unique(s64) if s64.size <= 50000 else None
        if uniq_probe is not None and uniq_probe.size <= n_bins:
            edges = uniq_probe
            b_idx_all = np.searchsorted(edges, s64, side="left").astype(np.int32)
            k_bins = int(edges.size)
        else:
            edges = np.unique(np.quantile(s64, np.linspace(0.0, 1.0, n_bins)))
            if edges.size <= 1:
                b_idx_all = np.zeros(s64.size, dtype=np.int32)
                k_bins = 1
            else:
                b_idx_all = np.clip(
                    np.searchsorted(edges, s64, side="right") - 1,
                    0,
                    int(edges.size) - 1,
                ).astype(np.int32)
                k_bins = int(edges.size)

        pr_num = np.zeros(n_iter, dtype=np.float64)
        roc_num = np.zeros(n_iter, dtype=np.float64)
        w_den = np.zeros(n_iter, dtype=np.float64)

        for _ym_i, w_in_m, idx_per_w in ym_to_weeks:
            k_w = int(w_in_m.size)
            pos_pw = np.zeros((k_w, k_bins), dtype=np.float32)
            neg_pw = np.zeros((k_w, k_bins), dtype=np.float32)
            for wi, ridx in enumerate(idx_per_w):
                yr = y[ridx]
                br = b_idx_all[ridx]
                pm = yr == 1
                nm = ~pm
                if np.any(pm):
                    np.add.at(pos_pw[wi], br[pm], 1.0)
                if np.any(nm):
                    np.add.at(neg_pw[wi], br[nm], 1.0)

            # Matmul (n_iter, k_w) @ (k_w, n_bins) -> (n_iter, n_bins)
            mw = week_weights[:, w_in_m].astype(np.float32)
            pos_boot = mw @ pos_pw
            neg_boot = mw @ neg_pw
            roc_m, pr_m = _roc_pr_batch_dari_histogram(pos_boot, neg_boot)
            n_pos_m = np.sum(pos_boot, axis=1).astype(np.float64)
            ok = np.isfinite(pr_m) & np.isfinite(roc_m) & (n_pos_m > 0.0)
            pr_num[ok] += n_pos_m[ok] * pr_m[ok]
            roc_num[ok] += n_pos_m[ok] * roc_m[ok]
            w_den[ok] += n_pos_m[ok]

        with np.errstate(divide="ignore", invalid="ignore"):
            pr_boot = np.where(w_den > 0.0, pr_num / w_den, np.nan)
            roc_boot = np.where(w_den > 0.0, roc_num / w_den, np.nan)
        out[m_name] = {"pr_auc": pr_boot, "roc_auc": roc_boot}
    return out


def ringkas_ci95_selisih(
    titik_a: Optional[float],
    titik_b: Optional[float],
    boot_a: np.ndarray,
    boot_b: np.ndarray,
) -> Dict[str, Optional[float]]:
    diff_boot = boot_a - boot_b
    valid = diff_boot[np.isfinite(diff_boot)]
    titik = (float(titik_a) - float(titik_b)) if (titik_a is not None and titik_b is not None) else None
    if valid.size < 10:
        return {"delta_titik": round(titik, 6) if titik is not None else None, "ci95_bawah": None, "ci95_atas": None}
    q = np.quantile(valid, [0.025, 0.975])
    return {
        "delta_titik": round(titik, 6) if titik is not None else None,
        "ci95_bawah": round(float(q[0]), 6),
        "ci95_atas": round(float(q[1]), 6),
    }


def pilih_varian_per_pulau_sesuai_primer(
    mean_pr_per_varian: Mapping[str, Optional[float]],
    boot_mean_pr_per_varian: Mapping[str, np.ndarray],
    monoton_semua_h_per_varian: Mapping[str, bool],
    margin_seri: float = 0.002,
) -> Dict[str, Any]:
    """
    Memilih 1 varian dari V0..V4 sesuai aturan PRIMER v2.0.0 TERKUNCI:
    1. Syarat kelayakan awal: monotonisitas frekuensi (tinggi > sedang > rendah) pada validasi rolling-origin.
    2. Metrik seleksi tunggal: rata-rata h=0..3 PR-AUC agregat wilayah-bulan berbobot-positif.
    3. Aturan seri (parsimoni V0 < V1 < V2 < V3 < V4):
       varian lebih kompleks V_cand menggantikan incumbent V_best HANYA JIKA:
         delta_titik > margin_seri (0,002) DAN ci95_bawah(V_cand - V_best) > 0,0.
    """
    layak = [v for v in VARIAN_URUTAN if monoton_semua_h_per_varian.get(v, False) and mean_pr_per_varian.get(v) is not None]
    jejak: List[Dict[str, Any]] = []
    if not layak:
        return {
            "varian_terpilih": None,
            "alasan": "Tidak ada varian yang memenuhi syarat kelayakan monotonisitas ketat.",
            "varian_layak": [],
            "jejak_perbandingan": [],
        }

    terpilih = layak[0]
    for cand in layak[1:]:
        ci = ringkas_ci95_selisih(
            mean_pr_per_varian[cand],
            mean_pr_per_varian[terpilih],
            boot_mean_pr_per_varian[cand],
            boot_mean_pr_per_varian[terpilih],
        )
        lolos_margin = bool(ci["delta_titik"] is not None and ci["delta_titik"] > float(margin_seri))
        lolos_ci = bool(ci["ci95_bawah"] is not None and ci["ci95_bawah"] > 0.0)
        menggantikan = bool(lolos_margin and lolos_ci)
        jejak.append(
            {
                "kandidat": cand,
                "pembanding_incumbent": terpilih,
                "pr_kandidat": round(float(mean_pr_per_varian[cand]), 6),
                "pr_incumbent": round(float(mean_pr_per_varian[terpilih]), 6),
                "delta_titik": ci["delta_titik"],
                "ci95_bawah": ci["ci95_bawah"],
                "ci95_atas": ci["ci95_atas"],
                "lolos_margin_0_002": lolos_margin,
                "lolos_ci95_lebih_dari_0": lolos_ci,
                "keputusan": f"PILIH_{cand}" if menggantikan else f"SERI_PERTAHANKAN_{terpilih}",
            }
        )
        if menggantikan:
            terpilih = cand

    return {
        "varian_terpilih": terpilih,
        "varian_layak": layak,
        "varian_gagal_monotonisitas": [v for v in VARIAN_URUTAN if v not in layak],
        "pr_auc_mean_h0_h3_terpilih": round(float(mean_pr_per_varian[terpilih]), 6),
        "jejak_perbandingan": jejak,
    }


# ---------------------------------------------------------------------------
# Diagnostik Deskriptif K2b Butir 4 (TIDAK mengubah PRIMER)
# ---------------------------------------------------------------------------

def jalankan_diagnostik_4a_tmax_di_atas_40c(
    matriks: Mapping[str, Any],
    cek_jam_open_meteo: bool = True,
) -> Dict[str, Any]:
    """
    Diagnostik 4a: sebaran 250 sel-hari tmax_c > 40 C menurut tanggal, sel, dan jam UTC
    (sampel jam per-jam puncak dari Open-Meteo Archive models=era5_land untuk melihat apakah
    berasal dari 1 jam/hari/sel tertentu, tetap ketat <= 2025-12-31).
    """
    tgl = [str(x) for x in matriks["tanggal"].tolist()]
    pid = matriks["pulau_id"]
    lat = matriks["lat"]
    lon = matriks["lon"]
    tmax = matriks["tmax_c"]
    sm = matriks["sm_mean_m3m3"]
    hujan = matriks["hujan_mm"]

    di, ci = np.nonzero(tmax > 40.0)
    n_tot = int(di.size)
    if n_tot == 0:
        return {"jumlah_sel_hari": 0}

    u_cells, cnt_cells = np.unique(ci, return_counts=True)
    u_dates, cnt_dates = np.unique(di, return_counts=True)
    per_tahun: Dict[str, int] = {}
    per_bulan: Dict[str, int] = {}
    per_pulau: Dict[str, int] = {p: 0 for p in PULAU_URUTAN}
    for i, j in zip(di.tolist(), ci.tolist()):
        t_str = tgl[i]
        per_tahun[t_str[:4]] = per_tahun.get(t_str[:4], 0) + 1
        per_bulan[t_str[5:7]] = per_bulan.get(t_str[5:7], 0) + 1
        per_pulau[PULAU_URUTAN[int(pid[j])]] += 1

    top_cell_ord = np.argsort(cnt_cells)[::-1]
    top_sel = [
        {
            "pulau": PULAU_URUTAN[int(pid[int(u_cells[k])])],
            "lat": float(lat[int(u_cells[k])]),
            "lon": float(lon[int(u_cells[k])]),
            "jumlah_kejadian": int(cnt_cells[k]),
            "tmax_maks_c": round(float(np.nanmax(tmax[:, int(u_cells[k])])), 2),
        }
        for k in top_cell_ord[:10]
    ]

    top_date_ord = np.argsort(cnt_dates)[::-1]
    top_tgl = [{"tanggal": tgl[int(u_dates[k])], "jumlah_sel": int(cnt_dates[k])} for k in top_date_ord[:10]]

    # Sampel 15 kejadian tertinggi untuk cek jam UTC via Open-Meteo Archive era5_land
    ord_val = np.argsort(tmax[di, ci])[::-1]
    top_kejadian: List[Dict[str, Any]] = []
    jam_dist: Dict[str, int] = {}
    om_error: Optional[str] = None
    for rank_i in range(min(15, n_tot)):
        k = int(ord_val[rank_i])
        i, j = int(di[k]), int(ci[k])
        t_str = tgl[i]
        validasi_tanggal_pengembangan(t_str, konteks="diagnostik_4a_tmax")
        item: Dict[str, Any] = {
            "tanggal": t_str,
            "pulau": PULAU_URUTAN[int(pid[j])],
            "lat": float(lat[j]),
            "lon": float(lon[j]),
            "tmax_cds_c": round(float(tmax[i, j]), 2),
            "sm_m3m3": round(float(sm[i, j]), 4) if np.isfinite(sm[i, j]) else None,
            "hujan_mm": round(float(hujan[i, j]), 2) if np.isfinite(hujan[i, j]) else None,
        }
        if cek_jam_open_meteo and rank_i < 15:
            try:
                time.sleep(0.15)
                url = (
                    f"https://archive-api.open-meteo.com/v1/archive?latitude={lat[j]:.2f}&longitude={lon[j]:.2f}"
                    f"&start_date={t_str}&end_date={t_str}&hourly=temperature_2m&models=era5_land&timezone=UTC"
                )
                req = urllib.request.Request(url, headers={"User-Agent": "Upwind-K2b-Diag/1.0"})
                with urllib.request.urlopen(req, timeout=30) as resp:
                    pay = json.loads(resp.read().decode("utf-8"))
                hr = pay.get("hourly") or {}
                ts_l = hr.get("time") or []
                tv_l = hr.get("temperature_2m") or []
                valid_pairs = [(ts_l[idx], float(v)) for idx, v in enumerate(tv_l) if v is not None]
                if valid_pairs:
                    best_ts, best_v = max(valid_pairs, key=lambda x: x[1])
                    med_v = float(np.median([x[1] for x in valid_pairs]))
                    n_gt40_hr = sum(1 for _, v in valid_pairs if v > 40.0)
                    hh = best_ts[11:16] + "Z"
                    jam_dist[hh] = jam_dist.get(hh, 0) + 1
                    item["open_meteo_era5_land_max_c"] = round(best_v, 2)
                    item["jam_puncak_utc"] = hh
                    item["median_24j_c"] = round(med_v, 2)
                    item["jumlah_jam_di_atas_40c"] = n_gt40_hr
            except Exception as exc:
                om_error = str(exc)
        top_kejadian.append(item)

    return {
        "jumlah_sel_hari_tmax_gt_40c": n_tot,
        "fraksi_dari_valid": round(n_tot / float(np.sum(np.isfinite(tmax))), 8),
        "jumlah_sel_unik": int(u_cells.size),
        "jumlah_sel_berulang_lebih_dari_1x": int(np.sum(cnt_cells > 1)),
        "maks_kejadian_per_sel": int(np.max(cnt_cells)),
        "jumlah_tanggal_unik": int(u_dates.size),
        "maks_sel_per_tanggal": int(np.max(cnt_dates)),
        "per_pulau": per_pulau,
        "per_tahun": dict(sorted(per_tahun.items())),
        "per_bulan": dict(sorted(per_bulan.items())),
        "top_10_sel": top_sel,
        "top_10_tanggal": top_tgl,
        "distribusi_jam_puncak_utc_top15": dict(sorted(jam_dist.items())),
        "top_15_kejadian": top_kejadian,
        "catatan_open_meteo_error": om_error,
    }


def jalankan_diagnostik_4b_api_di_179_sel_nan(matriks: Mapping[str, Any]) -> Dict[str, Any]:
    """Diagnostik 4b: jumlah dan fraksi deteksi api VIIRS pada 179 sel tidak_ada_data per pulau-tahun."""
    tgl = [str(x) for x in matriks["tanggal"].tolist()]
    years = np.array([int(t[:4]) for t in tgl], dtype=np.int32)
    pid = matriks["pulau_id"]
    sm = matriks["sm_mean_m3m3"]
    tmax = matriks["tmax_c"]
    hp = matriks["hotspot_count"]

    sel_nan = (~np.any(np.isfinite(sm), axis=0)) | (~np.any(np.isfinite(tmax), axis=0))
    hasil: Dict[str, Any] = {"total_sel_tidak_ada_data": int(np.sum(sel_nan)), "per_pulau": {}}

    tot_api_all = 0
    tot_api_nan = 0
    for p_idx, p_name in enumerate(PULAU_URUTAN):
        pm = pid == p_idx
        pm_nan = pm & sel_nan
        per_th: Dict[str, Any] = {}
        p_all = 0
        p_nan = 0
        for lbl_y, ym in [("2018_12", years == 2018)] + [(str(y), years == y) for y in range(2019, 2026)]:
            c_all = int(np.sum(hp[ym][:, pm]))
            c_nan = int(np.sum(hp[ym][:, pm_nan]))
            per_th[lbl_y] = {
                "deteksi_total_pulau": c_all,
                "deteksi_di_sel_tidak_ada_data": c_nan,
                "fraksi_di_sel_tidak_ada_data": round(c_nan / c_all, 6) if c_all > 0 else 0.0,
            }
            if lbl_y != "2018_12":
                p_all += c_all
                p_nan += c_nan
        tot_api_all += p_all
        tot_api_nan += p_nan
        hasil["per_pulau"][p_name] = {
            "jumlah_sel_tidak_ada_data": int(np.sum(pm_nan)),
            "total_2019_2025_deteksi_pulau": p_all,
            "total_2019_2025_deteksi_di_sel_nan": p_nan,
            "fraksi_2019_2025_di_sel_nan": round(p_nan / p_all, 6) if p_all > 0 else 0.0,
            "per_tahun": per_th,
        }

    hasil["gabungan_3_pulau_2019_2025"] = {
        "deteksi_total": tot_api_all,
        "deteksi_di_sel_tidak_ada_data": tot_api_nan,
        "fraksi_di_sel_tidak_ada_data": round(tot_api_nan / tot_api_all, 6) if tot_api_all > 0 else 0.0,
    }
    return hasil


def jalankan_evaluasi_k2b(data_dir: Path | None = None, l2_lambda: float = L2_LAMBDA_SIMPLEX_DEFAULT) -> Dict[str, Any]:
    t_start = time.perf_counter()
    primer_cfg = verifikasi_primer_terkunci()
    assert primer_cfg["IZINKAN_EVAL_UJI_SATU_KALI"] is False

    dd = Path(data_dir) if data_dir else get_data_dir()
    matriks_path = dd / "kerawanan" / "k2a_matriks" / "matriks_harian_k2a_2018_2025.npz"
    if not matriks_path.exists():
        raise FileNotFoundError(f"Matriks K2a tidak ditemukan: {matriks_path}")

    out_dir = dd / "kerawanan" / "k2b_evaluasi"
    out_dir.mkdir(parents=True, exist_ok=True)

    with np.load(matriks_path) as m:
        matriks = {k: m[k] for k in m.files}

    t0_fitur = time.perf_counter()
    fitur = bangun_fitur_mentah_k2b(
        tanggal=[str(x) for x in matriks["tanggal"].tolist()],
        pulau_id=matriks["pulau_id"],
        lat=matriks["lat"],
        lon=matriks["lon"],
        hujan_mm=matriks["hujan_mm"],
        tmax_c=matriks["tmax_c"],
        sm_mean_m3m3=matriks["sm_mean_m3m3"],
        hotspot_count=matriks["hotspot_count"],
    )
    durasi_fitur = round(time.perf_counter() - t0_fitur, 2)
    tahun_arr = fitur["tahun"]
    tgl_arr = fitur["tanggal"]

    # -----------------------------------------------------------------------
    # 1. VALIDASI UTAMA: ROLLING-ORIGIN 2023-2025 (3 lipatan, hemat RAM streaming)
    # -----------------------------------------------------------------------
    print(f"[K2b] Fitur mentah selesai dalam {durasi_fitur}s. Melatih 3 lipatan rolling-origin...", flush=True)
    t0_ro = time.perf_counter()
    bobot_per_lipatan: Dict[str, Any] = {}
    models_ro: List[Tuple[str, int, np.ndarray, Dict[str, Any]]] = []

    for fold_name, y_tr0, y_tr1, y_val in LIPATAN_ROLLING_ORIGIN_UTAMA:
        tr_idx = np.nonzero((tahun_arr >= y_tr0) & (tahun_arr <= y_tr1))[0]
        va_idx = np.nonzero(tahun_arr == y_val)[0]
        t_f0 = time.perf_counter()
        model_fold = latih_semua_model_satu_lipatan(fitur, tr_idx, va_idx, l2_lambda=l2_lambda)
        print(f"[K2b]   Lipatan {fold_name} dilatih dalam {time.perf_counter() - t_f0:.1f}s", flush=True)
        models_ro.append((fold_name, y_val, va_idx, model_fold))

        bobot_per_lipatan[fold_name] = {
            p: {
                "w_v2": [round(float(x), 4) for x in model_fold["per_pulau"][p]["w_v2"]],
                "w_v3_kemarau": [round(float(x), 4) for x in model_fold["per_pulau"][p]["w_v3_kemarau"]],
                "w_v3_basah": [round(float(x), 4) for x in model_fold["per_pulau"][p]["w_v3_basah"]],
                "w_v4": [round(float(x), 4) for x in model_fold["per_pulau"][p]["w_v4"]],
            }
            for p in PULAU_URUTAN
        }

    # Streaming evaluasi per (pulau, horizon): hanya 1 pulau x 1 horizon berada di RAM sekaligus!
    d_ref_2023 = date(2023, 1, 1)
    day_to_week = np.array([(date.fromisoformat(str(t)) - d_ref_2023).days // 7 for t in tgl_arr], dtype=np.int32)
    rng = np.random.default_rng(BOOTSTRAP_SEED)

    hasil_pulau: Dict[str, Any] = {}
    csv_baris_penuh: List[Dict[str, Any]] = []
    metrik_per_tahun_lipatan: Dict[str, Dict[str, Dict[str, Dict[str, Any]]]] = {
        p: {str(yv): {} for _, yv, _, _ in models_ro} for p in PULAU_URUTAN
    }

    # Siapkan juga masker sub-wilayah Riau & Kalteng (Diagnostik 4c)
    cfg_v1 = muat_konfigurasi_kerawanan()
    w_riau = cfg_v1["grid"]["wilayah"]["riau"]
    w_kalteng = cfg_v1["grid"]["wilayah"]["kalteng"]
    diagnostik_4c: Dict[str, Any] = {}

    for p_name in PULAU_URUTAN:
        t_p0 = time.perf_counter()
        # Bangun daftar minggu bootstrap dari semua hari 2023..2025 yang terpakai (stabil di seluruh h0..h3)
        va_all_idx = np.concatenate([va_idx for _, _, va_idx, _ in models_ro])
        uniq_weeks = np.unique(day_to_week[va_all_idx])
        week_remap = {int(w): i for i, w in enumerate(uniq_weeks.tolist())}
        n_weeks = int(uniq_weeks.size)

        # Draw multinomial / sampling with replacement (n_iter=2000, seed=42)
        draws = rng.integers(0, n_weeks, size=(BOOTSTRAP_N_ITER, n_weeks))
        week_weights = np.zeros((BOOTSTRAP_N_ITER, n_weeks), dtype=np.int32)
        for bi in range(BOOTSTRAP_N_ITER):
            week_weights[bi] = np.bincount(draws[bi], minlength=n_weeks)

        per_horizon_out: Dict[str, Any] = {}
        per_musim_out: Dict[str, Dict[str, Any]] = {"kemarau_jun_okt": {}, "basah_nov_mei": {}}
        boot_pr_per_model_h: Dict[str, List[np.ndarray]] = {mn: [] for mn in SEMUA_MODEL_URUTAN}
        point_pr_per_model_h: Dict[str, List[Optional[float]]] = {mn: [] for mn in SEMUA_MODEL_URUTAN}
        point_roc_per_model_h: Dict[str, List[Optional[float]]] = {mn: [] for mn in SEMUA_MODEL_URUTAN}
        monoton_per_varian_h: Dict[str, List[bool]] = {v: [] for v in VARIAN_URUTAN}

        for h in HORIZON_URUTAN:
            parts = []
            for _fold_name, y_val, va_idx, model_fold in models_ro:
                res_fh = skor_semua_model_untuk_pulau_horizon(fitur, model_fold, p_name, va_idx, horizon=h)
                ym_y = res_fh["tahun"] * 100 + res_fh["bulan"]
                metrik_per_tahun_lipatan[p_name][str(y_val)][f"h{h}"] = {
                    mn: hitung_agregat_wilayah_bulan_eksak(res_fh["y"], res_fh["skor"][mn], ym_y)
                    for mn in SEMUA_MODEL_URUTAN
                }
                parts.append(res_fh)

            y_all = np.concatenate([x["y"] for x in parts])
            th_all = np.concatenate([x["tahun"] for x in parts])
            bl_all = np.concatenate([x["bulan"] for x in parts])
            didx_all = np.concatenate([x["day_idx"] for x in parts])
            cell_loc_all = np.concatenate([x["cell_local"] for x in parts])
            ym_all = th_all * 100 + bl_all
            wk_all = np.array([week_remap[int(day_to_week[di])] for di in didx_all], dtype=np.int32)
            skor_all = {mn: np.concatenate([x["skor"][mn] for x in parts]) for mn in SEMUA_MODEL_URUTAN}

            # Kelas per baris sesuai ambang latih lipatan masing-masing (tanpa bocor antar tahun!)
            kelas_varian: Dict[str, Any] = {}
            for v in VARIAN_URUTAN:
                # Gabungkan status kelas per tahun lipatan (masing-masing pakai ambang lipatan latihnya)
                n_r = n_s = n_t = p_r = p_s = p_t = 0
                for part in parts:
                    sv = part["skor"][v]
                    yv = part["y"]
                    amb = part["ambang"][v]
                    mt = sv >= float(amb["tinggi_min"])
                    ms = (sv >= float(amb["sedang_min"])) & (~mt)
                    mr = ~mt & ~ms
                    n_r += int(np.sum(mr))
                    p_r += int(np.sum(yv[mr] == 1))
                    n_s += int(np.sum(ms))
                    p_s += int(np.sum(yv[ms] == 1))
                    n_t += int(np.sum(mt))
                    p_t += int(np.sum(yv[mt] == 1))
                n_tot_c = n_r + n_s + n_t
                p_tot_c = p_r + p_s + p_t
                base_r = p_tot_c / n_tot_c if n_tot_c > 0 else 0.0
                fr = p_r / n_r if n_r > 0 else None
                fs = p_s / n_s if n_s > 0 else None
                ft = p_t / n_t if n_t > 0 else None
                mon = bool(fr is not None and fs is not None and ft is not None and (ft > fs > fr))
                monoton_per_varian_h[v].append(mon)
                kelas_varian[v] = {
                    "freq_rendah": round(fr, 6) if fr is not None else None,
                    "freq_sedang": round(fs, 6) if fs is not None else None,
                    "freq_tinggi": round(ft, 6) if ft is not None else None,
                    "monoton_ketat": mon,
                    "rasio_tinggi_per_rendah": round(ft / fr, 4) if (ft is not None and fr is not None and fr > 0) else None,
                    "precision_tinggi": round(ft, 6) if ft is not None else None,
                    "recall_tinggi": round(p_t / p_tot_c, 6) if p_tot_c > 0 else None,
                    "lift_tinggi": round(ft / base_r, 4) if (ft is not None and base_r > 0) else None,
                }

            # Metrik eksak per model + bootstrap CI 95%
            eksak_h = {mn: hitung_agregat_wilayah_bulan_eksak(y_all, skor_all[mn], ym_all) for mn in SEMUA_MODEL_URUTAN}
            boot_h = bootstrap_agregat_wilayah_bulan(y_all, skor_all, ym_all, wk_all, week_weights)

            for mn in SEMUA_MODEL_URUTAN:
                boot_pr_per_model_h[mn].append(boot_h[mn]["pr_auc"])
                point_pr_per_model_h[mn].append(eksak_h[mn]["pr_auc_berbobot"])
                point_roc_per_model_h[mn].append(eksak_h[mn]["roc_auc_berbobot"])

            # Delta vs B1, B2, B3_pers7 untuk setiap varian V0..V4
            delta_vs_base: Dict[str, Any] = {}
            for v in VARIAN_URUTAN:
                delta_vs_base[v] = {}
                for b_name in BASELINE_URUTAN:
                    delta_vs_base[v][f"vs_{b_name}"] = {
                        "delta_pr": ringkas_ci95_selisih(
                            eksak_h[v]["pr_auc_berbobot"],
                            eksak_h[b_name]["pr_auc_berbobot"],
                            boot_h[v]["pr_auc"],
                            boot_h[b_name]["pr_auc"],
                        ),
                        "delta_roc": ringkas_ci95_selisih(
                            eksak_h[v]["roc_auc_berbobot"],
                            eksak_h[b_name]["roc_auc_berbobot"],
                            boot_h[v]["roc_auc"],
                            boot_h[b_name]["roc_auc"],
                        ),
                    }

            per_horizon_out[f"h{h}"] = {
                "metrik": eksak_h,
                "kelas": kelas_varian,
                "delta_varian_vs_baseline": delta_vs_base,
            }

            # Catat baris CSV penuh
            for mn in SEMUA_MODEL_URUTAN:
                row_csv = {
                    "pulau": p_name,
                    "strata": "semua_2023_2025",
                    "horizon": f"h{h}",
                    "model": mn,
                    "pr_auc_berbobot": eksak_h[mn]["pr_auc_berbobot"],
                    "roc_auc_berbobot": eksak_h[mn]["roc_auc_berbobot"],
                    "pr_auc_tak_berbobot": eksak_h[mn]["pr_auc_tak_berbobot"],
                    "roc_auc_tak_berbobot": eksak_h[mn]["roc_auc_tak_berbobot"],
                    "pr_auc_pooled": eksak_h[mn]["pr_auc_pooled"],
                    "roc_auc_pooled": eksak_h[mn]["roc_auc_pooled"],
                    "n_bulan_valid": eksak_h[mn]["n_bulan_valid"],
                    "n_positif": eksak_h[mn]["n_positif_total"],
                    "monoton_ketat": kelas_varian[mn]["monoton_ketat"] if mn in kelas_varian else None,
                    "rasio_tinggi_rendah": kelas_varian[mn]["rasio_tinggi_per_rendah"] if mn in kelas_varian else None,
                }
                csv_baris_penuh.append(row_csv)

            # Strata musim (kemarau Jun-Okt vs basah Nov-Mei)
            m_kem = np.isin(bl_all, [6, 7, 8, 9, 10])
            for m_lbl, m_mask in (("kemarau_jun_okt", m_kem), ("basah_nov_mei", ~m_kem)):
                eksak_m = {
                    mn: hitung_agregat_wilayah_bulan_eksak(y_all[m_mask], skor_all[mn][m_mask], ym_all[m_mask])
                    for mn in SEMUA_MODEL_URUTAN
                }
                per_musim_out[m_lbl][f"h{h}"] = eksak_m
                for mn in SEMUA_MODEL_URUTAN:
                    csv_baris_penuh.append(
                        {
                            "pulau": p_name,
                            "strata": m_lbl,
                            "horizon": f"h{h}",
                            "model": mn,
                            "pr_auc_berbobot": eksak_m[mn]["pr_auc_berbobot"],
                            "roc_auc_berbobot": eksak_m[mn]["roc_auc_berbobot"],
                            "pr_auc_tak_berbobot": eksak_m[mn]["pr_auc_tak_berbobot"],
                            "roc_auc_tak_berbobot": eksak_m[mn]["roc_auc_tak_berbobot"],
                            "pr_auc_pooled": eksak_m[mn]["pr_auc_pooled"],
                            "roc_auc_pooled": eksak_m[mn]["roc_auc_pooled"],
                            "n_bulan_valid": eksak_m[mn]["n_bulan_valid"],
                            "n_positif": eksak_m[mn]["n_positif_total"],
                            "monoton_ketat": None,
                            "rasio_tinggi_rendah": None,
                        }
                    )

            # Diagnostik 4c: sub-wilayah Riau (dari Sumatra) dan Kalteng (dari Kalimantan) pada h=0..3
            if p_name in ("sumatra", "kalimantan"):
                sub_name = "riau" if p_name == "sumatra" else "kalteng"
                w_box = w_riau if sub_name == "riau" else w_kalteng
                sel_p_global = np.nonzero(fitur["sel_valid_permanen"] & (fitur["pulau_id"] == PULAU_URUTAN.index(p_name)))[0]
                slat_p = fitur["lat"][sel_p_global]
                slon_p = fitur["lon"][sel_p_global]
                in_sub_cell = (
                    (slat_p >= float(w_box["lat_min"]) - 0.125)
                    & (slat_p <= float(w_box["lat_max"]) + 0.125)
                    & (slon_p >= float(w_box["lon_min"]) - 0.125)
                    & (slon_p <= float(w_box["lon_max"]) + 0.125)
                )
                row_in_sub = in_sub_cell[cell_loc_all]
                diagnostik_4c.setdefault(sub_name, {"jumlah_sel_010_valid": int(np.sum(in_sub_cell)), "per_horizon": {}})
                diagnostik_4c[sub_name]["per_horizon"][f"h{h}"] = {
                    mn: hitung_agregat_wilayah_bulan_eksak(y_all[row_in_sub], skor_all[mn][row_in_sub], ym_all[row_in_sub])
                    for mn in SEMUA_MODEL_URUTAN
                }

            # Bebaskan RAM segera setelah 1 horizon selesai
            del parts, y_all, th_all, bl_all, didx_all, cell_loc_all, ym_all, wk_all, skor_all, boot_h
            gc.collect()

        print(f"[K2b]   Pulau {p_name} (h0..h3 + bootstrap 2000) selesai dalam {time.perf_counter() - t_p0:.1f}s", flush=True)

        # Rata-rata h0..h3 & pemilihan 1 varian per pulau sesuai aturan PRIMER
        mean_pr_h0_h3: Dict[str, Optional[float]] = {}
        mean_roc_h0_h3: Dict[str, Optional[float]] = {}
        boot_mean_pr_h0_h3: Dict[str, np.ndarray] = {}
        for mn in SEMUA_MODEL_URUTAN:
            pts_p = [x for x in point_pr_per_model_h[mn] if x is not None]
            pts_r = [x for x in point_roc_per_model_h[mn] if x is not None]
            mean_pr_h0_h3[mn] = round(float(np.mean(pts_p)), 6) if len(pts_p) == 4 else None
            mean_roc_h0_h3[mn] = round(float(np.mean(pts_r)), 6) if len(pts_r) == 4 else None
            boot_mean_pr_h0_h3[mn] = np.mean(np.vstack(boot_pr_per_model_h[mn]), axis=0)

        monoton_semua_h = {v: all(monoton_per_varian_h[v]) for v in VARIAN_URUTAN}
        seleksi = pilih_varian_per_pulau_sesuai_primer(
            mean_pr_per_varian={v: mean_pr_h0_h3[v] for v in VARIAN_URUTAN},
            boot_mean_pr_per_varian={v: boot_mean_pr_h0_h3[v] for v in VARIAN_URUTAN},
            monoton_semua_h_per_varian=monoton_semua_h,
            margin_seri=0.002,
        )

        # Delta rata-rata h0..h3 semua varian terhadap V0 dan terhadap baseline (bootstrap berpasangan)
        ringkas_mean_h0_h3: Dict[str, Any] = {}
        for mn in SEMUA_MODEL_URUTAN:
            item_m: Dict[str, Any] = {
                "mean_h0_h3_pr_auc": mean_pr_h0_h3[mn],
                "mean_h0_h3_roc_auc": mean_roc_h0_h3[mn],
            }
            if mn in VARIAN_URUTAN:
                item_m["monoton_semua_h0_h3"] = monoton_semua_h[mn]
                item_m["delta_pr_vs_V0"] = ringkas_ci95_selisih(
                    mean_pr_h0_h3[mn], mean_pr_h0_h3["V0"], boot_mean_pr_h0_h3[mn], boot_mean_pr_h0_h3["V0"]
                )
                for b_name in BASELINE_URUTAN:
                    item_m[f"delta_pr_vs_{b_name}"] = ringkas_ci95_selisih(
                        mean_pr_h0_h3[mn], mean_pr_h0_h3[b_name], boot_mean_pr_h0_h3[mn], boot_mean_pr_h0_h3[b_name]
                    )
            ringkas_mean_h0_h3[mn] = item_m

        hasil_pulau[p_name] = {
            "n_minggu_bootstrap": n_weeks,
            "ringkasan_mean_h0_h3": ringkas_mean_h0_h3,
            "pemilihan_varian": seleksi,
            "per_horizon": per_horizon_out,
            "per_musim": per_musim_out,
            "per_tahun_lipatan": metrik_per_tahun_lipatan[p_name],
        }

    del models_ro
    gc.collect()
    durasi_ro = round(time.perf_counter() - t0_ro, 2)
    print(f"[K2b] Validasi utama rolling-origin selesai dalam {durasi_ro}s. Memulai diagnostik sekunder...", flush=True)

    # -----------------------------------------------------------------------
    # 2. DIAGNOSTIK SEKUNDER TERTULIS DI PRIMER:
    #    (a) rolling_origin_awal: 2019-2021 -> 2022
    #    (b) LOYO 7-lipatan (2019..2025) pada h=0 (streaming per tahun, NOL tumpukan RAM)
    # -----------------------------------------------------------------------
    t0_sec = time.perf_counter()
    diagnostik_sekunder: Dict[str, Any] = {"rolling_origin_awal_2022": {}, "loyo_7_lipatan_h0": {}}

    # (a) 2019-2021 -> 2022
    tr_22 = np.nonzero((tahun_arr >= 2019) & (tahun_arr <= 2021))[0]
    va_22 = np.nonzero(tahun_arr == 2022)[0]
    m_22 = latih_semua_model_satu_lipatan(fitur, tr_22, va_22, l2_lambda=l2_lambda)
    for p_name in PULAU_URUTAN:
        per_h_22: Dict[str, Any] = {}
        for h in HORIZON_URUTAN:
            r22 = skor_semua_model_untuk_pulau_horizon(fitur, m_22, p_name, va_22, horizon=h)
            ym22 = r22["tahun"] * 100 + r22["bulan"]
            per_h_22[f"h{h}"] = {
                mn: hitung_agregat_wilayah_bulan_eksak(r22["y"], r22["skor"][mn], ym22)["pr_auc_berbobot"]
                for mn in VARIAN_URUTAN + BASELINE_URUTAN
            }
            del r22
        diagnostik_sekunder["rolling_origin_awal_2022"][p_name] = {
            "mean_h0_h3_pr_auc": {
                mn: round(
                    float(np.mean([per_h_22[f"h{h}"][mn] for h in HORIZON_URUTAN if per_h_22[f"h{h}"][mn] is not None])),
                    6,
                )
                for mn in VARIAN_URUTAN + BASELINE_URUTAN
            },
            "per_horizon_pr_auc": per_h_22,
        }
    del m_22
    gc.collect()
    print("[K2b]   Diagnostik sekunder 2019-2021->2022 selesai.", flush=True)

    # (b) LOYO 7-lipatan (2019..2025) h=0 secara streaming per bulan (100% eksak, RAM minimal)
    loyo_acc: Dict[str, Dict[str, Dict[str, float]]] = {
        p: {mn: {"pr_num": 0.0, "roc_num": 0.0, "w_pos": 0.0, "n_bln": 0.0} for mn in VARIAN_URUTAN + BASELINE_URUTAN}
        for p in PULAU_URUTAN
    }
    for y_out in range(2019, 2026):
        t_ly = time.perf_counter()
        tr_l = np.nonzero((tahun_arr >= 2019) & (tahun_arr <= 2025) & (tahun_arr != y_out))[0]
        va_l = np.nonzero(tahun_arr == y_out)[0]
        ml = latih_semua_model_satu_lipatan(fitur, tr_l, va_l, l2_lambda=l2_lambda)
        for p_name in PULAU_URUTAN:
            r_l = skor_semua_model_untuk_pulau_horizon(fitur, ml, p_name, va_l, horizon=0)
            y_l = r_l["y"]
            ym_l = r_l["tahun"] * 100 + r_l["bulan"]
            for ym_val in np.unique(ym_l):
                m_ym = ym_l == ym_val
                yy = y_l[m_ym]
                n_pos = int(np.sum(yy == 1))
                n_neg = int(yy.size - n_pos)
                if n_pos < MIN_POS_BULAN or n_neg < MIN_NEG_BULAN:
                    continue
                for mn in VARIAN_URUTAN + BASELINE_URUTAN:
                    ss = r_l["skor"][mn][m_ym]
                    pv = hitung_pr_auc(yy, ss)
                    rv = hitung_roc_auc(yy, ss)
                    if pv is not None and rv is not None:
                        acc = loyo_acc[p_name][mn]
                        acc["pr_num"] += float(n_pos) * pv
                        acc["roc_num"] += float(n_pos) * rv
                        acc["w_pos"] += float(n_pos)
                        acc["n_bln"] += 1.0
            del r_l
        del ml
        gc.collect()
        print(f"[K2b]   LOYO tahun {y_out} selesai dalam {time.perf_counter() - t_ly:.1f}s", flush=True)

    for p_name in PULAU_URUTAN:
        loyo_per_m: Dict[str, Any] = {}
        for mn in VARIAN_URUTAN + BASELINE_URUTAN:
            acc = loyo_acc[p_name][mn]
            loyo_per_m[mn] = {
                "pr_auc_berbobot": round(acc["pr_num"] / acc["w_pos"], 6) if acc["w_pos"] > 0 else None,
                "roc_auc_berbobot": round(acc["roc_num"] / acc["w_pos"], 6) if acc["w_pos"] > 0 else None,
                "n_bulan_valid": int(acc["n_bln"]),
            }
        diagnostik_sekunder["loyo_7_lipatan_h0"][p_name] = loyo_per_m
    durasi_sekunder = round(time.perf_counter() - t0_sec, 2)
    print(f"[K2b] Diagnostik sekunder selesai dalam {durasi_sekunder}s. Menjalankan diagnostik 4a/4b...", flush=True)

    # -----------------------------------------------------------------------
    # 3. DIAGNOSTIK DESKRIPTIF BUTIR 4 (4a, 4b, 4c)
    # -----------------------------------------------------------------------
    t0_diag = time.perf_counter()
    diag_4a = jalankan_diagnostik_4a_tmax_di_atas_40c(matriks, cek_jam_open_meteo=True)
    diag_4b = jalankan_diagnostik_4b_api_di_179_sel_nan(matriks)
    durasi_diag = round(time.perf_counter() - t0_diag, 2)

    durasi_total = round(time.perf_counter() - t_start, 2)

    # Simpan keluaran JSON & CSV penuh di luar git + manifes SHA-256
    hasil = {
        "tahap": "K2b_EVALUASI_PENGEMBANGAN",
        "dibuat_utc": datetime.now(timezone.utc).isoformat(),
        "catatan_anti_kebocoran": "HANYA data 2018-12-01..2025-12-31; IZINKAN_EVAL_UJI_SATU_KALI=False; tidak menyentuh 2026.",
        "parameter_pra_komitmen": {
            "l2_lambda_simplex": l2_lambda,
            "bootstrap_n_iter": BOOTSTRAP_N_ITER,
            "bootstrap_seed": BOOTSTRAP_SEED,
            "bootstrap_unit": "blok_spasial_mingguan (1 pulau x 7 hari)",
            "bootstrap_n_bins": BOOTSTRAP_N_BINS,
            "margin_seri_pr_auc": 0.002,
            "komponen_urutan": list(KOMPONEN_URUTAN_V2),
        },
        "waktu_komputasi_detik": {
            "fitur_mentah": durasi_fitur,
            "rolling_origin_dan_bootstrap": durasi_ro,
            "diagnostik_sekunder_2022_dan_loyo": durasi_sekunder,
            "diagnostik_deskriptif_4a_4b": durasi_diag,
            "total": durasi_total,
        },
        "bobot_terkalibrasi_per_lipatan": bobot_per_lipatan,
        "ringkasan_pemilihan_varian": {p: hasil_pulau[p]["pemilihan_varian"] for p in PULAU_URUTAN},
        "evaluasi_rolling_origin_2023_2025": hasil_pulau,
        "diagnostik_sekunder_primer": diagnostik_sekunder,
        "diagnostik_deskriptif": {
            "4a_tmax_di_atas_40c": diag_4a,
            "4b_deteksi_api_di_179_sel_tidak_ada_data": diag_4b,
            "4c_subwilayah_riau_dan_kalteng_2023_2025": diagnostik_4c,
        },
    }

    json_path = out_dir / "hasil_evaluasi_k2b_pengembangan.json"
    tulis_json_atomik(json_path, hasil)

    csv_path = out_dir / "tabel_metrik_k2b_penuh.csv"
    fieldnames = [
        "pulau", "strata", "horizon", "model",
        "pr_auc_berbobot", "roc_auc_berbobot", "pr_auc_tak_berbobot", "roc_auc_tak_berbobot",
        "pr_auc_pooled", "roc_auc_pooled", "n_bulan_valid", "n_positif",
        "monoton_ketat", "rasio_tinggi_rendah",
    ]
    with csv_path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(csv_baris_penuh)

    manifes = {
        "dibuat_utc": datetime.now(timezone.utc).isoformat(),
        "berkas": [
            {"nama": json_path.name, "path": str(json_path), "size_byte": json_path.stat().st_size, "sha256": hitung_sha256_berkas(json_path)},
            {"nama": csv_path.name, "path": str(csv_path), "size_byte": csv_path.stat().st_size, "sha256": hitung_sha256_berkas(csv_path)},
        ],
    }
    manifes_path = out_dir / "manifest_sha256_k2b.json"
    tulis_json_atomik(manifes_path, manifes)
    hasil["manifest_sha256_path"] = str(manifes_path)
    return hasil


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Evaluasi pengembangan K2b sesuai PRIMER v2.0.0 TERKUNCI.")
    parser.add_argument("--data-dir", type=Path, default=None)
    args = parser.parse_args(argv)
    hasil = jalankan_evaluasi_k2b(args.data_dir)
    ringkas = {
        "waktu_komputasi_detik": hasil["waktu_komputasi_detik"],
        "ringkasan_pemilihan_varian": hasil["ringkasan_pemilihan_varian"],
        "manifest_sha256_path": hasil["manifest_sha256_path"],
    }
    print(json.dumps(ringkas, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
