# -*- coding: utf-8 -*-
"""Tes unit untuk titik konfigurasi UPWIND_DATA_DIR, manifest SHA-256, dan sinkron anotasi."""
from pathlib import Path

from pipeline import config as cfg
from scripts.data_server.manifest_dan_verifikasi import bandingkan_manifest, buat_manifest
from scripts.data_server.sinkron_anotasi import kumpulkan_berkas_anotasi, susun_rencana_sinkron


def test_get_data_dir_bawaan_dan_prioritas(monkeypatch):
    monkeypatch.delenv("UPWIND_DATA_DIR", raising=False)
    monkeypatch.delenv("UPWIND_DATA_ROOT", raising=False)
    monkeypatch.delenv("DATA_ROOT", raising=False)
    monkeypatch.setattr(cfg, "_env", {})

    assert isinstance(cfg.get_data_dir(), Path)
    assert cfg.get_data_dir() == Path(r"D:\upwind_data")

    monkeypatch.setenv("DATA_ROOT", "/mnt/data_lama")
    assert cfg.get_data_dir() == Path("/mnt/data_lama")

    monkeypatch.setenv("UPWIND_DATA_ROOT", "/mnt/data_root")
    assert cfg.get_data_dir() == Path("/mnt/data_root")

    monkeypatch.setenv("UPWIND_DATA_DIR", "/srv/upwind_data")
    assert cfg.get_data_dir() == Path("/srv/upwind_data")
    assert (cfg.get_data_dir() / "dataset_g2_v3" / "fisik") == Path("/srv/upwind_data/dataset_g2_v3/fisik")


def test_get_data_dir_abaikan_string_kosong(monkeypatch):
    monkeypatch.setenv("UPWIND_DATA_DIR", "")
    monkeypatch.setenv("UPWIND_DATA_ROOT", "")
    monkeypatch.setenv("DATA_ROOT", "")
    monkeypatch.setattr(cfg, "_env", {})
    assert cfg.get_data_dir() == cfg.DEFAULT_DATA_DIR


def test_manifest_buat_dan_bandingkan(tmp_path):
    src = tmp_path / "src"
    dst = tmp_path / "dst"
    (src / "sub").mkdir(parents=True)
    (dst / "sub").mkdir(parents=True)
    (src / "a.txt").write_bytes(b"halo upwind")
    (src / "sub" / "b.csv").write_bytes(b"x,y\n1,2\n")
    (dst / "a.txt").write_bytes(b"halo upwind")
    (dst / "sub" / "b.csv").write_bytes(b"x,y\n1,2\n")

    ms = buat_manifest(src)
    md = buat_manifest(dst)
    res_ok = bandingkan_manifest(ms, md)
    assert res_ok["status"] == "COCOK"
    assert res_ok["verified_match_count"] == 2
    assert res_ok["missing_count"] == 0
    assert res_ok["sha256_mismatch_count"] == 0

    # Ubah 1 byte di tujuan -> SHA-256 wajib gagal terdeteksi
    (dst / "a.txt").write_bytes(b"halo Upwind")
    # Tambah berkas ekstra di tujuan -> dicatat tanpa dihapus
    (dst / "ekstra.geojson").write_text("{}", encoding="utf-8")
    md2 = buat_manifest(dst)
    res_bad = bandingkan_manifest(ms, md2)
    assert res_bad["status"] == "TIDAK_COCOK"
    assert res_bad["sha256_mismatch_count"] == 1
    assert res_bad["extra_count"] == 1
    assert (dst / "ekstra.geojson").exists()


def test_manifest_exclude_dir(tmp_path):
    (tmp_path / ".git").mkdir()
    (tmp_path / ".git" / "obj").write_bytes(b"skip")
    (tmp_path / "data.txt").write_bytes(b"keep")
    mf = buat_manifest(tmp_path, exclude_dirs=[".git"])
    assert mf["file_count"] == 1
    assert mf["files"][0]["rel_path"] == "data.txt"


def test_sinkron_anotasi_hanya_geojson_csv_tanpa_hapus(tmp_path):
    (tmp_path / "kalteng").mkdir()
    (tmp_path / "kalteng" / "hasil.geojson").write_text('{"type":"FeatureCollection","features":[]}', encoding="utf-8")
    (tmp_path / "lembar.csv").write_text("scene_id,keputusan\na,positif\n", encoding="utf-8")
    (tmp_path / "quicklook.png").write_bytes(b"PNGDATA")

    lokal = kumpulkan_berkas_anotasi(tmp_path)
    assert sorted(lokal.keys()) == ["kalteng/hasil.geojson", "lembar.csv"]

    remote_sha = {
        "lembar.csv": lokal["lembar.csv"]["sha256"],
        "cadangan_lama.geojson": "deadbeef",  # ekstra di server: tidak boleh dihapus
    }
    kirim, lewati = susun_rencana_sinkron(lokal, remote_sha)
    assert kirim == ["kalteng/hasil.geojson"]
    assert lewati == ["lembar.csv"]
