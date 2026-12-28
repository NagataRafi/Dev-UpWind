# -*- coding: utf-8 -*-
"""
Pengaman tunggal tahap K2a (periode pengembangan SAJA: 2018-12-01..2025-12-31).

Aturan anti-kebocoran keras:
- Konstanta tunggal `TANGGAL_MAKS_PENGEMBANGAN = date(2025, 12, 31)`.
- Setiap fungsi unduh, baca, ekstraksi, agregasi, pembangunan matriks, dan QC
  WAJIB memanggil validator di modul ini dan menolak tanggal > 2025-12-31
  dengan `ValueError` yang jelas.
- Tidak pernah membaca `.env`, `~/.cdsapirc`, atau mencetak kunci/token.
"""

from __future__ import annotations

import hashlib
import json
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Sequence, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
PRIMER_CONFIG_PATH = REPO_ROOT / "config" / "kerawanan_protokol_v2_primer.json"
PRIMER_DOC_PATH = REPO_ROOT / "docs" / "protokol_kerawanan_v2_primer.md"

# Hash SHA-256 FINAL TERKUNCI Protokol PRIMER v2.0.0 (2026-12-27)
HASH_PRIMER_JSON_TERKUNCI = "13855eb3cc0799c159200fd3d10c7904d3abde7614241c87df09fb591f60a66f"
HASH_PRIMER_MD_TERKUNCI = "607e9cb2ea6789a5a3b0f66ee3059abbeeca478af661789a8e649f046c46fcfa"

# KONSTANTA TUNGGAL BATAS TANGGAL PENGEMBANGAN K2a
TANGGAL_MIN_PENGEMBANGAN = date(2018, 12, 1)
TANGGAL_MAKS_PENGEMBANGAN = date(2025, 12, 31)


def parse_tanggal(val: Any) -> date:
    """Mengonversi date/datetime/ISO string menjadi objek `datetime.date`."""
    if isinstance(val, datetime):
        return val.date()
    if isinstance(val, date):
        return val
    s = str(val).strip()
    if len(s) < 10:
        raise ValueError(f"Format tanggal tidak valid: {val!r}")
    return date.fromisoformat(s[:10])


def validasi_tanggal_pengembangan(tgl: Any, konteks: str = "k2a") -> date:
    """
    Memastikan tanggal berada pada periode pengembangan (<= TANGGAL_MAKS_PENGEMBANGAN = 2025-12-31
    dan >= TANGGAL_MIN_PENGEMBANGAN = 2018-12-01). Melempar ValueError tegas bila melanggar.
    """
    d = parse_tanggal(tgl)
    if d > TANGGAL_MAKS_PENGEMBANGAN:
        raise ValueError(
            f"[PENGAMAN_K2A_DITOLAK] Tanggal {d.isoformat()} pada '{konteks}' melampaui "
            f"TANGGAL_MAKS_PENGEMBANGAN ({TANGGAL_MAKS_PENGEMBANGAN.isoformat()}). "
            "DILARANG mengunduh, membaca, atau menghitung data >= 2026-01-01 pada tahap K2a."
        )
    if d < TANGGAL_MIN_PENGEMBANGAN:
        raise ValueError(
            f"[PENGAMAN_K2A_DITOLAK] Tanggal {d.isoformat()} pada '{konteks}' lebih awal dari "
            f"TANGGAL_MIN_PENGEMBANGAN ({TANGGAL_MIN_PENGEMBANGAN.isoformat()})."
        )
    return d


def validasi_rentang_pengembangan(mulai: Any, akhir: Any, konteks: str = "k2a") -> Tuple[date, date]:
    """Memvalidasi rentang [mulai, akhir] ketat dalam periode pengembangan K2a."""
    d0 = validasi_tanggal_pengembangan(mulai, konteks=f"{konteks}:mulai")
    d1 = validasi_tanggal_pengembangan(akhir, konteks=f"{konteks}:akhir")
    if d0 > d1:
        raise ValueError(
            f"[PENGAMAN_K2A_DITOLAK] Rentang tanggal terbalik pada '{konteks}': "
            f"{d0.isoformat()} > {d1.isoformat()}."
        )
    return d0, d1


def validasi_tahun_bulan_pengembangan(tahun: int, bulan: int, konteks: str = "k2a") -> Tuple[int, int]:
    """Memvalidasi pasangan (tahun, bulan) ketat dalam 2018-12..2025-12."""
    y = int(tahun)
    m = int(bulan)
    if not (1 <= m <= 12):
        raise ValueError(f"Bulan tidak valid pada '{konteks}': {m}")
    d_awal = date(y, m, 1)
    next_y, next_m = (y + 1, 1) if m == 12 else (y, m + 1)
    d_akhir = date(next_y, next_m, 1) - timedelta(days=1)
    validasi_rentang_pengembangan(d_awal, d_akhir, konteks=konteks)
    return y, m


def daftar_tanggal_pengembangan(
    mulai: Any = TANGGAL_MIN_PENGEMBANGAN,
    akhir: Any = TANGGAL_MAKS_PENGEMBANGAN,
) -> List[str]:
    """Menghasilkan daftar terurut YYYY-MM-DD ketat dalam rentang pengembangan."""
    d0, d1 = validasi_rentang_pengembangan(mulai, akhir, konteks="daftar_tanggal_pengembangan")
    n = (d1 - d0).days + 1
    return [(d0 + timedelta(days=k)).isoformat() for k in range(n)]


def daftar_tahun_bulan_pengembangan() -> List[Tuple[int, int]]:
    """Menghasilkan 85 pasangan (tahun, bulan) dari 2018-12 sampai 2025-12."""
    hasil: List[Tuple[int, int]] = [(2018, 12)]
    for y in range(2019, 2026):
        for m in range(1, 13):
            hasil.append((y, m))
    for y, m in hasil:
        validasi_tahun_bulan_pengembangan(y, m, konteks="daftar_tahun_bulan_pengembangan")
    return hasil


def verifikasi_primer_terkunci(
    primer_config_path: Path = PRIMER_CONFIG_PATH,
    primer_doc_path: Path = PRIMER_DOC_PATH,
) -> Dict[str, Any]:
    """
    Memverifikasi bahwa berkas PRIMER masih berstatus TERKUNCI dengan hash SHA-256 final utuh,
    lalu mengembalikan isi konfigurasi PRIMER.
    """
    cfg_sha = hashlib.sha256(Path(primer_config_path).read_bytes()).hexdigest()
    doc_sha = hashlib.sha256(Path(primer_doc_path).read_bytes()).hexdigest()
    if cfg_sha != HASH_PRIMER_JSON_TERKUNCI:
        raise RuntimeError(
            f"SHA-256 PRIMER config tidak cocok: diharapkan {HASH_PRIMER_JSON_TERKUNCI}, aktual {cfg_sha}"
        )
    if doc_sha != HASH_PRIMER_MD_TERKUNCI:
        raise RuntimeError(
            f"SHA-256 PRIMER doc tidak cocok: diharapkan {HASH_PRIMER_MD_TERKUNCI}, aktual {doc_sha}"
        )
    cfg = json.loads(Path(primer_config_path).read_text(encoding="utf-8"))
    if cfg.get("status_protokol") != "TERKUNCI":
        raise RuntimeError(f"Status PRIMER bukan TERKUNCI: {cfg.get('status_protokol')}")
    return cfg


def hitung_sha256_berkas(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def tulis_json_atomik(path: Path, data: Any) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(p)
