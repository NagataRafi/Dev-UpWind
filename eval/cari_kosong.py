import os
import sys
import json
import numpy as np

def cari_potongan_kosong():
    pack_dir = r"D:\smokeviz_pack"
    with open(os.path.join(pack_dir, "index.json"), "r") as f:
        idx = json.load(f)

    empty_tiles = []
    scan_ids_empty = set()

    for s_info in idx["shards"]:
        shard_path = os.path.join(pack_dir, s_info["shard_file"])
        with np.load(shard_path) as npz:
            x_arr = npz["x"]
            meta_list = json.loads(str(npz["meta"]))
            
            for i in range(len(meta_list)):
                tile_x = x_arr[i]
                if np.all(tile_x == 0):
                    m = meta_list[i]
                    empty_tiles.append({
                        "rel_path": m["rel_path"],
                        "scan_id": m["scan_id"],
                        "satellite": m["satellite"],
                        "start_time_utc": m["start_time_utc"],
                        "tile_id": m["tile_id"],
                        "density": m["density"]
                    })
                    scan_ids_empty.add(m["scan_id"])

    print(f"Jumlah potongan kosong (seluruh 3 kanal nol): {len(empty_tiles)} / 7839")
    print(f"Jumlah scan_id unik kosong: {len(scan_ids_empty)}")
    print("Daftar scan_id potongan kosong:")
    for sid in sorted(list(scan_ids_empty)):
        print(f"  - {sid}")
        
    print("\nRincian setiap potongan kosong:")
    for et in empty_tiles:
        print(f"  {et['rel_path']} | {et['scan_id']} | tile {et['tile_id']}")

    return empty_tiles, sorted(list(scan_ids_empty))

if __name__ == "__main__":
    cari_potongan_kosong()
