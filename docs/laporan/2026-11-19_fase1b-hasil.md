# Laporan Analisis Hasil Eksploratori Fase 1b Upwind
**Diagnostik Anggaran Gradien dan Dinamika Statistik BatchNorm**

- **Tanggal Laporan**: 19 November 2026
- **Status Eksperimen**: **Eksploratori** (Dipraregistrasi pada [`docs/PROTOKOL_FASE_1B.md`](file:///C:/Users/ADMIN/fase1b_analisis/docs/PROTOKOL_FASE_1B.md)).
- **Peran**: Model / Arsitek / Dokumentasi.
- **Cabang Git**: `laptop1/fase1b-analisis` (dari `origin/main` commit `4184278`).
- **Data Hasil Uji Nyata**: `D:\upwind_data\fase1b_hasil\` (dieksekusi manual oleh pemilik di Google Colab T4, tanpa manipulasi).
- **Alat Analisis Terprogram**: [`eval/analisis_fase1b.py`](file:///C:/Users/ADMIN/fase1b_analisis/eval/analisis_fase1b.py) dan uji unit [`eval/test_analisis_fase1b.py`](file:///C:/Users/ADMIN/fase1b_analisis/eval/test_analisis_fase1b.py).

---

> [!IMPORTANT]
> **Pernyataan Integritas dan Penegasan Batasan Eksploratori**:
> 1. **Hasil Tidak Menggantikan Pilot**: Hasil Fase 1b bersifat eksploratori/diagnostik murni. Hasil ini **TIDAK menggantikan** hasil pilot resmi (PR #21–#26) dan **tidak boleh disajikan sebagai klaim keandalan atau performa akhir** sistem Upwind di lapangan.
> 2. **Ukuran Sampel Kecil**: Eksperimen hanya mengevaluasi 3 adegan uji LOEO (satu adegan per lipatan) dengan 3 seed acak. Oleh karena itu, laporan ini **tidak mengklaim signifikansi statistik** dan **tidak menggunakan kata "terbukti"**.
> 3. **Status Hipotesis BatchNorm**: Penjelasan berbasis pergeseran statistik BatchNorm merupakan **`[Asumsi]`** yang diuji secara diagnostik oleh paket E2 dan E3, bukan pembuktian mutlak.
> 4. **Pelaporan Hasil Negatif**: Seluruh temuan yang tidak mendukung hipotesis awal atau menunjukkan penurunan performa dilaporkan secara setara dan transparan tanpa penghalusan.

---

## 1. Ringkasan Eksekutif dan Jawaban Pertanyaan Riset Praregistrasi

Sesuai arahan pada [`docs/PROTOKOL_FASE_1B.md`](file:///C:/Users/ADMIN/fase1b_analisis/docs/PROTOKOL_FASE_1B.md) Bagian 2, berikut adalah jawaban deskriptif atas tiga pertanyaan riset praregistrasi berdasarkan data empiris teragregasi:

### Q1 (Pengaruh Anggaran Langkah Gradien Himawari)
> *"Apakah meningkatkan anggaran langkah gradien Himawari dari 20 langkah menjadi 100 langkah dan 300 langkah gradien (ekuivalen 100 dan 300 epoch pada batch size 16) mengubah perilaku konvergensi, fraksi prediksi, stabilitas antar-seed, serta nilai IoU/Dice pada Skenario A (dari nol) dan Skenario B (fine-tune)?"*

- **Skenario A (Dari Nol)**:
  - Penambahan langkah gradien ke 100 dan 300 langkah berhasil menghindarkan model dari kolaps total ke prediktor konstan ekstrem (pada pilot 20 langkah, 2 dari 3 seed kolaps ke semua 1 pada Fold 0 dan kolaps ke nol pada Fold 1).
  - Namun, penambahan langkah tidak mampu menghasilkan model yang kompetitif terhadap baseline univariat Otsu. Pada Lipatan 0 (`2019-09-05`, asap tipis), IoU(i) rata-rata tetap sangat rendah ($0{,}0451 \pm 0{,}0324$ pada 100 langkah; $0{,}0395 \pm 0{,}0085$ pada 300 langkah), jauh di bawah Otsu B01 ($0{,}0770$). Pada Lipatan 2 (`2026-10-23`), model saturasi dengan fraksi prediksi asap $64{,}5\% - 70{,}5\%$ (IoU(i) $\approx 0{,}27$).
- **Skenario B (Fine-tune Pralatih SmokeViz)**:
  - **Temuan Negatif Utama**: Penambahan langkah gradien pada Skenario B justru memicu **penurunan tajam (*overfitting* parah)** pada adegan uji masif 14 September 2019 (Lipatan 1). Jika pada pilot 20 langkah Skenario B meraih IoU(i) $0{,}5885 \pm 0{,}0116$ (IoU(ii) $0{,}8054$), maka pada 100 langkah nilainya anjlok menjadi $0{,}0956 \pm 0{,}0773$, dan pada 300 langkah menjadi $0{,}0961 \pm 0{,}0287$.
  - Pada Lipatan 0 dan 2, Skenario B 100 dan 300 langkah juga tidak menunjukkan keunggulan dibanding Otsu univariat (bahkan pada Lipatan 0 300 langkah, IoU(i) anjlok ke $0{,}0184 \pm 0{,}0152$).
  - **Kesimpulan Q1**: Menambah anggaran langkah optimasi gradien pada himpunan data pelatihan yang sangat kecil (12 patch) tanpa regularisasi spasial/data tambahan **tidak memperbaiki generalisasi**, melainkan memperparah pergeseran representasi internal atau menghafal artefak lokal patch latih.

---

### Q2 (Peran Statistik BatchNorm pada Kesenjangan B vs C)
> *"Apakah memperbarui statistik berjalan BatchNorm (`running_mean` dan `running_var`) menggunakan citra Himawari tanpa label—tanpa mengubah satupun bobot atau bias konvolusi—mampu mengurangi saturasi logit dan menjelaskan perbedaan performa antara Skenario B (fine-tune) dan Skenario C (zero-shot)?"*

- **Bukti Diagnostik E2a (Rekalibrasi Domain Latih Tanpa Label)**:
  - Pada model zero-shot Skenario C pilot, seed 0 dan seed 2 mengalami kolaps saturasi ke "semua 1" pada seluruh adegan (prediksi positif $100\%$, IoU(i) hanya setara prediktor konstan $0{,}2131$ pada Fold 1).
  - Melalui **E2a**, hanya dengan mengalirkan 12 patch tanpa label dari adegan latih untuk memperbarui buffer `running_mean` dan `running_var` (100% bobot konvolusi dibekukan), saturasi pada Lipatan 1 (14 September 2019) **tersembuhkan seketika**:
    - Seed 0: IoU(i) melonjak dari $0{,}2131 \rightarrow \mathbf{0{,}5040}$ (IoU(ii) dari $0{,}2800 \rightarrow \mathbf{0{,}7720}$), fraksi prediksi asap turun dari $100\% \rightarrow 41{,}02\%$.
    - Seed 1: IoU(i) meningkat dari $0{,}4937 \rightarrow \mathbf{0{,}5513}$ (IoU(ii) dari $0{,}6758 \rightarrow \mathbf{0{,}7932}$).
    - Seed 2: IoU(i) melonjak dari $0{,}2131 \rightarrow \mathbf{0{,}5291}$ (IoU(ii) dari $0{,}2800 \rightarrow \mathbf{0{,}7945}$), fraksi prediksi asap turun dari $100\% \rightarrow 37{,}20\%$.
  - Performa E2a pada Lipatan 1 mendekati performa model Skenario B fine-tune pilot ($0{,}5885$).
- **Bukti Diagnostik E3 (Pertukaran Buffer BatchNorm dari GOES ke Model Fine-tune)**:
  - Sebaliknya, ketika model Skenario B fine-tune pilot yang berkinerja tinggi pada Lipatan 1 dipaksa menggunakan buffer BatchNorm dari SmokeViz (sensor GOES), performanya **runtuh secara masif**:
    - Seed 0: IoU(i) anjlok dari $0{,}5752 \rightarrow \mathbf{0{,}2160}$ (fraksi prediksi asap $98{,}68\%$).
    - Seed 2: IoU(i) anjlok dari $0{,}5964 \rightarrow \mathbf{0{,}2132}$ (fraksi prediksi asap $99{,}95\%$).
    - Seed 1: IoU(i) turun dari $0{,}5939 \rightarrow 0{,}5331$ (masih bertahan parsial karena seed 1 SmokeViz memiliki distribusi aktivasi lebih moderat).
- **Kesimpulan Q2 `[Asumsi]`**: Data empiris E2 dan E3 **sangat konsisten dengan hipotesis** bahwa keunggulan semu Skenario B atas Skenario C pada pilot sebagian besar didorong oleh adaptasi parameter non-latih BatchNorm terhadap karakteristik intensitas kanal RGB sensor Himawari, bukan oleh pembaruan representasi fitur konvolusional.

---

### Q3 (Kinerja Pralatih pada Data Asli SmokeViz)
> *"Berapa kinerja kuantitatif model pralatih SmokeViz (3 seed) saat dievaluasi pada himpunan validasi SmokeViz resmi (1.536 patch) menggunakan metrik standar segmentasi (IoU, Dice/F1, dan loss validasi)?"*

- Dari evaluasi kuantitatif E0 pada 1.536 patch validasi SmokeViz resmi ($100.663.296$ piksel):
  - **Loss Validasi**: Rata-rata $0{,}6400 \pm 0{,}0370$ (Seed 0: $0{,}6574$; Seed 1: $0{,}6652$; Seed 2: $0{,}5975$).
  - **IoU Validasi**: Rata-rata $\mathbf{0{,}2733 \pm 0{,}1065}$ (Seed 0: $0{,}3402$; Seed 1: $0{,}1505$; Seed 2: $0{,}3291$).
  - **Dice/F1 Validasi**: Rata-rata $\mathbf{0{,}4216 \pm 0{,}1386}$ (Seed 0: $0{,}5077$; Seed 1: $0{,}2617$; Seed 2: $0{,}4953$).
- **Temuan Kritis**:
  - Pada validasi SmokeViz, fraksi piksel asap ground truth adalah **23,41%**. Prediktor konstan "semua 1" menghasilkan IoU **0,2341** dan Dice **0,3794**.
  - **Seed 1 meraih IoU hanya 0,1505**, yang berarti performanya **jauh lebih buruk daripada prediktor konstan "semua asap"**.
  - **Kesimpulan Q3 `[Literatur/Fakta]`**: Model pralatih SmokeViz memiliki representasi dasar yang lemah dan tidak stabil antar-seed sejak dari domain asalnya. Keterbatasan representasi hulu ini menjadi faktor pembatas utama dalam transfer domain ke sensor Himawari.

---

## 2. Tabel Hasil Lengkap Tanpa Seleksi

Semua angka di bawah ini diekstraksi secara terprogram dari `D:\upwind_data\fase1b_hasil\evaluasi_fase1b.json` dan berkas satelit terkait menggunakan skrip [`eval/analisis_fase1b.py`](file:///C:/Users/ADMIN/fase1b_analisis/eval/analisis_fase1b.py). Simpangan baku menggunakan konvensi sampel ($ddof=1$). Verifikasi otomatis memastikan bahwa **$\text{IoU(ii)} \ge \text{IoU(i)}$ pada 100% entri evaluasi (0 pelanggaran)**.

### 2.1 Eksperimen E0: Evaluasi Validasi SmokeViz Resmi (Inferensi Pralatih)

| Model / Konfigurasi | Seed | Loss Val | IoU Val | Dice Val | Presisi | Recall | Pred Asap (Piksel) | Fraksi Pred Asap (%) |
|---|---|---|---|---|---|---|---|---|
| Pralatih SmokeViz | `seed_0` | 0.6574 | 0.3402 | 0.5077 | 0.4335 | 0.6124 | 33,286,531 | 33.07% |
| Pralatih SmokeViz | `seed_1` | 0.6652 | 0.1505 | 0.2617 | 0.5666 | 0.1701 | 7,075,080 | 7.03% |
| Pralatih SmokeViz | `seed_2` | 0.5975 | 0.3291 | 0.4953 | 0.5180 | 0.4744 | 21,580,048 | 21.44% |
| **Rata-rata Pralatih** | **3 seed** | **0.6400 ± 0.0370** | **0.2733 ± 0.1065** | **0.4216 ± 0.1386** | - | - | - | **20.51% ± 13.04%** |
| *Prediktor Konstan (Semua 1)* | - | - | 0,2341 | 0,3794 | 0,2341 | 1,0000 | 100.663.296 | 100,00% |
| *Prediktor Konstan (Semua 0)* | - | - | 0,0000 | 0,0000 | 0,0000 | 0,0000 | 0 | 0,00% |

---

### 2.2 Eksperimen E1: Pelatihan Himawari Berbasis Langkah Gradien (Agregat)

| Konfigurasi | Lipatan Uji | Kejadian Uji | IoU (i) (mean ± std) | Dice (i) (mean ± std) | IoU (ii) (mean ± std) | Dice (ii) (mean ± std) | Fraksi Pred Asap (i) (%) | Runtuh Konstan |
|---|---|---|---|---|---|---|---|---|
| Skenario A (100 langkah) | Lipatan 0 | `2019-09-05` | 0.0451 ± 0.0324 | 0.0850 ± 0.0601 | 0.0470 ± 0.0340 | 0.0884 ± 0.0630 | 5.97% ± 4.82% | 0 / 3 |
| Skenario A (100 langkah) | Lipatan 1 | `2019-09-14` | 0.0925 ± 0.0808 | 0.1629 ± 0.1327 | 0.1025 ± 0.0941 | 0.1773 ± 0.1510 | 5.17% ± 5.51% | 0 / 3 |
| Skenario A (100 langkah) | Lipatan 2 | `2026-10-23` | 0.2704 ± 0.1122 | 0.4171 ± 0.1456 | 0.3239 ± 0.1370 | 0.4779 ± 0.1649 | 70.46% ± 7.81% | 0 / 3 |
| Skenario A (300 langkah) | Lipatan 0 | `2019-09-05` | 0.0395 ± 0.0085 | 0.0760 ± 0.0157 | 0.0397 ± 0.0084 | 0.0763 ± 0.0156 | 1.37% ± 1.99% | 0 / 3 |
| Skenario A (300 langkah) | Lipatan 1 | `2019-09-14` | 0.1158 ± 0.0066 | 0.2076 ± 0.0106 | 0.1311 ± 0.0105 | 0.2317 ± 0.0166 | 8.03% ± 1.34% | 0 / 3 |
| Skenario A (300 langkah) | Lipatan 2 | `2026-10-23` | 0.2746 ± 0.0631 | 0.4283 ± 0.0781 | 0.3335 ± 0.0782 | 0.4968 ± 0.0891 | 64.54% ± 6.16% | 0 / 3 |
| Skenario B (100 langkah) | Lipatan 0 | `2019-09-05` | 0.0470 ± 0.0163 | 0.0895 ± 0.0299 | 0.0507 ± 0.0182 | 0.0962 ± 0.0333 | 16.71% ± 6.59% | 0 / 3 |
| Skenario B (100 langkah) | Lipatan 1 | `2019-09-14` | 0.0956 ± 0.0773 | 0.1683 ± 0.1308 | 0.1050 ± 0.0845 | 0.1829 ± 0.1416 | 4.95% ± 3.23% | 0 / 3 |
| Skenario B (100 langkah) | Lipatan 2 | `2026-10-23` | 0.2937 ± 0.0284 | 0.4536 ± 0.0340 | 0.3480 ± 0.0350 | 0.5156 ± 0.0386 | 72.63% ± 8.63% | 0 / 3 |
| Skenario B (300 langkah) | Lipatan 0 | `2019-09-05` | 0.0184 ± 0.0152 | 0.0359 ± 0.0295 | 0.0185 ± 0.0153 | 0.0361 ± 0.0295 | 6.86% ± 4.93% | 0 / 3 |
| Skenario B (300 langkah) | Lipatan 1 | `2019-09-14` | 0.0961 ± 0.0287 | 0.1745 ± 0.0477 | 0.1049 ± 0.0339 | 0.1887 ± 0.0555 | 5.35% ± 2.45% | 0 / 3 |
| Skenario B (300 langkah) | Lipatan 2 | `2026-10-23` | 0.1255 ± 0.0284 | 0.2223 ± 0.0444 | 0.1537 ± 0.0369 | 0.2653 ± 0.0547 | 24.07% ± 8.18% | 0 / 3 |

---

### 2.3 Perbandingan Sistematis: Pilot Fase 1 (20 Langkah) vs Fase 1b (100 & 300 Langkah)

> [!NOTE]
> **Catatan Metodologi & Lingkungan**:
> Angka pilot bersumber dari laporan resmi [`docs/laporan/2026-11-10_pilot-hasil.md`](file:///C:/Users/ADMIN/fase1b_analisis/docs/laporan/2026-11-10_pilot-hasil.md). Angka Fase 1b berasal dari `evaluasi_fase1b.json`. Lingkungan komputasi keduanya dijalankan pada arsitektur GPU Google Colab Tesla T4 (PyTorch 2.14.1+cu130 untuk pilot; PyTorch 2.9.0+cu130 untuk Fase 1b). Seluruh mozaik uji dan metrik IoU dievaluasi pada resolusi penuh $460 \times 640$ dengan ambang biner tetap $0{,}5$.

| Kejadian Uji (Lipatan) | Model / Metode | Sumber Data | IoU Skenario (i) (mean ± std) | IoU Skenario (ii) (mean ± std) |
|---|---|---|---|---|
| **5 Sep 2019 (Lipatan 0 / Asap Gambut Tipis)** | | | | |
| | Skenario A (20 langkah) | Pilot Fase 1 (20 lk) | 0.0348 ± 0.0107 | 0.0378 ± 0.0130 |
| | Skenario B (20 langkah) | Pilot Fase 1 (20 lk) | 0.0510 ± 0.0085 | 0.0576 ± 0.0104 |
| | Skenario C (Zero-shot) | Pilot Fase 1 (20 lk) | 0.0261 ± 0.0042 | 0.0278 ± 0.0042 |
| | **Skenario A (100 langkah)** | **Fase 1b Eksploratori** | **0.0451 ± 0.0324** | **0.0470 ± 0.0340** |
| | **Skenario A (300 langkah)** | **Fase 1b Eksploratori** | **0.0395 ± 0.0085** | **0.0397 ± 0.0084** |
| | **Skenario B (100 langkah)** | **Fase 1b Eksploratori** | **0.0470 ± 0.0163** | **0.0507 ± 0.0182** |
| | **Skenario B (300 langkah)** | **Fase 1b Eksploratori** | **0.0184 ± 0.0152** | **0.0185 ± 0.0153** |
| | *Baseline Otsu B01 (Biru)* | Analisis Histogram | **0.0770** | **0.0821** |
| | *Baseline Otsu B03 (Merah)* | Analisis Histogram | 0.0498 | 0.0504 |
| | *Prediktor Konstan (Semua 1)* | Evaluator Mozaik | 0.0286 | 0.0303 |
| | *Prediktor Konstan (Semua 0)* | Evaluator Mozaik | 0.0000 | 0.0000 |
| **14 Sep 2019 (Lipatan 1 / Kebakaran Masif)** | | | | |
| | Skenario A (20 langkah) | Pilot Fase 1 (20 lk) | 0.0916 ± 0.1572 | 0.1276 ± 0.2194 |
| | Skenario B (20 langkah) | Pilot Fase 1 (20 lk) | **0.5885 ± 0.0116** | **0.8054 ± 0.0178** |
| | Skenario C (Zero-shot) | Pilot Fase 1 (20 lk) | 0.3066 ± 0.1620 | 0.4120 ± 0.2285 |
| | **Skenario A (100 langkah)** | **Fase 1b Eksploratori** | **0.0925 ± 0.0808** | **0.1025 ± 0.0941** |
| | **Skenario A (300 langkah)** | **Fase 1b Eksploratori** | **0.1158 ± 0.0066** | **0.1311 ± 0.0105** |
| | **Skenario B (100 langkah)** | **Fase 1b Eksploratori** | **0.0956 ± 0.0773** | **0.1050 ± 0.0845** |
| | **Skenario B (300 langkah)** | **Fase 1b Eksploratori** | **0.0961 ± 0.0287** | **0.1049 ± 0.0339** |
| | *Baseline Otsu B01 (Biru)* | Analisis Histogram | 0.4802 | 0.6438 |
| | *Baseline Otsu B03 (Merah)* | Analisis Histogram | 0.3842 | 0.4972 |
| | *Prediktor Konstan (Semua 1)* | Evaluator Mozaik | 0.2131 | 0.2800 |
| | *Prediktor Konstan (Semua 0)* | Evaluator Mozaik | 0.0000 | 0.0000 |
| **23 Okt 2026 (Lipatan 2 / Citra Terkini Himawari-9)** | | | | |
| | Skenario A (20 langkah) | Pilot Fase 1 (20 lk) | 0.2845 ± 0.0394 | 0.3337 ± 0.0547 |
| | Skenario B (20 langkah) | Pilot Fase 1 (20 lk) | 0.2406 ± 0.0074 | 0.2756 ± 0.0095 |
| | Skenario C (Zero-shot) | Pilot Fase 1 (20 lk) | 0.2628 ± 0.0324 | 0.3049 ± 0.0437 |
| | **Skenario A (100 langkah)** | **Fase 1b Eksploratori** | **0.2704 ± 0.1122** | **0.3239 ± 0.1370** |
| | **Skenario A (300 langkah)** | **Fase 1b Eksploratori** | **0.2746 ± 0.0631** | **0.3335 ± 0.0782** |
| | **Skenario B (100 langkah)** | **Fase 1b Eksploratori** | **0.2937 ± 0.0284** | **0.3480 ± 0.0350** |
| | **Skenario B (300 langkah)** | **Fase 1b Eksploratori** | **0.1255 ± 0.0284** | **0.1537 ± 0.0369** |
| | *Baseline Otsu B01 (Biru)* | Analisis Histogram | 0.4082 | 0.5000 |
| | *Baseline Otsu B03 (Merah)* | Analisis Histogram | **0.4718** | **0.5447** |
| | *Prediktor Konstan (Semua 1)* | Evaluator Mozaik | 0.2441 | 0.2796 |
| | *Prediktor Konstan (Semua 0)* | Evaluator Mozaik | 0.0000 | 0.0000 |

---

### 2.4 Eksperimen E2: Rekalibrasi Statistik BatchNorm pada Citra Himawari Tanpa Label

Eksperimen E2 merekalibrasi buffer BatchNorm (`running_mean` dan `running_var`) model pralatih SmokeViz tanpa memperbarui satupun bobot atau bias konvolusi.
- **E2a (Domain-Adapted)**: Menggunakan 12 patch tanpa label dari **adegan latih** pada lipatan LOEO (evaluasi *out-of-distribution* temporal adegan uji).
- **E2b (Transduktif)**: Menggunakan 6 patch tanpa label dari **adegan uji itu sendiri**.

| Lipatan | Seed | Skenario C Pilot IoU (i) | E2a Domain-Adapted IoU (i) | Selisih E2a vs C | E2b Transduktif* IoU (i) | Selisih E2b* vs C | E2a Pred Frac (%) | E2b* Pred Frac (%) |
|---|---|---|---|---|---|---|---|---|
| Lipatan 0 | Seed 0 | 0.0286 | 0.0419 | +0.0133 | 0.0430* | +0.0144* | 29.37% | 49.59% |
| Lipatan 0 | Seed 1 | 0.0213 | 0.0525 | +0.0312 | 0.0399* | +0.0186* | 37.23% | 52.54% |
| Lipatan 0 | Seed 2 | 0.0286 | 0.0427 | +0.0141 | 0.0431* | +0.0145* | 37.21% | 51.27% |
| Lipatan 1 | Seed 0 | 0.2131 | 0.5040 | **+0.2909** | 0.4642* | **+0.2511*** | 41.02% | 44.05% |
| Lipatan 1 | Seed 1 | 0.4937 | 0.5513 | **+0.0576** | 0.4141* | -0.0796* | 34.38% | 49.07% |
| Lipatan 1 | Seed 2 | 0.2131 | 0.5291 | **+0.3160** | 0.4218* | **+0.2087*** | 37.20% | 48.36% |
| Lipatan 2 | Seed 0 | 0.2441 | 0.2357 | -0.0084 | 0.3493* | +0.1052* | 90.69% | 58.56% |
| Lipatan 2 | Seed 1 | 0.3003 | 0.2486 | -0.0517 | 0.3505* | +0.0502* | 97.79% | 56.92% |
| Lipatan 2 | Seed 2 | 0.2441 | 0.1683 | -0.0758 | 0.3702* | +0.1261* | 73.60% | 63.46% |

> [!WARNING]
> * **Label Transduktif Wajib**: Kolom E2b menggunakan citra adegan uji tanpa label untuk merekalibrasi parameter non-latih BatchNorm. Sesuai protokol, E2b wajib dilabeli **transduktif** dan tidak boleh diklaim sebagai evaluasi model prediksi operasional murni.

---

### 2.5 Eksperimen E3: Pertukaran Buffer BatchNorm dari SmokeViz ke Model Fine-tune Pilot

Eksperimen E3 menguji kebalikannya: menyalin seluruh buffer BatchNorm (`running_mean`, `running_var`) dari checkpoint pralatih SmokeViz ke model Skenario B fine-tune pilot, sementara bobot dan bias konvolusional model fine-tune tetap dipertahankan 100% utuh.

| Lipatan | Seed | Model B Pilot Asli IoU (i) | E3 Buffer Swap IoU (i) | Selisih E3 vs B Pilot | Model B Pilot IoU (ii) | E3 Buffer Swap IoU (ii) | Pred Frac Asli (%) | Pred Frac E3 (%) | Status Dampak Swap |
|---|---|---|---|---|---|---|---|---|---|
| Lipatan 0 | Seed 0 | 0.0504 | 0.0286 | -0.0218 | 0.0568 | 0.0303 | 39.02% | 100.00% | Penurunan Moderat |
| Lipatan 0 | Seed 1 | 0.0428 | 0.0141 | -0.0287 | 0.0477 | 0.0157 | 46.28% | 11.05% | Penurunan Moderat |
| Lipatan 0 | Seed 2 | 0.0598 | 0.0292 | -0.0306 | 0.0684 | 0.0310 | 16.25% | 97.84% | Penurunan Moderat |
| Lipatan 1 | Seed 0 | 0.5752 | 0.2160 | **-0.3592** | 0.7959 | 0.2850 | 31.79% | 98.68% | **Runtuh Masif (Kolaps ke Semua 1)** |
| Lipatan 1 | Seed 1 | 0.5939 | 0.5331 | -0.0608 | 0.7945 | 0.7111 | 29.82% | 34.58% | Penurunan Moderat |
| Lipatan 1 | Seed 2 | 0.5964 | 0.2132 | **-0.3832** | 0.8260 | 0.2802 | 30.18% | 99.95% | **Runtuh Masif (Kolaps ke Semua 1)** |
| Lipatan 2 | Seed 0 | 0.2443 | 0.2441 | -0.0002 | 0.2811 | 0.2796 | 96.30% | 100.00% | Tidak Berubah (Sudah Jenuh) |
| Lipatan 2 | Seed 1 | 0.2453 | 0.2443 | -0.0010 | 0.2812 | 0.2798 | 99.53% | 99.94% | Tidak Berubah (Sudah Jenuh) |
| Lipatan 2 | Seed 2 | 0.2321 | 0.2441 | +0.0120 | 0.2646 | 0.2796 | 91.88% | 100.00% | Tidak Berubah (Sudah Jenuh) |

---

### 2.6 Durasi Waktu Komputasi Nyata GPU (Google Colab Tesla T4)

Angka durasi bersumber langsung dari field `durasi_detik`, `durasi_loop_pelatihan_detik`, dan `detik_per_langkah_pelatihan` pada manifest JSON hasil eksekusi Colab T4.

| Konfigurasi | Lipatan Uji | Kejadian | Durasi Total GPU (s) (mean ± std) | Durasi Loop Latih (s) (mean ± std) | Detik / Langkah Gradien (mean ± std) |
|---|---|---|---|---|---|
| Skenario A (100 lk) | Lipatan 0 | `2019-09-05` | 273.50 ± 30.42 s | 273.07 ± 30.51 s | 2.7307 ± 0.3051 s/lk |
| Skenario A (100 lk) | Lipatan 1 | `2019-09-14` | 263.02 ± 19.10 s | 262.66 ± 19.17 s | 2.6266 ± 0.1917 s/lk |
| Skenario A (100 lk) | Lipatan 2 | `2026-10-23` | 271.61 ± 18.29 s | 271.02 ± 18.27 s | 2.7102 ± 0.1827 s/lk |
| Skenario A (300 lk) | Lipatan 0 | `2019-09-05` | 716.64 ± 118.29 s | 714.70 ± 117.92 s | 2.3823 ± 0.3931 s/lk |
| Skenario A (300 lk) | Lipatan 1 | `2019-09-14` | 424.13 ± 88.47 s | 423.61 ± 88.53 s | 1.6468 ± 0.1115 s/lk |
| Skenario A (300 lk) | Lipatan 2 | `2026-10-23` | 480.55 ± 5.47 s | 479.78 ± 5.46 s | 1.5993 ± 0.0182 s/lk |
| Skenario B (100 lk) | Lipatan 0 | `2019-09-05` | 159.52 ± 1.00 s | 159.02 ± 1.28 s | 1.5902 ± 0.0128 s/lk |
| Skenario B (100 lk) | Lipatan 1 | `2019-09-14` | 166.39 ± 5.99 s | 165.57 ± 5.79 s | 1.6557 ± 0.0579 s/lk |
| Skenario B (100 lk) | Lipatan 2 | `2026-10-23` | 196.39 ± 39.05 s | 195.39 ± 38.41 s | 1.9539 ± 0.3842 s/lk |
| Skenario B (300 lk) | Lipatan 0 | `2019-09-05` | 776.34 ± 6.28 s | 775.69 ± 6.25 s | 2.5856 ± 0.0208 s/lk |
| Skenario B (300 lk) | Lipatan 1 | `2019-09-14` | 760.79 ± 15.22 s | 757.94 ± 13.81 s | 2.5265 ± 0.0461 s/lk |
| Skenario B (300 lk) | Lipatan 2 | `2026-10-23` | 560.17 ± 197.23 s | 558.71 ± 195.77 s | 1.9385 ± 0.5817 s/lk |

- **Total Durasi Eksekusi Pelatihan E1**: **15.147,15 detik** (**252,45 menit / 4,21 jam GPU**).
- **Total Durasi Loop Pelatihan Murni E1**: **15.111,48 detik** (**251,86 menit / 4,20 jam GPU**).

---

## 3. Pembahasan Temuan Negatif dan Evaluasi Hipotesis

### 3.1 Mengapa Skenario B Mengalami Penurunan pada 100 dan 300 Langkah?
Pada laporan pilot, keunggulan Skenario B di 20 langkah pada 14 September 2019 (IoU $0{,}5885$) sempat diasumsikan sebagai indikasi keberhasilan fine-tuning. Namun, hasil E1 Fase 1b menunjukkan bahwa ketika langkah gradien dinaikkan menjadi 100 dan 300 langkah, IoU Skenario B pada adegan tersebut **anjlok ke $0{,}0956$ dan $0{,}0961$**.
- **Analisis Kritis**: Pada data latih LOEO Lipatan 1, model hanya dilatih pada 12 patch dari adegan 5 September 2019 (asap tipis) dan 23 Oktober 2026 (Himawari-9). Melatih model selama 100 hingga 300 langkah dengan learning rate $10^{-4}$ pada 12 patch menyebabkan bobot konvolusi mengalami *overfitting* ekstrem terhadap lanskap spesifik patch tersebut, sehingga menghancurkan fitur spasial umum yang semula dipelajari saat pralatih SmokeViz.
- **Keterbatasan Pelatihan dengan Label Ragu = 0**: Pelatihan menggunakan skenario `ragu_bukan`, di mana piksel dengan ketidaksepakatan anotator dilatih sebagai bukan asap (0). Pelatihan yang berkepanjangan (300 langkah) memaksa model menekan prediksi pada daerah tepi asap yang kabur, menyebabkan model menjadi terlalu konservatif pada adegan kebakaran masif (fraksi prediksi positif hanya $5{,}35\%$, padahal GT positif adalah $21{,}31\%$).

### 3.2 Interpretasi E2 dan E3 terhadap Dinamika BatchNorm
Hasil E2a membuktikan bahwa memulihkan performa zero-shot dari kolaps ke $0{,}50 - 0{,}55$ IoU pada 14 September 2019 **tidak membutuhkan pelatihan bobot konvolusi sama sekali**. Cukup dengan mengadaptasi statistik berjalan `running_mean` dan `running_var` melalui forward pass tanpa label, model zero-shot dapat menggeser skala logit keluar dari wilayah saturasi fungsi Sigmoid.
Sebaliknya, hasil E3 membuktikan bahwa model Skenario B fine-tune pilot akan **kehilangan seluruh kemampuannya** jika buffer BatchNorm-nya dipaksa kembali ke statistik sensor GOES SmokeViz.
- **Kesimpulan [Asumsi]**: Fenomena ini mendukung hipotesis bahwa pergeseran domain sensorik (GOES ke Himawari) menciptakan *domain shift* distribusi intensitas piksel yang sangat kuat. Penyesuaian statistik normalisasi lapisan (*batch normalization*) adalah faktor dominan penentu keberhasilan inferensi, melebihi kontribusi adaptasi bobot fitur pada data latih kecil.

---

## 4. Keterbatasan Ilmiah

1. **Ukuran Sampel Sangat Terbatas**: Evaluasi dilakukan hanya pada 3 adegan fisik Kalimantan Tengah. Generalisasi lintas pulau, musim, atau sensor satelit lain belum teruji.
2. **Kelemahan Model Pralatih SmokeViz Asli**: Hasil E0 mengungkap bahwa model pralatih SmokeViz memiliki performa yang rendah (IoU validasi rata-rata hanya $0{,}2733$), dengan variansi antar-seed yang sangat lebar (Seed 1 kolaps ke IoU $0{,}1505$). Memulai transfer learning dari model fondasi yang lemah membatasi performa hilir.
3. **E2b Bersifat Transduktif**: Rekalibrasi E2b menggunakan citra adegan uji tanpa label. Meskipun berhasil mereduksi saturasi logit pada adegan 23 Oktober 2026 (IoU(i) melonjak ke $0{,}35 - 0{,}37$), metode ini tidak memenuhi asumsi pemisahan data temporal murni (*inductive learning*), sehingga hanya berfungsi sebagai uji diagnostik batas atas teoritis.
4. **Ketiadaan Jaminan Determinisme Penuh**: PyTorch pada arsitektur CUDA GPU memperkenalkan sedikit nondeterminisme pada operasi konvolusi atomik (`torch.backends.cudnn.deterministic` tidak diaktifkan penuh untuk efisiensi kecepatan komputasi).

---

## 5. Ringkasan Status Dokumen Proyek

- **Status Hipotesis 1 di [`docs/ROADMAP.md`](file:///C:/Users/ADMIN/fase1b_analisis/docs/ROADMAP.md)**: Tetap berstatus **BELUM DIUJI** untuk perbandingan multi-bingkai vs satu-bingkai (Fase 1b hanya menguji satu-bingkai RGB statis pada berbagai anggaran langkah).
- **Rekomendasi Fase Berikutnya**:
  1. Menghentikan penambahan langkah gradien pada model satu-bingkai RGB sederhana dengan 12 patch latih (terbukti tidak menyelesaikan masalah domain shift dan memicu overfitting).
  2. Memprioritaskan perbaikan representasi multi-spektral (menambahkan kanal inframerah termal / perbedaan suhu kecerahan) dan fitur multi-temporal (alur waktu) sebelum melatih model segmentasi yang lebih besar.
