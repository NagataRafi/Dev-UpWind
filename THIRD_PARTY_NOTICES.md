# THIRD_PARTY_NOTICES.md — Atribusi dan Lisensi Pihak Ketiga

Catatan ini memuat lisensi, sumber, dan sifat penggunaan komponen pihak ketiga yang dipakai atau dirujuk oleh proyek ini. Setiap bagian mencantumkan status verifikasi (`TEVERIFIKASI` bila bersumber dari berkas yang dibuka pada sesi ini; `TIDAK TERVERIFIKASI` bila belum bisa diverifikasi di sesi ini).

---

## a. satpy (Apache License 2.0)

- **Sumber:** <https://github.com/pytroll/satpy>
- **Lisensi:** Apache License, Version 2.0, January 2004
- **Kutipan copyright dari README.rst** (sumber: <https://raw.githubusercontent.com/pytroll/satpy/main/README.rst>, dibuka 2026-11-22):

  > Copyright 2009 Satpy developers
  >
  > Licensed under the Apache License, Version 2.0 (the "License");
  > you may not use this file except in compliance with the License.
  > You may obtain a copy of the License at
  >
  >     http://www.apache.org/licenses/LICENSE-2.0

- **Berkas turunan dalam repo ini:** `pipeline/hsd_header.py`, `pipeline/olah_himawari_fm1.py`
- **Sifat penggunaan:** definisi dtype header HSD serta urutan pembacaan blok diadaptasi dari `satpy/readers/ahi_hsd.py`; logika parsing selebihnya ditulis sendiri.
- **Pernyataan perubahan:** nama konstanta dan fungsi berbeda (`BASIC/DATA/PROJ/NAV/CALB/IRCAL/VISCAL/SEG` alih-alih `_BASIC_INFO_TYPE/_DATA_INFO_TYPE/...`, `parse_header_full` alih-alih `_read_header`), hanya blok yang diperlukan saja yang dipertahankan, dan penanganan posisional disesuaikan untuk konteks FR-M1. Tidak ada komentar atau docstring satpy yang disalin kecuali pernyataan adaptasi.
- **Salinan lisensi lengkap:** `third_party/satpy-LICENSE-Apache-2.0.txt` (201 baris, SHA256 `C71D239DF91726FC519C6EB72D318EC65820627232B2F796219E87DCF35D0AB4`).
- **Status:** **TEVERIFIKASI** (LICENSE.txt dan README.rst dibuka secara langsung pada 2026-11-22; pyproject.toml juga mengonfirmasi `license = "Apache-2.0"`).

---

## b. Data Himawari-8/9 dari AWS Open Data

- **Sumber:** <https://registry.opendata.aws/noaa-himawari/> (diakses 2026-11-22)
- **Isi lisensi / syarat (kutip kata demi kata):**

  > Himawari data is produced and managed by JMA.
  >
  > NOAA and JMA request attribution for the use or dissemination of unaltered data.
  >
  > However, it is not permissible to state or imply endorsement by or affiliation with NOAA or JMA.
  >
  > If you modify these data, you may not state or imply that it is original, unaltered data.

- **Kalimat sitasi yang diminta:**

  > JMA Himawari-8/9 was accessed on 2026-10-23 from https://registry.opendata.aws/noaa-himawari.

  *Catatan:* tanggal `2026-10-23` dinyatakan oleh pemilik proyek sebagai tanggal akses Himawari AWS Open Data. Pencarian `git grep` pada `Changelog.md` dan `docs/` terhadap pola `"2026-10-23"` menghasilkan **186 kecocokan di 38 berkas**, namun sebagian besar merujuk pada nama adegan `terkini_2026-10-23` (bukan tanggal akses). Dua entri lain yang menyebut tanggal tersebut secara implisit adalah:
  - `v0.17 | 2026-10-23 17:15 WIB`: "Resolusi band divisifikasi dari header HSD yang terunduh".
  - `v0.21–v0.23 | 2026-10-23 19:40–20:40 WIB`: serangkaian perbaikan render untuk kasus `terkini_2026-10-23`.
  Tidak ditemukan baris lain yang menyatakan "diunduh pada / accessed on YYYY-MM-DD" selain penegasan pemilik proyek di atas.

- **Status:** **TEVERIFIKASI** (halaman registry.opendata.aws dibuka langsung).

---

## c. SmokeViz

- **Makalah:** <https://neurips.cc/virtual/2025/poster/121682> (diakses 2026-11-22)
- **Bucket S3:** <https://noaa-gsl-experimental-pds.s3.amazonaws.com/?prefix=SmokeViz/&delimiter=/> (Daftar prefix: hanya `SmokeViz/data/` dan `SmokeViz/truth/`; subprefiks tahun 2018–2023; `IsTruncated=false`. Tidak ada berkas README/LICENSE di tingkat teratas maupun subfolder data/ dan truth/. Hasil listing XML persis:

  ```xml
  <?xml version="1.0" encoding="UTF-8"?>
  <ListBucketResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/">
    <Name>noaa-gsl-experimental-pds</Name>
    <Prefix>SmokeViz/</Prefix>
    ...
    <CommonPrefixes><Prefix>SmokeViz/data/</Prefix></CommonPrefixes>
    <CommonPrefixes><Prefix>SmokeViz/truth/</Prefix></CommonPrefixes>
  </ListBucketResult>
  ```

  Sub-prefiks `data/` dan `truth/` hanya berisi folder tahun 2018–2023 masing-masing, tanpa berkas lisensi.
- **Penggunaan dalam proyek ini:** internal akademik, tanpa distribusi data mentah maupun bobot model turunan, sesuai ketentuan pada `docs/PANDUAN_PILOT_COLAB.md` (larangan distribusi data/bobot; hanya pemrosesan internal).
- **Penggunaan dalam proyek ini:** internal akademik; dilarang mendistribusikan data mentah, shard, maupun bobot terlatih turunan SmokeViz; tidak dibagikan di repo publik atau dashboard sebelum ada izin tertulis dari penulis. Data masukan sumber (produk NOAA) bersifat publik, tetapi status dataset hasil susunan SmokeViz tidak terverifikasi; jangan menulis domain publik.
- **Status:** **TIDAK ADA LISENSI DITEMUKAN; diperlakukan sebagai All Rights Reserved milik penulis SmokeViz (keputusan pemilik proyek 2026-11-22)**. Pertahankan bukti pemeriksaan: makalah NeurIPS <https://neurips.cc/virtual/2025/poster/121682> (diakses 2026-11-22) tidak memuat pernyataan lisensi; bucket S3 <https://noaa-gsl-experimental-pds.s3.amazonaws.com/?prefix=SmokeViz/&delimiter=/> hanya berisi prefix `SmokeViz/data/` dan `SmokeViz/truth/` tahun 2018–2023 (`IsTruncated=false`); tidak ada berkas README/LICENSE di tingkat manapun.

---

## d. segmentation-models-pytorch 0.6.0 (MIT)

- **Sumber PyPI:** <https://pypi.org/project/segmentation-models-pytorch/> (diakses 2026-11-22)
- **Lisensi:** MIT ("License expression: MIT")
- **Kutipan README:**
  > The project is primarily distributed under MIT License, while some files are subject to other licenses. Please refer to LICENSES and license statements in each file for careful check, especially for commercial use.
- **Berkas LICENSE (raw GitHub):** <https://raw.githubusercontent.com/qubvel-org/segmentation_models.pytorch/main/LICENSE>
  ```
  The MIT License

  Copyright (c) 2019, Pavel Iakubovskii

  Permission is hereby granted, free of charge, to any person obtaining a copy
  of this software and associated documentation files (the "Software"), to deal
  in the Software without restriction, including without limitation the rights
  to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
  copies of the Software, and to permit persons to whom the Software is
  furnished to do so, subject to the following conditions:

  The above copyright notice and this permission notice shall be included in
  all copies or substantial portions of the Software.

  THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
  IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
  FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
  AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
  LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
  OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
  THE SOFTWARE.
  ```
- **Status:** **TEVERIFIKASI** (PyPI metadata + LICENSE.raw dikonfirmasi pada 2026-11-22).

---

## e. torch (BSD-3-Clause)

- **Sumber:** <https://raw.githubusercontent.com/pytorch/pytorch/main/LICENSE> (diakses 2026-11-22)
- **Lisensi:** BSD-3-Clause
- **Kutipan kunci (baris tentang redistribusi dan penolakan jaminan):**

  > Redistribution and use in source and binary forms, with or without modification, are permitted provided that the following conditions are met:
  >
  > 1. Redistributions of source code must retain the above copyright notice, this list of conditions and the following disclaimer.
  >
  > 2. Redistributions in binary form must reproduce the above copyright notice, this list of conditions and the following disclaimer in the documentation and/or other materials provided with the distribution.
  >
  > 3. Neither the names of Facebook, Deepmind Technologies, NYU, NEC Laboratories America and IDIAP Research Institute nor the names of its contributors may be used to endorse or promote products derived from this software without specific prior written permission.
  >
  > THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS" AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT OWNER OR CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.

- **Status:** **TEVERIFIKASI** (LICENSE.txt dibaca langsung 2026-11-22).

---

## f. pyresample (LGPL-3.0)

- **Sumber:** <https://github.com/pytroll/pyresample>
- **Lisensi:** GNU Lesser General Public License v3.0 (spdx_id: `LGPL-3.0`)
- **Bukti:** hasil `gh api repos/pytroll/pyresample | jq .license.key` = `"lgpl-3.0"`; open_url = `https://api.github.com/licenses/lgpl-3.0`. Berkas `LICENSE.txt` di repository tersedia di <https://raw.githubusercontent.com/pytroll/pyresample/main/LICENSE.txt>.
- **Penggunaan di repo ini:** **tidak diimpor** oleh kode Python apa pun (`git grep -r "^import pyresample\|^from pyresample" -- pipeline/ eval/ pilot/ web/` kosong). Pyresample hanya masuk sebagai dependensi transitif melalui satpy jika dipakai.
- **Status:** **TEVERIFIKASI** (label GitHub API + berkas LICENSE.txt dapat diakses pada 2026-11-22).

---

## g. Dependensi Web dan Peta Dasar OpenStreetMap

Versi paket diambil dari `web/package-lock.json`; lisensi dibaca langsung dari `web/node_modules/<paket>/package.json` dan berkas lisensi masing-masing pada 2026-11-26:

| Paket | Versi (`package-lock.json`) | Lisensi (`package.json`) | Berkas Lisensi & Kutipan Singkat | Status |
| :--- | :--- | :--- | :--- | :--- |
| `react` | `18.3.1` | `MIT` | `web/node_modules/react/LICENSE`: `MIT License — Copyright (c) Facebook, Inc. and its affiliates.` | **TEVERIFIKASI** |
| `react-dom` | `18.3.1` | `MIT` | `web/node_modules/react-dom/LICENSE`: `MIT License — Copyright (c) Facebook, Inc. and its affiliates.` | **TEVERIFIKASI** |
| `leaflet` | `1.9.4` | `BSD-2-Clause` | `web/node_modules/leaflet/LICENSE`: `BSD 2-Clause License — Copyright (c) 2010-2023, Volodymyr Agafonkin; Copyright (c) 2010-2011, CloudMade` | **TEVERIFIKASI** |
| `vite` | `5.4.21` | `MIT` | `web/node_modules/vite/LICENSE.md`: `MIT License — Copyright (c) 2019-present, VoidZero Inc. and Vite contributors` | **TEVERIFIKASI** |
| `tailwindcss` | `3.4.19` | `MIT` | `web/node_modules/tailwindcss/LICENSE`: `MIT License — Copyright (c) Tailwind Labs, Inc.` | **TEVERIFIKASI** |
| `lucide-react` | `1.61.0` | `ISC` | `web/node_modules/lucide-react/LICENSE`: `ISC License — Copyright (c) 2026 Lucide Icons and Contributors` | **TEVERIFIKASI** |
| `typescript` | `5.9.3` | `Apache-2.0` | `web/node_modules/typescript/LICENSE.txt`: `Apache License, Version 2.0, January 2004` | **TEVERIFIKASI** |

### Peta Dasar OpenStreetMap (ODbL)

- **Sumber tile:** `https://tile.openstreetmap.org/{z}/{x}/{y}.png`
- **Lisensi & Atribusi:** Open Database License (`ODbL`), atribusi wajib `© Kontributor OpenStreetMap`
- **Jalur sumber di repositori:** `web/src/components/MapView.tsx` dan `web/src/components/ModelMapView.tsx` (atribusi `&copy; Kontributor OpenStreetMap`, disertai tombol `"Tanpa peta dasar"` untuk mode offline tanpa tile eksternal).

---

## h. NASA FIRMS (LANCE / ESDIS Full & Open Data)

- **Sumber:** <https://www.earthdata.nasa.gov/data/tools/firms/faq> dan <https://firms.modaps.eosdis.nasa.gov/api/> (diakses 2026-11-30)
- **Kebijakan Lisensi:** NASA Earth Science Full & Open Data Policy (tanpa lisensi restriktif; domain terbuka dengan atribusi)
- **Kutipan ketentuan atribusi (verbatim dari FIRMS FAQ):**
  > NASA promotes full and open sharing of data and we encourage publication of imagery from FIRMS; when doing so for image captions, please cite it as "NASA FIRMS" and also consider including a direct link to the imagery in FIRMS to allow others to explore the imagery.
  >
  > For acknowledgment in scientific journals, please use: "We acknowledge the use of imagery from the NASA LANCE FIRMS (https://earthdata.nasa.gov/firms), part of the NASA Earth Science Data and Information System (ESDIS)."
- **Penggunaan di repo ini:** `pipeline/unduh_hotspot_firms.py` (unduhan titik panas VIIRS/MODIS via Area CSV API) dan desain modul `docs/DESAIN_TITIK_PANAS_HULU.md`.
- **Status:** **TEVERIFIKASI** (halaman resmi NASA Earthdata/FIRMS dibuka 2026-11-30).

---

## i. Copernicus Climate Change Service (ERA5 & ERA5-Land via CDS)

- **Sumber:**
  - ERA5 hourly data on single levels: <https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels?tab=overview> (DOI: `10.24381/cds.adbb2d47`, diakses 2026-11-29)
  - ERA5-Land hourly data: <https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land?tab=overview> (DOI: `10.24381/cds.e2161bac`, diakses 2026-11-30)
  - Panduan atribusi CDS: <https://confluence.ecmwf.int/display/CKB/How+to+acknowledge+and+cite+a+Climate+Data+Store+%28CDS%29+catalogue+entry+and+the+data+published+as+part+of+it> (diakses 2026-11-30)
- **Lisensi:** `CC-BY licence` (Copernicus Licence)
- **Kutipan atribusi wajib (verbatim dari Copernicus Knowledge Base):**
  > [Generated using/Contains modified] Copernicus Climate Change Service information [year]. Neither the European Commission nor ECMWF is responsible for any use that may be made of the Copernicus information or data it contains.
- **Sifat penggunaan:** Data angin historis/reanalisis ($u, v$ 10 m dan tingkat tekanan) khusus untuk evaluasi retrospektif (latensi ~5 hari); dirujuk dalam `docs/DESAIN_TITIK_PANAS_HULU.md`.
- **Status:** **TEVERIFIKASI** (halaman CDS & Confluence ECMWF dibuka 2026-11-29/2026-11-30).

---

## j. Open-Meteo (Data API CC BY 4.0 vs Kode Server AGPLv3)

- **Sumber:** <https://open-meteo.com/en/licence> dan <https://open-meteo.com/en/terms> (diakses 2026-11-30)
- **Lisensi Data API:** Creative Commons Attribution 4.0 International (`CC BY 4.0`) untuk penggunaan non-komersial (<10.000 panggilan/hari, <5.000/jam, <600/menit).
- **Lisensi Kode Sumber Server:** GNU Affero General Public License v3 (`AGPLv3` or any later version). **Sesuai AGENTS.md Aturan 11, kode sumber server Open-Meteo DILARANG disalin ke repositori ini; proyek hanya memanggil API data publiknya.**
- **Kutipan atribusi wajib (verbatim dari halaman Licence):**
  > API data are offered under Attribution 4.0 International (CC BY 4.0)
  >
  > You must include a link next to any location Open-Meteo data are displayed, for example:
  > `<a href="https://open-meteo.com/">Weather data by Open-Meteo.com</a>`
- **Sifat penggunaan:** Sumber data vektor angin prakiraan dan arsip ($u, v$ 10 m) untuk rancangan *Smoke-to-Source* (`docs/DESAIN_TITIK_PANAS_HULU.md`, `web/src/components/FooterBar.tsx`).
- **Status:** **TEVERIFIKASI** (halaman Licence dan Terms dibuka 2026-11-30).

---

## Catatan umum

- Semua kutipan lisensi di atas diambil dari sumber yang dibuka langsung pada 2026-11-22 melalui URL yang tercantum; tidak ada klaim yang diperoleh dari ingatan.
- Untuk komponen yang berstatus **TIDAK TERVERIFIKASI**, penulis merekomendasikan pemilik proyek menelusuri makalah asli (DOI/supplement) atau menghubungi作者的 untuk klarifikasi lebih lanjut sebelum distribusi publik.
