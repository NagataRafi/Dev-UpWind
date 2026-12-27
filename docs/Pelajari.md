# Panduan Belajar dan Referensi Sidang Proyek Upwind (`Pelajari.md`)

Panduan ini disusun sebagai referensi belajar komprehensif dan bahan pertahanan sidang untuk proyek **Upwind** (*Pemantau Asap Karhutla dan Titik Panas Hulu Asap*). Seluruh klaim tentang kode diverifikasi langsung dari berkas sumber di repositori ini; angka terukur dikutip dari keluaran JSON resmi atau dihitung langsung oleh program.

Label klaim yang digunakan di seluruh dokumen:
- **[Literatur]**: bersumber dari makalah, dokumentasi teknis resmi, atau standar operasional yang dapat ditautkan.
- **[Terukur]**: hasil pengukuran program, eksperimen, atau keluaran JSON resmi pada repositori.
- **[Asumsi]**: premis kerja yang masuk akal namun belum dibuktikan secara empiris dalam data proyek.
- **[Usulan desain]**: rancangan arsitektural dan spesifikasi rekayasa yang dipilih untuk sistem Upwind.

---

## Daftar Isi

- [1. Peta Folder dan Berkas Penting](#1-peta-folder-dan-berkas-penting)
- [2. Status Pekerjaan Proyek](#2-status-pekerjaan-proyek)
- [3. Bab A — Fundamental Citra dan Satelit](#3-bab-a--fundamental-citra-dan-satelit)
- [4. Bab B — Algoritma dan Pembelajaran Mendalam](#4-bab-b--algoritma-dan-pembelajaran-mendalam)
- [5. Bab C — Evaluasi dan Protokol Eksperimen](#5-bab-c--evaluasi-dan-protokol-eksperimen)
- [6. Bab D — Dasbor Web (`web/`)](#6-bab-d--dasbor-web-web)
- [7. Bab E — Fungsi Publik, API Eksternal, dan Kontrak Data](#7-bab-e--fungsi-publik-api-eksternal-dan-kontrak-data)
  - [E.3 Keluaran API: Format Nyata dan Hasil Pemantauan 24 Jam](#e3-keluaran-api-format-nyata-dan-hasil-pemantauan-24-jam)
  - [E.4 Kontrak Data `SmokeFrame` dan Entitas Terkait](#e4-kontrak-data-smokeframe-dan-entitas-terkait)
- [8. Bab F — Alur Masukan–Keluaran Ujung ke Ujung](#8-bab-f--alur-masukankeluaran-ujung-ke-ujung)
- [9. Bab G — Keterbatasan dan Hal yang Sengaja Belum Dikerjakan](#9-bab-g--keterbatasan-dan-hal-yang-sengaja-belum-dikerjakan)
- [10. Pelajaran Penting: Bahaya Normalisasi per Potongan](#10-pelajaran-penting-bahaya-normalisasi-per-potongan)
- [11. Rumus Abstrak Upwind (Bahan Belajar)](#11-rumus-abstrak-upwind-bahan-belajar)
- [12. Model dan Algoritma yang Direncanakan (Peta P3–P4 Penuh)](#12-model-dan-algoritma-yang-direncanakan-peta-p3p4-penuh)
- [13. Urutan Belajar yang Disarankan dan Soal Latihan](#13-urutan-belajar-yang-disarankan-dan-soal-latihan)
- [14. Daftar Hal yang Belum Diverifikasi atau Masih Terbuka](#14-daftar-hal-yang-belum-diverifikasi-atau-masih-terbuka)
- [15. Glosarium: Istilah Penting untuk Pemula Telekomunikasi](#15-glosarium-istilah-penting-untuk-pemula-telekomunikasi)

---

## 1. Peta Folder dan Berkas Penting

Seluruh pekerjaan resmi berada di repositori lokal `upwind_proj` (dan *worktree* terkait), sedangkan data mentah satelit berukuran besar disimpan di `DATA_ROOT` (bawaan `D:\upwind_data` di `pipeline/config.py`, dapat diubah lewat `.env`).

> [!WARNING]
> Folder Google Drive di `G:\My Drive\github\projects\Upwind` adalah **salinan cadangan lama**. Folder tersebut tidak boleh digunakan untuk kompilasi kode atau eksekusi *pipeline* karena perbedaan penanganan tautan simbolik (*symlink/junction*) pada Windows serta risiko konflik sinkronisasi. Seluruh pekerjaan resmi berada di repositori lokal utama (`upwind_proj`).

| Jalur Direktori | Fungsi Utama | Status |
| :--- | :--- | :---: |
| `pipeline/` | Pengunduhan data satelit & FIRMS, pembacaan biner HSD, kalibrasi radiometrik, pembuatan dataset `.npz`, perenderan adegan, inferensi & galeri dasbor. | **ADA** |
| `eval/` | Uji integritas *split*, validasi anotasi QGIS, kesepakatan A vs B, konsensus, registrasi affine, histogram kelas & Otsu, analisis Fase 1b/E4, sensitivitas rasterisasi R0/R1, ringkasan laporan. | **ADA** |
| `pilot/` | Kode pelatihan & evaluasi pilot U-Net ResNet18 Colab (`dataset.py`, `model.py`, `latih.py`, `metrik.py`, `fase1b.py`, `plot_kurva.py`, `statistik_domain.py`, pembuat notebook). | **ADA** |
| `model/` | Direktori target untuk model produksi multi-frame/SegFormer/baseline P3 penuh (saat ini pelatihan pilot berada di `pilot/`). | **KOSONG** |
| `api/` | Direktori cadangan layanan API dinamis bila diperlukan di luar berkas statis. | **KOSONG** |
| `web/` | Aplikasi web dasbor interaktif React 18 + TypeScript + Vite + Tailwind CSS + Leaflet. | **ADA** |
| `mock/` | Generator data contoh (`generate_mock_data.py`) untuk mode rancangan operasional (`is_mock: true`). | **ADA** |
| `docs/` | Dokumen arsitektur, kontrak data, protokol anotasi, desain *smoke-to-source*, diagram proses, kurva belajar, laporan hasil, dan panduan ini. | **ADA** |
| `data/` | Data contoh JSON/PNG untuk mode operasional (`is_mock: true`) dan data batas pantai Natural Earth. | **ADA** |
| `data_real/` | Keluaran pemrosesan frame Himawari-9 awal (`is_mock: false`). | **ADA** |
| `D:\upwind_data` *(di luar repo)* | Penyimpanan data mentah HSD, `dataset_p3a_fisik_v3`, `dataset_p3a_label_v1`, `dasbor_hasil`, `pilot_hasil`, `firms_cache`, `histogram_kelas`. | **ADA** |

### Tabel Berkas Kunci dan Status Ketersediaannya

| Jalur Berkas | Fungsi Teknis | Status |
| :--- | :--- | :---: |
| `pipeline/config.py` | Membaca konfigurasi `.env` dan menyediakan `get_data_dir()` (`UPWIND_DATA_DIR` > `UPWIND_DATA_ROOT` > `DATA_ROOT` > `D:\upwind_data`) serta `DATA_ROOT` secara terpusat tanpa membocorkan kunci rahasia. | **ADA** |
| `pipeline/hsd_header.py` | Mengurai struktur biner blok header Himawari Standard Data (HSD) sesuai panduan teknis resmi JMA. **[Literatur]** | **ADA** |
| `pipeline/olah_himawari_fm1.py` | Kalibrasi reflektansi optik, konversi suhu kecerahan (TB) radiasi termal Planck, dan transformasi koordinat piksel. | **ADA** |
| `pipeline/kotak_fm1.py` | Memotong citra wilayah geografis Riau dan Kalimantan Tengah serta menambahkan kisi koordinat dan batas pantai 10 m. | **ADA** |
| `pipeline/pembuat_dataset.py` | Memproses data mentah menjadi tumpukan 15 kanal temporal grid 1 km dan memotongnya menjadi petak 256×256 (`.npz`). | **ADA** |
| `pipeline/pipeline_h9.py` | Eksekusi otomatis Komponen A (unduh segmen AWS S3) dan Komponen B (pengolahan frame terkini Himawari-9). | **ADA** |
| `pipeline/render_adegan.py` | Merender komposit RGB visual untuk 8 adegan pilot ke direktori `docs/adegan/` untuk verifikasi pengguna. | **ADA** |
| `pipeline/siapkan_anotasi.py` | Menghasilkan GeoTIFF 4-band georeferensi dan template GeoJSON untuk keperluan digitasi poligon asap di QGIS. | **ADA** |
| `pipeline/unduh_himawari_fm1.py` | Skrip pengunduh berkas uji kelayakan asap FM-1 dari repositori AWS Open Data. | **ADA** |
| `pipeline/unduh_hotspot_firms.py` | Mengunduh data titik panas sensor VIIRS dari NASA FIRMS API dan memetakan ke skema kontrak data Upwind. | **ADA** |
| `pipeline/unduh_pilot_8_adegan.py` | Mengunduh 135 berkas data Himawari-8 & Himawari-9 untuk 8 adegan pilot dengan multithreading dan resume unduhan. | **ADA** |
| `pipeline/smoke_to_source.py` | Modul inti murni pemeringkatan titik panas hulu asap eksperimental (WGS84 Vincenty, tepi hulu, filter waktu/sudut/jarak, skor terkunci) beserta studi kasus kualitatif G2 (`eval/studi_kasus_hulu.py`). | **ADA** |
| `pipeline/jalankan_terkini.py` | Rantai satu-kali eksperimental kondisi terkini (Himawari-9 S3 terbaru, Otsu B01, FIRMS NRT, Open-Meteo Forecast → JSON dasbor lokal di luar Git; panduan di `docs/PANDUAN_TERKINI.md`). | **ADA** |
| `pipeline/kerawanan.py` | Modul inti Indeks Kerawanan Api eksperimental berbasis aturan (tanpa *deep learning*): pemuat konfigurasi tunggal `config/kerawanan.json`, anti-kebocoran tanggal, pengambil CDS ERA5 / Open-Meteo / FIRMS ber-cache, normalisasi `p01`–`p99`, dan pembangun JSON `kerawanan_v1`. | **ADA** |
| `pipeline/jalankan_kerawanan.py` | CLI satu-kali Indeks Kerawanan Api (`--wilayah riau|kalteng --out`) untuk horizon hari ini s.d. +3 hari (tanpa cron). | **ADA** |
| `eval/backtest_kerawanan.py` | Evaluasi *backtest* dan kalibrasi awal Indeks Kerawanan Api (`unduh-awal`, `cek-cds-vs-om`, `cek-bias-2022`, `fit-awal`, `unduh-uji`, `uji`) dengan kunci protokol SHA-256. | **ADA** |
| `eval/test_split_integrity.py` | Menguji aturan bahwa pembagian set latih dan set uji wajib dipisah per kejadian ($\le 3$ hari) untuk mencegah kebocoran data. | **ADA** |
| `eval/uji_dataset_p3a.py` | Memvalidasi dimensi tumpukan fitur (15, 256, 256), tipe data `float32`, dan statistik awan pada dataset P3a. | **ADA** |
| `pilot/latih.py`, `pilot/model.py`, `pilot/dataset.py` | Pelatihan & evaluasi pilot U-Net ResNet18 3-kanal RGB (Skenario A/B/C, 3 fold LOEO × 3 seed). | **ADA** |
| `model/baseline_threshold.py` | Model acuan dasar (B1) berbasis aturan ambang logika spektral per piksel (Otsu sudah ada di `eval/histogram_kelas.py`). | **BELUM ADA** |
| `model/baseline_rf.py` | Model acuan dasar (B2) Random Forest per piksel menggunakan nilai 15 kanal fitur. | **BELUM ADA** |
| `model/unet_single.py` | Model segmentasi deep learning U-Net satu bingkai waktu ($t_0$) produksi di `model/`. | **BELUM ADA** |
| `model/unet_multi.py` | Model segmentasi deep learning U-Net multi-bingkai temporal (15 kanal masukan $t_0, t_{-10}, t_{-30}, t_{-40}$). | **BELUM ADA** |
| `model/segformer.py` | Model segmentasi Vision Transformer kecil sebagai pembanding terhadap U-Net. | **BELUM ADA** |
| `mock/generate_mock_data.py` | Generator data simulasi JSON dan PNG mask sesuai spesifikasi kontrak data untuk skenario normal, stale, dan malam. | **ADA** |
| `docs/KONTRAK_DATA.md` | Spesifikasi formal kontrak data antarmuka antara lapisan pengolahan/model dengan lapisan web. | **ADA** |
| `docs/PROTOKOL_ANOTASI.md` | Panduan standar operasional anotasi poligon asap di QGIS dan aturan kesepakatan dua penganotasi. | **ADA** |
| `docs/RINGKASAN_AKHIR.md` | Ringkasan akhir ringkas untuk dosen pembimbing (tujuan, capaian berbukti, hasil apa adanya, keterbatasan, pekerjaan lanjutan, cara menjalankan). | **ADA** |
| `docs/KETERBATASAN_DAN_ETIKA.md` | Kewajiban verifikasi manusia, batasan non-operasional, peringatan bukan atribusi kausal, atribusi pihak ketiga, dan kontak issue. | **ADA** |
| `docs/PANDUAN_TERKINI.md` | Panduan eksekusi satu-kali `pipeline/jalankan_terkini.py`, pengaturan `FIRMS_MAP_KEY` aman, dan contoh crontab tidak aktif. | **ADA** |
| `docs/CATATAN_RILIS_v1.0.0.md` | Catatan rilis `v1.0.0` (rilis akademik eksperimental, apa yang disertakan/tidak, keterbatasan utama, dan lisensi). | **ADA** |
| `docs/CATATAN_RILIS_v1.0.1.md` | Catatan rilis `v1.0.1` (pemisahan `requirements-terkini.txt`, skip tes tanpa data lokal, peringatan sebaran topeng, kejelasan label & tampilan HP). | **ADA** |
| `docs/CATATAN_RILIS_v1.0.2.md` | Catatan rilis `v1.0.2` (dasbor ringkas `Collapsible` semua mode, galat ramah HTML, penonaktifan tab tanpa data & perbaikan rute awal). | **ADA** |
| `docs/laporan/2026-12-18_aset-statis-dasbor.md` | Audit berkas statis per mode (`model`, `mock`, `hulu`), status Git, ukuran terukur, dan penelusuran cacat rute awal `/`. | **ADA** |
| `docs/laporan/2026-12-18_sebaran-topeng.md` | Pengukuran jarak geodesik sentroid–tepi hulu vs `d_maks` untuk dua studi kasus G2 v3 (`143 km > 120 km` dan `122 km > 56 km`). | **ADA** |
| `requirements-terkini.txt` | Daftar dependensi minimal untuk menjalankan `pipeline/jalankan_terkini.py` pada server produksi (tanpa `torch`). | **ADA** |
| `CITATION.cff` | Metadata sitasi resmi CFF `1.2.0` untuk repositori perangkat lunak Upwind (`v1.0.2`). | **ADA** |

---

## 2. Status Pekerjaan Proyek

Ringkasan capaian terverifikasi dari `Changelog.md`, `docs/DIAGRAM_PROSES.md`, dan `docs/laporan/2026-11-22_ringkasan-fase1-1b.md`:

- **P0 (Fondasi):** Dokumen `Tujuan.md`, `ARSITEKTUR.md`, `PRD.md`, `Agents.md`, `docs/KONTRAK_DATA.md`, dan `THIRD_PARTY_NOTICES.md` terkunci.
- **P1 (Dasbor Mock):** Antarmuka web responsif dengan generator data contoh (`mock/generate_mock_data.py`) untuk skenario normal, data basi, dan malam hari.
- **P2 (Pipeline Data Asli):** Pembacaan biner HSD (`pipeline/hsd_header.py`), kalibrasi radiometrik (`pipeline/olah_himawari_fm1.py`), pengunduhan 8 adegan pilot (`pipeline/unduh_pilot_8_adegan.py`), pembuatan dataset fisik murni 15 kanal `dataset_p3a_fisik_v3` (`pipeline/pembuat_dataset.py`), dan verifikasi NASA FIRMS (`pipeline/unduh_hotspot_firms.py`).
- **P3a–P3b (Anotasi, Konsensus, & Registrasi):** Anotasi A dan B pada 3 adegan Kalimantan Tengah, pengukuran kesepakatan (`eval/kesepakatan.py`), label konsensus 4-kelas (`eval/konsensus.py`), registrasi affine (`eval/registrasi_label.py`), histogram & baseline Otsu (`eval/histogram_kelas.py`), serta analisis sensitivitas rasterisasi R0 vs R1 (`eval/analisis_rasterisasi.py`). Label pilot dikunci via reviu independen G2.
- **Pilot Fase 1 & Fase 1b (`pilot/`):** Pelatihan dan evaluasi U-Net ResNet18 (`encoder_weights=None`) pada 3 lipatan LOEO × 3 seed (Skenario A, B, C), eksperimen eksploratori E0–E4 (`pilot/fase1b.py`), serta pencatatan & visualisasi kurva belajar (`pilot/plot_kurva.py`, `docs/KURVA_BELAJAR.md`).
- **P4 (Inti Smoke-to-Source, Studi Kasus & Sensitivitas):** Spesifikasi teknis di `docs/DESAIN_TITIK_PANAS_HULU.md` dilengkapi modul inti murni `pipeline/smoke_to_source.py`, 7 uji *offline* `eval/test_smoke_to_source.py`, studi kasus kualitatif 2 adegan G2 v3 (`eval/studi_kasus_hulu.py`, `docs/laporan/2026-12-16_studi-kasus-hulu.md`), serta analisis sensitivitas parameter & angin lemah (`eval/sensitivitas_hulu.py`, `docs/laporan/2026-12-16_sensitivitas-hulu.md`); evaluasi kuantitatif berbasis *burn scars* `eval/eval_hulu_asap.py` belum dikerjakan.
- **P5 (Dasbor Web & Rantai Terkini Eksperimental):** Dasbor mode `?mode=model` (`web/src/`) menampilkan 18 run model pilot (`pipeline/inferensi_hasil_dasbor.py`) dan Galeri Anotasi & Prediksi (`pipeline/galeri_hasil_dasbor.py`) tanpa CDN eksternal; mode `?mode=hulu` menampilkan studi kasus G2 v3 serta hasil satu-kali eksperimental `?mode=hulu&sumber=terkini` (`pipeline/jalankan_terkini.py`, `docs/PANDUAN_TERKINI.md`). Dokumen penutup tersedia di `docs/RINGKASAN_AKHIR.md` dan `docs/KETERBATASAN_DAN_ETIKA.md`.

---

## 3. Bab A — Fundamental Citra dan Satelit

### A.1 Piksel, Kanal, Reflektansi vs Suhu Kecerahan
- **Piksel dan Kanal:** Citra satelit direpresentasikan sebagai larik numerik 3 dimensi $(C, H, W)$, di mana $H$ dan $W$ adalah jumlah baris dan kolom piksel spasial, sedangkan $C$ adalah jumlah kanal (*band*) spektral. Pada `pipeline/pembuat_dataset.py`, setiap berkas `.npz` menyimpan tensor `features` bertipe `float32` berukuran $(15, 256, 256)$ yang menggabungkan kanal optik dan kanal inframerah termal lintas waktu.
- **Reflektansi (Albedo) pada Kanal Optik (B01–B04):** Mengukur fraksi radiasi matahari yang dipantulkan bumi kembali ke sensor (tak berdimensi, umumnya $[0, 1]$). Di `pipeline/olah_himawari_fm1.py` (`baca_hsd`) dan `pipeline/pembuat_dataset.py`, nilai hitungan digital (*digital count*) diubah menggunakan koefisien kalibrasi blok header HSD:

$$
\rho = c' \cdot (\text{Count} \cdot g + o)
$$

  dengan $\text{Count}$ adalah hitungan digital piksel, $g$ adalah `gain_count2rad_conversion`, $o$ adalah `offset_count2rad_conversion`, dan $c'$ adalah koefisien konversi radiansi ke albedo (`coeff_rad2albedo`) dari blok `VISCAL` di `pipeline/hsd_header.py`. **[Literatur]**
  > *Koreksi atas dokumen versi sebelumnya:* Dataset `dataset_p3a_fisik_v3` menyimpan nilai **albedo fisik murni** tanpa peregangan persentil `selip`. Fungsi `selip` (peregangan 2%–98%) di `pipeline/olah_himawari_fm1.py` hanya dipakai saat merender gambar RGB visual.
- **Suhu Kecerahan (*Brightness Temperature* / TB) pada Kanal Termal (B07, B13):** Mengukur suhu ekuivalen benda hitam yang memancarkan radiansi spektral $L_\lambda$ pada panjang gelombang pusat $\lambda$ menggunakan inversi hukum Planck (`tb_ir` di `pipeline/olah_himawari_fm1.py`): **[Literatur]**

$$
T_B = \frac{h \cdot c}{k \cdot \lambda \cdot \ln\left(\frac{2 h c^2}{\lambda^5 L_\lambda} + 1\right)}
$$

  dengan $h = 6{,}62607015 \times 10^{-34}\ \text{J}\cdot\text{s}$, $c = 2{,}99792458 \times 10^8\ \text{m/s}$, $k = 1{,}380649 \times 10^{-23}\ \text{J/K}$.
  - *Contoh angka terhitung program:* Untuk kanal B13 ($\lambda = 10{,}4\ \mu\text{m} = 10{,}4 \times 10^{-6}\ \text{m}$) dengan radiansi $L_\lambda = 8{,}0\ \text{W}/(\text{m}^2\cdot\text{sr}\cdot\mu\text{m}) = 8{,}0 \times 10^6\ \text{W}/(\text{m}^3\cdot\text{sr})$, diperoleh $T_B = 287{,}31\ \text{K}$ ($14{,}16^\circ\text{C}$). **[Terukur]**

### A.2 Himawari-8/9 AHI dan Jeda JMA 02:40 UTC
Instrumen *Advanced Himawari Imager* (AHI) pada satelit geostasioner Himawari-8 (arsip 2019) dan Himawari-9 (operasional 2026) memindai penuh cakram bumi setiap 10 menit. **[Literatur]** Kanal yang dipakai pada `pipeline/pembuat_dataset.py` dan `pipeline/render_adegan.py`:

| Band | Panjang Gelombang Pusat | Jenis | Resolusi Asli AHI | Peran di Upwind |
| :---: | :---: | :--- | :---: | :--- |
| **B01** | $0{,}47\ \mu\text{m}$ | Tampak (Biru) | 1 km (`R10`) | Hamburan asap halus & komposit RGB; baseline Otsu B01. |
| **B02** | $0{,}51\ \mu\text{m}$ | Tampak (Hijau) | 1 km (`R10`) | Komposit RGB (*true color* pendekatan). |
| **B03** | $0{,}64\ \mu\text{m}$ | Tampak (Merah) | 0,5 km (`R05`, H9) / 1–2 km (`R10`/`R20`, H8) | Komposit RGB, konteks temporal $t_{-10}, t_{-30}, t_{-40}$, baseline Otsu B03. |
| **B04** | $0{,}86\ \mu\text{m}$ | Inframerah Dekat (NIR) | 1 km (`R10`) | Membedakan vegetasi, air, dan asap; konteks temporal. |
| **B07** | $3{,}9\ \mu\text{m}$ | Inframerah Gelombang Pendek (SWIR) | 2 km (`R20`) | Sensitif titik api/panas ekstrem (siang hari tercampur pantulan surya). |
| **B13** | $10{,}4\ \mu\text{m}$ | Inframerah Termal (TIR) | 2 km (`R20`) | Topeng awan dingin ($T_{B13} < 265\ \text{K}$) & konteks temporal. |

- **Jeda *Housekeeping* JMA 02:40 UTC:** Setiap hari pada pukul `02:40 UTC` (09:40 WIB), JMA menjalankan kalibrasi/perawatan instrumen rutin sehingga segmen pemindaian bumi pada slot waktu tersebut tidak tersedia (`HTTP 404` pada uji unduhan `docs/laporan/seleksi_adegan_baru.md` dan dicatat di `pipeline/unduh_pilot_8_adegan.py`). Karena itu, `pipeline/pembuat_dataset.py` menyusun 15 kanal menggunakan 4 waktu pengamatan yang menghindari slot `02:40 UTC` (pada adegan `03:00 UTC`, slot $t_{-20}$ jatuh tepat di `02:40 UTC`), yaitu:
  - $t_0$ (6 kanal): B01, B02, B03, B04, B07, B13
  - $t_{-10}, t_{-30}, t_{-40}$ (masing-masing 3 kanal): B03, B04, B13. **[Usulan desain]**

### A.3 Grid 0,01 Derajat, Resampling, dan Patch 256×256
- **Grid Bersama $0{,}01^\circ$:** Didefinisikan di `KOTAK_GRID` (`pipeline/pembuat_dataset.py`):
  - **Kalimantan Tengah (`kalteng`):** batas $(\text{latN}=-0{,}2,\ \text{latS}=-4{,}8,\ \text{lonW}=109{,}8,\ \text{lonE}=116{,}2)$, ukuran grid $(460, 640)$ piksel.
  - **Riau (`riau`):** batas $(\text{latN}=2{,}4,\ \text{latS}=-2{,}6,\ \text{lonW}=97{,}5,\ \text{lonE}=106{,}5)$, ukuran grid $(500, 900)$ piksel.
  - Pada ekuator, $0{,}01^\circ \approx 1{,}11\ \text{km}$ ($\text{luas piksel} \approx 1{,}11 \times 1{,}11 \times \cos(\text{lat})\ \text{km}^2$).
- **Resampling ke Grid 1 km:** Kanal 2 km (`R20`) dan 1 km (`R10`) diinterpolasi dengan `Image.BILINEAR`, sedangkan kanal 0,5 km (`R05`, B03 Himawari-9) diperkecil dengan `Image.BOX` (*area-averaging*) agar energi pantulan tetap terjaga tanpa aliasing (`pipeline/pembuat_dataset.py` baris 282–285). **[Usulan desain]**
- **Asimetri Perlakuan B03 Himawari-8 vs Himawari-9:**
  - Pada **Himawari-9 (2026)**, seluruh bingkai B03 diambil dari `R05` (0,5 km) dan di-*downsample* ke 1 km dengan `Image.BOX`.
  - Pada **Himawari-8 (2019)**, bingkai konteks historis ($t_{-10}, t_{-30}, t_{-40}$) diunduh dalam resolusi kasar `R20` (2 km) dan di-*upsample* ke 1 km dengan `Image.BILINEAR`, sedangkan bingkai utama ($t_0$) diambil dari `R10` (1 km) atau `R20` (2 km).
  - *Risiko ketidaksetaraan:* Fitur riwayat temporal B03 pada H8 lebih kabur (*blurry*) dibanding H9 yang tajam; `pipeline/pembuat_dataset.py` baris 273–280 menyediakan opsi `b03_efektif="r20_ekuivalen"` untuk menyamakan resolusi efektif ke 2 km bila diperlukan.
- **Patch $256 \times 256$ Sistem *Overlap* (Tanpa Padding):**
  - Kalteng $(460 \times 640)$ diiris menjadi $2 \times 3 = 6$ patch (`SLICES_KALTENG` di `pilot/dataset.py` dan `pipeline/pembuat_dataset.py`) dengan *overlap* 52 piksel vertikal dan 64 piksel horizontal.
  - Riau $(500 \times 900)$ diiris menjadi $2 \times 4 = 8$ patch dengan *overlap* 12 piksel vertikal dan 40–42 piksel horizontal.
  - Seluruh piksel pada setiap patch adalah koordinat bumi valid tanpa *zero-padding*.

### A.4 Komposit RGB dan Koreksi Gamma / `max_ref`
Pada `pilot/dataset.py::render_himawari_rgb(features, max_ref=0.75, gamma=1.2)`, tiga kanal optik fisik (indeks `2` = B03 Merah, `1` = B02 Hijau, `0` = B01 Biru) dipetakan ke $[0, 1]$ secara tetap (bukan min-max per patch):

$$
\text{RGB}_c = \mathrm{clip}\left(\frac{x_c}{\text{max\_ref}},\ 0,\ 1\right)^{1 / \gamma}
$$

dengan $\text{max\_ref} = 0{,}75$ dan $\gamma = 1{,}2$. **[Usulan desain]**
- *Contoh angka terhitung program:* Untuk piksel dengan albedo $x_c = 0{,}30$, diperoleh $\mathrm{clip}(0{,}30 / 0{,}75, 0, 1)^{1/1{,}2} = 0{,}40^{0{,}8333} = 0{,}4660$. **[Terukur]**

### A.5 Registrasi Affine
Citra `rgb.png` lama yang dianotasi di QGIS ($P$) memiliki sedikit perbedaan skala dan geseran terhadap grid render baru ($N$) akibat perubahan cara proyeksi/krop. Di `eval/registrasi_label.py::estimasi_transformasi_P_ke_N`, hubungan koordinat dimodelkan dengan transformasi affine 4-parameter:

$$
c_P = s_x \cdot c_N + t_x, \qquad r_P = s_y \cdot r_N + t_y
$$

Parameter dicari dengan *Normalized Cross-Correlation* (NCC) sub-piksel pada jendela fitur dan dievaluasi dengan korelasi Pearson global ($\rho$ naik dari $0{,}62$–$0{,}90$ pada translasi saja menjadi $0{,}993$–$0{,}998$ setelah affine). Label di-*warp* dengan interpolasi *nearest neighbor* (`warp_affine_nearest`) dan pembulatan `np.round`.
- *Contoh angka terhitung program:* Dengan $s_x=0{,}980, t_x=0{,}95, s_y=1{,}022, t_y=1{,}83$ pada $(r_N, c_N) = (448, 100)$:
  $r_P = \mathrm{round}(1{,}022 \times 448 + 1{,}83) = \mathrm{round}(459{,}686) = 460$ (keluar dari indeks baris $[0, 459]$ sehingga menjadi baris luar bingkai), dan $c_P = \mathrm{round}(0{,}980 \times 100 + 0{,}95) = 99$. **[Terukur]**

### A.6 Geolokasi dan Sudut Zenit Surya (SZA)
- **Geolokasi Geostasioner Lama (`potong_lalo`):** `pipeline/olah_himawari_fm1.py` menyediakan `buat_px` dan `inv_px` serta `potong_lalo` (baris 283–345) yang memotong persegi dalam koordinat baris–kolom native dengan menjangkarkan baris pada `int(info["coff"])` (meridian sub-satelit $140{,}7^\circ\text{ BT}$) dan kolom pada `int(info["loff"])` (ekuator $0^\circ$), lalu meregangkannya tanpa rektifikasi per piksel. Akibatnya muncul pergeseran sistematis $\Delta y \approx -9\text{ s.d. }-10$ px ($\approx 10\text{ km}$) di Kalteng dan $\Delta x \approx -18$ px ($\approx 20\text{ km}$) di Riau. `pipeline/penjaga_kotak.py` (`latlon_dari_header`, `penjaga_kotak`) memverifikasi sudut kotak tersebut.
- **Sudut Zenit Surya (SZA):** `pipeline/pembuat_dataset.py::hitung_sudut_zenit_surya(dt_utc, lat, lon)` menghitung SZA berbasis algoritma NOAA/Spencer (1971). Kondisi siang hari (`daylight`) ditetapkan benar apabila $\text{SZA} < 85^\circ$. **[Literatur]**

### A.7 Navigasi & Rektifikasi Geostasioner CGMS/JMA (`pipeline/navigasi_ahi.py`)
Untuk menghilangkan distorsi kurvilinear proyeksi geostasioner, setiap pusat piksel grid $0{,}01^\circ$ dipetakan langsung ke koordinat native $(c, l)$ menggunakan persamaan *Normalized Geostationary Projection* dari **JMA Himawari Standard Data User's Guide (v1.3, 3 Juli 2017, Section 3, hlm. 5)** (`https://www.data.jma.go.jp/mscweb/en/himawari89/space_segment/hsd_sample/HS_D_users_guide_en_v13.pdf`, `HTTP 200`: *"For Himawari Standard Data, Normalized Geostationary Projection is adopted as defined in 'LRIT/HRIT Global Specification' Section 4.4"*) dan **CGMS LRIT/HRIT Global Specification (Issue 2.8, 30 Oktober 2013, `CGMS/DOC/12/0017`, Section 4.4.3.2, hlm. 26–28)** (`https://cgms-info.org/wp-content/uploads/2021/10/cgms-lrit-hrit-global-specification-(v2-8-of-30-oct-2013).pdf`, `HTTP 200`: *"The projection name string shall be specified as `GEOS (<sub_lon>)`... The World Geodetic System 1984 (WGS84) is used to define the values of the elements used in the projection"*): **[Literatur]**
- **Parameter header HSD (`PROJ` Block 3):** `sub_lon` ($\lambda_{\text{sub}} = 140{,}7^\circ$), `COFF`, `LOFF`, `CFAC`, `LFAC`, jari-jari ekuator $r_{\text{eq}}$ (`a`), jari-jari kutub $r_{\text{pol}}$ (`b`), dan jarak satelit dari pusat bumi $R_s$ (`dist_center`).
- **Rumus Geodetik $(\phi, \lambda) \to (c, l)$ (`latlon_ke_col_line`):**

$$
\phi_g = \arctan\!\left(\frac{r_{\text{pol}}^2}{r_{\text{eq}}^2}\tan\phi\right), \quad r_e = \frac{r_{\text{pol}}}{\sqrt{1 - e^2\cos^2\phi_g}}, \quad \Delta\lambda = \lambda - \lambda_{\text{sub}}
$$

$$
r_1 = R_s - r_e\cos\phi_g\cos\Delta\lambda, \quad r_2 = -r_e\cos\phi_g\sin\Delta\lambda, \quad r_3 = r_e\sin\phi_g
$$

$$
x_{\text{deg}} = \mathrm{deg}\!\left(\arctan2(-r_2, r_1)\right), \quad y_{\text{deg}} = \mathrm{deg}\!\left(\arcsin\frac{-r_3}{\sqrt{r_1^2+r_2^2+r_3^2}}\right)
$$

$$
c_0 = (\text{COFF} - 1) + \frac{x_{\text{deg}}\cdot\text{CFAC}}{2^{16}}, \qquad l_0 = (\text{LOFF} - 1) + \frac{y_{\text{deg}}\cdot\text{LFAC}}{2^{16}} - \text{line}_0
$$

- **Hasil Terukur Korelasi Silang Gradien B04 vs `garis_pantai.png` ($T_{B13} \ge 280\ \text{K}$, rentang $\pm 25\text{ px}$):** **[Terukur]**

| Adegan | Sebelum (`dx, dy` px) | Sesudah (`dx, dy` px) | $r_{\text{peak}}$ (2nd, selisih) |
| :--- | :---: | :---: | :---: |
| `asap_2019-09-05` | `-3, -9` | `-2, 0` | `0,3691` (`0,3032`, `+17,9%`) |
| `asap_2019-09-14` | `-3, -9` | `-1, 0` | `0,3253` (`0,2622`, `+19,4%`) |
| `terkini_2026-10-23` | `-1, -10` | `-1, -1` | `0,1119` (`0,0947`, `+15,4%`) |
| `kalteng_2023-10-02` | `-2, -9` | `-1, 0` | `0,1822` (`0,1437`, `+21,1%`) |
| `kalteng_2019-09-24` | `-2, -9` | `-2, 0` | `0,0939` (`0,0813`, `+13,5%`) |
| `kalteng_2019-10-18` | `+25, -11` | `+25, -1` (landmark pantai: `-1, 0`) | `0,0517` / landmark `0,1114` (`+9,3%`, berawan) |
| `riau_2019-08-12` | `-18, -1` | `-1, +1` | `0,2362` (`0,2023`, `+14,4%`) |
| `asap_2019-09-12` | `-3, -9` | `-1, 0` | `0,2746` (`0,2177`, `+20,7%`) |

---

## 4. Bab B — Algoritma dan Pembelajaran Mendalam

### B.0 Arsitektur U-Net (Penjelasan Didaktik)

#### 1. Konsep Encoder–Decoder dan *Skip Connection*
Bayangkan Anda ingin menandai setiap piksel asap pada foto satelit berukuran $256 \times 256$:
- **Encoder (Jalur Turun / Konteks):** Memperkecil ukuran gambar secara bertahap ($256 \to 128 \to 64 \to 32 \to 16 \to 8$) sambil memperbanyak jumlah kanal fitur ($3 \to 64 \to 128 \to 256 \to 512$). Tujuannya agar jaringan saraf memahami **konteks global** ("apakah gumpalan ini berbentuk kepulan asap karhutla yang luas atau sekadar derau lokal?").
- **Decoder (Jalur Naik / Lokalisasi):** Memperbesar kembali peta fitur dari $8 \times 8$ hingga kembali $256 \times 256$ agar model bisa menentukan **letak piksel per piksel** batas asap.
- ***Skip Connection* (Sambungan Pintas):** Jika *decoder* hanya mengandalkan fitur $8 \times 8$ yang sangat terkompresi, tepi batas asap akan menjadi kabur. *Skip connection* menyambungkan langsung peta fitur beresolusi tinggi dari *encoder* ke tahap *decoder* yang seukuran (*concatenation*), sehingga informasi detail tepi tetap terjaga. **[Literatur: Ronneberger et al., 2015]**

```mermaid
flowchart TB
  IN["Masukan: 1x3x256x256"] --> STEM["Encoder Stem: conv1+bn1+relu<br/>1x64x128x128"]
  STEM --> S1["Stage 1: maxpool + layer1<br/>1x64x64x64"]
  S1 --> S2["Stage 2: layer2<br/>1x128x32x32"]
  S2 --> S3["Stage 3: layer3<br/>1x256x16x16"]
  S3 --> S4["Stage 4 / Bottleneck: layer4<br/>1x512x8x8"]

  S4 --> D0["Decoder Block 0<br/>1x256x16x16"]
  S3 -. "Skip" .-> D0
  D0 --> D1["Decoder Block 1<br/>1x128x32x32"]
  S2 -. "Skip" .-> D1
  D1 --> D2["Decoder Block 2<br/>1x64x64x64"]
  S1 -. "Skip" .-> D2
  D2 --> D3["Decoder Block 3<br/>1x32x128x128"]
  STEM -. "Skip" .-> D3
  D3 --> D4["Decoder Block 4 (tanpa skip)<br/>1x16x256x256"]
  D4 --> HEAD["Segmentation Head (Conv2d 3x3)<br/>1x1x256x256"]
```

#### 2. Ukuran Tensor per Tahap dan Jumlah Parameter Nyata (`pilot/model.py`)
Seluruh angka di bawah dihasilkan langsung menggunakan *forward hook* dan `sum(p.numel())` pada model `smp.Unet(encoder_name="resnet18", encoder_weights=None, in_channels=3, classes=1)` dari `pilot/model.py::get_unet_model` melalui skrip reprodusibel `pilot/cetak_tabel_unet.py` (`python -m pilot.cetak_tabel_unet`): **[Terukur]**

| Tahap Jaringan | Lapisan / Operasi | Bentuk Tensor Keluaran | Keterangan |
| :--- | :--- | :---: | :--- |
| **Masukan** | Citra RGB ternormalisasi | `(1, 3, 256, 256)` | Batch=1, 3 kanal, $256 \times 256$ |
| **Encoder Stem** | `conv1 (7×7, stride 2) + bn1 + relu` | `(1, 64, 128, 128)` | Resolusi turun $\frac{1}{2}$; jadi *skip* ke Decoder Block 3 |
| **Encoder Stage 1** | `maxpool (stride 2) + layer1` (2× `BasicBlock`) | `(1, 64, 64, 64)` | Resolusi $\frac{1}{4}$; jadi *skip* ke Decoder Block 2 |
| **Encoder Stage 2** | `layer2` (2× `BasicBlock`, stride 2) | `(1, 128, 32, 32)` | Resolusi $\frac{1}{8}$; jadi *skip* ke Decoder Block 1 |
| **Encoder Stage 3** | `layer3` (2× `BasicBlock`, stride 2) | `(1, 256, 16, 16)` | Resolusi $\frac{1}{16}$; jadi *skip* ke Decoder Block 0 |
| **Encoder Stage 4** | `layer4` (2× `BasicBlock`, stride 2) | `(1, 512, 8, 8)` | *Bottleneck* (resolusi $\frac{1}{32}$) |
| **Decoder Block 0** | *Upsample* 2× + *skip* Stage 3 + 2× `Conv3×3` | `(1, 256, 16, 16)` | Menggabung konteks 512 ch & detail 256 ch |
| **Decoder Block 1** | *Upsample* 2× + *skip* Stage 2 + 2× `Conv3×3` | `(1, 128, 32, 32)` | Resolusi kembali $\frac{1}{8}$ |
| **Decoder Block 2** | *Upsample* 2× + *skip* Stage 1 + 2× `Conv3×3` | `(1, 64, 64, 64)` | Resolusi kembali $\frac{1}{4}$ |
| **Decoder Block 3** | *Upsample* 2× + *skip* Stem + 2× `Conv3×3` | `(1, 32, 128, 128)` | Resolusi kembali $\frac{1}{2}$ |
| **Decoder Block 4** | *Upsample* 2× (tanpa *skip*) + 2× `Conv3×3` | `(1, 16, 256, 256)` | Kembali ke resolusi penuh $256 \times 256$ |
| **Segmentation Head** | `Conv2d(16, 1, kernel_size=3, padding=1)` | `(1, 1, 256, 256)` | Logit biner per piksel (145 parameter) |

- **Rincian Jumlah Parameter (`in_channels=3`):** **[Terukur]**
  - **Encoder (`resnet18`):** `11.176.512`
  - **Decoder (`UnetDecoder`):** `3.151.552`
  - **Segmentation Head (`Conv2d 3×3`, `16→1`):** `145` (catatan: pada *fallback* lokal `SimpleUNet`, kepala keluarannya memakai `Conv2d 1×1`)
  - **Total Parameter:** **`14.328.209`**

#### 3. Isi Satu Blok ResNet18 (`BasicBlock`) dan Peran Batch Normalization
Inspeksi langsung `encoder.layer1[0]` menghasilkan struktur berikut:
```text
BasicBlock(
  (conv1): Conv2d(64, 64, kernel_size=(3, 3), stride=(1, 1), padding=(1, 1), bias=False)
  (bn1): BatchNorm2d(64, eps=1e-05, momentum=0.1, affine=True, track_running_stats=True)
  (relu): ReLU(inplace=True)
  (conv2): Conv2d(64, 64, kernel_size=(3, 3), stride=(1, 1), padding=(1, 1), bias=False)
  (bn2): BatchNorm2d(64, eps=1e-05, momentum=0.1, affine=True, track_running_stats=True)
)
```
Di dalamnya juga terdapat jalur pintas residual ($y = F(x) + x$) agar gradien tidak menghilang saat pelatihan. **[Literatur: He et al., 2016]**
- **Peran Batch Normalization (`bn1`, `bn2`):** Menormalkan keluaran konvolusi per kanal menggunakan rata-rata dan variansi *mini-batch* saat latihan (`track_running_stats=True`), lalu memakai `running_mean` dan `running_var` saat inferensi (`eval()`). **[Literatur: Ioffe & Szegedy, 2015]** Karena itu `bias=False` pada `Conv2d` sebelum BN. Pada proyek ini, penyangga statistik BN terbukti sangat sensitif terhadap pergeseran distribusi antar-sensor GOES-16 vs Himawari-8/9 (lihat temuan E2–E3 di Bab B.5).

#### 4. Dampak Mengubah Masukan ke 15 Kanal dan Alasan `encoder_weights=None`
- **Jika `in_channels` diubah dari `3` menjadi `15`:** Hanya lapisan konvolusi paling pertama (`encoder.conv1.weight`) yang berubah bentuk dari `(64, 3, 7, 7)` (`9.408` parameter) menjadi `(64, 15, 7, 7)` (`47.040` parameter). Seluruh *decoder* (`3.151.552`) dan *head* (`145`) tetap sama persis, sehingga total parameter bertambah tepat `+37.632` menjadi `14.365.841` parameter. **[Terukur]**
- **Mengapa `encoder_weights=None`:** Seperti didokumentasikan pada `pilot/model.py` baris 86–88, bobot ImageNet sengaja tidak dipakai agar Skenario A benar-benar dilatih dari nol (*from scratch*), sehingga selisih performa A vs B murni mengukur transfer representasi dari pralatih SmokeViz (bukan bantuan bobot ImageNet).

#### 5. Keterbatasan Membedakan Awan dan Asap pada Pilot Satu Bingkai
Model pilot saat ini (`in_channels=3`) hanya menerima komposit RGB pada satu waktu $t_0$. Secara arsitektural ia **tidak memiliki**:
1. **Kanal inframerah termal ($B13$, $10{,}4\ \mu\text{m}$)** untuk membedakan awan tinggi yang dingin ($T_{B13} < 265\ \text{K}$) dari asap permukaan tropis yang hangat;
2. **Kanal SWIR ($B07$, $3{,}9\ \mu\text{m}$)** yang peka terhadap ukuran partikel/panas;
3. **Konteks temporal ($t_{-10}, t_{-30}, t_{-40}$)** untuk melihat apakah gumpalan mengalir mengikuti angin dari sumber api atau bergerak/berkembang seperti awan.
Karena itu, rancangan lanjutan menggunakan tumpukan **15 kanal multi-temporal** (`dataset_p3a_fisik_v3`). **[Usulan desain untuk V2 15 kanal]**

### B.1 Segmentasi Semantik dan Konvolusi 2D
**Segmentasi semantik** adalah tugas klasifikasi di tingkat piksel: model menerima citra masukan berukuran $(C, H, W)$ dan mengeluarkan peta probabilitas berukuran $(1, H, W)$ yang menyatakan peluang tiap piksel termasuk kelas asap. **[Literatur]** Operasi dasar **konvolusi 2D** menggeser kernel bobot berukuran $k \times k$ (pada `pilot/model.py::DoubleConv`, $k=3$, `padding=1`) melintasi peta fitur untuk mengekstrak pola tekstur lokal dan tepi gumpalan asap.

### B.2 Arsitektur U-Net, Encoder ResNet18, dan *Skip Connection*
Pada `pilot/model.py::get_unet_model`, model utama menggunakan `segmentation_models_pytorch.Unet` (`smp.Unet`) dengan konfigurasi:
- `encoder_name = "resnet18"` (tulang punggung ResNet18 yang memperkecil resolusi spasial secara bertahap melalui blok residual untuk menangkap konteks global).
- `encoder_weights = None` (**wajib tanpa bobot ImageNet** di semua skenario A, B, C agar perbandingan transfer murni mengukur kontribusi pralatih SmokeViz, bukan ImageNet).
- `in_channels = 3` (komposit RGB 3-kanal pada pilot), `classes = 1` (keluaran *logit* biner per piksel).
- *Fallback lokal:* `SimpleUNet` (`pilot/model.py`) dengan blok `DoubleConv` (`Conv2d -> BatchNorm2d -> ReLU` dua kali) dan `ConvTranspose2d`.
- ***Skip Connection*:** Menghubungkan peta fitur beresolusi tinggi dari *encoder* langsung ke *decoder* pada skala yang bersesuaian (pada `SimpleUNet`: `torch.cat([x3, x], dim=1)`, dst.) agar batas tepi asap tidak hilang akibat *downsampling*. **[Literatur]**

### B.3 Fungsi Loss Gabungan (`BCEDiceLoss`)
Didefinisikan di `pilot/latih.py::BCEDiceLoss(ignore_index=255, bce_weight=0.5, smooth=1.0)`:

$$
\mathcal{L}_{\text{total}} = w_{\text{bce}} \cdot \mathcal{L}_{\text{BCE}} + (1 - w_{\text{bce}}) \cdot \mathcal{L}_{\text{Dice}}
$$

dengan piksel bertanda `target == 255` (`ignore_index`) disaring keluar terlebih dahulu (`valid_mask = targets != 255`):
1. **Binary Cross-Entropy with Logits:**

$$
\mathcal{L}_{\text{BCE}} = -\frac{1}{N_v} \sum_{i \in V} \Big[ y_i \ln \sigma(z_i) + (1 - y_i) \ln(1 - \sigma(z_i)) \Big]
$$

2. **Soft Dice Loss:** dengan $p_i = \sigma(z_i) = \frac{1}{1 + e^{-z_i}}$ dan $s = \text{smooth} = 1{,}0$:

$$
\mathcal{L}_{\text{Dice}} = 1 - \frac{2 \sum_{i \in V} p_i y_i + s}{\sum_{i \in V} p_i + \sum_{i \in V} y_i + s}
$$

   dengan $z_i$ = logit, $y_i \in \{0, 1\}$ = label valid, $V$ = himpunan $N_v$ piksel valid. **[Literatur]**
- *Contoh angka terhitung program (`BCEDiceLoss` PyTorch):* Untuk `logits = [2.0, -1.0, 1.0, -2.0, 0.5]` dan `targets = [1, 0, 0, 0, 255]`, piksel ke-5 diabaikan. Pada 4 piksel valid: $p = [0{,}8808, 0{,}2689, 0{,}7311, 0{,}1192]$, $\mathcal{L}_{\text{BCE}} = 0{,}4701$, $\mathcal{L}_{\text{Dice}} = 0{,}3096$, sehingga $\mathcal{L}_{\text{total}} = 0{,}5(0{,}4701) + 0{,}5(0{,}3096) = 0{,}3898$. **[Terukur]**

### B.4 Optimizer, Laju Belajar, Scheduler, dan Weight Decay
Berdasarkan pembacaan langsung `pilot/latih.py` (dan `pilot/fase1b.py`):
- **Jenis Optimizer:** `torch.optim.Adam(model.parameters(), lr=...)` tanpa argumen tambahan:
  - `jalankan_uji_asap` (`pilot/latih.py` baris 552): `torch.optim.Adam(model.parameters(), lr=1e-3)`
  - `jalankan_pralatih_smokeviz` (`pilot/latih.py` baris 611 & 646): `lr = config.get("lr_scratch", 1e-3)`, `torch.optim.Adam(model.parameters(), lr=lr)`
  - `jalankan_skenario_a` (`pilot/latih.py` baris 721 & 762): `lr = config.get("lr_scratch", 1e-3)`, `torch.optim.Adam(model.parameters(), lr=lr)`
  - `jalankan_finetune_b` (`pilot/latih.py` baris 866 & 919): `lr = config.get("lr_finetune", 1e-4)`, `torch.optim.Adam(model.parameters(), lr=lr)`
  - `jalankan_evaluasi_c_zeroshot`: tidak ada pelatihan / tidak ada optimizer (evaluasi *zero-shot*).
  - `latih_himawari_langkah` (`pilot/fase1b.py` baris 483, 500, 505): memakai `lr_scratch` (`1e-3`) untuk Skenario A dan `lr_finetune` (`1e-4`) untuk Skenario B dengan `torch.optim.Adam(model.parameters(), lr=lr)`.
- **Learning Rate Scheduler:** **Tidak ada** (*none*) yang diinisialisasi atau dipanggil selama pelatihan di `pilot/latih.py` maupun `pilot/fase1b.py` (fungsi `load_checkpoint` pada `pilot/latih.py` baris 108, 119–120 hanya menyediakan parameter opsional `scheduler=None`, tetapi tidak pernah diisi oleh fungsi pelatihan mana pun).
- **Weight Decay:** **Tidak disetel secara eksplisit**, sehingga memakai nilai bawaan PyTorch `torch.optim.Adam`, yaitu `weight_decay = 0`.
- **Hiperparameter Batch & Epoch:** `batch_size = 16`, `num_epochs = 20` (atau berbasis target langkah gradien `20`, `100`, `300` pada `pilot/fase1b.py`).

### B.5 Batch Normalization dan Temuan Fase 1b (E2, E3, E4)
Lapisan **Batch Normalization (BN)** menormalkan aktivasi per kanal menggunakan rata-rata dan variansi *mini-batch* saat pelatihan, serta menyimpan statistik berjalan (`running_mean`, `running_var`) untuk mode evaluasi (`model.eval()`). **[Literatur]**
Temuan eksperimental Fase 1b di `pilot/fase1b.py`, `eval/analisis_fase1b.py`, dan `eval/analisis_e4.py`:
- **E2a & E2b (`rekalibrasi_batchnorm`):** Memperbarui hanya `running_mean` dan `running_var` menggunakan data Himawari tanpa label (tanpa mengubah satu pun bobot konvolusi) menaikkan performa *zero-shot* Skenario C pada Lipatan 1 (14-Sep) seed 0 dari $\text{IoU}_{(i)} = 0{,}2131$ menjadi $0{,}5040$ (E2a, data latih) dan $0{,}4642$ (E2b transduktif, data uji). **[Terukur]**
- **E3 (`tukar_buffer_batchnorm`):** Mengembalikan penyangga statistik BN model *fine-tune* Skenario B ke penyangga asli GOES-16 membuat performa Lipatan 1 seed 0 runtuh dari $0{,}5752$ menjadi $0{,}2160$ (prediksi positif berlebih $98{,}68\%$). Hal ini menunjukkan bahwa pergeseran distribusi antar-sensor (*domain shift*) sangat sensitif pada statistik BN. **[Terukur]**
- **E4 (Reproduksi Mandiri 20 Langkah):** 17 dari 18 run (94,4%) lolos toleransi $\Delta \le 0{,}05$ terhadap pilot awal; Skenario B Lipatan 1 tereproduksi hingga $\Delta \le 0{,}000026$, sedangkan satu-satunya run di luar toleransi adalah Skenario A Lipatan 1 seed 2 ($\Delta = 0{,}0786$, mencerminkan ketidakstabilan stokastik saat dilatih dari nol pada 12 patch). **[Terukur]**

### B.6 Transfer Learning: Skenario A, B, dan C
Diimplementasikan pada `pilot/latih.py`:
- **Skenario A (`jalankan_skenario_a`):** Model `Unet(resnet18, encoder_weights=None)` dilatih dari bobot acak (*from scratch*) langsung pada 12 patch latih Himawari.
- **Skenario B (`jalankan_pralatih_smokeviz` + `jalankan_finetune_b`):** Model dilatih awal pada dataset SmokeViz GOES-16 ABI selama 20 epoch (`lr=1e-3`), lalu di-*fine-tune* pada data Himawari (`lr=1e-4`).
- **Skenario C (`jalankan_evaluasi_c_zeroshot`):** Model pralatih SmokeViz dievaluasi langsung (*zero-shot*) pada Himawari tanpa pembaruan bobot.

### B.7 Thresholding Otsu
Metode Otsu mencari ambang intensitas $t^*$ yang memaksimalkan variansi antar-kelas $\sigma_B^2(t)$ dari histogram citra (`eval/histogram_kelas.py::hitung_ambang_otsu`, rumus dan verifikasi plato ada di [Bagian 11.7](#117-ambang-otsu-literatur-otsu-1979)). **[Literatur]**

### B.8 Overfitting vs Underfitting dan Kurva Belajar
- **Underfitting:** `loss_latih` tetap tinggi dan `iou_latih` maupun `iou_uji` sama-sama rendah (model gagal mempelajari pola data latih).
- **Overfitting:** `loss_latih` terus turun dan `iou_latih` naik tinggi, sementara `iou_uji` berhenti naik atau justru turun (seperti pada Eksperimen E1 ketika langkah gradien dinaikkan ke 100 dan 300 langkah pada 12 patch latih, sehingga $\text{IoU}_{(i)}$ Skenario B Lipatan 1 turun dari $0{,}5885$ menjadi $\sim 0{,}096$). **[Terukur]**
- **Cara Membaca Kurva Belajar & Celah Latih–Uji:** Saat membaca grid 3 fold (`pilot/plot_kurva.py`), perhatikan *celah latih–uji* (jarak antara garis putus-putus `iou_latih` dan garis penuh `iou_uji`): celah yang melebar tajam seiring langkah bertambah disertai `iou_uji` yang mendatar atau menurun menandakan *overfitting*, sedangkan keduanya bertahan rendah di bawah garis referensi `Otsu (i/ii) (B01/B03)` menandakan *underfitting* atau kapasitas/representasi fitur belum memadai. Garis referensi Otsu otomatis mengikuti `metrik_uji`: untuk `iou_uji_ii` (bawaan) memakai nilai Skenario (ii) (`0,0821`, `0,6438`, `0,5447`), sedangkan untuk `iou_uji_i` memakai nilai Skenario (i) (`0,0770`, `0,4802`, `0,4718`) dari `docs/laporan/2026-11-22_ringkasan-fase1-1b.md`. Pita `±1 SD` (ditampilkan bila `n >= 2` seed) menunjukkan kepekaan model terhadap inisialisasi acak; pita yang lebar berarti hasil tidak stabil antar-seed. Perlu diingat bahwa `iou_latih` dievaluasi dalam mode `model.eval()`, sehingga lonjakan turun sesaat pada `iou_latih` dapat berasal dari distorsi *running stats* BatchNorm pada batch kecil dan bukan bukti hilangnya kemampuan model.
- **Pencatatan dan Visualisasi Kurva (`pilot/latih.py`, `pilot/plot_kurva.py`, `docs/KURVA_BELAJAR.md`):**
  - Jika `catat_kurva=True` (bawaan `False`), `pilot/latih.py` mencatat `langkah`, `loss_latih`, `iou_latih` (skenario ii), `iou_uji_i`, dan `iou_uji_ii` tiap `kurva_interval` langkah ke `kurva_<run_id>.json`.
  - `pilot/plot_kurva.py` menggambar grid 3 fold (garis latih `--`, garis uji `-`, pita $\pm 1\ \text{SD}$ bila $n \ge 2$, dan garis referensi `Otsu (i/ii) (B01/B03)` sesuai `metrik_uji`).
  - **Larangan Wajib (`docs/KURVA_BELAJAR.md` & `pilot/latih.py`):** Kurva `iou_uji_i` dan `iou_uji_ii` hanya bersifat **diagnostik** dan **dilarang keras** dipakai untuk memilih *checkpoint* terbaik atau melakukan *early stopping*, karena tindakan tersebut adalah kebocoran data uji (*test set leakage*).

---

## 5. Bab C — Evaluasi dan Protokol Eksperimen

### C.1 Metrik IoU, Dice, Presisi, Recall, dan Dua Skenario
Dihitung pada mozaik penuh $460 \times 640$ (`pilot/metrik.py::evaluasi_mosaik_dua_skenario` dan `eval/metrik.py::hitung_metrik_biner`) dengan ambang probabilitas tetap $0{,}5$:

$$
\text{IoU} = \frac{\text{TP}}{\text{TP} + \text{FP} + \text{FN}}, \quad \text{Presisi} = \frac{\text{TP}}{\text{TP} + \text{FP}}, \quad \text{Recall} = \frac{\text{TP}}{\text{TP} + \text{FN}}, \quad \text{Dice (F1)} = \frac{2\,\text{TP}}{2\,\text{TP} + \text{FP} + \text{FN}}
$$

- **Skenario (i) (*ragu = bukan asap*):** Piksel kelas `1` (pasti) = positif, kelas `0` dan `255` (ragu) = negatif; `luar_bingkai` selalu diabaikan.
- **Skenario (ii) (*ragu diabaikan*):** Piksel kelas `255` (ragu) dan `luar_bingkai` dikeluarkan dari perhitungan. Karena itu $\text{IoU}_{(ii)} \ge \text{IoU}_{(i)}$ selalu berlaku.
- *Contoh angka terhitung program:* Misal pada 6 piksel valid bingkai: prediksi $P = [1, 1, 0, 1, 0, 0]$ dan label $L = [1, 0, 1, 255, 0, 255]$.
  - Skenario (i): $\text{TP}=1, \text{FP}=2, \text{FN}=1 \implies \text{IoU}_{(i)} = 1/4 = 0{,}2500$, $\text{Presisi} = 1/3 = 0{,}3333$, $\text{Recall} = 1/2 = 0{,}5000$, $\text{F1} = 0{,}4000$.
  - Skenario (ii): piksel berlabel `255` diabaikan, sehingga $\text{TP}=1, \text{FP}=1, \text{FN}=1 \implies \text{IoU}_{(ii)} = 1/3 = 0{,}3333$. **[Terukur]**

### C.2 LOEO, Aturan Pengelompokan $\le 3$ Hari, dan 3 Seed
- **LOEO (*Leave-One-Event-Out*):** Pada `pilot/dataset.py::get_loeo_folds`, 3 adegan Kalteng (`asap_2019-09-05`, `asap_2019-09-14`, `terkini_2026-10-23`) dibagi menjadi 3 lipatan: setiap lipatan menguji 1 kejadian utuh (6 patch) dan melatih 2 kejadian lainnya (12 patch).
- **Aturan Pengelompokan $\le 3$ Hari (`eval/test_split_integrity.py::kelompokkan_kejadian`):** Tanggal pengamatan yang berjarak $\le 3$ hari kalender wajib digabungkan ke dalam satu kejadian yang sama agar tidak terbelah antara set latih dan set uji (mencegah *data leakage* akibat korelasi asap dan cuaca antar-hari berdekatan).
- **3 Seed:** Setiap konfigurasi dijalankan dengan 3 seed (`0, 1, 2`) dan dilaporkan sebagai $\text{rata-rata} \pm \text{simpangan baku}$.

### C.3 Baseline Otsu, Konstan, dan Ringkasan Hasil Utama
Diambil langsung dari `docs/laporan/2026-11-22_ringkasan-fase1-1b.md`:

| Lipatan Uji | Skenario A IoU(i) | Skenario B IoU(i) | Skenario C IoU(i) | Otsu B01 IoU(i) | Otsu B03 IoU(i) | Konstan Semua-1 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| Fold 0 (`05-Sep`, asap tipis 2,78%) | $0{,}0348 \pm 0{,}0107$ | $0{,}0510 \pm 0{,}0085$ | $0{,}0261 \pm 0{,}0042$ | **$0{,}0770$** | $0{,}0498$ | $0{,}0286$ |
| Fold 1 (`14-Sep`, masif 20,79%) | $0{,}0916 \pm 0{,}1572$ | **$0{,}5885 \pm 0{,}0116$** | $0{,}3066 \pm 0{,}1620$ | $0{,}4802$ | $0{,}3842$ | $0{,}2131$ |
| Fold 2 (`23-Okt`, gumpalan 23,85%) | $0{,}2845 \pm 0{,}0394$ | $0{,}2406 \pm 0{,}0074$ | $0{,}2628 \pm 0{,}0324$ | $0{,}4082$ | **$0{,}4718$** | $0{,}2441$ |

- **Skenario C2 (*Zero-Shot* Model U-Net EfficientNet-B4 Rekan, `eval/evaluasi_c2.py`, `docs/laporan/2026-12-11_c2-model-rekan.md`):** Evaluasi *zero-shot* model 4-kelas (`Background, Light, Medium, Heavy`, digabung kelas `1–3` menjadi asap) pada 18 *patch* Kalteng menghasilkan IoU rata-rata varian utama (`argmax`) sebesar `0,1876` pada skenario `(i)` (`0,0286` Fold 0, `0,2814` Fold 1, `0,2528` Fold 2) dan `0,2424` pada skenario `(ii)` (`0,0303` Fold 0, `0,4054` Fold 1, `0,2914` Fold 2) — berada di bawah baseline Otsu pada ketiga lipatan akibat *over-prediction* lintas domain (`Recall >= 0,982`, `Presisi <= 0,405`). **[Terukur]**
- **Evaluasi Eksternal Gelombang 2 (`dataset_g2_v3`, [`docs/laporan/2026-12-15_hasil-eksternal-g2.md`](laporan/2026-12-15_hasil-eksternal-g2.md)):** Pelatihan Skenario A pada seluruh 18 *patch* G1 (`300` langkah, `3` *seed*), Otsu B01, dan C2 *zero-shot* pada 3 adegan aktif Kalteng (`2` positif + `1` negatif; Riau dikecualikan) semuanya menghasilkan rata-rata IoU `<= 0,12` dan positif palsu `20-30%` pada adegan awan tanpa asap tanpa urutan metode yang dapat diklaim. **[Terukur]**

### C.4 Label Konsensus $A \cap B$ dan Kesepakatan Antar-Penganotasi
- **Konsensus (`eval/konsensus.py`):** Piksel menjadi `1` (pasti) bila ditandai oleh A dan B ($A \cap B$) tanpa tanda ragu, `0` bila di luar keduanya, dan `255` (ragu) pada beda simetris $A \triangle B$.
- **Kesepakatan A vs B (`eval/kesepakatan.py`, `docs/laporan/2026-11-22_ringkasan-fase1-1b.md`):** IoU antar-penganotasi untuk `05-Sep`, `14-Sep`, dan `23-Okt` berturut-turut adalah **0,3354**, **0,4685**, dan **0,6557** (rata-rata **0,4865**, Dice **0,6441**), dengan penganotasi B konsisten lebih luas $+26{,}55\%$ hingga $+84{,}46\%$. **[Terukur]**

### C.5 Menjalankan Pengujian Otomatis
Seluruh rangkaian uji unit dan konsistensi dijalankan dari akar repositori dengan perintah:
```bash
python -m pytest eval/ pilot/ -q
```
> **Catatan teknis:** Gunakan `python -m pytest` (bukan `pytest` telanjang) agar direktori kerja repositori masuk ke `sys.path`; berkas `eval/test_analisis_e4.py` mengimpor `from eval.analisis_e4 import ...`, yang akan gagal dengan `ModuleNotFoundError` jika dijalankan tanpa `-m`.

---

## 6. Bab D — Dasbor Web (`web/`)

Dasbor web (`web/src/App.tsx`) memiliki empat tab mode di `Header.tsx`. Tanpa parameter `?mode=`, fungsi `resolveInitialRoute` membuka `?mode=hulu&sumber=terkini` apabila `/hulu/terkini.json` tersedia dan valid, atau jatuh ke mode `model` (hasil historis nyata, bukan `mock`); mode `mock` hanya dibuka eksplisit lewat tab atau `?mode=mock`.

### D.1 Daftar Lengkap Fitur dan Elemen UI

| Fitur / Elemen UI | Apa yang Tampil | Asal Data (Berkas / Kontrak) | Komponen React & Berkas |
| :--- | :--- | :--- | :--- |
| **Tab Pemilihan Mode** | Empat tab: `Hulu Asap Terkini (eksperimental)` (`?mode=hulu&sumber=terkini`, otomatis menjadi rute awal bila `/hulu/terkini.json` valid, menampilkan waktu UTC & WIB, usia data dengan peringatan merah `data usang` bila > 24 jam, fraksi area dengan peringatan `kemungkinan besar awan; topeng belum tervalidasi` bila > 10%, jumlah hotspot masukan, status komponen Himawari/FIRMS/Open-Meteo, pesan `Tidak ada kandidat sumber` bila nol, atau `Data terkini belum dihasilkan` bila berkas absen), `Hasil Model (data nyata, adegan historis)` (jatuh bawaan bila `terkini.json` tidak ada), `Hulu Asap (eksperimental)` (`?mode=hulu`, `/hulu/studi_kasus_g2.json`), dan `Rancangan Operasional (data contoh)` (`?mode=mock`; angka mock tidak pernah dimuat ke mode model/terkini). | State `dashboardMode`, `huluSource`, `resolveInitialRoute`, & `window.location.search` | `Header` (`web/src/components/Header.tsx`), `App` (`web/src/App.tsx`), `StatusBanner`, `UpwindPanel`, `api.ts` |
| **Spanduk Data Contoh (FR-W10)** | Spanduk oranye permanen `DATA CONTOH, BUKAN DATA ASLI (FR-W10)` tanpa tombol tutup (saat `is_mock=true` di mode operasional). | `SystemStatus.is_mock` (`/data/status.json`) | `Header` (`web/src/components/Header.tsx`) |
| **Spanduk Mode Hasil Model** | Spanduk ungu permanen `HASIL MODEL EKSPLORATIF PADA ADEGAN HISTORIS (UJI DI LUAR SAMPEL), BUKAN PEMANTAUAN REAL-TIME`. | Aktif otomatis saat `dashboardMode === 'model'` | `Header` (`web/src/components/Header.tsx`) |
| **Kontrol Eksperimen Model** | Pemilih `Adegan` (Fold 0/1/2), `Model` (`A (Dari Nol)` / `B (Pralatih SmokeViz)`), `Seed` (`0, 1, 2`), serta `run_id` aktif. | `ModelIndex` (`/hasil-model/index.json`) | `ModelControlBar` (`web/src/components/ModelControlBar.tsx`) |
| **Kartu Metrik Model** | 4 kartu (`IoU (i)`, `IoU (ii)`, `Presisi & Recall` + `F1`, `Luas Terdeteksi` koreksi `cos(lat)`) + kotak `Pembanding Baseline Kanonikal` (Otsu B01/B03, Konstan). | `ModelFrameBundle.frame.evaluasi` & `ModelRunMeta` (`/hasil-model/<bundle_file>`) | `ModelMetricCards` (`web/src/components/ModelMetricCards.tsx`) |
| **Peta Hasil Model & Lapisan** | Peta Leaflet `fitBounds` Kalteng dengan 4 overlay PNG $640 \times 460$: `Prediksi Biner`, `Probabilitas`, `Label Konsensus`, dan `Selisih (TP/FP/FN)` (bawaan aktif: hanya `Selisih`), masing-masing dengan slider opasitas & keterangan warna. | `ModelFrameBundle.frame` & `/hasil-model/overlays/<run_id>/*.png` | `ModelMapView` (`web/src/components/ModelMapView.tsx`), `ModelLayerControl` (`web/src/components/ModelLayerControl.tsx`) |
| **Tombol `Bandingkan`** | Mode *swipe* geser kiri–kanan pada peta untuk membandingkan `Prediksi Biner` vs `Label Konsensus` secara interaktif. | Overlay `pred_biner.png` & `label_konsensus.png` | `ModelLayerControl` & `ModelMapView` |
| **Tombol `Tanpa peta dasar`** | Menyembunyikan/menampilkan *tile* OpenStreetMap untuk inspeksi *offline* di atas latar polos. | State `hideModelBasemap` / `hideMockBasemap` | `ModelLayerControl`, `ModelMapView`, `LayerControl`, `MapView` |
| **Galeri Anotasi dan Prediksi** | Sub-tab `Tampilan Adegan (6 Panel)` (citra RGB, anotasi A, B, konsensus, prediksi, selisih) dan `Grid 18 Patch` (`p00–p05`) beserta IoU per patch. | `/hasil-model/galeri/index_galeri.json` & PNG galeri | `ModelGallery` (`web/src/components/ModelGallery.tsx`) |
| **Pemilih Wilayah (FR-W1)** | Tombol `Riau` / `Kalteng` pada mode operasional (`?mode=mock`). | `RegionId` & `/data/<regionId>/index.json` | `Header` (`web/src/components/Header.tsx`) |
| **Spanduk Status Data (FR-W7, W11, W12)** | Penanda malam hari, awan tebal (`>70%`), gerak asap tak terhitung, data basi (`>60` menit), waktu WIB, usia data, dan status sumber. | `SystemStatus` & `SmokeFrame` (`/data/<region>/<ts>.json`) | `StatusBanner` (`web/src/components/StatusBanner.tsx`) |
| **Kartu Ringkasan Operasional (FR-W8)** | 4 kartu: `Luas Asap`, `Titik Panas (Hotspot)` (dengan hitungan di gambut), `Arah Gerak Asap`, dan `Zona Desa Terdampak` (`Data belum tersedia`). | `FrameBundle.frame` & `FrameBundle.hotspots` | `SummaryCards` (`web/src/components/SummaryCards.tsx`) |
| **Peta & Kontrol Lapisan Operasional** | Peta Leaflet dengan lapisan `Mask Asap`, `Probabilitas`, `Ketidakpastian`, `Titik Panas`, `Angin`, `Panah Gerak Asap`, dan `Tanpa peta dasar`. | `FrameBundle` (`mask_overlay`, `hotspots`, `wind`, `motion`) | `MapView` (`web/src/components/MapView.tsx`), `LayerControl` (`web/src/components/LayerControl.tsx`) |
| **Panel Titik Panas Hulu Asap (FR-W6)** | Daftar peringkat kandidat sumber asap (skor, jarak, selisih sudut, FRP, penjelasan); klik baris menyorot titik di peta; *bottom sheet* di ponsel. | `FrameBundle.ranked_sources` & `FrameBundle.hotspots` | `UpwindPanel` (`web/src/components/UpwindPanel.tsx`) |
| **Slider Waktu 24 Jam (FR-W9)** | Tombol Putar/Jeda, Sebelumnya/Berikutnya, dan *slider* linimasa 24 jam dengan penanda bingkai malam. | `FrameIndexItem[]` (`/data/<regionId>/index.json`) | `TimeSlider` (`web/src/components/TimeSlider.tsx`) |
| **Modal Tentang & Keterbatasan (FR-W13/W14)** | Penjelasan prinsip "perkiraan, bukan jaminan", validasi BRIN, batas sensor malam/awan, dan atribusi sumber data. | Teks statis & `AboutModal` | `AboutModal` (`web/src/components/AboutModal.tsx`) |
| **Kaki Halaman Atribusi (FR-W14)** | Baris atribusi sumber data sesuai mode (`model` vs `mock`) dan tautan ke modal Tentang. | `SystemStatus.is_mock` & `mode` | `FooterBar` (`web/src/components/FooterBar.tsx`) |
| **Lapisan Indeks Kerawanan Api (eksperimental)** | Lapisan grid `0,25°` pada tab `Hulu Asap Terkini` (bawaan **mati**, nonaktif bila JSON hilang), pemilih horizon (`Hari ini`, `+1`, `+2`, `+3`), legenda dengan pola arsir diagonal `Tidak ada data`, chip `Data usang` berbasis `ambang_data_usang_jam` (`36` jam), serta popup rincian 5 komponen (nilai mentah & ternormalisasi `0–1`), penanda `di_luar_rentang_kalibrasi`, waktu terbit/ambil UTC+WIB, dan peringatan wajib (bukan probabilitas/peringatan resmi, rujuk BMKG & SiPongi+, kurang andal pada musim basah Nov–Mei, kalibrasi cuaca operasional lebih lemah di kotak Riau). | `KerawananDataset` (`/hulu/kerawanan_<wilayah>.json`, skema `kerawanan_v1`) | `KerawananLayerControl` (`web/src/components/KerawananLayerControl.tsx`), `MapView` (`web/src/components/MapView.tsx`), `api.ts` |

---

## 7. Bab E — Fungsi Publik, API Eksternal, dan Kontrak Data

### E.1 Daftar Fungsi Publik di `pipeline/`, `eval/`, dan `pilot/`

Seluruh fungsi/kelas publik non-tes di bawah ini telah diverifikasi langsung dari berkas kode sumber.

#### Modul `pipeline/`

| Berkas | Fungsi / Kelas Publik & Parameter | Masukan | Keluaran | Efek Samping |
| :--- | :--- | :--- | :--- | :--- |
| `pipeline/config.py` | `get_data_dir()`, `get_firms_map_key()` | - | `Path` (prioritas `UPWIND_DATA_DIR` > `UPWIND_DATA_ROOT` > `DATA_ROOT` > `D:\upwind_data`) / `str` (`FIRMS_MAP_KEY`) | Membaca env / `.env` |
| `pipeline/hsd_header.py` | `parse_header_full(b, upto=7)` | `bytes`, `int` | `dict` (blok header 1–7 HSD) | Tidak ada |
| `pipeline/hsd_header.py` | `fetch_head(url, nbytes=16384)` | `str`, `int` | `bytes` | Permintaan HTTP Range |
| `pipeline/olah_himawari_fm1.py` | `baca_hsd(path)` | `str \| Path` | `(dict info, np.ndarray)` | Membaca `.DAT.bz2` |
| `pipeline/olah_himawari_fm1.py` | `buat_px(info)` | `dict` | `(ndarray line, ndarray col)` | Tidak ada |
| `pipeline/olah_himawari_fm1.py` | `box_potong(info, px)` | `dict`, `tuple` | `tuple` batas indeks | Tidak ada |
| `pipeline/olah_himawari_fm1.py` | `potong(info, plane)` | `dict`, `ndarray` | `ndarray` terpotong | Tidak ada |
| `pipeline/olah_himawari_fm1.py` | `buat_grid(info, px, box)` | `dict`, `tuple`, `tuple` | `ndarray` grid koordinat | Tidak ada |
| `pipeline/olah_himawari_fm1.py` | `tb_ir(info, plane)` | `dict`, `ndarray` | `ndarray` suhu Kelvin | Tidak ada |
| `pipeline/olah_himawari_fm1.py` | `selip(a)` | `ndarray` | `ndarray` `[0, 1]` | Tidak ada |
| `pipeline/olah_himawari_fm1.py` | `render_kasus(label, folder)` | `str`, `str` | `None` | Menulis PNG render |
| `pipeline/olah_himawari_fm1.py` | `inv_px(info, la, lo)` | `dict`, `float/ndarray`, `float/ndarray` | `(line, col)` | Tidak ada |
| `pipeline/olah_himawari_fm1.py` | `potong_lalo(info, plane, ltu, lsl, loB, loT)` | `dict`, `ndarray`, 4×`float` | `(ndarray, box)` | Tidak ada |
| `pipeline/kotak_fm1.py` | `muat_pantai(path)` | `str` | `list` poligon | Membaca shapefile/GeoJSON |
| `pipeline/kotak_fm1.py` | `gambar_kisi_lay(info, box, pw2, ph2, scale, kotak)` | `dict`, `tuple`, `int`, `int`, `float`, `tuple` | `Image` | Tidak ada |
| `pipeline/kotak_fm1.py` | `render_kotak(label, folder, nm_kotak)` | `str`, `str`, `str` | `None` | Menulis PNG kotak |
| `pipeline/penjaga_kotak.py` | `latlon_dari_header(info, line_abs, col)` | `dict`, `float`, `float` | `(lat, lon)` | Tidak ada |
| `pipeline/penjaga_kotak.py` | `sudut_grid(info, box, grid_shape, kotak)` | `dict`, `tuple`, `tuple`, `tuple` | `dict` koordinat sudut | Tidak ada |
| `pipeline/penjaga_kotak.py` | `penjaga_kotak(info, box, grid_shape, kotak, ambang_deg=0.05, label="")` | `dict`, `tuple`, `tuple`, `tuple`, `float`, `str` | `dict` hasil cek | `ValueError` jika meleset |
| `pipeline/penjaga_kotak.py` | `cek_dataset(dataset_dir, scene_id, bands, kotak_grid)` | `str`, `str`, `list`, `dict` | `dict` laporan | Membaca `.npz` |
| `pipeline/pembuat_dataset.py` | `hitung_sudut_zenit_surya(dt_utc, lat, lon)` | `datetime`, `float`, `float` | `(float sza, bool daylight)` | Tidak ada |
| `pipeline/pembuat_dataset.py` | `muat_satu_berkas_band(arg)` | `tuple` | `(band_key, info, plane)` | Membaca `.DAT.bz2` |
| `pipeline/pembuat_dataset.py` | `saring_sentinel(info, counts)` | `dict`, `ndarray` | `ndarray` bertipe float | Tidak ada |
| `pipeline/pembuat_dataset.py` | `bangun_urutan_kanal(t_0, t_m10, t_m30, t_m40, skema_kanal="v1_15")` | `str`, `str`, `str`, `str`, `str` | `(urutan_kanal, nama_kanal_list)` | Tidak ada (`v1_15` atau opt-in `v2_28`) |
| `pipeline/pembuat_dataset.py` | `proses_satu_adegan(sc, out_dir, b03_efektif="native", skema_kanal="v1_15", region_filter=None, raw_dir=None)` | `dict`, `str`, `str`, `str`, `list|None`, `str|None` | `list` metadata patch | Menulis `.npz` |
| `pipeline/pembuat_dataset.py` | `buat_seluruh_dataset(out_dir=DATASET_DIR, b03_efektif="native")` | `str`, `str` | `dict` indeks | Menulis `.npz` & `dataset_index.json` |
| `pipeline/pipeline_h9.py` | `unduh_h9_segmen(dt_utc, band_list, seg_list, raw_dir)` | `datetime`, `list`, `list`, `str` | `list` path | Mengunduh dari AWS S3 |
| `pipeline/pipeline_h9.py` | `cek_daylight(dt_utc)` | `datetime` | `bool` | Tidak ada |
| `pipeline/pipeline_h9.py` | `baca_segmen_hsd(path)` | `str` | `(info, counts)` | Membaca berkas HSD |
| `pipeline/pipeline_h9.py` | `gabung_segmen(seg_list)` | `list` | `(info, array)` | Tidak ada |
| `pipeline/pipeline_h9.py` | `buat_png_transparan(arr_mask, warna_rgba)` | `ndarray`, `tuple` | `bytes` / `Image` | Tidak ada |
| `pipeline/pipeline_h9.py` | `proses_frame_terkini(folder_h9, out_dir, timestamp_str)` | `str`, `str`, `str` | `dict` SmokeFrame | Menulis JSON & PNG ke `data_real/` |
| `pipeline/unduh_himawari_fm1.py` | `s3list(bkt, pfx, delim="/")` | `str`, `str`, `str` | `list` kunci S3 | Permintaan HTTP S3 |
| `pipeline/unduh_himawari_fm1.py` | `download(url, dest)` | `str`, `str` | `Path` | Mengunduh berkas ke disk |
| `pipeline/unduh_himawari_fm1.py` | `pilih(nama, tanggal2019)` | `str`, `str` | `list` | Mengunduh berkas FM-1 |
| `pipeline/unduh_pilot_8_adegan.py` | `catat_log(pesan, juga_ke_layar=True)` | `str`, `bool` | `None` | Menulis log unduhan |
| `pipeline/unduh_pilot_8_adegan.py` | `buat_daftar_unduhan()` | - | `list` item unduhan | Tidak ada |
| `pipeline/unduh_pilot_8_adegan.py` | `ambil_ukuran_server_head(url)` | `str` | `int \| None` | HTTP HEAD ke S3 |
| `pipeline/unduh_pilot_8_adegan.py` | `muat_atau_ambil_cache_head(items)` | `list` | `dict` ukuran | Membaca/menulis cache JSON |
| `pipeline/unduh_pilot_8_adegan.py` | `unduh_dan_verifikasi_satu(item, server_size, index, total)` | `dict`, `int`, `int`, `int` | `bool` | Mengunduh `.DAT.bz2` |
| `pipeline/unduh_pilot_8_adegan.py` | `jalankan_unduhan()` | - | `None` | Unduhan multithread 135 berkas |
| `pipeline/unduh_pilot_8_adegan.py` | `mode_simulasi()` | - | `None` | Cetak rencana tanpa mengunduh |
| `pipeline/unduh_hotspot_firms.py` | `unduh_hotspot_firms`, `pilih_sumber_firms`, `cek_ketersediaan_firms`, `gabung_hotspot_multisat`, `main` | `str`, `str`, `str\|list\|None`, ... | `list[dict]` Hotspot | HTTP GET ke FIRMS API (NOAA-20/21 & SP), opsional tulis JSON |
| `pipeline/analisis_kandidat_hari.py` | `fetch_firms_cached(region, source, date_str, days=5)` | `str`, `str`, `str`, `int` | `list[dict]` | HTTP GET FIRMS & cache CSV |
| `pipeline/analisis_kandidat_hari.py` | `main()` | - | `None` | Cetak ringkasan kandidat |
| `pipeline/render_adegan.py` | `muat_pantai_regional()` | - | `list` poligon | Membaca data pantai |
| `pipeline/render_adegan.py` | `buat_layer_kisi(info, box, pw2, ph2, scale, kotak)` | `dict`, `tuple`, `int`, `int`, `float`, `tuple` | `Image` | Tidak ada |
| `pipeline/render_adegan.py` | `proses_satu_adegan(sc, no_adegan)` | `dict`, `int` | `None` | Menulis PNG ke `docs/adegan/` |
| `pipeline/render_adegan.py` | `render_semua()` | - | `None` | Render seluruh 8 adegan |
| `pipeline/siapkan_anotasi.py` | `buat_layer_garis_pantai()` | - | `Image` | Membaca shapefile pantai |
| `pipeline/siapkan_anotasi.py` | `muat_band_adegan(folder, kt, band)` | `str`, `tuple`, `str` | `(info, plane)` | Membaca HSD |
| `pipeline/siapkan_anotasi.py` | `siapkan_paket_adegan(sid, sat, kt, img_pantai)` | `str`, `str`, `tuple`, `Image` | `None` | Menulis GeoTIFF & GeoJSON |
| `pipeline/siapkan_anotasi.py` | `main()` | - | `None` | Menyiapkan paket anotasi |
| `pipeline/bungkus_smokeviz.py` | `parse_filename_meta(rel_path)` | `str` | `dict` metadata | Tidak ada |
| `pipeline/bungkus_smokeviz.py` | `read_uncompressed_tiff_float64(fpath)` | `Path` | `ndarray` float64 | Membaca TIFF |
| `pipeline/bungkus_smokeviz.py` | `read_uncompressed_tiff_int32(fpath)` | `Path` | `ndarray` int32 | Membaca TIFF |
| `pipeline/bungkus_smokeviz.py` | `quantize_channel_rational(ch_float, tol)` | `ndarray`, `float` | `(k_arr, d_arr)` | Tidak ada |
| `pipeline/bungkus_smokeviz.py` | `pack_truth_bitmask(truth_arr)` | `ndarray` | `ndarray` uint8 | Tidak ada |
| `pipeline/bungkus_smokeviz.py` | `unpack_truth_bitmask(bitmask)` | `ndarray` | `ndarray` int32 | Tidak ada |
| `pipeline/bungkus_smokeviz.py` | `reconstruct_data_float(k_arr, d_arr)` | `ndarray`, `ndarray` | `ndarray` float64 | Tidak ada |
| `pipeline/bungkus_smokeviz.py` | `compute_sha256(filepath)` | `Path` | `str` hex | Membaca berkas |
| `pipeline/bungkus_smokeviz.py` | `do_pack(data_dir, truth_dir, out_dir, shard_size=500)` | `Path`, `Path`, `Path`, `int` | `dict` ringkasan | Menulis shard `.tar.gz` |
| `pipeline/bungkus_smokeviz.py` | `do_verify(data_dir, truth_dir, pack_dir)` | `Path`, `Path`, `Path` | `dict` hasil verifikasi | Membaca shard & TIFF |
| `pipeline/bungkus_smokeviz.py` | `do_purge(verif_res, data_dir, truth_dir, ref_dir, manifest_dir)` | `dict`, 4×`Path` | `None` | Menghapus berkas terverifikasi |
| `pipeline/inferensi_hasil_dasbor.py` | `hitung_sha256(path)` | `Path` | `str` | Membaca berkas |
| `pipeline/inferensi_hasil_dasbor.py` | `hitung_luas_km2_mosaik(mask_biner)` | `ndarray` | `float` | Tidak ada |
| `pipeline/inferensi_hasil_dasbor.py` | `simpan_png_rgba(width, height, rgba_array, out_path)` | `int`, `int`, `ndarray`, `Path` | `None` | Menulis PNG RGBA |
| `pipeline/inferensi_hasil_dasbor.py` | `buat_overlay_pred_biner(pred_biner)` | `ndarray` | `ndarray` RGBA | Tidak ada |
| `pipeline/inferensi_hasil_dasbor.py` | `buat_overlay_probabilitas(prob_mosaic)` | `ndarray` | `ndarray` RGBA | Tidak ada |
| `pipeline/inferensi_hasil_dasbor.py` | `buat_overlay_label_konsensus(lbl_mosaic)` | `ndarray` | `ndarray` RGBA | Tidak ada |
| `pipeline/inferensi_hasil_dasbor.py` | `buat_overlay_selisih(pred_biner, lbl_mosaic, lb_mosaic)` | `ndarray`, `ndarray`, `ndarray` | `ndarray` RGBA | Tidak ada |
| `pipeline/inferensi_hasil_dasbor.py` | `muat_baseline_eksternal(scene_id, dir_hist)` | `str`, `Path` | `dict` | Membaca JSON histogram |
| `pipeline/inferensi_hasil_dasbor.py` | `jalankan_evaluasi_dan_gerbang(dir_fisik, dir_label, dir_ckpt, dir_man, toleransi=1e-3)` | 4×`Path`, `float` | `list` hasil 18 run | Inferensi PyTorch |
| `pipeline/inferensi_hasil_dasbor.py` | `terbitkan_artefak_dasbor(hasil_runs, out_dir, dir_hist)` | `list`, `Path`, `Path` | `None` | Menulis JSON & 72 PNG |
| `pipeline/inferensi_hasil_dasbor.py` | `main()` | - | `None` | Menjalankan penerbitan dasbor |
| `pipeline/galeri_hasil_dasbor.py` | `simpan_gambar_rgba(array_rgba, path)` | `ndarray`, `Path` | `None` | Menulis PNG |
| `pipeline/galeri_hasil_dasbor.py` | `buat_overlay_konsensus(label_arr, luar_bingkai_arr=None)` | `ndarray`, `ndarray\|None` | `ndarray` RGBA | Tidak ada |
| `pipeline/galeri_hasil_dasbor.py` | `buat_overlay_biner(mask_arr, warna_rgba)` | `ndarray`, `tuple` | `ndarray` RGBA | Tidak ada |
| `pipeline/galeri_hasil_dasbor.py` | `buat_overlay_selisih(pred_arr, label_arr)` | `ndarray`, `ndarray` | `ndarray` RGBA | Tidak ada |
| `pipeline/galeri_hasil_dasbor.py` | `hasilkan_galeri_semua(out_base)` | `Path` | `dict` indeks galeri | Menulis PNG & `index_galeri.json` |
| `pipeline/navigasi_ahi.py` | `latlon_ke_col_line(info, lat, lon)`, `col_line_ke_latlon(info, col, line)`, `resampel_ke_grid(info, plane, bbox, grid_shape, metode="bilinear")`, `penjaga_grid_rektifikasi(info, grid_shape, bbox, ambang_deg=0.01, label="")` | `dict`, `ndarray`/koordinat, `tuple` | `(col, line, valid)` / `(lat, lon, valid)` / `ndarray` / `dict` | Tidak ada (NumPy murni) |
| `pipeline/gelombang2.py` | `siapkan_paket_anotasi_wilayah(sc, out_root)`, `jalankan_gelombang2()`, `main()` | `dict`, `Path` | `dict` / `Path` | Unduh 4 adegan, bangun `dataset_p3b_fisik_v1` & paket QGIS A/B |
| `pipeline/smoke_to_source.py` | `arah_gerak_asap_deg`, `selisih_sudut_deg`, `jarak_dan_bearing_wgs84`, `ekstrak_titik_asap_dari_topeng`, `ekstrak_titik_asap_dari_geojson`, `cari_tepi_hulu`, `parse_waktu_firms_utc`, `peringkat_hotspot_hulu`, `bangun_json_dasbor_hulu` | topeng/GeoJSON, hotspot, angin km/h & arah asal | `float` / `tuple` / `dict` (`RankedSource`) | Tidak ada (fungsi murni tanpa jaringan) |
| `pipeline/jalankan_terkini.py` | `pgw_dari_kotak`, `cari_scene_terbaru_h9`, `olah_h9_ke_grid_dan_otsu`, `ambil_angin_open_meteo_forecast`, `saring_hotspot_24_jam`, `jalankan_terkini`, `main` | `wilayah`, `out_path`, `raw_dir`, argumen CLI | `dict` payload JSON (`RankedSource`) / kode keluar | Listing S3 H9, unduh HSD ke `DATA_ROOT`, Open-Meteo Forecast, FIRMS NRT (`days=2` lalu saring 24 jam UTC bila `FIRMS_MAP_KEY` tersedia), tulis JSON lokal |
| `pipeline/kerawanan.py` | `muat_konfigurasi_kerawanan`, `hitung_sha256_konfigurasi`, `bangun_grid_sel`, `normalisasi_confidence_viirs`, `saring_confidence_viirs`, `agregasi_hotspot_harian_ke_grid`, `hitung_riwayat_hotspot_30h`, `agregasi_jam_ke_harian_utc`, `hitung_defisit_dan_cdd`, `hitung_parameter_normalisasi`, `normalisasi_satu_nilai`, `normalisasi_komponen`, `hitung_skor_gabungan`, `hitung_ambang_kelas`, `tetapkan_kelas`, `hitung_klimatologi_b2`, `pelajari_pemetaan_kuantil`, `terapkan_pemetaan_kuantil`, `terapkan_pemetaan_kuantil_berpenanda`, `unduh_firms_rentang_bercache`, `ambil_open_meteo_hourly_batch`, `unduh_cds_era5_bulanan`, `baca_netcdf_cds_ke_harian`, `hitung_baris_fitur_sel`, `bangun_payload_kerawanan_harian` | `cfg`, grid `0,25°`, cuaca per jam UTC, hotspot `VIIRS_NOAA20_SP/NRT` | `dict` / `ndarray` / `float\|None` / `Path` | Unduh & cache lokal di `DATA_ROOT/kerawanan_cache/` (tanpa mencetak kunci FIRMS atau membaca `.cdsapirc`) |
| `pipeline/jalankan_kerawanan.py` | `jalankan_kerawanan`, `main` | `wilayah`, `out_path`, `config_path`, `tanggal_terbit` | `dict` JSON `kerawanan_v1` / kode keluar | Panggil Open-Meteo Forecast (`models=ecmwf_ifs`), FIRMS `VIIRS_NOAA20_NRT`, tulis `kerawanan_<wilayah>.json` |

#### Modul `eval/`

| Berkas | Fungsi Publik & Parameter | Masukan | Keluaran | Efek Samping |
| :--- | :--- | :--- | :--- | :--- |
| `eval/validasi_anotasi.py` | `baca_kelas_protokol(path_md)` | `Path` | `dict` pemetaan kelas | Membaca MD |
| `eval/validasi_anotasi.py` | `baca_pgw(path_pgw)` | `Path` | `tuple` 6 float | Membaca `.pgw` |
| `eval/validasi_anotasi.py` | `geometri_valid(geom)` | `dict` GeoJSON | `(bool, str)` | Tidak ada |
| `eval/validasi_anotasi.py` | `batas_adengan(pgw, lebar, tinggi)` | `tuple`, `int`, `int` | `tuple` bbox | Tidak ada |
| `eval/validasi_anotasi.py` | `geometri_dalam_batas(geom, batas)` | `dict`, `tuple` | `bool` | Tidak ada |
| `eval/validasi_anotasi.py` | `geo_ke_px(lon, lat, pgw)` | `float`, `float`, `tuple` | `(float, float)` | Tidak ada |
| `eval/validasi_anotasi.py` | `raster_geometri(geom, pgw, lebar, tinggi)` | `dict`, `tuple`, `int`, `int` | `ndarray` bool | Tidak ada |
| `eval/validasi_anotasi.py` | `muat_mask_png(path_png)` | `Path` | `ndarray` | Membaca PNG |
| `eval/validasi_anotasi.py` | `analisis_adengan(folder, kelas_map, geojson_paths)` | `Path`, `dict`, `list` | `dict` statistik | Membaca GeoJSON/PNG |
| `eval/validasi_anotasi.py` | `hitung_iou_mask(mask1, mask2)` | 2×`ndarray` | `float` | Tidak ada |
| `eval/validasi_anotasi.py` | `periksa_kemiripan_geometri_adegan(daftar_analisis, ambang_iou=0.45)` | `list`, `float` | `list` peringatan | Tidak ada |
| `eval/validasi_anotasi.py` | `tulis_laporan(daftar_adengan, kelas_map, path_md, properti_asumsi)` | `list`, `dict`, `Path`, `list` | `None` | Menulis laporan MD |
| `eval/validasi_anotasi.py` | `main()` | - | `None` | Menjalankan validasi |
| `eval/kesepakatan.py` | `muat_mask_geojson(geojson_path, pgw, lebar, tinggi, filter_id=None, abaikan_ragu=False)` | `Path`, `tuple`, `int`, `int`, `Any`, `bool` | `ndarray` bool | Membaca GeoJSON |
| `eval/kesepakatan.py` | `hitung_metrik_kesepakatan(mask_a, mask_b)` | 2×`ndarray` | `dict` metrik | Tidak ada |
| `eval/kesepakatan.py` | `geser_mask(mask, dx, dy)` | `ndarray`, `int`, `int` | `ndarray` | Tidak ada |
| `eval/kesepakatan.py` | `cari_geseran_terbaik(mask_a, mask_b, rentang=12)` | 2×`ndarray`, `int` | `dict` hasil geser | Tidak ada |
| `eval/kesepakatan.py` | `hitung_sensitivitas_toleransi(mask_a, mask_b, filter_size=3)` | 2×`ndarray`, `int` | `dict` | Tidak ada |
| `eval/kesepakatan.py` | `buat_peta_ketidaksepakatan(mask_a, mask_b, out_png_path)` | 2×`ndarray`, `Path` | `None` | Menulis PNG |
| `eval/kesepakatan.py` | `analisis_kesepakatan(path_a, path_b, path_pgw, out_png_path, label)` | 4×`Path`, `str` | `dict` | Menulis PNG |
| `eval/kesepakatan.py` | `main()` | - | `None` | Menulis laporan |
| `eval/kesepakatan_anotasi.py` | `validasi_berkas_geojson(geojson_path, pgw, lebar, tinggi, batas=None, min_piksel=4)` | `Path`, `list`, `int`, `int` | `dict` hasil validasi | Membaca GeoJSON (read-only) |
| `eval/kesepakatan_anotasi.py` | `bangun_mask_konsensus(mask_a, mask_b)` | 2×`ndarray` bool | `ndarray` uint8 (`0/1/255`) | Tidak ada |
| `eval/kesepakatan_anotasi.py` | `hitung_cohens_kappa(mask_a, mask_b)` | 2×`ndarray` bool | `float \| None` | Tidak ada |
| `eval/kesepakatan_anotasi.py` | `hitung_ringkasan_kesepakatan(mask_a, mask_b)` | 2×`ndarray` bool | `dict` metrik | Tidak ada |
| `eval/kesepakatan_anotasi.py` | `muat_daftar_pengecualian(path_json)` | `Path` | `set[str]` ID adegan | Membaca JSON daftar pengecualian |
| `eval/kesepakatan_anotasi.py` | `evaluasi_paket_gelombang2(akar_paket, dir_keluaran=None, kecualikan=None, perlakukan_ragu_sebagai_asap=False)` | `Path`, `Path \| None`, `set \| None`, `bool` | `dict` ringkasan | Opsional menulis `.npz`/`.json` ke luar git |
| `eval/konsensus.py` | `baca_pgw_fleksibel(pgw_input)` | `Path \| str` | `tuple` 6 float | Membaca `.pgw` |
| `eval/konsensus.py` | `muat_mask_pasti_dan_ragu(geojson_path, pgw, lebar, tinggi)` | `Path`, `tuple`, `int`, `int` | `(ndarray pasti, ndarray ragu)` | Membaca GeoJSON |
| `eval/konsensus.py` | `bangun_label_konsensus(path_a, path_b, path_pgw, lebar, tinggi)` | 3×`Path`, `int`, `int` | `dict` (`label`, statistik) | Tidak ada |
| `eval/konsensus.py` | `simpan_label_png(label_array, out_png_path)` | `ndarray`, `Path` | `None` | Menulis PNG |
| `eval/konsensus.py` | `jalankan_konsensus_adegan(adegan_dir, out_dir)` | 2×`Path` | `dict` | Menulis PNG & JSON |
| `eval/konsensus.py` | `main()` | - | `None` | Menjalankan semua adegan |
| `eval/registrasi_label.py` | `warp_affine_nearest(arr_source, sx, tx, sy, ty, H, W, cval=255)` | `ndarray`, 4×`float`, 2×`int`, `int` | `(ndarray, ndarray luar)` | Tidak ada |
| `eval/registrasi_label.py` | `warp_affine_bilinear(arr_source, sx, tx, sy, ty, H, W)` | `ndarray`, 4×`float`, 2×`int` | `ndarray` | Tidak ada |
| `eval/registrasi_label.py` | `muat_citra_P_dari_git(scene_id, commit="5064f3c")` | `str`, `str` | `ndarray` | Menjalankan `git show` |
| `eval/registrasi_label.py` | `muat_citra_N(scene_id, render_dir)` | `str`, `Path` | `ndarray` | Membaca PNG |
| `eval/registrasi_label.py` | `rakit_citra_D_dari_dataset_v3(scene_id, dataset_dir)` | `str`, `Path` | `ndarray` | Membaca `.npz` |
| `eval/registrasi_label.py` | `evaluasi_4a_N_vs_D(scene_id)` | `str` | `dict` korelasi | Membaca citra |
| `eval/registrasi_label.py` | `ncc_window(T, C)` | 2×`ndarray` | `ndarray` | Tidak ada |
| `eval/registrasi_label.py` | `cari_subpixel_ncc(arr_N, arr_P, xc, yc, hw=24, search_r=15)` | 2×`ndarray`, 4×`int` | `(dx, dy, skor)` | Tidak ada |
| `eval/registrasi_label.py` | `estimasi_transformasi_P_ke_N(arr_N, arr_P, hw=24, search_r=15)` | 2×`ndarray`, 2×`int` | `dict` parameter affine | Tidak ada |
| `eval/registrasi_label.py` | `uji_sintetis_4c()` | - | `dict` | Uji internal |
| `eval/registrasi_label.py` | `warp_mask_dan_bentuk_konsensus(scene_id, aff_params, out_png_dir)` | `str`, `dict`, `Path` | `dict` | Menulis PNG |
| `eval/registrasi_label.py` | `potong_ke_patch_dataset(scene_id, lbl_warp, mask_a_warp, mask_b_warp, luar_bingkai, out_dir)` | `str`, 4×`ndarray`, `Path` | `list` patch | Menulis `.npz` label |
| `eval/registrasi_label.py` | `buat_outline_2px(mask_biner)` | `ndarray` | `ndarray` | Tidak ada |
| `eval/registrasi_label.py` | `buat_gambar_registrasi_3_kolom(scene_id, aff_params, out_dir)` | `str`, `dict`, `Path` | `None` | Menulis PNG |
| `eval/registrasi_label.py` | `buat_gambar_patch_cek_2x3(scene_id, out_dir)` | `str`, `Path` | `None` | Menulis PNG |
| `eval/registrasi_label.py` | `jalankan_seluruh_alur()` | - | `dict` | Eksekusi registrasi penuh |
| `eval/histogram_kelas.py` | `hitung_ambang_otsu(data, nbins=256, rtol=1e-9, atol=0.0)` | `ndarray`, `int`, 2×`float` | `(float ambang, dict)` | Tidak ada |
| `eval/histogram_kelas.py` | `hitung_wasserstein(u, v)` | 2×`ndarray` | `float` | Tidak ada |
| `eval/histogram_kelas.py` | `hitung_bhattacharyya(p, q)` | 2×`ndarray` | `(float bc, float db, float h)` | Tidak ada |
| `eval/histogram_kelas.py` | `hitung_histogram_bin_tetap(data, jenis_kanal)` | `ndarray`, `str` | `(counts, edges)` | Tidak ada |
| `eval/histogram_kelas.py` | `muat_dan_rekonstruksi_mozaik(scene_id, label_dir, fisik_dir)` | `str`, 2×`Path` | `dict` mozaik | Membaca `.npz` |
| `eval/histogram_kelas.py` | `proses_adegan_dan_kanal(mozaik, out_dir)` | `dict`, `Path` | `dict` | Menulis CSV & JSON |
| `eval/histogram_kelas.py` | `buat_panel_png(...)` | mozaik & stats | `None` | Menulis PNG |
| `eval/histogram_kelas.py` | `hitung_rincian_hanya_b_awan_dingin_per_patch(scene_id, label_dir, fisik_dir)` | `str`, 2×`Path` | `dict` | Membaca `.npz` |
| `eval/histogram_kelas.py` | `buat_overlay_hanya_b_awan_dingin(mozaik, out_dir)` | `dict`, `Path` | `None` | Menulis PNG |
| `eval/histogram_kelas.py` | `jalankan_seluruh_analisis()` | - | `None` | Eksekusi penuh |
| `eval/metrik.py` | `hitung_metrik_biner(y_pred, y_true, threshold=0.5, ragu_mask=None, valid_mask=None)` | `ndarray`, `ndarray`, `float`, 2×`ndarray\|None` | `dict` metrik | Tidak ada |
| `eval/metrik.py` | `rakit_mosaik_adegan(patch_list, scene_shape, default_fill=0.0)` | `list`, `tuple`, `float` | `ndarray` | Tidak ada |
| `eval/metrik.py` | `rekap_metrik_per_seed(hasil_per_seed)` | `list[dict]` | `dict` mean±std | Tidak ada |
| `eval/metrik.py` | `rekap_metrik_per_kejadian(hasil_per_kejadian)` | `list[dict]` | `dict` | Tidak ada |
| `eval/analisis_rasterisasi.py` | `raster_geometri_r1(geom, pgw, lebar, tinggi)` | `dict`, `tuple`, 2×`int` | `ndarray` bool | Tidak ada |
| `eval/analisis_rasterisasi.py` | `muat_mask_geojson_varian(geojson_path, pgw, lebar, tinggi, varian)` | `Path`, `tuple`, 2×`int`, `str` | `ndarray` | Membaca GeoJSON |
| `eval/analisis_rasterisasi.py` | `muat_mask_pasti_dan_ragu_varian(geojson_path, pgw, lebar, tinggi, varian)` | `Path`, `tuple`, 2×`int`, `str` | `(pasti, ragu)` | Membaca GeoJSON |
| `eval/analisis_rasterisasi.py` | `bangun_label_konsensus_varian(path_a, path_b, path_pgw, lebar, tinggi, varian)` | 3×`Path`, 2×`int`, `str` | `dict` | Tidak ada |
| `eval/analisis_rasterisasi.py` | `verifikasi_sintetis()`, `hitung_piksel_per_adegan(...)`, `hitung_iou_ab(...)`, `hitung_konsensus_per_adegan(...)`, `hitung_iou_r0_vs_r1_pasti(...)`, `hitung_baseline_deterministik_r1(...)`, `terapkan_kriteria_material(...)`, `tabel_piksel_mask`, `tabel_konsensus`, `tabel_iou_ab`, `tabel_iou_r0_r1_pasti`, `tabel_baseline`, `tabel_temuan_material`, `jalankan_analisis()`, `main()` | parameter sesuai analisis R0 vs R1 | `dict` / `str` / `None` | Menulis laporan R0 vs R1 |
| `eval/analisis_fase1b.py` | `hitung_mean_std(values, ddof=1)`, `muat_data_fase1b(folder_hasil)`, `verifikasi_konsistensi_iou(runs_dict)`, `buat_tabel_e0`, `buat_tabel_e1_agregat`, `buat_tabel_e1_detail`, `buat_tabel_pembanding_pilot_fase1b`, `buat_tabel_e2`, `buat_tabel_e3`, `buat_tabel_durasi`, `main()` | `list`, `Path`, `dict` | `tuple` / `dict` / `str` | Membaca JSON Fase 1b |
| `eval/analisis_e4.py` | `hitung_sha256`, `hitung_mean_std`, `verifikasi_keutuhan_pra_e4`, `muat_data_pilot`, `tentukan_status_fraksi`, `analisis_18_run_e4`, `buat_tabel_18_run`, `buat_tabel_ringkasan_per_fold`, `buat_tabel_fraksi_prediksi`, `buat_tabel_perbandingan_fraksi`, `buat_tabel_pembanding_baseline`, `buat_tabel_e4_vs_e1_b_fold1`, `main()` | parameter manifest E4 & pilot | `dict` / `str` / `None` | Verifikasi integritas & tulis tabel |
| `eval/ringkasan_fase1_1b.py` | `hitung_mean_std`, `muat_data_lengkap`, `buat_tabel_hasil_utama`, `buat_tabel_e0`, `buat_tabel_e1`, `buat_tabel_e2`, `buat_tabel_e3`, `buat_tabel_e4`, `buat_tabel_kesepakatan`, `buat_tabel_sensitivitas_rasterisasi`, `buat_tabel_pernyataan`, `buat_dokumen_lengkap`, `simpan_laporan`, `main()` | `Path` dir pilot & fase1b | `str` / `None` | Menulis laporan ringkasan |
| `eval/evaluasi_c2.py` | `muat_checkpoint_aman`, `bangun_dan_muat_model_c2`, `konversi_logit_ke_varian_c2`, `evaluasi_c2_pada_kalteng`, `main()` | `Path`, `dict`, `ndarray`, `Module` | `dict` / `int` | Evaluasi *zero-shot* C2 & tulis JSON lokal |
| `eval/studi_kasus_hulu.py` | `muat_topeng_konsensus_g2`, `muat_hotspot_cache_csv`, `ambil_angin_open_meteo_archive`, `jalankan_studi_kasus_hulu`, `main()` | `Path`, `str`, koordinat sentroid | `ndarray` / `list` / `dict` / `int` | Panggil Open-Meteo Archive, tulis JSON/PNG lokal & `web/public/hulu/studi_kasus_g2.json` |
| `eval/sensitivitas_hulu.py` | `hitung_jaccard_top_k`, `hitung_spearman_peringkat`, `evaluasi_sensitivitas_adegan`, `jalankan_analisis_sensitivitas`, `main()` | daftar kandidat, variasi parameter, `Path` | `float` / `float\|None` / `dict` / `int` | Menulis JSON sensitivitas di folder `laporan_lokal` (luar git) |
| `eval/backtest_kerawanan.py` | `verifikasi_kunci_protokol`, `hitung_roc_auc`, `hitung_pr_auc`, `bootstrap_metrik_berpasangan`, `hitung_precision_recall_kelas`, `hitung_frekuensi_per_kelas_bootstrap`, `hitung_episode_independen`, `mode_unduh_awal`, `mode_cek_cds_vs_om`, `mode_cek_bias_2022`, `mode_fit_awal`, `mode_unduh_uji`, `mode_uji`, `main` | `--mode`, `config_path`, `protocol_path`, `cache_dir`, `out_dir` | `dict` metrik / `str` SHA-256 / `int` | Unduh cache CDS/FIRMS/Open-Meteo HF 2022, tulis `config/kerawanan.json` (saat `cek-bias-2022`/`fit-awal`), dan tulis laporan lokal |
| `eval/analisis_flagged.py` | `check_flagged()` | - | `None` | Audit berkas flagged |
| `eval/cari_kosong.py` | `cari_potongan_kosong()` | - | `None` | Cek patch kosong |
| `eval/siapkan_purge.py` | `siapkan_referensi_dan_manifest()` | - | `None` | Menulis manifest purge |
| `eval/hapus_sesuai_manifest.py` | `eksekusi_penghapusan()` | - | `None` | Menghapus sesuai manifest |
| `eval/verifikasi_post_purge.py` | `verifikasi_paket_post_purge()` | - | `None` | Verifikasi pasca-hapus |
| `eval/tabel_statistik_p3a.py` | `laut_mask`, `tabel_dari_dataset`, `tulis_md`, `main()` | `Path`, `dict` | `ndarray` / `list` / `None` | Menulis statistik P3a |

#### Modul `pilot/`

| Berkas | Fungsi / Kelas Publik & Parameter | Masukan | Keluaran | Efek Samping |
| :--- | :--- | :--- | :--- | :--- |
| `pilot/dataset.py` | `render_himawari_rgb(features, max_ref=0.75, gamma=1.2)` | `ndarray`, 2×`float` | `ndarray` `(3, H, W)` float32 | Tidak ada |
| `pilot/dataset.py` | `get_loeo_folds(scenes=None)` | `list[str] \| None` | `list[dict]` 3 lipatan | Tidak ada |
| `pilot/dataset.py` | `class HimawariPilotDataset` | `patch_list`, `label_dir`, `fisik_dir`, `scenario`, `augment`, `synthetic_data` | `dict` (`image`, `mask`, `luar_bingkai`, `patch_id`, `scene_id`) | Membaca `.npz` |
| `pilot/dataset.py` | `hitung_fraksi_nol_penuh(img_uint8)` | `ndarray` | `float` | Tidak ada |
| `pilot/dataset.py` | `get_smokeviz_temporal_split(samples, train_ratio=0.8)` | `list`, `float` | `(train_samples, val_samples)` | Tidak ada |
| `pilot/dataset.py` | `class SmokeVizDataset` | `shard_paths`, `max_zero_frac=0.05`, `...` | `dict` (`image`, `mask`) | Membaca shard `.tar.gz` |
| `pilot/model.py` | `class DoubleConv`, `class SimpleUNet`, `get_unet_model(encoder_name="resnet18", in_channels=3, classes=1, encoder_weights=None, force_simple=False)` | `str`, 2×`int`, `str\|None`, `bool` | `nn.Module` | Tidak ada |
| `pilot/cetak_tabel_unet.py` | `cetak_tabel_arsitektur_unet(in_channels=3)`, `main()` | `int` | `dict` ringkasan bentuk & parameter | Mencetak tabel ke stdout |
| `pilot/metrik.py` | `hitung_metrik_biner(pred_biner, target_biner, valid_mask)` | 3×`ndarray` | `dict` (IoU, Dice, P, R, TP/FP/FN/TN) | Tidak ada |
| `pilot/metrik.py` | `rakit_mosaik_prediksi_460x640(patch_probs, slices)` | `list[ndarray]`, `list[tuple]` | `ndarray` `(460, 640)` | Tidak ada |
| `pilot/metrik.py` | `rakit_mosaik_label_460x640(patch_labels, patch_luar_bingkai, slices)` | 2×`list[ndarray]`, `list[tuple]` | `(lbl_mosaic, lb_mosaic)` | Tidak ada |
| `pilot/metrik.py` | `evaluasi_mosaik_dua_skenario(pred_prob_mosaic, lbl_mosaic, luar_bingkai_mosaic, threshold=0.5)` | 3×`ndarray`, `float` | `dict` skenario (i) & (ii) | Tidak ada |
| `pilot/latih.py` | `class BCEDiceLoss(ignore_index=255, bce_weight=0.5, smooth=1.0)` | `logits`, `targets` | `Tensor` skalar | Tidak ada |
| `pilot/latih.py` | `save_checkpoint(state, checkpoint_dir, filename, is_best=False)` | `dict`, `Path`, `str`, `bool` | `Path` | Menulis `.pth` |
| `pilot/latih.py` | `load_checkpoint(checkpoint_path, model, optimizer=None, scheduler=None)` | `Path`, `Module`, ... | `int` epoch | Memuat `.pth` |
| `pilot/latih.py` | `generate_run_manifest(...)` | metadata run & metrik | `Path` | Menulis JSON manifest |
| `pilot/latih.py` | `catat_log_csv(log_path, baris)` | `Path`, `dict` | `None` | Menulis/append CSV |
| `pilot/latih.py` | `latih_satu_epoch(model, dataloader, optimizer, criterion, device)` | `Module`, `DataLoader`, ... | `float` loss rata-rata | Pembaruan bobot |
| `pilot/latih.py` | `evaluasi_loss(model, dataloader, criterion, device)` | `Module`, `DataLoader`, ... | `float` loss | Tidak ada |
| `pilot/latih.py` | `evaluasi_mosaik_adegan(...)` | `Module`, `patch_list`, `scene_id`, ... | `dict` metrik | Inferensi mozaik |
| `pilot/latih.py` | `evaluasi_iou_latih(...)` | `Module`, `train_patches`, ... | `float` IoU latih | Inferensi patch latih |
| `pilot/latih.py` | `simpan_kurva_json(kurva_data, run_id, kurva_dir)` | `list`, `str`, `Path` | `Path` | Menulis `kurva_<run_id>.json` |
| `pilot/latih.py` | `jalankan_uji_asap`, `jalankan_pralatih_smokeviz`, `jalankan_skenario_a`, `jalankan_finetune_b`, `jalankan_evaluasi_c_zeroshot`, `agregasi_dan_simpan_evaluasi_mosaik`, `periksa_kelengkapan_hasil`, `muat_pembanding_g2_dari_laporan`, `evaluasi_eksternal_g2`, `jalankan_skenario_a_eksternal_g2` | `config`, `device`, direktori data | `dict` / `bool` | Melatih & simpan bobot/manifest |
| `pilot/fase1b.py` | `get_waktu_utc_iso()`, `get_git_commit_hash()`, `get_hardware_info(device)`, `hitung_sha256_berkas(file_path, normalisasi_crlf=True)`, `verifikasi_integritas_modul(pilot_dir, expected_hashes)`, `verifikasi_evaluator_ragu_255(evaluator_func)` | `device`, `Path`, `dict` | `str` / `dict` / `bool` | Verifikasi integritas |
| `pilot/s1b_uji_kecepatan_kaggle_sel.py` | `daftar_objek_s3_himawari(sat, date_str, hhmm)`, `pilih_satu_objek_kecil(keys, band=13, seg='S0610')`, `uji_kecepatan_aws_himawari(...)` | parameter slot AWS Himawari publik | `list[str]` / `str` / `dict` laju unduh | HTTP GET satu objek (~6 MB) ke berkas sementara yang langsung dihapus (tanpa token) |
| `pilot/fase1b.py` | `evaluasi_val_smokeviz`, `rekalibrasi_batchnorm`, `tukar_buffer_batchnorm`, `catat_log_loss_epoch`, `latih_himawari_langkah` | model/ckpt, dataloader, config | `dict` metrik | Update BN / latih langkah |
| `pilot/plot_kurva.py` | `muat_semua_kurva(kurva_dir)`, `agregasi_kurva_per_fold_skenario(records)`, `plot_kurva_grid(kurva_dir, out_png, metrik_uji)`, `plot_perbandingan_eksternal_g2(ringkasan_atau_path, out_png, laporan_pembanding_path=None)`, `main(argv=None)` | `Path`, `list[dict]`, `str` | `list` / `dict` / `Path` | Menulis PNG grid kurva & grafik batang G2 |
| `pilot/statistik_domain.py` | `hitung_statistik_larik`, `hitung_fraksi_kelas`, `hitung_wasserstein`, `ekstrak_piksel_himawari`, `ekstrak_piksel_smokeviz`, `rakit_dan_simpan_panel`, `main()` | `ndarray`, `Path`, `int` | `dict` / `float` / `None` | Menulis panel statistik |
| `pilot/siapkan_paket_drive.py` | `hitung_sha256`, `inventarisasi_direktori`, `siapkan_manifest_paket`, `main()` | `Path`, `str` | `str` / `list` / `dict` | Menulis manifest paket Drive |
| `pilot/make_notebook.py`, `pilot/make_fase1b_notebook.py` | `generate_colab_notebook(output_path)`, `main()`, `generate_fase1b_notebook(output_path)` | `Path` | `Path` | Menulis `.ipynb` |

---

### E.2 API Eksternal yang Dipakai

Inventaris lengkap seluruh API eksternal dan *endpoint* dasbor internal (parameter, format keluaran, batas laju, lisensi, dan tempo pembaruan resmi) didokumentasikan di [`docs/DAFTAR_API.md`](DAFTAR_API.md), serta panduan uji dan pemantauan berkala di [`docs/PANDUAN_UJI_API.md`](PANDUAN_UJI_API.md). Sumber lisensi dan atribusi dikutip dari `THIRD_PARTY_NOTICES.md` dan `docs/DESAIN_TITIK_PANAS_HULU.md`. **Berkas `.env` tidak pernah dibaca atau disalin; hanya nama variabel dari `.env.example` dan `pipeline/config.py` yang disebut.**

| Layanan | Endpoint / Bucket | Parameter Penting | Bentuk Respons | Autentikasi | Lisensi & Atribusi (`THIRD_PARTY_NOTICES.md`) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **AWS S3 Himawari** (`pipeline/unduh_pilot_8_adegan.py`, `pipeline/pipeline_h9.py`) | `https://noaa-himawari8.s3.amazonaws.com/` & `https://noaa-himawari9.s3.amazonaws.com/` | `AHI-L1b-FLDK/YYYY/MM/DD/HHMM/HS_H08\|H09_YYYYMMDD_HHMM_Bxx_FLDK_Rxx_Sxxxx.DAT.bz2` | Biner HSD terkompresi bzip2 (`.DAT.bz2`); listing XML S3 | Tanpa akun (publik) | JMA/NOAA Open Data: wajib atribusi JMA/NOAA, dilarang menyatakan endorsement, data olahan tidak boleh disebut asli. |
| **NASA FIRMS** (`pipeline/unduh_hotspot_firms.py`) | `https://firms.modaps.eosdis.nasa.gov/api/area/csv/{MAP_KEY}/{source}/{area}/{days}/{date_str}` | `source` (`VIIRS_NOAA20_NRT`, `VIIRS_NOAA21_NRT`, `VIIRS_SNPP_SP`), `area` (`min_lon,min_lat,max_lon,max_lat`), `days`, `date_str` | CSV baris deteksi (`latitude`, `longitude`, `acq_date`, `acq_time`, `confidence`, `frp`, `satellite`) | Variabel lingkungan `FIRMS_MAP_KEY` (dari `.env` / `.env.example`) | NASA Full & Open Data Policy; wajib atribusi NASA FIRMS / LANCE / ESDIS. |
| **Open-Meteo** (`docs/DESAIN_TITIK_PANAS_HULU.md`) | `https://api.open-meteo.com/v1/forecast` & `https://archive-api.open-meteo.com/v1/archive` | `latitude`, `longitude`, `hourly=wind_speed_10m,wind_direction_10m` | JSON deret waktu per jam | Tanpa kunci API (rate limit berlaku) | **CC BY 4.0** untuk data API; kode server `AGPLv3` **dilarang disalin** ke repo. |
| **Copernicus CDS ERA5 / ERA5-Land** (`docs/DESAIN_TITIK_PANAS_HULU.md`) | Copernicus Climate Data Store API (`reanalysis-era5-single-levels`, `reanalysis-era5-land`) | Variabel angin 10 m (`u10`, `v10`), tanggal, jam UTC, bounding box | GRIB / NetCDF | Kunci/akun CDS (`~/.cdsapirc`) | **Copernicus License (CC BY 4.0)** dengan atribusi Copernicus C3S & DOI dataset. |
| **Bucket SmokeViz** (`THIRD_PARTY_NOTICES.md`, `docs/IZIN_SMOKEVIZ.md`, `pipeline/bungkus_smokeviz.py`) | `https://noaa-gsl-experimental-pds.s3.amazonaws.com/?prefix=SmokeViz/&delimiter=/` | Subprefiks `SmokeViz/data/` dan `SmokeViz/truth/` (tahun 2018–2023) | Pasangan TIFF tanpa kompresi (float64 & int32) | Tanpa akun (publik) | **CC BY 4.0 (`docs/IZIN_SMOKEVIZ.md`, pembaruan 2026-12-16)**: boleh dipakai, dimodifikasi, dan didistribusikan ulang untuk akademik, komersial, maupun operasional dengan atribusi CC BY 4.0 dan sitasi makalah (Koki dkk., NeurIPS 2025); repositori Git tetap tidak meng-commit data mentah demi efisiensi ukuran. |

---

### E.3 Keluaran API: Format Nyata dan Hasil Pemantauan 24 Jam

Subbab ini merangkum bentuk keluaran nyata dari masing-masing API serta hasil pemantauan 24 jam yang tercatat di [`docs/laporan/2026-12-08_ringkasan-pantau-api.md`](laporan/2026-12-08_ringkasan-pantau-api.md).

#### A. NASA FIRMS (CSV `VIIRS_NOAA20_NRT`)
Format CSV Area API (`https://firms.modaps.eosdis.nasa.gov/api/area/csv/...`) mengembalikan kolom berikut (**[Literatur]** / **[Terukur]**):

| Kolom | Arti & Satuan | Contoh Terukur (`2026-12-09`, Riau `97.5,-2.6,106.5,2.4`) |
| :--- | :--- | :--- |
| `latitude`, `longitude` | Koordinat pusat piksel titik panas (derajat) | `-2.18305`, `102.88715` |
| `bright_ti4` | Suhu kecerahan kanal I-4 VIIRS (Kelvin) | `336.04` |
| `scan`, `track` | Ukuran piksel arah *scan* dan *track* (km) | `0.52`, `0.5` |
| `acq_date`, `acq_time` | Tanggal (`YYYY-MM-DD`) dan waktu akuisisi `HHMM` UTC (`709` = `07:09 UTC`) | `2026-12-09`, `709` |
| `satellite`, `instrument` | Kode satelit (`N20` = NOAA-20) dan instrumen (`VIIRS`) | `N20`, `VIIRS` |
| `confidence`, `version` | Tingkat keyakinan (`l`/`n`/`h`) dan versi pemrosesan | `n`, `2.0NRT` |
| `bright_ti5`, `frp` | Suhu kecerahan kanal I-5 (K) dan *Fire Radiative Power* (MW) | `287.32`, `5.34` |
| `daynight` | Flag siang/malam (`D` / `N`) | `D` |

Contoh baris mentah terukur (**[Terukur]**):
`-2.18305,102.88715,336.04,0.52,0.5,2026-12-09,709,N20,VIIRS,n,2.0NRT,287.32,5.34,D`

#### B. Open-Meteo (JSON `/v1/forecast`)
Respons JSON memuat metadata lokasi (`latitude`, `longitude`, `elevation`), `current_units`, dan objek `current` (`time`, `interval`, `wind_speed_10m` dalam `km/h` bawaan atau `m/s` bila `wind_speed_unit=ms`, `wind_direction_10m` dalam derajat). Pada pemanggilan contoh untuk koordinat `(-1.5, 113)` sekitar pukul `13:28 UTC`, nilai `current.time` yang dikembalikan adalah `13:15Z` (**[Terukur]**).

Halaman dokumentasi parameter Open-Meteo (`https://open-meteo.com/en/docs`, `HTTP 200`) hanya mencantumkan *"Wind direction at 10, 80, 120 or 180 meters above ground"* dalam derajat (`°`), sedangkan definisi matematisnya terverifikasi langsung pada kode sumber resmi Open-Meteo (`https://raw.githubusercontent.com/open-meteo/open-meteo/main/Sources/App/Helper/Meteorology.swift`, `HTTP 200`, baris 18–39): fungsi `windirection` menghitung `atan2(u, v).radiansToDegrees + 180` dan fungsi `oceanCurrentDirection` (*"Calculate the direction a current is flowing towards from its vector components"*) memanggil `windirectionFast(...).map(oppositeDirection)` (menambah $+180^\circ$). Dengan demikian, `wind_direction_10m` terverifikasi menggunakan konvensi meteorologi standar yaitu arah **asal** tiupan angin, sedangkan asap/aliran bergerak ke arah berlawanan (`+180` derajat) (**[Literatur]**).

#### C. AWS S3 Himawari-9 (`noaa-himawari9`)
Endpoint listing S3 mengembalikan XML (`ListBucketResult`), sedangkan objek data berformat biner HSD (*Himawari Standard Data*) terkompresi `bzip2` dengan pola nama `HS_H09_YYYYMMDD_HHMM_Bnn_FLDK_Rnn_Sxxyy.DAT.bz2`. Contoh terukur: `HS_H09_20261209_1300_B01_FLDK_R10_S0110.DAT.bz2` (observasi `13:00 UTC`, kanal `B01`, cakupan penuh `FLDK`, segmen `01` dari `10`, ukuran tipikal ~1,6–2,3 MB, `LastModified` `13:10:55Z` sehingga tersedia ~11 menit setelah stempel observasi) (**[Terukur]**). Berdasarkan dokumen resmi **JMA Himawari Standard Data User's Guide (v1.3, 3 Juli 2017, Section 4, Table 4, hlm. 6–7)** (`https://www.data.jma.go.jp/mscweb/en/himawari89/space_segment/hsd_sample/HS_D_users_guide_en_v13.pdf`, `HTTP 200`), format umum `HS_aaa_yyyymmdd_hhnn_Bbb_cccc_Rjj_Skkll.DAT` mendefinisikan `jj` sebagai *"Spatial resolution at SSP"* (`05`: `0.5 km`, `10`: `1 km`, `20`: `2 km`) dan `kkll` sebagai *"Information on the segment division of Himawari Standard Data"* (`kk`: *segment number* `01–ll`, `ll`: *total number of segments* `01–99`, `0101`: *no division*) (**[Literatur]**). Berkas ini adalah **data radiometrik mentah**, bukan berkas gambar siap tampil; komposit RGB `B03/B02/B01` dibentuk oleh `pipeline/`.

#### D. Hasil Pemantauan 24 Jam (`docs/laporan/2026-12-08_ringkasan-pantau-api.md`)
Pengukuran dilakukan pengguna pada server WSL via Tailscale mulai `2026-12-06T17:40Z` (**[Terukur]**, sumber: [`docs/laporan/2026-12-08_ringkasan-pantau-api.md`](laporan/2026-12-08_ringkasan-pantau-api.md)):

| API | Sukses | Latensi Med / p95 (ms) | Tempo Min / Med / Maks (menit) | Kelambatan Med / p95 (menit) |
| :--- | :---: | :---: | :---: | :---: |
| `firms_noaa20` | `96/96` (`100%`) | `1273,0 / 2142,4` | `660,0 / 709,5 / 759,0` | `382,6 / 749,9` |
| `himawari_s3` | `281/282` (`99,7%`) | `2268,9 / 5027,6` | `10,0 / 10,0 / 20,0` | `15,8 / 20,2` |
| `open_meteo` | `94/96` (`97,9%`) | `1022,2 / 2064,8` | `15,0 / 15,0 / 30,0` | `12,0 / 13,0` |

Keterbatasan pengukuran (**apa adanya**):
1. Tempo `firms_noaa20` ~11–12,7 jam mencerminkan dua lintasan harian NOAA-20 serta ada-tidaknya titik panas pada musim hujan, bukan jadwal pembaruan server; "kelambatan" FIRMS bukan latensi pengiriman, dan latensi ketersediaan sejati memerlukan metrik "pertama-terlihat" (*pekerjaan lanjutan*, **[Belum Diverifikasi]**).
2. Tempo `open_meteo` 15 menit adalah resolusi *slot* `current`, bukan jadwal pembaruan model NWP; klaim resmi pembaruan 6 jam (global) / 1–3 jam (regional) tidak diukur karena memerlukan stempel waktu *run* model dari metadata endpoint.
3. Tempo `himawari_s3` 10 menit sesuai klaim resmi; nilai maksimum 20 menit kemungkinan berkaitan dengan jeda rutin JMA `02:40 UTC` (**[Belum Diverifikasi]**).
4. Terdapat satu putaran sampel ekstra pada `2026-12-06T17:44Z` dari *instance* sesaat.
5. Kegagalan sesaat (`open_meteo` 2 kali, `himawari_s3` 1 kali) berupa `ConnectionReset`.
6. Pengukuran hanya pada satu lokasi uji; latensi bergantung pada kondisi jaringan.

#### E. Ringkasan API dari `docs/DAFTAR_API.md`

| API / Layanan | Masukan Utama | Keluaran | Format | Sifat / Akses |
| :--- | :--- | :--- | :--- | :--- |
| **NASA FIRMS** | `MAP_KEY`, `SOURCE`, `AREA`, `DAY_RANGE`, `DATE` | Titik panas (`latitude`, `longitude`, `acq_date`, `acq_time`, `frp`, `satellite`, dll.) | CSV | NRT/SP, batas 5.000 transaksi/10 mnt |
| **Open-Meteo** | `latitude`, `longitude`, `current`/`hourly`, `wind_speed_unit`, `timezone` | Angin 10 m (`wind_speed_10m`, `wind_direction_10m`, `time`) | JSON | Publik non-komersial CC BY 4.0 (10.000/hari) |
| **AWS S3 Himawari** | `bucket`, `prefix`, `list-type=2`, `max-keys` / kunci objek | Daftar objek XML / data mentah HSD | XML / `.DAT.bz2` | Publik anonim JMA/NOAA Open Data |
| **Copernicus CDS ERA5** | `dataset`, `variable`, `year`/`month`/`day`/`time`, `area`, `format` | Angin reanalisis 10 m (`u10`, `v10`) | NetCDF / GRIB | Token CDS + antrean asinkron (~5 hari lag) |
| **Dasbor Internal Upwind** | Rute `/?mode=mock`, `/?mode=model`, `/?mode=hulu`, `/?mode=hulu&sumber=terkini`, `/data/...`, `/hasil-model/...`, `/hulu/...` | Status sistem, indeks bingkai, bundel `SmokeFrame`, overlay PNG, JSON hulu G2/terkini (`docs/PANDUAN_TERKINI.md`) | JSON / PNG | Lokal Vite dev server |

---

### E.4 Kontrak Data `SmokeFrame` dan Entitas Terkait

Sumber: `web/src/types.ts` dan `ARSITEKTUR.md` Bagian 3.

| Entitas | Field | Tipe TypeScript | Arti & Asal Data |
| :--- | :--- | :--- | :--- |
| **`SmokeFrame`** | `timestamp_utc` | `string` | Waktu observasi citra terbaru (ISO 8601 UTC). |
| | `processed_utc` | `string` | Waktu hasil selesai dibuat (ISO 8601 UTC). |
| | `region_id` | `'riau' \| 'kalteng'` | Pengenal wilayah studi. |
| | `bbox` | `[number, number, number, number]` | Batas geografis `[min_lon, min_lat, max_lon, max_lat]`. |
| | `mask_overlay` | `string \| null` | URL/jalur PNG transparan mask biner asap. |
| | `probability_overlay` | `string \| null` | URL/jalur PNG peta probabilitas per piksel. |
| | `uncertainty_overlay` | `string \| null` | URL/jalur PNG peta ketidakpastian per piksel (opsional `null` di mode model). |
| | `area_km2` | `number \| null` | Perkiraan luas asap ($\text{km}^2$, koreksi $\cos(\text{lat})$); `null` jika model belum tersedia. |
| | `motion` | `MotionData \| null` | Objek `{direction_deg, speed_kmh, quality, status_text}` arah gerak asap. |
| | `source_frames` | `string[]` | Daftar timestamp frame masukan yang dipakai. |
| | `daylight` | `boolean` | `true` jika siang ($\text{SZA} < 85^\circ$); `false` pada malam hari. |
| | `cloud_cover_fraction` | `number` | Fraksi tutupan awan dingin pada wilayah ($0{,}0$–$1{,}0$). |
| | `model_version` | `string` | Versi model/skenario yang menghasilkan prediksi. |
| | `code_version` | `string` | Versi/commit kode penghasil keluaran. |
| | `is_mock` | `boolean` | `true` bila data tiruan (`mock/`), `false` bila data/hasil nyata. |
| **`Hotspot`** | `id`, `time_utc`, `lat`, `lon`, `source`, `confidence`, `frp`, `is_peat`, `is_mock` | `string`, `number`, `boolean` | Titik panas FIRMS VIIRS/MODIS (`pipeline/unduh_hotspot_firms.py`) atau data contoh. |
| **`WindSample`** | `time_utc`, `lat`, `lon`, `u`, `v`, `height_m`, `source`, `is_mock` | `string`, `number`, `boolean` | Vektor angin zonal ($u$) & meridional ($v$) pada ketinggian `height_m` (10 m). |
| **`RankedSource`** | `frame_timestamp_utc`, `hotspot_id`, `rank`, `score`, `factors`, `explanation`, `method_version`, `is_mock` | `string`, `number`, `object`, `boolean` | Peringkat kandidat hulu asap (`factors`: `distance_to_upwind_edge_km`, `angle_difference_deg`, `hotspot_confidence`, `peat_factor`). |
| **`SystemStatus`** | `last_processed_utc`, `latest_frame_utc`, `data_age_minutes`, `sources_status`, `night_no_smoke_update`, `cloud_cover_high`, `is_mock`, `note?` | `string`, `number`, `object`, `boolean` | Status operasional global dasbor (`/data/status.json`). |

---

## 8. Bab F — Alur Masukan–Keluaran Ujung ke Ujung

Diagram berikut merangkum alur data nyata, berkas, dan formatnya dari sumber satelit hingga tampilan dasbor:

```mermaid
flowchart LR
  S3["AWS S3 Himawari-8/9"] -->|".DAT.bz2 (HSD)"| P1["pipeline/unduh_pilot_8_adegan.py & pipeline_h9.py"]
  P1 -->|".DAT.bz2"| P2["pipeline/olah_himawari_fm1.py & hsd_header.py"]
  P2 -->|"Albedo & TB (K) array"| P3["pipeline/pembuat_dataset.py"]
  P3 -->|".npz (15, 256, 256) float32 + dataset_index.json"| D3["D:\upwind_data\dataset_p3a_fisik_v3"]

  QGIS["Anotasi QGIS (A & B)"] -->|".geojson + .pgw"| E1["eval/konsensus.py & registrasi_label.py"]
  E1 -->|".npz (label, mask_a, mask_b, luar_bingkai)"| L1["D:\upwind_data\dataset_p3a_label_v1"]

  SV["Bucket SmokeViz"] -->|".tif float64/int32"| SV2["pipeline/bungkus_smokeviz.py"]
  SV2 -->|"16 shard .tar.gz (uint8)"| M1["pilot/latih.py & fase1b.py"]
  D3 -->|"RGB 3-kanal"| M1
  L1 -->|"Target 4-kelas"| M1

  M1 -->|"checkpoint .pth & manifest .json"| INF["pipeline/inferensi_hasil_dasbor.py"]
  INF -->|"JSON SmokeFrame + 72 PNG RGBA"| WEB["web/src/ (Mode ?mode=model)"]
  L1 --> GAL["pipeline/galeri_hasil_dasbor.py"]
  GAL -->|"index_galeri.json + PNG panel"| WEB

  FIRMS["NASA FIRMS API"] -->|".csv -> Hotspot JSON"| H3["Komponen D (Desain: DESAIN_TITIK_PANAS_HULU.md)"]
  WIND["Open-Meteo / ERA5"] -->|"JSON / NetCDF (u, v)"| H3
  MOCK["mock/generate_mock_data.py"] -->|"data/*.json & PNG (is_mock=true)"| WEBM["web/src/ (Mode ?mode=mock)"]
```

---

## 9. Bab G — Keterbatasan dan Hal yang Sengaja Belum Dikerjakan

1. **Dasbor operasional (`?mode=mock`) masih memakai data contoh (`is_mock: true`), sedangkan mode `?mode=hulu&sumber=terkini` bersifat eksperimental satu-kali:** Mode `?mode=hulu&sumber=terkini` (`pipeline/jalankan_terkini.py`, `docs/PANDUAN_TERKINI.md`) masih mengandalkan topeng sementara Otsu B01 tidak tervalidasi (menandai `26–30%` hingga `37,22%` area pada tutupan awan) tanpa jadwal *cron* otomatis di repositori.
2. **Evaluasi kuantitatif titik panas hulu asap (`smoke-to-source`) belum dikerjakan:** Modul inti `pipeline/smoke_to_source.py`, studi kasus kualitatif (`docs/laporan/2026-12-16_studi-kasus-hulu.md`), dan analisis sensitivitas (`docs/laporan/2026-12-16_sensitivitas-hulu.md`, tidak stabil terhadap batas keras) sudah ada, namun evaluasi retrospektif memakai kebenaran dasar *burn scars* (`eval/eval_hulu_asap.py`) belum dikerjakan (lihat juga `docs/RINGKASAN_AKHIR.md` dan `docs/KETERBATASAN_DAN_ETIKA.md`).
3. **Model pilot masih 1 bingkai 3 kanal RGB:** Eksperimen `pilot/latih.py` hanya memakai komposit RGB pada $t_0$; potensi 15 kanal multi-temporal ($t_0, t_{-10}, t_{-30}, t_{-40}$) serta arsitektur pembanding (`model/baseline_rf.py`, `model/unet_multi.py`, `model/segformer.py`) belum dilatih.
4. **Hanya 1 dari 3 fold yang mengungguli baseline:** Pada 20 langkah gradien, Skenario B hanya unggul atas Otsu B01 di Fold 1 (`14-Sep`: $0{,}5885$ vs $0{,}4802$), sedangkan pada asap tipis Fold 0 (`05-Sep`: $0{,}0510$ vs $0{,}0770$) dan Fold 2 (`23-Okt`: $0{,}2406$ vs Otsu B03 $0{,}4718$) model neural masih kalah. **[Terukur]**
5. **Sampel berlabel sangat terbatas (hanya 3 adegan Kalimantan Tengah):** Wilayah Riau belum berlabel dan generalisasi lintas wilayah belum teruji; seleksi 6 adegan baru di `docs/laporan/seleksi_adegan_baru.md` masih menunggu inspeksi visual dan anotasi.
6. **Kesepakatan penganotasi rendah pada asap tipis dan sensitivitas rasterisasi:** IoU A vs B di `05-Sep` hanya $0{,}3354$ dan pergeseran aturan tepi rasterisasi R0 vs R1 mengubah luas kelas pasti sebesar $-8{,}94\%$ pada adegan tersebut. **[Terukur]**
7. **Status lisensi SmokeViz (diperbarui `2026-12-16`):** Pada fase awal proyek (November 2026) berkas lisensi belum ditemukan pada bucket S3 SmokeViz sehingga sempat diperlakukan sebagai *All Rights Reserved*, kemudian izin akademik nonkomersial diterima pada `2026-12-12`, dan per `2026-12-16` dataset resmi berlisensi **CC BY 4.0** (`docs/IZIN_SMOKEVIZ.md`, terverifikasi juga pada repositori GitHub penulis `reykoki/SmokeViz`; belum tercantum di indeks S3). Data mentah tetap tidak di-commit ke repositori Git demi ukuran berkas.
8. **Dampak Pergeseran Geolokasi Lama pada Dasbor & Titik Panas Hulu:** Dataset pilot lama (`dataset_p3a_fisik_v3`, `dataset_p3b_fisik_v1`) dan hasil model yang tampil di `?mode=model` belum menggunakan rektifikasi `pipeline/navigasi_ahi.py`, sehingga memiliki pergeseran ~10 km di Kalteng (~20 km di Riau) relatif terhadap peta dasar Leaflet dan titik panas VIIRS FIRMS (yang berkoordinat geodetik sejati). Jika pelacakan hulu (`smoke-to-source`) dijalankan di atas raster yang belum direktifikasi, jarak `distance_to_upwind_edge_km` dan sudut `angle_difference_deg` terhadap hotspot akan bias; oleh karena itu paket gelombang 2 v2 (`dataset_p3c_fisik_v1`, `anotasi_gelombang2_v2`) sudah memakai rektifikasi penuh, sementara transfer label lama dirancang di `docs/laporan/2026-12-02_rencana-transfer-label-geolokasi.md`. **[Terukur]**

---

## 10. Pelajaran Penting: Bahaya Normalisasi per Potongan

*(Dipertahankan dari versi sebelumnya karena merupakan temuan kunci audit SmokeViz dan dataset P3a.)*

1. **Kehilangan Makna Fisis Absolut:** Bila setiap potongan $256 \times 256$ direntangkan independen dengan $\frac{x - \min(x)}{\max(x) - \min(x)}$, potongan laut tenang akan memaksa derau sensor menjadi kontras tinggi, sedangkan potongan asap pekat homogen kehilangan informasi albedo tingginya.
2. **Artefak Jahitan pada Rekonstruksi Mosaik (*Seamline Artifacts*):** Skala kontras yang berbeda antar-patch menimbulkan garis batas kotak (*checkerboard effect*) saat patch dirakit ulang menjadi mozaik $460 \times 640$. **[Literatur]**
3. **Prinsip Proyek Upwind:** `dataset_p3a_fisik_v3` menyimpan nilai fisik murni (albedo terkalibrasi dan TB Kelvin), sedangkan normalisasi RGB untuk pilot memakai batas tetap global `max_ref=0.75, gamma=1.2` (`pilot/dataset.py::render_himawari_rgb`). **[Usulan desain]**

---

## 11. Rumus Abstrak Upwind (Bahan Belajar)

Angka Upwind di bawah berasal dari laporan `docs/laporan/` (PR #14, PR #15, dan sudah direviu secara independen pada PR #16 `docs/laporan/2026-11-07_reviu-g1-label-pilot.md`). Semua angka contoh abstrak sudah dicek dengan Python pada 7 Nov 2026.

### 11.0 Notasi

- Grid anotasi Kalimantan Tengah: $H = 460$ baris, $W = 640$ kolom, piksel $p = (r, c)$, himpunan semua piksel $\Omega$.
- $A$, $B$: himpunan piksel asap menurut penganotasi A dan B. $G$: label acuan. $P$: prediksi (model atau ambang).
- $|\cdot|$ = jumlah piksel. $\Omega_{sah}$ = piksel yang bukan luar bingkai (dan siang hari). Di Upwind $|\Omega_{sah}| = 294.400 - 7.680 = 286.720$.
- $x(p)$ = nilai kanal di piksel $p$ (albedo tak berdimensi, atau TB13 dalam kelvin).

### 11.1 Kesepakatan dua himpunan: IoU dan Dice

$$
\mathrm{IoU}(A,B) = \frac{|A \cap B|}{|A \cup B|}, \qquad \mathrm{Dice}(A,B) = \frac{2\,|A \cap B|}{|A| + |B|}
$$

Hubungan keduanya:

$$
\mathrm{Dice} = \frac{2\,\mathrm{IoU}}{1 + \mathrm{IoU}}, \qquad \mathrm{IoU} = \frac{\mathrm{Dice}}{2 - \mathrm{Dice}}
$$

Dice selalu $\ge$ IoU, kecuali keduanya 0 atau 1. Contoh dari A vs B: IoU 0,3354 / 0,4685 / 0,6557 berpadanan dengan Dice 0,5023 / 0,6380 / 0,7921.

**Batas atas akibat beda luas.** Bila satu himpunan berada penuh di dalam yang lain, $\mathrm{IoU} = |A|/|B|$. Secara umum:

$$
\mathrm{IoU}(A,B) \le \frac{\min(|A|,|B|)}{\max(|A|,|B|)}
$$

Bila B lebih luas $+62\%$, $+84\%$, $+27\%$ dari A (tafsiran: $|B|/|A| - 1$ **[Asumsi]**), IoU paling tinggi 0,617 / 0,543 / 0,787. IoU terukur 0,335 / 0,469 / 0,656 berada di bawah batas itu, jadi konsisten. Artinya sebagian ketidaksepakatan berasal dari **luas** (B konsisten lebih lebar), sebagian lagi dari **letak** batas.

**Jebakan:** IoU simetris, jadi tidak memberi tahu siapa yang benar. IoU dua penganotasi bukan akurasi.

### 11.2 Label konsensus dan kelas ragu **[Usulan desain]**

Dua penganotasi menghasilkan empat kelas yang saling lepas pada $\Omega_{sah}$:

| Kelas | Definisi |
|---|---|
| pasti (1) | $A \cap B$ |
| hanya-A | $A \setminus B$ |
| hanya-B | $B \setminus A$ |
| 0 | bukan $A$ dan bukan $B$ |

Label akhir: $L(p) = 1$ bila $p \in A \cap B$, $L(p) = 0$ bila $p$ di luar keduanya, dan $L(p) = 255$ (ragu) untuk sisanya. Piksel ragu sejati adalah beda simetris $A \triangle B = (A \setminus B) \cup (B \setminus A)$. Luar bingkai disimpan terpisah. Di `eval/konsensus.py`, kelas 255 juga mencakup piksel yang memuat fitur bertanda ragu, yaitu `(a_ragu irisan mask_b) gabung (b_ragu irisan mask_a)`, sehingga "pasti" adalah irisan A dan B tanpa irisan ragu itu; serta jumlah piksel dengan label 255 yang bukan hanya-A dan bukan hanya-B dan bukan luar bingkai (yaitu 255 akibat fitur ragu di dalam $A \cap B$) adalah tepat 0 piksel pada ketiga adegan pilot (0, 0, 0).

Pemeriksaan partisi: $|1| + |\text{hanya-A}| + |\text{hanya-B}| + |0| = |\Omega_{sah}|$. Contoh 5 Sep: $8.191 + 4.224 + 11.934 + 262.371 = 286.720$. Jumlah ragu sejati $= 4.224 + 11.934 = 16.158$.

**Jebakan:** kelas 0 berarti "kedua penganotasi tidak menandai", bukan "pasti bukan asap". Kelas 0 bisa memuat awan dan asap yang terlewat.

### 11.3 Dua skenario evaluasi

Misalkan $G = \{L = 1\}$ dan $V = \{L \ne 255\}$, sehingga $G \subset V$.

$$
\mathrm{IoU}_{(i)} = \frac{|P \cap G|}{|P \cup G|} \ \text{(ragu dianggap bukan asap)}, \qquad \mathrm{IoU}_{(ii)} = \frac{|P \cap G \cap V|}{|(P \cup G) \cap V|} \ \text{(ragu diabaikan)}
$$

Karena $G \subset V$, pembilangnya sama dan penyebut (ii) $\le$ penyebut (i). Jadi **$\mathrm{IoU}_{(ii)} \ge \mathrm{IoU}_{(i)}$ selalu** untuk prediksi yang sama. Ini terlihat di semua angka baseline Otsu.

**Jebakan:** $\mathrm{IoU}_{(ii)}$ adalah batas atas $\mathrm{IoU}_{(i)}$ untuk prediksi yang sama. Ia **bukan** batas atas kinerja model. Memakainya sebagai klaim kinerja menyesatkan karena piksel sulit sudah dibuang. Kedua skenario wajib dilaporkan bersama.

### 11.4 Histogram per kelas

Tepi bin $e_k = e_0 + k\Delta$, hitungan, probabilitas, dan densitas untuk kelas $K$:

$$
h_k = \bigl|\{p \in K : e_k \le x(p) < e_{k+1}\}\bigr|, \qquad p_k = \frac{h_k}{\sum_j h_j}, \qquad f_k = \frac{p_k}{\Delta}
$$

Bin tetap di Upwind **[Usulan desain]**: albedo $\Delta = 0{,}02$ pada $[0, 1)$ (50 bin ditambah satu bin overflow); TB13 $\Delta = 2$ K pada $[200, 330)$ (65 bin). Bin ditetapkan **sebelum** melihat hasil agar tidak disetel mengikuti data.

Histogram dinormalisasi per kelas karena ukuran kelas sangat berbeda (kelas 1 sekitar 2,9% sampai 24% luas, kelas 0 sekitar 55% sampai 92%). Tanpa normalisasi, bentuk kelas kecil tak terlihat.

**Fraksi piksel dingin** per kelas, dengan $\text{dingin} = \{TB_{13} < 265\ \mathrm{K}\}$:

$$
f_K^{dingin} = \frac{|K \cap \text{dingin}|}{|K|}
$$

Contoh hanya-B 14 Sep: $8.035 / 62.300 = 12{,}90\%$.

### 11.5 Jarak Wasserstein-1 (W1) **[Literatur]**

$$
W_1(P,Q) = \inf_{\pi}\ \mathbb{E}_{(X,Y)\sim\pi}\,|X - Y| = \int_{-\infty}^{\infty} \lvert F_P(x) - F_Q(x)\rvert\,dx = \int_0^1 \lvert F_P^{-1}(u) - F_Q^{-1}(u)\rvert\,du
$$

Untuk dua sampel berukuran sama $n$ yang diurutkan: $W_1 = \frac{1}{n}\sum_{i=1}^{n} \lvert x_{(i)} - y_{(i)}\rvert$.

Sifat penting:
- Satuannya sama dengan data (albedo atau kelvin). "W1 TB13 = 4,2 K" berarti kira-kira bergeser 4,2 K.
- Geser murni: $W_1(P, P+\delta) = |\delta|$. Dicek numerik: geser 0,7 memberi 0,700.
- $W_1 \ge |\mu_P - \mu_Q|$.
- Bila dihitung dari piksel mentah, W1 tidak bergantung bin.

**Jebakan:** W1 tidak bertanda, jadi arah geseran harus dilihat dari selisih median atau rerata. W1 mencampur efek asap dengan efek jenis permukaan (lihat bagian 11.9).

### 11.6 Jarak Bhattacharyya dan Hellinger **[Literatur]**

Untuk histogram probabilitas $p$, $q$ pada bin yang sama:

$$
BC(p,q) = \sum_k \sqrt{p_k\,q_k}\in[0,1], \qquad D_B = -\ln BC \in [0,\infty), \qquad H = \sqrt{1 - BC}\in[0,1]
$$

Contoh: $p = (\tfrac12,\tfrac12,0,0)$, $q = (0,\tfrac12,\tfrac12,0)$ memberi $BC = 0{,}5$, $D_B = 0{,}693$, $H = 0{,}707$. Distribusi identik memberi $BC = 1$ dan $D_B = 0$.

W1 menjawab "seberapa jauh", $D_B$ menjawab "seberapa sedikit tumpang tindih". Keduanya tidak harus searah. Contoh di Upwind: B13 5 Sep punya W1 2,32 K ($D_B = 0{,}256$, $BC \approx 0{,}77$), B13 14 Sep punya W1 4,21 K ($D_B = 0{,}076$, $BC \approx 0{,}93$). Dugaan penyebab: sebaran kelas 14 Sep lebih lebar **[Asumsi, belum diuji]**.

**Jebakan:**
- $D_B$ bergantung lebar bin. Bin terlalu kasar menaikkan $BC$ (tumpang tindih tampak besar). Bin terlalu halus dengan sampel sedikit menurunkan $BC$ (derau).
- Bandingkan hanya pada kanal dan bin yang sama.
- $D_B$ bukan metrik sejati (tidak memenuhi ketaksamaan segitiga). $H$ metrik.

### 11.7 Ambang Otsu **[Literatur: Otsu, 1979]**

Histogram dengan $L$ bin, probabilitas $p_i$, nilai pusat bin $x_i$. Untuk ambang $t$ (kelas bawah $i \le t$):

$$
\omega(t) = \sum_{i \le t} p_i, \quad \mu(t) = \sum_{i\le t} p_i x_i, \quad \mu_T = \mu(L)
$$

$$
\sigma_B^2(t) = \frac{\bigl(\mu_T\,\omega(t) - \mu(t)\bigr)^2}{\omega(t)\,\bigl(1 - \omega(t)\bigr)} = \omega_0\,\omega_1\,(\mu_0 - \mu_1)^2, \qquad t^* = \arg\max_t \sigma_B^2(t)
$$

Karena $\sigma_T^2 = \sigma_W^2 + \sigma_B^2$ dan $\sigma_T^2$ tetap, memaksimalkan variansi antar-kelas sama dengan meminimalkan variansi dalam-kelas.

**Plato dan tie-break.** Bila ada bin kosong di antara dua modus, $\omega(t)$ dan $\mu(t)$ tidak berubah di bin kosong itu, sehingga $\sigma_B^2(t)$ **konstan** (plato). `argmax` biasa memilih bin paling kiri. Contoh yang dicek: dua titik massa di 0,1 dan 0,9 dengan 256 bin memberi plato kontigu dari bin 0 sampai 254. Bin pertama memberi ambang 0,102 (tepi kiri); titik tengah plato memberi 0,498, mendekati tengah celah. Aturan titik tengah yang dipakai Upwind (`eval/histogram_kelas.py::hitung_ambang_otsu`):

$$
T = \frac{1}{|K_{max}|}\sum_{k\in K_{max}} x_k, \qquad K_{max} = \{k : \sigma_B^2(k) \approx \max_j \sigma_B^2(j)\}
$$

Catatan verifikasi data riil Upwind: pada ke-12 kasus (3 adegan $\times$ 4 kanal), $|K_{max}|$ bernilai tepat 1 bin (tidak ada plato ganda atau celah kosong berbobot variansi identik). Oleh karena itu, aturan titik tengah plato tidak pernah aktif pada data riil Upwind dan tidak memengaruhi hasil sama sekali; implementasi ini murni pengaman analitis untuk mencegah bias pemilihan tepi kiri jika ada celah kosong.

**Jebakan:**
- Rumus rata-rata di atas berfungsi sebagai titik tengah bila $K_{max}$ kontigu. Toleransi numerik yang dipakai adalah toleransi relatif (`rtol=1e-9, atol=0`). Karena $|K_{max}| = 1$ di ke-12 kasus, isu himpunan non-kontigu tidak muncul pada data pilot.
- Rentang histogram adalah min sampai max adegan. Nilai pencilan atau nilai isian memperlebar rentang dan menurunkan resolusi efektif 256 bin.
- Otsu bekerja baik bila histogram bimodal dengan dua kelas yang kira-kira sebanding. Bila kelas target kecil (asap 2,9% luas pada 5 Sep), Otsu cenderung memisahkan hal lain, misalnya darat dan laut atau awan terang **[Literatur: sifat umum]**. Hasil 5 Sep (IoU 0,04 sampai 0,09) konsisten dengan itu, tetapi penyebabnya belum diuji **[Asumsi]**.

### 11.8 Registrasi affine label ke patch

Koordinat piksel di PNG anotasi $P$ dan di render baru $N$ (sama dengan patch) dihubungkan oleh:

$$
c_P = s_x\,c_N + t_x, \qquad r_P = s_y\,r_N + t_y
$$

Parameter $(s_x, t_x, s_y, t_y)$ dicari dengan memaksimalkan kemiripan citra, misalnya korelasi Pearson:

$$
\rho = \frac{\sum (a - \bar a)(b - \bar b)}{\sqrt{\sum (a-\bar a)^2\ \sum (b - \bar b)^2}}
$$

Di Upwind: skala $s_x \approx 0{,}980$, $s_y \approx 1{,}022$, dan korelasi naik dari 0,62 / 0,81 / 0,90 (hanya translasi) menjadi 0,993 / 0,997 / 0,998 (affine) untuk 5 Sep / 14 Sep / 23 Okt.

**Warp label.** Untuk tiap piksel $(r_N, c_N)$ ambil label dari $L_P(r_P, c_P)$. Karena label itu kategori, pakai tetangga terdekat. Interpolasi bilinear pada label menghasilkan nilai antar-kelas yang tidak bermakna **[Literatur: praktik umum; cek implementasi di `eval/registrasi_label.py`]**.

**Luar bingkai.** Piksel dengan $(r_P, c_P)$ di luar $[0, H_P) \times [0, W_P)$ tidak punya label. Dengan $s_y \approx 1{,}022$ dan $t_y \approx 1{,}83$, baris $r_N$ yang menghasilkan $r_P \ge 460$ adalah sekitar 11 sampai 12 baris. Pipeline memakai pembulatan `np.round` pada pemetaan balik, `r_P = round(s_y r_N + t_y)`; `r_N = 448` memberi `459,6` sehingga `r_P = 460` dan 12 baris keluar ($12 \times 640 = 7.680$ piksel). Hitung tangan tanpa pembulatan memberi 11 baris (terverifikasi di `eval/registrasi_label.py`). Kolom tidak keluar: $0{,}98\,c + 0{,}95$ selalu di dalam $[0, 640)$.

**Mengapa translasi saja tidak cukup.** Setelah translasi konstan terbaik, sisa geser di tepi adalah $\lvert s - 1\rvert \cdot (\text{lebar}/2)$: sekitar $0{,}02 \times 320 \approx 6{,}4$ px pada kolom dan $0{,}0218 \times 230 \approx 5{,}0$ px pada baris. Ini cocok dengan sisa maksimum yang dilaporkan ($\pm 6{,}1$ px). Skala 2% pada lebar 640 piksel sudah menggeser garis anotasi sekitar 6 piksel di tepi. Itu sebabnya *warp affine* perlu, bukan hanya geser.

### 11.9 Perancu permukaan dan stratifikasi **[Usulan desain, belum dikerjakan]**

Histogram kelas 1 vs 0 mencampur asap dengan jenis permukaan di bawahnya (laut, hutan, lahan terbuka). Selisih TB13 antar-kelas bisa berasal dari perbedaan permukaan, bukan dari asap (paradoks Simpson). Perbaikan yang mungkin: hitung W1 per stratum permukaan $s$ lalu gabungkan dengan bobot proporsi piksel:

$$
W_1^{strat} = \sum_s w_s\,W_1(P_s, Q_s), \qquad w_s = \frac{|\Omega_s|}{\sum_{s'}|\Omega_{s'}|}
$$

Syaratnya ada peta tutupan lahan atau garis pantai per piksel. Sumbernya belum dipilih. Dengan 3 adegan, semua hasil histogram tetap deskriptif, tanpa klaim sebab-akibat dan tanpa angka kinerja model.

### 11.10 Daftar periksa sebelum mengutip angka

1. Bin dan ambang ditulis sebelum melihat hasil.
2. Kedua skenario (ragu = bukan asap, ragu diabaikan) dilaporkan bersama.
3. $\mathrm{IoU}_{(ii)}$ tidak dikutip sebagai kinerja.
4. Definisi $D_B$, jumlah bin Otsu, dan aturan tie-break ditulis di laporan.
5. Hasil negatif dilaporkan apa adanya.
6. Setiap pernyataan diberi label `[Literatur]`, `[Terukur]`, `[Asumsi]`, atau `[Usulan desain]`.

---

## 12. Model dan Algoritma yang Direncanakan (Peta P3–P4 Penuh)

> [!IMPORTANT]
> **Status Terkini:** Dari seluruh arsitektur rencana penuh di bawah ini, **hanya pilot U-Net ResNet18 3-kanal RGB (`pilot/`) dan baseline Otsu/Konstan (`eval/histogram_kelas.py`) yang sudah dievaluasi**. Modul produksi di `model/` (`B1`, `B2`, `M1`, `M2`, `M3`) dan `pipeline/smoke_to_source.py` belum diimplementasikan.

### 1. Baseline 1: Aturan Ambang Spektral (*Thresholding Rule*) - B1
- **Penjelasan Sederhana:** Klasifikasi berbasis aturan logika spektral per piksel (misal reflektansi B03/B01 melebihi ambang tertentu, selisih kanal biru–merah, dan $TB_{13}$ hangat/mendekati daratan tropis).
- **Mengapa Dipilih:** Sebagai acuan performa paling dasar tanpa pelatihan data, deterministik, dan instan. **[Usulan desain]**
- **Pertanyaan Penelitian yang Dijawab:** Seberapa akurat deteksi asap hanya dengan batasan fisika spektral tanpa algoritma pembelajaran mesin?
- **Kelemahan dan Risiko:** Rentan menghasilkan *false positive* pada tanah terbuka terang, pasir pantai, atau awan rendah hangat.
- **Lokasi Kode:** Direncanakan di `model/baseline_threshold.py` (**BELUM ADA**; baseline Otsu B01/B03 sudah dihitung di `eval/histogram_kelas.py`).

### 2. Baseline 2: Random Forest per Piksel - B2
- **Penjelasan Sederhana:** Ansambel puluhan pohon keputusan (*decision trees*) yang memeriksa 15 kanal fitur pada satu piksel secara mandiri tanpa konteks spasial tetangga.
- **Mengapa Dipilih:** Acuan pembanding *machine learning* non-*deep learning* yang mampu memodelkan interaksi non-linear antar-kanal. **[Usulan desain]**
- **Pertanyaan Penelitian yang Dijawab:** Berapa peningkatan akurasi dari aturan manual (B1) ke model statistik per piksel (B2) sebelum beralih ke konvolusi spasial?
- **Kelemahan dan Risiko:** Buta konteks bentuk spasial; ukuran memori dan waktu inferensi per piksel melambat pada jutaan piksel citra.
- **Lokasi Kode:** Direncanakan di `model/baseline_rf.py` (**BELUM ADA**).

### 3. Model Utama 1: U-Net Satu Bingkai (*Single-frame U-Net*) - M1
- **Penjelasan Sederhana:** CNN berbentuk huruf 'U' (*encoder* memperkecil resolusi untuk konteks global, *decoder* memulihkan resolusi dengan *skip connections* untuk menjaga tepi). **[Literatur]**
- **Mengapa Dipilih:** Standar segmentasi citra penginderaan jauh yang mengenali tekstur gumpalan dan batas asap.
- **Pertanyaan Penelitian yang Dijawab:** Apakah pengenalan pola spasial 2D menurunkan *false positive* dibanding klasifikasi per piksel (B1 & B2)?
- **Kelemahan dan Risiko:** Karena hanya melihat satu waktu $t_0$, rentan terkecoh oleh kabut alami (*haze*) atau awan tipis stratus.
- **Lokasi Kode:** Versi pilot 3-kanal RGB sudah ada di `pilot/model.py` (`get_unet_model`); versi produksi 6-kanal di `model/unet_single.py` (**BELUM ADA**).

### 4. Model Utama 2: U-Net Multi-Bingkai (*Multi-frame Temporal U-Net*) - M2
- **Penjelasan Sederhana:** Perluasan U-Net untuk menerima 15 kanal dari empat cuplikan waktu ($t_0, t_{-10}, t_{-30}, t_{-40}$) sekaligus. **[Usulan desain]**
- **Mengapa Dipilih:** Dinamika pergerakan asap 10-menitan Himawari membedakan kepulan asap aktif dari objek darat statis atau awan konvektif cepat.
- **Pertanyaan Penelitian yang Dijawab:** Seberapa besar peningkatan IoU saat dimensi temporal ($t_{-10}, t_{-30}, t_{-40}$) diintegrasikan dibanding satu bingkai ($t_0$)?
- **Kelemahan dan Risiko:** Kebutuhan VRAM lebih tinggi; rentan gagal jika salah satu bingkai historis kosong.
- **Lokasi Kode:** Direncanakan di `model/unet_multi.py` (**BELUM ADA**).

### 5. Model Pembanding: SegFormer Kecil - M3
- **Penjelasan Sederhana:** Arsitektur *Vision Transformer* bertingkat dengan *decoder* MLP ringan memakai mekanisme *self-attention* global. **[Literatur]**
- **Mengapa Dipilih:** Membandingkan paradigma konvolusi lokal CNN (U-Net) dengan atensi global Transformer.
- **Pertanyaan Penelitian yang Dijawab:** Apakah *self-attention* global lebih unggul dalam menyegmentasikan sebaran asap tipis?
- **Kelemahan dan Risiko:** Butuh lebih banyak data latih dan memori VRAM bisa melampaui 6–8 GB bila patch terlalu besar.
- **Lokasi Kode:** Direncanakan di `model/segformer.py` (**BELUM ADA**).

### 6. Heuristik Smoke-to-Source (Komponen D)
- **Penjelasan Sederhana:** Algoritma fisis-geometris (bukan *deep learning*) yang menghitung gerak asap, memadukannya dengan vektor angin 10 m untuk proyeksi kerucut hulu (*upwind sector*), lalu memeringkat titik panas FIRMS berdasarkan jarak, deviasi sudut, dan FRP. **[Usulan desain]**
- **Pertanyaan Penelitian yang Dijawab:** Apakah perangkingan berbasis vektor hulu mengungguli metode pemilihan titik panas terdekat (*nearest distance*) atau acak?
- **Kelemahan dan Risiko:** Bergantung pada akurasi angin 10 m dan tepi batas segmentasi asap.
- **Lokasi Kode:** Spesifikasi terkunci di `docs/DESAIN_TITIK_PANAS_HULU.md`; implementasi di `pipeline/smoke_to_source.py` (**BELUM ADA**).

---

## 13. Urutan Belajar yang Disarankan dan Soal Latihan

Pelajari berkas proyek secara bertahap dengan tiga pertanyaan latihan mandiri di tiap langkah:

### Langkah 1: Memahami Masalah, Batasan, dan Kebutuhan Sistem
- **Berkas yang dibaca:** `Tujuan.md` dan `PRD.md`.
- **Apa yang dicari:** Alasan fokus pada asap & hulu asap, pengguna sasaran (relawan/satgas), batas VRAM 6–8 GB, dan kriteria penerimaan FR-M serta FR-S.
- **3 Pertanyaan Latihan:**
  1. Mengapa proyek Upwind mewajibkan pelaporan hasil evaluasi model sebagai rata-rata dan simpangan baku dari minimal tiga *seed* pengacakan?
  2. Apa alasan utama di balik aturan bahwa produk sebaran asap BMKG dilarang digunakan langsung sebagai label pelatihan model Upwind?
  3. Mengapa kebutuhan latensi sistem (NFR1) menetapkan batas maksimal 60 menit dari saat satelit memotret bumi hingga hasil tampil di dasbor?

### Langkah 2: Memahami Pemisahan Lapisan dan Batas Kontrak Data
- **Berkas yang dibaca:** `ARSITEKTUR.md` dan `docs/KONTRAK_DATA.md`.
- **Apa yang dicari:** Arsitektur 3-lapisan, larangan melintasi lapisan, dan struktur `SmokeFrame`, `Hotspot`, `WindSample`, `RankedSource`, `SystemStatus`.
- **3 Pertanyaan Latihan:**
  1. Mengapa seluruh penanda waktu (*timestamp*) di dalam sistem wajib disimpan dalam zona waktu UTC dan hanya dikonversi ke WIB/WITA saat ditampilkan di layar web?
  2. Apa fungsi bidang `is_mock` pada kontrak data, dan mengapa keberadaannya sangat krusial bagi kejujuran laporan ilmiah?
  3. Bagaimana kontrak data menangani situasi ketika pergerakan asap (*motion*) tidak dapat dihitung karena bingkai citra sebelumnya hilang?

### Langkah 3: Memahami Akses Data dan Pembacaan Biner Satelit
- **Berkas yang dibaca:** `pipeline/config.py` dan `pipeline/hsd_header.py`.
- **Apa yang dicari:** Pengaturan `DATA_ROOT` lewat `.env`, penguraian blok header HSD 1–7, dan pembacaan koefisien kalibrasi dari biner tanpa pustaka berat.
- **3 Pertanyaan Latihan:**
  1. Mengapa kunci API atau token akses layanan (seperti NASA FIRMS `MAP_KEY`) dilarang keras ditulis langsung (*hardcoded*) di dalam skrip kode?
  2. Blok header HSD nomor berapa yang menyimpan parameter sudut pemindaian dan informasi proyeksi geosentrik bumi?
  3. Mengapa penanganan data mentah satelit diarahkan ke partisi `D:\upwind_data` dan bukan di dalam direktori proyek partisi `C:`?

### Langkah 4: Memahami Fisika Pengolahan Citra Satelit dan Kalibrasi
- **Berkas yang dibaca:** `pipeline/olah_himawari_fm1.py`.
- **Apa yang dicari:** Fungsi `tb_ir` (inversi Planck), `potong_lalo` (lintang/bujur ke line/col), dan perbedaan perlakuan kanal optik vs termal.
- **3 Pertanyaan Latihan:**
  1. Mengapa kanal inframerah gelombang menengah B07 (3,9 µm) mengalami gangguan (*kontaminasi radiasi matahari*) bila digunakan untuk deteksi titik api pada siang hari bolong?
  2. Apa yang terjadi pada gambar hasil render komposit RGB jika tiap kanal warna direntangkan (*contrast stretching*) secara terpisah tanpa peregangan bersama?
  3. Mengapa arah sumbu vertikal $y$ pada proyeksi satelit geostasioner Himawari terbalik terhadap sumbu garis lintang geografis bumi?

### Langkah 5: Memahami Penyusunan Tensor Dataset dan Validasi Integritas
- **Berkas yang dibaca:** `pipeline/pembuat_dataset.py`, `eval/uji_dataset_p3a.py`, dan `eval/test_split_integrity.py`.
- **Apa yang dicari:** Resampling `Image.BOX` vs `Image.BILINEAR`, penyusunan tensor $(15, 256, 256)$, dan pencegahan kebocoran data per kejadian.
- **3 Pertanyaan Latihan:**
  1. Jika terdapat 8 adegan pilot, 6 patch per adegan di Kalteng, dan 8 patch per adegan di Riau, mengapa total berkas `.npz` yang terbentuk persis 112 berkas?
  2. Mengapa slot waktu $t_{-20}$ menit dilewati dan digantikan oleh tumpukan kanal pada waktu $t_0, t_{-10}, t_{-30},$ dan $t_{-40}$ menit?
  3. Mengapa kebocoran data (*data leakage*) pada citra satelit deret waktu tidak dapat dicegah hanya dengan mengocok (*random shuffle*) petak patch secara acak?

### Langkah 6: Memahami Antarmuka Web dan Simulasi Data
- **Berkas yang dibaca:** `mock/generate_mock_data.py` dan `web/src/types.ts`.
- **Apa yang dicari:** Kesesuaian antarmuka TypeScript dengan kontrak data serta simulasi gumpalan asap elips, angin, dan malam hari.
- **3 Pertanyaan Latihan:**
  1. Komponen visual apa di antarmuka web dasbor yang akan muncul ketika properti `is_mock: true` terdeteksi pada berkas data?
  2. Bagaimana antarmuka web membedakan tampilan antara kondisi data normal, data yang mengalami keterlambatan (*stale* > 60 menit), dan kondisi malam hari tanpa pembaruan asap?
  3. Mengapa dasbor web menyajikan visualisasi probabilitas asap dalam bentuk berkas citra PNG transparan yang ditumpangkan (*overlay*) di atas peta Leaflet, dan bukan mengirim larik angka biner mentah ke peramban?

---

## 14. Daftar Hal yang Belum Diverifikasi atau Masih Terbuka

1. **Kesetaraan Kalibrasi Radiometrik Antara Sensor Himawari-8 dan Himawari-9:**
   Dataset menggabungkan arsip 2019 (H8) dan operasional 2026 (H9). Kesetaraan koefisien kalibrasi absolut antar-sensor (*cross-calibration drift*) belum diverifikasi secara radiometrik. **[Asumsi]**
2. **Ketersediaan Resolusi Pita Merah (B03) pada Arsip AWS:**
   Pada `noaa-himawari8`, B03 tersedia pada `R05`, `R10`, dan `R20`; pada `noaa-himawari9`, B03 hanya disediakan pada `R05`. Dampak perbedaan *resampling* (`Image.BOX` untuk H9 R05 vs `Image.BILINEAR` untuk H8 R10/R20) terhadap akurasi model penuh belum diuji secara empiris. **[Literatur]**
3. **Aksesibilitas dan Stabilitas Sumber Titik Panas Near-Real-Time:**
   Ketergantungan pada NASA FIRMS API (`FIRMS_MAP_KEY`), kuota unduhan, serta latensi orbit satelit kutub (S-NPP / NOAA-20 VIIRS yang hanya melintas 1–2 kali per hari) menjadi faktor pembatas pelacakan seketika. **[Asumsi]**
4. **Lisensi dan Batasan Kuota Prakiraan Angin Open-Meteo:**
   Open-Meteo mensyaratkan atribusi **CC BY 4.0** dan memiliki *rate limit* per jam; *caching* lokal otomatis dan cadangan reanalisis ERA5-Land dari ECMWF CDS belum diintegrasikan ke kode produksi. **[Literatur]**
5. **Temuan Audit Dataset Eksternal (SmokeViz):**
   Audit langsung pada sampel SmokeViz (NeurIPS 2025) membuktikan: (a) hanya RGB 3-kanal tanpa kanal termal/temporal, (b) tanpa georeferensi EPSG, (c) label poligon 3 kelas (*Heavy, Medium, Light*) pada vegetasi Amerika Utara (GOES-16 ABI), dan (d) nilai piksel sudah mengalami *per-patch min-max stretch*. Hasil Fase 1b E2–E3 mengonfirmasi adanya *domain shift* kuat pada statistik Batch Normalization antar-sensor. **[Terukur]**
6. **Kalibrasi Ambang Batas Topeng Awan Dingin Tropis:**
   Ambang $T_{B13} < 265\ \text{K}$ adalah aturan awal; awan sirus tipis tropis yang bertemperatur relatif hangat ($265\text{–}273\ \text{K}$) namun menyerupai asap tipis belum dievaluasi toleransinya secara kuantitatif. **[Usulan desain]**
7. **Metrik Pemantauan API yang Masih Terbuka:**
   Latensi ketersediaan sejati NASA FIRMS berbasis waktu "pertama-terlihat", waktu *run* model NWP pada Open-Meteo (untuk memverifikasi klaim 6 jam global / 1–3 jam regional), serta konfirmasi penyebab lonjakan tempo maksimum 20 menit pada `himawari_s3` (dugaan jeda JMA `02:40 UTC`) masih **[Belum Diverifikasi]**.

---

## 15. Glosarium: Istilah Penting untuk Pemula Telekomunikasi

1. **Reflektansi (Albedo):**
   Rasio perbandingan antara intensitas radiasi matahari yang dipantulkan oleh permukaan bumi kembali ke sensor satelit terhadap total radiasi matahari yang datang. Nilainya dinormalisasi antara 0,0 (menyerap seluruh cahaya / gelap sempurna) hingga 1,0 (memantulkan seluruh cahaya / putih cemerlang). Pada kanal optik (B01–B04), asap karhutla memiliki reflektansi sedang, sedangkan awan tebal memiliki reflektansi sangat tinggi. **[Literatur]**
2. **Brightness Temperature (Suhu Kecerahan - TB):**
   Temperatur ekuivalen suatu benda hitam sempurna (*blackbody*) dalam satuan Kelvin ($K$) yang akan memancarkan jumlah radiasi termal yang sama pada panjang gelombang tertentu, dihitung menggunakan pembalikan persamaan Planck:

$$
T_B = \frac{h \cdot c}{k \cdot \lambda \cdot \ln\left(\frac{2 \cdot h \cdot c^2}{\lambda^5 \cdot L_\lambda} + 1\right)}
$$

   Di mana $L_\lambda$ adalah radiansi spektral yang diukur satelit. Kanal B13 (10,4 µm) mengukur suhu puncak awan atau permukaan bumi. **[Literatur]**
3. **Topeng Awan Dingin (TB13 < 265 K):**
   Aturan penyaringan fisis yang menetapkan bahwa setiap piksel dengan suhu kecerahan inframerah termal kanal 13 di bawah 265 K (sekitar -8,15°C) dipastikan merupakan awan konvektif tinggi atau lapisan es puncak troposfer, bukan asap gambut dekat permukaan tanah tropis yang bersuhu hangat (>275 K). **[Usulan desain]**
4. **Resampling Bilinear vs Area-Averaging:**
   - *Bilinear Interpolation:* Mengestimasi nilai piksel baru berdasarkan interpolasi rata-rata terbobot jarak dari 4 piksel tetangga terdekat. Sangat cocok untuk memperhalus atau memperbesar citra dari resolusi kasar (2 km) ke resolusi target (1 km).
   - *Area-Averaging (Box Aggregation):* Menghitung nilai piksel baru berdasarkan rata-rata murni seluruh piksel asal yang berada di dalam luasan kotak target. Wajib digunakan saat memperkecil (*downsampling*) pita resolusi tajam (misal B03 0,5 km ke 1 km) agar energi pantulan radiometrik tetap lestari tanpa menghasilkan artefak interferensi (*aliasing*). **[Literatur]**
5. **Intersection over Union (IoU) / Jaccard Index:**
   Metrik evaluasi standar untuk segmentasi citra yang mengukur rasio antara luas area perpotongan (*irisan*) prediksi dan label asli terhadap luas area gabungan (*union*) keduanya:

$$
\text{IoU} = \frac{|A \cap B|}{|A \cup B|} = \frac{\text{TP}}{\text{TP} + \text{FP} + \text{FN}}
$$

6. **Presisi (Precision), Recall, dan F1-Score:**
   - *Presisi (Precision):* Dari seluruh piksel yang diprediksi model sebagai asap, berapa persen yang benar-benar asap asli? $\text{Presisi} = \frac{\text{TP}}{\text{TP} + \text{FP}}$.
   - *Recall (Sensitivitas):* Dari seluruh piksel asap asli yang ada di lapangan, berapa persen yang berhasil ditemukan oleh model? $\text{Recall} = \frac{\text{TP}}{\text{TP} + \text{FN}}$.
   - *F1-Score (Dice Coefficient):* Nilai rata-rata harmonik antara Presisi dan Recall: $\text{F1} = 2 \cdot \frac{\text{Presisi} \cdot \text{Recall}}{\text{Presisi} + \text{Recall}}$.
7. **Pembagian per Hari (Split by Day) dan Bahaya Kebocoran Data (*Data Leakage*):**
   Aturan bahwa seluruh potongan adegan yang diambil pada **tanggal kalender yang sama** wajib diletakkan pada kelompok yang sama (semua masuk set latih ATAU semua masuk set uji; di `eval/test_split_integrity.py` diperkuat menjadi pengelompokan per kejadian dengan jarak $\le 3$ hari kalender). Bila potongan pada jam 03:00 UTC dimasukkan ke set latih dan potongan pada jam 04:00 UTC pada hari yang sama dimasukkan ke set uji, model akan "menyontek" pola cuaca, awan, dan bentuk gumpalan asap yang hampir identik. Ini disebut kebocoran data (*data leakage*), yang menyebabkan metrik evaluasi tampak tinggi di atas kertas namun gagal total saat diuji pada hari baru di dunia nyata. **[Literatur]**
8. **Seed (Bilangan Pengacak Awal) dan Reproduksibilitas:**
   Nilai angka awal yang diberikan kepada pembangkit bilangan acak komputer (*pseudo-random number generator*) saat menginisialisasi bobot jaringan saraf tiruan atau mengocok urutan data. Dengan menetapkan nilai *seed* yang sama (misal *seed* 42), seluruh hasil eksperimen, bobot, dan kurva pelatihan dapat diulang (*reproduced*) secara identik oleh peneliti lain. Standar proyek Upwind mewajibkan pelaporan hasil sebagai rata-rata dan simpangan baku dari minimal tiga seed berbeda (misal seed 0, 1, 2 pada pilot). **[Usulan desain]**
9. **`acq_time` (Acquisition Time):** Waktu akuisisi pengamatan satelit dalam format `HHMM` UTC tanpa tanda titik dua (misal `709` berarti `07:09 UTC`).
10. **FRP (*Fire Radiative Power*):** Laju energi radiasi termal yang dipancarkan api dalam satuan megawatt (MW) pada deteksi titik panas FIRMS.
11. **FLDK (*Full Disk*):** Mode pemindaian penuh cakram bumi yang terlihat oleh satelit geostasioner Himawari setiap 10 menit.
12. **HSD (*Himawari Standard Data*):** Format berkas biner standar JMA untuk data radiometrik mentah instrumen AHI (terkompresi `.DAT.bz2` di AWS S3).
13. **Slot `current` (Open-Meteo):** Stempel waktu kelipatan 15 menit yang dipakai endpoint `/v1/forecast?current=...` untuk melaporkan kondisi cuaca terkini hasil interpolasi/prakiraan, berbeda dari waktu pembaruan *run* model NWP.
