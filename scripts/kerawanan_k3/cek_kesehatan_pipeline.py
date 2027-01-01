# -*- coding: utf-8 -*-
"""
Pemeriksaan Kesehatan Baca-Saja Pipeline Kerawanan Prospektif v2 (Tahap K3e).

Prinsip:
1. MURNI BACA-SAJA: tidak pernah menulis, mengubah, atau menghapus berkas apa pun
   pada direktori data maupun repo.
2. MURNI stdlib Python (nol dependensi eksternal) sehingga berjalan di venv dev
   maupun venv minimal deploy terpin `/home/tarica/upwind_kerawanan/.venv`.
3. Tanpa `sudo`: membaca status timer systemd lewat `systemctl show` (system bus
   baca-saja, fallback `systemctl --user show` bila perlu).
4. Memeriksa:
   - Tanggal arsip penuh terakhir & jumlah hari berurutan tanpa celah (dari tanggal terakhir mundur)
   - Jumlah baris `celah_run.jsonl` dan `celah_skor.jsonl` (historis append-only; tidak dianggap gagal permanen
     untuk `celah_run.jsonl` historis, tetapi dirinci mana yang sudah teratasi di arsip penuh vs masih hilang)
   - Verifikasi SHA-256 100% seluruh berkas di ketiga manifes:
     `manifest_sha256.jsonl`, `manifest_sha256_riwayat_h0.jsonl`, dan `manifest_sha256_skor.jsonl`
     beserta deteksi berkas arsip/skor yang ada di disk tetapi belum tercatat di manifes
   - Tanggal skor prospektif terakhir & ringkasan `riwayat_cuaca_13h_sumber` dari `.meta.json` terbaru
   - Ruang disk `UPWIND_DATA_DIR` dan `/mnt/c` (bila tersedia di WSL2)
   - Status timer `upwind-kerawanan-arsip.timer`, `upwind-kerawanan-skor.timer`,
     plus pemantauan baca-saja `upwind-terkini.timer` dan `nginx.service`

Exit code:
- `0` bila seluruh gerbang kesehatan lulus (integritas SHA-256 100%, tidak ada berkas yatim
  di luar manifes, arsip tidak basi, disk cukup, timer kerawanan aktif).
- `1` bila ditemukan masalah kesehatan (hash gagal/hilang, berkas tidak di manifes, disk rendah,
  arsip basi, atau timer wajib tidak aktif).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

VERSI_SKRIP = "1.0.0"

DEFAULT_SUBDIR_ARSIP_PENUH = Path("kerawanan") / "arsip_ifs_prospektif"
DEFAULT_SUBDIR_RIWAYAT_H0 = Path("kerawanan") / "arsip_ifs_riwayat_h0"
DEFAULT_SUBDIR_ARSIP_SKOR = Path("kerawanan") / "arsip_skor_prospektif"

TIMER_WAJIB: Tuple[str, ...] = (
    "upwind-kerawanan-arsip.timer",
    "upwind-kerawanan-skor.timer",
)
UNIT_PANTAU_TAMBAHAN: Tuple[str, ...] = (
    "upwind-terkini.timer",
    "nginx.service",
)

RE_ARSIP_PENUH = re.compile(r"^ifs_0p1_mentah_(\d{8})_00z\.npz$")
RE_RIWAYAT_H0 = re.compile(r"^ifs_0p1_riwayat_h0_(\d{8})_00z\.npz$")
RE_SKOR_NORMAL = re.compile(r"^skor_kerawanan_(\d{8})_00z\.json\.gz$")


def get_data_dir() -> Path:
    """Mengembalikan direktori data Upwind dari env tanpa membaca berkas .env."""
    for env_key in ("UPWIND_DATA_DIR", "UPWIND_DATA_ROOT", "DATA_ROOT"):
        val = os.environ.get(env_key, "").strip()
        if val:
            return Path(val)
    return Path.home() / "upwind_data"


def hitung_sha256_berkas(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _yyyymmdd_ke_iso(raw: str) -> str:
    return f"{raw[0:4]}-{raw[4:6]}-{raw[6:8]}"


def _hitung_berurutan_mundur(daftar_tgl_iso: Sequence[str]) -> Tuple[Optional[str], int, Optional[str]]:
    """
    Dari himpunan tanggal ISO, mengembalikan `(tanggal_terakhir, jumlah_berurutan, tanggal_awal_rantai)`
    yang dihitung mundur tanpa celah dari tanggal terakhir.
    """
    if not daftar_tgl_iso:
        return None, 0, None
    ds = sorted({date.fromisoformat(t) for t in daftar_tgl_iso})
    akhir = ds[-1]
    s = set(ds)
    cur = akhir
    panjang = 0
    while cur in s:
        panjang += 1
        cur -= timedelta(days=1)
    awal_rantai = cur + timedelta(days=1)
    return akhir.isoformat(), panjang, awal_rantai.isoformat()


def baca_baris_celah_jsonl(celah_path: Path) -> Dict[str, Any]:
    """Membaca berkas celah JSONL secara baca-saja (aman bila berkas belum ada)."""
    if not celah_path.exists():
        return {
            "ada_berkas": False,
            "jumlah_baris": 0,
            "tanggal_unik": [],
            "baris_rusak_json": 0,
        }
    jumlah_baris = 0
    baris_rusak = 0
    tgl_unik: set[str] = set()
    for raw_ln in celah_path.read_text(encoding="utf-8", errors="replace").splitlines():
        ln = raw_ln.strip()
        if not ln:
            continue
        jumlah_baris += 1
        try:
            rec = json.loads(ln)
            rd = rec.get("run_date")
            if isinstance(rd, str) and rd:
                tgl_unik.add(rd)
        except json.JSONDecodeError:
            baris_rusak += 1
    return {
        "ada_berkas": True,
        "jumlah_baris": jumlah_baris,
        "tanggal_unik": sorted(tgl_unik),
        "baris_rusak_json": baris_rusak,
    }


def _kumpulkan_berkas_data(root: Path, ekstensi: Sequence[str], kecualikan_dir: Sequence[str]) -> List[Path]:
    """Mengumpulkan berkas data/metadata relevan di bawah `root` sambil melewati folder non-arsip."""
    if not root.exists():
        return []
    skip_set = set(kecualikan_dir)
    hasil: List[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in skip_set)
        dp = Path(dirpath)
        for fn in sorted(filenames):
            if any(fn.endswith(ext) for ext in ekstensi):
                if fn.endswith(".tmp") or fn.endswith(".tmp.npz"):
                    continue
                hasil.append((dp / fn).resolve())
    return hasil


def verifikasi_manifes_dan_yatim(
    manifes_path: Path,
    root: Path,
    ekstensi: Sequence[str],
    kecualikan_dir: Sequence[str] = (".parsial", "log_arsip"),
) -> Dict[str, Any]:
    """
    Memverifikasi 100% SHA-256 setiap entri pada `manifes_path` (mode baca-saja)
    dan mendeteksi berkas di `root` yang belum tercantum di manifes.
    """
    total = lulus = gagal = baris_rusak = 0
    rincian_gagal: List[Dict[str, Any]] = []
    tercatat_resolved: set[Path] = set()

    if manifes_path.exists():
        for idx, raw_ln in enumerate(manifes_path.read_text(encoding="utf-8", errors="replace").splitlines(), start=1):
            ln = raw_ln.strip()
            if not ln:
                continue
            try:
                rec = json.loads(ln)
            except json.JSONDecodeError as exc:
                baris_rusak += 1
                gagal += 1
                rincian_gagal.append({"baris": idx, "alasan": "JSON_RUSAK", "galat": str(exc)})
                continue
            total += 1
            fp_raw = rec.get("file_path")
            sha_exp = rec.get("sha256")
            if not isinstance(fp_raw, str) or not isinstance(sha_exp, str) or len(sha_exp) != 64:
                gagal += 1
                rincian_gagal.append({"baris": idx, "alasan": "ENTRI_MANIFES_TIDAK_LENGKAP"})
                continue
            fp = Path(fp_raw)
            tercatat_resolved.add(fp.resolve())
            if not fp.exists():
                gagal += 1
                rincian_gagal.append({"file_path": str(fp), "alasan": "BERKAS_HILANG"})
                continue
            sha_act = hitung_sha256_berkas(fp)
            if sha_act != sha_exp:
                gagal += 1
                rincian_gagal.append(
                    {
                        "file_path": str(fp),
                        "alasan": "SHA256_TIDAK_COCOK",
                        "diharapkan": sha_exp,
                        "aktual": sha_act,
                    }
                )
            else:
                lulus += 1

    berkas_disk = _kumpulkan_berkas_data(root, ekstensi=ekstensi, kecualikan_dir=kecualikan_dir)
    tidak_di_manifes = [str(p) for p in berkas_disk if p not in tercatat_resolved]

    return {
        "ada_manifes": manifes_path.exists(),
        "manifes_path": str(manifes_path),
        "jumlah_entri": total,
        "lulus": lulus,
        "gagal": gagal,
        "baris_rusak_json": baris_rusak,
        "rincian_gagal": rincian_gagal,
        "berkas_tidak_di_manifes": tidak_di_manifes,
    }


def _ringkas_meta_skor_terakhir(meta_path: Optional[Path]) -> Optional[Dict[str, Any]]:
    if meta_path is None or not meta_path.exists():
        return None
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    except Exception:
        return {"galat_baca_meta": True, "meta_path": str(meta_path)}
    riw = meta.get("riwayat_cuaca_13h_sumber") or []
    cacah_sumber: Dict[str, int] = {}
    for item in riw:
        sb = str(item.get("sumber", "tidak_diketahui"))
        cacah_sumber[sb] = cacah_sumber.get(sb, 0) + 1
    return {
        "meta_path": str(meta_path),
        "run_date": meta.get("run_date"),
        "versi_skrip": meta.get("versi_skrip"),
        "deploy_commit": meta.get("deploy_commit"),
        "jumlah_hari_riwayat_13h": len(riw),
        "rincian_sumber_riwayat_13h": cacah_sumber,
        "ada_bidang_ringkasan_agregat": "ringkasan_riwayat_cuaca_13h" in meta,
        "diambil_terlambat_run_t": (meta.get("diambil_terlambat_cuaca_run_t") or {}).get("status"),
    }


def periksa_ruang_disk(data_dir: Path, path_host_tambahan: Optional[Path] = Path("/mnt/c")) -> Dict[str, Any]:
    """Membaca ruang disk tanpa menulis berkas apa pun."""
    def _stat_path(p: Path) -> Dict[str, Any]:
        usage = shutil.disk_usage(p)
        gib = float(1024 ** 3)
        return {
            "path": str(p),
            "total_gib": round(usage.total / gib, 2),
            "terpakai_gib": round(usage.used / gib, 2),
            "tersedia_gib": round(usage.free / gib, 2),
            "persen_terpakai": round((usage.used / usage.total) * 100.0, 1) if usage.total > 0 else 0.0,
        }

    hasil: Dict[str, Any] = {"data_dir": _stat_path(data_dir)}
    if path_host_tambahan is not None and path_host_tambahan.exists():
        try:
            hasil["host_mnt_c"] = _stat_path(path_host_tambahan)
        except OSError:
            pass
    return hasil


def _parse_systemctl_show(output: str) -> Dict[str, Dict[str, str]]:
    hasil: Dict[str, Dict[str, str]] = {}
    cur: Dict[str, str] = {}
    for raw_ln in output.splitlines():
        ln = raw_ln.strip()
        if not ln:
            if cur.get("Id"):
                hasil[cur["Id"]] = cur
            cur = {}
            continue
        if "=" in ln:
            k, v = ln.split("=", 1)
            cur[k] = v
    if cur.get("Id"):
        hasil[cur["Id"]] = cur
    return hasil


def periksa_status_timer(
    units: Sequence[str] = TIMER_WAJIB + UNIT_PANTAU_TAMBAHAN,
    runner: Optional[Callable[..., Any]] = None,
) -> Dict[str, Any]:
    """Memeriksa status timer/unit via `systemctl show` tanpa sudo (fallback `systemctl --user show`)."""
    run_fn = runner or subprocess.run
    props = "Id,ActiveState,SubState,UnitFileState,LastTriggerUSec,NextElapseUSecRealtime"
    for mode_label, cmd in (
        ("system_tanpa_sudo", ["systemctl", "show", *units, "-p", props, "--no-pager"]),
        ("user", ["systemctl", "--user", "show", *units, "-p", props, "--no-pager"]),
    ):
        try:
            proc = run_fn(cmd, capture_output=True, text=True, timeout=10, check=False)
        except FileNotFoundError:
            return {"tersedia": False, "mode": "tidak_ditemukan", "units": {}}
        except Exception as exc:
            return {"tersedia": False, "mode": mode_label, "galat": str(exc), "units": {}}
        parsed = _parse_systemctl_show(proc.stdout or "")
        # Pakai mode system jika berhasil memuat unit wajib; fallback ke --user bila belum ketemu
        if mode_label == "system_tanpa_sudo" and any(
            parsed.get(u, {}).get("ActiveState") in ("active", "inactive", "failed", "activating")
            for u in TIMER_WAJIB
        ):
            return {"tersedia": True, "mode": mode_label, "units": parsed}
        if mode_label == "user" and parsed:
            return {"tersedia": True, "mode": mode_label, "units": parsed}
    return {"tersedia": False, "mode": "tidak_terbaca", "units": {}}


def periksa_kesehatan_pipeline(
    data_dir: Optional[Path] = None,
    sekarang_utc: Optional[datetime] = None,
    max_stale_hari: int = 2,
    min_free_gib: float = 10.0,
    skip_systemctl: bool = False,
    systemctl_runner: Optional[Callable[..., Any]] = None,
    path_host_tambahan: Optional[Path] = Path("/mnt/c"),
) -> Dict[str, Any]:
    """Menjalankan seluruh pemeriksaan kesehatan baca-saja dan mengembalikan laporan terstruktur."""
    now_u = (sekarang_utc if sekarang_utc is not None else datetime.now(timezone.utc)).astimezone(timezone.utc)
    dd = Path(data_dir) if data_dir else get_data_dir()

    arsip_root = dd / DEFAULT_SUBDIR_ARSIP_PENUH
    riwayat_root = dd / DEFAULT_SUBDIR_RIWAYAT_H0
    skor_root = dd / DEFAULT_SUBDIR_ARSIP_SKOR

    # 1. Arsip penuh
    berkas_arsip_npz = _kumpulkan_berkas_data(arsip_root, ekstensi=(".npz",), kecualikan_dir=(".parsial", "log_arsip"))
    tgl_arsip_set: set[str] = set()
    for fp in berkas_arsip_npz:
        m = RE_ARSIP_PENUH.match(fp.name)
        if m:
            tgl_arsip_set.add(_yyyymmdd_ke_iso(m.group(1)))
    tgl_arsip_daftar = sorted(tgl_arsip_set)
    arsip_akhir, arsip_berurutan, arsip_awal_rantai = _hitung_berurutan_mundur(tgl_arsip_daftar)

    celah_run = baca_baris_celah_jsonl(arsip_root / "celah_run.jsonl")
    celah_run_teratasi = sorted(t for t in celah_run["tanggal_unik"] if t in tgl_arsip_set)
    celah_run_masih_hilang = sorted(t for t in celah_run["tanggal_unik"] if t not in tgl_arsip_set)

    man_arsip = verifikasi_manifes_dan_yatim(
        arsip_root / "manifest_sha256.jsonl",
        arsip_root,
        ekstensi=(".npz", ".meta.json"),
        kecualikan_dir=(".parsial", "log_arsip"),
    )

    # 2. Riwayat h0
    berkas_h0_npz = _kumpulkan_berkas_data(riwayat_root, ekstensi=(".npz",), kecualikan_dir=(".parsial", "log_arsip"))
    tgl_h0_daftar = sorted(
        _yyyymmdd_ke_iso(m.group(1))
        for fp in berkas_h0_npz
        if (m := RE_RIWAYAT_H0.match(fp.name)) is not None
    )
    celah_h0 = baca_baris_celah_jsonl(riwayat_root / "celah_riwayat_h0.jsonl")
    man_h0 = verifikasi_manifes_dan_yatim(
        riwayat_root / "manifest_sha256_riwayat_h0.jsonl",
        riwayat_root,
        ekstensi=(".npz", ".meta.json"),
        kecualikan_dir=(".parsial", "log_arsip"),
    )

    # 3. Skor prospektif
    berkas_skor_gz = _kumpulkan_berkas_data(skor_root, ekstensi=(".json.gz",), kecualikan_dir=("dihitung_ulang",))
    tgl_skor_daftar = sorted(
        _yyyymmdd_ke_iso(m.group(1))
        for fp in berkas_skor_gz
        if (m := RE_SKOR_NORMAL.match(fp.name)) is not None
    )
    skor_akhir, skor_berurutan, skor_awal_rantai = _hitung_berurutan_mundur(tgl_skor_daftar)
    meta_skor_terakhir: Optional[Path] = None
    if skor_akhir:
        ymd = skor_akhir.replace("-", "")
        cand = skor_root / ymd[0:4] / ymd[4:6] / f"skor_kerawanan_{ymd}_00z.meta.json"
        if cand.exists():
            meta_skor_terakhir = cand
    berkas_dihitung_ulang = _kumpulkan_berkas_data(skor_root / "dihitung_ulang", ekstensi=(".json.gz",), kecualikan_dir=())
    celah_skor = baca_baris_celah_jsonl(skor_root / "celah_skor.jsonl")
    man_skor = verifikasi_manifes_dan_yatim(
        skor_root / "manifest_sha256_skor.jsonl",
        skor_root,
        ekstensi=(".json.gz", ".meta.json"),
        kecualikan_dir=(),
    )

    # 4. Ruang disk & status timer
    disk = periksa_ruang_disk(dd, path_host_tambahan=path_host_tambahan)
    timers = (
        {"tersedia": False, "mode": "dilewati", "units": {}}
        if skip_systemctl
        else periksa_status_timer(runner=systemctl_runner)
    )

    # 5. Evaluasi gerbang kesehatan
    masalah: List[str] = []
    peringatan: List[str] = []

    if not man_arsip["ada_manifes"] or man_arsip["jumlah_entri"] == 0:
        masalah.append("manifes arsip penuh hilang atau kosong")
    if man_arsip["gagal"] > 0:
        masalah.append(f"verifikasi SHA-256 arsip penuh gagal ({man_arsip['gagal']} entri)")
    if man_arsip["berkas_tidak_di_manifes"]:
        masalah.append(f"ditemukan {len(man_arsip['berkas_tidak_di_manifes'])} berkas arsip penuh di luar manifes")

    if man_h0["gagal"] > 0:
        masalah.append(f"verifikasi SHA-256 riwayat_h0 gagal ({man_h0['gagal']} entri)")
    if man_h0["berkas_tidak_di_manifes"]:
        masalah.append(f"ditemukan {len(man_h0['berkas_tidak_di_manifes'])} berkas riwayat_h0 di luar manifes")

    if man_skor["gagal"] > 0:
        masalah.append(f"verifikasi SHA-256 skor gagal ({man_skor['gagal']} entri)")
    if man_skor["berkas_tidak_di_manifes"]:
        masalah.append(f"ditemukan {len(man_skor['berkas_tidak_di_manifes'])} berkas skor di luar manifes")

    if celah_skor["jumlah_baris"] > 0:
        masalah.append(f"celah_skor.jsonl memuat {celah_skor['jumlah_baris']} baris celah")

    if celah_run_masih_hilang:
        peringatan.append(
            f"celah historis arsip penuh belum terisi (append-only): {', '.join(celah_run_masih_hilang)}"
        )
    if celah_run_teratasi:
        peringatan.append(
            f"tanggal pada celah_run.jsonl historis yang kini sudah ada di arsip penuh: {', '.join(celah_run_teratasi)}"
        )

    if arsip_akhir is None:
        masalah.append("tidak ada arsip penuh IFS yang ditemukan")
    else:
        umur_arsip = (now_u.date() - date.fromisoformat(arsip_akhir)).days
        if umur_arsip > int(max_stale_hari):
            masalah.append(f"arsip penuh terakhir ({arsip_akhir}) basi ({umur_arsip} hari > {max_stale_hari})")

    if now_u.date().isoformat() >= "2027-01-01" and skor_akhir is None:
        masalah.append("belum ada keluaran skor prospektif padahal tanggal >= 2027-01-01")

    if disk["data_dir"]["tersedia_gib"] < float(min_free_gib):
        masalah.append(
            f"ruang disk {disk['data_dir']['path']} rendah ({disk['data_dir']['tersedia_gib']} GiB < {min_free_gib} GiB)"
        )
    if "host_mnt_c" in disk and disk["host_mnt_c"]["tersedia_gib"] < float(min_free_gib):
        masalah.append(
            f"ruang disk host /mnt/c rendah ({disk['host_mnt_c']['tersedia_gib']} GiB < {min_free_gib} GiB)"
        )

    if not skip_systemctl:
        if not timers["tersedia"]:
            masalah.append(f"status timer systemctl tidak terbaca (mode={timers['mode']})")
        else:
            for u in TIMER_WAJIB:
                st = timers["units"].get(u, {}).get("ActiveState", "tidak_diketahui")
                if st != "active":
                    masalah.append(f"timer wajib {u} tidak aktif (ActiveState={st})")

    sehat = len(masalah) == 0
    return {
        "versi_skrip": VERSI_SKRIP,
        "mode_baca_saja": True,
        "waktu_cek_utc": now_u.isoformat(),
        "data_dir": str(dd),
        "status": "SEHAT" if sehat else "BERMASALAH",
        "sehat": sehat,
        "masalah": masalah,
        "peringatan": peringatan,
        "arsip_penuh": {
            "jumlah_tanggal": len(tgl_arsip_daftar),
            "tanggal_arsip_terakhir": arsip_akhir,
            "jumlah_hari_berurutan_tanpa_celah": arsip_berurutan,
            "tanggal_awal_rantai_berurutan": arsip_awal_rantai,
            "celah_run": {
                **celah_run,
                "teratasi_di_arsip_penuh": celah_run_teratasi,
                "masih_hilang_di_arsip_penuh": celah_run_masih_hilang,
            },
            "manifes": man_arsip,
        },
        "riwayat_h0": {
            "jumlah_tanggal": len(tgl_h0_daftar),
            "tanggal_awal": tgl_h0_daftar[0] if tgl_h0_daftar else None,
            "tanggal_akhir": tgl_h0_daftar[-1] if tgl_h0_daftar else None,
            "celah_riwayat_h0": celah_h0,
            "manifes": man_h0,
        },
        "skor_prospektif": {
            "jumlah_tanggal_normal": len(tgl_skor_daftar),
            "tanggal_skor_terakhir": skor_akhir,
            "jumlah_hari_berurutan_tanpa_celah": skor_berurutan,
            "tanggal_awal_rantai_berurutan": skor_awal_rantai,
            "jumlah_berkas_dihitung_ulang": len(berkas_dihitung_ulang),
            "ringkasan_meta_terakhir": _ringkas_meta_skor_terakhir(meta_skor_terakhir),
            "celah_skor": celah_skor,
            "manifes": man_skor,
        },
        "ruang_disk": disk,
        "timer": timers,
    }


def format_ringkasan_teks(lap: Mapping[str, Any]) -> str:
    """Merender laporan kesehatan menjadi teks ringkas yang mudah dibaca."""
    ap = lap["arsip_penuh"]
    rh = lap["riwayat_h0"]
    sk = lap["skor_prospektif"]
    dk = lap["ruang_disk"]
    tm = lap["timer"]

    baris = [
        f"=== CEK KESEHATAN PIPELINE KERAWANAN PROSPEKTIF (baca-saja, v{lap['versi_skrip']}) ===",
        f"Waktu cek UTC       : {lap['waktu_cek_utc']}",
        f"Direktori data      : {lap['data_dir']}",
        f"Status keseluruhan  : {lap['status']}",
        "",
        "[Arsip Penuh 0..96h]",
        f"  Tanggal terakhir  : {ap['tanggal_arsip_terakhir']} (total {ap['jumlah_tanggal']} hari)",
        f"  Berurutan s.d. akhir: {ap['jumlah_hari_berurutan_tanpa_celah']} hari (mulai {ap['tanggal_awal_rantai_berurutan']})",
        f"  celah_run.jsonl   : {ap['celah_run']['jumlah_baris']} baris ({len(ap['celah_run']['tanggal_unik'])} tgl unik; teratasi={ap['celah_run']['teratasi_di_arsip_penuh']}; masih hilang={ap['celah_run']['masih_hilang_di_arsip_penuh']})",
        f"  Manifes SHA-256   : {ap['manifes']['lulus']}/{ap['manifes']['jumlah_entri']} lulus, {ap['manifes']['gagal']} gagal, {len(ap['manifes']['berkas_tidak_di_manifes'])} di luar manifes",
        "",
        "[Riwayat h0 (0..24h)]",
        f"  Rentang tanggal   : {rh['tanggal_awal']}..{rh['tanggal_akhir']} ({rh['jumlah_tanggal']} hari)",
        f"  celah_riwayat_h0  : {rh['celah_riwayat_h0']['jumlah_baris']} baris",
        f"  Manifes SHA-256   : {rh['manifes']['lulus']}/{rh['manifes']['jumlah_entri']} lulus, {rh['manifes']['gagal']} gagal, {len(rh['manifes']['berkas_tidak_di_manifes'])} di luar manifes",
        "",
        "[Skor Prospektif]",
        f"  Tanggal terakhir  : {sk['tanggal_skor_terakhir']} (normal={sk['jumlah_tanggal_normal']} hari, berurutan={sk['jumlah_hari_berurutan_tanpa_celah']} hari, dihitung_ulang={sk['jumlah_berkas_dihitung_ulang']})",
        f"  celah_skor.jsonl  : {sk['celah_skor']['jumlah_baris']} baris",
        f"  Manifes SHA-256   : {sk['manifes']['lulus']}/{sk['manifes']['jumlah_entri']} lulus, {sk['manifes']['gagal']} gagal, {len(sk['manifes']['berkas_tidak_di_manifes'])} di luar manifes",
    ]
    rm = sk.get("ringkasan_meta_terakhir")
    if isinstance(rm, dict) and not rm.get("galat_baca_meta"):
        baris.append(
            f"  Meta terakhir     : riwayat_13h={rm['jumlah_hari_riwayat_13h']}/13 {rm['rincian_sumber_riwayat_13h']} "
            f"(bidang_ringkasan_agregat={rm['ada_bidang_ringkasan_agregat']})"
        )

    baris.extend(["", "[Ruang Disk]"])
    d0 = dk["data_dir"]
    baris.append(
        f"  data_dir          : {d0['tersedia_gib']:.2f} GiB bebas / {d0['total_gib']:.2f} GiB ({d0['persen_terpakai']:.1f}% terpakai)"
    )
    if "host_mnt_c" in dk:
        dh = dk["host_mnt_c"]
        baris.append(
            f"  host /mnt/c       : {dh['tersedia_gib']:.2f} GiB bebas / {dh['total_gib']:.2f} GiB ({dh['persen_terpakai']:.1f}% terpakai)"
        )

    baris.extend(["", f"[Status Timer (mode={tm['mode']})]"])
    if tm.get("units"):
        for u in TIMER_WAJIB + UNIT_PANTAU_TAMBAHAN:
            info = tm["units"].get(u, {})
            st = info.get("ActiveState", "tidak_ditemukan")
            nxt = info.get("NextElapseUSecRealtime", "-")
            baris.append(f"  {u:32s}: {st} (next={nxt})")
    else:
        baris.append("  (tidak ada data timer)")

    if lap["peringatan"]:
        baris.extend(["", "[Peringatan / Catatan Historis]"])
        for w in lap["peringatan"]:
            baris.append(f"  - {w}")

    if lap["masalah"]:
        baris.extend(["", "[Masalah Kesehatan]"])
        for m in lap["masalah"]:
            baris.append(f"  ! {m}")

    return "\n".join(baris)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Cek kesehatan baca-saja pipeline kerawanan prospektif v2 (exit 0 bila sehat)."
    )
    parser.add_argument("--data-dir", type=Path, default=None, help="Override UPWIND_DATA_DIR.")
    parser.add_argument("--sekarang-utc", default=None, help="Override waktu cek UTC ISO-8601 (opsional).")
    parser.add_argument("--max-stale-hari", type=int, default=2, help="Batas umur maksimum arsip penuh (default 2 hari).")
    parser.add_argument("--min-free-gib", type=float, default=10.0, help="Batas minimum ruang disk bebas GiB (default 10).")
    parser.add_argument("--skip-systemctl", action="store_true", help="Lewati panggilan systemctl.")
    parser.add_argument("--json", action="store_true", help="Cetak keluaran JSON terstruktur.")
    args = parser.parse_args(argv)

    now_u = None
    if args.sekarang_utc:
        raw = str(args.sekarang_utc).replace("Z", "+00:00")
        now_u = datetime.fromisoformat(raw)
        if now_u.tzinfo is None:
            now_u = now_u.replace(tzinfo=timezone.utc)

    lap = periksa_kesehatan_pipeline(
        data_dir=args.data_dir,
        sekarang_utc=now_u,
        max_stale_hari=int(args.max_stale_hari),
        min_free_gib=float(args.min_free_gib),
        skip_systemctl=bool(args.skip_systemctl),
    )
    if args.json:
        print(json.dumps(lap, indent=2, ensure_ascii=False))
    else:
        print(format_ringkasan_teks(lap))
    return 0 if lap["sehat"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
