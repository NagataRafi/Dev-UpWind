# -*- coding: utf-8 -*-
"""
Modul Pengambilan Titik Panas NASA FIRMS (VIIRS NOAA-20/NOAA-21 NRT & SP).
Sesuai ARSITEKTUR.md Bagian 3, docs/DESAIN_TITIK_PANAS_HULU.md, dan docs/DAFTAR_API.md.
JANGAN PERNAH mengekspos API key ke log atau keluaran konsol.
"""

import argparse
import csv
import io
import json
import os
import sys
import urllib.request
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple, Union

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config import get_firms_map_key

# Bounding box wilayah [min_lon, min_lat, max_lon, max_lat]
BBOX_AREAS = {
    "riau": "100.0,-1.1,104.0,2.5",
    "kalteng": "111.0,-3.5,116.0,0.8",
}

# Produksi NRT VIIRS Suomi NPP resmi berhenti 2 November 2026 pukul 13:00 UTC.
TANGGAL_HENTI_SNPP_NRT = "2026-11-02"
TANGGAL_BATAS_ARSIP_SP = "2025-01-01"

ATURAN_SUMBER_FIRMS: Dict[str, List[str]] = {
    "historis_sp": ["VIIRS_SNPP_SP"],
    "transisi_nrt": ["VIIRS_NOAA20_NRT", "VIIRS_NOAA21_NRT"],
    "terkini_nrt": ["VIIRS_NOAA20_NRT", "VIIRS_NOAA21_NRT"],
    "kandidat_sp": ["VIIRS_NOAA20_SP", "VIIRS_NOAA21_SP", "VIIRS_SNPP_SP"],
}

_SAT_MAP = {
    "N": "SNPP",
    "SNPP": "SNPP",
    "N20": "NOAA-20",
    "1": "NOAA-20",
    "NOAA-20": "NOAA-20",
    "N21": "NOAA-21",
    "2": "NOAA-21",
    "NOAA-21": "NOAA-21",
}


def _normalisasi_satelit(raw_sat: str, source: str) -> str:
    kode = (raw_sat or "").strip().upper()
    if kode in _SAT_MAP:
        return _SAT_MAP[kode]
    src_u = source.upper()
    if "NOAA20" in src_u:
        return "NOAA-20"
    if "NOAA21" in src_u:
        return "NOAA-21"
    if "SNPP" in src_u:
        return "SNPP"
    return kode or "UNKNOWN"


def cek_ketersediaan_firms(
    key: str,
    sensor: str = "all",
    opener: Optional[Callable[..., Any]] = None,
) -> Dict[str, Tuple[str, str]]:
    """
    Mengambil rentang tanggal (min_date, max_date) dari endpoint data_availability FIRMS.
    Kunci API selalu disamarkan bila terjadi galat.
    """
    url = f"https://firms.modaps.eosdis.nasa.gov/api/data_availability/csv/{key}/{sensor}"
    req = urllib.request.Request(url, headers={"User-Agent": "Upwind/0.1"})
    open_fn = opener or urllib.request.urlopen
    try:
        with open_fn(req, timeout=30) as resp:
            text = resp.read().decode("utf-8")
    except Exception as exc:
        sanitized = str(exc).replace(key, "***KEY***")
        raise RuntimeError(f"Gagal memeriksa ketersediaan FIRMS: {sanitized}")

    hasil: Dict[str, Tuple[str, str]] = {}
    for row in csv.DictReader(io.StringIO(text.strip())):
        did = (row.get("data_id") or "").strip()
        dmin = (row.get("min_date") or "").strip()
        dmax = (row.get("max_date") or "").strip()
        if did and dmin and dmax:
            hasil[did] = (dmin, dmax)
    return hasil


def pilih_sumber_firms(
    date_str: str,
    source: Optional[Union[str, Iterable[str]]] = None,
    availability: Optional[Dict[str, Tuple[str, str]]] = None,
) -> List[str]:
    """
    Memilih daftar sumber FIRMS berdasarkan tanggal atau argumen eksplisit.
    - Bila `source` diberikan, memakai nilai tersebut (mendukung string dipisah koma).
    - Bila `availability` diberikan dan `date_str < TANGGAL_BATAS_ARSIP_SP`, memilih
      sumber SP yang rentang (min_date, max_date)-nya mencakup `date_str`.
    - Tanggal terkini / >= 2025-01-01 memakai NOAA-20 dan NOAA-21 NRT (tidak pernah
      memilih VIIRS_SNPP_NRT yang berhenti 2 Nov 2026 13:00 UTC).
    """
    if source is not None:
        if isinstance(source, str):
            return [s.strip() for s in source.split(",") if s.strip()]
        return [str(s).strip() for s in source if str(s).strip()]

    if availability:
        if date_str < TANGGAL_BATAS_ARSIP_SP:
            sp_cocok = [
                src
                for src in ATURAN_SUMBER_FIRMS["kandidat_sp"]
                if src in availability and availability[src][0] <= date_str <= availability[src][1]
            ]
            if sp_cocok:
                return sp_cocok
        nrt_cocok = [
            src
            for src in ATURAN_SUMBER_FIRMS["terkini_nrt"]
            if src in availability and availability[src][0] <= date_str <= availability[src][1]
        ]
        if nrt_cocok:
            return nrt_cocok

    if date_str < TANGGAL_BATAS_ARSIP_SP:
        return list(ATURAN_SUMBER_FIRMS["historis_sp"])
    if date_str < TANGGAL_HENTI_SNPP_NRT:
        return list(ATURAN_SUMBER_FIRMS["transisi_nrt"])
    return list(ATURAN_SUMBER_FIRMS["terkini_nrt"])


def gabung_hotspot_multisat(daftar_per_sumber: List[List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
    """
    Menggabungkan daftar hotspot dari beberapa satelit (mis. NOAA-20 + NOAA-21)
    TANPA melakukan deduplikasi, sambil mempertahankan satelit dan sumber asal.
    """
    gabungan: List[Dict[str, Any]] = []
    for item_list in daftar_per_sumber:
        gabungan.extend(item_list)
    gabungan.sort(key=lambda x: (str(x.get("time_utc", "")), str(x.get("satellite", "")), str(x.get("id", ""))))
    return gabungan


def _konversi_csv_firms(
    text: str,
    region_id: str,
    date_str: str,
    source: str,
) -> List[Dict[str, Any]]:
    reader = csv.DictReader(io.StringIO(text))
    hotspots: List[Dict[str, Any]] = []
    conf_map = {"l": "low", "n": "nominal", "h": "high"}
    for idx, r in enumerate(reader):
        acq_date = r.get("acq_date", date_str)
        acq_time = r.get("acq_time", "0000").zfill(4)
        hh, mm = acq_time[:2], acq_time[2:]
        time_utc = f"{acq_date}T{hh}:{mm}:00Z"
        sat_name = _normalisasi_satelit(r.get("satellite", ""), source)

        raw_conf = r.get("confidence", "nominal")
        conf = conf_map.get(raw_conf.lower(), raw_conf)

        hp = {
            "id": f"hp_{region_id}_{sat_name}_{acq_date.replace('-', '')}_{acq_time}_{idx:04d}",
            "time_utc": time_utc,
            "lat": round(float(r["latitude"]), 5),
            "lon": round(float(r["longitude"]), 5),
            "source": f"NASA_FIRMS_{source}",
            "firms_source": source,
            "satellite": sat_name,
            "confidence": conf,
            "frp": float(r.get("frp", 0.0) or 0.0),
            "is_peat": False,
            "is_mock": False,
        }
        hotspots.append(hp)
    return hotspots


def unduh_hotspot_firms(
    region_id: str,
    date_str: str,
    source: Optional[Union[str, Iterable[str]]] = None,
    days: int = 1,
    out_dir: Optional[str] = None,
    overwrite: bool = False,
    availability: Optional[Dict[str, Tuple[str, str]]] = None,
    opener: Optional[Callable[..., Any]] = None,
) -> List[Dict[str, Any]]:
    """
    Mengunduh titik panas dari NASA FIRMS API dan mengonversi ke format kontrak data Hotspot.
    Kompatibel mundur dengan pemanggil lama; bila `out_dir` memiliki berkas cache
    yang sudah ada dan `overwrite=False`, berkas lama tidak ditimpa.
    """
    area = BBOX_AREAS.get(region_id)
    if not area:
        raise ValueError(f"Wilayah tidak dikenal: {region_id}")

    out_file = os.path.join(out_dir, f"hotspot_{region_id}_{date_str}.json") if out_dir else None
    if out_file and os.path.exists(out_file) and not overwrite:
        with open(out_file, "r", encoding="utf-8") as f:
            return json.load(f)

    key = get_firms_map_key()
    if not key:
        raise ValueError("FIRMS_MAP_KEY tidak ditemukan di environment")

    sources = pilih_sumber_firms(date_str, source=source, availability=availability)
    open_fn = opener or urllib.request.urlopen

    per_sumber: List[List[Dict[str, Any]]] = []
    for src in sources:
        url = f"https://firms.modaps.eosdis.nasa.gov/api/area/csv/{key}/{src}/{area}/{days}/{date_str}"
        req = urllib.request.Request(url, headers={"User-Agent": "Upwind/0.1"})
        try:
            with open_fn(req, timeout=45) as resp:
                text = resp.read().decode("utf-8")
        except Exception as exc:
            sanitized = str(exc).replace(key, "***KEY***")
            raise RuntimeError(f"Gagal mengunduh data FIRMS ({src}): {sanitized}")
        per_sumber.append(_konversi_csv_firms(text, region_id=region_id, date_str=date_str, source=src))

    hotspots = gabung_hotspot_multisat(per_sumber)

    if out_file and out_dir:
        os.makedirs(out_dir, exist_ok=True)
        with open(out_file, "w", encoding="utf-8") as f:
            json.dump(hotspots, f, indent=2, ensure_ascii=False)

    return hotspots


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Unduh titik panas NASA FIRMS (NOAA-20/21 & SP).")
    parser.add_argument("--wilayah", default="riau", choices=sorted(BBOX_AREAS.keys()), help="Wilayah target.")
    parser.add_argument("--tanggal", required=True, help="Tanggal akhir YYYY-MM-DD.")
    parser.add_argument("--sumber", default=None, help="Override sumber FIRMS (dapat dipisah koma).")
    parser.add_argument("--hari", type=int, default=1, help="Rentang hari 1..5.")
    parser.add_argument("--out-dir", default=None, help="Direktori cache JSON keluaran.")
    parser.add_argument("--timpa", action="store_true", help="Timpa berkas cache jika sudah ada.")
    args = parser.parse_args(argv)

    hps = unduh_hotspot_firms(
        region_id=args.wilayah,
        date_str=args.tanggal,
        source=args.sumber,
        days=args.hari,
        out_dir=args.out_dir,
        overwrite=args.timpa,
    )
    print(f"[{args.wilayah}] {args.tanggal}: {len(hps)} titik panas")
    return 0


if __name__ == "__main__":
    sys.exit(main())
