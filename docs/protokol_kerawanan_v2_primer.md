# Protokol Kerawanan Api v2 — Bagian PRIMER (3 Pulau: Sumatra, Kalimantan, Papua)

> **STATUS: `TERKUNCI` (`2.0.0`, dikunci `2026-12-27` berdasarkan persetujuan eksplisit pengguna `"protokol disetujui, kunci"`).**  
> **Kebijakan perubahan:** Bagian **PRIMER TIDAK BOLEH DIUBAH** setelah berstatus `TERKUNCI`. Setiap perubahan pada `config/kerawanan_protokol_v2_primer.json` maupun dokumen ini akan menggagalkan uji integritas hash terkunci di `eval/test_kerawanan_k0.py`.
> - Cek ketersediaan live `VIIRS_NOAA20_SP` lewat `/api/data_availability`: selesai `2026-12-27T02:18:58Z` (`max_date = 2026-09-30`, menunggu hingga mencakup `2026-11-30`, batas waktu `2027-03-31`).
> - Uji saniti hujan tiga arah K1e: selesai `2026-12-27` (gerbang `CDS ERA5-Land` vs `CDS ERA5 0,25°` **GAGAL** `r_sel_hari = 0,7265 < 0,80`, tidak dilonggarkan; Opsi Cadangan K1e diterapkan sebelum ada metrik kerawanan maupun uji `2026`).
> - Persetujuan pengguna: **`"protokol disetujui, kunci"`** (`2026-12-27`).
>
> Bagian operasional, koreksi kuantil IFS, dan uji prospektif `2027` dipisahkan ke dokumen **SEKUNDER** (`docs/protokol_kerawanan_v2_sekunder.md`) yang tetap berstatus draf dan boleh diamendemen berhash sampai `2027-01-01`.

---

## 1. Identitas, Hash Final Terkunci, dan Gerbang Kode Pengaman

- **Berkas konfigurasi PRIMER:** `config/kerawanan_protokol_v2_primer.json` (`2.0.0`, `status_protokol = "TERKUNCI"`)
- **Hash SHA-256 FINAL TERKUNCI `config/kerawanan_protokol_v2_primer.json`:**  
  `13855eb3cc0799c159200fd3d10c7904d3abde7614241c87df09fb591f60a66f`
- **Hash SHA-256 FINAL TERKUNCI dokumen ini (`docs/protokol_kerawanan_v2_primer.md`):** dicatat dan dipaku pada manifes indeks `config/kerawanan_protokol_v2.json`, `docs/protokol_kerawanan_v2.md`, `eval/test_kerawanan_k0.py`, serta `Changelog.md`.
- **Gerbang kode wajib:** **`IZINKAN_EVAL_UJI_SATU_KALI = False`** (tetap `false` setelah status dikunci menjadi `TERKUNCI`, sampai eksekusi tunggal uji `2026` secara eksplisit diotorisasi). Evaluasi uji `2026` wajib menolak berjalan bila:
  1. `IZINKAN_EVAL_UJI_SATU_KALI` bukan `True`, **atau**
  2. `status_protokol` bukan `"TERKUNCI"`, **atau**
  3. SHA-256 `config/kerawanan_protokol_v2_primer.json` atau `docs/protokol_kerawanan_v2_primer.md` tidak cocok dengan hash final terkunci, **atau**
  4. Syarat waktu uji FIRMS `VIIRS_NOAA20_SP` (Bagian 3) belum terpenuhi, **atau**
  5. Berkas jejak eksekusi tunggal (`jejak_uji_v2_selesai.json`) sudah ada.

---

## 2. Pembagian Periode, Zona Waktu, dan Anti-Kebocoran

- **Zona waktu:** **UTC** (`00:00–24:00 UTC` = `07:00–07:00 WIB` / `08:00–08:00 WITA` / `09:00–09:00 WIT`), konsisten penuh dengan `kerawanan v1`, akumulasi 1-jam CDS `reanalysis-era5-single-levels`, serta siklus `00:00 UTC` CDS `reanalysis-era5-land`.

| Tahap | Rentang Tanggal (UTC) | Peran & Batasan |
| :--- | :--- | :--- |
| **Warm-up fitur** | `2018-12-01` s.d. `2018-12-31` | Inisialisasi jendela 30 hari hotspot & 14 hari hujan/CDD untuk awal Januari `2019`; tidak ikut fitting/evaluasi. |
| **Pengembangan & kalibrasi** | **`2019-01-01` s.d. `2025-12-31`** (`7` tahun penuh) | Tahun kalender penuh terawal untuk sensor tunggal **VIIRS NOAA-20** (tersedia sejak `2018-04-01`; S-NPP berhenti `2026-11-02 15:40 UTC`). Tahun **`2023–2025` sudah dipakai di v1**, sehingga masuk pengembangan dan **TIDAK** diperlakukan sebagai uji. |
| **Validasi internal pemilihan varian** | **Rolling-origin `2023–2025`** (utama):<br>• `2019–2022 → 2023`<br>• `2019–2023 → 2024`<br>• `2019–2024 → 2025` | Minimal `4` tahun latih (mencakup El Niño `2019` + La Niña `2020–2022`). Diagnostik sekunder: `2019–2021 → 2022` dan LOYO 7 lipatan (`2019..2025`). |
| **PERIODE UJI TERKUNCI** | **`2026-01-01` s.d. `2026-11-30`** (`11` bulan) | Belum pernah dihitung metriknya. Dijalankan **SATU KALI SAJA**, **hanya untuk `V0` dan 1 varian terpilih per pulau**. Target `h = 1..3` dibatasi `<= 2026-11-30`. |

**Aturan anti-kebocoran:** fitur hotspot ketat `< t` (`[t-30, t-1]` / `[t-7, t-1]` UTC) untuk semua `h = 0..3`; semua fungsi fitting menolak tanggal `>= 2026-01-01` dengan `ValueError`; data hilang = `null` (`tidak_ada_data`), bukan `0`.

---

## 3. Aturan Waktu Uji FIRMS (`VIIRS_NOAA20_SP`, Batas Waktu `2027-03-31`)

Sumber resmi: NASA LANCE FIRMS FAQ (`https://www.earthdata.nasa.gov/data/tools/firms/faq`, pembaruan situs `Dec. 23, 2026`, diakses `2026-12-27`) dan cek live `/api/data_availability` pada `2026-12-27T02:18:58Z`:
- **S-NPP berhenti `2026-11-02` (verbatim):** *"Production and delivery of new FIRMS active fire data, imagery, and other datasets from the Suomi National Polar-orbiting Partnership (Suomi NPP) satellite ceased at 15:40 Universal Time (UTC) on November 2, 2026."* · *"VIIRS S-NPP data are available from 20 January 2012 to November 2, 2026"* (terkonfirmasi live `VIIRS_SNPP_NRT max_date = 2026-11-02`).
- **Jeda `VIIRS_NOAA20_SP` (verbatim):** *"VIIRS NOAA-20 data are available from 1 April 2018 to the present"* · *"Standard / ML Product: Uses fully processed satellite position data. Please note: FIRMS uses the monthly summary 'ML' files instead of the standard Level 2 products. These are usually available with a 2-3 month lag."*
- **Status live `/api/data_availability` per `2026-12-27T02:18:58Z`:** `VIIRS_NOAA20_SP = 2018-04-01..2026-09-30` (belum mencakup `2026-11-30`), `VIIRS_NOAA20_NRT = 2026-10-01..2026-12-26`.
- **Definisi `confidence` VIIRS (verbatim; hanya `nominal` dan `high` lolos):** *"Low confidence daytime fire pixels are typically associated with areas of Sun glint and lower relative temperature anomaly (<15 K) in the mid-infrared channel I4. Nominal confidence pixels are those that are free of potential Sun glint contamination during the day and marked by strong (>15 K) temperature anomaly in either day or nighttime data. High confidence fire pixels are associated with day or nighttime saturated pixels."*

### Aturan Ketat Waktu Pelaksanaan Uji Tunggal `2026`
1. **Syarat utama:** Uji tunggal `2026-01-01..2026-11-30` dijalankan **hanya jika** produk **`VIIRS_NOAA20_SP`** telah mencakup seluruh rentang **`2026-01-01..2026-11-30`**, diverifikasi melalui endpoint resmi `/api/data_availability` memakai kunci FIRMS tanpa mencetak kunci.
2. **Larangan NRT dini:** **DILARANG** memulai evaluasi uji tunggal `2026` dengan `VIIRS_NOAA20_NRT` sebelum batas waktu **`2027-03-31`**.
3. **Batas waktu (`deadline`): `2027-03-31`:** Apabila pada tanggal **`2027-03-31`** produk `VIIRS_NOAA20_SP` masih belum mencakup hingga `2026-11-30`, uji tunggal dijalankan memakai `VIIRS_NOAA20_SP` sampai tanggal akhir `SP` yang tersedia ditambah ekor **`VIIRS_NOAA20_NRT`** hanya untuk hari-hari yang belum tersedia di `SP`, disertai **diagnostik wajib terpisah antara sub-periode `SP` dan `NRT`**.

---

## 4. Resolusi `0,10°`, Sumber Cuaca CDS (Opsi Cadangan K1e), Pemetaan Sel `0,25° → 0,10°`, dan Catatan K1e

- **Kisi analisis:** **`0,10° × 0,10°`** (~`11,13 × 11,13 km` di ekuator, `1° = 111,32 km`), pusat sel pada kelipatan `0,10°`.
- **Jumlah sel darat nyata** (Natural Earth 1:10m Admin 1 `v5.1.1`, Public Domain, `iso_a2 == "ID"`, ditambah filter air `ambang_sm_air_m3m3 = 0,005`):
  - **Sumatra** (10 provinsi): **`3.842`** sel darat (`bbox 0,10° [95,0; -6,0; 109,2; 6,0]` = `17.303` sel; `bbox 0,25° [95,0; -6,0; 109,25; 6,0]` = `2.842` sel).
  - **Kalimantan (ID)** (seluruh provinsi ID): **`4.333`** sel darat (`bbox 0,10° [108,6; -4,9; 119,1; 4,4]` = `9.964` sel; `bbox 0,25° [108,5; -5,0; 119,25; 4,5]` = `1.716` sel).
  - **Papua (ID)** (seluruh provinsi ID di Pulau Papua): **`3.309`** sel darat (`bbox 0,10° [129,7; -9,2; 141,0; 1,1]` = `11.856` sel; `bbox 0,25° [129,5; -9,25; 141,0; 1,25]` = `2.021` sel).
  - **Total 3 pulau:** **`11.484`** sel darat (`39.123` sel bbox `0,10°`; `6.579` sel bbox `0,25°`).

### 4.1 Sumber Cuaca Primer (Kombinasi Dua Koleksi Resmi Copernicus CDS, `CC-BY-4.0`)

1. **Curah hujan — CDS `reanalysis-era5-single-levels`** (`product_type = reanalysis`, DOI `10.24381/cds.adbb2d47`, `0,25°`, native `~31 km`; katalog resmi `https://cds.climate.copernicus.eu/api/catalogue/v1/collections/reanalysis-era5-single-levels`, diakses `2026-12-27`):
   - Variabel: **`total_precipitation`** (`m`, satuan turunan `mm`).
   - Kutipan verbatim katalog resmi: *"This parameter is accumulated over a particular time period which depends on the data extracted. For the reanalysis, the accumulation period is over the 1 hour ending at the validity date and time."* · *"The units of this parameter are depth in metres of water equivalent."*
   - **Penurunan harian UTC hari `d` (`00:00–24:00 UTC`):** jumlah **24 nilai per jam** `(d)T01:00Z..(d)T23:00Z` dan `(d+1)T00:00Z` dikali **`1.000,0`** dengan jepit **`max(0,0, val)`** per langkah (wajib `24/24` jam valid; bila kurang → `null`). Memerlukan 1 langkah tambahan `(d_akhir+1)T00:00Z`.
2. **Suhu maksimum & kelembapan tanah lapisan 1 — CDS `reanalysis-era5-land`** (DOI `10.24381/cds.e2161bac`, `0,10°`, native `9 km`; katalog resmi diakses `2026-12-27`):
   - **`2m_temperature`** (`K`): *"Temperature measured in kelvin can be converted to degrees Celsius (°C) by subtracting 273.15."* → **Suhu maks harian UTC** = `max(dT00..dT23) - 273,15` (`>= 18/24` jam valid).
   - **`volumetric_soil_water_layer_1`** (`m³ m⁻³`, `0–7 cm`): *"Volume of water in soil layer 1 (0 - 7 cm)..."* → **Kelembapan tanah harian UTC** = rata-rata `dT00..dT23` (`>= 18/24` jam valid; `< 0,005` → `null`).
3. **Catatan variabel ERA5-Land yang TIDAK dipakai di indeks v2:**
   - Aturan penurunan harian `ERA5-Land total_precipitation` — stempel **`(d+1)T00:00:00Z` × `1.000,0`** dengan jepit `max(0,0, val)` (*"This variable is accumulated from the beginning of the forecast time to the end of the forecast step"*) — **tetap didokumentasikan hanya sebagai catatan teknis/arsip** dan **TIDAK dipakai dalam perhitungan indeks kerawanan v2** karena gagal gerbang saniti K1e (Bagian 4.3).

### 4.2 Pemetaan Curah Hujan `0,25°` ke Sel Analisis `0,10°` (Deterministik, Tanpa Interpolasi)

- **Metode:** setiap sel analisis `0,10°` menerima nilai sel ERA5 `0,25°` yang **memuat titik tengah sel `0,10°` tersebut** — **tanpa interpolasi spasial** (*piecewise-constant* / *nearest-containing cell*).
- **Definisi batas sel ERA5 `0,25°`:** setiap sel ERA5 berpusat pada `(lat_e5, lon_e5) = (0,25·i, 0,25·j)` (`i, j ∈ ℤ`) mencakup interval setengah terbuka **`[lat_e5 - 0,125° ; lat_e5 + 0,125°) × [lon_e5 - 0,125° ; lon_e5 + 0,125°)`** (tertutup di batas bawah selatan/barat, terbuka di batas atas utara/timur).
- **Aturan deterministik titik tepat di perbatasan:** setiap koordinat `x` yang jatuh tepat di perbatasan `(m + 0,5)·0,25°` (mis. `0,125°`, `-0,125°`, `113,375°`) dipetakan ke sel **arah utara/timur (`+∞`)** dengan rumus:
  $$i = \lfloor (x + 0{,}125) / 0{,}25 \rfloor, \qquad c = 0{,}25 \cdot i$$
  dievaluasi memakai **aritmetika desimal eksak** (`scripts/kerawanan_k0/pemetaan_grid_era5.py::petakan_sel_010_ke_era5_025`) sehingga bebas galat pembulatan biner IEEE-754. *(Catatan matematis: untuk pusat sel `0,10°` pada kelipatan `0,10°`, tidak ada titik tengah yang jatuh tepat pada perbatasan `0,25°` karena `4k ≠ 5(2m+1)`, namun aturan batas tetap dikunci untuk determinisme mutlak.)*
- **Pernyataan jujur resolusi efektif:** **resolusi efektif komponen curah hujan (`defisit_hujan` / `hujan_14h_mm` dan `cdd` / `cdd_hari`) adalah `0,25°` (`~27,83 km` di ekuator)**, meskipun diproyeksikan dan dievaluasi pada kisi analisis `0,10°`.

### 4.3 Catatan Uji Saniti K1e (Bukti Keputusan Beralih ke ERA5 Single-Levels)

- **Status gerbang saniti K1e (`CDS ERA5-Land` vs `CDS ERA5 single-levels`, `2024-08`, bbox Kalteng `[-2,0; 113,5; -3,0; 114,5]`, 9 titik koinsiden jarak grid `0,0°`, `n = 279` sel-hari, konvensi `01..00 UTC`):** **GAGAL dan TIDAK dilonggarkan** (`rasio = 1,0554` lolos `[0,7; 1,4]`, namun **`korelasi sel-hari = 0,7265 < 0,80`**).
- **Curah hujan ERA5-Land TIDAK dinyatakan tervalidasi.** Keputusan beralih ke CDS `reanalysis-era5-single-levels` (`0,25°`) untuk curah hujan (Opsi Cadangan K1e) adalah **konsekuensi langsung kegagalan gerbang tersebut** dan diambil **sebelum ada metrik kerawanan maupun evaluasi `2026` apa pun**.

| Pasangan (`A` vs `B`, `01..00 UTC`) | Rasio `A/B` | `r` Sel-Hari (`lag 0`) | `r` Spasial (`lag 0`) | `r` Sel-Hari `lag -1` | `r` Sel-Hari `lag +1` | Bias / MAE (mm/h) |
|---|---:|---:|---:|---:|---:|---:|
| **CDS ERA5-Land vs CDS ERA5** *(Utama)* | `1,0554` | **`0,7265`** *(GAGAL `< 0,80`)* | `0,9597` | `0,3704` | `0,4928` | `+0,1921` / `1,8241` |
| **Open-Meteo ERA5 vs CDS ERA5** | `0,9793` | **`0,9998`** | `1,0000` | `0,5151` | `0,5173` | `-0,0719` / `0,1011` |
| **CDS ERA5-Land vs Open-Meteo ERA5** | `1,0777` | `0,7274` | `0,9598` | `0,3705` | `0,4935` | `+0,2640` / `1,8558` |

### 4.4 Skala Fisik Komponen (Derajat & Kilometer)

| Komponen / Baseline | Skala Fisik v1 (`0,25°`) | Skala Fisik v2 (`0,10°` Kisi Analisis) | Padanan & Catatan |
| :--- | :--- | :--- | :--- |
| `defisit_hujan` (`hujan_14h_mm`) | `0,25°` (`27,83 km`), 14h UTC | Kisi `0,10°`, **resolusi efektif `0,25°` (`27,83 km`)**, 14h UTC | Sumber CDS `reanalysis-era5-single-levels`, tanpa interpolasi |
| `cdd` (`cdd_hari`) | `0,25°` (`27,83 km`), maks 14h, `>= 1,0 mm` | Kisi `0,10°`, **resolusi efektif `0,25°` (`27,83 km`)**, maks 14h, `>= 1,0 mm` | Sumber CDS `reanalysis-era5-single-levels`, tanpa interpolasi |
| `kekeringan_tanah` (`0–7 cm`) | `0,25°` (`27,83 km`), rata-rata 24j UTC | Kisi `0,10°` (`11,13 km`), native `~9 km`, rata-rata 24j UTC | Sumber CDS `reanalysis-era5-land` |
| `suhu_maks` (`2 m`) | `0,25°` (`27,83 km`), maks 24j UTC | Kisi `0,10°` (`11,13 km`), native `~9 km`, maks 24j UTC | Sumber CDS `reanalysis-era5-land` |
| `riwayat_hotspot` (`30h`, `log1p`, `< t`) & `B1` | Kotak **`0,75° × 0,75°`** (`83,49 km`, `±0,375°`, `3×3` sel) | Kotak **`0,70° × 0,70°`** (`77,92 km`, `±0,35°`, **`7×7` sel**) | Padanan ganjil terdekat (`-6,7%` linear, `87,1%` luas v1). Mengubah definisi `V0` menjadi **`"v1 diperluas, skala disamakan"`**. |
| `B3_pers7` (persistensi 7h `< t`) | *(Baru)* | Kotak **`0,30° × 0,30°`** (`33,40 km`, `±0,15°`, `3×3` sel) | Kebakaran aktif lokal 7 hari terakhir |
| Target `y(sel, d)` | Agregasi VIIRS `375 m` ke `0,25°` (`>= 1`) | Agregasi VIIRS `375 m` ke `0,10°` (`>= 1`) | Selalu dilaporkan sebagai agregasi sel |

---

## 5. Rencana Unduhan, Penahapan K2 vs Uji `2026`, Ukuran Data, Puncak Disk, dan Throttle FIRMS

- **Kebijakan penahapan K2 vs Uji `2026` (Final, Opsi 1 disetujui pengguna):**
  1. **Unduhan K2 (pengembangan) dibatasi ketat pada `2018-12-01..2025-12-31`** (`85` bulan = `2.588` hari; ditambah 1 langkah tunggal `2026-01-01T00:00Z` khusus untuk menutup jam `23:00–24:00 UTC` hari `2025-12-31` pada CDS ERA5 single-levels).
  2. **Seluruh data uji `2026-01-01..2026-11-30` — baik FIRMS maupun cuaca CDS (`2026-01..2026-11` + `2026-12-01T00:00Z`) — HANYA diunduh saat `VIIRS_NOAA20_SP` sudah mencakup `2026-11-30`** (atau mengikuti aturan tenggat `2027-03-31`).
  3. **DILARANG membuat folder `uji_2026_tersegel`** atau mengunduh sebagian data `2026` lebih awal.
- **Anggaran disk kerawanan maksimal `40 GiB`** (ruang kosong nyata C: host `~160 GiB`). Rentang penuh `96` bulan (`2018-12..2026-11`, `2.922` hari, `70.129` jam):

| Komponen Unduhan | Cakupan & Variabel | Permintaan & Waktu Antrean Perkiraan | Ukuran Mentah `float32` | Estimasi Terkompresi / Disk |
| :--- | :--- | :--- |---:|---:|
| **CDS ERA5 single-levels (`0,25°`)** | `3` pulau (`6.579` sel bbox), **HANYA `total_precipitation`**, `96` bln | `24` req tahunan K2 (`2018-12..2025-12` + `2026-01-01T00Z`) + `3` req uji `2026` (`27` req total); antrean `~0,7–1,8 jam` | `1,719 GiB` | **`0,69–1,29 GiB`** |
| **CDS ERA5-Land (`0,10°`)** | `3` pulau (`39.123` sel bbox; `29,35%` darat), **HANYA `2m_temperature` + `volumetric_soil_water_layer_1`** (`2` var), `96` bln | `255` req bulanan K2 (`2018-12..2025-12`) + `33` req uji `2026` (`288` req total; `Sumatra <= 98,22 MiB/bln`); antrean `~5–12 jam` (paralel `<= 2`, *resumable*) | `20,442 GiB` bbox (`6,000 GiB` darat) | **`3,13–4,76 GiB`** *(batas atas konservatif `10,22 GiB`)* |
| **Produk harian terolah permanen** | `11.484` sel darat × `2.922` hari × `3` var harian (`precip_sum_mm`, `tmax_c`, `sm_mean_m3m3`) | Lokal via `upwind-heavy` | `0,375 GiB` (`384,02 MiB`) | **`0,17 GiB`** (`172,81 MiB`) |
| **FIRMS `VIIRS_NOAA20_SP`** | `3` pulau bbox, jendela `10` hari | **K2 (`2018-12..2025-12`)**: `777` req; **Uji `2026-01..11` (ditunda)**: `105` req (total `882` req) | — | **`0,11–0,31 GiB`** CSV |

- **Puncak disk vs batas `40 GiB`:**
  - **Mode streaming** (ekstrak harian per `(pulau, bulan)` lalu hapus `.nc` per jam): **`~0,4–0,6 GiB`** (`< 1,5%` dari `40 GiB`).
  - **Mode simpan penuh** seluruh `.nc` terkompresi (`96` bulan) + produk harian + CSV FIRMS: **`~4,1–6,5 GiB`** (batas atas pesimis `~12,0 GiB` — tetap jauh di bawah `40 GiB`).
- **Aturan throttle FIRMS (`VIIRS_NOAA20_SP`):**
  - Batas resmi FIRMS `5.000` transaksi / `10` menit; skrip wajib memakai **throttle ketat `<= 1.000` transaksi / `10` menit** (`<= 20%` kuota, jeda minimal `>= 0,6 detik`/permintaan, **tidak memakai seluruh kuota sekaligus**), serta **dapat dilanjutkan (*resumable*)** per `(pulau, jendela 10 hari)` dengan *checkpoint* dan *backoff* eksponensial.

---

## 6. Varian Pra-Registrasi (`V0..V4`) & Aturan Pemilihan Varian per Pulau

- **Urutan kesederhanaan (parsimoni):** **`V0 < V1 < V2 < V3 < V4`**:
  - **`V0`** (*"v1 diperluas, skala disamakan"*): bobot sama rata `0,20`, normalisasi `p01–p99` & kelas `p50`/`p80` gabungan 3 pulau, kernel hotspot `0,70°` (`7×7`).
  - **`V1`**: bobot sama rata `0,20`, normalisasi & kelas `p50`/`p80` **per pulau**.
  - **`V2`**: `V1` + bobot 5 komponen non-negatif (`w_i >= 0, sum w_i = 1`) terkalibrasi L2 **per pulau** (`<= 2025`).
  - **`V3`**: `V2` + bobot terpisah musim **kemarau (`Jun–Okt`) vs basah (`Nov–Mei`)** per pulau.
  - **`V4`**: `V2` berbasis **anomali cuaca bulanan** (normalisasi per pulau-bulan kalender).
- **Aturan pemilihan (per pulau, rolling-origin `2023–2025` saja):**
  1. **Satu metrik utama seleksi:** rata-rata `PR-AUC` agregat `(pulau, bulan)` berbobot jumlah positif lintas `h = 0, 1, 2, 3`, dengan syarat kelayakan awal monotonisitas kelas (`tinggi > sedang > rendah`).
  2. **Aturan seri:** varian lebih kompleks `V_b` hanya menggantikan `V_a` bila selisih titik **`> 0,002` DAN batas bawah CI 95% bootstrap blok selisih `> 0,0`**. Selain itu dianggap **seri** dan **varian lebih sederhana dipilih**.
  3. **Cakupan uji `2026`:** dijalankan **HANYA untuk `V0` dan 1 varian terpilih per pulau** (bila terpilih `V0`, hanya `V0` yang diuji). Tidak boleh menambah varian baru sesudahnya.

---

## 7. Baseline, Metrik, Bootstrap, dan Kriteria Keberhasilan Numerik per Pulau

- **Baseline:** `B1` (riwayat 30h `0,70°`, `< t`), `B2` (klimatologi sel-bulan `2019–2025`, Laplace `alpha = 0,5`), `B3_pers7` (persistensi 7h lokal `0,30°`, `< t`).
- **Metrik utama:** `PR-AUC` & `ROC-AUC` dihitung per pasangan `(pulau, bulan)` dengan `>= 10` sel-hari positif dan `>= 10` negatif, dirata-ratakan berbobot-positif (utama) dan tak-berbobot (sekunder), serta `ΔPR`/`ΔROC` terhadap `B1`, `B2`, `B3_pers7`.
- **Bootstrap CI 95%:** blok **spasial-mingguan** (seluruh sel dalam 1 pulau × 1 minggu kalender `7` hari; `n_iter = 2.000`, `seed = 42`), ditambah uji sensitivitas blok `(sel + minggu)`.
- **Strata wajib:** pulau (`sumatra`, `kalimantan`, `papua`), musim (`kemarau Jun–Okt`, `basah Nov–Mei`), horizon (`h0..h3`).

### Kriteria Lolos Penuh per Pulau (Uji Tunggal `2026`, Semua Horizon `h = 0..3`)
1. `ΔROC (Varian − B1)` batas bawah CI 95% **`> 0,0`**.
2. `ΔPR (Varian − B1)` estimasi titik **`>= 0,0`** dan batas bawah CI 95% **`>= -0,003`**.
3. `ΔROC (Varian − B3_pers7)` batas bawah CI 95% **`> 0,0`**.
4. Monotonisitas ketat (`frekuensi tinggi > sedang > rendah`) **DAN** rasio **`tinggi / rendah >= 3,0`**.

### Posisi terhadap `B2` & Kriteria Tidak Lolos (Klaim Terbatas)
- **Tidak menjanjikan mengalahkan `B2`:** keunggulan atas `B2` hanya diklaim jika batas bawah CI 95% `ΔPR (Varian − B2) > 0,0`.
- **Gagal syarat (1)–(4) pada salah satu horizon `h = 0..3`:** pulau berstatus **`TIDAK LOLOS`**, tidak diaktifkan di dasbor, dan dilaporkan jujur sebagai hasil negatif.
- **Lolos (1)–(4) tetapi kalah signifikan dari `B2`** (batas atas CI 95% `ΔPR < 0,0`) pada musim basah/pulau tertentu: klaim dibatasi eksplisit dengan peringatan wajib di dasbor.
- **Bila varian terpilih gagal melampaui `V0` pada uji `2026`:** gunakan `V0` demi parsimoni.
