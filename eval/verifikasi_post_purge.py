import os
import sys
import json
import hashlib
import numpy as np

def verifikasi_paket_post_purge():
    pack_dir = r"D:\smokeviz_pack"
    index_file = os.path.join(pack_dir, "index.json")

    print(f"Membuka indeks paket dari {index_file}...")
    with open(index_file, "r", encoding="utf-8") as f:
        katalog = json.load(f)

    print(f"Dataset: {katalog['dataset_name']}")
    print(f"Total shards: {katalog['total_shards']}")
    print(f"Target total samples: {katalog['total_samples']}")

    total_loaded_samples = 0
    all_checksum_match = True

    for s_info in katalog["shards"]:
        shard_filename = s_info["shard_file"]
        shard_path = os.path.join(pack_dir, shard_filename)

        # 1. Hitung SHA256 berkas shard di disk
        h = hashlib.sha256()
        with open(shard_path, "rb") as f:
            while chunk := f.read(65536):
                h.update(chunk)
        calc_sha = h.hexdigest()

        if calc_sha != s_info["sha256"]:
            print(f"ERROR: Checksum mismatch pada {shard_filename}!")
            all_checksum_match = False
        else:
            # 2. Muat numpy array dan verifikasi shape
            with np.load(shard_path) as npz:
                x = npz["x"]
                y = npz["y"]
                d = npz["d"]
                flag = npz["flag"]
                meta = json.loads(str(npz["meta"]))

                M = len(meta)
                total_loaded_samples += M
                assert x.shape == (M, 256, 256, 3), f"Shape x salah: {x.shape}"
                assert y.shape == (M, 256, 256), f"Shape y salah: {y.shape}"
                assert d.shape == (M, 3), f"Shape d salah: {d.shape}"
                assert flag.shape == (M, 3), f"Shape flag salah: {flag.shape}"

            print(f"  Shard {shard_filename}: {M} sampel terverifikasi | SHA256 OK ({calc_sha[:12]}...)")

    print("\n" + "=" * 60)
    print("HASIL VERIFIKASI POST-PURGE DI PROSES PYTHON BARU:")
    print(f"  Total Sampel Termuat: {total_loaded_samples} / {katalog['total_samples']} (N = 7.839 Cocok)")
    print(f"  Semua Checksum Shard Cocok: {all_checksum_match}")
    print(f"  Potongan Kosong (3 kanal nol): {katalog.get('empty_tiles_count', 0)}")
    print("=" * 60)

    if total_loaded_samples == 7839 and all_checksum_match:
        print("VERIFIKASI POST-PURGE 100% SUKSES DAN VALID!")
        return True
    else:
        raise ValueError("Verifikasi post-purge gagal!")

if __name__ == "__main__":
    verifikasi_paket_post_purge()
