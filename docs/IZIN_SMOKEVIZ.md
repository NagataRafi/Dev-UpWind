# Izin Penggunaan dan Lisensi Dataset SmokeViz (`IZIN_SMOKEVIZ.md`)

Dokumen ini mencatat status lisensi resmi dataset **SmokeViz** serta riwayat korespondensi email penulis yang diterima pemilik proyek Upwind. **Salinan email asli disimpan oleh pengguna di luar repositori ini.**

- **Status Berlaku:** **CC BY 4.0** (`diterima via email: 2026-12-16`, sekaligus terverifikasi pada halaman resmi `README.md` repositori GitHub penulis <https://github.com/reykoki/SmokeViz>; *catatan: belum ditemukan berkas lisensi di listing S3 bucket `noaa-gsl-experimental-pds`*)
- **Status Historis (Digantikan):** Izin riset akademik nonkomersial terbatas (`diterima: 2026-12-12`; digantikan sepenuhnya oleh pembaruan CC BY 4.0 tanggal 2026-12-16).
- **Bukti Korespondensi:** Balasan email penulis SmokeViz (disimpan pengguna di luar repo; tanpa mencantumkan alamat/nama pengirim selain nama penulis publik makalah).

---

## Pembaruan 2026-12-16: Lisensi CC BY 4.0 (Menggantikan Pembatasan Lama)

Berdasarkan email resmi penulis SmokeViz (diterima pengguna pada `2026-12-16 00:58 WIB`) dan telah terverifikasi identik dengan bagian `## License` pada repositori GitHub resmi <https://github.com/reykoki/SmokeViz> (diakses `2026-12-16`): **[Literatur]**

> "The SmokeViz dataset is released under the Creative Commons Attribution 4.0 International License (CC BY 4.0), to the extent that the dataset authors hold the relevant rights."
>
> "The dataset may be used, modified, and redistributed for academic, commercial, and operational applications in accordance with the license terms. Third-party materials remain subject to their respective terms of use."
>
> "If you use SmokeViz in your research, model development, or downstream applications, please cite the original SmokeViz publication."

Status halaman resmi dataset S3 (`https://noaa-gsl-experimental-pds.s3.amazonaws.com/?prefix=SmokeViz/&delimiter=/`, dibuka `2026-12-16`): listing bucket hanya menampilkan prefiks `SmokeViz/data/` dan `SmokeViz/truth/` tanpa berkas `LICENSE`/`README` tersendiri di tingkat S3; oleh karena itu keterangan CC BY 4.0 tercatat sebagai **diterima via email dan terverifikasi pada GitHub resmi `reykoki/SmokeViz`, namun belum tercantum di indeks S3 resmi dataset**.

Pembaruan CC BY 4.0 ini **secara resmi menggantikan** pembatasan "khusus riset akademik nonkomersial" dan "dilarang mendistribusikan ulang" dari korespondensi `2026-12-12`. Dataset SmokeViz tetap **tidak di-commit ke repositori GitHub Upwind** semata-mata karena kebijakan teknis repositori (ukuran data besar dan menjaga repositori tetap ringan), **bukan** karena larangan hukum.

---

## 1. Ringkasan Email Lama — 2026-12-12 [DIGANTIKAN oleh CC BY 4.0]

> [!NOTE]
> Bagian di bawah ini dipertahankan **hanya sebagai catatan historis** keputusan tertanggal `2026-12-12` dan telah **digantikan** oleh ketentuan lisensi CC BY 4.0 di atas per `2026-12-16`.

Ringkasan balasan email awal (`diterima: 2026-12-12`):
1. Boleh dipakai untuk riset dengan kredit dan sitasi kepada penulis dan makalah mereka. *(masih berlaku lewat syarat atribusi CC BY 4.0)*
2. `[Digantikan]` Izin terbatas riset akademik nonkomersial -> kini diperluas oleh CC BY 4.0 untuk aplikasi akademik, komersial, maupun operasional.
3. `[Digantikan]` Larangan distribusi ulang dataset asli -> kini diizinkan untuk dimodifikasi dan didistribusikan ulang sepanjang memenuhi syarat atribusi CC BY 4.0 (<https://creativecommons.org/licenses/by/4.0/>) dan ketentuan materi pihak ketiga (NOAA/GOES).

---

## 2. Cakupan Penggunaan Berlaku Sekarang (CC BY 4.0)

### Yang Diperbolehkan
- Menggunakan, memodifikasi, dan mendistribusikan ulang dataset SmokeViz untuk keperluan **akademik, komersial, maupun operasional** sesuai ketentuan **CC BY 4.0**.
- Pralatih model U-Net pada SmokeViz sebelum *fine-tuning* pada data Himawari-8/9 (`Skenario B` dan `Skenario C` pada `pilot/`).
- Membagikan **bobot pralatih**, paket turunan, dan menampilkan prediksi model pada **dasbor relawan** (`web/`).

### Kewajiban
- Memberikan atribusi yang sesuai kepada pencipta, tautan lisensi <https://creativecommons.org/licenses/by/4.0/>, serta menyatakan perubahan bila dataset dimodifikasi (contoh pada Upwind: paket konversi `uint8` untuk eksperimen Colab).
- Menyertakan sitasi resmi makalah SmokeViz pada riset, pengembangan model, maupun aplikasi hilir.
- Menghormati hak materi pihak ketiga yang mendasari dataset sesuai ketentuannya masing-masing.
- Kebijakan repositori GitHub Upwind tetap **tidak menyertakan** data mentah SmokeViz maupun bobot model di dalam repositori demi efisiensi ukuran dan batas Git.

---

## 3. Sitasi Resmi yang Wajib Dicantumkan

Diverifikasi langsung dari halaman resmi makalah NeurIPS 2025 (`https://neurips.cc/virtual/2025/poster/121682`, `HTTP 200`): **[Literatur]**

- **Judul:** *SmokeViz: A Large-Scale Satellite Dataset for Wildfire Smoke Detection and Segmentation*
- **Penulis:** Rey Koki, Michael McCabe, Dhruv Kedar, Josh Myers-Dean, Annabel Wade, Jebb Stewart, Christina Kumler-Bonfanti, Jed Brown
- **Venue & Tahun:** *Advances in Neural Information Processing Systems 38 (NeurIPS 2025)*, hlm. 46368-46401 (*published* `2025-09-19`)
- **URL Makalah:** `https://neurips.cc/virtual/2025/poster/121682`
- **URL Dataset:** `https://noaa-gsl-experimental-pds.s3.amazonaws.com/index.html#SmokeViz/`
- **DOI:** <https://doi.org/10.52202/085713-1383>

---

## 4. Usulan Penempatan Catatan Sitasi di Dasbor (`[Usulan desain]`)

> [!NOTE]
> Bagian ini hanya usulan desain pada dokumen; kode dasbor (`web/`) **tidak diubah** pada PR ini.

Pada mode **Hasil Model** (`?mode=model`, khususnya ketika pengguna memilih Skenario B atau C yang melibatkan pralatih SmokeViz), disarankan menampilkan catatan sitasi ringkas pada `FooterBar` (`web/src/components/FooterBar.tsx`) atau panel informasi mode model (`web/src/App.tsx` / `ModelControlBar.tsx`), misalnya:

> *"Pralatih model menggunakan dataset SmokeViz (Koki dkk., NeurIPS 2025, https://neurips.cc/virtual/2025/poster/121682); hanya prediksi model yang ditampilkan, dataset asli tidak didistribusikan ulang."*
