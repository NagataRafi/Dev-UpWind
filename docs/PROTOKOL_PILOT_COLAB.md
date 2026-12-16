# Protokol Pilot Pelatihan Model di Google Colab (Fase P3b)

> **Status:** Dibekukan SEBELUM Pelatihan (Fase 0) **[Usulan desain]**  
> **Tanggal:** 8 November 2026 (Diamandemen: 9 November 2026)  
> **Target Lingkungan:** Google Colab (1 akun resmi yang ditunjuk pengguna, GPU T4/V100/A100)  
> **Peran:** Arsitek / Model / Evaluasi (laptop-1)  

> **Catatan Amandemen (9 November 2026):**  
> Protokol diamandemen sebelum pelatihan apa pun dijalankan, setelah PR #21 dan PR #22 ter-merge, untuk (a) mengganti bobot ImageNet menjadi `encoder_weights=None`, (b) koreksi statistik domain dengan pemisahan ragu sejati label 255, dan (c) penyaringan tile SmokeViz dengan fraksi piksel nol penuh >50% dari himpunan data pralatih.

---

## 1. Tujuan & Skenario Eksperimen

Protokol ini membekukan metodologi, skenario, metrik, dan parameter pelatihan sebelum pelatihan model dimulai (Fase 1). Tiga skenario dirancang untuk menguji hipotesis transfer learning data satelit:

1. **Skenario A (Pelatihan dari Nol / From Scratch pada Himawari):**
   - Inisialisasi encoder: `encoder_weights=None` (seluruh bobot diinisialisasi acak dari nol tanpa bobot ImageNet).
   - Model dilatih langsung hanya pada patch RGB Himawari pilot Kalteng.
   - Menjadi garis dasar murni (*pure baseline*) untuk mengukur kemampuan belajar representasi asap gambut Indonesia dari nol pada data berlabel terbatas.

2. **Skenario B (Pralatih SmokeViz + Fine-tune Himawari):**
   - Inisialisasi awal pralatih: `encoder_weights=None` (tanpa bobot ImageNet).
   - Model dilatih terlebih dahulu (*pre-training*) pada dataset SmokeViz (GOES ABI True Color), kemudian dilakukan penyesuaian bobot (*fine-tuning*) pada patch Himawari Kalteng.
   - Karena Skenario A dan Skenario B sama-sama berawal dari `encoder_weights=None`, selisih metrik antara A dan B secara murni hanya mengukur efektivitas transfer representasi dari pralatih SmokeViz, bebas dari pengaruh fitur prapelatihan ImageNet.

3. **Skenario C (Zero-Shot Transfer SmokeViz ke Himawari):**
   - Model yang telah dilatih pada SmokeViz (dari bobot acak tanpa ImageNet) diuji langsung pada adegan Himawari tanpa proses *fine-tuning* sama sekali.
   - Ambang probabilitas dipatok tetap pada 0,5 tanpa dilakukan penyetelan (*tuning*) ambang apa pun pada data Himawari.
   - Mengukur keselarasan domain langsung (*domain gap*) antara representasi asap GOES ABI Amerika Utara dan RGB Himawari Indonesia.

---

## 2. Keselarasan Domain & Masukan Citra

Agar perbandingan adil dan terkontrol:
- **Kanal Masukan:** Hanya 3 kanal optik **RGB** untuk ketiga skenario.
- **Ukuran Masukan:** $256 \times 256$ piksel.
- **Resep Normalisasi Masukan & Alasan:**
  1. **Himawari RGB:**
     - Kanal Red: B03 ($0,64\ \mu\text{m}$)
     - Kanal Green: B02 ($0,51\ \mu\text{m}$)
     - Kanal Blue: B01 ($0,47\ \mu\text{m}$)
     - Rumus normalisasi: $\text{clip}\left(\frac{\text{albedo}}{0,75},\ 0,0,\ 1,0\right)^{1,0 / 1,2}$
     - Alasan: Peregangan albedo dengan batas atas tetap 0,75 dan koreksi non-linear gamma 1,2 mengikuti resep resmi *True Color Reproduction* BMKG/JMA untuk meningkatkan kontras visual asap tipis di atas kanopi hutan tropis dan memetakan nilai ke rentang kontinu $[0.0, 1.0]$.
  2. **SmokeViz RGB:**
     - Data masukan berupa array `uint8` 3 kanal $[0, 255]$ hasil komposit kanal GOES ABI True Color.
     - Rumus normalisasi: $\frac{x}{255,0}$
     - Alasan: Memetakan intensitas piksel 8-bit secara linear ke rentang $[0.0, 1.0]$.
  3. **Tanpa Normalisasi ImageNet:**
     - Karena `encoder_weights=None` untuk semua skenario, kedua masukan tidak distandarisasi menggunakan rerata dan varians ImageNet, melainkan langsung berada pada skala fisik/visual $[0.0, 1.0]$.
- **Karakteristik Spasial:**
  - Patch Himawari memiliki grid berjarak $0,01^\circ$ (sekitar $1,1\text{ km}$ pada lintang ekuator).
  - SmokeViz memiliki resolusi nominal $\approx 1\text{ km}$ per piksel. Ukuran piksel keduanya sebanding **[Asumsi]**.

---

## 2b. Catatan Kecocokan Domain (Deskriptif)

Untuk memahami perbedaan domain sebelum pelatihan model, dilakukan analisis statistik kuantitatif pada 1.000 subsampel acak SmokeViz (seed 0) dibandingkan dengan 18 patch pilot Himawari Kalteng (skrip `pilot/statistik_domain.py`):

### 1. Laju Piksel Asap (Smoke Pixel Rate)
- **SmokeViz ($y > 0$):** $44,56\%$ piksel berlabel asap.
- **Himawari Pasti (label $= 1$):** $18,02\%$ ($207.545$ piksel dari $1.152.000$ piksel sah).
- **Himawari Ragu Sejati (label $= 255$):** $15,14\%$ ($174.467$ piksel dari $1.152.000$ piksel sah).
- **Himawari Total (Pasti + Ragu):** $33,16\%$ ($382.012$ piksel dari $1.152.000$ piksel sah).
- *Catatan:* Kepadatan asap pada SmokeViz jauh lebih masif (sering kali memenuhi separuh tile), sedangkan pada Himawari Kalteng proporsi asap terbagi antara $18,02\%$ konsensus pasti dan $15,14\%$ daerah ragu sejati di tepi kabut asap.

### 2. Distribusi Nilai Piksel Kanal & Jarak Wasserstein-1 ($W_1$)

| Kelas | Kanal | Domain | Rerata | Std | p5 | p50 (Median) | p95 | Jarak Wasserstein-1 ($W_1$) |
|---|---|---|---|---|---|---|---|---|
| **Latar** | Red | SmokeViz | 0,1966 | 0,1499 | 0,0000 | 0,1647 | 0,5216 | **0,0459** |
| | | Himawari | 0,2335 | 0,1295 | 0,1000 | 0,1880 | 0,5180 | |
| | Green | SmokeViz | 0,2211 | 0,1514 | 0,0588 | 0,1922 | 0,5529 | **0,0870** |
| | | Himawari | 0,2976 | 0,1203 | 0,1819 | 0,2533 | 0,5646 | |
| | Blue | SmokeViz | 0,1677 | 0,1611 | 0,0000 | 0,1294 | 0,5373 | **0,1747** |
| | | Himawari | 0,3351 | 0,1189 | 0,2184 | 0,2926 | 0,5974 | |
| **Asap** | Red | SmokeViz | 0,2503 | 0,1705 | 0,0588 | 0,2039 | 0,6039 | **0,2190** |
| | | Himawari | 0,4639 | 0,1539 | 0,2211 | 0,4706 | 0,6572 | |
| | Green | SmokeViz | 0,2836 | 0,1735 | 0,0824 | 0,2392 | 0,6471 | **0,2280** |
| | | Himawari | 0,5009 | 0,1236 | 0,2831 | 0,5342 | 0,6396 | |
| | Blue | SmokeViz | 0,2545 | 0,1843 | 0,0000 | 0,2039 | 0,6353 | **0,2804** |
| | | Himawari | 0,5260 | 0,1113 | 0,3233 | 0,5658 | 0,6471 | |

*Temuan Statistik:*
- Latar belakang vegetasi dan daratan kedua satelit memiliki keselarasan tinggi (jarak Wasserstein-1 rendah, khususnya kanal Red $W_1 = 0,0459$).
- Pada area asap, piksel Himawari memiliki intensitas reflektansi yang jauh lebih terang (rerata RGB $\approx 0,46 - 0,53$) dibandingkan SmokeViz (rerata RGB $\approx 0,25 - 0,28$), menghasilkan jarak $W_1 > 0,21$. Perbedaan ini dipengaruhi oleh resep rendering True Color yang berbeda antara GOES ABI dan Himawari AHI.

### 3. Metadata Koordinat & Panel Visualisasi
- **Metadata Temporal SmokeViz:** Terdiri atas satelit GOES-16, GOES-17, dan GOES-18 untuk tahun 2023 dengan rentang hari Julian 3 s.d. 365.
- **Koordinat Geografis:** Metadata per-tile SmokeViz tidak mencatat koordinat lintang/bujur eksplisit (hanya identifier tile, waktu scan UTC, satelit, dan densitas label).
- **Panel Visualisasi Tersimpan:**
  - Panel 8 contoh SmokeViz (RGB + masker merah): `D:\upwind_data\pilot_hasil\domain\panel_smokeviz_8_contoh.png`
  - Panel 3 mosaik Himawari Kalteng (RGB + masker cyan/kuning): `D:\upwind_data\pilot_hasil\domain\panel_himawari_3_mosaik.png`
  - Berkas ringkasan metrik: `D:\upwind_data\pilot_hasil\domain\statistik_domain.json`

### 4. Analisis Piksel Nol Penuh SmokeViz & Keputusan Penyaringan Tile
- **Statistik Nilai Nol Penuh ($R=G=B=0$ pada 7.839 tile):**
  - Tile dengan piksel nol $>50\%$: $160$ tile ($2,04\%$), dengan rerata fraksi asap ($y > 0$) sebesar $60,58\%$.
  - Tile dengan piksel nol $>90\%$: $108$ tile ($1,38\%$), dengan rerata fraksi asap ($y > 0$) sebesar $57,81\%$.
  - Hasil lengkap tersimpan di: `D:\upwind_data\pilot_hasil\domain\statistik_tile_nol.json`.
- **Keputusan Pemilik (Amandemen Pra-Pelatihan, 2026-11-09):**
  Tile SmokeViz dengan fraksi piksel nol penuh $(R=G=B=0) > 50\%$ secara apriori **dikecualikan dari himpunan data pralatih** (sebanyak 160 tile, 2,04%). Piksel nol pada tile lain yang lolos penyaringan ($\le 50\%$) **TIDAK di-masking**.
  Ambang batas $50\%$ adalah ambang tetap yang diputuskan sebelum pelatihan dimulai dan tidak boleh diubah pasca-melihat hasil evaluasi.
  *Alasan Keputusan:* Tile-tile yang didominasi piksel nol penuh tersebut memiliki fraksi label asap rerata $\sim 58 - 61\%$ pada area citra hitam pekat, yang secara jelas menunjukkan ketidakcocokan parah antara label anotasi dan informasi citra. Piksel nol sendiri terbukti tidak terkonsentrasi di tepi pemindaian (laju di margin 16px sebesar $3,18\%$ vs area dalam $3,12\%$).

---

## 3. Pembagian Data & Partisi Pralatih

### A. Pembagian Pralatih SmokeViz (Tanpa Kebocoran Domain)
- **Ukuran Dataset Pralatih Setelah Penyaringan:** Dari $7.839$ sampel awal dikurangi $160$ tile terkecualikan, tersisa **$7.679$ tile** sah.
- Dataset SmokeViz dibagi secara **temporal** berdasarkan hari/tanggal scan UTC (dihitung **setelah** penyaringan 160 tile nol):
  - $80\%$ data awal secara kronologis dialokasikan untuk partisi latih (*train*): **$6.143$ tile**.
  - $20\%$ data akhir secara kronologis dialokasikan untuk partisi validasi (*val*): **$1.536$ tile**.
- **Ketegasan Tanpa Bocor:** Pemilihan model terbaik (*checkpoint*) selama pralatih SmokeViz **hanya dievaluasi pada partisi validasi SmokeViz**, tanpa pernah menyentuh satu pun patch maupun adegan Himawari.
- **Konsistensi Seed:** Pralatih SmokeViz dijalankan pada 3 seed (`0`, `1`, `2`). Bobot model hasil pralatih pada seed $s$ menjadi inisialisasi awal bagi Skenario B pada seed $s$, serta langsung diuji pada Skenario C pada seed $s$.

### B. Pembagian Himawari: Leave-One-Event-Out (LOEO) 3 Lipatan
Untuk mencegah kebocoran informasi (*data leakage*) spasial dan temporal:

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

---

## 13. Status Lisensi Dataset & Pustaka Pihak Ketiga

1. **Status Lisensi Dataset SmokeViz:**
   - Berstatus **"belum terkonfirmasi"**. Repositori resmi GitHub (`reykoki/SmokeViz`) maupun berkas manifes pada bucket publik tidak menyertakan berkas `LICENSE` eksplisit.
   - Anggapan bahwa citra GOES ABI dan produk deteksi HMS NOAA berada di bawah domain publik pemerintah AS (*U.S. Government Public Domain*) ditandai sebagai **[Asumsi]** karena belum diverifikasi melalui pernyataan lisensi tertulis dari tim penyusun SmokeViz.
   - Batasan operasional: Seluruh pemanfaatan data SmokeViz dibatasi secara ketat untuk eksperimen riset internal akademik proyek Upwind; data mentah maupun bobot model hasil latihannya dilarang didistribusikan ulang (*no redistribution*). *[Catatan pembaruan 2026-12-16: pembatasan historis ini telah digantikan oleh lisensi resmi **CC BY 4.0** per `docs/IZIN_SMOKEVIZ.md` dan `THIRD_PARTY_NOTICES.md`; repositori Git tetap tidak menyertakan data mentah karena alasan ukuran.]*
2. **Status Lisensi Pustaka Pihak Ketiga (Terpisah dari Lisensi Data):**
   - `satpy`: Lisensi bergantung pada versi — rilis lama di PyPI bertanda GPLv3+, sedangkan cabang `main` di repositori GitHub bertanda **Apache License 2.0** berdasarkan berkas [LICENSE.txt di github.com/pytroll/satpy](https://github.com/pytroll/satpy/blob/main/LICENSE.txt) (commit `17bf08d` "Switch license file", diverifikasi pemilik proyek pada 2026-11-09) **[Literatur]**.  
     *Catatan Versi Colab:* Kode modul pelatihan pilot Colab Upwind (`pilot/`) tidak mengimpor `satpy` secara langsung (hanya bergantung pada `torch` dan `segmentation_models_pytorch`). Versi satpy yang akan terpasang di Colab atau dirujuk paket Drive jika dipasang via pip tanpa pinning berstatus **belum terverifikasi**.
   - `pyresample`: **LGPL-3.0** (metadata PyPI [pypi.org/project/pyresample/](https://pypi.org/project/pyresample/); belum dibuka dari berkas LICENSE) **[Literatur]**.
   - `segmentation_models_pytorch`: Berlisensi **MIT License** [Literatur](https://github.com/qubvel/segmentation_models.pytorch/blob/master/LICENSE).
   - Tidak ada kode pustaka eksternal di atas yang disalin langsung ke repositori Upwind; instalasi dilakukan secara terisolasi via pengelola paket pip di lingkungan Colab.
