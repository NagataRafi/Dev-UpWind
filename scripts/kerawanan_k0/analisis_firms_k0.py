# -*- coding: utf-8 -*-
"""
K0e: Inventaris cache FIRMS eksisting di server (TANPA memanggil API FIRMS),
perhitungan efek resolusi lebih halus (0,25 deg vs 0,10 deg vs 0,05 deg) terhadap
laju dasar sel-hari ber-api bila cache CSV 2019-2022 tersedia, serta batas analitik
dan estimasi unduhan 3 pulau (Sumatra, Kalimantan, Papua).

Unduhan FIRMS wilayah baru DITAHAN sampai pengguna menyatakan "kunci baru terpasang".
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline.config import get_data_dir
from pipeline.kerawanan import (
    agregasi_hotspot_harian_ke_grid,
    bangun_grid_sel,
    muat_konfigurasi_kerawanan,
    normalisasi_confidence_viirs,
)

# Laju dasar terverifikasi pada 0,25 deg dari dokumen terkunci v1
LAJU_DASAR_V1_025 = {
    "gabungan_2019_2022_protokol_v1": 0.035843,
    "riau_2023_2025_backtest_v1": 0.0274,
    "kalteng_2023_2025_backtest_v1": 0.0429,
    "gabungan_2023_2025_backtest_v1": 0.0372,
}


def cari_csv_firms_cache(data_dir: Path) -> List[Path]:
    kandidat_dir = [
        data_dir / "cache_firms",
        data_dir / "kerawanan_cache" / "firms",
    ]
    ditemukan: List[Path] = []
    for d in kandidat_dir:
        if d.exists():
            ditemukan.extend(sorted(d.rglob("*.csv")))
    return ditemukan


def hitung_laju_dasar_dari_csv(
    csv_files: Sequence[Path],
    wilayah: str,
    mulai: str,
    akhir: str,
    resolusi_list: Sequence[float] = (0.25, 0.10, 0.05),
) -> Dict[str, Any]:
    """Menghitung fraksi sel-hari ber-api pada beberapa resolusi dari cache CSV VIIRS."""
    cfg = muat_konfigurasi_kerawanan()
    w_cfg = cfg["grid"]["wilayah"][wilayah]
    d0 = date.fromisoformat(mulai)
    d1 = date.fromisoformat(akhir)
    n_hari = (d1 - d0).days + 1
    tgl_valid = [(d0 + timedelta(days=k)).isoformat() for k in range(n_hari)]
    tgl_set = set(tgl_valid)

    hotspots: List[Dict[str, Any]] = []
    for fp in csv_files:
        with fp.open("r", encoding="utf-8", errors="ignore") as f:
            for row in csv.DictReader(f):
                acq = str(row.get("acq_date", "")).strip()[:10]
                if acq not in tgl_set:
                    continue
                if not row.get("latitude") or not row.get("longitude"):
                    continue
                hotspots.append(
                    {
                        "acq_date": acq,
                        "lat": float(row["latitude"]),
                        "lon": float(row["longitude"]),
                        "confidence": normalisasi_confidence_viirs(row.get("confidence")),
                    }
                )

    per_res: Dict[str, Any] = {}
    for res in resolusi_list:
        cfg_tmp = json.loads(json.dumps(cfg))
        cfg_tmp["grid"]["resolusi_deg"] = float(res)
        grid = bangun_grid_sel(cfg_tmp, wilayah)
        peta = agregasi_hotspot_harian_ke_grid(
            hotspots=hotspots,
            grid_info=grid,
            confidence_lolos=cfg["sensor_firms"]["confidence_lolos"],
            tanggal_valid=tgl_valid,
        )
        n_sel = int(grid["n_lat"] * grid["n_lon"])
        sel_hari_pos = sum(int(np.sum(arr > 0)) for arr in peta.values())
        sel_hari_tot = n_sel * n_hari
        per_res[f"{res:.2f}"] = {
            "n_sel_bbox": n_sel,
            "n_hari": n_hari,
            "sel_hari_positif": sel_hari_pos,
            "sel_hari_total_bbox": sel_hari_tot,
            "fraksi_sel_hari_ber_api_bbox": round(sel_hari_pos / sel_hari_tot, 6) if sel_hari_tot > 0 else 0.0,
        }
    return {"wilayah": wilayah, "n_hotspot_mentah": len(hotspots), "per_resolusi": per_res}


def hitung_batas_analitik_resolusi(p_025: float) -> Dict[str, Dict[str, float]]:
    """
    Saat sel dibagi dengan faktor luas k = (0,25 / r)^2:
    - Batas bawah (1 titik api terisolasi per sel 0,25 deg aktif): p_r >= p_025 / k
    - Batas atas (seluruh sub-sel dalam sel 0,25 deg aktif bersamaan): p_r <= p_025
    - Skenario klaster moderat (rata-rata m sub-sel aktif per sel 0,25 deg aktif):
      p_r = p_025 * (m / k).
    """
    out: Dict[str, Dict[str, float]] = {}
    for r in (0.25, 0.10, 0.05):
        k = (0.25 / r) ** 2
        out[f"{r:.2f}"] = {
            "faktor_jumlah_sel_k": round(k, 2),
            "batas_bawah_terisolasi": round(p_025 / k, 6),
            "estimasi_klaster_2x": round(min(p_025, p_025 * min(k, 2.0) / k), 6),
            "batas_atas_penuh": round(p_025, 6),
        }
    return out


def estimasi_unduhan_firms_3_pulau() -> Dict[str, Any]:
    """
    Menghitung jumlah permintaan FIRMS Area API (day_range=5, maks 5000 transaksi/10 mnt)
    dan estimasi ukuran CSV untuk 3 bbox pulau.
    Catatan: 1 permintaan bbox 5 hari tidak bergantung pada resolusi grid (data titik 375 m).
    """
    rentang = {
        "2018-12-01..2026-11-30 (NOAA-20 tunggal)": (date(2026, 11, 30) - date(2018, 12, 1)).days + 1,
        "2015-01-01..2026-11-30 (S-NPP + NOAA-20)": (date(2026, 11, 30) - date(2015, 1, 1)).days + 1,
    }
    hasil: Dict[str, Any] = {}
    for label, n_hari in rentang.items():
        potongan_5h = math.ceil(n_hari / 5.0)
        total_req_3_pulau = 3 * potongan_5h
        # Estimasi konservatif baris CSV: ~100 byte/baris; 3 pulau ~150.000-400.000 deteksi/tahun (VIIRS 375 m)
        n_tahun = n_hari / 365.25
        est_mb_rendah = round((150_000 * n_tahun * 100) / (1024**2), 1)
        est_mb_tinggi = round((400_000 * n_tahun * 100) / (1024**2), 1)
        hasil[label] = {
            "n_hari": n_hari,
            "potongan_5_hari_per_pulau": potongan_5h,
            "total_request_api_3_pulau": total_req_3_pulau,
            "estimasi_ukuran_csv_mb_rentang": [est_mb_rendah, est_mb_tinggi],
            "catatan_rate_limit": "Batas resmi FIRMS 5.000 transaksi / 10 menit; pada jeda 0,2-0,5 dtk/req selesai dalam ~15-35 menit.",
        }
    return hasil


def jalankan_analisis_firms(out_path: Path | None = None) -> Dict[str, Any]:
    data_dir = get_data_dir()
    csv_files = cari_csv_firms_cache(data_dir)
    pantau_files = sorted((data_dir / "pantau_api").glob("firms_*.jsonl")) if (data_dir / "pantau_api").exists() else []

    hasil: Dict[str, Any] = {
        "status_unduhan_firms": "DITAHAN (menunggu instruksi pengguna 'kunci baru terpasang')",
        "inventaris_cache_server": {
            "direktori_dicek": [str(data_dir / "cache_firms"), str(data_dir / "kerawanan_cache" / "firms")],
            "jumlah_berkas_csv_viirs": len(csv_files),
            "jumlah_berkas_pantau_api_jsonl": len(pantau_files),
            "catatan": (
                "Cache CSV VIIRS 2019-2022 Riau/Kalteng belum berada di server (masih di Laptop-1 D:\\upwind_data\\kerawanan_cache)."
                if not csv_files
                else "Cache CSV VIIRS ditemukan di server."
            ),
        },
        "efek_resolusi_empiris_2019_2022": {},
        "efek_resolusi_batas_analitik_dari_v1": {
            k: hitung_batas_analitik_resolusi(v) for k, v in LAJU_DASAR_V1_025.items()
        },
        "estimasi_unduhan_3_pulau": estimasi_unduhan_firms_3_pulau(),
    }

    if csv_files:
        for w in ("riau", "kalteng"):
            w_files = [p for p in csv_files if w in p.name.lower() or w in str(p.parent).lower()]
            if w_files:
                hasil["efek_resolusi_empiris_2019_2022"][w] = hitung_laju_dasar_dari_csv(
                    w_files, w, "2019-01-01", "2022-12-31"
                )
    else:
        hasil["efek_resolusi_empiris_2019_2022"] = {
            "status": "[Belum Terukur di Server]",
            "alasan": "Berkas CSV VIIRS_NOAA20_SP 2019-2022 belum disalin ke ~/upwind_data/cache_firms dan unduhan FIRMS baru ditahan.",
        }

    if out_path is not None:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(hasil, indent=2, ensure_ascii=False), encoding="utf-8")
    return hasil


def main(argv: Sequence[str] | None = None) -> int:
    data_dir = get_data_dir()
    parser = argparse.ArgumentParser(description="Analisis cache FIRMS & efek resolusi K0e (tanpa unduhan API).")
    parser.add_argument("--out", type=Path, default=data_dir / "kerawanan" / "k0_analisis_firms.json")
    args = parser.parse_args(argv)
    hasil = jalankan_analisis_firms(out_path=args.out)
    print(json.dumps(hasil, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
