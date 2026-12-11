# Izin Penggunaan Dataset SmokeViz (`IZIN_SMOKEVIZ.md`)

Dokumen ini mencatat izin tertulis dari penulis dataset **SmokeViz** yang diterima melalui balasan email oleh pemilik proyek Upwind. **Salinan email asli disimpan oleh pengguna di luar repositori ini.**

- **Status Izin:** Diterima (`diterima: [isi pengguna]`)
- **Bukti Korespondensi:** Balasan email penulis SmokeViz (disimpan pengguna di luar repo; tanpa mencantumkan alamat/nama pengirim di repositori publik).

---

## 1. Ringkasan Butir Izin yang Diterima

Berdasarkan balasan email penulis SmokeViz yang disampaikan oleh pengguna:

1. Boleh dipakai untuk riset dengan kredit dan sitasi kepada penulis dan makalah mereka.
2. Izin penuh untuk riset akademik nonkomersial, termasuk pralatih (*pretraining*) U-Net sebelum *fine-tuning* pada adegan Himawari proyek Upwind.
3. Boleh membagikan bobot pralatih dan dasbor relawan yang menampilkan prediksi, asalkan mencantumkan sitasi dan **dataset aslinya TIDAK didistribusikan ulang**.

---

## 2. Cakupan Penggunaan (Yang Boleh & Yang Tidak Boleh)

### Yang Diperbolehkan
- Penggunaan dataset SmokeViz untuk riset akademik nonkomersial.
- Pralatih model U-Net pada SmokeViz sebelum *fine-tuning* pada data Himawari-8/9 (`Skenario B` dan `Skenario C` pada `pilot/`).
- Membagikan **bobot pralatih** dan menampilkan prediksi model pada **dasbor relawan** (`web/`), dengan syarat wajib mencantumkan kredit dan sitasi resmi makalah SmokeViz.

### Yang Dilarang
- **Mendistribusikan ulang dataset asli SmokeViz** (berkas TIFF mentah dari `noaa-gsl-experimental-pds`, *shard* turunan, maupun salinan paket dataset) ke repositori publik, Kaggle, atau pihak ketiga.
- Penggunaan komersial di luar riset akademik nonkomersial tanpa izin terpisah dari penulis.

---

## 3. Sitasi Resmi yang Wajib Dicantumkan

Diverifikasi langsung dari halaman resmi makalah NeurIPS 2025 (`https://neurips.cc/virtual/2025/poster/121682`, `HTTP 200`): **[Literatur]**

- **Judul:** *SmokeViz: A Large-Scale Satellite Dataset for Wildfire Smoke Detection and Segmentation*
- **Penulis:** Rey Koki, Michael McCabe, Dhruv Kedar, Josh Myers-Dean, Annabel Wade, Jebb Stewart, Christina Kumler-Bonfanti, Jed Brown
- **Venue & Tahun:** NeurIPS 2025 (*published* `2025-09-19`)
- **URL Makalah:** `https://neurips.cc/virtual/2025/poster/121682`
- **URL Dataset:** `https://noaa-gsl-experimental-pds.s3.amazonaws.com/index.html#SmokeViz/`
- **DOI:** `[Belum Diverifikasi]` *(tidak tercantum pada halaman poster NeurIPS yang dibuka)*

---

## 4. Usulan Penempatan Catatan Sitasi di Dasbor (`[Usulan desain]`)

> [!NOTE]
> Bagian ini hanya usulan desain pada dokumen; kode dasbor (`web/`) **tidak diubah** pada PR ini.

Pada mode **Hasil Model** (`?mode=model`, khususnya ketika pengguna memilih Skenario B atau C yang melibatkan pralatih SmokeViz), disarankan menampilkan catatan sitasi ringkas pada `FooterBar` (`web/src/components/FooterBar.tsx`) atau panel informasi mode model (`web/src/App.tsx` / `ModelControlBar.tsx`), misalnya:

> *"Pralatih model menggunakan dataset SmokeViz (Koki dkk., NeurIPS 2025, https://neurips.cc/virtual/2025/poster/121682); hanya prediksi model yang ditampilkan, dataset asli tidak didistribusikan ulang."*
