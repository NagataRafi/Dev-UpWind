# Draf Protokol Terkunci Evaluasi Indeks Kerawanan Api v2 (3 Pulau — Sumatra, Kalimantan, Papua)

> **STATUS: HANYA DRAF (`DRAF_BELUM_TERKUNCI`, `2.0.0-draft.2`) — BELUM FINAL.**  
> Dokumen ini **belum terkunci** sampai pemilik proyek meninjau dan menulis kalimat persetujuan eksplisit **`"protokol disetujui, kunci"`**. Evaluasi periode uji `2026` **DILARANG** dijalankan sebelum penguncian resmi dilakukan pada commit terpisah.

---

## 1. Identitas Draf, Gerbang Pengaman, dan Prosedur Penguncian

- **Berkas konfigurasi draf:** `config/kerawanan_protokol_v2.json` (`config_version: 2.0.0-draft.2`)
- **Hash SHA-256 draf `config/kerawanan_protokol_v2.json` (belum final):**  
  `ea108ab3db51014dfddee8568f608a54e26c52548918042104aba7be2f98796f`
- **Gerbang kode wajib:** `IZINKAN_EVAL_UJI_SATU_KALI = False` (di `config/kerawanan_protokol_v2.json` dan wajib ditanam sebagai konstanta pelindung di kode evaluasi v2). Evaluasi uji `2026` wajib melempar galat bila:
  1. `IZINKAN_EVAL_UJI_SATU_KALI` bukan `True`, **atau**
  2. `status_protokol` bukan `"TERKUNCI"`, **atau**
  3. SHA-256 `config/kerawanan_protokol_v2.json` tidak cocok dengan hash final yang disetujui pemilik, **atau**
  4. Berkas tanda eksekusi tunggal (`jejak_uji_v2_selesai.json`) sudah ada (menegakkan aturan **uji dilakukan SATU KALI**).
- **Prosedur penguncian (menunggu perintah pengguna):** Hanya setelah pengguna menulis **`"protokol disetujui, kunci"`**, agen akan mengubah `status_protokol` menjadi `"TERKUNCI"`, menghitung hash SHA-256 final `config/kerawanan_protokol_v2.json` dan `docs/protokol_kerawanan_v2.md`, mencatatnya di dokumen ini serta `Changelog.md`, lalu membekukan protokol tanpa perubahan lebih lanjut.
- **Rujukan audit kelayakan:** `docs/laporan/2026-12-26_kerawanan-k0-audit.md`.

---

## 2. Pembagian Periode, Zona Waktu, dan Aturan Anti-Kebocoran

- **Zona waktu:** **UTC** (`00:00–24:00 UTC` = `07:00–07:00 WIB` / `08:00–08:00 WITA` / `09:00–09:00 WIT`), konsisten penuh dengan `kerawanan v1` (`pipeline/kerawanan.py`, `docs/METODE_KERAWANAN.md`) serta siklus prakiraan `00:00 UTC` CDS ERA5-Land.

| Tahap | Rentang Tanggal (UTC) | Peran & Batasan |
| :--- | :--- | :--- |
| **Warm-up fitur** | `2018-12-01` s.d. `2018-12-31` | Hanya menginisialisasi jendela 30 hari hotspot & 14 hari hujan/CDD untuk awal Januari `2019`; tidak ikut fitting maupun evaluasi. |
| **Pengembangan & kalibrasi** | **`2019-01-01` s.d. `2025-12-31`** (`7` tahun penuh) | Tahun `2019` adalah tahun kalender penuh terawal untuk sensor tunggal **VIIRS NOAA-20** (tersedia sejak `2018-04-01`; S-NPP berhenti `2026-11-02`). Tahun **`2023–2025` telah dilihat pada backtest v1** sehingga wajib masuk pengembangan/kalibrasi dan **TIDAK** diperlakukan sebagai uji. |
| **Validasi internal pemilihan varian** | **Rolling-origin `2023–2025`** (utama):<br>• `2019–2022 → 2023`<br>• `2019–2023 → 2024`<br>• `2019–2024 → 2025` | Minimal `4` tahun latih (mencakup El Niño `2019` + La Niña `2020–2022`, selaras periode awal v1). Dipakai untuk memilih **1 varian per pulau** dari `{V0..V4}` tanpa menyentuh `2026`. Diagnostik sekunder: `2019–2021 → 2022` dan *leave-one-year-out* (LOYO) 7 lipatan (`2019..2025`). |
| **PERIODE UJI TERKUNCI** | **`2026-01-01` s.d. `2026-11-30`** (`11` bulan) | Belum pernah dihitung metriknya. Dijalankan **SATU KALI SAJA**, **hanya untuk `V0` dan 1 varian terpilih per pulau**. Target `h = 1..3` dibatasi `<= 2026-11-30`. |

**Aturan anti-kebocoran:**
1. Seluruh fitur hotspot (`30` hari untuk `riwayat_hotspot`/`B1`, `7` hari untuk `B3_pers7`) ketat memakai tanggal UTC `< t` (`[t-30, t-1]` / `[t-7, t-1]`) untuk semua `h = 0..3`.
2. Seluruh fungsi fitting (normalisasi, ambang kelas, bobot, klimatologi `B2`, pemetaan kuantil) wajib menolak tanggal `>= 2026-01-01` dengan `ValueError`.
3. Komponen hilang = `null` (`tidak_ada_data`), bukan `0`.

---

## 3. Resolusi, Cakupan 3 Pulau, dan Skala Fisik Komponen (Derajat & Kilometer)

- **Resolusi pilihan utama:** **`0,10° × 0,10°`** (~`11,13 km × 11,13 km` di ekuator, `1° = 111,32 km`), sejajar dengan grid resmi CDS `reanalysis-era5-land` (`0,1°`, native `9 km`) dan ECMWF Open Data IFS (`0,1°`, `~9 km`). Alternatif bersyarat bila operasional harus murni memakai Open-Meteo Free Tier (`<= 10.000` call/hari): **`0,125°`** (`7.364` sel darat).
- **Jumlah sel darat nyata** (Natural Earth 1:10m Admin 1 `v5.1.1`, Public Domain, `iso_a2 == "ID"`, ditambah filter air `ambang_sm_air_m3m3 = 0,005`):
  - **Sumatra** (10 provinsi): **`3.842`** sel (`0,10°`) / `2.454` (`0,125°`)
  - **Kalimantan (ID)** (seluruh provinsi ID): **`4.333`** sel (`0,10°`) / `2.782` (`0,125°`)
  - **Papua (ID)** (seluruh provinsi ID di Pulau Papua): **`3.309`** sel (`0,10°`) / `2.128` (`0,125°`)
  - **Total 3 pulau:** **`11.484`** sel (`0,10°`) / `7.364` (`0,125°`)

### Skala Fisik Setiap Komponen (Dinyatakan dalam Derajat & Kilometer, Bukan Jumlah Sel)

| Komponen / Baseline | Skala Fisik di v1 (`0,25°`) | Skala Fisik di v2 (`0,10°`) | Padanan Kernel / Resolusi & Alasan |
| :--- | :--- | :--- | :--- |
| **`defisit_hujan`** (`hujan_14h_mm`) | Sel `0,25° × 0,25°` (`27,83 × 27,83 km`), jumlah 14 hari UTC `[d-13, d]` | Grid `0,10° × 0,10°` (`11,13 × 11,13 km`); **forcing fisik efektif ERA5 `0,25°` (`27,83 km`)**, jumlah 14 hari UTC | Skala waktu identik (`14` hari UTC); forcing atmosfer ERA5-Land tetap berasal dari ERA5 `0,25°`. |
| **`cdd`** (`cdd_hari`) | Sel `0,25° × 0,25°` (`27,83 km`), maks `14` hari, ambang `1,0 mm/hari` | Grid `0,10° × 0,10°` (`11,13 km`); **forcing fisik efektif `0,25°` (`27,83 km`)**, maks `14` hari, ambang `1,0 mm/hari` | Definisi ambang hujan berarti & jendela 14 hari identik dengan v1. |
| **`kekeringan_tanah`** (`soil_moisture_0_7cm_m3m3`) | Sel `0,25°` (`27,83 km`), lapisan `0–7 cm`, rata-rata 24 jam UTC | Grid `0,10°` (`11,13 km`), **resolusi asli ERA5-Land `~9 km`**, lapisan `0–7 cm`, rata-rata 24 jam UTC | Mengikuti peningkatan resolusi native model permukaan ERA5-Land (`~9 km`). |
| **`suhu_maks`** (`suhu_maks_c`) | Sel `0,25°` (`27,83 km`), tinggi `2 m`, maksimum 24 jam UTC | Grid `0,10°` (`11,13 km`), **resolusi asli ERA5-Land `~9 km`**, tinggi `2 m`, maksimum 24 jam UTC | Mengikuti peningkatan resolusi native ERA5-Land (`~9 km`). |
| **`riwayat_hotspot`** (`hotspot_30h_log1p`) & **`B1`** | Kotak **`0,75° × 0,75°`** (**`83,49 × 83,49 km`**, setengah-lebar `±0,375°` ≈ `±41,75 km`; `3×3` sel pada `0,25°`), 30 hari `< t`, `log1p` | Kotak **`0,70° × 0,70°`** (**`77,92 × 77,92 km`**, setengah-lebar `±0,35°` ≈ `±38,96 km`), 30 hari `< t`, `log1p` | Padanan ganjil terdekat pada `0,10°` adalah kernel **`7×7` sel** (`k = 3`, pusat-ke-pusat maks `0,30°` ortogonal). Selisih linear hanya **`-6,7%`** (luas `87,1%` dari `0,75° × 0,75°`), jauh lebih dekat dibanding `5×5` (`0,50°`, `-33,3%`) maupun `9×9` (`0,90°`, `+20,0%`). *(Bila alternatif `0,125°` dipilih: `5×5` sel = `0,625°` [`-16,7%`] atau `7×7` = `0,875°` [`+16,7%`], pilih `5×5`.)* |
| **Baseline `B3_pers7`** (persistensi lokal 7 hari) | *(Baru di v2)* | Kotak **`0,30° × 0,30°`** (**`33,40 × 33,40 km`**, setengah-lebar `±0,15°` ≈ `±16,70 km`), `7` hari `< t`, `log1p` | Kernel `3×3` sel pada `0,10°`: mengukur kebakaran aktif lokal minggu berjalan (lebih lokal daripada jendela `0,70°` / 30 hari milik `B1`). |
| **Target `y(sel, d)`** | Agregasi titik VIIRS `375 m` ke sel `0,25°` (`27,83 km`), biner `>= 1` | Agregasi titik VIIRS `375 m` ke sel `0,10°` (`11,13 km`), biner `>= 1` | Titik `375 m` selalu dilaporkan sebagai agregasi sel `0,10°`, bukan prakiraan `375 m`. |

> **Catatan penting perubahan definisi `V0`:** Penyamakan skala fisik kernel `riwayat_hotspot` dari `3×3` sel (`0,25°` = `0,75°`) menjadi `7×7` sel (`0,10°` = `0,70°`) mengubah definisi harfiah jumlah sel v1. Oleh karena itu, **`V0` dinyatakan resmi sebagai `"v1 diperluas, skala disamakan"`** (bobot sama rata `0,20`, normalisasi & kelas gabungan 3 pulau, dengan skala fisik kernel hotspot disamakan ke `~0,70°`).

---

## 4. Sumber Data Resmi: Verifikasi Variabel CDS ERA5-Land & Status FIRMS SP/NRT/S-NPP

Seluruh kutipan di bawah diverifikasi verbatim pada **`2026-12-27`**.

### 4.1 Variabel Resmi CDS ERA5-Land (`reanalysis-era5-land`) & Penurunan Harian UTC
- **Sumber resmi:** Katalog Copernicus CDS API (`https://cds.climate.copernicus.eu/api/catalogue/v1/collections/reanalysis-era5-land`, `form.json` & `layout.json`, DOI `10.24381/cds.e2161bac`, lisensi `CC-BY-4.0`, diakses `2026-12-27`).
- **Tiga variabel resmi API CDS:**
  1. **`total_precipitation`** (grup *Wind, Pressure and Precipitation*, satuan asli **`m`**) — kutipan verbatim:
     > *"This variable is accumulated from the beginning of the forecast time to the end of the forecast step. The units of precipitation are depth in metres."*
     - **Aturan penurunan curah hujan harian UTC (`precip_sum_mm`) — KRITIS (berbeda dari ERA5 single-levels!):** Pada ERA5-Land per jam, `total_precipitation` terakumulasi berjalan sejak awal siklus prakiraan **`00:00 UTC`** (`step 01..24`). Oleh karena itu, total curah hujan harian UTC untuk tanggal `d` (`00:00–24:00 UTC`) diambil dari nilai pada stempel **`(d + 1)T00:00:00Z`** (`step 24`), lalu dikalikan **`1.000,0`** menjadi `mm` (dengan `max(0.0, val)` terhadap derau numerik sangat kecil) — **DILARANG menjumlahkan 24 nilai per jam seperti ERA5 single-levels** karena akan menggelembungkan hujan harian ~12×! (Wajib dicek silang lewat de-akumulasi `sum(tp[h] - tp[h-1])` dan verifikasi terhadap Open-Meteo `era5` saat K2.)
  2. **`2m_temperature`** (grup *Temperature*, satuan asli **`K`**) — kutipan verbatim:
     > *"Temperature of air at 2m above the surface of land, sea or in-land waters... Temperature measured in kelvin can be converted to degrees Celsius (°C) by subtracting 273.15."*
     - **Penurunan suhu maksimum harian UTC (`tmax_c`):** nilai maksimum dari 24 nilai sesaat pada tanggal UTC `d` (`dT00:00:00Z..dT23:00:00Z`, syarat minimal `>= 18/24` jam valid), dikurangi **`273,15`**.
  3. **`volumetric_soil_water_layer_1`** (grup *Soil Water*, satuan asli **`m³ m⁻³`**) — kutipan verbatim:
     > *"Volume of water in soil layer 1 (0 - 7 cm) of the ECMWF Integrated Forecasting System. The surface is at 0 cm."*
     - **Penurunan kelembapan tanah harian UTC (`sm_mean_m3m3`):** rata-rata aritmetika dari 24 nilai sesaat pada tanggal UTC `d` (`dT00:00:00Z..dT23:00:00Z`, syarat minimal `>= 18/24` jam valid); nilai `< 0,005 m³/m³` disaring menjadi `null` (sel air).

### 4.2 Status NASA FIRMS (`VIIRS_NOAA20_SP`, `VIIRS_NOAA20_NRT`, dan Berhentinya `S-NPP`)
- **Sumber resmi:** NASA LANCE FIRMS FAQ (`https://www.earthdata.nasa.gov/data/tools/firms/faq`, pembaruan situs `Dec. 23, 2026`, diakses `2026-12-27`).
- **Konfirmasi resmi berhentinya VIIRS S-NPP (`2026-11-02`):**
  > *"Production and delivery of new FIRMS active fire data, imagery, and other datasets from the Suomi National Polar-orbiting Partnership (Suomi NPP) satellite ceased at 15:40 Universal Time (UTC) on November 2, 2026."*
  > *"VIIRS S-NPP data are available from 20 January 2012 to November 2, 2026"*
- **Konfirmasi resmi VIIRS NOAA-20 & jeda Standard Processing (`VIIRS_NOAA20_SP`):**
  > *"VIIRS NOAA-20 data are available from 1 April 2018 to the present"*
  > *"Standard / ML Product: Uses fully processed satellite position data. Please note: FIRMS uses the monthly summary 'ML' files instead of the standard Level 2 products. These are usually available with a 2-3 month lag."*
  > *"They have an additional layer of Quality Control provided by the Principal Investigator and are available through FIRMS with a 2-3 month lag."*
- **Konfirmasi resmi definisi `confidence` VIIRS (`nominal`, `high` lolos; `low` dibuang):**
  > *"Low confidence daytime fire pixels are typically associated with areas of Sun glint and lower relative temperature anomaly (<15 K) in the mid-infrared channel I4. Nominal confidence pixels are those that are free of potential Sun glint contamination during the day and marked by strong (>15 K) temperature anomaly in either day or nighttime data. High confidence fire pixels are associated with day or nighttime saturated pixels."*
- **Apakah `VIIRS_NOAA20_SP` mencakup sampai `2026-11-30`?**
  - **TIDAK per Desember 2026.** Karena jeda resmi 2–3 bulan pada produk `ML`/`SP` (dan terverifikasi pada `/api/data_availability` 23 Des 2026 di `config/kerawanan.json` bahwa `VIIRS_NOAA20_SP` baru berakhir `2026-09-30`), ekor periode uji **`2026-10-01` s.d. `2026-11-30`** belum tersedia dalam `VIIRS_NOAA20_SP` sampai sekitar Februari–Maret 2027.
- **Aturan protokol untuk transisi `SP` → `NRT` pada periode uji `2026`:**
  - Sensor fisik tetap **satu sensor tunggal (`VIIRS NOAA-20`)**; tidak mencampur S-NPP maupun NOAA-21.
  - **`2018-12-01` s.d. tanggal akhir `SP` terbaru** (diperiksa via `/api/data_availability` saat eksekusi K2; per Des 2026: `2026-09-30`): memakai **`VIIRS_NOAA20_SP`**.
  - **Ekor uji (per Des 2026: `2026-10-01` s.d. `2026-11-30`) dan operasi harian:** memakai **`VIIRS_NOAA20_NRT`**. *(Alternatif: bila pemilik memilih menunda uji `2026` sampai ~Feb–Mar 2027 agar 100% memakai `VIIRS_NOAA20_SP`, periode uji tidak berubah dan seluruh 11 bulan memakai `SP`.)*
  - **Dampak pada konsistensi (berdasar kutipan resmi FIRMS FAQ):** algoritma deteksi Level-2 inti identik (*"core algorithms for MODIS and VIIRS active fire products (Level 2) remain identical"*), galat geolokasi tambahan NRT umumnya `< 100 m` (`<<` sel `11,13 km`) kecuali `< 2` jam pasca-manuver wahana, tetapi NRT belum memiliki penyaringan QA granul hilang/manuver maupun atribut `type` statis. Untuk transparansi, evaluasi uji `2026` **wajib melaporkan diagnostik terpisah untuk sub-periode `SP` (`Jan–Sep 2026`) vs `NRT` (`Okt–Nov 2026`)**.

---

## 5. Himpunan 5 Varian Pra-Registrasi & Aturan Pemilihan Varian per Pulau

### 5.1 Daftar 5 Varian (Urutan Kesederhanaan: `V0 < V1 < V2 < V3 < V4`)

| ID | Urutan Parsimoni | Nama & Definisi |
| :--- | :---: | :--- |
| **`V0`** | `0` (paling sederhana) | **`v1 diperluas, skala disamakan`** — bobot sama rata `0,20`, normalisasi `p01–p99` & ambang kelas `p50`/`p80` gabungan 3 pulau, dengan kernel `riwayat_hotspot` disamakan ke skala fisik v1 (`0,70°` / `7×7` sel pada `0,10°`). |
| **`V1`** | `1` | **Kelas & normalisasi per pulau** — bobot sama rata `0,20`, normalisasi `p01–p99` & ambang kelas `p50`/`p80` terpisah per pulau (`sumatra`, `kalimantan`, `papua`). |
| **`V2`** | `2` | **`V1` + bobot terkalibrasi per pulau** — bobot 5 komponen non-negatif (`w_i >= 0, sum w_i = 1`) dipelajari per pulau lewat regresi logistik L2 pada data latih `<= 2025`. |
| **`V3`** | `3` | **`V2` + bobot terpisah musim kemarau (`Jun–Okt`) vs basah (`Nov–Mei`)** per pulau. |
| **`V4`** | `4` (paling kompleks) | **`V2` berbasis anomali cuaca bulanan** — komponen cuaca dinormalisasi terhadap distribusi bulan kalender yang sama per pulau (`<= 2025`) lalu diboboti L2 non-negatif per pulau. |

*(Lapisan tambahan K0f — gambut/tutupan lahan — TIDAK masuk dalam `V0..V4` dan tetap berstatus fitur belum divalidasi.)*

### 5.2 Aturan Pemilihan Varian (Eksplisit, Anti-Overfitting)

1. **Periode & skema validasi pemilihan:** Dilakukan **terpisah per pulau** hanya pada periode pengembangan `2019–2025` menggunakan **rolling-origin `2023–2025`** (`2019–2022 → 2023`, `2019–2023 → 2024`, `2019–2024 → 2025`).
2. **SATU metrik utama seleksi:**  
   $$M_{\text{seleksi}}(\text{pulau}, V) = \frac{1}{4}\sum_{h=0}^{3} \text{PR-AUC}_{\text{agregat(pulau,bulan), berbobot-positif}}(\text{pulau}, V, h; \text{rolling-origin } 2023\text{–}2025)$$
   dengan **syarat kelayakan awal**: varian harus menghasilkan frekuensi kejadian teramati yang monoton ketat antar kelas (`tinggi > sedang > rendah`) pada validasi rolling-origin.
3. **Aturan seri (mengutamakan varian lebih sederhana):**  
   Bandingkan secara berurutan dari varian paling sederhana (`V0 < V1 < V2 < V3 < V4`). Varian lebih kompleks `V_b` hanya menggantikan kandidat sederhana `V_a` apabila **KEDUA** syarat terpenuhi:
   - Selisih titik $M_{\text{seleksi}}(V_b) - M_{\text{seleksi}}(V_a) > \mathbf{0,002}$, **DAN**
   - Batas bawah **CI 95% bootstrap blok spasial-mingguan** untuk selisih $M_{\text{seleksi}}(V_b) - M_{\text{seleksi}}(V_a)$ bernilai **`> 0,0`**.  
   Bila selisih `<= 0,002` **atau** CI 95% mencakup nol, dinyatakan **seri** dan **varian lebih sederhana wajib dipilih**.
4. **Cakupan uji terkunci `2026`:** Setelah 1 varian terpilih per pulau dikunci (parameter dilatih ulang penuh pada `2019–2025`), evaluasi uji terkunci `2026-01-01..2026-11-30` dijalankan **HANYA untuk `V0` dan 1 varian terpilih per pulau** (bila terpilih `V0`, hanya `V0` yang diuji pada pulau itu). **Tidak boleh menambah varian baru atau memilih ulang setelah melihat hasil uji `2026`.**

---

## 6. Baseline, Metrik, Bootstrap, Kriteria Keberhasilan Numerik per Pulau, dan Kriteria Tidak Lolos

- **Tiga Baseline:** `B1` (riwayat hotspot 30 hari, `0,70° × 0,70°`, `< t`), `B2` (klimatologi sel-bulan `2019–2025`, Laplace `alpha = 0,5`), `B3_pers7` (persistensi lokal 7 hari, `0,30° × 0,30°`, `< t`).
- **Metrik utama:** `PR-AUC` dan `ROC-AUC` dihitung per pasangan `(pulau, bulan)` dengan syarat `>= 10` sel-hari positif dan `>= 10` sel-hari negatif, lalu dirata-ratakan **berbobot jumlah positif** (agar laju dasar rendah pada `0,10°` tidak mendistorsi evaluasi), beserta `ΔPR` dan `ΔROC` terhadap `B1`, `B2`, dan `B3_pers7`.
- **Metrik sekunder:** rata-rata agregat tak-berbobot, `PR-AUC`/`ROC-AUC` *pooled* per pulau, *precision/recall/lift* kelas `tinggi` (`>= p80`), rasio `tinggi / rendah`, serta diagnostik terpisah sub-periode `2026` `SP` vs `NRT`.
- **Bootstrap CI 95%:** **blok spasial-mingguan** (seluruh sel dalam 1 pulau × 1 minggu kalender `7` hari; `n_iter = 2.000`, `seed = 42`) sebagai unit utama, ditambah uji sensitivitas blok `(sel + minggu)` sebagai sekunder.
- **Strata wajib:** pulau (`sumatra`, `kalimantan`, `papua`), musim (`kemarau Jun–Okt`, `basah Nov–Mei`), horizon (`h0..h3`), dan sub-periode FIRMS `2026` (`SP` vs `NRT`).

### 6.1 Kriteria Keberhasilan Numerik per Pulau (Ditulis di Muka — Uji Tunggal `2026`)

Suatu pulau dinyatakan **LOLOS PENUH** (untuk varian terpilih pada pulau itu) bila **seluruh 4 syarat berikut** terpenuhi pada **semua horizon `h = 0, 1, 2, 3`**:
1. **`ΔROC (Varian − B1)` batas bawah CI 95% `> 0,0`** — *alasan:* membuktikan komponen cuaca benar-benar menambah daya peringkat di atas riwayat hotspot 30 hari secara signifikan secara statistik (konsisten dengan gerbang ROC v1).
2. **`ΔPR (Varian − B1)` estimasi titik `>= 0,0` DAN batas bawah CI 95% `>= -0,003`** — *alasan:* memastikan tidak ada degradasi presisi-recall pada kelas minoritas; toleransi bawah diperketat dari `-0,005` (v1 `0,25°`) menjadi `-0,003` karena laju dasar `0,10°` turun ~3–6×.
3. **`ΔROC (Varian − B3_pers7)` batas bawah CI 95% `> 0,0`** — *alasan:* membuktikan indeks tidak sekadar meniru kebakaran aktif lokal 7 hari terakhir.
4. **Monotonisitas kelas ketat (`frekuensi tinggi > sedang > rendah`) DAN rasio `frekuensi(tinggi) / frekuensi(rendah) >= 3,0`** — *alasan:* menjamin pembedaan kelas tampilan dasbor bermakna secara praktis (pada v1 `0,25°`, rasio `tinggi/rendah` adalah `11,71% / 0,49% ≈ 23,7×`; ambang `>= 3,0` adalah batas minimal konservatif untuk pulau ber-laju-dasar rendah seperti Papua).

### 6.2 Posisi Jujur terhadap `B2` & Kriteria "Tidak Lolos" (Klaim Terbatas)

- **Tidak menjanjikan mengalahkan `B2`:** `ΔPR` dan `ΔROC` terhadap klimatologi `B2` dilaporkan apa adanya beserta CI 95%. Keunggulan atas `B2` hanya boleh diklaim bila batas bawah CI 95% `ΔPR (Varian − B2) > 0,0`.
- **Kriteria TIDAK LOLOS (klaim terbatas):**
  1. **Gagal salah satu syarat (1)–(4) pada satu atau lebih horizon `h = 0..3`:** pulau tersebut dinyatakan **`TIDAK LOLOS — belum memenuhi kriteria perluasan`**, **tidak** diaktifkan di dasbor operasional, dan dilaporkan jujur sebagai hasil negatif beserta akar penyebabnya.
  2. **Lolos syarat (1)–(4), tetapi kalah signifikan dari `B2`** (batas atas CI 95% `ΔPR (Varian − B2) < 0,0`) pada musim basah (`Nov–Mei`) atau pada pulau tertentu (mis. Papua): klaim dibatasi eksplisit hanya berlaku sebagai indikator relatif musim kemarau / tidak mengungguli pola musiman historis, dan peringatan tersebut wajib tampil di dasbor.
  3. **Bila varian terpilih gagal mengungguli `V0` pada uji `2026`:** gunakan `V0` (`v1 diperluas, skala disamakan`) sesuai prinsip parsimoni.

---

## 7. Rancangan Koreksi Kuantil IFS vs ERA5-Land (Bagian Terintegrasi Protokol)

Koreksi kuantil diperlakukan sebagai **bagian terpra-registrasi dari protokol** (bukan penyesuaian pasca-hasil) untuk mengendalikan pergeseran sumber antara data latih (`CDS ERA5-Land 0,1°`) dan cuaca operasional (`ECMWF IFS 0,1°` / `9 km`):

- **Periode kalibrasi:** **`2022-01-01` s.d. `2025-12-31`** (`4` tahun penuh tumpang tindih antara `ERA5-Land` dan `ECMWF IFS Historical Forecast`, mencakup tahun basah `2022` dan El Niño kuat `2023`; **dilarang menyentuh `2026`**).
- **Strata kalibrasi:** **Terpisah per pulau** (`sumatra`, `kalimantan`, `papua`), memperbaiki cacat v1 di mana pemetaan gabungan memperburuk distribusi cuaca kotak Riau.
- **Variabel kandidat yang dikoreksi:** `hujan_14h_mm`, `soil_moisture_0_7cm_m3m3`, `suhu_maks_c`, serta pemeriksaan bias material pada `precip_sum_mm` harian dan `cdd_hari` (kriteria bias material sama dengan v1: `|bias|/std > 0,25` atau `KS > 0,15` atau `rasio_std ∉ [0,80; 1,25]`).
- **Metode:** Pemetaan kuantil monoton **41 simpul** (`0,00; 0,025; ...; 1,00`), interpolasi linier sepotong-sepotong **tanpa ekstrapolasi** (nilai di luar rentang `2022–2025` dijepit ke simpul ujung dan ditandai `di_luar_rentang_kalibrasi`).
- **Validasi pra-kunci tanpa menyentuh `2026`:**
  - **Leave-One-Year-Out (LOYO) 4 lipatan pada `2022..2025`** (latih peta kuantil pada 3 tahun -> evaluasi OOS pada tahun ke-4 untuk `bias`, `|bias|/std`, `rasio_std`, `KS`, `% sel-hari terjepit`, serta selisih `PR-AUC` indeks `V0` dan varian terpilih memakai cuaca IFS terkoreksi vs ERA5-Land murni).
  - **Aturan terima per pulau–variabel (dikunci sebelum uji `2026`):** peta kuantil untuk `(pulau, variabel)` hanya diaktifkan bila menurunkan rata-rata `KS` dan `|bias|/std` OOS pada **minimal 3 dari 4 tahun LOYO** serta tidak menurunkan `PR-AUC` indeks `> 0,005` pada tahun ditahan. Bila justru memperburuk suatu variabel pada suatu pulau, variabel tersebut dibiarkan tanpa pemetaan untuk pulau itu.

---

## 8. Rencana Uji Prospektif & Operasional Harian (HANYA RENCANA — Uji Sekunder Terpisah)

Karena backtest retrospektif `2026` memakai reanalisis ERA5-Land (sehingga horizon `h = 1..3` tidak mengukur galat prakiraan cuaca operasional), dirancang **uji prospektif sekunder terpisah** (belum dibangun pada K1b):

1. **Penjadwalan terpisah di server:** Unit systemd baru **`upwind-kerawanan-prospektif.timer`** + **`.service`** berjalan **1×/hari pada `01:30 WIB` (`18:30 UTC`)**, `Nice=10`, `IOSchedulingClass=idle`, worker `<= 4` (`upwind-heavy`), **tidak memodifikasi `upwind-terkini.timer` maupun `nginx`**.
2. **Rantai operasional harian:** Mengambil prakiraan **`ECMWF IFS 0,1°`** (atau `Open-Meteo ecmwf_ifs` pada `0,125°` bila dipilih) + menerapkan peta koreksi kuantil per pulau yang telah terkunci + mengambil riwayat **`VIIRS_NOAA20_NRT` (`< t`)**, lalu menghitung skor **`V0` dan varian terpilih per pulau** untuk horizon `h = 0, 1, 2, 3`.
3. **Arsip hanya-tambah (*append-only*):** Setiap keluaran harian disimpan tak-diubah ke `~/upwind_data/kerawanan/arsip_prospektif/YYYY/MM/kerawanan_<pulau>_<YYYY-MM-DD>.json.gz` beserta baris log `manifest_sha256.jsonl` (stempel waktu UTC + hash SHA-256) yang hanya bertambah, sehingga waktu penerbitan terverifikasi terjadi **sebelum** tanggal target `t+1..t+3`.
4. **Periode & metrik uji prospektif sekunder:**
   - **Periode usulan:** **`2027-01-01` s.d. `2027-12-31`** (`1` tahun kalender penuh, dilaporkan terpisah dari uji retrospektif `2026`).
   - **Label evaluasi:** Dievaluasi pasca-kejadian terhadap **`VIIRS_NOAA20_SP`** (setelah jeda 2–3 bulan, dengan evaluasi awal berlabel `VIIRS_NOAA20_NRT` ditandai sementara).
   - **Metrik:** `PR-AUC` & `ROC-AUC` agregat wilayah-bulan per horizon **`h = 0, 1, 2, 3`** (mengukur degradasi nyata *lead-time* prakiraan cuaca), `ΔPR`/`ΔROC` vs `B1`, `B2`, `B3_pers7` dengan bootstrap blok spasial-mingguan, *precision/recall/lift* kelas `tinggi`, monotonisitas kelas, dan persentase sel-horizon `di_luar_rentang_kalibrasi`.
5. **Estimasi beban & dampak dasbor:**
   - **Beban server:** CPU `<= 4` core, puncak RAM `< 1,5 GiB`, durasi `< 3` menit/hari; arsip gzip `~0,9–1,4 MiB/hari` (`~330–500 MiB/tahun` untuk 3 pulau).
   - **Ukuran JSON & dasbor (bila kelak lolos ke dasbor):** Skema `kerawanan_v2` columnar/array menghasilkan `~1,2–2,0 MiB` mentah / `~250–450 KiB` gzip per pulau (vs `~16,4 MiB` jika memakai skema v1 mentah pada `11.484` sel), dirender via **Leaflet Canvas (`L.canvas()`)**, pemilih 3 pulau, default mati, dengan peringatan non-probabilitas/non-resmi (BMKG & SiPongi+).
