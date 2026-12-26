# Draf Protokol Terkunci Evaluasi Indeks Kerawanan Api v2 (3 Pulau — Sumatra, Kalimantan, Papua)

> **STATUS: HANYA DRAF (`DRAF_BELUM_TERKUNCI`) — BELUM FINAL.**  
> Dokumen ini **belum terkunci** sampai pemilik proyek meninjau dan menyetujui pilihan resolusi, sumber cuaca, himpunan varian, serta kriteria keberhasilan, lalu menguncinya pada commit terpisah. Evaluasi periode uji `2026` **DILARANG** dijalankan sebelum persetujuan pemilik dan pembaruan gerbang kode `IZINKAN_EVAL_UJI_SATU_KALI`.

---

## 1. Identitas Draf & Gerbang Kode Pengaman

- **Berkas konfigurasi draf:** `config/kerawanan_protokol_v2.json` (`config_version: 2.0.0-draft.1`)
- **Hash SHA-256 draf `config/kerawanan_protokol_v2.json` (belum final):**  
  `4b45984c81db40f4d1f93fcfe29bb1e5979fc6871682dc6f367af17b1e0c1351`
- **Gerbang kode wajib:** `IZINKAN_EVAL_UJI_SATU_KALI = False` (tercantum di `config/kerawanan_protokol_v2.json` dan wajib ditanamkan sebagai konstanta pelindung di modul evaluasi v2). Mode evaluasi uji `2026` wajib melempar galat bila:
  1. `IZINKAN_EVAL_UJI_SATU_KALI` bukan `True`, **atau**
  2. `status_protokol` bukan `"TERKUNCI"`, **atau**
  3. SHA-256 `config/kerawanan_protokol_v2.json` tidak cocok persis dengan hash final yang disetujui pemilik, **atau**
  4. Berkas tanda eksekusi tunggal (`jejak_uji_v2_selesai.json`) sudah ada (menegakkan aturan **uji dilakukan SATU KALI**).
- **Keterkaitan dengan audit kelayakan:** Seluruh alasan teknis resolusi, ruang disk, lisensi, dan risiko merujuk langsung pada `docs/laporan/2026-12-26_kerawanan-k0-audit.md`.

---

## 2. Pembagian Periode & Aturan Anti-Kebocoran

| Tahap | Rentang Tanggal (UTC) | Peran & Batasan |
| :--- | :--- | :--- |
| **Warm-up fitur** | `2018-12-01` s.d. `2018-12-31` | Hanya inisialisasi jendela 30 hari riwayat hotspot dan 14 hari hujan/CDD untuk awal Januari `2019`; tidak ikut fitting maupun evaluasi. |
| **Pengembangan & kalibrasi** | **`2019-01-01` s.d. `2025-12-31`** (`7` tahun penuh) | Memakai satu sensor konsisten **`VIIRS_NOAA20_SP`** (tersedia resmi sejak `2018-04-01`, menghindari pencampuran `VIIRS_SNPP_SP` yang berhenti `2026-11-02`). Tahun `2023–2025` telah dilihat pada backtest v1 sehingga **wajib diperlakukan sebagai data pengembangan/kalibrasi, BUKAN data uji**. |
| **Validasi internal (dalam `2019–2025`)** | **Rolling-origin tahunan** (utama) + **Leave-One-Year-Out (LOYO)** 7 lipatan (sekunder) | Lipatan rolling-origin: `2019–2021 → 2022`, `2019–2022 → 2023`, `2019–2023 → 2024`, `2019–2024 → 2025`. Dipakai memilih 1 varian pemenang dari `{V0..V4}` dan memeriksa stabilitas antartahun tanpa menyentuh `2026`. |
| **PERIODE UJI TERKUNCI** | **`2026-01-01` s.d. `2026-11-30`** (`11` bulan, belum pernah dihitung metriknya) | **Dijalankan tepat SATU KALI** sesudah protokol dan parameter final terkunci. Target `h = 1..3` dibatasi `<= 2026-11-30`. |

*(Catatan opsi 2015: bila pemilik ingin memperpanjang pengembangan ke `2015–2025`, hal itu memerlukan pencampuran `VIIRS_SNPP_SP` `2015–2018` dengan `VIIRS_NOAA20_SP` `2019–2026` dan harus diputuskan sebelum penguncian protokol.)*

**Aturan anti-kebocoran:**
1. Seluruh agregasi harian dan penandaan tanggal memakai **UTC** (`YYYY-MM-DD`).
2. Fitur riwayat hotspot (`30` hari untuk indeks/`B1`, `7` hari untuk `B3_pers7`) ketat hanya memakai tanggal UTC `< t` (`[t-30, t-1]` atau `[t-7, t-1]`), sama untuk seluruh horizon `h ∈ {0, 1, 2, 3}`.
3. Seluruh fungsi fitting (normalisasi `p01–p99`, ambang kelas `p50`/`p80`, bobot varian `V2–V4`, klimatologi `B2`, dan pemetaan kuantil operasional) wajib menolak tanggal `>= 2026-01-01` dengan `ValueError`.
4. Data komponen hilang diperlakukan sebagai `null` (`tidak_ada_data`), **bukan nol**.

---

## 3. Resolusi Pilihan, Cakupan Wilayah, dan Jumlah Sel Darat

- **Resolusi pilihan utama:** **`0,10° × 0,10°`** (~11,1 km di ekuator), dipilih berdasarkan K0a dan K0c:
  1. Tepat sejajar dengan resolusi asli **CDS `reanalysis-era5-land`** (`0,1° × 0,1°`, native `9 km`) dan **ECMWF Open Data IFS `0,1°`** (`~9 km`), tanpa *oversampling* semu seperti `0,05°`.
  2. Kebutuhan ruang disk 8 tahun (`2018-12..2026-11`) ~`7,67 GiB` (NetCDF-4 terkompresi) atau `0,375 GiB` (matriks harian `float32`, puncak streaming `0,615 GiB`), jauh di bawah anggaran **`40 GiB`** pada sisa disk nyata host `C:` (~160 GiB).
  3. Titik VIIRS `375 m` dilaporkan eksplisit sebagai **agregasi biner/cacah ke sel `0,10°`**, bukan klaim resolusi prakiraan `375 m`.
- **Alternatif bersyarat (menunggu persetujuan pengguna):** **`0,125°`** (`7.364` sel darat) bila jalur operasional harian harus murni memakai Open-Meteo Free Tier (`<= 10.000` call berbobot/hari) dengan cache `past_days` lokal dan tanpa mengunduh GRIB ECMWF Open Data `0,1°`.
- **Cakupan batas darat nyata** (Natural Earth 1:10m Admin 1 `v5.1.1`, Public Domain, `iso_a2 == "ID"`, ditambah filter laut `ambang_sm_air_m3m3 = 0,005`):

| Pulau (Bagian Indonesia) | BBOX Unduh `[lon_min, lat_min, lon_max, lat_max]` | Sel Darat `0,10°` (Utama) | Sel Darat `0,125°` (Alternatif) |
| :--- | :--- | ---: | ---: |
| **Sumatra** (10 provinsi) | `[95,0; -6,0; 109,2; 6,0]` | **`3.842`** | `2.454` |
| **Kalimantan** (seluruh provinsi ID) | `[108,6; -4,9; 119,1; 4,4]` | **`4.333`** | `2.782` |
| **Papua** (seluruh provinsi ID di Pulau Papua) | `[129,7; -9,2; 141,0; 1,1]` | **`3.309`** | `2.128` |
| **Total 3 Pulau** | — | **`11.484`** | **`7.364`** |

- **Kompatibilitas komponen dari v1:** Mempertahankan 5 komponen (`defisit_hujan` 14h, `cdd` maks 14h ambang `1,0 mm`, `kekeringan_tanah` 0–7 cm, `suhu_maks`, `riwayat_hotspot` 30h `log1p`). Pada grid `0,10°`, lingkungan spasial riwayat hotspot ditetapkan pada radius fisik setara **`±0,25°`** (`5×5` sel = ~`55 × 55 km`, mendekati `3×3` sel pada `0,25°` = ~`83 × 83 km`) agar sinyal spasial tidak terpotong terlalu sempit.

---

## 4. Himpunan Varian Pra-Registrasi (Maksimal 5 — Tidak Boleh Ditambah Pasca-Uji)

| ID | Deskripsi Varian | Perbedaan dari v1 | Alasan Ilmiah |
| :--- | :--- | :--- | :--- |
| **`V0`** | **Indeks v1 diperluas apa adanya** | Bobot sama rata `0,20`, normalisasi `p01–p99` & ambang kelas `p50`/`p80` gabungan 3 pulau. | Pembanding langsung kontinuitas v1 pada 3 pulau & `0,10°`. |
| **`V1`** | **Kelas & normalisasi per pulau** | Bobot tetap sama rata `0,20`, tetapi normalisasi `p01–p99` dan ambang kelas `p50`/`p80` dihitung terpisah per pulau (Sumatra, Kalimantan, Papua). | Mengatasi perbedaan iklim dasar dan distribusi kekeringan antar-pulau. |
| **`V2`** | **`V1` + bobot non-negatif terkalibrasi per pulau** | Bobot 5 komponen (`w_i >= 0, sum w_i = 1`) dipelajari per pulau memakai regresi logistik berpenalti L2 pada `2019–2025`. | Menjawab temuan ablasi v1 bahwa bobot sama rata `0,20` untuk `kekeringan_tanah`/`defisit_hujan` menurunkan skor gabungan. |
| **`V3`** | **`V2` + bobot terpisah musim kemarau vs basah** | Model bobot terpisah untuk musim kemarau (`Jun–Okt`) dan musim basah (`Nov–Mei`) per pulau. | Menjawab kegagalan tajam v1 pada musim basah (`Nov–Mei`). |
| **`V4`** | **`V2` berbasis anomali cuaca bulanan** | Komponen cuaca dinormalisasi terhadap distribusi **bulan kalender yang sama** per pulau (`2019–2025`), lalu diboboti L2 non-negatif per pulau. | Menguji apakah sinyal deviasi cuaca relatif terhadap musim normal mampu melengkapi klimatologi bulanan `B2`. |

**Aturan ketat:**
- Lapisan tambahan (peta gambut / tutupan lahan di K0f) **TIDAK** masuk dalam `V0..V4` (berstatus fitur belum divalidasi).
- **Satu varian pemenang** dipilih murni berdasarkan skor validasi **rolling-origin `2022–2025`** sebelum kunci uji `2026` dibuka. Seluruh `V0..V4` tetap dilaporkan berdampingan saat evaluasi tunggal `2026` tanpa menambah varian ke-6 atau menyetel ulang parameter.

---

## 5. Target, Horizon, Baseline, Metrik, Bootstrap, dan Strata

- **Target:** Biner `y(sel, d) = 1` jika terdapat `>= 1` hotspot `VIIRS_NOAA20_SP` (`confidence ∈ {nominal, high}`) di dalam sel pada tanggal UTC `d = t + h`; selainnya `0`.
- **Horizon:** `h ∈ {0, 1, 2, 3}` hari. *(Pernyataan wajib tetap berlaku: pada backtest ERA5-Land, dimensi `h` hanya mengukur kebasian riwayat hotspot `< t`, bukan galat prakiraan cuaca operasional.)*
- **Tiga Baseline:**
  1. **`B1` (Riwayat titik api 30 hari):** komponen `riwayat_hotspot` saja (`[t-30, t-1]`, radius `±0,25°`, `log1p`).
  2. **`B2` (Klimatologi sel-bulan):** `P(y=1 | pulau, cell_id, bulan)` dihitung hanya dari `2019–2025` dengan penghalusan Laplace ringan (`alpha = 0,5`) agar sel halus dengan sedikit kejadian tidak seluruhnya jatuh ke nol.
  3. **`B3_pers7` (Persistensi lokal 7 hari):** cacah hotspot 7 hari terakhir `< t` pada `sel + 8 tetangga langsung (3×3)` (`log1p`), menguji apakah komponen cuaca dan jendela 30 hari menambah nilai di atas kebakaran aktif yang sedang berlangsung minggu berjalan.
- **Metrik Utama (teragregasi wilayah-bulan agar laju dasar rendah pada `0,10°` tidak merusak):**
  - `ROC-AUC` dan `PR-AUC` (Average Precision) dihitung untuk setiap pasangan `(pulau, bulan kalender)` yang memiliki `>= 10` sel-hari positif dan `>= 10` sel-hari negatif, lalu dirata-ratakan (**berbobot jumlah positif** sebagai utama, dan **tak-berbobot** sebagai pendamping).
  - Selisih berpasangan `ΔROC` dan `ΔPR` terhadap `B1`, `B2`, dan `B3_pers7`.
- **Metrik Sekunder:**
  - `ROC-AUC` dan `PR-AUC` *pooled* per pulau.
  - *Precision*, *Recall*, dan *Lift* (frekuensi teramati / laju dasar pulau) untuk kelas `tinggi` (`>= p80`), serta rasio frekuensi teramati `tinggi / rendah`.
- **Interval Kepercayaan Bootstrap (`95%`):**
  - **Unit blok utama:** blok **spasial-mingguan** (seluruh sel dalam 1 pulau pada 1 minggu kalender `7` hari, mempertahankan korelasi spasial serentak antar-sel bertetangga sekaligus autokorelasi temporal 7 hari). Uji sensitivitas dengan blok **`(sel + minggu)`** dilaporkan sebagai pemeriksaan sekunder.
  - `n_iter = 2.000`, `seed = 42`, resampling berpasangan antar-model/baseline.
- **Strata wajib dilaporkan:**
  1. Per **pulau**: `sumatra`, `kalimantan`, `papua` (dan gabungan 3 pulau).
  2. Per **musim**: kemarau (`Jun–Okt`) vs basah (`Nov–Mei`).
  3. Per **horizon**: `h0`, `h1`, `h2`, `h3`.

---

## 6. Kriteria Keberhasilan Numerik per Pulau & Aturan Klaim Terbatas

Ditulis di muka sebelum melihat metrik periode uji `2026`. **Protokol ini TIDAK menjanjikan indeks mengalahkan klimatologi bulanan `B2`.**

### Kriteria Lolos Penuh per Pulau (untuk varian pemenang pada uji tunggal `2026`)
Suatu pulau (`sumatra`, `kalimantan`, atau `papua`) dinyatakan **LOLOS** apabila seluruh syarat berikut terpenuhi pada **semua horizon `h = 0, 1, 2, 3`** (pada metrik utama agregat wilayah-bulan berbobot-positif):
1. `ΔROC (Varian − B1)` memiliki batas bawah CI 95% **`> 0,0`**.
2. `ΔPR (Varian − B1)` memiliki estimasi titik **`>= 0,0`** dan batas bawah CI 95% **`>= -0,003`** (margin diperketat dari `-0,005` v1 karena laju dasar `0,10°` lebih rendah).
3. `ΔROC (Varian − B3_pers7)` memiliki batas bawah CI 95% **`> 0,0`**.
4. Frekuensi hotspot teramati kelas bersifat monoton ketat (`tinggi > sedang > rendah`) dengan rasio **`tinggi / rendah >= 3,0`**.

### Posisi Jujur terhadap `B2` & Kriteria "Tidak Lolos" (Klaim Terbatas)
- **`B2` dilaporkan apa adanya dengan CI 95%:** keunggulan atas `B2` dicatat hanya jika batas bawah CI 95% `ΔPR (Varian − B2) > 0`.
- **Bila suatu pulau TIDAK LOLOS salah satu kriteria (1–4):** pulau tersebut diberi status **`belum memenuhi kriteria perluasan`** dan **tidak** diaktifkan di dasbor operasional (hanya dilaporkan dalam dokumentasi riset dengan penyebab kegagalannya).
- **Bila lolos terhadap `B1` & `B3_pers7` tetapi kalah signifikan dari `B2`** (batas atas CI 95% `ΔPR < 0`) pada musim basah (`Nov–Mei`) atau pada satu pulau tertentu (mis. Papua): klaim dibatasi eksplisit — dasbor wajib menampilkan peringatan bahwa indeks tidak mengungguli pola musiman historis pada strata tersebut.
- **Prinsip parsimoni:** bila pada validasi `2019–2025` tidak ada varian `V1..V4` yang mengungguli `V0` secara konsisten, tetap gunakan `V0`/`V1`.

---

## 7. Rencana Operasional Harian di Server (HANYA RENCANA — Tidak Diterapkan di K0/K1)

1. **Penjadwalan terpisah (tidak menyentuh `upwind-terkini.timer`):**
   - Unit systemd terpisah **`upwind-kerawanan.timer`** + **`upwind-kerawanan.service`** berjalan **1×/hari pada `01:30 WIB` (`18:30 UTC`)**, `Nice=10`, `IOSchedulingClass=idle`, dan worker dibatasi `<= 4` (`upwind-heavy`), sehingga tidak bertabrakan dengan siklus awal jam `upwind-terkini.timer` (`:00` tiap jam) maupun `nginx`.
   - Data keluaran ditulis atomik (`*.tmp` → rename) ke `/var/lib/upwind/hulu/kerawanan_<pulau>.json` (3 berkas: `sumatra`, `kalimantan`, `papua`).
2. **Ukuran berkas keluaran pada `0,10°` & optimasi skema:**
   - Pada v1 (`0,25°`), rata-rata ukuran JSON ringkas adalah `~1.500 B/sel` untuk 4 horizon (`567.245 B / 378 sel`). Jika skema objek berulang v1 dipakai mentah pada `0,10°` (`11.484` sel), total ukuran mencapai **`~16,4 MiB`** tak terkompresi (`~5,5 MiB` Sumatra, `~6,2 MiB` Kalimantan, `~4,7 MiB` Papua) — **terlalu berat untuk browser seluler**.
   - **Rencana skema `kerawanan_v2` padat (columnar/array):** pisahkan daftar koordinat sel statis sekali per berkas dan simpan tiap horizon sebagai array nilai ringkas (pembulatan 2–4 desimal, kode kelas `0/1/2/null`). Estimasi ukuran turun menjadi **`~1,2–2,0 MiB` mentah per pulau** dan **`~250–450 KiB` saat dikirim dengan `gzip` nginx** (`< 1 MB` per pulau di jaringan).
3. **Dampak pada dasbor (`web/`):**
   - Mengganti rendering ribuan persegi SVG DOM Leaflet (yang berat pada `3.300–4.300` sel/pulau) menjadi **Leaflet Canvas renderer (`L.canvas()`)** atau lapisan raster/GeoJSON per pulau.
   - Menambahkan pemilih cakupan pulau (`Sumatra` / `Kalimantan` / `Papua`) dan memuat hanya 1 berkas pulau aktif sesuai permintaan, dengan lapisan tetap **default mati** dan mempertahankan seluruh peringatan wajib non-probabilitas / non-resmi (BMKG & SiPongi+).
4. **Estimasi beban CPU/RAM server:**
   - Pemrosesan harian 11.484 sel × 18 hari (14 hari cache lokal + 4 hari prakiraan) = `~206.712` sel-hari -> estimasi waktu CPU **`< 20` detik** (total termasuk unduhan cuaca & FIRMS NRT 3 pulau **`< 3` menit/hari**), puncak RAM **`< 1,5 GiB`** (aman pada server `7,6 GiB` RAM bersama `nginx` ~9 MiB dan `upwind-terkini` ~828 MiB puncak di menit `:00–:07`).
