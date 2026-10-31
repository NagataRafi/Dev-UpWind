import os
import sys
import ctypes

def eksekusi_penghapusan():
    manifest_path = r"D:\smokeviz_manifest\hapus_float64_2026-10-31.txt"
    if not os.path.exists(manifest_path):
        raise FileNotFoundError(f"Manifest tidak ditemukan: {manifest_path}")

    base_dir = os.path.realpath(r"D:\smokeviz_sampel").lower()

    lines = []
    with open(manifest_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split("\t")
            rel_path = parts[0]
            lines.append(rel_path)

    print(f"Membaca {len(lines)} berkas dari manifest untuk dihapus...")

    deleted_count = 0
    deleted_bytes = 0

    for rel_path in lines:
        full_path = os.path.join(r"D:\smokeviz_sampel", rel_path)
        resolved = os.path.realpath(full_path).lower()

        # Keamanan 1: Harus berada di dalam D:\smokeviz_sampel
        if not resolved.startswith(base_dir):
            raise ValueError(f"Pelanggaran batas path: {full_path} resolved ke {resolved}")

        # Keamanan 2: Bukan symlink atau junction
        if os.path.islink(full_path):
            raise ValueError(f"Ditolak: path adalah symlink: {full_path}")

        # Keamanan 3: Berkas reguler saja (bukan folder)
        if not os.path.isfile(full_path):
            continue

        sz = os.path.getsize(full_path)
        os.remove(full_path)
        deleted_count += 1
        deleted_bytes += sz

    print(f"Penghapusan tuntas!")
    print(f"Total berkas terhapus: {deleted_count}")
    print(f"Total byte dibebaskan: {deleted_bytes} ({deleted_bytes / (1024**3):.2f} GiB)")

if __name__ == "__main__":
    eksekusi_penghapusan()
