# -*- coding: utf-8 -*-
"""
Modul Inti Pemeringkatan Titik Panas Hulu Asap (Smoke-to-Source).

Seluruh fungsi pada modul ini bersifat murni (tanpa panggilan jaringan/HTTP).
Aturan kontrak data mengacu pada `web/src/types.ts` (RankedSource),
`docs/KONTRAK_DATA.md`, dan `docs/DESAIN_TITIK_PANAS_HULU.md`.
"""

from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

import numpy as np

# Konstanta elipsoid WGS84
WGS84_A = 6378137.0
WGS84_F = 1.0 / 298.257223563
WGS84_B = (1.0 - WGS84_F) * WGS84_A

# Default PGW Kalimantan Tengah pada grid 0,01 derajat (460x640) ter-rektifikasi
DEFAULT_PGW_KALTENG: Tuple[float, float, float, float, float, float] = (
    0.01,
    0.0,
    0.0,
    -0.01,
    109.805,
    -0.205,
)

# Parameter terkunci eksperimental (TIDAK disetel berdasarkan hasil studi kasus)
PARAMETER_HULU_DEFAULT: Dict[str, Any] = {
    "delta_theta_deg": 45.0,
    "durasi_transport_jam": 12.0,
    "skala_jarak_km": 20.0,  # [Asumsi] skala peluruhan jarak exp(-jarak / skala)
    "jendela_waktu_jam": 12.0,
    "method_version": "smoke_to_source_v0.1_eksperimental",
}


def arah_gerak_asap_deg(arah_asal_angin_deg: float) -> float:
    """Mengonversi arah ASAL angin meteorologi (derajat) menjadi arah gerak asap (+180 deg)."""
    return float((float(arah_asal_angin_deg) + 180.0) % 360.0)


def selisih_sudut_deg(sudut_a: float, sudut_b: float) -> float:
    """Mengembalikan selisih sudut terpendek pada [0, 180] derajat (aman wrap-around 0/360)."""
    diff = (float(sudut_a) - float(sudut_b) + 180.0) % 360.0 - 180.0
    return abs(diff)


def jarak_dan_bearing_wgs84(
    lat1: float, lon1: float, lat2: float, lon2: float
) -> Tuple[float, float]:
    """
    Menghitung jarak geodesik WGS84 (km) dan azimuth awal (derajat 0..360 dari Utara)
    dari titik 1 ke titik 2 menggunakan rumus Vincenty inverse.
    """
    phi1 = math.radians(float(lat1))
    phi2 = math.radians(float(lat2))
    lam1 = math.radians(float(lon1))
    lam2 = math.radians(float(lon2))

    if abs(phi1 - phi2) < 1e-12 and abs(lam1 - lam2) < 1e-12:
        return 0.0, 0.0

    U1 = math.atan((1.0 - WGS84_F) * math.tan(phi1))
    U2 = math.atan((1.0 - WGS84_F) * math.tan(phi2))
    L = lam2 - lam1
    # Normalisasi selisih bujur ke [-pi, pi]
    L = (L + math.pi) % (2.0 * math.pi) - math.pi

    sinU1, cosU1 = math.sin(U1), math.cos(U1)
    sinU2, cosU2 = math.sin(U2), math.cos(U2)

    lam = L
    converged = False
    sin_sigma = 0.0
    cos_sigma = 1.0
    sigma = 0.0
    cos_sq_alpha = 1.0
    cos_2sigma_m = 0.0
    sin_lam = 0.0
    cos_lam = 1.0

    for _ in range(200):
        sin_lam = math.sin(lam)
        cos_lam = math.cos(lam)
        t1 = cosU2 * sin_lam
        t2 = cosU1 * sinU2 - sinU1 * cosU2 * cos_lam
        sin_sigma = math.hypot(t1, t2)
        if sin_sigma < 1e-15:
            return 0.0, 0.0
        cos_sigma = sinU1 * sinU2 + cosU1 * cosU2 * cos_lam
        sigma = math.atan2(sin_sigma, cos_sigma)
        sin_alpha = (cosU1 * cosU2 * sin_lam) / sin_sigma
        cos_sq_alpha = max(0.0, 1.0 - sin_alpha * sin_alpha)
        if cos_sq_alpha > 1e-15:
            cos_2sigma_m = cos_sigma - 2.0 * sinU1 * sinU2 / cos_sq_alpha
        else:
            cos_2sigma_m = 0.0
        C = (WGS84_F / 16.0) * cos_sq_alpha * (
            4.0 + WGS84_F * (4.0 - 3.0 * cos_sq_alpha)
        )
        lam_prev = lam
        lam = L + (1.0 - C) * WGS84_F * sin_alpha * (
            sigma
            + C
            * sin_sigma
            * (cos_2sigma_m + C * cos_sigma * (-1.0 + 2.0 * cos_2sigma_m * cos_2sigma_m))
        )
        if abs(lam - lam_prev) < 1e-12:
            converged = True
            break

    if not converged:
        # Fallback Haversine dengan jari-jari rata-rata WGS84 bila kasus antipodal gagal konvergen
        r_earth_km = 6371.0088
        dphi = phi2 - phi1
        dlam = L
        a_hav = (
            math.sin(dphi / 2.0) ** 2
            + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2.0) ** 2
        )
        dist_km = 2.0 * r_earth_km * math.asin(min(1.0, math.sqrt(a_hav)))
        y_b = math.sin(dlam) * math.cos(phi2)
        x_b = math.cos(phi1) * math.sin(phi2) - math.sin(phi1) * math.cos(phi2) * math.cos(dlam)
        bearing = math.degrees(math.atan2(y_b, x_b)) % 360.0
        return dist_km, bearing

    u_sq = cos_sq_alpha * (WGS84_A * WGS84_A - WGS84_B * WGS84_B) / (WGS84_B * WGS84_B)
    A = 1.0 + (u_sq / 16384.0) * (
        4096.0 + u_sq * (-768.0 + u_sq * (320.0 - 175.0 * u_sq))
    )
    B = (u_sq / 1024.0) * (256.0 + u_sq * (-128.0 + u_sq * (74.0 - 47.0 * u_sq)))
    delta_sigma = (
        B
        * sin_sigma
        * (
            cos_2sigma_m
            + (B / 4.0)
            * (
                cos_sigma * (-1.0 + 2.0 * cos_2sigma_m * cos_2sigma_m)
                - (B / 6.0)
                * cos_2sigma_m
                * (-3.0 + 4.0 * sin_sigma * sin_sigma)
                * (-3.0 + 4.0 * cos_2sigma_m * cos_2sigma_m)
            )
        )
    )
    s_meters = WGS84_B * A * (sigma - delta_sigma)

    alpha1 = math.atan2(
        cosU2 * math.sin(lam),
        cosU1 * sinU2 - sinU1 * cosU2 * math.cos(lam),
    )
    bearing_deg = math.degrees(alpha1) % 360.0
    return float(s_meters / 1000.0), float(bearing_deg)


def _koordinat_piksel_ke_latlon(
    row: float, col: float, pgw: Sequence[float]
) -> Tuple[float, float]:
    px_x, rot_y, rot_x, px_y, lon0, lat0 = [float(v) for v in pgw]
    lon = lon0 + col * px_x + row * rot_x
    lat = lat0 + col * rot_y + row * px_y
    return lat, lon


def ekstrak_titik_asap_dari_topeng(
    mask_biner: np.ndarray,
    pgw: Sequence[float] = DEFAULT_PGW_KALTENG,
) -> Tuple[Optional[Tuple[float, float]], List[Tuple[float, float]]]:
    """
    Mengekstrak sentroid area asap `(lat, lon)` dan daftar koordinat piksel tepi
    dari topeng biner grid reguler menggunakan transformasi afine world file (`pgw`).
    Mengembalikan `(None, [])` bila area asap kosong.
    """
    mask = np.asarray(mask_biner) > 0
    if mask.ndim != 2 or not np.any(mask):
        return None, []

    rows, cols = np.nonzero(mask)
    px_x, rot_y, rot_x, px_y, lon0, lat0 = [float(v) for v in pgw]
    all_lons = lon0 + cols.astype(np.float64) * px_x + rows.astype(np.float64) * rot_x
    all_lats = lat0 + cols.astype(np.float64) * rot_y + rows.astype(np.float64) * px_y
    sentroid = (float(np.mean(all_lats)), float(np.mean(all_lons)))

    # Piksel tepi (4-tetangga): piksel asap yang bertetangga dengan bukan-asap atau tepi kisi
    pad = np.pad(mask, pad_width=1, mode="constant", constant_values=False)
    is_interior = (
        pad[:-2, 1:-1] & pad[2:, 1:-1] & pad[1:-1, :-2] & pad[1:-1, 2:]
    )
    edge_mask = mask & (~is_interior)
    erows, ecols = np.nonzero(edge_mask)
    elons = lon0 + ecols.astype(np.float64) * px_x + erows.astype(np.float64) * rot_x
    elats = lat0 + ecols.astype(np.float64) * rot_y + erows.astype(np.float64) * px_y
    titik_tepi = [(float(la), float(lo)) for la, lo in zip(elats, elons)]
    return sentroid, titik_tepi


def _area_centroid_cincin(ring: Sequence[Sequence[float]]) -> Optional[Tuple[float, float]]:
    if len(ring) < 3:
        return None
    pts = [(float(p[0]), float(p[1])) for p in ring]
    if pts[0] != pts[-1]:
        pts.append(pts[0])
    area2 = 0.0
    cx = 0.0
    cy = 0.0
    for (x0, y0), (x1, y1) in zip(pts[:-1], pts[1:]):
        cross = x0 * y1 - x1 * y0
        area2 += cross
        cx += (x0 + x1) * cross
        cy += (y0 + y1) * cross
    if abs(area2) < 1e-15:
        xs = [p[0] for p in pts[:-1]]
        ys = [p[1] for p in pts[:-1]]
        return float(sum(ys) / len(ys)), float(sum(xs) / len(xs))
    return float(cy / (3.0 * area2)), float(cx / (3.0 * area2))


def ekstrak_titik_asap_dari_geojson(
    geojson_obj: Mapping[str, Any],
    abaikan_ragu: bool = True,
) -> Tuple[Optional[Tuple[float, float]], List[Tuple[float, float]]]:
    """
    Mengekstrak sentroid `(lat, lon)` dan verteks batas poligon dari objek GeoJSON
    (FeatureCollection, Feature, atau Geometry Polygon/MultiPolygon).
    """
    geoms: List[Mapping[str, Any]] = []
    gtype = geojson_obj.get("type")
    if gtype == "FeatureCollection":
        for feat in geojson_obj.get("features") or []:
            if not isinstance(feat, Mapping):
                continue
            props = feat.get("properties") or {}
            if abaikan_ragu and props.get("ragu") == 1:
                continue
            geom = feat.get("geometry")
            if isinstance(geom, Mapping):
                geoms.append(geom)
    elif gtype == "Feature":
        geom = geojson_obj.get("geometry")
        if isinstance(geom, Mapping):
            geoms.append(geom)
    elif gtype in ("Polygon", "MultiPolygon"):
        geoms.append(geojson_obj)

    titik_tepi: List[Tuple[float, float]] = []
    sentroid_list: List[Tuple[float, float]] = []
    for geom in geoms:
        gt = geom.get("type")
        coords = geom.get("coordinates") or []
        rings = []
        if gt == "Polygon" and coords:
            rings.append(coords[0])
        elif gt == "MultiPolygon":
            for poly in coords:
                if poly:
                    rings.append(poly[0])
        for ring in rings:
            c = _area_centroid_cincin(ring)
            if c is not None:
                sentroid_list.append(c)
            for pt in ring:
                if len(pt) >= 2:
                    titik_tepi.append((float(pt[1]), float(pt[0])))

    if not titik_tepi:
        return None, []
    if sentroid_list:
        s_lat = sum(c[0] for c in sentroid_list) / len(sentroid_list)
        s_lon = sum(c[1] for c in sentroid_list) / len(sentroid_list)
        sentroid = (float(s_lat), float(s_lon))
    else:
        sentroid = (
            float(sum(p[0] for p in titik_tepi) / len(titik_tepi)),
            float(sum(p[1] for p in titik_tepi) / len(titik_tepi)),
        )
    return sentroid, titik_tepi


def cari_tepi_hulu(
    titik_tepi: Sequence[Tuple[float, float]],
    sentroid: Tuple[float, float],
    arah_asal_angin_deg: float,
) -> Tuple[float, float]:
    """
    Memilih titik tepi poligon asap yang paling hulu (proyeksi maksimum ke vektor
    arah ASAL angin dalam bidang lokal terkoreksi cos(lat)).
    """
    if not titik_tepi:
        return (float(sentroid[0]), float(sentroid[1]))
    rad = math.radians(float(arah_asal_angin_deg))
    ux = math.sin(rad)  # Komponen Timur untuk arah ASAL angin
    uy = math.cos(rad)  # Komponen Utara untuk arah ASAL angin
    lat_c, lon_c = float(sentroid[0]), float(sentroid[1])
    cos_lat = max(1e-6, math.cos(math.radians(lat_c)))

    best_pt = (float(titik_tepi[0][0]), float(titik_tepi[0][1]))
    best_proj = -float("inf")
    for lat, lon in titik_tepi:
        dx = (float(lon) - lon_c) * cos_lat
        dy = float(lat) - lat_c
        proj = dx * ux + dy * uy
        if proj > best_proj:
            best_proj = proj
            best_pt = (float(lat), float(lon))
    return best_pt


def parse_waktu_firms_utc(acq_date: str, acq_time: Any) -> datetime:
    """Mengurai `acq_date` (YYYY-MM-DD) dan `acq_time` (HHMM integer/string) menjadi datetime UTC."""
    t_str = str(acq_time).strip().zfill(4)
    if len(t_str) != 4 or not t_str.isdigit():
        raise ValueError(f"Format acq_time FIRMS tidak valid: {acq_time!r}")
    hh = int(t_str[:2])
    mm = int(t_str[2:])
    d = datetime.strptime(str(acq_date).strip(), "%Y-%m-%d")
    return datetime(d.year, d.month, d.day, hh, mm, tzinfo=timezone.utc)


def _parse_iso_utc(ts: Any) -> datetime:
    if isinstance(ts, datetime):
        return ts.astimezone(timezone.utc) if ts.tzinfo else ts.replace(tzinfo=timezone.utc)
    s = str(ts).strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    dt = datetime.fromisoformat(s)
    return dt.astimezone(timezone.utc) if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _confidence_numerik(conf: Any) -> float:
    if isinstance(conf, (int, float)):
        v = float(conf)
        return max(0.0, min(1.0, v / 100.0 if v > 1.0 else v))
    s = str(conf or "").strip().lower()
    mapping = {"l": 0.3, "low": 0.3, "n": 0.7, "nominal": 0.7, "h": 1.0, "high": 1.0}
    if s in mapping:
        return mapping[s]
    try:
        v = float(s)
        return max(0.0, min(1.0, v / 100.0 if v > 1.0 else v))
    except ValueError:
        return 0.5


def peringkat_hotspot_hulu(
    titik_tepi_asap: Sequence[Tuple[float, float]],
    sentroid_asap: Optional[Tuple[float, float]],
    waktu_citra_utc: Any,
    hotspots: Iterable[Mapping[str, Any]],
    wind_speed_kmh: float,
    wind_direction_from_deg: float,
    params: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Menghitung peringkat kandidat titik panas di sektor hulu area asap (murni, tanpa jaringan).

    Definisi celah desain yang dikunci dan bertanda [Asumsi]:
    - Titik acuan sudut dan jarak geodesik WGS84: `tepi_hulu` poligon asap.
    - Kandidat lolos bila:
      1) |t_hotspot - t_citra| <= jendela_waktu_jam (default +-12 jam UTC),
      2) selisih sudut antara bearing (tepi_hulu -> hotspot) dan arah ASAL angin <= delta_theta_deg (45 deg),
      3) jarak geodesik WGS84 <= d_maks_km = max(0, kecepatan_angin_kmh) * durasi_transport_jam (12 jam).
    - Skor = (frp / max_frp_kandidat) * cos(rad(selisih_sudut)) * exp(-jarak_km / skala_jarak_km).
    """
    cfg = dict(PARAMETER_HULU_DEFAULT)
    if params:
        cfg.update(params)

    delta_theta_maks = float(cfg["delta_theta_deg"])
    durasi_jam = float(cfg["durasi_transport_jam"])
    skala_jarak_km = float(cfg["skala_jarak_km"])
    jendela_jam = float(cfg["jendela_waktu_jam"])
    method_version = str(cfg["method_version"])

    t_citra = _parse_iso_utc(waktu_citra_utc)
    frame_ts_iso = t_citra.strftime("%Y-%m-%dT%H:%M:%SZ")
    gerak_asap_deg = arah_gerak_asap_deg(wind_direction_from_deg)
    d_maks_km = max(0.0, float(wind_speed_kmh)) * durasi_jam

    hp_list = list(hotspots)
    if sentroid_asap is None or not titik_tepi_asap:
        return {
            "ranked_sources": [],
            "semua_hotspot_dievaluasi": [],
            "metadata": {
                "waktu_citra_utc": frame_ts_iso,
                "status": "area_asap_kosong",
                "sentroid_asap": None,
                "tepi_hulu": None,
                "wind_speed_kmh": float(wind_speed_kmh),
                "wind_direction_from_deg": float(wind_direction_from_deg) % 360.0,
                "arah_gerak_asap_deg": gerak_asap_deg,
                "d_maks_km": d_maks_km,
                "total_hotspot_masukan": len(hp_list),
                "jumlah_lolos": 0,
                "parameter_terkunci": cfg,
                "label": "eksperimental",
            },
        }

    tepi_hulu = cari_tepi_hulu(titik_tepi_asap, sentroid_asap, wind_direction_from_deg)
    evaluasi: List[Dict[str, Any]] = []
    kandidat_mentah: List[Dict[str, Any]] = []

    for idx, hp in enumerate(hp_list):
        hp_id = str(hp.get("id") or f"hp_{idx:05d}")
        lat = float(hp["lat"] if "lat" in hp else hp["latitude"])
        lon = float(hp["lon"] if "lon" in hp else hp["longitude"])
        frp = max(0.0, float(hp.get("frp", 0.0)))
        conf_raw = hp.get("confidence", "n")
        sat = str(hp.get("satellite") or hp.get("source") or "VIIRS")

        if hp.get("time_utc"):
            t_hp = _parse_iso_utc(hp["time_utc"])
        else:
            t_hp = parse_waktu_firms_utc(str(hp["acq_date"]), hp["acq_time"])

        dt_jam = (t_hp - t_citra).total_seconds() / 3600.0
        jarak_km, bearing_deg = jarak_dan_bearing_wgs84(
            tepi_hulu[0], tepi_hulu[1], lat, lon
        )
        # Jika titik panas persis di tepi hulu (< 1 m), anggap selisih sudut 0 agar tidak bergantung azimuth semu
        selisih_sudut = (
            0.0
            if jarak_km < 1e-3
            else selisih_sudut_deg(bearing_deg, float(wind_direction_from_deg))
        )

        alasan_gagal: List[str] = []
        if abs(dt_jam) > jendela_jam:
            alasan_gagal.append(
                f"luar_jendela_waktu ({dt_jam:+.2f} jam; batas +-{jendela_jam:g} jam)"
            )
        if selisih_sudut > delta_theta_maks:
            alasan_gagal.append(
                f"luar_sektor_sudut (selisih {selisih_sudut:.1f} deg > {delta_theta_maks:g} deg)"
            )
        if d_maks_km <= 0.0:
            alasan_gagal.append("kecepatan_angin_nol_d_maks_0")
        elif jarak_km > d_maks_km:
            alasan_gagal.append(
                f"luar_jarak_maks ({jarak_km:.2f} km > d_maks {d_maks_km:.2f} km)"
            )

        lolos = len(alasan_gagal) == 0
        rec = {
            "hotspot_id": hp_id,
            "lat": lat,
            "lon": lon,
            "time_utc": t_hp.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "delta_waktu_jam": round(dt_jam, 4),
            "jarak_tepi_hulu_km": round(jarak_km, 4),
            "bearing_deg": round(bearing_deg, 2),
            "selisih_sudut_deg": round(selisih_sudut, 2),
            "frp": round(frp, 4),
            "confidence": conf_raw,
            "satellite": sat,
            "is_peat": bool(hp.get("is_peat", False)),
            "lolos": lolos,
            "alasan": "lolos_semua_filter" if lolos else "; ".join(alasan_gagal),
        }
        evaluasi.append(rec)
        if lolos:
            kandidat_mentah.append(rec)

    max_frp = max((c["frp"] for c in kandidat_mentah), default=0.0)
    ranked_raw: List[Tuple[float, Dict[str, Any]]] = []
    for c in kandidat_mentah:
        frp_norm = (c["frp"] / max_frp) if max_frp > 0.0 else 0.0
        bobot_sudut = max(0.0, math.cos(math.radians(c["selisih_sudut_deg"])))
        bobot_jarak = math.exp(-c["jarak_tepi_hulu_km"] / max(1e-9, skala_jarak_km))
        skor = frp_norm * bobot_sudut * bobot_jarak
        c_full = dict(c)
        c_full["frp_norm"] = round(frp_norm, 6)
        c_full["bobot_sudut"] = round(bobot_sudut, 6)
        c_full["bobot_jarak"] = round(bobot_jarak, 6)
        c_full["score"] = round(skor, 6)
        ranked_raw.append((skor, c_full))

    ranked_raw.sort(
        key=lambda item: (
            -item[0],
            -item[1]["frp"],
            item[1]["jarak_tepi_hulu_km"],
            item[1]["hotspot_id"],
        )
    )

    ranked_sources: List[Dict[str, Any]] = []
    for rank_idx, (_, c) in enumerate(ranked_raw, start=1):
        penjelasan = (
            f"Kandidat eksperimental pada {c['jarak_tepi_hulu_km']:.1f} km di hulu "
            f"(bearing {c['bearing_deg']:.0f} deg, deviasi {c['selisih_sudut_deg']:.1f} deg "
            f"terhadap angin dari {float(wind_direction_from_deg) % 360.0:.0f} deg), "
            f"FRP {c['frp']:.1f} MW ({c['satellite']}, selisih waktu {c['delta_waktu_jam']:+.1f} jam UTC)."
        )
        ranked_sources.append(
            {
                "frame_timestamp_utc": frame_ts_iso,
                "hotspot_id": c["hotspot_id"],
                "rank": rank_idx,
                "score": c["score"],
                "factors": {
                    "distance_to_upwind_edge_km": round(c["jarak_tepi_hulu_km"], 2),
                    "angle_difference_deg": round(c["selisih_sudut_deg"], 1),
                    "bearing_deg": round(c["bearing_deg"], 1),
                    "frp": c["frp"],
                    "frp_norm": c["frp_norm"],
                    "bobot_sudut": c["bobot_sudut"],
                    "bobot_jarak": c["bobot_jarak"],
                    "hotspot_confidence": _confidence_numerik(c["confidence"]),
                    "peat_factor": 1.2 if c["is_peat"] else 1.0,
                    "satellite": c["satellite"],
                    "delta_waktu_jam": c["delta_waktu_jam"],
                },
                "explanation": penjelasan,
                "method_version": method_version,
                "is_mock": False,
            }
        )

    return {
        "ranked_sources": ranked_sources,
        "semua_hotspot_dievaluasi": evaluasi,
        "metadata": {
            "waktu_citra_utc": frame_ts_iso,
            "status": "ok" if ranked_sources else "tidak_ada_kandidat_lolos",
            "sentroid_asap": {"lat": round(sentroid_asap[0], 5), "lon": round(sentroid_asap[1], 5)},
            "tepi_hulu": {"lat": round(tepi_hulu[0], 5), "lon": round(tepi_hulu[1], 5)},
            "wind_speed_kmh": float(wind_speed_kmh),
            "wind_direction_from_deg": float(wind_direction_from_deg) % 360.0,
            "arah_gerak_asap_deg": gerak_asap_deg,
            "d_maks_km": round(d_maks_km, 3),
            "total_hotspot_masukan": len(hp_list),
            "jumlah_lolos": len(ranked_sources),
            "parameter_terkunci": cfg,
            "label": "eksperimental",
        },
    }


def bangun_json_dasbor_hulu(
    daftar_adegan_hasil: Sequence[Mapping[str, Any]],
    metadata_global: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Merakit berkas JSON ringkas untuk dasbor web `?mode=hulu` sesuai tipe
    `RankedSource`, `Hotspot`, dan `WindSample` pada `web/src/types.ts`.
    """
    return {
        "label": "EKSPERIMENTAL, bukan operasional, bukan atribusi kausal",
        "is_mock": False,
        "metadata_global": dict(metadata_global or {}),
        "scenes": list(daftar_adegan_hasil),
    }
