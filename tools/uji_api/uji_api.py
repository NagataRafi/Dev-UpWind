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
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import quote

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
        ok, keys, _, _, err = _parse_s3_xml_halaman(isi_teks, list(cfg.get("tag_wajib", [])))
        if not ok:
            return False, 0, None, meta, err
        latest_iso = _ekstrak_latest_himawari_dari_keys(keys)
        return True, len(keys), latest_iso, meta, None

    return False, 0, None, meta, f"Format tidak dikenal: {fmt}"


def _parse_s3_xml_halaman(isi_teks: str, tag_wajib: List[str]) -> Tuple[bool, List[str], bool, Optional[str], Optional[str]]:
    """Mem-parsing satu halaman XML S3 ListBucketResult (termasuk status paginasi)."""
    try:
        root = ET.fromstring(isi_teks)
    except ET.ParseError as exc:
        return False, [], False, None, f"XML S3 tidak valid: {exc}"
    ns_strip = lambda tag: tag.split("}", 1)[-1]
    if ns_strip(root.tag) != "ListBucketResult":
        return False, [], False, None, f"Tag root bukan ListBucketResult: {root.tag}"
    present_tags = {ns_strip(el.tag) for el in root}
    hilang = [t for t in tag_wajib if t not in present_tags]
    if hilang:
        return False, [], False, None, f"Tag XML S3 wajib hilang: {hilang}"

    keys = [el.text or "" for el in root.iter() if ns_strip(el.tag) == "Key"]
    is_truncated = False
    next_token: Optional[str] = None
    for el in root:
        tname = ns_strip(el.tag)
        if tname == "IsTruncated" and (el.text or "").strip().lower() == "true":
            is_truncated = True
        elif tname == "NextContinuationToken" and el.text:
            next_token = el.text.strip()
    return True, keys, is_truncated, next_token, None


def _ekstrak_latest_himawari_dari_keys(keys: List[str]) -> Optional[str]:
    latest_dt: Optional[datetime] = None
    for k in keys:
        m = _HIMAWARI_KEY_RE.search(k)
        if m:
            try:
                dt = datetime.strptime(f"{m.group(1)}_{m.group(2)}", "%Y%m%d_%H%M").replace(tzinfo=timezone.utc)
                if latest_dt is None or dt > latest_dt:
                    latest_dt = dt
            except ValueError:
                pass
    return latest_dt.strftime("%Y-%m-%dT%H:%M:%SZ") if latest_dt else None


def _format_url_untuk_waktu(url_template: str, kunci_nilai: Optional[str], dt_utc: datetime) -> str:
    return url_template.format(
        MAP_KEY=kunci_nilai or "",
        UTC_YYYY=dt_utc.strftime("%Y"),
        UTC_MM=dt_utc.strftime("%m"),
        UTC_DD=dt_utc.strftime("%d"),
        UTC_HH=dt_utc.strftime("%H"),
    )


def _ambil_s3_terpaginasi(
    base_url: str,
    tag_wajib: List[str],
    getter,
    timeout: float,
    max_pages: int = 50,
) -> Tuple[bool, int, int, int, Optional[str], Dict[str, Any], Optional[str]]:
    """Mengambil seluruh halaman listing S3 menggunakan ContinuationToken."""
    all_keys: List[str] = []
    total_size = 0
    pages = 0
    token: Optional[str] = None
    last_http = 200
    headers = {"User-Agent": "Upwind-API-Monitor/1.0"}

    while pages < max_pages:
        pages += 1
        req_url = base_url if not token else f"{base_url}&continuation-token={quote(token, safe='')}"
        resp = getter(req_url, timeout=timeout, headers=headers)
        last_http = resp.status_code
        size_b = len(resp.content) if getattr(resp, "content", None) is not None else len(resp.text.encode("utf-8"))
        total_size += size_b
        if resp.status_code != 200:
            snippet = (resp.text or "").strip().replace("\n", " ")[:120]
            msg = f"HTTP {resp.status_code}: {snippet}" if snippet else f"HTTP {resp.status_code}"
            return False, resp.status_code, total_size, len(all_keys), None, {"pages": pages}, msg

        ok, keys, is_trunc, next_tok, err = _parse_s3_xml_halaman(resp.text, tag_wajib)
        if not ok:
            return False, last_http, total_size, len(all_keys), None, {"pages": pages}, err
        all_keys.extend(keys)
        if not is_trunc or not next_tok:
            break
        token = next_tok

    latest_iso = _ekstrak_latest_himawari_dari_keys(all_keys)
    return True, last_http, total_size, len(all_keys), latest_iso, {"pages": pages}, None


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

    url_tpl = cfg["url_template"]
    url = _format_url_untuk_waktu(url_tpl, kunci_nilai, sekarang)
    getter = http_get or requests.get
    t0 = time.perf_counter()
    try:
        if cfg.get("format") == "s3_xml":
            tag_wajib = list(cfg.get("tag_wajib", []))
            ok, http_st, size_bytes, n_rec, latest_iso, meta, err = _ambil_s3_terpaginasi(
                url, tag_wajib, getter, timeout=timeout
            )
            # Jika tepat pergantian jam UTC (HH:00) dan jam ini masih kosong, coba jam UTC sebelumnya
            if ok and n_rec == 0 and "{UTC_HH}" in url_tpl:
                prev_url = _format_url_untuk_waktu(url_tpl, kunci_nilai, sekarang - timedelta(hours=1))
                ok, http_st, size_b2, n_rec, latest_iso, meta, err = _ambil_s3_terpaginasi(
                    prev_url, tag_wajib, getter, timeout=timeout
                )
                size_bytes += size_b2
            latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        else:
            resp = getter(url, timeout=timeout, headers={"User-Agent": "Upwind-API-Monitor/1.0"})
            latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            http_st = resp.status_code
            size_bytes = len(resp.content) if getattr(resp, "content", None) is not None else len(resp.text.encode("utf-8"))
            if resp.status_code != 200:
                snippet = (resp.text or "").strip().replace("\n", " ")[:120]
                msg = f"HTTP {resp.status_code}: {snippet}" if snippet else f"HTTP {resp.status_code}"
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
                    "error": samarkan_kunci(msg, kunci_nilai),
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
            "http_status": http_st,
            "latency_ms": latency_ms,
            "size_bytes": size_bytes,
            "n_records": n_rec,
            "latest_data_utc": latest_iso,
            "freshness_minutes": freshness,
            "meta": meta,
            "error": samarkan_kunci(err, kunci_nilai) if err else None,
        }
    except requests.exceptions.ConnectionError as exc:
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        if nama_api == "dasbor_lokal" or "localhost" in url or "127.0.0.1" in url:
            return {
                "called_at_utc": called_iso,
                "api": nama_api,
                "status": "DILEWATI",
                "ok": True,
                "http_status": None,
                "latency_ms": latency_ms,
                "size_bytes": 0,
                "n_records": 0,
                "latest_data_utc": None,
                "freshness_minutes": None,
                "meta": {},
                "error": "dilewati: dasbor tidak aktif",
            }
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


def _normalisasi_daftar_lewati(lewati_args: Optional[List[str]]) -> set:
    alias = {"dasbor": "dasbor_lokal"}
    out = set()
    for item in lewati_args or []:
        for part in item.split(","):
            s = part.strip()
            if s:
                out.add(alias.get(s, s))
    return out


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Uji kesehatan API Upwind (one-shot).")
    parser.add_argument("--api", action="append", help="Nama API yang diuji (dapat diulang).")
    parser.add_argument("--lewati", action="append", help="Nama API yang dilewati (mis. dasbor atau dasbor_lokal).")
    parser.add_argument("--semua", action="store_true", help="Uji seluruh API di konfigurasi.")
    parser.add_argument("--json", action="store_true", help="Keluarkan hasil dalam format JSON.")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG_PATH, help="Jalur berkas api.json.")
    args = parser.parse_args(argv)

    apis = muat_konfigurasi_api(args.config)
    lewati_set = _normalisasi_daftar_lewati(args.lewati)
    if args.semua or not args.api:
        target_names = [n for n in apis.keys() if n not in lewati_set]
    else:
        target_names = []
        for item in args.api:
            for part in item.split(","):
                name = part.strip()
                if name:
                    if name not in apis:
                        print(f"API tidak dikenal: {name}", file=sys.stderr)
                        return 2
                    if name not in lewati_set:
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
