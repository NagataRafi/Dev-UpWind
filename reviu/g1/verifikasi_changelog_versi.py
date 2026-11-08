#!/usr/bin/env python3
"""
Skrip verifikasi wajib untuk pembaruan format Changelog.md bernomor versi.
Memeriksa:
(a) Jumlah entri lama dan baru
(b) Keselarasan byte-per-byte dan kecocokan hash SHA256 setelah awalan versi dilepas
(c) Keurutan nomor versi tanpa lompatan (v0.1 s.d. v0.N)
(d) Integritas akhir baris CRLF 100%
(e) Integritas kepala berkas (skema baru dan catatan retroaktif 8 Nov 2026)
(f) Metrik git diff --numstat Changelog.md terhadap origin/main
"""

import sys
import subprocess
import hashlib
import re
from pathlib import Path


def main():
    repo_dir = Path(__file__).resolve().parents[2]
    changelog_path = repo_dir / "Changelog.md"

    print("================================================================")
    print("VERIFIKASI FORMAT CHANGELOG.MD BERNOMOR VERSI")
    print("================================================================\n")

    # 1. Baca Changelog.md saat ini
    with open(changelog_path, "rb") as f:
        raw_new = f.read()

    # (d) Akhir baris tetap CRLF 100%
    crlf_count = raw_new.count(b"\r\n")
    lf_only_count = raw_new.count(b"\n") - crlf_count
    total_newlines = crlf_count + lf_only_count
    persen_crlf = (crlf_count / total_newlines * 100.0) if total_newlines > 0 else 0.0
    print(f"[(d) Akhir Baris] CRLF: {crlf_count}, LF saja: {lf_only_count} ({persen_crlf:.1f}% CRLF)")
    if lf_only_count > 0:
        print("GAGAL: Ditemukan akhir baris LF non-CRLF!")
        sys.exit(1)

    text_new = raw_new.decode("utf-8")
    lines_new = text_new.split("\r\n")

    # 2. Baca Changelog.md dari origin/main
    raw_old = subprocess.check_output(
        ["git", "show", "origin/main:Changelog.md"],
        cwd=str(repo_dir)
    )
    text_old = raw_old.decode("utf-8")
    lines_old = text_old.split("\r\n")

    entries_old = [l for l in lines_old if l.startswith("2026-")]
    entries_new = [l for l in lines_new if re.match(r"^v\d+\.\d+\s*\|", l)]

    n_old = len(entries_old)
    n_new = len(entries_new)

    print(f"\n[(a) Jumlah Entri]")
    print(f"  Jumlah entri di origin/main      : {n_old}")
    print(f"  Jumlah entri di Changelog.md baru : {n_new}")

    # Apakah ada entri baru yang ditambahkan di paling atas?
    has_new_top_entry = (n_new == n_old + 1)
    if has_new_top_entry:
        print(f"  Status: Terdeteksi 1 entri baru di paling atas (v0.{n_new}), dan {n_old} entri lama termigrasi.")
        migrated_new_entries = entries_new[1:]
    else:
        migrated_new_entries = entries_new

    # (b) Periksa pencopotan awalan versi dan SHA256
    stripped_migrated = [re.sub(r"^v\d+\.\d+\s*\|\s*", "", l) for l in migrated_new_entries]

    mismatches = []
    for idx, (old_line, str_line) in enumerate(zip(entries_old, stripped_migrated)):
        if old_line != str_line:
            mismatches.append((idx, old_line, str_line))

    sha_old = hashlib.sha256("\r\n".join(entries_old).encode("utf-8")).hexdigest()
    sha_stripped = hashlib.sha256("\r\n".join(stripped_migrated).encode("utf-8")).hexdigest()

    print(f"\n[(b) Verifikasi Byte-per-Byte & SHA256]")
    print(f"  Entri tidak cocok byte-per-byte   : {len(mismatches)}")
    print(f"  SHA256 entri lama (origin/main)   : {sha_old}")
    print(f"  SHA256 entri baru tanpa awalan    : {sha_stripped}")
    if sha_old != sha_stripped:
        print("GAGAL: Hash SHA256 tidak identik!")
        sys.exit(1)
    else:
        print("  Status: 100% IDENTIK BYTE PER BYTE!")

    # (c) Verifikasi nomor versi urut tanpa lompatan
    print(f"\n[(c) Urutan Nomor Versi]")
    version_numbers = []
    for l in entries_new:
        m = re.match(r"^v0\.(\d+)\s*\|", l)
        if not m:
            print(f"GAGAL: Format versi salah pada baris: {l[:50]}")
            sys.exit(1)
        version_numbers.append(int(m.group(1)))

    expected_versions = list(range(n_new, 0, -1))
    if version_numbers != expected_versions:
        print(f"GAGAL: Urutan versi tidak sesuai ekspektasi!")
        print(f"  Didapat   : {version_numbers[:5]} ... {version_numbers[-5:]}")
        print(f"  Ekspektasi: {expected_versions[:5]} ... {expected_versions[-5:]}")
        sys.exit(1)
    else:
        print(f"  Nomor versi teratas (terbaru) : v0.{version_numbers[0]}")
        print(f"  Nomor versi terbawah (tertua) : v0.{version_numbers[-1]}")
        print(f"  Urutan tanpa lompatan dari v0.1 s.d. v0.{n_new}: VALID (100% konsisten)!")

    # (e) Kepala berkas
    print(f"\n[(e) Verifikasi Kepala Berkas]")
    header_text = text_new[:text_new.find("## Entri")]
    has_retroaktif = "retroaktif" in header_text.lower() and "8 nov 2026" in header_text.lower()
    has_format = "`v0.N | YYYY-MM-DD" in header_text
    print(f"  Memuat catatan versi retroaktif (8 Nov 2026): {'YA' if has_retroaktif else 'TIDAK'}")
    print(f"  Memuat format baru `v0.N | ...`: {'YA' if has_format else 'TIDAK'}")
    if not (has_retroaktif and has_format):
        print("GAGAL: Kepala berkas belum memuat catatan retroaktif atau format baru!")
        sys.exit(1)

    # (f) git diff --numstat Changelog.md terhadap origin/main
    print(f"\n[(f) Git Diff Numstat terhadap origin/main]")
    numstat_out = subprocess.check_output(
        ["git", "diff", "--numstat", "origin/main", "--", "Changelog.md"],
        cwd=str(repo_dir)
    ).decode("utf-8").strip()
    print(f"  {numstat_out}")
    print("\n================================================================")
    print("SEMUA PENGECEKAN VERIFIKASI BERHASIL (LULUS)")
    print("================================================================")


if __name__ == "__main__":
    main()
