# Laporan K2a — Unduhan Data Pengembangan & Audit Kualitas Matriks Harian Kerawanan v2 (3 Pulau)

- **Tanggal:** `2026-12-27` (UTC)
- **Cabang:** `server/kerawanan-k2a` (dibentuk dari `server/kerawanan-k0`; **PRIMER `v2.0.0` `TERKUNCI` tidak diubah**)
- **Rentang data ketat:** **`2018-12-01` s.d. `2025-12-31`** (`2.588` hari = `85` bulan; `2018-12` = warm-up; **0 byte/baris untuk tanggal `>= 2026-01-01`**)
- **Batasan tahap K2a:** hanya unduhan, pembangunan matriks harian, dan audit kualitas (QC); **tidak menghitung indeks, kelas, varian, maupun metrik evaluasi** (tahap K2b).

---

## 1. Pengaman Tanggal & Kepatuhan Protokol Terkunci

- Konstanta tunggal **`TANGGAL_MAKS_PENGEMBANGAN = date(2025, 12, 31)`** di `scripts/kerawanan_k2/pengaman_k2a.py` divalidasi pada setiap fungsi unduh, baca, ekstraksi NetCDF/CSV, agregasi, dan QC, melempar `ValueError` (`PENGAMAN_K2A_DITOLAK`) untuk setiap tanggal `> 2025-12-31` atau `< 2018-12-01`.
- Hash SHA-256 PRIMER terkunci diverifikasi otomatis (`config/kerawanan_protokol_v2_primer.json` = `13855eb3cc0799c159200fd3d10c7904d3abde7614241c87df09fb591f60a66f`, `docs/protokol_kerawanan_v2_primer.md` = `607e9cb2ea6789a5a3b0f66ee3059abbeeca478af661789a8e649f046c46fcfa`; `IZINKAN_EVAL_UJI_SATU_KALI = false`).

---

## 2. Ukuran, Durasi Nyata, & Status Resumable Unduhan (`2018-12-01..2025-12-31`)

Seluruh unduhan berjalan lewat `upwind-heavy` di `/home/tarica/upwind_data` (di luar git), dengan berkas status JSON resumable dan mode streaming (ekstrak harian ke `11.484` sel darat lalu hapus `.nc` mentah segera):

| Sumber | Cakupan & Permintaan | Ukuran Unduh Mentah | Ukuran Tersimpan di Disk | Durasi Nyata | Status Resumable |
| :--- | :--- |---:|---:|---:|---|
| **FIRMS `VIIRS_NOAA20_SP`** | `3` pulau × `518` jendela `5` hari = **`1.554` req** (`throttle <= 900/10 mnt`, `jeda >= 0,75 dtk`, `0` retry) | `64,14 MiB` (`834.837` baris CSV) | `68 MiB` (`cache_firms/k2a_noaa20_sp/`) | **`68 mnt 6 dtk`** (`4.085,9 dtk`) | `SELESAI` (`status_unduh_firms.json`) |
| **CDS `reanalysis-era5-single-levels`** (`total_precipitation`, `0,25°`) | Bbox gabungan `[6,0; 95,0; -9,25; 141,0]`, **`8` potongan** (`2018_12` + `2019..2025`), paralel `<= 2` | `1.019,91 MiB` (`.nc` dihapus otomatis) | `22,46 MiB` (`harian_chunk/*.npz`) | **`63 mnt 19 dtk`** (`3.798,6 dtk` resumable) | `SELESAI` (`status_unduh_era5_sl.json`) |
| **CDS `reanalysis-era5-land`** (`2m_temperature` + `volumetric_soil_water_layer_1`, `0,10°`) | Bbox gabungan `[6,0; 95,0; -9,2; 141,0]`, **`85` bulan** (`2018_12..2025_12`), paralel `<= 2` | `5.248,57 MiB` (`.nc` dihapus otomatis) | `153,12 MiB` (`harian_bulan/*.npz`) | **`5 jam 10 mnt 52 dtk`** (`18.652,4 dtk`) | `SELESAI` (`status_unduh_era5_land.json`) |
| **Matriks Harian Gabungan** | `matriks_harian_k2a_2018_2025.npz` (`2.588 × 11.484 × 4` larik) + grid + QC + manifes SHA-256 | — | `176,05 MiB` (`184.601.519 B`) | `46 dtk` | SHA-256: `75a5a4ba0b195e00614eb197580cc146172303609f37ac700859ed7481b88600` |

- **Total ruang disk K2a terpakai:** `cache_firms 68 MiB` + `era5 177 MiB` + `kerawanan 191 MiB` = **`436 MiB` (`0,43 GiB` ≪ batas `40 GiB`)**; ruang kosong nyata `C:\` tetap **`157 GiB`**.
- **Manifes SHA-256:** `/home/tarica/upwind_data/kerawanan/k2a_matriks/manifest_sha256_k2a.json`.

---

## 3. Audit Kualitas Matriks Harian (`11.484` Sel Darat × `2.588` Hari)

### 3.1 Jumlah Sel Darat & Fraksi Nilai Hilang (`NaN`) per Tahun

- **Jumlah sel darat per pulau (identik 100% dengan K0):** **Sumatra `3.842`** (`739` sel induk ERA5 `0,25°`), **Kalimantan `4.333`** (`766` sel induk), **Papua `3.309`** (`634` sel induk); total **`11.484` sel** (`2.139` sel induk `0,25°`).
- **Fraksi nilai hilang per tahun:**
  - `hujan_mm` (`CDS ERA5 single-levels`, wajib `24/24` jam `01..00 UTC`): **`0,000000`** untuk `2018-12` s.d. `2024`, dan **`0,002740`** pada `2025` (`1 / 365` hari = **`0,000386`** keseluruhan) — tepat berasal dari **`2025-12-31`** (`23/24` jam karena langkah `2026-01-01T00:00Z` ditolak keras oleh pengaman `TANGGAL_MAKS_PENGEMBANGAN`).
  - `tmax_c` & `sm_mean_m3m3` (`CDS ERA5-Land`, `>= 18/24` jam, `sm < 0,005 → NaN`): konstan **`0,015587`** (`179 / 11.484` sel) di seluruh tahun (`Sumatra 86`, `Kalimantan 31`, `Papua 62`) — 100% merupakan sel tepi pantai/air yang bertopeng `NaN` permanen pada masker darat-laut ERA5-Land `0,10°` (`0` sel pedalaman yang hilang musiman/sporadis).

### 3.2 Rentang Nilai Fisik per Pulau (`2018-12-01..2025-12-31`)

| Pulau | Variabel | `min` | `p01` | `p50` | `p99` | `max` | `mean` | Catatan Outlier |
| :--- | :--- |---:|---:|---:|---:|---:|---:|---|
| **Sumatra** | `hujan_mm` | `0,00` | `0,00` | `5,07` | `48,96` | `386,36` | `8,18` | `88` sel-hari `> 250 mm` |
| | `tmax_c` (°C) | `13,32` | `21,29` | `29,10` | `33,91` | `47,19` | `28,62` | `32` sel-hari `> 40 °C` |
| | `sm_mean_m3m3` | `0,0225` | `0,1779` | `0,4126` | `0,5779` | `0,6076` | `0,4066` | Dalam `[0; 0,8]`, sel air `NaN` |
| **Kalimantan** | `hujan_mm` | `0,00` | `0,001` | `6,33` | `44,67` | `264,36` | `8,94` | `6` sel-hari `> 250 mm` |
| | `tmax_c` (°C) | `17,97` | `23,76` | `29,49` | `33,34` | `48,18` | `29,23` | `116` sel-hari `> 40 °C` |
| | `sm_mean_m3m3` | `0,0498` | `0,1840` | `0,4116` | `0,5218` | `0,6068` | `0,3965` | Dalam `[0; 0,8]`, sel air `NaN` |
| **Papua** | `hujan_mm` | `0,00` | `0,018` | `7,98` | `87,30` | `460,11` | `12,61` | `1.194` sel-hari `> 250 mm` (pegunungan) |
| | `tmax_c` (°C) | `8,30` | `13,90` | `28,42` | `33,04` | `49,42` | `27,30` | `102` sel-hari `> 40 °C` |
| | `sm_mean_m3m3` | `0,0536` | `0,2210` | `0,4203` | `0,5876` | `0,6069` | `0,4265` | Dalam `[0; 0,8]`, sel air `NaN` |

*Catatan QC `tmax_c > 40 °C`*: terdapat **`250` sel-hari dari `29.257.340`** sel-hari valid (`0,00085%`) dengan `tmax_c > 40 °C` (maks `49,42 °C`) yang terjadi secara sporadis pada hari hujan/lembap (lonjakan numerik 1 jam dikenal pada `2m_temperature` ERA5-Land; karena `p99 = 33,0–33,9 °C`, normalisasi `p01–p99` PRIMER menjepitnya ke `1,0`, namun temuan dicatat eksplisit untuk tinjauan pengguna sebelum K2b).

### 3.3 Filter Confidence FIRMS, Titik Api per Pulau-Tahun, & Laju Dasar Empiris (`0,10°` vs `0,25°`)

- **Filter confidence (identik dengan kerawanan v1):** **`["nominal", "high"]`** (membuang `low`). Kutipan verbatim NASA LANCE FIRMS FAQ (`https://www.earthdata.nasa.gov/data/tools/firms/faq`, diakses `2026-12-27`):
  > *"Low confidence daytime fire pixels are typically associated with areas of Sun glint and lower relative temperature anomaly (<15 K) in the mid-infrared channel I4. Nominal confidence pixels are those that are free of potential Sun glint contamination during the day and marked by strong (>15 K) temperature anomaly in either day or nighttime data. High confidence fire pixels are associated with day or nighttime saturated pixels."*
- **Ringkasan agregasi FIRMS:** `834.837` baris mentah → `8.122` duplikat tumpang tindih bbox Sumatra/Kalimantan dibuang → `38.478` `low` dibuang → **`788.237`** lolos (`763.772` `nominal` + `24.465` `high`) → **`684.913`** masuk ke `11.484` sel darat 3 pulau (`103.324` di luar daratan ID 3 pulau, mis. Malaysia/Brunei/PNG/laut).

| Tahun | Sumatra (Deteksi / `0,10°` / `0,25°`) | Kalimantan (Deteksi / `0,10°` / `0,25°`) | Papua (Deteksi / `0,10°` / `0,25°`) |
| :--- | :--- | :--- | :--- |
| `2018-12` *(warm-up)* | `404` / `0,27%` / `1,30%` | `388` / `0,19%` / `0,92%` | `186` / `0,11%` / `0,51%` |
| `2019` *(El Niño)* | `129.623` / `2,21%` / `7,74%` | `162.439` / `2,24%` / `7,44%` | `15.192` / `0,47%` / `1,60%` |
| `2020` | `14.810` / `0,59%` / `2,66%` | `22.196` / `0,63%` / `2,50%` | `8.240` / `0,32%` / `1,22%` |
| `2021` | `13.414` / `0,62%` / `2,78%` | `17.980` / `0,52%` / `2,14%` | `3.036` / `0,16%` / `0,71%` |
| `2022` | `13.247` / `0,59%` / `2,58%` | `16.842` / `0,50%` / `2,09%` | `2.970` / `0,17%` / `0,75%` |
| `2023` *(El Niño)* | `46.237` / `1,30%` / `4,86%` | `81.849` / `1,81%` / `6,48%` | `22.419` / `0,58%` / `1,79%` |
| `2024` | `20.512` / `0,89%` / `3,71%` | `35.275` / `1,01%` / `3,81%` | `4.632` / `0,18%` / `0,72%` |
| `2025` | `20.690` / `0,83%` / `3,35%` | `30.400` / `0,83%` / `3,14%` | `1.932` / `0,11%` / `0,49%` |
| **Total `2019–2025`** | **`258.533`** / **`1,003%`** / **`3,954%`** (`rasio 0,254`) | **`366.981`** / **`1,078%`** / **`3,943%`** (`rasio 0,273`) | **`58.421`** / **`0,284%`** / **`1,039%`** (`rasio 0,274`) |

### 3.4 Sebaran Musiman per Pulau (`2019–2025`)

| Pulau | Musim | Hari | Hujan Rata-Rata (mm/h) | `tmax` Rata-Rata (°C) | `sm` Rata-Rata | Total Deteksi | Fraksi Ber-Api `0,10°` |
| :--- | :--- |---:|---:|---:|---:|---:|---:|
| **Sumatra** | Kemarau (`Jun–Okt`) | `1.071` | `6,66` | `28,89` | `0,3888` | `196.038` | `1,643%` |
| | Basah (`Nov–Mei`) | `1.486` | `9,22` | `28,44` | `0,4191` | `62.495` | `0,541%` |
| **Kalimantan** | Kemarau (`Jun–Okt`) | `1.071` | `7,67` | `29,31` | `0,3835` | `322.099` | `2,098%` |
| | Basah (`Nov–Mei`) | `1.486` | `9,83` | `29,18` | `0,4055` | `44.882` | `0,342%` |
| **Papua** | Kemarau (`Jun–Okt`) | `1.071` | `11,64` | `26,93` | `0,4177` | `41.622` | `0,466%` |
| | Basah (`Nov–Mei`) | `1.486` | `13,34` | `27,56` | `0,4326` | `16.799` | `0,153%` |

---

## 4. Cek Silang Riau/Kalteng terhadap Data v1 (Mengisi Penyimpangan K0)

1. **Laju dasar empiris kotak Riau & Kalteng v1 (`0,25°` vs `0,10°`):**
   - `2019–2022`: **`0,25°` = `3,379%`** (`Riau 3,300%`, `Kalteng 3,432%` atas seluruh `633` sel kotak; setara `31.247 / 851.763 = 3,669%` atas `583` sel darat v1 vs angka terkunci v1 `3,584%`) → **`0,10°` = `0,825%`** (`Riau 0,700%`, `Kalteng 0,909%`; rasio `0,244`, tepat berada dalam rentang analitik K0 `0,57%–1,15%`).
   - `2023–2025`: **`0,25°` = `3,475%`** (`Riau 2,406%`, `Kalteng 4,196%` atas seluruh kotak vs angka darat v1 `Riau 2,74%`, `Kalteng 4,29%`, `gabungan 3,72%`) → **`0,10°` = `0,834%`** (`Riau 0,462%`, `Kalteng 1,084%`; rasio `0,240`).
2. **Cek silang fitur cuaca `hujan_14h_mm` dan `cdd_hari` (`n = 372` sel-hari, `6` titik koinsiden Riau & Kalteng pada `2023-08` dan `2024-08`) terhadap Open-Meteo `models=era5` (sumber backtest v1):**
   - **`hujan_14h_mm`:** korelasi **`0,9998`**, bias `K2a − v1 = +0,905 mm`, MAE **`0,943 mm`** (selisih ~1% berasal dari pembulatan 0,1 mm Open-Meteo dan konvensi batas `01..00` vs `00..23 UTC`).
   - **`cdd_hari`:** korelasi **`0,9668`**, bias `-0,118 hari`, MAE `0,194 hari`, tepat sama pada **`89,78%`** sel-hari (perbedaan kecil terjadi saat curah hujan harian berada tepat di sekitar ambang `1,0 mm`, mis. Kalteng `(-2,0; 113,5)` pada `2024-08-15`: `hujan_14h` `36,62` vs `35,30 mm`, `cdd` `2` vs `7`).

---

## 5. Penyimpangan

1. **Jendela FIRMS disesuaikan `10 → 5` hari:** NASA FIRMS `/api/area/csv` menolak `day_range=10` dengan `HTTP 400: Invalid day range. Expects [1..5].`, sehingga unduhan dijalankan memakai `day_range=5` (`1.554` permintaan, throttle `<= 900/10 mnt`, `0` retry, sesuai `config/kerawanan.json` v1).
2. **Optimasi bbox gabungan CDS:** CDS ERA5 single-levels (`8` potongan tahunan) dan ERA5-Land (`85` bulan) diunduh memakai bbox gabungan 3 pulau (`[6,0; 95,0; -9,25; 141,0]` & `[6,0; 95,0; -9,2; 141,0]`) guna memangkas antrean CDS `3×` (`255 → 85` & `24 → 8` req) dengan hasil nilai bit-identik pada `11.484` sel darat; `.nc` mentah segera dihapus tiap potongan selesai.
3. **Batas akhir `2025-12-31` pada `hujan_mm`:** Karena pengaman keras K2a melarang mengunduh stempel `2026-01-01T00:00Z`, hari `2025-12-31` hanya memiliki `23/24` jam pada ERA5 single-levels dan ditetapkan sebagai `NaN` (`1 / 2.588 = 0,039%` hari) sesuai syarat `24/24` jam PRIMER.
4. **Pemulihan segfault `libhdf5`:** Saat unduhan paralel awal ERA5-SL, pembacaan NetCDF4 serentak di 2 thread memicu `SIGSEGV` (exit `139`); diperbaiki dengan `_HDF5_LOCK` dan pembacaan blok chunk (`~500×` lebih cepat), lalu dilanjutkan secara resumable tanpa kehilangan data.
