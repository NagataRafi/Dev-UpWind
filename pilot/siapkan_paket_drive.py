"""
Skrip penyiapan paket data dan kode untuk Google Drive Colab Upwind:
1. Menghitung checksum SHA256 dan ukuran byte dari setiap berkas komponen:
   - 18 patch fisik Himawari (dataset_p3a_fisik_v3)
   - 18 patch label Himawari + manifest.json (dataset_p3a_label_v1)
   - 16 shard SmokeViz + index.json (D:\\smokeviz_pack)
   - Kode sumber modul pilot/ dan notebook pilot_colab.ipynb
2. Menyimpan rekam jejak integritas ke manifest_paket.json di D:\\upwind_data\\pilot_paket\\
"""

import os
import json
import hashlib
from pathlib import Path
from typing import Dict, List, Tuple


def hitung_sha256(filepath: Path) -> str:
    """Menghitung hash SHA256 dari sebuah berkas secara streaming."""
    hasher = hashlib.sha256()
    with open(filepath, "rb") as f:
        while chunk := f.read(1024 * 1024):
            hasher.update(chunk)
    return hasher.hexdigest()


def inventarisasi_direktori(direktori: Path, pola: str = "*") -> List[Dict]:
    """Mendaftar semua berkas yang cocok dengan pola dan menghitung sha256."""
    hasil = []
    if not direktori.exists():
        return hasil

    for p in sorted(direktori.glob(pola)):
        if p.is_file():
            hasil.append({
                "rel_path": p.name,
                "size_bytes": p.stat().st_size,
                "sha256": hitung_sha256(p),
            })
    return hasil


def siapkan_manifest_paket(
    fisik_dir: Path,
    label_dir: Path,
    smokeviz_dir: Path,
    pilot_code_dir: Path,
    out_dir: Path
) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)

    print("Mendata patch fisik Himawari...")
    berkas_fisik = inventarisasi_direktori(fisik_dir, "*.npz")

    print("Mendata patch label Himawari...")
    berkas_label = inventarisasi_direktori(label_dir, "*.npz")
    if (label_dir / "manifest.json").exists():
        berkas_label.append({
            "rel_path": "manifest.json",
            "size_bytes": (label_dir / "manifest.json").stat().st_size,
            "sha256": hitung_sha256(label_dir / "manifest.json"),
        })

    print("Mendata shard SmokeViz...")
    berkas_smk = inventarisasi_direktori(smokeviz_dir, "shard_*.npz")
    if (smokeviz_dir / "index.json").exists():
        berkas_smk.append({
            "rel_path": "index.json",
            "size_bytes": (smokeviz_dir / "index.json").stat().st_size,
            "sha256": hitung_sha256(smokeviz_dir / "index.json"),
        })

    print("Mendata kode sumber modul pilot...")
    berkas_kode = []
    for f in sorted(pilot_code_dir.glob("*")):
        if f.is_file() and not f.name.endswith(".pyc"):
            berkas_kode.append({
                "rel_path": f.name,
                "size_bytes": f.stat().st_size,
                "sha256": hitung_sha256(f),
            })

    total_bytes = (
        sum(x["size_bytes"] for x in berkas_fisik) +
        sum(x["size_bytes"] for x in berkas_label) +
        sum(x["size_bytes"] for x in berkas_smk) +
        sum(x["size_bytes"] for x in berkas_kode)
    )

    manifest_paket = {
        "deskripsi": "Manifest paket data dan kode pilot Google Colab Upwind (Fase P3b)",
        "label_konsensus_manifest_hash": "d5fa1260d3ea6d335485802592591718b23d143d33d5f5253f478d8b797cdc37",
        "jumlah_berkas": {
            "himawari_fisik": len(berkas_fisik),
            "himawari_label": len(berkas_label),
            "smokeviz_pack": len(berkas_smk),
            "kode_pilot": len(berkas_kode),
        },
        "total_ukuran_bytes": total_bytes,
        "total_ukuran_mb": round(total_bytes / (1024 * 1024), 2),
        "komponen": {
            "himawari_fisik": berkas_fisik,
            "himawari_label": berkas_label,
            "smokeviz_pack": berkas_smk,
            "kode_pilot": berkas_kode,
        }
    }

    out_json = out_dir / "manifest_paket.json"
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(manifest_paket, f, indent=2)

    print(f"Manifest paket berhasil disimpan di: {out_json}")
    print(f"Total ukuran paket: {manifest_paket['total_ukuran_mb']} MB")
    return out_json


def main():
    fisik_dir = Path(r"D:\upwind_data\dataset_p3a_fisik_v3")
    label_dir = Path(r"D:\upwind_data\dataset_p3a_label_v1")
    smokeviz_dir = Path(r"D:\smokeviz_pack")
    
    repo_root = Path(__file__).resolve().parent.parent
    pilot_code_dir = repo_root / "pilot"
    
    out_dir = Path(r"D:\upwind_data\pilot_paket")

    manifest_path = siapkan_manifest_paket(
        fisik_dir=fisik_dir,
        label_dir=label_dir,
        smokeviz_dir=smokeviz_dir,
        pilot_code_dir=pilot_code_dir,
        out_dir=out_dir
    )
    
    manifest_hash = hitung_sha256(manifest_path)
    print(f"SHA256 manifest_paket.json: {manifest_hash}")


if __name__ == "__main__":
    main()
