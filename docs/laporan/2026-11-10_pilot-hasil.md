# Laporan Analisis Hasil Pilot Colab Upwind (Fase 2)

Laporan teknis komprehensif audit kewarasan (*sanity check*), evaluasi kuantitatif leave-one-event-out (LOEO), perbandingan baseline univariat Otsu dan prediktor konstan, analisis domain gap transfer SmokeViz ke Himawari, pelaporan jujur hasil negatif dan degenerasi model, serta tanggapan tertunggak klarifikasi PR #25.

---

- **Peran**: Arsitek / Model / Dokumentasi (laptop-1).
- **Worktree**: `C:\Users\ADMIN\fase2_analisis` (di luar repositori utama `C:\Users\ADMIN\upwind_proj`).
- **Cabang Git**: `laptop1/fase2-analisis-hasil` (dibuat dari `origin/main` commit `0654ea0`).
- **Sumber Data Hasil**: `D:\upwind_data\pilot_hasil\` (`manifests/`, `logs/`, `checkpoints/`, `evaluasi_mosaik.json`).
- **Status Data Masukan**: Dibaca secara hanya-baca (*read-only*), tanpa melatih ulang, tanpa mengubah bobot/ambang/protokol.
- **Lingkungan Pelatihan Nyata**: Google Colab GPU (Tesla T4 15 GB, Driver NVIDIA, PyTorch dengan akselerasi CUDA).

---

## 1. Ringkasan Eksekutif

Eksperimen pilot pelatihan segmentasi asap Upwind pada Google Colab telah diselesaikan secara mandiri oleh pemilik proyek mengikuti protokol deterministik [PR #25](https://github.com/NagataRafi/Dev-UpWind/pull/25). Seluruh artefak luaran (21 manifest run JSON, 1 berkas log eksekusi CSV, 21 checkpoint model PyTorch `.pt`, dan berkas ringkasan `evaluasi_mosaik.json`) telah diaudit secara menyeluruh di direktori `D:\upwind_data\pilot_hasil\`.

### Temuan Kunci:
1. **Verifikasi Integritas dan Kelengkapan**: Seluruh 24 run eksperimen (3 pralatih SmokeViz, 9 Skenario A dari nol, 9 Skenario B fine-tune, dan 3 Skenario C zero-shot) serta 1 run uji asap (*smoke test*) terekam 100% lengkap. Total waktu GPU terukur adalah **5.932,5 detik (~98,87 menit = 1,65 jam)**, membuktikan bahwa estimasi awal 1,5–2 jam **[Asumsi]** sangat akurat terhadap kenyataan terukur.
2. **Kemenangan Signifikan Pralatih SmokeViz pada Kebakaran Masif**: Pada kejadian asap pekat 14 September 2019 (`asap_2019-09-14`), Skenario B (*fine-tune*) mencapai IoU **0,5885 ± 0,0095** (Dice/F1 **0,7409 ± 0,0075**), menang telak atas baseline Otsu (IoU 0,3924) dan Skenario A dari nol (IoU 0,0916). Pralatih SmokeViz terbukti menyelamatkan model dari kolaps seed.
3. **Hasil Negatif & Degenerasi Scratch (Skenario A)**: Melatih U-Net dari nol (*scratch*) hanya dengan 12 patch latih (2 adegan) menunjukkan ketidakstabilan ekstrem antar-seed:
   - Pada lipatan uji 5 September 2019, model kolaps memprediksi 99,9% mosaik sebagai asap (IoU 0,0286).
   - Pada lipatan uji 14 September 2019, 2 dari 3 seed kolaps ke arah nol (IoU 0,0017 dan 0,0000; gagal mendeteksi asap sama sekali).
4. **Hasil Negatif pada Asap Gambut Tipis dan Domain Shift Himawari-9**:
   - Pada `asap_2019-09-05` (asap tipis gambut, GT hanya 2,86%), seluruh varian U-Net (A: 0,0348, B: 0,0510, C: 0,0261) **kalah dari baseline univariat Otsu (0,0864)**.
   - Pada `terkini_2026-10-23`, seluruh model U-Net (A: 0,2845, B: 0,2406, C: 0,2628) **kalah dari baseline Otsu (0,4229)** akibat peningkatan kecerahan latar belakang instrumen AHI Himawari-9 yang memicu saturasi false positive.
5. **Degenerasi Zero-Shot (Skenario C)**: Tanpa fine-tuning dan kalibrasi ambang, 2 dari 3 seed pada Skenario C mengalami saturasi 100% memprediksi seluruh piksel sebagai asap akibat pergeseran domain GOES-Himawari. Namun seed 1 membuktikan representasi visual SmokeViz memiliki transferabilitas tinggi dengan meraih IoU 0,4937 pada 14 September tanpa melihat satu pun label Himawari.
6. **Catatan Kode Evaluasi Mosaik Dua Skenario**: Nilai evaluasi Skenario (i) dan Skenario (ii) pada berkas manifest tercatat identik. Audit kode menemukan bahwa `evaluasi_mosaik_dua_skenario` pada `pilot/metrik.py` mendeteksi piksel ragu dengan ekspresi `(lbl_mosaic == 2) | (lbl_mosaic == 3)`, sedangkan berkas label NPZ menyimpan piksel ragu sebagai nilai `255`. Akibatnya, `ragu_mask` kosong dan Skenario (ii) dihitung pada himpunan piksel yang sama persis dengan Skenario (i).

---

## 2. Tahap 1: Pemeriksaan Kewarasan (Sanity Check)

### 2.1 Audit Manifest Run dan Kelengkapan Berkas
Sesuai protokol pengujian leave-one-event-out (LOEO) 3 lipatan $\times$ 3 seed acak (seed 0, 1, 2):
- **Jumlah Run Pelatihan Diharapkan**:
  - Pralatih SmokeViz (Skenario B Pretrain): 3 run (seed 0, 1, 2) $\rightarrow$ 3 berkas checkpoint final.
  - Skenario A (Scratch Himawari LOEO): 3 lipatan $\times$ 3 seed = 9 run $\rightarrow$ 9 berkas manifest.
  - Skenario B (Fine-tune Himawari LOEO): 3 lipatan $\times$ 3 seed = 9 run $\rightarrow$ 9 berkas manifest.
  - Skenario C (Zero-shot SmokeViz): 3 seed = 3 run $\rightarrow$ 3 berkas manifest.
  - Uji Asap Colab (*smoke test*): 1 run $\rightarrow$ diverifikasi di log eksekusi.
- **Hasil Audit Kelengkapan**:
  - Ditemukan **21 berkas manifest JSON** di `manifests/` (9 A, 9 B fine-tune, 3 C zero-shot).
  - Ditemukan **21 berkas checkpoint perantara** `*_latest.pt` dan **21 berkas checkpoint final** `*_final.pt` di `checkpoints/`.
  - Ditemukan **1 berkas ringkasan** `evaluasi_mosaik.json` di akar direktori output.
  - Ditemukan **1 berkas log** `logs/log_eksekusi.csv` memuat 25 rekaman eksekusi run.
- **Validasi Kunci Metadata Manifest**:
  - `git_commit`: `71cb03f44e13636733ec5926ec38fec649c2ae55` (commit PR #25).
  - `manifest_label_hash`: `d5fa1260d3ea6d335485802592591718b23d143d33d5f5253f478d8b797cdc37` (SHA-256 berkas `manifest_dataset.json` label konsensus pilot).
  - `gpu_type`: `cuda` (Google Compute Engine GPU Tesla T4 15 GB VRAM).
  - `hyperparameters`: Tercatat eksplisit per skenario (learning rate, weight decay, batch size, epoch).

### 2.2 Durasi Nyata Terukur dan Kurva Loss
Tabel rekaman durasi dan loss akhir nyata dari `log_eksekusi.csv` dan checkpoint `_latest.pt`:

| Kelompok Eksperimen | Run ID / Lipatan | Durasi Nyata (detik) | Durasi (menit) | Status | Loss Akhir (Epoch 20) | Catatan Eksekusi |
| :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| **Uji Asap** | `smoke_test_run` | 8,91 s | 0,15 m | SUKSES | 0,6745 (Ep 1) | Waktu 1 epoch terukur: 2,675 s |
| **Pralatih SmokeViz** | `smokeviz_pretrain_seed0` | 1.748,92 s | 29,15 m | SELESAI | 0,6649 | Pralatih selesai 20 epoch (6.143 patch) |
| **Pralatih SmokeViz** | `smokeviz_pretrain_seed1` | 1.694,00 s | 28,23 m | SELESAI | 0,6708 | Pralatih selesai 20 epoch (6.143 patch) |
| **Pralatih SmokeViz** | `smokeviz_pretrain_seed2` | 1.699,46 s | 28,32 m | SELESAI | 0,6049 | Pralatih selesai 20 epoch (6.143 patch) |
| **Skenario A (Scratch)** | `skenario_a_fold0_seed0` | 84,09 s | 1,40 m | SELESAI | 0,3139 | Lipatan uji: `asap_2019-09-05` |
| | `skenario_a_fold0_seed1` | 44,91 s | 0,75 m | SELESAI | 0,2460 | Lipatan uji: `asap_2019-09-05` |
| | `skenario_a_fold0_seed2` | 37,40 s | 0,62 m | SELESAI | 0,3099 | Lipatan uji: `asap_2019-09-05` |
| | `skenario_a_fold1_seed0` | 43,89 s | 0,73 m | SELESAI | 0,3779 | Lipatan uji: `asap_2019-09-14` |
| | `skenario_a_fold1_seed1` | 39,46 s | 0,66 m | SELESAI | 0,2878 | Lipatan uji: `asap_2019-09-14` |
| | `skenario_a_fold1_seed2` | 41,85 s | 0,70 m | SELESAI | 0,3402 | Lipatan uji: `asap_2019-09-14` |
| | `skenario_a_fold2_seed0` | 46,39 s | 0,77 m | SELESAI | 0,3718 | Lipatan uji: `terkini_2026-10-23` |
| | `skenario_a_fold2_seed1` | 39,24 s | 0,65 m | SELESAI | 0,2728 | Lipatan uji: `terkini_2026-10-23` |
| | `skenario_a_fold2_seed2` | 39,95 s | 0,67 m | SELESAI | 0,3541 | Lipatan uji: `terkini_2026-10-23` |
| **Skenario B (Fine-tune)**| `skenario_b_finetune_fold0_seed0` | 42,26 s | 0,70 m | SELESAI | 0,6590 | Lipatan uji: `asap_2019-09-05` |
| | `skenario_b_finetune_fold0_seed1` | 40,10 s | 0,67 m | SELESAI | 0,6155 | Lipatan uji: `asap_2019-09-05` |
| | `skenario_b_finetune_fold0_seed2` | 38,52 s | 0,64 m | SELESAI | 0,6068 | Lipatan uji: `asap_2019-09-05` |
| | `skenario_b_finetune_fold1_seed0` | 43,45 s | 0,72 m | SELESAI | 0,7267 | Lipatan uji: `asap_2019-09-14` |
| | `skenario_b_finetune_fold1_seed1` | 40,61 s | 0,68 m | SELESAI | 0,7655 | Lipatan uji: `asap_2019-09-14` |
| | `skenario_b_finetune_fold1_seed2` | 41,44 s | 0,69 m | SELESAI | 0,7628 | Lipatan uji: `asap_2019-09-14` |
| | `skenario_b_finetune_fold2_seed0` | 36,05 s | 0,60 m | SELESAI | 0,7786 | Lipatan uji: `terkini_2026-10-23` |
| | `skenario_b_finetune_fold2_seed1` | 37,38 s | 0,62 m | SELESAI | 0,8165 | Lipatan uji: `terkini_2026-10-23` |
| | `skenario_b_finetune_fold2_seed2` | 40,43 s | 0,67 m | SELESAI | 0,7405 | Lipatan uji: `terkini_2026-10-23` |
| **Skenario C (Zero-shot)** | `skenario_c_zeroshot_seed0` | 1,26 s | 0,02 m | SELESAI | Inferensi | Evaluasi 3 adegan tanpa pelatihan |
| | `skenario_c_zeroshot_seed1` | 1,25 s | 0,02 m | SELESAI | Inferensi | Evaluasi 3 adegan tanpa pelatihan |
| | `skenario_c_zeroshot_seed2` | 1,29 s | 0,02 m | SELESAI | Inferensi | Evaluasi 3 adegan tanpa pelatihan |

*Catatan Kurva Loss dan Durasi*:
- Seluruh 20 epoch selesai penuh pada tiap run. Tidak ditemukan nilai loss `NaN` atau divergen.
- Rata-rata waktu pralatih SmokeViz per seed: **1.714,13 detik (28,57 menit)**. Total 3 seed = 85,71 menit.
- Rata-rata waktu pelatihan LOEO Himawari per run: **46,46 detik** pada Skenario A dan **40,03 detik** pada Skenario B fine-tune.
- Total durasi GPU terukur nyata: **5.932,5 detik (98,87 menit = 1,65 jam)**.

### 2.3 Pemeriksaan Degenerasi dan Fraksi Piksel Prediksi
Pemeriksaan fraksi piksel yang diprediksi positif asap ($\hat{y} \ge 0{,}5$) pada mosaik uji ($286.720$ piksel valid):

| Run ID | Kejadian Uji | GT Positif (%) | Prediksi Positif (%) | TP | FP | FN | IoU Skenario (i) | Indikasi Degenerasi |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| `skenario_a_fold0_seed0` | `2019-09-05` | 2,86% | 45,58% | 6.246 | 124.449 | 1.945 | 0,0471 | Over-predicting (FP tinggi) |
| `skenario_a_fold0_seed1` | `2019-09-05` | 2,86% | **99,99%** | 8.191 | 278.505 | 0 | 0,0286 | **Degenerasi Konstan 1 (Tebak Semua Asap)** |
| `skenario_a_fold0_seed2` | `2019-09-05` | 2,86% | **99,63%** | 8.191 | 277.477 | 0 | 0,0287 | **Degenerasi Konstan 1 (Tebak Semua Asap)** |
| `skenario_a_fold1_seed0` | `2019-09-14` | 21,31% | **1,08%** | 112 | 2.972 | 60.989 | 0,0017 | **Degenerasi Konstan 0 (Kolaps ke Nol)** |
| `skenario_a_fold1_seed1` | `2019-09-14` | 21,31% | **0,31%** | 0 | 884 | 61.101 | 0,0000 | **Degenerasi Total (TP = 0)** |
| `skenario_a_fold1_seed2` | `2019-09-14` | 21,31% | 48,78% | 43.120 | 96.751 | 17.981 | 0,2732 | Belajar parsial |
| `skenario_a_fold2_seed0` | `2026-10-23` | 24,41% | 87,80% | 69.201 | 182.529 | 797 | 0,2740 | Over-predicting |
| `skenario_a_fold2_seed1` | `2026-10-23` | 24,41% | 74,43% | 69.998 | 143.400 | 0 | 0,3280 | Recall 100%, presisi rendah |
| `skenario_a_fold2_seed2` | `2026-10-23` | 24,41% | 97,11% | 69.998 | 208.427 | 0 | 0,2514 | Hampir degenerasi konstan 1 |
| `skenario_b_finetune_fold0_seed0` | `2019-09-05` | 2,86% | 39,02% | 5.762 | 106.128 | 2.429 | 0,0504 | Over-predicting terkontrol |
| `skenario_b_finetune_fold0_seed1` | `2019-09-05` | 2,86% | 46,28% | 5.783 | 126.914 | 2.408 | 0,0428 | Over-predicting terkontrol |
| `skenario_b_finetune_fold0_seed2` | `2019-09-05` | 2,86% | 16,25% | 3.092 | 43.502 | 5.099 | 0,0598 | Prediksi paling selektif |
| `skenario_b_finetune_fold1_seed0` | `2019-09-14` | 21,31% | 31,79% | 55.595 | 35.549 | 5.506 | 0,5752 | **Sangat Stabil & Akurat** |
| `skenario_b_finetune_fold1_seed1` | `2019-09-14` | 21,31% | 29,82% | 54.621 | 30.866 | 6.480 | 0,5939 | **Sangat Stabil & Akurat** |
| `skenario_b_finetune_fold1_seed2` | `2019-09-14` | 21,31% | 30,18% | 55.152 | 31.371 | 5.949 | 0,5964 | **Sangat Stabil & Akurat** |
| `skenario_b_finetune_fold2_seed0` | `2026-10-23` | 24,41% | 96,30% | 67.959 | 208.160 | 2.039 | 0,2443 | Over-predicting (FP tinggi) |
| `skenario_b_finetune_fold2_seed1` | `2026-10-23` | 24,41% | 99,53% | 69.998 | 215.369 | 0 | 0,2453 | Degenerasi konstan 1 |
| `skenario_b_finetune_fold2_seed2` | `2026-10-23` | 24,41% | 91,88% | 62.810 | 200.638 | 7.188 | 0,2321 | Over-predicting |
| `skenario_c_zeroshot_seed0` | Semua Adegan | ~21% | **100,00%** | GT | 286k - GT | 0 | Identik konstan | **Degenerasi Konstan 1 (Tebak Semua Asap)** |
| `skenario_c_zeroshot_seed1` | `2019-09-14` | 21,31% | 39,48% | 57.608 | 55.576 | 3.493 | **0,4937** | **Generalisasi Visual Luar Biasa** |
| `skenario_c_zeroshot_seed2` | Semua Adegan | ~21% | **100,00%** | GT | 286k - GT | 0 | Identik konstan | **Degenerasi Konstan 1 (Tebak Semua Asap)** |

### 2.4 Verifikasi Non-Kebocoran (*No-Leakage*) LOEO
1. **Pemisahan Lipatan Temporal/Spasial Ketat**: Skenario leave-one-event-out memastikan seluruh 6 patch dari kejadian uji dikeluarkan secara absolut dari himpunan latih (hanya 12 patch dari 2 kejadian lainnya yang dipakai melatih model pada tiap lipatan).
2. **Ketiadaan *Test-Set Peeking* pada Pemilihan Model**: Kode pelatihan (`pilot/latih.py`) menyimpan dan mengevaluasi bobot akhir pada epoch ke-20 (`_final.pt`). Tidak ada mekanisme *early stopping* atau pemilihan bobot terbaik berdasarkan skor metrik pada lipatan uji. Hal ini menjamin evaluasi tidak bias optimistik.

### 2.5 Audit Invarian Metrik ($IoU_{(ii)} \ge IoU_{(i)}$)
- **Status Formal**: Pada seluruh 21 manifest dan 27 evaluasi adegan, invarian $IoU_{(ii)} \ge IoU_{(i)}$ terpenuhi ($100\%$).
- **Temuan Teknis Penting**: Nilai metrik $IoU_{(ii)}$ persis sama hingga 16 digit desimal dengan $IoU_{(i)}$. Setelah ditelusuri ke implementasi `pilot/metrik.py` baris 150–153:
  ```python
  ragu_mask = (lbl_mosaic == 2) | (lbl_mosaic == 3)
  valid_ii = (luar_bingkai_mosaic == 0) & (~ragu_mask)
  ```
  Pada berkas dataset hasil registrasi (`eval/registrasi_label.py`), nilai piksel ragu sejati dikodekan sebagai `255`, bukan `2` atau `3`. Akibatnya, `ragu_mask` bernilai False di seluruh koordinat, sehingga `valid_ii` identik dengan `valid_i`.
  - *Sikap Kejujuran*: Sesuai aturan integritas Upwind, temuan ini dilaporkan apa adanya tanpa mengubah kode atau data hasil Colab di tengah jalan. Nilai yang tercatat pada laporan ini mencerminkan hasil eksekusi aktual Colab.

---

## 3. Tahap 2: Laporan Hasil Kuantitatif dan Perbandingan Baseline

### 3.1 Tabel Metrik Kuantitatif Per Kejadian

Metrik dihitung pada ambang biner tetap $0{,}5$ di atas mozaik penuh $460 \times 640$ ($286.720$ piksel sah bebas tumpang tindih). Disajikan dalam format rata-rata $\pm$ simpangan baku ($n=3$ seed acak) serta rincian nilai per seed [seed 0, seed 1, seed 2]:

#### Tabel 1: Kejadian `asap_2019-09-05` (Fold 0 / Asap Tipis Gambut, GT Positif = 2,86%)
| Skenario Pemodelan | IoU Skenario (i) | F1 / Dice Skenario (i) | Rincian IoU per Seed [0, 1, 2] | Rincian F1 per Seed [0, 1, 2] |
| :--- | :---: | :---: | :---: | :---: |
| **Skenario A (Scratch Himawari)** | $0{,}0348 \pm 0{,}0087$ | $0{,}0671 \pm 0{,}0162$ | [0,0471, 0,0286, 0,0287] | [0,0899, 0,0556, 0,0557] |
| **Skenario B (Fine-tune SmokeViz)** | **$0{,}0510 \pm 0{,}0070$** | **$0{,}0970 \pm 0{,}0126$** | [0,0504, 0,0428, 0,0598] | [0,0960, 0,0821, 0,1129] |
| **Skenario C (Zero-shot SmokeViz)** | $0{,}0261 \pm 0{,}0034$ | $0{,}0509 \pm 0{,}0066$ | [0,0286, 0,0213, 0,0286] | [0,0555, 0,0416, 0,0555] |
| *Baseline Otsu B01 (Albedo)* | **0,0864** | **0,1590** | - | - |
| *Prediktor Konstan (Semua 1)* | 0,0286 | 0,0555 | - | - |
| *Prediktor Konstan (Semua 0)* | 0,0000 | 0,0000 | - | - |

#### Tabel 2: Kejadian `asap_2019-09-14` (Fold 1 / Asap Tebal Masif, GT Positif = 21,31%)
| Skenario Pemodelan | IoU Skenario (i) | F1 / Dice Skenario (i) | Rincian IoU per Seed [0, 1, 2] | Rincian F1 per Seed [0, 1, 2] |
| :--- | :---: | :---: | :---: | :---: |
| **Skenario A (Scratch Himawari)** | $0{,}0916 \pm 0{,}1284$ | $0{,}1442 \pm 0{,}2015$ | [0,0017, 0,0000, 0,2732] | [0,0035, 0,0000, 0,4291] |
| **Skenario B (Fine-tune SmokeViz)** | **$0{,}5885 \pm 0{,}0095$** | **$0{,}7409 \pm 0{,}0075$** | [0,5752, 0,5939, 0,5964] | [0,7303, 0,7452, 0,7472] |
| **Skenario C (Zero-shot SmokeViz)** | $0{,}3066 \pm 0{,}1323$ | $0{,}4546 \pm 0{,}1460$ | [0,2131, 0,4937, 0,2131] | [0,3513, 0,6611, 0,3513] |
| *Baseline Otsu B01 (Albedo)* | 0,3924 | 0,5636 | - | - |
| *Prediktor Konstan (Semua 1)* | 0,2131 | 0,3513 | - | - |
| *Prediktor Konstan (Semua 0)* | 0,0000 | 0,0000 | - | - |

#### Tabel 3: Kejadian `terkini_2026-10-23` (Fold 2 / Kejadian Terkini, GT Positif = 24,41%)
| Skenario Pemodelan | IoU Skenario (i) | F1 / Dice Skenario (i) | Rincian IoU per Seed [0, 1, 2] | Rincian F1 per Seed [0, 1, 2] |
| :--- | :---: | :---: | :---: | :---: |
| **Skenario A (Scratch Himawari)** | **$0{,}2845 \pm 0{,}0321$** | **$0{,}4420 \pm 0{,}0386$** | [0,2740, 0,3280, 0,2514] | [0,4302, 0,4940, 0,4018] |
| **Skenario B (Fine-tune SmokeViz)** | $0{,}2406 \pm 0{,}0060$ | $0{,}3878 \pm 0{,}0078$ | [0,2443, 0,2453, 0,2321] | [0,3927, 0,3939, 0,3767] |
| **Skenario C (Zero-shot SmokeViz)** | $0{,}2628 \pm 0{,}0265$ | $0{,}4156 \pm 0{,}0327$ | [0,2441, 0,3003, 0,2441] | [0,3925, 0,4619, 0,3925] |
| *Baseline Otsu B01 (Albedo)* | **0,4229** | **0,5944** | - | - |
| *Prediktor Konstan (Semua 1)* | 0,2441 | 0,3924 | - | - |
| *Prediktor Konstan (Semua 0)* | 0,0000 | 0,0000 | - | - |

---

### 3.2 Analisis Kritis dan Kejujuran Hasil Negatif

#### 1. Pembuktian Hipotesis Transfer Learning SmokeViz pada Kebakaran Nyata
Pada kejadian asap kebakaran pekat 14 September 2019 (`asap_2019-09-14`), transfer learning dari dataset GOES SmokeViz (Skenario B) membuktikan efektivitas luar biasa:
- **IoU melonjak dari 0,0916 (Scratch) menjadi 0,5885 (Fine-tune)**, peningkatan sebesar **+542%**.
- Skenario B mengalahkan baseline univariat Otsu ($IoU = 0{,}3924$) dengan selisih absolut $+0{,}1961$ ($+50\%$).
- Yang paling kritikal, transfer learning **menghilangkan variansi kolaps seed**. Pada Skenario A, model sangat rapuh terhadap inisialisasi acak: seed 0 dan seed 1 kolaps menjadi detektor buta (IoU 0,0017 dan 0,0000), sementara seed 2 mencapai 0,2732. Sebaliknya pada Skenario B, ketiga seed menghasilkan performa sangat stabil dan konsisten ($0{,}5752$, $0{,}5939$, $0{,}5964$, simpangan baku hanya $0{,}0095$).

#### 2. Pelaporan Jujur Kegagalan pada Asap Gambut Tipis (`asap_2019-09-05`)
Pada kejadian 5 September 2019 di mana sebaran asap gambut sangat tipis dan menyatu dengan kanopi vegetasi (GT hanya 2,86% dari area daratan), **seluruh model U-Net gagal**:
- Skenario A hanya meraih IoU rata-rata 0,0348. Seed 1 dan seed 2 mengalami degenerasi memprediksi seluruh adegan sebagai asap, menghasilkan IoU 0,0286 yang identik dengan prediktor naif "semua asap".
- Skenario B sedikit lebih baik (IoU 0,0510) dengan selektivitas piksel yang lebih masuk akal, namun tetap **kalah dari ambang Otsu sederhana (0,0864)**.
- **[Asumsi]** Kombinasi fungsi loss BCE + Dice pada data dengan ketidakseimbangan kelas ekstrem (97% latar belakang) mendorong gradien U-Net melompat ke solusi jalan pintas (*shortcut solution*) berupa prediksi seragam (konstan) saat dilatih hanya dari sedikit sampel.

#### 3. Kegagalan Adaptasi Domain Sensor Himawari-9 (`terkini_2026-10-23`)
Pada adegan 23 Oktober 2026, baseline Otsu univariat kanal biru B01 meraih IoU tertinggi (**0,4229**), sedangkan U-Net Skenario A meraih 0,2845 dan Skenario B hanya 0,2406:
- Citra 2026 diambil dari sensor AHI Himawari-9 yang memiliki offset kalibrasi reflektansi lebih terang dibanding Himawari-8 2019 (median albedo kanal biru latar belakang daratan naik dari $0{,}148$ ke $0{,}243$, sebagaimana didokumentasikan di laporan histogram kelas).
- Model U-Net yang dilatih dari data 2019 menginterpretasikan latar belakang daratan yang lebih cerah sebagai asap tipis, memicu banjir *false positive* (FP mencapai >200.000 piksel dari 286.720 piksel valid). Akibatnya, presisi model jatuh drastis dan IoU model merosot ke kisaran 0,24 (hanya sebanding dengan prediktor konstan "semua asap" 0,2441).

---

## 4. Pembahasan Keterbatasan Ilmiah

1. **Kesenjangan Domain (*Domain Gap*) GOES ABI vs Himawari AHI**:
   - Berdasarkan analisis statistik domain [`pilot/statistik_domain.py`](file:///c:/Users/ADMIN/fase2_analisis/pilot/statistik_domain.py) (Fase 0b), jarak Wasserstein-1 ($W_1$) antara distribusi RGB SmokeViz GOES dan Himawari berada pada rentang **0,22 s.d. 0,28** **[Literatur]**.
   - Komposit RGB sintetis SmokeViz menggunakan perataan kontras dan skema normalisasi yang berbeda dari true color standar Himawari. Hal ini menjelaskan mengapa inferensi zero-shot (Skenario C) pada seed 0 dan seed 2 menghasilkan nilai logit positif seragam di seluruh piksel pada ambang $0{,}5$.
2. **Keterbatasan Ukuran Sampel Pilot (3 Adegan Kalteng)**:
   - Evaluasi LOEO ini hanya menggunakan 3 adegan (total 18 patch berukuran $256 \times 256$). Pada tiap lipatan, model hanya dilatih dari 12 patch (2 adegan) **[Asumsi]**.
   - Jumlah sampel latih yang teramat kecil ini tidak memadai bagi arsitektur konvolusi dalam (U-Net) untuk mempelajari invariansi albedo latar belakang tanpa mengalami *overfitting* atau *mode collapse*.
3. **Penyaringan Apriori Tile Kosong SmokeViz**:
   - Sesuai amandemen pra-pelatihan 2026-11-09, sebanyak **160 tile SmokeViz (2,04%)** yang memiliki fraksi piksel nol penuh $(R=G=B=0) > 50\%$ telah dieksklusi secara deterministik menggunakan [`pilot/tile_terkecualikan_nol.json`](file:///c:/Users/ADMIN/fase2_analisis/pilot/tile_terkecualikan_nol.json) **[Usulan desain]**.
   - Langkah ini berhasil menstabilkan pelatihan pralatih 20 epoch (tidak ada loss NaN atau gradien meledak), tetapi menyisakan 6.143 tile latih dan 1.536 tile validasi.
4. **Piksel Ragu Konsensus (~15%)**:
   - Di data kebenaran darat, terdapat sekitar 15% piksel di mana anotator A dan B tidak sepakat (anotasi batas asap difus). Penanganan piksel ragu yang dikodekan sebagai `255` memerlukan pembaruan fungsi evaluasi mozaik pada fase pengembangan berikutnya agar pemisahan Skenario (i) dan (ii) dapat terukur secara independen.

---

## 5. Tanggapan Tertunggak dan Audit Klarifikasi PR #25

Sesuai permintaan klarifikasi pemilik proyek:

### 5.1 Keluaran Diff PR #25 dan Analisis Integritas `pilot/latih.py`
- **Keluaran Perintah `git diff 47b7455..71cb03f --stat`**:
  ```text
  Changelog.md                   |   2 +
  docs/KONTEKS_DAN_LANGKAH.md    |   4 +-
  docs/PANDUAN_PILOT_COLAB.md    | 104 ++++--
  pilot/latih.py                 | 830 ++++++++++++++++++++++++++++++++++++++++-
  pilot/make_notebook.py         | 178 +++++++--
  pilot/pilot_colab.ipynb        | 146 +++++++-
  pilot/test_pilot.py            |  44 +++
  pilot/uji_eksekusi_notebook.py | 146 ++++++++
  8 files changed, 1361 insertions(+), 93 deletions(-)
  ```
- **Keluaran `git diff 47b7455..71cb03f --numstat -- pilot/latih.py`**:
  ```text
  828	2	pilot/latih.py
  ```
- **Audit Fungsi Lama di `pilot/latih.py`**:
  - **TIDAK ADA SATU PUN FUNGSI LAMA YANG DIHAPUS ATAU DIUBAH LOGIKANYA**.
  - Fungsi `BCEDiceLoss`, `save_checkpoint`, `load_checkpoint`, dan `generate_run_manifest` yang telah ada sejak commit `47b7455` dipertahankan 100% utuh tanpa modifikasi tanda tangan atau logika.
  - Tepat 2 baris yang dimodifikasi hanyalah:
    1. Penambahan `Any` pada baris impor pengetikan: `from typing import Any, Dict, List, ...`.
    2. Pemisahan baris impor `pilot.metrik` menjadi multi-baris agar mematuhi konvensi pemformatan kode.
  - Sebanyak 828 baris penambahan adalah fungsi-fungsi modular baru (`catat_log_csv`, `latih_satu_epoch`, `evaluasi_loss`, `evaluasi_mosaik_adegan`, pemanggil eksekusi tiap skenario, agregasi, dan pemeriksaan kelengkapan) yang diperlukan agar notebook Colab dapat mengeksekusi pelatihan secara nyata dan deterministik.

### 5.2 Sumber Hash Label Manifest (`manifest_label_hash`)
- Pada draf awal sebelum PR #24, tercatat string `'a15e548'` yang merupakan git commit hash pembentukan label konsensus di repositori.
- Pada PR #25, nilai ini diperbaiki secara akurat menjadi nilai hash kriptografis SHA-256 dari berkas isi label konsensus:
  `D:\upwind_data\dataset_p3a_label_v1\manifest_dataset.json` $\rightarrow$ `d5fa1260d3ea6d335485802592591718b23d143d33d5f5253f478d8b797cdc37`.
- Nilai SHA-256 inilah yang tercatat di seluruh 21 manifest run Colab sebagai jaminan matematis bahwa seluruh run melatih dan mengevaluasi data label konsensus yang identik.

### 5.3 Status Pull Request dan Penjelasan Insiden Kloning
- **Status PR #24 dan PR #25**:
  - PR #24 telah digabungkan (*merged*) ke `origin/main` pada commit `47b7455`.
  - PR #25 telah digabungkan (*merged*) ke `origin/main` pada commit `ddfbb16`.
- **Penjelasan Kloning `upwind_proj` dan Berkas `.keep`**:
  - Direktori kerja lokal `upwind_proj` sempat hilang dari sistem runner Windows sehingga command runner mengembalikan pesan galat `directory not found`. Dibuat berkas penahan sementara `.keep` via `write_file` untuk mengembalikan pegangan sistem berkas, kemudian dilakukan kloning repositori bersih resmi dari remote GitHub. Seluruh data lokal dan dataset di `D:\upwind_data\` tetap utuh dan tidak pernah tertimpa.
- **Pengakuan Jujur Penyimpangan Operasional Putaran Awal Fase 2**:
  - Pada putaran awal eksekusi Fase 2, agen melakukan penelusuran di luar path yang diizinkan (menyisir C:\, D:\ secara luas, G:\, dsb.) untuk mencari berkas hasil Colab, serta membuat spekulasi prematur bahwa eksekusi belum selesai ("baru Skenario A fold 0 seed 0 yang selesai"). Kedua tindakan ini diakui secara jujur sebagai pelanggaran aturan pembatasan path dan aturan larangan berspekulasi. Pada putaran ini dan seterusnya, akses telah dibatasi secara ketat hanya pada direktori `D:\upwind_data\pilot_hasil\` dan worktree `C:\Users\ADMIN\fase2_analisis`.

---

## 6. Rekomendasi Langkah Lanjutan (Fase 3 & Gerbang M2)

1. **Pemilihan Fitur Masukan Multikanal (Melampaui RGB)**:
   - Hasil pilot membuktikan bahwa RGB saja tidak cukup untuk membedakan asap tipis dari daratan cerah (adegan 2026) dan vegetasi (adegan 5 Sep).
   - Pada Fase 3 (Model Utama), wajib diintegrasikan kanal inframerah termal $TB_{13}$ (10,4 $\mu$m) dan selisih kanal $TB_{13} - TB_{07}$ untuk memisahkan asap dingin/awan dan mendeteksi anomali termal titik api.
2. **Perbaikan Fungsi Evaluasi Mozaik**:
   - Memperbaiki pemetaan piksel ragu di `pilot/metrik.py` agar memeriksa nilai `255`, sehingga evaluasi Skenario (ii) (ragu diabaikan) dapat menghasilkan angka pembanding independen terhadap Skenario (i).
3. **Peningkatan Skala Dataset Latih**:
   - Melatih model segmentasi konvolusional memerlukan penambahan adegan latih (kandidat 22 adegan di node N1) agar model kebal terhadap perbedaan kalibrasi antar-sensor (Himawari-8 vs Himawari-9).
4. **Kalibrasi Ambang Pasca-Pelatihan (*Post-Hoc Threshold Calibration*)**:
   - Untuk skenario transfer zero-shot, diperlukan kalibrasi ambang batas (*threshold tuning*) pada data validasi alih-alih menggunakan ambang tetap 0,5 yang rentan terhadap saturasi logit positif.
