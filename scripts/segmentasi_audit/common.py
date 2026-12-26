# -*- coding: utf-8 -*-
"""Shared utilities for Himawari smoke segmentation audit (S0).

Pure read-only analysis helpers: mosaic loading, coastline land/sea mask,
solar/viewing/sun-glint geometry, physical feature extraction from actually
available local bands (B01-B04, B07, B13), exact Mann-Whitney ROC-AUC, and
lightweight L2 logistic regression + depth-2 gradient boosted trees (no sklearn).
"""
from __future__ import annotations

import json
import math
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage, optimize, stats

import sys

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
from pipeline.config import get_data_dir

DATA_ROOT = get_data_dir()
OUT_DIR = DATA_ROOT / "laporan_lokal" / "segmentasi"
COAST_PATH = REPO_ROOT / "data" / "coast_ne10m.geojson"

KALTENG_BBOX = (-0.2, -4.8, 109.8, 116.2)  # (latN, latS, lonW, lonE)
KALTENG_SHAPE = (460, 640)
SLICES_KALTENG = [
    (0, 256, 0, 256),
    (0, 256, 192, 448),
    (0, 256, 384, 640),
    (204, 460, 0, 256),
    (204, 460, 192, 448),
    (204, 460, 384, 640),
]

KANAL_DESKRIPSI = [
    "t0_B01_albedo",
    "t0_B02_albedo",
    "t0_B03_albedo",
    "t0_B04_albedo",
    "t0_B07_TB_kelvin",
    "t0_B13_TB_kelvin",
    "tm10_B03_albedo",
    "tm10_B04_albedo",
    "tm10_B13_TB_kelvin",
    "tm30_B03_albedo",
    "tm30_B04_albedo",
    "tm30_B13_TB_kelvin",
    "tm40_B03_albedo",
    "tm40_B04_albedo",
    "tm40_B13_TB_kelvin",
]

# Reference SSP for Himawari-8/9 (confirmed from local HSD headers)
HIMAWARI_SSP_LON = 140.7
HIMAWARI_DIST_KM = 42164.17
EARTH_RADIUS_KM = 6378.137

G1_POS_SCENES = ["asap_2019-09-05", "asap_2019-09-14", "terkini_2026-10-23"]
G1_CTRL_SCENES = ["awan_2019-01-15", "bersih_2019-10-15"]
G2_ACTIVE_SCENES = ["kalteng_2019-09-24", "kalteng_2019-10-18", "kalteng_2023-10-02"]
G2_POS_SCENES = ["kalteng_2019-09-24", "kalteng_2023-10-02"]
G2_NEG_SCENES = ["kalteng_2019-10-18"]

SCENE_TIME_UTC = {
    "asap_2019-09-05": datetime(2019, 9, 5, 3, 0, tzinfo=timezone.utc),
    "asap_2019-09-12": datetime(2019, 9, 12, 3, 0, tzinfo=timezone.utc),
    "asap_2019-09-14": datetime(2019, 9, 14, 3, 0, tzinfo=timezone.utc),
    "asap_2019-09-14_0400": datetime(2019, 9, 14, 4, 0, tzinfo=timezone.utc),
    "asap_2019-09-14_0600": datetime(2019, 9, 14, 6, 0, tzinfo=timezone.utc),
    "awan_2019-01-15": datetime(2019, 1, 15, 3, 0, tzinfo=timezone.utc),
    "bersih_2019-10-15": datetime(2019, 10, 15, 3, 0, tzinfo=timezone.utc),
    "terkini_2026-10-23": datetime(2026, 10, 23, 3, 0, tzinfo=timezone.utc),
    "kalteng_2019-09-24": datetime(2019, 9, 24, 3, 0, tzinfo=timezone.utc),
    "kalteng_2019-10-18": datetime(2019, 10, 18, 3, 0, tzinfo=timezone.utc),
    "kalteng_2023-10-02": datetime(2023, 10, 2, 3, 0, tzinfo=timezone.utc),
    "riau_2019-08-12": datetime(2019, 8, 12, 4, 0, tzinfo=timezone.utc),
}


def load_kalteng_mosaic(
    fisik_dir: Path,
    scene_id: str,
    label_dir: Optional[Path] = None,
) -> Dict[str, np.ndarray]:
    """Assemble 460x640 Kalteng mosaic from 6 overlapping 256x256 patches."""
    h, w = KALTENG_SHAPE
    feat_sum = np.zeros((15, h, w), dtype=np.float64)
    count = np.zeros((h, w), dtype=np.int32)
    max_ov_diff = 0.0

    lbl_arr = np.zeros((h, w), dtype=np.uint8) if label_dir is not None else None
    lb_arr = np.zeros((h, w), dtype=np.uint8) if label_dir is not None else None
    ma_arr = np.zeros((h, w), dtype=np.uint8) if label_dir is not None else None
    mb_arr = np.zeros((h, w), dtype=np.uint8) if label_dir is not None else None
    has_ab = False

    for p_idx, (r0, r1, c0, c1) in enumerate(SLICES_KALTENG):
        pid = f"patch_{scene_id}_kalteng_p{p_idx:02d}.npz"
        f_npz = np.load(fisik_dir / pid, allow_pickle=False)
        f = f_npz["features"].astype(np.float64)
        if f.shape != (15, 256, 256):
            raise ValueError(f"Unexpected features shape {f.shape} in {pid}")

        ov = count[r0:r1, c0:c1] > 0
        if np.any(ov):
            prev = feat_sum[:, r0:r1, c0:c1][:, ov] / count[r0:r1, c0:c1][ov]
            diff = np.nanmax(np.abs(prev - f[:, ov]))
            if np.isfinite(diff):
                max_ov_diff = max(max_ov_diff, float(diff))

        feat_sum[:, r0:r1, c0:c1] += np.nan_to_num(f, nan=0.0)
        count[r0:r1, c0:c1] += 1

        if label_dir is not None:
            l_npz = np.load(label_dir / pid, allow_pickle=False)
            # Match pilot/metrik.py consensus mosaic semantics (last-write on overlap checked separately)
            lbl_arr[r0:r1, c0:c1] = l_npz["label"].astype(np.uint8)
            lb_arr[r0:r1, c0:c1] = l_npz["luar_bingkai"].astype(np.uint8)
            if "mask_a" in l_npz and "mask_b" in l_npz:
                has_ab = True
                ma_arr[r0:r1, c0:c1] = l_npz["mask_a"].astype(np.uint8)
                mb_arr[r0:r1, c0:c1] = l_npz["mask_b"].astype(np.uint8)

    feat = (feat_sum / np.maximum(count, 1)[None, :, :]).astype(np.float32)
    out = {
        "features": feat,
        "count": count,
        "max_overlap_diff": max_ov_diff,
    }
    if label_dir is not None:
        out["label"] = lbl_arr
        out["luar_bingkai"] = lb_arr
        out["mask_a"] = ma_arr if has_ab else None
        out["mask_b"] = mb_arr if has_ab else None
    return out


def build_land_sea_mask_kalteng(
    coast_path: Path = COAST_PATH,
    bbox: Tuple[float, float, float, float] = KALTENG_BBOX,
    grid_shape: Tuple[int, int] = KALTENG_SHAPE,
) -> np.ndarray:
    """Build boolean land mask (True=land, False=sea) for Kalteng 460x640 grid.

    Uses Natural Earth 1:10m coastline LineStrings (Public Domain) rasterized as
    barriers, then flood-fills Java Sea / Karimata Strait from known open-water
    edges along the southern boundary and far southwest corner.
    """
    lat_n, lat_s, lon_w, lon_e = bbox
    h, w = grid_shape
    dlat = (lat_n - lat_s) / h
    dlon = (lon_e - lon_w) / w

    data = json.loads(coast_path.read_text(encoding="utf-8"))
    img = Image.new("L", (w, h), 0)
    draw = ImageDraw.Draw(img)

    for ft in data["features"]:
        geom = ft.get("geometry", {})
        gt = geom.get("type")
        lines = [geom["coordinates"]] if gt == "LineString" else geom.get("coordinates", [])
        for coords in lines:
            if any(
                (lon_w - 1.0 <= lon <= lon_e + 1.0) and (lat_s - 1.0 <= lat <= lat_n + 1.0)
                for lon, lat in coords
            ):
                pts = [((lon - lon_w) / dlon - 0.5, (lat_n - lat) / dlat - 0.5) for lon, lat in coords]
                if len(pts) > 1:
                    draw.line(pts, fill=255, width=3)

    barrier = np.asarray(img) > 0
    # Flood-fill open water (non-barrier pixels connected to known sea seeds)
    # Seeds: bottom row (Java Sea, lat=-4.8), SW corner, and SE corner
    seeds = np.zeros((h, w), dtype=bool)
    seeds[h - 1, :] = ~barrier[h - 1, :]
    seeds[h - 10:, :10] = ~barrier[h - 10:, :10]
    seeds[h - 10:, w - 10:] = ~barrier[h - 10:, w - 10:]

    # Connected components of non-barrier pixels (4-connectivity prevents leaking across width=3 coastline)
    struct = np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]], dtype=bool)
    labeled, _ = ndimage.label(~barrier, structure=struct)
    sea_labels = set(np.unique(labeled[seeds])) - {0}
    sea = np.isin(labeled, list(sea_labels))
    # Coastline barrier pixels + Borneo interior + inland pockets -> land
    land = ~sea
    # Sanity check: Kalteng bbox must be roughly 55-85% land
    frac_land = float(land.mean())
    if not (0.50 <= frac_land <= 0.90):
        raise RuntimeError(f"Land mask sanity check failed: frac_land={frac_land:.3f}")
    return land


def compute_sun_view_angles(
    dt_utc: datetime,
    bbox: Tuple[float, float, float, float] = KALTENG_BBOX,
    grid_shape: Tuple[int, int] = KALTENG_SHAPE,
    ssp_lon: float = HIMAWARI_SSP_LON,
) -> Dict[str, np.ndarray]:
    """Compute per-pixel SZA, solar azimuth, VZA, view azimuth, and sun-glint angle (deg)."""
    lat_n, lat_s, lon_w, lon_e = bbox
    h, w = grid_shape
    dlat = (lat_n - lat_s) / h
    dlon = (lon_e - lon_w) / w

    lats = lat_n - (np.arange(h, dtype=np.float64) + 0.5) * dlat
    lons = lon_w + (np.arange(w, dtype=np.float64) + 0.5) * dlon
    lon_g, lat_g = np.meshgrid(lons, lats)

    # Solar geometry (NOAA / Spencer 1971, matching pipeline/pembuat_dataset.py)
    doy = dt_utc.timetuple().tm_yday
    jam = dt_utc.hour + dt_utc.minute / 60.0 + dt_utc.second / 3600.0
    gamma = 2.0 * math.pi / 365.0 * (doy - 1 + (jam - 12.0) / 24.0)
    eqtime = 229.18 * (
        0.000075
        + 0.001868 * math.cos(gamma)
        - 0.032077 * math.sin(gamma)
        - 0.014615 * math.cos(2 * gamma)
        - 0.040849 * math.sin(2 * gamma)
    )
    decl = (
        0.006918
        - 0.399912 * math.cos(gamma)
        + 0.070257 * math.sin(gamma)
        - 0.006758 * math.cos(2 * gamma)
        + 0.000907 * math.sin(2 * gamma)
        - 0.002697 * math.cos(3 * gamma)
        + 0.00148 * math.sin(3 * gamma)
    )
    tst = jam * 60.0 + eqtime + 4.0 * lon_g
    ha = np.radians(tst / 4.0 - 180.0)
    lat_r = np.radians(lat_g)

    cos_sza = np.clip(
        np.sin(lat_r) * math.sin(decl) + np.cos(lat_r) * math.cos(decl) * np.cos(ha),
        -1.0,
        1.0,
    )
    sza = np.degrees(np.arccos(cos_sza))
    # Solar azimuth (from North, clockwise, toward Sun)
    sun_e = -np.cos(decl) * np.sin(ha)
    sun_n = math.sin(decl) * np.cos(lat_r) - math.cos(decl) * np.sin(lat_r) * np.cos(ha)
    saz = np.degrees(np.arctan2(sun_e, sun_n)) % 360.0

    # Geostationary viewing geometry from (lat, lon) to satellite at (0, ssp_lon, H)
    dlon_sat = np.radians(lon_g - ssp_lon)
    # Spherical ECEF vectors (Earth center origin)
    px = EARTH_RADIUS_KM * np.cos(lat_r) * np.cos(dlon_sat)
    py = EARTH_RADIUS_KM * np.cos(lat_r) * np.sin(dlon_sat)
    pz = EARTH_RADIUS_KM * np.sin(lat_r)
    vx = HIMAWARI_DIST_KM - px
    vy = -py
    vz = -pz
    vnorm = np.sqrt(vx * vx + vy * vy + vz * vz)
    ux, uy, uz = vx / vnorm, vy / vnorm, vz / vnorm

    # Local ENU basis at (lat, lon)
    cos_lat, sin_lat = np.cos(lat_r), np.sin(lat_r)
    cos_dl, sin_dl = np.cos(dlon_sat), np.sin(dlon_sat)
    up_dot = ux * (cos_lat * cos_dl) + uy * (cos_lat * sin_dl) + uz * sin_lat
    cos_vza = np.clip(up_dot, -1.0, 1.0)
    vza = np.degrees(np.arccos(cos_vza))
    sat_e = ux * (-sin_dl) + uy * cos_dl
    sat_n = ux * (-sin_lat * cos_dl) + uy * (-sin_lat * sin_dl) + uz * cos_lat
    vaz = np.degrees(np.arctan2(sat_e, sat_n)) % 360.0

    # Specular sun-glint angle: 0 deg = direct reflection into sensor
    dphi = np.radians(saz - vaz)
    sin_sza = np.sin(np.radians(sza))
    sin_vza = np.sin(np.radians(vza))
    cos_glint = np.clip(cos_sza * cos_vza - sin_sza * sin_vza * np.cos(dphi), -1.0, 1.0)
    glint = np.degrees(np.arccos(cos_glint))

    return {
        "sza_deg": sza.astype(np.float32),
        "saz_deg": saz.astype(np.float32),
        "vza_deg": vza.astype(np.float32),
        "vaz_deg": vaz.astype(np.float32),
        "glint_deg": glint.astype(np.float32),
        "lat": lat_g.astype(np.float32),
        "lon": lon_g.astype(np.float32),
    }


def _local_std(arr: np.ndarray, size: int) -> np.ndarray:
    a = arr.astype(np.float64)
    mean = ndimage.uniform_filter(a, size=size, mode="nearest")
    sq_mean = ndimage.uniform_filter(a * a, size=size, mode="nearest")
    var = np.maximum(0.0, sq_mean - mean * mean)
    return np.sqrt(var).astype(np.float32)


def _grad_mag(arr: np.ndarray) -> np.ndarray:
    gx = ndimage.sobel(arr.astype(np.float64), axis=1, mode="nearest")
    gy = ndimage.sobel(arr.astype(np.float64), axis=0, mode="nearest")
    return np.hypot(gx, gy).astype(np.float32)


def extract_features(
    feat_mosaic: np.ndarray,
    dt_utc: datetime,
    land_mask: np.ndarray,
) -> Dict[str, np.ndarray]:
    """Compute physical pixel features strictly from locally available bands.

    Locally available bands:
      t0: B01, B02, B03, B04, B07, B13
      t-10, t-30, t-40: B03, B04, B13
    NOT available locally: B05, B06, B08-B12, B14, B15, B16 (no B13-B15 split-window).
    """
    b01 = feat_mosaic[0]
    b02 = feat_mosaic[1]
    b03 = feat_mosaic[2]
    b04 = feat_mosaic[3]
    b07 = feat_mosaic[4]
    b13 = feat_mosaic[5]

    m10_b03, m10_b04, m10_b13 = feat_mosaic[6], feat_mosaic[7], feat_mosaic[8]
    m30_b03, m30_b04, m30_b13 = feat_mosaic[9], feat_mosaic[10], feat_mosaic[11]
    m40_b03, m40_b04, m40_b13 = feat_mosaic[12], feat_mosaic[13], feat_mosaic[14]

    eps = 1e-4
    ang = compute_sun_view_angles(dt_utc)

    b03_stack = np.stack([b03, m10_b03, m30_b03, m40_b03], axis=0)
    b13_stack = np.stack([b13, m10_b13, m30_b13, m40_b13], axis=0)

    feats = {
        "B01": b01,
        "B02": b02,
        "B03": b03,
        "B04": b04,
        "B07_TB": b07,
        "B13_TB": b13,
        "B07_minus_B13": b07 - b13,
        "ratio_B01_B03": b01 / np.maximum(b03, eps),
        "ratio_B02_B03": b02 / np.maximum(b03, eps),
        "ratio_B04_B03": b04 / np.maximum(b03, eps),
        "NDI_B03_B01": (b03 - b01) / (b03 + b01 + eps),
        "NDI_B01_B04": (b01 - b04) / (b01 + b04 + eps),
        "NDVI_B04_B03": (b04 - b03) / (b04 + b03 + eps),
        "B01_std3": _local_std(b01, 3),
        "B01_std5": _local_std(b01, 5),
        "B03_std3": _local_std(b03, 3),
        "B13_std3": _local_std(b13, 3),
        "B01_grad": _grad_mag(b01),
        "B13_grad": _grad_mag(b13),
        "SZA_deg": ang["sza_deg"],
        "glint_deg": ang["glint_deg"],
        "is_land": land_mask.astype(np.float32),
        "dB03_t0_tm10": b03 - m10_b03,
        "dB03_t0_tm30": b03 - m30_b03,
        "dB03_t0_tm40": b03 - m40_b03,
        "dB04_t0_tm40": b04 - m40_b04,
        "dB13_t0_tm10": b13 - m10_b13,
        "dB13_t0_tm30": b13 - m30_b13,
        "dB13_t0_tm40": b13 - m40_b13,
        "B03_temporal_std": np.std(b03_stack, axis=0).astype(np.float32),
        "B13_temporal_std": np.std(b13_stack, axis=0).astype(np.float32),
        "abs_dB03_40": np.abs(b03 - m40_b03).astype(np.float32),
        "abs_dB13_40": np.abs(b13 - m40_b13).astype(np.float32),
    }
    return feats


def roc_auc_score_np(y_true: np.ndarray, y_score: np.ndarray) -> Optional[float]:
    """Exact ROC-AUC via Mann-Whitney U statistic with average tie ranks."""
    y = np.asarray(y_true, dtype=bool)
    s = np.asarray(y_score, dtype=np.float64)
    ok = np.isfinite(s)
    y = y[ok]
    s = s[ok]
    n_pos = int(np.sum(y))
    n_neg = int(y.size - n_pos)
    if n_pos == 0 or n_neg == 0:
        return None
    ranks = stats.rankdata(s, method="average")
    r_pos = float(np.sum(ranks[y]))
    u = r_pos - n_pos * (n_pos + 1) / 2.0
    return float(u / (n_pos * n_neg))


def cohen_d_np(x_pos: np.ndarray, x_neg: np.ndarray) -> Optional[float]:
    xp = x_pos[np.isfinite(x_pos)]
    xn = x_neg[np.isfinite(x_neg)]
    if xp.size < 2 or xn.size < 2:
        return None
    vp = float(np.var(xp, ddof=1))
    vn = float(np.var(xn, ddof=1))
    sp = math.sqrt(((xp.size - 1) * vp + (xn.size - 1) * vn) / (xp.size + xn.size - 2))
    if sp == 0.0:
        return 0.0
    return float((np.mean(xp) - np.mean(xn)) / sp)


def _sample_weights(y: np.ndarray, balanced: bool) -> np.ndarray:
    n = y.size
    if not balanced:
        return np.ones(n, dtype=np.float64)
    n_pos = float(np.sum(y == 1))
    n_neg = float(np.sum(y == 0))
    if n_pos == 0 or n_neg == 0:
        return np.ones(n, dtype=np.float64)
    w = np.where(y == 1, n / (2.0 * n_pos), n / (2.0 * n_neg))
    return w


class SimpleLogReg:
    """Standardized L2-regularized logistic regression via SciPy L-BFGS-B."""

    def __init__(self, l2: float = 1.0, balanced: bool = True):
        self.l2 = float(l2)
        self.balanced = bool(balanced)
        self.mean_: Optional[np.ndarray] = None
        self.std_: Optional[np.ndarray] = None
        self.w_: Optional[np.ndarray] = None
        self.b_: float = 0.0

    def fit(self, X: np.ndarray, y: np.ndarray) -> "SimpleLogReg":
        X = np.asarray(X, dtype=np.float64)
        y = np.asarray(y, dtype=np.float64)
        self.mean_ = np.mean(X, axis=0)
        self.std_ = np.std(X, axis=0)
        self.std_[self.std_ < 1e-8] = 1.0
        Xs = (X - self.mean_) / self.std_
        sw = _sample_weights(y, self.balanced)
        sw = sw / np.sum(sw)
        n, d = Xs.shape

        def loss_grad(params):
            w = params[:d]
            b = params[d]
            z = np.clip(Xs @ w + b, -30.0, 30.0)
            p = 1.0 / (1.0 + np.exp(-z))
            loss = -np.sum(sw * (y * np.log(p + 1e-12) + (1.0 - y) * np.log(1.0 - p + 1e-12)))
            loss += 0.5 * self.l2 * np.sum(w * w) / max(n, 1)
            diff = sw * (p - y)
            gw = Xs.T @ diff + (self.l2 / max(n, 1)) * w
            gb = float(np.sum(diff))
            return float(loss), np.append(gw, gb)

        x0 = np.zeros(d + 1, dtype=np.float64)
        res = optimize.minimize(loss_grad, x0, jac=True, method="L-BFGS-B", options={"maxiter": 200})
        self.w_ = res.x[:d]
        self.b_ = float(res.x[d])
        return self

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        Xs = (np.asarray(X, dtype=np.float64) - self.mean_) / self.std_
        z = np.clip(Xs @ self.w_ + self.b_, -30.0, 30.0)
        return (1.0 / (1.0 + np.exp(-z))).astype(np.float32)


class _RegNode:
    __slots__ = ("feat", "thr", "left", "right", "value", "gain")

    def __init__(self, value: float = 0.0):
        self.feat: int = -1
        self.thr: float = 0.0
        self.left: Optional[_RegNode] = None
        self.right: Optional[_RegNode] = None
        self.value: float = value
        self.gain: float = 0.0


class SimpleGBM:
    """Small deterministic depth-2 logistic gradient boosted tree probe (pure NumPy)."""

    def __init__(
        self,
        n_estimators: int = 40,
        max_depth: int = 2,
        learning_rate: float = 0.1,
        min_leaf: int = 30,
        reg_lambda: float = 1.0,
        n_bins: int = 16,
        balanced: bool = True,
    ):
        self.n_estimators = int(n_estimators)
        self.max_depth = int(max_depth)
        self.lr = float(learning_rate)
        self.min_leaf = int(min_leaf)
        self.reg_lambda = float(reg_lambda)
        self.n_bins = int(n_bins)
        self.balanced = bool(balanced)
        self.base_score_: float = 0.0
        self.trees_: List[_RegNode] = []
        self.feature_gain_: Optional[np.ndarray] = None

    def _fit_node(self, X: np.ndarray, g: np.ndarray, h: np.ndarray, idx: np.ndarray, depth: int, thr_grid: List[np.ndarray]) -> _RegNode:
        G = float(np.sum(g[idx]))
        H = float(np.sum(h[idx]))
        leaf_val = -G / (H + self.reg_lambda)
        node = _RegNode(value=leaf_val)
        if depth >= self.max_depth or idx.size < 2 * self.min_leaf:
            return node

        base_obj = (G * G) / (H + self.reg_lambda)
        best_gain = 0.0
        best_f = -1
        best_t = 0.0
        best_left = None

        Xs = X[idx]
        gs = g[idx]
        hs = h[idx]
        for f in range(X.shape[1]):
            thrs = thr_grid[f]
            if thrs.size == 0:
                continue
            xf = Xs[:, f]
            for t in thrs:
                lm = xf <= t
                n_l = int(np.sum(lm))
                n_r = idx.size - n_l
                if n_l < self.min_leaf or n_r < self.min_leaf:
                    continue
                gl = float(np.sum(gs[lm]))
                hl = float(np.sum(hs[lm]))
                gr = G - gl
                hr = H - hl
                gain = (gl * gl) / (hl + self.reg_lambda) + (gr * gr) / (hr + self.reg_lambda) - base_obj
                if gain > best_gain:
                    best_gain = gain
                    best_f = f
                    best_t = float(t)
                    best_left = lm

        if best_f < 0 or best_left is None:
            return node

        node.feat = best_f
        node.thr = best_t
        node.gain = best_gain
        self.feature_gain_[best_f] += best_gain
        node.left = self._fit_node(X, g, h, idx[best_left], depth + 1, thr_grid)
        node.right = self._fit_node(X, g, h, idx[~best_left], depth + 1, thr_grid)
        return node

    @staticmethod
    def _predict_node(node: _RegNode, X: np.ndarray, out: np.ndarray, mask: Optional[np.ndarray] = None) -> None:
        if node.feat < 0:
            if mask is None:
                out[:] += node.value
            else:
                out[mask] += node.value
            return
        if mask is None:
            lm = X[:, node.feat] <= node.thr
            SimpleGBM._predict_node(node.left, X, out, lm)
            SimpleGBM._predict_node(node.right, X, out, ~lm)
        else:
            sub = X[mask, node.feat] <= node.thr
            lm = np.zeros_like(mask)
            rm = np.zeros_like(mask)
            lm[mask] = sub
            rm[mask] = ~sub
            SimpleGBM._predict_node(node.left, X, out, lm)
            SimpleGBM._predict_node(node.right, X, out, rm)

    def fit(self, X: np.ndarray, y: np.ndarray) -> "SimpleGBM":
        X = np.asarray(X, dtype=np.float32)
        y = np.asarray(y, dtype=np.float64)
        sw = _sample_weights(y, self.balanced)
        p0 = float(np.clip(np.sum(sw * y) / np.sum(sw), 1e-4, 1.0 - 1e-4))
        self.base_score_ = math.log(p0 / (1.0 - p0))
        raw = np.full(y.size, self.base_score_, dtype=np.float64)
        self.trees_ = []
        self.feature_gain_ = np.zeros(X.shape[1], dtype=np.float64)

        qs = np.linspace(0.05, 0.95, self.n_bins)
        thr_grid = [np.unique(np.quantile(X[:, f], qs)) for f in range(X.shape[1])]
        all_idx = np.arange(y.size)

        for _ in range(self.n_estimators):
            z = np.clip(raw, -30.0, 30.0)
            p = 1.0 / (1.0 + np.exp(-z))
            g = sw * (p - y)
            h = np.maximum(sw * p * (1.0 - p), 1e-6)
            tree = self._fit_node(X, g, h, all_idx, 0, thr_grid)
            upd = np.zeros(y.size, dtype=np.float64)
            self._predict_node(tree, X, upd)
            raw += self.lr * upd
            self.trees_.append(tree)
        return self

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        X = np.asarray(X, dtype=np.float32)
        raw = np.full(X.shape[0], self.base_score_, dtype=np.float64)
        for tree in self.trees_:
            upd = np.zeros(X.shape[0], dtype=np.float64)
            self._predict_node(tree, X, upd)
            raw += self.lr * upd
        z = np.clip(raw, -30.0, 30.0)
        return (1.0 / (1.0 + np.exp(-z))).astype(np.float32)
