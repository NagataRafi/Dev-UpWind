# Protokol Praregistrasi Eksperimen Fase 1b (Eksploratori)

Dokumen praregistrasi resmi rancangan eksperimen eksploratori Fase 1b untuk menyelidiki pengaruh anggaran langkah gradien dan adaptasi statistik *Batch Normalization* pada model segmentasi asap pilot Upwind, evaluasi kinerja pralatih SmokeViz pada split validasi, serta aturan evaluasi anti-kebocoran.

---

- **Status Protokol**: Praregistrasi eksploratori (dibekukan sebelum eksperimen dijalankan).
- **Sifat Eksperimen**: **Eksploratori Diagnostik**. Hasil dari Fase 1b **TIDAK menggantikan hasil pilot resmi** (PR #21–#26) dan **TIDAK boleh disajikan sebagai bukti kinerja akhir sistem Upwind**.
- **Peran Penulis**: Arsitek / Model / QA dan kejujuran (laptop-1).
- **Target Komputasi**: Google Colab GPU (Tesla T4 15 GB VRAM) untuk E1, dan evaluasi inferensi lokal/Colab untuk E0, E2, dan E3.
- **Label Klaim**: **[Usulan desain]**, **[Asumsi]**, **[Literatur]**.

---

## 1. Latar Belakang dan Motivasi Jujur

Evaluasi pilot resmi Upwind ([`docs/laporan/2026-11-10_pilot-hasil.md`](file:///c:/Users/ADMIN/fase1b_persiapan/docs/laporan/2026-11-10_pilot-hasil.md), PR #21–#26) pada arsitektur U-Net ResNet18 masukan komposit RGB tiga adegan Kalimantan Tengah menunjukkan temuan-temuan penting:
1. **Keunggulan Terbatas pada Satu Kejadian**: Model U-Net hanya jelas mengalahkan baseline univariat Otsu B01 pada kejadian kebakaran masif 14 September 2019 melalui Skenario B (*fine-tune* dari pralatih SmokeViz: IoU(i) $0{,}5885 \pm 0{,}0116$ vs Otsu B01 $0{,}4802$).
2. **Kekalahan pada Asap Gambut Tipis dan Citra Cerah Himawari-9**: Pada kejadian 5 September 2019 (asap gambut tipis, GT positif $2{,}86\%$) dan 23 Oktober 2026 (citra Himawari-9 dengan albedo latar daratan lebih cerah), seluruh varian U-Net (A dari nol, B fine-tune, C zero-shot) berada di bawah baseline Otsu B01 (5 Sep: Otsu B01 $0{,}0770$ vs B $0{,}0510$; 23 Okt: Otsu B01 $0{,}4082$ vs B $0{,}2406$).
3. **Keterbatasan Anggaran Latih Himawari pada Pilot**:
   - Protokol pilot menggunakan `batch_size: 16`. Karena data latih *leave-one-event-out* (LOEO) hanya memuat 12 patch (2 adegan $\times$ 6 patch), maka 1 epoch hanya menghasilkan 1 batch tunggal.
   - Akibatnya, dalam 20 epoch pelatihan, model hanya mengalami **tepat 20 langkah pembaruan gradien total** per run Himawari.
4. **Perlakuan Label Ragu saat Pelatihan**: Pelatihan Himawari menggunakan parameter `scenario="ragu_bukan"`, sehingga piksel berlabel 255 (ragu konsensus penganotasi A vs B) **dilatih sebagai bukan asap (target 0)**. Hanya piksel luar bingkai (`lb == 1`) yang diberi nilai 255 dan diabaikan oleh fungsi loss (`BCEDiceLoss`).
5. **Degenerasi Ekstrem Antar-Seed**:
   - Pada Skenario A (dari nol), model mengalami ketidakstabilan tinggi: pada fold 0 seed 1 & 2 kolaps memprediksi $\ge 99{,}6\%$ mosaik sebagai asap (identik dengan prediktor konstan semua 1), sedangkan pada fold 1 seed 0 & 1 kolaps ke arah nol (TP = 0 pada seed 1).
   - Pada Skenario C (zero-shot transfer dari SmokeViz tanpa fine-tuning), seed 0 dan seed 2 mengalami saturasi 100% memprediksi seluruh piksel sebagai asap di ketiga adegan.
6. **Hipotesis Diagnostik [Asumsi]**:
   - **[Asumsi]**: Anggaran 20 langkah pembaruan gradien terlalu kecil bagi model konvolusi dalam (U-Net ResNet18) untuk mempelajari representasi fitur dan menyesuaikan skala bobot.
   - **[Asumsi]**: Lapisan normalisasi tumpukan (*batch normalization*, `BatchNorm2d`) pada arsitektur ResNet18 mengandalkan statistik berjalan (*running mean* dan *running variance*). Pada transfer zero-shot (C), statistik BN masih membawa distribusi sensor GOES ABI dari SmokeViz sehingga aktivasi logit bergeser dan mengalami saturasi pada citra Himawari. Pada Skenario A, 20 langkah gradien belum mencukupi untuk menstabilkan estimasi momen BN.

Fase 1b dirancang sebagai investigasi diagnostik terkontrol untuk menguji apakah hipotesis-hipotesis tersebut konsisten dengan bukti terukur.

---

## 2. Pertanyaan Riset Deskriptif

Eksperimen Fase 1b difokuskan untuk menjawab tiga pertanyaan deskriptif secara jujur tanpa menetapkan ambang numerik keberhasilan apriori dan tanpa klaim signifikansi statistik:

- **Q1 (Pengaruh Anggaran Langkah Gradien)**:
  Apakah meningkatkan anggaran langkah gradien Himawari dari 20 langkah menjadi 100 langkah dan 300 langkah gradien (ekuivalen 100 dan 300 epoch pada batch size 16) mengubah perilaku konvergensi, fraksi prediksi, stabilitas antar-seed, serta nilai IoU/Dice pada Skenario A (dari nol) dan Skenario B (*fine-tune*)?
- **Q2 (Peran Statistik BatchNorm pada Kesenjangan B vs C)**:
  Apakah memperbarui statistik berjalan BatchNorm (`running_mean` dan `running_var`) menggunakan citra Himawari tanpa label—tanpa mengubah satupun bobot atau bias konvolusi—mampu mengurangi saturasi logit dan menjelaskan perbedaan performa antara Skenario B (fine-tune) dan Skenario C (zero-shot)?
- **Q3 (Kinerja Pralatih pada Data Asli SmokeViz)**:
  Berapa kinerja kuantitatif model pralatih SmokeViz (3 seed) saat dievaluasi pada himpunan validasi SmokeViz resmi (1.536 patch) menggunakan metrik standar segmentasi (IoU, Dice/F1, dan loss validasi)? *(Pada pilot resmi, metrik IoU/Dice validasi SmokeViz belum pernah dihitung).*

---

## 3. Protokol Anti-Kebocoran (*No-Leakage*) dan Standar Evaluasi

Untuk mencegah bias optimistik, seluruh pengujian Fase 1b wajib mematuhi batasan berikut:
1. **Pelaporan Seluruh Konfigurasi**: Seluruh tingkatan anggaran (100 dan 300 langkah) dan seluruh seed (seed 0, 1, 2) wajib dilaporkan secara lengkap pada tabel hasil. Dilarang memilih konfigurasi atau checkpoint terbaik (*no cherry-picking*).
2. **Evaluasi Hanya pada Langkah Akhir**: Evaluasi kuantitatif hanya dilakukan pada model langkah terakhir (`_final.pt`). Tidak diperkenankan memilih model berdasarkan skor terbaik pada adegan uji (*no test-set peeking*).
3. **Evaluator Baku Identik dengan Pilot**:
   - Menggunakan modul evaluator mozaik pasca-koreksi [`pilot/metrik.py`](file:///c:/Users/ADMIN/fase1b_persiapan/pilot/metrik.py) (di mana piksel ragu sejati bernilai 255).
   - Ambang biner tetap: **$\tau = 0{,}5$** tanpa kalibrasi pasca-hasil.
   - Evaluasi dihitung di atas mozaik penuh **$460 \times 640$** bebas tumpang tindih.
   - Wajib menyajikan dua skenario evaluasi:
     - **Skenario (i)**: Piksel ragu (255) diperlakukan sebagai bukan asap.
     - **Skenario (ii)**: Piksel ragu (255) dikeluarkan dari pembilang dan penyebut evaluasi.
   - Piksel luar bingkai (`luar_bingkai == 1`) dikeluarkan dari evaluasi pada kedua skenario.
4. **Baseline Pembanding Seragam**:
   - Pembanding univariat tetap: **Otsu B01** (albedo biru) dan **Otsu B03** (albedo merah) yang dihitung pada 256 bin linier seluruh piksel sah, polaritas `val >= t_otsu`.
   - Pembanding prediktor konstan: konstan semua 1 dan konstan semua 0.

---

## 4. Rincian Empat Paket Eksperimen (E0, E1, E2, E3)

### 4.1 Eksperimen E0: Evaluasi Validasi SmokeViz (Inferensi)
- **Tujuan**: Menjawab Q3 dengan mengukur secara kuantitatif keterpelajaran representasi asap pada dataset sumber SmokeViz.
- **Masukan**:
  - Tiga berkas checkpoint pralatih final pilot: `smokeviz_pretrain_seed0_final.pt`, `smokeviz_pretrain_seed1_final.pt`, `smokeviz_pretrain_seed2_final.pt`.
  - Himpunan validasi SmokeViz resmi: 1.536 pasangan citra-masker (split temporal 20% pasca-eksklusi apriori 160 tile kosong via [`pilot/tile_terkecualikan_nol.json`](file:///c:/Users/ADMIN/fase1b_persiapan/pilot/tile_terkecualikan_nol.json)).
- **Metode**: Inferensi tanpa gradien (`torch.no_grad()`), `model.eval()`, ambang $0{,}5$.
- **Keluaran**: Nilai loss evaluasi (`BCEDiceLoss`), IoU, dan Dice/F1 untuk tiap seed [seed 0, 1, 2], serta rata-rata $\pm$ simpangan baku sampel ($ddof=1$).

### 4.2 Eksperimen E1: Pelatihan Himawari Berbasis Langkah Gradien (Google Colab GPU)
- **Tujuan**: Menjawab Q1 dengan mengamati dampak penambahan anggaran optimasi gradien.
- **Desain Eksperimen**:
  - Dua Skenario:
    - **Skenario A (Scratch)**: Bobot diinisialisasi acak (`encoder_weights=None`).
    - **Skenario B (Fine-tune)**: Bobot diinisialisasi dari checkpoint pralatih SmokeViz dengan seed yang bersesuaian (`smokeviz_pretrain_seed{s}_final.pt`).
  - Dua Anggaran Langkah Gradien:
    - **100 langkah gradien** (ekuivalen 100 epoch dengan 1 batch 12 patch).
    - **300 langkah gradien** (ekuivalen 300 epoch dengan 1 batch 12 patch).
  - Skema Validasi: *Leave-one-event-out* (LOEO) 3 lipatan $\times$ 3 seed acak [0, 1, 2] = 9 run per skenario per anggaran.
  - **Total Run Baru E1**: 2 skenario $\times$ 2 anggaran $\times$ 9 run = **36 run pelatihan**.
  - **Titik Rujukan 20 Langkah**: Menggunakan hasil pilot resmi yang sudah tersimpan di `D:\upwind_data\pilot_hasil\` tanpa dilatih ulang.
- **Konstansi Hiperparameter (Sama Persis dengan Pilot)**:
  - Arsitektur: U-Net ResNet18 (`segmentation_models_pytorch`), `in_channels=3`, `classes=1`.
  - Optimizer: Adam (`weight_decay=1e-4`).
  - Learning Rate: `lr = 1e-3` untuk Skenario A; `lr = 1e-4` untuk Skenario B fine-tune.
  - Ukuran Batch: `batch_size = 16` (menghasilkan 1 batch/epoch untuk 12 patch).
  - Fungsi Loss: `BCEDiceLoss` dengan `ignore_index = 255`.
  - Penanganan Label: `scenario = "ragu_bukan"` (ragu dipetakan ke 0, luar bingkai ke 255).
  - Augmentasi: Pembalikan acak horizontal dan vertikal ($p=0{,}5$).
- **Pencatatan Baru**: Riwayat loss latih per langkah dicatat ke berkas CSV (`log_loss_epoch_<run_id>.csv`) untuk mengatasi keterbatasan pilot yang tidak menyimpan riwayat loss.
- **Dukungan Resume/Skip**: Sistem wajib melewati (*skip*) run yang manifest dan checkpoint finalnya telah ada di direktori luaran, sehingga aman dijalankan bertahap pada Google Colab.

### 4.3 Eksperimen E2: Rekalibrasi Statistik BatchNorm (Inferensi Diagnostik)
- **Tujuan**: Menjawab Q2 dengan menguji apakah pembaruan parameter statistik non-latih (`running_mean` dan `running_var`) pada model pralatih SmokeViz tanpa mengubah bobot konvolusi dapat mengurangi saturasi inferensi pada citra Himawari.
- **Prosedur Rekalibrasi**:
  1. Muat checkpoint pralatih SmokeViz `smokeviz_pretrain_seed{s}_final.pt`.
  2. Bekukan seluruh parameter terbobot: `requires_grad = False` pada seluruh modul.
  3. Reset statistik BatchNorm: `m.reset_running_stats()` dan set `m.momentum = None` (menghitung rata-rata kumulatif sejati dari seluruh data kalibrasi).
  4. Jalankan forward pass dalam mode `model.train()` di bawah konteks `torch.no_grad()` menggunakan data patch kalibrasi TANPA label.
  5. Kembalikan model ke mode `model.eval()`.
  6. Verifikasi matematis bahwa seluruh parameter terbobot (`weight` dan `bias`) 100% tidak berubah dibanding sebelum rekalibrasi.
- **Dua Varian Kalibrasi**:
  - **E2a (Zero-shot Teradaptasi Domain)**: Kalibrasi menggunakan 12 patch tanpa label dari **2 adegan latih** pada lipatan tersebut. Evaluasi dilakukan pada adegan uji LOEO. Varian ini mematuhi pemisahan data temporal ketat.
  - **E2b (Transduktif)**: Kalibrasi menggunakan 6 patch tanpa label dari **adegan uji itu sendiri**. Evaluasi pada adegan uji.
    - *Aturan Pelaporan*: Wajib diberi tanda bintang dan dilabeli secara eksplisit: **"Transduktif, bukan zero-shot murni"**, serta disajikan pada kolom terpisah.

### 4.4 Eksperimen E3: Pertukaran Buffer BatchNorm (Inferensi Diagnostik)
- **Tujuan**: Menguji arah sebaliknya dari Q2: apakah kinerja tinggi Skenario B (fine-tune) runtuh jika statistik BatchNorm-nya dipaksa menggunakan statistik sensor GOES dari SmokeViz.
- **Prosedur**:
  1. Muat model Skenario B fine-tune final pilot (`skenario_b_finetune_fold{f}_seed{s}_final.pt`).
  2. Muat model pralatih SmokeViz seed yang sama (`smokeviz_pretrain_seed{s}_final.pt`).
  3. Salin seluruh buffer BatchNorm (`running_mean`, `running_var`, `num_batches_tracked`) dari model pralatih ke model fine-tune. Seluruh bobot dan bias konvolusi maupun BN dari model fine-tune dipertahankan 100% utuh.
  4. Jalankan evaluasi mozaik adegan uji dalam mode `model.eval()`, ambang $0{,}5$.

---

## 5. Ringkasan Perubahan terhadap Protokol Pilot

Berikut adalah tabel komparatif eksplisit antara protokol pilot resmi (PR #21) dan protokol Fase 1b:

| Aspek Metodologis | Protokol Pilot Resmi (PR #21) | Protokol Fase 1b Eksploratori |
| :--- | :--- | :--- |
| **Status Klaim** | Bukti pilot resmi Upwind | Eksploratori diagnostik (tidak menggantikan pilot) |
| **Arsitektur Model** | U-Net ResNet18 (`encoder_weights=None`) | Identik (U-Net ResNet18 `encoder_weights=None`) |
| **Masukan Kanal** | RGB 3-kanal (B04, B03, B01) | Identik (RGB 3-kanal B04, B03, B01) |
| **Batch Size & Augmentasi** | Batch 16, Flip H/V acak | Identik (Batch 16, Flip H/V acak) |
| **Fungsi Loss & Label** | BCEDiceLoss, ragu dipetakan ke 0 | Identik (BCEDiceLoss, ragu dipetakan ke 0) |
| **Anggaran Gradien Himawari**| 20 langkah gradien (20 epoch) | **100 langkah dan 300 langkah gradien** (E1) |
| **Pencatatan Riwayat Loss** | Hanya loss akhir epoch 20 | **Loss latih dicatat per epoch ke CSV** |
| **Evaluasi Validasi SmokeViz** | Tidak dihitung (hanya val_loss) | **Dihitung penuh (Loss, IoU, Dice)** (E0) |
| **Uji Statistik BatchNorm** | Tidak dilakukan | **Rekalibrasi (E2a, E2b) & Pertukaran Buffer (E3)** |
| **Metrik & Mozaik Uji** | Mozaik 460x640, ambang 0,5, dua skenario | Identik ([`pilot/metrik.py`](file:///c:/Users/ADMIN/fase1b_persiapan/pilot/metrik.py) pasca-koreksi) |
| **Baseline Pembanding** | Otsu B01, Otsu B03, Prediktor Konstan | Identik (Otsu B01, B03, Konstan 1, Konstan 0) |

---

## 6. Batasan Ilmiah dan Larangan Klaim

1. **Larangan Klaim Kausalitas Absolut**:
   - Hasil pengujian E2 dan E3 hanya boleh dinyatakan sebagai **"konsisten dengan hipotesis peran BatchNorm"** atau **"tidak konsisten dengan hipotesis peran BatchNorm"**, dan wajib diberi label **`[Asumsi]`**. Tidak diperkenankan mengklaim bahwa peran BatchNorm "terbukti secara definitif".
2. **Keterbatasan Ukuran Sampel Pilot**:
   - Pelatihan tetap menggunakan 3 adegan pilot Kalimantan Tengah (12 patch latih per lipatan). Keterbatasan variasi lanskap dan tutupan lahan tetap berlaku.
3. **Piksel Ragu Konsensus Tetap Negatif pada Pelatihan**:
   - Eksperimen E1 mempertahankan perlakuan label ragu sebagai 0 agar penambahan anggaran langkah gradien menjadi satu-satunya variabel yang diuji (*controlled experiment*).
4. **Pemisahan Tegas dari Laporan Akhir**:
   - Temuan Fase 1b disajikan pada bab terpisah ("Catatan Diagnostik Eksploratori") dan tidak boleh dirujuk sebagai angka klaim keandalan sistem Upwind di lapangan.

---

## 7. Estimasi Waktu Komputasi dan Kebutuhan Sumber Daya

- **Eksperimen E0, E2a, E2b, E3 (Inferensi)**:
  - Estimasi: **[Asumsi: belum diukur]** $\approx 5$ menit pada GPU T4 (atau $\approx 15$ menit pada CPU lokal).
- **Eksperimen E1 (36 Run Pelatihan Colab GPU Tesla T4)**:
  - Pada pilot resmi, 1 epoch (1 langkah gradien) pada batch size 16 membutuhkan waktu terukur rata-rata $\approx 2{,}0$ detik.
  - Untuk 100 langkah: $100 \times 2{,}0\text{ s} \approx 200\text{ detik (3,3 menit)}$ per run. 18 run = $\approx 60\text{ menit}$.
  - Untuk 300 langkah: $300 \times 2{,}0\text{ s} \approx 600\text{ detik (10 menit)}$ per run. 18 run = $\approx 180\text{ menit}$.
  - Total estimasi waktu GPU E1: **[Asumsi: belum diukur]** $\approx 4\text{ jam}$ komputasi.
  - *Catatan*: Angka estimasi di atas bersifat apriori dan akan diperbarui menggunakan angka nyata terukur dari sel uji asap (*smoke test*) pada notebook Fase 1b.

---

## 8. Addendum E4: Uji Reproduksi 20 Langkah Gradien (Praregistrasi Sebelum Eksekusi)

Addendum ini disusun dan dibekukan **SEBELUM** data eksekusi eksperimen E4 dijalankan pada Google Colab.

### 8.1 Latar Belakang dan Rasionalisasi
Pada evaluasi pilot resmi Upwind ([`docs/laporan/2026-11-10_pilot-hasil.md`](file:///c:/Users/ADMIN/fase1b_e4/docs/laporan/2026-11-10_pilot-hasil.md)), Skenario B (*fine-tune* 20 langkah via `jalankan_finetune_b` di `pilot/latih.py`) pada Fold 1 (14 September 2019) menghasilkan rata-rata IoU(i) sebesar $0{,}5885 \pm 0{,}0116$ (per seed: seed 0 = 0,5752; seed 1 = 0,5939; seed 2 = 0,5964). Sementara itu, pada eksperimen Fase 1b E1 (`latih_himawari_langkah` di `pilot/fase1b.py`) dengan anggaran langkah yang dinaikkan menjadi 100 dan 300 langkah gradien, Skenario B Fold 1 menghasilkan rata-rata IoU(i) masing-masing sebesar $0{,}0956$ (100 langkah: seed 0 = 0,1030; seed 1 = 0,1689; seed 2 = 0,0149) dan $0{,}0961$ (300 langkah: seed 0 = 0,0686; seed 1 = 0,0938; seed 2 = 0,1259).

Hingga saat ini, belum ada data empiris yang memisahkan apakah penurunan tajam metrik ini murni merupakan efek dari penambahan jumlah langkah gradien (*over-optimization* / peluruhan representasi fitur transfer) ataukah disebabkan oleh perbedaan laten pada jalur kode pelatihan dan/atau perbedaan versi lingkungan eksekusi. Oleh karena itu, Eksperimen E4 dirancang untuk mereproduksi pelatihan 20 langkah menggunakan fungsi `latih_himawari_langkah` dari modul Fase 1b.

### 8.2 Desain dan Parameter Eksperimen E4
- **Fungsi Eksekusi**: `latih_himawari_langkah` (`pilot/fase1b.py`).
- **Target Langkah**: `target_steps = 20` (ekuivalen 20 epoch pada batch size 16 untuk 12 patch latih per lipatan LOEO).
- **Cakupan Skenario**:
  - **Skenario A (Scratch)**: Inisialisasi bobot acak (`encoder_weights=None`), learning rate $10^{-3}$, 3 fold $\times$ 3 seed = 9 run.
  - **Skenario B (Fine-tune)**: Inisialisasi dari bobot pralatih SmokeViz (`smokeviz_pretrain_seed{s}_final.pt`), learning rate $10^{-4}$, 3 fold $\times$ 3 seed = 9 run.
- **Total Run**: 18 run baru (tanpa seleksi).
- **Pola Run ID**: `skenario_{a|b}_steps20_fold{f}_seed{s}`.
- **Konfigurasi Hiperparameter (`CONFIG`)**: Identik penuh dengan E1 (batch size 16, optimizer Adam, loss `BCEDiceLoss(ignore_index=255)`, augmentasi acak flip horizontal/vertikal dan rotasi 90 derajat, threshold evaluasi 0,5, skenario label `ragu_bukan`).
- **Mekanisme Ketahanan**: Mendukung resume otomatis dari checkpoint perantara `_latest.pt` dan melewati (*skip*) run yang telah selesai secara atomik.
- **Pencatatan Lingkungan**: Menyimpan metadata versi pustaka dan perangkat keras (`torch.__version__`, versi `segmentation_models_pytorch`, nama GPU) ke berkas `hasil_e4_lingkungan.json` langsung dari dalam sel eksekusi.

### 8.3 Ketetapan Praregistrasi Sebelum Pengambilan Data
Sesuai prinsip praregistrasi integritas, seluruh kriteria analisis berikut ditetapkan secara apriori sebelum eksekusi E4:

1. **Titik Rujukan Pembanding (Baseline Pilot)**:
   Pembanding utama adalah hasil pilot per seed resmi (Skenario A dan B, 20 langkah) yang tersimpan di `D:\upwind_data\pilot_hasil\manifests\` dan dirangkum pada `evaluasi_mosaik.json`. Setiap run E4 dibandingkan langsung terhadap run pilot dengan skenario, fold, dan seed acak yang identik ($N=18$ perbandingan berpasangan).

2. **Kriteria Deskriptif Toleransi Reproduksi [Usulan]**:
   - Dihitung per run sebagai nilai mutlak selisih metrik IoU skenario (i):
     $$\Delta \text{IoU(i)} = \left| \text{IoU(i)}_{\text{E4}} - \text{IoU(i)}_{\text{Pilot}} \right|$$
   - Satu run dikategorikan:
     - **"Dalam toleransi"**: bila $\Delta \text{IoU(i)} \le 0{,}05$.
     - **"Di luar toleransi"**: bila $\Delta \text{IoU(i)} > 0{,}05$.
   - Ambang toleransi $0{,}05$ ini berstatus **`[Usulan desain]`** pragmatis untuk membedakan variabilitas numerik wajar dari perbedaan perilaku esensial.
   - **Tanpa klaim signifikansi statistik**: Evaluasi disajikan secara murni deskriptif per run dan tabel ringkasan tanpa uji signifikansi p-value.

3. **Skenario Hasil yang Dipraregistrasi**:
   - **Skenario Hasil 1 (Konsisten dengan Efek Langkah)**:
     Bila mayoritas run Skenario B Fold 1 (minimal 2 dari 3 seed) berada **"dalam toleransi"** ($\Delta \text{IoU(i)} \le 0{,}05$), maka penurunan performa pada 100 dan 300 langkah di Fase 1b disimpulkan secara deskriptif sebagai konsekuensi dari penambahan jumlah langkah gradien (efek anggaran latih). Mekanisme penyebab (misalnya peluruhan fitur transfer, ketidakstabilan statistik berjalan BatchNorm, atau over-fitting) tetap berstatus **`[Asumsi]`**.
   - **Skenario Hasil 2 (Indikasi Perbedaan Jalur Kode / Lingkungan)**:
     Bila mayoritas run Skenario B Fold 1 berada **"di luar toleransi"** ($\Delta \text{IoU(i)} > 0{,}05$), maka penurunan performa disimpulkan bukan disebabkan semata-mata oleh jumlah langkah gradien, melainkan berpotensi dipengaruhi oleh perbedaan implementasi jalur kode atau disparitas lingkungan eksekusi Colab (mis. versi PyTorch, pustaka pendukung, atau perangkat keras). Penyelidikan lanjutan wajib dipandu oleh tabel perbandingan kode statis (Bagian 1).

4. **Kewajiban Pelaporan Penuh (*No Cherry-Picking*)**:
   Seluruh 18 run E4 (Skenario A dan B di 3 lipatan dan 3 seed) wajib dilaporkan secara utuh tanpa seleksi atau penghilangan run.

5. **Status Eksploratori**:
   Eksperimen E4 berstatus **eksploratori diagnostik**; E4 tidak menggantikan hasil pilot resmi Upwind dan tidak menggantikan eksperimen E1 Fase 1b.

