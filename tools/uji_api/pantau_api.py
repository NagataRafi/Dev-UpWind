# -*- coding: utf-8 -*-
"""
Pemantau berkala API Upwind (`tools/uji_api/pantau_api.py`).

Memanggil tiap API sesuai `interval_menit` pada `api.json`, menulis log JSONL
ke direktori luar repositori (bawaan `D:/upwind_data/pantau_api`), dan menangani
Ctrl+C (SIGINT) dengan aman untuk mencetak ringkasan terakhir.
"""

import argparse
import json
import signal
import sys
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))
from pipeline.config import get_data_dir
from tools.uji_api.uji_api import DEFAULT_CONFIG_PATH, muat_konfigurasi_api, periksa_satu_api

DEFAULT_PANTAU_OUT = get_data_dir() / "pantau_api"


def tulis_baris_jsonl(out_dir: Path, hasil: Dict[str, Any]) -> Path:
    """Menambahkan satu baris hasil pantau ke `<out_dir>/<api>_<YYYY-MM-DD>.jsonl`."""
    out_dir.mkdir(parents=True, exist_ok=True)
    tanggal = str(hasil["called_at_utc"])[:10]
    fp = out_dir / f"{hasil['api']}_{tanggal}.jsonl"
    record = {
        "called_at_utc": hasil["called_at_utc"],
        "api": hasil["api"],
        "status": hasil["status"],
        "ok": hasil["ok"],
        "http_status": hasil["http_status"],
        "latency_ms": hasil["latency_ms"],
        "size_bytes": hasil["size_bytes"],
        "n_records": hasil["n_records"],
        "latest_data_utc": hasil["latest_data_utc"],
        "meta": hasil.get("meta", {}),
        "error": hasil.get("error"),
    }
    with open(fp, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")
    return fp


def pantau_berkala(
    apis: Dict[str, Dict[str, Any]],
    out_dir: Path = DEFAULT_PANTAU_OUT,
    jam: float = 24.0,
    sekali: bool = False,
    http_get=None,
    sleep_fn=time.sleep,
) -> Dict[str, Dict[str, int]]:
    """Menjalankan loop pemantauan hingga durasi `jam` atau sinyal berhenti."""
    stop_flag = {"stop": False}

    def _handle_signal(signum, frame):
        stop_flag["stop"] = True

    prev_sigint = signal.getsignal(signal.SIGINT)
    signal.signal(signal.SIGINT, _handle_signal)

    stats: Dict[str, Dict[str, int]] = defaultdict(lambda: {"total": 0, "pass": 0, "fail": 0, "dilewati": 0})
    next_due: Dict[str, float] = {name: 0.0 for name in apis}
    t_start = time.monotonic()
    deadline = t_start + max(0.0, jam) * 3600.0

    try:
        while not stop_flag["stop"]:
            now_mono = time.monotonic()
            if not sekali and now_mono >= deadline:
                break

            due_apis = [name for name in apis if now_mono >= next_due[name]]
            for name in due_apis:
                if stop_flag["stop"]:
                    break
                res = periksa_satu_api(name, apis[name], http_get=http_get)
                tulis_baris_jsonl(out_dir, res)
                stats[name]["total"] += 1
                if res["status"] == "PASS":
                    stats[name]["pass"] += 1
                elif res["status"] == "DILEWATI":
                    stats[name]["dilewati"] += 1
                else:
                    stats[name]["fail"] += 1

                interval_sec = float(apis[name].get("interval_menit", 15)) * 60.0
                next_due[name] = time.monotonic() + interval_sec
                print(
                    f"[{res['called_at_utc']}] {name}: {res['status']} "
                    f"(lat={res['latency_ms']:.1f}ms, latest={res['latest_data_utc'] or '-'})"
                )

            if sekali:
                break

            if not stop_flag["stop"]:
                earliest = min(next_due.values()) if next_due else (time.monotonic() + 5.0)
                wait_sec = min(max(1.0, earliest - time.monotonic()), max(0.5, deadline - time.monotonic()), 10.0)
                if wait_sec > 0:
                    sleep_fn(wait_sec)
    finally:
        signal.signal(signal.SIGINT, prev_sigint)
        print("\n=== Ringkasan Sesi Pantau API ===")
        for name, st in sorted(stats.items()):
            print(f"  {name}: total={st['total']}, pass={st['pass']}, fail={st['fail']}, dilewati={st['dilewati']}")

    return {k: dict(v) for k, v in stats.items()}


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Pemantau berkala API Upwind ke JSONL.")
    parser.add_argument("--jam", type=float, default=24.0, help="Durasi pemantauan dalam jam (bawaan: 24).")
    parser.add_argument("--out", type=Path, default=DEFAULT_PANTAU_OUT, help="Direktori keluaran JSONL.")
    parser.add_argument("--api", action="append", help="Filter nama API tertentu (opsional).")
    parser.add_argument("--lewati", action="append", help="Nama API yang dilewati (mis. dasbor atau dasbor_lokal).")
    parser.add_argument("--sekali", action="store_true", help="Jalankan satu putaran lalu selesai.")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG_PATH, help="Jalur berkas api.json.")
    args = parser.parse_args(argv)

    apis = muat_konfigurasi_api(args.config)
    alias = {"dasbor": "dasbor_lokal"}
    lewati_set = {alias.get(p.strip(), p.strip()) for item in (args.lewati or []) for p in item.split(",") if p.strip()}
    if args.api:
        selected = {}
        for item in args.api:
            for part in item.split(","):
                name = part.strip()
                if name:
                    if name not in apis:
                        print(f"API tidak dikenal: {name}", file=sys.stderr)
                        return 2
                    if name not in lewati_set:
                        selected[name] = apis[name]
        apis = selected
    elif lewati_set:
        apis = {k: v for k, v in apis.items() if k not in lewati_set}

    pantau_berkala(apis=apis, out_dir=args.out, jam=args.jam, sekali=args.sekali)
    return 0


if __name__ == "__main__":
    sys.exit(main())
