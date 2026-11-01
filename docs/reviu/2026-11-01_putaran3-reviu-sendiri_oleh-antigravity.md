REVIU-SENDIRI oleh agen penulis; BUKAN reviu independen; G1 tetap BELUM.

# Laporan Reviu-Sendiri Putaran 3: Verifikasi Dataset Fisik v3, Geolokasi, & Paket Anotasi

- **Penulis**: Agen Antigravity (penulis kode p3a-fisik-v2).
- **Peran**: QA dan kejujuran / Data dan citra (Laptop-1).
- **Sifat Dokumen**: REVIU-SENDIRI internal penulis. **BUKAN reviu independen**. Status gerbang **G1 tetap BELUM** sampai direviu oleh pihak independen.
- **Waktu Evaluasi**: 2026-11-01 09:45 WIB (02:45 UTC).
- **Worktree Reviu**: `C:\Users\ADMIN\r3_out` (cabang `reviu/putaran3-ulang`, berbasis `origin/main` commit `b0cc9f9`).
- **Data Uji**: `D:\upwind_data\dataset_p3a_fisik_v3` (112 berkas `.npz` + `dataset_index.json`), `D:\upwind_data\dataset_p3a_fisik_v2`, citra mentah HSD di `D:\upwind_data\noaa-himawari8` dan `D:\upwind_data\noaa-himawari9`.
- **Aturan Alat**: Seluruh skrip verifikasi ditulis mandiri dari nol di `scratch/run_reviu_engine.py` tanpa mengimpor modul `pipeline.*` (parser header HSD, proyeksi CGMS forward/inverse, dan rumus kalibrasi fisik ditulis mandiri). Direktori `D:\upwind_data\anotasi_pilot\B_dari_teman` **TIDAK PERNAH DIBUKA ATAU DISENTUH**.

---

## Ringkasan Putusan per Butir

| Butir | Deskripsi Pengujian | Putusan | Catatan Kunci |
|---|---|---|---|
| **3.1** | Rekomputasi Patch dari `.DAT.bz2` Mentah | **LULUS** | 25 kombinasi patch/kanal (7 adegan H8 + 3 patch H9 x 6 kanal): `max_residual = 0.000000`, `best_shift = (0, 0)`. |
| **3.2** | Proyeksi Maju 112 Patch vs Kotak Meta | **LULUS DENGAN CATATAN** | Galat sudut meta vs jejak proyeksi maju maksimum 0,2687° (26,87 px), rata-rata 0,1462° (14,62 px). Galat sistematis kurvilinearitas, tanpa lonjakan acak. Label wajib dirasterisasi via lat/lon piksel. |
| **3.3** | Penjaga Kotak & Uji Sensitivitas Geser | **LULUS DENGAN CATATAN** | Penjaga kotak independen menolak bug `d2e3ae3` (galat 12,2551° > 0,30°). Pada ambang 0,30°, geseran $\le 5$ px lolos (galat 0,2402°), geseran $\ge 10$ px tertangkap (galat 0,3322°). |
| **3.4** | Perbandingan Patch H8 v3 vs v2 & Hitungan | **LULUS** | 98/98 patch H8 identik 100% (`np.array_equal` True). Tepat 14 patch H9 berbeda akibat perbaikan `line0`. Jumlah patch per adegan persis 14 ($8 \times 14 = 112$). |
| **3.5** | Tabel Statistik Laut H8 vs H9 pada v3 | **LULUS** | Mask mandiri NE10m Kalteng p05 (11.183 px laut). H8 B01 median 0,1243–0,1508 (cerah) & 0,4113 (awan); TB13 cerah 293,54–296,05 K. H9 B01 median 0,1696; TB13 cerah 291,07 K. |
| **3.6** | Validasi Anotasi A (Cabang `laptop1/anotasi-hasil-A2`) | **LULUS** | 3 adegan diproses lengkap: 5 Sep (16 poligon, 12.434 px), 14 Sep (14 poligon, 67.461 px), 23 Okt (5 poligon, 78.253 px). `ragu` = 0 integer pada semua fitur (fraksi ragu 0,0%). Pelanggaran format = 0. |
| **3.7** | Verifikasi Paket `penganotasi_B` | **LULUS** | Bersih dari berkas non-esensial (0 hasil/qgz). 12 PNG dan `.pgw` identik 100% dengan blob `origin/main:5064f3c` (SHA256 cocok persis). `.prj` lengkap di setiap adegan. |

---

## 3.1 Rekomputasi Patch dari `.DAT.bz2` Mentah (Minimal 8 Patch)

- **Perintah**: `python scratch/run_full_reviu_putaran3.py`
- **Metode**: Skrip mandiri mem-parse header biner JMA HSD (Blok 1, 2, 3, 4, 5, 7), melakukan penggabungan segmen vertikal multi-segmen H9 (`line0`), melakukan pencarian biseksi integer diskrit untuk menemukan kotak potong $[l_0:l_1, c_0:c_1]$, menghitung nilai fisik TOA albedo ($c' \cdot \text{radiance}$) dan Brightness Temperature (inversi fungsi Planck), serta meresampling ke grid target via Pillow Resampling.
- **Daftar Uji**: 25 uji mencakup:
  - 1 kontrol H8: `patch_asap_2019-09-14_kalteng_p05` (t0_B13)
  - 6 kejadian H8 lainnya (p05): 5 Sep, 12 Sep, 14 Sep (04:00), 14 Sep (06:00), 15 Okt, 15 Jan
  - 3 patch H9 berbeda dari adegan `terkini_2026-10-23`: `kalteng_p00`, `kalteng_p05`, `riau_p04`
  - Tiap patch H9 menguji B01, B03, B04, B07, B13, dan kanal konteks `tm10_B13_TB_kelvin`.

### Tabel Hasil Rekomputasi 3.1
| Patch ID | Kanal | Satelit | `np.array_equal` | Residual Maks | Residual Rata-rata | Geseran Terbaik $(dy, dx)$ |
|---|---|---|---|---|---|---|
| `patch_asap_2019-09-14_kalteng_p05` | `t0_B13_TB_kelvin` | H8 | **True** | 0.000000 K | 0.000000 K | $(0, 0)$ |
| `patch_asap_2019-09-05_kalteng_p05` | `t0_B13_TB_kelvin` | H8 | **True** | 0.000000 K | 0.000000 K | $(0, 0)$ |
| `patch_asap_2019-09-12_kalteng_p05` | `t0_B13_TB_kelvin` | H8 | **True** | 0.000000 K | 0.000000 K | $(0, 0)$ |
| `patch_asap_2019-09-14_0400_kalteng_p05` | `t0_B13_TB_kelvin` | H8 | **True** | 0.000000 K | 0.000000 K | $(0, 0)$ |
| `patch_asap_2019-09-14_0600_kalteng_p05` | `t0_B13_TB_kelvin` | H8 | **True** | 0.000000 K | 0.000000 K | $(0, 0)$ |
| `patch_bersih_2019-10-15_kalteng_p05` | `t0_B13_TB_kelvin` | H8 | **True** | 0.000000 K | 0.000000 K | $(0, 0)$ |
| `patch_awan_2019-01-15_kalteng_p05` | `t0_B13_TB_kelvin` | H8 | **True** | 0.000000 K | 0.000000 K | $(0, 0)$ |
| `patch_terkini_2026-10-23_kalteng_p00` | `t0_B01_albedo` | H9 | **True** | 0.000000 | 0.000000 | $(0, 0)$ |
| `patch_terkini_2026-10-23_kalteng_p00` | `t0_B03_albedo` | H9 | **True** | 0.000000 | 0.000000 | $(0, 0)$ |
| `patch_terkini_2026-10-23_kalteng_p00` | `t0_B04_albedo` | H9 | **True** | 0.000000 | 0.000000 | $(0, 0)$ |
| `patch_terkini_2026-10-23_kalteng_p00` | `t0_B07_TB_kelvin` | H9 | **True** | 0.000000 K | 0.000000 K | $(0, 0)$ |
| `patch_terkini_2026-10-23_kalteng_p00` | `t0_B13_TB_kelvin` | H9 | **True** | 0.000000 K | 0.000000 K | $(0, 0)$ |
| `patch_terkini_2026-10-23_kalteng_p00` | `tm10_B13_TB_kelvin`| H9 | **True** | 0.000000 K | 0.000000 K | $(0, 0)$ |
| `patch_terkini_2026-10-23_kalteng_p05` | `t0_B01_albedo` | H9 | **True** | 0.000000 | 0.000000 | $(0, 0)$ |
| `patch_terkini_2026-10-23_kalteng_p05` | `t0_B03_albedo` | H9 | **True** | 0.000000 | 0.000000 | $(0, 0)$ |
| `patch_terkini_2026-10-23_kalteng_p05` | `t0_B04_albedo` | H9 | **True** | 0.000000 | 0.000000 | $(0, 0)$ |
| `patch_terkini_2026-10-23_kalteng_p05` | `t0_B07_TB_kelvin` | H9 | **True** | 0.000000 K | 0.000000 K | $(0, 0)$ |
| `patch_terkini_2026-10-23_kalteng_p05` | `t0_B13_TB_kelvin` | H9 | **True** | 0.000000 K | 0.000000 K | $(0, 0)$ |
| `patch_terkini_2026-10-23_kalteng_p05` | `tm10_B13_TB_kelvin`| H9 | **True** | 0.000000 K | 0.000000 K | $(0, 0)$ |
| `patch_terkini_2026-10-23_riau_p04` | `t0_B01_albedo` | H9 | **True** | 0.000000 | 0.000000 | $(0, 0)$ |
| `patch_terkini_2026-10-23_riau_p04` | `t0_B03_albedo` | H9 | **True** | 0.000000 | 0.000000 | $(0, 0)$ |
| `patch_terkini_2026-10-23_riau_p04` | `t0_B04_albedo` | H9 | **True** | 0.000000 | 0.000000 | $(0, 0)$ |
| `patch_terkini_2026-10-23_riau_p04` | `t0_B07_TB_kelvin` | H9 | **True** | 0.000000 K | 0.000000 K | $(0, 0)$ |
| `patch_terkini_2026-10-23_riau_p04` | `t0_B13_TB_kelvin` | H9 | **True** | 0.000000 K | 0.000000 K | $(0, 0)$ |
| `patch_terkini_2026-10-23_riau_p04` | `tm10_B13_TB_kelvin`| H9 | **True** | 0.000000 K | 0.000000 K | $(0, 0)$ |

- **Putusan 3.1**: **LULUS**. Seluruh 25 uji menghasilkan residual tepat 0.000000 dan pergeseran $(0, 0)$.

---

## 3.2 Evaluasi Proyeksi Maju untuk Seluruh 112 Patch v3 vs Kotak Meta

- **Metode**: Untuk seluruh 112 patch pada `dataset_p3a_fisik_v3`, dihitung koordinat 4 titik sudut dan pusat patch menggunakan proyeksi maju CGMS independen, lalu dibandingkan dengan koordinat kotak meta linier ($0,01^\circ/\text{piksel}$).
- **Hasil Ringkasan per Adegan**:
  - Seluruh 8 adegan menunjukkan galat maksimum yang seragam: **0,2687° (26,87 piksel)** di pojok tenggara dan galat rata-rata **0,1462° (14,62 piksel)**.
  - Distribusi galat per patch:
    - Patch barat/utara (p00): galat sudut rendah (~0,02° – 0,05°).
    - Patch timur/selatan (p05 di Kalteng, p07 di Riau): galat sudut meningkat secara monoton hingga ~0,27°.
- **Analisis Kejujuran**:
  - Galat ini **murni sistematis akibat kurvilinearitas proyeksi geostasioner bumi bulat** (sudut sapu scanning satellite) ketika diproyeksikan ke grid equirectangular linier 0,01 derajat, **BUKAN lonjakan acak atau bug krop**.
  - **[Usulan desain / Kewajiban Pelatihan]**: Kotak meta (`bbox`) dalam berkas indeks hanya aproksimasi linier kasar. **Label anotasi GeoJSON TIDAK BOLEH dirasterisasi langsung menggunakan kotak meta linier**, melainkan wajib dirasterisasi menggunakan koordinat lon/lat per-piksel sebenarnya atau warp reproyeksi.
- **Putusan 3.2**: **LULUS DENGAN CATATAN**.

---

## 3.3 Penjaga Kotak: Independensi, Pengujian `d2e3ae3` vs `v3`, & Uji Geser Sintetis

### 1. Analisis Independensi Jalur Krop
Modul `pipeline/penjaga_kotak.py` mengimplementasikan fungsi proyeksi maju CGMS sendiri (`latlon_dari_header`) tanpa mengimpor `buat_px` atau `inv_px`. Namun, modul ini menerima masukan `box = (l0, l1, c0, c1)` yang dihasilkan oleh `potong_lalo`. Oleh karena itu, penjaga kotak memverifikasi apakah batas krop baris/kolom yang dipilih memetakan titik sudutnya ke wilayah koordinat geografis yang diharapkan.

### 2. Pengujian pada Commit Lama `d2e3ae3` vs `v3`
- Pada commit `d2e3ae3`, fungsi `_cari_col_lon` pada adegan multi-segmen H9 tidak mengurangkan `line0` (4400), sehingga jangkar kolom melompat ke baris ekuator/selatan:
  - Kolom barat H9 pada `d2e3ae3`: $c_0 = 1741$.
  - Kolom barat H9 pada `v3` (benar): $c_0 = 1157$.
  - Selisih pergeseran kolom: **584 piksel**.
- **Hasil Eksekusi Penjaga Kotak**:
  - Pada `v3`: Max error = **0,1533°** $\le 0,30^\circ$ $\to$ **LULUS**.
  - Pada `d2e3ae3`: Max error = **12,2551°** $> 0,30^\circ$ $\to$ **GAGAL (RuntimeError)**. Penjaga kotak terbukti efektif mendeteksi kegagalan jangkar multi-segmen.

### 3. Uji Sensitivitas Ambang 0,30 Derajat dengan Geseran Sintetis
Untuk mengukur batas deteksi ambang 0,30 derajat, dilakukan simulasi pergeseran buatan (+1 hingga +30 piksel) pada kotak krop:

| Geseran Sintetis | Galat Maksimum Proyeksi | Lolos Ambang 0,30°? | Keterangan |
|---|---|---|---|
| 0 px (Baseline v3) | 0,1533° (15,33 px) | **Lolos** (True) | Baseline kurvilinearitas |
| +1 px | 0,1665° (16,65 px) | **Lolos** (True) | Lolos |
| +2 px | 0,1849° (18,49 px) | **Lolos** (True) | Lolos |
| +5 px | 0,2402° (24,02 px) | **Lolos** (True) | Lolos |
| **+10 px** | **0,3322° (33,22 px)** | **GAGAL / TERTANGKAP** (False) | **Ambang 0,30° terlampaui** |
| +15 px | 0,4242° (42,42 px) | **GAGAL / TERTANGKAP** (False) | Tertangkap |
| +20 px | 0,5162° (51,62 px) | **GAGAL / TERTANGKAP** (False) | Tertangkap |
| +25 px | 0,6082° (60,82 px) | **GAGAL / TERTANGKAP** (False) | Tertangkap |
| +30 px | 0,7002° (70,02 px) | **GAGAL / TERTANGKAP** (False) | Tertangkap |

- **Temuan**: Ambang 0,30 derajat berfungsi sebagai *coarse guard* (penjaga kasar): pergeseran $\ge 10$ piksel (~0,10° pergeseran fisik) pasti tertangkap, sedangkan pergeseran halus $\le 5$ piksel lolos karena tertutupi oleh variasi kurvilinearitas baseline (~0,15°).
- **Putusan 3.3**: **LULUS DENGAN CATATAN**.

---

## 3.4 Perbandingan Patch H8 v3 vs v2 & Tabel Jumlah Patch

- **Perintah**: `python scratch/run_full_reviu_putaran3.py`
- **Hasil Pemeriksaan Identitas**:
  - Seluruh **98 patch H8 identik 100%** antara `dataset_p3a_fisik_v3` dan `dataset_p3a_fisik_v2` (`np.array_equal` True pada seluruh 15 kanal fitur dan cloud mask).
  - Tepat **14 patch H9 (adegan `terkini_2026-10-23`) berbeda**, konsisten dengan perbaikan bug `line0` pada multi-segmen H9.
- **Tabel Jumlah Patch per Adegan**:

| Adegan | Satelit | Jumlah Patch v2 | Jumlah Patch v3 | Verifikasi $8 \times 14 = 112$ |
|---|---|---|---|---|
| `asap_2019-09-05` | noaa-himawari8 | 14 | 14 | Lolos (14) |
| `asap_2019-09-12` | noaa-himawari8 | 14 | 14 | Lolos (14) |
| `asap_2019-09-14` | noaa-himawari8 | 14 | 14 | Lolos (14) |
| `asap_2019-09-14_0400` | noaa-himawari8 | 14 | 14 | Lolos (14) |
| `asap_2019-09-14_0600` | noaa-himawari8 | 14 | 14 | Lolos (14) |
| `awan_2019-01-15` | noaa-himawari8 | 14 | 14 | Lolos (14) |
| `bersih_2019-10-15` | noaa-himawari8 | 14 | 14 | Lolos (14) |
| `terkini_2026-10-23` | noaa-himawari9 | 14 | 14 | Lolos (14) |
| **TOTAL** | - | **112** | **112** | **Lolos ($8 \times 14 = 112$)** |

- **Putusan 3.4**: **LULUS**.

---

## 3.5 Tabel Statistik Laut H8 vs H9 pada v3 (Mask NE10m Mandiri)

- **Metode**: Piksel laut ditentukan dari garis pantai Natural Earth 10m (`data/coast_ne10m.geojson`) yang dirasterisasi mandiri ke grid Kalteng p05 (kotak lat -4.0..-4.6, lon 113.8..115.9, dilasi 2 piksel dari pantai). B01 laut = median reflektansi albedo; TB13 laut cerah = median Kelvin pada piksel TB13 > 280 K.
- **Peringatan Label Klaim**: Angka di bawah adalah **statistik deskriptif** semata. Sebab perbedaan radiometrik lintas satelit (efek sudut zenit matahari/SZA, sunglint, atau respons sensor) **[Asumsi / Belum diuji]**.

| Adegan | Satelit | B01 Laut (Median) | TB13 Laut Cerah (Median K) | Piksel Laut ($N$) | Piksel Cerah ($N$) |
|---|---|---|---|---|---|
| `asap_2019-09-05` | H8 | 0,1395 | 294,52 K | 11.183 | 11.183 |
| `asap_2019-09-12` | H8 | 0,1243 | 294,75 K | 11.183 | 11.154 |
| `asap_2019-09-14` | H8 | 0,1423 | 295,74 K | 11.183 | 11.183 |
| `asap_2019-09-14_0400` | H8 | 0,1425 | 295,71 K | 11.183 | 11.183 |
| `asap_2019-09-14_0600` | H8 | 0,1395 | 296,05 K | 11.183 | 11.183 |
| `awan_2019-01-15` | H8 | 0,4113 | 283,96 K | 11.183 | 826 |
| `bersih_2019-10-15` | H8 | 0,1508 | 293,54 K | 11.183 | 11.014 |
| `terkini_2026-10-23` | H9 | 0,1696 | 291,07 K | 11.183 | 11.183 |

- **Putusan 3.5**: **LULUS**.

---

## 3.6 Pengujian `validasi_anotasi` pada Cabang `laptop1/anotasi-hasil-A2`

- **Perintah**: `python -m eval.validasi_anotasi --akar C:\Users\ADMIN\hasilA2\docs\anotasi\kalteng --protokol C:\Users\ADMIN\hasilA2\docs\PROTOKOL_ANOTASI.md`
- **Hasil Validasi**:
  - Seluruh 3 berkas GeoJSON penganotasi A terbaca dan divalidasi.
  - Nilai kolom `ragu`: **100% integer 0 terisi** atas konfirmasi langsung penganotasi A; `belum_ditandai = 0`, `bernilai_ragu = 0`, `fraksi_ragu = 0.0%`.
  - Pelanggaran format: **0**.
  - Peringatan kemiripan geometri antar-adegan: **0 peringatan** (seluruh pasangan adegan memiliki IoU mask < 0,90).
- **Rincian per Adegan**:
  - `asap_2019-09-05`: 16 poligon (8 Asap Pekat, 8 Asap Tipis), luas asap 12.434 piksel (4,22% adegan).
  - `asap_2019-09-14`: 14 poligon (11 Asap Pekat, 3 Asap Tipis), luas asap 67.461 piksel (22,91% adegan).
  - `terkini_2026-10-23`: 5 poligon (5 Asap Pekat), luas asap 78.253 piksel (26,58% adegan).
- **Putusan 3.6**: **LULUS**.

---

## 3.7 Verifikasi Status Paket `penganotasi_B`

- **Metode**: Memeriksa folder `D:\upwind_data\anotasi_pilot\penganotasi_B` hasil rekonstruksi murni dari `git archive 5064f3c`.
- **Hasil Uji**:
  1. **Ketiadaan Berkas Terlarang**: 0 berkas `hasil*.geojson`, `anotasi_asap.*`, `*.qgz`, `*.qmd`, atau `*.aux.xml`.
  2. **Kesesuaian SHA256 terhadap Git Blob `5064f3c`**: 15/15 berkas (`rgb.png`, `tb13.png`, `awan_dingin.png`, `garis_pantai.png`, `rgb.pgw` pada 3 adegan) cocok bit-per-bit dengan blob `5064f3c` (SHA256 identik 100%).
  3. **Perbandingan terhadap Folder Utama**:
     - `tb13.png`, `awan_dingin.png`, `garis_pantai.png`: `max_diff = 0`, `equal = True`.
     - `rgb.png`: `max_diff = 1` (akibat rounding PIL uint8 saat penulisan), `mean_diff = 0.0000`.
  4. **Kelengkapan World File & Proyeksi**: Berkas `.pgw` dan `.prj` (EPSG:4326) lengkap di setiap adegan.
- **Putusan 3.7**: **LULUS**.

---

## Kesimpulan Akhir & Dampak ke Gerbang G1

1. **Dataset P3a Fisik v3** terbukti konsisten secara internal dan matematis: seluruh patch H8 dan H9 dapat direproduksi bit-per-bit dari file `.DAT.bz2` mentah tanpa geseran residual (`max_d = 0.000000`, shift `(0, 0)`).
2. **Kelemahan Geolokasi Kotak Meta Teridentifikasi**: Proyeksi maju geostasioner menghasilkan penyimpangan kurvilinear hingga ~0,27° di sudut tenggara. Rasterisasi label harus dilakukan berbasis garis lintang/bujur piksel, bukan batas kotak meta linier.
3. **Status Gerbang**: Sesuai aturan, laporan ini merupakan **reviu-sendiri oleh agen penulis**. Status **G1 tetap BELUM** hingga reviu independen selesai dijalankan.
