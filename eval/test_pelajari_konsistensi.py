"""Tes konsistensi ringan antara kode sumber/komponen web dan docs/Pelajari.md."""

import ast
import re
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


def test_rumus_pelajari_valid_untuk_github_mathjax():
    """Memastikan rumus di docs/Pelajari.md bebas makro terlarang, blok $$ valid, dan $ inline berpasangan."""
    teks = PELAJARI_PATH.read_text(encoding="utf-8")
    lines = teks.splitlines()

    # Hapus blok kode berpagar ```...``` dan kode inline `...` sebelum memeriksa makro/dolar
    non_code_lines: list[tuple[int, str]] = []
    in_code = False
    for idx, line in enumerate(lines, 1):
        if line.strip().startswith("```"):
            in_code = not in_code
            continue
        if not in_code:
            non_code_lines.append((idx, line))

    makro_terlarang = [
        r"\\operatorname\b",
        r"\\DeclareMathOperator\b",
        r"\\newcommand\b",
        r"\\def\b",
        r"\\label\b",
        r"\\tag\b",
        r"\\mathbbm\b",
        r"\\begin\{align\*?\}",
        r"\\begin\{equation\*?\}",
        r"\\eqref\b",
        r"\\ref\b",
        r"\\qedhere\b",
    ]
    pelanggaran = []
    for ln, line in non_code_lines:
        clean = re.sub(r"`[^`\n]+`", "", line)
        for pat in makro_terlarang:
            if re.search(pat, clean):
                pelanggaran.append(f"L{ln}: {pat}")
        if re.search(r"\\hline\b", clean) and "\\begin{array}" not in clean:
            pelanggaran.append(f"L{ln}: \\hline di luar array")
    assert not pelanggaran, f"Makro/lingkungan tidak didukung GitHub MathJax ditemukan: {pelanggaran}"

    # Jumlah $$ harus genap dan tiap $$ harus berdiri sendiri di baris tanpa indentasi
    dd_lines = [(ln, line) for ln, line in non_code_lines if "$$" in re.sub(r"`[^`\n]+`", "", line)]
    assert len(dd_lines) % 2 == 0, f"Jumlah baris $$ ganjil: {len(dd_lines)}"
    for ln, line in dd_lines:
        assert line == "$$", f"Baris $$ harus berdiri sendiri tanpa indentasi/teks lain (L{ln}: {line!r})"

    # Pasangan $ inline per paragraf harus seimbang
    para: list[str] = []
    para_start = 1
    unbalanced = []

    def _cek_paragraf(p_lines: list[str], start_ln: int) -> None:
        gab = "\n".join(p_lines)
        gab = re.sub(r"`[^`\n]+`", "", gab)
        gab = re.sub(r"\$\$[\s\S]*?\$\$", "", gab)
        n_dollar = len(re.findall(r"(?<!\\)\$", gab))
        if n_dollar % 2 != 0:
            unbalanced.append((start_ln, n_dollar))

    for ln, line in non_code_lines:
        if line.strip() == "":
            if para:
                _cek_paragraf(para, para_start)
                para = []
        else:
            if not para:
                para_start = ln
            para.append(line)
    if para:
        _cek_paragraf(para, para_start)
    assert not unbalanced, f"Pasangan $ inline tidak seimbang pada paragraf: {unbalanced}"


def test_tautan_bersih_readme_dan_docs_tingkat_atas():
    """README.md dan docs/*.md tingkat atas tidak boleh memuat path lokal file:/// atau C:\\Users\\."""
    root = Path(__file__).resolve().parent.parent
    pat = re.compile(r"file:///|C:\\Users\\", re.IGNORECASE)
    target_files = [root / "README.md"] + sorted((root / "docs").glob("*.md"))
    temuan = []
    for fpath in target_files:
        for idx, line in enumerate(fpath.read_text(encoding="utf-8").splitlines(), 1):
            if pat.search(line):
                temuan.append(f"{fpath.relative_to(root)}:{idx}: {line.strip()[:100]}")
    assert not temuan, f"Ditemukan path lokal absolut pada dokumen tingkat atas: {temuan}"
