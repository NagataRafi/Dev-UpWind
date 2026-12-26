# Audit Kelayakan (K0): Perluasan Indeks Kerawanan Api ke Sumatra, Kalimantan, dan Papua

- **Tanggal audit:** `2026-12-26` (dikerjakan di server WSL2 `Nagata` / `server-advan`, cabang `server/kerawanan-k0` dari `main` commit `bd68146`)
- **Lingkup:** Audit kelayakan **K0** tanpa pengunduhan penuh, tanpa menghitung metrik periode uji (`2026`), tanpa mengubah dasbor (`web/`) maupun layanan produksi (`/home/tarica/upwind`, `nginx`, `upwind-terkini.timer`).
- **Status unduhan FIRMS:** **DITAHAN** sesuai instruksi (kunci lama sedang diputar; tidak ada panggilan API FIRMS selama K0).
- **Skrip reproduksi (di repo):** `scripts/kerawanan_k0/hitung_grid_3_pulau.py`, `scripts/kerawanan_k0/uji_sampel_cuaca.py`, `scripts/kerawanan_k0/analisis_firms_k0.py`.
- **Keluaran mentah sampel (di luar git):** `~/upwind_data/kerawanan/k0_grid_3_pulau.json`, `~/upwind_data/kerawanan/sampel_k0/hasil_uji_sampel_cuaca.json`, `~/upwind_data/kerawanan/k0_analisis_firms.json`.

---

## 0. Ringkasan Spesifikasi Kerawanan v1 Saat Ini (Langkah 0)

Dirangkum dari `docs/laporan/2026-12-24_backtest-kerawanan.md`, `docs/protokol_backtest_kerawanan.md`, `docs/METODE_KERAWANAN.md`, `config/kerawanan.json` (`v1.0.0`, SHA-256 `ef9d624002a58c7f529846102cab8e472710ea7ea47ac74e204207d826878d44`), backend PR #90 (`pipeline/kerawanan.py`, `pipeline/jalankan_kerawanan.py`, `eval/backtest_kerawanan.py`), dan lapisan dasbor PR #91 (`web/src/components/KerawananLayerControl.tsx`, `web/src/types.ts`, `web/src/api.ts`):

- **Cakupan & grid v1:** Dua kotak wilayah (`BBOX_AREAS`, bukan batas administrasi): kotak Riau (`255` sel total, `215` sel darat) + kotak Kalteng (`378` sel total, `368` sel darat) = **`583` sel darat** (`50` sel laut dikeluarkan via `ambang_sm_air_m3m3 = 0,005`), grid **`0,25°`** sejajar ERA5.
- **Target & horizon:** Label biner `y(sel, d) = 1` jika terdapat `>= 1` hotspot `VIIRS_NOAA20_SP` (`confidence ∈ {nominal, high}`) pada tanggal UTC `d = t + h`, horizon `h ∈ {0, 1, 2, 3}`.
- **Lima komponen & bobot:** Bobot sama rata **`0,20`** untuk: (1) `defisit_hujan` (`hujan_14h_mm`, dibalik), (2) `cdd` (`cdd_hari`, maks `14` hari, ambang hujan berarti `1,0 mm/hari`), (3) `kekeringan_tanah` (`soil_moisture_0_7cm_m3m3`, dibalik), (4) `suhu_maks` (`suhu_maks_c`), dan (5) `riwayat_hotspot` (`hotspot_30h_3x3`, `log1p`, ketat `< t` pada `[t-30, t-1]`). Data hilang = `null` (`tidak_ada_data`), bukan `0`.
- **Normalisasi & kelas v1:** Kuantil `p01`–`p99` terklip `[0, 1]` dan ambang kelas `p50` (`sedang_min = 0,352676`) serta `p80` (`tinggi_min = 0,440945`) dipelajari dari pool gabungan 2 kotak periode **`2019–2022`** (`n_valid = 851.580`, laju dasar darat `0,035843`).
- **Baseline & metrik v1 (`2023–2025`):** `B1` (`riwayat_hotspot` saja), `B2` (klimatologi sel-bulan `2019–2022`), `B3` (gabungan 5 komponen). Metrik: ROC-AUC & PR-AUC dengan bootstrap blok mingguan (`7` hari, `2.000` iterasi, `seed = 42`). Hasil gabungan `h0..h3` lulus kriteria v1 (ROC `B3 = 0,8531..0,8558` > `B1 = 0,8185..0,8381` dan `B2 = 0,8246..0,8249`), namun **kalah tajam dari `B2` pada musim basah `Nov–Mei`** (ΔPR `-0,0647` [`-0,0830`; `-0,0462`]) dan **tahun `2024`** (ΔPR `-0,0366` [`-0,0896`; `-0,0013`]), seri pada `Riau` (ΔPR `B3−B2` melewati nol di semua horizon), serta pemetaan kuantil gabungan `2022` memperburuk distribusi cuaca OOS di Riau (`KS soil_moisture 0,0891 → 0,1947`).
- **Dasbor PR #91:** Membaca `/hulu/kerawanan_<wilayah>.json` (skema `kerawanan_v1`), default mati, pemilih horizon `Hari ini/+1/+2/+3`, arsir SVG `tidak_ada_data`, chip `Data usang` (`> 36` jam), popup 5 komponen + peringatan tetap non-probabilitas/bukan peringatan resmi. Ukuran *dry-run* `0,25°`: `riau` `382.367 B` (`373,4 KB`), `kalteng` `567.245 B` (`554,0 KB`).

**Kompatibilitas v2:** Seluruh definisi baru di draf K1 (`docs/protokol_kerawanan_v2.md`) mempertahankan skema waktu UTC, definisi 5 komponen dasar, aturan anti-kebocoran `< t`, perlakuan `null`, dan horizon `0..3`; perubahan utama yang dicatat eksplisit adalah (i) cakupan batas darat nyata 3 pulau (bukan 2 kotak bbox), (ii) resolusi `0,10°` (bukan `0,25°`) dengan radius lingkungan riwayat hotspot setara fisik (`~±0,25°`), (iii) periode kalibrasi `2019–2025` + uji terkunci `2026-01-01..2026-11-30`, dan (iv) varian pra-registrasi kelas/bobot per pulau.

---

## K0a. Audit Resolusi Asli Sumber Cuaca (Dokumentasi Resmi)

Semua kutipan di bawah diambil verbatim dari dokumentasi resmi pada **`2026-12-26`**:

| Sumber / Model | Resolusi Spasial Asli | Cakupan Variabel (Hujan, Suhu 2 m, Kelembapan Tanah) | Kutipan Verbatim Resmi | URL Resmi & Tanggal Akses |
| :--- | :--- | :--- | :--- | :--- |
| **CDS ERA5** (`reanalysis-era5-single-levels`) | **`0,25° × 0,25°`** (~28 km di ekuator) | Lengkap: `total_precipitation`, `2m_temperature`, `volumetric_soil_water_layer_1` (0–7 cm) | `"Horizontal resolution": "Reanalysis: 0.25° x 0.25° (atmosphere), 0.5° x 0.5° (ocean waves)"` | https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels (API `.../collections/reanalysis-era5-single-levels`, diakses `2026-12-26`) |
| **CDS ERA5-Land** (`reanalysis-era5-land`) | **`0,1° × 0,1°`** (native **`9 km`**) | Lengkap di CDS (`total_precipitation`, `2m_temperature`, `volumetric_soil_water_layer_1` 0–7 cm), **tetapi forcing atmosfer (termasuk hujan) berasal dari ERA5 0,25°** | `"Horizontal resolution": "0.1° x 0.1°; Native resolution is 9 km."` · `"Vertical resolution": "4 levels of the ECMWF surface model: Layer 1: 0 -7cm..."` · `"ERA5-Land uses as input to control the simulated land fields ERA5 atmospheric variables, such as air temperature and air humidity. This is called the atmospheric forcing."` | https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land (API `.../collections/reanalysis-era5-land`, diakses `2026-12-26`) |
| **Open-Meteo Archive** (`models=era5_land`) | **`0,1° (~11 km)`** | Suhu 2 m & kelembapan tanah tersedia; **hujan TIDAK tersedia langsung pada `models=era5_land`** (memakai forcing ERA5 via `era5_seamless`) | `"ERA5-Land | Global | 0.1° (~11 km) | Hourly | 1950 to present | Daily with 5 days delay"` · `"Precipitation, Rain, Snowfall: - *1"` · `"1 ERA5-Land is driven by atmospheric variables from ERA5 as its \"forcing,\" meaning it relies on the same data as ERA5."` | https://open-meteo.com/en/docs/historical-weather-api (diakses `2026-12-26`) |
| **Open-Meteo Archive / Historical Forecast** (`models=ecmwf_ifs`) | **`9 km`** (`O1280 grid`) | Lengkap: `precipitation`, `temperature_2m`, `soil_moisture_0_to_7cm` | `"ECMWF IFS | Global | 9 km | Hourly | 2017 to present | Every 6 hours with no delay"` · `"IFS HRES | Global | 9 km (O1280 grid) | Hourly | Every 6 hours | 2017-01-01"` | https://open-meteo.com/en/docs/historical-weather-api & https://open-meteo.com/en/docs/historical-forecast-api (diakses `2026-12-26`) |
| **Open-Meteo Forecast** (`ecmwf_ifs` / `dwd_icon` / `gfs`) | **ECMWF IFS HRES `9 km`**; DWD ICON `0,1° (~11 km)`; NOAA GFS `0,11° (~13 km)`; IFS open `0,25°` | `IFS HRES` 9 km mencakup hujan, suhu 2 m, dan kelembapan tanah | `"The ECMWF IFS model runs every 6 hours at a 9 km resolution."` · `"IFS HRES is the default global model in the generic weather forecast API if no higher resolution weather models are available."` | https://open-meteo.com/en/docs/ecmwf-api & https://open-meteo.com/en/docs (diakses `2026-12-26`) |
| **ECMWF Open Data (IFS Real-Time GRIB)** | **`0,1°`** (dari IFS `~9 km`) & **`0,25°`** | Permukaan (`-sfc`) dipisah dari tekanan (`-pl`); **ketersediaan `swvl1` (0–7 cm) di stream `0,1° -sfc` masih `[Belum Diverifikasi]`** | `"A finer 0.1° resolution is now published alongside the existing 0.25°, for the IFS streams (the AIFS streams remain 0.25° only). It is produced from the same high-resolution (~9 km) forecast."` | https://www.ecmwf.int/en/forecasts/datasets/open-data (diakses `2026-12-26`) |

**Kesimpulan batas bawah ukuran sel yang jujur (K0a):**
- Batas bawah ukuran sel yang jujur dan tidak melampaui resolusi masukan cuaca adalah **`0,10°` (~11,1 km di ekuator)**, yang tepat sejajar dengan grid `0,1°` **CDS ERA5-Land** (native `9 km`) dan **ECMWF IFS (`~9 km` / `0,1°`)**.
- **Sel `0,05°` (~5,6 km) TIDAK jujur untuk indeks berbasis cuaca**, karena lebih halus ~2× linear (4× luas) dari resolusi asli masukan cuaca (dan 5× linear / 25× luas dari forcing hujan ERA5 `0,25°`). Penggunaan `0,05°` akan menciptakan resolusi semu (*oversampling*) pada variabel cuaca sekaligus memicu ledakan jumlah sel dan penurunan tajam laju dasar kejadian api.
- Titik hotspot VIIRS `375 m` jauh lebih halus daripada `0,10°` dan **wajib dilaporkan sebagai agregasi cacah/biner ke sel `0,10°`**, bukan klaim resolusi prakiraan `375 m`.
- **Kaveat wajib pada `0,10°`:** walaupun suhu 2 m dan kelembapan tanah ERA5-Land beresolusi `0,1°` (`9 km`), komponen curah hujan (`defisit_hujan`, `cdd`) pada ERA5-Land secara fisik masih diturunkan dari forcing ERA5 `0,25°`.

---

## K0b. Ukuran Masalah: Jumlah Sel Darat Nyata 3 Pulau

Dihitung dengan `scripts/kerawanan_k0/hitung_grid_3_pulau.py` menggunakan poligon batas darat nyata **Natural Earth 1:10m Admin 1 – States, Provinces (`v5.1.1`)**:
- **Verifikasi lisensi batas (diakses `2026-12-26`):** URL https://www.naturalearthdata.com/about/terms-of-use/ — kutipan verbatim: *"All versions of Natural Earth raster + vector map data found on this website are in the public domain."* · *"No permission is needed to use Natural Earth."*
- **Cakupan provinsi Indonesia (`iso_a2 == "ID"`):**
  - **Sumatra (10 provinsi):** Aceh, Bangka-Belitung, Bengkulu, Jambi, Kepulauan Riau, Lampung, Riau, Sumatera Barat, Sumatera Selatan, Sumatera Utara (`76` ring poligon).
  - **Kalimantan bagian Indonesia:** Kalimantan Barat, Kalimantan Selatan, Kalimantan Tengah, Kalimantan Timur (`20` ring poligon; pada NE 10m v5.1.1, wilayah Kalimantan Utara masih tergabung dalam poligon Kalimantan Timur sehingga seluruh daratan Kalimantan Indonesia tercakup utuh, sedangkan Sarawak/Sabah/Brunei dikeluarkan).
  - **Papua bagian Indonesia:** Papua, Papua Barat (`26` ring poligon; pada NE 10m v5.1.1, kedua poligon ini mencakup seluruh daratan Pulau Papua bagian Indonesia `<= 141,0°E`, setara 6 provinsi pasca-pemekaran 2022: Papua, Papua Barat, Papua Barat Daya, Papua Tengah, Papua Pegunungan, Papua Selatan).

| Wilayah | Batas BBOX Poligon `[lon_min, lat_min, lon_max, lat_max]` | `0,25°` Sel Darat (BBOX) | `0,10°` Sel Darat (BBOX) | `0,05°` Sel Darat (BBOX) | Est. Luas Darat (`0,05°`, km²) |
| :--- | :--- | ---: | ---: | ---: | ---: |
| **Sumatra** | `[95,01; -5,93; 109,11; 5,91]` | `617` (`2.842`) | **`3.842`** (`17.303`) | `15.356` (`67.876`) | `475.132` |
| **Kalimantan (ID)** | `[108,68; -4,83; 119,01; 4,40]` | `695` (`1.716`) | **`4.333`** (`9.964`) | `17.381` (`38.874`) | `538.181` |
| **Papua (ID)** | `[129,71; -9,11; 140,98; 1,08]` | `521` (`2.021`) | **`3.309`** (`11.856`) | `13.315` (`46.762`) | `411.231` |
| **Total 3 Pulau** | — | **`1.833`** (`6.579`) | **`11.484`** (`39.123`) | **`46.052`** (`153.512`) | **`1.424.544`** |

*(Cek kewajaran: total estimasi luas `1.424.544 km²` konsisten `< 0,3%` terhadap luas geografis daratan Sumatra + Kalimantan Indonesia + Papua Indonesia ~1,428 juta km². Sebagai referensi tambahan untuk kendala kuota Open-Meteo Free Tier di K0c: pada `0,125°` total = **`7.364`** sel darat [`2.454` / `2.782` / `2.128`], dan pada `0,15°` total = **`5.114`** sel darat [`1.714` / `1.928` / `1.472`].)*

---

## K0c. Audit Kandidat Sumber Cuaca (Lisensi, Batas API, Skala, Latensi, Konsistensi)

### 1. Perbandingan Resmi Kandidat Sumber Cuaca

| Kandidat | Lisensi & Izin MIT/Non-Komersial (Kutipan Verbatim) | Batas Laju & Titik | Latensi Operasional | Skala `2018-12..2026-11` (8 th) / `2015..2026-11` (12 th) pada `0,10°` | Layak Latih / Operasi? |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **CDS ERA5-Land Bulk** (`reanalysis-era5-land`) | **`CC-BY-4.0`** (izin penuh proyek terbuka MIT & komersial dengan atribusi; DOI `10.24381/cds.e2161bac`). Kutipan API CDS: `"license": "CC-BY-4.0"` (https://cds.climate.copernicus.eu/api/catalogue/v1/collections/reanalysis-era5-land, diakses `2026-12-26`). | Unduhan berbasis antrean CDS per request area/bulan (batas dinamis antrean CDS; halaman `/live/limits` mengembalikan HTTP 404 pada `2026-12-26` sehingga angka kuota jam `[Belum Diverifikasi]`). | **~5–6 hari** (API CDS `2026-12-26` menunjukkan batas akhir `2026-12-20T00:00:00+00:00`; konsisten catatan ERA5T `"updated on a daily basis with ~5 days latency"`). | **288** request bulanan (8 th) / **429** request (12 th) untuk 3 bbox pulau. Est. NetCDF-4 kompres ~**7,67 GiB** (8 th) / **11,42 GiB** (12 th); mode streaming harian float32 **0,375 GiB** (8 th) / **0,559 GiB** (12 th). | **LATIH: LAYAK (utama)** · **OPERASI HARIAN: TIDAK** (latensi 5–6 hari, tanpa prakiraan `t+1..t+3`). |
| **CDS ERA5 Bulk** (`reanalysis-era5-single-levels`) | **`CC-BY-4.0`** (DOI `10.24381/cds.adbb2d47`). Kutipan API CDS: `"license": "CC-BY-4.0"`. | Sama dengan CDS ERA5-Land. | **~5–6 hari** (`"updated on a daily basis with ~5 days latency"`). | Hanya **`0,25°`** (tidak lebih halus dari v1). Est. NetCDF-4 kompres `0,25°`: **1,29 GiB** (8 th) / **1,92 GiB** (12 th). | Tidak memenuhi syarat sel lebih halus dari `0,25°`. |
| **Open-Meteo Archive API** (`/v1/archive`) | Data **`CC-BY-4.0`**; **Free API hanya non-komersial** (riset publik & situs nirlaba tanpa iklan/langganan diizinkan). Kutipan verbatim (https://open-meteo.com/en/terms & `/en/pricing`, diakses `2026-12-26`): *"You may only use the free API services for non-commercial purposes."* · *"Public research conducted at public institutions."* · *"The server code is open-source under AGPLv3; the weather data is CC BY 4.0."* | *"Less than 10'000 API calls per day, 5'000 per hour and 600 per minute."* · *"Requests for data covering more than 10 weather variables or extending over a period of more than 2 weeks for a single location are considered multiple API calls."* | ERA5/ERA5-Land: `"Daily with 5 days delay"`; ECMWF IFS: `"Every 6 hours with no delay"`. | Pada `0,10°` (`11.484` sel): **`2.396.875`** call berbobot (8 th = **239,7 hari** kuota 10k/hari) / **`3.569.884`** call (12 th = **357,0 hari**!). Selain itu `models=era5_land` tidak menyediakan `precipitation` (terbukti 775/775 null). | **LATIH BULK: TIDAK LAYAK** (terhalang batas 10.000 call/hari). |
| **Open-Meteo Forecast & Historical Forecast** (`models=ecmwf_ifs`, `9 km`) | Sama (`CC-BY-4.0`, Free API non-komersial, wajib atribusi). | Sama (`10.000` call berbobot/hari). **Temuan kritis:** 1 kali jalan operasional harian untuk `11.484` sel (`0,10°`) dengan cache lokal (`past_days=1, forecast_days=4` = 5 hari <= 14 hari) tetap **`11.484` call/hari > batas 10.000/hari** (tanpa cache lokal `18` hari = ~`14.765` call/hari)! | Real-time tiap **6 jam**, prakiraan hingga 15 hari (`h = 0..3` tersedia penuh). | Operasional harian **melebihi kuota gratis 10k/hari pada `0,10°`**, tetapi **muat pada `0,125°` (`7.364` call/hari)** atau **`0,15°` (`5.114` call/hari)** dengan cache lokal `past_days`. | **OPERASI HARIAN: LAYAK BILA `0,125°`/`0,15°` (cache lokal) ATAU paket berbayar pada `0,10°`**. |
| **ECMWF Open Data Real-Time GRIB** (`IFS 0,1° -sfc`) | **`CC-BY-4.0`** + ECMWF Terms of Use (diizinkan untuk proyek MIT & komersial dengan atribusi). Kutipan verbatim (https://www.ecmwf.int/en/forecasts/datasets/open-data, diakses `2026-12-26`): *"A subset of ECMWF real-time forecast data from the IFS and AIFS models is made available to the public free of charge. Their use is governed by the Creative Commons CC-BY-4.0 licence and the ECMWF Terms of Use."* | Unduhan berkas GRIB global langsung (tanpa batas 10.000 titik/hari; dipisah `-sfc` dan `-pl`). | Real-time tiap 6 jam; `"The 0.1° data is published about two hours after the 0.25° data"`. | Hanya beberapa berkas GRIB `-sfc` per hari untuk `h = 0..3` (tanpa panggilan per koordinat). **Perlu verifikasi ketersediaan `swvl1` 0–7 cm di stream `0,1° -sfc` (`[Belum Diverifikasi]`).** | **OPERASI HARIAN `0,10°`: KANDIDAT UTAMA** bila `swvl1` terkonfirmasi ada di `-sfc 0,1°`. |

### 2. Uji Empiris Bias Antar-Sumber (Sampel Kecil `2024-08`, 25 Sel Darat `0,1°`, Kalteng)

Diukur langsung melalui `scripts/kerawanan_k0/uji_sampel_cuaca.py` (`n = 775` sel-hari, `2024-08-01..2024-08-31` musim kemarau, sub-kotak `-2,6..-2,2; 113,8..114,2`):

| Pasangan Sumber | Variabel | `n` | Mean Acuan → Sumber | Bias (`Sumber − Acuan`) | MAE | `\|Bias\| / Std` | Rasio Std | KS | Catatan |
| :--- | :--- | ---: | :--- | ---: | ---: | ---: | ---: | ---: | :--- |
| **ECMWF IFS 9 km** vs **ERA5-Land 0,1°** | `sm_mean_m3m3` | 775 | `0,3020 → 0,2944` | **`-0,00761`** | `0,0377` | **`0,0901`** | `1,1427` | **`0,0994`** | Bias sangat kecil (~10× lebih kecil dibanding vs ERA5 `0,25°`) |
| **ECMWF IFS 9 km** vs **ERA5-Land 0,1°** | `tmax_c` | 775 | `30,73 → 31,07 °C` | `+0,342 °C` | `0,914 °C` | `0,3614` | `1,6011` | `0,3406` | Mean dekat, tetapi ragam & distribusi (KS) bergeser material |
| **ECMWF IFS 9 km** vs **ERA5-Land 0,1°** | `precip` / `hujan_14h` / `cdd` | 0 | `775/775` null di OM `era5_land` | — | — | — | — | — | Terbukti empiris: Open-Meteo `era5_land` tidak menyajikan presipitasi |
| **ECMWF IFS 9 km** vs **ERA5 0,25°** *(forcing hujan ERA5-Land)* | `hujan_14h_mm` | 775 | `32,80 → 84,22 mm` | **`+51,43 mm`** | `51,43 mm` | **`3,9378`** | `3,1395` | **`0,7677`** | **Bias hujan sangat besar di musim kemarau** (IFS jauh lebih basah dari ERA5) |
| **ECMWF IFS 9 km** vs **ERA5 0,25°** | `cdd_hari` | 775 | `1,14 → 0,42 hari` | `-0,724 hari` | `0,822 hari` | `0,4362` | `0,4828` | `0,1858` | Material — dampak langsung dari hujan IFS lebih tinggi |
| **ECMWF IFS 9 km** vs **ERA5 0,25°** | `sm_mean_m3m3` | 775 | `0,2221 → 0,2944` | `+0,07237` | `0,0800` | `1,1779` | `1,5707` | `0,4000` | Pergeseran besar akibat beda resolusi (`0,25°` vs `9 km`) |
| **ECMWF IFS 9 km** vs **ERA5 0,25°** | `tmax_c` | 775 | `32,37 → 31,07 °C` | `-1,293 °C` | `1,335 °C` | `0,8671` | `1,0144` | `0,4323` | Material |

**Implikasi konsistensi latih vs operasi:**
- Memakai **ERA5-Land (`0,1°`)** untuk pelatihan memangkas bias kelembapan tanah terhadap `ECMWF IFS (9 km)` hingga `~10×` lipat, tetapi **pergeseran curah hujan (`hujan_14h_mm`) dan ragam `tmax_c` tetap sangat material**.
- Tidak boleh ada pergeseran sumber tak terkendali: (a) seluruh evaluasi backtest historis (`2019–2025` & uji terkunci `2026`) memakai **satu sumber konsisten (`CDS ERA5-Land`)**, (b) untuk jalur operasional harian, kalibrasi kuantil **per pulau** (bukan gabungan 3 pulau!) wajib dipelajari dari tumpang tindih multi-tahun `2022–2025` (mencakup El Niño kering `2023` dan tahun basah `2022`, mengatasi cacat kalibrasi 1 tahun basah `2022` di v1), dan (c) uji degradasi operasional `ERA5-Land` vs `ECMWF IFS Historical Forecast` (`2022–2025`) dilaporkan terpisah sebelum aktivasi produksi.

---

## K0d. Hasil Uji Sampel Kecil di Server & Ekstrapolasi Ruang Disk

### 1. Pengukuran Nyata di Server (`upwind-heavy -w 4`, 25 Sel Darat `0,1°` × 44 Hari `2024-07-19..2024-08-31`)

| Uji Sampel | Waktu Unduh | Ukuran JSON Mentah | Ukuran Gzip | Kecepatan Unduh | Waktu Olah Harian + 14h/CDD | Byte/Sel-Hari (JSON / Gzip) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| Open-Meteo Archive `era5_land` | `4,645 dtk` | `933.581 B` (`911,7 KB`) | `140.199 B` (`136,9 KB`) | `196,27 KB/s` | `0,039 dtk` | `848,7 B` / `127,5 B` |
| Open-Meteo Archive `era5` | `2,231 dtk` | `933.398 B` (`911,5 KB`) | `153.341 B` (`149,7 KB`) | `408,57 KB/s` | `0,057 dtk` | `848,5 B` / `139,4 B` |
| Open-Meteo Hist. Forecast `ecmwf_ifs` | `3,101 dtk` | `933.671 B` (`911,8 KB`) | `159.052 B` (`155,3 KB`) | `294,02 KB/s` | `0,058 dtk` | `848,8 B` / `144,6 B` |

*(Catatan: berkas `~/.cdsapirc` belum tersedia di server saat K0 sehingga unduhan sampel CDS NetCDF langsung belum diukur waktu antreannya; estimasi ukuran NetCDF-4 CDS di bawah dihitung eksak dari dimensi grid bbox × jam × variabel × packing int16/kompresi deflate.)*

### 2. Ekstrapolasi Penuh 3 Pulau vs Batas Ruang Disk (`C:` ~160 GiB, Anggaran Kerawanan `<= 40 GiB`)

| Rentang & Resolusi | Sel Darat (BBOX) | CDS Bulk NetCDF Kompres (Estimasi) | Simpan Harian `float32` (3 Var) | Mode Streaming Puncak Disk | Open-Meteo Archive Call Berbobot (Hari @10k/hari) | Lolos Anggaran `<= 40 GiB`? |
| :--- | ---: | ---: | ---: | ---: | ---: | :--- |
| **2018-12..2026-11** (`2.922` hari, 96 bln) — `0,25°` | `1.833` (`6.579`) | `1,29 GiB` | `0,060 GiB` | `0,100 GiB` | `382.574` (`38,3` hari) | **Ya** |
| **2018-12..2026-11** (`2.922` hari, 96 bln) — **`0,10°`** | **`11.484`** (`39.123`) | **`7,67 GiB`** | **`0,375 GiB`** | **`0,615 GiB`** | `2.396.875` (**`239,7` hari**) | **Ya (CDS)** — jauh `< 40 GiB` |
| **2018-12..2026-11** (`2.922` hari, 96 bln) — `0,05°` | `46.052` (`153.512`) | `30,08 GiB` | `1,504 GiB` | `2,444 GiB` | `9.611.711` (`961,2` hari) | Mepet bila simpan mentah (tanpa kompres `120 GiB`) |
| **2015-01..2026-11** (`4.352` hari, 143 bln) — `0,25°` | `1.833` (`6.579`) | `1,92 GiB` | `0,089 GiB` | `0,129 GiB` | `569.802` (`57,0` hari) | **Ya** |
| **2015-01..2026-11** (`4.352` hari, 143 bln) — **`0,10°`** | **`11.484`** (`39.123`) | **`11,42 GiB`** | **`0,559 GiB`** | **`0,798 GiB`** | `3.569.884` (**`357,0` hari**) | **Ya (CDS)** — jauh `< 40 GiB` |
| **2015-01..2026-11** (`4.352` hari, 143 bln) — `0,05°` | `46.052` (`153.512`) | `44,80 GiB` | `2,240 GiB` | `3,180 GiB` | `14.315.594` (`1.431,6` hari) | **Melebihi 40 GiB** bila simpan NetCDF mentah |

**Simpulan K0d:** Pada **`0,10°`**, strategi **CDS ERA5-Land bulk per bulan** ke `~/upwind_data/era5` (bahkan bila menyimpan seluruh NetCDF terkompresi: `7,67–11,42 GiB`, apalagi bila dikonversi streaming ke matriks harian terkompresi `~/upwind_data/kerawanan/`: `0,38–0,80 GiB`) berada jauh di bawah anggaran **`40 GiB`** dan aman terhadap sisa nyata `C:` (~160 GiB). Waktu olah di CPU server (`0,039 dtk` untuk `25 × 44 = 1.100` sel-hari -> ~`35 µs/sel-hari`) diekstrapolasi ke `11.484 × 2.922 = 33,56 juta` sel-hari menjadi **~20 menit total CPU** (atau `< 8` menit dengan 3–4 worker `upwind-heavy` pada array numpy NetCDF langsung).

---

## K0e. Audit Titik Api (NASA FIRMS VIIRS), Cache, dan Efek Resolusi pada Laju Dasar

### 1. Sumber Resmi, Ketersediaan, Lisensi, dan Batas API (Diakses `2026-12-26`)

| Aspek | Fakta Resmi Terverifikasi | Kutipan Verbatim & Sumber Resmi |
| :--- | :--- | :--- |
| **VIIRS S-NPP** (`375 m`) | **`2012-01-20` s.d. `2026-11-02 15:40 UTC`** (SUDAH BERHENTI; tidak mencakup akhir uji `2026-11-30` maupun operasi mendatang) | `"VIIRS S-NPP data are available from 20 January 2012 to November 2, 2026"` · `"Suomi NPP) satellite ceased at 15:40 Universal Time (UTC) on November 2, 2026."` (NASA LANCE FIRMS FAQ, `https://www.earthdata.nasa.gov/data/tools/firms/faq`, arsip lokal `firms_faq.html`) |
| **VIIRS NOAA-20** (`375 m`) | **`2018-04-01` s.d. sekarang** (konsisten untuk arsip `VIIRS_NOAA20_SP`, uji `2026`, dan operasi `VIIRS_NOAA20_NRT`) | `"VIIRS NOAA-20 data are available from 1 April 2018 to the present"` (NASA LANCE FIRMS FAQ) |
| **VIIRS NOAA-21** (`375 m`) | **`2024-01-17` s.d. sekarang** (terlalu singkat untuk arsip kalibrasi multi-tahun) | `"VIIRS NOAA-21 are available from 17 January 2024 to the present."` (NASA LANCE FIRMS FAQ) |
| **Lisensi & Atribusi** | Data terbuka NASA (bebas pakai & publikasi dengan atribusi ilmiah wajib) | `"NASA promotes full and open sharing of data and we encourage publication of imagery from FIRMS"` · `"We acknowledge the use of imagery from the NASA LANCE FIRMS (https://earthdata.nasa.gov/firms), part of the NASA Earth Science Data and Information System (ESDIS)."` (NASA LANCE FIRMS FAQ) |
| **Batas API** | Maks **`5.000` transaksi / 10 menit**, `DAY_RANGE` **`1..5`** hari/permintaan | `"MAP_KEY limit is 5000 transactions / 10-minute interval."` · `"DAY_RANGE: 1 .. 5 - number of days to query at one time"` (https://firms.modaps.eosdis.nasa.gov/api/map_key/ & https://firms.modaps.eosdis.nasa.gov/api/area/, diakses `2026-12-26`) |
| **Definisi kategori `confidence`** | Masih **`[Belum Diverifikasi]`** (sama dengan catatan v1; halaman Earthdata mengembalikan 403 ke skrip non-browser) | Dicatat terbuka untuk verifikasi manual |

**Temuan kritis pemilihan sensor & periode:**
- Jika mempertahankan **satu sensor konsisten** (`VIIRS_NOAA20_SP` + `VIIRS_NOAA20_NRT`) agar tidak terjadi lompatan deteksi lintas-satelit pada periode uji `2026` dan operasi harian, tahun kalender penuh terawal adalah **`2019`** (warm-up `2018-12-01..2018-12-31`, pengembangan `2019–2025` = **7 tahun penuh**).
- Jika ingin mundur hingga **`2015`** (`2015–2018`), terpaksa mencampur `VIIRS_SNPP_SP` (yang sudah mati `2026-11-02`) dengan `VIIRS_NOAA20_SP`, sehingga muncul risiko pergeseran laju deteksi antar-sensor.

### 2. Inventaris Cache Server & Estimasi Unduhan 3 Pulau

- **Inventaris server saat K0:** `~/upwind_data/cache_firms/` berisi **`0` berkas CSV VIIRS** (cache CSV `2019–2022` Riau/Kalteng belum disalin dari `D:\upwind_data\kerawanan_cache` Laptop-1). Hanya ada 2 berkas log `pantau_api/firms_noaa20_2026-12-06..07.jsonl` (tanpa koordinat hotspot) dan ringkasan JSON v1 di `anotasi_cadangan/laporan_lokal/kerawanan/`.
- **Estimasi unduhan FIRMS untuk 3 pulau (setelah pengguna menyatakan `"kunci baru terpasang"`):**
  - `2018-12-01..2026-11-30` (NOAA-20 tunggal, `2.922` hari, potongan `5` hari × 3 bbox): **`1.755` permintaan API**, estimasi ukuran CSV **`~114–305 MiB`** (`~15–35 menit` pada jeda sopan `0,2–0,5 dtk/req`, jauh di bawah kuota `5.000` transaksi/10 mnt).
  - `2015-01-01..2026-11-30` (bila campur S-NPP + NOAA-20, `4.352` hari): **`2.613` permintaan API**, estimasi CSV **`~170–455 MiB`**.

### 3. Efek Resolusi Lebih Halus pada Laju Dasar Kejadian (`0,25°` vs `0,10°` vs `0,05°`)

- **Pengukuran empiris `2019–2022` di server:** **`[Belum Terukur di Server]`** karena berkas CSV `VIIRS_NOAA20_SP` Riau/Kalteng `2019–2022` belum berada di `~/upwind_data/cache_firms/` dan unduhan FIRMS baru ditahan sesuai aturan. Skrip `scripts/kerawanan_k0/analisis_firms_k0.py` sudah siap menghitung angka empiris tepat begitu cache disalin dari Laptop-1 atau kunci baru terpasang.
- **Batas analitik eksak dari laju dasar terverifikasi v1 (`0,25°`)** (`k = (0,25 / r)²`, sehingga `p_r ∈ [p_0.25 / k, p_0.25]`):

| Acuan v1 (`0,25°`) | Laju Dasar `0,25°` (`k = 1`) | `0,10°` (`k = 6,25`): Batas Bawah Terisolasi — Est. Klaster 2× — Batas Atas | `0,05°` (`k = 25`): Batas Bawah Terisolasi — Est. Klaster 2× — Batas Atas |
| :--- | ---: | :--- | :--- |
| Gabungan Riau+Kalteng `2019–2022` (protokol v1) | `0,03584` (`3,58%`) | **`0,57%` — `1,15%` — `3,58%`** | `0,14%` — `0,29%` — `3,58%` |
| Riau `2023–2025` (backtest v1) | `0,02740` (`2,74%`) | **`0,44%` — `0,88%` — `2,74%`** | `0,11%` — `0,22%` — `2,74%` |
| Kalteng `2023–2025` (backtest v1) | `0,04290` (`4,29%`) | **`0,69%` — `1,37%` — `4,29%`** | `0,17%` — `0,34%` — `4,29%` |

**Implikasi statistik:** Penurunan resolusi dari `0,25°` ke `0,10°` menurunkan laju dasar kejadian ~3–6× (ke kisaran **`~0,5%–1,4%`** sel-hari aktif, bahkan lebih rendah di musim basah & hutan pegunungan Papua), sehingga PR-AUC sel mentah menjadi jauh lebih kecil dan **evaluasi perlu diagregasi per wilayah-bulan** serta menggunakan baseline yang kuat. Pada `0,05°`, laju dasar jatuh ke `~0,1%–0,3%` (`> 99,7%` sel-hari bernilai nol).

---

## K0f. Kandidat Lapisan Tambahan: Peta Gambut & Tutupan Lahan (HANYA Kandidat — TIDAK Dibangun)

> **Peringatan wajib:** Seluruh kandidat di bawah berstatus **"fitur yang belum divalidasi"** (*unvalidated feature*). Lapisan ini **tidak dibangun** pada K0 dan tidak boleh dimasukkan ke model operasional sebelum melalui pra-registrasi varian dan bukti peningkatan di luar sampel.

| Kategori & Kandidat | Sumber & URL Resmi (Diakses `2026-12-26`) | Lisensi (Kutipan Verbatim) | Resolusi / Format | Kelayakan & Risiko |
| :--- | :--- | :--- | :--- | :--- |
| **Gambut: PEATMAP** (Xu dkk., 2018) | Research Data Leeds — https://archive.researchdata.leeds.ac.uk/251/ (DOI `10.1016/j.catena.2017.09.010`) | **`CC BY 4.0`** — *"Creative Commons Attribution 4.0 International (CC BY 4.0)"* | Vektor global (`9 MB`), kompilasi meta-analisis | **Memadai sebagai kandidat tabir gambut/non-gambut** pada skala `0,10°` (~11 km). Risiko: batas kompilasi heterogen antar-sumber, tanpa kedalaman gambut aktual; **fitur yang belum divalidasi**. |
| **Gambut: CIFOR Global Wetlands v3** (Gumbricht dkk., 2017) | CIFOR SWAMP — https://www2.cifor.org/global-wetlands/ | Unduh bebas untuk analisis setelah registrasi guest-book (*"freely access and explore maps... as well as download the data for further analysis"*); **teks lisensi redistribusi formal SPDX `[Belum Diverifikasi]`** | GeoTIFF **`~236 m`** (*"approximately 236 m"*), mencakup kelas gambut & estimasi kedalaman | Resolusi lebih dari cukup untuk fraksi gambut per sel `0,10°`. Risiko: syarat redistribusi belum terverifikasi SPDX + peta berbasis model hidrologis-topografis; **fitur yang belum divalidasi**. |
| **Gambut: Peta Lahan Gambut Nasional KLHK / BRGM / BBSDLP** | Portal resmi pemerintah Indonesia | **`[Belum Diverifikasi]`** (lisensi terbuka/redistribusi proyek MIT belum ditemukan publik tanpa permohonan resmi) | Umumnya 1:50.000 / 1:250.000 (sangat rinci) | Secara tematik paling relevan untuk Indonesia, tetapi **tidak memadai untuk repositori terbuka MIT** selama izin redistribusi belum terverifikasi; **fitur yang belum divalidasi**. |
| **Tutupan Lahan: ESA WorldCover 10 m** (v100 2020 / v200 2021) | Registry of Open Data on AWS (VITO/ESA) — https://registry.opendata.aws/esa-worldcover-vito/ (DOI `10.5281/zenodo.7254221`) | **`CC-BY 4.0`** — *"License: CC-BY 4.0"* · *"10 m resolution based on Copernicus Sentinel-1 and Sentinel-2 data. The WorldCover product comes with 11 land cover classes"* | Raster COG **`10 m`**, 11 kelas (termasuk *Grassland*, *Shrubland*, *Tree cover*, *Cropland*, *Herbaceous wetland*) | **Sangat memadai sebagai kandidat tabir sabana selatan Papua vs hutan/lahan basah** (diagregasi menjadi fraksi tutupan per sel `0,10°`). Risiko: potret statis 2020–2021 (tidak menangkap pembukaan lahan 2022–2026); **fitur yang belum divalidasi**. |
| **Tutupan Lahan: ESA CCI / C3S Global Land Cover** | Copernicus CDS — https://cds.climate.copernicus.eu/datasets/satellite-land-cover (DOI `10.24381/cds.006f2c9a`) | `other` (gabungan `CC-BY-4.0` + lisensi khusus C3S & VITO PROBA-V pada metadata CDS — **kelayakan redistribusi turunan perlu verifikasi PDF lisensi**) | NetCDF-4 **`300 m`**, tahunan **`1992–2025`**, 22/37 kelas | Keunggulan: deret waktu tahunan (meminimalkan kebocoran perubahan tutupan lahan). Risiko: syarat lisensi non-tunggal; **fitur yang belum divalidasi**. |

**Catatan khusus Papua:** Sebaran api di Pulau Papua didominasi oleh **sabana/padang rumput musiman Papua Selatan (Merauke–Wasur–Mappi)** yang berkarakter non-gambut, pembakaran cepat saat kemarau (kering musiman kuat), berbeda tajam dari kebakaran gambut lambat/membara di Riau dan Kalimantan Tengah serta hutan hujan pegunungan tengah Papua yang hampir selalu nol. Tabir fraksi tutupan lahan (ESA WorldCover) atau stratifikasi per pulau sangat relevan sebagai eksperimen lanjutan, tetapi tetap wajib diperlakukan sebagai **fitur yang belum divalidasi**.

---

## K0g. Risiko Ilmiah yang Wajib Dinyatakan Jujur

1. **Kelemahan v1 yang sudah terbukti:** Indeks 5 komponen bobot sama rata **tidak konsisten mengalahkan klimatologi bulanan `B2`** — kalah tajam pada **musim basah (`Nov–Mei`)** (ΔPR `-0,0647`), kalah pada tahun **`2024`** (ΔPR `-0,0366`), dan seri pada kotak **Riau**. Tidak ada jaminan perluasan ke 3 pulau dan `0,10°` akan otomatis mengalahkan `B2`.
2. **Heterogenitas rezim api lintas 3 pulau:** Sumatra (gambut pesisir timur + perkebunan/Bukit Barisan dengan pola dua puncak kemarau di utara/Riau), Kalimantan (gambut kubah luas selatan–tengah dengan lonjakan ekstrem saat El Niño), dan Papua (sabana musiman selatan non-gambut vs pegunungan tinggi bercurah hujan sangat tinggi) memiliki distribusi cuaca dan mekanisme penyalaan yang jauh berbeda. Ambang kelas gabungan (`V0`) berisiko menandai satu pulau selalu "rendah" atau selalu "tinggi".
3. **Laju dasar rendah pada sel halus (`0,10°`):** >98,5% sel-hari bernilai nol (di Papua pegunungan dan musim basah bisa >99,8% nol). Akibatnya, *precision* absolut kelas `tinggi` akan makin kecil dan PR-AUC pooled sangat sensitif pada sedikit bulan ekstrem; oleh karena itu metrik perlu diagregasi per `(pulau, bulan)` dan dilaporkan bersama CI bootstrap blok.
4. **Pergeseran sumber cuaca latih vs operasional:** Uji sampel membuktikan bias presipitasi 14 hari `ECMWF IFS (9 km)` vs `ERA5` sangat besar (`+51,43 mm`, `KS = 0,7677`). Backtest berbasis reanalisis `ERA5-Land` tetap akan optimistis dibanding prakiraan operasional `t+1..t+3`.
5. **Keterbatasan label VIIRS:** Lintasan satelit polar (~2×/hari di ekuator) terhalang awan dan asap tebal, dan label biner `>= 1` hotspot tidak mengukur luas terbakar maupun intensitas kebakaran bawah permukaan gambut.
6. **Risiko kebocoran historis (`2023–2025` sudah dilihat pada v1):** Tahun `2023–2025` telah dipakai sebagai evaluasi v1; pada v2 tahun tersebut **tidak boleh** diperlakukan sebagai periode uji terkunci, melainkan masuk periode pengembangan/kalibrasi, sedangkan uji terkunci baru adalah **`2026-01-01..2026-11-30`**.

---

## Penyimpangan (Dilaporkan Jujur)

1. **Cache FIRMS `2019–2022` belum ada di server:** `~/upwind_data/cache_firms/` kosong sehingga perhitungan empiris fraksi sel-hari ber-api pada `0,25°` vs `0,10°` vs `0,05°` untuk Riau/Kalteng `2019–2022` berstatus **`[Belum Terukur di Server]`** (unduhan FIRMS ditahan sesuai instruksi `"kunci baru terpasang"`). Sebagai gantinya, disediakan skrip siap-jalan (`scripts/kerawanan_k0/analisis_firms_k0.py`) dan batas analitik eksak dari laju dasar v1.
2. **Tidak ada uji unduh CDS langsung di server:** `~/.cdsapirc` tidak ditemukan di server (tidak dibaca/dicari), sehingga ukuran NetCDF-4 CDS di K0d dihitung dari dimensi grid aktual + faktor packing standar, sementara pengukuran jaringan nyata dilakukan terhadap 3 endpoint Open-Meteo tanpa kunci.
3. **Halaman `confluence.ecmwf.int` & `cds.climate.copernicus.eu/live/limits` tidak dapat diakses skrip (`HTTP 403`/`404`):** Verifikasi ERA5/ERA5-Land diambil langsung dari API katalog resmi Copernicus CDS (`cds.climate.copernicus.eu/api/catalogue/v1/collections/...`) dan situs resmi ECMWF Open Data (`ecmwf.int`), sedangkan angka kuota antrean CDS per jam ditandai `[Belum Diverifikasi]`.
4. **Batas provinsi Natural Earth 10m v5.1.1:** Memakai 33 entitas provinsi historis (Kalimantan Utara tergabung di poligon Kalimantan Timur; Papua 6 provinsi pasca-2022 tergabung di poligon Papua + Papua Barat). Total luas darat 3 pulau identik secara geografis (`1.424.544 km²`), tetapi pelaporan per-provinsi pasca-2022 memerlukan batas admin terbaru jika suatu saat dibutuhkan.
5. **Ketersediaan `swvl1` 0–7 cm pada stream `ECMWF Open Data 0,1° -sfc`:** Masih berstatus **`[Belum Diverifikasi]`**; wajib dicek pada satu berkas GRIB sampel sebelum memilih jalur operasional K2.
