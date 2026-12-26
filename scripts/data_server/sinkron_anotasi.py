# -*- coding: utf-8 -*-
"""Sinkronisasi satu arah hasil anotasi (laptop1 -> server/anotasi_cadangan).

Aturan keamanan:
- Memakai klien `ssh` dan `scp` sistem yang sudah ada (TIDAK pernah membaca,
  mencetak, atau menyalin kunci SSH).
- Hanya menyalin berkas hasil anotasi (*.geojson, *.csv) secara satu arah.
- TIDAK PERNAH menghapus berkas di laptop1 maupun di server.
- Memverifikasi checksum SHA-256 pasca-salin untuk setiap berkas yang dikirim.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import posixpath
import shlex
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Set, Tuple

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
from pipeline.config import get_data_dir  # noqa: E402
from scripts.data_server.manifest_dan_verifikasi import sha256_berkas  # noqa: E402

EKSTENSI_BAKU = (".geojson", ".csv")
DEFAULT_LOG_DIR = get_data_dir() / "laporan_lokal" / "pemindahan"


def kumpulkan_berkas_anotasi(
    src_root: Path,
    ekstensi: Iterable[str] = EKSTENSI_BAKU,
) -> Dict[str, Dict]:
    """Kumpulkan berkas hasil anotasi beserta ukuran & SHA-256 (rel_path POSIX)."""
    root_p = Path(src_root).resolve()
    if not root_p.is_dir():
        raise FileNotFoundError(f"Direktori sumber tidak ditemukan: {root_p}")
    exts: Set[str] = {e.lower() if e.startswith(".") else f".{e.lower()}" for e in ekstensi}
    out: Dict[str, Dict] = {}
    for cur_root, dirs, files in os.walk(root_p):
        dirs.sort()
        for fn in sorted(files):
            fp = Path(cur_root) / fn
            if not fp.is_file():
                continue
            if fp.suffix.lower() not in exts:
                continue
            rel = fp.relative_to(root_p).as_posix()
            out[rel] = {
                "local_path": str(fp),
                "size_bytes": int(fp.stat().st_size),
                "sha256": sha256_berkas(fp),
            }
    return out


def susun_rencana_sinkron(
    lokal: Dict[str, Dict],
    remote_sha: Dict[str, str],
) -> Tuple[List[str], List[str]]:
    """Tentukan berkas yang perlu dikirim (baru/berubah) vs sudah identik.

    Catatan: berkas ekstra di server TIDAK pernah dimasukkan ke daftar hapus.
    """
    kirim: List[str] = []
    lewati: List[str] = []
    for rel in sorted(lokal):
        if remote_sha.get(rel) == lokal[rel]["sha256"]:
            lewati.append(rel)
        else:
            kirim.append(rel)
    return kirim, lewati


def _ambil_sha_remote(target: str, remote_dir: str, port: int, ekstensi: Iterable[str]) -> Dict[str, str]:
    exts = sorted({e.lower() if e.startswith(".") else f".{e.lower()}" for e in ekstensi})
    py_snippet = (
        "import hashlib,json,os;"
        f"root={remote_dir!r};exts=set({exts!r});out={{}};"
        "os.makedirs(root,exist_ok=True);"
        "for r,ds,fs in os.walk(root):\n"
        " ds.sort()\n"
        " for fn in sorted(fs):\n"
        "  if os.path.splitext(fn)[1].lower() in exts:\n"
        "   fp=os.path.join(r,fn);rel=os.path.relpath(fp,root).replace(os.sep,'/');h=hashlib.sha256()\n"
        "   with open(fp,'rb') as f:\n"
        "    for b in iter(lambda:f.read(1048576),b''): h.update(b)\n"
        "   out[rel]=h.hexdigest()\n"
        "print(json.dumps(out))"
    )
    cmd = ["ssh", "-p", str(port), target, f"python3 -c {shlex.quote(py_snippet)}"]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return json.loads(proc.stdout.strip() or "{}")


def _salin_dan_verifikasi_satu(
    target: str,
    port: int,
    remote_dir: str,
    rel: str,
    info: Dict,
    bwlimit_kbit: int,
) -> bool:
    rem_path = posixpath.join(remote_dir.rstrip("/"), rel)
    rem_parent = posixpath.dirname(rem_path)
    subprocess.run(
        ["ssh", "-p", str(port), target, f"mkdir -p {shlex.quote(rem_parent)}"],
        check=True,
    )
    scp_cmd = ["scp", "-P", str(port), "-p"]
    if bwlimit_kbit > 0:
        scp_cmd.extend(["-l", str(bwlimit_kbit)])
    scp_cmd.extend([info["local_path"], f"{target}:{rem_path}"])
    subprocess.run(scp_cmd, check=True)

    check_cmd = [
        "ssh", "-p", str(port), target,
        f"sha256sum {shlex.quote(rem_path)}",
    ]
    proc = subprocess.run(check_cmd, capture_output=True, text=True, check=True)
    rem_sha = proc.stdout.strip().split()[0].lower() if proc.stdout.strip() else ""
    if rem_sha != info["sha256"].lower():
        raise RuntimeError(
            f"SHA-256 tidak cocok setelah salin untuk {rel}: lokal={info['sha256']} remote={rem_sha}"
        )
    return True


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Sinkronisasi satu arah hasil anotasi (.geojson, .csv) ke server/anotasi_cadangan."
    )
    parser.add_argument("--src", required=True, help="Folder sumber hasil anotasi di laptop1.")
    parser.add_argument("--host", default="", help="Host/IP Tailscale server (WAJIB bila bukan --dry-run).")
    parser.add_argument("--user", default="tarica", help="Nama pengguna SSH server.")
    parser.add_argument("--port", type=int, default=22)
    parser.add_argument("--remote-dir", default="/home/tarica/upwind_data/anotasi_cadangan")
    parser.add_argument("--ext", action="append", default=[], help="Tambahan ekstensi opsional (bawaan .geojson, .csv).")
    parser.add_argument("--bwlimit-kbit", type=int, default=0, help="Batas kecepatan scp dalam Kbit/s (0=tanpa batas).")
    parser.add_argument("--dry-run", action="store_true", help="Hanya tampilkan rencana berkas tanpa koneksi SSH/SCP.")
    parser.add_argument("--log-out", default=str(DEFAULT_LOG_DIR / "sinkron_anotasi_terakhir.json"))
    args = parser.parse_args()

    exts = tuple(EKSTENSI_BAKU) + tuple(args.ext)
    lokal = kumpulkan_berkas_anotasi(Path(args.src), ekstensi=exts)

    if args.dry_run:
        kirim, lewati = susun_rencana_sinkron(lokal, {})
        laporan = {
            "mode": "dry_run",
            "waktu_utc": datetime.now(timezone.utc).isoformat(),
            "src": str(Path(args.src).resolve()),
            "remote_target": f"{args.user}@{args.host or '<HOST_TAILSCALE>'}:{args.remote_dir}",
            "ekstensi": list(exts),
            "total_berkas_ditemukan": len(lokal),
            "total_bytes": sum(v["size_bytes"] for v in lokal.values()),
            "akan_dikirim_tanpa_manifest_remote": len(kirim),
            "hapus_di_tujuan": False,
        }
        print(json.dumps(laporan, indent=2, ensure_ascii=False))
        return 0

    if not args.host:
        raise SystemExit("Galat: --host wajib diisi untuk sinkronisasi nyata (atau gunakan --dry-run).")

    target = f"{args.user}@{args.host}"
    remote_sha = _ambil_sha_remote(target, args.remote_dir, args.port, exts)
    kirim, lewati = susun_rencana_sinkron(lokal, remote_sha)

    terkirim: List[str] = []
    bytes_dikirim = 0
    for rel in kirim:
        _salin_dan_verifikasi_satu(target, args.port, args.remote_dir, rel, lokal[rel], args.bwlimit_kbit)
        terkirim.append(rel)
        bytes_dikirim += lokal[rel]["size_bytes"]

    laporan = {
        "mode": "live",
        "waktu_utc": datetime.now(timezone.utc).isoformat(),
        "src": str(Path(args.src).resolve()),
        "remote_target": f"{target}:{args.remote_dir}",
        "ekstensi": list(exts),
        "total_berkas_lokal": len(lokal),
        "dilewati_identik": len(lewati),
        "dikirim_dan_terverifikasi": len(terkirim),
        "bytes_dikirim": bytes_dikirim,
        "hapus_di_tujuan": False,
        "status": "COCOK",
        "berkas_terkirim": terkirim,
    }
    log_p = Path(args.log_out)
    log_p.parent.mkdir(parents=True, exist_ok=True)
    log_p.write_text(json.dumps(laporan, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: v for k, v in laporan.items() if k != "berkas_terkirim"}, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
