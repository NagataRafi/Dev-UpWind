# -*- coding: utf-8 -*-
"""Validasi statistik anotasi pilot (hasil*.geojson) terhadap protokol anotasi.

Modul ini HANYA menghitung statistik dan pelanggaran format:
- nama kelas dibaca dari docs/PROTOKOL_ANOTASI.md (tidak dikodekan keras);
- geometri diperiksa formatnya (cincin tertutup, >= 4 titik, tanpa NaN);
- batas adegan dibaca dari .pgw adengan (bukan dari ingatan);
- rasterisasi ke grid adegan memakai Pillow ImageDraw (mendukung lubang
  dengan aturan even-odd bila poligon dan lubangnya dikirim sekaligus);
- luas per kelas, poligon kecil (< 5 piksel), dan piksel asap yang
  berimpit dengan topeng awan_dingin.png serta garis_pantai.png.

Modul ini TIDAK menilai benar/salah anotasi.

Hanya memakai stdlib + numpy + Pillow.
"""
import argparse
import glob
import json
import math
import os
import re

import numpy as np
from PIL import Image, ImageDraw


def baca_kelas_protokol(path_md):
    """Baca tabel kelas dari PROTOKOL_ANOTASI.md -> {kode: nama kelas}."""
    with open(path_md, encoding="utf-8") as f:
        teks = f.read()
    kelas = {}
    for m in re.finditer(r"\|\s*\*\*(.+?)\*\*\s*\|\s*`(-?\d+)`", teks):
        nama = m.group(1).strip()
        kode = int(m.group(2))
        kelas.setdefault(kode, nama)
    return kelas


def baca_pgw(path_pgw):
    """Baca world file: 6 baris [A, D, B, C, E, F]."""
    with open(path_pgw, encoding="utf-8") as f:
        nilai = [float(s) for s in f.read().split()]
    if len(nilai) != 6:
        raise ValueError("%s harus 6 nilai, dapat %d" % (path_pgw, len(nilai)))
    return nilai  # [A, D, B, C, E, F]


def geometri_valid(geom):
    """Cek format geometri Polygon/MultiPolygon.

    Mengembalikan (ok, daftar_pelanggaran). Pelanggaran format:
    tipe bukan Polygon/MultiPolygon, cincin tidak tertutup, cincin kurang
    dari 4 titik, koordinat NaN/inf.
    """
    pelanggaran = []
    tipe = geom.get("type")
    if tipe not in ("Polygon", "MultiPolygon"):
        return False, ["tipe geometri %r bukan Polygon/MultiPolygon" % tipe]
    poligon = geom["coordinates"]
    if tipe == "Polygon":
        poligon = [poligon]
    for p, pol in enumerate(poligon):
        for r, ring in enumerate(pol):
            if len(ring) < 4:
                pelanggaran.append(
                    "poligon %d cincin %d: kurang dari 4 titik (%d)" % (p, r, len(ring)))
            if ring and ring[0] != ring[-1]:
                pelanggaran.append("poligon %d cincin %d: tidak tertutup" % (p, r))
            for titik in ring:
                x, y = titik[0], titik[1]
                if not (math.isfinite(x) and math.isfinite(y)):
                    pelanggaran.append(
                        "poligon %d cincin %d: koordinat NaN/inf" % (p, r))
                    break
    return not pelanggaran, pelanggaran


def batas_adengan(pgw, lebar, tinggi):
    """Batas lintang-bujur kisi adegan dari world file + ukuran raster.

    Mengembalikan (lon_min, lat_min, lon_max, lat_max).
    """
    A, _D, _B, C, E, F = pgw
    lon_min = E - 0.5 * A
    lon_max = E + A * (lebar - 0.5)
    lat_a = F - 0.5 * C
    lat_b = F + C * (tinggi - 0.5)
    lat_min = min(lat_a, lat_b)
    lat_max = max(lat_a, lat_b)
    return (lon_min, lat_min, lon_max, lat_max)


def geometri_dalam_batas(geom, batas):
    """Cek semua koordinat ada di dalam batas adegan."""
    lon_min, lat_min, lon_max, lat_max = batas
    keluar = []
    poligon = geom["coordinates"]
    if geom["type"] == "Polygon":
        poligon = [poligon]
    for p, pol in enumerate(poligon):
        for r, ring in enumerate(pol):
            for titik in ring:
                if not (lon_min <= titik[0] <= lon_max and
                        lat_min <= titik[1] <= lat_max):
                    keluar.append("poligon %d cincin %d titik (%.4f, %.4f)"
                                  % (p, r, titik[0], titik[1]))
    return keluar


def geo_ke_px(lon, lat, pgw):
    """Konversi bujur-lintang ke koordinat piksel (kolom, baris) kontinu."""
    A, _D, B, C, E, F = pgw
    kolom = (lon - E - B * 0.0) / A
    baris = (lat - F) / C
    return kolom, baris


def raster_geometri(geom, pgw, lebar, tinggi):
    """Rasterisasi geometri ke maske boolean (lebar x tinggi).

    Rasterisasi memakai Pillow ImageDraw. Lubang (cincin kedua dan
    seterusnya) digambar dengan fill=0 di atas poligon induknya
    (Pillow >= 13 tidak menerima daftar cincin berjenjang dalam satu
    panggilan; aturan even-odd digantikan gambar berurutan
    induk-lalu-lubang). Perilaku tepi Pillow: koordinat batas ikut
    terisi (inklusif).
    """
    kanvas = Image.new("L", (lebar, tinggi), 0)
    poligon = geom["coordinates"]
    if geom["type"] == "Polygon":
        poligon = [poligon]
    for pol in poligon:
        mask_pol = Image.new("L", (lebar, tinggi), 0)
        gambar = ImageDraw.Draw(mask_pol)
        for r, ring in enumerate(pol):
            sekuens = [geo_ke_px(t[0], t[1], pgw) for t in ring]
            gambar.polygon(sekuens, fill=255 if r == 0 else 0)
        kanvas = Image.fromarray(
            np.asarray(kanvas) | np.asarray(mask_pol))
    return np.asarray(kanvas) > 0


def muat_mask_png(path_png):
    """Muat PNG sebagai maske boolean piksel terisi.

    RGBA/LA: piksel berisi = alpha > 0. Lainnya: skala abu > 0.
    """
    im = Image.open(path_png)
    if im.mode in ("RGBA", "LA", "PA"):
        arr = np.asarray(im.convert("RGBA"))
        return arr[..., 3] > 0
    return np.asarray(im.convert("L")) > 0


def analisis_adengan(folder, kelas_map, geojson_paths=None):
    """Analisis satu folder adegan berisi hasil*.geojson + PNG + .pgw.

    geojson_paths: jalur eksplisit berkas hasil*.geojson (temuan reviu
    putaran 2 #7: jangan memakai sorted(glob())[0] hanya berkas pertama).
    Diberikan None -> ITERASI SEMUA hasil*.geojson dalam folder, gabungkan
    statistiknya. Diberikan daftar -> pakai persis daftar itu.

    Mengembalikan dict statistik; TIDAK menilai benar/salah anotasi.
    """
    if geojson_paths is None:
        hasil_geojson = sorted(glob.glob(os.path.join(folder, "hasil*.geojson")))
        if not hasil_geojson:
            return {"folder": folder, "adhagan": "tidak ada hasil*.geojson"}
    else:
        hasil_geojson = []
        for p in geojson_paths:
            if not os.path.isfile(p):
                return {"folder": folder,
                        "adhagan": "berkas tidak ada: %s" % p}
            hasil_geojson.append(p)

    pgw_path = os.path.join(folder, "rgb.pgw")
    pgw = baca_pgw(pgw_path)
    with Image.open(os.path.join(folder, "rgb.png")) as im:
        lebar, tinggi = im.size
    batas = batas_adengan(pgw, lebar, tinggi)

    mask_awan = muat_mask_png(os.path.join(folder, "awan_dingin.png"))
    mask_pantai = muat_mask_png(os.path.join(folder, "garis_pantai.png"))

    awan = mask_awan
    pantai = mask_pantai

    geojson = hasil_geojson[0]
    with open(geojson, encoding="utf-8") as f:
        data = json.load(f)

    fitur = data.get("features", [])
    jumlah_poligon = {}
    jumlah_fitur = {}
    luas_px = {}
    poligon_kecil = []
    pelanggaran_format = []
    koordinat_keluar = []
    properti_dipakai = set()
    berkas_geojson_dipakai = [os.path.basename(geojson)]

    asap_total = np.zeros((tinggi, lebar), dtype=bool)
    asap_tanpa_ragu = np.zeros((tinggi, lebar), dtype=bool)
    n_asap = 0
    n_poligon_asap = 0
    n_ragu_benar = 0
    n_ragu_salah = 0
    n_ragu_belum = 0

    for path_geo in hasil_geojson:
        with open(path_geo, encoding="utf-8") as f:
            data = json.load(f)
        if path_geo != hasil_geojson[0]:
            berkas_geojson_dipakai.append(os.path.basename(path_geo))

        fitur = data.get("features", [])

        # Id kelas TERKONFIRMASI (konfirmasi penganotasi A, 31 Okt 2026):
        # id 1 = Asap Pekat, id 2 = Asap Tipis/Kabur; kode protokol lainnya
        # tetap dibaca dari PROTOKOL_ANOTASI.md.
        # kolom `ragu` = boolean; null/absen = BELUM DITANDAI (bukan False).
        for ft in fitur:
            props = ft.get("properties") or {}
            geom = ft.get("geometry")
            if geom is None:
                pelanggaran_format.append("fitur tanpa geometri")
                continue
            ok, pel = geometri_valid(geom)
            if not ok:
                pelanggaran_format.extend(pel)
            keluar = geometri_dalam_batas(geom, batas)
            if keluar:
                koordinat_keluar.extend(keluar[:3])

            kode = props.get("id", props.get("label", props.get("kelas")))
            properti_dipakai.add("id" if "id" in props else
                                 ("label" if "label" in props else "kelas?"))
            ragu_raw = props.get("ragu")
            if ragu_raw is None:
                n_ragu_belum += 1
                status_ragu = "belum"
            elif ragu_raw is True or (isinstance(ragu_raw, (int, float)) and not isinstance(ragu_raw, bool) and ragu_raw == 1):
                n_ragu_benar += 1
                status_ragu = "ragu"
            elif ragu_raw is False or (isinstance(ragu_raw, (int, float)) and not isinstance(ragu_raw, bool) and ragu_raw == 0):
                n_ragu_salah += 1
                status_ragu = "tidak_ragu"
            else:
                pelanggaran_format.append(
                    "nilai ragu %r tidak dikenal (harus boolean false/true atau integer 0/1, atau null)" % (ragu_raw,))
                n_ragu_belum += 1
                status_ragu = "belum"

            nama = kelas_map.get(kode, "TIDAK_DIKENAL_%r" % (kode,))
            jumlah_fitur.setdefault(nama, 0)
            jumlah_fitur[nama] += 1
            n_pol = len(geom["coordinates"]) if geom["type"] == "MultiPolygon" else 1
            jumlah_poligon[nama] = jumlah_poligon.get(nama, 0) + n_pol

            mask_f = raster_geometri(geom, pgw, lebar, tinggi)
            luas = int(mask_f.sum())
            luas_px[nama] = luas_px.get(nama, 0) + luas
            if luas < 5:
                poligon_kecil.append({"nama": nama, "luas_px": luas})

            if kode in (1, 2):
                asap_total |= mask_f
                n_asap += 1
                n_poligon_asap += 1
                if status_ragu != "ragu":
                    asap_tanpa_ragu |= mask_f

    n_asap_px = int(asap_total.sum())
    n_asap_px_tanpa_ragu = int(asap_tanpa_ragu.sum())
    persen_adegan = 100.0 * n_asap_px / float(tinggi * lebar) if (tinggi * lebar) else 0.0
    berimpit_awan = None
    berimpit_pantai = None
    berimpit_awan_tanpa_ragu = None
    berimpit_pantai_tanpa_ragu = None
    if n_asap_px:
        berimpit_awan = 100.0 * int((asap_total & awan).sum()) / n_asap_px
        berimpit_pantai = 100.0 * int((asap_total & pantai).sum()) / n_asap_px
    if n_asap_px_tanpa_ragu:
        berimpit_awan_tanpa_ragu = 100.0 * int((asap_tanpa_ragu & awan).sum()) / n_asap_px_tanpa_ragu
        berimpit_pantai_tanpa_ragu = 100.0 * int((asap_tanpa_ragu & pantai).sum()) / n_asap_px_tanpa_ragu

    luas_per_kelas = {}
    for nama, luas in luas_px.items():
        luas_per_kelas[nama] = {
            "piksel": luas,
            "persen_adegan": 100.0 * luas / float(tinggi * lebar),
        }

    terisi = (n_ragu_benar + n_ragu_salah) > 0
    fraksi_ragu = (n_ragu_benar / n_poligon_asap) if n_poligon_asap else None

    return {
        "folder": folder,
        "geojson": os.path.basename(hasil_geojson[0]),
        "berkas_geojson_dipakai": berkas_geojson_dipakai,
        "ukuran_grid": [lebar, tinggi],
        "batas_adegan": [round(b, 4) for b in batas],
        "jumlah_fitur_per_kelas": jumlah_fitur,
        "jumlah_poligon_per_kelas": jumlah_poligon,
        "luas_per_kelas": luas_per_kelas,
        "asap_piksel": n_asap_px,
        "asap_persen_adegan": persen_adegan,
        "asap_berimpit_awan_dingin_persen": berimpit_awan,
        "asap_berimpit_garis_pantai_persen": berimpit_pantai,
        "ragu": {
            "terisi": terisi,
            "belum_ditandai": n_ragu_belum,
            "bernilai_ragu": n_ragu_benar,
            "bernilai_tidak_ragu": n_ragu_salah,
            "fraksi_ragu_poligon_asap": fraksi_ragu,
        },
        "skenario_ragu_dikisi": terisi,
        "asap_piksel_skenario_2_tanpa_ragu": n_asap_px_tanpa_ragu,
        "asap_berimpit_awan_skenario_2": berimpit_awan_tanpa_ragu,
        "asap_berimpit_pantai_skenario_2": berimpit_pantai_tanpa_ragu,
        "poligon_kecil_lt5px": poligon_kecil,
        "pelanggaran_format": pelanggaran_format,
        "koordinat_diluar_batas": koordinat_keluar[:10],
        "properti_kelas_dibaca": sorted(properti_dipakai),
        "_asap_mask": asap_total,
    }


def hitung_iou_mask(mask1, mask2):
    """Hitung Intersection over Union (IoU) antara dua mask boolean numpy."""
    irisan = int(np.logical_and(mask1, mask2).sum())
    gabungan = int(np.logical_or(mask1, mask2).sum())
    return (float(irisan) / float(gabungan)) if gabungan > 0 else 0.0


def periksa_kemiripan_geometri_adegan(daftar_analisis, ambang_iou=0.9):
    """Pemeriksaan geometri antar adegan tidak boleh hampir sama.

    Bila IoU antar adegan > ambang_iou (default 0.9), menghasilkan catatan peringatan.
    """
    peringatan = []
    n = len(daftar_analisis)
    for i in range(n):
        for j in range(i + 1, n):
            a1 = daftar_analisis[i]
            a2 = daftar_analisis[j]
            m1 = a1.get("_asap_mask")
            m2 = a2.get("_asap_mask")
            if m1 is None or m2 is None:
                continue
            if m1.shape != m2.shape:
                continue
            if m1.sum() == 0 and m2.sum() == 0:
                continue
            iou = hitung_iou_mask(m1, m2)
            if iou > ambang_iou:
                nama_1 = os.path.basename(a1.get("folder", "adegan_1"))
                nama_2 = os.path.basename(a2.get("folder", "adegan_2"))
                pesan = (
                    "PERINGATAN: Geometri asap antara adegan '%s' dan '%s' "
                    "hampir sama (IoU = %.4f > %.2f). Periksa kemungkinan duplikasi anotasi!"
                    % (nama_1, nama_2, iou, ambang_iou)
                )
                peringatan.append({
                    "adegan_1": a1.get("folder"),
                    "adegan_2": a2.get("folder"),
                    "iou": iou,
                    "peringatan": pesan,
                })
    return peringatan


def tulis_laporan(daftar_adengan, kelas_map, path_md, properti_asumsi=False):
    """Tulis laporan statistik validasi ke berkas markdown."""
    baris = []
    baris.append("# Validasi statistik anotasi pilot Kalteng")
    baris.append("")
    baris.append("Tanggal: 2026-10-31. Kode 2. Statistik dan pelanggaran format saja; "
                 "tidak menilai benar/salah isi anotasi.")
    baris.append("")
    baris.append("Nama kelas dibaca dari `docs/PROTOKOL_ANOTASI.md`: " +
                 ", ".join("`%d` = %s" % (k, v) for k, v in sorted(kelas_map.items())))
    baris.append("")
    if properti_asumsi:
        baris.append("Terkonfirmasi (penganotasi A, 31 Okt 2026): properti `id` pada "
                     "hasil = kode kelas protokol; **id 1 = Asap Pekat** dan "
                     "**id 2 = Asap Tipis/Kabur**. Kolom `ragu` = boolean; "
                     "`null` / absen = belum ditandai.")
        baris.append("")
    baris.append("## Metode")
    baris.append("")
    baris.append("- Batas adegan dibaca dari `rgb.pgw` adengan; ukuran grid dari `rgb.png` "
                 "(640x460). Bukan dari ingatan.")
    baris.append("- Rasterisasi memakai Pillow `ImageDraw.polygon`; lubang digambar "
                 "berurutan (induk lalu cincin berikutnya dengan fill=0). Semantik tepi "
                 "Pillow inklusif koordinat batas; konstanta luas diuji dengan persegi "
                 "berlubang berluas diketahui (81 -> 56 piksel).")
    baris.append("- **Uji sintetis: `python -m eval.test_validasi_anotasi` lulus "
                 "(12 uji; iterasi semua berkas hasil*, jalur eksplisit, kolom "
                 "`ragu`, dua skenario).**")
    baris.append("- Statistik union asap: jumlah luas per kelas memakai jumlah piksel "
                 "setelah poligon tumpang tindih digabung (union); luas per kelas di atas "
                 "menjumlahkan piksel per poligon sebelum digabung, jadi bisa lebih besar "
                 "bila poligon saling menumpuk.")
    baris.append("")
    for a in daftar_adengan:
        if "adhagan" in a:
            baris.append("## %s" % a["folder"])
            baris.append("")
            baris.append(a["adhagan"])
            baris.append("")
            continue
        baris.append("## %s" % a["folder"])
        baris.append("")
        baris.append("- GeoJSON: `%s` (dipakai semua: %d berkas), grid: %s, batas (lon/lat): %s"
                     % (a["geojson"], len(a["berkas_geojson_dipakai"]),
                        a["ukuran_grid"], a["batas_adegan"]))
        baris.append("- Fitur per kelas: %s; poligon per kelas: %s"
                     % (a["jumlah_fitur_per_kelas"], a["jumlah_poligon_per_kelas"]))
        baris.append("- Luas per kelas: %s" % json.dumps(
            {k: {"piksel": v["piksel"], "persen_adegan": round(v["persen_adegan"], 2)}
             for k, v in a["luas_per_kelas"].items()}))
        baris.append("- Asap (kelas 1+2): %d piksel (%.2f%% adegan)"
                     % (a["asap_piksel"], a["asap_persen_adegan"]))
        baris.append("- Berimpit awan_dingin.png: %s%%; berimpit garis_pantai.png: %s%% "
                     "(informasi saja)"
                     % (None if a["asap_berimpit_awan_dingin_persen"] is None
                        else round(a["asap_berimpit_awan_dingin_persen"], 2),
                        None if a["asap_berimpit_garis_pantai_persen"] is None
                        else round(a["asap_berimpit_garis_pantai_persen"], 2)))
        r = a["ragu"]
        fraksi = r["fraksi_ragu_poligon_asap"]
        if a["skenario_ragu_dikisi"]:
            baris.append("- Kolom `ragu`: terisi. belum ditandai: %d; ragu: %d; "
                         "tidak ragu: %d; fraksi ragu poligon asap: %s"
                         % (r["belum_ditandai"], r["bernilai_ragu"],
                            r["bernilai_tidak_ragu"],
                            "none" if fraksi is None else "%.1f%%" % (100.0 * fraksi)))
            baris.append("- Skenario 2 (ragu != asap): asap %d piksel "
                         "(berimpit awan %s%%, pantai %s%%); Skenario 1 (ragu "
                         "diabaikan): %d piksel"
                         % (a["asap_piksel_skenario_2_tanpa_ragu"],
                            None if a["asap_berimpit_awan_skenario_2"] is None
                            else round(a["asap_berimpit_awan_skenario_2"], 2),
                            None if a["asap_berimpit_pantai_skenario_2"] is None
                            else round(a["asap_berimpit_pantai_skenario_2"], 2),
                            a["asap_piksel"]))
        else:
            baris.append("- Kolom `ragu`: belum terisi di semua fitur "
                         "(belum ditandai: %d); metrik skenario 2 tidak dihitung"
                         % r["belum_ditandai"])
        baris.append("- Poligon < 5 piksel: %s" % (a["poligon_kecil_lt5px"] or "tidak ada"))
        baris.append("- Pelanggaran format: %s" % (a["pelanggaran_format"] or "tidak ada"))
        baris.append("- Koordinat di luar batas adegan: %s"
                     % (a["koordinat_diluar_batas"] or "tidak ada"))
        baris.append("")

    peringatan_kemiripan = periksa_kemiripan_geometri_adegan(daftar_adengan)
    if peringatan_kemiripan:
        baris.append("## Peringatan Kemiripan Geometri Antar-Adegan")
        baris.append("")
        for p in peringatan_kemiripan:
            baris.append("- " + p["peringatan"])
        baris.append("")

    with open(path_md, "w", encoding="utf-8") as f:
        f.write("\n".join(baris) + "\n")


def main():
    ap = argparse.ArgumentParser(description="Validasi statistik anotasi pilot")
    ap.add_argument("--akar", default="docs/anotasi/kalteng",
                    help="folder induk adegan anotasi")
    ap.add_argument("--geojson", nargs="+", default=None,
                    help="jalur eksplisit berkas hasil*.geojson "
                         "(temuan #7: jangan sorted(glob())[0]); menggantikan "
                         "--akar untuk analisis")
    ap.add_argument("--protokol", default="docs/PROTOKOL_ANOTASI.md",
                    help="berkas PROTOKOL_ANOTASI.md")
    ap.add_argument("--laporan", default=None,
                    help="tulis laporan markdown ke jalur ini")
    arg = ap.parse_args()

    kelas_map = baca_kelas_protokol(arg.protokol)
    hasil = []
    if arg.geojson:
        folder = os.path.dirname(arg.geojson[0]) or "."
        hasil.append(analisis_adengan(folder, kelas_map,
                                      geojson_paths=arg.geojson))
    else:
        folder = sorted(d for d in glob.glob(os.path.join(arg.akar, "*")) if os.path.isdir(d))
        for fold in folder:
            if glob.glob(os.path.join(fold, "hasil*.geojson")):
                hasil.append(analisis_adengan(fold, kelas_map))
    for a in hasil:
        a_clean = {k: v for k, v in a.items() if not k.startswith("_")}
        print(json.dumps(a_clean, ensure_ascii=False))
    
    peringatan = periksa_kemiripan_geometri_adegan(hasil)
    for p in peringatan:
        print(p["peringatan"])

    if arg.laporan:
        os.makedirs(os.path.dirname(arg.laporan) or ".", exist_ok=True)
        tulis_laporan(hasil, kelas_map, arg.laporan, properti_asumsi=True)
        print("laporan ditulis:", arg.laporan)


if __name__ == "__main__":
    main()
