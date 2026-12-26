# -*- coding: utf-8 -*-
"""
Peringkas log pemantauan API JSONL (`tools/uji_api/ringkas_pantau.py`).

Menghitung persentase sukses, latensi median/p95, tempo pembaruan terukur
(selisih waktu antar stempel data terbaru yang BERBEDA), dan kelambatan
(waktu panggil - stempel data terbaru), lalu menulis laporan Markdown.
"""

import argparse
import json
import math
import statistics
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))
from pipeline.config import get_data_dir
from tools.uji_api.uji_api import DEFAULT_CONFIG_PATH, _parse_iso_utc, muat_konfigurasi_api

DEFAULT_PANTAU_IN = get_data_dir() / "pantau_api"
DEFAULT_LAPORAN_DIR = Path(__file__).resolve().parents[2] / "docs" / "laporan"


def _persentil(vals: List[float], p: float) -> Optional[float]:
    if not vals:
        return None
    s = sorted(vals)
    idx = min(len(s) - 1, max(0, math.ceil((p / 100.0) * len(s)) - 1))
    return float(s[idx])


def muat_log_jsonl(in_dir: Path) -> List[Dict[str, Any]]:
    """Membaca seluruh berkas `*.jsonl` dari `in_dir`."""
    if not in_dir.exists():
        return []
    records: List[Dict[str, Any]] = []
    for fp in sorted(in_dir.glob("*.jsonl")):
        for line in fp.read_text(encoding="utf-8").splitlines():
            s = line.strip()
            if not s:
                continue
            records.append(json.loads(s))
    return records


def hitung_ringkasan_api(
    records: List[Dict[str, Any]],
    klaim_resmi: Optional[Dict[str, str]] = None,
) -> Dict[str, Dict[str, Any]]:
    """Menghitung metrik ringkasan per API dari daftar rekaman JSONL."""
    by_api: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for r in records:
        by_api[str(r["api"])].append(r)

    klaim_map = klaim_resmi or {}
    hasil: Dict[str, Dict[str, Any]] = {}

    for api_name, items in sorted(by_api.items()):
        items_sorted = sorted(items, key=lambda x: str(x.get("called_at_utc", "")))
        n_total = len(items_sorted)
        n_pass = sum(1 for x in items_sorted if x.get("status") == "PASS")
        sukses_pct = (100.0 * n_pass / n_total) if n_total else 0.0

        latencies = [float(x["latency_ms"]) for x in items_sorted if x.get("latency_ms") is not None and x.get("status") == "PASS"]
        lat_med = statistics.median(latencies) if latencies else None
        lat_p95 = _persentil(latencies, 95.0)

        # Tempo pembaruan: selisih antar stempel waktu data terbaru yang BERBEDA secara berurutan
        distinct_dts: List[datetime] = []
        lags_min: List[float] = []
        for x in items_sorted:
            if x.get("status") != "PASS":
                continue
            dt_call = _parse_iso_utc(str(x.get("called_at_utc", "")))
            dt_data = _parse_iso_utc(str(x.get("latest_data_utc", ""))) if x.get("latest_data_utc") else None
            if dt_call and dt_data:
                lags_min.append((dt_call - dt_data).total_seconds() / 60.0)
            if dt_data:
                if not distinct_dts or dt_data != distinct_dts[-1]:
                    distinct_dts.append(dt_data)

        tempos_min = [
            (distinct_dts[i] - distinct_dts[i - 1]).total_seconds() / 60.0
            for i in range(1, len(distinct_dts))
            if (distinct_dts[i] - distinct_dts[i - 1]).total_seconds() > 0
        ]

        hasil[api_name] = {
            "total": n_total,
            "pass": n_pass,
            "sukses_pct": round(sukses_pct, 2),
            "lat_median_ms": round(lat_med, 2) if lat_med is not None else None,
            "lat_p95_ms": round(lat_p95, 2) if lat_p95 is not None else None,
            "n_distinct_stamps": len(distinct_dts),
            "tempo_min_menit": round(min(tempos_min), 2) if tempos_min else None,
            "tempo_median_menit": round(statistics.median(tempos_min), 2) if tempos_min else None,
            "tempo_max_menit": round(max(tempos_min), 2) if tempos_min else None,
            "lag_median_menit": round(statistics.median(lags_min), 2) if lags_min else None,
            "lag_p95_menit": round(_persentil(lags_min, 95.0), 2) if lags_min else None,
            "klaim_tempo_resmi": klaim_map.get(api_name, "-"),
        }

    return hasil


def format_laporan_markdown(ringkasan: Dict[str, Dict[str, Any]], tanggal_str: str) -> str:
    """Memformat ringkasan pantau API menjadi tabel Markdown."""
    lines = [
        f"# Ringkasan Pemantauan API Upwind ({tanggal_str})",
        "",
    ]
    if not ringkasan:
        lines.append("belum ada data pantau")
        lines.append("")
        return "\n".join(lines)

    lines.extend([
        "| API | Panggilan (Pass/Total) | Sukses (%) | Latensi Median / p95 (ms) | Tempo Terukur Min / Med / Maks (menit) | Kelambatan Med / p95 (menit) | Klaim Tempo Resmi |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :--- |",
    ])
    fmt = lambda v: f"{v:.1f}" if v is not None else "-"
    for api_name, r in sorted(ringkasan.items()):
        lat_str = f"{fmt(r['lat_median_ms'])} / {fmt(r['lat_p95_ms'])}"
        tempo_str = f"{fmt(r['tempo_min_menit'])} / {fmt(r['tempo_median_menit'])} / {fmt(r['tempo_max_menit'])}"
        lag_str = f"{fmt(r['lag_median_menit'])} / {fmt(r['lag_p95_menit'])}"
        lines.append(
            f"| `{api_name}` | {r['pass']}/{r['total']} | {r['sukses_pct']:.1f}% | "
            f"{lat_str} | {tempo_str} | {lag_str} | {r['klaim_tempo_resmi']} |"
        )
    lines.append("")
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Ringkas log JSONL pantau API ke tabel Markdown.")
    parser.add_argument("--in-dir", type=Path, default=DEFAULT_PANTAU_IN, help="Direktori berisi *.jsonl.")
    parser.add_argument("--out", type=Path, default=None, help="Berkas Markdown keluaran.")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG_PATH, help="Jalur berkas api.json.")
    args = parser.parse_args(argv)

    apis = muat_konfigurasi_api(args.config)
    klaim_map = {k: str(v.get("klaim_tempo_resmi", "-")) for k, v in apis.items()}
    records = muat_log_jsonl(args.in_dir)
    ringkasan = hitung_ringkasan_api(records, klaim_resmi=klaim_map)

    tanggal_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    out_path = args.out or (DEFAULT_LAPORAN_DIR / f"{tanggal_str}_ringkasan-pantau-api.md")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    md = format_laporan_markdown(ringkasan, tanggal_str)
    out_path.write_text(md, encoding="utf-8")
    print(f"Ringkasan pantau API ditulis ke: {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
