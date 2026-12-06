# -*- coding: utf-8 -*-
"""Uji offline (tanpa jaringan) untuk tools/uji_api/."""

import json
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

from tools.uji_api.pantau_api import pantau_berkala, tulis_baris_jsonl
from tools.uji_api.ringkas_pantau import format_laporan_markdown, hitung_ringkasan_api, muat_log_jsonl
from tools.uji_api.uji_api import (
    DEFAULT_CONFIG_PATH,
    muat_konfigurasi_api,
    periksa_satu_api,
    samarkan_kunci,
    validasi_dan_ekstrak_respons,
)


def _fake_resp(status_code: int, text: str):
    return SimpleNamespace(status_code=status_code, text=text, content=text.encode("utf-8"))


def test_validasi_skema_lulus_dan_gagal():
    apis = muat_konfigurasi_api(DEFAULT_CONFIG_PATH)

    # 1. FIRMS CSV valid & invalid
    csv_ok = (
        "latitude,longitude,bright_ti4,scan,track,acq_date,acq_time,frp\n"
        "-2.1,113.9,310.5,0.4,0.4,2026-12-06,0315,12.3\n"
        "-2.2,114.0,320.1,0.4,0.4,2026-12-06,0445,25.0\n"
    )
    ok, n, latest, _, err = validasi_dan_ekstrak_respons("firms_noaa20", apis["firms_noaa20"], csv_ok)
    assert ok and n == 2 and latest == "2026-12-06T04:45:00Z" and err is None

    csv_bad = "latitude,longitude\n-2.1,113.9\n"
    ok_b, _, _, _, err_b = validasi_dan_ekstrak_respons("firms_noaa20", apis["firms_noaa20"], csv_bad)
    assert not ok_b and "hilang" in err_b

    # 2. Open-Meteo JSON valid & invalid
    om_ok = json.dumps({
        "latitude": -2.21,
        "longitude": 113.92,
        "generationtime_ms": 0.4,
        "current": {"time": "2026-12-06T12:00", "wind_speed_10m": 2.5, "wind_direction_10m": 180},
    })
    ok, n, latest, meta, err = validasi_dan_ekstrak_respons("open_meteo", apis["open_meteo"], om_ok)
    assert ok and n == 1 and latest == "2026-12-06T12:00:00Z" and meta["generationtime_ms"] == 0.4 and err is None

    ok_b, _, _, _, err_b = validasi_dan_ekstrak_respons("open_meteo", apis["open_meteo"], '{"latitude": 0}')
    assert not ok_b and "current" in err_b

    # 3. Himawari S3 XML valid & invalid
    s3_ok = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<ListBucketResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/">'
        "<Name>noaa-himawari9</Name><KeyCount>2</KeyCount>"
        "<Contents><Key>AHI-L1b-FLDK/2026/12/06/0300/HS_H09_20261206_0300_B01_FLDK_R10_S0110.DAT.bz2</Key></Contents>"
        "<Contents><Key>AHI-L1b-FLDK/2026/12/06/0310/HS_H09_20261206_0310_B01_FLDK_R10_S0110.DAT.bz2</Key></Contents>"
        "</ListBucketResult>"
    )
    ok, n, latest, _, err = validasi_dan_ekstrak_respons("himawari_s3", apis["himawari_s3"], s3_ok)
    assert ok and n == 2 and latest == "2026-12-06T03:10:00Z" and err is None

    ok_b, _, _, _, _ = validasi_dan_ekstrak_respons("himawari_s3", apis["himawari_s3"], "<BadRoot/>")
    assert not ok_b


def test_penyamaran_kunci_di_log_dan_dilewati_tanpa_kunci(tmp_path, monkeypatch):
    apis = muat_konfigurasi_api(DEFAULT_CONFIG_PATH)

    # Tanpa kunci -> DILEWATI, ok=True
    monkeypatch.delenv("FIRMS_MAP_KEY", raising=False)
    res_skip = periksa_satu_api("firms_noaa20", apis["firms_noaa20"])
    assert res_skip["status"] == "DILEWATI" and res_skip["ok"] is True

    # Dengan kunci rahasia -> bila HTTP gagal/exception, kunci wajib disamarkan
    secret = "RAHASIA_KUNCI_1234567890ABCDEF"
    monkeypatch.setenv("FIRMS_MAP_KEY", secret)

    def _boom_get(url, **kwargs):
        raise RuntimeError(f"Gagal akses {url}")

    res_err = periksa_satu_api("firms_noaa20", apis["firms_noaa20"], http_get=_boom_get)
    assert res_err["status"] == "FAIL" and res_err["ok"] is False
    assert secret not in (res_err["error"] or "")
    assert "***" in (res_err["error"] or "")

    fp = tulis_baris_jsonl(tmp_path, res_err)
    isi_log = fp.read_text(encoding="utf-8")
    assert secret not in isi_log
    assert "RAHASIA" not in samarkan_kunci(f"https://firms.modaps.eosdis.nasa.gov/api/area/csv/{secret}/VIIRS", secret)


def test_penghitung_tempo_dan_kelambatan_sintetis(tmp_path):
    # Stempel data berubah pada 03:00 -> 03:10 (+10m) -> 03:10 (duplikat, diabaikan) -> 03:30 (+20m)
    # Tempo terukur harus [10.0, 20.0] -> min=10, median=15, max=20
    # Kelambatan: (03:02-03:00)=2, (03:12-03:10)=2, (03:17-03:10)=7, (03:32-03:30)=2
    baris = [
        {"called_at_utc": "2026-12-06T03:02:00Z", "api": "himawari_s3", "status": "PASS", "latency_ms": 100.0, "latest_data_utc": "2026-12-06T03:00:00Z"},
        {"called_at_utc": "2026-12-06T03:12:00Z", "api": "himawari_s3", "status": "PASS", "latency_ms": 120.0, "latest_data_utc": "2026-12-06T03:10:00Z"},
        {"called_at_utc": "2026-12-06T03:17:00Z", "api": "himawari_s3", "status": "PASS", "latency_ms": 200.0, "latest_data_utc": "2026-12-06T03:10:00Z"},
        {"called_at_utc": "2026-12-06T03:32:00Z", "api": "himawari_s3", "status": "PASS", "latency_ms": 140.0, "latest_data_utc": "2026-12-06T03:30:00Z"},
    ]
    fp = tmp_path / "himawari_s3_2026-12-06.jsonl"
    fp.write_text("\n".join(json.dumps(x) for x in baris) + "\n", encoding="utf-8")

    recs = muat_log_jsonl(tmp_path)
    ring = hitung_ringkasan_api(recs, klaim_resmi={"himawari_s3": "Full Disk 10 menit"})
    r = ring["himawari_s3"]
    assert r["sukses_pct"] == 100.0
    assert r["n_distinct_stamps"] == 3
    assert r["tempo_min_menit"] == 10.0
    assert r["tempo_median_menit"] == 15.0
    assert r["tempo_max_menit"] == 20.0
    assert r["lag_median_menit"] == 2.0
    assert r["lag_p95_menit"] == 7.0

    md = format_laporan_markdown(ring, "2026-12-06")
    assert "himawari_s3" in md and "Full Disk 10 menit" in md
    assert "belum ada data pantau" in format_laporan_markdown({}, "2026-12-06")


def test_pantau_sekali_mock(tmp_path):
    apis = {"open_meteo": muat_konfigurasi_api(DEFAULT_CONFIG_PATH)["open_meteo"]}
    om_ok = json.dumps({
        "latitude": -2.21,
        "longitude": 113.92,
        "current": {"time": "2026-12-06T12:00", "wind_speed_10m": 2.5},
    })
    stats = pantau_berkala(
        apis=apis,
        out_dir=tmp_path,
        sekali=True,
        http_get=lambda url, **kw: _fake_resp(200, om_ok),
    )
    assert stats["open_meteo"]["pass"] == 1
    assert len(list(tmp_path.glob("open_meteo_*.jsonl"))) == 1


def test_himawari_s3_paginasi_banyak_halaman():
    """Membuktikan pengambilan stempel terbaru membaca seluruh halaman ContinuationToken."""
    apis = muat_konfigurasi_api(DEFAULT_CONFIG_PATH)
    page1 = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<ListBucketResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/">'
        "<Name>noaa-himawari9</Name><KeyCount>1</KeyCount>"
        "<IsTruncated>true</IsTruncated>"
        "<NextContinuationToken>TOKEN_HAL_2</NextContinuationToken>"
        "<Contents><Key>AHI-L1b-FLDK/2026/12/06/1600/HS_H09_20261206_1600_B01_FLDK_R10_S0110.DAT.bz2</Key></Contents>"
        "</ListBucketResult>"
    )
    page2 = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<ListBucketResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/">'
        "<Name>noaa-himawari9</Name><KeyCount>1</KeyCount>"
        "<IsTruncated>false</IsTruncated>"
        "<Contents><Key>AHI-L1b-FLDK/2026/12/06/1620/HS_H09_20261206_1620_B01_FLDK_R10_S0110.DAT.bz2</Key></Contents>"
        "</ListBucketResult>"
    )
    urls_called = []

    def _paged_get(url, **kw):
        urls_called.append(url)
        if "continuation-token=TOKEN_HAL_2" in url:
            return _fake_resp(200, page2)
        return _fake_resp(200, page1)

    now = datetime(2026, 12, 6, 16, 35, tzinfo=timezone.utc)
    res = periksa_satu_api("himawari_s3", apis["himawari_s3"], http_get=_paged_get, now_utc=now)
    assert res["status"] == "PASS" and res["ok"] is True
    assert len(urls_called) == 2
    assert res["n_records"] == 2
    assert res["latest_data_utc"] == "2026-12-06T16:20:00Z"
    assert res["freshness_minutes"] == 15.0
    assert res["meta"]["pages"] == 2


def test_dasbor_lokal_connection_error_vs_403_dan_lewati(monkeypatch):
    """ConnectionError -> DILEWATI (ok=True); HTTP 403 -> FAIL (ok=False); --lewati dasbor bekerja."""
    import requests as req_mod
    from tools.uji_api import uji_api as uji_mod

    apis = muat_konfigurasi_api(DEFAULT_CONFIG_PATH)

    def _conn_err(url, **kw):
        raise req_mod.exceptions.ConnectionError("Connection refused")

    res_conn = periksa_satu_api("dasbor_lokal", apis["dasbor_lokal"], http_get=_conn_err)
    assert res_conn["status"] == "DILEWATI" and res_conn["ok"] is True
    assert "dasbor tidak aktif" in (res_conn["error"] or "")

    res_403 = periksa_satu_api(
        "dasbor_lokal",
        apis["dasbor_lokal"],
        http_get=lambda url, **kw: _fake_resp(403, "Port 3000 not allowed for HTTP\n"),
    )
    assert res_403["status"] == "FAIL" and res_403["ok"] is False
    assert "403" in (res_403["error"] or "") and "Port 3000" in (res_403["error"] or "")

    # --lewati dasbor harus mengecualikan dasbor_lokal pada main()
    called_apis = []
    monkeypatch.setattr(
        uji_mod,
        "periksa_satu_api",
        lambda name, cfg, **kw: called_apis.append(name) or {
            "called_at_utc": "2026-12-06T16:00:00Z",
            "api": name,
            "status": "PASS",
            "ok": True,
            "http_status": 200,
            "latency_ms": 1.0,
            "size_bytes": 10,
            "n_records": 1,
            "latest_data_utc": None,
            "freshness_minutes": None,
            "meta": {},
            "error": None,
        },
    )
    rc = uji_mod.main(["--semua", "--lewati", "dasbor"])
    assert rc == 0
    assert "dasbor_lokal" not in called_apis
