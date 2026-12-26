# -*- coding: utf-8 -*-
"""Pembangun kerangka sampel stratifikasi & pemisahan terkunci episode S1.

Tahap:
1. Memuat cache NASA FIRMS VIIRS_NOAA20_SP (2018-12..2025-12) dan NRT (2026-11..12)
   dari D:\\upwind_data\\kerawanan_cache\\firms\\ (tanpa membaca .env).
   Catatan: CAMS (Copernicus rev. 12) belum diunduh lokal karena kunci ADS tidak
   berada di env; sumber stratifikasi aktif = NASA FIRMS + AWS Himawari B13.
2. Membangun kerangka sampel lengkap seluruh slot siang (01:00-08:00 UTC, bebas
   jendela housekeeping 02:40 UTC) periode 2019-01-01 s.d. 2026-12-25 untuk Riau
   dan Kalimantan Tengah, sambil menyingkirkan 10 tanggal G1/G2 lama (+ penyangga
   >= 7 hari dari G1/G2).
3. Memilih kandidat episode berjarak >= 8 hari antar-tanggal (lintas wilayah juga
   dijaga >= 8 hari sehingga penyangga >= 7 hari antar-split terjamin secara
   matematis), lalu memverifikasi ketersediaan AWS S3 & kategori awan B13 secara
   langsung di memori (0 berkas mentah HSD disimpan ke disk D:).
4. Membentuk pemisahan terkunci (seed tetap 20261226):
   - uji_v1.json: 50 adegan (>= 30 positif_diharapkan, >= 20 negatif_berawan_diharapkan,
     >= 8 Riau, 10 anotasi_ganda=true)
   - latih_val_v1.json: 75 adegan
   Menyimpan hash SHA-256 kedua berkas & ringkasan ke D:\\upwind_data\\laporan_lokal\\segmentasi_s1\\.
"""
from __future__ import annotations

import argparse
import bz2
import csv
import hashlib
import json
import math
import random
import re
import sys
import time
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "pipeline"))
from pipeline.config import get_data_dir  # noqa: E402
from hsd_header import parse_header_full  # noqa: E402
from navigasi_ahi import latlon_ke_col_line  # noqa: E402
from olah_himawari_fm1 import tb_ir  # noqa: E402
from pembuat_dataset import KOTAK_GRID, hitung_sudut_zenit_surya  # noqa: E402

DATA_ROOT = get_data_dir()
FIRMS_CACHE_ROOT = DATA_ROOT / "kerawanan_cache" / "firms"
LOCAL_OUT = DATA_ROOT / "laporan_lokal" / "segmentasi_s1"
SPLIT_DIR = REPO_ROOT / "config" / "split_s1"

SEED_TETAP = 20261226
MIN_BUFFER_HARI = 7
MIN_JARAK_EPISODE = 8  # > 7 hari agar penyangga >= 7 hari pasti terpenuhi
H9_HANDOVER_DATE = date(2022, 12, 13)

# Seluruh tanggal yang pernah dipakai pada G1 & G2 lama (10 tanggal kalender)
G1_G2_DATES = sorted([
    "2019-01-15",  # G1 awan_2019-01-15
    "2019-08-12",  # G2 riau_2019-08-12 (dikecualikan)
    "2019-09-05",  # G1 asap_2019-09-05
    "2019-09-12",  # G1 asap_2019-09-12
    "2019-09-14",  # G1 asap_2019-09-14 (0300/0400/0600)
    "2019-09-24",  # G2 kalteng_2019-09-24
    "2019-10-15",  # G1 bersih_2019-10-15
    "2019-10-18",  # G2 kalteng_2019-10-18
    "2023-10-02",  # G2 kalteng_2023-10-02
    "2026-10-23",  # G1 terkini_2026-10-23
])
G1_G2_DATE_OBJS = [date.fromisoformat(d) for d in G1_G2_DATES]

# Slot siang UTC (bebas 02:40 UTC housekeeping)
JAM_SLOTS = [
    ("0100", "pagi"),
    ("0200", "pagi"),
    ("0300", "siang"),
    ("0400", "siang"),
    ("0500", "siang"),
    ("0600", "sore"),
    ("0700", "sore"),
    ("0800", "sore"),
]

REGION_CENTER = {
    "kalteng": (-2.5, 113.0),
    "riau": (-0.1, 102.0),
}

HIMAWARI_SSP_LON = 140.7
HIMAWARI_DIST_KM = 42164.17
EARTH_RADIUS_KM = 6378.137


def hitung_glint_derajat(dt_utc: datetime, lat: float, lon: float) -> float:
    """Aproksimasi sudut sun glint (derajat) di pusat wilayah."""
    doy = dt_utc.timetuple().tm_yday
    jam = dt_utc.hour + dt_utc.minute / 60.0
    gamma = 2.0 * math.pi / 365.0 * (doy - 1 + (jam - 12.0) / 24.0)
    eqtime = 229.18 * (
        0.000075 + 0.001868 * math.cos(gamma) - 0.032077 * math.sin(gamma)
        - 0.014615 * math.cos(2 * gamma) - 0.040849 * math.sin(2 * gamma)
    )
    decl = (
        0.006918 - 0.399912 * math.cos(gamma) + 0.070257 * math.sin(gamma)
        - 0.006758 * math.cos(2 * gamma) + 0.000907 * math.sin(2 * gamma)
        - 0.002697 * math.cos(3 * gamma) + 0.00148 * math.sin(3 * gamma)
    )
    tst = jam * 60.0 + eqtime + 4.0 * lon
    ha = math.radians(tst / 4.0 - 180.0)
    phi = math.radians(lat)
    cos_sza = max(-1.0, min(1.0, math.sin(phi) * math.sin(decl) + math.cos(phi) * math.cos(decl) * math.cos(ha)))
    s_e = -math.cos(decl) * math.sin(ha)
    s_n = math.cos(phi) * math.sin(decl) - math.sin(phi) * math.cos(decl) * math.cos(ha)
    s_u = cos_sza
    dlon = math.radians(HIMAWARI_SSP_LON - lon)
    dx = HIMAWARI_DIST_KM * math.cos(dlon) - EARTH_RADIUS_KM * math.cos(phi)
    dy = HIMAWARI_DIST_KM * math.sin(dlon)
    dz = -EARTH_RADIUS_KM * math.sin(phi)
    v_n = -math.sin(phi) * dx + math.cos(phi) * dz
    v_e = dy
    v_u = math.cos(phi) * dx + math.sin(phi) * dz
    vn = max(math.sqrt(v_e * v_e + v_n * v_n + v_u * v_u), 1e-9)
    sn = max(math.sqrt(s_e * s_e + s_n * s_n + s_u * s_u), 1e-9)
    dot = max(-1.0, min(1.0, (-s_e * v_e - s_n * v_n + s_u * v_u) / (sn * vn)))
    return math.degrees(math.acos(dot))


def muat_firms_harian() -> Tuple[Dict[str, Dict[str, int]], Dict[str, Tuple[str, str]]]:
    """Mengagregasi titik panas FIRMS per (region, acq_date) dari cache lokal."""
    counts: Dict[str, Dict[str, int]] = {"kalteng": defaultdict(int), "riau": defaultdict(int)}
    covered_dates: Dict[str, set] = {"kalteng": set(), "riau": set()}
    seen: Dict[str, set] = {"kalteng": set(), "riau": set()}
    ranges: Dict[str, Tuple[str, str]] = {}

    for sdir in ("VIIRS_NOAA20_SP", "VIIRS_NOAA20_NRT"):
        for reg in ("kalteng", "riau"):
            pdir = FIRMS_CACHE_ROOT / sdir / reg
            if not pdir.is_dir():
                continue
            for csvp in sorted(pdir.glob("*.csv")):
                m = re.search(r"(\d{4}-\d{2}-\d{2})_(\d+)d\.csv$", csvp.name)
                if m:
                    d0 = date.fromisoformat(m.group(1))
                    nd = int(m.group(2))
                    for k in range(nd):
                        covered_dates[reg].add((d0 + timedelta(days=k)).isoformat())
                with csvp.open("r", encoding="utf-8", errors="replace") as f:
                    for row in csv.DictReader(f):
                        ad = row.get("acq_date", "")
                        if not ad or ad < "2019-01-01":
                            continue
                        key = (ad, row.get("acq_time", ""), row.get("latitude", ""), row.get("longitude", ""))
                        if key in seen[reg]:
                            continue
                        seen[reg].add(key)
                        counts[reg][ad] += 1

    # Catat cakupan tanggal valid (termasuk hari dengan 0 titik panas!)
    for reg in ("kalteng", "riau"):
        ds = sorted(d for d in covered_dates[reg] if d >= "2019-01-01")
        ranges[reg] = (ds[0], ds[-1]) if ds else ("", "")
        for d in ds:
            counts[reg].setdefault(d, 0)
    return counts, ranges


def jarak_min_ke_g1g2(d: date) -> int:
    return min(abs((d - gd).days) for gd in G1_G2_DATE_OBJS)


def cek_jarak_min_lintas(dates_a: List[str], dates_b: List[str]) -> Tuple[int, Optional[Tuple[str, str]]]:
    da = [date.fromisoformat(x) for x in dates_a]
    db = [date.fromisoformat(x) for x in dates_b]
    best = 10**9
    pair = None
    for a in da:
        for b in db:
            g = abs((a - b).days)
            if g < best:
                best = g
                pair = (a.isoformat(), b.isoformat())
    return best, pair


def kategori_awan_b13(f_cold: float, f_warm: float) -> str:
    if f_cold >= 0.25:
        return "awan_dingin"
    if f_warm >= 0.25:
        return "awan_hangat"
    return "bersih"


def s3_list_b13(sat: str, d_str: str, hhmm: str) -> List[str]:
    """Cari berkas B13 R20 (prioritaskan S0510+S0610; jatuh balik ke S0101 untuk 2019)."""
    d_slash = d_str.replace("-", "/")
    pfx = f"AHI-L1b-FLDK/{d_slash}/{hhmm}/"
    u = f"https://{sat}.s3.amazonaws.com/?list-type=2&prefix={urllib.parse.quote(pfx)}&max-keys=300"
    with urllib.request.urlopen(u, timeout=20) as r:
        xml = r.read().decode("utf-8", errors="replace")
    keys = re.findall(r"<Key>([^<]+)</Key>", xml)
    b13 = [k for k in keys if "_B13_FLDK_R20_" in k and k.endswith(".DAT.bz2")]
    if not b13:
        return []
    seg56 = [k for k in b13 if ("_S0510." in k or "_S0610." in k)]
    if seg56:
        return sorted(seg56)
    s01 = [k for k in b13 if "_S0101." in k]
    return sorted(s01) if s01 else sorted(b13)


def ukur_b13_dari_aws(cand: Dict[str, Any]) -> Dict[str, Any]:
    """Verifikasi objek AWS dan hitung statistik awan B13 di memori (tanpa simpan raw ke disk)."""
    sat = cand["sat"]
    reg = cand["region"]
    d_str = cand["date"]
    hhmm = cand["key_time_utc"]
    bbox = KOTAK_GRID[reg]["bbox"]
    ltu, lsl, lob, lot = bbox
    lats = np.linspace(ltu - 0.05, lsl + 0.05, 45)
    lons = np.linspace(lob + 0.05, lot - 0.05, 65)
    lon_g, lat_g = np.meshgrid(lons, lats)

    try:
        keys = s3_list_b13(sat, d_str, hhmm)
        if not keys:
            return {**cand, "aws_ok": False, "aws_err": "b13_tidak_ditemukan"}
        # Untuk Kalteng pada multi-segmen, S0610 sudah mencakup -0.2..-4.8 (hemat 50% trafik);
        # cek ketersediaan S0510 & S0610 tapi unduh hanya segmen yang relevan.
        unduh_keys = keys
        if reg == "kalteng" and any("_S0610." in k for k in keys):
            unduh_keys = [k for k in keys if "_S0610." in k]

        vals_all = []
        for k in unduh_keys:
            url = f"https://{sat}.s3.amazonaws.com/{k}"
            raw = urllib.request.urlopen(url, timeout=60).read()
            dec = bz2.decompress(raw)
            info = parse_header_full(dec[:4000])
            info["line0"] = (int(info["seg_first_line"]) - 1) if int(info.get("seg_total") or 1) > 1 else 0
            plane = np.frombuffer(dec, dtype="<u2", offset=int(info["total_header"]), count=info["cols"] * info["lines"]).reshape(info["lines"], info["cols"])
            cols_f, lines_f, valid = latlon_ke_col_line(info, lat_g, lon_g)
            if not np.any(valid):
                continue
            ci = np.clip(np.rint(cols_f[valid]).astype(np.int32), 0, info["cols"] - 1)
            li = np.clip(np.rint(lines_f[valid]).astype(np.int32), 0, info["lines"] - 1)
            cnt_sub = plane[li, ci].astype(np.float32)
            ambang = [float(info[kk]) for kk in ("count_out", "count_err") if info.get(kk) not in (None, 0)]
            if ambang:
                cnt_sub[cnt_sub >= min(ambang)] = np.nan
            tb = tb_ir(info, cnt_sub)
            vals_all.append(tb[np.isfinite(tb)])

        if not vals_all:
            return {**cand, "aws_ok": False, "aws_err": "bbox_kosong_di_b13"}
        tb_cat = np.concatenate(vals_all)
        if tb_cat.size < 200:
            return {**cand, "aws_ok": False, "aws_err": f"sampel_terlalu_sedikit_{tb_cat.size}"}
        f_cold = float(np.mean(tb_cat < 265.0))
        f_warm = float(np.mean((tb_cat >= 265.0) & (tb_cat < 285.0)))
        kat = kategori_awan_b13(f_cold, f_warm)
        return {
            **cand,
            "aws_ok": True,
            "multi_seg": not any("_S0101." in k for k in keys),
            "b13_n_sample": int(tb_cat.size),
            "b13_tb_median_k": round(float(np.median(tb_cat)), 2),
            "b13_f_cold": round(f_cold, 4),
            "b13_f_warm_265_285": round(f_warm, 4),
            "b13_awan_kat": kat,
        }
    except Exception as e:
        return {**cand, "aws_ok": False, "aws_err": str(e)[:120]}


def bangun_kerangka_dan_kandidat(
    counts: Dict[str, Dict[str, int]],
    skip_aws: bool = False,
    max_workers: int = 10,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    rng = random.Random(SEED_TETAP)
    start_d = date(2019, 1, 1)
    end_d = date(2026, 12, 25)
    frame: List[Dict[str, Any]] = []

    d = start_d
    while d <= end_d:
        ds = d.isoformat()
        yr = d.year
        musim = "kering" if d.month in (7, 8, 9, 10) else "basah"
        sat = "noaa-himawari8" if d < H9_HANDOVER_DATE else "noaa-himawari9"
        gap_g1g2 = jarak_min_ke_g1g2(d)
        excl_exact = ds in G1_G2_DATES
        excl_buf = gap_g1g2 < MIN_BUFFER_HARI

        for reg in ("kalteng", "riau"):
            firms_val = counts[reg].get(ds, None)
            if firms_val is None:
                fbin = "tidak_tersedia_lokal"
            elif firms_val == 0:
                fbin = "nol"
            elif firms_val < 50:
                fbin = "rendah"
            else:
                fbin = "tinggi"
            lat_c, lon_c = REGION_CENTER[reg]
            for hhmm, hbin in JAM_SLOTS:
                dt_utc = datetime(d.year, d.month, d.day, int(hhmm[:2]), int(hhmm[2:]), tzinfo=timezone.utc)
                sza, daylight = hitung_sudut_zenit_surya(dt_utc, lat_c, lon_c)
                glint = hitung_glint_derajat(dt_utc, lat_c, lon_c)
                frame.append({
                    "region": reg,
                    "date": ds,
                    "year": yr,
                    "month": d.month,
                    "season": musim,
                    "key_time_utc": hhmm,
                    "hour_bin": hbin,
                    "sat": sat,
                    "sza_deg": round(sza, 1),
                    "glint_deg": round(glint, 1),
                    "glint_risiko": glint < 35.0,
                    "daylight": bool(daylight),
                    "firms_24h": firms_val,
                    "firms_bin": fbin,
                    "excl_g1g2_exact": excl_exact,
                    "excl_g1g2_buffer7": excl_buf,
                    "gap_g1g2_days": gap_g1g2,
                })
        d += timedelta(days=1)

    # Pilih kandidat episode unik (jarak >= 8 hari antar SEMUA tanggal terpilih)
    eligible = [r for r in frame if r["daylight"] and not r["excl_g1g2_buffer7"]]
    by_day_reg: Dict[Tuple[str, str], Dict[str, Any]] = {}
    # Pilih satu jam siang acak per (region, date)
    grouped: Dict[Tuple[str, str], List[Dict[str, Any]]] = defaultdict(list)
    for r in eligible:
        grouped[(r["region"], r["date"])].append(r)
    for k, lst in grouped.items():
        by_day_reg[k] = rng.choice(lst)

    def _is_far(ds: str, used: List[date]) -> bool:
        dd = date.fromisoformat(ds)
        return all(abs((dd - u).days) >= MIN_JARAK_EPISODE for u in used)

    used_dates: List[date] = []
    candidates: List[Dict[str, Any]] = []

    def _pick_from(pred, n_want: int, label_pool: str) -> int:
        pool = [v for v in by_day_reg.values() if pred(v)]
        rng.shuffle(pool)
        got = 0
        for row in pool:
            if got >= n_want:
                break
            if _is_far(row["date"], used_dates):
                used_dates.append(date.fromisoformat(row["date"]))
                candidates.append({**row, "kandidat_grup": label_pool})
                got += 1
        return got

    # Target kandidat (~162 episode berjarak >= 8 hari agar buffer cukup untuk 50 uji + 75 latih_val)
    # 1. Positif-diharapkan (FIRMS >= 50 tinggi, lalu rendah 10-49) — seimbang 2019-2025 & Riau/Kalteng
    _pick_from(lambda r: r["region"] == "riau" and r["year"] >= 2020 and r["firms_bin"] == "tinggi" and r["season"] == "kering", 18, "pos_riau_tinggi_20_25")
    _pick_from(lambda r: r["region"] == "riau" and r["year"] == 2019 and r["firms_bin"] == "tinggi" and r["season"] == "kering", 4, "pos_riau_tinggi_2019")
    _pick_from(lambda r: r["region"] == "riau" and r["year"] >= 2020 and r["firms_bin"] == "rendah" and (r["firms_24h"] or 0) >= 10, 10, "pos_riau_rendah_20_25")
    _pick_from(lambda r: r["region"] == "kalteng" and r["year"] >= 2020 and r["firms_bin"] == "tinggi" and r["season"] == "kering", 28, "pos_kalteng_tinggi_20_25")
    _pick_from(lambda r: r["region"] == "kalteng" and r["year"] == 2019 and r["firms_bin"] == "tinggi" and r["season"] == "kering", 4, "pos_kalteng_tinggi_2019")
    _pick_from(lambda r: r["region"] == "kalteng" and r["year"] >= 2020 and r["firms_bin"] == "rendah" and (r["firms_24h"] or 0) >= 10, 20, "pos_kalteng_rendah_20_25")

    # 2. Negatif-diharapkan berawan ("hard negative" — FIRMS nol, basah + kering)
    _pick_from(lambda r: r["region"] == "riau" and r["year"] >= 2020 and r["firms_bin"] == "nol" and r["season"] == "basah", 14, "neg_riau_nol_basah")
    _pick_from(lambda r: r["region"] == "riau" and r["year"] >= 2020 and r["firms_bin"] == "nol" and r["season"] == "kering", 6, "neg_riau_nol_kering")
    _pick_from(lambda r: r["region"] == "kalteng" and r["year"] >= 2020 and r["firms_bin"] == "nol" and r["season"] == "basah", 26, "neg_kalteng_nol_basah")
    _pick_from(lambda r: r["region"] == "kalteng" and r["year"] >= 2020 and r["firms_bin"] == "nol" and r["season"] == "kering", 10, "neg_kalteng_nol_kering")
    _pick_from(lambda r: r["year"] == 2019 and r["firms_bin"] == "nol", 6, "neg_2019_nol")

    # 3. Representasi acak 2026 (H9, FIRMS belum tersedia lokal kecuali Nov-Des NRT)
    _pick_from(lambda r: r["year"] == 2026 and r["firms_bin"] == "tidak_tersedia_lokal" and r["region"] == "riau", 4, "eksplor_riau_2026")
    _pick_from(lambda r: r["year"] == 2026 and r["firms_bin"] == "tidak_tersedia_lokal" and r["region"] == "kalteng", 6, "eksplor_kalteng_2026")
    _pick_from(lambda r: r["year"] == 2026 and r["firms_bin"] == "nol", 2, "neg_2026_nrt_nol")

    # 4. Sampel acak tambahan lintas strata bila masih kurang dari 160
    if len(candidates) < 160:
        _pick_from(lambda r: r["year"] >= 2020 and r["firms_bin"] in ("tinggi", "rendah", "nol"), 160 - len(candidates), "acak_cadangan")

    print(f"Kerangka penuh: {len(frame)} slot | Kandidat episode (>= {MIN_JARAK_EPISODE} hr): {len(candidates)}", flush=True)
    if skip_aws:
        return frame, candidates

    t0 = time.time()
    verified: List[Dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=max_workers) as ex:
        futs = [ex.submit(ukur_b13_dari_aws, c) for c in candidates]
        done = 0
        for fut in as_completed(futs):
            verified.append(fut.result())
            done += 1
            if done % 20 == 0 or done == len(futs):
                ok_n = sum(1 for v in verified if v.get("aws_ok"))
                print(f"  Verifikasi AWS+B13: {done}/{len(futs)} (ok={ok_n}, {time.time() - t0:.1f}s)", flush=True)
    verified.sort(key=lambda r: (r["date"], r["region"]))
    return frame, verified


def bentuk_split_terkunci(verified: List[Dict[str, Any]]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Membentuk uji_v1.json (50) dan latih_val_v1.json (75) dari kandidat AWS+B13 terverifikasi."""
    rng = random.Random(SEED_TETAP)
    ok = [r for r in verified if r.get("aws_ok")]

    # Tentukan ekspektasi awal (bukan label akhir!) hanya untuk stratifikasi sebelum anotasi
    for r in ok:
        if r["firms_bin"] in ("tinggi",) or (r["firms_bin"] == "rendah" and (r["firms_24h"] or 0) >= 10):
            r["harapan_awal"] = "positif_diharapkan"
        elif r["firms_bin"] == "nol" and r["b13_awan_kat"] in ("awan_dingin", "awan_hangat"):
            r["harapan_awal"] = "negatif_berawan_diharapkan"
        elif r["firms_bin"] == "nol":
            r["harapan_awal"] = "negatif_bersih_diharapkan"
        else:
            r["harapan_awal"] = "eksploratif_belum_pasti"

    pos_riau = [r for r in ok if r["harapan_awal"] == "positif_diharapkan" and r["region"] == "riau"]
    pos_kt = [r for r in ok if r["harapan_awal"] == "positif_diharapkan" and r["region"] == "kalteng"]
    neg_riau = [r for r in ok if r["harapan_awal"] == "negatif_berawan_diharapkan" and r["region"] == "riau"]
    neg_kt = [r for r in ok if r["harapan_awal"] == "negatif_berawan_diharapkan" and r["region"] == "kalteng"]
    lain = [r for r in ok if r["harapan_awal"] not in ("positif_diharapkan", "negatif_berawan_diharapkan")]

    for lst in (pos_riau, pos_kt, neg_riau, neg_kt, lain):
        rng.shuffle(lst)

    def _take(lst: List[Dict[str, Any]], n: int, dest: List[Dict[str, Any]]) -> None:
        taken = lst[:n]
        del lst[:n]
        dest.extend(taken)

    # UJI = 50: 30 pos-diharapkan (10 Riau + 20 Kalteng) + 20 neg-berawan-diharapkan (6 Riau + 14 Kalteng) => 16 Riau!
    uji: List[Dict[str, Any]] = []
    _take(pos_riau, 10, uji)
    _take(pos_kt, 20, uji)
    _take(neg_riau, 6, uji)
    _take(neg_kt, 14, uji)
    if len(uji) < 50:
        sisa_pos = pos_riau + pos_kt
        _take(sisa_pos, min(30 - sum(1 for r in uji if r["harapan_awal"] == "positif_diharapkan"), len(sisa_pos)), uji)
        sisa_neg = neg_riau + neg_kt
        _take(sisa_neg, min(50 - len(uji), len(sisa_neg)), uji)
    assert len(uji) == 50, f"Gagal memenuhi 50 adegan uji, dapat {len(uji)}"

    # Tandai 10 adegan anotasi ganda seimbang (4 Riau [2 pos, 2 neg] + 6 Kalteng [4 pos, 2 neg])
    for r in uji:
        r["anotasi_ganda"] = False
    ganda_picked = 0
    for reg, har, want in [("riau", "positif_diharapkan", 2), ("riau", "negatif_berawan_diharapkan", 2),
                           ("kalteng", "positif_diharapkan", 4), ("kalteng", "negatif_berawan_diharapkan", 2)]:
        sub = [r for r in uji if r["region"] == reg and r["harapan_awal"] == har and not r["anotasi_ganda"]]
        rng.shuffle(sub)
        for x in sub[:want]:
            x["anotasi_ganda"] = True
            ganda_picked += 1
    assert ganda_picked == 10, f"Anotasi ganda={ganda_picked} != 10"

    # LATIH_VAL = 75 dari sisa (prioritaskan pos + neg berawan + seluruh eksplor 2026)
    sisa = pos_riau + pos_kt + neg_riau + neg_kt + lain
    rng.shuffle(sisa)
    latih_val = sisa[:75]

    # Urutkan deterministik
    uji.sort(key=lambda r: (r["date"], r["region"]))
    latih_val.sort(key=lambda r: (r["date"], r["region"]))

    # Verifikasi ketat tanpa kebocoran
    u_dates = [r["date"] for r in uji]
    lv_dates = [r["date"] for r in latih_val]
    assert set(u_dates).isdisjoint(lv_dates), "Bocor tanggal uji vs latih_val!"
    assert set(u_dates).isdisjoint(G1_G2_DATES), "Bocor G1/G2 ke uji!"
    assert set(lv_dates).isdisjoint(G1_G2_DATES), "Bocor G1/G2 ke latih_val!"
    min_gap, pair = cek_jarak_min_lintas(u_dates, lv_dates)
    assert min_gap >= MIN_BUFFER_HARI, f"Jarak minimum antar-split {min_gap} < {MIN_BUFFER_HARI}!"
    min_g1g2_u, _ = cek_jarak_min_lintas(u_dates, G1_G2_DATES)
    min_g1g2_lv, _ = cek_jarak_min_lintas(lv_dates, G1_G2_DATES)
    assert min_g1g2_u >= MIN_BUFFER_HARI and min_g1g2_lv >= MIN_BUFFER_HARI

    def _fmt_entry(r: Dict[str, Any]) -> Dict[str, Any]:
        sid = f"{r['region']}_{r['date']}_{r['key_time_utc']}"
        hh = int(r["key_time_utc"][:2])
        ctx = [f"{hh-1:02d}20", f"{hh-1:02d}30", f"{hh-1:02d}50"] if r["key_time_utc"] == "0300" else [
            f"{hh-1:02d}20", f"{hh-1:02d}30", f"{hh-1:02d}50"
        ]
        # Hindari 0240 housekeeping untuk seluruh slot (0220/0230/0250 sudah aman)
        return {
            "scene_id": sid,
            "region": r["region"],
            "date": r["date"],
            "key_time_utc": r["key_time_utc"],
            "context_times_utc": ctx,
            "sat": r["sat"],
            "multi_seg": bool(r.get("multi_seg", True)),
            "year": r["year"],
            "season": r["season"],
            "hour_bin": r["hour_bin"],
            "sza_deg": r["sza_deg"],
            "glint_deg": r["glint_deg"],
            "glint_risiko": bool(r["glint_risiko"]),
            "firms_24h": r["firms_24h"],
            "firms_bin": r["firms_bin"],
            "b13_tb_median_k": r.get("b13_tb_median_k"),
            "b13_f_cold": r.get("b13_f_cold"),
            "b13_f_warm_265_285": r.get("b13_f_warm_265_285"),
            "b13_awan_kat": r.get("b13_awan_kat"),
            "harapan_awal": r["harapan_awal"],
            "status_label": "belum_dianotasi",
            "anotasi_ganda": bool(r.get("anotasi_ganda", False)),
        }

    uji_obj = {
        "nama": "uji_v1",
        "versi": "v1.0",
        "terkunci": True,
        "tanggal_kunci": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "seed": SEED_TETAP,
        "min_buffer_hari": MIN_BUFFER_HARI,
        "min_jarak_aktual_ke_latih_val_hari": min_gap,
        "pasangan_terdekat_ke_latih_val": list(pair) if pair else None,
        "min_jarak_ke_g1g2_hari": min_g1g2_u,
        "peringatan": "TERKUNCI. Jangan dibuka untuk pelatihan, pemilihan fitur, atau penyetelan ambang. Hanya untuk quicklook blind dan evaluasi satu kali.",
        "jumlah_adegan": len(uji),
        "jumlah_anotasi_ganda": sum(1 for r in uji if r["anotasi_ganda"]),
        "adegan": [_fmt_entry(r) for r in uji],
    }
    lv_obj = {
        "nama": "latih_val_v1",
        "versi": "v1.0",
        "terkunci": True,
        "tanggal_kunci": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "seed": SEED_TETAP,
        "min_buffer_hari": MIN_BUFFER_HARI,
        "min_jarak_aktual_ke_uji_hari": min_gap,
        "pasangan_terdekat_ke_uji": list(pair) if pair else None,
        "min_jarak_ke_g1g2_hari": min_g1g2_lv,
        "jumlah_adegan": len(latih_val),
        "adegan": [_fmt_entry(r) for r in latih_val],
    }
    return uji_obj, lv_obj


def sha256_berkas(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def ringkas_strata(entries: List[Dict[str, Any]]) -> Dict[str, Any]:
    return {
        "n": len(entries),
        "region": dict(Counter(e["region"] for e in entries)),
        "season": dict(Counter(e["season"] for e in entries)),
        "hour_bin": dict(Counter(e["hour_bin"] for e in entries)),
        "year": dict(sorted(Counter(str(e["year"]) for e in entries).items())),
        "firms_bin": dict(Counter(e["firms_bin"] for e in entries)),
        "b13_awan_kat": dict(Counter(e.get("b13_awan_kat") for e in entries)),
        "harapan_awal": dict(Counter(e.get("harapan_awal") for e in entries)),
        "glint_risiko_true": sum(1 for e in entries if e.get("glint_risiko")),
        "anotasi_ganda_true": sum(1 for e in entries if e.get("anotasi_ganda")),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Bangun kerangka sampel S1 & pemisahan terkunci.")
    parser.add_argument("--skip-aws", action="store_true")
    parser.add_argument("--max-workers", type=int, default=10)
    args = parser.parse_args()

    LOCAL_OUT.mkdir(parents=True, exist_ok=True)
    SPLIT_DIR.mkdir(parents=True, exist_ok=True)

    counts, ranges = muat_firms_harian()
    print("Cakupan cache FIRMS lokal:", ranges, flush=True)
    frame, verified = bangun_kerangka_dan_kandidat(counts, skip_aws=args.skip_aws, max_workers=args.max_workers)

    # Simpan kerangka penuh ke D:\upwind_data\laporan_lokal\segmentasi_s1\
    f_csv = LOCAL_OUT / "kerangka_sampel_lengkap.csv"
    with f_csv.open("w", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, fieldnames=list(frame[0].keys()))
        wr.writeheader()
        wr.writerows(frame)
    v_json = LOCAL_OUT / "kandidat_terverifikasi_aws_b13.json"
    v_json.write_text(json.dumps(verified, indent=2, ensure_ascii=False), encoding="utf-8")

    # Statistik kerangka penuh
    frame_ok = [r for r in frame if not r["excl_g1g2_buffer7"]]
    frame_summary = {
        "total_slots": len(frame),
        "eligible_after_g1g2_buf7": len(frame_ok),
        "excluded_g1g2_exact_dates": G1_G2_DATES,
        "excluded_slots_exact": sum(1 for r in frame if r["excl_g1g2_exact"]),
        "excluded_slots_buf7": sum(1 for r in frame if r["excl_g1g2_buffer7"]),
        "firms_cache_ranges": ranges,
        "frame_eligible_by_region": dict(Counter(r["region"] for r in frame_ok)),
        "frame_eligible_by_season": dict(Counter(r["season"] for r in frame_ok)),
        "frame_eligible_by_hour_bin": dict(Counter(r["hour_bin"] for r in frame_ok)),
        "frame_eligible_by_firms_bin": dict(Counter(r["firms_bin"] for r in frame_ok)),
        "frame_eligible_by_year": dict(sorted(Counter(str(r["year"]) for r in frame_ok).items())),
        "kandidat_total": len(verified),
        "kandidat_aws_ok": sum(1 for r in verified if r.get("aws_ok")),
    }
    if args.skip_aws:
        (LOCAL_OUT / "ringkasan_kerangka_tanpa_aws.json").write_text(
            json.dumps(frame_summary, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        print("Mode --skip-aws selesai.")
        return

    uji_obj, lv_obj = bentuk_split_terkunci(verified)
    p_uji = SPLIT_DIR / "uji_v1.json"
    p_lv = SPLIT_DIR / "latih_val_v1.json"
    p_uji.write_text(json.dumps(uji_obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    p_lv.write_text(json.dumps(lv_obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    h_uji = sha256_berkas(p_uji)
    h_lv = sha256_berkas(p_lv)
    summary = {
        "frame": frame_summary,
        "uji_v1_sha256": h_uji,
        "latih_val_v1_sha256": h_lv,
        "min_gap_uji_vs_latih_val_days": uji_obj["min_jarak_aktual_ke_latih_val_hari"],
        "pasangan_terdekat": uji_obj["pasangan_terdekat_ke_latih_val"],
        "min_gap_uji_vs_g1g2_days": uji_obj["min_jarak_ke_g1g2_hari"],
        "min_gap_latih_val_vs_g1g2_days": lv_obj["min_jarak_ke_g1g2_hari"],
        "strata_uji_v1": ringkas_strata(uji_obj["adegan"]),
        "strata_latih_val_v1": ringkas_strata(lv_obj["adegan"]),
    }
    (LOCAL_OUT / "ringkasan_split_s1.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
