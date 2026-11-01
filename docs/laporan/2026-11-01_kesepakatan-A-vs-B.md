# Laporan Kesepakatan Antar-Penganotasi (A vs B) pada Tiga Adegan Pilot Kalteng

Tanggal: 2026-11-01. Cabang: `laptop1/kesepakatan`.  
Sesuai format Bagian 11 (A-G) `docs/KONTEKS_DAN_LANGKAH.md`.

---

## A. Tugas dan Cabang

- **Tugas**: Menghitung kesepakatan (*inter-annotator agreement*) antara penganotasi A dan B pada tiga adegan pilot Kalimantan Tengah (`asap_2019-09-05`, `asap_2019-09-14`, `terkini_2026-10-23`) secara biner, tanpa ambang lulus/gagal.
- **Cabang**: `laptop1/kesepakatan` (dibuat dari `origin/main` hash `26e0809fc2b9172c2029af90d4696ba90455ff3b`).
- **Worktree**: `C:\Users\ADMIN\kesepakatan` (di luar folder utama repo `C:\Users\ADMIN\upwind_proj`).

---

## B. Perintah yang Dijalankan dan Angka Penting

### 1. Inventaris Anotasi B (`D:\upwind_data\anotasi_pilot\B_dari_teman`)

Perintah inventaris geometri dan batas:
```powershell
python -c "..."
```

Hasil inventaris per berkas GeoJSON B:

| Adegan | Fitur | Kolom Properti | Sebaran ID | Sebaran Ragu | CRS | Bounding Box [W, S, E, N] | Batas .pgw [W, S, E, N] | Validitas Geometri | Dalam Batas .pgw? |
|---|---|---|---|---|---|---|---|---|---|
| `asap_2019-09-05` | 21 | `['id']` | `{1: 15, 2: 6}` | `null` (21) | CRS84 | [111.23, -3.27, 114.85, -1.66] | [109.80, -4.80, 116.20, -0.20] | Valid (0 cacat) | Ya (100%) |
| `asap_2019-09-14` | 7 | `['id', 'ragu']` | `{1: 7}` | `{0: 7}` | CRS84 | [110.07, -3.67, 116.22, -0.21] | [109.80, -4.80, 116.20, -0.20] | Valid (0 cacat) | Tidak (1 titik di E=116.2166°, keluar ~1,6 px di timur) |
| `terkini_2026-10-23` | 10 | `['id', 'ragu']` | `{1: 5, 2: 5}` | `{0: 10}` | CRS84 | [109.96, -3.71, 116.14, -0.34] | [109.80, -4.80, 116.20, -0.20] | Valid (0 cacat) | Ya (100%) |

*Catatan koordinat 14 Sep*: Fitur indeks 6 memuat titik `(116.2166, -1.5914)` yang melebihi batas timur adegan (116.2000°) sebesar ~0.0166° (~1.6 piksel pada grid 0.01°). Titik ini terpotong (*clipped*) secara wajar saat rasterisasi grid 640x460 tanpa kesalahan eksekusi.

---

### 2. Metrik Kesepakatan Biner Utama (Ada Asap: ID 1 atau 2 Digabung)

Perintah evaluasi:
```powershell
python -m eval.kesepakatan --a docs/anotasi/kalteng/<adegan>/hasil_anotasi_kalteng.geojson --b docs/anotasi/kalteng/<adegan>/penganotasi_B/hasil_anotasi_kalteng_B.geojson --pgw docs/anotasi/kalteng/<adegan>/rgb.pgw --out-png D:/upwind_data/anotasi_pilot/kesepakatan/peta_kesepakatan_<adegan>.png --label <adegan>
```

Tabel hasil metrik biner per adegan (grid 640x460 = 294.400 piksel):

| Parameter | `asap_2019-09-05` | `asap_2019-09-14` | `terkini_2026-10-23` | Rata-rata 3 Adegan |
|---|---|---|---|---|
| Luas A (piksel) | 12.434 (4,22%) | 67.461 (22,91%) | 78.253 (26,58%) | 52.716 (17,91%) |
| Luas B (piksel) | 20.150 (6,84%) | 124.438 (42,27%) | 99.031 (33,64%) | 81.206 (27,58%) |
| Irisan A & B (piksel) | 8.184 (2,78%) | 61.220 (20,79%) | 70.212 (23,85%) | 46.539 (15,81%) |
| Gabungan A \| B (piksel) | 24.400 (8,29%) | 130.679 (44,39%) | 107.072 (36,37%) | 87.384 (29,68%) |
| **IoU (Jaccard)** | **0,3354 (33,54%)** | **0,4685 (46,85%)** | **0,6557 (65,57%)** | **0,4865 (48,65%)** |
| **Dice (F1)** | **0,5023 (50,23%)** | **0,6380 (63,80%)** | **0,7921 (79,21%)** | **0,6441 (64,41%)** |
| Presisi B thd A ($|A \cap B| / |B|$) | 0,4062 (40,62%) | 0,4920 (49,20%) | 0,7090 (70,90%) | 0,5357 (53,57%) |
| Recall B thd A ($|A \cap B| / |A|$) | 0,6582 (65,82%) | 0,9075 (90,75%) | 0,8972 (89,72%) | 0,8210 (82,10%) |
| Presisi A thd B ($|A \cap B| / |A|$) | 0,6582 (65,82%) | 0,9075 (90,75%) | 0,8972 (89,72%) | 0,8210 (82,10%) |
| Recall A thd B ($|A \cap B| / |B|$) | 0,4062 (40,62%) | 0,4920 (49,20%) | 0,7090 (70,90%) | 0,5357 (53,57%) |
| Selisih Luas (B - A) | +7.716 piksel | +56.977 piksel | +20.778 piksel | +28.490 piksel |
| Selisih Luas Relatif (%) | **+62,06%** | **+84,46%** | **+26,55%** | **+57,69%** |

*Catatan penting*: Evaluasi ini dilakukan pada **tiga adegan pilot** secara **biner** (asap vs bukan asap), dan **tidak ada ambang batas kelulusan atau kegagalan** yang diterapkan.

---

### 3. Sensitivitas Toleransi Batas (Dilasi 2 Piksel / `ImageFilter.MaxFilter(5)`)

Dihitung untuk mengukur pengaruh ketidakpastian batas difus bulu asap (*smoke plume boundary*):

| Parameter | `asap_2019-09-05` | `asap_2019-09-14` | `terkini_2026-10-23` | Rata-rata | Penjelasan Arah |
|---|---|---|---|---|---|
| IoU dasar (tanpa toleransi) | 0,3354 | 0,4685 | 0,6557 | 0,4865 | Batas eksak poligon |
| IoU setelah Masker A didilasi (+2 px) | 0,3678 | 0,4998 | 0,6598 | 0,5091 | Piksel B diuji terhadap batas A yang diperluas 2 px |
| IoU setelah Masker B didilasi (+2 px) | 0,3465 | 0,4662 | 0,6562 | 0,4896 | Piksel A diuji terhadap batas B yang diperluas 2 px |
| **IoU toleransi dua arah** | **0,4782** | **0,5200** | **0,7021** | **0,5668** | Irisan diperlonggar jika jatuh dalam radius 2 px |
| Recall B thd A setelah B didilasi | 0,7764 | 0,9370 | 0,9327 | 0,8820 | Cakupan B terhadap A meningkat signifikan |

---

### 4. Skenario Penapisan Ragu

- **Penganotasi A**: Seluruh poligon memiliki `ragu = 0` (integer).
- **Penganotasi B**: Berkas 5 Sep tanpa kolom `ragu` (diperlakukan tidak ditandai / tidak ragu); berkas 14 Sep dan 23 Okt memiliki kolom `ragu = 0` pada semua fitur.
- **Hasil**: Tidak ada satu pun fitur bernilai `ragu = 1` pada kedua penganotasi. Akibatnya, masker penapisan ragu identik 100% dengan masker biner, dan nilai metrik yang dihasilkan **identik persis** dengan Tabel Biner Utama.

---

### 5. Analisis Per-ID [Asumsi: arti ID B belum dikonfirmasi]

> [!NOTE]
> Penganotasi A menggunakan protokol kanonik: ID 1 = Asap Pekat, ID 2 = Asap Tipis/Kabur.  
> Arti nilai properti ID pada penganotasi B **belum dikonfirmasi secara resmi** `[Asumsi]`. Analisis ini disajikan hanya sebagai informasi awal, bukan hasil kesepakatan utama.

- **Adegan `asap_2019-09-05`**:
  - ID 1: Luas A = 4.285 px, Luas B = 7.167 px, Irisan = 3.650 px, **IoU = 0,4678**, Dice = 0,6374.
  - ID 2: Luas A = 8.182 px, Luas B = 13.162 px, Irisan = 2.130 px, **IoU = 0,1109**, Dice = 0,1996.
  - Matriks Silang (A $\times$ B):
    - $A_1 \cap B_1 = 3.650$ piksel
    - $A_1 \cap B_2 = 295$ piksel
    - $A_2 \cap B_1 = 2.246$ piksel
    - $A_2 \cap B_2 = 2.130$ piksel

- **Adegan `asap_2019-09-14`**:
  - Penganotasi B hanya menandai seluruh 7 fiturnya dengan `id = 1` (Luas B = 124.438 px; Luas $B_2 = 0$).
  - ID 1: Luas A = 56.137 px, Luas B = 124.438 px, Irisan = 53.091 px, **IoU = 0,4165**, Dice = 0,5880.
  - ID 2: Luas A = 11.427 px, Luas B = 0 px, Irisan = 0 px, **IoU = 0,0000**, Presisi = None.
  - Matriks Silang (A $\times$ B):
    - $A_1 \cap B_1 = 53.091$ piksel; $A_1 \cap B_2 = 0$ piksel
    - $A_2 \cap B_1 = 8.228$ piksel; $A_2 \cap B_2 = 0$ piksel

- **Adegan `terkini_2026-10-23`**:
  - Penganotasi A hanya menandai seluruh 5 fiturnya dengan `id = 1` (Luas A = 78.253 px; Luas $A_2 = 0$).
  - Penganotasi B menandai 5 fitur `id = 1` (73.584 px) dan 5 fitur `id = 2` (25.641 px).
  - ID 1: Luas A = 78.253 px, Luas B = 73.584 px, Irisan = 65.632 px, **IoU = 0,7613**, Dice = 0,8645.
  - ID 2: Luas A = 0 px, Luas B = 25.641 px, Irisan = 0 px, **IoU = 0,0000**, Recall = None.
  - Matriks Silang (A $\times$ B):
    - $A_1 \cap B_1 = 65.632$ piksel; $A_1 \cap B_2 = 4.774$ piksel
    - $A_2 \cap B_1 = 0$ piksel; $A_2 \cap B_2 = 0$ piksel

---

### 6. Peta Ketidaksepakatan Spasial PNG

Disimpan di luar repo pada `D:\upwind_data\anotasi_pilot\kesepakatan\`:
- Skema warna:
  - **Slate Gelap (20, 24, 33)**: Latar belakang (keduanya bukan asap)
  - **Hijau Emerald (0, 230, 115)**: Keduanya sepakat asap ($A \cap B$)
  - **Oranye Amber (255, 170, 0)**: Hanya penganotasi A ($A \setminus B$)
  - **Merah Terang (255, 60, 60)**: Hanya penganotasi B ($B \setminus A$)
- Berkas yang dihasilkan (dimensi 640x460):
  - `peta_kesepakatan_asap_2019-09-05.png` (6.791 bytes, SHA256: `1B37C5E914D79B89C616BA7C750887762521191F3535EF3EC49CAB63462AE472`)
  - `peta_kesepakatan_asap_2019-09-14.png` (8.323 bytes, SHA256: `DAA237606AFBB167B7372C0B82ED73B045114A7478E43B0A982B85C4262A7458`)
  - `peta_kesepakatan_terkini_2026-10-23.png` (7.471 bytes, SHA256: `5BF66418D1DA943428E320BAA45E34F05B0D2121822CA57ED2A49B8C73B6E67E`)

---

## C. Yang Dikerjakan dan Dites (Hasil Terverifikasi)

1. **Worktree Bersih**: Worktree `C:\Users\ADMIN\kesepakatan` dibuat dari `origin/main` tanpa menyentuh repositori utama `C:\Users\ADMIN\upwind_proj` atau direktori terlarang `D:\upwind_proj`.
2. **Hanya Membaca Data B**: Direktori `D:\upwind_data\anotasi_pilot\B_dari_teman` diakses hanya untuk dibaca dan disalin ke repo, tanpa memodifikasi berkas sumbernya.
3. **Modul Kesepakatan**: Dibuat berkas `eval/kesepakatan.py` yang menggunakan ulang fungsi rasterisasi Pillow dari `eval/validasi_anotasi.py` dengan jalur berkas eksplisit dan semantik setengah-terbuka yang konsisten.
4. **Uji Sintetis**: Berkas `eval/test_kesepakatan.py` dibuat dengan 7 kasus uji:
   - Kasus analitik dua kotak tumpang-tindih (IoU = 1/3, Dice = 0.50).
   - Kasus identik $A = B$ (IoU = 1.00, Dice = 1.00).
   - Kasus keduanya tanpa asap (IoU = None, Dice = None).
   - Kasus salah satu kosong pembagian nol (IoU = 0.00, presisi/recall = None).
   - Kasus poligon berlubang (*polygon with hole*) (IoU = 0.8421).
   - Uji fungsi sensitivitas toleransi 2 px (`ImageFilter.MaxFilter(5)`).
   - Uji pembuatan dan integritas citra peta ketidaksepakatan PNG.
   - Hasil uji: `python -m unittest eval/test_kesepakatan.py` $\to$ **Ran 7 tests in 0.214s, OK**.
5. **Reproduksibilitas Repositori**: Berkas GeoJSON B disalin ke dalam struktur pohon dokumen:
   - `docs/anotasi/kalteng/asap_2019-09-05/penganotasi_B/hasil_anotasi_kalteng_B.geojson` (SHA256: `9C6B87158642FDF91CF2308ED6A5FA56445FD4C74F776837572A2871B4A7FBCE`)
   - `docs/anotasi/kalteng/asap_2019-09-14/penganotasi_B/hasil_anotasi_kalteng_B.geojson` (SHA256: `AAFE7DE7CDA428654CFFA3E564EEE6885630A2ADD0251B2E32FA09EB431411C6`)
   - `docs/anotasi/kalteng/terkini_2026-10-23/penganotasi_B/hasil_anotasi_kalteng_B.geojson` (SHA256: `DFE1AD7D730F6884DC0588A8D81D1E0B055F4D4F482496038D172829EE0215FB`)
   - Tidak ada berkas sementara GIS (`*.qgz`, `*.qmd`, `*.aux.xml`, `*.shp`, `*.dbf`) yang ikut terlacak ke git.

---

## D. BELUM DIVERIFIKASI / TIDAK DIKERJAKAN

1. **Arti Properti ID Penganotasi B**: BELUM DIVERIFIKASI apakah penganotasi B mengikuti kode kelas protokol kanonik (1 = pekat, 2 = tipis) atau sistem penomoran lain.
2. **Kesamaan Alas Render PNG**: BELUM DAPAT DIBUKTIKAN secara independen apakah penganotasi A dan B menggambar di atas alas citra PNG yang persis sama. Catatan dari penyelidikan sebelumnya menunjukkan alas yang dibagikan ke B berasal dari arsip render lama (`5064f3c`). Hal ini dicatat sebagai **pertanyaan terbuka**.
3. **Ambang Kelulusan / Kegagalan**: TIDAK DIKERJAKAN, karena tugas ini secara eksplisit melarang penetapan ambang lulus/gagal semu pada data kesepakatan manusia pilot 3 adegan.

---

## E. Penyimpangan dari Tugas

Nihil. Seluruh langkah 1 hingga 6 diselesaikan sesuai instruksi penugasan tanpa penyimpangan.

---

## F. Dampak ke Gerbang

1. **Batas Atas Realistis Evaluasi Model [Asumsi]**:
   Rata-rata kesepakatan biner antar-manusia adalah **IoU = 0,4865 (48,65%)** dan **Dice = 0,6441 (64,41%)**, atau **0,5668 (56,68%)** dengan toleransi batas 2 piksel. Angka ini menjadi batas atas realistis (*realistic upper bound*) `[Asumsi]` bagi ekspektasi performa model segmentasi (U-Net/SmokeViz), mengingat batas difus asap memiliki variabilitas interpretasi antar-manusia hingga selisih luas rata-rata +57,69%.
2. **Karakteristik Penganotasi**: Penganotasi B secara konsisten menandai area asap yang jauh lebih luas dibandingkan A (Recall B thd A rata-rata 82,10%, namun Presisi B thd A hanya 53,57%). B menangkap sebagian besar asap yang dilihat A ditambah batas tepi bulu asap yang jauh lebih lebar.
3. **Gerbang G2**: Tidak ada gerbang yang dinyatakan gagal atau ditutup; metrik ini memberikan konteks acuan sebelum melangkah ke pelatihan model pada tahap berikutnya.

---

## G. Usulan Langkah Berikutnya

Standarisasi panduan delineasi batas difus asap plume (*fuzzy boundary protocol*) dan konfirmasi semantik penomoran kelas ID penganotasi B sebelum memperluas kampanye anotasi multi-annotator ke adegan tambahan.
