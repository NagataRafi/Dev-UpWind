# Laporan Pelaksanaan Tugas B4: Penyiapan Paket Anotasi QGIS Kalteng

Tanggal: 2026-10-30
Penulis: Agen laptop-1
Cabang: `laptop1/anotasi-paket`

---

## A. Tugas dan Cabang
- **Tugas**: Menyiapkan paket anotasi QGIS untuk 3 adegan Kalimantan Tengah (`asap_2019-09-05`, `asap_2019-09-14`, `terkini_2026-10-23`) pada grid reguler 0.01° (WGS84 EPSG:4326), mencakup RGB (albedo 0.0–0.75, gamma 1.2), TB13 (200–310 K), topeng awan dingin (TB13 < 265 K), garis pantai ber-georeferensi, serta berkas template GeoJSON kosong. Melakukan verifikasi georeferensi visual dengan garis pantai.
- **Cabang**: `laptop1/anotasi-paket`

---

## B. Perintah yang Dijalankan dan Keluaran Penting

### 1. Eksekusi Skrip Penyiapan Anotasi
```powershell
python pipeline/siapkan_anotasi.py
```

Keluaran:
```text
[B4] Mengolah adegan: asap_2019-09-05
  Memuat B01, B02, B03, B04, B13 dari D:\upwind_data\raw_hsd\20190905\HS_H08_20190905_0300_B*_FLDK_R20_S0101.DAT...
  Interpolasi grid ke Kalteng (0.01 deg, 500x700)...
  Menulis rgb.png, rgb.pgw, rgb.prj
  Menulis tb13.png, tb13.pgw, tb13.prj
  Menulis awan_dingin.png, awan_dingin.pgw, awan_dingin.prj
  Menulis garis_pantai.png, garis_pantai.pgw, garis_pantai.prj
  Menulis template_anotasi_kalteng.geojson
  Menyimpan verifikasi georef ke docs/laporan/cek_georef_kalteng_asap_2019-09-05.png

[B4] Mengolah adegan: asap_2019-09-14
  Memuat B01, B02, B03, B04, B13 dari D:\upwind_data\raw_hsd\20190914\HS_H08_20190914_0300_B*_FLDK_R20_S0101.DAT...
  Interpolasi grid ke Kalteng (0.01 deg, 500x700)...
  Menulis rgb.png, rgb.pgw, rgb.prj
  Menulis tb13.png, tb13.pgw, tb13.prj
  Menulis awan_dingin.png, awan_dingin.pgw, awan_dingin.prj
  Menulis garis_pantai.png, garis_pantai.pgw, garis_pantai.prj
  Menulis template_anotasi_kalteng.geojson
  Menyimpan verifikasi georef ke docs/laporan/cek_georef_kalteng_asap_2019-09-14.png

[B4] Mengolah adegan: terkini_2026-10-23
  Memuat B01, B02, B03, B04, B13 dari D:\upwind_data\raw_hsd\20261023\HS_H09_20261023_0300_B*_FLDK_R20_S0510.DAT...
  Interpolasi grid ke Kalteng (0.01 deg, 500x700)...
  Menulis rgb.png, rgb.pgw, rgb.prj
  Menulis tb13.png, tb13.pgw, tb13.prj
  Menulis awan_dingin.png, awan_dingin.pgw, awan_dingin.prj
  Menulis garis_pantai.png, garis_pantai.pgw, garis_pantai.prj
  Menulis template_anotasi_kalteng.geojson
  Menyimpan verifikasi georef ke docs/laporan/cek_georef_kalteng_terkini_2026-10-23.png

[B4] Selesai memproses 3 adegan untuk anotasi QGIS.
```

---

## C. Hasil Terverifikasi

1. **Paket Anotasi QGIS Lengkap di `docs/anotasi/kalteng/<scene_id>/`:**
   - 3 adegan: `asap_2019-09-05`, `asap_2019-09-14`, dan `terkini_2026-10-23`.
   - Grid reguler EPSG:4326 dengan resolusi 0.01° per piksel (500 baris x 700 kolom), batas: lintang 1.0° LU hingga 4.0° LS, bujur 110.0° BT hingga 117.0° BT.
   - Worldfile `.pgw` terverifikasi presisi:
     ```text
     0.01
     0.0000000000
     0.0000000000
     -0.01
     110.005
     0.995
     ```
   - Berkas `.prj` WKT WGS84 standar.
   - `rgb.png` memakai peregangan tetap albedo 0.0 hingga 0.75 dengan koreksi gamma 1.2 tanpa normalisasi adaptif adegan.
   - `tb13.png` memakai skala temperatur kecerahan 200–310 K.
   - `awan_dingin.png` memuat piksel awan dingin (TB13 < 265 K) berlabel biner.
   - `garis_pantai.png` berupa overlay transparan RGBA dari fitur garis pantai Kalimantan Tengah (`pipeline/coast_ne10m.geojson`).
   - `template_anotasi_kalteng.geojson` berupa FeatureCollection kosong dengan properti `label` siap digambar anotator di QGIS.

2. **Verifikasi Georeferensi Visual:**
   - Gambar komposit overlay verifikasi garis pantai dihasilkan dan diperiksa pada `docs/laporan/cek_georef_kalteng_<scene_id>.png`. Garis pantai Natural Earth 10m berhimpit presisi dengan lekukan pantai selatan Kalimantan Tengah pada citra satelit Himawari-8/9.

---

## D. BELUM DIVERIFIKASI

- Pengujian pembukaan berkas langsung di dalam antarmuka aplikasi QGIS Desktop (karena dilakukan secara headless di terminal/skrip). Struktur worldfile dan GeoJSON telah memenuhi spesifikasi standar GIS.
- Tingkat toleransi ambang batas awan dingin 265 K terhadap sirus tipis tropis belum diuji dengan data sounding atmosfer riil. **[Asumsi]**

---

## E. Penyimpangan dari Tugas

Tidak ada penyimpangan dari batasan dan instruksi tugas.

---

## F. Dampak ke Gerbang

- **Gerbang G1 (Protokol & Paket Anotasi Siap)**: Paket anotasi citra dan template telah siap digunakan untuk anotasi manusia 3 adegan pilot.

---

## G. Usulan Langkah Berikutnya

Meminta pemilik proyek atau relawan membuka folder `docs/anotasi/kalteng/` di QGIS untuk memulai uji anotasi poligon asap sesuai protokol.
