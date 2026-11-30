"""Tes konsistensi ringan antara kode sumber/komponen web dan docs/Pelajari.md."""

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PELAJARI_PATH = ROOT / "docs" / "Pelajari.md"


def _kumpulkan_simbol_publik(folder: str) -> list[tuple[str, str]]:
    simbol = []
    for p in sorted((ROOT / folder).rglob("*.py")):
        if p.name.startswith("test_") or p.name.startswith("uji_"):
            continue
        tree = ast.parse(p.read_text(encoding="utf-8-sig"))
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and not node.name.startswith("_"):
                simbol.append((p.relative_to(ROOT).as_posix(), node.name))
    return simbol


def test_semua_fungsi_publik_disebut_di_pelajari():
    teks = PELAJARI_PATH.read_text(encoding="utf-8")
    hilang = []
    for folder in ("pipeline", "eval", "pilot"):
        for path_str, nama in _kumpulkan_simbol_publik(folder):
            if nama not in teks:
                hilang.append(f"{path_str}::{nama}")
    assert not hilang, f"Simbol publik berikut belum disebut di docs/Pelajari.md: {hilang}"


def test_semua_komponen_dan_fitur_dasbor_disebut_di_pelajari():
    teks = PELAJARI_PATH.read_text(encoding="utf-8")
    komponen_dir = ROOT / "web" / "src" / "components"
    komponen_hilang = [
        p.stem for p in sorted(komponen_dir.glob("*.tsx")) if p.stem not in teks
    ]
    assert not komponen_hilang, f"Komponen React belum disebut di docs/Pelajari.md: {komponen_hilang}"

    fitur_wajib = [
        "Hasil Model (data nyata, adegan historis)",
        "Rancangan Operasional (data contoh)",
        "?mode=model",
        "?mode=mock",
        "Prediksi Biner",
        "Probabilitas",
        "Label Konsensus",
        "Selisih",
        "Bandingkan",
        "Tanpa peta dasar",
        "Galeri Anotasi dan Prediksi",
        "DATA CONTOH, BUKAN DATA ASLI (FR-W10)",
    ]
    fitur_hilang = [f for f in fitur_wajib if f not in teks]
    assert not fitur_hilang, f"Fitur dasbor berikut belum disebut di docs/Pelajari.md: {fitur_hilang}"
