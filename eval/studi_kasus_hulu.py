# -*- coding: utf-8 -*-
"""
Studi Kasus Kualitatif Peringkat Titik Panas Hulu Asap pada Gelombang 2 Terkurasi
(`kalteng_2019-09-24` dan `kalteng_2023-10-02`).

Menyimpan keluaran mentah dan visual ke `D:/upwind_data/laporan_lokal/hulu/` (luar git)
serta JSON ringkas kompatibel dasbor (`RankedSource`) ke `web/public/hulu/studi_kasus_g2.json`.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Tuple

import numpy as np

from pilot.metrik import SLICES_KALTENG, rakit_mosaik_label_460x640
from pipeline.smoke_to_source import (
    DEFAULT_PGW_KALTENG,
    PARAMETER_HULU_DEFAULT,
    bangun_json_dasbor_hulu,
    ekstrak_titik_asap_dari_topeng,
    parse_waktu_firms_utc,
    peringkat_hotspot_hulu,
)

from pipeline.config import get_data_dir

REPO_ROOT = Path(__file__).resolve().parent.parent
_DATA_DIR = get_data_dir()
DEFAULT_G2_LABEL_DIR = _DATA_DIR / "dataset_g2_v3" / "label"
DEFAULT_FIRMS_CACHE_DIR = _DATA_DIR / "firms_cache"
DEFAULT_RAW_OUT_DIR = _DATA_DIR / "laporan_lokal" / "hulu"
DEFAULT_WEB_JSON_PATH = REPO_ROOT / "web" / "public" / "hulu" / "studi_kasus_g2.json"

KALTENG_BBOX: List[float] = [109.8, -4.8, 116.2, -0.2]  # [min_lon, min_lat, max_lon, max_lat]

ADEGAN_STUDI_KASUS: List[Dict[str, str]] = [
    {
        "scene_id": "kalteng_2019-09-24",
        "tanggal": "2019-09-24",
        "waktu_utc": "2019-09-24T03:00:00Z",
        "jam_cari_open_meteo": "2019-09-24T03:00",
        "firms_csv": "kalteng_VIIRS_SNPP_SP_2019-09-22_5d.csv",
        "firms_source": "VIIRS_SNPP_SP",
    },
    {
        "scene_id": "kalteng_2023-10-02",
        "tanggal": "2023-10-02",
        "waktu_utc": "2023-10-02T03:00:00Z",
        "jam_cari_open_meteo": "2023-10-02T03:00",
        "firms_csv": "kalteng_VIIRS_SNPP_SP_2023-09-28_5d.csv",
        "firms_source": "VIIRS_SNPP_SP",
    },
]


def muat_topeng_konsensus_g2(scene_id: str, label_dir: Path = DEFAULT_G2_LABEL_DIR) -> np.ndarray:
    """Merakit topeng biner asap pasti (`label == 1`) 460x640 dari 6 patch `dataset_g2_v3`."""
    patch_labels = []
    patch_lb = []
    for idx in range(len(SLICES_KALTENG)):
        fp = Path(label_dir) / f"patch_{scene_id}_kalteng_p{idx:02d}.npz"
        with np.load(fp, allow_pickle=False) as d:
            patch_labels.append(d["label"].astype(np.uint8))
            patch_lb.append(d["luar_bingkai"].astype(np.uint8))
    lbl_mosaic, _ = rakit_mosaik_label_460x640(patch_labels, patch_lb, SLICES_KALTENG)
    return (lbl_mosaic == 1).astype(np.uint8)


def muat_hotspot_cache_csv(
    csv_path: Path, scene_id: str, firms_source: str = "VIIRS_SNPP_SP"
) -> List[Dict[str, Any]]:
    """Membaca baris hotspot FIRMS dari berkas CSV cache lokal tanpa jaringan."""
    hasil: List[Dict[str, Any]] = []
    with open(csv_path, encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for idx, row in enumerate(reader):
            dt = parse_waktu_firms_utc(row["acq_date"], row["acq_time"])
            sat_val = row.get("satellite") or firms_source
            hasil.append(
                {
                    "id": f"hp_{scene_id}_{idx:05d}",
                    "time_utc": dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "lat": float(row["latitude"]),
                    "lon": float(row["longitude"]),
                    "source": f"{firms_source} ({sat_val})",
                    "satellite": sat_val,
                    "firms_source": firms_source,
                    "confidence": row.get("confidence", "n"),
                    "frp": float(row.get("frp") or 0.0),
                    "acq_date": row["acq_date"],
                    "acq_time": row["acq_time"],
                    "is_peat": False,  # Format peta gambut belum terverifikasi di repo [Asumsi]
                    "is_mock": False,
                }
            )
    return hasil


def ambil_angin_open_meteo_archive(
    lat: float, lon: float, tanggal: str, jam_target: str
) -> Dict[str, Any]:
    """Mengambil wind_speed_10m (km/h) dan wind_direction_10m (deg) dari Open-Meteo Archive API."""
    url = (
        "https://archive-api.open-meteo.com/v1/archive"
        f"?latitude={lat:.4f}&longitude={lon:.4f}"
        f"&start_date={tanggal}&end_date={tanggal}"
        "&hourly=wind_speed_10m,wind_direction_10m"
        "&wind_speed_unit=kmh&timezone=UTC"
    )
    req = urllib.request.Request(url, headers={"User-Agent": "Upwind-Research/1.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    hourly = data["hourly"]
    times = hourly["time"]
    if jam_target not in times:
        raise ValueError(f"Jam target {jam_target} tidak ditemukan pada respons Open-Meteo: {times[:5]}...")
    idx = times.index(jam_target)
    return {
        "url": url,
        "time_slot": times[idx],
        "wind_speed_kmh": float(hourly["wind_speed_10m"][idx]),
        "wind_direction_from_deg": float(hourly["wind_direction_10m"][idx]),
        "hourly_units": data.get("hourly_units", {}),
        "elevation": data.get("elevation"),
        "latitude_api": data.get("latitude"),
        "longitude_api": data.get("longitude"),
        "raw_response": data,
    }


def _simpan_plot_kasus(
    mask_biner: np.ndarray,
    hasil: Mapping[str, Any],
    angin: Mapping[str, Any],
    scene_id: str,
    out_png: Path,
) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(9, 6.5), dpi=140)
    # Tampilkan mask pada extent lonW..lonE, latS..latN
    lon_w = DEFAULT_PGW_KALTENG[4] - 0.5 * DEFAULT_PGW_KALTENG[0]
    lon_e = lon_w + 640 * DEFAULT_PGW_KALTENG[0]
    lat_n = DEFAULT_PGW_KALTENG[5] - 0.5 * DEFAULT_PGW_KALTENG[3]
    lat_s = lat_n + 460 * DEFAULT_PGW_KALTENG[3]
    ax.imshow(
        mask_biner,
        cmap="Greys",
        alpha=0.55,
        extent=[lon_w, lon_e, lat_s, lat_n],
        origin="upper",
        aspect="equal",
    )

    ev = hasil["semua_hotspot_dievaluasi"]
    gagal = [e for e in ev if not e["lolos"] and abs(e["delta_waktu_jam"]) <= 12.0]
    lolos = [e for e in ev if e["lolos"]]
    if gagal:
        ax.scatter(
            [e["lon"] for e in gagal],
            [e["lat"] for e in gagal],
            s=8,
            c="#94a3b8",
            alpha=0.45,
            label=f"Hotspot +-12j non-kandidat ({len(gagal)})",
        )
    if lolos:
        ax.scatter(
            [e["lon"] for e in lolos],
            [e["lat"] for e in lolos],
            s=28,
            c="#ef4444",
            edgecolors="#7f1d1d",
            linewidths=0.6,
            label=f"Kandidat sektor hulu ({len(lolos)})",
        )

    meta = hasil["metadata"]
    sc = meta["sentroid_asap"]
    th = meta["tepi_hulu"]
    if sc:
        ax.scatter([sc["lon"]], [sc["lat"]], s=90, c="#0284c7", marker="x", linewidths=2, label="Sentroid asap")
    if th:
        ax.scatter([th["lon"]], [th["lat"]], s=90, c="#f59e0b", marker="^", edgecolors="#000", label="Tepi hulu")
        # Gambar garis batas sektor +-45 deg ke arah asal angin
        ang_asal = float(angin["wind_direction_from_deg"])
        d_km = max(10.0, float(meta["d_maks_km"]))
        for delta in (-45.0, 0.0, 45.0):
            rad = math.radians(ang_asal + delta)
            d_lat = (d_km / 111.32) * math.cos(rad)
            d_lon = (d_km / (111.32 * math.cos(math.radians(th["lat"])))) * math.sin(rad)
            ls = "-" if delta == 0.0 else "--"
            ax.plot([th["lon"], th["lon"] + d_lon], [th["lat"], th["lat"] + d_lat], linestyle=ls, color="#f59e0b", linewidth=1.3)

    ax.set_xlim(KALTENG_BBOX[0], KALTENG_BBOX[2])
    ax.set_ylim(KALTENG_BBOX[1], KALTENG_BBOX[3])
    ax.set_title(
        f"Studi Kasus Hulu (Eksperimental): {scene_id}\n"
        f"Angin dari {angin['wind_direction_from_deg']:.0f} deg, {angin['wind_speed_kmh']:.1f} km/h | d_maks={meta['d_maks_km']:.1f} km | Lolos={len(lolos)}"
    )
    ax.set_xlabel("Bujur (deg)")
    ax.set_ylabel("Lintang (deg)")
    ax.legend(loc="upper right", fontsize=8)
    ax.grid(True, linestyle=":", alpha=0.4)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(out_png, dpi=140)
    plt.close(fig)


def jalankan_studi_kasus_hulu(
    label_dir: Path = DEFAULT_G2_LABEL_DIR,
    firms_cache_dir: Path = DEFAULT_FIRMS_CACHE_DIR,
    raw_out_dir: Path = DEFAULT_RAW_OUT_DIR,
    web_json_path: Path = DEFAULT_WEB_JSON_PATH,
    maks_kandidat_dasbor: int = 30,
) -> Dict[str, Any]:
    """Menjalankan studi kasus kualitatif 2 adegan G2 dan menulis keluaran lokal + JSON dasbor."""
    raw_out_dir = Path(raw_out_dir)
    raw_out_dir.mkdir(parents=True, exist_ok=True)
    web_json_path = Path(web_json_path)
    web_json_path.parent.mkdir(parents=True, exist_ok=True)

    adegan_web: List[Dict[str, Any]] = []
    adegan_raw: List[Dict[str, Any]] = []

    for cfg in ADEGAN_STUDI_KASUS:
        scene_id = cfg["scene_id"]
        mask_biner = muat_topeng_konsensus_g2(scene_id, label_dir=label_dir)
        sentroid, tepi = ekstrak_titik_asap_dari_topeng(mask_biner, DEFAULT_PGW_KALTENG)
        if sentroid is None:
            raise RuntimeError(f"Topeng konsensus kosong untuk {scene_id}")

        angin = ambil_angin_open_meteo_archive(
            lat=sentroid[0],
            lon=sentroid[1],
            tanggal=cfg["tanggal"],
            jam_target=cfg["jam_cari_open_meteo"],
        )
        hotspots = muat_hotspot_cache_csv(
            Path(firms_cache_dir) / cfg["firms_csv"],
            scene_id=scene_id,
            firms_source=cfg["firms_source"],
        )
        hasil = peringkat_hotspot_hulu(
            titik_tepi_asap=tepi,
            sentroid_asap=sentroid,
            waktu_citra_utc=cfg["waktu_utc"],
            hotspots=hotspots,
            wind_speed_kmh=angin["wind_speed_kmh"],
            wind_direction_from_deg=angin["wind_direction_from_deg"],
        )

        # Plot visual lokal (luar git)
        plot_path = raw_out_dir / f"studi_kasus_hulu_{scene_id}.png"
        _simpan_plot_kasus(mask_biner, hasil, angin, scene_id, plot_path)

        # Hitung komponen u, v (m/s) sesuai rumus DESAIN_TITIK_PANAS_HULU.md
        spd_ms = angin["wind_speed_kmh"] / 3.6
        dir_rad = math.radians(angin["wind_direction_from_deg"])
        u_ms = -spd_ms * math.sin(dir_rad)
        v_ms = -spd_ms * math.cos(dir_rad)

        hp_by_id = {h["id"]: h for h in hotspots}
        ranked_top = hasil["ranked_sources"][:maks_kandidat_dasbor]
        hotspots_top = [hp_by_id[r["hotspot_id"]] for r in ranked_top if r["hotspot_id"] in hp_by_id]

        # Ringkas alasan gagal terbanyak untuk transparansi di laporan & UI
        alasan_counts: Dict[str, int] = {}
        dalam_jendela = 0
        for ev in hasil["semua_hotspot_dievaluasi"]:
            if abs(ev["delta_waktu_jam"]) <= PARAMETER_HULU_DEFAULT["jendela_waktu_jam"]:
                dalam_jendela += 1
            if not ev["lolos"]:
                key = ev["alasan"].split(";")[0].split("(")[0].strip()
                alasan_counts[key] = alasan_counts.get(key, 0) + 1

        scene_meta = dict(hasil["metadata"])
        scene_meta.update(
            {
                "scene_id": scene_id,
                "region_id": "kalteng",
                "bbox": KALTENG_BBOX,
                "smoke_pixels": int(np.sum(mask_biner)),
                "smoke_area_km2": round(float(np.sum(mask_biner)) * 1.23, 2),
                "hotspot_dalam_jendela_12j": dalam_jendela,
                "ringkasan_penolakan": alasan_counts,
                "sumber": {
                    "citra": "Himawari-8/9 (JMA/NOAA AWS Open Data) -> label konsensus G2 v3 (dataset_g2_v3)",
                    "hotspot": f"NASA FIRMS {cfg['firms_source']} (cache {cfg['firms_csv']})",
                    "angin": "Open-Meteo Historical Weather API (/v1/archive, CC BY 4.0)",
                },
            }
        )

        adegan_raw.append(
            {
                "scene_id": scene_id,
                "metadata": scene_meta,
                "angin_open_meteo": {k: v for k, v in angin.items() if k != "raw_response"},
                "open_meteo_raw_response": angin["raw_response"],
                "ranked_sources": hasil["ranked_sources"],
                "semua_hotspot_dievaluasi": hasil["semua_hotspot_dievaluasi"],
            }
        )

        adegan_web.append(
            {
                "scene_id": scene_id,
                "metadata": scene_meta,
                "wind": [
                    {
                        "time_utc": cfg["waktu_utc"],
                        "lat": scene_meta["sentroid_asap"]["lat"],
                        "lon": scene_meta["sentroid_asap"]["lon"],
                        "u": round(u_ms, 3),
                        "v": round(v_ms, 3),
                        "height_m": 10,
                        "source": "Open-Meteo Archive (/v1/archive)",
                        "is_mock": False,
                    }
                ],
                "hotspots": hotspots_top,
                "ranked_sources": ranked_top,
            }
        )

    raw_json_path = raw_out_dir / "hasil_studi_kasus_hulu_g2.json"
    raw_json_path.write_text(json.dumps({"scenes": adegan_raw}, indent=2), encoding="utf-8")

    web_payload = bangun_json_dasbor_hulu(
        adegan_web,
        metadata_global={
            "maks_kandidat_ditampilkan_per_adegan": maks_kandidat_dasbor,
            "parameter_terkunci": PARAMETER_HULU_DEFAULT,
            "catatan": "Studi kasus kualitatif G2 tanpa kebenaran dasar sumber; peringkat kandidat bersifat eksperimental.",
        },
    )
    web_json_path.write_text(json.dumps(web_payload, indent=2), encoding="utf-8")

    return {
        "raw_json_path": str(raw_json_path),
        "web_json_path": str(web_json_path),
        "scenes": adegan_raw,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Jalankan studi kasus kualitatif hulu asap G2.")
    parser.add_argument("--label-dir", type=Path, default=DEFAULT_G2_LABEL_DIR)
    parser.add_argument("--firms-cache-dir", type=Path, default=DEFAULT_FIRMS_CACHE_DIR)
    parser.add_argument("--raw-out-dir", type=Path, default=DEFAULT_RAW_OUT_DIR)
    parser.add_argument("--web-json-path", type=Path, default=DEFAULT_WEB_JSON_PATH)
    args = parser.parse_args()

    res = jalankan_studi_kasus_hulu(
        label_dir=args.label_dir,
        firms_cache_dir=args.firms_cache_dir,
        raw_out_dir=args.raw_out_dir,
        web_json_path=args.web_json_path,
    )
    for sc in res["scenes"]:
        m = sc["metadata"]
        print(
            f"{sc['scene_id']}: smoke_px={m['smoke_pixels']} "
            f"sentroid=({m['sentroid_asap']['lat']}, {m['sentroid_asap']['lon']}) "
            f"tepi_hulu=({m['tepi_hulu']['lat']}, {m['tepi_hulu']['lon']}) "
            f"wind={m['wind_speed_kmh']} km/h from {m['wind_direction_from_deg']} deg "
            f"d_maks={m['d_maks_km']} km "
            f"hp_total={m['total_hotspot_masukan']} hp_12j={m['hotspot_dalam_jendela_12j']} "
            f"lolos={m['jumlah_lolos']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
