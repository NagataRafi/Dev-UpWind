# -*- coding: utf-8 -*-
"""Tes unit tahap K3e: skrip baca-saja cek_kesehatan_pipeline.py & catatan kode."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

from scripts.kerawanan_k3.cek_kesehatan_pipeline import (
    DEFAULT_SUBDIR_ARSIP_PENUH,
    DEFAULT_SUBDIR_ARSIP_SKOR,
    DEFAULT_SUBDIR_RIWAYAT_H0,
    format_ringkasan_teks,
    main as cek_main,
    periksa_kesehatan_pipeline,
)

REPO_ROOT = Path(__file__).resolve().parent.parent


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _tambah_manifes(man_p: Path, fp: Path, run_date: str, jenis: str) -> None:
    rec = {
        "recorded_utc": "2027-01-01T00:00:00+00:00",
        "run_date": run_date,
        "run_cycle": "00z",
        "jenis": jenis,
        "file_path": str(fp),
        "size_bytes": fp.stat().st_size,
        "sha256": _sha(fp),
    }
    man_p.parent.mkdir(parents=True, exist_ok=True)
    with man_p.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\n")


def _siapkan_data_sintetis(root: Path) -> None:
    arsip_dir = root / DEFAULT_SUBDIR_ARSIP_PENUH
    riw_dir = root / DEFAULT_SUBDIR_RIWAYAT_H0
    skor_dir = root / DEFAULT_SUBDIR_ARSIP_SKOR

    # Arsip penuh: 2026-12-29, 2026-12-30, 2026-12-31 (3 hari berurutan; 2026-12-22 tetap celah historis, 2026-12-29 teratasi)
    man_a = arsip_dir / "manifest_sha256.jsonl"
    for ymd, iso in (("20261229", "2026-12-29"), ("20261230", "2026-12-30"), ("20261231", "2026-12-31")):
        sub = arsip_dir / "2026" / "12"
        sub.mkdir(parents=True, exist_ok=True)
        npz = sub / f"ifs_0p1_mentah_{ymd}_00z.npz"
        meta = sub / f"ifs_0p1_mentah_{ymd}_00z.meta.json"
        npz.write_bytes(f"npz-{ymd}".encode("utf-8"))
        meta.write_text(json.dumps({"run_date": iso, "sha256_npz": _sha(npz)}), encoding="utf-8")
        _tambah_manifes(man_a, npz, iso, "potongan_mentah_npz")
        _tambah_manifes(man_a, meta, iso, "metadata_json")

    # Celah historis: 2026-12-22 (masih hilang) dan 2026-12-29 (kini sudah ada di arsip penuh)
    (arsip_dir / "celah_run.jsonl").write_text(
        "\n".join(
            [
                json.dumps({"run_date": "2026-12-22", "status": "CELAH_TERLEWAT_TANPA_BACKFILL"}),
                json.dumps({"run_date": "2026-12-29", "status": "CELAH_TERLEWAT_TANPA_BACKFILL"}),
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    # Berkas non-arsip (.parsial & log_arsip) wajib diabaikan dari cek yatim
    (arsip_dir / ".parsial" / "20270101_00z").mkdir(parents=True, exist_ok=True)
    (arsip_dir / ".parsial" / "20270101_00z" / "msg_000_2t.grib2").write_bytes(b"tmp")
    (arsip_dir / "log_arsip").mkdir(parents=True, exist_ok=True)
    (arsip_dir / "log_arsip" / "arsip_ifs_2027-01-01.log").write_text("ok\n", encoding="utf-8")

    # Riwayat h0: 2026-12-22
    man_h0 = riw_dir / "manifest_sha256_riwayat_h0.jsonl"
    sub_h0 = riw_dir / "2026" / "12"
    sub_h0.mkdir(parents=True, exist_ok=True)
    h0_npz = sub_h0 / "ifs_0p1_riwayat_h0_20261222_00z.npz"
    h0_meta = sub_h0 / "ifs_0p1_riwayat_h0_20261222_00z.meta.json"
    h0_npz.write_bytes(b"h0-20261222")
    h0_meta.write_text(json.dumps({"run_date": "2026-12-22", "mode_arsip": "riwayat_h0"}), encoding="utf-8")
    _tambah_manifes(man_h0, h0_npz, "2026-12-22", "riwayat_h0_npz")
    _tambah_manifes(man_h0, h0_meta, "2026-12-22", "riwayat_h0_meta_json")

    # Skor prospektif: 2026-12-31
    man_s = skor_dir / "manifest_sha256_skor.jsonl"
    sub_s = skor_dir / "2026" / "12"
    sub_s.mkdir(parents=True, exist_ok=True)
    s_gz = sub_s / "skor_kerawanan_20261231_00z.json.gz"
    s_meta = sub_s / "skor_kerawanan_20261231_00z.meta.json"
    s_gz.write_bytes(b"skor-gz-20261231")
    riw_list = [{"tanggal": f"2026-12-{d:02d}", "sumber": "riwayat_h0" if d <= 22 else "arsip_penuh"} for d in range(18, 31)]
    s_meta.write_text(
        json.dumps(
            {
                "run_date": "2026-12-31",
                "versi_skrip": "1.2.0",
                "deploy_commit": "18158b4",
                "riwayat_cuaca_13h_sumber": riw_list,
            }
        ),
        encoding="utf-8",
    )
    _tambah_manifes(man_s, s_gz, "2026-12-31", "skor_harian_json_gz")
    _tambah_manifes(man_s, s_meta, "2026-12-31", "skor_harian_meta_json")


def _fake_systemctl_aktif(_cmd, **_kw):
    out = "\n\n".join(
        [
            "Id=upwind-kerawanan-arsip.timer\nActiveState=active\nSubState=waiting\nNextElapseUSecRealtime=Fri 2027-01-01 17:20 WIB",
            "Id=upwind-kerawanan-skor.timer\nActiveState=active\nSubState=waiting\nNextElapseUSecRealtime=Fri 2027-01-01 18:10 WIB",
            "Id=upwind-terkini.timer\nActiveState=active\nSubState=waiting\nNextElapseUSecRealtime=Fri 2027-01-01 14:01 WIB",
            "Id=nginx.service\nActiveState=active\nSubState=running\nNextElapseUSecRealtime=-",
        ]
    )
    return SimpleNamespace(returncode=0, stdout=out, stderr="")


def _snapshot_tree(root: Path) -> dict[str, tuple[int, str]]:
    snap: dict[str, tuple[int, str]] = {}
    for p in sorted(root.rglob("*")):
        if p.is_file():
            snap[str(p.relative_to(root))] = (p.stat().st_size, _sha(p))
    return snap


def test_cek_kesehatan_pipeline_sehat_dan_baca_saja(tmp_path: Path):
    _siapkan_data_sintetis(tmp_path)
    sebelum = _snapshot_tree(tmp_path)

    lap = periksa_kesehatan_pipeline(
        data_dir=tmp_path,
        sekarang_utc=datetime(2027, 1, 1, 7, 0, tzinfo=timezone.utc),
        min_free_gib=0.01,
        systemctl_runner=_fake_systemctl_aktif,
        path_host_tambahan=None,
    )
    sesudah = _snapshot_tree(tmp_path)
    assert sebelum == sesudah  # mutlak baca-saja!
    assert lap["sehat"] is True
    assert lap["status"] == "SEHAT"
    assert lap["masalah"] == []

    ap = lap["arsip_penuh"]
    assert ap["tanggal_arsip_terakhir"] == "2026-12-31"
    assert ap["jumlah_hari_berurutan_tanpa_celah"] == 3
    assert ap["tanggal_awal_rantai_berurutan"] == "2026-12-29"
    assert ap["celah_run"]["jumlah_baris"] == 2
    assert ap["celah_run"]["teratasi_di_arsip_penuh"] == ["2026-12-29"]
    assert ap["celah_run"]["masih_hilang_di_arsip_penuh"] == ["2026-12-22"]
    assert ap["manifes"]["lulus"] == 6 and ap["manifes"]["gagal"] == 0
    assert ap["manifes"]["berkas_tidak_di_manifes"] == []

    assert lap["riwayat_h0"]["manifes"]["lulus"] == 2
    assert lap["skor_prospektif"]["tanggal_skor_terakhir"] == "2026-12-31"
    assert lap["skor_prospektif"]["manifes"]["lulus"] == 2
    assert lap["skor_prospektif"]["celah_skor"]["jumlah_baris"] == 0
    rm = lap["skor_prospektif"]["ringkasan_meta_terakhir"]
    assert rm["jumlah_hari_riwayat_13h"] == 13
    assert rm["rincian_sumber_riwayat_13h"] == {"riwayat_h0": 5, "arsip_penuh": 8}
    assert rm["ada_bidang_ringkasan_agregat"] is False

    teks = format_ringkasan_teks(lap)
    assert "Status keseluruhan  : SEHAT" in teks
    assert "2026-12-22" in teks

    rc = cek_main(["--data-dir", str(tmp_path), "--sekarang-utc", "2027-01-01T07:00:00Z", "--skip-systemctl", "--min-free-gib", "0.01"])
    assert rc == 0


def test_cek_kesehatan_pipeline_deteksi_korup_yatim_basi_celah_skor_timer(tmp_path: Path):
    _siapkan_data_sintetis(tmp_path)

    # 1. Korupsi 1 byte berkas arsip
    npz_31 = tmp_path / DEFAULT_SUBDIR_ARSIP_PENUH / "2026" / "12" / "ifs_0p1_mentah_20261231_00z.npz"
    npz_31.write_bytes(b"KORUP!")

    # 2. Tambah 1 berkas yatim di luar manifes skor
    orphan = tmp_path / DEFAULT_SUBDIR_ARSIP_SKOR / "2026" / "12" / "skor_kerawanan_20261230_00z.json.gz"
    orphan.write_bytes(b"yatim")

    # 3. Tambah 1 baris celah_skor.jsonl
    (tmp_path / DEFAULT_SUBDIR_ARSIP_SKOR / "celah_skor.jsonl").write_text(
        json.dumps({"run_date": "2027-01-01", "kode_alasan": "CUACA_RUN_T_TIDAK_TERSEDIA"}) + "\n",
        encoding="utf-8",
    )

    # 4. Timer arsip mati + waktu cek dibuat 5 hari lebih maju (basi)
    def _fake_systemctl_mati(_cmd, **_kw):
        out = (
            "Id=upwind-kerawanan-arsip.timer\nActiveState=inactive\nSubState=dead\n\n"
            "Id=upwind-kerawanan-skor.timer\nActiveState=active\nSubState=waiting\n"
        )
        return SimpleNamespace(returncode=0, stdout=out, stderr="")

    lap = periksa_kesehatan_pipeline(
        data_dir=tmp_path,
        sekarang_utc=datetime(2027, 1, 5, 7, 0, tzinfo=timezone.utc),
        min_free_gib=0.01,
        systemctl_runner=_fake_systemctl_mati,
        path_host_tambahan=None,
    )
    assert lap["sehat"] is False
    gab = " | ".join(lap["masalah"])
    assert "SHA-256 arsip penuh gagal" in gab
    assert "berkas skor di luar manifes" in gab
    assert "celah_skor.jsonl" in gab
    assert "basi" in gab
    assert "upwind-kerawanan-arsip.timer tidak aktif" in gab


def test_catatan_kode_k3e_memuat_hash_cek_kesehatan():
    skrip_p = REPO_ROOT / "scripts" / "kerawanan_k3" / "cek_kesehatan_pipeline.py"
    cat_p = REPO_ROOT / "docs" / "CATATAN_KODE_KERAWANAN_PROSPEKTIF.md"
    sha_skrip = _sha(skrip_p)
    cat_txt = cat_p.read_text(encoding="utf-8")
    assert sha_skrip in cat_txt, f"SHA-256 {skrip_p.name} ({sha_skrip}) belum dicatat di CATATAN_KODE!"
    assert "2026-12-22" in cat_txt and "gcp_gcs" in cat_txt
