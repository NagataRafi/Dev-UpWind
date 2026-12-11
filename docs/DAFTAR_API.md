# Daftar API dan Sumber Data Eksternal Proyek Upwind (`DAFTAR_API.md`)

Dokumen ini menginventarisasi seluruh API eksternal dan *endpoint* internal yang digunakan atau direncanakan pada proyek Upwind (`pipeline/`, `web/`, dan `docs/`). Seluruh klaim batas laju, lisensi, dan tempo pembaruan diberi label **[Literatur]** (berdasarkan dokumentasi resmi yang dibuka) atau **[Belum Diverifikasi]**.

---

## 1. NASA FIRMS (*Fire Information for Resource Management System*)

- **URL Dasar:**
  - Area CSV: `https://firms.modaps.eosdis.nasa.gov/api/area/csv/{MAP_KEY}/{SOURCE}/{AREA}/{DAYS}/{DATE}`
  - Ketersediaan Data (*Data Availability*): `https://firms.modaps.eosdis.nasa.gov/api/data_availability/csv/{MAP_KEY}/{SENSOR}` (mengembalikan CSV `data_id,min_date,max_date`).
- **Fungsi di Proyek:** Pengambilan titik panas (*active fire / hotspot*) untuk wilayah Kalimantan Tengah (`111.0,-3.5,116.0,0.8`) dan Riau (`100.0,-1.1,104.0,2.5`) pada `pipeline/unduh_hotspot_firms.py`, `pipeline/analisis_kandidat_hari.py`, dan rancangan *smoke-to-source* (`docs/DESAIN_TITIK_PANAS_HULU.md`).
- **Status Sensor & Sumber Valid (Pembaruan 2026):**
  - **Suomi NPP (`VIIRS_SNPP_NRT`):** Produksi dan pengiriman data *near-real-time* aktif api Suomi NPP VIIRS resmi **berhenti pada 2 November 2026 pukul 13:00 UTC** (arsip historis `VIIRS_SNPP_SP` tetap tersedia; sumber resmi NASA Earthdata/FIRMS: *"Production and delivery of new near-real-time active fire data, imagery, and related datasets from the Visible Infrared Imaging Radiometer Suite (VIIRS) aboard the Suomi National Polar-orbiting Partnership (Suomi NPP) satellite officially ceased at 13:00 UTC on November 2, 2026"*, `https://www.earthdata.nasa.gov/data/tools/firms/faq`). **[Literatur]**
  - **NOAA-20 & NOAA-21 (`VIIRS_NOAA20_NRT`, `VIIRS_NOAA21_NRT`, `VIIRS_NOAA20_SP`, `VIIRS_NOAA21_SP`):** Sensor penerus operasional 375 m. `pipeline/unduh_hotspot_firms.py` kini otomatis memilih `VIIRS_NOAA20_NRT` + `VIIRS_NOAA21_NRT` untuk tanggal terkini (`>= 2025-01-01`) tanpa deduplikasi, serta `VIIRS_SNPP_SP` / sumber `*_SP` tersedia untuk arsip historis (`< 2025-01-01`). **[Literatur]**
  - **Perbedaan NRT vs SP:** *Near Real-Time* (`*_NRT`) tersedia umumnya dalam `< 3` jam setelah lintas satelit hingga hari ini (`VIIRS_NOAA21_NRT` mulai `2024-01-17` s.d. kini; `VIIRS_NOAA20_NRT` mulai operasi awal/2020 s.d. kini), sedangkan *Standard Processing* (`*_SP`) adalah produk kualitas sains terkalibrasi dengan jeda pemrosesan sekitar **3–5 bulan** di belakang waktu nyata. **[Literatur]** (`https://firms.modaps.eosdis.nasa.gov/api/area/`)
- **Input (Parameter):** `MAP_KEY` (kunci API), `SOURCE` (mis. `VIIRS_NOAA20_NRT`, `VIIRS_NOAA21_NRT`, `VIIRS_SNPP_SP`), `AREA` (`west,south,east,north`), `DAY_RANGE` (`1`–`5`), `DATE` (`YYYY-MM-DD`, opsional).
- **Output (Format/Kolom):** CSV teks berisi `latitude`, `longitude`, `bright_ti4`, `scan`, `track`, `acq_date`, `acq_time`, `satellite`, `instrument`, `confidence`, `version`, `bright_ti5`, `frp`, `daynight`.
- **Autentikasi:** `MAP_KEY` wajib melalui variabel lingkungan `FIRMS_MAP_KEY` (dibaca saat runtime, tidak pernah dicatat atau di-commit).
- **Batas Laju Resmi:** **5.000 transaksi per jendela 10 menit** per `MAP_KEY` (permintaan rentang multi-hari/besar dapat dihitung lebih dari satu poin transaksi). **[Literatur]** (`https://firms.modaps.eosdis.nasa.gov/api/area/`)
- **Lisensi & Atribusi:** Data publik NASA EOSDIS/LANCE dengan atribusi resmi NASA FIRMS. **[Literatur]** (`https://www.earthdata.nasa.gov/data/tools/firms/faq`)
- **Tempo Pembaruan Resmi:** *Near Real-Time* (NRT) mengikuti lintas satelit polar (umumnya beberapa kali per hari per wilayah); interval pastinya bergantung pada latensi *downlink* NRT. **[Belum Diverifikasi]**

---

## 2. Open-Meteo (Angin & Cuaca)

- **URL Dasar:** `https://api.open-meteo.com/v1/forecast`
- **Fungsi di Proyek:** Rancangan pengambilan vektor angin `10 m` (`wind_speed_10m`, `wind_direction_10m` / komponen `u, v`) untuk pemeringkatan titik panas hulu asap (`docs/DESAIN_TITIK_PANAS_HULU.md`).
- **Input (Parameter):** `latitude`, `longitude`, `current` / `hourly` (mis. `wind_speed_10m,wind_direction_10m`), `wind_speed_unit` (`ms`), `timezone` (`UTC`).
- **Output (Format/Kolom):** JSON memuat objek `current` (`time`, `interval`, `wind_speed_10m`, `wind_direction_10m`) dan/atau `hourly` serta metadata lokasi/generasi. Konvensi `wind_direction_10m` terverifikasi sebagai arah **asal** angin (meteorologi: `atan2(u, v).radiansToDegrees + 180` pada `https://raw.githubusercontent.com/open-meteo/open-meteo/main/Sources/App/Helper/Meteorology.swift`, `HTTP 200`). **[Literatur]**
- **Autentikasi:** Tidak memerlukan kunci API untuk penggunaan non-komersial (*free tier*). **[Literatur]**
- **Batas Laju Resmi (*Free Tier*):** **10.000 panggilan/hari**, **5.000 panggilan/jam**, dan **600 panggilan/menit**. **[Literatur]** (`https://open-meteo.com/en/terms`)
- **Lisensi:** Data berlisensi **CC BY 4.0** (wajib atribusi ke Open-Meteo dan dinas meteorologi sumber); kode sumber server Open-Meteo berlisensi **AGPLv3** (dilarang menyalin kode server ke repositori Upwind). **[Literatur]** (`https://open-meteo.com/en/licence`)
- **Tempo Pembaruan Resmi:** Model global (ECMWF IFS, NOAA GFS, DWD ICON) umumnya diperbarui setiap **6 jam**; model regional resolusi tinggi setiap **1–3 jam**. **[Literatur]**

---

## 3. AWS S3 Publik NOAA Himawari-8/9 (`noaa-himawari8` & `noaa-himawari9`)

- **URL Dasar:**
  - *Listing* S3 v2: `https://{bucket}.s3.amazonaws.com/?list-type=2&prefix=AHI-L1b-FLDK/{YYYY}/{MM}/{DD}/&max-keys=300`
  - *Unduh objek HSD*: `https://{bucket}.s3.amazonaws.com/AHI-L1b-FLDK/{YYYY}/{MM}/{DD}/{HHMM}/{filename}.DAT.bz2`
- **Fungsi di Proyek:** Pengunduhan citra satelit geostasioner Himawari-8 (arsip 2019; verifikasi listing `2026/12/06/` mengembalikan `0` objek karena tidak lagi menerima data baru) dan Himawari-9 (operasional 2023/2026; verifikasi listing `2026/12/06/16` mengembalikan objek aktif) pada `pipeline/unduh_himawari_fm1.py`, `pipeline/unduh_pilot_8_adegan.py`, dan `pipeline/pipeline_h9.py`. Alat `tools/uji_api/` memakai `noaa-himawari9` dengan prefix jam UTC dan paginasi `ContinuationToken`.
- **Input (Parameter):** `bucket` (`noaa-himawari8` atau `noaa-himawari9`), `prefix` (`AHI-L1b-FLDK/YYYY/MM/DD/`), `list-type=2`, `max-keys`.
- **Output (Format/Kolom):** XML (`ListBucketResult` dengan tag `<Key>`, `<LastModified>`, `<Size>`) untuk *listing*; berkas biner terkompresi `.DAT.bz2` (format JMA HSD `HS_aaa_yyyymmdd_hhnn_Bbb_cccc_Rjj_Skkll.DAT`, di mana `Rjj` = resolusi spasial `05/10/20` dan `Skkll` = segmen `kk` dari `ll` sesuai JMA HSD User's Guide v1.3 Section 4 Table 4, `https://www.data.jma.go.jp/mscweb/en/himawari89/space_segment/hsd_sample/HS_D_users_guide_en_v13.pdf`, `HTTP 200`) untuk unduhan. **[Literatur]**
- **Autentikasi:** Akses publik anonim (`--no-sign-request` / HTTP GET tanpa kunci). **[Literatur]**
- **Batas Laju Resmi:** Tidak ada kuota API tetap di tingkat aplikasi selain batas standar infrastruktur AWS S3; pemantauan berkala tetap memakai interval sopan (bawaan 5 menit). **[Belum Diverifikasi]**
- **Lisensi & Atribusi:** Data diproduksi dan dimiliki oleh **Japan Meteorological Agency (JMA)**, didistribusikan secara terbuka oleh **NOAA** melalui AWS Open Data. Wajib mencantumkan atribusi NOAA/JMA dan dilarang menyebut data yang telah diubah sebagai data asli. **[Literatur]** (`https://registry.opendata.aws/noaa-himawari/`)
- **Tempo Pembaruan Resmi:** *Full Disk* (`FLDK`) diperbarui setiap **10 menit** (dengan jeda *housekeeping* rutin JMA pada `02:40 UTC`). **[Literatur]**

---

## 4. Copernicus Climate Data Store (CDS API — ERA5 / ERA5-Land)

- **URL Dasar:** `https://cds.climate.copernicus.eu/api` (melalui klien `cdsapi`, halaman dataset `https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels`).
- **Fungsi di Proyek:** Rancangan data angin reanalisis historis untuk evaluasi retrospektif *smoke-to-source* (`docs/DESAIN_TITIK_PANAS_HULU.md`). Belum diimplementasikan di `pipeline/`.
- **Input (Parameter):** `dataset` (`reanalysis-era5-single-levels` / `reanalysis-era5-land`), `variable` (`10m_u_component_of_wind`, `10m_v_component_of_wind`), `year`, `month`, `day`, `time`, `area`, `format` (`netcdf` / `grib`).
- **Output (Format/Kolom):** Berkas NetCDF atau GRIB diproses secara asinkron melalui antrean.
- **Autentikasi:** Token pribadi CDS (`CDSAPI_URL`, `CDSAPI_KEY` / `.cdsapirc`) serta persetujuan lisensi dataset di portal CDS. **[Literatur]**
- **Batas Laju & Antrean Resmi:** Permintaan dibatasi berdasarkan jumlah *field* per permintaan (secara historis sekitar 120.000 *field*) dan antrean asinkron ECMWF MARS (waktu tunggu menit hingga jam). **[Literatur]**
- **Lisensi:** Lisensi Copernicus CDS / ECMWF (wajib menyetujui ketentuan di halaman dataset dan mencantumkan atribusi Copernicus C3S). **[Literatur]**
- **Tempo Pembaruan Resmi:** Pembaruan harian dengan latensi rilis standar sekitar **5 hari** di belakang waktu nyata (akses awal *ERA5T* tersedia dengan potensi koreksi ulang). **[Literatur]**

---

## 5. Endpoint Dasbor Internal Upwind (`web/`)

- **URL Dasar (Dev Server Vite `http://localhost:3000`):**
  - Antarmuka mode contoh & mode hasil model: `/?mode=mock` dan `/?mode=model`
  - Endpoint JSON data contoh (`web/src/api.ts`): `/data/status.json`, `/data/{regionId}/index.json`, `/data/{regionId}/{timestampSafe}.json`
  - Endpoint JSON hasil model (`web/vite.config.ts` & `web/src/api.ts`): `/hasil-model/index.json`, `/hasil-model/{bundleFile}` (disajikan dari `UPWIND_HASIL_DIR` atau `D:/upwind_data/dasbor_hasil`)
- **Peta Dasar Pihak Ketiga (`web/src/components/MapView.tsx`, `ModelMapView.tsx`):** `https://tile.openstreetmap.org/{z}/{x}/{y}.png` (OpenStreetMap, lisensi **ODbL**; tersedia tombol *Tanpa peta dasar* untuk mode *offline*). **[Literatur]**
- **Autentikasi & Batas Laju:** Lokal tanpa autentikasi; untuk pemantauan dasbor lokal pada `tools/uji_api/`, hanya aktif bila server Vite lokal dijalankan.
