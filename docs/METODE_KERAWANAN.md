# Metode Indeks Kerawanan Api (Eksperimental)

Dokumen ini menjelaskan metode berbasis aturan (tanpa *deep learning*) untuk lapisan **Indeks Kerawanan Api** eksperimental di Upwind pada dua kotak wilayah: Riau dan Kalimantan Tengah (`BBOX_AREAS`), horizon hari ini sampai `+3` hari.

> **Pernyataan wajib & batasan interpretasi:**
> - **Bukan probabilitas kebakaran** dan **bukan peringatan resmi** (rujuk BMKG dan SiPongi+ untuk informasi resmi).
> - Kelas **rendah / sedang / tinggi** bersifat **relatif terhadap periode awal 2019–2022** (kuantil `p50` dan `p80` indeks B3 pada 2019–2022), bukan ukuran risiko absolut.
> - **Evaluasi dilakukan per kotak wilayah** (`BBOX_AREAS` di `pipeline/unduh_hotspot_firms.py`, mencakup sebagian wilayah tetangga), **bukan** batas administrasi provinsi.
> - **Backtest memakai reanalisis ERA5 (0,25°)** sehingga hasil cenderung optimistis dibanding kinerja prakiraan operasional.
> - **Dimensi horizon (`h = 0..3`) pada backtest** hanya mengukur kebasian riwayat hotspot (karena fitur hotspot dibatasi `< t`), **bukan** galat prakiraan cuaca.
> - **Label hotspot VIIRS terbatas pada lintasan satelit polar** dan tidak mendeteksi kebakaran yang tertutup awan atau asap tebal.

## 1. Sumber Konfigurasi Tunggal

Seluruh ambang, bobot, ukuran grid, jendela hari, ambang hujan berarti, normalisasi, ambang kelas, parameter API, dan kriteria sukses disimpan di satu berkas: `config/kerawanan.json`. Kode produksi dan evaluasi membacanya lewat `pipeline/kerawanan.py::muat_konfigurasi_kerawanan`.

## 2. Grid dan Resolusi Sumber

- Grid teratur **`0,25°`**, pusat sel tepat pada kelipatan `0,25°` sehingga sejajar dengan titik grid ERA5:
  - Kotak wilayah **Riau** (`bbox_firms`: `[100.0, -1.1, 104.0, 2.5]`): `lat -1.00..2.50` (`15` baris) × `lon 100.00..104.00` (`17` kolom) = **`255` sel**.
  - Kotak wilayah **Kalimantan Tengah** (`bbox_firms`: `[111.0, -3.5, 116.0, 0.8]`): `lat -3.50..0.75` (`18` baris) × `lon 111.00..116.00` (`21` kolom) = **`378` sel**.
  - Total = **`633` sel**.
- Tidak ada klaim resolusi lebih halus dari sumber datanya. Pada operasi harian, Open-Meteo mengembalikan **nilai titik grid model terdekat** dari pusat sel (`models=ecmwf_ifs`), **bukan** rata-rata area sel ~28 km.

## 3. Definisi Waktu (UTC vs WIB) dan Aturan Anti-Kebocoran

- **Semua agregasi harian dan penandaan tanggal dilakukan dalam UTC** (`YYYY-MM-DD`). Batas hari UTC `00:00–24:00` setara dengan `07:00 WIB` sampai `07:00 WIB` keesokan harinya (`[Usulan desain]`). Akibatnya, kebakaran siang–malam WIB berada di satu tanggal UTC yang sama, sementara deteksi dini hari `00:00–06:59 WIB` jatuh pada tanggal UTC sebelumnya (sebagian selaras lintasan malam VIIRS, namun tetap berbeda dari batas kalender WIB harian).
- Tanggal terbit `t`, tanggal target `d = t + h` untuk `h ∈ {0, 1, 2, 3}`.
- **Riwayat hotspot 30 hari** (`sel + 8 tetangga`, lalu `log1p`): ketat hanya memakai tanggal UTC `[t - 30, t - 1]` (`< t`), sama untuk semua `h = 0..3`.
- **Defisit hujan 14 hari**: jumlah `precipitation` per jam UTC pada `[d - 13, d]` (mensyaratkan `24/24` jam valid per hari); hari `< t` dari amatan/reanalisis, hari `>= t` hingga `d` dari prakiraan.
- **Hari berturut-turut tanpa hujan berarti (`CDD`, maks `14` hari)**: dihitung mundur berakhir pada `d` hingga ditemukan hari dengan curah hujan harian `>= ambang_hujan_berarti_mm` (`1,0 mm/hari`), memakai jendela yang sama di *backtest* maupun operasi (`cdd_maks_hari = 14`, `past_days_operasional = 14`).
- **Kekeringan tanah permukaan**: rata-rata harian UTC `volumetric_soil_water_layer_1` (CDS ERA5) / `soil_moisture_0_to_7cm` (Open-Meteo `ecmwf_ifs`), mensyaratkan minimal `18/24` jam valid.
- **Suhu maksimum harian**: nilai maksimum harian UTC `2m_temperature` / `temperature_2m`, mensyaratkan minimal `18/24` jam valid.
- **Data hilang**: komponen bernilai `null` diperlakukan sebagai **tidak ada data (bukan 0)**; sel dengan minimal satu komponen hilang tidak dihitung indeks maupun kelasnya.

## 4. Normalisasi, Bobot, dan Kelas

- **Normalisasi:** kuantil `p01`–`p99` terklip `[0, 1]`, dihitung **hanya dari periode awal `2019-01-01..2022-12-31`** dengan menggabungkan dua kotak wilayah. `defisit_hujan` dan `kekeringan_tanah` dibalik agar nilai makin kering makin mendekati `1`. Fungsi fitting menolak setiap tanggal `>= 2023-01-01` dengan `ValueError`.
- **Indeks gabungan (B3, spesifikasi utama):** rata-rata bobot sama rata (`0,2` per komponen) dari 5 komponen ternormalisasi: `defisit_hujan`, `cdd`, `kekeringan_tanah`, `suhu_maks`, dan `riwayat_hotspot`.
- **Kelas:** `rendah` (`< p50`), `sedang` (`p50 <= B3 < p80`), `tinggi` (`>= p80`), dihitung dari distribusi B3 periode awal `2019–2022` dan dikunci di `config/kerawanan.json`.

## 5. Sumber Data & Sensor Tunggal

- **Hotspot (riwayat, label, dan operasi):** satu sensor konsisten — **NASA FIRMS NOAA-20 VIIRS** (`VIIRS_NOAA20_SP` terverifikasi `2018-04-01` s.d. `2026-09-30`; `VIIRS_NOAA20_NRT` terverifikasi `2026-10-01` s.d. `2026-12-23`, dicek via `/api/data_availability` pada `2026-12-23`). Penyaring `confidence`: hanya `nominal` dan `high` (membuang `low`). Definisi resmi kategori `confidence` berstatus **[Belum Diverifikasi]** karena halaman dokumentasi Earthdata mengembalikan `HTTP 403` dan halaman deskripsi FIRMS berupa shell JS saat diakses skrip.
- **Cuaca backtest:** Copernicus CDS ERA5 `reanalysis-era5-single-levels` (0,25°, variabel `total_precipitation`, `2m_temperature`, `volumetric_soil_water_layer_1`). Verifikasi kesetaraan terhadap Open-Meteo Archive (`models=era5`) pada `3` sel darat × `2022-07` (`n = 93` hari-sel): `precip_sum_mm` bias `-0,054 mm` / MAE `0,091 mm` / maks `0,340 mm`; `tmax_c` bias `+0,009 °C` / MAE `0,034 °C` / maks `0,075 °C`; `sm_mean_m3m3` bias `-0,00001` / MAE `0,00004` / maks `0,00012`. *(Catatan pemeriksaan `2018-12` di `riau`: sel pegunungan/lereng `r04_c04` `(0,0; 101,0)` menunjukkan selisih `tmax_c` `+1,07 °C` akibat koreksi elevasi Open-Meteo, dan `40/255` sel laut pada ERA5 memiliki `|swvl1| <= 1,5e-5` sehingga disaring dengan `ambang_sm_air_m3m3 = 0,005`.)*
- **Cuaca operasi harian:** Open-Meteo Forecast API (`/v1/forecast`, CC BY 4.0) dengan model terkunci **`ecmwf_ifs`** (`past_days=14`, `forecast_days=4`, variabel per jam `precipitation`, `temperature_2m`, `soil_moisture_0_to_7cm`). Uji bias tahun `2022` (`35` sel darat, `ecmwf_ifs` *Historical Forecast API* vs ERA5) mendeteksi bias material pada `hujan_14h_mm`, `soil_moisture_0_7cm_m3m3`, dan `suhu_maks_c` (tidak material pada `precip_sum_mm` harian dan `cdd_hari`). Status kalibrasi saat ini **`pemetaan_kuantil_2022_sementara`** (21 simpul kuantil, **tanpa ekstrapolasi**; nilai di luar rentang 2022 dijepit dan ditandai `di_luar_rentang_kalibrasi`). Karena dipelajari dari tahun `2022` (relatif basah/La Niña), indeks operasional cenderung **meremehkan kekeringan ekstrem** dan **bukan "terkalibrasi penuh"**. Selain itu, dua sel pesisir Riau (`r00_c01` dan `r01_c15`) bernilai `null` pada `soil_moisture_0_to_7cm` di `ecmwf_ifs` (dilaporkan sebagai `tidak_ada_data`, bukan `0`); pada *dry-run* operasional `2026-12-24`, `10/583` sel darat ERA5 (`5` Riau, `5` Kalteng) bernilai `null` pada `soil_moisture` dan `0/583` pada empat komponen lainnya.

## 6. Hasil Validasi

Backtest terkunci (`docs/protokol_backtest_kerawanan.md`, commit `c68a679`, SHA-256 `ef9d624002a58c7f529846102cab8e472710ea7ea47ac74e204207d826878d44`) telah dijalankan **tepat sekali** pada `2023–2025` (`583` sel darat di dua kotak wilayah, ERA5 murni):
- **Kriteria sukses terkunci (`f`): LULUS** pada gabungan dua kotak wilayah (`h0..h3` ROC-AUC `B3 = 0,8531..0,8558` vs `B1 = 0,8185..0,8381`, seluruh CI 95% `> 0`; PR-AUC `B3 = 0,2552..0,2563` vs `B1 = 0,1851..0,2089`, seluruh CI 95% `> 0`; dan unggul atas klimatologi `B2` gabungan).
- **Temuan negatif yang wajib dicatat:** pada musim basah (`Nov–Mei`), `B3` **kalah tajam** dari klimatologi `B2` (PR `-0,0647`, CI 95% `[-0,0830; -0,0462]`); pada tahun `2024`, `B3` kalah PR-AUC dari `B2` (`-0,0366`, `[-0,0896; -0,0013]`); pada `2025`, selisih `B3 - B1` melewati nol; pada Riau, `ΔPR (B3 - B2)` melewati nol di semua horizon; dan ablasi `tanpa_kekeringan_tanah` (`0,8666 / 0,2714`) lebih tinggi dari `B3` penuh.
- **Diagnostik cuaca *out-of-sample* pasca-uji (`2023–2025`, tanpa hotspot):** pemetaan kuantil gabungan `2022` memangkas bias di Kalteng, **tetapi memburukkan ketiga variabel di kotak Riau** (terutama `soil_moisture`: KS `0,0891 → 0,1947`). Pemetaan tidak di-refit otomatis.
- Rincian lengkap ada di `docs/laporan/2026-12-24_backtest-kerawanan.md` (dan JSON mentah lokal di `D:\upwind_data\laporan_lokal\kerawanan\`).

## 7. Keterbatasan Utama

1. Belum menggunakan peta kedalaman/batas lahan gambut, tutupan lahan, tinggi muka air tanah, maupun jarak ke aktivitas manusia/jalan/kanal.
2. Label hotspot terbatas lintasan satelit polar dan dapat terhalang awan atau asap tebal; `>= 1` hotspot tidak mengukur luas terbakar.
3. Backtest menggunakan reanalisis ERA5 (bukan prakiraan berjarak waktu `t+1..t+3`), sehingga metriknya optimistis untuk operasi nyata; horizon `h = 0..3` pada backtest hanya mengukur kebasian riwayat hotspot.
4. Evaluasi bersifat kotak wilayah (`BBOX_AREAS`), bukan batas administrasi provinsi.
5. Sumber operasional memakai **`pemetaan_kuantil_2022_sementara`** (bukan "terkalibrasi penuh"); diagnostik *out-of-sample* `2023–2025` menunjukkan pemetaan gabungan `2022` memperburuk distribusi cuaca pada kotak Riau dan cenderung meremehkan kekeringan ekstrem di luar rentang `2022`.
6. Indeks bukan probabilitas kejadian api (*precision* kelas `tinggi` hanya `7,4%–14,1%` pada periode uji) dan bukan peringatan dini resmi.

## 8. Penelitian Terkait

- Mahdiyasa, A. W., Chaim, J. F., Pasaribu, U. S., Sumarga, E., Muljadi, B. P., & Chrysanti, A. (2026). *A calibrated spatio-temporal machine learning model for tropical peatland fire risk*. **Natural Hazards Research** (*in press*, corrected proof; metadata volume/halaman belum terbit di Crossref per `2026-12-23`). DOI: `10.1016/j.nhres.2026.07.007` (terverifikasi via Crossref API, `2026-12-23`). *(Inspirasi konseptual saja; model paper tidak ditiru dan tidak ada kode paper yang disalin.)*
- Taufik, M., Widyastuti, M. T., Sulaiman, A., Murdiyarso, D., Santikayasa, I. P., & Minasny, B. (2022). *An improved drought-fire assessment for managing fire risks in tropical peatlands*. **Agricultural and Forest Meteorology**, 312, 108738. DOI: `10.1016/j.agrformet.2021.108738` (metadata bibliografi terverifikasi via Crossref API, `2026-12-23`; isi detail PFVI tidak dikutip karena naskah penuh tidak dibuka pada sesi ini).
