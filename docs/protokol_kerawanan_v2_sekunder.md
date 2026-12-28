# Protokol Kerawanan Api v2 — Bagian SEKUNDER (Koreksi Kuantil IFS, Operasional, & Uji Prospektif 2027)

> **STATUS: HANYA DRAF (`DRAF_BELUM_TERKUNCI`, `2.0.0-draft.9`, Amendemen `A-SEC-006`) — BELUM TERKUNCI.**  
> **Kebijakan amendemen:** Bagian **SEKUNDER boleh diamendemen sampai `2027-01-01`** dengan mencatat alasan tertulis, nomor versi baru, dan hash SHA-256 baru di dokumen ini serta `Changelog.md`. Pembekuan akhir menunggu kalimat eksplisit pengguna `"sekunder dibekukan"`. Perubahan pada bagian SEKUNDER **tidak pernah mengubah** bagian PRIMER (`docs/protokol_kerawanan_v2_primer.md`).

---

## 1. Identitas & Hash Draf Bagian SEKUNDER

- **Berkas konfigurasi SEKUNDER:** `config/kerawanan_protokol_v2_sekunder.json` (`2.0.0-draft.9`)
- **Hash SHA-256 draf `config/kerawanan_protokol_v2_sekunder.json` (belum final):**  
  `7ceddcfad835229eeeeee29191f78fad39a02323cbc788261590b0e426ea32c2`

---

## 2. Verifikasi Resmi Sumber IFS Historis (`2026-12-27`)

Seluruh fakta di bawah diverifikasi langsung dari dokumentasi resmi dan metadata berkas publik pada **`2026-12-27`**:

| Sumber / Mirror | Ketersediaan Arsip `0,1°` (`0p1`) | Mencakup `2022–2025`? | Ketersediaan `swvl1` (`0–7 cm`) di `-sfc` | Kutipan Verbatim & URL Resmi (Diakses `2026-12-27`) |
| :--- | :--- | :---: | :---: | :--- |
| **ECMWF Open Data Portal** (`data.ecmwf.int/forecasts/`) | `0,1°` diluncurkan **`20 Okt 2026`**; retensi portal hanya **12 siklus terakhir (`~2–3 hari`)** | **TIDAK** | **YA — terverifikasi langsung** (`param="vsw"`, `levtype="sol"`, `levelist="1"` dalam berkas `-sfc.grib2` / `.index`) | *"New from 20 October 2026: A finer 0.1° resolution is now published alongside the existing 0.25°, for the IFS streams..."* · *"At 0.1°, each run is split into separate surface and pressure-level files (-sfc and -pl)..."* · *"Data are retained for the most recent 12 forecast runs, corresponding to approximately 2–3 days of forecasts..."* · *"Only a single ID is used for Volumetric soil water and Soil Temperature, with layer 1 having level=1... Layers 1-4 are available."* (https://www.ecmwf.int/en/forecasts/datasets/open-data) |
| **AWS Open Data Mirror** (`s3://ecmwf-forecasts`) | **`0p1/` terverifikasi mulai `2026-10-20 06z`** (prefix `20261020/00z` masih hanya `0p25/`; arsip `0p25`/`0p4` di bucket mulai `2023-01-18`) | **TIDAK** (`0p1` hanya ~2 bulan) | **YA** (uji `.index` `20261226000000-6h-oper-fc-sfc.index` `10.593 B` memuat `vsw L1` `1,47 MB`, `2t` `1,36 MB`, `mx2t3` `1,31 MB`, `tp` `1,35 MB` via HTTP Range) | *"Note: The ECMWF Open Data Portal provides a rolling archive (most recent forecast runs), while the AWS replica bucket is updated as new data are published and may retain older data conventions/versions over time."* · `CC-BY-4.0` (https://registry.opendata.aws/ecmwf-forecasts/ & `ecmwf-forecasts.yaml`) |
| **Azure & Google Cloud Mirrors** | **GCP (`https://storage.googleapis.com/ecmwf-open-data`)** terverifikasi langsung `2026-12-28` melayani `0p1 -sfc` `2026-10-21..2026-12-26` (`HTTP 200/206`, bebas `503 SlowDown`, `.index` identik dengan AWS S3); Azure (`ai4edataeuwest.blob.core.windows.net/ecmwf/`) mengembalikan `HTTP 409` pada `2026-12-28` | **TIDAK** | Sama dengan stream ECMWF (`vsw L1`) | Rujukan mirror resmi tercantum di https://www.ecmwf.int/en/forecasts/datasets/open-data |
| **Open-Meteo Historical Forecast API** (`models=ecmwf_ifs`) | **IFS HRES `9 km (O1280 grid)` sejak `2017-01-01`** | **YA** (`2017` s.d. sekarang) | **YA** (`soil_moisture_0_to_7cm`, `temperature_2m`, `precipitation`) | *"IFS HRES \| Global \| 9 km (O1280 grid) \| Hourly \| Every 6 hours \| 2017-01-01"* (https://open-meteo.com/en/docs/historical-forecast-api) · Kuota Free API (`https://open-meteo.com/en/pricing`, diakses `2026-12-28`): *"600 calls / min"*, *"5.000 calls / hour"*, *"10.000 calls / day"*; kalkulator bobot resmi (*"To calculate the number of API calls accurately, fractional counts are used..."*, `n = (k * max(A, 1)) / 10`, `t = O / 14`, `max(1, max(n, t * n)) * j`) terverifikasi live lewat header server `X-RateLimit-Cost: 31.307142` untuk `1 sel × 1.461 hari × 3 variabel`. |

---

## 3. Rancangan Koreksi Kuantil IFS vs Acuan CDS (Amendemen `A-SEC-002`)

Menyelaraskan dengan **Opsi Cadangan K1e** pada draf PRIMER `2.0.0-draft.4`, acuan kalibrasi kuantil IFS dibagi secara eksplisit menurut kelompok variabel:

| Kelompok Variabel | Variabel Kandidat Dikoreksi | Acuan Latih CDS | Pemasangan Sel Sampel |
| :--- | :--- | :--- | :--- |
| **Curah hujan** | `hujan_14h_mm`, plus uji bias material `precip_sum_mm` & `cdd_hari` | **CDS `reanalysis-era5-single-levels` (`0,25°`)** *(BUKAN ERA5-Land)* | Setiap sel sampel `0,10°` dipetakan secara deterministik ke **sel induk ERA5 `0,25°` pemuatnya tanpa interpolasi** (`petakan_sel_010_ke_era5_025`). |
| **Suhu & kelembapan tanah** | `suhu_maks_c`, `soil_moisture_0_7cm_m3m3` | **CDS `reanalysis-era5-land` (`0,10°`)** | Pemasangan langsung `1-ke-1` pada koordinat pusat sel `0,10°`. |

Karena `ECMWF Open Data 0,1° (0p1)` baru tersedia sejak **`2026-10-20 06z`** (~2 bulan), arsip GRIB `0p1` tidak dapat dipakai langsung untuk kalibrasi `2022–2025`. Koreksi kuantil dirancang dalam **dua tahap** tanpa menyentuh uji `2026`:

1. **Tahap 1 — Kalibrasi Multi-Tahun (`2022-01-01..2025-12-31`, Sampel Berstrata Open-Meteo Historical Forecast `ecmwf_ifs` 9 km):**
   - Sampel berstrata **`60` sel darat `0,10°` per pulau (`180` sel total, `seed = 20261228`)** dengan syarat tambahan **`<= 1` sel sampel per sel induk ERA5 `0,25°`** (`60` sel induk `0,25°` unik per pulau = `180` sel induk unik) agar distribusi kalibrasi curah hujan tidak terduplikasi. Dengan formula kalkulator resmi Open-Meteo (`X-RateLimit-Cost = 31,307142` per sel untuk 1.461 hari × 3 variabel), kebutuhan aktual untuk seluruh `180` sel adalah **`5.635,29` call berbobot** (tuntas dalam **1 hari** pada kuota gratis `10.000` call/hari dengan throttle `<= 2.400` call/jam dan `0` HTTP 429).
   - Pemetaan kuantil monoton **41 simpul**, **terpisah per pulau** (`sumatra`, `kalimantan`, `papua`), tanpa ekstrapolasi (+ penanda `di_luar_rentang_kalibrasi`).
   - Validasi pra-kunci tanpa `2026`: **LOYO 4 lipatan (`2022..2025`)** — diterima per `(pulau, variabel)` bila menurunkan rata-rata `KS` dan `|bias|/std` OOS pada minimal `3/4` tahun dan tidak menurunkan `PR-AUC` indeks `> 0,005`.
2. **Tahap 2 — Uji Kesetaraan Singkat `ECMWF Open Data 0p1 GRIB` vs `Open-Meteo ecmwf_ifs` (`2026-10-21..2026-12-26`, Amendemen `A-SEC-004` & `A-SEC-005`):**
   - Diagnostik cuaca saja (**tanpa hotspot `2026`**) pada `180` sel berstrata yang sama (`67` hari), memverifikasi kesetaraan baik untuk hujan terhadap acuan ERA5 `0,25°` maupun suhu/kelembapan tanah terhadap acuan ERA5-Land `0,10°`.
   - **Perkiraan ukuran unduhan & koreksi angka `0..96h` (`A-SEC-005`):**
     - **Penuh `67` hari, `0..96h`:** `196,73 MiB/run × 67 hari = 13.180,9 MiB` = **`12,87 GiB` (`≈ 12,9 GiB`)** — **BUKAN `4,42 GiB`** (angka `4,42 GiB` = `23 hari × 196,73 MiB/run` adalah khusus subsampel tiap 3 hari untuk `0..96h`).
     - Penuh `67` hari, `h=0` (`0..24h`, `34` pesan/hari): `~3,36 GiB` unduhan Range (`~74 MiB` simpan).
     - **Subsampel dieksekusi di K3b — setiap hari ke-3 (`23` hari, `h=0` `0..24h`):** realisasi aktual **`767,48 MiB` (`0,75 GiB`)** berkat optimasi `25` pesan/hari (hanya `vsw L1`/`2t` pada `step=0`, lewati `tp` pada `step=3..21`, hanya `tp`/`mx2t3` pada `step=24`), menggunakan mirror resmi Google Cloud (`https://storage.googleapis.com/ecmwf-open-data`) + AWS S3/CloudFront dengan **`23/23` hari sukses (`n = 4.140` sel-hari)**.

---

## 3A. Hasil Penuh Tahap K3b — Pembekuan Parameter, Kalibrasi Kuantil, & Uji Kesetaraan Tahap 2 (`A-SEC-005`)

### 3A.1 Pembekuan Parameter Operasional (`2019–2025` penuh)

- **Skrip & lokasi luar git:** `scripts/kerawanan_k3/bekukan_parameter_operasional.py` → `~/upwind_data/kerawanan/k3b_parameter_beku/`
- **Jendela latih:** `2019-01-01..2025-12-31` penuh (*warm-up* `2018-12`; hari efektif terakhir valid `2025-12-30` akibat pengaman anti-2026 K2a; `0` data `>= 2026-01-01`), dilatih pada `h = 0` dengan `lambda L2 = 0,01` dan diterapkan ke `h = 0..3` sesuai Tafsir K2b.
- **Kesesuaian dengan PRIMER:** `100%` selaras dan diizinkan oleh PRIMER `2.0.0` TERKUNCI (`pengembangan 2019–2025`, `B2` dari `2019–2025`, `IZINKAN_EVAL_UJI_SATU_KALI = false`); **tidak ada ketidakcocokan**. Parameter beku ini **wajib dipakai seragam tanpa pelatihan ulang** untuk seluruh uji prospektif `2027` dan uji tunggal terkunci `2026`.
- **Manifes SHA-256 (terkunci lewat tes unit `eval/test_kerawanan_k3b.py`):**
  - `parameter_operasional_beku_2019_2025.json`: `b5892fb43e4aa52ce8a347b20156227df22ccb91241b0318a84be5dc25ef079e`
  - `b2_klimatologi_2019_2025.npz`: `f630d7c1ec69959aa3fea04054325651bcae3f3e7f7a826135a0cf6d9c263a51`
- **Ringkasan bobot & ambang kelas beku (`[defisit_hujan, cdd, kekeringan_tanah, suhu_maks, riwayat_hotspot]`):**
  - `V0` global (juga varian terpilih Papua): `w = [0,20; 0,20; 0,20; 0,20; 0,20]`, `p50 = 0,42068818`, `p80 = 0,50958598`.
  - **Sumatra (`V4`):** `w = [0,16540638; 0,21163858; 0,16070251; 0,13691726; 0,32533527]`, `p50 = 0,37802017`, `p80 = 0,47713411`.
  - **Kalimantan (`V2`):** `w = [0,14236851; 0,19635767; 0,15438665; 0,16319545; 0,34369172]`, `p50 = 0,31495547`, `p80 = 0,43765104`.

### 3A.2 Hasil Kalibrasi Kuantil IFS Tahap 1 (`2022–2025`, LOYO 4 Lipatan)

- **Berkas luar git & SHA-256:**
  - `sampel_180_sel_berstrata.json` (`seed = 20261228`, `60/60/60` sel & `180` sel induk ERA5 `0,25°` unik): `6e28e8580b4f52a81ae75f9209589e4c523c04d5f0df880956e19e51eb4c5735`
  - `hasil_kalibrasi_kuantil_ifs_2022_2025.json` (`90.403 B`): `74fcc0c67420d57efe36dc80b3cbee8a0468c2f087670e3a08a1b6a26b644e25`
- **Kelulusan per `(pulau, variabel)` — `10/15` `LULUS_DIKALIBRASI`, `5/15` `TIDAK_DIKALIBRASI` (tidak dipaksakan):**

| Pulau | Variabel | Acuan CDS | KS (`Sebelum → OOS`) | `\|bias\|/std` (`Sebelum → OOS`) | LOYO `KS & \|b\|/s` | `PR-AUC` Aman (`min ΔPR`) | Status |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| **Sumatra** | `hujan_14h_mm` | ERA5 `0,25°` | `0,0940 → 0,0289` | `0,1601 → 0,0523` | `3/4` | `4/4` (`-0,00032`) | **LULUS_DIKALIBRASI** |
| **Sumatra** | `precip_sum_mm` | ERA5 `0,25°` | `0,0608 → 0,0388` | `0,0761 → 0,0306` | `3/4` | `4/4` (`-0,00112`) | **LULUS_DIKALIBRASI** *(diagnostik; jangan ganda)* |
| **Sumatra** | `cdd_hari` | ERA5 `0,25°` | `0,0171 → 0,4329` | `0,0618 → 0,0401` | `0/4` | `4/4` (`-0,00186`) | **TIDAK_DIKALIBRASI** *(diskret nol-dominan)* |
| **Sumatra** | `suhu_maks_c` | ERA5-Land `0,10°` | `0,1522 → 0,0347` | `0,1142 → 0,0115` | `4/4` | `4/4` (`-0,00241`) | **LULUS_DIKALIBRASI** |
| **Sumatra** | `soil_moisture_0_7cm_m3m3` | ERA5-Land `0,10°` | `0,1034 → 0,0311` | `0,1395 → 0,0537` | `4/4` | `4/4` (`-0,00232`) | **LULUS_DIKALIBRASI** |
| **Kalimantan** | `hujan_14h_mm` | ERA5 `0,25°` | `0,1288 → 0,0276` | `0,2331 → 0,0340` | `4/4` | `4/4` (`-0,00065`) | **LULUS_DIKALIBRASI** |
| **Kalimantan** | `precip_sum_mm` | ERA5 `0,25°` | `0,0645 → 0,0296` | `0,0996 → 0,0213` | `4/4` | `4/4` (`-0,00105`) | **LULUS_DIKALIBRASI** *(diagnostik; jangan ganda)* |
| **Kalimantan** | `cdd_hari` | ERA5 `0,25°` | `0,0099 → 0,0299` | `0,0465 → 0,0522` | `0/4` | `4/4` (`-0,00215`) | **TIDAK_DIKALIBRASI** *(diskret nol-dominan)* |
| **Kalimantan** | `suhu_maks_c` | ERA5-Land `0,10°` | `0,1161 → 0,0304` | `0,0915 → 0,0306` | `4/4` | `4/4` (`-0,00300`) | **LULUS_DIKALIBRASI** |
| **Kalimantan** | `soil_moisture_0_7cm_m3m3` | ERA5-Land `0,10°` | `0,1198 → 0,0183` | `0,0924 → 0,0235` | `4/4` | `4/4` (`-0,00107`) | **LULUS_DIKALIBRASI** |
| **Papua** | `hujan_14h_mm` | ERA5 `0,25°` | `0,0878 → 0,0456` | `0,0703 → 0,0552` | `3/4` | `4/4` (`-0,00020`) | **LULUS_DIKALIBRASI** |
| **Papua** | `precip_sum_mm` | ERA5 `0,25°` | `0,0528 → 0,0283` | `0,0346 → 0,0260` | `3/4` | `3/4` (`-0,00898`, 2024 gagal) | **TIDAK_DIKALIBRASI** |
| **Papua** | `cdd_hari` | ERA5 `0,25°` | `0,0187 → 0,0514` | `0,0847 → 0,0547` | `0/4` | `4/4` (`-0,00341`) | **TIDAK_DIKALIBRASI** *(diskret; `rstd=0,668` dicatat)* |
| **Papua** | `suhu_maks_c` | ERA5-Land `0,10°` | `0,1883 → 0,0324` | `0,1867 → 0,0297` | `4/4` | `4/4` (`+0,00016`) | **LULUS_DIKALIBRASI** |
| **Papua** | `soil_moisture_0_7cm_m3m3` | ERA5-Land `0,10°` | `0,0960 → 0,0261` | `0,0054 → 0,0350` | `1/4` | `4/4` (`-0,00155`) | **TIDAK_DIKALIBRASI** *(bias awal nyaris nol)* |

- **Aturan anti-kalibrasi ganda operasional `2027`:** Peta kuantil diterapkan **langsung di tingkat fitur indeks** (`hujan_14h_mm`, `suhu_maks_c`, `soil_moisture_0_7cm_m3m3`, `cdd_hari`) hanya untuk pasangan berstatus `LULUS_DIKALIBRASI` (Sumatra & Kalimantan: `hujan_14h_mm`, `suhu_maks_c`, `soil_moisture_0_7cm_m3m3`; Papua: `hujan_14h_mm`, `suhu_maks_c`). **Dilarang** mengkalibrasi `precip_sum_mm` lalu mengkalibrasi ulang `hujan_14h_mm`.

### 3A.3 Hasil Uji Kesetaraan Tahap 2 (`2026-10-21..2026-12-26`, 23 Hari Subsampel, Cuaca Saja)

- **Berkas luar git & SHA-256:** `hasil_uji_kesetaraan_tahap2.json` = `05d58cb13c77f879a45cfa7c0b198e0ef89460eba0c847a33b38e7a556fc1b7a` (`23/23` hari sukses, `n = 4.140` sel-hari, `767,48 MiB` Range, **0 data titik api 2026**).
- **Ringkasan gabungan 3 pulau & keputusan kalibrasi:**
  - **`tmax_grib_mx2t3_vs_om_tmax`:** `bias = +0,0964 °C`, `KS = 0,0476`, `rasio_std = 0,8964`, `MAE = 0,7769 °C`, `r = 0,9512`, `bias_material = False` (Sumatra `-0,040 °C / False`, Papua `+0,173 °C / False`, Kalimantan `+0,156 °C / rstd 0,7988 [0,0012 < 0,80]`).
  - **`tmax_grib_2t_vs_om_tmax`:** bias dingin sistematis **`-0,6460 °C`**, `KS = 0,1469` (material di Sumatra `-0,777 °C / KS 0,1855` & Kalimantan `-0,610 °C / KS 0,1797`) → **Keputusan: operasional WAJIB memakai `mx2t3`, dilarang memakai `2t` 3-jaman sesaat.**
  - **`sm_mean_m3m3`:** setara penuh di ketiga pulau (`bias = -0,0029`, `KS = 0,0265`, `rasio_std = 1,0218`, `r = 0,9144`, `bias_material = False` di semua pulau).
  - **`precip_sum_mm`:** gabungan setara (`bias = -0,2266 mm`, `KS = 0,0669`, `rasio_std = 0,8103`, `r = 0,6720`, `bias_material = False`), tetapi `rasio_std` Kalimantan (`0,7900`) & Papua (`0,7616`) sedikit `< 0,80` karena prakiraan tunggal `00z 0..24h` sedikit lebih halus daripada seri gabungan 6-jaman Open-Meteo → peta kuantil `hujan_14h_mm` Tahap 1 dipertahankan tetap sepanjang `2027` dan dijadwalkan audit ulang setelah 1 tahun penuh arsip GRIB `0p1` terkumpul (`2028`).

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
5. **Implementasi Skoring Prospektif Harian K3c & Aturan Lengkap Evaluasi Prospektif `2027` (`A-SEC-006`, menunggu `"sekunder dibekukan"`):**
   - **Status implementasi K3c (timer BELUM diaktifkan):**
     - `scripts/kerawanan_k3/skor_prospektif_harian.py` (`v1.0.0`, SHA-256 `584c6f9e6ea7e8c28f65d7a65d7d3f2ae357698d7269533f4292e67cc639811e0`, murni stdlib + `numpy` tanpa dependensi tambahan di venv terpin): membaca arsip mentah hari `t` (`h = 0..3`, **wajib `mx2t3`** bukan `2t`) + `13` hari sebelumnya (`arsip_penuh` atau `riwayat_h0`), mengambil riwayat titik api `VIIRS_NOAA20_NRT` ketat `[t-30, t-1]` UTC (kunci **hanya** dari env `FIRMS_MAP_KEY` lewat systemd `EnvironmentFile=/home/tarica/.config/upwind/firms.env`, tidak pernah membuka berkas kunci), memverifikasi SHA-256 keempat artefak beku di awal setiap proses, menerapkan peta kuantil 41 simpul (`74fcc0c6...`) **hanya** pada fitur `LULUS_DIKALIBRASI` (tanpa kalibrasi ganda `precip_sum_mm`), dan menulis keluaran *append-only* (`skor_kerawanan_YYYYMMDD_00z.json.gz` + `.meta.json` + `manifest_sha256_skor.jsonl`; `--hitung-ulang` menulis ke `dihitung_ulang/` tanpa menimpa; celah ke `celah_skor.jsonl` tanpa isi ulang dari sumber/model lain).
     - **Penyegelan data uji:** skoring nyata **ditolak** untuk `run_date < 2026-12-31` (jendela riwayat `[t-30, t-1]` mulai `2026-12-01`), dan skoring harian **tidak menghitung metrik evaluasi apa pun**.
     - **Mode ringkas `riwayat_h0` (`scripts/kerawanan_k3/arsip_ifs_prospektif.py`, SHA-256 `ae6018dcd76ed1c2852548374009fc3d2463636b0be9a29f40d2fdeb8ae313b9`):** *catch-up* `2026-12-18..2026-12-27` selesai bersih (`9/9` hari `2026-12-18..2026-12-26` diunduh dari mirror resmi `gcp_gcs`, `25` pesan/hari, **`300,74 MiB` Range → `5,487 MiB` `.npz` / `5,577 MiB` total disk**; `2026-12-27` dilewati karena arsip penuh sudah ada; ditandai `mode_arsip="riwayat_h0"` & `dihitung_sebagai_arsip_penuh=false` di folder terpisah `arsip_ifs_riwayat_h0/`).
     - **Templat systemd terpisah (belum diaktifkan):** `upwind-kerawanan-skor.service` & `upwind-kerawanan-skor.timer` (`18:10` & `22:10` WIB, `Nice=10`, `IOSchedulingClass=idle`, `Persistent=true`).
   - **Pembekuan varian & parameter selama `2027-01-01..2027-12-31`:**
     - Varian terpilih **`{Sumatra: V4, Kalimantan: V2, Papua: V0}`** (+ pembanding global **`V0`** di 3 pulau), parameter beku (`b5892fb4...`), `B2` beku (`f630d7c1...`), peta kuantil 41 simpul (`74fcc0c6...`), dan grid darat (`3c4fdcc3...`) **DILARANG diganti, disetel ulang, atau dikalibrasi ulang** sepanjang `2027`. Perbaikan bug teknis hanya boleh ditulis ke `dihitung_ulang/` tanpa menimpa arsip asli dan wajib dilaporkan transparan.
   - **Evaluasi SEMENTARA (`VIIRS_NOAA20_NRT`) vs Evaluasi FINAL (`VIIRS_NOAA20_SP`):**
     - **SEMENTARA (`SEMENTARA_NRT_BUKAN_FINAL`):** evaluasi awal berbasis `VIIRS_NOAA20_NRT` hanya diizinkan untuk pemantauan operasional dan deteksi dini celah/regresi; **wajib berlabel sementara**, **dilarang** dipakai untuk klaim kinerja akhir, aktivasi dasbor operasional, atau penggantian varian/parameter selama `2027`.
     - **FINAL (`VIIRS_NOAA20_SP`):** hanya dijalankan setelah `/api/data_availability` mengonfirmasi **`VIIRS_NOAA20_SP` mencakup penuh `2027-01-01..2027-12-31`** (perkiraan ~Feb–Apr `2028`) **dan** verifikasi checksum SHA-256 lulus `100%` pada `manifest_sha256.jsonl`, `manifest_sha256_skor.jsonl`, dan keempat berkas masukan beku. Batas waktu tunggu SP: **`2028-06-30`** (jika belum lengkap saat itu, gunakan SP terbaru + ekor NRT dengan diagnostik wajib terpisah SP vs NRT).
   - **Protokol statistik evaluasi `2027`:**
     - **Baseline pembanding:** `B1` (riwayat titik api 30 hari ketat `< t`, `7×7` `0,70°`, `log1p` ternormalisasi per pulau), `B2` (klimatologi sel-bulan beku `2019–2025` Laplace `α = 0,5`, `f630d7c1...`), dan `B3_pers7` (persistensi lokal 7 hari ketat `< t`, `3×3` `0,30°`, `log1p`).
     - **Metrik & agregasi:** `PR-AUC` dan `ROC-AUC` per `(pulau, bulan)` dengan `>= 10` positif dan `>= 10` negatif, dirata-ratakan berbobot-positif (utama) serta tak-berbobot dan *pooled* (sekunder), terpisah untuk `h = 0, 1, 2, 3` beserta degradasi *lead-time* `(h=3 − h=0)`; strata pulau, musim kemarau (`Jun–Okt`) vs basah (`Nov–Mei`), horizon; serta *precision/recall/lift* kelas `tinggi`, `rasio tinggi/rendah`, monotonisitas ketat (`tinggi > sedang > rendah`), `% di_luar_rentang_kalibrasi`, dan kelengkapan operasional (`tepat waktu` / `diambil_terlambat` / `celah`, `arsip_penuh` vs `riwayat_h0`).
     - **Interval kepercayaan:** bootstrap blok berpasangan **`blok_spasial_mingguan`** (`1` pulau × `7` hari kalender; sensitivitas `blok_sel_minggu`), **`n_iter = 2.000`**, **`seed = 42`**, **`CI 95%`** untuk selisih `Varian − Baseline` dan `Varian − V0`.
   - **Klaim yang diizinkan & dilarang:**
     - Keunggulan prospektif vs `B1`/`B3_pers7` hanya boleh diklaim per pulau bila pada evaluasi **FINAL SP** untuk **semua `h = 0..3`**: `CI95 bawah ΔROC (Varian − B1) > 0,0`, titik `ΔPR (Varian − B1) ≥ 0,0` dengan `CI95 bawah ≥ -0,003`, `CI95 bawah ΔROC (Varian − B3_pers7) > 0,0`, monotonisitas ketat `tinggi > sedang > rendah`, dan `rasio tinggi/rendah ≥ 3,0`.
     - **Tidak ada janji mengalahkan `B2`**; keunggulan vs `B2` hanya boleh diklaim bila `CI95 bawah ΔPR (Varian − B2) > 0,0` pada evaluasi FINAL SP.
     - Pulau/musim/horizon yang gagal (atau kalah signifikan dari `B2`, `CI95 atas < 0,0`) wajib dilaporkan sebagai hasil negatif/klaim terbatas.
     - **Dilarang:** membuat klaim kinerja akhir dari evaluasi sementara NRT; mencampuradukkan hasil prospektif `2027` (prakiraan IFS nyata + koreksi kuantil) dengan uji tunggal retrospektif `2026` (reanalisis ERA5/ERA5-Land); atau mengklaim keunggulan varian terpilih atas `V0` tanpa dukungan `CI95` pada evaluasi FINAL SP.

---

## 5. Riwayat Amendemen Bagian SEKUNDER

| ID | Tanggal UTC | Versi | SHA-256 Konfigurasi Sebelumnya → Baru | Alasan Tertulis |
| :--- | :--- | :--- | :--- | :--- |
| **`A-SEC-001`** | `2026-12-27` | `2.0.0-draft.3` → `2.0.0-draft.4` | `47ad513295db...` → `3fc167411d55...` | Menambahkan kebijakan operasional akibat rolling archive `~12` run ECMWF Open Data: wajib unduh harian, simpan hanya potongan `11.484` sel darat 3 pulau (bukan medan global GRIB2, dengan hitung ulang ukuran harian `~0,98–1,64 MiB/hari` dan tahunan `~0,35–0,58 GiB/tahun`), catat run terlewat sebagai celah di `celah_run.jsonl` tanpa isi ulang (*no backfill*), serta verifikasi checksum SHA-256 berkala lewat `manifest_sha256.jsonl`. |
| **`A-SEC-002`** | `2026-12-27` | `2.0.0-draft.4` → `2.0.0-draft.5` | `3fc167411d55...` → `1f5653f82ed1...` | Menyelaraskan kalibrasi kuantil IFS dengan Opsi Cadangan K1e pada draf PRIMER `2.0.0-draft.4`: acuan latih curah hujan (`precip_sum_mm`, `hujan_14h_mm`, `cdd_hari`) dialihkan ke CDS `reanalysis-era5-single-levels` `0,25°` (bukan ERA5-Land), sedangkan suhu maksimum (`suhu_maks_c`) dan kelembapan tanah lapisan 1 (`soil_moisture_0_7cm_m3m3`) tetap terhadap CDS `reanalysis-era5-land` `0,10°`; sel sampel berstrata disyaratkan menempati `60` sel induk ERA5 `0,25°` unik per pulau (`180` unik total) agar distribusi hujan tidak terduplikasi. |
| **`A-SEC-003`** | `2026-12-28` | `2.0.0-draft.5` → `2.0.0-draft.6` | `1f5653f82ed1...` → `ac4cf2febdd0...` | Menambah dan menjadikan **arsip potongan MENTAH** per-step 3-jaman & per-parameter (3 kotak pulau = `38.596` titik × `33` step `0..96h` × `4` param `vsw L1`/`2t`/`mx2t3`/`tp` dalam `.npz` terkompresi + `.meta.json`) sebagai sumber utama menggantikan penyimpanan turunan harian semata, agar penurunan harian (`tp` kumulatif, `mx2t3` 24/24 jam vs `2t`) dan kalibrasi kuantil dapat diaudit/diulang meski ECMWF rolling ~12 run; terukur nyata `4,017 MiB/hari` (`1,432 GiB/tahun` `.npz`, `~1,44 GiB/tahun` total mentah `<< 3 GiB/tahun`), rilis `00z` terverifikasi `09:34 UTC`, unit systemd terpisah `upwind-kerawanan-arsip.service/.timer` disiapkan (belum diaktifkan). |
| **`A-SEC-004`** | `2026-12-28` | `2.0.0-draft.6` → `2.0.0-draft.7` | `ac4cf2febdd0...` → `6fb0fca8bb65...` | Memperbaiki klaim retensi berdasarkan verifikasi langsung `2026-12-28` (`data.ecmwf.int` rolling ~12 run / 2–3 hari; `s3://ecmwf-forecasts` + CloudFront resmi masih menyimpan `0p1 -sfc` sejak `2026-10-20 06z` / `00z` pertama `2026-10-21` tanpa SLA abadi & rawan `503 SlowDown`); menetapkan aturan **pengambilan terlambat (*catch-up*) dari sumber resmi yang sama** (default `7`, maks `10` hari, dicatat di `.meta.json` `diambil_terlambat`; celah di `celah_run.jsonl` hanya bila absen di semua mirror resmi, tetap no-backfill sumber lain); menegaskan kelayakan **Uji Kesetaraan Tahap 2 (`2026-10-21..2026-12-26`)** di K3b (`~3,36 GiB` penuh `h=0` atau `~1,15 GiB` subsampel tiap 3 hari); dan mengarahkan unit systemd ke deploy terpin `/home/tarica/upwind_kerawanan`. |
| **`A-SEC-005`** | `2026-12-28` | `2.0.0-draft.7` → `2.0.0-draft.8` | `6fb0fca8bb65...` → `8117bcbb03db...` | Mencatat hasil penuh K3b sebelum pembekuan SEKUNDER `2027-01-01`: pembekuan parameter operasional `2019–2025` penuh (`b5892fb4...` & `f630d7c1...`, selaras penuh PRIMER untuk 2027 & 2026); hasil kalibrasi kuantil Tahap 1 LOYO 4 lipatan (`74fcc0c6...`, 180 sel induk unik `seed=20261228`, `10/15` `LULUS_DIKALIBRASI` & `5/15` `TIDAK_DIKALIBRASI`, aturan anti-kalibrasi ganda, verifikasi live Open-Meteo `X-RateLimit-Cost=31,307142` = `5.635,29` call); hasil Uji Kesetaraan Tahap 2 (`05d58cb1...`, `23/23` hari, `767,48 MiB` via mirror resmi GCP+AWS, wajib `mx2t3` bukan `2t`, caveat `rstd` hujan Kalimantan/Papua, klarifikasi perkiraan `0..96h` = `12,87 GiB` untuk 67 hari bukan `4,42 GiB`); serta rencana (belum dibangun) skrip skoring harian prospektif + evaluasi `2027` terhadap `VIIRS_NOAA20_SP`. |
| **`A-SEC-006`** | `2026-12-28` | `2.0.0-draft.8` → `2.0.0-draft.9` | `8117bcbb03db...` → `7ceddcfad835...` | Melengkapi aturan formal evaluasi prospektif `2027` (pemisahan tegas evaluasi **SEMENTARA** `VIIRS_NOAA20_NRT` berlabel `SEMENTARA_NRT_BUKAN_FINAL` vs **FINAL** `VIIRS_NOAA20_SP` beserta batas tunggu `2028-06-30`, baseline `B1`/`B2` beku/`B3_pers7`, agregasi wilayah-bulan, bootstrap blok spasial-mingguan `n=2.000`/`seed=42`, klaim yang diizinkan vs dilarang, larangan ganti varian/bobot/kuantil selama `2027`), serta mencatat implementasi K3c (`skor_prospektif_harian.py` v1.0.0 SHA-256 `584c6f9e...`, mode ringkas `riwayat_h0` `2026-12-18..2026-12-26` `300,74 MiB` Range → `5,487 MiB` `.npz`, penyegelan `t >= 2026-12-31`, templat systemd belum diaktifkan; tetap `DRAF_BELUM_TERKUNCI` menunggu `"sekunder dibekukan"`). |
