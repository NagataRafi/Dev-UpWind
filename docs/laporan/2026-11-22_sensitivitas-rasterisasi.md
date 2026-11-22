# Laporan Analisis Sensitivitas Rasterisasi Anotasi: R0 vs R1

**Tanggal**: 2026-11-22  
**Peran**: Arsitek / Model / QA (laptop-1)  
**Status**: Eksploratori (Fase 1b / P3b)  
**Protokol Acuan**: `docs/PROTOKOL_SENSITIVITAS_RASTERISASI.md` (dibekukan pada Komit 1 `73505e3` sebelum analisis dijalankan)  
**Label Klaim**: **[Literatur]**, **[Asumsi]**, **[Usulan desain]**

---

## 1. Ringkasan Eksekutif

Laporan ini menyajikan hasil analisis empiris sensitivitas rasterisasi poligon anotasi asap terhadap dua aturan kisi piksel:
1. **R0 (Aturan Eksisting)**: Rasterisasi bawaan Pillow `ImageDraw.Draw.polygon` dengan semantik tepi inklusif (koordinat batas bilangan bulat ikut terisi).
2. **R1 (Aturan Titik-Tengah Piksel)**: Piksel $(c, r)$ bernilai `True` jika dan hanya jika titik tengahnya $(c + 0,5, r + 0,5)$ berada di dalam poligon kontinu (diimplementasikan dengan `matplotlib.path.Path.contains_points()`, versi 3.11.1).

Analisis dilakukan pada seluruh tiga adegan kanonik Kalimantan Tengah (05-Sep, 14-Sep, 23-Okt) untuk dua penganotasi (A dan B) serta label konsensus dan baseline deterministik.

**Temuan Utama**:
- **Kasus Sintetis**: Terverifikasi secara analitik dan empiris bahwa R0 membesarkan poligon kontinu bujur sangkar $40 \times 40$ sebesar $+5,06\%$ (1.681 vs 1.600 piksel) dan poligon sempit lebar 3 piksel sebesar $+35,56\%$ (244 vs 180 piksel).
- **Kesesuaian Kanonik R0**: IoU A vs B di bawah R0 persis mereproduksi nilai kanonik yang dilaporkan pada dokumentasi penguncian label pilot: 0,3354 (05-Sep), 0,4685 (14-Sep), dan 0,6557 (23-Okt), seluruhnya dalam toleransi $< 0,0001$.
- **Kriteria Materialitas Terpenuhi**: Dari tiga kriteria yang dibekukan pra-analisis:
  1. *Perubahan fraksi relatif kelas $>5\%$*: **Terpenuhi** pada adegan 05-Sep kelas pasti (penurunan $-8,94\%$, dari 8.184 ke 7.452 piksel).
  2. *Pergeseran IoU baseline deterministik $>0,02$*: **Terpenuhi** pada 8 kombinasi (seluruh baseline Otsu B01 dan B03 pada adegan 05-Sep dan 14-Sep mengalami penurunan IoU $> 0,02$; penurunan maksimum terjadi pada 05-Sep B01 Skenario ii sebesar $-0,0523$).
  3. *Pergeseran IoU A vs B $>0,02$*: **Tidak terpenuhi** (selisih IoU maksimum 0,0199 (05-Sep), di bawah ambang 0,02 tetapi mendekatinya; adegan 14-Sep $-0,008107$; 23-Okt $-0,001794$).
- **Konsekuensi terhadap Model Neural**: Sesuai aturan keputusan protokol terbekukan, karena kriteria materialitas terpenuhi pada kelas pasti dan baseline deterministik, evaluasi ulang model neural terbekukan di bawah label R1 diakui bermakna secara metodologis namun **ditunda** [Usulan desain] karena berkas probabilitas mozaik utuh per patch tidak tersimpan di disk lokal (hanya ringkasan skalar JSON yang tersedia).

---

## 2. Metodologi dan Implementasi

### 2.1 Aturan Rasterisasi
- **R0**: Fungsi `raster_geometri` di `eval/validasi_anotasi.py` (Pillow 13.0.0 `ImageDraw`).
- **R1**: Fungsi `raster_geometri_r1` di `eval/analisis_rasterisasi.py` menggunakan `matplotlib.path.Path.contains_points` pada kisi titik-tengah $(c + 0,5, r + 0,5)$ dengan penanganan lubang multi-cincin melalui operasi logika `outer & ~inner`.

### 2.2 Kriteria Materialitas Terbekukan
Sesuai Bagian 4 `docs/PROTOKOL_SENSITIVITAS_RASTERISASI.md`, kriteria materialitas berikut dibekukan sebelum komputasi dijalankan:
1. Perubahan fraksi relatif kelas $> 5\%$: $\frac{|N_{R1} - N_{R0}|}{N_{R0}} > 0,05$.
2. Pergeseran IoU baseline deterministik $> 0,02$: $|IoU_{R1} - IoU_{R0}| > 0,02$.
3. Pergeseran IoU kesepakatan A vs B $> 0,02$: $|IoU_{AB, R1} - IoU_{AB, R0}| > 0,02$.

---

## 3. Verifikasi Sintetis

Tabel S berikut memverifikasi implementasi R0 dan R1 pada dua bentuk geometris dengan dimensi analitik pasti:

| Kasus | Dimensi Analitik Kontinu | Piksel R0 (Pillow) | Piksel R1 (Titik-Tengah) | Selisih R0 vs R1 | Status |
|---|---|---|---|---|---|
| Kotak $40 \times 40$ | $40 \times 40 = 1.600$ | 1.681 | 1.600 | $+5,06\%$ | Terverifikasi |
| Poligon sempit $60 \times 3$ | $60 \times 3 = 180$ | 244 | 180 | $+35,56\%$ | Terverifikasi |

Penggelembungan pada R0 timbul karena semantik inklusif Pillow mengikutsertakan kedua koordinat batas (misal kolom 10 hingga 50 menghasilkan 41 piksel, bukan 40 piksel), yang secara kuadratik melipatgandakan tepi poligon.

---

## 4. Hasil Analisis Adegan Kalimantan Tengah

Seluruh angka pada tabel di bawah ini dihasilkan langsung secara program oleh `eval/analisis_rasterisasi.py`.

### 4.1 Tabel 1: Piksel Mask per Penganotasi
Perbandingan jumlah piksel terisi poligon asap antara R0 dan R1 untuk masing-masing penganotasi:

| Adegan | A_R0 | A_R1 | Δ_A% | B_R0 | B_R1 | Δ_B% |
|--------|------|------|------|------|------|------|
| 05-Sep | 12434 | 11756 | -5.45% | 20150 | 19313 | -4.15% |
| 14-Sep | 67461 | 66225 | -1.83% | 124438 | 123658 | -0.63% |
| 23-Okt | 78253 | 77578 | -0.86% | 99031 | 97979 | -1.06% |

Penganotasi A pada 05-Sep mengalami kontraksi piksel terbesar ($-5,45\%$); dugaan keterkaitan dengan geometri poligon berstatus [Asumsi].

### 4.2 Tabel 2: Konsensus per Kelas
Jumlah piksel untuk tiga kelas konsensus (Pasti = kelas 1, Ragu = kelas 255, Bukan Asap = kelas 0) pada kisi $460 \times 640$ (total 294.400 piksel). Kolom "Bukan" (Bukan_R0 dan Bukan_R1) memuat piksel luar bingkai (7.680 piksel pada 12 baris teratas) sesuai implementasi fungsi `bangun_label_konsensus` yang menghitung komplemen terhadap seluruh poligon pada kanvas penuh $460 \times 640$:

| Adegan | Pasti_R0 | Pasti_R1 | Δ_Pasti% | Ragu_R0 | Ragu_R1 | Bukan_R0 (memuat luar bingkai) | Bukan_R1 (memuat luar bingkai) |
|--------|----------|----------|----------|---------|---------|--------------------------------|--------------------------------|
| 05-Sep | 8184 | 7452 | -8.94% | 16216 | 16165 | 270000 | 270783 |
| 14-Sep | 61220 | 59859 | -2.22% | 69459 | 70165 | 163721 | 164376 |
| 23-Okt | 70212 | 69413 | -1.14% | 36860 | 36731 | 187328 | 188256 |

Penurunan kelas pasti pada adegan 05-Sep mencapai $-8,94\%$, yang melampaui ambang batas kriteria materialitas ($>5\%$).

### 4.3 Tabel 3: Kesepakatan Penganotasi (IoU A vs B)
Nilai IoU biner antara masker penganotasi A dan B:

| Adegan | IoU_R0 | IoU_R1 | Delta |
|--------|--------|--------|-------|
| 05-Sep | 0.335410 | 0.315535 | -0.019874 |
| 14-Sep | 0.468476 | 0.460369 | -0.008107 |
| 23-Okt | 0.655746 | 0.653951 | -0.001794 |

Nilai IoU R0 mencocoki nilai kanonik protokol terdahulu (0,3354 / 0,4685 / 0,6557). Perubahan IoU A vs B seluruhnya bernilai negatif (kesepakatan turun di bawah R1), dengan selisih IoU maksimum 0,0199 (05-Sep), di bawah ambang 0,02 tetapi mendekatinya (14-Sep $-0,008107$; 23-Okt $-0,001794$).

### 4.4 Tabel 4: Konsistensi Antar-Aturan (IoU R0-Pasti vs R1-Pasti)
Keselarasan spasial kelas pasti antara R0 dan R1:

| Adegan | IoU R0-pasti vs R1-pasti |
|--------|-------------------------|
| 05-Sep | 0.9045 |
| 14-Sep | 0.9747 |
| 23-Okt | 0.9882 |

Pada adegan 23-Okt dan 14-Sep, kelas pasti sangat konsisten ($>97\%$), sedangkan pada 05-Sep tumpang tindih turun menjadi $90,45\%$.

### 4.5 Tabel 5: Baseline Deterministik (R0 vs R1)
Evaluasi dua skenario wajib (Skenario i: ragu dianggap bukan asap; Skenario ii: ragu diabaikan) terhadap label konsensus R0 dan R1:

| Adegan | Baseline | IoU_i R0 | IoU_i R1 | Δ_i | IoU_ii R0 | IoU_ii R1 | Δ_ii |
|--------|----------|----------|----------|-----|-----------|-----------|------|
| 05-Sep | B01 | 0.0770 | 0.0279 | -0.0491 | 0.0821 | 0.0298 | -0.0523 |
| 05-Sep | B03 | 0.0498 | 0.0219 | -0.0279 | 0.0504 | 0.0224 | -0.0280 |
| 05-Sep | All-1 | 0.0286 | 0.0260 | -0.0026 | 0.0303 | 0.0275 | -0.0028 |
| 14-Sep | B01 | 0.4802 | 0.4485 | -0.0317 | 0.6438 | 0.6125 | -0.0313 |
| 14-Sep | B03 | 0.3842 | 0.3613 | -0.0229 | 0.4972 | 0.4761 | -0.0211 |
| 14-Sep | All-1 | 0.2131 | 0.2088 | -0.0043 | 0.2800 | 0.2764 | -0.0036 |
| 23-Okt | B01 | 0.4082 | 0.3961 | -0.0121 | 0.5000 | 0.4869 | -0.0131 |
| 23-Okt | B03 | 0.4718 | 0.4525 | -0.0193 | 0.5447 | 0.5298 | -0.0149 |
| 23-Okt | All-1 | 0.2441 | 0.2421 | -0.0020 | 0.2796 | 0.2777 | -0.0019 |

Pada adegan 05-Sep dan 14-Sep, seluruh baseline Otsu mengalami penurunan IoU yang melampaui batas toleransi 0,02, baik pada skenario (i) maupun skenario (ii). Penurunan terbesar terjadi pada Otsu B01 05-Sep (dari 0,0770 menjadi 0,0279 pada Skenario i, dan dari 0,0821 menjadi 0,0298 pada Skenario ii). Perlu dicatat bahwa IoU absolut baseline di fold 0 sangat rendah (0,03 sampai 0,08) sehingga selisih absolut 0,05 besar secara relatif tetapi angkanya berada di lantai.

### 4.6 Tabel 6: Ringkasan Temuan Material
Daftar seluruh parameter yang melampaui kriteria materialitas pra-analisis:

| # | Kriteria | Adegan | Detail | R0 | R1 | Delta/Rel | Ambang |
|---|----------|--------|--------|----|----|-----------|--------|
| 1 | fraksi_kelas | 05-Sep | kelas: pasti | 8184 | 7452 | 8.94% | >5% |
| 2 | delta_iou_baseline | 05-Sep | B01_i | 0.0770 | 0.0279 | 0.0491 | >0.02 |
| 3 | delta_iou_baseline | 05-Sep | B01_ii | 0.0821 | 0.0298 | 0.0523 | >0.02 |
| 4 | delta_iou_baseline | 05-Sep | B03_i | 0.0498 | 0.0219 | 0.0279 | >0.02 |
| 5 | delta_iou_baseline | 05-Sep | B03_ii | 0.0504 | 0.0224 | 0.0280 | >0.02 |
| 6 | delta_iou_baseline | 14-Sep | B01_i | 0.4802 | 0.4485 | 0.0317 | >0.02 |
| 7 | delta_iou_baseline | 14-Sep | B01_ii | 0.6438 | 0.6125 | 0.0313 | >0.02 |
| 8 | delta_iou_baseline | 14-Sep | B03_i | 0.3842 | 0.3613 | 0.0229 | >0.02 |
| 9 | delta_iou_baseline | 14-Sep | B03_ii | 0.4972 | 0.4761 | 0.0211 | >0.02 |

---

## 5. Pembahasan dan Implikasi

1. **Mengapa IoU Baseline Turun di bawah R1?**  
   Ambang batas Otsu dihitung secara independen dari fitur spektral fisik (albedo B01/B03). Ketika ground truth label pasti berkontraksi di bawah R1 (karena tepi inklusif Pillow dihilangkan), area positif sejati ($TP$) mengecil sementara prediksi biner Otsu tetap konstan. Mekanisme penurunan presisi dan IoU pada adegan berproporsi asap kecil seperti 05-Sep berstatus [Asumsi].

2. **Dampak Asimetris per Adegan**:  
   - **05-Sep (Sensitivitas Ekstrem)**: Adegan dengan jumlah piksel asap paling sedikit mengalami pergeseran paling tajam ($-8,94\%$ piksel pasti, penurunan IoU baseline hingga $-0,0523$); dugaan pengaruh geometri poligon berstatus [Asumsi].
   - **14-Sep (Sensitivitas Moderat)**: Meskipun memiliki area asap yang luas, baseline Otsu bergeser $-0,021$ hingga $-0,032$, yang tetap tergolong material.
   - **23-Okt (Tidak Material)**: Seluruh pergeseran metrik berada di bawah ambang materialitas ($< 0,02$).

3. **Status Hipotesis dan Model Neural**:  
   Sesuai klausul praregistrasi protokol, analisis ini tidak memilih aturan rasterisasi yang menguntungkan salah satu model atau skenario. Adanya temuan material pada baseline deterministik menegaskan bahwa aturan rasterisasi adalah variabel metodologis yang penting. Namun, evaluasi ulang model neural terbekukan (Fase 1/1b) membutuhkan inferensi ulang karena peta probabilitas mozaik tidak disimpan lokal; penundaan ini dicatat sebagai batasan dan diserahkan kepada keputusan pemilik proyek bila akan merilis label v2 [Usulan desain].

---

## 6. Batasan (Caveats)

1. **Cakupan Data**: Analisis ini hanya mencakup 3 adegan Kalimantan Tengah dan 2 penganotasi; generalisasi ke wilayah lain (seperti Riau) belum diuji.
2. **Offset Grid 0,5 Piksel**: Analisis ini tidak memasukkan pergeseran titik koordinat 0,5 piksel terhadap world file `.pgw` (isu terbuka yang dikonfirmasi pada reviu G1, PR #16); kedua varian R0 dan R1 dievaluasi pada kisi kontinu yang sama.
3. **Penyimpanan Prediksi dan Evaluasi Ulang**: Pergeseran IoU model beku di bawah R1 tidak dihitung karena prediksi tidak tersimpan, dan evaluasi ulang model ditunda ke V2 bersama label v2.

---

## 7. Kesimpulan

Aturan rasterisasi Pillow (R0) teramati menghasilkan penggelembungan tepi inklusif yang berdampak material pada statistik label kelas pasti (penurunan $-8,94\%$ pada 05-Sep di bawah R1) dan metrik IoU baseline deterministik Otsu (penurunan $-0,021$ hingga $-0,052$ pada 05-Sep dan 14-Sep). Kesepakatan antar-penganotasi (IoU A vs B) menunjukkan selisih IoU maksimum 0,0199 (05-Sep), di bawah ambang 0,02 tetapi mendekatinya. Temuan ini didokumentasikan secara terbuka untuk menjadi dasar pertimbangan pemilik proyek dalam penetapan spesifikasi label v2 di masa mendatang [Usulan desain].
