# -*- coding: utf-8 -*-
"""Pembuat & pembanding manifest SHA-256 untuk pemindahan data Upwind (TANPA menghapus).

Subperintah:
  buat        --root <dir> --out <manifest.json> [--exclude .git]
  bandingkan  --src <manifest_src.json> --dst <manifest_dst.json> --out <hasil.json>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Set, Tuple

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
from pipeline.config import get_data_dir  # noqa: E402

SCHEMA_VERSION = "upwind_transfer_manifest_v1"
DEFAULT_OUT_DIR = get_data_dir() / "laporan_lokal" / "pemindahan"


def sha256_berkas(path: Path, chunk_size: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            buf = f.read(chunk_size)
            if not buf:
                break
            h.update(buf)
    return h.hexdigest()


def buat_manifest(
    root: Path,
    exclude_dirs: Optional[Iterable[str]] = None,
    hitung_sha256: bool = True,
) -> Dict:
    root_p = Path(root).resolve()
    if not root_p.is_dir():
        raise FileNotFoundError(f"Direktori tidak ditemukan: {root_p}")
    excl: Set[str] = set(exclude_dirs or ())
    entries: List[Dict] = []
    total_bytes = 0
    for cur_root, dirs, files in os.walk(root_p):
        dirs[:] = sorted(d for d in dirs if d not in excl)
        for fn in sorted(files):
            fp = Path(cur_root) / fn
            if not fp.is_file():
                continue
            rel = fp.relative_to(root_p).as_posix()
            st = fp.stat()
            rec: Dict = {
                "rel_path": rel,
                "size_bytes": int(st.st_size),
                "mtime_utc": datetime.fromtimestamp(st.st_mtime, tz=timezone.utc).isoformat(),
            }
            if hitung_sha256:
                rec["sha256"] = sha256_berkas(fp)
            entries.append(rec)
            total_bytes += int(st.st_size)
    return {
        "schema": SCHEMA_VERSION,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "root": str(root_p),
        "exclude_dirs": sorted(excl),
        "has_sha256": bool(hitung_sha256),
        "file_count": len(entries),
        "total_bytes": total_bytes,
        "files": entries,
    }


def bandingkan_manifest(src: Dict, dst: Dict) -> Dict:
    src_map = {e["rel_path"]: e for e in src["files"]}
    dst_map = {e["rel_path"]: e for e in dst["files"]}

    hilang = sorted(set(src_map) - set(dst_map))
    ekstra = sorted(set(dst_map) - set(src_map))
    sama_path = sorted(set(src_map) & set(dst_map))

    beda_ukuran: List[Dict] = []
    beda_sha: List[Dict] = []
    terverifikasi: List[str] = []

    for rel in sama_path:
        s_ent = src_map[rel]
        d_ent = dst_map[rel]
        if s_ent["size_bytes"] != d_ent["size_bytes"]:
            beda_ukuran.append({
                "rel_path": rel,
                "src_bytes": s_ent["size_bytes"],
                "dst_bytes": d_ent["size_bytes"],
            })
            continue
        if src.get("has_sha256") and dst.get("has_sha256"):
            if s_ent.get("sha256") != d_ent.get("sha256"):
                beda_sha.append({
                    "rel_path": rel,
                    "src_sha256": s_ent.get("sha256"),
                    "dst_sha256": d_ent.get("sha256"),
                })
                continue
        terverifikasi.append(rel)

    ok = (not hilang) and (not beda_ukuran) and (not beda_sha)
    return {
        "schema": SCHEMA_VERSION,
        "compared_at_utc": datetime.now(timezone.utc).isoformat(),
        "src_root": src.get("root"),
        "dst_root": dst.get("root"),
        "src_file_count": len(src_map),
        "dst_file_count": len(dst_map),
        "src_total_bytes": int(src.get("total_bytes", 0)),
        "dst_total_bytes": int(dst.get("total_bytes", 0)),
        "verified_match_count": len(terverifikasi),
        "missing_count": len(hilang),
        "extra_count": len(ekstra),
        "size_mismatch_count": len(beda_ukuran),
        "sha256_mismatch_count": len(beda_sha),
        "sha256_checked": bool(src.get("has_sha256") and dst.get("has_sha256")),
        "status": "COCOK" if ok else "TIDAK_COCOK",
        "missing": hilang,
        "extra": ekstra,
        "size_mismatch": beda_ukuran,
        "sha256_mismatch": beda_sha,
        "verified_files": terverifikasi,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Manifest & verifikasi SHA-256 pemindahan data (tanpa hapus).")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_buat = sub.add_parser("buat", help="Bangun manifest JSON (ukuran + SHA-256).")
    p_buat.add_argument("--root", required=True)
    p_buat.add_argument("--out", default=str(DEFAULT_OUT_DIR / "manifest_src.json"))
    p_buat.add_argument("--exclude", action="append", default=[])
    p_buat.add_argument("--tanpa-sha256", action="store_true", help="Hanya inventaris cepat ukuran/jumlah berkas.")

    p_cmp = sub.add_parser("bandingkan", help="Bandingkan dua manifest JSON.")
    p_cmp.add_argument("--src", required=True)
    p_cmp.add_argument("--dst", required=True)
    p_cmp.add_argument("--out", default=str(DEFAULT_OUT_DIR / "hasil_verifikasi.json"))

    args = parser.parse_args()
    if args.cmd == "buat":
        mf = buat_manifest(Path(args.root), exclude_dirs=args.exclude, hitung_sha256=not args.tanpa_sha256)
        out_p = Path(args.out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(mf, indent=2, ensure_ascii=False), encoding="utf-8")
        print(json.dumps({
            "out": str(out_p),
            "file_count": mf["file_count"],
            "total_bytes": mf["total_bytes"],
            "has_sha256": mf["has_sha256"],
        }, indent=2, ensure_ascii=False))
        return 0

    src = json.loads(Path(args.src).read_text(encoding="utf-8"))
    dst = json.loads(Path(args.dst).read_text(encoding="utf-8"))
    res = bandingkan_manifest(src, dst)
    out_p = Path(args.out)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    summary = {k: v for k, v in res.items() if k not in ("missing", "extra", "size_mismatch", "sha256_mismatch", "verified_files")}
    summary["out"] = str(out_p)
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0 if res["status"] == "COCOK" else 2


if __name__ == "__main__":
    raise SystemExit(main())
