# -*- coding: utf-8 -*-
"""Tes unit sintetis untuk scripts/segmentasi_s1/buat_quicklook_v2.py (tanpa jaringan)."""
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from scripts.segmentasi_s1.buat_quicklook_v2 import (
    PILOT_V2_SCENES,
    buat_animasi_rgb_gif,
    estimasi_biaya_latar,
    hitung_anomali_latar,
    hitung_masker_awan_gabungan,
    hitung_persentil_latar,
    hitung_split_window,
    muat_firms_jendela_lokal,
    periksa_ruang_disk_aman,
    simpan_quicklook_v2,
)


def test_persentil_latar_dan_anomali_geser():
    stack = np.full((5, 6, 6), 0.1, dtype=np.float32)
    stack[0] = 0.05
    stack[4] = 0.90  # outlier awan
    stack[1, 0, 0] = np.nan
    bg = hitung_persentil_latar(stack, persentil=20.0, min_valid=3)
    assert np.isfinite(bg).all()
    assert bg[3, 3] < 0.11  # p20 tahan outlier awan 0.90
    tgt = np.full((6, 6), 0.25, dtype=np.float32)
    anom = hitung_anomali_latar(tgt, bg, offset_geometri=(1, 0))
    assert np.isnan(anom[0, :]).all()
    assert np.allclose(anom[3, 3], 0.25 - bg[2, 3], atol=1e-5)


def test_split_window_fallback_b14():
    t13 = np.full((4, 4), 290.0, dtype=np.float32)
    t15 = np.full((4, 4), 287.0, dtype=np.float32)
    t14 = np.full((4, 4), 288.5, dtype=np.float32)
    arr1, lbl1 = hitung_split_window(t13, tb15=t15, tb14=t14)
    assert lbl1 == "B13 − B15"
    assert np.allclose(arr1, 3.0)
    arr2, lbl2 = hitung_split_window(t13, tb15=None, tb14=t14)
    assert lbl2 == "B13 − B14"
    assert np.allclose(arr2, 1.5)


def test_masker_awan_gabungan():
    t13 = np.array([[250.0, 290.0], [290.0, 255.0]], dtype=np.float32)
    t07 = np.array([[260.0, 315.0], [295.0, 285.0]], dtype=np.float32)
    res = hitung_masker_awan_gabungan(t13, t07, ambang_dingin_k=265.0, ambang_btd_k=20.0)
    assert res["dingin"].tolist() == [[True, False], [False, True]]
    assert res["btd_tinggi"].tolist() == [[False, True], [False, True]]
    assert res["gabungan"].tolist() == [[True, True], [False, True]]


def test_muat_firms_jendela_3jam(tmp_path):
    reg_dir = tmp_path / "VIIRS_NOAA20_SP" / "riau"
    reg_dir.mkdir(parents=True)
    csv_p = reg_dir / "firms_2025-08.csv"
    csv_p.write_text(
        "latitude,longitude,acq_date,acq_time\n"
        "0.5,101.5,2025-08-02,0600\n"  # dalam +-3 jam
        "0.6,101.6,2025-08-02,1100\n"  # di luar +-3 jam
        "-3.0,113.0,2025-08-02,0700\n", # di luar bbox riau
        encoding="utf-8",
    )
    dt = datetime(2025, 8, 2, 7, 0, tzinfo=timezone.utc)
    bbox = (2.5, -1.5, 99.5, 104.5)
    pts = muat_firms_jendela_lokal(tmp_path, "riau", dt, bbox, setengah_jam=3.0)
    assert len(pts) == 1
    assert pts[0]["lat"] == 0.5


def test_estimasi_biaya_dan_render_sintetis(tmp_path):
    scenes = [{"scene_id": "riau_2025-08-02_0700", "region": "riau", "date": "2025-08-02", "key_time_utc": "0700", "multi_seg": True}]
    est = estimasi_biaya_latar(scenes, half_window_days=14, stride=1, bg_bands=(1, 3), include_t0=False, throughput_mbs=0.65)
    assert est["bg_files"] == 112
    assert abs(est["bg_gb"] - 2.985) < 0.005

    h, w = 24, 32
    bands = {
        "B01": np.full((h, w), 0.12, dtype=np.float32),
        "B02": np.full((h, w), 0.14, dtype=np.float32),
        "B03": np.full((h, w), 0.16, dtype=np.float32),
        "B07": np.full((h, w), 305.0, dtype=np.float32),
        "B13": np.full((h, w), 290.0, dtype=np.float32),
        "B14": np.full((h, w), 288.0, dtype=np.float32),
    }
    bands["B13"][:4, :4] = 240.0
    anom = np.zeros((h, w), dtype=np.float32)
    out_png = tmp_path / "ql_v2.png"
    simpan_quicklook_v2(
        "sintetis_2025-08-02_0700", "riau",
        datetime(2025, 8, 2, 7, 0, tzinfo=timezone.utc),
        (2.5, -1.5, 99.5, 104.5), bands, anom, "B03", 14,
        [{"lat": 0.5, "lon": 101.5}], out_png,
    )
    assert out_png.is_file() and out_png.stat().st_size > 10000

    out_gif = tmp_path / "anim.gif"
    buat_animasi_rgb_gif([np.zeros((8, 8, 3)), np.ones((8, 8, 3))], out_gif, labels=["t0", "t1"])
    assert out_gif.is_file() and out_gif.stat().st_size > 100


def test_daftar_pilot_v2_dan_pengaman_disk(tmp_path):
    import pytest

    assert len(PILOT_V2_SCENES) == 11
    assert [s["scene_id"] for s in PILOT_V2_SCENES[:4]] == [
        "kalteng_2023-09-25_0700",
        "kalteng_2023-08-20_0600",
        "riau_2025-08-02_0700",
        "riau_2023-10-14_0100",
    ]
    ids = {s["scene_id"] for s in PILOT_V2_SCENES}
    assert "riau_2024-03-09_0200" in ids and "kalteng_2025-04-18_0400" in ids
    assert "riau_2023-01-24_0700" not in ids and "kalteng_2022-12-23_0200" not in ids
    gif_ids = sorted(s["scene_id"] for s in PILOT_V2_SCENES if s.get("buat_gif"))
    assert gif_ids == ["kalteng_2023-08-20_0600", "kalteng_2023-09-25_0700", "riau_2025-08-02_0700"]

    with pytest.raises(RuntimeError):
        periksa_ruang_disk_aman(tmp_path, min_free_gib=1e9)
