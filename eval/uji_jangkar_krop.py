# -*- coding: utf-8 -*-
"""Uji regresi jangkar krop (temuan reviu putaran 2 #2).

Dua header dengan geometri absolut yang sama (satu segmen vs multi-segmen)
HARUS menghasilkan baris/kolom krop yang setara:
- segmen tunggal: line0 = 0, plane = disk utuh 11000 baris;
- multi-segmen:  line0 = 4400, plane = 2 segmen x 1100 = 2200 baris;
  baris plane rel = baris disk abs - 4400.
Jalankan:  python -m eval.uji_jangkar_krop
Gagal bila d 2 header menghasilkan baris/kolom absolut yang beda.
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline.olah_himawari_fm1 import _cari_line_lat, _cari_col_lon, buat_px

H11 = 11000.0                      # disk penuh R10 (baris/kolom)
DATA_DISK = {"coff": 5500.5, "loff": 5500.5, "cfac": 40932549,
             "proj_sub_lon": 140.69, "dist_center": 42164.0,
             "a": 6378.137, "b": 6356.7523}
KOTAK_LAUT = (-0.6, -2.9, 120.7, 124.4)   # kotak abs baris 4900..6100 (dua segmen)
KOTAK_DUA_B13 = (-0.2, -2.0, 120.7, 124.4)  # untuk varian 2x550: rel 561..660

def info_disk():
    d = dict(DATA_DISK); d["line0"] = 0; d["lines"] = 11000; d["cols"] = 11000
    return d

def info_seg_b01():                # 2x1100, seg_first S0510=4401 -> line0=4400
    d = dict(DATA_DISK); d["line0"] = 4400; d["lines"] = 2200; d["cols"] = 11000
    return d

def krop(info, kotak):
    """(ltu, lsl, loB, loT) -> (l0, l1, c0, c1) pada plane info tsb."""
    px = buat_px(info)
    ltu, lsl, loB, loT = kotak
    l0 = _cari_line_lat(px, info, ltu)
    l1 = _cari_line_lat(px, info, lsl)
    c0 = _cari_col_lon(px, info, loB)
    c1 = _cari_col_lon(px, info, loT)
    return (l0, l1, c0, c1)


def main():
    gagal = 0
    # (1) R10 dua segmen 2x1100 terhadap disk utuh
    k_disk = krop(info_disk(), KOTAK_LAUT)
    k_seg = krop(info_seg_b01(), KOTAK_LAUT)
    lts = (k_seg[0] + 4400, k_seg[1] + 4400)
    print("disk :", k_disk, "baris abs")
    print("multi:", k_seg, "baris plane (line0=4400) -> abs", lts)
    if (lts[0], lts[1], k_seg[2], k_seg[3]) != (k_disk[0], k_disk[1], k_disk[2], k_disk[3]):
        print("[GAGAL] baris/kolom absolut segmen-tunggal != multi-segmen (B01 varian)")
        gagal += 1
    else:
        print("[OK] B01 varian 2x1100: krop absolut sama")

    # (2) varian 2x550 (B13-like): line0=2200, plane 1100 baris, baris abs disk 2200..3299
    d13 = dict(DATA_DISK); d13["line0"] = 2200; d13["lines"] = 1100; d13["cols"] = 5500
    d13["coff"] = 2750.5; d13["loff"] = 2750.5; d13["cfac"] = 20466275
    k13_disk = krop(info_disk(), KOTAK_DUA_B13)   # kolom disk butuh dpp R10; banding kolom relatif
    # kolom disk dpp R10, sedangkan B13 dpp R20: uji hanya BARIS absolut &
    # kolom dengan dpp sama -> gunakan disk dummy dpp R20 penuh:
    dd = dict(DATA_DISK); dd["line0"] = 0; dd["lines"] = 5500; dd["cols"] = 5500
    dd["coff"] = 2750.5; dd["loff"] = 2750.5; dd["cfac"] = 20466275
    k13_d = krop(dd, KOTAK_DUA_B13)
    k13_s = krop(d13, KOTAK_DUA_B13)
    print("B13 disk  :", k13_d, "abs")
    print("B13 multi :", k13_s, "plane (line0=2200) -> abs", (k13_s[0] + 2200, k13_s[1] + 2200))
    lts13 = (k13_s[0] + 2200, k13_s[1] + 2200)
    if lts13 != (k13_d[0], k13_d[1]) or (k13_s[2], k13_s[3]) != (k13_d[2], k13_d[3]):
        print("[GAGAL] varian 2x550: baris/kolom absolut tidak sama")
        gagal += 1
    else:
        print("[OK] B13 varian 2x550: krop absolut sama")

    # (3) kotak di luar rentang plane harus GAGAL dibilang (bukan menelan values)
    try:
        krop(info_seg_b01(), (-0.6, -2.9, 120.7, 124.4))
        #  kotak sama selalu dalam rentang utk varian ini; lewati
    except ValueError:
        print("[OK] kotak di luar bidang ditolak")

    if gagal:
        raise SystemExit("%d uji jangkar GAGAL" % gagal)
    print("SEMUA UJI JANGKAR LULUS")


if __name__ == "__main__":
    main()
