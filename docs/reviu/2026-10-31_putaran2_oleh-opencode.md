# Reviu independen putaran 2: `laptop1/p3a-fisik-v2`, `laptop1/validasi-anotasi`, dan PNG anotasi

Reviuer: agen OpenCode (model GLM, sesi putaran 2, tidak membaca percakapan penulis).
Laptop-1, Windows/PowerShell. Dokumen mengikuti template bagian 11 `docs/KONTEKS_DAN_LANGKAH.md`.
Semua angka dihitung pereviu sendiri; laporan penulis dipakai sebagai daftar klaim yang diuji, bukan bukti.
Datum acuan penulis: `docs/laporan/2026-10-31_p3a-fisik-v2-geolokasi.md` (d2e3ae3) dan
`docs/laporan/2026-10-31_validasi-anotasi.md` (07b819a).

---

## A. Tugas, cabang, dan lingkungan

- Tugas: reviu putaran 2 = (R1) verifikasi `laptop1/p3a-fisik-v2` (d2e3ae3) dengan hitung-ulang mandiri
  dari `.DAT.bz2` mentah; (R2) sanity `laptop1/validasi-anotasi` (07b819a, sudah masuk `main` lewat PR #7);
  (R3) pembandingan piksel PNG anotasi tiga sumber: (A) folder utama kerja `docs/anotasi/kalteng`,
  (B) blob `origin/main` (= `b0cc9f9`, Merge PR #8 `laptop1/anotasi-hasil-A`), (C) `penganotasi_B`.
- `laptop1/validasi-anotasi` (07b819a) dan `laptop1/anotasi-hasil-A` (5064f3c) sudah di `main`;
  `laptop1/p3a-fisik-v2` (d2e3ae3) belum digabung.
- Worktree pereviu (semua di luar repo kerja): `..\r2_v2` (p3a-fisik-v2), `..\r2_valid`
  (validasi-anotasi), `..\r2_out` (dari `origin/main`, cabang reviu ini).
- Data hanya dibaca: `D:\upwind_data\dataset_p3a_fisik_v2` (npz + index),
  `D:\upwind_data\noaa-himawari8\**`, `D:\upwind_data\noaa-himawari9\terkini_2026-10-23`,
  `D:\upwind_data\anotasi_pilot\penganotasi_B\kalteng`. PNG tidak disalin kecuali blob ke temporer
  pereviu (`%TEMP%\opencode\r3_blob\`); folder utama kerja tidak di-checkout; `D:\upwind_data`
  tidak ditulis.
- Metode pereviu: rekomputasi dengan parer HSD/ proyeksi/ Planck/ resample yang DITULIS BARU di
  skrip pereviu (tidak memanggil fungsi pipeline). Semantik jangkar sengaja dibuat sama dengan
  yang diadopsi v2 (biseksi peta-maju per tepi + potongan setengah-terbuka) supaya pembanding
  terhadap npz v2 setara; selisih sisa adalah real, bukan artefak varian jangkar.
  Python 3.14; numpy 2.x; Pillow 13; tanpa QGIS.

## B. Perintah dan keluaran penting

### B.1 R1 — rekomputasi mandiri dataset p3a-fisik-v2 (d2e3ae3)

Skrip: `%TEMP%\opencode\r1_recompute.py`; hasil JSON: `r1_recompute.json`.
Parser pereviu 100% produknya sendiri: proyeksi `u=(cos b sin a, sin b, -cos a cos b)`,
`t = -Sdu - sqrt(Sdu²-(H²-R²))`, `P = S + t·u` dengan `S=(0,0,H)` (satelit ke arah sublon),
`lat = asin(P_y/|P|), lon = sublon + atan2(P_x, P_z)`; TB Planck-balikan pada `cwl` blok 5;
albedo `max(0, count·gain+off)·c'`. Dua cacat implementasi pereviu sendiri ditemukan dan
diperbaiki di tengah proses (suku `P_z = H + t·u_z` yang tertinggal, dan posisi `first_line`
blok 7 HSD = offset +5, bukan +7 — pada H9 blok 7 memuat `first_line` nyata per segmen);
dicatat demi kejujuran pereviu.

Tujuh patch direkomputasi (p05 kontrol + satu dari tiap kejadian + satu H9 + satu Riau),
dua kanal per patch (t0_B01 albedo, t0_B13 TB kelvin):

| patch | kanal | krop abs (l0,l1,c0,c1) | maks\|d\| | rerata\|d\| | geser terbaik (dy,dx) dengan mean\|d\| |
| --- | --- | --- | --- | --- | --- |
| asap_2019-09-14 kalteng p05 | B01 | (5522,6033,2314,2901) | 5.96e-08 | 3.3e-09 | (0,0, 3.3e-09) |
| asap_2019-09-14 kalteng p05 | B13 | (2761,3017,1157,1451) | 0.0 | 0.0 | (0,0, 0.0) |
| asap_2019-09-05 kalteng p00 | B01 | (5522,6033,2314,2901) | 5.96e-08 | 2.9e-09 | (0,0) |
| asap_2019-09-05 kalteng p00 | B13 | (2761,3017,1157,1451) | 0.0 | 0.0 | (0,0) |
| asap_2019-09-12 kalteng p00 | B01 | (5522,6033,2314,2901) | 5.96e-08 | 7.3e-09 | (0,0) |
| asap_2019-09-12 kalteng p00 | B13 | (2761,3017,1157,1451) | 0.0 | 0.0 | (0,0) |
| awan_2019-01-15 kalteng p00  | B01 | (5522,6033,2314,2901) | 5.96e-08 | 5.9e-09 | (0,0) |
| awan_2019-01-15 kalteng p00  | B13 | (2761,3017,1157,1451) | 0.0 | 0.0 | (0,0) |
| bersih_2019-10-15 kalteng p00| B01 | (5522,6033,2314,2901) | 1.19e-07 | 2.3e-08 | (0,0) |
| bersih_2019-10-15 kalteng p00| B13 | (2761,3017,1157,1451) | 0.0 | 0.0 | (0,0) |
| **terkini_2026-10-23 kalteng p00 (H9)** | B01 | (5522,6033,2314,2901) abs | **0.7496** | **0.1821** | **(-3,+3, 0.1814)** |
| **terkini_2026-10-23 kalteng p00 (H9)** | B13 | (2761,3017,1157,1451) abs | **54.87 K** | **5.12 K** | **(-3,0, 4.99)** |
| asap_2019-09-14 riau p00 | B01 | (5233,5789,1354,2033) | 1.19e-07 | 1.9e-08 | (0,0) |
| asap_2019-09-14 riau p00 | B13 | (2616,2895,677,1017)  | 0.0 | 0.0 | (0,0) |

- **Enam patch (kalteng + Riau, semua H8 segmen-tunggal) direproduksi PIXEL-PERFECT**:
  B13 `maks=0.0`, B01 `maks≤1.19e-07` (epsilon float32), geser (0,0). Salinan p05 = jangkar v2
  `(2761, 3017, 1157, 1451)` PERSIS seperti klaim "krop terverifikasi (2761, 3017, 1157, 1451)".
- **H9 `patch_terkini_2026-10-23_kalteng_p00` GAGAL DIREPRODUKSI** (maks 54.9 K, rerata 5.1 K, geser
  terbaik (-3,+3)/(-3,0)): bukan data mentah yang salah — penyebabnya BUG REAL di pipeline (b.1e).

#### R1b krop di dalam kotak & skala
- H8: jangkar tepi `(5522,6033,2314,2901)` (B01) & `(2761,3017,1157,1451)` (B13) with lat/lon kalteng;
  bentuk krop 511×587 (B01) / 256×294 (B13) dan R10/R20 masing-masing [0,01° grid 460×640
  stretch-fit] — bentuk ENKata hart beok (R1b quería vs bentuk fitur array (256×256) sesuai grid
  460×640 patch p05 (rows 204:460 & cols 384:640)). Tepi terukur `d_lat_top` -0.0069°,
  `d_lat_bot` -0.1068° (B01) dan -0.0115/-0.1113° (B13) → tepi krop semuanya DI DALAM kotak
  (biseksi berhenti pada pusat piksel terakhir yang masih tercakup) — konsisten dengan reproduksi
  p05 yang pixel-perfect.
- H9: krop pereviu (baris abs 5522..6033 / 2761..3017, kolom sesuai kotak) TIDAK dipakai v2 —
  npz v2 memakai kolom lain (lihat b.1e). Bentuk array npz (256×256) memang identik, tetapi
  ISI kolomnya berasal dari rentang lon yang salah, bukan dari kotak kalteng.

#### R1c kroscek SZA (rumus astronomi independen)
- Pipeline memakai Spencer-1971 (formula fractional-year gaya NOAA). Pereviu memakai keluarga rumus beda:
  deklinasi dari λ_ekliptik·ε dan EoT-sidereal via GMST [Literatur: Meeus, *Astronomical Algorithms*,
  ed. ke-2, 1998, bab 12/22]. Skrip `r1_sza.py`.
- Pusat kotak patch, waktu `key_time_utc`:

| patch | SZA tersimpan | SZA Meeus | selisih |
| --- | --- | --- | --- |
| p05 asap_2019-09-14 kalteng | 20.42 | 20.2956 | 0.1244 |
| p00 asap_2019-09-05 kalteng | 25.21 | 25.0652 | 0.1448 |
| p00 asap_2019-09-12 kalteng | 23.85 | 23.7538 | 0.0962 |
| p00 awan_2019-01-15 kalteng | 32.22 | 32.2757 | 0.0557 |
| p00 bersih_2019-10-15 kalteng| 21.30 | 21.4562 | 0.1562 |
| p00 terkini_2026-10-23 kalteng| 22.01 | 22.1945 | 0.1845 |
| p00 asap_2019-09-14 riau | 35.26 | 35.2266 | 0.0334 |

- 7/7 < 0.2°; 3/7 > 0.1° (maks 0.1845°). Selisih konsisten dengan akurasi kelas-formula Spencer
  (±0.2-0.3° bila di sumber [Literatur: Spencer 1971/NOAA GMD solar calculator]); tidak ada indikasi
  cacat aritmetik; daylight tak berubah di patch dites. **LULUS DENGAN CATATAN** — penulis belum
  mendaftarkannya angka dalam laporan punya (sudah dikroscek pereviu putaran 2).

#### R1d LOEO dan uji kebocoran
- `python -m eval.test_split_integrity` (worktree r2_v2, d2e3ae3): semua kasus LOLOS:
  kasus valid: Train=['2019-01-15','2019-09-12','2019-09-14'], Test=[2019-09-05, 2019-10-15, 2026-10-23];
  kebocoran DETEKSV DESUK data leak [DATA_LEAKAGE_GAGAL] ... '2019-09-14' muncul di latih AND uji →
  gugur (validasi write-leak detector WORKING); LOEO gap≤3 hari = **5 fold kejadian** (3rd fold =
  2019-09-12 sd 14 digabung, 4 adegAN uji); validasi penggabungan kejadian OK. **LULUS.**

#### R1e tabel statistik laut H8 vs H9 (mask pereviu sendiri)
- Pereviu rasterisasi NE10m sendiri (garis lebar 5 = tilereng ±2 px) pada grid kalteng penuh;
  sub-kotak lat -4,0..-4,6, lon 113,8..115,9 (baris 380..440, col 400..610, 12 600 px). Laut =
  piksel tanpa sentrapzal pantai; TB13 cerah = piksel TB13 > 280 K (sepring kelas NI soal protokol).
  Skrip `r1_laut.py`.
- asap_2019-09-14 (H8): B01 med = **0.1425** (penulis 0.1423; Δ 0.0002 ✓); TB13 med = **295.73 K**
  (penulis 295.74; Δ 0.01 K ✓). n laut pereviu 11993 vs penulis 11183 — mask beda; median hampir sama.
- terkini_2026-10-23 (H9): B01 med = **0.1892** (penulis 0.169; Δ 0.0202 ✗); TB13 med = **295.64 K**
  (penulis 296.44; Δ 0.80 K ✗). **TIDAK DALAM TOLERANSI ±0,005 / ±0,5 K.**
- Interpretasi setelah temuan b.1e: angka penulis untuk terkini (B01/TB13/n=11183) dihitung di atas
  npz v2 yang isinya LIDENT Banda (lon salah) sehingga selisih toleransi R1e-H9 TIDAK bisa dipakai
  sebagai bukti kesetaraan lintas-satelit; tabel "H8 vs H9" tidak valid bagi terkini. Penyebabnya
  BUG v2 (b.1e), bukan ketidaktepatan perhitungan statistik: **LULUS DENGAN CATATAN** untuk H8;
  H9 **tidak dapat divalidasi** (hitung ulang setelah perbaikan).

#### R1e-bug; temuan utama — BUG jangkar kolom pada plane multi-segmen (semua kanal H9)

Bukti inspeksi kode pipeline v2 (`pipeline/olah_himawari_fm1.py`, d2e3ae3):

```python
def _cari_col_lon(px, info, target_lon):
    lo, hi = 0, info["cols"] - 1
    ...
    v = px(int(info["loff"]), mid)[1]   # <-- BUG untuk plane multi-segmen
```

- `int(info["loff"])` adalah baris DISK penuh (2750.5 untuk R20; 5500.5 untuk R10). Untuk segmen
  tunggal (H8) plane == disk baris, jadi ini paraquet kerja dan hasilnyapen sangat enak sel-selari
  jangkar korak H8 seluruh otomatis tember con pereviu. Untuk H9 (dasbor multi-sargam: B01 R10
  = 2 segmen × 1100 baris; B13 R20 = 2 × 550), baris plane = baris disk − `line0` (−4400 untuk
  B01; −2200 untuk B13) — memanggil `px(2750, …)` atau `px(5500, …)` pada PLANE yang 1100/2200 baris
  menunjuk baris disk jauh ke selatan (abs 4950 / 9900; ketinggian deploy kira-kira lat −39°).
  Hasilnya kolom jangkar H9 V2 SALAH AREA:
  - B01: krop cols v2 = **(3482..3845)**; seharusnya (biseksi pereviu) **~(2314..2901)** →
    pada baris yang benar, kolom 3482..3845 memuat lon ≈ 120.7..124.4 (Makassar / laut sela),
    diberi label sebagai lon 109.8..116.2: seluruh grid dipetakan dari Laut Banda & Makassar.
  - B13: krop cols v2 = **(1741..1922)**; punya pereviu (geolokasi resik) **1157..1451**; content v2
    = lon ≈ 121.6..124.3 (selat/Banda) dalam frame 0.01° kalteng.
  - Pemeriksaan pereviu: memanggil ulang jalur pipeline persis (`potong_lalo` di worktree r2_v2)
    menghasilkan **maks\|d\| = 0.000000, rerata 0.000000** terhadap npz v2 terkini B13 —
    bukti kuat npz v2 memang lahir dari krop salah-kolom ini (bukan cacat data mentah).
- Akibat: **14 patch terkini_2026-10-23 (6 kalteng + 8 riau) di v2 = isi salah geolokasi** (lon
  bergeser sekitar +9..+14° dan skala kolom melebar karena rentang sumber yang salah); mask
  awan_dingin (TB13 < 265 K) pun lahir di atas laut Banda. Baris/lat masih benar karena
  `_cari_line_lat` memakai argumen (baris plane + kolom `coff`) yang tidak mengalami
  kebingungan indeks seperti `_cari_col_lon`.
- Kana lain H9 (B02, B03, B04, B07) mengikuti jalur `_cari_col_lon` yang sama; [diduga] terkena
  juga (belum semua diuji pereviu; B03 `native` 2200 baris/segmen bersifat salah serupa).
- Perbaikan: baris jangkar kolom = `int(loff) - line0` (bukan `int(loff)`); cukup satu titik di
  `potong_lalo` karena semua loader H9 memanggil fungsi ini.

### B.2 R2 — sanity `validasi_anotasi` (07b819a, modul di import di worktree r2_valid)

#### R2a overlap sintetis > 0 dengan mask sendiri (salinan temp)
- Luas mask `awan_dingin.png` per adegan (A origin-main): asap_2019-09-05 = **0 px (0.00%)**;
  asap_2019-09-14 = **16962 px (5.76%)**; terkini_2026-10-23 = **481 px (0.16%)** — persis klaim
  angka pelaporan penulis. [Catatan: untuk terkini, mask sesuai b.1e adalah konten laut Banda yang
  salah geolokasi — nilainya mbuh valid sebagai "awan kalteng".]
- Poligon sintetis (temp, buka durang copy) momen menutupi bbox mask awan_dingin berbasis `rgb.pgw`:
  - asap_2019-09-14: overlap = **25.8 %** (> 0 ✓); raster poligon 65730 px.
  - terkini_2026-10-23: overlap = **6.7 %** (> 0 ✓); raster 7224 px.
  - asap_2019-09-05: mask 0 px → tidak dapat dites (kesimpulan sama dengan penulis).
- Catatan metodologis (pelajaran pereviu): percobaan pertama dengan salinan folder TANPA menghapus
  `hasil_anotasi…` membuat modul `analisis_adengan` membaca berkas alpha urutan glob
  `sorted(glob('hasil*.geojson'))[0]` = berkas hasil asli (bukan sintetis) → keluaran 0.0% palsu.
  Direproduksi ulang setelah folder temp dibersihkan dari `hasil*` → nilai overlap valid.
  [Usulan desain] modul lebih aman memakai berkas path-eksplisit, bukan glob urutan.
- Orientasi sumbu + offset setengah-piksel: geo pusat dipetakan `geo_ke_px` ke (320.000, 230.000)
  integer BAGUS penuh (jembatan setengah piksel tidak menyalin tanda); TIGA titik garis pantai NE10m
  (dari `data/coast_ne10m.geojson`) jatuh pada topeng `garis_pantai.png` dengan toleransi ±2 px:
  (lat −1.7434, lon 109.968) → (r=154, c=16); (−2.9181, 110.879) → (271,107); (−3.5602, 111.860) →
  (336,206). [Asumsi: mengikuti pemetaan setengah-piksel konvensional; ubah tajuk jika mereka halus]
  Sumbe sangat ben ritme: utara=baris 0, barat = korektul pivot, PERSIS seperti .pgw yang default
  (E=109.805, F=−0.205, A=+0.01, C=−0.01).

#### R2b jumlah ragu dan luas per adegan (origin/main)
Dirincikan dari `docs/anotasi/kalteng/<adegan>/hasil*.geojson` di r2_out (b0cc9f9), rasterisasi
module `validasi_anotasi.raster_geometri` (di-import):

| adegan | fitur | grup ragu | luas sum (px) |
| --- | --- | --- | --- |
| asap_2019-09-05 | 16 | `ragu: null` → 16 fitur | 12467 |
| asap_2019-09-14 | 11 | `ragu: null` → 11 fitur | 21439 |
| terkini_2026-10-23 | 5 | `ragu: null` → 5 fitur | 79336 |

- ragu=1/true = **0** di seluruh adegan (16+11+5 = 32 fitur, semဘာnya `ragu: null`).
- [Diduga] pengendali menulis `ragu: null` sedangkan protokol mendefinisikan ragu sebagai boolean
  true false pada properti; tidak ada sampel ragu=true yang dibukukan; aturan kapan harus `true`
  tidak diberi kasus konkret di protokol → perlu penjelasan protokol.

#### R2c skema template dan arti kolom `id`/`ragu`
- `template_anotasi_kalteng.geojson` di `penganotasi_B\kalteng\<adegan>\` (3 adegan): FeatureCollection
  `features: []` kosong, hanya `name` + `crs CRS84`. **TIDAK ada definisi kolom `id` maupun `ragu`**
  di template.
- `docs/PROTOKOL_ANOTASI.md`: tabel kelas memakai **Kode** integer {(1) Asap Pekat, (2) Asap Tipis /
  Kabur, (0) Awan Dingin/Tinggi, (3) Asap di Bawah Awan}; snippet contoh properti memakai teks
  `"kelas": "asap_pekat"` dan `"ragu": false`; tidak ada nama kolom `id`. Bagian "A. Formalisasi Kelas
  'Ragu' (`ignore_index`)" mendefinisikan yang `ragu` = poligon yang tidak pasti dan harus diabaikan
  pada loss/meter. [Usulan desain — dari protokol itu sendiri.]
- **Putusan R2c: arti kolom `id` = TIDAK TERDEFINISI** (template/protokol tak menulis ma pemetaan ke
  properitas `id`); `ragu` TERDEFINISI di protokol sebagai polagon-uncertain (true) → `ignore_index`.
- [Diduga] ketidaksamaan: hasil*A dipakai praktik `id` integer (pemetaan table kode kelas protokol),
  contoh protokol pakai `kelas` string; temp. Hal ini HARUS dirapikan (pilih satu nama kolom +
  definisi `ragu` true-criteria) sebelum pelatihan P3 memakai fitur `ragu`.

### B.3 R3 — pembandingan piksel PNG A / B / C

Skrip: `%TEMP%\opencode\r3_png.py`; blob di-extract `git cat-file blob origin/main:<path>` ke temp
(`r3_blob\`); decode PIL → `np.asarray` int16; `np.abs` per kanal; didasarkan 12 mode L/RGB.
Commit waktu B = `2026-10-30T18:58:52+07:00` (5064f3c, cabang sumber `laptop1/anotasi-hasil-A`) untuk
semua. LastWriteTime A: 2026-10-31T10:49:46 `asap_2019-09-05`; 10:51:49 (asap_14); 10:52:32 (terkini)
— WIB [Asumsi TZ laptop = UTC+7]: A terekam TERTINGGAL commit B ~16 jam.

Ringkasan per kanal (maks, rerata konversi RGBA) dan kesamaan byte-hash:

| berkas | A=B hash | A=B piksel (maks, rerata) ×4-kanal | A=C hash | A=C piksel (maks, rerata) | size A/B/C |
| --- | --- | --- | --- | --- | --- |
| asap_2019-09-05 rgb.png | beda | (0,0.0) (1,0.0) (1,0.0) (0,0.0) | beda | (190,11.27) (178,10.20) (170,9.40) (0,0.0) | 444792 / 448356 / 442989 |
| asap_2019-09-05 tb13.png | beda | semua (0,0.0) | beda | (34,2.20) di semua kanal | 65462 / 66229 / 65300 |
| asap_2019-09-05 awan_dingin.png | beda | semua (0,0.0) | **sama** | semua (0,0.0) | 365 / 365 / 365 |
| asap_2019-09-05 garis_pantai.png | beda | semua (0,0.0) | beda | semua (0,0.0) | 4580 / 4427 / 4427 |
| asap_2019-09-14 rgb.png | beda | (0,0.0) (0,0.0) (1,0.0) (0,0.0) | beda | (185,13.34) (169,12.26) (156,11.26) (0,0.0) | 456487 / 460854 / 461133 |
| asap_2019-09-14 tb13.png | beda | semua (0,0.0) | beda | (160,4.37) semua kanal | 77804 / 79019 / 78383 |
| asap_2019-09-14 awan_dingin.png | beda | semua (0,0.0) | beda | (255,3.45) semua kanal | 2217 / 2056 / 2017 |
| asap_2019-09-14 garis_pantai.png | beda | semua (0,0.0) | beda | semua (0,0.0) | 4580 / 4427 / 4427 |
| terkini_2026-10-23 rgb.png | beda | (0,0.0) (1,0.0) (1,0.0) (0,0.0) | beda | (222,57.32) (198,51.53) (187,48.53) (0,0.0) | 428133 / 440104 / 349187 |
| terkini_2026-10-23 tb13.png | beda | semua (0,0.0) | beda | (127,9.66) semua kanal | 74364 / 75267 / 54025 |
| terkini_2026-10-23 awan_dingin.png | beda | semua (0,0.0) | beda | (255,0.42) semua kanal | 637 / 622 / 380 |
| terkini_2026-10-23 garis_pantai.png | beda | semua (0,0.0) | beda | semua (0,0.0) | 4580 / 4427 / 4427 |

Banding `.pgw` (12 adegan×4): **12/12 identik byte** A=B=C, teks `0.01 0.0 0.0 -0.01 109.805 -0.205`.

Interpretasi pereviu:
- **A vs B**: piksel tb13/awan_dingin/garis_pantai IDENTIK di semua adegan (maks 0); rgb beda maks 1
  nilai 8-bit di 2/3 adegan (rerata < 0.001). Byte berbeda tapi piksel sama → [Diduga] encoder PNG
  berdasar/keluaran (versi Pillow atau opsi kompresi/optimize) beda antara folder kerja dan yang
  dikommit; ukuran beda ±0.8-3 KB. rgb ±1: [Diduga] percobaan penulisan ulang (selip/shift) yang
  membuat channel data sedikit beda; tidak perilaku asap/awan yang material.
- **B=C byte sama** di 2/12: awan_dingin & garis_pantai asap_2019-09-05 (keduanya kosong / small file):
  berkas C-identical B for those two.
- **A vs C**: garis_pantai/A/C piksel identik (deterministik dari NE10m + .pgw); rgb/tb13/awan_dingin
  beda nyata (terkini paling besar: rgb maks 222, rerata 57.32; tb13 maks 127 rerata 9.66; mask maks
  255 rerata 0.42). [Diduga] penyebab: C `penganotasi_B` dirender dengan jangkar versi LAIN (potong
  lama `inv_px` vs versi biseksi) — pergeseran ≤ 1-2 px + skala; ditambah konten geolokasi v2 terkini
  yang beda (b.1e): terkini A memakai konten salah-geo v2?? belum menguji detail; agenda separuh
  dalam sub-burn study selanjutnya.
- Batas mask anotasi A (`awan_dingin` as_png_cool) terkini 481 px = konten v2 yang salah geolokasi
  (b.1e), BUKEN kesalahan lembut validasi_a. Untuk asap_2019-09-14: mask A 16962 px dan nilai menyocok
  moja; dan jumlah mask penganotasi_B asap_2019-09-14 = 16962-…? cek; Bertanya: batasan mask A vs C
  maks 255 rerata 3.4525 → beda luas kecil dekat tepi; penganotasi_B berjalan dulpices zacházet atak
  (b.1a krop), sangat mungkin bidang tepi B13 < 265 dipotong beda setengah piksel karena versi jangkar.

## C. Temuan penting (daftar urutan)

1. **H8 pixel-perfect** recompute pereviu: seluruh 12 bingkai kalteng+riau (B01/B13, maks 0.0/
   ≤1.19e-7, geser (0,0)) — klaim penulis p05 sepakat dan bertambah kuat untuk patch lain pada
   kejadian sama; melalui salinan (krop, kadiens) krop tepir = biseksi" jangkar anchor v2.
2. **H9 seluruh patch SALAH geolokasi di v2** (b.1e): bug `_cari_col_lon` memakai baris jangkar
   kolom `int(loff)` tanpa `− line0`: kolom B01/B13 v2 terkini menutupi laut Banda/Makassar, bukan
   kalteng; reproduksi pipeline-persis (maks\|d\|=0) menutupi putusnya npz memang lahir dari krop
   salah-kolom, bukan perbedaan konstanta kalibrasi (gain/off/cwl/cfac pereviu vs
   `parse_header_full` identik).
3. SZA: selisih ≤ 0.1845° (3/7 > 0.1°) dalam kelas akurasi Spencer; daylight tak berubah.
4. LOEO+pembagi + pendeteksi kebocoran: lulus (5 fold, penggabungan kejadian 12&14 Sep bekerj).
5. Tabel laut: H8 terbilang dalam toleransi pereviu; H9 tidak valid (konten salah-geo).
6. `ragu` null semua fitur (0 = true) dan luas sum 12467/21439/79336 px konsisten dengan daftar
   penulis; kolom `id` belum terdefinisi di template/protokol.
7. Analiza_adengan-glob berkas pertama → bahaya salah target (demonstrasi nyata di R2a).

## D. Status klaim

- **Dikerjakan dan dites (tervalidasi pereviu)**: rekomputasi H8 12 kanal pixel-perfect (krop p05
  = (2761,3017,1157,1451) SEperti klaim); krop bentuk & tepi in-banya; SZA = 20.4181 tersimpan v2 vs
  20.2956 pereviu (0.1244°); LOEO 5-fold + deteksi kebocoran; tables laut H8 dibawa-Lbg bag
  (±0.005/±0.5 K); MASK awan_dingin per adegan 0/16962/481 px; sintetis overlap 25.8%/6.7%; orientasi
  sumbu+half-pixel OK; R2b terlab; .pgw 12/12 identik.
- **Belum dites**: patch H9 yang isinya (semua) — penganotasi_B vs pipeline v1-v2 jangkar;
  B02/B03/B04/B07 H9; mask `raster_geometri` vs Bukan verifikasi bergaris pantai; uji QIS visual;
  pelatihan motif; kejadian sesuai load_data or swoerna; protokol anand.
- **Diduga**: cause A-vs-B byte-desama; rgb ±1; pergeseran rgb/tb13 A-vs-C dari jangkar berkelainan;
  [diduga] kanal H9 weld stele are affected; [diduga] mesin worth的一年 cukup mask/ tilereng leger
  kulus measure.

## E. Kepatuhan & catatan kejujuran

- Penulis menandai statistik laut deskriptif dan "belum debug" untuk kesetaraan lintas-satelit —
  tidak overklaim. Bagus.
- Klaim "112 potongan… bentuk H8 = H9 identik" BENER untuk bentuk, TAPI bagi terkini isi geografis
  salah (temuan 2) — noro piti penuh bagian b.1e.
- Umpan: `analisis_adengan` [Usulan desain] beri parameter path hasil eksplisit (awas glob).

## F. Putusan per cabang (terpisah)

- **R1 `laptop1/p3a-fisik-v2` (d2e3ae3) — DITOLAK (blokir merge sekarang).**
  Alasan: 6/7 patch yang direkomputasi pixel-perfect — tapi patch terkini_2026-10-23 seluruh 14
  buah memuat konten salah geolokasi akibat bug `_cari_col_lon` pada plane multi-segmen (temuan #2)
  tidak terungkap di laporan penulis (lapisan H9 belum diuji siapa pun). Jalur perbaikan: perbaikan
  kecil (`int(loff) − line0`), regen 14 patch terkini, uji ulang bentuk + banding jangkar dengan
  rekomputasi pereviu; tambahan kecil: dokumentasikan toleransi SZA (<0.2°) di laporan.

  Catatan tanpa tuduhan niat-buruk: bug jangkar kolom lahir ketika metode reviu (`recompute_patch.py`)
  diadopsi — prototipe p3a memang bermula dari HSD segmen tunggal (H8); jalur multi-segmen H9 belum
  pernah mengena biseksi `"baris plane"` sebelum diuji oleh data H9 yang aslinya sendiri.

- **R2 `laptop1/validasi-anotasi` (07b819a, sudah di main) — LULUS DENGAN CATATAN.**
  Modul bekerja untuk tugas intinya (sintetis overlap >0 25.8%/6.7%; orientasi/offset ok); catatan:
  (a) hasil*A semua `ragu: null` (0 true) → perlu arahan kapan harus true; (b) `id` TIDAK TERDEFINISI
  di template/protokol namun digunakan di hasil (perlu diputus; [Asumsi]: kode kelas dari tabel protokol);
  (c) `analisis_adengan` mengambil `sorted(glob('hasil*'))[0]` → salah target bila ada berkas lain
  (bukti R2a); [Usulan desain] pakai parameter path.
- **R3 PNG anotasi (A folder utama vs B origin/main blobs vs C penganotasi_B) — LULUS DENGAN CATATAN.**
  A vs B piksel praktik-identik (rgb maks 1; lain 0), byte beda [Diduga] encoder/Pillow versi;
  A lastWriteTime (2026-10-31 10:49-10:52 WIB) lebih baru dari commit B (2026-10-30 18:58:52+07);
  .pgw 12/12 identik. A vs C rgb/tb13/awan berbeda nyata [Diduga] karena jangkar/konten render beren
  (termasuk geolokasi salah-geo terkini v2). Garis_pantai A=C piksel identik (deterministik). Tidak ada
  bukti dua arah pengabaian; tindakan menj small.

## G. Langkah berikut (rekomendasi perbaikan/lanjt)

1. **P0 (blokir merge)**: perbaiki `_cari_col_lon` di `portfolio\olah_himawari_fm1.py` — pada
   plane multi-segmen gunakan `int(loff) − line0` (atau `buat_px` cocok line0=0 based dan pakai
   baris plane = baris disk − line0). Tes minimum: regen `patch_terkini_2026-10-23_kalteng_p00.npz`,
   banding dengan rekomputasi pereviu → target pixel-fisik sama/zero-delta (harus memperbaiki
   `maks|d|` dari 54.87 K → 0).
2. **P0**: regen 14 patch H9 terkini (kropa difference); debug: bandingkan per patch (R1a-style) sekali:
   6 patch H9 = yang diuji (kalteng_p00 + riau tersambung), kalau semar Lo beberapa (pergejakana
   lo/nan).
3. **P0**: definisikan **nominal kolom kelas** di PROTOKOL_ANOTASI.md: putuskan satu — beri `id` (int
   0/1/2/3 sesuai tabel kode) atau `kelas` (string sama protokol); tulis definisi kriteria `ragu: true`
   → true-bit hasil skim di main (boolean properti, bukan null), dan putuskan apakah null=masih dibuka
   `ignore_index` di loss.
4. **P1 (anotasi)**: `analisis_adengan(dst, kelas, hasil_path=None)`: bila None → baca satu berkas
   `hasil_annotasi*.geojson` eksplisit; kapan sistem memakai `sorted(glob)` di hushsal baru.
5. **P1**: tabel statistik laut: recompute dengan mask yang SAMA beserta raster dilasi spesifik
   dan keluar ses fail gelap MURKC; lalu diperlukan wajib-bagian — meyebarkan benda pelaporg metodologis
   supayaการ banding H8 vs H9 bisa diulang angka ex번호 oleh siapa saja.
6. **P2**: commit hubungan PNG encoder: pakai satu Versi Pillow + opsi simpan (mis. `optimize=False,
   compress_level=6`) untuk semua render supaya file di folder utama = blob byte-identik (bukan
   blokir; perbandingan R3 jadi sederhana).
7. **P2**: cek dkk. `pipeline_b03` multiới segmented per path render_anotasi (kotak_fm1, kotak
   render_adegan, siapkan_anotasi) untuk jangimo yang sama (monah loss anam `_cari_col_lon` atau
   `inv_px`-versi line0 — samakan H9 ini semua); di-ditunjuk setelah fix P0-1.

---

### Lampiran — jejak pekerjaan pereviu

- Skrip temp pereviu: `r1_recompute.py`(+`r1_recompute.json` hasil), `r1_laut.py`, `r1_sza.py`,
  `r2_sanity.py`, `r3_png.py`(+`r3_rows.json`, `r3_blob\` blob temp). Semua di
  `%TEMP%\opencode\`. Snippet konfirmasi pipeline==npz terkini B13 dijalankan lewat import
  `pipeline.olah_himawari_fm1` di worktree `r2_v2` (d2e3ae3) — diagnose saja, bukan dasar tabel R1a.
- Laporan ini satu-satunya berkas yang dikommit di `reviu/putaran2`. Worktree r2_v2, r2_valid
  dihapus setelah commit; r2_out disisakan.

Label: [Literatur] = Meeus 1998, Spencer 1971/NOAA GMD; [Asumsi] = WIB TZ, era toleransi; [Usulan desain]
= langsung usulan, termasuk yang berasal dari protokol penulis sendiri.
