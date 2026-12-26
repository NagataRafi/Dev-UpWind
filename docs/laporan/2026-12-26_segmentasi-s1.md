# Laporan Fase S1 Segmentasi Asap Himawari (2026-12-26)

Persiapan fase S1 selesai: kerangka sampel stratifikasi (`46.656` slot `2019–2026`), pemisahan episode terkunci **sebelum anotasi** (`50` uji + `75` latih/val), protokol evaluasi terkunci **Opsi B (Moderat, defensif)**, perluasan *opt-in* dataset offline `v2_28` (`B05, B06, B14, B15`), alat *quicklook blind*/QC/IAA, dan kerangka notebook Kaggle. **Tidak ada model dilatih**, **tidak ada unduhan massal dijalankan**, **tidak ada perubahan `jalankan_terkini.py`/pipeline produksi**, dan **PR tidak digabung ke `main`**.

> **Batas kesimpulan:** Tidak ada metode yang dinyatakan "andal" atau "terbaik". Seluruh `125` adegan S1 berstatus `belum_dianotasi`. Laporan lengkap & data besar disimpan lokal di luar git pada `D:\upwind_data\laporan_lokal\segmentasi_s1\`.

---

## 1. Kerangka Sampel & Stratifikasi `[Terukur]`

- **Sumber stratifikasi (BUKAN label):**
  - **NASA FIRMS** (`D:\upwind_data\kerawanan_cache\firms\VIIRS_NOAA20_SP` `2019–2025` & `VIIRS_NOAA20_NRT` `2026-11-24..2026-12-23`; celah `2026-01-01..2026-11-23` ditandai jujur `tidak_tersedia_lokal` tanpa membaca `.env`). Kutipan verbatim resmi (`https://www.earthdata.nasa.gov/data/tools/firms/faq`, diakses `2026-12-26`): `"NASA promotes full and open sharing of data and and we encourage publication of imagery from FIRMS"` dan `"We acknowledge the use of imagery from the NASA LANCE FIRMS ( https://earthdata.nasa.gov/firms ), part of the NASA Earth Science Data and Information System (ESDIS)."`
  - **Himawari AWS S3 `B13` (`R20`)** (`noaa-himawari8` `< 2022-12-13`, `noaa-himawari9` `≥ 2022-12-13`; beralih dari 1-segmen `S0101` ke 10-segmen `S0110..S1010` per `2020-01-01`): dicek langsung di memori untuk mengklasifikasikan `awan_dingin` (`f_cold≥25%`), `awan_hangat` (`f_265..285≥25%`), dan `bersih`.
  - **CAMS (aerosol Copernicus rev. 12):** Terverifikasi lisensinya (`https://ads.atmosphere.copernicus.eu/datasets/cams-global-atmospheric-composition-forecasts`, diakses `2026-12-26`: `"This Licence is free of charge, worldwide, non-exclusive, royalty free and perpetual."`, `"All users of Copernicus Products must provide clear and visible attribution to the Copernicus programme."`), namun **belum diunduh/dipakai dalam run ini** karena token ADS tidak tersedia di lingkungan shell (tanpa membaca `.env`/`.cdsapirc`).
- **Populasi kerangka (`2019-01-01..2026-12-25`, `01:00–08:00 UTC`, bebas `02:40 UTC`):** **`46.656`** slot → dikurangi **`10` tanggal G1/G2 lama** (`160` slot tepat + penyangga `±7 hari` = `1.600` slot) → **`45.056`** slot layak (`22.528` Kalteng, `22.528` Riau; `30.704` basah, `14.352` kering; `11.264` pagi, `16.896` siang, `16.896` sore; FIRMS: `6.832` nol, `28.768` rendah, `4.400` tinggi, `5.056` `tidak_tersedia_lokal`).
- **Verifikasi kandidat episode (`≥ 8` hari antar-tanggal, `seed=20261226`):** **`160`** kandidat diperiksa langsung ke AWS S3 + `B13` → **`155` OK**, `5` gagal (`3` timeout + `2` `b13_tidak_ditemukan`).

| Dimensi Strata | `uji_v1.json` (`n=50`, TERKUNCI) | `latih_val_v1.json` (`n=75`) |
| :--- | :--- | :--- |
| **Wilayah** | `kalteng: 34`, **`riau: 16`** *(target `≥ 8`)* | `kalteng: 48`, `riau: 27` |
| **Musim** | `basah: 26`, `kering: 24` | `basah: 40`, `kering: 35` |
| **Jam UTC** | `pagi: 7`, `siang: 19`, `sore: 24` | `pagi: 23`, `siang: 26`, `sore: 26` |
| **Tahun** | `19:4, 20:7, 21:7, 22:11, 23:5, 24:6, 25:8, 26:2` | `19:5, 20:11, 21:9, 22:6, 23:14, 24:12, 25:8, 26:10` |
| **FIRMS 24j** | `nol: 20`, `rendah: 13`, `tinggi: 17` | `nol: 26`, `rendah: 16`, `tinggi: 24`, `t/a lokal: 9` |
| **Awan `B13`** | `awan_dingin: 30`, `awan_hangat: 6`, `bersih: 14` | `awan_dingin: 37`, `awan_hangat: 12`, `bersih: 26` |
| **Harapan awal (bukan label!)** | `positif: 30`, `negatif_berawan: 20` | `positif: 39`, `neg_berawan: 24`, `neg_bersih: 2`, `eksplor: 10` |
| ***Sun glint* `<35°` / Ganda** | `glint<35°: 26` (`22` sore, `4` siang) / **`ganda: 10`** | `glint<35°: 28` / `ganda: 0` |

---

## 2. Pemisahan Terkunci & Hash SHA-256 `[Terukur]`

- **Jarak minimum antar-episode (terverifikasi otomatis):**
  - `uji_v1` vs `latih_val_v1`: **`8 hari`** (pasangan terdekat: `kalteng_2020-10-30_0600` ↔ `kalteng_2020-10-22_0800`; 7 pasangan berjarak 8 hari, sisanya `≥ 9 hari`).
  - Dalam `uji_v1`: min **`9 hari`** | Dalam `latih_val_v1`: min **`8 hari`**.
  - Terhadap 10 tanggal G1/G2 lama: min **`7 hari`** (baik `uji_v1` maupun `latih_val_v1`; **0 tumpang tindih**).
- **Hash SHA-256 terkunci:**
  - `config/split_s1/uji_v1.json` (`38.448 B`): **`aef42a02c357642ac4ac993edaeb851be9642e86308dce374e0cd564ee5258c7`**
  - `config/split_s1/latih_val_v1.json` (`57.369 B`): **`35592fa9129e07870c64c9fb15459a848529ed97b441fbaa4cebb6f8fa81f051`**
  - `config/segmentasi_protokol.json`: **`be7f0781728a2a57fc3a13f8cf9c22c68bf3ddcd8ce8692bff2545182efed7fc`**

---

## 3. Protokol Evaluasi Terkunci (Opsi B — Moderat Defensif)

Rincian penuh ada di [`docs/protokol_segmentasi_v1.md`](../protokol_segmentasi_v1.md) dan [`config/segmentasi_protokol.json`](../../config/segmentasi_protokol.json).
- **Definisi lulus/gagal (ditetapkan sebelum anotasi):**
  - Adegan positif: **mean `IoU(i) ≥ 0,35` DAN batas bawah CI95 bootstrap berstrata tingkat adegan (`10.000` resample, `seed=20261226`) `≥ 0,35`**.
  - Adegan negatif berawan: **FP piksel `≤ 5,0%` pada SETIAP adegan (`20/20`)** dan **alarm palsu tingkat adegan (`luas prediksi ≥ 1,0%`) `≤ 20,0%`** (Wilson 95% atas: `0/20 → 16,1%`, `1/20 → 23,6%`).
- **Kelas `ragu`:** `(i)` `ragu=bukan asap` (utama), `(ii)` `ragu` diabaikan (sensitivitas).
- **Pembanding wajib:** `Otsu B01`, `Otsu B03`, `C2 argmax` (dengan perbaikan rata-rata *softmax* area tumpang-tindih *patch*), dan baseline fisik tabular (`LogReg L2` / `GBM d2`).
- **Aturan satu kali pakai set uji & penghentian:** set uji tidak dipakai untuk pelatihan/penyetelan; jika gagal Opsi B, kembali ke `latih_val_v1` dan evaluasi berikutnya wajib memakai `uji_v2`.
- **Anotator kedua (~10 adegan uji):** **`[ISI-pengguna]`**.

---

## 4. Perluasan Band Offline & Estimasi Unduhan / Disk `[Terukur]`

- **`pipeline/pembuat_dataset.py`** diperluas *opt-in* (`skema_kanal="v2_28"`, default `v1_15` tidak berubah): `t0` `10` band (`B01–B06` reflektansi + `B07, B13, B14, B15` TB Kelvin) + `t-10/30/40` × `6` band (`B03, B04, B05, B07, B13, B15`) = **`28` kanal** (georeferensi `pipeline/navigasi_ahi.py`). Header H8 `2019` `B05/B06/B14/B15` terverifikasi langsung (`cwl=1,6101 / 2,2568 / 11,2395 / 12,3806 µm`).
- **Estimasi (`scripts/segmentasi_s1/unduh_dan_bangun_s1.py --estimasi`, `125` adegan = `117` multi-seg + `8` single-seg `2019`):**
  - Ukuran mentah: **`581,9 MB`/adegan** (multi-seg `S0510+S0610`) | **`830,4 MB`/adegan** (single-seg `2019`) → total **`74,73 GB`**.
  - Ukuran `.npz` `v2_28` terkompresi (ekstrapolasi terukur `p3c` `3,30 MB/patch × 28/15`): **`5,15 GB`** (wilayah target saja, `836` patch) atau **`10,78 GB`** (kedua wilayah).
  - **Ruang disk kosong saat ini:** `D:` **`9,87 GB`**, `C:` **`1,98 GB`**. **Raw `74,73 GB` TIDAK muat di `D:`** → mode streaming `--hapus-mentah` (puncak `D:` **`5,98 GB`**) **WAJIB** dipakai (atau disk eksternal / Kaggle).
  - **Estimasi waktu unduh:** pada throughput terukur `1,02 MB/s` (6 *worker*), total **`~20,35 jam`** untuk 125 adegan. Unduhan massal **belum dijalankan**.

---

## 5. Alat Anotasi & Kerangka Kaggle

- **`docs/PROTOKOL_ANOTASI_v2.md`** (baru, tidak menimpa v1): definisi `asap pasti / ragu / bukan`, batas difus, awan tipis/sirus, aturan *sun glint* `< 35°`, serta anotasi *blind*.
- **Skrip siap pakai (`scripts/segmentasi_s1/`):**
  - `buat_quicklook.py`: panel 2×2 *blind* (`RGB` tetap, `B13`, `B07-B13`, awan dingin `<265 K`, kontur pantai, kisi lintang-bujur, penanda *glint*, + `.pgw`/`.prj`/GeoJSON kosong). Sudah diuji visual pada demo G2 lama (`kalteng_2023-10-02`).
  - `qc_anotasi_s1.py`: statistik piksel per kelas, status kosong vs hilang, `ragu=null`, peringatan awan dingin (`> 1,0%` atau `> 20 px`).
  - `iaa_s1.py`: IoU, Dice, Cohen's kappa & masker konsensus untuk 10 adegan ganda.
  - `unduh_dan_bangun_s1.py`: unduh streaming + rakit `manifest.json` Kaggle.
- **Kerangka Kaggle:** [`pilot/s1_latih_kaggle_kerangka.ipynb`](../../pilot/s1_latih_kaggle_kerangka.ipynb) (tanpa pelatihan, tanpa token/kunci, dilengkapi penjaga SHA-256 & gerbang `IZINKAN_EVAL_UJI_SATU_KALI = False`).
- **Kuota resmi Kaggle (dibuka langsung via browser `2026-12-26`):**
  - `https://www.kaggle.com/docs/efficient-gpu-usage`: `"You can use up to a quota limit per week of GPU. The quota resets weekly and is 30 hours or sometimes higher depending on demand and resources"`; `"Stop interactive sessions prior to closing the window. Interactive sessions remain active until they reach the 60 minute idle timeout limit."`
  - `https://www.kaggle.com/docs/notebooks`: `"12 hours execution time for CPU and GPU notebook sessions and 9 hours for TPU notebook sessions"`; `"While editing a Notebook, you are provided with 20 minutes of idle time for your interactive session."`; GPU tercantum: `NVIDIA Tesla P100` dan `T4 x2` (`"2 Nvidia Tesla T4 GPUs"`). *(Perhatikan perbedaan teks resmi idle timeout: `20` vs `60` menit antar dua halaman.)*
  - `https://www.kaggle.com/docs/datasets`: `"200GB per dataset limit"`, `"200GB max private datasets"`, `"A max of 50 top-level files"`.

---

## 6. Hipotesis yang Akan Diuji di Fase S2 (Catatan, Bukan Pekerjaan S1)

1. Apakah fitur fisik multi-band/termal/temporal sederhana (`B07-B13`, *split-window* `B13-B15`, `B13-B14`, SWIR `B05/B06`, std temporal) pada model tabular sudah cukup memenuhi Opsi B, atau apakah U-Net multi-band multi-waktu memberi kenaikan `ΔIoU` yang bermakna pada uji berpasangan?
2. Apakah IoU rendah pada AUC tinggi yang teramati di audit S0 (`kalteng_2019-09-24`) disebabkan oleh batas label kabur/ragu, kalibrasi probabilitas, atau pergeseran domain antar-adegan/sensor (H8 vs H9)?
3. Seberapa besar penurunan kinerja pada adegan sore ber-*sun glint* (`glint < 35°`) dibanding slot pagi/siang?

---

## 7. Penyimpangan & Pertanyaan Terbuka

**Penyimpangan:** (1) CAMS (Copernicus rev. 12) belum diunduh karena tidak ada kunci ADS di shell (tanpa membaca `.env`/`.cdsapirc`); stratifikasi memakai cache NASA FIRMS + `B13` AWS aktual; (2) Cache FIRMS `2026` hanya mencakup `2026-11-24..2026-12-23` NRT sehingga `2026-01..2026-11-23` berstatus `tidak_tersedia_lokal` (ditempatkan di `latih_val_v1`); (3) `5/160` kandidat AWS gagal verifikasi (`3` timeout + `2` `b13_tidak_ditemukan`); (4) Range-fetch `200 KB` header H9 `S0510` gagal batas blok `bzip2`, sementara header H8 `2019` (`B05/B06/B14/B15`) dan berkas penuh H9 `B13` berhasil; (5) Dokumentasi resmi Kaggle menampilkan ketidakkonsistenan idle timeout (`20` vs `60` menit); (6) `D:` hanya kosong `9,87 GB` sehingga unduhan 125 adegan wajib mode streaming `--hapus-mentah` atau disk eksternal/Kaggle.

**Pertanyaan terbuka:** (1) Siapa **anotator kedua** untuk 10 adegan ganda (`[ISI-pengguna]`)? (2) Apakah unduhan streaming `~74,7 GB` (`~5,15 GB` `.npz`, `~20 jam` pada `1,02 MB/s`) akan dijalankan di laptop `D:` atau di mesin/jaringan lebih cepat? (3) Jadwal gelombang anotasi Nagata (`25`/minggu: minggu 1–2 `uji_v1` *blind* lalu minggu 3–5 `latih_val_v1` — atau `latih_val_v1` lebih dulu?). (4) Apakah `C2` mendapat izin resmi tetap dari rekan pelatih untuk evaluasi *baseline* wajib S2 dengan perbaikan jahitan *softmax*?
