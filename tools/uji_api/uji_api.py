# -*- coding: utf-8 -*-
"""
Uji kesehatan satu kali (one-shot) untuk API eksternal dan internal Upwind.

Hanya menggunakan `requests` dan pustaka standar Python.
Kunci API dibaca dari variabel lingkungan saat runtime dan disamarkan di seluruh log.
"""

import argparse
import csv
import io
import json
import os
import re
import sys
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests

DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent / "api.json"
_HIMAWARI_KEY_RE = re.compile(r"HS_H0[89]_(\d{8})_(\d{4})_")
_FIRMS_URL_KEY_RE = re.compile(r"(/api/area/(?:csv|json)/)([^/]+)(/)")


def samarkan_kunci(teks: str, kunci: Optional[str] = None) -> str:
    """Menyamarkan kunci API dari string/pesan galat agar tidak pernah bocor ke log."""
    hasil = str(teks)
    if kunci:
        hasil = hasil.replace(kunci, "***")
    hasil = _FIRMS_URL_KEY_RE.sub(r"\1***\3", hasil)
    return hasil


def muat_konfigurasi_api(config_path: Path = DEFAULT_CONFIG_PATH) -> Dict[str, Dict[str, Any]]:
    """Memuat konfigurasi API dari JSON (tanpa menyimpan rahasia)."""
    data = json.loads(Path(config_path).read_text(encoding="utf-8"))
    return dict(data.get("apis", {}))


def _parse_iso_utc(s: str) -> Optional[datetime]:
    if not s:
        return None
    s_clean = s.strip()
    if s_clean.endswith("Z"):
        s_clean = s_clean[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s_clean)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None


def validasi_dan_ekstrak_respons(
    nama_api: str,
    cfg: Dict[str, Any],
    isi_teks: str,
) -> Tuple[bool, int, Optional[str], Dict[str, Any], Optional[str]]:
    """
    Memvalidasi skema respons dan mengekstrak stempel waktu data terbaru (ISO-8601 UTC).

    Mengembalikan: `(ok, n_records, latest_data_utc, meta, error_msg)`.
    """
    fmt = cfg.get("format", "json")
    meta: Dict[str, Any] = {}

    if fmt == "csv":
        kolom_wajib = list(cfg.get("kolom_wajib", []))
        reader = csv.DictReader(io.StringIO(isi_teks.strip()))
        fieldnames = reader.fieldnames or []
        hilang = [k for k in kolom_wajib if k not in fieldnames]
        if hilang:
            return False, 0, None, meta, f"Kolom CSV wajib hilang: {hilang}"
        rows = list(reader)
        latest_dt: Optional[datetime] = None
        for row in rows:
            d_str = (row.get("acq_date") or "").strip()
            t_str = (row.get("acq_time") or "").strip().zfill(4)
            if len(d_str) == 10 and len(t_str) == 4 and t_str.isdigit():
                try:
                    dt = datetime.strptime(f"{d_str} {t_str}", "%Y-%m-%d %H%M").replace(tzinfo=timezone.utc)
                    if latest_dt is None or dt > latest_dt:
                        latest_dt = dt
                except ValueError:
                    pass
        latest_iso = latest_dt.strftime("%Y-%m-%dT%H:%M:%SZ") if latest_dt else None
        return True, len(rows), latest_iso, meta, None

    if fmt == "json":
        try:
            payload = json.loads(isi_teks)
        except json.JSONDecodeError as exc:
            return False, 0, None, meta, f"JSON tidak valid: {exc}"
        if not isinstance(payload, dict):
            return False, 0, None, meta, "Payload JSON bukan objek dict"
        kunci_wajib = list(cfg.get("kunci_wajib", []))
        hilang = [k for k in kunci_wajib if k not in payload]
        if hilang:
            return False, 0, None, meta, f"Kunci JSON wajib hilang: {hilang}"

        latest_iso = None
        if nama_api == "open_meteo" or "current" in payload:
            cur = payload.get("current") or {}
            if isinstance(cur, dict) and cur.get("time"):
                dt = _parse_iso_utc(str(cur["time"]))
                if dt:
                    latest_iso = dt.strftime("%Y-%m-%dT%H:%M:%SZ")
            if "generationtime_ms" in payload:
                meta["generationtime_ms"] = payload["generationtime_ms"]
            if "last_run" in payload:
                meta["last_run"] = payload["last_run"]
            n_rec = 1 if isinstance(cur, dict) and cur else 0
            return True, n_rec, latest_iso, meta, None

        # Dasbor lokal / JSON umum
        for cand in ("generated_at", "last_updated", "updated_at", "timestamp_utc"):
            if payload.get(cand):
                dt = _parse_iso_utc(str(payload[cand]))
                if dt:
                    latest_iso = dt.strftime("%Y-%m-%dT%H:%M:%SZ")
                    break
        regions = payload.get("regions")
        n_rec = len(regions) if isinstance(regions, (list, dict)) else 1
        return True, n_rec, latest_iso, meta, None

    if fmt == "s3_xml":
        try:
            root = ET.fromstring(isi_teks)
        except ET.ParseError as exc:
            return False, 0, None, meta, f"XML S3 tidak valid: {exc}"
        # Hilangkan namespace XML S3 jika ada
        ns_strip = lambda tag: tag.split("}", 1)[-1]
        if ns_strip(root.tag) != "ListBucketResult":
            return False, 0, None, meta, f"Tag root bukan ListBucketResult: {root.tag}"
        present_tags = {ns_strip(el.tag) for el in root}
        tag_wajib = list(cfg.get("tag_wajib", []))
        hilang = [t for t in tag_wajib if t not in present_tags]
        if hilang:
            return False, 0, None, meta, f"Tag XML S3 wajib hilang: {hilang}"

        keys = [el.text or "" for el in root.iter() if ns_strip(el.tag) == "Key"]
        latest_dt = None
        for k in keys:
            m = _HIMAWARI_KEY_RE.search(k)
            if m:
                try:
                    dt = datetime.strptime(f"{m.group(1)}_{m.group(2)}", "%Y%m%d_%H%M").replace(tzinfo=timezone.utc)
                    if latest_dt is None or dt > latest_dt:
                        latest_dt = dt
                except ValueError:
                    pass
        latest_iso = latest_dt.strftime("%Y-%m-%dT%H:%M:%SZ") if latest_dt else None
        return True, len(keys), latest_iso, meta, None

    return False, 0, None, meta, f"Format tidak dikenal: {fmt}"


def periksa_satu_api(
    nama_api: str,
    cfg: Dict[str, Any],
    http_get=None,
    timeout: float = 20.0,
    now_utc: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Menjalankan satu pemeriksaan HTTP + skema untuk sebuah API."""
    sekarang = now_utc or datetime.now(timezone.utc)
    called_iso = sekarang.strftime("%Y-%m-%dT%H:%M:%SZ")
    env_key_name = cfg.get("env_key")
    kunci_nilai = os.environ.get(env_key_name, "").strip() if env_key_name else None

    if env_key_name and not kunci_nilai:
        return {
            "called_at_utc": called_iso,
            "api": nama_api,
            "status": "DILEWATI",
            "ok": True,
            "http_status": None,
            "latency_ms": 0.0,
            "size_bytes": 0,
            "n_records": 0,
            "latest_data_utc": None,
            "freshness_minutes": None,
            "meta": {},
            "error": f"dilewati: tanpa kunci ({env_key_name})",
        }

    url = cfg["url_template"].format(
        MAP_KEY=kunci_nilai or "",
        UTC_YYYY=sekarang.strftime("%Y"),
        UTC_MM=sekarang.strftime("%m"),
        UTC_DD=sekarang.strftime("%d"),
    )
    getter = http_get or requests.get
    t0 = time.perf_counter()
    try:
        resp = getter(url, timeout=timeout, headers={"User-Agent": "Upwind-API-Monitor/1.0"})
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        size_bytes = len(resp.content) if getattr(resp, "content", None) is not None else len(resp.text.encode("utf-8"))
        if resp.status_code != 200:
            return {
                "called_at_utc": called_iso,
                "api": nama_api,
                "status": "FAIL",
                "ok": False,
                "http_status": resp.status_code,
                "latency_ms": latency_ms,
                "size_bytes": size_bytes,
                "n_records": 0,
                "latest_data_utc": None,
                "freshness_minutes": None,
                "meta": {},
                "error": samarkan_kunci(f"HTTP {resp.status_code}", kunci_nilai),
            }
        ok, n_rec, latest_iso, meta, err = validasi_dan_ekstrak_respons(nama_api, cfg, resp.text)
        freshness = None
        if latest_iso:
            dt_latest = _parse_iso_utc(latest_iso)
            if dt_latest:
                freshness = round((sekarang - dt_latest).total_seconds() / 60.0, 2)
        return {
            "called_at_utc": called_iso,
            "api": nama_api,
            "status": "PASS" if ok else "FAIL",
            "ok": ok,
            "http_status": resp.status_code,
            "latency_ms": latency_ms,
            "size_bytes": size_bytes,
            "n_records": n_rec,
            "latest_data_utc": latest_iso,
            "freshness_minutes": freshness,
            "meta": meta,
            "error": samarkan_kunci(err, kunci_nilai) if err else None,
        }
    except Exception as exc:
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return {
            "called_at_utc": called_iso,
            "api": nama_api,
            "status": "FAIL",
            "ok": False,
            "http_status": None,
            "latency_ms": latency_ms,
            "size_bytes": 0,
            "n_records": 0,
            "latest_data_utc": None,
            "freshness_minutes": None,
            "meta": {},
            "error": samarkan_kunci(str(exc), kunci_nilai),
        }


def cetak_tabel_hasil(hasil: List[Dict[str, Any]]) -> None:
    """Mencetak tabel PASS/FAIL/DILEWATI ke stdout."""
    header = f"{'API':<16} {'STATUS':<9} {'HTTP':<5} {'LAT(ms)':>8} {'SIZE(B)':>9} {'REK':>5} {'UMUR(mnt)':>10} {'CATATAN'}"
    print(header)
    print("-" * len(header))
    for r in hasil:
        http_s = str(r["http_status"]) if r["http_status"] is not None else "-"
        umur_s = f"{r['freshness_minutes']:.1f}" if r["freshness_minutes"] is not None else "-"
        cat = r["error"] or (r["latest_data_utc"] or "-")
        print(
            f"{r['api']:<16} {r['status']:<9} {http_s:<5} {r['latency_ms']:>8.1f} "
            f"{r['size_bytes']:>9} {r['n_records']:>5} {umur_s:>10} {cat}"
        )


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Uji kesehatan API Upwind (one-shot).")
    parser.add_argument("--api", action="append", help="Nama API yang diuji (dapat diulang).")
    parser.add_argument("--semua", action="store_true", help="Uji seluruh API di konfigurasi.")
    parser.add_argument("--json", action="store_true", help="Keluarkan hasil dalam format JSON.")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG_PATH, help="Jalur berkas api.json.")
    args = parser.parse_args(argv)

    apis = muat_konfigurasi_api(args.config)
    if args.semua or not args.api:
        target_names = list(apis.keys())
    else:
        target_names = []
        for item in args.api:
            for part in item.split(","):
                name = part.strip()
                if name:
                    if name not in apis:
                        print(f"API tidak dikenal: {name}", file=sys.stderr)
                        return 2
                    target_names.append(name)

    hasil = [periksa_satu_api(name, apis[name]) for name in target_names]
    if args.json:
        print(json.dumps(hasil, indent=2, ensure_ascii=False))
    else:
        cetak_tabel_hasil(hasil)

    ada_gagal = any(not r["ok"] for r in hasil)
    return 1 if ada_gagal else 0


if __name__ == "__main__":
    sys.exit(main())
