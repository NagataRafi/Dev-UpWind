# -*- coding: utf-8 -*-
"""
Skrip Satu-Kali "Terkini" Hulu Asap (Eksperimental, Tanpa Cron).

Alur:
1. Cari adegan Himawari-9 terbaru lengkap di AWS S3 (`tools/uji_api/uji_api.py`).
2. Unduh band B01, B02, B03 (segmen S05, S06) memakai `pipeline/pipeline_h9.py`,
   kalibrasi albedo fisik, bangun komposit RGB, dan rektifikasi memakai `pipeline/navigasi_ahi.py`.
3. Buat topeng asap baseline Otsu B01 (`eval/histogram_kelas.py::hitung_ambang_otsu`)
   disertai peringatan kualitas wajib.
4. Ambil titik panas FIRMS 24 jam (VIIRS NOAA-20 + NOAA-21 NRT) lewat
   `pipeline/unduh_hotspot_firms.py` dan angin 10 m dari Open-Meteo Forecast API.
5. Hitung peringkat hulu dengan `pipeline/smoke_to_source.py` (parameter terkunci)
   dan simpan JSON kompatibel `RankedSource` untuk `?mode=hulu&sumber=terkini`.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np
import requests

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from eval.histogram_kelas import hitung_ambang_otsu
from pipeline.config import DATA_ROOT, get_firms_map_key
from pipeline.navigasi_ahi import penjaga_grid_rektifikasi, resampel_ke_grid
from pipeline.olah_himawari_fm1 import potong_lalo
from pipeline.pembuat_dataset import KOTAK_GRID, saring_sentinel
from pipeline.pipeline_h9 import baca_segmen_hsd, gabung_segmen, unduh_h9_segmen
from pipeline.smoke_to_source import (
    PARAMETER_HULU_DEFAULT,
    _parse_iso_utc,
    bangun_json_dasbor_hulu,
    ekstrak_titik_asap_dari_topeng,
    parse_waktu_firms_utc,
    peringkat_hotspot_hulu,
)
from pipeline.unduh_hotspot_firms import unduh_hotspot_firms
from tools.uji_api.uji_api import (
    _ambil_s3_terpaginasi,
    _format_url_untuk_waktu,
    muat_konfigurasi_api,
    samarkan_kunci,
)

PERINGATAN_KUALITAS_OTSU = (
    "topeng tidak tervalidasi; pada adegan berawan tanpa asap metode ini menandai 26–30% area"
)
DEFAULT_TERKINI_OUT = REPO_ROOT / "web" / "public" / "hulu" / "terkini.json"
DEFAULT_TERKINI_RAW_DIR = Path(DATA_ROOT) / "terkini_raw"

ATRIBUSI_TERKINI: Dict[str, str] = {
    "himawari": (
        "Himawari data is produced and managed by JMA (NOAA AWS Open Data, "
        "https://registry.opendata.aws/noaa-himawari/); modified by Upwind (bukan data asli)."
    ),
    "firms": (
        "We acknowledge the use of imagery from the NASA LANCE FIRMS "
        "(https://earthdata.nasa.gov/firms), part of the NASA Earth Science Data and Information System (ESDIS)."
    ),
    "open_meteo": "Weather data by Open-Meteo.com (https://open-meteo.com/, CC BY 4.0).",
    "smokeviz": (
        "Pretrain reference SmokeViz (CC BY 4.0): Koki et al. (NeurIPS 2025, DOI: belum diverifikasi)."
    ),
}

_KEY_SCENE_BAND_SEG_RE = re.compile(r"HS_H09_(\d{8})_(\d{4})_B(\d{2})_FLDK_R\d\d_S(\d{2})10\.DAT\.bz2$")


def pgw_dari_kotak(wilayah: str) -> Tuple[Tuple[float, float, float, float, float, float], Tuple[int, int], List[float]]:
    """Mengembalikan `(pgw_tuple, grid_shape, bbox_lonlat)` dari `KOTAK_GRID`."""
    g = KOTAK_GRID[wilayah]
    ltu, lsl, lob, lot = g["bbox"]
    h, w = g["grid_shape"]
    dlat = (ltu - lsl) / h
    dlon = (lot - lob) / w
    pgw = (round(dlon, 6), 0.0, 0.0, round(-dlat, 6), round(lob + 0.5 * dlon, 6), round(ltu - 0.5 * dlat, 6))
    bbox_web = [float(lob), float(lsl), float(lot), float(ltu)]
    return pgw, (int(h), int(w)), bbox_web


def cari_scene_terbaru_h9(
    now_utc: Optional[datetime] = None,
    http_get: Optional[Callable[..., Any]] = None,
    band_wajib: Sequence[int] = (1, 2, 3),
    seg_wajib: Sequence[int] = (5, 6),
    jam_mundur_maks: int = 4,
    timeout: float = 20.0,
) -> Tuple[Optional[datetime], Dict[str, Any]]:
    """
    Mencari timestamp adegan Himawari-9 terbaru di AWS S3 yang memiliki kelengkapan
    band dan segmen wajib dengan memanfaatkan utilitas paginasi `tools/uji_api/uji_api.py`.
    """
    cfg_apis = muat_konfigurasi_api()
    cfg_h9 = cfg_apis["himawari_s3"]
    sekarang = (now_utc or datetime.now(timezone.utc)).astimezone(timezone.utc)
    getter = http_get or requests.get
    tag_wajib = list(cfg_h9.get("tag_wajib", []))
    target_pairs = {(int(b), int(s)) for b in band_wajib for s in seg_wajib}

    for delta_jam in range(jam_mundur_maks + 1):
        dt_cek = sekarang - timedelta(hours=delta_jam)
        url = _format_url_untuk_waktu(cfg_h9["url_template"], None, dt_cek)

        # Kumpulkan kunci dengan paginasi penuh memakai pembantu tools/uji_api
        from tools.uji_api.uji_api import _parse_s3_xml_halaman
        from urllib.parse import quote

        all_keys: List[str] = []
        token: Optional[str] = None
        pages = 0
        ok_list = True
        err_msg: Optional[str] = None
        while pages < 50:
            pages += 1
            req_url = url if not token else f"{url}&continuation-token={quote(token, safe='')}"
            try:
                resp = getter(req_url, timeout=timeout, headers={"User-Agent": "Upwind-Terkini/1.0"})
            except Exception as exc:
                ok_list = False
                err_msg = str(exc)
                break
            if resp.status_code != 200:
                ok_list = False
                err_msg = f"HTTP {resp.status_code}"
                break
            ok_xml, keys, is_trunc, next_tok, err_xml = _parse_s3_xml_halaman(resp.text, tag_wajib)
            if not ok_xml:
                ok_list = False
                err_msg = err_xml
                break
            all_keys.extend(keys)
            if not is_trunc or not next_tok:
                break
            token = next_tok

        if not ok_list:
            if delta_jam == jam_mundur_maks:
                return None, {"status": "gagal_listing_s3", "error": err_msg, "jam_dicek": delta_jam + 1}
            continue

        kandidat_slot: Dict[str, set] = {}
        for k in all_keys:
            m = _KEY_SCENE_BAND_SEG_RE.search(k)
            if m:
                slot = f"{m.group(1)}_{m.group(2)}"
                kandidat_slot.setdefault(slot, set()).add((int(m.group(3)), int(m.group(4))))

        lengkap = [slot for slot, pairs in kandidat_slot.items() if target_pairs.issubset(pairs)]
        if lengkap:
            slot_terbaru = max(lengkap)
            dt_scene = datetime.strptime(slot_terbaru, "%Y%m%d_%H%M").replace(tzinfo=timezone.utc)
            return dt_scene, {
                "status": "ok",
                "slot": slot_terbaru,
                "jumlah_kunci_jam": len(all_keys),
                "jam_mundur": delta_jam,
                "pages": pages,
            }

    return None, {"status": "scene_lengkap_tidak_ditemukan", "jam_dicek": jam_mundur_maks + 1}


def olah_h9_ke_grid_dan_otsu(
    folder_h9: str | Path,
    wilayah: str,
    dt_scene: datetime,
) -> Dict[str, Any]:
    """
    Membaca berkas HSD B01/B02/B03 dari `folder_h9`, mengkalibrasi albedo fisik,
    merectifikasi via `pipeline/navigasi_ahi.py`, membangun komposit RGB, dan
    menghitung topeng baseline Otsu B01 (`eval/histogram_kelas.py`).
    """
    pgw, grid_shape, bbox_web = pgw_dari_kotak(wilayah)
    ltu, lsl, lob, lot = KOTAK_GRID[wilayah]["bbox"]
    kt = dt_scene.strftime("%H%M")
    folder_str = str(folder_h9)

    albedo_grids: Dict[int, np.ndarray] = {}
    band_files: Dict[int, List[str]] = {}
    for fname in os.listdir(folder_str):
        m = _KEY_SCENE_BAND_SEG_RE.search(fname)
        if m and f"_{kt}_" in fname:
            band_files.setdefault(int(m.group(3)), []).append(os.path.join(folder_str, fname))

    for band in (1, 2, 3):
        paths = sorted(band_files.get(band, []))
        if not paths:
            raise FileNotFoundError(f"Band B{band:02d} jam {kt} tidak ditemukan di {folder_str}")
        segs = [baca_segmen_hsd(p) for p in paths]
        info, plane = gabung_segmen(segs)

        box, sub = potong_lalo(info, plane, ltu + 0.5, lsl - 0.5, lob - 0.5, lot + 0.5)
        l0_m, _, c0_m, _ = box
        info_sub = dict(info)
        info_sub["line0"] = float(info.get("line0") or 0.0) + l0_m
        info_sub["coff"] = float(info["coff"]) - c0_m
        info_sub["lines"], info_sub["cols"] = sub.shape

        penjaga_grid_rektifikasi(
            info_sub, grid_shape, (ltu, lsl, lob, lot), ambang_deg=1e-3, label=f"{wilayah}_{kt}_B{band:02d}"
        )
        sub_f, _ = saring_sentinel(info_sub, sub)
        rad = sub_f.astype(np.float32) * float(info_sub["gain"]) + float(info_sub["off"])
        c_prime = float(info_sub.get("c_prime", 0.0) or 0.0)
        albedo_arr = np.maximum(0.0, rad * c_prime).astype(np.float32)
        metode = "area" if band == 3 else "bilinear"
        albedo_grids[band] = resampel_ke_grid(info_sub, albedo_arr, (ltu, lsl, lob, lot), grid_shape, metode=metode)

    b01 = albedo_grids[1]
    b02 = albedo_grids[2]
    b03 = albedo_grids[3]
    valid = np.isfinite(b01)
    b01_valid = b01[valid]
    if b01_valid.size == 0:
        raise RuntimeError("Tidak ada piksel B01 valid pada area wilayah")

    ambang_otsu = float(hitung_ambang_otsu(b01_valid))
    mask_biner = ((b01 >= ambang_otsu) & valid).astype(np.uint8)
    fraksi_area = float(np.mean(mask_biner))

    # Komposit RGB standar proyek (max_ref=0.75, gamma=1.2) sebagai ringkasan statistik citra
    max_ref = 0.75
    rgb_r = np.clip(np.nan_to_num(b03, nan=0.0) / max_ref, 0.0, 1.0) ** (1.0 / 1.2)
    rgb_g = np.clip(np.nan_to_num(b02, nan=0.0) / max_ref, 0.0, 1.0) ** (1.0 / 1.2)
    rgb_b = np.clip(np.nan_to_num(b01, nan=0.0) / max_ref, 0.0, 1.0) ** (1.0 / 1.2)

    return {
        "mask_biner": mask_biner,
        "ambang_otsu_b01": round(ambang_otsu, 6),
        "fraksi_area_asap": round(fraksi_area, 6),
        "smoke_pixels": int(np.sum(mask_biner)),
        "rgb_mean": [round(float(np.mean(rgb_r)), 4), round(float(np.mean(rgb_g)), 4), round(float(np.mean(rgb_b)), 4)],
        "pgw": pgw,
        "grid_shape": grid_shape,
        "bbox": bbox_web,
    }


def ambil_angin_open_meteo_forecast(
    lat: float,
    lon: float,
    opener: Optional[Callable[..., Any]] = None,
) -> Dict[str, Any]:
    """Mengambil angin 10 m terkini (`current`/`hourly`) dari Open-Meteo Forecast API."""
    url = (
        "https://api.open-meteo.com/v1/forecast"
        f"?latitude={lat:.4f}&longitude={lon:.4f}"
        "&current=wind_speed_10m,wind_direction_10m"
        "&hourly=wind_speed_10m,wind_direction_10m"
        "&wind_speed_unit=kmh&timezone=UTC"
    )
    req = urllib.request.Request(url, headers={"User-Agent": "Upwind-Terkini/1.0"})
    open_fn = opener or urllib.request.urlopen
    with open_fn(req, timeout=20) as resp:
        payload = json.loads(resp.read().decode("utf-8"))

    cur = payload.get("current") or {}
    if cur and "wind_speed_10m" in cur and "wind_direction_10m" in cur:
        spd = float(cur["wind_speed_10m"])
        wdir = float(cur["wind_direction_10m"])
        wtime = str(cur.get("time") or "")
    else:
        hourly = payload.get("hourly") or {}
        spd = float(hourly["wind_speed_10m"][0])
        wdir = float(hourly["wind_direction_10m"][0])
        wtime = str((hourly.get("time") or [""])[0])

    return {
        "wind_speed_kmh": spd,
        "wind_direction_from_deg": wdir,
        "time_utc": wtime if wtime.endswith("Z") else (f"{wtime}:00Z" if len(wtime) == 16 else wtime),
        "source": "Open-Meteo Forecast (/v1/forecast, CC BY 4.0)",
    }


def _pusat_kotak(wilayah: str) -> Tuple[float, float]:
    ltu, lsl, lob, lot = KOTAK_GRID[wilayah]["bbox"]
    return (0.5 * (ltu + lsl), 0.5 * (lob + lot))


def saring_hotspot_24_jam(
    hotspots: Sequence[Mapping[str, Any]],
    waktu_acuan_utc: datetime,
    jam_maks: float = 24.0,
) -> List[Dict[str, Any]]:
    """
    Menyaring titik panas FIRMS ke jendela `[waktu_acuan_utc - jam_maks, waktu_acuan_utc]`
    berdasarkan `acq_date` + `acq_time` (UTC) bila tersedia, atau `time_utc`.
    Batas tepat `jam_maks` jam (`== 86400` detik untuk 24 jam) dipertahankan inklusif.
    """
    acuan = (
        waktu_acuan_utc.astimezone(timezone.utc)
        if waktu_acuan_utc.tzinfo
        else waktu_acuan_utc.replace(tzinfo=timezone.utc)
    )
    batas_detik = float(jam_maks) * 3600.0
    hasil: List[Dict[str, Any]] = []
    for hp in hotspots:
        try:
            if hp.get("acq_date") and hp.get("acq_time") is not None:
                dt_hp = parse_waktu_firms_utc(str(hp["acq_date"]), hp["acq_time"])
            elif hp.get("time_utc"):
                dt_hp = _parse_iso_utc(hp["time_utc"])
            else:
                continue
        except (ValueError, TypeError):
            continue

        selisih_detik = (acuan - dt_hp).total_seconds()
        if 0.0 <= selisih_detik <= batas_detik:
            hasil.append(dict(hp))
    return hasil


def jalankan_terkini(
    wilayah: str = "kalteng",
    out_path: Path = DEFAULT_TERKINI_OUT,
    raw_dir: Path = DEFAULT_TERKINI_RAW_DIR,
    now_utc: Optional[datetime] = None,
    http_get: Optional[Callable[..., Any]] = None,
    firms_fetcher: Optional[Callable[..., List[Dict[str, Any]]]] = None,
    wind_fetcher: Optional[Callable[..., Dict[str, Any]]] = None,
    scene_processor: Optional[Callable[..., Dict[str, Any]]] = None,
    scene_downloader: Optional[Callable[..., Tuple[str, List[Tuple[str, str]]]]] = None,
    scene_finder: Optional[Callable[..., Tuple[Optional[datetime], Dict[str, Any]]]] = None,
) -> Dict[str, Any]:
    """
    Menjalankan alur satu-kali kondisi terkini dan menulis JSON dasbor ke `out_path`.
    Jika FIRMS_MAP_KEY atau jaringan tidak tersedia, tetap menulis JSON terstruktur
    dengan `status="data tidak lengkap"` dan tanpa menyertakan nilai kunci apa pun.
    """
    waktu_proses = (now_utc or datetime.now(timezone.utc)).astimezone(timezone.utc)
    pgw, grid_shape, bbox_web = pgw_dari_kotak(wilayah)
    catatan_masalah: List[str] = []
    status_komponen = {
        "himawari": "ok",
        "otsu_b01": "ok",
        "firms": "ok",
        "open_meteo": "ok",
    }

    # 1. Cari scene Himawari-9 terbaru di S3
    finder = scene_finder or cari_scene_terbaru_h9
    dt_scene, info_s3 = finder(now_utc=waktu_proses, http_get=http_get)

    tepi: List[Tuple[float, float]] = []
    sentroid: Optional[Tuple[float, float]] = None
    ambang_otsu = None
    fraksi_area = 0.0
    smoke_pixels = 0
    rgb_mean = None

    if dt_scene is None:
        status_komponen["himawari"] = "gagal"
        status_komponen["otsu_b01"] = "dilewati"
        catatan_masalah.append(f"Himawari S3 gagal ditemukan: {info_s3}")
        dt_scene_eff = waktu_proses
        latensi_menit = None
    else:
        dt_scene_eff = dt_scene
        latensi_menit = round((waktu_proses - dt_scene).total_seconds() / 60.0, 2)
        try:
            downloader = scene_downloader or unduh_h9_segmen
            folder_h9, unduhan = downloader(dt_scene, band_list=(1, 2, 3), seg_list=(5, 6), raw_dir=str(raw_dir))
            gagal_unduh = [u for u in unduhan if "gagal" in str(u[1]).lower()]
            if gagal_unduh:
                raise RuntimeError(f"Unduh segmen gagal: {gagal_unduh[0][1]}")
            proc = scene_processor or olah_h9_ke_grid_dan_otsu
            olah = proc(folder_h9, wilayah, dt_scene)
            mask_biner = olah["mask_biner"]
            ambang_otsu = olah["ambang_otsu_b01"]
            fraksi_area = olah["fraksi_area_asap"]
            smoke_pixels = olah["smoke_pixels"]
            rgb_mean = olah.get("rgb_mean")
            sentroid, tepi = ekstrak_titik_asap_dari_topeng(mask_biner, pgw=pgw)
        except Exception as exc:
            status_komponen["himawari"] = "gagal"
            status_komponen["otsu_b01"] = "gagal"
            catatan_masalah.append(f"Olah Himawari/Otsu gagal: {exc}")

    titik_angin = sentroid or _pusat_kotak(wilayah)

    # 2. Ambil Open-Meteo Forecast
    wind_data: Dict[str, Any] = {"wind_speed_kmh": 0.0, "wind_direction_from_deg": 0.0, "time_utc": "", "source": "Open-Meteo Forecast"}
    wind_list: List[Dict[str, Any]] = []
    try:
        wf = wind_fetcher or ambil_angin_open_meteo_forecast
        wind_data = wf(titik_angin[0], titik_angin[1])
        spd_ms = wind_data["wind_speed_kmh"] / 3.6
        rad = math.radians(wind_data["wind_direction_from_deg"])
        wind_list = [
            {
                "time_utc": wind_data.get("time_utc") or dt_scene_eff.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "lat": round(titik_angin[0], 5),
                "lon": round(titik_angin[1], 5),
                "u": round(-spd_ms * math.sin(rad), 3),
                "v": round(-spd_ms * math.cos(rad), 3),
                "height_m": 10,
                "source": wind_data["source"],
                "is_mock": False,
            }
        ]
    except Exception as exc:
        status_komponen["open_meteo"] = "gagal"
        catatan_masalah.append(f"Open-Meteo Forecast gagal: {exc}")

    # 3. Ambil NASA FIRMS dengan days=2 (tanggal UTC kemarin dan hari ini), lalu saring ke 24 jam terakhir
    hotspots_mentah: List[Dict[str, Any]] = []
    hotspots: List[Dict[str, Any]] = []
    kunci_firms = get_firms_map_key()
    if not kunci_firms and firms_fetcher is None:
        status_komponen["firms"] = "tanpa_kunci"
        catatan_masalah.append("FIRMS_MAP_KEY tidak tersedia di environment; hotspot dikosongkan.")
    else:
        try:
            ff = firms_fetcher or unduh_hotspot_firms
            tanggal_mulai_utc = (waktu_proses - timedelta(days=1)).strftime("%Y-%m-%d")
            hotspots_mentah = ff(region_id=wilayah, date_str=tanggal_mulai_utc, days=2)
            hotspots = saring_hotspot_24_jam(hotspots_mentah, waktu_proses, jam_maks=24.0)
        except Exception as exc:
            status_komponen["firms"] = "gagal"
            err_safe = samarkan_kunci(str(exc), kunci_firms)
            catatan_masalah.append(f"Unduhan FIRMS NRT gagal: {err_safe}")
            hotspots_mentah = []
            hotspots = []

    # 4. Hitung peringkat hulu
    if sentroid is not None and status_komponen["open_meteo"] == "ok":
        hasil_rank = peringkat_hotspot_hulu(
            titik_tepi_asap=tepi,
            sentroid_asap=sentroid,
            waktu_citra_utc=dt_scene_eff.strftime("%Y-%m-%dT%H:%M:%SZ"),
            hotspots=hotspots,
            wind_speed_kmh=wind_data["wind_speed_kmh"],
            wind_direction_from_deg=wind_data["wind_direction_from_deg"],
        )
    else:
        hasil_rank = {
            "ranked_sources": [],
            "semua_hotspot_dievaluasi": [],
            "metadata": {
                "waktu_citra_utc": dt_scene_eff.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "status": "data tidak lengkap",
                "sentroid_asap": None if sentroid is None else {"lat": round(sentroid[0], 5), "lon": round(sentroid[1], 5)},
                "tepi_hulu": None,
                "wind_speed_kmh": wind_data["wind_speed_kmh"],
                "wind_direction_from_deg": wind_data["wind_direction_from_deg"],
                "arah_gerak_asap_deg": (wind_data["wind_direction_from_deg"] + 180.0) % 360.0,
                "d_maks_km": 0.0,
                "total_hotspot_masukan": len(hotspots),
                "jumlah_lolos": 0,
                "parameter_terkunci": PARAMETER_HULU_DEFAULT,
                "label": "EKSPERIMENTAL",
            },
        }

    status_global = "ok" if not catatan_masalah else "data tidak lengkap"
    waktu_scene_iso = dt_scene.strftime("%Y-%m-%dT%H:%M:%SZ") if dt_scene else None
    waktu_proses_iso = waktu_proses.strftime("%Y-%m-%dT%H:%M:%SZ")
    hp_by_id = {h["id"]: h for h in hotspots}
    ranked_top = hasil_rank["ranked_sources"][:30]
    hotspots_top = [hp_by_id[r["hotspot_id"]] for r in ranked_top if r["hotspot_id"] in hp_by_id]

    scene_meta = dict(hasil_rank["metadata"])
    scene_meta.update(
        {
            "scene_id": f"{wilayah}_terkini_{dt_scene_eff.strftime('%Y-%m-%dT%H-%MZ')}",
            "region_id": wilayah,
            "bbox": bbox_web,
            "waktu_scene_utc": waktu_scene_iso,
            "waktu_proses_utc": waktu_proses_iso,
            "latensi_citra_menit": latensi_menit,
            "status": status_global,
            "status_komponen": status_komponen,
            "catatan_kelengkapan": catatan_masalah,
            "ambang_otsu_b01": ambang_otsu,
            "fraksi_area_asap": fraksi_area,
            "peringatan_kualitas": PERINGATAN_KUALITAS_OTSU,
            "smoke_pixels": smoke_pixels,
            "smoke_area_km2": round(float(smoke_pixels) * 1.23, 2),
            "rgb_mean": rgb_mean,
            "total_hotspot_mentah_days2": len(hotspots_mentah),
            "hotspot_dalam_jendela_12j": sum(
                1
                for ev in hasil_rank["semua_hotspot_dievaluasi"]
                if abs(ev["delta_waktu_jam"]) <= PARAMETER_HULU_DEFAULT["jendela_waktu_jam"]
            ),
            "sumber": {
                "citra": f"Himawari-9 AWS Open Data ({waktu_scene_iso or 'tidak tersedia'})",
                "topeng": f"Otsu B01 ({PERINGATAN_KUALITAS_OTSU})",
                "hotspot": f"NASA FIRMS VIIRS NOAA-20 + NOAA-21 NRT ({status_komponen['firms']})",
                "angin": f"{wind_data['source']} ({status_komponen['open_meteo']})",
            },
            "atribusi": ATRIBUSI_TERKINI,
            "label": "EKSPERIMENTAL",
        }
    )

    payload = bangun_json_dasbor_hulu(
        [
            {
                "scene_id": scene_meta["scene_id"],
                "metadata": scene_meta,
                "wind": wind_list,
                "hotspots": hotspots_top,
                "ranked_sources": ranked_top,
            }
        ],
        metadata_global={
            "sumber_mode": "terkini",
            "status": status_global,
            "waktu_scene_utc": waktu_scene_iso,
            "waktu_proses_utc": waktu_proses_iso,
            "latensi_citra_menit": latensi_menit,
            "peringatan_kualitas": PERINGATAN_KUALITAS_OTSU,
            "catatan_kelengkapan": catatan_masalah,
            "parameter_terkunci": PARAMETER_HULU_DEFAULT,
            "atribusi": ATRIBUSI_TERKINI,
        },
    )

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    # Penjaga keamanan tambahan: pastikan nilai FIRMS_MAP_KEY tidak pernah tertulis ke JSON
    teks_json = json.dumps(payload, indent=2, ensure_ascii=False)
    if kunci_firms:
        teks_json = samarkan_kunci(teks_json, kunci_firms)
    out_path.write_text(teks_json, encoding="utf-8")

    if catatan_masalah:
        for msg in catatan_masalah:
            print(f"[PERINGATAN TERKINI] {samarkan_kunci(msg, kunci_firms)}", file=sys.stderr)

    return payload


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Eksekusi satu-kali hulu asap terkini (eksperimental).")
    parser.add_argument("--wilayah", default="kalteng", choices=sorted(KOTAK_GRID.keys()))
    parser.add_argument("--out", type=Path, default=DEFAULT_TERKINI_OUT)
    parser.add_argument("--raw-dir", type=Path, default=DEFAULT_TERKINI_RAW_DIR)
    args = parser.parse_args(argv)

    payload = jalankan_terkini(wilayah=args.wilayah, out_path=args.out, raw_dir=args.raw_dir)
    sc = payload["scenes"][0]
    m = sc["metadata"]
    print(
        f"[{args.wilayah}] status={m['status']} scene={m['waktu_scene_utc']} "
        f"latensi_mnt={m['latensi_citra_menit']} fraksi_asap={m['fraksi_area_asap']} "
        f"hotspot_mentah_2h={m.get('total_hotspot_mentah_days2', m['total_hotspot_masukan'])} "
        f"hotspot={m['total_hotspot_masukan']} kandidat={m['jumlah_lolos']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
