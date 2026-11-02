"""Unit test untuk memvalidasi docs/DIAGRAM_PROSES.md.

Memastikan:
1. Setiap node dalam flowchart Mermaid memiliki tepat satu class dari {selesai, jalan, belum, blokir}.
2. Semua id panah terdefinisi sebagai node dalam diagram.
3. Baris "Terakhir diperbarui" ada dan berformat benar (YYYY-MM-DD HH:mm WIB | commit <hash>).
"""

import re
import unittest
from pathlib import Path


class TestDiagramProses(unittest.TestCase):
    """Pengujian integritas dan format docs/DIAGRAM_PROSES.md."""

    @classmethod
    def setUpClass(cls):
        # Jalur relatif terhadap direktori skrip eval/
        repo_root = Path(__file__).resolve().parent.parent
        cls.doc_path = repo_root / "docs" / "DIAGRAM_PROSES.md"
        if not cls.doc_path.exists():
            raise FileNotFoundError(f"Berkas tidak ditemukan: {cls.doc_path}")
        cls.content = cls.doc_path.read_text(encoding="utf-8")

        # Ekstrak blok Mermaid
        m = re.search(r"```mermaid\s*\n(.*?)\n```", cls.content, re.DOTALL)
        if not m:
            raise ValueError("Blok ```mermaid ... ``` tidak ditemukan di docs/DIAGRAM_PROSES.md")
        cls.mermaid_code = m.group(1)

        # Parse node, kelas, dan panah (edges)
        cls.valid_classes = {"selesai", "jalan", "belum", "blokir"}
        cls.node_classes = {}  # node_id -> list of classes
        cls.node_labels = {}   # node_id -> label
        cls.edges = []         # list of (from_id, to_id)

        lines = cls.mermaid_code.splitlines()
        for line in lines:
            line = line.strip()
            if not line or line.startswith("flowchart") or line.startswith("classDef") or line.startswith("subgraph") or line == "end":
                continue

            parts = [p.strip() for p in line.split("-->")]
            parsed_ids_in_line = []

            for p in parts:
                m_node = re.match(r'^([A-Za-z0-9_]+)(?:\["([^"]*)"\])?(?::::([A-Za-z0-9_]+))?$', p)
                if m_node:
                    nid, label, cls_name = m_node.groups()
                    parsed_ids_in_line.append(nid)
                    if nid not in cls.node_classes:
                        cls.node_classes[nid] = []
                    if cls_name:
                        cls.node_classes[nid].append(cls_name)
                    if label:
                        cls.node_labels[nid] = label
                else:
                    raise ValueError(f"Sintaks node Mermaid tidak dikenali: '{p}' pada baris: '{line}'")

            for i in range(len(parsed_ids_in_line) - 1):
                cls.edges.append((parsed_ids_in_line[i], parsed_ids_in_line[i + 1]))

    def test_berkas_dan_blok_mermaid_ada(self):
        """Memastikan berkas docs/DIAGRAM_PROSES.md dan diagram Mermaid terbaca."""
        self.assertTrue(self.doc_path.exists())
        self.assertGreater(len(self.mermaid_code), 0)
        self.assertGreater(len(self.node_classes), 0)
        self.assertGreater(len(self.edges), 0)

    def test_setiap_node_memiliki_tepat_satu_kelas_valid(self):
        """Setiap node harus memiliki tepat satu kelas dari {selesai, jalan, belum, blokir}."""
        for nid, classes in self.node_classes.items():
            self.assertEqual(
                len(classes),
                1,
                f"Node '{nid}' harus memiliki tepat 1 kelas, ditemukan: {classes}",
            )
            cls_name = classes[0]
            self.assertIn(
                cls_name,
                self.valid_classes,
                f"Kelas '{cls_name}' pada node '{nid}' tidak valid. Harus salah satu dari: {self.valid_classes}",
            )

    def test_semua_id_panah_terdefinisi(self):
        """Semua ID asal dan tujuan pada panah (-->) harus terdefinisi sebagai node."""
        for u, v in self.edges:
            self.assertIn(u, self.node_classes, f"Node asal panah '{u}' tidak terdefinisi dalam diagram.")
            self.assertIn(v, self.node_classes, f"Node tujuan panah '{v}' tidak terdefinisi dalam diagram.")

    def test_baris_terakhir_diperbarui_ada_dan_berformat_benar(self):
        """Baris 'Terakhir diperbarui' harus ada dengan tanggal WIB dan commit hash valid."""
        # Pola: Terakhir diperbarui: YYYY-MM-DD HH:mm WIB | commit <7-40 hex>
        pattern = r"^Terakhir diperbarui:\s+(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}\s+WIB)\s+\|\s+commit\s+([0-9a-fA-F]{7,40})$"
        match = re.search(pattern, self.content, re.MULTILINE)
        self.assertIsNotNone(
            match,
            "Baris 'Terakhir diperbarui: YYYY-MM-DD HH:mm WIB | commit <hash>' tidak ditemukan atau format salah.",
        )
        tanggal_wib = match.group(1)
        commit_hash = match.group(2)
        self.assertTrue(tanggal_wib.endswith("WIB"))
        self.assertGreaterEqual(len(commit_hash), 7)

    def test_definisi_classdef_lengkap(self):
        """Memastikan semua kelas status terdefinisi dalam classDef Mermaid."""
        for cls_name in self.valid_classes:
            pattern = rf"classDef\s+{cls_name}\s+"
            self.assertIsNotNone(
                re.search(pattern, self.mermaid_code),
                f"Definisi 'classDef {cls_name}' tidak ditemukan dalam diagram Mermaid.",
            )


if __name__ == "__main__":
    unittest.main()
