# Laporan Reviu Independen G1: Verifikasi Label Pilot dan Dataset Konsensus

Laporan reviu independen atas kesepakatan label anotasi pilot, registrasi koordinat spasial, partisi konsensus, dan integritas dataset patch label v1 sebelum penguncian label pilot (node L6).

---

## A. Tugas dan Cabang

- **Tugas**: Reviu independen G1 atas label pilot (read-only terhadap data dan kode proyek).
- **Peran**: Penguji independen (*independent reviewer*).
- **Lingkungan**: Laptop-1 (Windows 11, PowerShell, Python 3.14.7, NumPy 2.5.2, SciPy 1.18.1, Pillow 13.0.0).
- **Worktree**: `C:\Users\ADMIN\reviu_g1` (di luar repositori utama `C:\Users\ADMIN\upwind_proj`).
- **Cabang Git**: `reviu/g1-label-pilot` berbasis `origin/main` (`47d8a6c Merge pull request #15`).
- **Skrip Reviu Mandiri**: `reviu/g1/verifikasi_raster_konsensus.py`, `reviu/g1/verifikasi_registrasi_affine.py`, `reviu/g1/verifikasi_dataset_patch.py`.
- **Data Keluaran Reviu**: Tersimpan di `D:\upwind_data\reviu_g1\`.
- **Diagram diperbarui**: tidak (status node L6 tidak diubah; hanya pengguna yang mengunci label pilot).

---

## B. Perintah yang Dijalankan dan Keluaran Penting

Berikut adalah rangkuman perintah independen yang dijalankan:

1. **Prasyarat Status PR #15**:
   ```powershell
   gh pr view 15
   ```
   *Keluaran*: `state: MERGED` (commit `47d8a6c`), prasyarat terpenuhi.

2. **Verifikasi Rasterisasi dan Konsensus 4-Kelas**:
   ```powershell
   python reviu/g1/verifikasi_raster_konsensus.py
   ```
   *Keluaran penting*:
   - `asap_2019-09-05`: Corner IoU = 0,335410 (Lap: 0,3354), Dice = 0,502332 (Lap: 0,5023). Center IoU = 0,332871, Dice = 0,499480. Delta IoU = -0,002538. Cocok 4 kelas: True.
   - `asap_2019-09-14`: Corner IoU = 0,468476 (Lap: 0,4685), Dice = 0,638044 (Lap: 0,638). Center IoU = 0,466752, Dice = 0,636443. Delta IoU = -0,001724. Cocok 4 kelas: True.
   - `terkini_2026-10-23`: Corner IoU = 0,655746 (Lap: 0,6557), Dice = 0,792085 (Lap: 0,7921). Center IoU = 0,656769, Dice = 0,792831. Delta IoU = +0,001023. Cocok 4 kelas: True.

3. **Verifikasi Registrasi Spasial Affine P ke N**:
   ```powershell
   python reviu/g1/verifikasi_registrasi_affine.py
   ```
   *Keluaran penting*:
   - `asap_2019-09-05`: Powell opt $s_x=0{,}979978, t_x=1{,}053, s_y=1{,}021969, t_y=1{,}857$ (Lap: $s_x=0{,}980034, t_x=0{,}950, s_y=1{,}021766, t_y=1{,}834$). Beda koordinat maks: $0{,}155$ px. Korelasi: $0{,}6304 \to 0{,}9936$ (Lap: $0{,}6246 \to 0{,}9926$).
   - `asap_2019-09-14`: Powell opt $s_x=0{,}979961, t_x=1{,}061, s_y=1{,}021951, t_y=1{,}862$ (Lap: $s_x=0{,}980365, t_x=0{,}907, s_y=1{,}021934, t_y=1{,}901$). Beda koordinat maks: $0{,}159$ px. Korelasi: $0{,}8244 \to 0{,}9969$ (Lap: $0{,}8143 \to 0{,}9965$).
   - `terkini_2026-10-23`: Powell opt $s_x=0{,}980590, t_x=0{,}853, s_y=1{,}022692, t_y=1{,}704$ (Lap: $s_x=0{,}980519, t_x=0{,}785, s_y=1{,}022676, t_y=1{,}720$). Beda koordinat maks: $0{,}114$ px. Korelasi: $0{,}9029 \to 0{,}9985$ (Lap: $0{,}9039 \to 0{,}9984$).

4. **Verifikasi Integritas Dataset Patch dan Konsensus Terregistrasi**:
   ```powershell
   python reviu/g1/verifikasi_dataset_patch.py
   ```
   *Keluaran penting*:
   - 18 patch `.npz`: kunci lengkap `['label', 'mask_a', 'mask_b', 'luar_bingkai']`, dtype `uint8`, dimensi `(256, 256)`.
   - Logika partisi kelas 1, 255, 0 terpenuhi $100\%$ tanpa pelanggaran.
   - Mozaik 6 irisan: tumpang tindih terbukti identik bit-for-bit di seluruh irisan.
   - Piksel valid per adegan tepat $286.720$ ($294.400 - 7.680$ luar bingkai).
   - Manifest cocok $100\%$ dengan data riil.
   - Mozaik patch identik bit-for-bit dengan `label_terregistrasi_*.png`.

5. **Pengujian Unit Otomatis**:
   ```powershell
   python -m unittest discover -s eval -p "test_*.py"
   ```
   *Keluaran*: `Ran 67 tests in 10.654s. OK.` (67 lulus, 0 gagal, 0 galat).

---

## 1. Definisi Gerbang (G1 dan G2)

Berdasarkan penelusuran dokumen kanonik proyek, berikut adalah kutipan persis teks dan nomor baris:

### Dari `docs/KONTEKS_DAN_LANGKAH.md`:
1. **Baris 158**:
   > `Selesai bila: dataset baru lulus uji dan reviu antar-laptop LULUS (gerbang G1).`
2. **Baris 163**:
   > `Target dari protokol IoU > 0,70 [belum divalidasi].`
3. **Baris 166**:
   > `Selesai bila: jumlah hari berlabel dan kesepakatan antar-penganotasi dicatat (gerbang G2, ambang ditentukan pemilik).`
4. **Baris 189–190**:
   > `| G1 | Dataset satuan fisik lulus uji dan reviu antar-laptop |`
   > `| G2 | Label cukup dan kesepakatan antar-penganotasi terukur (ambang oleh pemilik) |`
5. **Baris 222**:
   > `Keterbatasan: reviu agen terhadap agen dengan model serupa bisa memiliki bias yang sama. Untuk gerbang G1, G3, G4, G5 pemilik sebaiknya meminta tinjauan independen (misalnya dosen atau Claude di claude.ai dengan dokumen laporan yang ditempel).`

### Dari `docs/DIAGRAM_PROSES.md`:
1. **Baris 22**:
   > `  L4 --> L5["Reviu independen, G1"]:::belum`
2. **Baris 24–26**:
   > `  N1["Tambah adegan, 22 kandidat"]:::belum --> L6`
   > `  L5 --> L6["Label pilot terkunci"]:::belum`
   > `  L6 --> M1["Pilot Colab: dari nol, pralatih, zero-shot"]:::belum`

### Analisis Kritis Definisi dan Ambang Numerik:
- **Ambang Numerik $\text{IoU} > 0{,}70$ Tak Berdasar**:
  Angka target $\text{IoU} > 0{,}70$ pada baris 163 secara eksplisit ditandai `[belum divalidasi]`. Di lapangan, asap kebakaran gambut bersifat difus dengan batas yang sangat ambigu, menghasilkan IoU riil antara penganotasi A dan B sebesar $0{,}3354$, $0{,}4685$, dan $0{,}6557$. Angka target $0{,}70$ tidak bersumber dari literatur segmentasi asap satelit Himawari resolusi $1\text{–}2$ km dan tidak boleh digunakan sebagai kriteria kelulusan gerbang.
- **Diskrepansi Penamaan Gerbang (G1 vs G2)**:
  Terdapat inkonsistensi taksonomi antara `KONTEKS_DAN_LANGKAH.md` dan `DIAGRAM_PROSES.md`. Dalam `KONTEKS_DAN_LANGKAH.md`, Tahap 1 (dataset fisik) adalah G1, sedangkan Tahap 2 (label dan kesepakatan anotasi) adalah G2. Namun pada `DIAGRAM_PROSES.md`, node L5 (reviu independen label konsensus pilot) dilabeli "Reviu independen, G1" yang langsung membuka node L6 "Label pilot terkunci". Definisi gerbang saat ini tidak cukup tegas membedakan apakah gerbang pembuka L6 adalah G1 atau G2.

---

## 2. Hasil Verifikasi Independen (2a s.d. 2h)

### 2a. Rasterisasi GeoJSON A dan B ke Grid Anotasi $460 \times 640$
- **Metode**: Skrip independen `reviu/g1/verifikasi_raster_konsensus.py` membaca fitur poligon id 1 dan id 2 dari GeoJSON kanonik penganotasi A dan B, lalu merasterisasi ke kanvas $460 \times 640$ menggunakan PIL `ImageDraw.Draw.polygon` (termasuk interior rings/holes). Diuji pada dua konvensi koordinat:
  1. *Konvensi Sudut Piksel (`corner`)*: $(c, r) = \left(\frac{\text{lon} - x_0}{\Delta x}, \frac{y_0 - \text{lat}}{\Delta y}\right)$
  2. *Konvensi Pusat Piksel (`center`)*: $(c, r) = \left(\frac{\text{lon} - x_0}{\Delta x} + 0{,}5, \frac{y_0 - \text{lat}}{\Delta y} + 0{,}5\right)$
- **Tabel Perbandingan Metrik**:

| Adegan | Metrik | Nilai Mandiri (Corner) | Nilai Mandiri (Center) | Nilai Laporan | Selisih (Corner vs Lap) | Selisih Sensitivitas (Center - Corner) | Verdict |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `asap_2019-09-05` | IoU<br>Dice | 0,335410<br>0,502332 | 0,332871<br>0,499480 | 0,3354<br>0,5023 | +0,000010<br>+0,000032 | -0,002538<br>-0,002852 | **LULUS** |
| `asap_2019-09-14` | IoU<br>Dice | 0,468476<br>0,638044 | 0,466752<br>0,636443 | 0,4685<br>0,6380 | -0,000024<br>+0,000044 | -0,001724<br>-0,001601 | **LULUS** |
| `terkini_2026-10-23` | IoU<br>Dice | 0,655746<br>0,792085 | 0,656769<br>0,792831 | 0,6557<br>0,7921 | +0,000046<br>-0,000015 | +0,001023<br>+0,000746 | **LULUS** |

- **Bukti & Analisis**:
  Metrik laporan cocok sempurna dengan konvensi sudut piksel (selisih pembulatan $\le 0{,}00005$). Uji sensitivitas pusat vs sudut menunjukkan bahwa pergeseran setengah piksel ($0{,}005^\circ \approx 550$ m di khatulistiwa) hanya mengubah IoU sebesar $-0{,}0025$ hingga $+0{,}0010$.

---

### 2b. Pembentukan Empat Kelas Sendiri di Grid P
- **Metode**: Larik biner hasil rasterisasi diklasifikasikan secara element-wise murni:
  - Kelas 1 (pasti): $A \land B$
  - Kelas Hanya-A: $A \land \neg B$
  - Kelas Hanya-B: $\neg A \land B$
  - Kelas 0 (bukan asap): $\neg A \land \neg B$
- **Tabel Jumlah Piksel Mandiri vs `ringkasan_konsensus.json`**:

| Adegan | Kelas | Hitungan Mandiri [px] | Hitungan Laporan [px] | Selisih [px] | Verdict |
| :--- | :--- | :---: | :---: | :---: | :---: |
| `asap_2019-09-05` | Pasti (1)<br>Hanya-A<br>Hanya-B<br>Bukan (0)<br>**Total** | 8.184<br>4.250<br>11.966<br>270.000<br>**294.400** | 8.184<br>4.250<br>11.966<br>270.000<br>**294.400** | 0<br>0<br>0<br>0<br>**0** | **LULUS** |
| `asap_2019-09-14` | Pasti (1)<br>Hanya-A<br>Hanya-B<br>Bukan (0)<br>**Total** | 61.220<br>6.241<br>63.218<br>163.721<br>**294.400** | 61.220<br>6.241<br>63.218<br>163.721<br>**294.400** | 0<br>0<br>0<br>0<br>**0** | **LULUS** |
| `terkini_2026-10-23` | Pasti (1)<br>Hanya-A<br>Hanya-B<br>Bukan (0)<br>**Total** | 70.212<br>8.041<br>28.819<br>187.328<br>**294.400** | 70.212<br>8.041<br>28.819<br>187.328<br>**294.400** | 0<br>0<br>0<br>0<br>**0** | **LULUS** |

- **Bukti & Analisis**:
  Kesesuaian adalah $100\%$ mutlak ($0$ selisih piksel pada seluruh kelas dan adegan).

---

### 2c. Estimasi Affine P ke N dengan Metode Independen
- **Metode**: Tidak menggunakan pencocokan $4 \times 4$ jendela berbasis grid seperti pipeline. Menggunakan optimasi numerik global (*Powell minimization*) yang secara langsung memaksimalkan koefisien korelasi Pearson antara citra baru $N$ dan citra lama $P$ yang diinterpolasi secara bilinear (`scipy.ndimage.map_coordinates`) pada domain kontinu:
  $$c_P = s_x c_N + t_x, \quad r_P = s_y r_N + t_y$$
- **Tabel Parameter Affine Mandiri vs Laporan**:

| Adegan | Sumber | $s_x$ | $t_x$ [px] | $s_y$ | $t_y$ [px] | Korelasi (Sebelum $\to$ Sesudah) | Beda Maks Koordinat [px] | Verdict |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `asap_2019-09-05` | Laporan<br>Mandiri (Powell) | 0,980034<br>0,979978 | 0,950<br>1,053 | 1,021766<br>1,021969 | 1,834<br>1,857 | 0,6246 $\to$ 0,9926<br>0,6304 $\to$ 0,9936 | **0,155 px** (kolom: 0,103, baris: 0,116) | **LULUS** |
| `asap_2019-09-14` | Laporan<br>Mandiri (Powell) | 0,980365<br>0,979961 | 0,907<br>1,061 | 1,021934<br>1,021951 | 1,901<br>1,862 | 0,8143 $\to$ 0,9965<br>0,8244 $\to$ 0,9969 | **0,159 px** (kolom: 0,154, baris: 0,039) | **LULUS** |
| `terkini_2026-10-23` | Laporan<br>Mandiri (Powell) | 0,980519<br>0,980590 | 0,785<br>0,853 | 1,022676<br>1,022692 | 1,720<br>1,704 | 0,9039 $\to$ 0,9984<br>0,9029 $\to$ 0,9985 | **0,114 px** (kolom: 0,113, baris: 0,016) | **LULUS** |

- **Bukti & Analisis**:
  Kedua metode konvergen ke transformasi affine yang secara geometris ekuivalen pada tingkat sub-piksel: deviasi posisi spasial maksimum di seluruh bidang $460 \times 640$ adalah $\le 0{,}159$ piksel. Nilai korelasi pasca-registrasi mandiri bahkan sedikit lebih tinggi ($0{,}9936\text{–}0{,}9985$), mengonfirmasi keabsahan parameter registrasi pipeline.

---

### 2d. Integritas Dataset Patch `dataset_p3a_label_v1` (18 Patch NPZ)
- **Metode**: Skrip `reviu/g1/verifikasi_dataset_patch.py` memuat seluruh 18 berkas patch dan memeriksa:
  1. Kunci kamus, tipe data, dan dimensi array.
  2. Logika kebenaran kelas:
     - `label == 1` $\iff (\text{mask\_a} == 1 \land \text{mask\_b} == 1 \land \text{luar\_bingkai} == 0)$.
     - `label == 255` $\iff (\text{luar\_bingkai} == 1) \lor (\text{mask\_a} \neq \text{mask\_b} \land \text{luar\_bingkai} == 0)$.
     - `label == 0` $\iff (\text{mask\_a} == 0 \land \text{mask\_b} == 0 \land \text{luar\_bingkai} == 0)$.
  3. Mozaik bebas tumpang tindih $460 \times 640$ dari 6 irisan (`KOTAK_GRID["kalteng"]["slices"]`) dengan asersi kesamaan piksel tumpang tindih.
  4. Kecocokan dengan `manifest.json`.
  5. Penjumlahan piksel kelas valid ($286.720$) dan luar bingkai ($7.680$).
- **Hasil Pemeriksaan**:

| Item Pemeriksaan | Nilai yang Diharapkan | Hasil Mandiri | Verdict |
| :--- | :---: | :---: | :---: |
| Kunci berkas `.npz` | `{'label', 'mask_a', 'mask_b', 'luar_bingkai'}` | 18 berkas identik $100\%$ | **LULUS** |
| Tipe data (`dtype`) | `uint8` pada seluruh 4 array | 18 berkas `uint8` | **LULUS** |
| Dimensi patch | `(256, 256)` pada seluruh 4 array | 18 berkas `(256, 256)` | **LULUS** |
| Logika Kelas 1, 255, 0 | Konsisten tanpa kontradiksi | 0 piksel inkonsisten ($100\%$ valid) | **LULUS** |
| Asersi Tumpang Tindih Mozaik | Identik bit-for-bit di zona overlap | Identik di seluruh 6 irisan | **LULUS** |
| Kecocokan `manifest.json` | Cocok dengan `stats_sesudah` | Cocok sempurna di 3 adegan | **LULUS** |
| Jumlah 3 Kelas Valid | Tepat 286.720 piksel per adegan | 5 Sep: 286.720, 14 Sep: 286.720, 23 Okt: 286.720 | **LULUS** |
| Jumlah Luar Bingkai | Tepat 7.680 piksel per adegan (12 baris) | 5 Sep: 7.680, 14 Sep: 7.680, 23 Okt: 7.680 | **LULUS** |
| Total Piksel Grid | 294.400 ($286.720 + 7.680$) | 294.400 ($460 \times 640$) | **LULUS** |

---

### 2e. Perbandingan Mozaik Patch vs `label_terregistrasi_*.png`
- **Metode**: Mozaik label patch hasil rekonstruksi 6 irisan dibandingkan terhadap citra acuan `D:\upwind_data\anotasi_pilot\konsensus_terregistrasi\label_terregistrasi_<adegan>.png`.
- **Hasil**:
  - `asap_2019-09-05`: `np.array_equal` bernilai `True` ($0$ selisih piksel).
  - `asap_2019-09-14`: `np.array_equal` bernilai `True` ($0$ selisih piksel).
  - `terkini_2026-10-23`: `np.array_equal` bernilai `True` ($0$ selisih piksel).
- **Verdict**: **LULUS** (rekam bit-for-bit identik $100\%$).

---

### 2f. Kronologi Independensi Penganotasi A dan B
- **Metode**: Penelusuran riwayat commit git (`git log`) pada berkas GeoJSON A dan B lintas cabang (`origin/laptop1/anotasi-hasil-A`, `laptop1/anotasi-hasil-A2`, `origin/main`, `laptop1/kesepakatan`), serta pemeriksaan stempel waktu modifikasi berkas lokal di `D:\upwind_data\anotasi_pilot\B_dari_teman`.
- **Urutan Waktu Faktual**:
  1. **2026-10-31 13:25:10 WIB** (commit `d8bb678`): Anotasi awal penganotasi A di-commit.
  2. **2026-10-31 13:47:55 WIB** (commit `1cb1e6a`): Anotasi A dimasukkan ke cabang `laptop1/anotasi-hasil-A` (PR #8).
  3. **2026-10-31 13:51:36 WIB** (commit `b0cc9f9`): PR #8 di-merge ke `origin/main`.
  4. **2026-10-31 18:37 s.d. 2026-11-01 08:20 WIB**: Berkas GeoJSON B dari rekanan tersimpan di sistem berkas lokal `D:\upwind_data\anotasi_pilot\B_dari_teman\` dengan stempel waktu:
     - 5 Sep: 2026-10-31 18:37:15 WIB
     - 23 Okt: 2026-10-31 20:44:23 WIB
     - 14 Sep: 2026-11-01 08:20:35 WIB
  5. **2026-11-01 09:10:31 WIB** (commit `e07e81e`): Penganotasi A merevisi anotasi pada cabang `laptop1/anotasi-hasil-A2` ("hasil penganotasi A direvisi (14 Sep 14 poligon), kolom ragu = 0").
  6. **2026-11-01 09:11:50 WIB** (commit `df34898`): Penyelarasan presisi float GeoJSON A.
  7. **2026-11-01 10:29:56 WIB**: Cabang `laptop1/anotasi-hasil-A2` di-merge ke `origin/main` via PR #10.
  8. **2026-11-01 15:32:59 WIB** (commit `2a40086`): Berkas GeoJSON B pertama kali dimasukkan ke repositori git pada cabang `laptop1/kesepakatan`.
- **Catatan Faktual**:
  - Pada repositori git resmi, revisi GeoJSON A terjadi **sebelum** GeoJSON B di-commit ke repositori git (09:10 vs 15:32 WIB).
  - Namun di tingkat penyimpanan lokal laptop-1, berkas anotasi B telah berada di folder lokal sebelum commit revisi A dilakukan (08:20 vs 09:10 WIB). Tidak dilakukan inferensi atas niat atau proses kognitif penganotasi.
- **Verdict**: **LULUS** (kronologi waktu terdokumentasi secara transparan).

---

### 2g. Audit Klaim Bermasalah di Dokumen (`docs/`)
- **Metode**: Pencarian teks (`Select-String` / grep) terhadap seluruh dokumen Markdown di `docs/`.
- **Hasil Pemeriksaan**:
  1. **Angka "0,5668" / "0.5668"**:
     - Ditemukan di `docs/laporan/2026-11-01_kesepakatan-A-vs-B.md:85`:
       `| **IoU toleransi dua arah** | **0,4782** | **0,5200** | **0,7021** | **0,5668** | Irisan diperlonggar jika jatuh dalam radius 2 px |`
     - Angka ini merupakan rata-rata IoU artifisial dari pelonggaran radius 2 piksel.
  2. **Frasa "toleransi dua arah"**:
     - Ditemukan di 3 lokasi:
       - `docs/DIAGRAM_PROSES.md:82`: menyebutkan "...dan toleransi dua arah."
       - `docs/laporan/2026-11-01_kesepakatan-A-vs-B.md:85`: baris metrik tabel.
       - `docs/laporan/2026-11-01_kesepakatan-A-vs-B.md:185`: deskripsi fungsi `cari_geseran_terbaik`.
  3. **Frasa "batas atas realistis"**:
     - Tidak ditemukan secara literal di dokumen manapun.
     - Frasa terkait "batas atas" ditemukan di `docs/Pelajari.md:435` dan `docs/laporan/2026-11-07_histogram-kelas.md:92`. Kedua kemunculan tersebut merupakan catatan peringatan eksplisit (*warning*) bahwa IoU skenario (ii) **bukan** batas atas performa model.
- **Verdict**: **GAGAL / BUTUH TINDAKAN**. Frasa "toleransi dua arah" dan angka "0,5668" masih tercantum di `docs/DIAGRAM_PROSES.md` dan laporan historis. Metrik pelonggaran toleransi dua arah ini dilarang dikutip sebagai kriteria performa resmi.

---

### 2h. Eksekusi Seluruh Rangkaian Uji Unit Otomatis
- **Metode**: Menjalankan test discovery Python unittest pada direktori `eval/`:
  `python -m unittest discover -s eval -p "test_*.py"`
- **Hasil**:
  - `Ran 67 tests in 10.654s`
  - Status: `OK` (seluruh 67 pengujian lulus $100\%$, tanpa kegagalan atau galat).
- **Verdict**: **LULUS**.

---

## 3. Rangkuman Tabel Verdict Evaluasi Independen

| Butir | Deskripsi Pemeriksaan | Target Acuan Laporan | Hasil Independen | Status |
| :---: | :--- | :--- | :--- | :---: |
| **2a** | Rasterisasi GeoJSON & Metrik IoU/Dice | IoU: 0,3354 / 0,4685 / 0,6557<br>Dice: 0,5023 / 0,638 / 0,7921 | Corner IoU: 0,3354 / 0,4685 / 0,6557<br>Corner Dice: 0,5023 / 0,6380 / 0,7921 | **LULUS** |
| **2b** | Konsensus 4-Kelas Grid P | Identik dengan `ringkasan_konsensus.json` | Selisih 0 piksel pada seluruh kelas & adegan | **LULUS** |
| **2c** | Estimasi Parameter Affine P ke N | Selaras sub-piksel, korelasi $> 0{,}95$ | Beda koordinat $\le 0{,}159$ px; korelasi $> 0{,}993$ | **LULUS** |
| **2d** | Integritas 18 Patch NPZ Dataset | 4 array uint8 (256, 256), overlap identik, total valid 286.720 px | Struktur sesuai $100\%$, overlap identik, 286.720 px valid per adegan | **LULUS** |
| **2e** | Kesesuaian Mozaik vs PNG Terregistrasi | Bit-for-bit identik | `np.array_equal == True` pada 3 adegan | **LULUS** |
| **2f** | Kronologi Independensi Anotasi A & B | Rekonstruksi urutan waktu faktual | Kronologi git & stempel berkas lokal tercatat | **LULUS** |
| **2g** | Pemeriksaan Klaim Bermasalah | Angka 0,5668 & toleransi dua arah dihapus | Masih ditemukan di DIAGRAM_PROSES.md & laporan | **GAGAL** |
| **2h** | Pelaksanaan Seluruh Uji Unit | 67 uji unit lulus | 67 uji unit LULUS (0 error, 0 fail) | **LULUS** |

---

## 4. Daftar Temuan Berperingkat (*Ranked Findings*)

### Kritis
1. **Ambiguitas Definisi dan Penamaan Gerbang G1 vs G2 [Usulan desain]**:
   Terdapat ketidaksinkronan antara `docs/KONTEKS_DAN_LANGKAH.md` (di mana Tahap 1/dataset fisik adalah G1 dan Tahap 2/label adalah G2) dengan `docs/DIAGRAM_PROSES.md` (di mana node L5 dinamai "Reviu independen, G1" sebagai prasyarat penguncian label pilot L6). Ketidakjelasan ini membuat status kelulusan gerbang rentan salah tafsir.
2. **Ketiadaan Dasar Ilmiah untuk Ambang $\text{IoU} > 0{,}70$ [Literatur]**:
   Pernyataan pada `docs/KONTEKS_DAN_LANGKAH.md` baris 163 (`Target dari protokol IoU > 0,70 [belum divalidasi]`) adalah klaim tanpa landasan empiris untuk citra satelit geostasioner beresolusi rendah pada asap gambut tipis. Nilai kesepakatan murni A vs B di lapangan berada pada rentang $0{,}3354\text{–}0{,}6557$. Angka $0{,}70$ tidak boleh dijadikan syarat ambang kelulusan gerbang.

### Penting
3. **Klaim Metrik Longgar "Toleransi Dua Arah" Masih Tercatat di Dokumen [Usulan desain]**:
   Angka `0,5668` dan istilah "toleransi dua arah" masih termuat pada `docs/DIAGRAM_PROSES.md` baris 82 serta `docs/laporan/2026-11-01_kesepakatan-A-vs-B.md`. Pelonggaran spasial buatan ini tidak merefleksikan batas darat yang sebenarnya dan tidak boleh dikutip sebagai metrik kesepakatan kanonik.
4. **Sensitivitas Konvensi Koordinat Grid (Sudut vs Pusat Piksel) [Asumsi]**:
   Teks spesifikasi mendefinisikan grid dengan piksel pusat ($x_0=109{,}805^\circ, y_0=-0{,}205^\circ$), namun algoritma rasterisasi pipeline mengasumsikan koordinat tersebut sebagai sudut kiri atas. Pergeseran setengah piksel ($550$ m) ini memengaruhi nilai IoU hingga $0{,}0025$. Hal ini perlu distandardisasi secara konsisten pada kode dan dokumentasi.
5. **Asimetri Ketersediaan Berkas Lokal vs Riwayat Git [Asumsi]**:
   Meskipun revisi commit penganotasi A di git mendahului commit berkas B di repositori, stempel waktu berkas lokal menunjukkan bahwa berkas B sudah berada di folder `D:\upwind_data\anotasi_pilot\B_dari_teman\` sebelum commit revisi A dibuat.

### Minor
6. **Kewajiban Pelaporan Bersama Skenario (i) dan (ii) pada Evaluasi Kelas [Literatur]**:
   Peningkatan nilai IoU pada skenario (ii) (di mana piksel 255/ragu diabaikan) adalah artefak aritmatika dari penyusutan penyebut, bukan bukti bahwa model lebih akurat. Setiap laporan ke depan wajib menyajikan kedua skenario secara berdampingan.

---

## C. Hasil Terverifikasi

1. Data label `dataset_p3a_label_v1` (18 patch) dan konsensus terregistrasi memiliki integritas struktural, radiometrik, dan geometris yang sempurna serta dapat direproduksi sepenuhnya dari data mentah.
2. Transformasi spasial affine $P \to N$ terbukti valid secara matematis dengan presisi deviasi sub-piksel $\le 0{,}159$ px di bawah optimasi korelasi global independen.
3. Seluruh 67 pengujian unit pada repositori lulus tanpa kendala.

---

## D. BELUM DIVERIFIKASI

1. Kualitas batas poligon anotasi penganotasi B di luar 3 adegan pilot Kalteng.
2. Dampak downstream partisi kelas 255 terhadap fungsi rugi (*loss function*) model pembelajaran mendalam U-Net.

---

## E. Penyimpangan dari Tugas

Tidak ada penyimpangan dari tugas. Semua pembacaan berkas dibatasi secara ketat pada berkas yang diinstruksikan dalam prompt. Tidak ada direktori `.env`, riwayat shell, kredensial, atau folder transkrip yang dibaca.

---

## F. Dampak ke Gerbang dan Rekomendasi Penguncian L6

- **Status G1 (Berdasarkan Definisi Kanonik `docs/KONTEKS_DAN_LANGKAH.md`)**:
  Definisi G1 adalah *"Dataset satuan fisik lulus uji dan reviu antar-laptop"*. Dataset fisik v3 telah diverifikasi lulus uji pada tahap sebelumnya (PR #10).
- **Status G2 / Reviu Independen L5 (Label Pilot Konsensus)**:
  Definisi G2 adalah *"Label cukup dan kesepakatan antar-penganotasi terukur (ambang oleh pemilik)"*.
  - Verifikasi matematis label pilot konsensus: **LULUS SECARA TEKNIS**.
  - Catatan administratif: Angka "0,5668" dan klaim toleransi dua arah perlu dibersihkan dari dokumen acuan.
- **Rekomendasi Terkait Penguncian L6 (Keputusan di Tangan Pemilik)**:
  *Penguji independen merekomendasikan* agar pemilik proyek **MENYETUJUI** pembukaan gerbang dan penguncian label pilot (node L6), dengan catatan bahwa ambang numerik tidak berdasar $\text{IoU} > 0{,}70$ dikesampingkan dan digantikan dengan angka kesepakatan faktual ($0{,}3354\text{–}0{,}6557$), serta frasa "toleransi dua arah" tidak lagi dikutip dalam publikasi atau laporan resmi.

---

## G. Usulan Langkah Berikutnya

Membersihkan rujukan metrik toleransi dua arah dari `docs/DIAGRAM_PROSES.md`, menyelaraskan teks gerbang G1/G2 di seluruh dokumen, lalu menyerahkan keputusan penguncian node L6 kepada pemilik proyek.


---

## H. Tanggapan Pemilik (Pesan Lisan, 7 Nov 2026)

*Catatan: Bagian ini ditambahkan berdasarkan arahan pemilik proyek dan bukan bagian dari temuan atau verdict penguji independen.*

1. **Pernyataan Pemilik atas Revisi Anotasi A (A2)**:
   - Pemilik proyek menyatakan bahwa revisi anotasi A (A2) dibuat tanpa melihat berkas B sama sekali, dan anotasi A dibuat lebih dulu.
   - Pernyataan ini merupakan keterangan lisan dari pemilik dan tidak dapat diverifikasi secara langsung dari riwayat git **[Asumsi]**.
   - Penyandingan dengan kronologi git objektif yang telah tercatat di laporan ini:
     - Berkas anotasi B dari rekanan tersimpan di sistem berkas lokal `D:\upwind_data\anotasi_pilot\B_dari_teman\` dengan stempel waktu 31 Oktober 2026 18:37 WIB sampai 1 November 2026 08:20 WIB.
     - Komit revisi A (A2) dilakukan pada 1 November 2026 09:10:31 WIB (commit `e07e81e`) dengan pesan komit persis dari git log:
       `data(anotasi): hasil penganotasi A direvisi (14 Sep 14 poligon), kolom ragu = 0`
     - Komit berkas B pertama kali ke repositori git dilakukan pada 1 November 2026 15:32:59 WIB (commit `2a40086`).

2. **Keputusan Pemilik tentang Gerbang G2**:
   - Pemilik memutuskan bahwa **G2 bersifat deskriptif tanpa ambang numerik**.
   - Angka kesepakatan A vs B dilaporkan apa adanya (IoU: 0,3354 / 0,4685 / 0,6557; Dice: 0,5023 / 0,6380 / 0,7921).
   - Label konsensus dipakai dengan protokol evaluasi dua skenario:
     - Skenario (i): ragu = bukan asap (kelas 255 diperlakukan sebagai kelas 0).
     - Skenario (ii): ragu diabaikan dari metrik evaluasi.
   - **Alasan Pemilik**: Tiga adegan pilot tidak cukup untuk menetapkan ambang numerik yang representatif bagi kebakaran hutan dan lahan gambut.

3. **Tindakan Lanjutan**:
   - Penarikan klaim metrik "toleransi dua arah" dan angka agregat `0,5668` (dicoret di `docs/laporan/2026-11-01_kesepakatan-A-vs-B.md` dan dihapus dari catatan `docs/DIAGRAM_PROSES.md`).
   - Pencatatan konvensi grid rasterisasi anotasi di `docs/KONTEKS_DAN_LANGKAH.md` (pipeline memakai sudut kiri atas; sensitivitas terhadap konvensi: selisih IoU antara -0,0025 dan +0,0010, kira-kira 0,5 piksel; tidak diubah).
