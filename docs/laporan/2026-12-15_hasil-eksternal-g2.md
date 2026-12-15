# Hasil Evaluasi Eksternal Gelombang 2 (`dataset_g2_v3`, 2026-12-15)

Laporan ini mendokumentasikan hasil eksekusi evaluasi eksternal **Skenario A** (U-Net ResNet18 dilatih dari nol pada seluruh 18 *patch* berlabel Gelombang 1 selama `300` langkah gradien untuk `3` *seed*: `0, 1, 2`) terhadap dataset eksternal terkurasi **`dataset_g2_v3`** (`3` adegan aktif Kalimantan Tengah; `riau_2019-08-12` dikecualikan).

> **Sumber Angka:** Seluruh angka Skenario A di bawah berasal dari hasil eksekusi Kaggle oleh pemilik proyek menggunakan [`pilot/eval_eksternal_g2_kaggle.ipynb`](../../pilot/eval_eksternal_g2_kaggle.ipynb) pada langkah akhir pra-registrasi (`langkah 300`, tanpa pemilihan langkah pada data uji). Angka pembanding **Otsu B01** dan **C2 (`argmax`)** berasal dari pengukuran tanpa pelatihan di [`docs/laporan/2026-12-12_dataset-g2-v3.md`](2026-12-12_dataset-g2-v3.md). **[Terukur]**

---

## 1. Tabel Hasil Evaluasi Eksternal (`Langkah 300`, `3 Seed`, Mean ± SD Antar-Seed)

Simpangan baku (`SD`) pada Skenario A dihitung antar-*seed* (`n = 3`) pada mozaik `460x640` dan **hanya mencerminkan variansi inisialisasi/pelatihan antar-*seed***, bukan variansi antar-adegan. Pasangan skenario evaluasi: `(i)` *ragu = bukan asap* dipasangkan dengan `(i)`, dan `(ii)` *ragu diabaikan* dipasangkan dengan `(ii)`. Untuk adegan negatif (`kalteng_2019-10-18`), IoU tidak terdefinisi dan hanya piksel positif palsu yang dilaporkan.

| Adegan | Skenario A IoU (i) (mean ± SD) | Skenario A IoU (ii) (mean ± SD) | Otsu B01 (i) / (ii) | C2 `argmax` (i) / (ii) |
| :--- | :---: | :---: | :---: | :---: |
| `kalteng_2019-09-24` | `0.1112 ± 0.0917` | `0.1120 ± 0.0927` | `0.0329` / `0.0331` | `0.0367` / `0.0370` |
| `kalteng_2019-10-18` *(negatif)* | Positif palsu: `58906.3 ± 49966.9` px (`20.01%`) | *(sama; IoU tak terdefinisi)* | Positif palsu: `81582` px (`27.7113%`) | Positif palsu: `77225` px (`26.2313%`) |
| `kalteng_2023-10-02` | `0.0291 ± 0.0381` | `0.0301 ± 0.0399` | `0.1793` / `0.2024` | `0.0785` / `0.0845` |
| **Rata-rata 2 positif** | **`0.0701 ± 0.0387`** | **`0.0711 ± 0.0388`** | **`0.1061` / `0.1177`** | **`0.0576` / `0.0607`** |

---

## 2. Kesimpulan Jujur dan Terbatas

1. **Kinerja absolut rendah dan positif palsu tinggi pada semua metode:** Ketiga metode yang diuji (**Otsu B01**, **C2** *zero-shot* tanpa penyesuaian, dan **Skenario A** dari nol) seluruhnya menghasilkan rata-rata IoU `≤ 0.12` pada dua adegan positif serta tingkat positif palsu **`20–30%`** pada adegan awan tanpa asap (`kalteng_2019-10-18`).
2. **Tidak ada urutan peringkat metode yang dapat dinyatakan:** Dengan ukuran sampel hanya `2` adegan positif dan `1` adegan negatif, ditambah simpangan baku antar-*seed* Skenario A yang sebanding dengan nilai rata-ratanya (serta SD yang hanya mewakili variansi *seed*, bukan variansi adegan), tidak ada klaim bahwa satu metode mengungguli metode lainnya secara umum.
3. **Batas atas realistis dari kesepakatan manusia:** Kesepakatan antar-penganotasi pada dua adegan positif terkurasi (`IoU` rata-rata `0.6725` ≈ `0.67`, [`docs/laporan/2026-12-12_kurasi-anotasi-g2.md`](2026-12-12_kurasi-anotasi-g2.md)) menunjukkan bahwa kesenjangan antara skor metode saat ini (`≤ 0.12`) dan konsistensi anotasi manusia masih sangat lebar.
4. **Caveat eksperimen:**
   - Terdapat perbedaan proyeksi dan *resampling* antara raster latih Gelombang 1 (`dataset_p3a_fisik_v3`, pemotongan persegi tanpa rektifikasi per piksel) dan raster uji Gelombang 2 (`dataset_g2_v3` dari `dataset_p3c_fisik_v1`, georeferensi terkoreksi `pipeline/navigasi_ahi.py`).
   - Evaluasi hanya mencakup `3` adegan Kalimantan Tengah, sementara adegan Riau (`riau_2019-08-12`) dikecualikan berdasarkan pemeriksaan citra sehingga belum ada validasi wilayah Riau.
   - Eksperimen *fine-tuning* bobot model kolaborator (`B2`/`A2`) maupun Skenario B/C berbasis bobot pralatih SmokeViz belum dijalankan pada evaluasi eksternal ini, sehingga **tidak ada klaim** mengenai manfaat atau kegagalan bobot pralatih tersebut setelah *fine-tuning* pada data Himawari terkoreksi.

---

## 3. Keterbatasan dan Pekerjaan Lanjutan

Keterbatasan utama evaluasi ini terletak pada sempitnya cakupan kejadian (hanya tiga adegan Kalimantan Tengah tanpa keterwakilan Riau), ketidakcocokan *pipeline* georeferensi antara data latih Gelombang 1 dan data uji Gelombang 2, serta tingginya kerentanan seluruh metode terhadap awan terang tanpa asap. Pekerjaan lanjutan perlu memprioritaskan penambahan lebih banyak adegan negatif berawan tanpa asap untuk menguji dan menekan laju positif palsu, penyelarasan raster latih Gelombang 1 ke georeferensi terkoreksi diikuti adjudikasi anotasi pada area ambigu (khususnya `kalteng_2023-10-02` yang memiliki `16.453` piksel ragu), pengujian Skenario B/C serta *fine-tuning* menggunakan bobot *pretrain* secara terkontrol, dan pengumpulan adegan berlabel baru untuk validasi wilayah Riau tanpa mengasumsikan peningkatan skor sebelum diukur.
