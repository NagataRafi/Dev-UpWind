# Laporan Kesepakatan Antar-Penganotasi (A vs B) pada Tiga Adegan Pilot Kalteng

Tanggal: 2026-11-01 (Diperbarui: 2026-11-02). Cabang: `laptop1/kesepakatan`.  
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
| **Selisih Luas Relatif (%)** | **+62,06%** | **+84,46%** | **+26,55%** | **+57,69%** |

*Temuan Karakteristik*: Penganotasi B secara sistematis menandai area asap yang jauh lebih luas dibandingkan A di seluruh adegan (selisih luas relatif +62,06%, +84,46%, dan +26,55%; rerata +57,69%). Hal ini tecermin dari recall B terhadap A yang tinggi (rerata 82,10%, mencapai 90,75% pada 14 Sep), sedangkan presisi B terhadap A berada pada tingkat sedang (rerata 53,57%). B mencakup hampir seluruh wilayah yang dilihat A ditambah batas luar bulu asap yang jauh lebih lebar.

*Catatan penting*: Evaluasi ini dilakukan pada **tiga adegan pilot** secara **biner** (asap vs bukan asap), dan **tidak ada ambang batas kelulusan atau kegagalan** yang diterapkan.

---

### 3. Sensitivitas Toleransi Batas (Dilasi 2 Piksel / `ImageFilter.MaxFilter(5)`)

Dihitung untuk mengukur pengaruh ketidakpastian batas difus bulu asap (*diffuse smoke plume boundary*).

**Rumus Persis**:
Toleransi batas memperluas batas masker menggunakan filter maksimum bujur sangkar $5 \times 5$ (radius $r = 2$ piksel):
$$\text{dilasi}(A) = \text{MaxFilter}(A, 5), \quad \text{dilasi}(B) = \text{MaxFilter}(B, 5)$$
$$\text{Irisan}_{\text{tol}} = |(\text{dilasi}(A) \cap B) \cup (A \cap \text{dilasi}(B))|$$
$$\text{Gabungan}_{\text{dasar}} = |A \cup B|$$
$$\text{IoU}_{\text{toleransi\_dua\_arah}} = \frac{\text{Irisan}_{\text{tol}}}{\text{Gabungan}_{\text{dasar}}}$$

*Catatan Metodologis*: Metrik ini adalah ukuran heuristik sensitivitas ketidakpastian batas difus, bukan ukuran kesepakatan biner standar. Penyebut menggunakan gabungan asli $|A \cup B|$ tanpa dilasi agar nilai tetap terikat pada rentang $[0, 1]$. Metrik kanonik kesepakatan tetap berpatokan pada IoU dasar tanpa toleransi.

| Parameter | `asap_2019-09-05` | `asap_2019-09-14` | `terkini_2026-10-23` | Rata-rata | Penjelasan Arah |
|---|---|---|---|---|---|
| IoU dasar (tanpa toleransi) | 0,3354 | 0,4685 | 0,6557 | 0,4865 | Batas eksak poligon |
| IoU setelah Masker A didilasi (+2 px) | 0,3678 | 0,4998 | 0,6598 | 0,5091 | Piksel B diuji terhadap batas A yang diperluas 2 px |
| IoU setelah Masker B didilasi (+2 px) | 0,3465 | 0,4662 | 0,6562 | 0,4896 | Piksel A diuji terhadap batas B yang diperluas 2 px |
| ~~**IoU toleransi dua arah**~~ | ~~**0,4782**~~ | ~~**0,5200**~~ | ~~**0,7021**~~ | ~~**0,5668**~~ | ~~Irisan diperlonggar jika jatuh dalam radius 2 px~~ |
| Recall B thd A setelah B didilasi | 0,7764 | 0,9370 | 0,9327 | 0,8820 | Cakupan B terhadap A meningkat jika toleransi 2 px |

> [!WARNING]
> **DICABUT (7 Nov 2026)**: metrik toleransi dua arah (angka 0,5668) tidak dapat direproduksi dengan hitung tangan dan tidak boleh dikutip; lihat laporan reviu G1.

---

### 4. Uji Sensitivitas Pergeseran Integer $[-12, 12]$ Piksel

Mencari pergeseran $(dx, dy)$ integer pada masker B yang memaksimalkan IoU terhadap A (tanpa wrap-around; piksel yang keluar grid dibuang):

| Adegan | IoU Dasar $(0, 0)$ | IoU Maksimum | Pergeseran Optimal B $(dx, dy)$ | Estimasi Ofset B thd A | Kenaikan IoU |
|---|---|---|---|---|---|
| `asap_2019-09-05` | **0,3354** | **0,3354** | $(0, 0)$ | $(0, 0)$ | +0,0000 (tidak ada kenaikan) |
| `asap_2019-09-14` | **0,4685** | **0,4946** | $(-12, -12)$ | $(+12, +12)$ | +0,0261 (+2,61%) |
| `terkini_2026-10-23` | **0,6557** | **0,6598** | $(-5, +1)$ | $(+5, -1)$ | +0,0041 (+0,41%) |

*Catatan*: Hasil pergeseran ini dilaporkan semata-mata sebagai uji sensitivitas spasial geometris, tanpa ditafsirkan sebagai bukti pergeseran render alas fisik.

---

### 5. IoU Antar-Adegan (Deteksi Kemiripan Poligon Lintas Hari)

Dihitung untuk memeriksa independensi delineasi antar-adegan pada masing-masing penganotasi:

| Pasangan Adegan | IoU Penganotasi A | IoU Penganotasi B |
|---|---|---|
| `asap_2019-09-05` vs `asap_2019-09-14` | 0,0883 (8,83%) | 0,1174 (11,74%) |
| `asap_2019-09-05` vs `terkini_2026-10-23` | 0,1100 (11,00%) | 0,1326 (13,26%) |
| **`asap_2019-09-14` vs `terkini_2026-10-23`** | **0,5251 (52,51%)** | **0,6763 (67,63%)** |

*Temuan*: Terdapat tumpang tindih spasial yang sangat tinggi antara adegan 14 September dan 23 Oktober pada kedua penganotasi (IoU A = 52,51% dengan irisan 50.167 px; IoU B = 67,63% dengan irisan 90.162 px). Penyebab tingginya kemiripan ini belum diketahui secara pasti: apakah karena pola sebaran asap nyata yang berulang pada area yang sama di Kalimantan Tengah, atau akibat salinan poligon dari sesi anotasi sebelumnya.

---

### 6. Uji Isi Citra (*Content Verification* / Matriks Luminans RGB)

Pengujian kontras luminans ($Y = 0.299 R + 0.587 G + 0.114 B$) di dalam vs di luar masker pada ketiga citra harian `rgb.png` (commit `5064f3c`):

- **Matriks Selisih Luminans Penganotasi A ($\Delta = \mu_{\text{in}} - \mu_{\text{out}}$)**:
  | Anotasi \ Citra | Citra `2019-09-05` | Citra `2019-09-14` | Citra `2026-10-23` |
  |---|---|---|---|
  | Anotasi `2019-09-05` | +12,23 | +13,25 | +27,43 |
  | Anotasi `2019-09-14` | +17,89 | +37,16 | +50,54 |
  | Anotasi `2026-10-23` | +7,39 | +31,24 | +52,86 |

- **Matriks Selisih Luminans Penganotasi B ($\Delta = \mu_{\text{in}} - \mu_{\text{out}}$)**:
  | Anotasi \ Citra | Citra `2019-09-05` | Citra `2019-09-14` | Citra `2026-10-23` |
  |---|---|---|---|
  | Anotasi `2019-09-05` | +4,74 | +10,27 | +33,58 |
  | Anotasi `2019-09-14` | +14,96 | +29,83 | +51,17 |
  | Anotasi `2026-10-23` | +13,57 | +29,66 | +45,93 |

*Penilaian Hasil Uji Isi*: Hasil uji ini dinyatakan **tidak meyakinkan** (*inconclusive*). Hal ini disebabkan oleh kondisi atmosfer adegan `terkini_2026-10-23` yang didominasi oleh tutupan awan putih tebal di seluruh wilayah Kalimantan Tengah ($\mu_{\text{out}} = 95\text{--}108$), sehingga nilai luminans di seluruh kolom 23 Oktober mendominasi seluruh baris anotasi secara artifisial, terlepas dari adegan sumber poligon tersebut.

---

### 7. Jalur Citra Tertanam pada Berkas Proyek `.qgz`

Pemeriksaan XML `.qgs` menunjukkan:
- Proyek A adegan 14 Sep (`anoatsi_asap_2019-09-14.qgz`): lapisan `rgb` merujuk ke `../terkini_2026-10-23/rgb.png`.
- Proyek B adegan 14 Sep (`hasil_anotasi_kalteng_B.qgz`): lapisan `rgb` merujuk ke `../asap_2019-09-05/rgb.png`.
- Berkas `B_dari_teman\asap_2019-09-05\rgb.png` tidak ditemukan di media penyimpanan.

*Catatan*: Keberadaan jalur relatif lintas folder pada proyek QGIS belum terbukti berarti salah alas secara fisik di laptop penganotasi, karena penautan lapisan latar belakang di QGIS dapat terjadi akibat pemindahan folder atau penyimpanan ulang proyek (*broken relative path link*).

---

### 8. Analisis Per-ID

- **`asap_2019-09-05`**: Penganotasi A (ID 1: 8 poligon, ID 2: 8 poligon), Penganotasi B (ID 1: 15 poligon, ID 2: 6 poligon).
  - IoU ID 1: 0,3055; IoU ID 2: 0,0864.
- **`asap_2019-09-14`**: Penganotasi B hanya menggunakan ID 1 pada seluruh 7 poligon (0 poligon ID 2).
- **`terkini_2026-10-23`**: Penganotasi A hanya menggunakan ID 1 pada seluruh 5 poligon (0 poligon ID 2).

*Kesimpulan*: Karena penganotasi B pada 14 Sep dan penganotasi A pada 23 Okt hanya menggunakan satu kelas ID (ID 1), evaluasi IoU per-ID tidak informatif untuk mengukur pemisahan kelas pekat vs tipis pada data pilot ini.

---

### 9. Peta Ketidaksepakatan Spasial PNG

Disimpan di luar repo pada `D:\upwind_data\anotasi_pilot\kesepakatan\`:
- Skema warna:
  - **Slate Gelap (20, 24, 33)**: Latar belakang (keduanya bukan asap)
  - **Hijau Emerald (0, 230, 115)**: Keduanya sepakat asap ($A \cap B$)
  - **Oranye Amber (255, 170, 0)**: Hanya penganotasi A ($A \setminus B$)
  - **Merah Terang (255, 60, 60)**: Hanya penganotasi B ($B \setminus A$)
- Berkas yang dihasilkan (dimensi 640x460):
  - `peta_kesepakatan_asap_2019-09-05.png` (6.791 B, SHA256: `1B37C5E914D79B89C616BA7C750887762521191F3535EF3EC49CAB63462AE472`)
  - `peta_kesepakatan_asap_2019-09-14.png` (8.323 B, SHA256: `DAA237606AFBB167B7372C0B82ED73B045114A7478E43B0A982B85C4262A7458`)
  - `peta_kesepakatan_terkini_2026-10-23.png` (7.471 B, SHA256: `5BF66418D1DA943428E320BAA45E34F05B0D2121822CA57ED2A49B8C73B6E67E`)
- Berkas panel overlay pendukung:
  - `panel_overlay_A.png` (Grid 3x3 anotasi A pada 3 citra rgb)
  - `panel_overlay_B.png` (Grid 3x3 anotasi B pada 3 citra rgb)
  - `overlay_AB_asap_2019-09-05.png`, `overlay_AB_asap_2019-09-14.png`, `overlay_AB_terkini_2026-10-23.png`

---

## C. Yang Dikerjakan dan Dites (Hasil Terverifikasi)

1. **Worktree Bersih**: Worktree `C:\Users\ADMIN\kesepakatan` dibuat dari `origin/main` tanpa menyentuh repositori utama `C:\Users\ADMIN\upwind_proj` atau direktori terlarang `D:\upwind_proj`.
2. **Hanya Membaca Data B**: Direktori `D:\upwind_data\anotasi_pilot\B_dari_teman` diakses hanya untuk dibaca dan disalin ke repo, tanpa memodifikasi berkas sumbernya.
3. **Modul Kesepakatan**: Berkas `eval/kesepakatan.py` diperbarui dengan fungsi pencarian pergeseran optimal `cari_geseran_terbaik` (rentang integer $[-12, 12]$, tanpa wrap-around) dan docstring rumus analitik toleransi dua arah.
4. **Uji Sintetis**: Berkas `eval/test_kesepakatan.py` memuat 8 kasus uji:
   - Kasus analitik dua kotak tumpang-tindih (IoU = 1/3, Dice = 0.50).
   - Kasus identik $A = B$ (IoU = 1.00, Dice = 1.00).
   - Kasus keduanya tanpa asap (IoU = None, Dice = None).
   - Kasus salah satu kosong pembagian nol (IoU = 0.00, presisi/recall = None).
   - Kasus poligon berlubang (*polygon with hole*) (IoU = 0.84).
   - Uji sensitivitas toleransi 2 px dengan nilai analitik (IoU 1.0 untuk selisih 1 px; IoU 11/13 untuk selisih 3 px).
   - Uji pergeseran dan pemulihan sintetis (persegi digeser dx=3, dy=2 pulih tepat IoU 1.0 pada dx=-3, dy=-2).
   - Uji pembuatan peta ketidaksepakatan PNG.
   - Hasil uji: `python -m unittest discover eval -p "test_*.py"` $\to$ **Ran 43 tests in 1.108s, OK**.
5. **Reproduksibilitas Repositori**: Berkas GeoJSON B disalin ke pohon dokumen:
   - `docs/anotasi/kalteng/asap_2019-09-05/penganotasi_B/hasil_anotasi_kalteng_B.geojson` (SHA256: `9C6B87158642FDF91CF2308ED6A5FA56445FD4C74F776837572A2871B4A7FBCE`)
   - `docs/anotasi/kalteng/asap_2019-09-14/penganotasi_B/hasil_anotasi_kalteng_B.geojson` (SHA256: `AAFE7DE7CDA428654CFFA3E564EEE6885630A2ADD0251B2E32FA09EB431411C6`)
   - `docs/anotasi/kalteng/terkini_2026-10-23/penganotasi_B/hasil_anotasi_kalteng_B.geojson` (SHA256: `DFE1AD7D730F6884DC0588A8D81D1E0B055F4D4F482496038D172829EE0215FB`)

---

## D. BELUM DIVERIFIKASI / TIDAK DIKERJAKAN

1. **Arti Properti ID Penganotasi B**: BELUM DIVERIFIKASI apakah penganotasi B mengikuti kode kelas protokol kanonik (1 = pekat, 2 = tipis) atau sistem penomoran lain.
2. **Salinan Fisik di Laptop Teman**: BELUM DIVERIFIKASI berkas apa yang secara fisik terbuka di layar laptop teman saat mendelineasi poligon, karena media penyimpanan lokalnya tidak pernah disalin langsung.
3. **Penyebab Kemiripan Tinggi 14 Sep vs 23 Okt**: BELUM DIVERIFIKASI apakah kemiripan geometris disebabkan oleh kebakaran nyata di lokasi yang sama atau salinan poligon.
4. **Ambang Kelulusan / Kegagalan**: TIDAK DIKERJAKAN, karena tugas ini secara eksplisit melarang penetapan ambang lulus/gagal semu pada data kesepakatan manusia pilot 3 adegan.

---

## E. Penyimpangan dari Tugas

Nihil. Seluruh pengujian diselesaikan sesuai instruksi penugasan tanpa penyimpangan.

---

## F. Dampak ke Gerbang

1. **Karakteristik Penganotasi**: Penganotasi B secara konsisten menandai area asap yang jauh lebih luas dibandingkan A (Recall B thd A rata-rata 82,10%, namun Presisi B thd A hanya 53,57%). B menangkap sebagian besar asap yang dilihat A ditambah batas tepi bulu asap yang jauh lebih lebar.
2. **Gerbang G2**: Tidak ada gerbang yang dinyatakan gagal atau ditutup; metrik ini memberikan konteks acuan sebelum melangkah ke pelatihan model pada tahap berikutnya.

---

## G. Usulan Langkah Berikutnya

Standarisasi panduan delineasi batas difus asap plume (*fuzzy boundary protocol*) dan konfirmasi semantik penomoran kelas ID penganotasi B sebelum memperluas kampanye anotasi multi-annotator ke adegan tambahan.

---

## Keterangan penganotasi B (pesan lisan, 2 Nov 2026)

Berikut adalah pernyataan lisan yang disampaikan oleh penganotasi B pada 2 November 2026:
- B menyatakan menggambar anotasi 14 September di atas citra 14 September dan jalur berkas yang tersimpan di dalam proyek `.qgz`-nya adalah jalur basi (*stale path*).
- B menyatakan menggambar anotasi 23 Oktober dari nol, sehingga dugaan bahwa poligon tersebut merupakan salinan dibantah langsung oleh pembuatnya.
- B mengonfirmasi semantik ID kelas: nilai ID 1 = asap pekat dan ID 2 = asap tipis; B hanya memakai ID 1 pada adegan 14 September.
- B menganggap gumpalan putih di sebelah kiri citra 14 September sebagai asap (bukan awan), sedangkan A tidak menggambarnya (sehingga area tersebut berstatus 255 pada label konsensus).

