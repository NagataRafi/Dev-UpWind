"""Unit test untuk memvalidasi artefak Galeri Anotasi dan Prediksi.

Memastikan:
1. File index_galeri.json ada dan memuat 3 adegan dan 18 patch lengkap.
2. Ukuran dan resolusi berkas panel adegan (640x460) dan patch (256x256).
3. Pasangan patch-ke-adegan benar (p00-p05 untuk tiap adegan 0, 1, 2) dan tidak ada patch yang hilang.
4. Keterangan wajib dan legenda warna terdefinisi lengkap.
"""

import json
import os
import struct
from pathlib import Path

import pytest

_UPWIND_DATA_ROOT = Path(os.environ.get("UPWIND_DATA_ROOT", "D:/upwind_data"))
DIR_OUTPUT_DEFAULT = _UPWIND_DATA_ROOT / "dasbor_hasil"
DIR_GALERI = DIR_OUTPUT_DEFAULT / "galeri"


def baca_dimensi_png(path: Path) -> tuple[int, int]:
    """Membaca lebar dan tinggi dari header IHDR PNG."""
    with open(path, "rb") as f:
        header = f.read(30)
    assert header[:8] == b"\x89PNG\r\n\x1a\n", f"Bukan PNG valid: {path}"
    width, height = struct.unpack(">II", header[16:24])
    return width, height


def _muat_index_galeri_atau_skip() -> dict:
    index_path = DIR_GALERI / "index_galeri.json"
    if not index_path.exists():
        pytest.skip(f"Data lokal galeri dasbor tidak ditemukan: {index_path}")
    with open(index_path, "r", encoding="utf-8") as f:
        return json.load(f)


def test_index_galeri_ada_dan_valid():
    """Memverifikasi index_galeri.json ada dan memuat struktur wajib."""
    data = _muat_index_galeri_atau_skip()

    assert "keterangan_wajib" in data
    assert len(data["keterangan_wajib"]) >= 3
    assert any("Anotasi manual dua anotator" in k for k in data["keterangan_wajib"])
    assert any("Komposit B03/B02/B01 bukan warna alami" in k for k in data["keterangan_wajib"])
    assert any("LOEO" in k for k in data["keterangan_wajib"])
    assert any("R0" in k and "R1" in k for k in data["keterangan_wajib"])

    assert "legenda_warna" in data
    assert "pasti" in data["legenda_warna"]
    assert "ragu" in data["legenda_warna"]
    assert "luar_bingkai" in data["legenda_warna"]
    assert "prediksi" in data["legenda_warna"]
    assert "anotasi_a" in data["legenda_warna"]
    assert "anotasi_b" in data["legenda_warna"]

    assert len(data["adegan"]) == 3
    assert len(data["patches"]) == 18


def test_berkas_panel_adegan_dan_dimensi():
    """Memverifikasi setiap adegan memiliki 4 panel visual berdimensi 640x460."""
    data = _muat_index_galeri_atau_skip()

    for adg in data["adegan"]:
        sc_id = adg["scene_id"]
        fold = adg["fold"]
        assert fold in [0, 1, 2]
        assert "iou_ab" in adg
        assert adg["iou_ab"] in [0.3354, 0.4685, 0.6557]

        panels = adg["panels"]
        for p_key in ["citra_rgb", "anotasi_a", "anotasi_b", "konsensus"]:
            rel_path = panels[p_key]
            p_file = DIR_OUTPUT_DEFAULT / rel_path
            assert p_file.exists(), f"Panel adegan tidak ditemukan: {p_file}"
            w, h = baca_dimensi_png(p_file)
            assert (w, h) == (640, 460), f"Dimensi panel {p_file} harus 640x460, didapat {w}x{h}"


def test_grid_18_patch_integritas_dan_dimensi():
    """Memverifikasi 18 patch berurutan lengkap p00-p05 tanpa missing dan berdimensi 256x256."""
    data = _muat_index_galeri_atau_skip()

    patch_set = set()
    for ptch in data["patches"]:
        sc_id = ptch["scene_id"]
        fold = ptch["fold"]
        idx = ptch["patch_idx"]
        assert idx in range(6)
        patch_id = ptch["patch_id"]
        patch_set.add(patch_id)

        assert "iou_patch_str" in ptch
        panels = ptch["panels"]
        for p_key in ["citra", "konsensus", "prediksi"]:
            rel_path = panels[p_key]
            p_file = DIR_OUTPUT_DEFAULT / rel_path
            assert p_file.exists(), f"Panel patch tidak ditemukan: {p_file}"
            w, h = baca_dimensi_png(p_file)
            assert (w, h) == (256, 256), f"Dimensi patch {p_file} harus 256x256, didapat {w}x{h}"

    # Pastikan tepat 18 patch unik
    assert len(patch_set) == 18
    # Pastikan setiap adegan memiliki p00 sampai p05
    for sc in ["asap_2019-09-05", "asap_2019-09-14", "terkini_2026-10-23"]:
        for i in range(6):
            expected_id = f"patch_{sc}_kalteng_p{i:02d}"
            assert expected_id in patch_set, f"Patch {expected_id} hilang dari galeri"
