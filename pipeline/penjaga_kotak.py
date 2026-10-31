# -*- coding: utf-8 -*-
"""
Penjaga geolokasi krop (temuan reviu putaran 2, temuan #2).

Proyeksi maju ditulis ulang DI MODULE INI secara independen dari jalur krop:
`pipeline.olah_himawari_fm1` (buat_px / inv_px / _cari_col_lon) TIDAK diimpor.
Rumus pemindaian CGMS HSD yang sama dipakai ulang di sini:
    u = (cos b·sin a, sin b, -cos a·cos b),  P = S + t·u,  |P| = R
    lat = asin(P_y/|P|),  lon = sublon + atan2(P_x, P_z)
"""
import math


def latlon_dari_header(info, line_abs, col):
    """(line_abs, col) indeks baris-disk & kolom (CGMS, 1-based) -> (lat, lon).

    line_abs HARUS indeks baris DISK (bukan indeks plane): untuk plane
    multi-segmen, line_abs = line0 + baris_plane, dengan
    line0 = seg_first_line(pertama) - 1.
    """
    H = float(info["dist_center"]) * 1000.0
    R = float(info["a"]) * 1000.0
    dpp = 65536.0 / float(info["cfac"])
    sublon = float(info["proj_sub_lon"])
    a_ang = math.radians((float(col) + 1.0 - float(info["coff"])) * dpp)
    b_ang = math.radians((float(info["loff"]) - float(line_abs) - 1.0) * dpp)
    ux = math.cos(b_ang) * math.sin(a_ang)
    uy = math.sin(b_ang)
    uz = -math.cos(a_ang) * math.cos(b_ang)
    Sdu = H * uz
    disc = Sdu * Sdu - (H * H - R * R)
    if disc < 0:
        return None
    t = -Sdu - math.sqrt(disc)
    px_, py_, pz_ = t * ux, t * uy, H + t * uz
    r_norm = math.sqrt(px_ * px_ + py_ * py_ + pz_ * pz_)
    lat = math.degrees(math.asin(py_ / r_norm))
    lon = sublon + math.degrees(math.atan2(px_, pz_))
    return (lat, lon)


def sudut_grid(info, box, grid_shape, kotak):
    """Sudut + pusat grid -> daftar (r, c, lat, lon, lat_harap, lon_harap).

    Petakan balik pusat piksel grid (r, c) ke posisi pusat piksel sumber
    di plane sejajar pemetaan PIL resize (pusat-ke-pusat), lalu proyeksi
    maju independen. Pemetaan: src = (r + 0.5) * n_src / n_dst - 0.5.
    info["line0"] dipakai untuk baris abs (None/0 -> segmen tunggal).
    """
    H, W = grid_shape
    ltu, lsl, loB, loT = kotak
    l0, l1, c0, c1 = box
    line0 = float(info.get("line0") or 0)
    hasil = []
    for (r, c) in ((0, 0), (0, W - 1), (H - 1, 0), (H - 1, W - 1), (H // 2, W // 2)):
        l_src = l0 + (r + 0.5) * (l1 - l0) / H - 0.5
        col_src = c0 + (c + 0.5) * (c1 - c0) / W - 0.5
        act = latlon_dari_header(info, line0 + l_src, col_src)
        lat_harap = ltu + (lsl - ltu) * (r + 0.5) / H
        lon_harap = loB + (loT - loB) * (c + 0.5) / W
        hasil.append((r, c, act, lat_harap, lon_harap))
    return hasil


def penjaga_kotak(info, box, grid_shape, kotak, ambang_deg=0.05, label=""):
    """Gagal (RuntimeError) bila ada sudut di luar kotak meta > ambang.

    box = (l0, l1, c0, c1) indeks BARIS-KOLOM RELATIVE PLANE, setengah-terbuka,
    persis keluaran potong_lalo. grid_shape = (H_target, W_target).
    kotak = (ltu, lsl, loB, loT) dalam derajat. Mengembalikan daftar delta
    maksimum (dlat, dlon) untuk log/Changelog bila lulus.
    """
    terburuk = (0.0, 0.0, None)
    for (r, c, act, lat_h, lon_h) in sudut_grid(info, box, grid_shape, kotak):
        if act is None:
            raise RuntimeError(
                "[PENJAGA_KOTAK_GAGAL] %s: sudut grid (r=%d, c=%d) jatuh di luar\n"
                "  bidang sapu (disc<0) pada proyeksi maju independen;" % (label, r, c))
        dlat = abs(act[0] - lat_h)
        dlon = abs(act[1] - lon_h)
        if dlat > terburuk[0] or dlon > terburuk[1]:
            terburuk = (dlat, dlon, (r, c, act, lat_h, lon_h))
        if dlat > ambang_deg or dlon > ambang_deg:
            raise RuntimeError(
                "[PENJAGA_KOTAK_GAGAL] %s: sudut grid (r=%d, c=%d) melenceng dari\n"
                "  kotak meta: lat %.4f (harap %.4f, d=%.4f), lon %.4f (harap %.4f, d=%.4f)\n"
                "  ambang %.3f deg. Krop kemungkinan salah jangkar kolom/baris."
                % (label, r, c, act[0], lat_h, dlat, act[1], lon_h, dlon, ambang_deg))
    return {"dlat_maks": terburuk[0], "dlon_maks": terburuk[1],
            "sudut_terburuk": terburuk[2]}


def _muat_grid_band(folder, t_str, b, kotak, grid_shape, b03_efektif="native"):
    """Muat satu band, krop (kode pipeline tetap), penjaga geometri, grid fisik.

    Meniru jalur pembuat_dataset secara BERSENDAKATA (potong_lalo ->
    penjaga_kotak -> saring_sentinel -> konversi fisik -> resize) agar
    kontennya dapat dibandingkan bit-per-bit dengan berkas npz yang disimpan.
    Proyeksi maju penjaga tetap independen (modul ini).
    """
    import os
    import re
    import numpy as np
    from PIL import Image
    from olah_himawari_fm1 import baca_hsd, tb_ir, potong_lalo

    pola = re.compile(rf"_B{b:02d}_FLDK_(R\d\d)_S\d+\.DAT\.bz2$")
    byres = {}
    for f in os.listdir(folder):
        m = pola.search(f)
        if m and f"_{t_str}_" in f:
            byres.setdefault(m.group(1), []).append(os.path.join(folder, f))
    for pref in ("R05", "R10", "R20"):
        if byres.get(pref):
            res, paths = pref, byres[pref]
            break
    else:
        raise RuntimeError("Band %02d jam %s tidak ada di %s" % (b, t_str, folder))

    infos, tiles = [], []
    for p in paths:
        i, a = baca_hsd(p)
        infos.append(i)
        tiles.append((int(i["seg_first_line"] or 0), a))
    tiles.sort(key=lambda t: t[0])
    info = dict(infos[0])
    info["line0"] = (tiles[0][0] - 1) if int(info["seg_total"] or 1) > 1 else None
    info["lines"] = sum(t[1].shape[0] for t in tiles)
    plane = tiles[0][1] if len(tiles) == 1 else np.vstack([t[1] for t in tiles])

    box, sub = potong_lalo(info, plane, *kotak)
    suhu = penjaga_kotak(info, box, grid_shape, kotak, ambang_deg=0.30,
                         label="cek-npz B%02d" % b)
    from pembuat_dataset import saring_sentinel
    sub, n_sent = saring_sentinel(info, sub)
    if b <= 4:
        rad = sub.astype(np.float32) * float(info["gain"]) + float(info["off"])
        c_prime = float(info.get("c_prime", 0.0) or 0.0)
        val = np.maximum(0.0, rad * c_prime).astype(np.float32)
    else:
        val = tb_ir(info, sub).astype(np.float32)
    H_t, W_t = grid_shape
    if b == 3 and b03_efektif == "r20_ekuivalen" and res in ("R05", "R10"):
        h2, w2 = max(1, H_t // 2), max(1, W_t // 2)
        val = np.asarray(Image.fromarray(val).resize((w2, h2), Image.Resampling.BOX), dtype=np.float32)
        grid = np.asarray(Image.fromarray(val).resize((W_t, H_t), Image.Resampling.BILINEAR), dtype=np.float32)
    else:
        mode = Image.Resampling.BOX if res == "R05" else Image.Resampling.BILINEAR
        grid = np.asarray(Image.fromarray(val).resize((W_t, H_t), mode), dtype=np.float32)
    return {"res": res, "grid": grid, "box": box, "penjaga": suhu,
            "sentinel": n_sent}


def cek_dataset(dataset_dir, scene_id, bands=(1, 13), kotak_grid=None):
    """Cek konten npz per patch terhadap peta-palanjal ulang (kode diperbaiki).

    Mengembalikan baris-baris status: patch_id, band, BENAR/SALAH,
    array_equal (equal_nan), maks |delta| pelurujen NaN, delta penjaga.
    Status BENAR berarti konten patch sama persis dengan peta-palanjal ulang
    saat ini (geolokasi krop jangkar benar pada resolusi pengecekan).
    """
    import os
    import json
    import numpy as np

    idx = json.load(open(os.path.join(dataset_dir, "dataset_index.json"), encoding="utf-8"))
    patches = [p for p in idx if p.get("scene_id") == scene_id]
    if not patches:
        raise RuntimeError("scene %s tidak ada di %s" % (scene_id, dataset_dir))
    if kotak_grid is None:
        from pembuat_dataset import KOTAK_GRID
        kotak_grid = KOTAK_GRID
    from config import DATA_ROOT
    folder = os.path.join(DATA_ROOT, patches[0]["sat"], scene_id)
    kt = patches[0]["key_time_utc"]
    b03_m = patches[0].get("b03_efektif", "native")
    grids = {}
    for b in bands:
        reg = patches[0]["region"]
        kotak = kotak_grid[reg]["bbox"]
        gshape = tuple(kotak_grid[reg]["grid_shape"])
        grids[b] = _muat_grid_band(folder, kt, b, kotak, gshape, b03_efektif=b03_m)
        print("band B%02d res=%s penjaga dlat=%.4f dlon=%.4f sentinel=%d"
              % (b, grids[b]["res"], grids[b]["penjaga"]["dlat_maks"],
                 grids[b]["penjaga"]["dlon_maks"], grids[b]["sentinel"]))
    rows = []
    for p in patches:
        npz = np.load(os.path.join(dataset_dir, p["patch_id"] + ".npz"))
        for b in bands:
            r0, r1 = p["row_slice"]
            c0, c1 = p["col_slice"]
            b_idx = {1: 0, 2: 1, 3: 2, 4: 3, 7: 4, 13: 5}[b]
            st = npz["features"][b_idx, r0:r1, c0:c1]
            rec = grids[b]["grid"][r0:r1, c0:c1]
            if st.shape != rec.shape:
                rows.append((p["patch_id"], b, "SALAH", "bentuk %s vs %s"
                             % (st.shape, rec.shape), None))
                continue
            sama = bool(np.array_equal(rec, st, equal_nan=True))
            d = np.abs(rec.astype(np.float64) - st.astype(np.float64))
            maks = float(d.max()) if sama is False else 0.0
            rows.append((p["patch_id"], b, "BENAR" if sama else "SALAH",
                         "array_equal=%s maks|d|=%s" % (sama, ("%.6g" % maks) if maks else "0.0"),
                         maks))
        npz.close()
    return rows


def _main():
    import sys
    if len(sys.argv) >= 4 and sys.argv[1] == "cek-npz":
        bands = tuple(int(x) for x in sys.argv[4:]) if len(sys.argv) > 4 else (1, 13)
        rows = cek_dataset(sys.argv[2], sys.argv[3], bands=bands)
        for (pid, b, st, ket, _) in rows:
            print("%s | B%02d | %s | %s" % (pid, b, st, ket))
        n_salah = sum(1 for r in rows if r[2] == "SALAH")
        print("%d baris; %d SALAH" % (len(rows), n_salah))
        return
    print("python -m pipeline.penjaga_kotak cek-npz <dataset_dir> <scene_id> [band..]")
    raise SystemExit(2)


if __name__ == "__main__":
    _main()
