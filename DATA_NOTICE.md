# Pemberitahuan Data dan Lisensi Pihak Ketiga (`DATA_NOTICE.md`)

> **English Summary:** This repository contains **code and documentation only**, licensed under the [MIT License](LICENSE). It does **not** include the SmokeViz dataset, raw Himawari-8/9 satellite files, or trained model weights in order to keep the repository lightweight. SmokeViz is released under the **Creative Commons Attribution 4.0 International License (CC BY 4.0)** (`docs/IZIN_SMOKEVIZ.md`), allowing academic, commercial, and operational use, modification, and redistribution with proper attribution and citation; users can obtain the dataset from its official source. Third-party satellite, fire-hotspot, weather, and map data remain subject to their respective licenses and attribution requirements detailed below and in [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md).

---

## 1. Cakupan Lisensi Repositori

- **Kode sumber dan dokumentasi** buatan proyek Upwind di repositori ini dilisensikan di bawah **[MIT License](LICENSE)**.
- Lisensi MIT proyek ini **hanya mencakup kode dan dokumentasi** buatan proyek Upwind, dan **tidak mencakup** bobot model pihak ketiga maupun dataset eksternal seperti **SmokeViz** (yang memiliki lisensinya sendiri di bawah **CC BY 4.0**).
- Repositori ini **tidak menyertakan**:
  - Dataset **SmokeViz** (berkas TIFF mentah, *shard* turunan, maupun paket olahan) karena alasan ukuran berkas dan agar repositori tetap ringan (**bukan** karena larangan hukum).
  - Data mentah satelit **Himawari-8/9** atau arsip `.npz`/`.DAT.bz2`.
  - **Bobot model** hasil pelatihan anggota tim maupun pihak ketiga (`.pt` / `.pth`).

---

## 2. Dataset SmokeViz

- **Lisensi Resmi ([`docs/IZIN_SMOKEVIZ.md`](docs/IZIN_SMOKEVIZ.md)):** **Creative Commons Attribution 4.0 International License (CC BY 4.0)** (<https://creativecommons.org/licenses/by/4.0/>), dikonfirmasi melalui korespondensi penulis (`2026-12-16`, menggantikan catatan pembatasan nonkomersial `2026-12-12`) dan tercantum pada repositori GitHub resmi <https://github.com/reykoki/SmokeViz> *(catatan: berkas lisensi belum tercantum pada indeks S3 resmi)*.
- **Ketentuan Penggunaan & Redistribusi:** Dataset boleh digunakan, dimodifikasi, dan didistribusikan ulang untuk keperluan **akademik, komersial, maupun operasional**, dengan syarat wajib memberikan **atribusi CC BY 4.0** (kredit pencipta, tautan lisensi, indikasi perubahan seperti paket *uint8* untuk pralatih Colab), menyertakan sitasi resmi makalah SmokeViz, serta mematuhi ketentuan materi pihak ketiga yang mendasarinya.
- **Sumber Resmi Dataset:** <https://noaa-gsl-experimental-pds.s3.amazonaws.com/index.html#SmokeViz/> *(repositori Upwind tidak menyertakan berkas data karena ukuran; pengguna yang membutuhkan berkas asli dapat mengunduh dari sumber resmi atau salinan berlisensi CC BY 4.0 dengan atribusi yang sesuai)*.
- **Sitasi Resmi Wajib (persis sesuai [`docs/IZIN_SMOKEVIZ.md`](docs/IZIN_SMOKEVIZ.md)):**
  - **Judul:** *SmokeViz: A Large-Scale Satellite Dataset for Wildfire Smoke Detection and Segmentation*
  - **Penulis:** Rey Koki, Michael McCabe, Dhruv Kedar, Josh Myers-Dean, Annabel Wade, Jebb Stewart, Christina Kumler-Bonfanti, Jed Brown
  - **Venue & Tahun:** *Advances in Neural Information Processing Systems 38 (NeurIPS 2025)*, hlm. 46368-46401 (*published* `2025-09-19`)
  - **URL Makalah:** <https://neurips.cc/virtual/2025/poster/121682>
  - **URL Dataset:** <https://noaa-gsl-experimental-pds.s3.amazonaws.com/index.html#SmokeViz/>
  - **DOI:** <https://doi.org/10.52202/085713-1383>

---

## 3. Sumber Data Eksternal dan Atribusi Wajib

Ringkasan berikut dirujuk langsung dari [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md):

### a. JMA Himawari-8/9 (AWS Open Data)
- **Sumber:** <https://registry.opendata.aws/noaa-himawari/>
- **Ketentuan Atribusi:**
  > Himawari data is produced and managed by JMA. NOAA and JMA request attribution for the use or dissemination of unaltered data. However, it is not permissible to state or imply endorsement by or affiliation with NOAA or JMA. If you modify these data, you may not state or imply that it is original, unaltered data.
- **Catatan Proyek:** Data komposit atau olahan dari proyek ini **tidak boleh disebut** sebagai data asli Himawari yang belum diubah.

### b. NASA FIRMS (LANCE / ESDIS Full & Open Data)
- **Sumber:** <https://www.earthdata.nasa.gov/data/tools/firms/faq> dan <https://firms.modaps.eosdis.nasa.gov/api/>
- **Kebijakan Lisensi:** NASA Earth Science Full & Open Data Policy.
- **Atribusi yang Diminta:**
  > We acknowledge the use of imagery from the NASA LANCE FIRMS (https://earthdata.nasa.gov/firms), part of the NASA Earth Science Data and Information System (ESDIS).

### c. Open-Meteo
- **Sumber:** <https://open-meteo.com/en/licence> dan <https://open-meteo.com/en/terms>
- **Lisensi Data API:** Creative Commons Attribution 4.0 International (`CC BY 4.0`) untuk penggunaan non-komersial (<10.000 panggilan/hari, <5.000/jam, <600/menit).
- **Atribusi Wajib:** Menyertakan tautan `<a href="https://open-meteo.com/">Weather data by Open-Meteo.com</a>` di dekat tampilan data Open-Meteo.
- **Catatan Kode Server:** Kode sumber server Open-Meteo berlisensi `AGPLv3` dan **tidak disalin** ke repositori ini; proyek hanya memanggil API data publiknya.

---

## 4. Rujukan Lengkap

Daftar lengkap seluruh dependensi perangkat lunak pihak ketiga beserta kutipan lisensinya (`satpy` Apache-2.0, `segmentation-models-pytorch` MIT, `torch` BSD-3-Clause, `react`/`vite`/`tailwindcss` MIT, `leaflet` BSD-2-Clause, OpenStreetMap `ODbL`, Copernicus `ERA5` CC-BY) tersedia di **[`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md)**.
