# Desain Titik Panas Hulu Asap (Smoke-to-Source)

Dokumen ini mendefinisikan rancangan teknis dan metodologi untuk komponen **Smoke-to-Source** (Komponen D pada `ARSITEKTUR.md`), yaitu modul perankingan titik panas hulu asap (*smoke-to-source ranking*) untuk proyek Upwind.

Dokumen ini adalah dokumen desain (dokumentasi murni) dan tidak memuat kode implementasi model/pipeline. Setiap klaim dalam dokumen ini dilabeli secara eksplisit sesuai standar proyek: **[Literatur]**, **[Asumsi]**, atau **[Usulan desain]**.

---

## 1. Tujuan, Pengguna, dan Batasan Klaim

### 1.1 Tujuan Modul
Modul *Smoke-to-Source* bertujuan untuk menghubungkan gumpalan asap yang terdeteksi pada citra satelit geostasioner Himawari-9 dengan titik-titik panas (*hotspots*) aktif dari satelit polar (NASA FIRMS) yang berada di sektor hulu arah angin. Hasil analisis disajikan dalam bentuk daftar peringkat titik panas yang dilengkapi skor heuristik dan penjelasan satu kalimat berbahasa Indonesia. **[Usulan desain]**

### 1.2 Target Pengguna dan Pertanyaan yang Dijawab
Sistem melayani dua kelompok pengguna utama (sesuai `Tujuan.md` Bagian 3):
1. **Relawan Lapangan (Akses Ponsel/Sinyal Terbatas):**
   - *Pertanyaan yang dijawab:* "Di mana lokasi asap saat ini?", "Ke mana asap bergerak?", dan "Titik panas mana di sektor hulu yang paling berpotensi menjadi sumber utama dan perlu diprioritaskan untuk pemeriksaan lapangan?" **[Asumsi]**
2. **Komando Tim Satgas (Akses Desktop/Layar Lebar):**
   - *Pertanyaan yang dijawab:* "Bagaimana gambaran sebaran sektor hulu asap di seluruh wilayah?", "Berapa deviasi sudut gerak asap terhadap vektor angin lokal?", dan "Apakah titik panas berada di atas kubah lahan gambut berdaya radiasi (*FRP*) tinggi?" **[Asumsi]**

### 1.3 Batasan Klaim (Hal yang Tidak Diklaim)
Untuk menjaga kejujuran ilmiah (`Tujuan.md` Bagian 5 & 6, `PRD.md` Bagian 12):
- **Sistem TIDAK memprediksi arah penjalaran api (*fire spread prediction*).** Penentuan hulu asap adalah analisis retrospektif/real-time posisi asal asap, bukan simulasi dinamika kebakaran hutan di masa depan. **[Usulan desain]**
- **Sistem TIDAK menjamin 100% kebenaran koordinat titik api.** Deteksi hotspot satelit memiliki ketidakpastian spasial (klaim validasi BRIN 51,33% dalam radius 2 km di Kalteng belum diverifikasi sumber verbatimnya) dan asap dapat terbawa angin puluhan kilometer. Seluruh keluaran berlabel *"perkiraan, bukan jaminan"*. **[Asumsi]**

---

## 2. Spesifikasi Data Masukan, Lisensi, dan Akses

Modul ini mengintegrasikan tiga sumber data masukan utama:

| Data Masukan | Resolusi Spasial & Temporal | Latensi Operasional | Metode Akses & Integrasi Kode | Lisensi Resmi & Atribusi Terverifikasi |
| --- | --- | --- | --- | --- |
| **Titik Panas NASA FIRMS** (VIIRS 375m & MODIS 1km) | 375 m / 1 km; overpass satelit polar (2–4 kali/hari) | $<3$ jam (*Near Real-Time* / NRT) | REST API Area CSV (`pipeline/unduh_hotspot_firms.py`) memakai `MAP_KEY` gratis | **NASA Full & Open Data Policy** (`[Literatur]`). Atribusi wajib: *"We acknowledge the use of data and/or imagery from NASA's FIRMS (https://earthdata.nasa.gov/firms), part of NASA's LANCE and ESDIS."* |
| **Data Angin Open-Meteo** (Forecast / Archive) | $0,1^\circ - 0,25^\circ$ (~9–25 km); 1-jam | $<1$ jam (prakiraan & arsip historis) | REST API `/v1/forecast` & `/v1/archive` (`wind_speed_10m`, `wind_direction_10m`) | **CC BY 4.0** untuk data API (`[Literatur]`). Tautan atribusi wajib: `<a href="https://open-meteo.com/">Weather data by Open-Meteo.com</a>`. Kode server Open-Meteo berlisensi `AGPLv3` **dilarang disalin** ke repositori ini. |
| **Data Angin Copernicus CDS ERA5 / ERA5-Land** | ERA5: $0,25^\circ \times 0,25^\circ$; ERA5-Land: $0,1^\circ \times 0,1^\circ$; 1-jam | Penundaan harian ~5 hari (*Daily with ~5 days delay*) | CDS API / unduhan GRIB/NetCDF (khusus evaluasi retrospektif) | **Copernicus License (CC BY 4.0)** (`[Literatur]`). Atribusi wajib: *"[Generated using/Contains modified] Copernicus Climate Change Service information [year]. Neither EC nor ECMWF is responsible for any use..."* DOI: `10.24381/cds.adbb2d47` (ERA5) & `10.24381/cds.e2161bac` (ERA5-Land). |
| **Mask Segmentasi & Vektor Gerak Asap Model** | Grid kanonis 1 km ($0,01^\circ/\text{px}$); 10-menit (siang) | Sasaran $<60$ menit (siang hari) | Keluaran inferensi model U-Net (`SmokeFrame` JSON + overlay PNG) | Hasil olahan internal Upwind berbasis citra Himawari-9 JMA/NOAA AWS Open Data (`[Usulan desain]`). |

*Catatan Status Verifikasi Lisensi & Sensor:*
- NASA FIRMS: Diverifikasi pada 2026-11-30 via `https://www.earthdata.nasa.gov/engage/open-data-services-software-policies/data-information-guidance` dan `https://www.earthdata.nasa.gov/data/tools/firms/faq`. Produksi dan pengiriman data *near-real-time* (NRT) VIIRS Suomi NPP (`VIIRS_SNPP_NRT`) resmi berhenti pada **2 November 2026 pukul 13:00 UTC** (`https://www.earthdata.nasa.gov/data/tools/firms/faq`); operasional NRT beralih ke **NOAA-20 (`VIIRS_NOAA20_NRT`)** dan **NOAA-21 (`VIIRS_NOAA21_NRT`)**. **[Literatur]**
- Open-Meteo: Diverifikasi pada 2026-11-30 via `https://open-meteo.com/en/licence` dan `https://open-meteo.com/en/terms`.
- Copernicus CDS: Diverifikasi pada 2026-11-29 via `https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels` dan `.../reanalysis-era5-land`.
- Lapisan Peta Gambut (`is_peat`): Format spasial pasti peta tutupan gambut Riau/Kalteng belum diverifikasi dalam repositori `[Asumsi]`.

---

## 3. Definisi Operasional "Hulu" dan Formulas Penilaian Peringkat

### 3.1 Konversi Konvensi Vektor Angin dan Gerak
Terdapat perbedaan konvensi arah antara data meteorologi angin dan sistem koordinat kisi/gerak asap:
- **Konvensi Gerak Asap (`motion.direction_deg`):** Arah azimuth *ke mana* asap bergerak (derajat searah jarum jam dari Utara, $0^\circ = \text{Utara}, 90^\circ = \text{Timur}$; komponen $u > 0, v > 0$ mengindikasikan gerak ke Timur Laut). Sesuai `docs/KONTRAK_DATA.md` Bagian 3.1. **[Usulan desain]**
- **Konvensi Angin Meteorologi (`wind_direction_10m` Open-Meteo):** Arah azimuth *dari mana* angin bertiup ($180^\circ = \text{angin dari Selatan bertiup ke Utara}$), terverifikasi pada kode sumber resmi Open-Meteo (`https://raw.githubusercontent.com/open-meteo/open-meteo/main/Sources/App/Helper/Meteorology.swift`, `HTTP 200`, `atan2(u, v).radiansToDegrees + 180`). Peringkat hulu wajib memakai konvensi terverifikasi ini saat mengonversi ke arah gerak asap (`+180` derajat). **[Literatur]**
- **Rumus Konversi Komponen Angin Zonal ($u$) dan Meridional ($v$):**
  $$u = -s \cdot \sin\left(\theta_{\text{met}} \cdot \frac{\pi}{180}\right), \quad v = -s \cdot \cos\left(\theta_{\text{met}} \cdot \frac{\pi}{180}\right)$$
  di mana $s$ adalah kecepatan angin ($\text{m/s}$) dan $\theta_{\text{met}}$ adalah arah angin meteorologi. **[Literatur]**

### 3.2 Definisi Sektor Hulu (*Upwind Sector*)
Vektor hulu ($\vec{U}_{\text{hulu}}$) didefinisikan sebagai arah kebalikan dari vektor gerak asap/angin ($\theta_{\text{hulu}} = (\theta_{\text{gerak}} + 180^\circ) \bmod 360^\circ$).
Sektor hulu dispesifikasikan sebagai kerucut spasial beradius maksimum $D_{\max}$ (default: $20{,}0\text{ km}$) dan bukaan sudut $\pm \Delta \theta_{\max}$ (default: $45^\circ$) dari tepi hulu poligon mask asap ($E_{\text{hulu}}$). **[Usulan desain]**

### 3.3 Formula Skor Heuristik Peringkat (`RankedSource`)
Untuk setiap kandidat titik panas $i$ dalam jendela waktu $T_{\text{window}}$ (default: 12 jam):

$$S_i = w_d \cdot f_d(d_i) + w_\theta \cdot f_\theta(\Delta \theta_i) + w_c \cdot f_c(c_i) + w_p \cdot f_p(p_i)$$

di mana:
1. **Faktor Jarak ke Tepi Hulu ($f_d$):**
   $$f_d(d_i) = \max\left(0, 1 - \frac{d_i}{D_{\max}}\right)$$
   $d_i$ adalah jarak Euclidian (km) dari titik panas ke piksel terdekat pada tepi hulu mask asap $E_{\text{hulu}}$.
2. **Faktor Deviasi Sudut ($f_\theta$):**
   $$f_\theta(\Delta \theta_i) = \max\left(0, 1 - \frac{|\theta_i - \theta_{\text{hulu}}|}{\Delta \theta_{\max}}\right)$$
   $\Delta \theta_i$ adalah selisih sudut antara garis penghubung titik panas ke pusat asap dengan vektor hulu $\vec{U}_{\text{hulu}}$.
3. **Faktor Kepercayaan Hotspot ($f_c$):**
   Nilai kepercayaan ter-normalisasi $c_i \in [0, 1]$ dari FIRMS (VIIRS: *low*=0.3, *nominal*=0.7, *high*=1.0; MODIS: $0-100\% \rightarrow 0{,}0-1{,}0$).
4. **Faktor Lahan Gambut ($f_p$):**
   $$f_p(p_i) = \begin{cases} 1{,}2 & \text{jika } is\_peat = \text{true} \\ 1{,}0 & \text{jika } is\_peat = \text{false} \end{cases}$$

### 3.4 Tabel Parameter Belum Terkalibrasi
Seluruh parameter bobot dan ambang batas berstatus **[Usulan desain]** dan akan dikalibrasi pada Fase P4:

| Parameter | Simbol | Nilai Default [Usulan] | Satuan | Deskripsi & Fungsi |
| --- | --- | --- | --- | --- |
| Jendela Waktu Hotspot | $T_{\text{window}}$ | 12,0 | jam | Rentang pencarian deteksi FIRMS sebelum timestamp bingkai asap |
| Jarak Maksimum Hulu | $D_{\max}$ | 20,0 | km | Batas jarak maksimum hotspot dari tepi hulu asap |
| Deviasi Sudut Maksimum | $\Delta \theta_{\max}$ | 45,0 | derajat | Bukaan sudut sektor hulu dari arah vektor hulu |
| Bobot Komponen Jarak | $w_d$ | 0,40 | - | Bobot kedekatan hotspot ke tepi hulu mask asap |
| Bobot Kesesuaian Sudut | $w_\theta$ | 0,30 | - | Bobot keselarasan arah hotspot terhadap vektor hulu |
| Bobot Kepercayaan FIRMS | $w_c$ | 0,20 | - | Bobot tingkat keyakinan deteksi satelit |
| Bobot Lahan Gambut | $w_p$ | 0,10 | - | Bobot bonus untuk hotspot di atas lahan gambut |

---

## 4. Rencana Evaluasi Jujur (3 Adegan Pilot Kalteng)

### 4.1 Data Evaluasi dan Proksi Kebenaran Darat (*Ground Truth*)
Evaluasi performa pemeringkat hulu asap dilakukan pada 3 adegan pilot Kalteng (`asap_2019-09-05`, `asap_2019-09-14`, `terkini_2026-10-23`). Proksi kebenaran darat sumber kebakaran menggunakan data parut luka bakar (*burn scars*) Sentinel-2 / Landsat-8 retrospektif atau kluster titik panas terverifikasi. **[Usulan desain]**

### 4.2 Metrik Evaluasi Kuantitatif
- **Mean Reciprocal Rank (MRR):** Rata-rata kebalikan peringkat titik panas sumber asli dalam daftar rekomendasi ($MRR = \frac{1}{N} \sum \frac{1}{\text{rank}_i}$).
- **Hit Rate @ K (Hit@1, Hit@3):** Proporsi kejadian di mana titik panas sumber asli masuk dalam Top-1 atau Top-3 peringkat.
- **Rata-Rata Selisih Jarak (km):** Jarak spasial antara hotspot peringkat 1 dengan pusat kluster kebakaran sebenarnya.

### 4.3 Baseline Pembanding Wajib
Sesuai `ARSITEKTUR.md` Bagian 4 dan `PRD.md` FR-S5, skor heuristik **wajib dibandingkan** dengan dua pembanding sederhana:
1. **Baseline Titik Panas Terdekat:** Memilih titik panas yang memiliki jarak fisik terdekat ke pusat massa (*centroid*) mask asap.
2. **Baseline Acak (*Random Baseline*):** Memilih titik panas secara acak uniform dari seluruh hotspot aktif di wilayah studi.

### 4.4 Batasan Epistemologis (Hal yang Tidak Boleh Disimpulkan dari 3 Adegan)
- **TIDAK BUKTI GENERALISASI NASIONAL:** Performa pada 3 adegan Kalteng hanya merupakan uji kelayakan awal (*pilot desk check*) dan tidak membuktikan keandalan algoritma di seluruh Indonesia atau musim yang berbeda. **[Asumsi]**
- **DILARANG MENGARANG ANGKA HASIL:** Belum ada angka IoU/MRR/Hit@K yang diklaim sebelum skrip evaluasi `eval/eval_hulu_asap.py` dieksekusi secara nyata (`Tujuan.md` Bagian 4 & `AGENTS.md` Aturan 1).

---

## 5. Keterbatasan dan Risiko Operasional

1. **Risiko Tutupan Awan Tebal (`cloud_cover_fraction > 0,7`):** Awan kumulonimbus tebal menutupi pantulan spektral asap dan menghalangi deteksi sensor inframerah FIRMS. **[Literatur]**
2. **Deteksi Hotspot Bukan Mutlak Sumber Asap:** Deteksi panas FIRMS dapat dipicu oleh pembakaran sampah, cerobong industri, atau permukaan tanah panas (*false alarm*), serta memiliki variasi pergeseran posisi (klaim BRIN 51,33% dalam radius 2 km belum diverifikasi sumber verbatimnya). **[Asumsi]**
3. **Disparitas Angin Permukaan (10 m) vs Lapisan Asap (*Plume Elevation*):** Angin permukaan 10 m dari ERA5/Open-Meteo bisa memiliki arah dan kecepatan yang berbeda dibanding angin di lapisan perbatasan atmosfer (850 hPa ~ 1,5 km) tempat gumpalan asap tebal membumbung. **[Asumsi]**
4. **Celah Waktu Satelit Polar vs Geostasioner:** Citra Himawari diperbarui setiap 10 menit (khusus siang hari, SZA $< 85^\circ$), sedangkan lintasan satelit polar VIIRS/MODIS hanya terjadi 2–4 kali sehari, menciptakan celah waktu antara deteksi titik panas dan pembentukan asap terbaru. **[Literatur]**
5. **Duplikasi Lintas Satelit (NOAA-20 & NOAA-21):** Penggabungan deteksi dari `VIIRS_NOAA20_NRT` dan `VIIRS_NOAA21_NRT` (`pipeline/unduh_hotspot_firms.py::gabung_hotspot_multisat`) mempertahankan seluruh deteksi beserta satelit asalnya tanpa deduplikasi otomatis karena titik panas yang sama dapat terdeteksi pada jam lewat satelit yang berbeda. Oleh karena itu, modul pemeringkat hulu harus memperhitungkan potensi duplikasi lintas satelit saat menghitung skor dan menampilkan kandidat teratas. **[Usulan desain]**

---

## 6. Pemetaan Antarmuka Kontrak Data TypeScript (`web/src/types.ts`)

Rancangan modul *Smoke-to-Source* mematuhi sepenuhnya skema tipe TypeScript pada `web/src/types.ts` dan `ARSITEKTUR.md` Bagian 3 tanpa mengubah kontrak yang ada:

| Tipe Antarmuka TS (`web/src/types.ts`) | Bidang Terkait | Sumber Pemetaan dalam Desain |
| --- | --- | --- |
| `SmokeFrame` | `motion.direction_deg`, `motion.speed_kmh`, `motion.status_text` | Menyuplai arah gerak asap $\theta_{\text{gerak}}$ dan status ketersediaan vektor hulu (FR-S1). |
| `Hotspot` | `id`, `lat`, `lon`, `confidence`, `frp`, `is_peat` | Menyuplai posisi kandidat titik panas, daya radiasi api, dan status kubah gambut (FR-D6). |
| `WindSample` | `u`, `v`, `height_m`, `source` | Menyuplai vektor angin lokal 10 m ($u, v$) dari Open-Meteo / ERA5-Land (FR-D7). |
| `RankedSource` | `rank`, `score`, `factors`, `explanation` | Menyimpan peringkat ($1, 2, \dots$), skor ter-normalisasi ($0,0 - 1,0$), rincian faktor, dan kalimat penjelasan (FR-S3, FR-S4). |
| `RankedSourceFactors` | `distance_to_upwind_edge_km`, `angle_difference_deg`, `hotspot_confidence`, `peat_factor` | Rincian komponen penilaian ($d_i, \Delta \theta_i, c_i, p_i$) untuk transparansi dasbor. |

*Konfirmasi Kontrak:* Seluruh struktur JSON dan bidang antarmuka di atas adalah 100% konsisten dengan `docs/KONTRAK_DATA.md` Bagian 3.4 dan `web/src/types.ts` baris 56–73. Tidak ada usulan perubahan bidang kontrak data yang diajukan. **[Usulan desain]**

---

## 7. Implementasi dan Keterbatasan (`[Usulan desain]` / `[Asumsi]`)

Implementasi inti murni (tanpa jaringan) ditambahkan pada [`pipeline/smoke_to_source.py`](../pipeline/smoke_to_source.py) beserta uji sintetis *offline* pada [`eval/test_smoke_to_source.py`](../eval/test_smoke_to_source.py) dan studi kasus kualitatif pada [`docs/laporan/2026-12-16_studi-kasus-hulu.md`](laporan/2026-12-16_studi-kasus-hulu.md). Bagian rancangan awal 1–6 di atas dipertahankan apa adanya sebagai acuan historis desain.

### 7.1 Definisi Eksplisit yang Mengunci Celah Desain (`[Asumsi]`)
- **Titik acuan geometris (`tepi_hulu` & `sentroid`):** Pada [`pipeline/smoke_to_source.py`](../pipeline/smoke_to_source.py) (`ekstrak_titik_asap_dari_topeng` / `ekstrak_titik_asap_dari_geojson`, baris `172–283`), sentroid area asap dan daftar piksel/verteks tepi diekstrak secara deterministik; kemudian `cari_tepi_hulu` (baris `286–312`) memilih **satu** titik tepi paling hulu (proyeksi maksimum searah ASAL angin relatif terhadap sentroid). Dalam `peringkat_hotspot_hulu` (baris `364`, `407`, `425–427`), jarak dan *bearing* tiap kandidat hotspot (`jarak_dan_bearing_wgs84`) **dihitung terhadap satu titik tunggal `tepi_hulu`**, bukan terhadap `sentroid_asap` dan bukan jarak terdekat ke seluruh himpunan piksel topeng.
- **Batas jarak dinamis ($d_{\max}$) & Peringatan Sebaran Topeng:** Menggantikan angka statis awal `20 km` pada studi kasus, modul memakai $d_{\max} = \max(0,\ v_{\text{angin\_km/h}}) \times T$ dengan $T = 12\text{ jam}$ dan $\Delta\theta = \pm 45^\circ$. Apabila $v = 0\text{ km/h}$, seluruh kandidat ditolak (`d_maks = 0`). Di sisi tampilan web (`web/src/components/StatusBanner.tsx`), jarak geodesik `sentroid_asap`–`tepi_hulu` dibandingkan langsung terhadap `d_maks_km` pada JSON; bila jarak melebihi `d_maks_km`, antarmuka menampilkan peringatan kuning bahwa titik acuan hulu tidak mewakili satu gumpalan asap dan hasil peringkat tidak bermakna (`143 km > 120 km` dan `122 km > 56 km` pada dua studi kasus G2; lihat [`docs/laporan/2026-12-18_sebaran-topeng.md`](laporan/2026-12-18_sebaran-topeng.md)).
- **Jendela waktu & skor multiplikatif terkunci:** Rentang `±12 jam UTC` terhadap waktu citra; skor kandidat lolos dihitung sebagai $(\text{FRP}/\text{FRP}_{\max}) \times \cos(\Delta\theta_i) \times \exp(-d_i / d_{\text{skala}})$ dengan $d_{\text{skala}} = 20\text{ km}$. Seluruh parameter dikunci di `PARAMETER_HULU_DEFAULT` tanpa penyetelan pada data studi kasus.
- **Lapisan gambut (`is_peat`):** Karena berkas peta gambut belum terverifikasi di repositori, `peat_factor` disetel `1.0` (`is_peat = False`) pada studi kasus G2.

### 7.2 Keterbatasan Implementasi Saat Ini
1. **Belum ada evaluasi kuantitatif *ground truth* / *baseline* pembanding:** Modul `eval/eval_hulu_asap.py` (MRR/Hit@K terhadap parut luka bakar Sentinel-2/Landsat-8 serta *baseline* jarak terdekat dan acak) belum diimplementasikan.
2. **Studi kasus baru 2 adegan Kalteng (`dataset_g2_v3`):** Menghasilkan peringkat kandidat kualitatif tanpa klaim akurasi atau atribusi kausal (`kalteng_2019-09-24`: `22` kandidat; `kalteng_2023-10-02`: `6` kandidat); pada keduanya jarak sentroid–tepi hulu melebihi `d_maks` (`143 km > 120 km` dan `122 km > 56 km`).
3. **Sensitivitas titik `tepi_hulu` tunggal pada gumpalan terpencar & keterbatasan angin 10 m / VIIRS ~2 lintasan per hari** tetap berlaku sebagaimana dirinci pada laporan studi kasus.
4. **Kotak kueri FIRMS lebih sempit daripada domain topeng Himawari:** Dalam [`pipeline/unduh_hotspot_firms.py`](../pipeline/unduh_hotspot_firms.py) (`BBOX_AREAS`), rentang unduhan FIRMS untuk **Riau** adalah `100,0–104,0 BT`, `-1,1–2,5 LU` dan untuk **Kalteng** adalah `111,0–116,0 BT`, `-3,5–0,8 LU`. Sementara itu, domain topeng Himawari di [`pipeline/pembuat_dataset.py`](../pipeline/pembuat_dataset.py) (`KOTAK_GRID`) adalah `97,5–106,5 BT`, `-2,6–2,4 LU` (Riau) dan `109,8–116,2 BT`, `-4,8` s.d. `-0,2 LU` (Kalteng). Akibatnya, sisi barat, timur, dan selatan domain topeng berada di luar kotak kueri FIRMS sehingga kandidat hotspot di tepi-tepi tersebut tidak terambil saat memakai kueri wilayah bawaan (perbedaan batas ini dicatat apa adanya tanpa diubah).
