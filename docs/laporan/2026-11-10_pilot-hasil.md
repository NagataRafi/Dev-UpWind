# Laporan Analisis Hasil Pilot Colab Upwind (Fase 2)

Laporan teknis evaluasi hasil eksperimen pilot Google Colab: audit kewarasan (*sanity check*), evaluasi kuantitatif leave-one-event-out (LOEO) pada Skenario (i) dan Skenario (ii), perbandingan terhadap baseline univariat Otsu kanal B01 dan B03 secara seragam serta prediktor konstan, pelaporan deskriptif variabilitas antar-seed dan degenerasi model, verifikasi identik metrik pasca-perbaikan evaluator, serta tanggapan klarifikasi PR #25.

---

- **Peran**: Arsitek / Model / Dokumentasi (laptop-1).
- **Worktree**: `C:\Users\ADMIN\fase2_analisis` (di luar repositori utama `C:\Users\ADMIN\upwind_proj`).
- **Cabang Git**: `laptop1/fase2-analisis-hasil` (dibuat dari `origin/main` commit `0654ea0`).
- **Sumber Data Hasil**: `D:\upwind_data\pilot_hasil\` (`manifests/`, `logs/`, `checkpoints/`, `evaluasi_mosaik.json`).
- **Status Data Masukan**: Dibaca secara hanya-baca (*read-only*), tanpa melatih ulang, tanpa mengubah bobot/ambang/protokol.
- **Lingkungan Pelatihan Nyata**: Google Colab GPU (Tesla T4 15 GB, Driver NVIDIA, PyTorch 2.14.1+cu130, CUDA).

---

## 1. Ringkasan Eksekutif

Eksperimen pilot pelatihan segmentasi asap Upwind pada Google Colab telah diselesaikan secara mandiri oleh pemilik proyek mengikuti protokol deterministik [PR #25](https://github.com/NagataRafi/Dev-UpWind/pull/25). Seluruh artefak luaran (21 manifest run JSON, 1 berkas log eksekusi CSV, 42 checkpoint PyTorch `.pt`, dan berkas ringkasan `evaluasi_mosaik.json`) telah diaudit di direktori `D:\upwind_data\pilot_hasil\`.

### Temuan Kunci:
1. **Verifikasi Integritas dan Kelengkapan**: Seluruh 24 run eksperimen (3 pralatih SmokeViz, 9 Skenario A dari nol, 9 Skenario B fine-tune, dan 3 Skenario C zero-shot) serta 1 run uji asap (*smoke test*) terekam lengkap. Total waktu komputasi GPU terukur adalah **5.932,5 detik (~98,87 menit = 1,65 jam)**.
2. **Kinerja Relatif Model terhadap Pembanding Baseline Otsu**:
   - Model **hanya jelas mengalahkan baseline univariat Otsu pada satu kejadian**: kebakaran masif 14 September 2019 (`asap_2019-09-14`). Pada adegan ini, Skenario B (*fine-tune*) meraih IoU Skenario (i) $0{,}5885 \pm 0{,}0116$ dan Skenario (ii) $0{,}8054 \pm 0{,}0178$, lebih tinggi dibanding baseline Otsu B01 (IoU (i) 0,4802; IoU (ii) 0,6438) serta Skenario A dari nol (IoU (i) $0{,}0916 \pm 0{,}1572$; IoU (ii) $0{,}1276 \pm 0{,}2194$).
   - Pada dua kejadian lainnya (`asap_2019-09-05` dan `terkini_2026-10-23`), **seluruh model U-Net berada di bawah baseline Otsu B01 maupun B03**, serta mendekati level prediktor konstan.
3. **Hasil Negatif & Degenerasi Scratch (Skenario A)**: Melatih U-Net dari nol (*scratch*) hanya dengan 12 patch latih (2 adegan) menunjukkan ketidakstabilan tinggi antar-seed:
   - Pada lipatan uji 5 September 2019, seed 1 dan seed 2 kolaps memprediksi $\ge 99{,}6\%$ mosaik sebagai asap (IoU (i) 0,0286; IoU (ii) 0,0303), identik dengan prediktor konstan "semua 1".
   - Pada lipatan uji 14 September 2019, seed 0 dan seed 1 kolaps ke arah nol (fraksi prediksi $1{,}08\%$ dan $0{,}31\%$; TP = 0 pada seed 1).
4. **Hasil Negatif pada Asap Gambut Tipis dan Domain Shift Himawari-9**:
   - Pada `asap_2019-09-05` (asap gambut tipis, GT positif hanya 2,86% di i dan 3,03% di ii), seluruh varian U-Net (A: IoU(i) 0,0348 / IoU(ii) 0,0378; B: 0,0510 / 0,0576; C: 0,0261 / 0,0278) **kalah dari baseline Otsu B01 (IoU(i) 0,0770 / IoU(ii) 0,0821)**.
   - Pada `terkini_2026-10-23`, seluruh varian U-Net (A: IoU(i) 0,2845 / IoU(ii) 0,3337; B: 0,2406 / 0,2756; C: 0,2628 / 0,3049) **kalah dari baseline Otsu B01 (IoU(i) 0,4082 / IoU(ii) 0,5000)** dan B03 (0,4718 / 0,5447). Model mengalami saturasi prediksi positif (fraksi prediksi $>91\%$).
5. **Degenerasi Zero-Shot (Skenario C)**: Tanpa fine-tuning dan kalibrasi ambang, seed 0 dan seed 2 pada Skenario C mengalami saturasi 100% memprediksi seluruh piksel sebagai asap di ketiga adegan, menghasilkan metrik yang identik dengan prediktor konstan semua 1. Seed 1 tidak kolaps dan meraih IoU(i) 0,4937 / IoU(ii) 0,6758 pada 14 September 2019.
6. **Perbaikan Bug Evaluator dan Evaluasi Ulang Offline**:
   - Teridentifikasi bug pada evaluator mozaik sejak PR #21 di mana `ragu_mask = (lbl_mosaic == 2) | (lbl_mosaic == 3)`, padahal berkas label NPZ menyimpan nilai ragu konsensus sebagai `255`. Akibatnya, pada berkas manifest lama, nilai Skenario (ii) identik dengan Skenario (i).
   - Evaluator diperbaiki pada `pilot/metrik.py` (`ragu_mask = (lbl_mosaic == 255)`). Evaluasi ulang offline pada 21 checkpoint `*_final.pt` dilakukan tanpa melatih ulang model. Hasil evaluasi ulang mengonfirmasi bahwa nilai Skenario (i) **identik 100%** dengan manifest lama (toleransi numerik $10^{-5}$), dan nilai Skenario (ii) baru kini terukur secara independen dengan invarian $IoU_{(ii)} \ge IoU_{(i)}$ terpenuhi di seluruh kasus.

---

## 2. Tahap 1: Pemeriksaan Kewarasan (Sanity Check)

### 2.1 Audit Manifest Run dan Kelengkapan Berkas
Sesuai protokol pengujian leave-one-event-out (LOEO) 3 lipatan $\times$ 3 seed acak (seed 0, 1, 2):
- **Jumlah Run Diharapkan**:
  - Pralatih SmokeViz (Skenario B Pretrain): 3 run (seed 0, 1, 2) $\rightarrow$ 3 pasang checkpoint.
  - Skenario A (Scratch Himawari LOEO): 3 lipatan $\times$ 3 seed = 9 run $\rightarrow$ 9 manifest JSON.
  - Skenario B (Fine-tune Himawari LOEO): 3 lipatan $\times$ 3 seed = 9 run $\rightarrow$ 9 manifest JSON.
  - Skenario C (Zero-shot SmokeViz): 3 seed = 3 run $\rightarrow$ 3 manifest JSON.
  - Uji Asap Colab (*smoke test*): 1 run $\rightarrow$ terekam di log eksekusi.
- **Hasil Audit Kelengkapan**:
  - Ditemukan **21 berkas manifest JSON** lengkap di `manifests/` (9 A, 9 B fine-tune, 3 C zero-shot).
  - Ditemukan **42 berkas checkpoint PyTorch** di `checkpoints/` (21 `*_latest.pt` dan 21 `*_final.pt`).
  - Ditemukan **1 berkas log** `logs/log_eksekusi.csv` memuat 25 baris eksekusi.
  - Ditemukan **1 berkas ringkasan** `evaluasi_mosaik.json` di akar direktori output.
- **Validasi Kunci Metadata Manifest**:
  - `git_commit`: `71cb03f44e13636733ec5926ec38fec649c2ae55` (commit PR #25).
  - `manifest_label_hash`: `d5fa1260d3ea6d335485802592591718b23d143d33d5f5253f478d8b797cdc37` (SHA-256 berkas `manifest_dataset.json` label konsensus pilot).
  - `gpu_type`: `cuda` (Google Compute Engine GPU Tesla T4 15 GB VRAM).
  - `hyperparameters`: Tercatat eksplisit per skenario (`lr: 0.001`, `batch_size: 16`, `epochs: 20`).

### 2.2 Durasi Nyata Terukur dan Kurva Loss
Tabel rekaman durasi dan loss nyata dari `log_eksekusi.csv` dan checkpoint `_latest.pt`:

| Kelompok Eksperimen | Run ID / Lipatan | Durasi Nyata (detik) | Durasi (menit) | Status | Loss Latih Akhir (Ep 20) | Val Loss Akhir (Ep 20) | Catatan Eksekusi |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **Uji Asap** | `smoke_test_run` | 8,91 s | 0,15 m | SUKSES | 0,6745 (Ep 1) | - | 1 epoch uji coba: 2,675 s |
| **Pralatih SmokeViz** | `smokeviz_pretrain_seed0` | 1.748,92 s | 29,15 m | SELESAI | - | 0,6649 | 20 epoch (6.143 patch latih, 1.536 val) |
| **Pralatih SmokeViz** | `smokeviz_pretrain_seed1` | 1.694,00 s | 28,23 m | SELESAI | - | 0,6708 | 20 epoch (6.143 patch latih, 1.536 val) |
| **Pralatih SmokeViz** | `smokeviz_pretrain_seed2` | 1.699,46 s | 28,32 m | SELESAI | - | 0,6049 | 20 epoch (6.143 patch latih, 1.536 val) |
| **Skenario A (Scratch)** | `skenario_a_fold0_seed0` | 84,09 s | 1,40 m | SELESAI | 0,3139 | - | Uji: `asap_2019-09-05` |
| | `skenario_a_fold0_seed1` | 44,91 s | 0,75 m | SELESAI | 0,2460 | - | Uji: `asap_2019-09-05` |
| | `skenario_a_fold0_seed2` | 37,40 s | 0,62 m | SELESAI | 0,3099 | - | Uji: `asap_2019-09-05` |
| | `skenario_a_fold1_seed0` | 43,89 s | 0,73 m | SELESAI | 0,3779 | - | Uji: `asap_2019-09-14` |
| | `skenario_a_fold1_seed1` | 39,46 s | 0,66 m | SELESAI | 0,2878 | - | Uji: `asap_2019-09-14` |
| | `skenario_a_fold1_seed2` | 41,85 s | 0,70 m | SELESAI | 0,3402 | - | Uji: `asap_2019-09-14` |
| | `skenario_a_fold2_seed0` | 46,39 s | 0,77 m | SELESAI | 0,3718 | - | Uji: `terkini_2026-10-23` |
| | `skenario_a_fold2_seed1` | 39,24 s | 0,65 m | SELESAI | 0,2728 | - | Uji: `terkini_2026-10-23` |
| | `skenario_a_fold2_seed2` | 39,95 s | 0,67 m | SELESAI | 0,3541 | - | Uji: `terkini_2026-10-23` |
| **Skenario B (Fine-tune)**| `skenario_b_finetune_fold0_seed0` | 42,26 s | 0,70 m | SELESAI | 0,6590 | - | Uji: `asap_2019-09-05` |
| | `skenario_b_finetune_fold0_seed1` | 40,10 s | 0,67 m | SELESAI | 0,6155 | - | Uji: `asap_2019-09-05` |
| | `skenario_b_finetune_fold0_seed2` | 38,52 s | 0,64 m | SELESAI | 0,6068 | - | Uji: `asap_2019-09-05` |
| | `skenario_b_finetune_fold1_seed0` | 43,45 s | 0,72 m | SELESAI | 0,7267 | - | Uji: `asap_2019-09-14` |
| | `skenario_b_finetune_fold1_seed1` | 40,61 s | 0,68 m | SELESAI | 0,7655 | - | Uji: `asap_2019-09-14` |
| | `skenario_b_finetune_fold1_seed2` | 41,44 s | 0,69 m | SELESAI | 0,7628 | - | Uji: `asap_2019-09-14` |
| | `skenario_b_finetune_fold2_seed0` | 36,05 s | 0,60 m | SELESAI | 0,7786 | - | Uji: `terkini_2026-10-23` |
| | `skenario_b_finetune_fold2_seed1` | 37,38 s | 0,62 m | SELESAI | 0,8165 | - | Uji: `terkini_2026-10-23` |
| | `skenario_b_finetune_fold2_seed2` | 40,43 s | 0,67 m | SELESAI | 0,7405 | - | Uji: `terkini_2026-10-23` |
| **Skenario C (Zero-shot)** | `skenario_c_zeroshot_seed0` | 1,26 s | 0,02 m | SELESAI | - | - | Evaluasi 3 adegan tanpa latih |
| | `skenario_c_zeroshot_seed1` | 1,25 s | 0,02 m | SELESAI | - | - | Evaluasi 3 adegan tanpa latih |
| | `skenario_c_zeroshot_seed2` | 1,29 s | 0,02 m | SELESAI | - | - | Evaluasi 3 adegan tanpa latih |

*Catatan Karakteristik Loss dan Durasi*:
- Seluruh 20 epoch selesai penuh pada setiap run tanpa nilai loss `NaN` atau divergen.
- Rata-rata durasi pralatih SmokeViz per seed: **1.714,13 detik (28,57 menit)**. Total 3 seed = 85,71 menit.
- Rata-rata durasi pelatihan Himawari per run: **46,35 detik** pada Skenario A dan **40,02 detik** pada Skenario B fine-tune.
- Total durasi eksekusi GPU terukur: **5.932,5 detik (98,87 menit = 1,65 jam)**.
- *Keterbatasan Pencatatan Checkpoint*: Checkpoint PyTorch `_latest.pt` hanya menyimpan parameter model, optimizer, dan scalar loss pada epoch terakhir (epoch 20). Riwayat kurva loss per epoch (awal dan tengah) tidak disimpan dalam larik di dalam checkpoint. Selain itu, pada pralatih SmokeViz, perulangan pelatihan hanya menghitung dan mencatat `val_loss`, sedangkan `val_iou` tidak dihitung pada saat pelatihan.

### 2.3 Pemeriksaan Degenerasi dan Fraksi Piksel Prediksi
Pemeriksaan fraksi piksel yang diprediksi positif asap ($\hat{y} \ge 0{,}5$) pada mosaik uji ($286.720$ piksel sah skenario i; $270.562$ piksel di fold 0, $218.193$ di fold 1, dan $250.308$ di fold 2 untuk skenario ii):

| Run ID | Kejadian Uji | GT Positif (%) | Prediksi Positif (%) | TP | FP | FN | IoU Skenario (i) | IoU Skenario (ii) | Status Degenerasi |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| `skenario_a_fold0_seed0` | `2019-09-05` | 2,86% | 45,58% | 6.246 | 124.449 | 1.945 | 0,0471 | 0,0529 | Prediksi positif berlebih |
| `skenario_a_fold0_seed1` | `2019-09-05` | 2,86% | **99,99%** | 8.191 | 278.505 | 0 | 0,0286 | 0,0303 | **Kolaps Konstan Semua 1** |
| `skenario_a_fold0_seed2` | `2019-09-05` | 2,86% | **99,63%** | 8.191 | 277.477 | 0 | 0,0287 | 0,0304 | **Mendekati Konstan Semua 1** |
| `skenario_a_fold1_seed0` | `2019-09-14` | 21,31% | **1,08%** | 112 | 2.972 | 60.989 | 0,0017 | 0,0018 | **Kolaps Menuju Nol** |
| `skenario_a_fold1_seed1` | `2019-09-14` | 21,31% | **0,31%** | 0 | 884 | 61.101 | 0,0000 | 0,0000 | **Kolaps Nol Total (TP = 0)** |
| `skenario_a_fold1_seed2` | `2019-09-14` | 21,31% | 48,78% | 43.120 | 96.751 | 17.981 | 0,2732 | 0,3809 | Belajar parsial |
| `skenario_a_fold2_seed0` | `2026-10-23` | 24,41% | 87,80% | 69.201 | 182.529 | 797 | 0,2740 | 0,3179 | Saturasi FP |
| `skenario_a_fold2_seed1` | `2026-10-23` | 24,41% | 74,43% | 69.998 | 143.400 | 0 | 0,3280 | 0,3945 | Recall 100%, presisi rendah |
| `skenario_a_fold2_seed2` | `2026-10-23` | 24,41% | 97,11% | 69.998 | 208.427 | 0 | 0,2514 | 0,2887 | Mendekati Konstan Semua 1 |
| `skenario_b_finetune_fold0_seed0` | `2019-09-05` | 2,86% | 39,02% | 5.762 | 106.128 | 2.429 | 0,0504 | 0,0568 | Over-predicting parsial |
| `skenario_b_finetune_fold0_seed1` | `2019-09-05` | 2,86% | 46,28% | 5.783 | 126.914 | 2.408 | 0,0428 | 0,0477 | Over-predicting parsial |
| `skenario_b_finetune_fold0_seed2` | `2019-09-05` | 2,86% | 16,25% | 3.092 | 43.502 | 5.099 | 0,0598 | 0,0684 | Lebih selektif |
| `skenario_b_finetune_fold1_seed0` | `2019-09-14` | 21,31% | 31,79% | 55.595 | 35.549 | 5.506 | 0,5752 | 0,7959 | Stabil |
| `skenario_b_finetune_fold1_seed1` | `2019-09-14` | 21,31% | 29,82% | 54.621 | 30.866 | 6.480 | 0,5939 | 0,7945 | Stabil |
| `skenario_b_finetune_fold1_seed2` | `2019-09-14` | 21,31% | 30,18% | 55.152 | 31.371 | 5.949 | 0,5964 | 0,8260 | Stabil |
| `skenario_b_finetune_fold2_seed0` | `2026-10-23` | 24,41% | 96,30% | 67.959 | 208.160 | 2.039 | 0,2443 | 0,2811 | Saturasi FP |
| `skenario_b_finetune_fold2_seed1` | `2026-10-23` | 24,41% | 99,53% | 69.998 | 215.369 | 0 | 0,2453 | 0,2812 | Kolaps Konstan Semua 1 |
| `skenario_b_finetune_fold2_seed2` | `2026-10-23` | 24,41% | 91,88% | 62.810 | 200.638 | 7.188 | 0,2321 | 0,2646 | Saturasi FP |
| `skenario_c_zeroshot_seed0` | Semua Adegan | ~21% | **100,00%** | GT | Valid - GT | 0 | Identik Konstan | Identik Konstan | **Kolaps Konstan Semua 1** |
| `skenario_c_zeroshot_seed1` | `2019-09-14` | 21,31% | 39,48% | 57.608 | 55.576 | 3.493 | 0,4937 | 0,6758 | Generalisasi Tanpa Latih |
| `skenario_c_zeroshot_seed2` | Semua Adegan | ~21% | **100,00%** | GT | Valid - GT | 0 | Identik Konstan | Identik Konstan | **Kolaps Konstan Semua 1** |

### 2.4 Verifikasi Non-Kebocoran (*No-Leakage*) LOEO
1. **Pemisahan Lipatan Temporal/Spasial**: Protokol leave-one-event-out mengeluarkan seluruh 6 patch dari kejadian uji secara ketat dari himpunan latih (model hanya dilatih pada 12 patch dari 2 kejadian lainnya).
2. **Ketiadaan *Test-Set Peeking***: Model dievaluasi menggunakan bobot akhir epoch ke-20 (`_final.pt`). Tidak ada mekanisme *early stopping* atau pemilihan bobot terbaik berdasarkan skor metrik pada lipatan uji.

### 2.5 Verifikasi Evaluasi Ulang Metrik Dua Skenario
- Evaluator `pilot/metrik.py` telah diperbaiki agar `ragu_mask = (lbl_mosaic == 255)`.
- Evaluasi ulang offline pada 21 checkpoint `*_final.pt` menghasilkan verifikasi berikut:
  - **Identik Skenario (i)**: Seluruh metrik Skenario (i) hasil evaluasi ulang identik 100% dengan nilai di berkas manifest lama (`atol=1e-5`).
  - **Invarian Terpenuhi**: Invarian $IoU_{(ii)} \ge IoU_{(i)}$ terpenuhi pada seluruh 27 evaluasi adegan ($100\%$).

---

## 3. Tahap 2: Laporan Hasil Kuantitatif dan Perbandingan Baseline

### 3.1 Konfigurasi Baseline Univariat Otsu dan Rekonsiliasi Nilai

Untuk menjaga konsistensi ilmiah dan menghindari bias pemilihan selektif pasca-hasil (*cherry-picking*), baseline ambang univariat Otsu (Otsu, 1979) ditetapkan mengikuti satu protokol baku yang sama persis dengan laporan resmi histogram kelas ([`docs/laporan/2026-11-07_histogram-kelas.md`](file:///c:/Users/ADMIN/fase2_analisis/docs/laporan/2026-11-07_histogram-kelas.md)):
1. **Pita Spektral**: Dievaluasi secara seragam untuk kanal **B01** (albedo tampak biru, kanal 0 masukan true color Himawari) sebagai baseline optik utama, dan kanal **B03** (albedo tampak merah, kanal 2) sebagai pembanding optik sekunder di seluruh ketiga kejadian. Pemilihan ad-hoc seperti hanya menampilkan kanal B03 pada kejadian 23 Oktober telah **dihapus**.
2. **Metode dan Resolusi Bin**: Diskretisasi 256 bin linier antara nilai minimum dan maksimum data pada himpunan piksel sah (`luar_bingkai == 0`, yaitu 286.720 piksel mozaik $460 \times 640$).
3. **Toleransi Plato**: Menggunakan parameter bawaan `rtol=1e-9, atol=0.0`. Pada seluruh 12 kasus evaluasi (3 adegan $\times$ 4 kanal), plato variansi antar-kelas maksimum bersifat tunggal ($|K_{max}| = 1$), sehingga aturan tie-break titik tengah tidak memengaruhi hasil.
4. **Arah Ambang**: Karena partikel asap meningkatkan hamburan atmosfer pada spektrum tampak dibanding latar belakang daratan/vegetasi tropis, polaritas ditetapkan `prediksi = (albedo >= ambang_otsu)`.
5. **Sumber Perbedaan Angka Lama vs Baru**:
   - Angka lama pada draf awal PR #26 (0,0864; 0,3924; 0,4229) timbul akibat kekeliruan pengutipan oleh agen pembuat draf terdahulu: nilai `0,0864` keliru disalin dari skor IoU poligon ID 2 di laporan kesepakatan anotasi ([`docs/laporan/2026-11-01_kesepakatan-A-vs-B.md`](file:///c:/Users/ADMIN/fase2_analisis/docs/laporan/2026-11-01_kesepakatan-A-vs-B.md)), sedangkan `0,3924` dan `0,4229` tidak memiliki dasar di berkas repositori mana pun.
   - Angka kanonik yang benar dari komputasi deterministik mozaik sah adalah B01 (**0,0770**; **0,4802**; **0,4082**) dan B03 (**0,0498**; **0,3842**; **0,4718**), selaras 100% dengan dokumen histogram kelas.

### 3.2 Tabel Metrik Kuantitatif Per Kejadian

Metrik dihitung pada ambang biner tetap $0{,}5$ di atas mosaik penuh $460 \times 640$. Simpangan baku dihitung dengan konvensi sampel ($ddof=1$, pembagi $n-1 = 2$). Run yang mengalami degenerasi atau kolaps ke prediktor konstan diberi tanda bintang (\*).

#### Tabel 1: Kejadian `asap_2019-09-05` (Fold 0 / Asap Gambut Tipis, GT Positif: 2,86% di i, 3,03% di ii)
| Skenario Pemodelan | IoU Skenario (i) | IoU Skenario (ii) | F1 Skenario (i) | F1 Skenario (ii) | Rincian IoU (i) per Seed | Rincian IoU (ii) per Seed |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Skenario A (Scratch)** | $0{,}0348 \pm 0{,}0107$ | $0{,}0378 \pm 0{,}0130$ | $0{,}0671 \pm 0{,}0198$ | $0{,}0727 \pm 0{,}0240$ | [0,0471, 0,0286*, 0,0287*] | [0,0529, 0,0303*, 0,0304*] |
| **Skenario B (Fine-tune)** | $0{,}0510 \pm 0{,}0085$ | $0{,}0576 \pm 0{,}0104$ | $0{,}0970 \pm 0{,}0154$ | $0{,}1089 \pm 0{,}0185$ | [0,0504, 0,0428, 0,0598] | [0,0568, 0,0477, 0,0684] |
| **Skenario C (Zero-shot)** | $0{,}0261 \pm 0{,}0042$ | $0{,}0278 \pm 0{,}0042$ | $0{,}0509 \pm 0{,}0080$ | $0{,}0541 \pm 0{,}0080$ | [0,0286*, 0,0213, 0,0286*] | [0,0303*, 0,0230, 0,0303*] |
| *Baseline Otsu B01 (Biru)* | **0,0770** | **0,0821** | **0,1430** | **0,1517** | - | - |
| *Baseline Otsu B03 (Merah)*| 0,0498 | 0,0504 | 0,0948 | 0,0960 | - | - |
| *Prediktor Konstan (Semua 1)* | 0,0286 | 0,0303 | 0,0555 | 0,0588 | - | - |
| *Prediktor Konstan (Semua 0)* | 0,0000 | 0,0000 | 0,0000 | 0,0000 | - | - |

*\*Menandakan run kolaps yang identik atau mendekati prediktor konstan semua 1.*

#### Tabel 2: Kejadian `asap_2019-09-14` (Fold 1 / Kebakaran Masif, GT Positif: 21,31% di i, 28,00% di ii)
| Skenario Pemodelan | IoU Skenario (i) | IoU Skenario (ii) | F1 Skenario (i) | F1 Skenario (ii) | Rincian IoU (i) per Seed | Rincian IoU (ii) per Seed |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Skenario A (Scratch)** | $0{,}0916 \pm 0{,}1572$ | $0{,}1276 \pm 0{,}2194$ | $0{,}1442 \pm 0{,}2467$ | $0{,}1851 \pm 0{,}3175$ | [0,0017†, 0,0000†, 0,2732] | [0,0018†, 0,0000†, 0,3809] |
| **Skenario B (Fine-tune)** | **$0{,}5885 \pm 0{,}0116$** | **$0{,}8054 \pm 0{,}0178$** | **$0{,}7409 \pm 0{,}0092$** | **$0{,}8922 \pm 0{,}0109$** | [0,5752, 0,5939, 0,5964] | [0,7959, 0,7945, 0,8260] |
| **Skenario C (Zero-shot)** | $0{,}3066 \pm 0{,}1620$ | $0{,}4120 \pm 0{,}2285$ | $0{,}4546 \pm 0{,}1788$ | $0{,}5605 \pm 0{,}2131$ | [0,2131*, 0,4937, 0,2131*] | [0,2800*, 0,6758, 0,2800*] |
| *Baseline Otsu B01 (Biru)* | 0,4802 | 0,6438 | 0,6488 | 0,7833 | - | - |
| *Baseline Otsu B03 (Merah)*| 0,3842 | 0,4972 | 0,5551 | 0,6642 | - | - |
| *Prediktor Konstan (Semua 1)* | 0,2131 | 0,2800 | 0,3513 | 0,4375 | - | - |
| *Prediktor Konstan (Semua 0)* | 0,0000 | 0,0000 | 0,0000 | 0,0000 | - | - |

*\*Menandakan run kolaps konstan semua 1; †Menandakan run kolaps mendekati/identik nol (TP = 0).*

#### Tabel 3: Kejadian `terkini_2026-10-23` (Fold 2 / Kejadian Terkini Himawari-9, GT Positif: 24,41% di i, 27,96% di ii)
| Skenario Pemodelan | IoU Skenario (i) | IoU Skenario (ii) | F1 Skenario (i) | F1 Skenario (ii) | Rincian IoU (i) per Seed | Rincian IoU (ii) per Seed |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Skenario A (Scratch)** | $0{,}2845 \pm 0{,}0394$ | $0{,}3337 \pm 0{,}0547$ | $0{,}4420 \pm 0{,}0472$ | $0{,}4987 \pm 0{,}0606$ | [0,2740, 0,3280, 0,2514*] | [0,3179, 0,3945, 0,2887*] |
| **Skenario B (Fine-tune)** | $0{,}2406 \pm 0{,}0074$ | $0{,}2756 \pm 0{,}0095$ | $0{,}3878 \pm 0{,}0096$ | $0{,}4321 \pm 0{,}0118$ | [0,2443, 0,2453*, 0,2321] | [0,2811, 0,2812*, 0,2646] |
| **Skenario C (Zero-shot)** | $0{,}2628 \pm 0{,}0324$ | $0{,}3049 \pm 0{,}0437$ | $0{,}4156 \pm 0{,}0401$ | $0{,}4662 \pm 0{,}0504$ | [0,2441*, 0,3003, 0,2441*] | [0,2796*, 0,3553, 0,2796*] |
| *Baseline Otsu B01 (Biru)* | 0,4082 | 0,5000 | 0,5797 | 0,6667 | - | - |
| *Baseline Otsu B03 (Merah)*| **0,4718** | **0,5447** | **0,6411** | **0,7052** | - | - |
| *Prediktor Konstan (Semua 1)* | 0,2441 | 0,2796 | 0,3925 | 0,4371 | - | - |
| *Prediktor Konstan (Semua 0)* | 0,0000 | 0,0000 | 0,0000 | 0,0000 | - | - |

*\*Menandakan run kolaps yang identik atau mendekati prediktor konstan semua 1.*

---

## 4. Analisis Kritis dan Pelaporan Jujur Hasil Negatif

### 4.1 Perilaku Model pada Kejadian Masif (14 September 2019)
Pada adegan 14 September 2019, Skenario B (*fine-tune*) menunjukkan kinerja yang lebih baik dibandingkan Skenario A dan baseline univariat Otsu:
- Skenario B mencapai IoU Skenario (i) $0{,}5885 \pm 0{,}0116$ dan Skenario (ii) $0{,}8054 \pm 0{,}0178$. Nilai ini lebih tinggi daripada baseline Otsu B01 (IoU (i) 0,4802; IoU (ii) 0,6438) maupun Otsu B03 (0,3842; 0,4972).
- Transfer bobot dari pralatih SmokeViz membantu stabilitas pelatihan pada data kecil: ketiga seed pada Skenario B menghasilkan nilai yang konsisten ([0,5752, 0,5939, 0,5964] di Skenario i). Sebaliknya, pada Skenario A dari nol, dua seed mengalami kolaps mendekati/sama dengan nol (seed 0: IoU 0,0017; seed 1: IoU 0,0000 / TP = 0), dan hanya satu seed yang berhasil belajar parsial (seed 2: IoU 0,2732).
- Namun perlu dicatat secara deskriptif bahwa evaluasi ini **hanya berbasis pada 3 kejadian dan 3 seed acak tanpa uji signifikansi statistik formal**.

### 4.2 Kegagalan pada Asap Gambut Tipis (5 September 2019)
Pada kejadian 5 September 2019 di mana sebaran asap gambut tipis dan kelas target hanya mencakup 2,86% (i) atau 3,03% (ii) dari piksel sah:
- **Seluruh varian U-Net berada di bawah baseline Otsu B01 univariat** (IoU(i) 0,0770; IoU(ii) 0,0821).
- Skenario A mengalami kolaps pada seed 1 dan seed 2: model memprediksi $\ge 99{,}6\%$ piksel sebagai asap sehingga IoU yang dihasilkan (0,0286 di i dan 0,0303 di ii) sama persis dengan prediktor konstan naif "semua 1".
- Skenario B sedikit lebih selektif (IoU(i) 0,0510; IoU(ii) 0,0576), namun tetap tidak mampu mengungguli ambang pemisah Otsu B01.
- **[Asumsi]**: Kombinasi fungsi loss BCE + Dice pada dataset dengan ketidakseimbangan kelas ekstrem (97% latar belakang) dan jumlah patch yang sangat sedikit (12 patch latih) menyebabkan gradien optimasi rentan terjebak pada jalan pintas berupa prediksi seragam.
- **[Asumsi]**: Asap kebakaran gambut awal sering kali berada di lapisan batas permukaan bawah dan berbaur dengan kanopi vegetasi, sehingga kontras spektral RGB komposit sangat rendah.

### 4.3 Kegagalan Adaptasi Domain Himawari-9 (23 Oktober 2026)
Pada adegan 23 Oktober 2026, baseline Otsu univariat kanal B01 (0,4082 di i, 0,5000 di ii) dan B03 (0,4718 di i, 0,5447 di ii) mengungguli seluruh varian U-Net:
- Skenario A hanya meraih IoU(i) $0{,}2845$ / IoU(ii) $0{,}3337$, sedangkan Skenario B hanya meraih IoU(i) $0{,}2406$ / IoU(ii) $0{,}2756$.
- Performa Skenario B pada adegan ini berada di sekitar level prediktor konstan "semua 1" (0,2441 di i, 0,2796 di ii) karena model mengalami saturasi false positive tinggi (fraksi prediksi asap mencapai 91%–99%).
- **[Asumsi]**: Citra 2026 berasal dari sensor AHI Himawari-9 yang memiliki tingkat albedo latar belakang daratan lebih cerah dibanding Himawari-8 2019 (median albedo kanal biru latar belakang daratan meningkat dari 0,148 ke 0,243). Karena dilatih dari data 2019, model menginterpretasikan latar daratan yang cerah sebagai asap.
- **[Asumsi]**: Keterbatasan jumlah sampel latih (hanya 12 patch dari 2 adegan) tidak memungkinkan U-Net mempelajari invariansi terhadap variasi kalibrasi antar-sensor.

---

## 5. Pembahasan Keterbatasan Metodologis

1. **Kesenjangan Domain (*Domain Gap*) GOES SmokeViz vs Himawari AHI**:
   - Berdasarkan pengukuran empiris proyek ini melalui skrip `pilot/statistik_domain.py`, jarak Wasserstein-1 ($W_1$) antara distribusi RGB SmokeViz GOES dan Himawari berada pada rentang **0,22 s.d. 0,28** (hasil ukur empiris proyek ini).
   - Perbedaan normalisasi dan komposit warna ini menjelaskan mengapa inferensi zero-shot (Skenario C) pada seed 0 dan seed 2 menghasilkan saturasi prediksi positif pada ambang tetap 0,5.
2. **Keterbatasan Ukuran Sampel Pilot dan Anggaran Gradien**:
   - Evaluasi LOEO ini hanya menggunakan 3 adegan dengan total 18 patch berukuran $256 \times 256$. Pada tiap lipatan uji, model hanya dilatih pada 12 patch latih **[Asumsi]**.
   - Arsitektur konvolusi U-Net dengan jutaan parameter membutuhkan keragaman sampel yang lebih luas untuk menghindari jalan pintas prediksi konstan.
3. **Penyaringan Tile Kosong SmokeViz**:
   - Sebanyak 160 tile SmokeViz (2,04%) yang memiliki piksel nol $(R=G=B=0) > 50\%$ telah dieksklusi menggunakan `pilot/tile_terkecualikan_nol.json` **[Usulan desain]**, menyisakan 6.143 tile latih dan 1.536 tile validasi.
4. **Perlakuan Piksel Ragu (Label 255)**:
   - Pada evaluasi, label 255 dipisahkan secara independen antara Skenario (i) (dihitung sebagai bukan asap) dan Skenario (ii) (dikeluarkan dari pembilang dan penyebut).
   - Pada pelatihan Himawari, fungsi dataset `pilot/dataset.py` memetakan label 255 ke 0 (`scenario="ragu_bukan"`), sementara piksel luar bingkai diberi nilai 255 dan diabaikan oleh fungsi loss (`BCEDiceLoss`).

---

## 6. Detail Teknis Pelatihan dan Evaluasi

Berikut kutipan kode, verifikasi parameter pelatihan, dan klarifikasi teknis:
1. **Perlakuan Label 255 saat Pelatihan Himawari**:
   - Pada `pilot/latih.py` baris 537–539 (Skenario A) dan baris 678–680 (Skenario B fine-tune), pemanggilan dataset menggunakan parameter `scenario="ragu_bukan"`.
   - Pada `pilot/dataset.py` baris 112–117:
     ```python
     target = np.zeros_like(lbl, dtype=np.int64)
     if self.scenario == "ragu_bukan":
         target[lbl == 1] = 1
         target[lb == 1] = 255
     ```
     Larik target diinisialisasi dengan nol, lalu hanya piksel `lbl == 1` yang dijadikan kelas 1. Nilai lainnya (termasuk label 255 ragu konsensus) tetap bernilai 0 (**diperlakukan sebagai bukan asap**). Hanya nilai luar bingkai (`lb == 1`) yang diberi nilai 255 sebagai `ignore_index` untuk fungsi loss `BCEDiceLoss`.
2. **Ukuran Batch, Patch Latih, dan Jumlah Langkah Gradien**:
   - Di konfigurasi `CONFIG` (`pilot/make_notebook.py` baris 136), manifest eksekusi Colab (`manifest_skenario_a_fold*.json`), dan protokol `docs/PROTOKOL_PILOT_COLAB.md`, batch size ditetapkan bernilai **`16`**.
   - Klaim pada draf laporan sebelumnya yang menyebutkan "batch 4" adalah **kesalahan ketik/asumsi agen terdahulu tanpa dasar di manifest atau log eksekusi**.
   - Karena himpunan latih LOEO Himawari per lipatan hanya memuat 12 patch (2 adegan $\times$ 6 patch), maka DataLoader PyTorch dengan batch size 16 hanya menghasilkan **1 batch tunggal per epoch** yang memuat seluruh 12 patch.
   - Karena tiap epoch hanya memproses 1 batch tunggal, pembaruan gradien `optimizer.step()` dipanggil tepat satu kali per epoch. Dalam 20 epoch pelatihan, jumlah langkah pembaruan gradien per run Himawari adalah **tepat 20 langkah gradien** (20 gradient steps), baik untuk Skenario A maupun Skenario B fine-tune.
3. **Hipotesis BatchNorm dan Anggaran Gradien Sangat Kecil**:
   - **[Asumsi]**: Kolaps Skenario A ke prediksi seragam (konstan semua 1 pada fold 0 atau konstan nol pada fold 1) serta disparitas performa antara Skenario B (fine-tune) dan C (zero-shot) diduga kuat terkait dengan anggaran langkah gradien yang sangat kecil (hanya 20 pembaruan bobot).
   - **[Asumsi]**: ResNet18 mengandalkan lapisan normalisasi tumpukan (*batch normalization*, `BatchNorm2d`). Dengan hanya 20 langkah gradien dan 1 batch per langkah, statistik berjalan (*running mean* dan *running variance*) BatchNorm belum tentu stabil mengestimasi distribusi data Himawari. Saat inferensi dijalankan pada mode `.eval()`, ketidakstabilan statistik ini berpotensi menggeser distribusi logit keluaran secara drastis ke arah saturasi positif atau negatif.
4. **Konvensi Simpangan Baku**:
   - Seluruh nilai variansi dalam laporan ini dihitung menggunakan konvensi simpangan baku sampel ($ddof=1$, pembagi $n-1 = 2$):
     $$s = \sqrt{\frac{1}{n-1} \sum_{i=1}^n (x_i - \bar{x})^2}$$
   - Laporan lama menggunakan konvensi simpangan baku populasi ($ddof=0$, pembagi $n=3$, bawaan `np.std`), sehingga angka variansi lama tampak sedikit lebih kecil secara semu (misalnya $\pm 0{,}0095$ vs $\pm 0{,}0116$ pada Skenario B fold 1).

---

## 7. Tanggapan Tertunggak dan Klarifikasi PR #25

1. **Keluaran `git diff origin/main --stat` dan Analisis `pilot/latih.py`**:
   - Keluaran `git diff 47b7455..71cb03f --numstat -- pilot/latih.py` adalah `828 2 pilot/latih.py`.
   - **Tidak ada fungsi lama yang dihapus atau diubah logikanya**: `BCEDiceLoss`, `save_checkpoint`, `load_checkpoint`, dan `generate_run_manifest` dipertahankan utuh. Dua baris yang dimodifikasi hanyalah impor pengetikan `Any` dan pemformatan impor `pilot.metrik`. Penambahan 828 baris adalah fungsi-fungsi modular pendukung eksekusi nyata di Colab.
2. **Sumber Nilai Hash Label Manifest**:
   - String `manifest_label_hash` di seluruh manifest Colab bernilai `d5fa1260d3ea6d335485802592591718b23d143d33d5f5253f478d8b797cdc37`, yaitu hash SHA-256 dari berkas `D:\upwind_data\dataset_p3a_label_v1\manifest_dataset.json`. String lama `'a15e548'` adalah commit hash repositori dan telah diperbaiki sejak PR #25.
3. **Status PR #24 dan PR #25**:
   - PR #24 telah digabungkan (*merged*) ke `origin/main` pada commit `47b7455`.
   - PR #25 telah digabungkan (*merged*) ke `origin/main` pada commit `ddfbb16`.
4. **Penjelasan Kloning `upwind_proj` dan Berkas `.keep`**:
   - Direktori `upwind_proj` sempat tidak terdeteksi runner Windows sehingga dibuat berkas `.keep` sementara untuk memastikan path runner valid, kemudian dilakukan clone resmi bersih dari remote. Data di `D:\upwind_data\` tidak pernah tertimpa.
5. **Pengakuan Penyimpangan Operasional**:
   - Pada putaran awal Fase 2, agen melakukan penelusuran di luar path yang diizinkan dan menyimpulkan secara prematur status eksekusi Colab. Tindakan tersebut telah diakui dan dicatat secara jujur sebagai penyimpangan terhadap aturan kerja Upwind.
6. **Hitungan Pengujian Unit Repositori**:
   - `python -m unittest discover -s eval -p "test_*.py"`: **67 tests OK** (termasuk `test_diagram_proses.py` sebanyak 5 tests).
   - `python -m unittest discover -s pilot -p "test_*.py"`: **10 tests OK**.
   - Total keseluruhan pengujian unit adalah **67 + 10 = 77 tests** (bukan 82, yang sebelumnya timbul akibat penjumlahan ganda pengujian diagram proses).
