# Protokol Pilot Pelatihan Model di Google Colab (Fase P3b)

> **Status:** Dibekukan SEBELUM Pelatihan (Fase 0) **[Usulan desain]**  
> **Tanggal:** 8 November 2026  
> **Target Lingkungan:** Google Colab (1 akun resmi yang ditunjuk pengguna, GPU T4/V100/A100)  
> **Peran:** Arsitek / Model / Evaluasi (laptop-1)  

---

## 1. Tujuan & Skenario Eksperimen

Protokol ini membekukan metodologi, skenario, metrik, dan parameter pelatihan sebelum pelatihan model dimulai (Fase 1). Tiga skenario dirancang untuk menguji hipotesis transfer learning data satelit:

1. **Skenario A (Pelatihan dari Nol / From Scratch pada Himawari):**
   - Model diinisialisasi secara acak (atau bobot awal ImageNet pada encoder) dan dilatih langsung hanya pada patch RGB Himawari pilot Kalteng.
   - Mengukur kemampuan belajar representasi asap gambut Indonesia dari data berlabel terbatas.

2. **Skenario B (Pralatih SmokeViz + Fine-tune Himawari):**
   - Model dilatih terlebih dahulu (*pre-training*) pada dataset SmokeViz (GOES ABI True Color), kemudian dilakukan penyesuaian bobot (*fine-tuning*) pada patch Himawari Kalteng.
   - Menguji apakah fitur asap dari satelit GOES di Amerika Utara membantu konvergensi dan generalisasi pada satelit Himawari di Indonesia.

3. **Skenario C (Zero-Shot Transfer SmokeViz ke Himawari):**
   - Model yang telah dilatih pada SmokeViz diuji langsung pada adegan Himawari tanpa proses *fine-tuning* sama sekali.
   - Mengukur keselarasan domain langsung antara citra RGB GOES ABI dan RGB True Color Himawari.

---

## 2. Keselarasan Domain & Masukan Citra

Agar perbandingan adil dan terkontrol:
- **Kanal Masukan:** Hanya 3 kanal optik **RGB** untuk ketiga skenario.
- **Ukuran Masukan:** $256 \times 256$ piksel.
- **Resep RGB Himawari:**
  - Kanal Red: B03 ($0,64\ \mu\text{m}$)
  - Kanal Green: B02 ($0,51\ \mu\text{m}$)
  - Kanal Blue: B01 ($0,47\ \mu\text{m}$)
  - Reflektansi albedo dengan peregangan tetap maksimum $0,75$ dan koreksi gamma $1,2$ ($1,0 / 1,2$ eksponen), dinormalisasi ke rentang $[0.0, 1.0]$.
- **Karakteristik Spasial:**
  - Patch Himawari memiliki grid berjarak $0,01^\circ$ (sekitar $1,1\text{ km}$ pada lintang ekuator).
  - SmokeViz memiliki resolusi nominal $\approx 1\text{ km}$ per piksel. Ukuran piksel keduanya sebanding **[Asumsi]**.

---

## 3. Pembagian Data: Leave-One-Event-Out (LOEO) 3 Lipatan

Untuk mencegah kebocoran informasi (*data leakage*) akibat autokorelasi spasial dan temporal dalam satu kejadian kebakaran, pembagian data dilakukan strictly berbasis kejadian (*event-level*):

- **Kejadian 1:** `asap_2019-09-05` (6 patch: p00 s.d. p05)
- **Kejadian 2:** `asap_2019-09-14` (6 patch: p00 s.d. p05)
- **Kejadian 3:** `terkini_2026-10-23` (6 patch: p00 s.d. p05)

### Skema 3 Lipatan LOEO:
| Lipatan (*Fold*) | Kejadian Uji (*Test Set*) | Kejadian Latih (*Train Set*) | Jumlah Patch (Latih / Uji) |
|---|---|---|---|
| **Lipatan 0** | `asap_2019-09-05` (6 patch) | `asap_2019-09-14` + `terkini_2026-10-23` | 12 / 6 |
| **Lipatan 1** | `asap_2019-09-14` (6 patch) | `asap_2019-09-05` + `terkini_2026-10-23` | 12 / 6 |
| **Lipatan 2** | `terkini_2026-10-23` (6 patch) | `asap_2019-09-05` + `asap_2019-09-14` | 12 / 6 |

Seluruh patch dari satu kejadian wajib berada dalam partisi yang sama; tidak ada pemisahan acak tingkat patch.

---

## 4. Arsitektur Model & Fungsi Kerugian

- **Arsitektur:** U-Net berbasis `segmentation_models_pytorch` (lisensi MIT) dengan encoder ringan `resnet18` (atau `resnet34`).
- **Fungsi Kerugian (Loss Function):**
  $$\mathcal{L} = 0,5 \cdot \mathcal{L}_{\text{BCE}} + 0,5 \cdot \mathcal{L}_{\text{Dice}}$$
  dengan dukungan `ignore_index = 255`. Piksel dengan label 255 dikeluarkan sepenuhnya dari perhitungan gradien kerugian.
- **Augmentasi Data:** Pembalikan acak horizontal (*horizontal flip*), pembalikan acak vertikal (*vertical flip*), dan rotasi ortogonal $90^\circ, 180^\circ, 270^\circ$ ringan saat pelatihan.

---

## 5. Label Acuan & Dua Skenario Evaluasi Wajib

Label acuan diambil secara kanonik dari `dataset_p3a_label_v1` (18 patch `.npz`, SHA256 manifest `d5fa1260d3ea6d335485802592591718b23d143d33d5f5253f478d8b797cdc37`).

Sesuai keputusan pemilik proyek pada penutupan gerbang G2 (7 Nov 2026), evaluasi model **wajib** dilaporkan dalam dua skenario:
1. **Skenario (i) — Ragu Dianggap Bukan Asap:**
   - Kelas 1 (pasti) = 1 (target positif).
   - Kelas 2 (hanya-A) dan Kelas 3 (hanya-B) = 0 (dianggap bukan asap/latar belakang).
   - Kelas 0 = 0 (bukan asap).
   - Luar bingkai = 255 (diabaikan).
2. **Skenario (ii) — Ragu Diabaikan:**
   - Kelas 1 (pasti) = 1 (target positif).
   - Kelas 0 = 0 (target negatif).
   - Kelas 2 dan Kelas 3 = 255 (diabaikan sepenuhnya dari metrik TP, FP, FN, TN).
   - Luar bingkai = 255 (diabaikan).

---

## 6. Protokol Evaluasi pada Mozaik Penuh 460x640

- **Evaluasi Tanpa Tumpang Tindih:** Evaluasi metrik **TIDAK** dihitung per patch 256x256, melainkan pada kanvas mozaik penuh berukuran $460 \times 640$ piksel.
- **Penyatuan Patch:** 6 patch uji dirakit ke dalam kisi $460 \times 640$ sesuai koordinat irisan Kalteng:
  - Baris atas: `(0..256, 0..256)`, `(0..256, 192..448)`, `(0..256, 384..640)`
  - Baris bawah: `(204..460, 0..256)`, `(204..460, 192..448)`, `(204..460, 384..640)`
- Pada daerah tumpang tindih selebar 64 piksel (horizontal) dan 52 piksel (vertikal), nilai probabilitas prediksi model dirata-ratakan secara kontinu sebelum diterapkan ambang biner.
- **Ambang Biner Tetap:** Ambang batas probabilitas dipatok tetap pada **0,5** untuk semua skenario (tidak dilakukan pemilihan ambang pasca-uji untuk mencegah overfitting metrik).
- **Metrik yang Dihitung:**
  - **IoU (Jaccard Index):** $\frac{\text{TP}}{\text{TP} + \text{FP} + \text{FN}}$
  - **Dice Coefficient (F1):** $\frac{2 \cdot \text{TP}}{2 \cdot \text{TP} + \text{FP} + \text{FN}}$
  - **Presisi:** $\frac{\text{TP}}{\text{TP} + \text{FP}}$
  - **Recall:** $\frac{\text{TP}}{\text{TP} + \text{FN}}$

---

## 7. Replikasi & Pelaporan Tanpa Cherry-Picking

- **3 Seed Tetap:** Setiap skenario dan setiap lipatan dijalankan pada 3 seed tetap: `0`, `1`, dan `2`.
- **Pelaporan Rerata & Simpangan:** Seluruh hasil dilaporkan dalam format $\text{rerata} \pm \text{simpangan baku}$ dari ke-3 seed. Tidak boleh memilih seed terbaik (*no cherry-picking*).
- **Jumlah Epoch Tetap:** Pelatihan dilakukan dengan jumlah epoch tetap (misalnya 20 epoch untuk fine-tune/scratch), **tanpa penghentian dini (*early stopping*)** berbasis data uji.

---

## 8. Hiperparameter Patokan Awal

| Parameter | Skenario A (Scratch) | Skenario B (Fine-tune) | Skenario B/C (Pretrain SmokeViz) |
|---|---|---|---|
| Resolusi Masukan | $256 \times 256$ | $256 \times 256$ | $256 \times 256$ |
| Batch Size | 16 | 16 | 32 |
| Optimizer | AdamW | AdamW | AdamW |
| Learning Rate | $1 \times 10^{-3}$ | $1 \times 10^{-4}$ | $5 \times 10^{-4}$ |
| Weight Decay | $1 \times 10^{-4}$ | $1 \times 10^{-4}$ | $1 \times 10^{-4}$ |
| LR Scheduler | Cosine Annealing | Cosine Annealing | Cosine Annealing |
| Epochs | 20 | 20 | 10 |
| Loss | BCE + Dice (ignore 255) | BCE + Dice (ignore 255) | BCE + Dice |

---

## 9. Pembanding Kontekstual (Bukan Ambang Kelulusan)

Sesuai keputusan gerbang G2 (deskriptif tanpa ambang numerik), metrik berikut dicatat semata-mata sebagai konteks pembanding dasar:
1. **Kesepakatan Anotasi Manusia (Penganotasi A vs B):**
   - Adegan 5 Sep: IoU $= 0,3354$
   - Adegan 14 Sep: IoU $= 0,4685$
   - Adegan 23 Okt: IoU $= 0,6557$
2. **Baseline Ambang B01 Otsu (Tanpa Pembelajaran Mesin):**
   - Adegan 5 Sep: IoU(i) $= 0,3720$, IoU(ii) $= 0,4771$
   - Adegan 14 Sep: IoU(i) $= 0,4800$, IoU(ii) $= 0,6530$
   - Adegan 23 Okt: IoU(i) $= 0,5510$, IoU(ii) $= 0,6220$

Model machine learning diharapkan dianalisis perilakunya terhadap kedua baseline ini secara deskriptif.

---

## 10. Perkiraan Kebutuhan Komputasi Colab

Berdasarkan ukuran dataset dan arsitektur U-Net ResNet-18:
- **Pelatihan Himawari (Skenario A & B Fine-tune):**
  - Data: 12 patch per lipatan $\times$ 3 lipatan $\times$ 3 seed $\times$ 20 epoch.
  - Waktu eksekusi GPU T4: $\approx 5 - 8$ menit per run. Total $\approx 1 - 1,5$ jam GPU ($\approx 1,5 - 2,5$ compute units Colab).
- **Pralatih SmokeViz (Skenario B Pretrain):**
  - Data: 7.839 sampel $\times$ 10 epoch.
  - Waktu eksekusi GPU T4: $\approx 25 - 35$ menit ($\approx 0,5 - 1$ compute unit Colab).
- **Total Estimasi:** $\approx 2 - 3,5$ compute units Colab. Beban ini berada jauh di bawah batas kuota gratis Colab harian ($\approx 10$ compute units) untuk satu akun.

---

## 11. Panduan Pemindahan Data ke Google Drive

Total ukuran berkas yang perlu disalin ke Google Drive:
- **Label Acuan:** `D:\upwind_data\dataset_p3a_label_v1\` (18 berkas patch `.npz` + `manifest.json`, total **74,8 KB**).
- **Kanal Fisik RGB Himawari:** 18 patch pilot dari `D:\upwind_data\dataset_p3a_fisik_v3\` (total **53,47 MB**).
- **SmokeViz Pack (Opsional untuk Skenario B/C):** `D:\smokeviz_pack\` (16 shard `.npz` + `index.json`, total **1.059 MB** / $\approx 1,03\text{ GB}$).
- **Total Keseluruhan:** $\approx 1,11\text{ GB}$ (sangat hemat untuk kuota 15 GB Google Drive).

### Langkah Pengguna:
1. Buat folder `upwind_pilot/data/` di Google Drive (`/MyDrive/upwind_pilot/data/`).
2. Salin folder `dataset_p3a_label_v1` dan berkas 18 patch fisik pilot ke `upwind_pilot/data/`.
3. (Opsional) Salin `smokeviz_pack` ke `upwind_pilot/data/smokeviz_pack/` jika menjalankan Skenario B atau C.
4. Buka notebook `pilot/pilot_colab.ipynb` di Google Colab.
5. Pilih **Runtime > Change runtime type > GPU (T4)**.
6. Pilih **Runtime > Run all**.

---

## 12. Keterbatasan Protokol & Catatan Kejujuran

1. **Cakupan Spasial Terbatas:** Dataset pilot hanya mencakup 3 adegan dari 1 wilayah geografis (Kalimantan Tengah). Tidak ada klaim generalisasi untuk seluruh Indonesia sebelum adegan Riau atau wilayah lain diberi label.
2. **Penggelembungan Tepi Masker:** Uji empiris konvensi Pillow (v2) membuktikan adanya penggelembungan luas poligon sebesar $+5,06\%$ pada skala bujur sangkar hingga $+35,56\%$ pada poligon sempit akibat aturan rasterisasi inklusif tepi. Keterbatasan ini dicatat dan berlaku simetris bagi kedua penganotasi.
3. **Piksel Dingin 14 Sep:** Terdapat 8.035 piksel dingin ($T_{B13} < 265\text{ K}$) pada patch p00 adegan 14 Sep yang tetap dipertahankan sebagai kelas 255/ragu sesuai keputusan pemilik.
4. **Evaluasi Ulang:** Apabila dataset label pilot v2 dibuat di masa mendatang, seluruh protokol evaluasi ini harus dijalankan ulang tanpa mengubah bobot model yang telah dibekukan.
