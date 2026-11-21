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
> 2. **Ukuran Sampel Kecil**: Eksperimen hanya mengevaluasi 3 adegan uji LOEO (satu adegan per lipatan) dengan 3 seed acak. Oleh karena itu, laporan ini **tidak mengklaim signifikansi statistik** dan **tidak menggunakan kata "terbukti" atau "membuktikan"**.
> 3. **Status Hipotesis BatchNorm**: Penjelasan berbasis pergeseran statistik BatchNorm merupakan **`[Asumsi]`** yang diamati secara diagnostik melalui paket E2 dan E3, bukan pembuktian mutlak.
> 4. **Pelaporan Hasil Negatif**: Seluruh temuan yang tidak mendukung hipotesis awal atau menunjukkan penurunan performa dilaporkan secara setara dan transparan tanpa penghalusan.
> 5. **Ketiadaan Kriteria Interpretasi Numerik Praregistrasi**: Protokol [`docs/PROTOKOL_FASE_1B.md`](file:///C:/Users/ADMIN/fase1b_analisis/docs/PROTOKOL_FASE_1B.md) Bagian 2 secara eksplisit menyatakan bahwa eksperimen dijalankan *"tanpa menetapkan ambang numerik keberhasilan apriori dan tanpa klaim signifikansi statistik"*. Protokol tidak memuat kriteria numerik kelulusan atau ambang interpretasi selain 3 pertanyaan riset deskriptif (Q1, Q2, Q3) dan batasan klaim Bagian 6. Seluruh label kategoris (seperti "Runtuh Masif", "Penurunan Moderat", "Kolaps Mendekati Nol", dsb.) adalah label deskriptif **`[Usulan desain / pelaporan]`** yang ditetapkan penulis laporan setelah mengamati sebaran data.

---

## 1. Ringkasan Eksekutif dan Jawaban Pertanyaan Riset Praregistrasi

Sesuai arahan pada [`docs/PROTOKOL_FASE_1B.md`](file:///C:/Users/ADMIN/fase1b_analisis/docs/PROTOKOL_FASE_1B.md) Bagian 2, berikut adalah jawaban deskriptif atas tiga pertanyaan riset praregistrasi berdasarkan data empiris teragregasi:

### Q1 (Pengaruh Anggaran Langkah Gradien Himawari)
> *"Apakah meningkatkan anggaran langkah gradien Himawari dari 20 langkah menjadi 100 langkah dan 300 langkah gradien (ekuivalen 100 dan 300 epoch pada batch size 16) mengubah perilaku konvergensi, fraksi prediksi, stabilitas antar-seed, serta nilai IoU/Dice pada Skenario A (dari nol) dan Skenario B (fine-tune)?"*

- **Skenario A (Dari Nol)**:
  - Pada pilot 20 langkah ([`docs/laporan/2026-11-10_pilot-hasil.md`](file:///C:/Users/ADMIN/fase1b_analisis/docs/laporan/2026-11-10_pilot-hasil.md) Bagian 2.3 Tabel Pemeriksaan Fraksi Piksel yang Diprediksi Positif Asap pada Mosaik Uji, baris 102–107), tercatat per seed:
    - Lipatan 0 (`2019-09-05`): Seed 0 memprediksi 45,58% positif; Seed 1 memprediksi **99,99%** positif; Seed 2 memprediksi **99,63%** positif.
    - Lipatan 1 (`2019-09-14`): Seed 0 memprediksi **1,08%** positif; Seed 1 memprediksi **0,31%** positif (TP = 0); Seed 2 memprediksi 48,78% positif.
    Dengan definisi operasional deskriptif `[Usulan pelaporan]` bahwa "kolaps ke semua 1" adalah fraksi prediksi $>99{,}0\%$ dan "kolaps mendekati nol" adalah fraksi $<0{,}5\%$, pada pilot 20 langkah terdapat 2 dari 3 seed di Fold 0 yang mendekati semua 1, serta 1 seed di Fold 1 yang mendekati nol total (dan 1 seed mendekati nol di $1{,}08\%$).
  - Pada Fase 1b (100 dan 300 langkah):
    - Pada 100 langkah, fraksi prediksi Skenario A berada pada rentang $0{,}56\% - 79{,}48\%$ (tidak ada run yang $>99{,}0\%$ atau $<0{,}5\%$).
    - Namun pada 300 langkah Lipatan 0, terdapat dua run yang memenuhi kriteria kolaps mendekati nol ($<0{,}5\%$): **Seed 1** dengan fraksi prediksi **0,14%** (404 piksel dari 286.720) dan **Seed 2** dengan fraksi prediksi **0,31%** (892 piksel dari 286.720).
    - Dari sisi performa segmentasi, IoU Skenario A tetap rendah dan tidak mampu menandingi baseline univariat Otsu B01. Pada Lipatan 0 (`2019-09-05`), IoU(i) rata-rata adalah $0{,}0451 \pm 0{,}0324$ (100 langkah) dan $0{,}0395 \pm 0{,}0085$ (300 langkah), di bawah Otsu B01 ($0{,}0770$). Pada Lipatan 2 (`2026-10-23`), model memprediksi positif $59{,}14\% - 79{,}48\%$ (rata-rata $70{,}46\%$ pada 100 langkah dan $64{,}54\%$ pada 300 langkah) dengan IoU(i) $\approx 0{,}27$, di bawah Otsu B01 ($0{,}4082$) dan B03 ($0{,}4718$).
- **Skenario B (Fine-tune Pralatih SmokeViz)**:
  - **Fakta Empiris Penurunan Nilai Uji**: Pada Lipatan 1 (`2019-09-14`), IoU(i) Skenario B turun tajam dari **$0{,}5885 \pm 0{,}0116$** (pada pilot 20 langkah) menjadi **$0{,}0956 \pm 0{,}0773$** (100 langkah) dan **$0{,}0961 \pm 0{,}0287$** (300 langkah).
  - Fraksi prediksi asap Skenario B pada Lipatan 1 berada di tingkat yang sangat rendah: rata-rata **4,95%** pada 100 langkah dan **5,35%** pada 300 langkah, berbanding terbalik dengan proporsi piksel asap kebenaran (*ground truth*) pada mozaik tersebut yaitu **21,31%** (sumber: label kebenaran mozaik 14 September 2019 skenario (i), di mana $P = 61.101$ piksel positif dari total valid $286.720$ piksel, tercatat di `docs/laporan/2026-11-10_pilot-hasil.md` Bagian 3.2 Tabel 2).
  - **Hipotesis Penyebab `[Asumsi]`**: Data pelatihan hanya terdiri atas 12 patch (dengan batch size 16, 1 langkah gradien setara dengan 1 epoch pemrosesan seluruh data latih). Dugaan bahwa penurunan ini disebabkan oleh *overfitting* ekstrem terhadap lanskap patch latih atau penekanan prediksi akibat label ragu dilatih sebagai 0 berstatus sebagai **`[Asumsi]`** yang belum diuji secara eksperimental, karena Fase 1b tidak merekam metrik evaluasi pada patch latih secara berkala. Selain itu, perbedaan jalur kode pelatihan (`latih_himawari_langkah` pada Fase 1b vs `jalankan_finetune_b` pada pilot) belum diuji melalui replikasi 20 langkah terkontrol.
- **Kesimpulan Q1**: Data menunjukkan bahwa meningkatkan anggaran langkah optimasi ke 100 dan 300 langkah tidak menghasilkan peningkatan generalisasi pada ketiga adegan uji LOEO, dan pada Lipatan 1 disertai penurunan nilai metrik uji yang sangat tajam pada Skenario B.

---

### Q2 (Peran Statistik BatchNorm pada Kesenjangan B vs C)
> *"Apakah memperbarui statistik berjalan BatchNorm (`running_mean` dan `running_var`) menggunakan citra Himawari tanpa label—tanpa mengubah satupun bobot atau bias konvolusi—mampu mengurangi saturasi logit dan menjelaskan perbedaan performa antara Skenario B (fine-tune) dan Skenario C (zero-shot)?"*

- **Pengamatan Diagnostik E2a (Rekalibrasi Domain Latih Tanpa Label)**:
  - Melalui E2a, buffer `running_mean` dan `running_var` diperbarui menggunakan 12 patch tanpa label dari adegan latih LOEO dengan 100% bobot konvolusi dibekukan.
  - Hasil yang diamati pada adegan uji:
    - Pada **Lipatan 1 (`2019-09-14`)**: Terjadi kenaikan IoU(i) yang substansial pada model zero-shot Skenario C pilot. Seed 0 dan seed 2 yang semula berada pada tingkat saturasi semua 1 (IoU(i) $0{,}2131$) naik menjadi **$0{,}5040$** dan **$0{,}5291$** (IoU(ii) mencapai $0{,}7720$ dan $0{,}7945$), sedangkan seed 1 naik dari $0{,}4937 \rightarrow \mathbf{0{,}5513}$. Fraksi prediksi asap turun dari $100\%$ menjadi $34{,}4\% - 41{,}0\%$.
    - Namun, tingkat performa E2a pada Lipatan 1 ini ($0{,}50 - 0{,}55$) berada pada kisaran yang **setara dengan baseline univariat sederhana Otsu B01 ($0{,}4802$)**, dan belum melampaui performa model B pilot 20 langkah ($0{,}5885$).
    - Pada **Lipatan 0 (`2019-09-05`)**: E2a hampir tidak mengubah performa (IoU(i) tetap sangat rendah di rentang $0{,}0419 - 0{,}0525$).
    - Pada **Lipatan 2 (`2026-10-23`)**: E2a **tidak menaikkan performa**, melainkan mengalami penurunan IoU(i) pada ketiga seed dibanding zero-shot aslinya (Seed 0: $0{,}2441 \rightarrow 0{,}2357$; Seed 1: $0{,}3003 \rightarrow 0{,}2486$; Seed 2: $0{,}2441 \rightarrow 0{,}1683$).
- **Pengamatan Diagnostik E3 (Pertukaran Buffer BatchNorm dari GOES ke Model Fine-tune)**:
  - Ketika buffer BatchNorm model Skenario B pilot ditukar dengan buffer dari model pralatih SmokeViz:
    - Pada **Lipatan 1 (`2019-09-14`)**: Seed 0 dan seed 2 mengalami penurunan drastis ke IoU(i) $0{,}2160$ dan $0{,}2132$ dengan fraksi prediksi asap melonjak menjadi **98,68%** dan **99,95%** (saturasi hampir semua 1). Seed 1 turun lebih moderat dari $0{,}5939 \rightarrow 0{,}5331$ (prediksi 34,58%).
    - Pada **Lipatan 0 (`2019-09-05`)**, fraksi prediksi asap B pilot asli adalah 39,02%, 46,28%, dan 16,25% (IoU(i) 0,0504; 0,0428; 0,0598), dan setelah pertukaran buffer SmokeViz melonjak ke 100,00%, 11,05%, dan 97,84% dengan penurunan IoU(i) masing-masing sebesar -0,0218, -0,0287, dan -0,0306. Hanya pada **Lipatan 2 (`2026-10-23`)** performa nyaris tidak berubah (selisih IoU(i) -0,0002; -0,0010; +0,0120) karena model sebelum pertukaran memang sudah mengalami saturasi prediksi tinggi (91,88% - 99,53%) dan setelah pertukaran mencapai 99,94% - 100,00%.
  - **Keterbatasan Kontrol E3 `[Asumsi]`**: Eksperimen E3 tidak memiliki perlakuan kontrol terisolasi (misalnya pertukaran buffer acak atau buffer permutasi). Oleh karena itu, penurunan performa pada E3 tidak dapat dipisahkan secara definitif antara efek distribusi sensor BatchNorm vs sekadar ketidakcocokan artifisial antara bobot konvolusi yang telah di-fine-tune dengan statistik lapisan yang tidak berpasangan.
- **Kesimpulan Q2 `[Asumsi]`**: Data E2a dan E3 konsisten dengan hipotesis bahwa pergeseran parameter statistik BatchNorm berkontribusi pada saturasi inferensi zero-shot pada Lipatan 1. Namun, gagasan bahwa perbedaan performa Skenario B dan C pada pilot sebagian besar didorong oleh BatchNorm tetap berstatus sebagai **`[Asumsi]` yang belum teruji tuntas secara kausal**.

---

### Q3 (Kinerja Pralatih pada Data Asli SmokeViz)
> *"Berapa kinerja kuantitatif model pralatih SmokeViz (3 seed) saat dievaluasi pada himpunan validasi SmokeViz resmi (1.536 patch) menggunakan metrik standar segmentasi (IoU, Dice/F1, dan loss validasi)?"*

- Dari evaluasi kuantitatif E0 pada 1.536 patch validasi SmokeViz resmi ($100.663.296$ piksel):
  - **Loss Validasi**: Rata-rata $0{,}6400 \pm 0{,}0370$ (Seed 0: $0{,}6574$; Seed 1: $0{,}6652$; Seed 2: $0{,}5975$).
  - **IoU Validasi**: Rata-rata $\mathbf{0{,}2733 \pm 0{,}1065}$ (Seed 0: $0{,}3402$; Seed 1: $0{,}1505$; Seed 2: $0{,}3291$).
  - **Dice/F1 Validasi**: Rata-rata $\mathbf{0{,}4216 \pm 0{,}1386}$ (Seed 0: $0{,}5077$; Seed 1: $0{,}2617$; Seed 2: $0{,}4953$).
- **Konteks Komparasi**:
  - Pada himpunan validasi SmokeViz, fraksi piksel asap kebenaran (*ground truth*) adalah **23,41%**. Prediktor konstan "semua 1" menghasilkan IoU **0,2341** dan Dice **0,3794**.
  - **Seed 1 meraih IoU hanya 0,1505**, berada di bawah prediktor konstan "semua asap" (fraksi prediksi asap hanya 7,03%, recall 17,01%).
- **Kesimpulan Q3 `[Data Fase 1b]`**: Pengukuran kuantitatif E0 mendokumentasikan bahwa representasi model pralatih SmokeViz pada himpunan validasi resminya sendiri memiliki IoU rata-rata $0{,}2733$, dengan satu dari tiga seed berada di bawah prediktor konstan trivial.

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

| Konfigurasi | Lipatan Uji | Kejadian Uji | IoU (i) (mean ± std) | Dice (i) (mean ± std) | IoU (ii) (mean ± std) | Dice (ii) (mean ± std) | Fraksi Pred Asap (i) (%) | Runtuh Konstan (<0,5% / >99%) [Usulan] |
|---|---|---|---|---|---|---|---|---|
| Skenario A (100 langkah) | Lipatan 0 | `2019-09-05` | 0.0451 ± 0.0324 | 0.0850 ± 0.0601 | 0.0470 ± 0.0340 | 0.0884 ± 0.0630 | 5.97% ± 4.82% | 0 / 3 |
| Skenario A (100 langkah) | Lipatan 1 | `2019-09-14` | 0.0925 ± 0.0808 | 0.1629 ± 0.1327 | 0.1025 ± 0.0941 | 0.1773 ± 0.1510 | 5.17% ± 5.51% | 0 / 3 |
| Skenario A (100 langkah) | Lipatan 2 | `2026-10-23` | 0.2704 ± 0.1122 | 0.4171 ± 0.1456 | 0.3239 ± 0.1370 | 0.4779 ± 0.1649 | 70.46% ± 7.81% | 0 / 3 |
| Skenario A (300 langkah) | Lipatan 0 | `2019-09-05` | 0.0395 ± 0.0085 | 0.0760 ± 0.0157 | 0.0397 ± 0.0084 | 0.0763 ± 0.0156 | 1.37% ± 1.99% | 2 / 3 |
| Skenario A (300 langkah) | Lipatan 1 | `2019-09-14` | 0.1158 ± 0.0066 | 0.2076 ± 0.0106 | 0.1311 ± 0.0105 | 0.2317 ± 0.0166 | 8.03% ± 1.34% | 0 / 3 |
| Skenario A (300 langkah) | Lipatan 2 | `2026-10-23` | 0.2746 ± 0.0631 | 0.4283 ± 0.0781 | 0.3335 ± 0.0782 | 0.4968 ± 0.0891 | 64.54% ± 6.16% | 0 / 3 |
| Skenario B (100 langkah) | Lipatan 0 | `2019-09-05` | 0.0470 ± 0.0163 | 0.0895 ± 0.0299 | 0.0507 ± 0.0182 | 0.0962 ± 0.0333 | 16.71% ± 6.59% | 0 / 3 |
| Skenario B (100 langkah) | Lipatan 1 | `2019-09-14` | 0.0956 ± 0.0773 | 0.1683 ± 0.1308 | 0.1050 ± 0.0845 | 0.1829 ± 0.1416 | 4.95% ± 3.23% | 0 / 3 |
| Skenario B (100 langkah) | Lipatan 2 | `2026-10-23` | 0.2937 ± 0.0284 | 0.4536 ± 0.0340 | 0.3480 ± 0.0350 | 0.5156 ± 0.0386 | 72.63% ± 8.63% | 0 / 3 |
| Skenario B (300 langkah) | Lipatan 0 | `2019-09-05` | 0.0184 ± 0.0152 | 0.0359 ± 0.0295 | 0.0185 ± 0.0153 | 0.0361 ± 0.0295 | 6.86% ± 4.93% | 0 / 3 |
| Skenario B (300 langkah) | Lipatan 1 | `2019-09-14` | 0.0961 ± 0.0287 | 0.1745 ± 0.0477 | 0.1049 ± 0.0339 | 0.1887 ± 0.0555 | 5.35% ± 2.45% | 0 / 3 |
| Skenario B (300 langkah) | Lipatan 2 | `2026-10-23` | 0.1255 ± 0.0284 | 0.2223 ± 0.0444 | 0.1537 ± 0.0369 | 0.2653 ± 0.0547 | 24.07% ± 8.18% | 0 / 3 |

---

### 2.3 Rincian 36 Run E1 Lengkap dengan Fraksi Prediksi Asap

> [!NOTE]
> **Keterangan Label Status Degenerasi `[Usulan Pelaporan]`**:
> Ambang berikut ditetapkan secara deskriptif oleh penulis laporan:
> - *Mendekati Semua 1*: Fraksi prediksi $>99{,}0\%$.
> - *Kolaps Mendekati Nol*: Fraksi prediksi $<0{,}5\%$.
> - *Prediksi Positif Berlebih*: Fraksi prediksi $>60{,}0\%$.
> - *Normal*: Fraksi prediksi antara $0{,}5\%$ s.d. $60{,}0\%$.

| Run ID | Skenario | Langkah | Lipatan | Seed | IoU (i) | Dice (i) | IoU (ii) | Dice (ii) | Pred Asap (Piksel) | Fraksi Pred (%) | Status Degenerasi [Usulan] |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `skenario_a_steps100_fold0_seed0` | A | 100 | 0 | 0 | 0.0716 | 0.1337 | 0.0745 | 0.1386 | 21,683 | 7.56% | Normal |
| `skenario_a_steps100_fold0_seed1` | A | 100 | 0 | 1 | 0.0090 | 0.0178 | 0.0090 | 0.0178 | 1,609 | 0.56% | Normal |
| `skenario_a_steps100_fold0_seed2` | A | 100 | 0 | 2 | 0.0546 | 0.1035 | 0.0575 | 0.1088 | 28,085 | 9.80% | Normal |
| `skenario_a_steps100_fold1_seed0` | A | 100 | 1 | 0 | 0.0724 | 0.1350 | 0.0763 | 0.1418 | 8,727 | 3.04% | Normal |
| `skenario_a_steps100_fold1_seed1` | A | 100 | 1 | 1 | 0.0237 | 0.0463 | 0.0241 | 0.0471 | 2,979 | 1.04% | Normal |
| `skenario_a_steps100_fold1_seed2` | A | 100 | 1 | 2 | 0.1815 | 0.3073 | 0.2069 | 0.3429 | 32,779 | 11.43% | Normal |
| `skenario_a_steps100_fold2_seed0` | A | 100 | 2 | 0 | 0.3597 | 0.5291 | 0.4357 | 0.6069 | 189,733 | 66.17% | Prediksi Positif Berlebih |
| `skenario_a_steps100_fold2_seed1` | A | 100 | 2 | 1 | 0.3070 | 0.4697 | 0.3648 | 0.5346 | 227,887 | 79.48% | Prediksi Positif Berlebih |
| `skenario_a_steps100_fold2_seed2` | A | 100 | 2 | 2 | 0.1445 | 0.2526 | 0.1711 | 0.2922 | 188,467 | 65.73% | Prediksi Positif Berlebih |
| `skenario_a_steps300_fold0_seed0` | A | 300 | 0 | 0 | 0.0364 | 0.0702 | 0.0368 | 0.0710 | 10,522 | 3.67% | Normal |
| `skenario_a_steps300_fold0_seed1` | A | 300 | 0 | 1 | 0.0331 | 0.0640 | 0.0331 | 0.0641 | 404 | 0.14% | Kolaps Mendekati Nol |
| `skenario_a_steps300_fold0_seed2` | A | 300 | 0 | 2 | 0.0492 | 0.0938 | 0.0492 | 0.0939 | 892 | 0.31% | Kolaps Mendekati Nol |
| `skenario_a_steps300_fold1_seed0` | A | 300 | 1 | 0 | 0.1203 | 0.2147 | 0.1390 | 0.2441 | 25,990 | 9.06% | Normal |
| `skenario_a_steps300_fold1_seed1` | A | 300 | 1 | 1 | 0.1083 | 0.1954 | 0.1191 | 0.2129 | 18,674 | 6.51% | Normal |
| `skenario_a_steps300_fold1_seed2` | A | 300 | 1 | 2 | 0.1190 | 0.2127 | 0.1351 | 0.2380 | 24,417 | 8.52% | Normal |
| `skenario_a_steps300_fold2_seed0` | A | 300 | 2 | 0 | 0.3365 | 0.5036 | 0.4077 | 0.5793 | 204,292 | 71.25% | Prediksi Positif Berlebih |
| `skenario_a_steps300_fold2_seed1` | A | 300 | 2 | 1 | 0.2104 | 0.3477 | 0.2518 | 0.4024 | 181,267 | 63.22% | Prediksi Positif Berlebih |
| `skenario_a_steps300_fold2_seed2` | A | 300 | 2 | 2 | 0.2769 | 0.4337 | 0.3411 | 0.5086 | 169,561 | 59.14% | Normal |
| `skenario_b_steps100_fold0_seed0` | B | 100 | 0 | 0 | 0.0294 | 0.0571 | 0.0301 | 0.0585 | 43,934 | 15.32% | Normal |
| `skenario_b_steps100_fold0_seed1` | B | 100 | 0 | 1 | 0.0502 | 0.0955 | 0.0576 | 0.1089 | 68,459 | 23.88% | Normal |
| `skenario_b_steps100_fold0_seed2` | B | 100 | 0 | 2 | 0.0615 | 0.1159 | 0.0645 | 0.1213 | 31,307 | 10.92% | Normal |
| `skenario_b_steps100_fold1_seed0` | B | 100 | 1 | 0 | 0.1030 | 0.1867 | 0.1168 | 0.2091 | 16,984 | 5.92% | Normal |
| `skenario_b_steps100_fold1_seed1` | B | 100 | 1 | 1 | 0.1689 | 0.2890 | 0.1831 | 0.3095 | 21,752 | 7.59% | Normal |
| `skenario_b_steps100_fold1_seed2` | B | 100 | 1 | 2 | 0.0149 | 0.0293 | 0.0152 | 0.0300 | 3,849 | 1.34% | Normal |
| `skenario_b_steps100_fold2_seed0` | B | 100 | 2 | 0 | 0.3213 | 0.4863 | 0.3828 | 0.5536 | 196,803 | 68.64% | Prediksi Positif Berlebih |
| `skenario_b_steps100_fold2_seed1` | B | 100 | 2 | 1 | 0.2954 | 0.4561 | 0.3485 | 0.5169 | 236,629 | 82.53% | Prediksi Positif Berlebih |
| `skenario_b_steps100_fold2_seed2` | B | 100 | 2 | 2 | 0.2646 | 0.4184 | 0.3127 | 0.4764 | 191,310 | 66.72% | Prediksi Positif Berlebih |
| `skenario_b_steps300_fold0_seed0` | B | 300 | 0 | 0 | 0.0200 | 0.0392 | 0.0202 | 0.0397 | 35,731 | 12.46% | Normal |
| `skenario_b_steps300_fold0_seed1` | B | 300 | 0 | 1 | 0.0024 | 0.0049 | 0.0025 | 0.0049 | 9,009 | 3.14% | Normal |
| `skenario_b_steps300_fold0_seed2` | B | 300 | 0 | 2 | 0.0328 | 0.0636 | 0.0328 | 0.0636 | 14,304 | 4.99% | Normal |
| `skenario_b_steps300_fold1_seed0` | B | 300 | 1 | 0 | 0.0686 | 0.1284 | 0.0714 | 0.1332 | 7,281 | 2.54% | Normal |
| `skenario_b_steps300_fold1_seed1` | B | 300 | 1 | 1 | 0.0938 | 0.1715 | 0.1042 | 0.1887 | 20,147 | 7.03% | Normal |
| `skenario_b_steps300_fold1_seed2` | B | 300 | 1 | 2 | 0.1259 | 0.2236 | 0.1391 | 0.2442 | 18,579 | 6.48% | Normal |
| `skenario_b_steps300_fold2_seed0` | B | 300 | 2 | 0 | 0.1170 | 0.2095 | 0.1406 | 0.2466 | 54,275 | 18.93% | Normal |
| `skenario_b_steps300_fold2_seed1` | B | 300 | 2 | 1 | 0.1024 | 0.1858 | 0.1252 | 0.2225 | 56,718 | 19.78% | Normal |
| `skenario_b_steps300_fold2_seed2` | B | 300 | 2 | 2 | 0.1572 | 0.2717 | 0.1954 | 0.3269 | 96,077 | 33.51% | Normal |

---

### 2.4 Perbandingan Sistematis: Pilot Fase 1 (20 Langkah) vs Fase 1b (100 & 300 Langkah)

> [!NOTE]
> **Catatan Metodologi & Lingkungan Komparasi**:
> - **Data Pilot Fase 1**: Bersumber dari [`docs/laporan/2026-11-10_pilot-hasil.md`](file:///C:/Users/ADMIN/fase1b_analisis/docs/laporan/2026-11-10_pilot-hasil.md) (20 langkah gradien). Informasi perangkat keras pada baris 12 laporan pilot mencatat: *"Google Colab GPU (Tesla T4 15 GB, Driver NVIDIA, PyTorch 2.14.1+cu130, CUDA)"*.
> - **Data Fase 1b Eksploratori**: Bersumber dari `evaluasi_fase1b.json` (100 dan 300 langkah gradien). Informasi perangkat keras pada field `hardware_info` mencatat: `device_type: "cuda"`, `gpu_name: "Tesla T4"`, `gpu_count: 1`, `cuda_version: "13.0"`. Versi PyTorch sesi Colab tidak terekam dalam JSON tersebut.
> - **Baseline Pembanding**: Ambang univariat Otsu B01/B03 dan Prediktor Konstan dihitung secara deterministik pada mozaik resolusi penuh $460 \times 640$ yang sama.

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

### 2.5 Eksperimen E2: Rekalibrasi Statistik BatchNorm pada Citra Himawari Tanpa Label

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

### 2.6 Eksperimen E3: Pertukaran Buffer BatchNorm dari SmokeViz ke Model Fine-tune Pilot B

> [!NOTE]
> **Keterangan Status Dampak Swap `[Usulan Pelaporan]`**:
> Ambang berikut adalah kategori deskriptif `[Usulan pelaporan]` yang ditetapkan penulis laporan:
> - *Runtuh Masif (Kolaps ke Semua 1)*: $\Delta \text{IoU(i)} < -0{,}30$ disertai fraksi prediksi $>98\%$.
> - *Penurunan Moderat*: $-0{,}30 \le \Delta \text{IoU(i)} < -0{,}01$.
> - *Tidak Berubah (Sudah Jenuh)*: $|\Delta \text{IoU(i)}| \le 0{,}015$.

| Lipatan | Seed | Model B Pilot Asli IoU (i) | E3 Buffer Swap IoU (i) | Selisih E3 vs B Pilot | Model B Pilot IoU (ii) | E3 Buffer Swap IoU (ii) | Pred Frac Asli (%) | Pred Frac E3 (%) | Status Dampak Swap [Usulan] |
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

### 2.7 Durasi Waktu Komputasi Nyata GPU (Google Colab Tesla T4)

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

### 3.1 Penurunan Metrik Uji Skenario B pada 100 dan 300 Langkah
Pada laporan pilot, keunggulan Skenario B di 20 langkah pada 14 September 2019 (IoU(i) $0{,}5885$) sempat diasumsikan sebagai indikasi awal keberhasilan adaptasi bobot. Namun, hasil E1 Fase 1b menunjukkan bahwa ketika langkah gradien dinaikkan menjadi 100 dan 300 langkah, IoU Skenario B pada adegan tersebut turun ke kisaran **$0{,}0956$ dan $0{,}0961$**.
- **Fakta Data Pelatihan**:
  - Pelatihan LOEO Lipatan 1 hanya memproses 12 patch latih (dari adegan 5 September 2019 dan 23 Oktober 2026).
  - Dengan ukuran batch 16, 1 langkah gradien setara dengan 1 epoch pemrosesan penuh seluruh patch latih.
  - Model pada 100 langkah hanya memprediksi **4,95%** positif, dan pada 300 langkah hanya **5,35%** positif, sedangkan ground truth memuat **21,31%** piksel asap (sumber: label kebenaran mozaik 14 Sep 2019 skenario i).
- **Penjelasan Dugaan `[Asumsi]` (Belum Diuji)**:
  - Dugaan bahwa penurunan ini dipicu oleh *overfitting* ekstrem terhadap tampilan patch latih atau penekanan prediksi akibat perlakuan label ragu sebagai bukan asap (0) adalah **`[Asumsi]` yang belum diverifikasi**. Evaluasi berkala pada data uji atau validasi tidak dilakukan selama pelatihan; kurva loss latih tersedia (lampiran).
  - Selain itu, kemungkinan adanya perbedaan konfigurasi atau perilaku antara jalur kode pelatihan Fase 1b (`latih_himawari_langkah`) dan jalur kode pilot (`jalankan_finetune_b`) belum dapat disingkirkan.

### 3.2 Evaluasi Diamati terhadap Dinamika BatchNorm (E2 dan E3)
- Pada Lipatan 1 (`2019-09-14`), E2a menunjukkan bahwa pembaruan parameter non-latih `running_mean` dan `running_var` tanpa mengubah satupun bobot konvolusi mampu menaikkan IoU zero-shot Skenario C dari tingkat saturasi $0{,}2131$ ke kisaran $0{,}5040 - 0{,}5513$. Namun, nilai ini berada pada level yang setara dengan baseline univariat sederhana Otsu B01 ($0{,}4802$), bukan keunggulan model representasi tinggi.
- Pada Lipatan 0 dan 2, E2a tidak memberikan perbaikan (pada Lipatan 2, IoU justru turun pada ketiga seed).
- Pada E3, pertukaran buffer BatchNorm model Skenario B fine-tune pilot dengan buffer SmokeViz (GOES) menurunkan performa Lipatan 1 secara drastis ke $0{,}2160$ dan $0{,}2132$ dengan fraksi prediksi asap $>98\%$. Pada Lipatan 0, fraksi prediksi melonjak ke $100{,}00\%$, $11{,}05\%$, dan $97{,}84\%$ (IoU(i) turun masing-masing sebesar $-0{,}0218$, $-0{,}0287$, $-0{,}0306$), sedangkan hanya pada Lipatan 2 perubahan IoU(i) nyaris tidak bergeser (selisih $-0{,}0002$, $-0{,}0010$, $+0{,}0120$) karena memang sudah jenuh sejak model B asli ($91{,}88\% - 99{,}53\%$). Namun, karena ketiadaan kontrol terisolasi, hasil E3 tidak dapat memisahkan secara definitif apakah degradasi ini spesifik akibat domain sensor atau sekadar ketidakcocokan umum antara bobot konvolusi yang telah diubah dengan statistik lapisan yang tidak berpasangan.
- **Status Hipotesis `[Asumsi]`**: Data empiris E2 dan E3 konsisten dengan hipotesis bahwa normalisasi lapisan memainkan peran penting dalam pergeseran skala logit inferensi antar-sensor, tetapi penjelasan kausal bahwa keunggulan Skenario B sepenuhnya didorong oleh BatchNorm tetap berstatus **`[Asumsi]` yang belum teruji tuntas**.

---

## 4. Keterbatasan Ilmiah dan Metodologis

1. **Ukuran Sampel Sangat Terbatas**: Evaluasi dilakukan hanya pada 3 adegan fisik Kalimantan Tengah. Generalisasi lintas pulau, musim, atau sensor satelit lain tidak diuji.
2. **Kinerja Pralatih SmokeViz Asli Rendah**: Hasil E0 mendokumentasikan bahwa model pralatih SmokeViz memiliki IoU validasi rata-rata hanya $0{,}2733 \pm 0{,}1065$, dengan seed 1 ($0{,}1505$) berada di bawah prediktor konstan sepele ($0{,}2341$).
3. **E2b Bersifat Transduktif**: Rekalibrasi E2b menggunakan citra adegan uji tanpa label. Metode ini tidak memenuhi asumsi pemisahan data temporal murni (*inductive learning*), sehingga hanya berfungsi sebagai uji diagnostik batas atas teoritis.
4. **Determinisme GPU Tidak Dijamin**: Pada lingkungan GPU Colab (CUDA), determinisme penuh tidak dijamin dan tidak diuji.
5. **Perbedaan Jalur Kode Pelatihan**: Jalur kode pelatihan Fase 1b (`latih_himawari_langkah`) dibangun secara modular terpisah dari fungsi pelatihan pilot (`jalankan_finetune_b` di `pilot/latih.py`). Penurunan performa Skenario B pada Lipatan 1 dari $0{,}5885$ (20 langkah, pilot) ke $\sim 0{,}096$ (100 dan 300 langkah, Fase 1b) belum dapat dipisahkan secara definitif antara faktor durasi langkah optimasi vs potensi perbedaan jalur kode atau lingkungan eksekusi, karena belum ada uji reproduksi 20 langkah pada modul Fase 1b.
6. **Ketidakpastian Versi PyTorch Antar-Sesi**: Laporan pilot mencatat lingkungan eksekusi PyTorch 2.14.1+cu130 (baris 12), sedangkan manifest Fase 1b hanya mencatat CUDA 13.0 tanpa merekam string versi PyTorch terpasang. Kemungkinan perbedaan versi minor runtime Colab antar-sesi (November 2026) merupakan faktor pembaur potensial yang tidak dapat dieliminasi secara retrospektif.
7. **Perbedaan Learning Rate Antar-Skenario**: Skenario A dilatih dengan *learning rate* $1\times 10^{-3}$ sedangkan Skenario B menggunakan $1\times 10^{-4}$ (tercatat pada field `learning_rate` di `e1_runs` dalam `evaluasi_fase1b.json`). Akibatnya, perbandingan performa Skenario A vs B tidak semata-mata mengisolasi efek bobot pralatih, melainkan terbaur dengan laju konvergensi yang berbeda.
8. **Anomali Loss Latih Awal**: Loss latih awal pada langkah pertama untuk Skenario B berada di rentang $0{,}6963 - 0{,}9308$, tidak lebih rendah dibandingkan Skenario A ($0{,}6894 - 0{,}7877$). Penyebab mengapa bobot pralatih SmokeViz tidak menghasilkan nilai fungsi objektif awal yang lebih rendah pada citra Himawari belum dapat dijelaskan dari data yang tersedia.
9. **Kesenjangan Nilai Latih vs Uji Skenario A**: Pada 300 langkah, loss latih Skenario A mencapai nilai sangat rendah yaitu $0{,}0402 - 0{,}0597$, sedangkan IoU(i) pada adegan uji tetap berada di kisaran $0{,}0395 - 0{,}2746$. Pola ini konsisten dengan adanya jarak yang besar antara performa latih dan performa uji (*generalization gap*), namun karena ketiadaan evaluasi validasi berkala selama pelatihan, dugaan mengenai mekanisme *overfitting* tetap berstatus **`[Asumsi]`**.

---

## 5. Ringkasan Status Dokumen Proyek dan Rekomendasi Bersyarat

- **Status Hipotesis 1 di [`docs/ROADMAP.md`](file:///C:/Users/ADMIN/fase1b_analisis/docs/ROADMAP.md)**: Tetap berstatus **BELUM DIUJI** untuk perbandingan multi-bingkai vs satu-bingkai (Fase 1b hanya menguji satu-bingkai RGB statis pada berbagai anggaran langkah).
- **Opsi Tindak Lanjut Fase Berikutnya `[Usulan desain]` (Belum Diuji)**:
  1. `[Usulan desain]` Menjalankan uji reproduksi terkontrol 20 langkah gradien menggunakan modul Fase 1b (`latih_himawari_langkah`) untuk Skenario A dan B (3 lipatan $\times$ 3 seed) guna memverifikasi apakah penurunan performa pada 100/300 langkah murni akibat durasi optimasi atau akibat perbedaan perilaku jalur kode terhadap skrip pilot.
  2. `[Usulan desain]` Mempertimbangkan opsi untuk tidak mengandalkan penambahan langkah gradien semata pada model satu-bingkai RGB sederhana dengan 12 patch latih, mengingat data eksploratori menunjukkan penurunan nilai pada Lipatan 1 dan ketiadaan keunggulan terhadap Otsu univariat pada Lipatan 0 dan 2.
  3. `[Usulan desain]` Mengevaluasi kelayakan penambahan fitur masukan di luar 3 kanal RGB statis (seperti kanal inframerah termal / perbedaan suhu kecerahan, atau fitur urutan waktu multi-bingkai) sebagai alternatif yang belum diuji dalam mengatasi pemisahan asap dan pergeseran domain sensorik.

---

## 6. Lampiran: Log Loss Pelatihan Skenario A dan B (36 Run)

Data diekstrak secara terprogram dari 36 berkas log CSV di `D:\upwind_data\fase1b_hasil\logs\log_loss_epoch_skenario_*.csv`. Struktur kolom pada setiap berkas log adalah: `['epoch', 'step', 'train_loss', 'lr', 'timestamp']`.

Tabel berikut menyajikan loss awal (langkah 1), loss akhir (langkah 100 atau 300), rata-rata 10 langkah terakhir, serta pengamatan tren visualnya:

| Run ID | Loss Awal | Loss Akhir | Rata-rata 10 Lk Akhir | Tren Terlihat |
|---|:---:|:---:|:---:|:---:|
| `skenario_a_steps100_fold0_seed0` | 0.7110 | 0.0874 | 0.0949 | Turun |
| `skenario_a_steps100_fold0_seed1` | 0.7149 | 0.0934 | 0.0984 | Turun |
| `skenario_a_steps100_fold0_seed2` | 0.6894 | 0.0948 | 0.1014 | Turun |
| `skenario_a_steps100_fold1_seed0` | 0.7594 | 0.1015 | 0.1026 | Turun |
| `skenario_a_steps100_fold1_seed1` | 0.7337 | 0.0827 | 0.0933 | Turun |
| `skenario_a_steps100_fold1_seed2` | 0.7379 | 0.0930 | 0.0959 | Turun |
| `skenario_a_steps100_fold2_seed0` | 0.7803 | 0.1153 | 0.1191 | Turun |
| `skenario_a_steps100_fold2_seed1` | 0.7877 | 0.1032 | 0.1152 | Turun |
| `skenario_a_steps100_fold2_seed2` | 0.7505 | 0.1070 | 0.1091 | Turun |
| `skenario_a_steps300_fold0_seed0` | 0.7110 | 0.0402 | 0.0406 | Turun |
| `skenario_a_steps300_fold0_seed1` | 0.7149 | 0.0426 | 0.0412 | Turun |
| `skenario_a_steps300_fold0_seed2` | 0.6894 | 0.0485 | 0.0487 | Turun |
| `skenario_a_steps300_fold1_seed0` | 0.7594 | 0.0433 | 0.0463 | Turun |
| `skenario_a_steps300_fold1_seed1` | 0.7337 | 0.0428 | 0.0423 | Turun |
| `skenario_a_steps300_fold1_seed2` | 0.7379 | 0.0419 | 0.0426 | Turun |
| `skenario_a_steps300_fold2_seed0` | 0.7803 | 0.0523 | 0.0542 | Turun |
| `skenario_a_steps300_fold2_seed1` | 0.7877 | 0.0506 | 0.0517 | Turun |
| `skenario_a_steps300_fold2_seed2` | 0.7505 | 0.0597 | 0.0588 | Turun |
| `skenario_b_steps100_fold0_seed0` | 0.7111 | 0.3818 | 0.3964 | Turun |
| `skenario_b_steps100_fold0_seed1` | 0.7454 | 0.4079 | 0.4167 | Turun |
| `skenario_b_steps100_fold0_seed2` | 0.6963 | 0.3721 | 0.3784 | Turun |
| `skenario_b_steps100_fold1_seed0` | 0.8676 | 0.4475 | 0.4585 | Turun |
| `skenario_b_steps100_fold1_seed1` | 0.8729 | 0.4908 | 0.4957 | Turun |
| `skenario_b_steps100_fold1_seed2` | 0.8631 | 0.4464 | 0.4520 | Turun |
| `skenario_b_steps100_fold2_seed0` | 0.8495 | 0.4555 | 0.4836 | Turun |
| `skenario_b_steps100_fold2_seed1` | 0.9308 | 0.4989 | 0.5013 | Turun |
| `skenario_b_steps100_fold2_seed2` | 0.8576 | 0.4683 | 0.4887 | Turun |
| `skenario_b_steps300_fold0_seed0` | 0.7111 | 0.2229 | 0.2296 | Turun |
| `skenario_b_steps300_fold0_seed1` | 0.7454 | 0.2207 | 0.2268 | Turun |
| `skenario_b_steps300_fold0_seed2` | 0.6963 | 0.2236 | 0.2255 | Turun |
| `skenario_b_steps300_fold1_seed0` | 0.8676 | 0.3087 | 0.3106 | Turun |
| `skenario_b_steps300_fold1_seed1` | 0.8729 | 0.2654 | 0.2717 | Turun |
| `skenario_b_steps300_fold1_seed2` | 0.8631 | 0.2813 | 0.2821 | Turun |
| `skenario_b_steps300_fold2_seed0` | 0.8495 | 0.3019 | 0.3020 | Turun |
| `skenario_b_steps300_fold2_seed1` | 0.9308 | 0.3102 | 0.3130 | Turun |
| `skenario_b_steps300_fold2_seed2` | 0.8576 | 0.3257 | 0.3247 | Turun |

> [!NOTE]
> **Catatan Pengamatan Tren Loss Latih `[Asumsi]`**:
> - Seluruh 36 run menunjukkan tren penurunan (*turun*) yang konsisten dari langkah awal ke langkah akhir. Pada 300 langkah, loss latih Skenario A mencapai rentang $0{,}0402 - 0{,}0597$ dan Skenario B mencapai $0{,}2207 - 0{,}3257$.
> - Namun, karena perulangan pelatihan Fase 1b tidak mengevaluasi metrik pada himpunan uji atau validasi secara berkala (hanya evaluasi akhir), fenomena penurunan loss latih ini tidak serta merta menunjukkan terjadinya *overfitting*. Dugaan penurunan performa akibat spesialisasi berlebih terhadap 12 patch latih tetap berstatus **`[Asumsi]`** yang belum teruji tuntas.
