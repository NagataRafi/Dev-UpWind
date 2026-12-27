# Protokol Kerawanan Api v2 — Bagian SEKUNDER (Koreksi Kuantil IFS, Operasional, & Uji Prospektif 2027)

> **STATUS: HANYA DRAF (`DRAF_BELUM_TERKUNCI`, `2.0.0-draft.3`) — BELUM TERKUNCI.**  
> **Kebijakan amendemen:** Bagian **SEKUNDER boleh diamendemen sampai `2027-01-01`** dengan mencatat alasan tertulis, nomor versi baru, dan hash SHA-256 baru di dokumen ini serta `Changelog.md`. Mulai **`2027-01-01`**, bagian SEKUNDER dibekukan selama periode uji prospektif `2027`. Perubahan pada bagian SEKUNDER **tidak pernah mengubah** bagian PRIMER (`docs/protokol_kerawanan_v2_primer.md`).

---

## 1. Identitas & Hash Draf Bagian SEKUNDER

- **Berkas konfigurasi SEKUNDER:** `config/kerawanan_protokol_v2_sekunder.json` (`2.0.0-draft.3`)
- **Hash SHA-256 draf `config/kerawanan_protokol_v2_sekunder.json` (belum final):**  
  `47ad513295db257ab646b665477fd9010ce067d18513431d36d1f2a7e8d42db2`

---

## 2. Verifikasi Resmi Sumber IFS Historis (`2026-12-27`)

Seluruh fakta di bawah diverifikasi langsung dari dokumentasi resmi dan metadata berkas publik pada **`2026-12-27`**:

| Sumber / Mirror | Ketersediaan Arsip `0,1°` (`0p1`) | Mencakup `2022–2025`? | Ketersediaan `swvl1` (`0–7 cm`) di `-sfc` | Kutipan Verbatim & URL Resmi (Diakses `2026-12-27`) |
| :--- | :--- | :---: | :---: | :--- |
| **ECMWF Open Data Portal** (`data.ecmwf.int/forecasts/`) | `0,1°` diluncurkan **`20 Okt 2026`**; retensi portal hanya **12 siklus terakhir (`~2–3 hari`)** | **TIDAK** | **YA — terverifikasi langsung** (`param="vsw"`, `levtype="sol"`, `levelist="1"` dalam berkas `-sfc.grib2` / `.index`) | *"New from 20 October 2026: A finer 0.1° resolution is now published alongside the existing 0.25°, for the IFS streams..."* · *"At 0.1°, each run is split into separate surface and pressure-level files (-sfc and -pl)..."* · *"Data are retained for the most recent 12 forecast runs, corresponding to approximately 2–3 days of forecasts..."* · *"Only a single ID is used for Volumetric soil water and Soil Temperature, with layer 1 having level=1... Layers 1-4 are available."* (https://www.ecmwf.int/en/forecasts/datasets/open-data) |
| **AWS Open Data Mirror** (`s3://ecmwf-forecasts`) | **`0p1/` terverifikasi mulai `2026-10-20 06z`** (prefix `20261020/00z` masih hanya `0p25/`; arsip `0p25`/`0p4` di bucket mulai `2023-01-18`) | **TIDAK** (`0p1` hanya ~2 bulan) | **YA** (mirror identik; uji `.index` `20261226000000-6h-oper-fc-sfc.index` `10.593 B` memuat `vsw L1` `1,47 MB`, `2t` `1,36 MB`, `mx2t3` `1,31 MB`, `tp` `1,35 MB` via HTTP Range) | *"Note: The ECMWF Open Data Portal provides a rolling archive (most recent forecast runs), while the AWS replica bucket is updated as new data are published and may retain older data conventions/versions over time."* · `CC-BY-4.0` (https://registry.opendata.aws/ecmwf-forecasts/ & `ecmwf-forecasts.yaml`) |
| **Azure & Google Cloud Mirrors** | Tidak mungkin lebih awal dari tanggal peluncuran ECMWF **`2026-10-20`** (`0p25`/`0p4` historis di Azure/GCP **`[Belum Diverifikasi]`** langsung karena halaman portal membutuhkan JS/blokir skrip) | **TIDAK** | Sama dengan stream ECMWF (`vsw L1`) | Rujukan mirror tercantum di https://www.ecmwf.int/en/forecasts/datasets/open-data |
| **Open-Meteo Historical Forecast API** (`models=ecmwf_ifs`) | **IFS HRES `9 km (O1280 grid)` sejak `2017-01-01`** | **YA** (`2017` s.d. sekarang) | **YA** (`soil_moisture_0_to_7cm`, `temperature_2m`, `precipitation`) | *"IFS HRES | Global | 9 km (O1280 grid) | Hourly | Every 6 hours | 2017-01-01"* (https://open-meteo.com/en/docs/historical-forecast-api) · Kuota Free API non-komersial: *"Less than 10'000 API calls per day, 5'000 per hour and 600 per minute."* · *"Requests for data covering more than 10 weather variables or extending over a period of more than 2 weeks for a single location are considered multiple API calls."* (https://open-meteo.com/en/terms & `/en/pricing`) |

---

## 3. Rancangan Koreksi Kuantil IFS vs ERA5-Land (Periode Kalibrasi Realistis)

**Temuan & dampak penting:** Karena `ECMWF Open Data 0,1° (0p1)` baru tersedia sejak **`2026-10-20 06z`** (~2 bulan, hanya musim peralihan/basah), **arsip GRIB `0p1` tidak dapat dipakai langsung untuk kalibrasi 4 tahun `2022–2025`**. Oleh karena itu, koreksi kuantil dirancang dalam **dua tahap yang jujur dan realistis tanpa menyentuh label/uji `2026`**:

1. **Tahap 1 — Kalibrasi Kuantil Multi-Tahun (`2022-01-01..2025-12-31`, Sampel Berstrata Open-Meteo Historical Forecast `ecmwf_ifs` 9 km vs CDS ERA5-Land `0,1°`):**
   - **Periode:** **`2022-01-01..2025-12-31`** (`4` tahun penuh mencakup basah `2022` dan El Niño `2023`; tidak menyentuh `2026`).
   - **Skala & kuota:** Alih-alih seluruh `11.484` sel (yang butuh `1.205.820` call berbobot = `121` hari), kalibrasi memakai **sampel berstrata `60` sel darat per pulau (`180` sel total)** yang mencakup sebaran lintang/elevasi/gambut-non-gambut. Kebutuhan kuota Open-Meteo: `180 × ceil(1.461 / 14) = 18.900` call berbobot = **`~2` hari** pada kuota gratis `10.000` call/hari.
   - **Strata pemetaan:** **Terpisah per pulau** (`sumatra`, `kalimantan`, `papua`).
   - **Variabel kandidat:** `hujan_14h_mm`, `soil_moisture_0_7cm_m3m3`, `suhu_maks_c`, plus uji bias material `precip_sum_mm` & `cdd_hari` (`|bias|/std > 0,25` atau `KS > 0,15` atau `rasio_std ∉ [0,80; 1,25]`).
   - **Metode:** Pemetaan kuantil monoton **41 simpul** (`0,00; 0,025; ...; 1,00`), tanpa ekstrapolasi (+ penanda `di_luar_rentang_kalibrasi`).
   - **Validasi pra-kunci tanpa `2026`:** **LOYO 4 lipatan (`2022..2025`)** — diterima per `(pulau, variabel)` hanya jika menurunkan rata-rata `KS` dan `|bias|/std` OOS pada minimal `3/4` tahun LOYO serta tidak menurunkan `PR-AUC` indeks `> 0,005`.
2. **Tahap 2 — Uji Kesetaraan Singkat `ECMWF Open Data 0p1 GRIB` vs `Open-Meteo ecmwf_ifs` (`2026-10-21..2026-12-26`):**
   - Murni diagnostik cuaca (**tanpa hotspot `2026`**) pada `180` sel berstrata yang sama selama ~67 hari tumpang tindih arsip `0p1` AWS S3.
   - **Dampak bila ada selisih material:** dicatat jujur dan boleh ditindaklanjuti melalui amendemen SEKUNDER berhash sebelum `2027-01-01` (termasuk catatan apakah pemetaan Tahap 1 masih valid untuk GRIB `0p1` langsung atau perlu dikalibrasi ulang sesudah akumulasi 1 tahun penuh GRIB `0p1` selesai).

---

## 4. Rencana Rantai Operasional Harian & Uji Prospektif `2027` (HANYA RENCANA — Belum Dibangun)

1. **Penjadwalan terpisah di server:** Unit systemd baru **`upwind-kerawanan-prospektif.timer`** + **`.service`** berjalan **1×/hari pukul `01:30 WIB` (`18:30 UTC`)**, `Nice=10`, `IOSchedulingClass=idle`, worker `<= 4` (`upwind-heavy`), **tidak memodifikasi `upwind-terkini.timer` maupun `nginx`**.
2. **Rantai operasional harian:**
   - **Cuaca:** unduh 4 pesan GRIB2 stream `0p1 -sfc` (`vsw` level 1, `2t`, `mx2t3`, `tp`) via HTTP `Range` (`~5,5 MB/langkah`, `CC-BY-4.0`, tanpa batas 10.000 call/hari) + cache harian lokal untuk jendela 14 hari lampau + koreksi kuantil per pulau terkunci.
   - **Hotspot:** `NASA FIRMS VIIRS_NOAA20_NRT` (`[t-30, t-1]` UTC, ketat `< t`).
   - **Skor:** `V0` dan varian terpilih per pulau untuk horizon `h = 0, 1, 2, 3`.
3. **Arsip hanya-tambah (*append-only*):** keluaran harian ditulis tak-diubah ke `~/upwind_data/kerawanan/arsip_prospektif/YYYY/MM/kerawanan_<pulau>_<YYYY-MM-DD>.json.gz` beserta baris log `manifest_sha256.jsonl` (stempel waktu UTC + SHA-256), sehingga waktu terbit terbukti mendahului target `t+1..t+3`.
4. **Uji Prospektif Sekunder (`2027-01-01..2027-12-31`):**
   - Evaluasi pasca-kejadian terpisah dari uji retrospektif `2026`, menggunakan label **`VIIRS_NOAA20_SP`** (pasca-jeda 2–3 bulan; pembanding awal `VIIRS_NOAA20_NRT` ditandai sementara).
   - **Metrik:** `PR-AUC` & `ROC-AUC` agregat wilayah-bulan per horizon `h = 0, 1, 2, 3` (mengukur degradasi nyata *lead-time* prakiraan cuaca), `ΔPR`/`ΔROC` vs `B1`, `B2`, `B3_pers7` (bootstrap blok spasial-mingguan), *precision/recall/lift* kelas `tinggi`, monotonisitas kelas, dan `%` sel terjepit `di_luar_rentang_kalibrasi`.
5. **Beban & dampak dasbor:** CPU `<= 4` core, puncak RAM `< 1,5 GiB`, durasi `< 3` menit/hari, arsip gzip `~330–500 MiB/tahun`; jika kelak lolos ke dasbor, memakai skema `kerawanan_v2` columnar (`~250–450 KiB` gzip/pulau) dengan Leaflet Canvas (`L.canvas()`), pemilih 3 pulau, default mati, dan peringatan non-probabilitas/non-resmi (BMKG & SiPongi+).

---

## 5. Riwayat Amendemen Bagian SEKUNDER

*(Kosong — belum ada amendemen; batas waktu amendemen `2027-01-01`.)*
