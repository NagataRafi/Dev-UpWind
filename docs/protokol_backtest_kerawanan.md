# Protokol Terkunci Backtest Indeks Kerawanan Api (Pra-Registrasi)

Dokumen ini mengunci seluruh rancangan, konfigurasi, ambang, dan kriteria evaluasi **sebelum** data periode uji `2023-01-01..2025-12-31` diunduh dan dijalankan tepat sekali. Perubahan apa pun setelah melihat hasil periode uji wajib dinyatakan sebagai analisis **post-hoc** dan kedua hasil dilaporkan berdampingan.

## 1. Identitas & Hash Konfigurasi Terkunci

- **Berkas konfigurasi tunggal:** `config/kerawanan.json`
- **Versi skema / konfigurasi:** `kerawanan_v1` / `1.0.0`
- **SHA-256 `config/kerawanan.json`:** `ef9d624002a58c7f529846102cab8e472710ea7ea47ac74e204207d826878d44`
- `eval/backtest_kerawanan.py` menolak menjalankan `--mode unduh-uji` maupun `--mode uji` bila SHA-256 ini tidak cocok.

## 2. Pembagian Periode & Anti-Kebocoran

- **Warm-up fitur:** `2018-12-01` s.d. `2018-12-31` (hanya untuk menginisialisasi jendela 30 hari hotspot & 14 hari hujan di awal 2019; tidak ikut fitting maupun evaluasi).
- **Periode awal (normalisasi, ambang kelas, klimatologi B2):** `2019-01-01` s.d. `2022-12-31` (`4` tahun kalender penuh; mencakup musim kering ekstrem `2019` serta tahun basah/La Niña `2020–2022`).
- **Periode uji (ditahan, dijalankan tepat sekali):** `2023-01-01` s.d. `2025-12-31` (`3` tahun kalender penuh; memuat musim kering besar El Niño `2023`, plus `2024` dan `2025`). Target `h = 1..3` dibatasi `<= 2025-12-31` (sehingga `h = 1..3` memiliki `1–3` hari terbit lebih sedikit di akhir Desember 2025).
- **Musim kering vs basah:** kering = `Jun–Okt`, basah = `Nov–Mei`.
- **Aturan anti-kebocoran:**
  - Tanggal terbit `t`, target `d = t + h` (`h ∈ {0, 1, 2, 3}`), seluruhnya dalam UTC.
  - Fitur `riwayat_hotspot` (`sel + 8 tetangga`, 30 hari, `log1p`) **ketat** memakai tanggal UTC `[t - 30, t - 1]` (`< t`), sama untuk semua `h = 0..3`.
  - Fungsi fitting menolak tanggal `>= 2023-01-01` maupun di luar `[2019-01-01, 2022-12-31]` dengan `ValueError`.
  - Data komponen hilang = `null` (`tidak_ada_data`), **bukan nol**; sel itu tidak dihitung.

## 3. Grid, Filter Sel Laut, dan Sel Pesisir Operasional

- **Resolusi & kotak wilayah:** grid `0,25°` selaras `BBOX_AREAS` di `pipeline/unduh_hotspot_firms.py` (pusat sel kelipatan `0,25°` sejajar titik grid ERA5). Evaluasi dilakukan **per kotak wilayah**, **bukan** batas administrasi provinsi:
  - Kotak **Riau** (`[100.0, -1.1, 104.0, 2.5]`): `15 × 17 = 255` sel total.
  - Kotak **Kalimantan Tengah** (`[111.0, -3.5, 116.0, 0.8]`): `18 × 21 = 378` sel total.
  - Total kotak = `633` sel.
- **Filter sel laut (wajib di backtest & operasi):** `ambang_sm_air_m3m3 = 0,005`. Pada inspeksi `era5_riau_2018_12.nc`, sel laut memiliki `|swvl1| <= 1,5e-5` sedangkan sel darat minimum `0,0194`. Sebanyak **`50` sel laut dikeluarkan** (`40` di kotak Riau, `10` di kotak Kalteng); tersisa **`215` sel darat Riau + `368` sel darat Kalteng = `583` sel darat** yang dievaluasi.
- **Cakupan fitting periode awal (`h = 0`, 2019–2022):** `851.580` baris sel-hari valid (`n_valid = 851.580` untuk kelima komponen dan B3; `183` sel-hari di bawah `851.763` adalah hari sel pesisir dengan `sm < 0,005`). Laju dasar darat periode awal = `0,035843`.
- **Sel pesisir operasional (`ecmwf_ifs`):** dua sel Riau yang berupa darat di ERA5 `0,25°` (`r00_c01`: `-1,0; 100,25` dan `r01_c15`: `-0,75; 103,75`) memiliki `soil_moisture_0_to_7cm < 0,005` (`null`) pada seluruh 365 hari `2022` di *Historical Forecast API* `ecmwf_ifs` (9 km). Pada operasi harian, kedua sel itu dilaporkan sebagai `tidak_ada_data` (bukan `0`).

## 4. Sensor Hotspot & Label

- **Label biner:** `y(sel, d) = 1` jika ada `>= 1` hotspot VIIRS tersaring di dalam sel pada tanggal UTC `d = t + h`, selainnya `0`.
- **Satu sensor konsisten:** **`VIIRS_NOAA20_SP`** (arsip/riwayat/label; terverifikasi `/api/data_availability` `2026-12-23`: `2018-04-01` s.d. `2026-09-30`) dan **`VIIRS_NOAA20_NRT`** (operasi harian; terverifikasi `2026-10-01` s.d. `2026-12-23`). Tidak mencampur NOAA-21 dan tidak memakai `VIIRS_SNPP_NRT` (berhenti `2026-11-02 13:00 UTC`).
- **Penyaring `confidence`:** `nominal` dan `high`. Definisi resmi kategori `confidence` masih berstatus **[Belum Diverifikasi]** menunggu teks verbatim dari halaman resmi NASA.

## 5. Parameter Terkunci dari Periode Awal (`2019–2022`, ERA5 Murni)

- **Jendela:** `hujan_defisit_hari = 14`, `cdd_maks_hari = 14` (sama di *backtest* dan operasi; `past_days_operasional = 14`), `hotspot_riwayat_hari = 30`, `ambang_hujan_berarti_mm = 1,0`.
- **Syarat jam valid harian UTC:** hujan `24/24`, suhu `>= 18/24`, kelembapan tanah `>= 18/24`.
- **Normalisasi `p01`–`p99` terklip `[0, 1]` (pool sel darat dua kotak wilayah, `n = 851.580`):**
  - `hujan_14h_mm` (dibalik): `p01 = 7,335939`, `p99 = 288,562121`
  - `cdd_hari`: `p01 = 0,0`, `p99 = 7,0`
  - `soil_moisture_0_7cm_m3m3` (dibalik): `p01 = 0,018626`, `p99 = 0,567654`
  - `suhu_maks_c`: `p01 = 25,882227`, `p99 = 34,639307`
  - `hotspot_30h_log1p`: `p01 = 0,0`, `p99 = 6,903747`
- **Bobot utama (sama rata):** `0,2` untuk masing-masing `defisit_hujan`, `cdd`, `kekeringan_tanah`, `suhu_maks`, `riwayat_hotspot`.
- **Ambang kelas B3 (relatif terhadap periode awal `2019–2022`, bukan risiko absolut):**
  - `rendah`: `< 0,352676`
  - `sedang`: `0,352676 <= B3 < 0,440945` (`p50`)
  - `tinggi`: `>= 0,440945` (`p80`)
- **Klimatologi B2:** `P(y=1 | wilayah, cell_id, bulan)` dihitung hanya dari `2019–2022` dan disimpan di `D:\upwind_data\kerawanan_cache\klimatologi_b2_2019_2022.json` (`7.596` kunci sel-bulan).

## 6. Verifikasi CDS vs Open-Meteo & Kalibrasi Sementara Operasional (`2022`)

### 6.1 Verifikasi CDS ERA5 vs Open-Meteo Archive (`models=era5`, `2022-07`, `n = 93`)
- `precip_sum_mm`: bias `-0,05408 mm`, MAE `0,09056 mm`, maks `0,34026 mm`.
- `tmax_c`: bias `+0,00867 °C`, MAE `0,03359 °C`, maks `0,07485 °C`.
- `sm_mean_m3m3`: bias `-0,00001 m³/m³`, MAE `0,00004 m³/m³`, maks `0,00012 m³/m³`.
*(Catatan `2018-12`: sel perbukitan Riau `r04_c04` menunjukkan selisih `tmax_c` `+1,07 °C` karena koreksi elevasi Open-Meteo.)*

### 6.2 Uji bias `2022` (`ERA5` vs *Historical Forecast* `ecmwf_ifs`, `35` sel darat)
Bias material terdeteksi pada `hujan_14h_mm` (`|bias|/std = 0,3433`, `ks = 0,1537`), `soil_moisture_0_7cm_m3m3` (`|bias|/std = 0,4043`, `rasio_std = 0,6827`, `ks = 0,1578`), dan `suhu_maks_c` (`|bias|/std = 0,4435`, `ks = 0,2042`). Tidak material pada `precip_sum_mm` harian (`0,1353`, `ks = 0,0760`) maupun `cdd_hari` (`0,0139`, `ks = 0,0058`).

- **Keputusan pemilik:** memakai **`pemetaan_kuantil_2022_sementara`** (21 simpul kuantil, **tanpa ekstrapolasi** — nilai di luar rentang 2022 dijepit ke simpul ujung dan ditandai `di_luar_rentang_kalibrasi`), **hanya** untuk operasi harian pada `hujan_14h_mm`, `soil_moisture_0_7cm_m3m3`, dan `suhu_maks_c`. Backtest `2023–2025` tetap **ERA5 murni**. Bukan "terkalibrasi penuh": tahun `2022` relatif basah (La Niña), sehingga indeks operasional cenderung meremehkan kekeringan ekstrem.
- **Residu *in-sample* `2022` per wilayah (hanya *in-sample*, BUKAN bukti pemetaan bekerja di luar sampel):**
  - Kotak **Riau** (`hujan_14h_mm` `n=5.280`, `sm` `n=4.745`, `tmax` `n=5.475`):
    - `hujan_14h_mm`: bias `+7,32 -> -7,07 mm`, rasio std `1,0323 -> 0,9423`, KS `0,0619 -> 0,0771` *(pemetaan gabungan menggeser bias berlawanan arah di Riau)*.
    - `soil_moisture_0_7cm_m3m3`: bias `+0,04169 -> -0,00546`, rasio std `0,6568 -> 0,9014`, KS `0,1513 -> 0,1117`.
    - `suhu_maks_c`: bias `-0,5588 -> +0,1726 °C`, rasio std `0,7674 -> 0,8792`, KS `0,1885 -> 0,0751`.
  - Kotak **Kalteng** (`hujan_14h_mm` `n=7.040`, `sm` `n=7.300`, `tmax` `n=7.300`):
    - `hujan_14h_mm`: bias `+28,51 -> +5,80 mm`, rasio std `1,0573 -> 0,9713`, KS `0,2260 -> 0,0594`.
    - `soil_moisture_0_7cm_m3m3`: bias `+0,04486 -> +0,00732`, rasio std `0,6975 -> 0,9631`, KS `0,2036 -> 0,0721`.
    - `suhu_maks_c`: bias `-0,9791 -> -0,1060 °C`, rasio std `1,0953 -> 1,1098`, KS `0,2168 -> 0,0522`.

## 7. Baseline, Ablasi, Episode, dan Kriteria Sukses Terkunci

- **B1:** `riwayat_hotspot` saja (30 hari `< t`, sel + 8 tetangga, `log1p` lalu normalisasi).
- **B2:** klimatologi sel-bulan dari periode awal `2019–2022`.
- **B3:** indeks gabungan bobot sama rata (spesifikasi utama).
- **Ablasi diagnostik (`h = 0`):** 5 komponen tunggal dan 5 variasi *leave-one-component-out* (tidak dipakai memilih ulang bobot).
- **Episode independen (per kotak wilayah, sel darat dievaluasi):** hari aktif bila sel positif `>= 5`/hari; terpisah bila jeda tenang berturut-turut `>= 7` hari.
- **Bootstrap:** blok mingguan (`7` hari kalender), `n_iter = 2.000`, `seed = 42`, berpasangan.
- **Kriteria sukses terkunci (`f`):**
  1. Selisih **ROC-AUC `B3 - B1`** memiliki interval kepercayaan 95% bootstrap blok mingguan **seluruhnya `> 0`** pada **semua horizon `h = 0, 1, 2, 3`** (gabungan dua kotak wilayah).
  2. Selisih **PR-AUC `B3 - B1`** memiliki **estimasi titik `>= 0`** dan **batas bawah CI 95% `>= -0,005`** pada **semua horizon `h = 0, 1, 2, 3`**.
  3. **B3 vs B2** dilaporkan eksplisit; bila B3 tidak mengungguli klimatologi, hal itu dinyatakan jujur.

## 8. Pernyataan Wajib Keterbatasan Evaluasi

1. **Backtest memakai reanalisis ERA5**, sehingga hasil cenderung **optimistis** dibanding prakiraan operasional.
2. **Dimensi horizon (`h = 0..3`) pada backtest hanya mengukur kebasian riwayat hotspot** (`< t`), **bukan** galat prakiraan cuaca.
3. **Label hotspot VIIRS terbatas pada lintasan satelit polar** dan dapat terhalang awan atau asap tebal.
4. **Semua agregasi harian menggunakan UTC** (batas hari `07:00 WIB`–`07:00 WIB`), bukan batas kalender WIB.
5. **Nilai Open-Meteo adalah nilai titik grid model terdekat**, bukan rata-rata sel 28 km.
6. **Diagnostik pasca-uji cuaca saja (`2023–2025` *Historical Forecast* `ecmwf_ifs` vs ERA5)** hanya akan dijalankan **setelah** evaluasi uji selesai dan hanya untuk laporan (*out-of-sample*), tidak dipakai menyetel apa pun.
