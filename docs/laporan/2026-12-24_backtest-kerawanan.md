# Ringkasan Backtest Indeks Kerawanan Api (`2023–2025`)

- **Tanggal evaluasi:** `2026-12-24` (`05:06:59 UTC`)
- **Protokol & commit kunci:** `docs/protokol_backtest_kerawanan.md` (commit `c68a679`), `config/kerawanan.json` `v1.0.0`, SHA-256 `ef9d624002a58c7f529846102cab8e472710ea7ea47ac74e204207d826878d44`.
- **Skala data:** `215` sel darat kotak Riau + `368` sel darat kotak Kalimantan Tengah = **`583` sel darat** (`50` sel laut dikeluarkan via `ambang_sm_air_m3m3 = 0,005`). Evaluasi dilakukan **per kotak wilayah (`BBOX_AREAS`)**, bukan batas administrasi provinsi.
- **Sumber cuaca backtest:** Copernicus CDS ERA5 `reanalysis-era5-single-levels` (`0,25°`, murni tanpa pemetaan kuantil).
- **Sumber hotspot (riwayat & label):** NASA FIRMS `VIIRS_NOAA20_SP` (`confidence`: `nominal`, `high` — definisi resmi masih **[Belum Diverifikasi]**).
- **Laporan angka lengkap (di luar git):** `D:\upwind_data\laporan_lokal\kerawanan\hasil_backtest_kerawanan.json`, `verifikasi_cds_vs_open_meteo_2022_07.json`, `bias_era5_vs_hf_2022.json`, `residu_in_sample_2022_per_wilayah.json`, `diagnostik_cuaca_oos_2023_2025.json`.

> **Pernyataan wajib:**
> 1. **Backtest memakai reanalisis ERA5**, sehingga hasil cenderung **optimistis** dibanding prakiraan operasional.
> 2. **Dimensi horizon `h = 0..3` pada backtest hanya mengukur kebasian riwayat hotspot (`< t`)**, **bukan** galat prakiraan cuaca.
> 3. **Label hotspot VIIRS terbatas lintasan satelit polar** dan dapat terhalang awan/asap tebal.
> 4. **Kelas rendah/sedang/tinggi relatif terhadap `2019–2022`**, **bukan** risiko absolut, probabilitas kebakaran, atau peringatan resmi (rujuk BMKG dan SiPongi+).

## 1. Keputusan Kriteria Sukses Terkunci (`f`)

**Status: LULUS** (`lulus_keseluruhan: true`, dijalankan tepat sekali tanpa penyetelan ulang):
- ROC-AUC `B3 - B1` CI 95% bootstrap blok mingguan (`7` hari, `2.000` iterasi, `seed = 42`) seluruhnya `> 0` pada semua horizon `h = 0..3`.
- PR-AUC `B3 - B1` estimasi titik `>= 0` dan batas bawah CI 95% `>= -0,005` pada semua horizon `h = 0..3`.
- `B3` juga unggul atas klimatologi `B2` pada gabungan semua horizon `h = 0..3` (ROC & PR CI 95% `> 0`), **tetapi kalah atau seri pada beberapa subkelompok penting** (lihat Bagian 4).

## 2. Hasil Gabungan Dua Kotak Wilayah per Horizon (`B1`, `B2`, `B3`)

| Horizon | `n` valid | Laju dasar | ROC `B3` | ROC `B1` | ROC `B2` | `ΔROC (B3−B1)` [CI 95%] | `ΔROC (B3−B2)` [CI 95%] | PR `B3` | PR `B1` | PR `B2` | `ΔPR (B3−B1)` [CI 95%] | `ΔPR (B3−B2)` [CI 95%] |
| :--- | ---: | ---: | ---: | ---: | ---: | :--- | :--- | ---: | ---: | ---: | :--- | :--- |
| `h0` | 638.776 | 0,0372 | 0,8558 | 0,8381 | 0,8246 | `+0,0177` [`+0,0086`; `+0,0269`] | `+0,0312` [`+0,0154`; `+0,0458`] | 0,2563 | 0,2089 | 0,2022 | `+0,0474` [`+0,0232`; `+0,0642`] | `+0,0541` [`+0,0102`; `+0,0956`] |
| `h1` | 638.193 | 0,0372 | 0,8543 | 0,8296 | 0,8246 | `+0,0247` [`+0,0142`; `+0,0355`] | `+0,0298` [`+0,0140`; `+0,0450`] | 0,2555 | 0,1987 | 0,2022 | `+0,0569` [`+0,0332`; `+0,0733`] | `+0,0533` [`+0,0089`; `+0,0955`] |
| `h2` | 637.610 | 0,0372 | 0,8536 | 0,8236 | 0,8249 | `+0,0300` [`+0,0184`; `+0,0420`] | `+0,0287` [`+0,0123`; `+0,0434`] | 0,2553 | 0,1914 | 0,2024 | `+0,0639` [`+0,0399`; `+0,0814`] | `+0,0529` [`+0,0093`; `+0,0901`] |
| `h3` | 637.027 | 0,0372 | 0,8531 | 0,8185 | 0,8249 | `+0,0345` [`+0,0220`; `+0,0475`] | `+0,0282` [`+0,0118`; `+0,0429`] | 0,2552 | 0,1851 | 0,2024 | `+0,0701` [`+0,0427`; `+0,0915`] | `+0,0527` [`+0,0105`; `+0,0898`] |

*(Galat diskretisasi histogram bootstrap: `<= 0,000003` pada ROC, `<= 0,000127` pada PR; `157` blok mingguan.)*

### Frekuensi Hotspot Teramati per Kelas & Precision/Recall (`h0` gabungan)

| Kelas | `n` | `n` positif | Frekuensi teramati | CI 95% (bootstrap mingguan) |
| :--- | ---: | ---: | ---: | :--- |
| `rendah` | 298.142 | 1.470 | `0,004931` (`0,49%`) | [`0,44%`; `0,55%`] |
| `sedang` | 181.372 | 3.632 | `0,020025` (`2,00%`) | [`1,83%`; `2,20%`] |
| `tinggi` | 159.262 | 18.647 | `0,117084` (`11,71%`) | [`9,89%`; `13,48%`] |

- Ambang kelas `tinggi`: *precision* `0,1171`, *recall* `0,7852` (gabungan `h0`).
- Ambang kelas `sedang+tinggi`: *precision* `0,0654`, *recall* `0,9381` (gabungan `h0`).
- Pada `h3`: *precision* `tinggi` `0,1168`, *recall* `0,7784`; `rendah` `0,51%`, `sedang` `2,04%`, `tinggi` `11,68%`.

## 3. Hasil per Kotak Wilayah (`riau` dan `kalteng`)

| Kotak | Horizon | Laju dasar | ROC `B3` / `B1` / `B2` | `ΔROC (B3−B1)` [CI 95%] | PR `B3` / `B1` / `B2` | `ΔPR (B3−B1)` [CI 95%] | `ΔPR (B3−B2)` [CI 95%] | *Prec* / *Rec* (`tinggi`) |
| :--- | :--- | ---: | :--- | :--- | :--- | :--- | :--- | :--- |
| Riau | `h0` | 0,0274 | 0,7841 / 0,7437 / 0,7442 | `+0,0404` [`+0,0255`; `+0,0556`] | 0,1215 / 0,0744 / 0,0978 | `+0,0471` [`+0,0281`; `+0,0648`] | `+0,0237` [`-0,0047`; `+0,0488`] | 0,0744 / 0,6524 |
| Riau | `h1` | 0,0274 | 0,7825 / 0,7309 / 0,7442 | `+0,0515` [`+0,0341`; `+0,0698`] | 0,1197 / 0,0689 / 0,0979 | `+0,0507` [`+0,0290`; `+0,0693`] | `+0,0218` [`-0,0087`; `+0,0474`] | 0,0739 / 0,6477 |
| Riau | `h2` | 0,0275 | 0,7816 / 0,7213 / 0,7442 | `+0,0603` [`+0,0407`; `+0,0802`] | 0,1185 / 0,0651 / 0,0979 | `+0,0534` [`+0,0299`; `+0,0730`] | `+0,0206` [`-0,0095`; `+0,0476`] | 0,0738 / 0,6456 |
| Riau | `h3` | 0,0275 | 0,7810 / 0,7144 / 0,7441 | `+0,0666` [`+0,0467`; `+0,0864`] | 0,1176 / 0,0624 / 0,0979 | `+0,0552` [`+0,0314`; `+0,0742`] | `+0,0197` [`-0,0106`; `+0,0465`] | 0,0738 / 0,6442 |
| Kalteng | `h0` | 0,0429 | 0,8813 / 0,8670 / 0,8540 | `+0,0144` [`+0,0042`; `+0,0235`] | 0,3091 / 0,2530 / 0,2493 | `+0,0560` [`+0,0252`; `+0,0768`] | `+0,0598` [`+0,0077`; `+0,1088`] | 0,1407 / 0,8348 |
| Kalteng | `h1` | 0,0429 | 0,8800 / 0,8596 / 0,8539 | `+0,0204` [`+0,0093`; `+0,0307`] | 0,3086 / 0,2416 / 0,2493 | `+0,0671` [`+0,0374`; `+0,0880`] | `+0,0593` [`+0,0058`; `+0,1104`] | 0,1406 / 0,8313 |
| Kalteng | `h2` | 0,0429 | 0,8793 / 0,8545 / 0,8544 | `+0,0248` [`+0,0124`; `+0,0367`] | 0,3086 / 0,2335 / 0,2495 | `+0,0751` [`+0,0442`; `+0,0963`] | `+0,0591` [`+0,0085`; `+0,1014`] | 0,1408 / 0,8307 |
| Kalteng | `h3` | 0,0429 | 0,8788 / 0,8499 / 0,8544 | `+0,0289` [`+0,0151`; `+0,0419`] | 0,3085 / 0,2262 / 0,2496 | `+0,0823` [`+0,0479`; `+0,1083`] | `+0,0589` [`+0,0098`; `+0,1004`] | 0,1406 / 0,8286 |

*Episode independen (`>= 5` sel darat aktif/hari, jeda `>= 7` hari tenang):*
- Kotak **Riau**: **`30` episode** (terbesar: `2025-04-18..2025-09-06`, puncak `59` sel; `2023-07-12..2023-11-20`, puncak `47` sel).
- Kotak **Kalteng**: **`22` episode** (terbesar: `2023-03-19..2023-12-06`, puncak `185` sel; `2024-05-30..2024-11-26`, puncak `150` sel; `2025-04-27..2025-11-28`, puncak `143` sel).

## 4. Per Tahun, per Musim, dan Temuan Negatif (Dilaporkan Jujur)

| Subkelompok (`h0`) | Laju dasar | ROC `B3` / `B1` / `B2` | `ΔROC (B3−B1)` [CI 95%] | `ΔPR (B3−B1)` [CI 95%] | `ΔROC (B3−B2)` [CI 95%] | `ΔPR (B3−B2)` [CI 95%] |
| :--- | ---: | :--- | :--- | :--- | :--- | :--- |
| Tahun `2023` | 0,0536 | 0,8726 / 0,8555 / 0,8357 | `+0,0171` [`+0,0081`; `+0,0266`] | `+0,0596` [`+0,0195`; `+0,0886`] | `+0,0369` [`+0,0206`; `+0,0526`] | `+0,0801` [`+0,0264`; `+0,1353`] |
| Tahun `2024` | 0,0302 | 0,8403 / 0,8112 / 0,8369 | `+0,0291` [`+0,0067`; `+0,0497`] | `+0,0463` [`+0,0032`; `+0,0733`] | `+0,0034` [`-0,0286`; `+0,0312`] | **`-0,0366` [`-0,0896`; `-0,0013`]** |
| Tahun `2025` | 0,0278 | 0,8300 / 0,8204 / 0,7952 | `+0,0096` [`-0,0091`; `+0,0301`] | `+0,0271` [`-0,0106`; `+0,0577`] | `+0,0348` [`+0,0056`; `+0,0636`] | `+0,0020` [`-0,0367`; `+0,0358`] |
| Kering (`Jun–Okt`) | 0,0702 | 0,8275 / 0,7997 / 0,7710 | `+0,0279` [`+0,0127`; `+0,0435`] | `+0,0480` [`+0,0175`; `+0,0809`] | `+0,0566` [`+0,0334`; `+0,0802`] | `+0,0721` [`+0,0273`; `+0,1119`] |
| Basah (`Nov–Mei`) | 0,0134 | 0,7825 / 0,7774 / 0,7952 | `+0,0051` [`-0,0090`; `+0,0189`] | `+0,0007` [`-0,0064`; `+0,0098`] | `-0,0127` [`-0,0311`; `+0,0048`] | **`-0,0647` [`-0,0830`; `-0,0462`]** |

- **Temuan negatif utama:**
  1. Pada **musim basah (`Nov–Mei`)**, `B3` **kalah tajam dari klimatologi `B2`** pada PR-AUC (`-0,0647`, CI 95% seluruhnya negatif) dan tidak berbeda signifikan dari `B1`.
  2. Pada **tahun `2024`**, `B3` **kalah dari klimatologi `B2`** pada PR-AUC (`-0,0366`, CI 95% seluruhnya negatif).
  3. Pada **tahun `2025`**, keunggulan `B3` atas `B1` melewati nol pada ROC maupun PR.
  4. Pada kotak **Riau**, selisih PR-AUC `B3 - B2` melewati nol pada seluruh horizon `h = 0..3`.
  5. *Precision* kelas `tinggi` hanya `7,4%` (Riau) s.d. `14,1%` (Kalteng) — membuktikan kelas ini bukan peringatan pasti.

## 5. Ablasi Diagnostik (`h0` gabungan, tidak dipakai menyetel ulang)

| Varian | ROC-AUC | PR-AUC |
| :--- | ---: | ---: |
| `B3` penuh (5 komponen sama rata) | 0,8558 | 0,2563 |
| `tanpa_kekeringan_tanah` | **0,8666** | **0,2714** |
| `tanpa_defisit_hujan` | **0,8584** | **0,2619** |
| `tanpa_cdd` | 0,8513 | 0,2523 |
| `tanpa_suhu_maks` | 0,8376 | 0,2323 |
| `tanpa_riwayat_hotspot` | 0,8019 | 0,1864 |
| `tunggal_riwayat_hotspot` (`B1`) | 0,8381 | 0,2089 |
| `tunggal_suhu_maks` | 0,7443 | 0,1164 |
| `tunggal_defisit_hujan` | 0,7426 | 0,1402 |
| `tunggal_cdd` | 0,7089 | 0,1326 |
| `tunggal_kekeringan_tanah` | 0,6649 | 0,0602 |

Komponen `kekeringan_tanah` dan `defisit_hujan` justru sedikit menurunkan skor gabungan saat diberi bobot sama rata `0,2` (dicatat apa adanya sebagai temuan diagnostik pasca-uji; bobot utama **tidak** diubah).

## 6. Diagnostik Cuaca *Out-of-Sample* Pasca-Uji (`2023–2025`, Tanpa Hotspot)

Pemetaan kuantil sementara `2022` (`pemetaan_kuantil_2022_sementara`, **tidak di-refit**) diterapkan ke *Historical Forecast* `ecmwf_ifs` `2023–2025` terhadap ERA5 `2023–2025` pada `35` sel darat yang sama dengan uji bias `2022`:

| Cakupan | Variabel | `n` | Terjepit (`%`) | Bias sebelum → sesudah | `\|bias\|/std` sebelum → sesudah | Rasio std sebelum → sesudah | KS sebelum → sesudah |
| :--- | :--- | ---: | ---: | :--- | :--- | :--- | :--- |
| Gabungan | `hujan_14h_mm` | 38.360 | 27 (`0,07%`) | `+17,07 → -0,76` | `0,2639 → 0,0117` | `1,0267 → 0,9121` | `0,1197 → 0,0274` |
| Gabungan | `soil_moisture` | 36.168 | 444 (`1,23%`) | `+0,0298 → -0,0220` | `0,2683 → 0,1979` | `0,8261 → 1,1567` | `0,1199 → 0,0802` |
| Gabungan | `suhu_maks_c` | 38.360 | 169 (`0,44%`) | `-0,665 → +0,233` | `0,3523 → 0,1234` | `0,9917 → 1,0730` | `0,1661 → 0,0786` |
| **Riau** | `hujan_14h_mm` | 16.440 | 23 (`0,14%`) | `+3,48 → -11,48` | `0,0505 → 0,1668` | `0,8700 → 0,7736` | `0,0693 → 0,0814` |
| **Riau** | `soil_moisture` | 14.248 | 335 (`2,35%`) | `+0,0110 → -0,0509` | **`0,0983 → 0,4535`** | `0,8891 → 1,2341` | **`0,0891 → 0,1947`** |
| **Riau** | `suhu_maks_c` | 16.440 | 116 (`0,71%`) | `-0,223 → +0,623` | **`0,1189 → 0,3317`** | `0,8792 → 1,0155` | `0,1013 → 0,1467` |
| Kalteng | `hujan_14h_mm` | 21.920 | 4 (`0,02%`) | `+27,26 → +7,28` | `0,4459 → 0,1191` | `1,1069 → 0,9873` | `0,1885 → 0,0673` |
| Kalteng | `soil_moisture` | 21.920 | 109 (`0,50%`) | `+0,0421 → -0,0032` | `0,3807 → 0,0291` | `0,7594 → 1,0664` | `0,1652 → 0,0512` |
| Kalteng | `suhu_maks_c` | 21.920 | 53 (`0,24%`) | `-0,996 → -0,060` | `0,5385 → 0,0324` | `1,0913 → 1,1400` | `0,2161 → 0,0529` |

**Catatan penting untuk keputusan pemilik sebelum PR-B:** pemetaan kuantil gabungan `2022` memang menurunkan bias di **Kalteng**, tetapi **memburukkan bias/KS di ketiga variabel untuk kotak Riau** di luar sampel (terutama `soil_moisture_0_7cm_m3m3`: `KS 0,0891 → 0,1947`). Pemetaan **tidak** di-refit otomatis.

## 7. *Dry-Run* Operasional Pertama & Ukuran JSON

- Tanggal terbit `2026-12-24T00:00:00Z`, `status = ok`, `models = ecmwf_ifs`, `VIIRS_NOAA20_NRT`:
  - `riau`: **`382.367 B` (`373,4 KB`)**, `ok_h0 = 219/255`, `di_luar_rentang_kalibrasi = 49` sel-horizon (`hujan_14h=4`, `sm=40`, `tmax=5`).
  - `kalteng`: **`567.245 B` (`554,0 KB`)**, `ok_h0 = 365/378`, `di_luar_rentang_kalibrasi = 24` sel-horizon (`sm=24`).
- Audit terhadap **`583` sel darat ERA5**: `hujan_14h_mm`, `cdd_hari`, `suhu_maks_c`, `hotspot_30h_3x3` memiliki **`0/583` null**; `soil_moisture_0_7cm_m3m3` memiliki **`10/583` null** (`5` sel pesisir Riau termasuk `r00_c01` & `r01_c15`, dan `5` sel pesisir Kalteng: `r00_c05`, `r00_c07`, `r00_c10`, `r00_c12`, `r01_c03`). Sebaliknya `11` sel laut ERA5 (`9` Riau, `2` Kalteng) ter-*snap* ke titik darat pada grid `9 km` `ecmwf_ifs`.
- Ukuran kedua JSON `< 1 MB` dengan format ringkas (`separators=(",", ":")`), sehingga tidak perlu penyederhanaan skema tambahan.
