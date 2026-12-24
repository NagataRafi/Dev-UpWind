# -*- coding: utf-8 -*-
"""
Modul Inti Indeks Kerawanan Api (Eksperimental, Berbasis Aturan, Tanpa Deep Learning).

Prinsip utama:
1. Satu sumber konfigurasi: semua ambang, bobot, ukuran grid, jendela hari,
   ambang hujan berarti, normalisasi, dan ambang kelas dibaca dari
   `config/kerawanan.json`.
2. Anti-kebocoran waktu:
   - Tanggal terbit `t` (UTC), tanggal target `d = t + h` (`h` dalam `horizon_hari`).
   - Fitur riwayat hotspot 30 hari (sel + 8 tetangga) hanya memakai tanggal `< t` (UTC).
   - Semua fungsi fitting (normalisasi, ambang kelas, klimatologi B2, pemetaan kuantil)
     menolak tanggal `>= uji_mulai` dengan `ValueError`.
3. Data komponen hilang direpresentasikan sebagai `None` (`tidak_ada_data`),
   BUKAN nol; sel dengan komponen hilang tidak dihitung indeks maupun kelasnya.
4. Tidak mencetak atau menyimpan `FIRMS_MAP_KEY` maupun isi berkas kredensial CDS.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import os
import tempfile
import time
import urllib.request
import zipfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

import numpy as np

from pipeline.config import DATA_ROOT, get_firms_map_key
from tools.uji_api.uji_api import samarkan_kunci

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG_PATH = REPO_ROOT / "config" / "kerawanan.json"

KOMPONEN_URUTAN: Tuple[str, ...] = (
    "defisit_hujan",
    "cdd",
    "kekeringan_tanah",
    "suhu_maks",
    "riwayat_hotspot",
)

KOMPONEN_MENTAH_MAP: Dict[str, Tuple[str, bool]] = {
    # nama_komponen_norm -> (kunci_komponen_mentah, dibalik_saat_norm)
    "defisit_hujan": ("hujan_14h_mm", True),
    "cdd": ("cdd_hari", False),
    "kekeringan_tanah": ("soil_moisture_0_7cm_m3m3", True),
    "suhu_maks": ("suhu_maks_c", False),
    "riwayat_hotspot": ("hotspot_30h_log1p", False),
}

_CONF_NORMALIZE = {
    "l": "low",
    "low": "low",
    "n": "nominal",
    "nominal": "nominal",
    "h": "high",
    "high": "high",
}


def muat_konfigurasi_kerawanan(path: Path = DEFAULT_CONFIG_PATH) -> Dict[str, Any]:
    """Membaca berkas konfigurasi tunggal kerawanan JSON."""
    cfg_path = Path(path)
    if not cfg_path.exists():
        raise FileNotFoundError(f"Konfigurasi kerawanan tidak ditemukan: {cfg_path}")
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    if not isinstance(cfg, dict) or "schema_version" not in cfg or "config_version" not in cfg:
        raise ValueError(f"Format konfigurasi kerawanan tidak valid: {cfg_path}")
    return cfg


def hitung_sha256_konfigurasi(path: Path = DEFAULT_CONFIG_PATH) -> str:
    """Menghitung hash SHA-256 isi mentah berkas konfigurasi tunggal."""
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _parse_date(val: Any) -> date:
    if isinstance(val, datetime):
        return val.date()
    if isinstance(val, date):
        return val
    s = str(val).strip()
    return date.fromisoformat(s[:10])


def _tolak_tanggal_uji(
    tanggal_list: Iterable[Any],
    cfg: Mapping[str, Any],
    konteks: str,
) -> None:
    """Melempar ValueError bila ada tanggal >= uji_mulai masuk ke langkah fitting."""
    uji_mulai = _parse_date(cfg["pembagian_periode"]["uji_mulai"])
    awal_mulai = _parse_date(cfg["pembagian_periode"]["awal_mulai"])
    awal_akhir = _parse_date(cfg["pembagian_periode"]["awal_akhir"])
    for raw_d in tanggal_list:
        d = _parse_date(raw_d)
        if d >= uji_mulai:
            raise ValueError(
                f"Kebocoran periode uji ditolak pada {konteks}: "
                f"tanggal {d.isoformat()} >= uji_mulai ({uji_mulai.isoformat()})."
            )
        if d < awal_mulai or d > awal_akhir:
            raise ValueError(
                f"Tanggal di luar periode awal ditolak pada {konteks}: "
                f"{d.isoformat()} di luar [{awal_mulai.isoformat()}, {awal_akhir.isoformat()}]."
            )


def bangun_grid_sel(cfg: Mapping[str, Any], wilayah: str) -> Dict[str, Any]:
    """
    Membangun daftar sel grid teratur berdasarkan `config/kerawanan.json`.
    Pusat sel tepat pada kelipatan `resolusi_deg` (selaras titik grid ERA5 0,25 deg).
    """
    grid_cfg = cfg["grid"]
    res = float(grid_cfg["resolusi_deg"])
    w_cfg = grid_cfg["wilayah"][wilayah]
    lat_min = float(w_cfg["lat_min"])
    lat_max = float(w_cfg["lat_max"])
    lon_min = float(w_cfg["lon_min"])
    lon_max = float(w_cfg["lon_max"])

    n_lat = int(round((lat_max - lat_min) / res)) + 1
    n_lon = int(round((lon_max - lon_min) / res)) + 1
    lats = [round(lat_min + i * res, 6) for i in range(n_lat)]
    lons = [round(lon_min + j * res, 6) for j in range(n_lon)]

    sel_list: List[Dict[str, Any]] = []
    for i, lat in enumerate(lats):
        for j, lon in enumerate(lons):
            sel_list.append(
                {
                    "cell_id": f"r{i:02d}_c{j:02d}",
                    "row": i,
                    "col": j,
                    "lat": lat,
                    "lon": lon,
                }
            )

    bbox = [
        round(lon_min - 0.5 * res, 6),
        round(lat_min - 0.5 * res, 6),
        round(lon_max + 0.5 * res, 6),
        round(lat_max + 0.5 * res, 6),
    ]
    return {
        "wilayah": wilayah,
        "label_tampilan": w_cfg.get("label_tampilan", wilayah),
        "resolusi_deg": res,
        "lat_min": lat_min,
        "lat_max": lat_max,
        "lon_min": lon_min,
        "lon_max": lon_max,
        "n_lat": n_lat,
        "n_lon": n_lon,
        "lats": lats,
        "lons": lons,
        "bbox": bbox,
        "sel": sel_list,
    }


def normalisasi_confidence_viirs(raw_conf: Any) -> str:
    """Menormalisasi nilai confidence VIIRS ke 'low', 'nominal', atau 'high'."""
    kode = str(raw_conf or "").strip().lower()
    return _CONF_NORMALIZE.get(kode, kode)


def saring_confidence_viirs(
    hotspots: Sequence[Mapping[str, Any]],
    confidence_lolos: Sequence[str],
) -> List[Dict[str, Any]]:
    """Menyaring daftar hotspot hanya pada tingkat confidence yang diizinkan di config."""
    izinkan = {normalisasi_confidence_viirs(c) for c in confidence_lolos}
    hasil: List[Dict[str, Any]] = []
    for hp in hotspots:
        conf = normalisasi_confidence_viirs(hp.get("confidence"))
        if conf in izinkan:
            d = dict(hp)
            d["confidence"] = conf
            hasil.append(d)
    return hasil


def _titik_ke_indeks_sel(lat: float, lon: float, grid_info: Mapping[str, Any]) -> Optional[Tuple[int, int]]:
    res = float(grid_info["resolusi_deg"])
    lat_min = float(grid_info["lat_min"])
    lon_min = float(grid_info["lon_min"])
    n_lat = int(grid_info["n_lat"])
    n_lon = int(grid_info["n_lon"])
    r = int(math.floor((lat - (lat_min - 0.5 * res)) / res))
    c = int(math.floor((lon - (lon_min - 0.5 * res)) / res))
    if 0 <= r < n_lat and 0 <= c < n_lon:
        return r, c
    return None


def agregasi_hotspot_harian_ke_grid(
    hotspots: Sequence[Mapping[str, Any]],
    grid_info: Mapping[str, Any],
    confidence_lolos: Sequence[str],
    tanggal_valid: Optional[Iterable[str]] = None,
) -> Dict[str, np.ndarray]:
    """
    Mengagregasi hotspot VIIRS tersaring ke grid biner/cacah harian UTC.
    Mengembalikan dict `YYYY-MM-DD -> np.ndarray(n_lat, n_lon)` berisi cacah hotspot.
    """
    n_lat = int(grid_info["n_lat"])
    n_lon = int(grid_info["n_lon"])
    peta: Dict[str, np.ndarray] = {}
    if tanggal_valid is not None:
        for t in tanggal_valid:
            peta[_parse_date(t).isoformat()] = np.zeros((n_lat, n_lon), dtype=np.int32)

    tersaring = saring_confidence_viirs(hotspots, confidence_lolos)
    for hp in tersaring:
        raw_date = hp.get("acq_date") or hp.get("time_utc")
        if not raw_date:
            continue
        tgl = _parse_date(raw_date).isoformat()
        try:
            lat = float(hp.get("lat") if hp.get("lat") is not None else hp["latitude"])
            lon = float(hp.get("lon") if hp.get("lon") is not None else hp["longitude"])
        except (KeyError, TypeError, ValueError):
            continue
        idx = _titik_ke_indeks_sel(lat, lon, grid_info)
        if idx is None:
            continue
        if tgl not in peta:
            peta[tgl] = np.zeros((n_lat, n_lon), dtype=np.int32)
        peta[tgl][idx[0], idx[1]] += 1
    return peta


def hitung_riwayat_hotspot_30h(
    hotspot_grid_harian: Mapping[str, Optional[np.ndarray]],
    tanggal_terbit: Any,
    jendela_hari: int = 30,
    shape: Optional[Tuple[int, int]] = None,
) -> np.ndarray:
    """
    Menghitung jumlah hotspot pada sel + 8 tetangga dalam jendela STRICT `[t - jendela_hari, t - 1]`.
    Tanggal `>= t` TIDAK PERNAH diakses (aturan anti-kebocoran).
    Bila ada satu saja hari di `[t - jendela_hari, t - 1]` yang tidak ada di `hotspot_grid_harian`
    atau bernilai `None`, seluruh matriks dikembalikan sebagai `NaN` (`tidak_ada_data`).
    """
    t = _parse_date(tanggal_terbit)
    if shape is None:
        for arr in hotspot_grid_harian.values():
            if arr is not None:
                shape = tuple(arr.shape)
                break
    if shape is None:
        raise ValueError("Shape grid tidak dapat ditentukan dari hotspot_grid_harian kosong.")

    total = np.zeros(shape, dtype=np.float64)
    for delta in range(1, int(jendela_hari) + 1):
        d_str = (t - timedelta(days=delta)).isoformat()
        if d_str not in hotspot_grid_harian or hotspot_grid_harian[d_str] is None:
            return np.full(shape, np.nan, dtype=np.float64)
        arr = np.asarray(hotspot_grid_harian[d_str], dtype=np.float64)
        if np.any(~np.isfinite(arr)):
            total = np.where(np.isfinite(arr) & np.isfinite(total), total + arr, np.nan)
        else:
            total += arr

    # Konvolusi kotak 3x3 (sel + 8 tetangga) dengan penjagaan NaN
    n_lat, n_lon = shape
    hasil = np.full(shape, np.nan, dtype=np.float64)
    for r in range(n_lat):
        r0, r1 = max(0, r - 1), min(n_lat, r + 2)
        for c in range(n_lon):
            c0, c1 = max(0, c - 1), min(n_lon, c + 2)
            blok = total[r0:r1, c0:c1]
            if np.any(~np.isfinite(blok)):
                hasil[r, c] = np.nan
            else:
                hasil[r, c] = float(np.sum(blok))
    return hasil


def agregasi_jam_ke_harian_utc(
    times_iso_utc: Sequence[str],
    precip_mm: Sequence[Optional[float]],
    temp_c: Sequence[Optional[float]],
    sm_m3m3: Sequence[Optional[float]],
    cfg: Mapping[str, Any],
) -> Dict[str, Dict[str, Optional[float]]]:
    """
    Mengagregasi deret waktu per jam (UTC) menjadi nilai harian UTC yang konsisten
    antara CDS ERA5, Open-Meteo Archive, Historical Forecast, dan Forecast API:
    - hujan: jumlah harian (mm), mensyaratkan `min_jam_hujan_valid` jam valid.
    - suhu maksimum: nilai maks harian (C), mensyaratkan `min_jam_suhu_valid`.
    - kelembapan tanah: rata-rata harian (m3/m3), mensyaratkan `min_jam_soil_moisture_valid`.
    """
    j = cfg["jendela"]
    min_p = int(j["min_jam_hujan_valid"])
    min_t = int(j["min_jam_suhu_valid"])
    min_s = int(j["min_jam_soil_moisture_valid"])
    amb_sm_air = float(cfg.get("ambang_sm_air_m3m3", 0.0))

    bucket_p: Dict[str, List[float]] = {}
    bucket_t: Dict[str, List[float]] = {}
    bucket_s: Dict[str, List[float]] = {}
    semua_tgl: set = set()

    for idx, ts in enumerate(times_iso_utc):
        tgl = _parse_date(ts).isoformat()
        semua_tgl.add(tgl)
        pv = precip_mm[idx] if idx < len(precip_mm) else None
        tv = temp_c[idx] if idx < len(temp_c) else None
        sv = sm_m3m3[idx] if idx < len(sm_m3m3) else None
        if pv is not None and math.isfinite(float(pv)):
            bucket_p.setdefault(tgl, []).append(float(pv))
        if tv is not None and math.isfinite(float(tv)):
            bucket_t.setdefault(tgl, []).append(float(tv))
        if sv is not None and math.isfinite(float(sv)):
            bucket_s.setdefault(tgl, []).append(float(sv))

    out: Dict[str, Dict[str, Optional[float]]] = {}
    for tgl in sorted(semua_tgl):
        lp = bucket_p.get(tgl, [])
        lt = bucket_t.get(tgl, [])
        ls = bucket_s.get(tgl, [])
        sm_val = float(sum(ls) / len(ls)) if len(ls) >= min_s else None
        if sm_val is not None and amb_sm_air > 0.0 and sm_val < amb_sm_air:
            sm_val = None
        out[tgl] = {
            "precip_sum_mm": float(sum(lp)) if len(lp) >= min_p else None,
            "tmax_c": float(max(lt)) if len(lt) >= min_t else None,
            "sm_mean_m3m3": sm_val,
        }
    return out


def hitung_defisit_dan_cdd(
    precip_harian: Mapping[str, Optional[float]],
    tanggal_target: Any,
    cfg: Mapping[str, Any],
) -> Tuple[Optional[float], Optional[int]]:
    """
    Menghitung total hujan 14 hari (mm) dan hari berturut-turut tanpa hujan berarti (CDD)
    yang berakhir pada `tanggal_target` (`d = t + h`), merangkai `< t` dan `>= t..t+h`.

    Bila ada hari hilang (`None` / tidak ada di map) pada jendela 14 hari hujan,
    `hujan_14h_mm` bernilai `None` (bukan 0). Untuk CDD, bila hari hujan berarti ditemukan
    sebelum celah data hilang, dikembalikan jumlah hari kering sampai sebelum hujan itu;
    bila celah data hilang ditemui lebih dulu, dikembalikan `None`.
    """
    d = _parse_date(tanggal_target)
    j_hujan = int(cfg["jendela"]["hujan_defisit_hari"])
    j_cdd = int(cfg["jendela"]["cdd_maks_hari"])
    ambang_hujan = float(cfg["ambang_hujan_berarti_mm"])

    hujan_vals: List[float] = []
    hujan_lengkap = True
    for k in range(j_hujan):
        dk = (d - timedelta(days=k)).isoformat()
        v = precip_harian.get(dk)
        if v is None or not math.isfinite(float(v)):
            hujan_lengkap = False
            break
        hujan_vals.append(float(v))
    total_hujan = float(sum(hujan_vals)) if hujan_lengkap else None

    cdd: Optional[int] = 0
    for k in range(j_cdd):
        dk = (d - timedelta(days=k)).isoformat()
        v = precip_harian.get(dk)
        if v is None or not math.isfinite(float(v)):
            cdd = None
            break
        if float(v) >= ambang_hujan:
            break
        cdd += 1
    return total_hujan, cdd


def hitung_parameter_normalisasi(
    baris_awal: Sequence[Mapping[str, Any]],
    cfg: Mapping[str, Any],
) -> Dict[str, Dict[str, float]]:
    """
    Menghitung parameter normalisasi `p01` dan `p99` HANYA dari periode awal.
    Melempar `ValueError` bila terdapat baris dengan tanggal `>= uji_mulai`
    atau di luar `[awal_mulai, awal_akhir]`.
    """
    _tolak_tanggal_uji(
        [b["tanggal_target"] for b in baris_awal] + [b.get("tanggal_terbit", b["tanggal_target"]) for b in baris_awal],
        cfg,
        konteks="hitung_parameter_normalisasi",
    )
    q_low = float(cfg["normalisasi"]["kuantil_bawah"])
    q_high = float(cfg["normalisasi"]["kuantil_atas"])

    params: Dict[str, Dict[str, float]] = {}
    for _, (kunci_mentah, _) in KOMPONEN_MENTAH_MAP.items():
        vals = [
            float(b["komponen_mentah"][kunci_mentah])
            for b in baris_awal
            if b["komponen_mentah"].get(kunci_mentah) is not None
            and math.isfinite(float(b["komponen_mentah"][kunci_mentah]))
        ]
        if not vals:
            raise ValueError(f"Tidak ada nilai valid periode awal untuk komponen {kunci_mentah}.")
        arr = np.asarray(vals, dtype=np.float64)
        p_low = float(np.quantile(arr, q_low))
        p_high = float(np.quantile(arr, q_high))
        params[kunci_mentah] = {
            "p_low": round(p_low, 6),
            "p_high": round(p_high, 6),
            "n_valid": int(arr.size),
        }
    return params


def normalisasi_satu_nilai(
    nilai: Optional[float],
    p_low: float,
    p_high: float,
    balik: bool,
) -> Optional[float]:
    """Menormalisasi satu nilai dengan rentang [p_low, p_high] terklip ke [0, 1]."""
    if nilai is None:
        return None
    v = float(nilai)
    if not math.isfinite(v):
        return None
    span = float(p_high) - float(p_low)
    if span <= 0.0:
        return 0.0
    x = (float(p_high) - v) / span if balik else (v - float(p_low)) / span
    return float(max(0.0, min(1.0, x)))


def normalisasi_komponen(
    komponen_mentah: Mapping[str, Optional[float]],
    norm_params: Mapping[str, Mapping[str, float]],
) -> Dict[str, Optional[float]]:
    """Menormalisasi kelima komponen; nilai hilang tetap `None` (bukan 0)."""
    mentah = dict(komponen_mentah)
    if "hotspot_30h_log1p" not in mentah and mentah.get("hotspot_30h_3x3") is not None:
        hp = float(mentah["hotspot_30h_3x3"])
        mentah["hotspot_30h_log1p"] = math.log1p(hp) if math.isfinite(hp) and hp >= 0.0 else None

    hasil: Dict[str, Optional[float]] = {}
    for nama_norm in KOMPONEN_URUTAN:
        kunci_mentah, balik = KOMPONEN_MENTAH_MAP[nama_norm]
        p = norm_params[kunci_mentah]
        hasil[nama_norm] = normalisasi_satu_nilai(
            mentah.get(kunci_mentah),
            float(p["p_low"]),
            float(p["p_high"]),
            balik=balik,
        )
    return hasil


def hitung_skor_gabungan(
    komponen_norm: Mapping[str, Optional[float]],
    bobot: Mapping[str, float],
    komponen_aktif: Optional[Sequence[str]] = None,
) -> Optional[float]:
    """
    Menghitung rata-rata berbobot dari komponen aktif (dipakai untuk B3 dan ablasi).
    Jika salah satu komponen aktif bernilai `None`, mengembalikan `None` (tidak diisi 0).
    """
    kunci_aktif = list(komponen_aktif) if komponen_aktif is not None else list(KOMPONEN_URUTAN)
    if not kunci_aktif:
        return None
    total_w = 0.0
    total_val = 0.0
    for k in kunci_aktif:
        v = komponen_norm.get(k)
        if v is None or not math.isfinite(float(v)):
            return None
        w = float(bobot[k])
        total_w += w
        total_val += w * float(v)
    if total_w <= 0.0:
        return None
    return float(total_val / total_w)


def hitung_ambang_kelas(
    indeks_b3_awal: Sequence[Optional[float]],
    tanggal_awal: Sequence[Any],
    cfg: Mapping[str, Any],
) -> Dict[str, float]:
    """
    Menetapkan ambang kelas `sedang_min` dan `tinggi_min` dari kuantil B3 periode awal.
    Menolak tanggal di luar periode awal / di periode uji dengan `ValueError`.
    """
    _tolak_tanggal_uji(tanggal_awal, cfg, konteks="hitung_ambang_kelas")
    valid = [float(v) for v in indeks_b3_awal if v is not None and math.isfinite(float(v))]
    if not valid:
        raise ValueError("Tidak ada nilai indeks B3 valid pada periode awal.")
    arr = np.asarray(valid, dtype=np.float64)
    qs = float(cfg["kelas"]["kuantil_sedang"])
    qt = float(cfg["kelas"]["kuantil_tinggi"])
    return {
        "sedang_min": round(float(np.quantile(arr, qs)), 6),
        "tinggi_min": round(float(np.quantile(arr, qt)), 6),
    }


def tetapkan_kelas(
    indeks: Optional[float],
    ambang_kelas: Mapping[str, float],
) -> Optional[str]:
    """Mengelompokkan indeks ke rendah/sedang/tinggi; `None` tetap `None`."""
    if indeks is None or not math.isfinite(float(indeks)):
        return None
    v = float(indeks)
    if v >= float(ambang_kelas["tinggi_min"]):
        return "tinggi"
    if v >= float(ambang_kelas["sedang_min"]):
        return "sedang"
    return "rendah"


def hitung_klimatologi_b2(
    baris_awal: Sequence[Mapping[str, Any]],
    cfg: Mapping[str, Any],
) -> Dict[str, float]:
    """
    Menghitung frekuensi hotspot historis `P(y=1 | wilayah, cell_id, bulan)`
    HANYA dari periode awal. Menolak tanggal di periode uji.
    """
    _tolak_tanggal_uji([b["tanggal_target"] for b in baris_awal], cfg, konteks="hitung_klimatologi_b2")
    cacah_pos: Dict[str, int] = {}
    cacah_tot: Dict[str, int] = {}
    for b in baris_awal:
        y = b.get("label")
        if y is None:
            continue
        bulan = _parse_date(b["tanggal_target"]).month
        kunci = f"{b['wilayah']}|{b['cell_id']}|{bulan:02d}"
        cacah_tot[kunci] = cacah_tot.get(kunci, 0) + 1
        cacah_pos[kunci] = cacah_pos.get(kunci, 0) + int(bool(y))
    return {k: float(cacah_pos[k] / cacah_tot[k]) for k in sorted(cacah_tot) if cacah_tot[k] > 0}


def pelajari_pemetaan_kuantil(
    nilai_sumber: Sequence[float],
    nilai_acuan: Sequence[float],
    tanggal_list: Sequence[Any],
    cfg: Mapping[str, Any],
    jumlah_simpul: int = 21,
) -> Dict[str, List[float]]:
    """
    Mempelajari pemetaan kuantil monoton dari sumber operasional ke skala acuan ERA5.
    Dibatasi hanya pada periode awal (menolak tanggal >= uji_mulai).
    """
    _tolak_tanggal_uji(tanggal_list, cfg, konteks="pelajari_pemetaan_kuantil")
    s_arr = np.asarray([float(x) for x in nilai_sumber if x is not None and math.isfinite(float(x))], dtype=np.float64)
    a_arr = np.asarray([float(x) for x in nilai_acuan if x is not None and math.isfinite(float(x))], dtype=np.float64)
    if s_arr.size < 10 or a_arr.size < 10:
        raise ValueError("Data tidak cukup untuk mempelajari pemetaan kuantil.")
    qs = np.linspace(0.0, 1.0, int(jumlah_simpul))
    return {
        "kuantil": [round(float(q), 4) for q in qs],
        "sumber": [round(float(v), 6) for v in np.quantile(s_arr, qs)],
        "acuan": [round(float(v), 6) for v in np.quantile(a_arr, qs)],
    }


def terapkan_pemetaan_kuantil(nilai: Optional[float], peta: Optional[Mapping[str, Sequence[float]]]) -> Optional[float]:
    """Menerapkan pemetaan kuantil linier sepotong-sepotong tanpa ekstrapolasi (dijepit ke ujung)."""
    hasil, _ = terapkan_pemetaan_kuantil_berpenanda(nilai, peta)
    return hasil


def terapkan_pemetaan_kuantil_berpenanda(
    nilai: Optional[float],
    peta: Optional[Mapping[str, Sequence[float]]],
) -> Tuple[Optional[float], bool]:
    """
    Menerapkan pemetaan kuantil tanpa ekstrapolasi (dijepit ke simpul ujung rentang 2022).
    Mengembalikan `(nilai_terpeta, di_luar_rentang)`.
    """
    if nilai is None or not math.isfinite(float(nilai)):
        return None, False
    if not peta:
        return float(nilai), False
    v = float(nilai)
    sx = np.asarray(peta["sumber"], dtype=np.float64)
    ay = np.asarray(peta["acuan"], dtype=np.float64)
    di_luar = bool(v < float(sx[0]) or v > float(sx[-1]))
    return float(np.interp(v, sx, ay)), di_luar


def _csv_firms_ke_list(text: str, source: str) -> List[Dict[str, Any]]:
    baris: List[Dict[str, Any]] = []
    teks = text.strip()
    if not teks or teks.lower().startswith("<!doctype"):
        return baris
    for row in csv.DictReader(io.StringIO(teks)):
        if not row.get("latitude") or not row.get("longitude"):
            continue
        baris.append(
            {
                "acq_date": str(row.get("acq_date", "")).strip(),
                "acq_time": str(row.get("acq_time", "0000")).strip().zfill(4),
                "lat": float(row["latitude"]),
                "lon": float(row["longitude"]),
                "confidence": normalisasi_confidence_viirs(row.get("confidence")),
                "frp": float(row.get("frp") or 0.0),
                "satellite": str(row.get("satellite", "")).strip(),
                "firms_source": source,
            }
        )
    return baris


def _unduh_satu_rentang_firms(
    source: str,
    bbox_str: str,
    start_str: str,
    days: int,
    key: str,
    opener: Optional[Callable[..., Any]] = None,
) -> str:
    url = f"https://firms.modaps.eosdis.nasa.gov/api/area/csv/{key}/{source}/{bbox_str}/{days}/{start_str}"
    req = urllib.request.Request(url, headers={"User-Agent": "Upwind-Kerawanan/1.0"})
    open_fn = opener or urllib.request.urlopen
    try:
        with open_fn(req, timeout=60) as resp:
            return resp.read().decode("utf-8")
    except Exception as exc:
        raise RuntimeError(f"Gagal unduh FIRMS {source} ({start_str}, {days}h): {samarkan_kunci(str(exc), key)}")


def unduh_firms_rentang_bercache(
    wilayah: str,
    mulai: Any,
    akhir: Any,
    source: str,
    cfg: Mapping[str, Any],
    cache_dir: Optional[Path] = None,
    opener: Optional[Callable[..., Any]] = None,
    jeda_detik: Optional[float] = None,
) -> List[Dict[str, Any]]:
    """
    Mengunduh data FIRMS satu sensor dalam potongan `firms_day_range_arsip` hari (maks 5)
    dengan cache CSV lokal (resumable). Kunci dibaca dari `pipeline.config.get_firms_map_key()`.
    """
    d_mulai = _parse_date(mulai)
    d_akhir = _parse_date(akhir)
    if d_akhir < d_mulai:
        return []

    bbox_firms = cfg["grid"]["wilayah"][wilayah]["bbox_firms"]
    bbox_str = ",".join(str(x) for x in bbox_firms)
    step = max(1, min(5, int(cfg["api"].get("firms_day_range_arsip", 5))))
    jeda = float(cfg["api"].get("firms_jeda_request_detik", 0.2) if jeda_detik is None else jeda_detik)
    base_cache = Path(cache_dir) if cache_dir else (Path(DATA_ROOT) / cfg["cache_subdir"] / "firms" / source / wilayah)
    base_cache.mkdir(parents=True, exist_ok=True)

    key = ""
    hasil: List[Dict[str, Any]] = []
    cur = d_mulai
    while cur <= d_akhir:
        days = min(step, (d_akhir - cur).days + 1)
        start_s = cur.isoformat()
        fp = base_cache / f"{wilayah}_{source}_{start_s}_{days}d.csv"
        if fp.exists():
            teks = fp.read_text(encoding="utf-8")
        else:
            if not key:
                key = get_firms_map_key()
            if not key:
                raise RuntimeError("FIRMS_MAP_KEY tidak tersedia melalui pipeline.config.get_firms_map_key().")
            teks = _unduh_satu_rentang_firms(source, bbox_str, start_s, days, key, opener=opener)
            fp.write_text(teks, encoding="utf-8")
            if jeda > 0:
                time.sleep(jeda)
        hasil.extend(_csv_firms_ke_list(teks, source=source))
        cur += timedelta(days=days)
    return hasil


def ambil_open_meteo_hourly_batch(
    coords: Sequence[Tuple[float, float]],
    url_base: str,
    cfg: Mapping[str, Any],
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    model: Optional[str] = None,
    past_days: Optional[int] = None,
    forecast_days: Optional[int] = None,
    opener: Optional[Callable[..., Any]] = None,
) -> List[Dict[str, Any]]:
    """
    Memanggil endpoint Open-Meteo per jam secara batch (`batch_ukuran_koordinat`)
    dan mengembalikan daftar respons JSON selaras urutan `coords`.
    """
    if not coords:
        return []
    batch_sz = max(1, int(cfg["api"].get("batch_ukuran_koordinat", 50)))
    jeda = float(cfg["api"].get("jeda_request_detik", 0.5))
    vars_hr = ",".join(cfg["api"]["variabel_hourly"])
    open_fn = opener or urllib.request.urlopen

    semua: List[Dict[str, Any]] = []
    for i in range(0, len(coords), batch_sz):
        chunk = coords[i : i + batch_sz]
        lats_s = ",".join(f"{lat:.4f}" for lat, _ in chunk)
        lons_s = ",".join(f"{lon:.4f}" for _, lon in chunk)
        qs = [f"latitude={lats_s}", f"longitude={lons_s}", f"hourly={vars_hr}", "timezone=UTC"]
        if start_date and end_date:
            qs.append(f"start_date={start_date}")
            qs.append(f"end_date={end_date}")
        if past_days is not None:
            qs.append(f"past_days={int(past_days)}")
        if forecast_days is not None:
            qs.append(f"forecast_days={int(forecast_days)}")
        if model:
            qs.append(f"models={model}")
        url = f"{url_base}?{'&'.join(qs)}"
        req = urllib.request.Request(url, headers={"User-Agent": "Upwind-Kerawanan/1.0"})
        with open_fn(req, timeout=90) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        if isinstance(payload, list):
            if len(payload) != len(chunk):
                raise RuntimeError(f"Jumlah respons batch Open-Meteo tidak cocok: {len(payload)} != {len(chunk)}")
            semua.extend(payload)
        else:
            if len(chunk) != 1:
                raise RuntimeError("Respons Open-Meteo tunggal untuk batch multi-koordinat.")
            semua.append(payload)
        if jeda > 0 and i + batch_sz < len(coords):
            time.sleep(jeda)
    return semua


def unduh_cds_era5_bulanan(
    wilayah: str,
    tahun: int,
    bulan_list: Sequence[int],
    cfg: Mapping[str, Any],
    cache_dir: Optional[Path] = None,
    out_file: Optional[Path] = None,
) -> Path:
    """
    Mengunduh ERA5 single-levels per jam dari Copernicus CDS via pustaka `cdsapi`.
    TIDAK membaca atau mencetak `%USERPROFILE%\\.cdsapirc`; pustaka `cdsapi` sendiri yang membacanya.
    """
    try:
        import cdsapi  # type: ignore
    except ImportError as exc:
        raise RuntimeError("Pustaka `cdsapi` belum terpasang. Pasang dengan `pip install cdsapi netCDF4`.") from exc

    w_cfg = cfg["grid"]["wilayah"][wilayah]
    area = [float(w_cfg["lat_max"]), float(w_cfg["lon_min"]), float(w_cfg["lat_min"]), float(w_cfg["lon_max"])]
    base_dir = Path(cache_dir) if cache_dir else (Path(DATA_ROOT) / cfg["cache_subdir"] / "cds_era5")
    base_dir.mkdir(parents=True, exist_ok=True)
    if out_file is None:
        tag_bln = f"{min(bulan_list):02d}" if len(bulan_list) == 1 else f"{min(bulan_list):02d}-{max(bulan_list):02d}"
        out_file = base_dir / f"era5_{wilayah}_{tahun}_{tag_bln}.nc"
    else:
        out_file = Path(out_file)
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
        "area": area,
    }
    tmp_path = out_file.with_suffix(".part")
    client = cdsapi.Client()
    client.retrieve(cfg["api"]["cds_dataset"], req, str(tmp_path))
    tmp_path.replace(out_file)
    return out_file


def _ekstrak_path_netcdf(path: Path, tmp_dir: Path) -> List[Path]:
    """Mendukung berkas .nc langsung maupun .zip CDS yang berisi beberapa .nc."""
    with open(path, "rb") as f:
        magic = f.read(4)
    if magic[:2] == b"PK":
        hasil: List[Path] = []
        with zipfile.ZipFile(path, "r") as zf:
            for member in zf.namelist():
                if member.lower().endswith(".nc"):
                    target = tmp_dir / f"{path.stem}_{Path(member).name}"
                    target.write_bytes(zf.read(member))
                    hasil.append(target)
        if not hasil:
            raise ValueError(f"Arsip ZIP CDS tidak berisi berkas .nc: {path}")
        return hasil
    return [path]


def baca_netcdf_cds_ke_harian(
    paths: Sequence[Path],
    grid_info: Mapping[str, Any],
    cfg: Mapping[str, Any],
) -> Dict[str, Dict[str, Dict[str, Optional[float]]]]:
    """
    Membaca berkas NetCDF ERA5 dari CDS (atau ZIP berisi .nc multi-stream) dan
    mengagregasi ke harian UTC per `cell_id`:
    - `tp` (m) -> `mm` (`* 1000.0`) lalu dijumlahkan per hari UTC.
    - `t2m` (K) -> `C` (`- 273.15`) lalu maksimum per hari UTC.
    - `swvl1` (m3/m3) -> rata-rata per hari UTC.

    Mengembalikan dict `cell_id -> date_str -> {precip_sum_mm, tmax_c, sm_mean_m3m3}`.
    """
    try:
        import netCDF4  # type: ignore
    except ImportError as exc:
        raise RuntimeError("Pustaka `netCDF4` belum terpasang.") from exc

    n_lat = int(grid_info["n_lat"])
    n_lon = int(grid_info["n_lon"])
    target_lats = list(grid_info["lats"])
    target_lons = list(grid_info["lons"])

    # Kumpulkan deret per jam per (date_str) dalam array (n_lat, n_lon)
    # Menggunakan akumulasi sum/count/max agar hemat memori untuk 1 tahun penuh.
    p_sum: Dict[str, np.ndarray] = {}
    p_cnt: Dict[str, np.ndarray] = {}
    t_max: Dict[str, np.ndarray] = {}
    t_cnt: Dict[str, np.ndarray] = {}
    s_sum: Dict[str, np.ndarray] = {}
    s_cnt: Dict[str, np.ndarray] = {}

    var_aliases = {
        "precip": ("tp", "total_precipitation"),
        "temp": ("t2m", "2m_temperature"),
        "sm": ("swvl1", "volumetric_soil_water_layer_1"),
    }

    with tempfile.TemporaryDirectory() as td:
        td_path = Path(td)
        nc_files: List[Path] = []
        for p in paths:
            nc_files.extend(_ekstrak_path_netcdf(Path(p), td_path))

        for nc_fp in nc_files:
            with netCDF4.Dataset(str(nc_fp), mode="r") as ds:
                time_var_name = "valid_time" if "valid_time" in ds.variables else "time"
                t_var = ds.variables[time_var_name]
                dt_vals = netCDF4.num2date(
                    t_var[:],
                    units=t_var.units,
                    calendar=getattr(t_var, "calendar", "standard"),
                )
                lat_name = "latitude" if "latitude" in ds.variables else "lat"
                lon_name = "longitude" if "longitude" in ds.variables else "lon"
                lats = np.asarray(ds.variables[lat_name][:], dtype=np.float64)
                lons = np.asarray(ds.variables[lon_name][:], dtype=np.float64)

                row_map: List[int] = []
                for tlat in target_lats:
                    d_arr = np.abs(lats - tlat)
                    idx = int(np.argmin(d_arr))
                    if d_arr[idx] > 1e-3:
                        raise ValueError(f"Lintang grid {tlat} tidak ditemukan di {nc_fp} (terdekat {lats[idx]}).")
                    row_map.append(idx)

                col_map: List[int] = []
                for tlon in target_lons:
                    d_arr = np.abs(lons - tlon)
                    idx = int(np.argmin(d_arr))
                    if d_arr[idx] > 1e-3:
                        raise ValueError(f"Bujur grid {tlon} tidak ditemukan di {nc_fp} (terdekat {lons[idx]}).")
                    col_map.append(idx)

                row_idx = np.asarray(row_map, dtype=np.int64)
                col_idx = np.asarray(col_map, dtype=np.int64)

                # Kelompokkan indeks jam per tanggal UTC agar slicing cepat
                tgl_to_indices: Dict[str, List[int]] = {}
                for ti, dt_obj in enumerate(dt_vals):
                    d_str = f"{dt_obj.year:04d}-{dt_obj.month:02d}-{dt_obj.day:02d}"
                    tgl_to_indices.setdefault(d_str, []).append(ti)

                found_vars: Dict[str, str] = {}
                for kind, names in var_aliases.items():
                    for nm in names:
                        if nm in ds.variables:
                            found_vars[kind] = nm
                            break

                for kind, vname in found_vars.items():
                    vobj = ds.variables[vname]
                    units = str(getattr(vobj, "units", "")).strip().lower()
                    raw_all = np.ma.filled(vobj[:], np.nan).astype(np.float64)
                    # Ambil subset sesuai urutan grid target
                    sub = raw_all[:, row_idx, :][:, :, col_idx]
                    if kind == "precip":
                        if units in ("m", "meter", "meters"):
                            sub = sub * 1000.0
                        elif units and units not in ("mm", "millimeter", "millimeters"):
                            raise ValueError(f"Satuan curah hujan CDS tak terduga: {units!r}")
                    elif kind == "temp":
                        if units in ("k", "kelvin"):
                            sub = sub - 273.15
                        elif units and units not in ("c", "degc", "celsius"):
                            raise ValueError(f"Satuan suhu CDS tak terduga: {units!r}")

                    for d_str, idxs in tgl_to_indices.items():
                        blok = sub[idxs, :, :]
                        valid = np.isfinite(blok)
                        cnt = np.sum(valid, axis=0).astype(np.int32)
                        if kind == "precip":
                            if d_str not in p_sum:
                                p_sum[d_str] = np.zeros((n_lat, n_lon), dtype=np.float64)
                                p_cnt[d_str] = np.zeros((n_lat, n_lon), dtype=np.int32)
                            p_sum[d_str] += np.where(valid, blok, 0.0).sum(axis=0)
                            p_cnt[d_str] += cnt
                        elif kind == "temp":
                            blok_nan = np.where(valid, blok, -np.inf)
                            mx = np.max(blok_nan, axis=0)
                            if d_str not in t_max:
                                t_max[d_str] = np.full((n_lat, n_lon), -np.inf, dtype=np.float64)
                                t_cnt[d_str] = np.zeros((n_lat, n_lon), dtype=np.int32)
                            t_max[d_str] = np.maximum(t_max[d_str], mx)
                            t_cnt[d_str] += cnt
                        elif kind == "sm":
                            if d_str not in s_sum:
                                s_sum[d_str] = np.zeros((n_lat, n_lon), dtype=np.float64)
                                s_cnt[d_str] = np.zeros((n_lat, n_lon), dtype=np.int32)
                            s_sum[d_str] += np.where(valid, blok, 0.0).sum(axis=0)
                            s_cnt[d_str] += cnt

    j = cfg["jendela"]
    min_p = int(j["min_jam_hujan_valid"])
    min_t = int(j["min_jam_suhu_valid"])
    min_s = int(j["min_jam_soil_moisture_valid"])
    amb_sm_air = float(cfg.get("ambang_sm_air_m3m3", 0.0))

    semua_tgl = sorted(set(p_cnt) | set(t_cnt) | set(s_cnt))
    hasil: Dict[str, Dict[str, Dict[str, Optional[float]]]] = {s["cell_id"]: {} for s in grid_info["sel"]}
    for d_str in semua_tgl:
        pc = p_cnt.get(d_str)
        ps = p_sum.get(d_str)
        tc = t_cnt.get(d_str)
        tx = t_max.get(d_str)
        sc = s_cnt.get(d_str)
        ss = s_sum.get(d_str)
        for s in grid_info["sel"]:
            r, c = s["row"], s["col"]
            pv = float(ps[r, c]) if (pc is not None and pc[r, c] >= min_p) else None
            tv = float(tx[r, c]) if (tc is not None and tc[r, c] >= min_t and math.isfinite(tx[r, c])) else None
            sv = float(ss[r, c] / sc[r, c]) if (sc is not None and sc[r, c] >= min_s) else None
            if sv is not None and amb_sm_air > 0.0 and sv < amb_sm_air:
                sv = None
            hasil[s["cell_id"]][d_str] = {
                "precip_sum_mm": pv,
                "tmax_c": tv,
                "sm_mean_m3m3": sv,
            }
    return hasil


def hitung_baris_fitur_sel(
    grid_info: Mapping[str, Any],
    cuaca_harian: Mapping[str, Mapping[str, Mapping[str, Optional[float]]]],
    hotspot_grid_harian: Mapping[str, Optional[np.ndarray]],
    tanggal_terbit: Any,
    horizon_hari: int,
    cfg: Mapping[str, Any],
    hotspot_label_grid: Optional[Mapping[str, Optional[np.ndarray]]] = None,
    peta_kuantil: Optional[Mapping[str, Mapping[str, Sequence[float]]]] = None,
) -> List[Dict[str, Any]]:
    """
    Menghitung fitur mentah, ternormalisasi (bila tersedia di config), indeks B3,
    kelas, dan opsional label target untuk seluruh sel pada `(tanggal_terbit, horizon_hari)`.
    """
    t = _parse_date(tanggal_terbit)
    d = t + timedelta(days=int(horizon_hari))
    t_str = t.isoformat()
    d_str = d.isoformat()

    j_hp = int(cfg["jendela"]["hotspot_riwayat_hari"])
    hp_30h_mat = hitung_riwayat_hotspot_30h(
        hotspot_grid_harian,
        tanggal_terbit=t,
        jendela_hari=j_hp,
        shape=(int(grid_info["n_lat"]), int(grid_info["n_lon"])),
    )

    norm_params = cfg["normalisasi"].get("parameter")
    bobot = cfg["bobot"]
    ambang_kelas = cfg["kelas"].get("ambang") or {}
    label_src = hotspot_label_grid

    baris: List[Dict[str, Any]] = []
    for s in grid_info["sel"]:
        cid = s["cell_id"]
        r, c = s["row"], s["col"]
        seri_sel = cuaca_harian.get(cid, {})
        precip_map = {tgl: v.get("precip_sum_mm") for tgl, v in seri_sel.items()}
        hujan_14h, cdd_hari = hitung_defisit_dan_cdd(precip_map, d, cfg)
        target_c = seri_sel.get(d_str) or {}
        sm_raw = target_c.get("sm_mean_m3m3")
        tmax_raw = target_c.get("tmax_c")

        di_luar_rentang: List[str] = []
        if peta_kuantil:
            hujan_14h, clamp_h = terapkan_pemetaan_kuantil_berpenanda(hujan_14h, peta_kuantil.get("hujan_14h_mm"))
            if clamp_h:
                di_luar_rentang.append("hujan_14h_mm")
            sm_raw, clamp_s = terapkan_pemetaan_kuantil_berpenanda(sm_raw, peta_kuantil.get("soil_moisture_0_7cm_m3m3"))
            if clamp_s:
                di_luar_rentang.append("soil_moisture_0_7cm_m3m3")
            tmax_raw, clamp_t = terapkan_pemetaan_kuantil_berpenanda(tmax_raw, peta_kuantil.get("suhu_maks_c"))
            if clamp_t:
                di_luar_rentang.append("suhu_maks_c")

        hp_val = hp_30h_mat[r, c]
        hp_cnt: Optional[int] = None if not math.isfinite(float(hp_val)) else int(round(float(hp_val)))
        hp_log1p: Optional[float] = None if hp_cnt is None else float(math.log1p(hp_cnt))

        komponen_mentah = {
            "hujan_14h_mm": None if hujan_14h is None else round(float(hujan_14h), 3),
            "cdd_hari": cdd_hari,
            "soil_moisture_0_7cm_m3m3": None if sm_raw is None else round(float(sm_raw), 4),
            "suhu_maks_c": None if tmax_raw is None else round(float(tmax_raw), 2),
            "hotspot_30h_3x3": hp_cnt,
            "hotspot_30h_log1p": None if hp_log1p is None else round(float(hp_log1p), 5),
        }

        komponen_norm: Optional[Dict[str, Optional[float]]] = None
        indeks: Optional[float] = None
        kelas: Optional[str] = None
        status = "tidak_ada_data"
        if norm_params:
            komponen_norm = normalisasi_komponen(komponen_mentah, norm_params)
            indeks = hitung_skor_gabungan(komponen_norm, bobot)
            if indeks is not None:
                status = "ok"
                if ambang_kelas.get("sedang_min") is not None and ambang_kelas.get("tinggi_min") is not None:
                    kelas = tetapkan_kelas(indeks, ambang_kelas)

        rec: Dict[str, Any] = {
            "wilayah": grid_info["wilayah"],
            "cell_id": cid,
            "lat": s["lat"],
            "lon": s["lon"],
            "tanggal_terbit": t_str,
            "tanggal_target": d_str,
            "horizon_hari": int(horizon_hari),
            "status": status,
            "komponen_mentah": komponen_mentah,
            "komponen_norm": None
            if komponen_norm is None
            else {k: (None if v is None else round(float(v), 4)) for k, v in komponen_norm.items()},
            "indeks": None if indeks is None else round(float(indeks), 4),
            "kelas": kelas,
            "di_luar_rentang_kalibrasi": di_luar_rentang,
        }
        if label_src is not None:
            mat_lbl = label_src.get(d_str)
            if mat_lbl is None:
                rec["label"] = None
            else:
                rec["label"] = int(mat_lbl[r, c] >= 1)
        baris.append(rec)
    return baris


def bangun_payload_kerawanan_harian(
    wilayah: str,
    grid_info: Mapping[str, Any],
    horizons_data: Sequence[Mapping[str, Any]],
    cfg: Mapping[str, Any],
    config_sha256: str,
    waktu_terbit_utc: str,
    waktu_ambil_data_utc: str,
    sumber: Mapping[str, str],
    status: str,
    catatan_kelengkapan: Sequence[str],
    ringkasan_di_luar_rentang_kalibrasi: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """Menyusun JSON berversi `kerawanan_v1` untuk keluaran harian dasbor/CLI."""
    kal = cfg.get("kalibrasi_operasional") or {}
    return {
        "schema_version": cfg["schema_version"],
        "config_version": cfg["config_version"],
        "config_sha256": config_sha256,
        "label": "EKSPERIMENTAL",
        "is_probability": False,
        "is_official_warning": False,
        "is_mock": False,
        "region_id": wilayah,
        "label_wilayah": grid_info["label_tampilan"],
        "bbox": grid_info["bbox"],
        "grid": {
            "resolusi_deg": grid_info["resolusi_deg"],
            "n_lat": grid_info["n_lat"],
            "n_lon": grid_info["n_lon"],
        },
        "waktu_terbit_utc": waktu_terbit_utc,
        "waktu_ambil_data_utc": waktu_ambil_data_utc,
        "sumber": dict(sumber),
        "model_operasional": cfg["api"]["model_operasional"],
        "status_kalibrasi_operasional": kal.get("status", "belum_dikalibrasi"),
        "ringkasan_di_luar_rentang_kalibrasi": dict(ringkasan_di_luar_rentang_kalibrasi or {}),
        "catatan_kelas": cfg["catatan_kelas_relatif"],
        "catatan_resolusi_sumber": (
            "Nilai Open-Meteo diambil pada titik grid model terdekat dari pusat sel 0,25 deg, "
            "bukan rata-rata area sel 28 km."
        ),
        "catatan_data_hilang": "Komponen null berarti tidak ada data (bukan 0); sel tersebut tidak dihitung.",
        "ambang_kelas": cfg["kelas"]["ambang"],
        "ambang_data_usang_jam": int(cfg["ambang_data_usang_jam"]),
        "status": status,
        "catatan_kelengkapan": list(catatan_kelengkapan),
        "horizons": list(horizons_data),
    }
