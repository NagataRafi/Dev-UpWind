# -*- coding: utf-8 -*-
"""
CLI Satu-Kali "Indeks Kerawanan Api" (Eksperimental, Berbasis Aturan).

Pola serupa `pipeline/jalankan_terkini.py`:
  python -m pipeline.jalankan_kerawanan --wilayah kalteng --out web/public/hulu/kerawanan_kalteng.json

Kunci FIRMS dibaca melalui `pipeline.config.get_firms_map_key()` tanpa mencetak/menyimpan nilainya.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline.config import DATA_ROOT, get_firms_map_key
from pipeline.kerawanan import (
    DEFAULT_CONFIG_PATH,
    agregasi_hotspot_harian_ke_grid,
    agregasi_jam_ke_harian_utc,
    ambil_open_meteo_hourly_batch,
    bangun_grid_sel,
    bangun_payload_kerawanan_harian,
    hitung_baris_fitur_sel,
    hitung_sha256_konfigurasi,
    muat_konfigurasi_kerawanan,
    unduh_firms_rentang_bercache,
)
from tools.uji_api.uji_api import samarkan_kunci


def _ambil_cuaca_operasional(
    grid_info: Mapping[str, Any],
    cfg: Mapping[str, Any],
    opener: Optional[Callable[..., Any]] = None,
) -> Dict[str, Dict[str, Dict[str, Optional[float]]]]:
    coords = [(float(s["lat"]), float(s["lon"])) for s in grid_info["sel"]]
    resps = ambil_open_meteo_hourly_batch(
        coords=coords,
        url_base=cfg["api"]["open_meteo_forecast_url"],
        cfg=cfg,
        model=cfg["api"]["model_operasional"],
        past_days=int(cfg["api"]["past_days_operasional"]),
        forecast_days=int(cfg["api"]["forecast_days_operasional"]),
        opener=opener,
    )
    hasil: Dict[str, Dict[str, Dict[str, Optional[float]]]] = {}
    for s, r in zip(grid_info["sel"], resps):
        hr = r.get("hourly") or {}
        hasil[s["cell_id"]] = agregasi_jam_ke_harian_utc(
            times_iso_utc=hr.get("time") or [],
            precip_mm=hr.get("precipitation") or [],
            temp_c=hr.get("temperature_2m") or [],
            sm_m3m3=hr.get("soil_moisture_0_to_7cm") or [],
            cfg=cfg,
        )
    return hasil


def jalankan_kerawanan(
    wilayah: str,
    out_path: Path,
    config_path: Path = DEFAULT_CONFIG_PATH,
    tanggal_terbit: Optional[str] = None,
    cache_dir: Optional[Path] = None,
    weather_fetcher: Optional[Callable[..., Dict[str, Dict[str, Dict[str, Optional[float]]]]]] = None,
    firms_fetcher: Optional[Callable[..., List[Dict[str, Any]]]] = None,
    compact_json: bool = True,
) -> Dict[str, Any]:
    """Menjalankan perhitungan indeks kerawanan api satu-kali untuk horizon 0..3."""
    cfg = muat_konfigurasi_kerawanan(config_path)
    if wilayah not in cfg["grid"]["wilayah"]:
        raise ValueError(f"Wilayah tidak dikenal: {wilayah}")
    cfg_sha = hitung_sha256_konfigurasi(config_path)
    grid_info = bangun_grid_sel(cfg, wilayah)

    waktu_ambil = datetime.now(timezone.utc)
    if tanggal_terbit:
        dt_terbit = datetime.fromisoformat(f"{tanggal_terbit[:10]}T00:00:00+00:00").astimezone(timezone.utc)
    else:
        dt_terbit = datetime(waktu_ambil.year, waktu_ambil.month, waktu_ambil.day, tzinfo=timezone.utc)
    tgl_t = dt_terbit.date()
    j_hp = int(cfg["jendela"]["hotspot_riwayat_hari"])
    hp_mulai = tgl_t - timedelta(days=j_hp)
    hp_akhir = tgl_t - timedelta(days=1)

    catatan: List[str] = []
    status = "ok"
    kunci_firms = get_firms_map_key()

    # 1. Cuaca operasional (past_days + forecast_days, model terkunci)
    cuaca_harian: Dict[str, Dict[str, Dict[str, Optional[float]]]] = {}
    try:
        wf = weather_fetcher or _ambil_cuaca_operasional
        cuaca_harian = wf(grid_info=grid_info, cfg=cfg)
    except Exception as exc:
        status = "data tidak lengkap"
        catatan.append(f"Open-Meteo Forecast gagal: {samarkan_kunci(str(exc), kunci_firms)}")

    # 2. Hotspot 30 hari STRICT < t (tanggal [t-30, t-1]) dari satu sensor VIIRS NOAA-20
    hotspot_grid: Dict[str, Any] = {}
    sumber_hp_desc = f"NASA FIRMS {cfg['sensor_firms']['operasional']} (confidence: {','.join(cfg['sensor_firms']['confidence_lolos'])})"
    try:
        if firms_fetcher is not None:
            raw_hp = firms_fetcher(wilayah=wilayah, mulai=hp_mulai, akhir=hp_akhir, cfg=cfg)
        else:
            raw_hp = []
            min_nrt = cfg["sensor_firms"].get("min_date_nrt_terverifikasi")
            if min_nrt and hp_mulai.isoformat() < min_nrt:
                batas_sp = min(hp_akhir, datetime.fromisoformat(min_nrt).date() - timedelta(days=1))
                raw_hp.extend(
                    unduh_firms_rentang_bercache(
                        wilayah,
                        hp_mulai,
                        batas_sp,
                        source=cfg["sensor_firms"]["arsip"],
                        cfg=cfg,
                        cache_dir=cache_dir,
                    )
                )
                sumber_hp_desc += f" + {cfg['sensor_firms']['arsip']} untuk transisi < {min_nrt}"
            mulai_nrt = max(hp_mulai, datetime.fromisoformat(min_nrt).date()) if min_nrt else hp_mulai
            if mulai_nrt <= hp_akhir:
                raw_hp.extend(
                    unduh_firms_rentang_bercache(
                        wilayah,
                        mulai_nrt,
                        hp_akhir,
                        source=cfg["sensor_firms"]["operasional"],
                        cfg=cfg,
                        cache_dir=cache_dir,
                    )
                )
        tgl_daftar = [(hp_mulai + timedelta(days=k)).isoformat() for k in range(j_hp)]
        hotspot_grid = agregasi_hotspot_harian_ke_grid(
            hotspots=raw_hp,
            grid_info=grid_info,
            confidence_lolos=cfg["sensor_firms"]["confidence_lolos"],
            tanggal_valid=tgl_daftar,
        )
    except Exception as exc:
        status = "data tidak lengkap"
        catatan.append(f"Unduhan FIRMS gagal: {samarkan_kunci(str(exc), kunci_firms)}")

    # Pemetaan kuantil ERA5 -> operasional bila tersedia dari kalibrasi sementara 2022
    kal = cfg.get("kalibrasi_operasional") or {}
    status_kal = str(kal.get("status") or "")
    peta_kuantil = (
        kal.get("pemetaan_kuantil")
        if status_kal in ("pemetaan_kuantil_2022", "pemetaan_kuantil_2022_sementara")
        else None
    )
    if cfg["normalisasi"].get("parameter") is None:
        status = "data tidak lengkap"
        catatan.append("Parameter normalisasi periode awal belum dikunci di config/kerawanan.json.")

    clamp_per_komp: Dict[str, int] = {
        "hujan_14h_mm": 0,
        "soil_moisture_0_7cm_m3m3": 0,
        "suhu_maks_c": 0,
    }
    total_sel_horizon_terjepit = 0
    horizons_data: List[Dict[str, Any]] = []
    for h in cfg["jendela"]["horizon_hari"]:
        baris = hitung_baris_fitur_sel(
            grid_info=grid_info,
            cuaca_harian=cuaca_harian,
            hotspot_grid_harian=hotspot_grid,
            tanggal_terbit=tgl_t,
            horizon_hari=int(h),
            cfg=cfg,
            peta_kuantil=peta_kuantil,
        )
        sel_out = []
        for b in baris:
            km = dict(b["komponen_mentah"])
            km.pop("hotspot_30h_log1p", None)
            dlr = list(b.get("di_luar_rentang_kalibrasi") or [])
            if dlr:
                total_sel_horizon_terjepit += 1
                for k in dlr:
                    clamp_per_komp[k] = clamp_per_komp.get(k, 0) + 1
            sel_out.append(
                {
                    "cell_id": b["cell_id"],
                    "lat": b["lat"],
                    "lon": b["lon"],
                    "status": b["status"],
                    "komponen_mentah": km,
                    "komponen_norm": b["komponen_norm"],
                    "indeks": b["indeks"],
                    "kelas": b["kelas"],
                    "di_luar_rentang_kalibrasi": dlr,
                }
            )
        horizons_data.append(
            {
                "horizon_hari": int(h),
                "tanggal_target_utc": (tgl_t + timedelta(days=int(h))).isoformat(),
                "sel": sel_out,
            }
        )

    sumber = {
        "cuaca_masa_lalu": f"Open-Meteo Forecast past_days={cfg['api']['past_days_operasional']} (model={cfg['api']['model_operasional']}, CC BY 4.0)",
        "cuaca_prakiraan": f"Open-Meteo Forecast forecast_days={cfg['api']['forecast_days_operasional']} (model={cfg['api']['model_operasional']}, CC BY 4.0)",
        "hotspot": sumber_hp_desc,
    }
    ringkasan_clamp = {
        "per_komponen_sel_hari": clamp_per_komp,
        "total_sel_horizon_terjepit": total_sel_horizon_terjepit,
    }
    payload = bangun_payload_kerawanan_harian(
        wilayah=wilayah,
        grid_info=grid_info,
        horizons_data=horizons_data,
        cfg=cfg,
        config_sha256=cfg_sha,
        waktu_terbit_utc=dt_terbit.strftime("%Y-%m-%dT%H:%M:%SZ"),
        waktu_ambil_data_utc=waktu_ambil.strftime("%Y-%m-%dT%H:%M:%SZ"),
        sumber=sumber,
        status=status,
        catatan_kelengkapan=catatan,
        ringkasan_di_luar_rentang_kalibrasi=ringkasan_clamp,
    )

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if compact_json:
        teks_json = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
    else:
        teks_json = json.dumps(payload, indent=2, ensure_ascii=False)
    if kunci_firms:
        teks_json = samarkan_kunci(teks_json, kunci_firms)
    out_path.write_text(teks_json, encoding="utf-8")

    for msg in catatan:
        print(f"[PERINGATAN KERAWANAN] {samarkan_kunci(msg, kunci_firms)}", file=sys.stderr)
    return payload


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="CLI satu-kali Indeks Kerawanan Api (eksperimental).")
    parser.add_argument("--wilayah", required=True, choices=["riau", "kalteng"])
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG_PATH)
    parser.add_argument("--tanggal-terbit", default=None, help="Tanggal terbit UTC YYYY-MM-DD (bawaan: hari ini UTC).")
    parser.add_argument("--cache-dir", type=Path, default=None)
    parser.add_argument("--pretty", action="store_true", help="Tulis JSON berindentasi.")
    args = parser.parse_args(argv)

    out = args.out or (REPO_ROOT / "web" / "public" / "hulu" / f"kerawanan_{args.wilayah}.json")
    payload = jalankan_kerawanan(
        wilayah=args.wilayah,
        out_path=out,
        config_path=args.config,
        tanggal_terbit=args.tanggal_terbit,
        cache_dir=args.cache_dir,
        compact_json=not args.pretty,
    )
    ukuran = out.stat().st_size
    n_ok = sum(1 for s in payload["horizons"][0]["sel"] if s["status"] == "ok")
    n_tot = len(payload["horizons"][0]["sel"])
    print(
        f"[{args.wilayah}] status={payload['status']} terbit={payload['waktu_terbit_utc']} "
        f"sel_ok_h0={n_ok}/{n_tot} ukuran_byte={ukuran} out={out}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
