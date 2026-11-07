# Laporan Analisis Histogram Per Kelas Label dan TB13 di Atas Label Konsensus Terregistrasi

Laporan teknis evaluasi distribusi radiometrik dan termal per kelas label konsensus terregistrasi pada tiga adegan pilot Kalteng, penghitungan jarak Wasserstein-1 dan Bhattacharyya, serta evaluasi baseline ambang Otsu dua skenario.

---

## A. Tugas dan Cabang

- **Peran**: Agen penulis laptop-1 (Windows/PowerShell).
- **Worktree**: `C:\Users\ADMIN\histogram_kelas` (di luar repositori utama `C:\Users\ADMIN\upwind_proj`).
- **Cabang Git**: `laptop1/histogram-kelas` (dibuat dari `origin/main` commit `a15e548`, hasil merge PR #14).
- **Status Data Masukan**: `D:\upwind_data\dataset_p3a_label_v1` dan `D:\upwind_data\dataset_p3a_fisik_v3` hanya dibaca (tanpa modifikasi).
- **Direktori Luaran**: `D:\upwind_data\histogram_kelas\` (luar repo).

---

## B. Perintah yang Dijalankan dan Angka Penting

### 1. Pemetaan Kanal Satelit Himawari t0

Berdasarkan definisi resmi [`pipeline/pembuat_dataset.py`](file:///c:/Users/ADMIN/histogram_kelas/pipeline/pembuat_dataset.py) (`KANAL_DESKRIPSI`), indeks kanal t0 dipetakan sebagai berikut:

| Simbol Kanal | Indeks Larik | Nama Kanal Internal | Satuan Fisik | Jenis Fitur |
| :--- | :---: | :--- | :--- | :--- |
| **B01** | `0` | `t0_B01_albedo` | Albedo (reflektansi TOA, rentang $[0, 1]$) | Optik (Biru) |
| **B03** | `2` | `t0_B03_albedo` | Albedo (reflektansi TOA, rentang $[0, 1]$) | Optik (Merah) |
| **B04** | `3` | `t0_B04_albedo` | Albedo (reflektansi TOA, rentang $[0, 1]$) | Optik (Vegetasi / NIR) |
| **B13** | `5` | `t0_B13_TB_kelvin` | Kelvin (K) | Inframerah Bersih (*Clean Window*) |

*Catatan*: Seluruh analisis menggunakan fitur bingkai saat ini ($t_0$) murni tanpa tumpukan delta waktu.

---

### 2. Rekonstruksi Mozaik 460x640 dan Penghindaran Penghitungan Ganda

Setiap adegan direkonstruksi dari 6 potongan patch Kalteng ($256 \times 256$) berdasarkan koordinat irisan `KOTAK_GRID["kalteng"]["slices"]`.
- Untuk mencegah bias akibat tumpang tindih patch (kolom overlap 64 px, baris overlap 52 px), seluruh analisis dijalankan di atas kanvas mozaik penuh $460 \times 640$ ($294.400$ piksel).
- **Asersi Tumpang Tindih**: Diimplementasikan asersi identitas numerik pada setiap area tumpang tindih (`assert_array_equal` pada label, mask A, mask B, luar bingkai, dan cloud mask; `assert_allclose` toleransi $10^{-5}$ pada fitur fisik). Asersi lulus $100\%$ tanpa ada disparitas nilai piksel antar-patch.

---

### 3. Definisi Kelas, Penyaringan, dan Jumlah Piksel

#### Definisi Kelas Mutually Exclusive
Di dalam area sah (`luar_bingkai == 0`):
1. **Kelas 1 ("pasti")**: `label == 1` (disepakati oleh penganotasi A dan B tanpa keraguan).
2. **"hanya-A"**: `mask_a == 1` dan `mask_b == 0`.
3. **"hanya-B"**: `mask_b == 1` dan `mask_a == 0`.
4. **Kelas 0 ("bukan")**: `label == 0` (disepakati di luar poligon asap).

#### Penyaringan Piksel
- **Piksel Luar Bingkai**: Tepat $7.680$ piksel ($2{,}61\%$) per adegan dibuang dari seluruh kelas karena berada di luar jangkauan citra anotasi asli $P$.
- **Penyaringan Daylight**: Ketiga adegan pilot diambil pada siang hari tropis dengan sudut zenit surya $SZA \approx 22^{\circ}$ s.d. $25^{\circ}$ (`daylight == True` untuk $100\%$ piksel). Tidak ada piksel yang dibuang karena non-daylight.
- **Total Piksel Sah**: Tepat $286.720$ piksel ($97{,}39\%$) per adegan dianalisis secara lengkap.

#### Tabel Jumlah Piksel Per Kelas Per Adegan

| Adegan | Satelit | Kelas 1 Pasti | Hanya-A | Hanya-B | Kelas 0 Bukan | Total Piksel Sah | Luar Bingkai (Dibuang) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`asap_2019-09-05`** | Himawari-8 | $8.191$ ($2{,}86\%$) | $4.224$ ($1{,}47\%$) | $11.934$ ($4{,}16\%$) | $262.371$ ($91{,}51\%$) | $286.720$ | $7.680$ |
| **`asap_2019-09-14`** | Himawari-8 | $61.101$ ($21{,}31\%$) | $6.227$ ($2{,}17\%$) | $62.300$ ($21{,}73\%$) | $157.092$ ($54{,}79\%$) | $286.720$ | $7.680$ |
| **`terkini_2026-10-23`** | Himawari-9 | $69.998$ ($24{,}41\%$) | $8.010$ ($2{,}79\%$) | $28.402$ ($9{,}91\%$) | $180.310$ ($62{,}89\%$) | $286.720$ | $7.680$ |

#### Fraksi Awan Dingin (`cloud_mask == 1`, $TB_{13} < 265$ K)
- **`asap_2019-09-05`**: $0{,}00\%$ pada seluruh kelas.
- **`asap_2019-09-14`**: Kelas 1: $0{,}00\%$, Hanya-A: $0{,}00\%$, **Hanya-B: $12{,}90\%$**, Kelas 0: $5{,}47\%$.
- **`terkini_2026-10-23`**: Kelas 1: $0{,}00\%$, Hanya-A: $0{,}00\%$, Hanya-B: $0{,}00\%$, Kelas 0: $0{,}25\%$.

**[Literatur]** Asap karhutla di lapisan batas atmosfer tidak bertemperatur beku ($TB_{13} \gg 265$ K). Kehadiran $12{,}90\%$ awan dingin pada kelas Hanya-B tanggal 14 Sep membuktikan adanya kontaminasi awan tinggi pada poligon penganotasi B.

---

### 4. Definisi Bin Tetap (Ditetapkan Sebelum Komputasi)

Mengikuti protokol baku tanpa perubahan pasca-hasil:
1. **Kanal Albedo (B01, B03, B04)**: Rentang $[0{,}0, 1{,}0]$, lebar bin $0{,}02$ ($50$ bin reguler) ditambah $1$ bin overflow ($> 1{,}0$) dan $1$ bin underflow ($< 0{,}0$).
   - Fraksi piksel di luar rentang $[0, 1]$: $0{,}00\%$ pada seluruh adegan dan kelas.
2. **Kanal TB13 (B13)**: Rentang $[200{,}0, 330{,}0]$ K, lebar bin $2{,}0$ K ($65$ bin reguler) ditambah overflow ($> 330$ K) dan underflow ($< 200$ K).
   - Fraksi piksel di luar rentang $[200, 330]$ K: $0{,}00\%$ pada seluruh adegan dan kelas.

---

### 5. Ringkasan Statistik Piksel Mentah dan Jarak Distribusi

#### a. Adegan `asap_2019-09-05` (Himawari-8, Asap Tipis / Lokal)

| Kanal | Median Kelas 1 | Median Hanya-A | Median Hanya-B | Median Kelas 0 | Jarak Wasserstein-1 (1 vs 0) | Jarak Wasserstein-1 (A vs B) | Jarak Bhattacharyya (1 vs 0) | Ambang Otsu | IoU Otsu (ragu=0) | IoU Otsu (ragu abaikan) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **B01** (albedo) | $0{,}215$ | $0{,}223$ | $0{,}169$ | $0{,}157$ | $0{,}0442$ | $0{,}0323$ | $0{,}1264$ | $0{,}221$ | $0{,}0807$ | $0{,}0859$ |
| **B03** (albedo) | $0{,}142$ | $0{,}143$ | $0{,}104$ | $0{,}092$ | $0{,}0406$ | $0{,}0253$ | $0{,}1540$ | $0{,}182$ | $0{,}0472$ | $0{,}0477$ |
| **B04** (albedo) | $0{,}318$ | $0{,}297$ | $0{,}322$ | $0{,}316$ | $0{,}0807$ | $0{,}0426$ | $0{,}1451$ | $0{,}196$ | $0{,}0399$ | $0{,}0436$ |
| **B13** (K) | $299{,}65$ | $298{,}19$ | $299{,}40$ | $296{,}70$ | $2{,}3221$ K | $1{,}1481$ K | $0{,}2561$ | $298{,}12$ K | $0{,}0607$ | $0{,}0687$ |

*Hasil Negatif*: Pada adegan 5 Sep, kepulan asap bersifat tipis. Distribusi albedo asap sangat bertumpang tindih dengan reflektansi permukaan darat tropis (Wasserstein 1 vs 0 hanya $0{,}04$). Ambang global Otsu gagal memisahkan asap (IoU $< 0{,}09$).

---

#### b. Adegan `asap_2019-09-14` (Himawari-8, Asap Tebal Masif)

| Kanal | Median Kelas 1 | Median Hanya-A | Median Hanya-B | Median Kelas 0 | Jarak Wasserstein-1 (1 vs 0) | Jarak Wasserstein-1 (A vs B) | Jarak Bhattacharyya (1 vs 0) | Ambang Otsu | IoU Otsu (ragu=0) | IoU Otsu (ragu abaikan) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **B01** (albedo) | $0{,}290$ | $0{,}272$ | $0{,}212$ | $0{,}148$ | $0{,}1251$ | $0{,}0548$ | $0{,}5618$ | $0{,}238$ | $0{,}4800$ | **$0{,}6449$** |
| **B03** (albedo) | $0{,}210$ | $0{,}202$ | $0{,}145$ | $0{,}084$ | $0{,}1198$ | $0{,}0453$ | $0{,}5232$ | $0{,}187$ | $0{,}3806$ | **$0{,}4917$** |
| **B04** (albedo) | $0{,}343$ | $0{,}382$ | $0{,}345$ | $0{,}085$ | $0{,}1810$ | $0{,}0297$ | $0{,}5110$ | $0{,}202$ | $0{,}3149$ | **$0{,}4859$** |
| **B13** (K) | $297{,}00$ | $296{,}75$ | $297{,}90$ | $296{,}13$ | $4{,}2123$ K | $10{,}5777$ K | $0{,}0757$ | $269{,}16$ K | $0{,}2274$ | $0{,}2925$ |

*Temuan Signifikan*: Pada asap tebal masif, pemisahan optik sangat kuat (Bhattacharyya $> 0{,}5$). Baseline ambang Otsu pada kanal B01 ($T=0{,}238$) mencapai IoU $0{,}4800$ (ragu=bukan) dan melonjak menjadi **$0{,}6449$** ketika piksel ragu diabaikan. Hal ini mengonfirmasi bahwa daerah keraguan (hanya-B) berada tepat di perbatasan nilai ambang.

---

#### c. Adegan `terkini_2026-10-23` (Himawari-9, Asap Masif Sensor Baru)

| Kanal | Median Kelas 1 | Median Hanya-A | Median Hanya-B | Median Kelas 0 | Jarak Wasserstein-1 (1 vs 0) | Jarak Wasserstein-1 (A vs B) | Jarak Bhattacharyya (1 vs 0) | Ambang Otsu | IoU Otsu (ragu=0) | IoU Otsu (ragu abaikan) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **B01** (albedo) | $0{,}419$ | $0{,}392$ | $0{,}337$ | $0{,}243$ | $0{,}1452$ | $0{,}0503$ | $0{,}5571$ | $0{,}296$ | $0{,}4058$ | **$0{,}4976$** |
| **B03** (albedo) | $0{,}414$ | $0{,}310$ | $0{,}241$ | $0{,}157$ | $0{,}2039$ | $0{,}0600$ | $0{,}6236$ | $0{,}248$ | $0{,}4718$ | **$0{,}5447$** |
| **B04** (albedo) | $0{,}454$ | $0{,}364$ | $0{,}316$ | $0{,}184$ | $0{,}2287$ | $0{,}0511$ | $0{,}5763$ | $0{,}228$ | $0{,}3651$ | **$0{,}4495$** |
| **B13** (K) | $294{,}94$ | $296{,}06$ | $295{,}49$ | $292{,}90$ | $2{,}9176$ K | $0{,}9112$ K | $0{,}1464$ | $290{,}91$ K | $0{,}2872$ | $0{,}3368$ |

*Catatan Karakteristik Sensor*:
**[Asumsi]** Citra 23 Okt 2026 terekam oleh instrumen AHI pada satelit Himawari-9, sedangkan citra 2019 terekam oleh Himawari-8. Reflektansi latar belakang dan respons termal laut/darat menunjukkan offset sistemik (median B01 kelas 0 naik ke $0{,}243$ vs $0{,}148$ pada 2019). Sesuai aturan, data dilaporkan apa adanya tanpa rekalibrasi ad-hoc.

---

### 6. Berkas Luaran di `D:\upwind_data\histogram_kelas\`

- **12 Berkas CSV Hitungan Mentah**: Mencatat hitungan piksel eksak per bin untuk setiap kelas (`histogram_hitungan_mentah_<scene_id>_<kanal>.csv`).
- **3 Berkas JSON Metrik Adegan**: Menyimpan seluruh metrik statistik per adegan (`metrik_histogram_<scene_id>.json`).
- **1 Berkas JSON Ringkasan Global**: `ringkasan_semua_adegan.json`.
- **12 Berkas PNG Panel Histogram**: Menampilkan kurva densitas, posisi ambang Otsu, dan ringkasan metrik deskriptif (`panel_histogram_<scene_id>_<kanal>.png`).

---

## C. Status Pengujian Unit

Seluruh 5 pengujian unit pada [`eval/test_histogram_kelas.py`](file:///c:/Users/ADMIN/histogram_kelas/eval/test_histogram_kelas.py) lulus $100\%$:
1. `test_jumlah_histogram_sama_dengan_jumlah_piksel_kelas`: Hitungan histogram bin tetap menjumlahkan secara eksak seluruh piksel termasuk overflow/underflow.
2. `test_asersi_tumpang_tindih_mozaik_sintetis`: Memverifikasi mekanisme pendeteksian inkonsistensi area irisan.
3. `test_wasserstein_distribusi_geseran_delta`: Memverifikasi jarak Wasserstein-1 pada pergeseran $\delta = 0{,}150$ menghasilkan $0{,}150$.
4. `test_bhattacharyya_distribusi_identik`: Memverifikasi jarak Bhattacharyya pada dua distribusi identik adalah $0{,}0$.
5. `test_ambang_otsu_bimodal_sintetis`: Memverifikasi fungsi Otsu numpy mampu menemukan ambang di titik tengah plato variansi maksimum ($t \approx 0{,}50$).

---

## D. BELUM DIVERIFIKASI / TIDAK DIKERJAKAN

- **TIDAK DIKERJAKAN**: Penggabungan (*merge*) cabang `laptop1/histogram-kelas` ke `origin/main` (dilarang; merge hanya dilakukan oleh pemilik proyek).
- **TIDAK DIKERJAKAN**: Koreksi atau rekalibrasi offset radiometrik sensor Himawari-9 terhadap Himawari-8 (dilaporkan apa adanya).
- **BELUM DIVERIFIKASI**: Performa model inferensi segmentasi mendalam (U-Net) pada distribusi fitur ini.

---

## E. Penyimpangan dari Tugas

Nihil. Seluruh instruksi (pemetaan kanal, asersi mozaik tumpang tindih, definisi 4 kelas mutually exclusive, penetapan bin tetap sebelum kalkulasi, perhitungan metrik fisik mentah, dua skenario evaluasi baseline Otsu, penyimpanan berkas besar ke direktori eksternal, dan penataan branch/worktree terisolasi) dilaksanakan secara disiplin dan presisi.

---

## F. Dampak ke Gerbang

- **Node LP (Label konsensus di patch)**: Telah selesai (`selesai`) dan digabungkan ke `origin/main` melalui PR #14.
- **Node HK (Histogram per kelas)**: Selesai (`selesai`). Distribusi radiometrik dan termal kebenaran darat pilot Kalteng telah terdokumentasi lengkap dan terverifikasi secara analitik.
- **Gerbang G1 / L5 (Reviu Independen)**: Bukti pemisahan fitur kelas 1 vs kelas 0 dan karakterisasi wilayah perselisihan (hanya-A vs hanya-B) kini siap diajukan kepada dosen pembimbing dan pereviu independen.

---

## G. Usulan Langkah Berikutnya

1. Menyampaikan laporan histogram dan visual panel PNG kepada dosen pembimbing untuk evaluasi pemisahan fisik kanal AHI sebelum pelatihan model.
2. Menyiapkan arsitektur baseline pembelajaran mesin (Random Forest / U-Net) dengan pembobotan *loss* yang mengabaikan piksel ragu (skenario ii) atau memperlakukannya sebagai *soft-label*.

Diagram diperbarui: ya, node yang berubah: LP (jalan -> selesai), HK (node baru, status selesai).
