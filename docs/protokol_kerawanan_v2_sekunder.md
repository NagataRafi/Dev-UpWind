# Protokol Kerawanan Api v2 — Bagian SEKUNDER (Koreksi Kuantil IFS, Operasional, & Uji Prospektif 2027)

> **STATUS: HANYA DRAF (`DRAF_BELUM_TERKUNCI`, `2.0.0-draft.5`, Amendemen `A-SEC-002`) — BELUM TERKUNCI.**  
> **Kebijakan amendemen:** Bagian **SEKUNDER boleh diamendemen sampai `2027-01-01`** dengan mencatat alasan tertulis, nomor versi baru, dan hash SHA-256 baru di dokumen ini serta `Changelog.md`. Mulai **`2027-01-01`**, bagian SEKUNDER dibekukan selama periode uji prospektif `2027`. Perubahan pada bagian SEKUNDER **tidak pernah mengubah** bagian PRIMER (`docs/protokol_kerawanan_v2_primer.md`).

---

## 1. Identitas & Hash Draf Bagian SEKUNDER

- **Berkas konfigurasi SEKUNDER:** `config/kerawanan_protokol_v2_sekunder.json` (`2.0.0-draft.5`)
- **Hash SHA-256 draf `config/kerawanan_protokol_v2_sekunder.json` (belum final):**  
  `1f5653f82ed1846aacaae6b3f568ae786d17d5c1cdb9ae3c6c5bdbe7c70ebeec`

---

## 2. Verifikasi Resmi Sumber IFS Historis (`2026-12-27`)

Seluruh fakta di bawah diverifikasi langsung dari dokumentasi resmi dan metadata berkas publik pada **`2026-12-27`**:

| Sumber / Mirror | Ketersediaan Arsip `0,1°` (`0p1`) | Mencakup `2022–2025`? | Ketersediaan `swvl1` (`0–7 cm`) di `-sfc` | Kutipan Verbatim & URL Resmi (Diakses `2026-12-27`) |
| :--- | :--- | :---: | :---: | :--- |
| **ECMWF Open Data Portal** (`data.ecmwf.int/forecasts/`) | `0,1°` diluncurkan **`20 Okt 2026`**; retensi portal hanya **12 siklus terakhir (`~2–3 hari`)** | **TIDAK** | **YA — terverifikasi langsung** (`param="vsw"`, `levtype="sol"`, `levelist="1"` dalam berkas `-sfc.grib2` / `.index`) | *"New from 20 October 2026: A finer 0.1° resolution is now published alongside the existing 0.25°, for the IFS streams..."* · *"At 0.1°, each run is split into separate surface and pressure-level files (-sfc and -pl)..."* · *"Data are retained for the most recent 12 forecast runs, corresponding to approximately 2–3 days of forecasts..."* · *"Only a single ID is used for Volumetric soil water and Soil Temperature, with layer 1 having level=1... Layers 1-4 are available."* (https://www.ecmwf.int/en/forecasts/datasets/open-data) |
| **AWS Open Data Mirror** (`s3://ecmwf-forecasts`) | **`0p1/` terverifikasi mulai `2026-10-20 06z`** (prefix `20261020/00z` masih hanya `0p25/`; arsip `0p25`/`0p4` di bucket mulai `2023-01-18`) | **TIDAK** (`0p1` hanya ~2 bulan) | **YA** (uji `.index` `20261226000000-6h-oper-fc-sfc.index` `10.593 B` memuat `vsw L1` `1,47 MB`, `2t` `1,36 MB`, `mx2t3` `1,31 MB`, `tp` `1,35 MB` via HTTP Range) | *"Note: The ECMWF Open Data Portal provides a rolling archive (most recent forecast runs), while the AWS replica bucket is updated as new data are published and may retain older data conventions/versions over time."* · `CC-BY-4.0` (https://registry.opendata.aws/ecmwf-forecasts/ & `ecmwf-forecasts.yaml`) |
| **Azure & Google Cloud Mirrors** | Tidak mungkin lebih awal dari tanggal peluncuran ECMWF **`2026-10-20`** (`0p25`/`0p4` historis di Azure/GCP **`[Belum Diverifikasi]`** langsung karena portal JS) | **TIDAK** | Sama dengan stream ECMWF (`vsw L1`) | Rujukan mirror tercantum di https://www.ecmwf.int/en/forecasts/datasets/open-data |
| **Open-Meteo Historical Forecast API** (`models=ecmwf_ifs`) | **IFS HRES `9 km (O1280 grid)` sejak `2017-01-01`** | **YA** (`2017` s.d. sekarang) | **YA** (`soil_moisture_0_to_7cm`, `temperature_2m`, `precipitation`) | *"IFS HRES | Global | 9 km (O1280 grid) | Hourly | Every 6 hours | 2017-01-01"* (https://open-meteo.com/en/docs/historical-forecast-api) · Kuota Free API non-komersial: *"Less than 10'000 API calls per day, 5'000 per hour and 600 per minute."* (https://open-meteo.com/en/terms & `/en/pricing`) |

---

## 3. Rancangan Koreksi Kuantil IFS vs Acuan CDS (Amendemen `A-SEC-002`)

Menyelaraskan dengan **Opsi Cadangan K1e** pada draf PRIMER `2.0.0-draft.4`, acuan kalibrasi kuantil IFS dibagi secara eksplisit menurut kelompok variabel:

| Kelompok Variabel | Variabel Kandidat Dikoreksi | Acuan Latih CDS | Pemasangan Sel Sampel |
| :--- | :--- | :--- | :--- |
| **Curah hujan** | `hujan_14h_mm`, plus uji bias material `precip_sum_mm` & `cdd_hari` | **CDS `reanalysis-era5-single-levels` (`0,25°`)** *(BUKAN ERA5-Land)* | Setiap sel sampel `0,10°` dipetakan secara deterministik ke **sel induk ERA5 `0,25°` pemuatnya tanpa interpolasi** (`petakan_sel_010_ke_era5_025`). |
| **Suhu & kelembapan tanah** | `suhu_maks_c`, `soil_moisture_0_7cm_m3m3` | **CDS `reanalysis-era5-land` (`0,10°`)** | Pemasangan langsung `1-ke-1` pada koordinat pusat sel `0,10°`. |

Karena `ECMWF Open Data 0,1° (0p1)` baru tersedia sejak **`2026-10-20 06z`** (~2 bulan), arsip GRIB `0p1` tidak dapat dipakai langsung untuk kalibrasi `2022–2025`. Koreksi kuantil dirancang dalam **dua tahap** tanpa menyentuh uji `2026`:

1. **Tahap 1 — Kalibrasi Multi-Tahun (`2022-01-01..2025-12-31`, Sampel Berstrata Open-Meteo Historical Forecast `ecmwf_ifs` 9 km):**
   - Sampel berstrata **`60` sel darat `0,10°` per pulau (`180` sel total)** dengan syarat tambahan **`<= 1` sel sampel per sel induk ERA5 `0,25°`** (`60` sel induk `0,25°` unik per pulau = `180` sel induk unik) agar distribusi kalibrasi curah hujan tidak terduplikasi pada satu sel `0,25°` yang sama. Kebutuhan kuota tetap `180 × ceil(1.461 / 14) = 18.900` call berbobot = **`~2` hari** pada kuota gratis `10.000` call/hari.
   - Pemetaan kuantil monoton **41 simpul**, **terpisah per pulau** (`sumatra`, `kalimantan`, `papua`), tanpa ekstrapolasi (+ penanda `di_luar_rentang_kalibrasi`).
   - Validasi pra-kunci tanpa `2026`: **LOYO 4 lipatan (`2022..2025`)** — diterima per `(pulau, variabel)` bila menurunkan rata-rata `KS` dan `|bias|/std` OOS pada minimal `3/4` tahun dan tidak menurunkan `PR-AUC` indeks `> 0,005`.
2. **Tahap 2 — Uji Kesetaraan Singkat `ECMWF Open Data 0p1 GRIB` vs `Open-Meteo ecmwf_ifs` (`2026-10-21..2026-12-26`):**
   - Diagnostik cuaca saja (**tanpa hotspot `2026`**) pada `180` sel berstrata yang sama (~67 hari), memverifikasi kesetaraan baik untuk hujan terhadap acuan ERA5 `0,25°` maupun suhu/kelembapan tanah terhadap acuan ERA5-Land `0,10°`. Bila berbeda material, ditindaklanjuti lewat amendemen SEKUNDER berhash sebelum `2027-01-01`.

---

## 4. Rencana Rantai Operasional Harian & Uji Prospektif `2027` (HANYA RENCANA — Belum Dibangun)

1. **Penjadwalan wajib harian akibat retensi ~12 run ECMWF:**
   - Karena portal `data.ecmwf.int/forecasts/` hanya menyimpan **rolling archive ~12 run terakhir (`~2–3` hari)**, unit systemd terpisah **`upwind-kerawanan-prospektif.timer`** + **`.service`** **wajib mengunduh setiap hari** (jadwal `01:30 WIB` / `18:30 UTC`, `Nice=10`, `IOSchedulingClass=idle`, worker `<= 4` via `upwind-heavy`, **tidak memodifikasi `upwind-terkini.timer` maupun `nginx`**).
2. **Simpan HANYA potongan sel 3 pulau — BUKAN medan global (hitung ulang ukuran):**
   - **Medan global TIDAK disimpan:** 1 berkas GRIB2 `0p1 -sfc` penuh ~`65 MiB` × `32` langkah 3-jaman (`0..96h`) = **`~2,08 GiB/hari`** (**`~759 GiB/tahun`**). Unduhan harian memakai HTTP `Range` untuk 4 pesan (`vsw L1`, `2t`, `mx2t3`, `tp` = `~5,5 MiB` × `32` = `~176 MiB` sementara), langsung diekstrak ke **`11.484` sel darat 3 pulau**, lalu berkas GRIB sementara segera dihapus. Koreksi kuantil operasional memetakan hujan ke acuan ERA5 `0,25°`, sedangkan suhu/kelembapan tanah ke acuan ERA5-Land `0,10°`.
   - **Rincian ukuran arsip potongan 3 pulau (hitung ulang):**
     - **Potongan cuaca harian 3 pulau (`.npz`, `float32`, 4 var harian × 4 horizon × `11.484` sel):** `11.484 × 4 × 4 × 4 B = 734.976 B` = **`717,8 KiB/hari`** mentah → **`~250–325 KiB/hari`** terkompresi (`~89,1–115,8 MiB/tahun` untuk `365` hari). *(Jika opsi potongan 3-jaman penuh disimpan: `5,61 MiB/hari` mentah → `~1,7–2,2 MiB/hari` = `~620,5–803,0 MiB/tahun`.)*
     - **Keluaran skor & kelas prospektif 3 pulau (`.json.gz` skema columnar):** `~250–450 KiB/pulau` × `3` pulau = **`~750–1.350 KiB/hari`** → **`~267,3–481,2 MiB/tahun`**.
     - **Manifes SHA-256 + log celah:** `< 2 KiB/hari` (`< 1 MiB/tahun`).
     - **TOTAL rekomendasi (cuaca harian `.npz` + skor `.json.gz` + manifes):** **`~0,98–1,64 MiB/hari`** (**`~357–598 MiB/tahun`** = **`~0,35–0,58 GiB/tahun`** — hemat `> 99,9%` dibanding medan global `~759 GiB/tahun`).
3. **Kebijakan run terlewat sebagai celah (*gap*) — TIDAK diisi ulang (*no backfill*):**
   - Bila suatu siklus harian gagal atau terlewat melampaui jendela rolling `~12` run ECMWF, tanggal tersebut **dicatat eksplisit sebagai celah (*gap*)** pada berkas hanya-tambah `celah_run.jsonl` (`tanggal_utc`, `waktu_coba_utc`, `alasan_gagal`) dan **TIDAK diisi ulang** dari hari/sumber lain. Persentase hari lengkap vs celah wajib dilaporkan pada hasil uji prospektif `2027`.
4. **Verifikasi checksum arsip (SHA-256):**
   - Setiap berkas harian (`.npz` potongan cuaca dan `.json.gz` keluaran skor) langsung dihitung **SHA-256**-nya saat ditulis dan ditambahkan ke berkas hanya-tambah `~/upwind_data/kerawanan/arsip_prospektif/manifest_sha256.jsonl`.
   - Verifikasi checksum dijalankan berkala (mingguan) dan **wajib lulus 100%** sebelum evaluasi uji prospektif `2027` dimulai.
5. **Periode & metrik uji prospektif sekunder (`2027-01-01..2027-12-31`):**
   - Dievaluasi pasca-kejadian terhadap **`VIIRS_NOAA20_SP`** (pasca-jeda 2–3 bulan; pembanding awal `VIIRS_NOAA20_NRT` ditandai sementara).
   - Metrik: `PR-AUC` & `ROC-AUC` agregat wilayah-bulan per horizon `h = 0, 1, 2, 3` (degradasi *lead-time* nyata), `ΔPR`/`ΔROC` vs `B1`, `B2`, `B3_pers7` (bootstrap blok spasial-mingguan), *precision/recall/lift* kelas `tinggi`, monotonisitas kelas, `%` sel terjepit `di_luar_rentang_kalibrasi`, dan rasio kelengkapan hari vs celah.
   - Beban server: CPU `<= 4` core (`upwind-heavy`), puncak RAM `< 1,5 GiB`, durasi `< 3` menit/hari.

---

## 5. Riwayat Amendemen Bagian SEKUNDER

| ID | Tanggal UTC | Versi | SHA-256 Konfigurasi Sebelumnya → Baru | Alasan Tertulis |
| :--- | :--- | :--- | :--- | :--- |
| **`A-SEC-001`** | `2026-12-27` | `2.0.0-draft.3` → `2.0.0-draft.4` | `47ad513295db...` → `3fc167411d55...` | Menambahkan kebijakan operasional akibat rolling archive `~12` run ECMWF Open Data: wajib unduh harian, simpan hanya potongan `11.484` sel darat 3 pulau (bukan medan global GRIB2, dengan hitung ulang ukuran harian `~0,98–1,64 MiB/hari` dan tahunan `~0,35–0,58 GiB/tahun`), catat run terlewat sebagai celah di `celah_run.jsonl` tanpa isi ulang (*no backfill*), serta verifikasi checksum SHA-256 berkala lewat `manifest_sha256.jsonl`. |
| **`A-SEC-002`** | `2026-12-27` | `2.0.0-draft.4` → `2.0.0-draft.5` | `3fc167411d55...` → `1f5653f82ed1...` | Menyelaraskan kalibrasi kuantil IFS dengan Opsi Cadangan K1e pada draf PRIMER `2.0.0-draft.4`: acuan latih curah hujan (`precip_sum_mm`, `hujan_14h_mm`, `cdd_hari`) dialihkan ke CDS `reanalysis-era5-single-levels` `0,25°` (bukan ERA5-Land), sedangkan suhu maksimum (`suhu_maks_c`) dan kelembapan tanah lapisan 1 (`soil_moisture_0_7cm_m3m3`) tetap terhadap CDS `reanalysis-era5-land` `0,10°`; sel sampel berstrata disyaratkan menempati `60` sel induk ERA5 `0,25°` unik per pulau (`180` unik total) agar distribusi hujan tidak terduplikasi. |
