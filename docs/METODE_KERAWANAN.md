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
- **Cuaca backtest:** Copernicus CDS ERA5 `reanalysis-era5-single-levels` (0,25°, variabel `total_precipitation`, `2m_temperature`, `volumetric_soil_water_layer_1`).
- **Cuaca operasi harian:** Open-Meteo Forecast API (`/v1/forecast`, CC BY 4.0) dengan model terkunci **`ecmwf_ifs`** (`past_days=14`, `forecast_days=4`, variabel per jam `precipitation`, `temperature_2m`, `soil_moisture_0_to_7cm`).

## 6. Hasil Validasi

**Status saat ini:** **Tertahan menunggu persetujuan lisensi dataset ERA5 di portal Copernicus CDS** oleh pemilik akun (`HTTP 403: required licences not accepted` pada `reanalysis-era5-single-levels`). Langkah `cek-cds-vs-om`, `cek-bias-2022` (kalibrasi operasional 2022), `fit-awal`, penguncian SHA-256 di `docs/protokol_backtest_kerawanan.md`, dan eksekusi tunggal periode uji `2023–2025` belum dijalankan.

## 7. Keterbatasan Utama

1. Belum menggunakan peta kedalaman/batas lahan gambut, tutupan lahan, tinggi muka air tanah, maupun jarak ke aktivitas manusia/jalan/kanal.
2. Label hotspot terbatas lintasan satelit polar dan dapat terhalang awan atau asap tebal; `>= 1` hotspot tidak mengukur luas terbakar.
3. Backtest menggunakan reanalisis ERA5 (bukan prakiraan berjarak waktu `t+1..t+3`), sehingga metriknya optimistis untuk operasi nyata.
4. Evaluasi bersifat kotak wilayah (`BBOX_AREAS`), bukan batas administrasi provinsi.
5. Status kalibrasi sumber operasional (`ecmwf_ifs`) terhadap ERA5 **belum selesai dikaji** (menunggu langkah 1.0b pada data CDS 2022).
6. Indeks bukan probabilitas kejadian api dan bukan peringatan dini resmi.

## 8. Penelitian Terkait

- Mahdiyasa, A. W., Chaim, J. F., Pasaribu, U. S., Sumarga, E., Muljadi, B. P., & Chrysanti, A. (2026). *A calibrated spatio-temporal machine learning model for tropical peatland fire risk*. **Natural Hazards Research** (*in press*, corrected proof; metadata volume/halaman belum terbit di Crossref per `2026-12-23`). DOI: `10.1016/j.nhres.2026.07.007` (terverifikasi via Crossref API, `2026-12-23`). *(Inspirasi konseptual saja; model paper tidak ditiru dan tidak ada kode paper yang disalin.)*
- Taufik, M., Widyastuti, M. T., Sulaiman, A., Murdiyarso, D., Santikayasa, I. P., & Minasny, B. (2022). *An improved drought-fire assessment for managing fire risks in tropical peatlands*. **Agricultural and Forest Meteorology**, 312, 108738. DOI: `10.1016/j.agrformet.2021.108738` (metadata bibliografi terverifikasi via Crossref API, `2026-12-23`; isi detail PFVI tidak dikutip karena naskah penuh tidak dibuka pada sesi ini).
