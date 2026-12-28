# Protokol Kerawanan Api v2 — Bagian SEKUNDER (Koreksi Kuantil IFS, Operasional, & Uji Prospektif 2027)

> **STATUS: HANYA DRAF (`DRAF_BELUM_TERKUNCI`, `2.0.0-draft.7`, Amendemen `A-SEC-004`) — BELUM TERKUNCI.**  
> **Kebijakan amendemen:** Bagian **SEKUNDER boleh diamendemen sampai `2027-01-01`** dengan mencatat alasan tertulis, nomor versi baru, dan hash SHA-256 baru di dokumen ini serta `Changelog.md`. Mulai **`2027-01-01`**, bagian SEKUNDER dibekukan selama periode uji prospektif `2027`. Perubahan pada bagian SEKUNDER **tidak pernah mengubah** bagian PRIMER (`docs/protokol_kerawanan_v2_primer.md`).

---

## 1. Identitas & Hash Draf Bagian SEKUNDER

- **Berkas konfigurasi SEKUNDER:** `config/kerawanan_protokol_v2_sekunder.json` (`2.0.0-draft.7`)
- **Hash SHA-256 draf `config/kerawanan_protokol_v2_sekunder.json` (belum final):**  
  `6fb0fca8bb65ee570a72b40f1543088b7ccda0b6a4c36caf529e0eeb1838c99b`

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
2. **Tahap 2 — Uji Kesetaraan Singkat `ECMWF Open Data 0p1 GRIB` vs `Open-Meteo ecmwf_ifs` (`2026-10-21..2026-12-26`, Amendemen `A-SEC-004`):**
   - Diagnostik cuaca saja (**tanpa hotspot `2026`**) pada `180` sel berstrata yang sama (`67` hari), memverifikasi kesetaraan baik untuk hujan terhadap acuan ERA5 `0,25°` maupun suhu/kelembapan tanah terhadap acuan ERA5-Land `0,10°`. Bila berbeda material, ditindaklanjuti lewat amendemen SEKUNDER berhash sebelum `2027-01-01`.
   - **Kelayakan K3b terverifikasi (`2026-12-28`):** **LAYAK dijalankan**, karena seluruh 67 hari `2026-10-21..2026-12-26` terverifikasi masih tersimpan di `s3://ecmwf-forecasts` (teruji langsung `HTTP 206 Range` GRIB pada `2026-10-21 00z`). Perkiraan ukuran unduhan Range:
     - Penuh 67 hari, `h=0` (`0..24h`, `34` pesan/hari): **`~3,36 GiB`** unduhan Range, **`~74 MiB`** potongan tersimpan (`~12,87 GiB` Range / `~269 MiB` simpan bila `0..96h`).
     - **Opsi subsampel direkomendasikan — setiap hari ke-3 (`23` hari, `h=0` `0..24h`):** **`~1,15 GiB`** unduhan Range, **`~25 MiB`** potongan tersimpan (`~4.140` sel-hari pada `180` sel berstrata — cukup kuat untuk uji KS/bias sambil meminimalkan throttling `HTTP 503 SlowDown` AWS S3 pada tanggal lama; atau `~4,42 GiB` Range / `~92 MiB` simpan bila `0..96h`).

---

## 4. Arsip Prospektif Cuaca IFS Mentah (`A-SEC-003` & `A-SEC-004`) & Rencana Uji Prospektif `2027`

1. **Verifikasi retensi nyata (`2026-12-28`) & deploy terpin terpisah:**
   - **Portal ECMWF (`data.ecmwf.int/forecasts/`):** terverifikasi rolling **`12` run terakhir (`~2–3` hari)** — `2026-12-25..2026-12-27` `HTTP 200`, `<= 2026-12-24` `HTTP 404`. Kutipan verbatim resmi (`https://www.ecmwf.int/en/forecasts/datasets/open-data`, diakses `2026-12-28`): *"Data are retained for the most recent 12 forecast runs, corresponding to approximately 2–3 days of forecasts based on the four daily IFS and AIFS cycles (00, 06, 12 and 18 UTC)."*
   - **Mirror AWS Open Data (`s3://ecmwf-forecasts`, `eu-central-1`, + CloudFront resmi `https://d2zvc0wgha4k2l.cloudfront.net`):** terverifikasi langsung via `list-type=2` dan `HTTP 206 Range` masih menyimpan seluruh `0p1 -sfc` sejak **`2026-10-20 06z`** (siklus `00z` penuh pertama: **`2026-10-21 00z`**; `StorageClass=INTELLIGENT_TIERING` untuk `.grib2`, `STANDARD` untuk `.index`). Kutipan verbatim resmi (`https://raw.githubusercontent.com/awslabs/open-data-registry/main/datasets/ecmwf-forecasts.yaml`, diakses `2026-12-28`): *"Note: The ECMWF Open Data Portal provides a rolling archive (most recent forecast runs), while the AWS replica bucket is updated as new data are published and may retain older data conventions/versions over time."* Karena AWS tidak menjamin retensi permanen abadi dan kerap melakukan throttling `HTTP 503 SlowDown`, pengarsipan harian prospektif tetap wajib.
   - **Jam rilis nyata run `00z`:** terverifikasi langsung pada header `Last-Modified` (`2026-12-26` & `2026-12-27 00z`) tepat pukul **`09:34:00..09:34:32 UTC` (`16:34 WIB`)** (*"the higher resolution IFS data are released 2h after the low resolution products"*, *"0 to 144 by 3, 150 to 360 by 6"*).
   - **Deploy terpin & unit systemd terpisah (`BELUM diaktifkan`):** salinan terpisah **`/home/tarica/upwind_kerawanan`** (*detached HEAD* pada komit/tag terpin, dengan venv minimal sendiri `/home/tarica/upwind_kerawanan/.venv` dari `requirements-arsip.txt`, terisolasi dari `~/upwind_proj_dev` dan produksi `/home/tarica/upwind`). Unit **`upwind-kerawanan-arsip.timer`** + **`.service`** menjalankan `kejar-ketinggalan --jumlah-hari 7` pada **`17:20 WIB`** dan **`21:20 WIB`** (`Persistent=true`, `Nice=10`, `IOSchedulingClass=idle`, via `upwind-heavy -w 2`, data di `~/upwind_data/kerawanan/arsip_ifs_prospektif/`).
2. **Amendemen `A-SEC-003` — Arsip Potongan MENTAH 3 Kotak Pulau Menambah & Menjadi Sumber Utama (Bukan Hanya Turunan Harian):**
   - **Alasan:** Karena arsip portal ECMWF bersifat rolling `~12` run (`~2–3` hari), menyimpan hanya nilai turunan harian tidak memungkinkan audit ulang penurunan harian (`tp` kumulatif, `mx2t3` vs `2t`), perbaikan bug agregasi, atau kalibrasi kuantil ulang di kemudian hari. Dengan menyimpan **potongan mentah** per-step 3-jaman (`33` step `0..96h`) & per-parameter (`vsw L1`, `2t`, `mx2t3`, `tp`) pada 3 kotak pulau (`38.596` titik: Sumatra `122×142`, Kalimantan `96×108`, Papua `94×116`), seluruh nilai harian diturunkan deterministik dan 100% dapat diaudit ulang tanpa menyimpan medan global (`~3,1 GiB/hari`).
   - **Verifikasi penurunan harian dari header GRIB2 asli (`2026-12-27 00z`):**
     - `tp`: `stepType=accum`, `stepRange=0-3, 0-6, ..., 0-24, ..., 0-96`, satuan `m` → hujan harian UTC `h=0..3` = `max(0, (tp[24*(h+1)] - tp[24*h]) * 1000)`.
     - `mx2t3`: `stepType=max`, `stepRange=(s-3)-s`, satuan `K` → karena run `00z` memiliki step per **3 jam penuh** pada `0..144h`, `max(mx2t3)` pada 8 step/hari menutup **`24/24` jam penuh** (tanpa celah parsial 12 jam yang hanya terjadi bila step 6-jaman). `2t` sesaat 3-jaman juga disimpan mentah untuk audit & kalibrasi kuantil terhadap `ERA5-Land` 1-jaman.
   - **Pengukuran nyata run `2026-12-27 00z` (`scripts/kerawanan_k3/arsip_ifs_prospektif.py`):**
     - Unduhan HTTP Range: `130` pesan = **`196,73 MiB`** (didekode di memori via `eccodes`, `0` byte GRIB global di disk).
     - Arsip potongan mentah `.npz`: **`4.212.241 B` = `4,017 MiB/hari`** (`1,432 GiB/tahun` untuk `365` hari); termasuk `.meta.json` (`34 KiB`) + manifes = **`~4,05 MiB/hari` (`~1,44 GiB/tahun`)** — jauh di bawah target `<= 3 GiB/tahun` (gabungan dengan skor prospektif `.json.gz` `~1,71–1,92 GiB/tahun`).
     - Beban server nyata: durasi `646,47 dtk`, CPU `3%`, puncak RAM `243,7 MiB`, `0` swap; `nginx`/`upwind-terkini` tidak terpengaruh.
3. **Aturan pengambilan terlambat (*catch-up*) & kebijakan celah (*gap*) (`A-SEC-004`):**
   - **Pengambilan terlambat dari sumber resmi yang SAMA diizinkan & dicatat:** pada tiap pemicu, timer memeriksa `N` tanggal run `00z` terakhir (default `7`, batas keras maks `10` hari) dan mengambil run yang belum ada atau gagal SHA-256 dari mirror resmi yang SAMA (`s3://ecmwf-forecasts`, CloudFront resmi `d2zvc0wgha4k2l.cloudfront.net`, atau `data.ecmwf.int/forecasts` — **BUKAN** model/sumber lain). Pengambilan di luar jendela rilis (`> 6` jam setelah `Last-Modified` atau melewati tanggal UTC rilis) dicatat eksplisit di `.meta.json` pada field **`diambil_terlambat`** (`status`, `waktu_rilis_teramati_utc`, `waktu_unduh_utc`, `keterlambatan_jam`).
   - **Celah (*gap*) tanpa backfill dari sumber lain:** hanya bila suatu run tidak tersedia di mirror resmi mana pun (atau gagal persisten setelah seluruh percobaan), tanggal tersebut dicatat eksplisit pada berkas hanya-tambah `~/upwind_data/kerawanan/arsip_ifs_prospektif/celah_run.jsonl` dan **TIDAK diisi ulang** dari hari/model/sumber lain. Persentase hari tepat waktu, hari diambil terlambat, dan celah wajib dilaporkan pada hasil uji prospektif `2027`.
4. **Verifikasi checksum arsip (SHA-256):**
   - Setiap berkas potongan mentah (`.npz`) dan metadata (`.meta.json`) langsung dihitung **SHA-256**-nya saat ditulis dan ditambahkan ke berkas hanya-tambah `~/upwind_data/kerawanan/arsip_ifs_prospektif/manifest_sha256.jsonl` (diverifikasi melalui `verifikasi-manifes` dan wajib lulus 100% sebelum evaluasi prospektif `2027`).
5. **Periode & metrik uji prospektif sekunder (`2027-01-01..2027-12-31`):**
   - Dievaluasi pasca-kejadian terhadap **`VIIRS_NOAA20_SP`** (pasca-jeda 2–3 bulan; pembanding awal `VIIRS_NOAA20_NRT` ditandai sementara).
   - Metrik: `PR-AUC` & `ROC-AUC` agregat wilayah-bulan per horizon `h = 0, 1, 2, 3` (degradasi *lead-time* nyata), `ΔPR`/`ΔROC` vs `B1`, `B2`, `B3_pers7` (bootstrap blok spasial-mingguan), *precision/recall/lift* kelas `tinggi`, monotonisitas kelas, `%` sel terjepit `di_luar_rentang_kalibrasi`, dan rasio kelengkapan hari vs celah.

---

## 5. Riwayat Amendemen Bagian SEKUNDER

| ID | Tanggal UTC | Versi | SHA-256 Konfigurasi Sebelumnya → Baru | Alasan Tertulis |
| :--- | :--- | :--- | :--- | :--- |
| **`A-SEC-001`** | `2026-12-27` | `2.0.0-draft.3` → `2.0.0-draft.4` | `47ad513295db...` → `3fc167411d55...` | Menambahkan kebijakan operasional akibat rolling archive `~12` run ECMWF Open Data: wajib unduh harian, simpan hanya potongan `11.484` sel darat 3 pulau (bukan medan global GRIB2, dengan hitung ulang ukuran harian `~0,98–1,64 MiB/hari` dan tahunan `~0,35–0,58 GiB/tahun`), catat run terlewat sebagai celah di `celah_run.jsonl` tanpa isi ulang (*no backfill*), serta verifikasi checksum SHA-256 berkala lewat `manifest_sha256.jsonl`. |
| **`A-SEC-002`** | `2026-12-27` | `2.0.0-draft.4` → `2.0.0-draft.5` | `3fc167411d55...` → `1f5653f82ed1...` | Menyelaraskan kalibrasi kuantil IFS dengan Opsi Cadangan K1e pada draf PRIMER `2.0.0-draft.4`: acuan latih curah hujan (`precip_sum_mm`, `hujan_14h_mm`, `cdd_hari`) dialihkan ke CDS `reanalysis-era5-single-levels` `0,25°` (bukan ERA5-Land), sedangkan suhu maksimum (`suhu_maks_c`) dan kelembapan tanah lapisan 1 (`soil_moisture_0_7cm_m3m3`) tetap terhadap CDS `reanalysis-era5-land` `0,10°`; sel sampel berstrata disyaratkan menempati `60` sel induk ERA5 `0,25°` unik per pulau (`180` unik total) agar distribusi hujan tidak terduplikasi. |
| **`A-SEC-003`** | `2026-12-28` | `2.0.0-draft.5` → `2.0.0-draft.6` | `1f5653f82ed1...` → `ac4cf2febdd0...` | Menambah dan menjadikan **arsip potongan MENTAH** per-step 3-jaman & per-parameter (3 kotak pulau = `38.596` titik × `33` step `0..96h` × `4` param `vsw L1`/`2t`/`mx2t3`/`tp` dalam `.npz` terkompresi + `.meta.json`) sebagai sumber utama menggantikan penyimpanan turunan harian semata, agar penurunan harian (`tp` kumulatif, `mx2t3` 24/24 jam vs `2t`) dan kalibrasi kuantil dapat diaudit/diulang meski ECMWF rolling ~12 run; terukur nyata `4,017 MiB/hari` (`1,432 GiB/tahun` `.npz`, `~1,44 GiB/tahun` total mentah `<< 3 GiB/tahun`), rilis `00z` terverifikasi `09:34 UTC`, unit systemd terpisah `upwind-kerawanan-arsip.service/.timer` disiapkan (belum diaktifkan). |
| **`A-SEC-004`** | `2026-12-28` | `2.0.0-draft.6` → `2.0.0-draft.7` | `ac4cf2febdd0...` → `6fb0fca8bb65...` | Memperbaiki klaim retensi berdasarkan verifikasi langsung `2026-12-28` (`data.ecmwf.int` rolling ~12 run / 2–3 hari; `s3://ecmwf-forecasts` + CloudFront resmi masih menyimpan `0p1 -sfc` sejak `2026-10-20 06z` / `00z` pertama `2026-10-21` tanpa SLA abadi & rawan `503 SlowDown`); menetapkan aturan **pengambilan terlambat (*catch-up*) dari sumber resmi yang sama** (default `7`, maks `10` hari, dicatat di `.meta.json` `diambil_terlambat`; celah di `celah_run.jsonl` hanya bila absen di semua mirror resmi, tetap no-backfill sumber lain); menegaskan kelayakan **Uji Kesetaraan Tahap 2 (`2026-10-21..2026-12-26`)** di K3b (`~3,36 GiB` penuh `h=0` atau `~1,15 GiB` subsampel tiap 3 hari); dan mengarahkan unit systemd ke deploy terpin `/home/tarica/upwind_kerawanan`. |
