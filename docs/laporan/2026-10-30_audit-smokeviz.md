# Laporan Audit Sampel Dataset SmokeViz (2026-10-30)

> [!IMPORTANT]
> **Pernyataan Integritas dan Batasan Tugas:**
> Audit ini bersifat **hanya-baca** (*read-only*) terhadap folder sampel `D:\smokeviz_sampel`.
> Tidak ada pelatihan model, tidak ada inferensi, tidak ada pembuatan label baru, tidak ada pengunduhan data eksternal, dan tidak ada paket baru yang dipasang. Seluruh temuan bersumber langsung dari berkas biner dan tag TIFF di media penyimpanan lokal.

---

## 1. Metadata Folder dan Inventaris Sampel

Folder target: `D:\smokeviz_sampel`

### A. Struktur dan Jumlah Berkas
Folder terbagi menjadi dua subdirektori utama: `data/` dan `truth/`, yang masing-masing memiliki subdirektori tahun `2023/` dengan tiga kategori kepadatan: `Heavy/`, `Medium/`, dan `Light/`.

- **Total berkas TIFF:** 21.510 berkas (seluruhnya berekstensi `.tif`).
- **Berkas non-TIFF:** 0 berkas (tidak ada berkas lain di luar `.tif`).
- **Ukuran Total:** 23.471,91 MB (~22,92 GB / 24.612.079.296 byte).
- **Rincian Berkas Data:** 9.778 berkas
  - `data/2023/Heavy`: 1.643 berkas (ukuran per berkas: 1.573.152 byte / ~1,50 MB)
  - `data/2023/Medium`: 2.745 berkas
  - `data/2023/Light`: 5.390 berkas
- **Rincian Berkas Truth:** 11.732 berkas
  - `truth/2023/Heavy`: 1.968 berkas (ukuran per berkas: 786.720 byte / ~768 KB)
  - `truth/2023/Medium`: 3.296 berkas
  - `truth/2023/Light`: 6.468 berkas
- **Pasangan Cocok Data–Truth:** **7.839 pasangan** dengan nama berkas identik di subfolder yang sama:
  - Pasangan `Heavy`: 1.318 pasang (325 berkas data tanpa truth di folder Heavy; 650 berkas truth tanpa data di folder Heavy).
  - Pasangan `Medium`: 2.197 pasang (548 data tanpa truth; 1.099 truth tanpa data).
  - Pasangan `Light`: 4.324 pasang (1.066 data tanpa truth; 2.144 truth tanpa data).
  - Total pasangan identik: $1.318 + 2.197 + 4.324 = 7.839$ pasang.

### B. Pola Penamaan Berkas
Seluruh 21.510 berkas mematuhi format baku penamaan produk pengamatan satelit geostasioner NOAA GOES ABI:
```text
<satelit>_s<tahun><hari_ke_julian><jam><menit><detik><desimal>_e<tahun><hari_ke_julian><jam><menit><detik><desimal>_<indeks_tile>.tif
```
**Contoh berkas:** `G16_s20230072200202_e20230072209510_41.tif`
- `<satelit>`: Kode satelit NOAA GOES. Ditemukan 3 satelit:
  - `G16`: GOES-16 (GOES-East) sebanyak 14.904 berkas.
  - `G18`: GOES-18 (GOES-West) sebanyak 6.542 berkas.
  - `G17`: GOES-17 sebanyak 64 berkas.
- `_s` (Start Scan): Awal pemindaian citra dalam waktu UTC.
  - `2023`: Tahun pengamatan (seluruh sampel berasal dari tahun 2023).
  - `007`: Hari ke-7 dalam kalender Julian (*Day of Year* / DOY), setara 7 Januari 2023. Rentang DOY di dataset: DOY 001 (1 Januari 2023) s.d. DOY 365 (31 Desember 2023).
  - `2200202`: Pukul 22:00:20,2 UTC (jam 22, menit 00, detik 20, digit desimal 2).
- `_e` (End Scan): Akhir pemindaian citra (*full disk* / regional scan berlangsung ~9 menit 31 detik, dari 22:00:20 s.d. 22:09:51 UTC).
- `_<indeks_tile>`: Nomor potongan (*tile/patch index*) pada adegan penuh, misal `41`.

---

## 2. Karakteristik Larik Citra Data

Hasil inspeksi langsung terhadap struktur header TIFF dan larik data:

| Parameter | Karakteristik Citra Data |
| :--- | :--- |
| **Dimensi Larik** | `(256, 256, 3)` (Tinggi, Lebar, Kanal) |
| **Tipe Data (dtype)** | `float64` (Little-Endian IEEE 754 64-bit float, `<f8`) |
| **Format Kompresi** | Uncompressed (TIFF Compression Tag = 1), StripOffsets = 288 |
| **Software Pembuat** | `tifffile.py` (tercatat di Tag 305) |
| **Rentang Nilai** | Float berkisar dari `0.0` s.d. `1.0` (dinormalisasi) |
| **Jumlah Kanal** | **3 Kanal** |
| **Georeferensi / CRS** | **TIDAK ADA**. Tag `ModelPixelScaleTag`, `ModelTiepointTag`, dan `GeoKeyDirectoryTag` tidak ditemukan di TIFF. Resolusi piksel tercatat `XResolution = 1.0`, `YResolution = 1.0`, dengan `ResolutionUnit = none` (1). |

### Bukti Format: Citra Komposit RGB vs Band Mentah
Citra pada berkas `data` adalah **RGB komposit visual (True Color / GeoColor)**, bukan band reflektansi/termal mentah.
**Bukti fisik dari berkas:**
1. **Tag TIFF `PhotometricInterpretation` (Tag 262):** Bernilai `2`, yang menurut spesifikasi standar TIFF merupakan mode `RGB`.
2. **Korelasi Antarkanal:** Korelasi Pearson antara Kanal 0 dan Kanal 1 sangat tinggi ($r \approx 0,924$), khas citra spektrum tampak merah (*Red*) dan hijau (*Green*) permukaan bumi, sedangkan korelasi dengan Kanal 2 lebih rendah ($r \approx 0,373$ untuk R-B), mencerminkan hamburan Rayleigh atmosferik pada kanal biru (*Blue*).
3. **Ketiadaan Kanal Termal:** Tidak ditemukan kanal inframerah gelombang panjang / suhu kecerahan (*brightness temperature*, rentang 200–340 Kelvin) maupun band mentah 16 kanal ABI.

---

## 3. Karakteristik Mask Kebenaran (*Ground Truth*)

Inspeksi larik pada berkas `truth`:

| Parameter | Karakteristik Truth Mask |
| :--- | :--- |
| **Dimensi Larik** | `(256, 256, 3)` (Tinggi, Lebar, Kanal) |
| **Tipe Data (dtype)** | `int32` (Little-Endian 32-bit signed integer, `<i4`) |
| **Format Kompresi** | Uncompressed (TIFF Compression Tag = 1), StripOffsets = 288 |
| **Nilai Unik per Kanal** | Biner `{0, 1}` |

### Struktur Penyandian Kepadatan Asap (Hierarkis / Kumulatif)
Meskipun setiap kanal bernilai biner `{0, 1}`, ketiga kanal secara bersama menyandikan tingkat kepadatan asap (*smoke density classes*):
- **Kanal 0 (`ch0`):** Asap Tebal (*Heavy Smoke*).
- **Kanal 1 (`ch1`):** Asap Sedang atau Lebih Tebal (*Medium+ Smoke*, mencakup Heavy).
- **Kanal 2 (`ch2`):** Asap Tipis atau Seluruh Asap (*Light+ Smoke*, mencakup Medium dan Heavy).

**Bukti:**
Setiap piksel bernilai `1` pada Kanal 0 dipastikan bernilai `1` pada Kanal 1 dan Kanal 2 ($A_{\text{heavy}} \subseteq A_{\text{medium}} \subseteq A_{\text{light}}$). Overlap $ch0 \cap ch1$ adalah 100% dari luas $ch0$.

### Fraksi Piksel Asap pada Sampel Terpilih
1. **Sampel Heavy (`G16_s20230072200202_e20230072209510_41.tif`):**
   - Asap Tebal (Kanal 0): 519 piksel (**0,79%**)
   - Asap Sedang (Kanal 1): 2.863 piksel (**4,37%**)
   - Seluruh Asap (Kanal 2): 16.607 piksel (**25,34%**)
   - Tanpa Asap / Latar: 48.929 piksel (**74,66%**)
2. **Sampel Medium (`G16_s20230042140208_e20230042149516_127.tif`):**
   - Asap Tebal (Kanal 0): 0 piksel (**0,00%**)
   - Asap Sedang (Kanal 1): 16.305 piksel (**24,88%**)
   - Seluruh Asap (Kanal 2): 58.927 piksel (**89,92%**)
   - Tanpa Asap / Latar: 6.609 piksel (**10,08%**)
3. **Sampel Light (`G16_s20230011300208_e20230011309516_2.tif`):**
   - Asap Tebal (Kanal 0): 0 piksel (**0,00%**)
   - Asap Sedang (Kanal 1): 0 piksel (**0,00%**)
   - Seluruh Asap (Kanal 2): 20.254 piksel (**30,91%**)
   - Tanpa Asap / Latar: 45.282 piksel (**69,09%**)

---

## 4. Metadata Pendukung di Folder

Pemeriksaan menyeluruh pada folder `D:\smokeviz_sampel` menunjukkan:
- **README:** **Tidak ada**.
- **Lisensi (LICENSE / COPYING):** **Tidak ada** berkas teks lisensi di folder sampel.
- **Pembagian Partisi (Train/Val/Test Split):** **Tidak ada** berkas daftar partisi (misalnya `train.txt`, `val.txt`, `test.csv`).
- **Metadata Lokasi/Geospasial:** **Tidak ada** tabel anotasi koordinat geografis (lintang/bujur asal tile) di folder.

---

## 5. Visualisasi Tiga Pasang Sampel

Berikut visualisasi berdampingan (kiri: Citra Satelit RGB, kanan: Mask Kebenaran dengan warna Merah = Asap Tebal, Oranye = Asap Sedang, Kuning = Asap Tipis, Abu Gelap = Tanpa Asap):

### A. Kategori Heavy (Asap Tebal)
![Sampel SmokeViz Heavy](smokeviz_sampel_heavy.png)
*Berkas:* `G16_s20230072200202_e20230072209510_41.tif` (Waktu: 2023-01-07 22:00 UTC).

### B. Kategori Medium (Asap Sedang)
![Sampel SmokeViz Medium](smokeviz_sampel_medium.png)
*Berkas:* `G16_s20230042140208_e20230042149516_127.tif` (Waktu: 2023-01-04 21:40 UTC).

### C. Kategori Light (Asap Tipis)
![Sampel SmokeViz Light](smokeviz_sampel_light.png)
*Berkas:* `G16_s20230011300208_e20230011309516_2.tif` (Waktu: 2023-01-01 13:00 UTC).

---

## 6. Perbandingan dengan Rancangan Proyek Upwind

| Aspek Rancangan | Rancangan Upwind (Fase P3) | Sampel Dataset SmokeViz | Kesesuaian & Implikasi Teknis |
| :--- | :--- | :--- | :--- |
| **Satelit & Sensor** | Himawari-8 & Himawari-9 (sensor AHI), area Asia Tenggara/Indonesia (Riau & Kalteng) **[Literatur]** | GOES-16, 17, 18 (sensor ABI), area Amerika Utara **[Literatur]** | **Sebagian Cocok**: Sensor ABI dan AHI identik secara desain pabrikan (L3Harris), namun tutupan lahan (gambut tropis vs hutan boreal/subtropis) sangat berbeda **[Asumsi]**. |
| **Jumlah & Tipe Kanal** | 15 kanal (Kanal tampak B01–B04, NIR B05–B06, dan termal B07–B16) **[Usulan desain]** | 3 kanal RGB komposit visual (True Color / GeoColor) | **TIDAK COCOK**: Model 15-kanal Upwind tidak dapat memanfaatkan bobot awal (*pre-trained weights*) kanal termal dari SmokeViz tanpa modifikasi arsitektur lapisan input **[Usulan desain]**. |
| **Resolusi & Grid** | Grid reguler 1 km bereferensi geospasial tetap (EPSG:4326 / proyeksi terikat wilayah) | Potongan 256×256 piksel tanpa metadata proyeksi (CRS kosong) | **TIDAK COCOK LANGSUNG**: Patch SmokeViz tidak dapat dipetakan langsung ke koordinat peta atau digabung dengan data titik panas FIRMS tanpa metadata koordinat eksternal **[Asumsi]**. |
| **Dimensi Temporal** | Konteks temporal multi-bingkai ($t_0, t_{-10}, t_{-30}, t_{-40}$) untuk mendeteksi pergerakan asap **[Usulan desain]** | *Snapshot* statis tunggal per berkas | **TIDAK COCOK**: Tidak ada tumpukan (*stacking*) temporal dalam berkas data SmokeViz **[Usulan desain]**. |
| **Format Label** | Masker biner (asap vs bukan asap) + topeng piksel ragu opsional **[Usulan desain]** | Masker bertingkat 3 kanal (Heavy, Medium, Light) | **COCOK DENGAN ADAPTASI**: Kanal 2 (Light+) dapat dijadikan masker biner total asap, sedangkan kanal 0 & 1 berguna untuk analisis densitas lanjutan **[Usulan desain]**. |

---

## 7. Status Lingkungan Python dan Pustaka Pendukung

Pemeriksaan status lingkungan lokal:
- **Versi Python:** `Python 3.14.7`
- **Pustaka Terpasang:**
  - `numpy`: `2.5.2` (terpasang)
  - `pillow`: `13.0.0` (terpasang)
  - `torch`: `2.13.0+cpu` (**sudah terpasang**, CPU mode)
  - `matplotlib`: `3.11.1` (terpasang)
  - `scipy`: `1.18.1` (terpasang)
  - `rasterio`: *belum terpasang*
  - `tifffile`: *belum terpasang*
- **Ketersediaan Wheel PyTorch untuk Python 3.14:**
  - Pengecekan indeks PyPI via pip (`pip index versions torch`) mengonfirmasi bahwa wheel resmi PyTorch untuk Python 3.14 **tersedia** (versi 2.9.0 hingga 2.15.0). Di sistem ini, `torch 2.13.0+cpu` sudah terpasang dan berfungsi.
  - Sesuai instruksi, tidak ada paket tambahan yang dipasang.

---

## 8. Pembersihan Sampel Tanpa Pasangan (30 Oktober 2026)

Pembersihan berkas tanpa pasangan (*unpaired files*) telah dieksekusi atas persetujuan pengguna untuk menghemat ruang disk dan merapikan integritas dataset:

### A. Lokasi Manifest
Seluruh daftar berkas yang dihapus beserta ukuran aslinya dicatat pada manifest di luar repo dan di luar folder sampel:
- **Lokasi Berkas Manifest:** `D:\smokeviz_manifest\tanpa_pasangan_2026-10-30.txt`
- Berkas manifest berformat tab-delimited (`<rel_path>\t<bytes>`) dan tidak dilacak oleh git.

### B. Perbandingan Angka Sebelum dan Sesudah Pembersihan

| Parameter Inventaris | Sebelum Pembersihan | Berkas Dihapus | Sesudah Pembersihan |
| :--- | :---: | :---: | :---: |
| **Total Berkas** | 21.510 berkas | 5.832 berkas | **15.678 berkas** |
| **Berkas Data** | 9.778 berkas | 1.939 berkas | **7.839 berkas** |
| **Berkas Truth** | 11.732 berkas | 3.893 berkas | **7.839 berkas** |
| - *Kategori Heavy* | Data: 1.643 \| Truth: 1.968 | Data: 325 \| Truth: 650 | **Data: 1.318 \| Truth: 1.318** |
| - *Kategori Medium* | Data: 2.745 \| Truth: 3.296 | Data: 548 \| Truth: 1.099 | **Data: 2.197 \| Truth: 2.197** |
| - *Kategori Light* | Data: 5.390 \| Truth: 6.468 | Data: 1.066 \| Truth: 2.144 | **Data: 4.324 \| Truth: 4.324** |
| **Berkas Tanpa Pasangan Tersisa** | 5.832 berkas | - | **0 berkas (100% Berpasangan)** |
| **Ukuran Total di Disk** | 24.612.079.296 byte (~22,92 GiB) | 6.113.042.688 byte (~5,69 GiB) | **18.499.036.608 byte (~17,23 GiB)** |

### C. Analisis Lossless uint8 & Estimasi Paket Latih (Hanya-Baca)
1. **Uji Nilai Kelipatan $k/255$ pada 500 Berkas Data Acak (Seed 42):**
   - **Hasil:** **TIDAK SEMUA** bernilai kelipatan $k/255$ dalam toleransi $10^{-9}$. Dari 500 sampel, 240 berkas cocok, sedangkan 260 berkas memiliki deviasi hingga 0,5 (gagal uji).
   - **Penyebab:** Citra SmokeViz dinormalisasi dengan pembagi dinamis berupa nilai piksel maksimum lokal per kanal/patch (misal penyebut 211, 215, 194) dan bukan pembagi statis 255. Oleh karena itu, kuantisasi langsung ke `uint8` ($x \times 255$) **tidak bersifat lossless** tanpa menyimpan faktor skala/nilai maksimum aslinya. **[Asumsi]**
2. **Estimasi Ukuran Paket Latih jika Dikonversi ke `uint8`:**
   - Saat ini (float64 data + int32 truth): **17,22 GiB** (18.494.521.344 byte) untuk 7.839 pasang.
   - Bila disimpan sebagai `uint8` murni (3 kanal data + 3 kanal truth): **2,87 GiB** (3.082.420.224 byte), menghemat ruang sebesar **83,3%**.
   - Bila kanal truth dikemas menjadi 1 kanal kelas diskret $\{0, 1, 2, 3\}$: **1,91 GiB** (2.054.946.816 byte).
   - Bila dikompresi arsip (`.npz` atau zstandard): diperkirakan berkurang lebih lanjut menjadi ~600–900 MiB karena dominasi nilai nol pada masker asap. **[Usulan desain]**

---

## 9. Hal-hal yang Belum Dapat Dipastikan

1. **Koordinat Geografis Pasti Tiap Tile SmokeViz:** Karena berkas `.tif` tidak memuat tag georeferensi GeoTIFF, posisi lintang/bujur absolut dari setiap potongan tile `_0.tif` s.d. `_155.tif` tidak dapat ditentukan dari berkas lokal di folder ini tanpa berkas katalog metadata eksternal. **[Asumsi]**
2. **Kesesuaian Domain Transfer (Domain Shift):** Sejauh mana model yang dilatih pada citra RGB GOES benua Amerika dapat mendeteksi asap kabut gambut tipis (*peatland haze*) di atas kanopi kelapa sawit / hutan rawa gambut Kalimantan dan Sumatra belum dapat dipastikan sebelum eksperimen inferensi perbandingan dijalankan pada fase P3. **[Asumsi]**
