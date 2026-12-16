# Pemberitahuan Data dan Lisensi Pihak Ketiga (`DATA_NOTICE.md`)

> **English Summary:** This repository contains **code and documentation only**, licensed under the [MIT License](LICENSE). It does **not** include or redistribute the SmokeViz dataset, raw Himawari-8/9 satellite files, or third-party trained model weights. SmokeViz is used strictly for non-commercial academic research under written author permission (`docs/IZIN_SMOKEVIZ.md`), and users must obtain the original dataset directly from its official source. Third-party satellite, fire-hotspot, weather, and map data remain subject to their respective licenses and attribution requirements detailed below and in [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md).

---

## 1. Cakupan Lisensi Repositori

- **Kode sumber dan dokumentasi** buatan proyek Upwind di repositori ini dilisensikan di bawah **[MIT License](LICENSE)**.
- Lisensi MIT **tidak mencakup** bobot model hasil pelatihan anggota tim maupun data **SmokeViz**.
- Repositori ini **tidak memuat dan tidak mendistribusikan**:
  - Dataset **SmokeViz** (berkas TIFF mentah, *shard* turunan, maupun paket olahan).
  - Data mentah satelit **Himawari-8/9** atau arsip `.npz`/`.DAT.bz2`.
  - **Bobot model** hasil pelatihan anggota tim maupun pihak ketiga (`.pt` / `.pth`).

---

## 2. Dataset SmokeViz

- **Izin Penggunaan ([`docs/IZIN_SMOKEVIZ.md`](docs/IZIN_SMOKEVIZ.md)):** Penulis SmokeViz telah memberikan izin tertulis kepada pemilik proyek (`diterima: 2026-12-12`) untuk:
  1. Penggunaan dalam **riset akademik nonkomersial**, termasuk pralatih (*pretraining*) U-Net sebelum *fine-tuning* pada adegan Himawari proyek Upwind.
  2. Pembagian bobot pralatih dan dasbor relawan yang menampilkan prediksi, asalkan mencantumkan kredit dan sitasi resmi.
- **Larangan Redistribusi:** Dataset asli SmokeViz **tidak boleh didistribusikan ulang** melalui repositori ini maupun salinan pihak ketiga. Pengguna lain yang ingin mereproduksi eksperimen SmokeViz harus mengambil dataset langsung dari sumber resminya dan mematuhi ketentuan penulis:
  - **Sumber Resmi Dataset:** <https://noaa-gsl-experimental-pds.s3.amazonaws.com/index.html#SmokeViz/>
- **Sitasi Resmi Wajib (persis sesuai [`docs/IZIN_SMOKEVIZ.md`](docs/IZIN_SMOKEVIZ.md)):**
  - **Judul:** *SmokeViz: A Large-Scale Satellite Dataset for Wildfire Smoke Detection and Segmentation*
  - **Penulis:** Rey Koki, Michael McCabe, Dhruv Kedar, Josh Myers-Dean, Annabel Wade, Jebb Stewart, Christina Kumler-Bonfanti, Jed Brown
  - **Venue & Tahun:** NeurIPS 2025 (*published* `2025-09-19`)
  - **URL Makalah:** <https://neurips.cc/virtual/2025/poster/121682>
  - **URL Dataset:** <https://noaa-gsl-experimental-pds.s3.amazonaws.com/index.html#SmokeViz/>
  - **DOI:** `[Belum Diverifikasi]` *(tidak tercantum pada halaman poster NeurIPS yang dibuka)*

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
