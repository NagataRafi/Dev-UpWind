# -*- coding: utf-8 -*-
"""Sel uji kecepatan unduhan AWS Himawari publik di Kaggle (Internet ON, Accelerator None).

Tempel isi berkas ini ke satu sel notebook Kaggle (CPU, tanpa GPU, tanpa token/kunci)
untuk mengukur laju unduh aktual (MB/s) satu objek kecil B13 FLDK S0610 (~6 MB)
menggunakan pola kunci yang sama dengan scripts/segmentasi_s1/unduh_dan_bangun_s1.py.

Tidak memakai adegan set uji terkunci (uji_v1.json); menggunakan slot historis publik
Himawari-9 (2023-10-02 03:00 UTC) dan menghapus berkas sementara setelah selesai ukur.
"""
from __future__ import annotations

import hashlib
import re
import tempfile
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import List


def daftar_objek_s3_himawari(sat: str, date_str: str, hhmm: str) -> List[str]:
    d_slash = date_str.replace("-", "/")
    pfx = f"AHI-L1b-FLDK/{d_slash}/{hhmm}/"
    url = f"https://{sat}.s3.amazonaws.com/?list-type=2&prefix={urllib.parse.quote(pfx)}&max-keys=300"
    with urllib.request.urlopen(url, timeout=30) as resp:
        xml = resp.read().decode("utf-8", errors="replace")
    return re.findall(r"<Key>([^<]+)</Key>", xml)


def pilih_satu_objek_kecil(keys: List[str], band: int = 13, seg: str = "S0610") -> str:
    cands = [
        k for k in keys
        if re.search(rf"_B{band:02d}_FLDK_R\d\d_{seg}\.DAT\.bz2$", k)
    ]
    if not cands:
        # Fallback jika adegan satu-segmen (S0101)
        cands = [k for k in keys if re.search(rf"_B{band:02d}_FLDK_R\d\d_S\d+\.DAT\.bz2$", k)]
    if not cands:
        raise FileNotFoundError(f"Tidak menemukan objek B{band:02d} ({seg}) di listing S3.")
    # Pilih resolusi R20 bila tersedia agar ukuran paling kecil (~6 MB)
    for res in ("R20", "R10", "R05"):
        match = sorted(k for k in cands if f"_{res}_" in k)
        if match:
            return match[0]
    return sorted(cands)[0]


def uji_kecepatan_aws_himawari(
    sat: str = "noaa-himawari9",
    date_str: str = "2023-10-02",
    hhmm: str = "0300",
    band: int = 13,
    seg: str = "S0610",
) -> dict:
    t_list0 = time.perf_counter()
    keys = daftar_objek_s3_himawari(sat, date_str, hhmm)
    t_list_s = time.perf_counter() - t_list0
    key = pilih_satu_objek_kecil(keys, band=band, seg=seg)
    url = f"https://{sat}.s3.amazonaws.com/{key}"

    h = hashlib.sha256()
    n_bytes = 0
    t0 = time.perf_counter()
    with tempfile.NamedTemporaryFile(suffix=".DAT.bz2", delete=True) as tmp:
        with urllib.request.urlopen(url, timeout=120) as resp:
            status = getattr(resp, "status", 200)
            while True:
                chunk = resp.read(1 << 20)
                if not chunk:
                    break
                tmp.write(chunk)
                h.update(chunk)
                n_bytes += len(chunk)
    dt = max(time.perf_counter() - t0, 1e-6)
    mb_dec = n_bytes / 1e6
    mib = n_bytes / (1024**2)
    hasil = {
        "sat": sat,
        "date_utc": date_str,
        "time_utc": hhmm,
        "key": key,
        "http_status": status,
        "listing_sec": round(t_list_s, 3),
        "bytes": n_bytes,
        "mb_decimal": round(mb_dec, 3),
        "download_sec": round(dt, 3),
        "speed_mb_per_s": round(mb_dec / dt, 3),
        "speed_mib_per_s": round(mib / dt, 3),
        "sha256": h.hexdigest(),
    }
    print("=== HASIL UJI KECEPATAN AWS HIMAWARI (KAGGLE CPU) ===")
    for k, v in hasil.items():
        print(f"{k}: {v}")
    # Estimasi kasar waktu unduh 74,73 GB raw S1 (jika laju konstan)
    est_jam = (74.73 * 1000.0) / max(mb_dec / dt, 1e-6) / 3600.0
    print(f"estimasi_74_73_GB_raw_jam (ekstrapolasi kasar 1 berkas): {est_jam:.2f} jam")
    return hasil


if __name__ == "__main__":
    uji_kecepatan_aws_himawari()
