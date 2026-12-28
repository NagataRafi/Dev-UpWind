# -*- coding: utf-8 -*-
"""
Tahap K3b Butir 1 — Pembekuan Parameter Operasional (2019-2025 Penuh).

Menghitung dan membekukan parameter model dari data pengembangan 2019-01-01..2025-12-31
(dengan 2018-12 sebagai warm-up, menolak keras setiap tanggal >= 2026-01-01) sesuai:
- Protokol PRIMER v2.0.0 TERKUNCI (tidak diubah; IZINKAN_EVAL_UJI_SATU_KALI=False)
- Tafsir Terkunci Pra-Uji K2b (lambda L2 = 0,01, dilatih h=0, V4 4 fitur cuaca per pulau-bulan
  & riwayat_hotspot per pulau, ambang p50/p80 per pulau)
- Varian terpilih: {sumatra: V4, kalimantan: V2, papua: V0} + V0 untuk ketiga pulau.

Keluaran disimpan di luar git (`UPWIND_DATA_DIR/kerawanan/k3b_parameter_beku/`) dengan
manifes SHA-256.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Sequence

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline.config import get_data_dir
from scripts.kerawanan_k2.fitur_dan_varian_k2b import (
    KOMPONEN_URUTAN_V2,
    L2_LAMBDA_SIMPLEX_DEFAULT,
    bangun_fitur_mentah_k2b,
    fit_bobot_simplex_l2,
    fit_klimatologi_b2_laplace,
    hitung_param_norm_p01_p99,
    terapkan_norm_5_fitur,
    _ambil_matriks_5_fitur_untuk_indeks,
)
from scripts.kerawanan_k2.grid_darat_v2 import PULAU_URUTAN
from scripts.kerawanan_k2.pengaman_k2a import (
    TANGGAL_MAKS_PENGEMBANGAN,
    hitung_sha256_berkas,
    tulis_json_atomik,
    validasi_tanggal_pengembangan,
    verifikasi_primer_terkunci,
)

VARIAN_TERPILIH_K2B: Dict[str, str] = {
    "sumatra": "V4",
    "kalimantan": "V2",
    "papua": "V0",
}

HASH_TAFSIR_K2B_JSON = "17ffe1166f432e2b07fa4b67018a7744878fa44a9bf22040daa15b2f3fbea3d8"


def _rlist(arr: np.ndarray, ndigits: int = 8) -> list[float]:
    return [round(float(x), ndigits) for x in arr.tolist()]


def latih_parameter_beku_2019_2025(
    fitur: Dict[str, Any],
    l2_lambda: float = L2_LAMBDA_SIMPLEX_DEFAULT,
) -> Dict[str, Any]:
    """
    Melatih parameter operasional beku pada jendela latih penuh 2019-01-01..2025-12-31
    (h=0, menolak keras setiap tanggal > TANGGAL_MAKS_PENGEMBANGAN).
    """
    tgl_arr = fitur["tanggal"]
    tahun_arr = fitur["tahun"]
    bulan_arr = fitur["bulan"]
    for t in tgl_arr:
        validasi_tanggal_pengembangan(str(t), konteks="bekukan_parameter_2019_2025")

    latih_idx = np.nonzero((tahun_arr >= 2019) & (tahun_arr <= 2025))[0]
    if latih_idx.size == 0:
        raise ValueError("Jendela latih 2019-2025 kosong.")

    sel_valid = fitur["sel_valid_permanen"]
    pulau_id = fitur["pulau_id"]
    sel_all_valid = np.nonzero(sel_valid)[0]

    # 1. V0 (global gabungan 3 pulau, bobot sama 0,20)
    X_all, _y_all, m_all = _ambil_matriks_5_fitur_untuk_indeks(fitur, latih_idx, sel_all_valid, horizon=0)
    p01_v0, p99_v0 = hitung_param_norm_p01_p99(X_all, m_all)
    X_all_n = terapkan_norm_5_fitur(X_all[m_all], p01_v0, p99_v0)
    skor_v0 = np.mean(X_all_n, axis=1)
    ambang_v0 = {
        "sedang_min": round(float(np.quantile(skor_v0, 0.50)), 8),
        "tinggi_min": round(float(np.quantile(skor_v0, 0.80)), 8),
    }
    n_baris_valid_v0 = int(np.sum(m_all))
    del X_all, X_all_n, skor_v0

    # 2. Parameter per pulau (V1, V2, V4, serta B2 2019-2025)
    bulan_latih_hari = bulan_arr[latih_idx]
    per_pulau_out: Dict[str, Any] = {}
    b2_npz_arrays: Dict[str, np.ndarray] = {}

    for pid, p_name in enumerate(PULAU_URUTAN):
        sel_p = np.nonzero(sel_valid & (pulau_id == pid))[0]
        n_sel_p = int(sel_p.size)
        X_p, y_p, m_p = _ambil_matriks_5_fitur_untuk_indeks(fitur, latih_idx, sel_p, horizon=0)

        p01_p, p99_p = hitung_param_norm_p01_p99(X_p, m_p)
        X_pn = terapkan_norm_5_fitur(X_p, p01_p, p99_p)

        # V2: normalisasi per pulau + bobot L2 simplex
        w_v2 = fit_bobot_simplex_l2(X_pn[m_p], y_p[m_p], l2_lambda=l2_lambda)
        skor_v2 = X_pn[m_p] @ w_v2.astype(np.float32)
        ambang_v2 = {
            "sedang_min": round(float(np.quantile(skor_v2, 0.50)), 8),
            "tinggi_min": round(float(np.quantile(skor_v2, 0.80)), 8),
        }

        # V4: 4 fitur cuaca per (pulau, bulan), riwayat_hotspot per pulau + bobot L2 simplex
        p01_bln = np.zeros((12, 5), dtype=np.float64)
        p99_bln = np.zeros((12, 5), dtype=np.float64)
        X_v4n = np.empty_like(X_pn, dtype=np.float32)
        X_v4n[:, 4] = X_pn[:, 4]
        row_bulan = np.repeat(bulan_latih_hari, n_sel_p)
        for m_num in range(1, 13):
            rm = row_bulan == m_num
            rm_valid = rm & m_p
            if int(np.sum(rm_valid)) >= 10:
                p01_m, p99_m = hitung_param_norm_p01_p99(X_p, rm_valid)
            else:
                p01_m, p99_m = p01_p.copy(), p99_p.copy()
            p01_m[4] = p01_p[4]
            p99_m[4] = p99_p[4]
            p01_bln[m_num - 1] = p01_m
            p99_bln[m_num - 1] = p99_m
            X_v4n[rm] = terapkan_norm_5_fitur(X_p[rm], p01_m, p99_m)

        w_v4 = fit_bobot_simplex_l2(X_v4n[m_p], y_p[m_p], l2_lambda=l2_lambda)
        skor_v4 = X_v4n[m_p] @ w_v4.astype(np.float32)
        ambang_v4 = {
            "sedang_min": round(float(np.quantile(skor_v4, 0.50)), 8),
            "tinggi_min": round(float(np.quantile(skor_v4, 0.80)), 8),
        }

        # B2 klimatologi 2019-2025 (Laplace alpha=0,5)
        y_latih_2d = fitur["y_bin"][latih_idx][:, sel_p]
        b2_tabel = fit_klimatologi_b2_laplace(y_latih_2d, bulan_latih_hari, alpha=0.5)
        b2_npz_arrays[f"b2_{p_name}"] = b2_tabel
        b2_npz_arrays[f"sel_indices_{p_name}"] = sel_p.astype(np.int32)

        varian_terpilih = VARIAN_TERPILIH_K2B[p_name]
        entri_pulau: Dict[str, Any] = {
            "varian_terpilih": varian_terpilih,
            "jumlah_sel_valid_permanen": n_sel_p,
            "jumlah_baris_latih_valid_h0": int(np.sum(m_p)),
            "jumlah_positif_latih_h0": int(np.sum(y_p[m_p] == 1)),
            "p01_per_pulau": _rlist(p01_p),
            "p99_per_pulau": _rlist(p99_p),
        }
        if varian_terpilih == "V4":
            entri_pulau["parameter_terpilih"] = {
                "varian": "V4",
                "cakupan_normalisasi": "4 fitur cuaca per (pulau, bulan), riwayat_hotspot per pulau",
                "p01_per_bulan": {str(m_num): _rlist(p01_bln[m_num - 1]) for m_num in range(1, 13)},
                "p99_per_bulan": {str(m_num): _rlist(p99_bln[m_num - 1]) for m_num in range(1, 13)},
                "bobot": _rlist(w_v4),
                "ambang_kelas": ambang_v4,
            }
        elif varian_terpilih == "V2":
            entri_pulau["parameter_terpilih"] = {
                "varian": "V2",
                "cakupan_normalisasi": "per_pulau",
                "p01": _rlist(p01_p),
                "p99": _rlist(p99_p),
                "bobot": _rlist(w_v2),
                "ambang_kelas": ambang_v2,
            }
        else:  # V0 (Papua)
            entri_pulau["parameter_terpilih"] = {
                "varian": "V0",
                "rujukan": "Memakai blok V0_global_3_pulau (bobot sama 0,20, p01-p99 dan p50/p80 gabungan 3 pulau).",
                "catatan_eksploratif_non_utama_v2": {
                    "bobot_v2_eksploratif": _rlist(w_v2),
                    "ambang_v2_eksploratif": ambang_v2,
                },
            }

        per_pulau_out[p_name] = entri_pulau
        del X_p, y_p, m_p, X_pn, X_v4n, skor_v2, skor_v4

    # Cek tanggal hari valid paling akhir di jendela 2019-2025 (2025-12-31 hujan_mm NaN -> 2025-12-30)
    tgl_latih = [str(tgl_arr[i]) for i in latih_idx]
    h14_latih = fitur["hujan_14h_mm"][latih_idx][:, sel_all_valid]
    hari_ada_valid = np.any(np.isfinite(h14_latih), axis=1)
    tgl_valid_akhir = tgl_latih[int(np.nonzero(hari_ada_valid)[0][-1])]

    return {
        "parameter_json": {
            "schema_version": "kerawanan_v2_parameter_operasional_beku",
            "versi": "2.0.0-param-beku.1",
            "status": "BEKU_OPERASIONAL_DAN_UJI",
            "dibuat_tanggal_utc": datetime.now(timezone.utc).date().isoformat(),
            "jendela_latih": {
                "warmup": "2018-12-01..2018-12-31",
                "rentang_nominal": "2019-01-01..2025-12-31",
                "tanggal_efektif_terakhir_valid": tgl_valid_akhir,
                "catatan_2025_12_31": "2025-12-31 memiliki hujan_mm=NaN akibat pengaman anti-2026 K2a sehingga otomatis tersaring; 0 data >= 2026-01-01.",
                "horizon_latih": "h=0 (diterapkan seragam ke h=0..3 sesuai Tafsir K2b)",
                "l2_lambda": float(l2_lambda),
            },
            "aturan_penggunaan": {
                "uji_prospektif_2027": "WAJIB dipakai seragam tanpa pelatihan ulang untuk SELURUH periode uji prospektif 2027-01-01..2027-12-31.",
                "uji_tunggal_terkunci_2026": "SELARAS DAN DIIZINKAN oleh PRIMER v2.0.0 TERKUNCI (pengembangan_mulai=2019-01-01, pengembangan_akhir=2025-12-31, fungsi fitting <= 2025-12-31, B2 dari 2019-2025); dipakai seragam pada uji tunggal 2026-01-01..2026-11-30 ketika VIIRS_NOAA20_SP lengkap.",
                "ketidakcocokan_dengan_primer": "TIDAK ADA ketidakcocokan dengan PRIMER v2.0.0 TERKUNCI.",
            },
            "rujukan_terkunci": {
                "sha256_primer_json": "13855eb3cc0799c159200fd3d10c7904d3abde7614241c87df09fb591f60a66f",
                "sha256_primer_md": "607e9cb2ea6789a5a3b0f66ee3059abbeeca478af661789a8e649f046c46fcfa",
                "sha256_tafsir_k2b_json": HASH_TAFSIR_K2B_JSON,
                "IZINKAN_EVAL_UJI_SATU_KALI": False,
            },
            "komponen_urutan": list(KOMPONEN_URUTAN_V2),
            "varian_terpilih_per_pulau": VARIAN_TERPILIH_K2B,
            "V0_global_3_pulau": {
                "varian": "V0",
                "bobot": [0.2, 0.2, 0.2, 0.2, 0.2],
                "jumlah_sel_valid_permanen": int(sel_all_valid.size),
                "jumlah_baris_latih_valid_h0": n_baris_valid_v0,
                "p01": _rlist(p01_v0),
                "p99": _rlist(p99_v0),
                "ambang_kelas": ambang_v0,
            },
            "per_pulau": per_pulau_out,
        },
        "b2_npz_arrays": b2_npz_arrays,
    }


def jalankan_pembekuan_parameter(data_dir: Path | None = None) -> Dict[str, Any]:
    t0 = time.perf_counter()
    primer_cfg = verifikasi_primer_terkunci()
    assert primer_cfg["IZINKAN_EVAL_UJI_SATU_KALI"] is False

    dd = Path(data_dir) if data_dir else get_data_dir()
    matriks_path = dd / "kerawanan" / "k2a_matriks" / "matriks_harian_k2a_2018_2025.npz"
    if not matriks_path.exists():
        raise FileNotFoundError(f"Matriks K2a tidak ditemukan: {matriks_path}")

    out_dir = dd / "kerawanan" / "k3b_parameter_beku"
    out_dir.mkdir(parents=True, exist_ok=True)

    with np.load(matriks_path) as m:
        matriks = {k: m[k] for k in m.files}

    fitur = bangun_fitur_mentah_k2b(
        tanggal=[str(x) for x in matriks["tanggal"].tolist()],
        pulau_id=matriks["pulau_id"],
        lat=matriks["lat"],
        lon=matriks["lon"],
        hujan_mm=matriks["hujan_mm"],
        tmax_c=matriks["tmax_c"],
        sm_mean_m3m3=matriks["sm_mean_m3m3"],
        hotspot_count=matriks["hotspot_count"],
    )

    hasil = latih_parameter_beku_2019_2025(fitur, l2_lambda=L2_LAMBDA_SIMPLEX_DEFAULT)
    param_json = hasil["parameter_json"]
    param_json["matriks_sumber_k2a_sha256"] = hitung_sha256_berkas(matriks_path)

    param_path = out_dir / "parameter_operasional_beku_2019_2025.json"
    tulis_json_atomik(param_path, param_json)

    b2_path = out_dir / "b2_klimatologi_2019_2025.npz"
    tmp_b2 = out_dir / "b2_klimatologi_2019_2025.tmp.npz"
    np.savez_compressed(tmp_b2, **hasil["b2_npz_arrays"])
    tmp_b2.replace(b2_path)

    sha_param = hitung_sha256_berkas(param_path)
    sha_b2 = hitung_sha256_berkas(b2_path)

    manifes = {
        "dibuat_utc": datetime.now(timezone.utc).isoformat(),
        "durasi_detik": round(time.perf_counter() - t0, 2),
        "berkas": [
            {"nama": param_path.name, "path": str(param_path), "size_byte": param_path.stat().st_size, "sha256": sha_param},
            {"nama": b2_path.name, "path": str(b2_path), "size_byte": b2_path.stat().st_size, "sha256": sha_b2},
        ],
    }
    manifes_path = out_dir / "manifest_sha256_parameter_beku.json"
    tulis_json_atomik(manifes_path, manifes)
    return {
        "durasi_detik": manifes["durasi_detik"],
        "parameter_path": str(param_path),
        "sha256_parameter_json": sha_param,
        "b2_path": str(b2_path),
        "sha256_b2_npz": sha_b2,
        "manifest_path": str(manifes_path),
        "ringkasan_parameter": {
            "V0_ambang": param_json["V0_global_3_pulau"]["ambang_kelas"],
            "sumatra_V4_bobot": param_json["per_pulau"]["sumatra"]["parameter_terpilih"]["bobot"],
            "sumatra_V4_ambang": param_json["per_pulau"]["sumatra"]["parameter_terpilih"]["ambang_kelas"],
            "kalimantan_V2_bobot": param_json["per_pulau"]["kalimantan"]["parameter_terpilih"]["bobot"],
            "kalimantan_V2_ambang": param_json["per_pulau"]["kalimantan"]["parameter_terpilih"]["ambang_kelas"],
            "papua_terpilih": param_json["per_pulau"]["papua"]["varian_terpilih"],
        },
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Bekukan parameter operasional 2019-2025 (K3b Butir 1).")
    parser.add_argument("--data-dir", type=Path, default=None)
    args = parser.parse_args(argv)
    res = jalankan_pembekuan_parameter(args.data_dir)
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
