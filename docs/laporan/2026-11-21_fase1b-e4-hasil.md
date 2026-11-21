# Laporan Analisis Eksperimen E4 Fase 1b (Uji Reproduksi 20 Langkah)

Laporan teknis evaluasi hasil eksperimen E4 pada Google Colab: pengujian reproduksi 20 langkah gradien pada jalur kode modul pelatihan Fase 1b (`pilot/fase1b.py`), evaluasi berpasangan terhadap rujukan per seed pilot resmi Upwind, pengujian kriteria toleransi praregistrasi, serta diagnostik pemisahan efek anggaran langkah latih vs disparitas jalur kode / lingkungan eksekusi.

---

- **Peran**: Arsitek / Model / Dokumentasi (laptop-1).
- **Worktree**: `C:\Users\ADMIN\upwind_e4_wt` (di luar repositori utama `C:\Users\ADMIN\upwind_proj`).
- **Cabang Git**: `laptop1/fase1b-e4-analisis` (dibuat dari `origin/main` commit `c689eb7`).
- **Sumber Data Hasil**: `D:\upwind_data\fase1b_hasil\` (`evaluasi_fase1b.json`, `evaluasi_fase1b_sebelum_e4.json`, `hasil_e4_lingkungan.json`, `manifests/`, `logs/`) dan `D:\upwind_data\pilot_hasil\manifests\`.
- **Status Data Masukan**: Dibaca secara hanya-baca (*read-only*), tanpa melatih ulang, tanpa mengubah bobot/ambang/protokol.
- **Lingkungan Pelatihan Nyata E4**: Google Colab GPU (Tesla T4 15 GB, Driver NVIDIA, PyTorch 2.14.1+cu130, CUDA 13.0, SMP 0.6.0).
- **Tanggal Laporan**: 21 November 2026 (Sabtu).

---

## 1. Tujuan Eksperimen

Pada eksperimen Fase 1b E1 (`latih_himawari_langkah`), peningkatan anggaran langkah pelatihan dari 20 langkah (pilot) menjadi 100 dan 300 langkah gradien menghasilkan penurunan tajam metrik IoU(i) pada Skenario B Fold 1 (kebakaran masif 14 September 2019):
- Pilot (20 langkah): IoU(i) $= 0{,}5885 \pm 0{,}0116$
- Fase 1b E1 (100 langkah): IoU(i) $= 0{,}0956 \pm 0{,}0773$
- Fase 1b E1 (300 langkah): IoU(i) $= 0{,}0961 \pm 0{,}0287$

Tujuan eksperimen E4 adalah **menguji apakah penurunan tajam ini merupakan konsekuensi langsung dari penambahan jumlah langkah gradien (*over-optimization* / peluruhan representasi fitur transfer, keduanya `[Asumsi]`) ataukah disebabkan oleh disparitas laten pada jalur kode pelatihan dan/atau perbedaan versi lingkungan eksekusi Colab**.

> [!IMPORTANT]
> **Keterbatasan Epistemologis**: Eksperimen E4 hanya menguji apakah 20 langkah pada jalur kode modul Fase 1b mereproduksi hasil pilot; eksperimen ini **tidak mengidentifikasi penyebab mikroskopis** penurunan pada 100/300 langkah. Mekanisme penyebab (seperti dinamika statistik berjalan BatchNorm atau peluruhan bobot pralatih) tetap berstatus **`[Asumsi]`**.

---

## 2. Kriteria Praregistrasi Terbekukan

Sesuai Addendum E4 pada Bagian 8 `docs/PROTOKOL_FASE_1B.md`, seluruh kriteria keputusan dibekukan **SEBELUM** data eksekusi dievaluasi:

### 2.1 Titik Rujukan Pembanding (Baseline Pilot)
> *"Pembanding utama adalah hasil pilot per seed resmi (Skenario A dan B, 20 langkah) yang tersimpan di `D:\upwind_data\pilot_hasil\manifests\` dan dirangkum pada `evaluasi_mosaik.json`. Setiap run E4 dibandingkan langsung terhadap run pilot dengan skenario, fold, dan seed acak yang identik ($N=18$ perbandingan berpasangan)."*

### 2.2 Kriteria Deskriptif Toleransi Reproduksi [Usulan desain]
> *"Dihitung per run sebagai nilai mutlak selisih metrik IoU skenario (i):*
> $$\Delta \text{IoU(i)} = \left| \text{IoU(i)}_{\text{E4}} - \text{IoU(i)}_{\text{Pilot}} \right|$$
> *Satu run dikategorikan:*
> - **'Dalam toleransi'**: bila $\Delta \text{IoU(i)} \le 0{,}05$.
> - **'Di luar toleransi'**: bila $\Delta \text{IoU(i)} > 0{,}05$.
> *Ambang toleransi $0{,}05$ ini berstatus `[Usulan desain]` pragmatis untuk membedakan variabilitas numerik wajar dari perbedaan perilaku esensial.*
> *Tanpa klaim signifikansi statistik: Evaluasi disajikan secara murni deskriptif per run dan tabel ringkasan tanpa uji signifikansi p-value."*

### 2.3 Aturan Keputusan Praregistrasi
- **Skenario Hasil 1 (Konsisten dengan Efek Langkah)**:
  Bila mayoritas run Skenario B Fold 1 (minimal 2 dari 3 seed) berada **"dalam toleransi"** ($\Delta \text{IoU(i)} \le 0{,}05$), maka penurunan performa pada 100 dan 300 langkah di Fase 1b disimpulkan secara deskriptif sebagai konsekuensi dari penambahan jumlah langkah gradien (efek anggaran latih).
- **Skenario Hasil 2 (Indikasi Perbedaan Jalur Kode / Lingkungan)**:
  Bila mayoritas run Skenario B Fold 1 berada **"di luar toleransi"** ($\Delta \text{IoU(i)} > 0{,}05$), maka penurunan performa disimpulkan bukan disebabkan semata-mata oleh jumlah langkah gradien, melainkan berpotensi dipengaruhi oleh perbedaan implementasi jalur kode atau disparitas lingkungan eksekusi Colab.

---

## 3. Verifikasi Keutuhan Data & Lingkungan

Seluruh angka dalam laporan ini diekstraksi secara terprogram menggunakan skrip [`eval/analisis_e4.py`](file:///C:/Users/ADMIN/upwind_e4_wt/eval/analisis_e4.py).

### 3.1 Integritas Berkas JSON & Rekonstruksi Hash
1. Berkas cadangan fisik `evaluasi_fase1b_sebelum_e4.json`:
   - Ukuran: 88.717 bytes
   - SHA256: `c20d6e5865ef51617d1a3d76cd1345b1596bcf80f10fc43255142ba950afbc5e` (100% cocok dengan praregistrasi).
2. Berkas evaluasi baru `evaluasi_fase1b.json`:
   - Ukuran: 123.849 bytes
   - SHA256: `58d0b4ae4eaff854780237922510e58f45c26bfeccc55346d7f37da83caa860c` (100% cocok).
3. Verifikasi Kunci Pra-E4:
   - 6 kunci pra-E4 (`e0_smokeviz_val`, `e1_runs`, `e2a_domain_adapted`, `e2b_transductive`, `e3_buffer_swap`, `fase`) bernilai **100% identik** antara berkas lama dan berkas baru (0 perbedaan).
   - Kunci tambahan pada berkas baru hanya: `['e4_lingkungan', 'e4_runs']`.
   - Serialisasi `json.dumps` data baru tanpa kunci E4 menghasilkan SHA256: `c20d6e5865ef51617d1a3d76cd1345b1596bcf80f10fc43255142ba950afbc5e` (bukti matematis keutuhan data).

### 3.2 Audit Lingkungan Eksekusi Colab
Berdasarkan `hasil_e4_lingkungan.json`:
- `torch_version`: `"2.14.1+cu130"`
- `smp_version`: `"0.6.0"`
- `gpu_name`: `"Tesla T4"`
- `gpu_count`: 1
- `timestamp_utc`: `"2026-11-21T02:28:53.336440+00:00"`

Dibandingkan dengan lingkungan pilot resmi (laporan pilot baris 12: `Tesla T4 15 GB, Driver NVIDIA, PyTorch 2.14.1+cu130, CUDA`), versi pustaka PyTorch dan perangkat keras GPU **identik penuh**.

---

## 4. Hasil Evaluasi Kuantitatif Terprogram

### 4.1 Tabel A: 18 Run E4 vs Pilot per Seed
Berikut hasil evaluasi seluruh 18 run berpasangan tanpa pemilihan selektif (*no cherry-picking*):

| No | Skenario | Lipatan | Seed | Kejadian Uji | IoU(i) Pilot | IoU(i) E4 | Selisih $\Delta$IoU(i) | Status Toleransi ($\le 0{,}05$) [Usulan] |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| 1 | A | Fold 0 | Seed 0 | `asap_2019-09-05` | 0.0471 | 0.0470 | 0.000124 | **Dalam toleransi** |
| 2 | A | Fold 0 | Seed 1 | `asap_2019-09-05` | 0.0286 | 0.0286 | 0.000002 | **Dalam toleransi** |
| 3 | A | Fold 0 | Seed 2 | `asap_2019-09-05` | 0.0287 | 0.0287 | 0.000002 | **Dalam toleransi** |
| 4 | A | Fold 1 | Seed 0 | `asap_2019-09-14` | 0.0017 | 0.0059 | 0.004127 | **Dalam toleransi** |
| 5 | A | Fold 1 | Seed 1 | `asap_2019-09-14` | 0.0000 | 0.0000 | 0.000000 | **Dalam toleransi** |
| 6 | A | Fold 1 | Seed 2 | `asap_2019-09-14` | 0.2732 | 0.3518 | 0.078597 | <mark>Di luar toleransi</mark> |
| 7 | A | Fold 2 | Seed 0 | `terkini_2026-10-23` | 0.2740 | 0.2639 | 0.010171 | **Dalam toleransi** |
| 8 | A | Fold 2 | Seed 1 | `terkini_2026-10-23` | 0.3280 | 0.3162 | 0.011865 | **Dalam toleransi** |
| 9 | A | Fold 2 | Seed 2 | `terkini_2026-10-23` | 0.2514 | 0.2456 | 0.005776 | **Dalam toleransi** |
| 10 | B | Fold 0 | Seed 0 | `asap_2019-09-05` | 0.0504 | 0.0504 | 0.000011 | **Dalam toleransi** |
| 11 | B | Fold 0 | Seed 1 | `asap_2019-09-05` | 0.0428 | 0.0428 | 0.000003 | **Dalam toleransi** |
| 12 | B | Fold 0 | Seed 2 | `asap_2019-09-05` | 0.0598 | 0.0598 | 0.000015 | **Dalam toleransi** |
| 13 | B | Fold 1 | Seed 0 | `asap_2019-09-14` | 0.5752 | 0.5752 | 0.000000 | **Dalam toleransi** |
| 14 | B | Fold 1 | Seed 1 | `asap_2019-09-14` | 0.5939 | 0.5939 | 0.000026 | **Dalam toleransi** |
| 15 | B | Fold 1 | Seed 2 | `asap_2019-09-14` | 0.5964 | 0.5964 | 0.000006 | **Dalam toleransi** |
| 16 | B | Fold 2 | Seed 0 | `terkini_2026-10-23` | 0.2443 | 0.2443 | 0.000003 | **Dalam toleransi** |
| 17 | B | Fold 2 | Seed 1 | `terkini_2026-10-23` | 0.2453 | 0.2453 | 0.000000 | **Dalam toleransi** |
| 18 | B | Fold 2 | Seed 2 | `terkini_2026-10-23` | 0.2321 | 0.2321 | 0.000000 | **Dalam toleransi** |

---

### 4.2 Tabel B: Ringkasan Agregat per Skenario dan Fold

| Skenario | Lipatan Uji | Kejadian Uji | Rata-rata IoU(i) Pilot | Rata-rata IoU(i) E4 (mean ± std) | Jumlah Lulus Toleransi | Proporsi Lulus |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Skenario A | Lipatan 0 | `asap_2019-09-05` | 0.0348 ± 0.0107 | 0.0347 ± 0.0106 | 3 / 3 | 100.0% |
| Skenario A | Lipatan 1 | `asap_2019-09-14` | 0.0916 ± 0.1572 | 0.1192 ± 0.2014 | 2 / 3 | 66.7% |
| Skenario A | Lipatan 2 | `terkini_2026-10-23` | 0.2845 ± 0.0394 | 0.2752 ± 0.0366 | 3 / 3 | 100.0% |
| Skenario B | Lipatan 0 | `asap_2019-09-05` | 0.0510 ± 0.0085 | 0.0510 ± 0.0085 | 3 / 3 | 100.0% |
| Skenario B | Lipatan 1 | `asap_2019-09-14` | 0.5885 ± 0.0116 | 0.5885 ± 0.0116 | 3 / 3 | 100.0% |
| Skenario B | Lipatan 2 | `terkini_2026-10-23` | 0.2406 ± 0.0074 | 0.2406 ± 0.0074 | 3 / 3 | 100.0% |

---

### 4.3 Tabel C: Fraksi Prediksi Asap dan Status Degenerasi Prediksi

| Run ID | Skenario | Lipatan | Seed | Piksel Positif Sah | Prediksi Positif (Piksel) | Fraksi Prediksi (%) | Status Degenerasi Prediksi [Usulan] |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| `skenario_a_steps20_fold0_seed0` | A | Fold 0 | Seed 0 | 286,720 | 125,205 | 43.67% | Normal |
| `skenario_a_steps20_fold0_seed1` | A | Fold 0 | Seed 1 | 286,720 | 286,718 | 100.00% | Jenuh (>99%) |
| `skenario_a_steps20_fold0_seed2` | A | Fold 0 | Seed 2 | 286,720 | 285,683 | 99.64% | Jenuh (>99%) |
| `skenario_a_steps20_fold1_seed0` | A | Fold 1 | Seed 0 | 286,720 | 5,156 | 1.80% | Normal |
| `skenario_a_steps20_fold1_seed1` | A | Fold 1 | Seed 1 | 286,720 | 424 | 0.15% | Kolaps (<0,5%) |
| `skenario_a_steps20_fold1_seed2` | A | Fold 1 | Seed 2 | 286,720 | 72,556 | 25.31% | Normal |
| `skenario_a_steps20_fold2_seed0` | A | Fold 2 | Seed 0 | 286,720 | 263,251 | 91.81% | Prediksi Positif Berlebih (>60%) |
| `skenario_a_steps20_fold2_seed1` | A | Fold 2 | Seed 1 | 286,720 | 84,559 | 29.49% | Normal |
| `skenario_a_steps20_fold2_seed2` | A | Fold 2 | Seed 2 | 286,720 | 284,972 | 99.39% | Jenuh (>99%) |
| `skenario_b_steps20_fold0_seed0` | B | Fold 0 | Seed 0 | 286,720 | 111,915 | 39.03% | Normal |
| `skenario_b_steps20_fold0_seed1` | B | Fold 0 | Seed 1 | 286,720 | 132,687 | 46.28% | Normal |
| `skenario_b_steps20_fold0_seed2` | B | Fold 0 | Seed 2 | 286,720 | 46,581 | 16.25% | Normal |
| `skenario_b_steps20_fold1_seed0` | B | Fold 1 | Seed 0 | 286,720 | 91,144 | 31.79% | Normal |
| `skenario_b_steps20_fold1_seed1` | B | Fold 1 | Seed 1 | 286,720 | 85,483 | 29.81% | Normal |
| `skenario_b_steps20_fold1_seed2` | B | Fold 1 | Seed 2 | 286,720 | 86,524 | 30.18% | Normal |
| `skenario_b_steps20_fold2_seed0` | B | Fold 2 | Seed 0 | 286,720 | 276,122 | 96.30% | Prediksi Positif Berlebih (>60%) |
| `skenario_b_steps20_fold2_seed1` | B | Fold 2 | Seed 1 | 286,720 | 285,367 | 99.53% | Jenuh (>99%) |
| `skenario_b_steps20_fold2_seed2` | B | Fold 2 | Seed 2 | 286,720 | 263,448 | 91.88% | Prediksi Positif Berlebih (>60%) |

---

### 4.4 Tabel D: Perbandingan Fraksi Prediksi Pilot vs E4

Tabel berikut dihasilkan langsung oleh `buat_tabel_perbandingan_fraksi` pada [`eval/analisis_e4.py`](file:///C:/Users/ADMIN/upwind_e4_wt/eval/analisis_e4.py) dari `e4_runs` di `evaluasi_fase1b.json` dan manifest pilot; tidak ada sel yang diketik tangan.

| No | Skenario | Lipatan | Seed | Run ID E4 | Fraksi Pilot (%) | Fraksi E4 (%) | Selisih Mutlak (%) | Status Pilot [Usulan] | Status E4 [Usulan] | Kesesuaian Kategori |
| :---: | :---: | :---: | :---: | :--- | :---: | :---: | :---: | :--- | :--- | :---: |
| 1 | A | Fold 0 | Seed 0 | `skenario_a_steps20_fold0_seed0` | 45.58% | 43.67% | 1.9148% | Normal | Normal | **Cocok** |
| 2 | A | Fold 0 | Seed 1 | `skenario_a_steps20_fold0_seed1` | 99.99% | 100.00% | 0.0077% | Jenuh (>99%) | Jenuh (>99%) | **Cocok** |
| 3 | A | Fold 0 | Seed 2 | `skenario_a_steps20_fold0_seed2` | 99.63% | 99.64% | 0.0052% | Jenuh (>99%) | Jenuh (>99%) | **Cocok** |
| 4 | A | Fold 1 | Seed 0 | `skenario_a_steps20_fold1_seed0` | 1.08% | 1.80% | 0.7227% | Normal | Normal | **Cocok** |
| 5 | A | Fold 1 | Seed 1 | `skenario_a_steps20_fold1_seed1` | 0.31% | 0.15% | 0.1604% | Kolaps (<0,5%) | Kolaps (<0,5%) | **Cocok** |
| 6 | A | Fold 1 | Seed 2 | `skenario_a_steps20_fold1_seed2` | 48.78% | 25.31% | 23.4776% | Normal | Normal | **Cocok** |
| 7 | A | Fold 2 | Seed 0 | `skenario_a_steps20_fold2_seed0` | 87.80% | 91.81% | 4.0182% | Prediksi Positif Berlebih (>60%) | Prediksi Positif Berlebih (>60%) | **Cocok** |
| 8 | A | Fold 2 | Seed 1 | `skenario_a_steps20_fold2_seed1` | 74.43% | 29.49% | 44.9355% | Prediksi Positif Berlebih (>60%) | Normal | <mark>Berbeda</mark> |
| 9 | A | Fold 2 | Seed 2 | `skenario_a_steps20_fold2_seed2` | 97.11% | 99.39% | 2.2834% | Prediksi Positif Berlebih (>60%) | Jenuh (>99%) | <mark>Berbeda</mark> |
| 10 | B | Fold 0 | Seed 0 | `skenario_b_steps20_fold0_seed0` | 39.02% | 39.03% | 0.0087% | Normal | Normal | **Cocok** |
| 11 | B | Fold 0 | Seed 1 | `skenario_b_steps20_fold0_seed1` | 46.28% | 46.28% | 0.0035% | Normal | Normal | **Cocok** |
| 12 | B | Fold 0 | Seed 2 | `skenario_b_steps20_fold0_seed2` | 16.25% | 16.25% | 0.0045% | Normal | Normal | **Cocok** |
| 13 | B | Fold 1 | Seed 0 | `skenario_b_steps20_fold1_seed0` | 31.79% | 31.79% | 0.0000% | Normal | Normal | **Cocok** |
| 14 | B | Fold 1 | Seed 1 | `skenario_b_steps20_fold1_seed1` | 29.82% | 29.81% | 0.0014% | Normal | Normal | **Cocok** |
| 15 | B | Fold 1 | Seed 2 | `skenario_b_steps20_fold1_seed2` | 30.18% | 30.18% | 0.0003% | Normal | Normal | **Cocok** |
| 16 | B | Fold 2 | Seed 0 | `skenario_b_steps20_fold2_seed0` | 96.30% | 96.30% | 0.0010% | Prediksi Positif Berlebih (>60%) | Prediksi Positif Berlebih (>60%) | **Cocok** |
| 17 | B | Fold 2 | Seed 1 | `skenario_b_steps20_fold2_seed1` | 99.53% | 99.53% | 0.0000% | Jenuh (>99%) | Jenuh (>99%) | **Cocok** |
| 18 | B | Fold 2 | Seed 2 | `skenario_b_steps20_fold2_seed2` | 91.88% | 91.88% | 0.0000% | Prediksi Positif Berlebih (>60%) | Prediksi Positif Berlebih (>60%) | **Cocok** |

Pembacaan tabel D apa adanya:
- Skenario B (9 run): fraksi prediksi pilot dan E4 berselisih paling banyak 0,0087 poin persentase, dan kesembilan kategori status degenerasi sama.
- Skenario A (9 run): 7 run berkategori sama, 2 run berkategori berbeda, yaitu `skenario_a_steps20_fold2_seed1` (pilot 74,43% "Prediksi Positif Berlebih" vs E4 29,49% "Normal", selisih 44,9355 poin persentase) dan `skenario_a_steps20_fold2_seed2` (pilot 97,11% "Prediksi Positif Berlebih" vs E4 99,39% "Jenuh", selisih 2,2834 poin persentase).
- `skenario_a_steps20_fold1_seed2` tetap berkategori "Normal" pada kedua sisi, tetapi fraksinya bergeser 23,4776 poin persentase (pilot 48,78%, E4 25,31%).

Karena itu pola degenerasi Skenario A berbeda antara pilot dan E4; hanya Skenario B yang fraksinya hampir sama. Penyebab perbedaan Skenario A tidak diidentifikasi oleh E4 dan berstatus `[Asumsi]`.

---

### 4.5 Tabel E: Pembanding Baseline Univariat Otsu & Prediktor Konstan per Fold

| Lipatan | Kejadian Uji | Model / Pembanding | IoU Skenario (i) | IoU Skenario (ii) | Status terhadap Baseline Otsu Terbaik |
| :---: | :---: | :--- | :---: | :---: | :--- |
| Fold 0 | `asap_2019-09-05` | **E4 Skenario A (20 lk)** | 0.0347 ± 0.0106 | 0.0377 ± 0.0128 | Di bawah Otsu |
| Fold 0 | `asap_2019-09-05` | **E4 Skenario B (20 lk)** | 0.0510 ± 0.0085 | 0.0576 ± 0.0104 | Di bawah Otsu |
| Fold 0 | `asap_2019-09-05` | *Otsu B01 (Biru)* | 0.0770 | 0.0821 | Pembanding Standar |
| Fold 0 | `asap_2019-09-05` | *Otsu B03 (Merah)* | 0.0498 | 0.0504 | Pembanding Standar |
| Fold 0 | `asap_2019-09-05` | *Prediktor Konstan (Semua 1)* | 0.0286 | 0.0303 | Pembanding Standar |
| Fold 0 | `asap_2019-09-05` | *Prediktor Konstan (Semua 0)* | 0.0000 | 0.0000 | Pembanding Standar |
| Fold 1 | `asap_2019-09-14` | **E4 Skenario A (20 lk)** | 0.1192 ± 0.2014 | 0.1453 ± 0.2465 | Di bawah Otsu |
| Fold 1 | `asap_2019-09-14` | **E4 Skenario B (20 lk)** | 0.5885 ± 0.0116 | 0.8054 ± 0.0178 | Mengungguli Otsu |
| Fold 1 | `asap_2019-09-14` | *Otsu B01 (Biru)* | 0.4802 | 0.6438 | Pembanding Standar |
| Fold 1 | `asap_2019-09-14` | *Otsu B03 (Merah)* | 0.3842 | 0.4972 | Pembanding Standar |
| Fold 1 | `asap_2019-09-14` | *Prediktor Konstan (Semua 1)* | 0.2131 | 0.2800 | Pembanding Standar |
| Fold 1 | `asap_2019-09-14` | *Prediktor Konstan (Semua 0)* | 0.0000 | 0.0000 | Pembanding Standar |
| Fold 2 | `terkini_2026-10-23` | **E4 Skenario A (20 lk)** | 0.2752 ± 0.0366 | 0.3159 ± 0.0412 | Di bawah Otsu |
| Fold 2 | `terkini_2026-10-23` | **E4 Skenario B (20 lk)** | 0.2406 ± 0.0074 | 0.2756 ± 0.0095 | Di bawah Otsu |
| Fold 2 | `terkini_2026-10-23` | *Otsu B01 (Biru)* | 0.4082 | 0.5000 | Pembanding Standar |
| Fold 2 | `terkini_2026-10-23` | *Otsu B03 (Merah)* | 0.4718 | 0.5447 | Pembanding Standar |
| Fold 2 | `terkini_2026-10-23` | *Prediktor Konstan (Semua 1)* | 0.2441 | 0.2796 | Pembanding Standar |
| Fold 2 | `terkini_2026-10-23` | *Prediktor Konstan (Semua 0)* | 0.0000 | 0.0000 | Pembanding Standar |

---

### 4.6 Tabel F: Perbandingan Khusus E4 vs E1 pada Skenario B Fold 1

| Eksperimen | Anggaran Langkah | Seed 0 IoU(i) | Seed 1 IoU(i) | Seed 2 IoU(i) | Rata-rata IoU(i) (mean ± std) | Selisih terhadap Pilot (0,5885) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Pilot Resmi (Fase 1)** | 20 langkah | 0,5752 | 0,5939 | 0,5964 | **0,5885 ± 0,0116** | 0,0000 (Rujukan) |
| **E4 (Reproduksi Jalur Fase 1b)** | 20 langkah | 0.5752 | 0.5939 | 0.5964 | **0.5885 ± 0.0116** | 0.000026 (Lulus) |
| **E1 Fase 1b** | 100 langkah | 0.1030 | 0.1689 | 0.0149 | 0.0956 ± 0.0773 | -0.4929 (Penurunan Tajam) |
| **E1 Fase 1b** | 300 langkah | 0.0686 | 0.0938 | 0.1259 | 0.0961 ± 0.0287 | -0.4924 (Penurunan Tajam) |

---

## 5. Pembahasan dan Kesimpulan

### 5.1 Penetapan Keputusan Praregistrasi
Berdasarkan data kuantitatif terprogram:
1. **Skenario B Fold 1 Lolos 100%**: Ketiga seed pada Skenario B Fold 1 menghasilkan selisih $\Delta \text{IoU(i)}$ berturut-turut sebesar $0{,}000000$, $0{,}000026$, dan $0{,}000006$ terhadap rujukan pilot. Ketiganya di bawah ambang batas $0{,}05$.
2. **Kesesuaian 94,4% Lintas Skenario**: Dari 18 run yang dievaluasi, 17 run (94,4%) berada di dalam ambang toleransi $\le 0{,}05$. Satu run melampaui toleransi, yaitu `skenario_a_steps20_fold1_seed2` dengan $\Delta = 0{,}078597$.
3. **Kesimpulan Keputusan**: Aturan **Skenario Hasil 1** pada Bagian 8 `docs/PROTOKOL_FASE_1B.md` terpenuhi, karena mayoritas run Skenario B Fold 1 (3 dari 3 seed) berada dalam toleransi.

> [!NOTE]
> **Kesimpulan Resmi**: Sesuai Skenario Hasil 1 praregistrasi, penurunan performa pada 100 dan 300 langkah di Fase 1b E1 **disimpulkan secara deskriptif sebagai konsekuensi dari penambahan jumlah langkah gradien** (efek anggaran latih). Mekanisme penyebab (*over-optimization*, peluruhan fitur transfer, ketidakstabilan statistik berjalan BatchNorm, atau mekanisme lain) tetap berstatus **`[Asumsi]`**.

### 5.2 Temuan Terukur: Skenario B vs Skenario A
1. **Skenario B direproduksi hampir persis**: Seluruh 9 run Skenario B berada dalam toleransi, dengan selisih IoU(i) maksimum $0{,}000026$ (Tabel A). Fraksi prediksi pilot dan E4 juga berselisih paling banyak 0,0087 poin persentase, dan kesembilan kategori status degenerasi sama (Tabel D).
2. **Skenario A tidak direproduksi seketat Skenario B**: Fold 0 masih dalam toleransi (selisih maksimum $0{,}000124$), tetapi Fold 1 dan Fold 2 bergeser. Pada `skenario_a_steps20_fold1_seed2`, IoU(i) pilot $0{,}2732$ dan E4 $0{,}3518$, selisih $0{,}078597$, di luar toleransi $0{,}05$. Pada `skenario_a_steps20_fold1_seed0`, IoU(i) bergeser dari $0{,}0017$ ke $0{,}0059$ (selisih $0{,}004127$). Pada Fold 2, ketiga seed bergeser sekitar $0{,}01$ ($0{,}010171$; $0{,}011865$; $0{,}005776$).
3. **Skenario A Fold 1 bimodal**: Nilai IoU(i) E4 adalah $0{,}0000$, $0{,}0059$, dan $0{,}3518$ untuk seed 0, 1, dan 2 (pilot: $0{,}0017$, $0{,}0000$, $0{,}2732$). Fraksi prediksi E4 berturut-turut 1,80%, 0,15%, dan 25,31% (pilot: 1,08%, 0,31%, 48,78%).
4. **Sebab pergeseran tidak diklaim**: E4 tidak mengidentifikasi sebab pergeseran Skenario A. Nondeterminisme GPU atau perbedaan inisialisasi bobot acak berstatus **`[Asumsi]`** dan membutuhkan pengujian terpisah.

### 5.3 Apa yang Bisa dan Tidak Bisa Disimpulkan
- **Bisa Disimpulkan**: Pada anggaran 20 langkah, jalur kode `latih_himawari_langkah` di `pilot/fase1b.py` mereproduksi hasil pilot Skenario B dalam toleransi praregistrasi. Skenario A tidak direproduksi seketat Skenario B.
- **Tidak Bisa Disimpulkan**: E4 **tidak mengidentifikasi penyebab mikroskopis** mengapa model mengalami degradasi ketika langkah latih dinaikkan ke 100 atau 300. Hipotesis bahwa penurunan tersebut dipicu oleh pergeseran statistik berjalan (*running mean/variance*) pada layer BatchNorm, atau bahwa bobot pralatih SmokeViz mengalami *catastrophic forgetting* pada patch Himawari yang terbatas, tetap berstatus **`[Asumsi]`** yang membutuhkan investigasi lanjutan khusus (misal: analisis gradien atau pembekuan layer).
- **Batasan Cakupan Langkah**: E4 hanya menguji 20 langkah pada jalur kode Fase 1b. Run 100 dan 300 langkah pada jalur itu tidak diulang, sehingga perbedaan yang baru muncul pada langkah lebih dari 20 (misalnya penjadwalan, interval checkpoint, atau evaluasi) belum tersingkir.

---

## 6. Berkas Terkait

- Skrip Analisis Terprogram: [`eval/analisis_e4.py`](file:///C:/Users/ADMIN/upwind_e4_wt/eval/analisis_e4.py) (seluruh tabel dicetak ke stdout; tidak ada berkas keluaran tabel yang disimpan)
- Pengujian Unit Integritas: [`eval/test_analisis_e4.py`](file:///C:/Users/ADMIN/upwind_e4_wt/eval/test_analisis_e4.py)
- Dokumen Protokol & Addendum E4: [`docs/PROTOKOL_FASE_1B.md`](file:///C:/Users/ADMIN/upwind_e4_wt/docs/PROTOKOL_FASE_1B.md)
