# Ringkasan Eksekutif dan Teknis Hasil Eksperimen Fase 1 dan Fase 1b (Upwind Pilot)

**Tanggal**: 2026-11-22  
**Peran**: Koordinator / Arsitek / Model / QA (laptop-1)  
**Tujuan Dokumen**: Bahan laporan resmi, evaluasi komprehensif, dan slide presentasi teknis Fase 1 dan Fase 1b Upwind.  
**Label Klaim**: **[Literatur]**, **[Asumsi]**, **[Usulan desain]**

---

## 1. Konteks dan Desain Eksperimen (Ringkasan Satu Halaman)

- **Tujuan Proyek**: Mengembangkan dan mengevaluasi model segmentasi berbasis deep learning untuk deteksi dini asap kebakaran hutan dan lahan (karhutla) gambut menggunakan citra satelit geostasioner Himawari-8/9 di Indonesia, dengan membandingkan transfer learning (pralatih dataset eksternal SmokeViz GOES-16 ABI) terhadap pelatihan dari nol (*from scratch*) serta baseline deterministik klasik.
- **Dataset Berlabel Kanonik (Kalimantan Tengah)**:
  Tiga adegan pengujian *leave-one-event-out* (LOEO) pada kisi spasial $460 \times 640$ piksel (total 294.400 piksel, resolusi spasial nominal 0,01° ≈ 1,1 km):
  1. `asap_2019-09-05` (**Lipatan 0 / Fold 0**): Asap tipis awal musim kemarau dengan geometri memanjang (luas konsensus pasti 8.184 piksel, 2,78% adegan).
  2. `asap_2019-09-14` (**Lipatan 1 / Fold 1**): Kebakaran gambut masif hebat puncak krisis 2019 (luas konsensus pasti 61.220 piksel, 20,79% adegan).
  3. `terkini_2026-10-23` (**Lipatan 2 / Fold 2**): Kejadian kabut asap tebal gumpalan besar terkini (luas konsensus pasti 70.212 piksel, 23,85% adegan).
  Setiap adegan diiris menjadi 6 patch $256 \times 256$ piksel (total 18 patch; 12 patch latih dan 6 patch uji per lipatan LOEO).
- **Protokol Pelatihan dan Evaluasi**:
  - *Validasi Silang*: LOEO 3 lipatan dengan 3 seed acak independen (seed 0, 1, 2) per konfigurasi.
  - *Metrik Mozaik*: Prediksi patch dirakit kembali menjadi mozaik penuh $460 \times 640$ dengan perataan lembut pada area tumpang tindih untuk evaluasi bebas bias duplikasi patch.
  - *Ambang Biner*: Ambang probabilitas tetap 0,5 pada seluruh evaluasi biner.
- **Dua Skenario Evaluasi Wajib**:
  - **Skenario (i)** (*ragu = bukan asap*): Evaluasi ketat di mana piksel kelas 1 (pasti) dihitung positif, sedangkan kelas 255 (ragu) dan kelas 0 dihitung negatif.
  - **Skenario (ii)** (*ragu diabaikan*): Piksel kelas 255 dikeluarkan dari penyebut dan pembilang; metrik dievaluasi hanya pada piksel yang disepakati (kelas 1 dan kelas 0).
  - *Piksel luar bingkai* (12 baris teratas, 7.680 piksel) selalu diabaikan pada kedua skenario.
- **Arsitektur Model dan Skenario**:
  - Arsitektur: U-Net dengan encoder ResNet18 (`encoder_weights=None`, tanpa pra-latih ImageNet).
  - **Skenario A**: Pelatihan dari bobot acak (*from scratch*) pada data latih Himawari (20 langkah gradien).
  - **Skenario B**: Pralatih 20 epoch pada subset bersih dataset SmokeViz (satelit GOES-16 ABI AS), dilanjutkan adaptasi halus (*fine-tuning*) 20 langkah gradien pada data latih Himawari.
  - **Skenario C**: Inferensi langsung (*zero-shot*) model pralatih SmokeViz pada citra Himawari tanpa adaptasi parameter.

---

## 2. Tabel Hasil Utama per Lipatan (Pilot Fase 1 pada 20 Langkah Gradien)

Berikut adalah tabel hasil utama yang membandingkan Skenario A, B, dan C terhadap baseline deterministik klasik (Otsu kanal biru B01, Otsu kanal merah B03) dan prediktor konstan pada mozaik uji:

| Lipatan / Kejadian Uji | Model / Metode | Sumber / Konfigurasi | IoU Skenario (i) (mean ± std) | IoU Skenario (ii) (mean ± std) | Status / Temuan |
|---|---|---|---|---|---|
| **asap_2019-09-05 (Lipatan 0)** | | | | | |
| | Skenario A (20 langkah) | Dari nol (scratch) | 0.0348 ± 0.0107 | 0.0378 ± 0.0133 | Di bawah Otsu B01 |
| | **Skenario B (20 langkah)** | **Pralatih SmokeViz + Fine-tune** | **0.0510 ± 0.0085** | **0.0576 ± 0.0104** | Di bawah Otsu B01 |
| | Skenario C (Zero-shot) | Pralatih SmokeViz murni | 0.0261 ± 0.0042 | 0.0279 ± 0.0042 | Tanpa fine-tune |
| | *Otsu B01 (Biru)* | Baseline mozaik 460x640 | 0.0770 | 0.0821 | Baseline deterministik |
| | *Otsu B03 (Merah)* | Baseline mozaik 460x640 | 0.0498 | 0.0504 | Baseline deterministik |
| | *Prediktor Semua-1* | Prediktor konstan asap | 0.0286 | 0.0303 | Baseline konstan |
| | *Prediktor Semua-0* | Prediktor konstan bukan | 0.0000 | 0.0000 | Baseline konstan |
| **asap_2019-09-14 (Lipatan 1)** | | | | | |
| | Skenario A (20 langkah) | Dari nol (scratch) | 0.0916 ± 0.1572 | 0.1276 ± 0.2195 | Instabilitas bimodal antar-seed |
| | **Skenario B (20 langkah)** | **Pralatih SmokeViz + Fine-tune** | **0.5885 ± 0.0116** | **0.8055 ± 0.0178** | **Tertinggi (Melampaui Otsu B01 & A)** |
| | Skenario C (Zero-shot) | Pralatih SmokeViz murni | 0.3066 ± 0.1620 | 0.4119 ± 0.2285 | Tanpa fine-tune |
| | *Otsu B01 (Biru)* | Baseline mozaik 460x640 | 0.4802 | 0.6438 | Baseline deterministik |
| | *Otsu B03 (Merah)* | Baseline mozaik 460x640 | 0.3842 | 0.4972 | Baseline deterministik |
| | *Prediktor Semua-1* | Prediktor konstan asap | 0.2131 | 0.2800 | Baseline konstan |
| | *Prediktor Semua-0* | Prediktor konstan bukan | 0.0000 | 0.0000 | Baseline konstan |
| **terkini_2026-10-23 (Lipatan 2)** | | | | | |
| | Skenario A (20 langkah) | Dari nol (scratch) | 0.2845 ± 0.0394 | 0.3337 ± 0.0556 | Di bawah Otsu B01 & B03 |
| | **Skenario B (20 langkah)** | **Pralatih SmokeViz + Fine-tune** | **0.2406 ± 0.0074** | **0.2756 ± 0.0096** | Di bawah Otsu B01 & B03 |
| | Skenario C (Zero-shot) | Pralatih SmokeViz murni | 0.2628 ± 0.0324 | 0.3048 ± 0.0437 | Tanpa fine-tune |
| | *Otsu B01 (Biru)* | Baseline mozaik 460x640 | 0.4082 | 0.5000 | Baseline deterministik |
| | *Otsu B03 (Merah)* | Baseline mozaik 460x640 | 0.4718 | 0.5447 | Baseline deterministik |
| | *Prediktor Semua-1* | Prediktor konstan asap | 0.2441 | 0.2796 | Baseline konstan |
| | *Prediktor Semua-0* | Prediktor konstan bukan | 0.0000 | 0.0000 | Baseline konstan |

> [!NOTE]
> **Catatan Sumber Angka IoU Skenario (ii)**: Pada manifest mentah keluaran pelatihan pilot Colab awal (`pilot_hasil/manifests/`), field `skenario_ii_ragu_diabaikan` memiliki nilai numerik yang identik dengan `skenario_i_ragu_bukan` karena skrip evaluator awal belum mengabaikan mask 255. Angka IoU Skenario (ii) pada tabel di atas bersumber dari evaluasi mozaik terkoreksi yang dilaporkan pada `docs/laporan/2026-11-10_pilot-hasil.md` dan diverifikasi memenuhi invarian $IoU_{(ii)} \\ge IoU_{(i)}$.

---

## 3. Rangkuman Eksperimen Lanjutan Fase 1b (Eksploratori & Diagnostik)

Rangkaian eksperimen Fase 1b dirancang untuk mendiagnosis batas kemampuan model dan menyelidiki faktor-faktor yang memengaruhi generalisasi lintas sensor.

### 3.1 Eksperimen E0: Validasi Model Pralatih SmokeViz pada Domain Asalnya
Eksperimen E0 mengevaluasi model pralatih SmokeViz langsung pada 1.536 patch validasi GOES-16 ABI AS (tanpa data Himawari). Hasil menunjukkan rata-rata IoU validasi domain asal hanya sebesar **0,2733 ± 0,1065** dengan disparitas tajam antar-seed (seed 1 hanya mencapai IoU 0,1505). Angka ini menunjukkan bahwa bobot awal SmokeViz sendiri memiliki performa moderat di domain asalnya dan mendekati prediktor konstan semua-asap (IoU 0,2341).

| Model Pralatih SmokeViz | Seed | Loss Validasi | IoU Validasi | Dice Validasi | Presisi | Recall | Pred Asap (Piksel) | Fraksi Pred (%) |
|---|---|---|---|---|---|---|---|---|
| Pralatih GOES-16 ABI | `seed_0` | 0.6574 | 0.3402 | 0.5077 | 0.4335 | 0.6124 | 33,286,531 | 33.07% |
| Pralatih GOES-16 ABI | `seed_1` | 0.6652 | 0.1505 | 0.2617 | 0.5666 | 0.1701 | 7,075,080 | 7.03% |
| Pralatih GOES-16 ABI | `seed_2` | 0.5975 | 0.3291 | 0.4953 | 0.5180 | 0.4744 | 21,580,048 | 21.44% |
| **Rata-rata 3 Seed** | - | **0.6400 ± 0.0370** | **0.2733 ± 0.1065** | **0.4216 ± 0.1386** | - | - | - | **20.51% ± 13.04%** |
| *Prediktor Konstan (Semua 1)* | - | - | 0.2341 | 0.3794 | 0.2341 | 1.0000 | 100.663.296 | 100.00% |
| *Prediktor Konstan (Semua 0)* | - | - | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0 | 0.00% |

### 3.2 Eksperimen E1: Eksplorasi Anggaran Langkah Gradien (100 dan 300 Langkah)
Eksperimen E1 menguji apakah penambahan langkah optimasi (dari 20 langkah ke 100 dan 300 langkah) dapat meningkatkan performa segmentasi. Hasil empiris menunjukkan temuan sebaliknya: **Skenario B Lipatan 1 yang pada 20 langkah meraih IoU 0,5885 mengalami penurunan drastis ke sekitar 0,096** (0,0956 ± 0,0773 pada 100 langkah dan 0,0961 ± 0,0287 pada 300 langkah). Model mengalami keruntuhan prediksi mendekati nol pada data uji akibat over-fitting pada data latih yang hanya terdiri dari 12 patch. Skenario A pada seluruh lipatan tetap berada di bawah baseline deterministik Otsu B01.

| Skenario | Langkah Gradien | Lipatan | Adegan Uji | IoU (i) (mean ± std) | Dice (i) (mean ± std) | IoU (ii) (mean ± std) | Dice (ii) (mean ± std) | Fraksi Pred Asap (%) |
|---|---|---|---|---|---|---|---|---|
| Skenario A | 100 langkah | Lipatan 0 | `05-Sep` | 0.0451 ± 0.0324 | 0.0850 ± 0.0601 | 0.0470 ± 0.0340 | 0.0884 ± 0.0630 | 5.97% ± 4.82% |
| Skenario A | 100 langkah | Lipatan 1 | `14-Sep` | 0.0925 ± 0.0808 | 0.1629 ± 0.1327 | 0.1025 ± 0.0941 | 0.1773 ± 0.1510 | 5.17% ± 5.51% |
| Skenario A | 100 langkah | Lipatan 2 | `23-Okt` | 0.2704 ± 0.1122 | 0.4171 ± 0.1456 | 0.3239 ± 0.1370 | 0.4779 ± 0.1649 | 70.46% ± 7.81% |
| Skenario A | 300 langkah | Lipatan 0 | `05-Sep` | 0.0395 ± 0.0085 | 0.0760 ± 0.0157 | 0.0397 ± 0.0084 | 0.0763 ± 0.0156 | 1.37% ± 1.99% |
| Skenario A | 300 langkah | Lipatan 1 | `14-Sep` | 0.1158 ± 0.0066 | 0.2076 ± 0.0106 | 0.1311 ± 0.0105 | 0.2317 ± 0.0166 | 8.03% ± 1.34% |
| Skenario A | 300 langkah | Lipatan 2 | `23-Okt` | 0.2746 ± 0.0631 | 0.4283 ± 0.0781 | 0.3335 ± 0.0782 | 0.4968 ± 0.0891 | 64.54% ± 6.16% |
| Skenario B | 100 langkah | Lipatan 0 | `05-Sep` | 0.0470 ± 0.0163 | 0.0895 ± 0.0299 | 0.0507 ± 0.0182 | 0.0962 ± 0.0333 | 16.71% ± 6.59% |
| **Skenario B** | 100 langkah | Lipatan 1 | `14-Sep` | **0.0956 ± 0.0773** | 0.1683 ± 0.1308 | 0.1050 ± 0.0845 | 0.1829 ± 0.1416 | 4.95% ± 3.23% |
| Skenario B | 100 langkah | Lipatan 2 | `23-Okt` | 0.2937 ± 0.0284 | 0.4536 ± 0.0340 | 0.3480 ± 0.0350 | 0.5156 ± 0.0386 | 72.63% ± 8.63% |
| Skenario B | 300 langkah | Lipatan 0 | `05-Sep` | 0.0184 ± 0.0152 | 0.0359 ± 0.0295 | 0.0185 ± 0.0153 | 0.0361 ± 0.0295 | 6.86% ± 4.93% |
| **Skenario B** | 300 langkah | Lipatan 1 | `14-Sep` | **0.0961 ± 0.0287** | 0.1745 ± 0.0477 | 0.1049 ± 0.0339 | 0.1887 ± 0.0555 | 5.35% ± 2.45% |
| Skenario B | 300 langkah | Lipatan 2 | `23-Okt` | 0.1255 ± 0.0284 | 0.2223 ± 0.0444 | 0.1537 ± 0.0369 | 0.2653 ± 0.0547 | 24.07% ± 8.18% |

### 3.3 Eksperimen E2a & E2b: Peran Statistik Normalisasi Batch (BatchNorm)
Eksperimen E2a dan E2b menguji hipotesis bahwa perbedaan distribusi spektral antar-sensor dapat dijembatani melalui rekalibrasi penyangga statistik BatchNorm (`running_mean` dan `running_var`) tanpa mengubah satu pun bobot konvolusi. Pada E2a (menggunakan data latih Himawari tanpa label), performa zero-shot Skenario C pada Lipatan 1 melonjak dari **0,2131 menjadi 0,5040** (IoU(ii) mencapai 0,7720). Pada E2b (pendekatan transduktif menggunakan citra uji tanpa label), IoU(i) mencapai 0,5283. Temuan ini mendukung [Asumsi] bahwa *distribution shift* pada lapisan normalisasi merupakan faktor utama hambatan transfer lintas sensor.

| Lipatan | Seed | C Zero-shot Pilot IoU(i) | E2a Domain-Adapted IoU(i) | Selisih E2a vs C | E2b Transduktif* IoU(i) | Selisih E2b* vs C | E2a Pred Frac (%) |
|---|---|---|---|---|---|---|---|
| Lipatan 0 | Seed 0 | 0.0286 | 0.0419 | +0.0133 | 0.0430* | +0.0144* | 29.37% |
| Lipatan 0 | Seed 1 | 0.0213 | 0.0525 | +0.0312 | 0.0399* | +0.0186* | 37.23% |
| Lipatan 0 | Seed 2 | 0.0286 | 0.0427 | +0.0141 | 0.0431* | +0.0145* | 37.21% |
| Lipatan 1 | Seed 0 | 0.2131 | 0.5040 | +0.2909 | 0.4642* | +0.2511* | 41.02% |
| Lipatan 1 | Seed 1 | 0.4937 | 0.5513 | +0.0575 | 0.4141* | -0.0797* | 34.38% |
| Lipatan 1 | Seed 2 | 0.2131 | 0.5291 | +0.3160 | 0.4218* | +0.2087* | 37.20% |
| Lipatan 2 | Seed 0 | 0.2441 | 0.2357 | -0.0084 | 0.3493* | +0.1051* | 90.69% |
| Lipatan 2 | Seed 1 | 0.3003 | 0.2486 | -0.0517 | 0.3505* | +0.0502* | 97.79% |
| Lipatan 2 | Seed 2 | 0.2441 | 0.1683 | -0.0759 | 0.3702* | +0.1261* | 73.60% |

> [!WARNING]
> \* **Sifat Transduktif E2b**: Kolom E2b menggunakan citra adegan uji tanpa label untuk merekalibrasi parameter non-latih BatchNorm. Sesuai protokol, E2b wajib dilabeli **transduktif** dan tidak mencerminkan evaluasi *out-of-distribution* murni.

### 3.4 Eksperimen E3: Uji Pertukaran Penyangga (Buffer Swap) BatchNorm
Eksperimen E3 memvalidasi temuan E2 dengan menukar balik penyangga statistik BatchNorm pada model fine-tune Skenario B ke penyangga asli GOES-16. Hasilnya, performa model B Lipatan 1 yang semula 0,5885 **runtuh kembali ke 0,2160** (penurunan absolut $\Delta = -0,3725$) akibat prediksi positif berlebih (>98% piksel terprediksi asap). Hal ini membuktikan sensitivitas ekstrem representasi fitur terhadap kesesuaian domain statistik normalisasi batch.

| Lipatan | Seed | Model B Pilot IoU (i) | E3 Buffer Swap IoU (i) | Selisih (E3 - B Pilot) | Model B Pilot IoU (ii) | E3 Buffer Swap IoU (ii) | Pred Frac E3 (%) | Status Dampak |
|---|---|---|---|---|---|---|---|---|
| Lipatan 0 | Seed 0 | 0.0504 | 0.0286 | -0.0218 | 0.0568 | 0.0303 | 100.00% | Penurunan Moderat |
| Lipatan 0 | Seed 1 | 0.0428 | 0.0141 | -0.0287 | 0.0477 | 0.0157 | 11.05% | Penurunan Moderat |
| Lipatan 0 | Seed 2 | 0.0598 | 0.0292 | -0.0306 | 0.0684 | 0.0310 | 97.84% | Penurunan Moderat |
| Lipatan 1 | Seed 0 | 0.5752 | 0.2160 | -0.3593 | 0.7959 | 0.2850 | 98.68% | **Runtuh Masif (>35% penurunan)** |
| Lipatan 1 | Seed 1 | 0.5939 | 0.5331 | -0.0608 | 0.7945 | 0.7111 | 34.58% | Penurunan Moderat |
| Lipatan 1 | Seed 2 | 0.5964 | 0.2132 | -0.3832 | 0.8260 | 0.2802 | 99.95% | **Runtuh Masif (>35% penurunan)** |
| Lipatan 2 | Seed 0 | 0.2443 | 0.2441 | -0.0002 | 0.2811 | 0.2796 | 100.00% | Stabil / Jenuh |
| Lipatan 2 | Seed 1 | 0.2453 | 0.2443 | -0.0010 | 0.2812 | 0.2798 | 99.94% | Stabil / Jenuh |
| Lipatan 2 | Seed 2 | 0.2321 | 0.2441 | +0.0121 | 0.2646 | 0.2796 | 100.00% | Stabil / Jenuh |

### 3.5 Eksperimen E4: Uji Reproduksi Mandiri 20 Langkah (Praregistrasi)
Eksperimen E4 merupakan uji reproduksi mandiri 18 run pelatihan 20 langkah pada jalur kode Fase 1b di Google Colab Tesla T4 sesuai protokol praregistrasi Addendum E4. Hasil menunjukkan bahwa **17 dari 18 run (94,4%) berhasil direproduksi dalam batas toleransi $\Delta \le 0,05$**. Secara khusus, Skenario B Lipatan 1 direproduksi hampir persis (selisih IoU maksimum $\le 0,000026$; rata-rata 0,5885). Satu-satunya run di luar toleransi adalah Skenario A Lipatan 1 Seed 2 ($\Delta = 0,0786$; pilot 0,2732 vs E4 0,3518), yang mengonfirmasi bahwa Skenario A memiliki dinamika stokastik bimodal saat dilatih dari nol pada data minim.

| Skenario | Lipatan | Kejadian Uji | Seed | IoU Pilot (20 lk) | IoU E4 (20 lk) | Selisih Absolut | Status Toleransi (<=0,05) |
|---|---|---|---|---|---|---|---|
| Skenario A | Lipatan 0 | `05-Sep` | Seed 0 | 0.0471 | 0.0470 | 0.000124 | LULUS |
| Skenario A | Lipatan 0 | `05-Sep` | Seed 1 | 0.0286 | 0.0286 | 0.000002 | LULUS |
| Skenario A | Lipatan 0 | `05-Sep` | Seed 2 | 0.0287 | 0.0287 | 0.000002 | LULUS |
| Skenario A | Lipatan 1 | `14-Sep` | Seed 0 | 0.0017 | 0.0059 | 0.004127 | LULUS |
| Skenario A | Lipatan 1 | `14-Sep` | Seed 1 | 0.0000 | 0.0000 | 0.000000 | LULUS |
| Skenario A | Lipatan 1 | `14-Sep` | Seed 2 | 0.2732 | 0.3518 | 0.078597 | **DI LUAR TOLERANSI** |
| Skenario A | Lipatan 2 | `23-Okt` | Seed 0 | 0.2740 | 0.2639 | 0.010171 | LULUS |
| Skenario A | Lipatan 2 | `23-Okt` | Seed 1 | 0.3280 | 0.3162 | 0.011865 | LULUS |
| Skenario A | Lipatan 2 | `23-Okt` | Seed 2 | 0.2514 | 0.2456 | 0.005776 | LULUS |
| Skenario B | Lipatan 0 | `05-Sep` | Seed 0 | 0.0504 | 0.0504 | 0.000011 | LULUS |
| Skenario B | Lipatan 0 | `05-Sep` | Seed 1 | 0.0428 | 0.0428 | 0.000003 | LULUS |
| Skenario B | Lipatan 0 | `05-Sep` | Seed 2 | 0.0598 | 0.0598 | 0.000015 | LULUS |
| Skenario B | Lipatan 1 | `14-Sep` | Seed 0 | 0.5752 | 0.5752 | 0.000000 | LULUS |
| Skenario B | Lipatan 1 | `14-Sep` | Seed 1 | 0.5939 | 0.5939 | 0.000026 | LULUS |
| Skenario B | Lipatan 1 | `14-Sep` | Seed 2 | 0.5964 | 0.5964 | 0.000006 | LULUS |
| Skenario B | Lipatan 2 | `23-Okt` | Seed 0 | 0.2443 | 0.2443 | 0.000003 | LULUS |
| Skenario B | Lipatan 2 | `23-Okt` | Seed 1 | 0.2453 | 0.2453 | 0.000000 | LULUS |
| Skenario B | Lipatan 2 | `23-Okt` | Seed 2 | 0.2321 | 0.2321 | 0.000000 | LULUS |

---

## 4. Analisis Sensitivitas Rasterisasi (PR #37 Ter-merge)

Analisis sensitivitas rasterisasi membandingkan aturan eksisting Pillow dengan semantik tepi inklusif (R0) terhadap aturan titik-tengah piksel (R1 via `matplotlib.path.Path.contains_points`).

**Temuan Utama**:
- **Kasus Sintetis**: Terverifikasi secara analitik bahwa R0 membesarkan poligon kontinu bujur sangkar $40 \times 40$ sebesar **+5,06%** (1.681 vs 1.600 px) dan poligon sempit lebar 3 px sebesar **+35,56%** (244 vs 180 px).
- **Dampak Material pada Label & Baseline**:
  * Adegan 05-Sep mengalami kontraksi kelas pasti sebesar **-8,94%** di bawah R1 (dari 8.184 ke 7.452 px), melampaui kriteria materialitas pra-analisis ($>5\%$).
  * Baseline deterministik Otsu B01 dan B03 pada adegan 05-Sep dan 14-Sep mengalami pergeseran material ($>0,02$), dengan penurunan terbesar pada 05-Sep B01 Skenario ii sebesar $-0,0523$ (0,0821 -> 0,0298). Perlu dicatat bahwa IoU absolut baseline di fold 0 sangat rendah (0,03 sampai 0,08) sehingga selisih absolut 0,05 besar secara relatif tetapi angkanya berada di lantai.
- **Kesepakatan Penganotasi**: Selisih IoU A vs B maksimum sebesar 0,0199 pada 05-Sep, berada di bawah ambang batas material 0,02 tetapi mendekatinya (14-Sep $-0,0081$; 23-Okt $-0,0018$).
- **Adegan 23-Okt Tidak Material**: Poligon asap tebal gumpalan masif tidak terpengaruh secara bermakna oleh aturan tepi ($\Delta < 0,02$ pada seluruh metrik).

| Parameter Evaluasi | Adegan 05-Sep (Fold 0) | Adegan 14-Sep (Fold 1) | Adegan 23-Okt (Fold 2) | Kriteria Materialitas | Status Keterpenuhan |
|---|---|---|---|---|---|
| Perubahan Fraksi Kelas Pasti (R1 vs R0) | **-8,94%** (8.184 -> 7.452 px) | -2,22% (61.220 -> 59.859 px) | -1,14% (70.212 -> 69.413 px) | Perubahan relatif >5% | **Material pada 05-Sep** |
| Pergeseran IoU Baseline Otsu B01 (i) | **-0,0491** (0,0770 -> 0,0279) | **-0,0317** (0,4802 -> 0,4485) | -0,0121 (0,4082 -> 0,3961) | Delta IoU > 0,02 | **Material pada 05-Sep & 14-Sep** |
| Pergeseran IoU Baseline Otsu B01 (ii) | **-0,0523** (0,0821 -> 0,0298) | **-0,0313** (0,6438 -> 0,6125) | -0,0131 (0,5000 -> 0,4869) | Delta IoU > 0,02 | **Material pada 05-Sep & 14-Sep** |
| Pergeseran IoU Baseline Otsu B03 (i) | **-0,0279** (0,0498 -> 0,0219) | **-0,0229** (0,3842 -> 0,3613) | -0,0193 (0,4718 -> 0,4525) | Delta IoU > 0,02 | **Material pada 05-Sep & 14-Sep** |
| Pergeseran IoU Baseline Otsu B03 (ii) | **-0,0280** (0,0504 -> 0,0224) | **-0,0211** (0,4972 -> 0,4761) | -0,0149 (0,5447 -> 0,5298) | Delta IoU > 0,02 | **Material pada 05-Sep & 14-Sep** |
| Selisih IoU Kesepakatan A vs B | -0,0199 (0,3354 -> 0,3155) | -0,0081 (0,4685 -> 0,4604) | -0,0018 (0,6557 -> 0,6540) | Delta IoU > 0,02 | Tidak material (<0,02; 05-Sep mendekati) |
| Kasus Sintetis Kotak 40x40 | +5,06% (R0: 1.681 px vs R1: 1.600 px) | - | - | Analitik kontinu | Terverifikasi analitik |
| Kasus Sintetis Sempit 60x3 | +35,56% (R0: 244 px vs R1: 180 px) | - | - | Analitik kontinu | Terverifikasi analitik |

---

## 5. Kesepakatan Antar-Penganotasi A vs B

Kesepakatan antar-penganotasi dievaluasi secara biner antara Penganotasi A dan B pada ketiga adegan kanonik (sumber: `eval/kesepakatan.py`, `docs/laporan/2026-11-01_kesepakatan-A-vs-B.md`, dan `docs/laporan/2026-11-22_sensitivitas-rasterisasi.md`):

| Adegan / Tanggal | Lipatan LOEO | Luas A (px) | Luas B (px) | Irisan A & B (px) | IoU A vs B | Dice (F1) | Selisih Luas Relatif (%) |
|---|---|---|---|---|---|---|---|
| `asap_2019-09-05` | Lipatan 0 | 12.434 (4,22%) | 20.150 (6,84%) | 8.184 (2,78%) | **0,3354** | 0,5023 | +62,06% (B lebih luas) |
| `asap_2019-09-14` | Lipatan 1 | 67.461 (22,91%) | 124.438 (42,27%) | 61.220 (20,79%) | **0,4685** | 0,6380 | +84,46% (B lebih luas) |
| `terkini_2026-10-23` | Lipatan 2 | 78.253 (26,58%) | 99.031 (33,64%) | 70.212 (23,85%) | **0,6557** | 0,7921 | +26,55% (B lebih luas) |
| **Rata-rata 3 Adegan** | - | **52.716 (17,91%)** | **81.206 (27,58%)** | **46.539 (15,81%)** | **0,4865** | **0,6441** | **+57,69%** |

*Interpretasi Spasial*:
- Penganotasi B secara konsisten mendelineasi batas asap lebih luas (+26,55% hingga +84,46% lebih banyak piksel dibanding A), terutama pada batas-batas asap tipis yang menyebar (*diffuse plume*).
- Kesepakatan terendah terjadi pada kejadian asap tipis 05-Sep (IoU 0,3354), sedangkan kesepakatan tertinggi terjadi pada kejadian asap tebal pekat 23-Okt (IoU 0,6557). Rata-rata IoU antar-penganotasi adalah 0,4865 (Dice 0,6441).

---

## 6. Tabel Pernyataan yang Boleh Dibuat dan yang Tidak Boleh Dibuat

Untuk menjaga integritas ilmiah pelaporan proyek Upwind, tabel berikut merangkum batas-batas klaim yang sah berdasarkan bukti empiris yang tersedia:

| Kategori | Pernyataan | Status Klaim | Angka Terukur & Berkas Sumber |
|---|---|---|---|
| **Boleh Dibuat** | Pralatih SmokeViz (Skenario B) pada 20 langkah mencapai IoU(i) 0,5885 pada Fold 1 (14 Sep), melampaui baseline Otsu B01 (0,4802). | **Didukung data** | IoU B 0,5885 ± 0,0116 vs Otsu 0,4802 (`pilot_hasil/manifests/`, `docs/laporan/2026-11-10_pilot-hasil.md`) |
| **Boleh Dibuat** | Skenario B mengalami penurunan performa drastis ketika anggaran langkah gradien dinaikkan ke 100 dan 300 langkah. | **Didukung data** | IoU(i) Fold 1 turun dari 0,5885 ke ~0,096 (100 lk: 0,0956; 300 lk: 0,0961) (`evaluasi_fase1b.json`, `docs/laporan/2026-11-19_fase1b-hasil.md`) |
| **Boleh Dibuat** | Pada adegan asap tipis Fold 0 (05-Sep), seluruh model berada di lantai IoU (0,03 sampai 0,08), kalah dari Otsu B01 (0,0770). | **Didukung data** | Model A: 0,0348; Model B: 0,0510; Model C: 0,0261 vs Otsu B01: 0,0770 (`docs/laporan/2026-11-10_pilot-hasil.md`) |
| **Boleh Dibuat** | Model dari nol (Skenario A) tidak stabil antar-seed pada Fold 1 (bimodal: seed 0 dan 1 kolaps <0,01, seed 2 meraih 0,2732 / 0,3518). | **Didukung data** | Seed 0: 0,0017; Seed 1: 0,0000; Seed 2: 0,2732 (pilot) / 0,3518 (E4) (`docs/laporan/2026-11-21_fase1b-e4-hasil.md`) |
| **Boleh Dibuat** | Eksekusi independen E4 mereproduksi 17 dari 18 run pilot dalam batas toleransi $\Delta \le 0,05$, dengan Skenario B Fold 1 cocok presisi tinggi ($\Delta \le 0,000026$). | **Didukung data** | 17/18 run (94,4%) lulus toleransi; hanya A Fold 1 Seed 2 meleset $\Delta = 0,0786$ (`docs/laporan/2026-11-21_fase1b-e4-hasil.md`) |
| **TIDAK Boleh Dibuat** | Model U-Net Himawari dapat digeneralisasikan ke wilayah Riau atau seluruh wilayah Indonesia. | **Tidak didukung data** | Data hanya 3 adegan Kalimantan Tengah; wilayah Riau belum berlabel dan generalisasi belum pernah diuji. |
| **TIDAK Boleh Dibuat** | Penurunan performa pada 100 dan 300 langkah membuktikan over-optimization atau catastrophic forgetting secara pasti. | **[Asumsi]** | Penurunan teramati secara deskriptif; mekanisme spesifik (overfitting, degradasi representasi) adalah hipotesis interpretatif. |
| **TIDAK Boleh Dibuat** | Eksperimen BatchNorm membuktikan bahwa perbedaan statistik sensor adalah satu-satunya kendala transfer domain. | **[Asumsi]** | Kalibrasi ulang BN menaikkan metrik, namun peran eksklusifnya belum terbukti secara kausal formal. |
| **TIDAK Boleh Dibuat** | Pralatih SmokeViz secara statistik signifikan lebih unggul daripada model dari nol. | **Tidak didukung data** | $N=3$ adegan LOEO bukan sampel berdistribusi normal; tidak ada uji signifikansi statistik yang sah. |

---

## 7. Batasan Metodologis dan Teknis (Caveats)

1. **Ukuran Sampel Sangat Terbatas**: Seluruh evaluasi LOEO didasarkan pada 3 adegan geografis di Kalimantan Tengah (total 18 patch; 12 patch latih per lipatan).
2. **Keterbatasan Wilayah Geografis Tunggal**: Seluruh adegan berada di Kalimantan Tengah; domain kebakaran lahan gambut di wilayah lain (seperti Riau dan Sumatera Selatan) belum pernah dilatih atau diuji.
3. **Kesepakatan Label Dasar Rendah**: Nilai IoU antar-penganotasi manusia berkisar antara 0,3354 hingga 0,6557, menunjukkan adanya ambiguitas visual intrinsik pada tepi asap tipis yang membatasi ketepatan batas ground truth.
4. **Penyimpanan Prediksi Inferensi**: Peta probabilitas inferensi mozaik kontinu model neural pilot/E4 tidak disimpan di disk lokal (hanya checkpoint `.pt` di Colab/Drive dan ringkasan skalar JSON yang tersedia), sehingga evaluasi ulang model terhadap label R1 tidak dapat dilakukan tanpa komputasi inferensi ulang.
5. **Status Lisensi SmokeViz**: Repositori dataset SmokeViz tidak memiliki berkas lisensi resmi tertulis sehingga diperlakukan sebagai *All Rights Reserved*; penggunaan data dan bobot turunannya dibatasi ketat untuk riset internal akademik dan tidak didistribusikan secara publik tanpa izin tertulis. *[Catatan pembaruan 2026-12-16: status historis pada saat laporan fase 1b dibuat ini telah digantikan oleh rilis resmi CC BY 4.0 per `docs/IZIN_SMOKEVIZ.md` dan `THIRD_PARTY_NOTICES.md`.]*
6. **Wilayah Riau Belum Berlabel**: Delineasi label wilayah Riau belum dilakukan dan secara resmi ditunda ke Fase V2.

---

## 8. Rencana Pengembangan Fase V2 [Usulan Desain]

Sebagai tindak lanjut dan rekomendasi untuk rilis Fase V2 Upwind:
1. **Delineasi Anotasi Wilayah Riau**: Melakukan anotasi multi-penganotasi pada adegan karhutla wilayah Riau untuk menguji generalisasi lintas pulau pertama.
2. **Penerbitan Spesifikasi Label Konsensus v2**:
   - Penanganan 8.035 piksel dingin ($T_{B13} < 265\\text{ K}$) pada adegan 14-Sep p00 (apakah diklasifikasikan ulang atau dipertahankan sebagai kelas 255).
   - Koreksi offset grid 0,5 piksel terhadap georeferensi `.pgw` (konvensi titik tengah vs sudut).
   - Pengadopsian aturan rasterisasi titik-tengah piksel (R1) untuk mengeliminasi penggelembungan tepi Pillow (+5% s.d. +35%).
3. **Penyimpanan Peta Prediksi Luring**: Menjalankan inferensi ulang dari checkpoint bobot model di Drive dan menyimpan larik probabilitas mozaik utuh (skala uint8 0–100) di penyimpanan lokal, memungkinkan evaluasi ulang cepat terhadap skenario ambang atau label konsensus baru tanpa melatih ulang model.
4. **Ekspansi Kuantitas Adegan**: Menambah target 15–20 adegan berlabel dari variasi tanggal dan musim karhutla yang berbeda.
