# Kajian Read-Only Notebook Referensi Penulis SmokeViz (`2026-12-16`)

- **Repositori yang Dikaji:** <https://github.com/reykoki/Smoke_Semantic_Segmenation_Learning_Notebook/tree/c3058075cbcf5392c44983b4d5d7725590ccb356> *(catatan: ejaan resmi repositori penulis memakai `Segmenation`)* **[Literatur]**
  - Bab 1 (Dataset): <https://github.com/reykoki/Smoke_Semantic_Segmenation_Learning_Notebook/blob/c3058075cbcf5392c44983b4d5d7725590ccb356/SmokeViz_Chapter_1_Dataset.ipynb>
  - Bab 2 (Deep Learning): <https://github.com/reykoki/Smoke_Semantic_Segmenation_Learning_Notebook/blob/c3058075cbcf5392c44983b4d5d7725590ccb356/SmokeViz_Chapter_2_Deep_Learning.ipynb>
  - Berkas Lisensi: <https://github.com/reykoki/Smoke_Semantic_Segmenation_Learning_Notebook/blob/c3058075cbcf5392c44983b4d5d7725590ccb356/LICENSE> (`HTTP 200`)
- **Atribusi Lisensi Repositori Referensi:** `MIT License`, `Copyright (c) 2023 Rey` (selaras dengan [`THIRD_PARTY_NOTICES.md`](../../THIRD_PARTY_NOTICES.md) Bagian k).
- **Status Penyalinan & Eksekusi:** **tidak ada kode disalin** ke repositori Upwind (terverifikasi 0 kecocokan `SmokeDataset`, `plot_densities_from_processed_data`, `define_model`, dan `data_dict.pkl` di `pipeline/`, `eval/`, `pilot/`, `web/`). Notebook pihak ketiga ini **tidak dijalankan**, berkas `.pkl` (`data_dict.pkl`) **tidak pernah diunduh atau dimuat**, dan angka laporan evaluasi sebelumnya tidak diubah.

---

## 1. Ringkasan Pertanyaan Kajian (`Q1–Q6`)

Seluruh ringkasan di bawah dirumuskan ulang dengan kalimat sendiri berdasarkan pemeriksaan langsung sel-sel notebook pada commit `c3058075cbcf5392c44983b4d5d7725590ccb356` (`[Literatur]`):

### Q1. Masukan Satelit, Kanal, Proyeksi, dan Komposit
- **Sumber dan kanal (`CH1 C8`):** Menggunakan data penginderaan jauh GOES ABI Level-1b *Radiance* (`ABI-L1b-RadC`, interval 5 menit dalam format netCDF4) pada tiga pita: `C01` (*Blue* 0,47 µm, resolusi 1 km), `C02` (*Red* 0,64 µm, resolusi 0,5 km), dan `C03` (*Veggie NIR* 0,865 µm, resolusi 1 km).
- **Komposit dan proyeksi (`CH1 C10–C15, C17, C24`; `CH2 C7, C8`):** Pembacaan dan penyusunan citra memanfaatkan pustaka SatPy dengan nama komposit `['cimss_true_color_sunz_rayleigh']` pada proyeksi *Lambert Conformal Conic* (`ccrs.LambertConformal(central_longitude=262.5, central_latitude=38.5)`). Saluran hijau dibentuk secara sintetis dari gabungan pita merah, biru, dan *veggie* melalui `get_RGB` / `get_enhanced_image`, lalu disimpan dan disusun dalam urutan kanal **`R, G, B`** (`CH2 C8`).

### Q2. Praproses Tensor dan Normalisasi Intensitas
- **Cara baca dan penskalaan (`CH2 C20, C24`):** Kelas dataset kustom `SmokeDataset` membaca citra `.tif` melalui `skimage.io.imread(..., plugin='tifffile')` dan menerapkan transformasi `transforms.Compose([transforms.ToTensor()])`.
- **Rentang numerik (`CH2 C20, C24`):** `transforms.ToTensor()` membagi nilai piksel `uint8` `[0, 255]` dengan `255` menjadi tipe titik ambang pada rentang **`[0, 1]`**, menghasilkan tensor berukuran `[batch, 3, 256, 256]` (contoh sampel tunggal `[1, 3, 256, 256]`). **Tidak ada pengurangan *mean* maupun pembagian *standard deviation* (*mean/std normalization*)** dan **tidak ada standardisasi per kanal**.

### Q3. Pengodean Target / Label Kepadatan Asap
- **Skema tiga kanal (*thermometer encoding*) (`CH2 C9`):** Alih-alih memakai vektor *one-hot* empat kelas eksklusif, notebook Bab 2 memetakan tiga tingkat kepadatan asap menggunakan *thermometer encoding* biner tiga kanal:
  - `Light` → `[0, 0, 1]`
  - `Medium` → `[0, 1, 1]`
  - `Heavy` → `[1, 1, 1]`

### Q4. Arsitektur Model dan Eksplorasi Lanjutan
- **Model utama notebook (`CH2 C26–C27`):** Menggunakan `segmentation_models_pytorch` (`smp.create_model`) dengan arsitektur **`PSPNet`**, *encoder* **`timm-efficientnet-b0`**, `encoder_weights=None` (pelatihan dari bobot awal acak tanpa bobot ImageNet), `in_channels=3`, dan `classes=3`.
- **Alternatif arsitektur yang disarankan (`CH2 C57`):** Pada sel latihan penutup Bab 2, penulis menyarankan pengguna mencoba arsitektur segmentasi lain dari `smp` seperti **`Unet`** atau **`DeepLabV3`**.

### Q5. Fungsi Kerugian, Pengoptimal, Jadwal Pelatihan, dan Pembagian Data
- **Fungsi kerugian (`CH2 C37–C38`):** Memakai `BCEWithLogitsLoss` yang dihitung terpisah untuk setiap kanal kepadatan lalu dijumlahkan dengan bobot ketebalan: `loss = 3*heavy_loss + 2*med_loss + low_loss`.
- **Pengoptimal & hiperparameter pelatihan (`CH2 C37–C38, C42–C50`):** `Adam` dengan `lr=5e-3`, `batch_size=4`, `n_epochs=5`. *Checkpoint* terbaik disimpan berdasarkan *validation loss* terendah (tidak terlihat penjadwal *learning rate* terpisah dalam sel pelatihan utama).
- **Pembagian data latih/validasi (`CH2 C20` / `data_dict.pkl`):** Daftar berkas dan pembagian *split* dimuat langsung dari berkas `data_dict.pkl`; rasio ataupun kriteria pengelompokan spasial/temporal pembagian tidak dijabarkan di dalam sel kode notebook. *(Sesuai aturan keamanan proyek Upwind, berkas `.pkl` tersebut tidak pernah diunduh atau dimuat.)*

### Q6. Fungsi Aktivasi Inferensi dan Metrik Evaluasi
- **Ambang biner dan metrik (`CH2 C31, C34`):** Logit keluaran model dikonversi melalui `torch.sigmoid(pred) > 0.5`. Evaluasi `compute_iou` dihitung secara terpisah untuk masing-masing tingkat kepadatan `['Heavy', 'Medium', 'Low']` menggunakan rasio irisan per gabungan `(pred + true == 2).sum() / (pred + true >= 1).sum()`.

---

## 2. Implikasi untuk Evaluasi Skenario C2

Hasil kajian notebook referensi ini memberi konteks penting bagi evaluasi *zero-shot* **Skenario C2** (`eval/evaluasi_c2.py`, [`docs/laporan/2026-12-11_c2-model-rekan.md`](2026-12-11_c2-model-rekan.md), [`docs/laporan/2026-12-12_dataset-g2-v3.md`](2026-12-12_dataset-g2-v3.md)) tanpa mengubah satu pun angka laporan sebelumnya:

1. **Dukungan terhadap asumsi skala intensitas `[0, 1]` tanpa *mean/std*:** Notebook referensi resmi SmokeViz secara eksplisit menggunakan `transforms.ToTensor()` (`uint8 / 255 → [0, 1]`) tanpa *mean/std* ImageNet (`CH2 C20, C24`). Hal ini selaras dengan asumsi penskalaan `[0, 1]` tanpa *mean/std* yang dipakai dalam `eval/evaluasi_c2.py`.
2. **Perbedaan komposit dan radiometri masukan tetap ada:** Masukan resmi SmokeViz adalah komposit GOES ABI `cimss_true_color_sunz_rayleigh` dengan koreksi hamburan Rayleigh, saluran hijau sintetis dari `C03` (*veggie NIR*), dan proyeksi Lambert Conformal Conic (`CH1 C8–C24`). Sementara itu, evaluasi C2 pada Himawari AHI menggunakan komposit `R=B03, G=B02, B=B01` (`max_ref=0.75, gamma=1.2`) tanpa koreksi Rayleigh dan tanpa saluran sintetis (`[Asumsi]`). Oleh karena itu, perbedaan respons spektral/kecerahan antar-komposit tetap menjadi sumber *domain shift* yang masuk akal.
3. **Perbedaan arsitektur dan formulasi kelas antara notebook penulis dan model rekan (`C2`):**
   - Notebook referensi penulis: `PSPNet` + `timm-efficientnet-b0`, `classes=3` (*thermometer encoding* `Light/Medium/Heavy`), `BCEWithLogitsLoss` berbobot, aktivasi inferensi `sigmoid`.
   - *Checkpoint* model rekan pada Skenario C2 (`best_unet_smokeviz.pth`): `smp.Unet` + `efficientnet-b4`, `classes=4` (`0=Background, 1=Light, 2=Medium, 3=Heavy`), dievaluasi dengan `argmax` / `softmax`.
   - Karena arsitektur dan skema kelas pada *checkpoint* rekan jelas berasal dari skrip pelatihan yang dimodifikasi dari notebook pembelajaran tersebut, kepastian urutan kanal (`RGB` vs `BGR`) dan pra-pemrosesan tepat pada skrip rekan tetap berstatus menunggu konfirmasi rekan (bukan disimpulkan semata-mata dari notebook referensi ini).
