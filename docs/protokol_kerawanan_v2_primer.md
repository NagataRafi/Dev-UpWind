# Protokol Kerawanan Api v2 — Bagian PRIMER (3 Pulau: Sumatra, Kalimantan, Papua)

> **STATUS: HANYA DRAF (`DRAF_BELUM_TERKUNCI`, `2.0.0-draft.3`) — BELUM TERKUNCI.**  
> **Kebijakan perubahan:** Bagian **PRIMER tidak boleh diubah setelah berstatus `TERKUNCI`**. Penguncian hanya boleh dilakukan apabila:
> 1. Cek ketersediaan live `VIIRS_NOAA20_SP` lewat `/api/data_availability` selesai (K1c butir 2);
> 2. Uji saniti hujan harian UTC CDS ERA5-Land vs ERA5 `0,25°` lulus rasio total bulanan `[0,7; 1,4]` dan korelasi `>= 0,8` (K1c butir 4); dan
> 3. Pengguna menulis kalimat eksplisit **`"protokol disetujui, kunci"`** setelah meninjau laporan K1c.
>
> Bagian operasional, koreksi kuantil IFS, dan uji prospektif `2027` dipisahkan ke dokumen **SEKUNDER** (`docs/protokol_kerawanan_v2_sekunder.md`) yang memiliki hash SHA-256 tersendiri.

---

## 1. Identitas, Hash Draf, dan Gerbang Kode Pengaman

- **Berkas konfigurasi PRIMER:** `config/kerawanan_protokol_v2_primer.json` (`2.0.0-draft.3`)
- **Hash SHA-256 draf `config/kerawanan_protokol_v2_primer.json` (belum final):**  
  `447dc1615efd758afbd2f92123e9af20751e9503076ab3b73077c01a18d382eb`
- **Gerbang kode wajib:** `IZINKAN_EVAL_UJI_SATU_KALI = False` (tetap `false` bahkan saat status dikunci menjadi `TERKUNCI`, sampai eksekusi tunggal uji `2026` secara eksplisit diotorisasi). Evaluasi uji `2026` wajib menolak berjalan bila:
  1. `IZINKAN_EVAL_UJI_SATU_KALI` bukan `True`, **atau**
  2. `status_protokol` bukan `"TERKUNCI"`, **atau**
  3. SHA-256 `config/kerawanan_protokol_v2_primer.json` tidak cocok dengan hash final terkunci, **atau**
  4. Syarat waktu uji FIRMS `VIIRS_NOAA20_SP` (Bagian 3) belum terpenuhi, **atau**
  5. Berkas jejak eksekusi tunggal (`jejak_uji_v2_selesai.json`) sudah ada.

---

## 2. Pembagian Periode, Zona Waktu, dan Anti-Kebocoran

- **Zona waktu:** **UTC** (`00:00–24:00 UTC` = `07:00–07:00 WIB` / `08:00–08:00 WITA` / `09:00–09:00 WIT`), konsisten penuh dengan `kerawanan v1` dan siklus akumulasi `00:00 UTC` CDS ERA5-Land.

| Tahap | Rentang Tanggal (UTC) | Peran & Batasan |
| :--- | :--- | :--- |
| **Warm-up fitur** | `2018-12-01` s.d. `2018-12-31` | Inisialisasi jendela 30 hari hotspot & 14 hari hujan/CDD untuk awal Januari `2019`; tidak ikut fitting/evaluasi. |
| **Pengembangan & kalibrasi** | **`2019-01-01` s.d. `2025-12-31`** (`7` tahun penuh) | Tahun kalender penuh terawal untuk sensor tunggal **VIIRS NOAA-20** (tersedia sejak `2018-04-01`; S-NPP berhenti `2026-11-02 15:40 UTC`). Tahun **`2023–2025` sudah dipakai di v1**, sehingga masuk pengembangan dan **TIDAK** diperlakukan sebagai uji. |
| **Validasi internal pemilihan varian** | **Rolling-origin `2023–2025`** (utama):<br>• `2019–2022 → 2023`<br>• `2019–2023 → 2024`<br>• `2019–2024 → 2025` | Minimal `4` tahun latih (mencakup El Niño `2019` + La Niña `2020–2022`). Diagnostik sekunder: `2019–2021 → 2022` dan LOYO 7 lipatan (`2019..2025`). |
| **PERIODE UJI TERKUNCI** | **`2026-01-01` s.d. `2026-11-30`** (`11` bulan) | Belum pernah dihitung metriknya. Dijalankan **SATU KALI SAJA**, **hanya untuk `V0` dan 1 varian terpilih per pulau**. Target `h = 1..3` dibatasi `<= 2026-11-30`. |

**Aturan anti-kebocoran:** fitur hotspot ketat `< t` (`[t-30, t-1]` / `[t-7, t-1]` UTC) untuk semua `h = 0..3`; semua fungsi fitting menolak tanggal `>= 2026-01-01` dengan `ValueError`; data hilang = `null` (`tidak_ada_data`), bukan `0`.

---

## 3. Aturan Waktu Uji FIRMS (`VIIRS_NOAA20_SP`, Batas Waktu `2027-03-31`)

Sumber resmi: NASA LANCE FIRMS FAQ (`https://www.earthdata.nasa.gov/data/tools/firms/faq`, pembaruan situs `Dec. 23, 2026`, diakses `2026-12-27`):
- **S-NPP berhenti `2026-11-02` (verbatim):** *"Production and delivery of new FIRMS active fire data, imagery, and other datasets from the Suomi National Polar-orbiting Partnership (Suomi NPP) satellite ceased at 15:40 Universal Time (UTC) on November 2, 2026."* · *"VIIRS S-NPP data are available from 20 January 2012 to November 2, 2026"*
- **Jeda `VIIRS_NOAA20_SP` (verbatim):** *"VIIRS NOAA-20 data are available from 1 April 2018 to the present"* · *"Standard / ML Product: Uses fully processed satellite position data. Please note: FIRMS uses the monthly summary 'ML' files instead of the standard Level 2 products. These are usually available with a 2-3 month lag."*
- **Definisi `confidence` VIIRS (verbatim; hanya `nominal` dan `high` lolos):** *"Low confidence daytime fire pixels are typically associated with areas of Sun glint and lower relative temperature anomaly (<15 K) in the mid-infrared channel I4. Nominal confidence pixels are those that are free of potential Sun glint contamination during the day and marked by strong (>15 K) temperature anomaly in either day or nighttime data. High confidence fire pixels are associated with day or nighttime saturated pixels."*

### Aturan Ketat Waktu Pelaksanaan Uji Tunggal `2026`
1. **Syarat utama:** Uji tunggal `2026-01-01..2026-11-30` dijalankan **hanya jika** produk **`VIIRS_NOAA20_SP`** telah mencakup seluruh rentang **`2026-01-01..2026-11-30`**, diverifikasi melalui endpoint resmi `/api/data_availability` memakai kunci FIRMS tanpa mencetak kunci.
2. **Larangan NRT dini:** **DILARANG** memulai evaluasi uji tunggal `2026` dengan `VIIRS_NOAA20_NRT` sebelum batas waktu **`2027-03-31`**.
3. **Batas waktu (`deadline`): `2027-03-31`:** Apabila pada tanggal **`2027-03-31`** produk `VIIRS_NOAA20_SP` masih belum mencakup hingga `2026-11-30`, uji tunggal dijalankan memakai `VIIRS_NOAA20_SP` sampai tanggal akhir `SP` yang tersedia ditambah ekor **`VIIRS_NOAA20_NRT`** hanya untuk hari-hari yang belum tersedia di `SP`, disertai **diagnostik wajib terpisah antara sub-periode `SP` dan `NRT`** (karena NRT belum memiliki penyaringan QA granul/manuver dan atribut `type` statis).

---

## 4. Resolusi `0,10°`, Jumlah Sel Darat per Pulau, Sumber Cuaca CDS, dan Skala Fisik Komponen

- **Resolusi:** **`0,10° × 0,10°`** (~`11,13 × 11,13 km` di ekuator, `1° = 111,32 km`).
- **Jumlah sel darat nyata** (Natural Earth 1:10m Admin 1 `v5.1.1`, Public Domain, `iso_a2 == "ID"`, ditambah filter air `ambang_sm_air_m3m3 = 0,005`):
  - **Sumatra** (10 provinsi): **`3.842`** sel darat (`bbox [95,0; -6,0; 109,2; 6,0]`)
  - **Kalimantan (ID)** (seluruh provinsi ID): **`4.333`** sel darat (`bbox [108,6; -4,9; 119,1; 4,4]`)
  - **Papua (ID)** (seluruh provinsi ID di Pulau Papua): **`3.309`** sel darat (`bbox [129,7; -9,2; 141,0; 1,1]`)
  - **Total 3 pulau:** **`11.484`** sel darat.
- **Sumber cuaca primer (latih & backtest):** Copernicus CDS **`reanalysis-era5-land`** (DOI `10.24381/cds.e2161bac`, `CC-BY-4.0`, `0,1°`, native `9 km`; katalog resmi diakses `2026-12-27`):
  - `total_precipitation` (`m`): *"This variable is accumulated from the beginning of the forecast time to the end of the forecast step. The units of precipitation are depth in metres."* → **Hujan harian UTC hari `d`** = nilai pada stempel **`(d + 1)T00:00:00Z` × `1.000,0`** dengan jepit `max(0.0, val)` (**BUKAN** penjumlahan 24 nilai per jam). Wajib lulus uji saniti hujan (`rasio ∈ [0,7; 1,4]`, korelasi `>= 0,8` terhadap ERA5 `0,25°`) sebelum penguncian.
  - `2m_temperature` (`K`): *"Temperature measured in kelvin can be converted to degrees Celsius (°C) by subtracting 273.15."* → **Suhu maks harian UTC** = `max(dT00..dT23) - 273,15` (`>= 18/24` jam valid).
  - `volumetric_soil_water_layer_1` (`m³ m⁻³`, `0–7 cm`): *"Volume of water in soil layer 1 (0 - 7 cm)..."* → **Kelembapan tanah harian UTC** = rata-rata `dT00..dT23` (`>= 18/24` jam valid; `< 0,005` → `null`).

### Skala Fisik Komponen (Derajat & Kilometer)

| Komponen / Baseline | Skala Fisik v1 (`0,25°`) | Skala Fisik v2 (`0,10°`) | Padanan & Catatan |
| :--- | :--- | :--- | :--- |
| `defisit_hujan` (`hujan_14h_mm`) | `0,25°` (`27,83 km`), 14h UTC | Grid `0,10°` (`11,13 km`), forcing efektif `0,25°` (`27,83 km`), 14h UTC | Jendela & forcing konsisten |
| `cdd` (`cdd_hari`) | `0,25°` (`27,83 km`), maks 14h, `>= 1,0 mm` | Grid `0,10°` (`11,13 km`), forcing efektif `0,25°` (`27,83 km`), maks 14h, `>= 1,0 mm` | Identik v1 |
| `kekeringan_tanah` (`0–7 cm`) | `0,25°` (`27,83 km`), rata-rata 24j UTC | Grid `0,10°` (`11,13 km`), native `~9 km`, rata-rata 24j UTC | Mengikuti native ERA5-Land |
| `suhu_maks` (`2 m`) | `0,25°` (`27,83 km`), maks 24j UTC | Grid `0,10°` (`11,13 km`), native `~9 km`, maks 24j UTC | Mengikuti native ERA5-Land |
| `riwayat_hotspot` (`30h`, `log1p`, `< t`) & `B1` | Kotak **`0,75° × 0,75°`** (`83,49 km`, `±0,375°`, `3×3` sel) | Kotak **`0,70° × 0,70°`** (`77,92 km`, `±0,35°`, **`7×7` sel**) | Padanan ganjil terdekat (`-6,7%` linear, `87,1%` luas v1). Mengubah definisi `V0` menjadi **`"v1 diperluas, skala disamakan"`**. |
| `B3_pers7` (persistensi 7h `< t`) | *(Baru)* | Kotak **`0,30° × 0,30°`** (`33,40 km`, `±0,15°`, `3×3` sel) | Kebakaran aktif lokal 7 hari terakhir |
| Target `y(sel, d)` | Agregasi VIIRS `375 m` ke `0,25°` (`>= 1`) | Agregasi VIIRS `375 m` ke `0,10°` (`>= 1`) | Selalu dilaporkan sebagai agregasi sel |

---

## 5. Varian Pra-Registrasi (`V0..V4`) & Aturan Pemilihan Varian per Pulau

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

## 6. Baseline, Metrik, Bootstrap, dan Kriteria Keberhasilan Numerik per Pulau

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
