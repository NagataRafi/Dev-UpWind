# -*- coding: utf-8 -*-
"""
Analisis Sensitivitas Parameter Peringkat Titik Panas Hulu Asap (Topik G).

Menggunakan `eval/studi_kasus_hulu.py` dan `pipeline/smoke_to_source.py` tanpa mengubah
parameter default. Memvariasikan satu parameter pada satu waktu, grid kecil (Δθ x T),
serta skenario kecepatan angin lemah (50%).
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

from eval.studi_kasus_hulu import (
    ADEGAN_STUDI_KASUS,
    DEFAULT_FIRMS_CACHE_DIR,
    DEFAULT_G2_LABEL_DIR,
    DEFAULT_RAW_OUT_DIR,
    DEFAULT_WEB_JSON_PATH,
    muat_hotspot_cache_csv,
    muat_topeng_konsensus_g2,
)
from pipeline.smoke_to_source import (
    DEFAULT_PGW_KALTENG,
    PARAMETER_HULU_DEFAULT,
    ekstrak_titik_asap_dari_topeng,
    peringkat_hotspot_hulu,
)

DELTA_THETA_LIST = [30.0, 45.0, 60.0]
DURASI_T_LIST = [6.0, 12.0, 24.0]
SKALA_JARAK_LIST = [10.0, 20.0, 40.0]
JENDELA_WAKTU_LIST = [6.0, 12.0, 24.0]


def hitung_jaccard_top_k(
    ranked_a: Sequence[Mapping[str, Any]],
    ranked_b: Sequence[Mapping[str, Any]],
    k: int = 5,
) -> float:
    """Menghitung kemiripan Jaccard pada himpunan Top-K `hotspot_id`."""
    set_a = {str(r["hotspot_id"]) for r in list(ranked_a)[:k]}
    set_b = {str(r["hotspot_id"]) for r in list(ranked_b)[:k]}
    if not set_a and not set_b:
        return 1.0
    union = set_a | set_b
    if not union:
        return 1.0
    return float(len(set_a & set_b) / len(union))


def _average_ranks(values: Sequence[float]) -> List[float]:
    n = len(values)
    indexed = sorted(enumerate(values), key=lambda x: x[1])
    ranks = [0.0] * n
    i = 0
    while i < n:
        j = i
        while j + 1 < n and indexed[j + 1][1] == indexed[i][1]:
            j += 1
        avg_rank = 0.5 * ((i + 1) + (j + 1))
        for p in range(i, j + 1):
            ranks[indexed[p][0]] = avg_rank
        i = j + 1
    return ranks


def hitung_spearman_peringkat(
    ranked_a: Sequence[Mapping[str, Any]],
    ranked_b: Sequence[Mapping[str, Any]],
) -> Optional[float]:
    """
    Menghitung korelasi peringkat Spearman pada kandidat bersama antara `ranked_a` dan `ranked_b`.
    Mengembalikan `None` apabila jumlah kandidat bersama < 2 atau variansi peringkat nol.
    """
    pos_a = {str(r["hotspot_id"]): float(r.get("rank", idx + 1)) for idx, r in enumerate(ranked_a)}
    pos_b = {str(r["hotspot_id"]): float(r.get("rank", idx + 1)) for idx, r in enumerate(ranked_b)}
    common = sorted(set(pos_a.keys()) & set(pos_b.keys()))
    if len(common) < 2:
        return None

    ra = _average_ranks([pos_a[cid] for cid in common])
    rb = _average_ranks([pos_b[cid] for cid in common])

    mean_a = sum(ra) / len(ra)
    mean_b = sum(rb) / len(rb)
    num = sum((a - mean_a) * (b - mean_b) for a, b in zip(ra, rb))
    den_a = math.sqrt(sum((a - mean_a) ** 2 for a in ra))
    den_b = math.sqrt(sum((b - mean_b) ** 2 for b in rb))
    if den_a < 1e-12 or den_b < 1e-12:
        return None
    return round(float(num / (den_a * den_b)), 6)


def _ringkas_satu_variasi(
    nama_uji: str,
    kelompok: str,
    ranked_base: Sequence[Mapping[str, Any]],
    ranked_var: Sequence[Mapping[str, Any]],
    params_var: Mapping[str, Any],
    wind_speed_kmh: float,
) -> Dict[str, Any]:
    ids_base = {str(r["hotspot_id"]) for r in ranked_base}
    ids_var = {str(r["hotspot_id"]) for r in ranked_var}
    n_common = len(ids_base & ids_var)
    top1_base = str(ranked_base[0]["hotspot_id"]) if ranked_base else None
    top1_var = str(ranked_var[0]["hotspot_id"]) if ranked_var else None

    return {
        "nama": nama_uji,
        "kelompok": kelompok,
        "delta_theta_deg": float(params_var["delta_theta_deg"]),
        "durasi_transport_jam": float(params_var["durasi_transport_jam"]),
        "skala_jarak_km": float(params_var["skala_jarak_km"]),
        "jendela_waktu_jam": float(params_var["jendela_waktu_jam"]),
        "wind_speed_kmh": float(wind_speed_kmh),
        "jumlah_kandidat": len(ranked_var),
        "jumlah_kandidat_bersama": n_common,
        "jaccard_top5": round(hitung_jaccard_top_k(ranked_base, ranked_var, k=5), 4),
        "spearman_rho": hitung_spearman_peringkat(ranked_base, ranked_var),
        "top1_id": top1_var,
        "top1_sama": (top1_var == top1_base),
    }


def evaluasi_sensitivitas_adegan(
    titik_tepi_asap: Sequence[Tuple[float, float]],
    sentroid_asap: Tuple[float, float],
    waktu_citra_utc: str,
    hotspots: Iterable[Mapping[str, Any]],
    wind_speed_kmh: float,
    wind_direction_from_deg: float,
) -> Dict[str, Any]:
    """Menjalankan seluruh variasi OFAT, grid Δθ×T, dan angin lemah 50% untuk satu adegan."""
    hp_list = list(hotspots)
    base_res = peringkat_hotspot_hulu(
        titik_tepi_asap=titik_tepi_asap,
        sentroid_asap=sentroid_asap,
        waktu_citra_utc=waktu_citra_utc,
        hotspots=hp_list,
        wind_speed_kmh=wind_speed_kmh,
        wind_direction_from_deg=wind_direction_from_deg,
        params=PARAMETER_HULU_DEFAULT,
    )
    ranked_base = base_res["ranked_sources"]
    baris: List[Dict[str, Any]] = []

    def _run(nama: str, kelompok: str, override: Mapping[str, Any], spd: float) -> None:
        cfg = dict(PARAMETER_HULU_DEFAULT)
        cfg.update(override)
        res = peringkat_hotspot_hulu(
            titik_tepi_asap=titik_tepi_asap,
            sentroid_asap=sentroid_asap,
            waktu_citra_utc=waktu_citra_utc,
            hotspots=hp_list,
            wind_speed_kmh=spd,
            wind_direction_from_deg=wind_direction_from_deg,
            params=cfg,
        )
        baris.append(_ringkas_satu_variasi(nama, kelompok, ranked_base, res["ranked_sources"], cfg, spd))

    # 1. Satu parameter pada satu waktu (OFAT)
    for dt in DELTA_THETA_LIST:
        _run(f"delta_theta={dt:g}", "OFAT_delta_theta", {"delta_theta_deg": dt}, wind_speed_kmh)
    for t_jam in DURASI_T_LIST:
        _run(f"T={t_jam:g}", "OFAT_T", {"durasi_transport_jam": t_jam}, wind_speed_kmh)
    for sk in SKALA_JARAK_LIST:
        _run(f"skala={sk:g}", "OFAT_skala_jarak", {"skala_jarak_km": sk}, wind_speed_kmh)
    for jw in JENDELA_WAKTU_LIST:
        _run(f"jendela={jw:g}", "OFAT_jendela_waktu", {"jendela_waktu_jam": jw}, wind_speed_kmh)

    # 2. Grid gabungan Δθ x T
    for dt in DELTA_THETA_LIST:
        for t_jam in DURASI_T_LIST:
            _run(
                f"grid_dtheta={dt:g}_T={t_jam:g}",
                "GRID_dtheta_x_T",
                {"delta_theta_deg": dt, "durasi_transport_jam": t_jam},
                wind_speed_kmh,
            )

    # 3. Skenario angin lemah disengaja (kecepatan -50%)
    _run("angin_lemah_50pct", "ANGIN_LEMAH", {}, 0.5 * float(wind_speed_kmh))

    return {
        "default_summary": {
            "jumlah_kandidat": len(ranked_base),
            "top1_id": ranked_base[0]["hotspot_id"] if ranked_base else None,
            "wind_speed_kmh": float(wind_speed_kmh),
            "wind_direction_from_deg": float(wind_direction_from_deg),
        },
        "variasi": baris,
    }


def jalankan_analisis_sensitivitas(
    label_dir: Path = DEFAULT_G2_LABEL_DIR,
    firms_cache_dir: Path = DEFAULT_FIRMS_CACHE_DIR,
    web_json_path: Path = DEFAULT_WEB_JSON_PATH,
    raw_out_dir: Path = DEFAULT_RAW_OUT_DIR,
) -> Dict[str, Any]:
    """Menjalankan analisis sensitivitas pada 2 adegan studi kasus G2 dan menulis JSON mentah."""
    web_data = json.loads(Path(web_json_path).read_text(encoding="utf-8"))
    wind_by_scene = {
        sc["scene_id"]: (
            float(sc["metadata"]["wind_speed_kmh"]),
            float(sc["metadata"]["wind_direction_from_deg"]),
        )
        for sc in web_data["scenes"]
    }

    hasil_adegan: Dict[str, Any] = {}
    for cfg in ADEGAN_STUDI_KASUS:
        sid = cfg["scene_id"]
        mask = muat_topeng_konsensus_g2(sid, label_dir=label_dir)
        sentroid, tepi = ekstrak_titik_asap_dari_topeng(mask, DEFAULT_PGW_KALTENG)
        if sentroid is None:
            raise RuntimeError(f"Topeng kosong untuk {sid}")
        spd, wdir = wind_by_scene[sid]
        hotspots = muat_hotspot_cache_csv(
            Path(firms_cache_dir) / cfg["firms_csv"],
            scene_id=sid,
            firms_source=cfg["firms_source"],
        )
        hasil_adegan[sid] = evaluasi_sensitivitas_adegan(
            titik_tepi_asap=tepi,
            sentroid_asap=sentroid,
            waktu_citra_utc=cfg["waktu_utc"],
            hotspots=hotspots,
            wind_speed_kmh=spd,
            wind_direction_from_deg=wdir,
        )

    out_path = Path(raw_out_dir) / "sensitivitas_hulu_g2.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"parameter_default": PARAMETER_HULU_DEFAULT, "scenes": hasil_adegan}
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return {"raw_json_path": str(out_path), **payload}


def main() -> int:
    parser = argparse.ArgumentParser(description="Analisis sensitivitas peringkat hulu asap G2.")
    parser.add_argument("--label-dir", type=Path, default=DEFAULT_G2_LABEL_DIR)
    parser.add_argument("--firms-cache-dir", type=Path, default=DEFAULT_FIRMS_CACHE_DIR)
    parser.add_argument("--web-json-path", type=Path, default=DEFAULT_WEB_JSON_PATH)
    parser.add_argument("--raw-out-dir", type=Path, default=DEFAULT_RAW_OUT_DIR)
    args = parser.parse_args()

    res = jalankan_analisis_sensitivitas(
        label_dir=args.label_dir,
        firms_cache_dir=args.firms_cache_dir,
        web_json_path=args.web_json_path,
        raw_out_dir=args.raw_out_dir,
    )
    for sid, sc in res["scenes"].items():
        print(f"=== {sid} (default={sc['default_summary']}) ===")
        for row in sc["variasi"]:
            print(
                f"  {row['kelompok']:18s} | {row['nama']:24s} | n={row['jumlah_kandidat']:3d} "
                f"| jac5={row['jaccard_top5']:.4f} | rho={row['spearman_rho']} | top1_sama={row['top1_sama']}"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
