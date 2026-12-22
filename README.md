<p align="center">
  <img src="docs/assets/logo-upwind.svg" alt="Logo Upwind" width="120" />
</p>

<h1 align="center">Upwind</h1>

<p align="center">
  Pemantau asap karhutla dan titik panas hulu asap
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/github/license/NagataRafi/Dev-UpWind" alt="Lisensi MIT" /></a>
  <a href="https://github.com/NagataRafi/Dev-UpWind/releases"><img src="https://img.shields.io/github/v/release/NagataRafi/Dev-UpWind" alt="Rilis Terbaru" /></a>
  <img src="https://img.shields.io/badge/status-akademik--eksperimental-orange" alt="Status Akademik Eksperimental" />
  <img src="https://img.shields.io/badge/Python-3.14.7-3776AB?logo=python&logoColor=white" alt="Python 3.14.7" />
  <img src="https://img.shields.io/badge/TypeScript-5.6.3-3178C6?logo=typescript&logoColor=white" alt="TypeScript 5.6.3" />
  <img src="https://img.shields.io/badge/React-18.3.1-61DAFB?logo=react&logoColor=black" alt="React 18.3.1" />
  <img src="https://img.shields.io/badge/Vite-5.4.10-646CFF?logo=vite&logoColor=white" alt="Vite 5.4.10" />
  <img src="https://img.shields.io/badge/Leaflet-1.9.4-199900?logo=leaflet&logoColor=white" alt="Leaflet 1.9.4" />
  <img src="https://img.shields.io/badge/Himawari--9-JMA%20%2F%20NOAA%20AWS-0284c7" alt="Himawari-9 JMA/NOAA AWS Open Data" />
  <img src="https://img.shields.io/badge/NASA%20FIRMS-VIIRS%20NOAA--20%20%26%2021-dc2626" alt="NASA FIRMS VIIRS NOAA-20 dan 21" />
  <img src="https://img.shields.io/badge/Open--Meteo-CC%20BY%204.0-0ea5e9" alt="Open-Meteo CC BY 4.0" />
  <img src="https://img.shields.io/badge/SmokeViz-CC%20BY%204.0-16a34a" alt="SmokeViz CC BY 4.0" />
</p>

<p align="center">
  <a href="docs/RINGKASAN_AKHIR.md">Ringkasan Akhir</a> ·
  <a href="docs/DIAGRAM_PROSES.md">Diagram Proses</a> ·
  <a href="docs/Pelajari.md">Panduan</a> ·
  <a href="LICENSE">Lisensi</a>
</p>

> **English Summary:** **Upwind** is an early-stage **research prototype** for monitoring peatland wildfire smoke in **Riau** and **Central Kalimantan (Kalteng)**, Indonesia, using geostationary **Himawari-8/9 AHI** imagery, **NASA FIRMS** active-fire hotspots, and **Open-Meteo** 10 m wind vectors to rank potential upwind smoke sources (*Smoke-to-Source*). **Status:** Evaluated only on 3 Wave-1 LOEO scenes and 3 Wave-2 external scenes (`dataset_g2_v3`, 2 positive + 1 cloud-only negative in Central Kalimantan; Riau excluded). Across Wave-1 LOEO and Wave-2 external evaluation, all tested segmentation methods (deterministic Otsu, zero-shot SmokeViz-pretrained C2, and scratch U-Net A) remain limited (Wave-2 mean IoU ≤ 0.12 with 20–30% false positives on the smoke-free cloud scene; no method ranking can be claimed). Experimental Smoke-to-Source ranking is qualitatively demonstrated on two scenes, is unstable under parameter cutoff variations without ground-truth burn-scar accuracy, and offers an experimental one-shot script (`pipeline/jalankan_terkini.py`) backed by an unvalidated Otsu B01 mask. **Not for operational use or causal attribution.**

---

## Tampilan Dasbor

![Tampilan dasbor ringkas mode hasil model pada adegan historis Kalteng dengan spanduk atas, baris metrik IoU ringkas, tombol Rincian tertutup, dan footer ringkas](docs/assets/dasbor-model.png)
*(1) Hasil model pada adegan historis (data nyata; kartu metrik dan atribusi lengkap dilipat di balik tombol `Rincian` dan `Atribusi lengkap`)*

| | |
| :---: | :---: |
| ![Tampilan dasbor ringkas mode studi kasus peringkat titik panas hulu asap eksperimental Kalimantan Tengah dengan tombol informasi adegan i tertutup dan baris ringkas ber-chip](docs/assets/dasbor-hulu.png) | ![Tampilan dasbor ringkas mode rancangan operasional DATA CONTOH wilayah Riau dengan kartu ringkas tertutup dan linimasa](docs/assets/dasbor-rancangan.png) |
| *(2) Studi kasus peringkat hulu G2, eksperimental, tombol `i` & `Rincian` tertutup* | *(3) Rancangan operasional, `DATA CONTOH`, bukan hasil* |

> **Peringatan:** Topeng asap pada sistem ini belum tervalidasi dan tidak untuk keputusan operasional maupun atribusi kausal (lihat [`docs/KETERBATASAN_DAN_ETIKA.md`](docs/KETERBATASAN_DAN_ETIKA.md)). Untuk rincian ketersediaan aset statis tiap mode pada build produksi maupun server pengembangan, lihat [`docs/laporan/2026-12-18_aset-statis-dasbor.md`](docs/laporan/2026-12-18_aset-statis-dasbor.md).

---

## Status dan Hasil (Jujur & Terukur)

Upwind berstatus **prototipe riset akademik** (bukan sistem peringatan operasional). Ringkasan lengkap dan rujukan berkas tersedia di [`docs/RINGKASAN_AKHIR.md`](docs/RINGKASAN_AKHIR.md):

- **Data berlabel terbatas (hanya Kalimantan Tengah):** Eksperimen baru mencakup **3 adegan Gelombang 1** (`18` *patch* `256x256`, LOEO 3 lipatan × 3 *seed*) dan **3 adegan evaluasi eksternal Gelombang 2** (`dataset_g2_v3`: `2` adegan positif + `1` adegan awan negatif, `18` *patch* `256x256`; kesepakatan antar-penganotasi `v3` IoU `0,6725` pada `2` positif); adegan Riau dikecualikan sehingga **belum ada validasi wilayah Riau**.
- **Evaluasi LOEO Gelombang 1 ([`docs/laporan/2026-11-22_ringkasan-fase1-1b.md`](docs/laporan/2026-11-22_ringkasan-fase1-1b.md)):** Pada pilot 20 langkah gradien, pelatihan dari nol (*Skenario A*) maupun pralatih SmokeViz + *fine-tuning* (*Skenario B*) masih di bawah *baseline* Otsu pada Lipatan 0 dan Lipatan 2 (*Skenario B* hanya melampaui Otsu pada Lipatan 1), sedangkan *zero-shot* (*Skenario C* dan *Skenario C2*, [`docs/laporan/2026-12-11_c2-model-rekan.md`](docs/laporan/2026-12-11_c2-model-rekan.md)) berada di bawah Otsu di ketiga lipatan.
- **Evaluasi Eksternal Gelombang 2 ([`docs/laporan/2026-12-15_hasil-eksternal-g2.md`](docs/laporan/2026-12-15_hasil-eksternal-g2.md)):** Ketika Skenario A dilatih pada seluruh 18 *patch* Gelombang 1 (`300` langkah, `3` *seed*) dan diuji pada `dataset_g2_v3`, ketiga metode (**Otsu B01**, **C2** tanpa penyesuaian, dan **Skenario A**) seluruhnya menghasilkan rata-rata IoU **`≤ 0,12`** (A: `(i) 0,0701 ± 0,0387`, `(ii) 0,0711 ± 0,0388`; Otsu B01: `0,1061` / `0,1177`; C2: `0,0576` / `0,0607`, jauh di bawah kesepakatan manusia `IoU ≈ 0,67`) serta positif palsu **`20–30%`** pada adegan awan tanpa asap (`kalteng_2019-10-18`). Dengan hanya 2 adegan positif + 1 negatif dan SD antar-*seed* sebesar rata-rata (plus perbedaan *resampling* G1 vs G2; Skenario B/C pada G2 terkoreksi belum diuji), **tidak ada urutan keunggulan metode yang dapat diklaim**.
- **Peringkat Hulu Asap & Analisis Sensitivitas ([`docs/laporan/2026-12-16_studi-kasus-hulu.md`](docs/laporan/2026-12-16_studi-kasus-hulu.md), [`docs/laporan/2026-12-16_sensitivitas-hulu.md`](docs/laporan/2026-12-16_sensitivitas-hulu.md), [`docs/laporan/2026-12-18_sebaran-topeng.md`](docs/laporan/2026-12-18_sebaran-topeng.md)):** Modul inti murni `pipeline/smoke_to_source.py` telah diuji secara kualitatif pada `2` adegan positif G2 v3 (`22` dan `6` kandidat; tanpa kebenaran dasar *burn scars*). Uji sensitivitas menunjukkan himpunan kandidat **tidak stabil** terhadap batas keras jendela waktu, bukaan sudut, maupun penurunan kecepatan angin (`0` kandidat bila jendela dipersempit menjadi `±6 jam` pada `2019-09-24` atau angin `-50%` pada `2023-10-02`), sedangkan `skala_jarak` paling stabil terhadap identitas Top-1 (`Spearman ρ ≥ 0,8286`). Selain itu, jarak sentroid–tepi hulu pada kedua adegan studi kasus (`143 km > d_maks 120 km` dan `122 km > d_maks 56 km`) melampaui jangkauan transport `d_maks` sehingga titik acuan tunggal `tepi_hulu` tidak mewakili satu gumpalan asap; antarmuka web kini menampilkan peringatan sebaran topeng otomatis menggunakan ambang `d_maks`.
- **Rantai Satu-Kali Terkini & Dasbor Eksperimental ([`docs/PANDUAN_TERKINI.md`](docs/PANDUAN_TERKINI.md)):** `pipeline/jalankan_terkini.py` menyambungkan Himawari-9 S3 terbaru, topeng sementara **Otsu B01 tidak tervalidasi**, Open-Meteo Forecast, dan FIRMS NRT (`NOAA-20/21`, `days=2` kemarin + hari ini UTC disaring 24 jam). Tab **Hulu Asap Terkini (eksperimental)** menjadi tampilan awal bila `web/public/hulu/terkini*.json` tersedia dan valid (jika tidak ada, dasbor jatuh ke mode **Hasil Model**, bukan `mock`). Uji awal memakai `days=1` (`2026-12-16`) sempat mengembalikan `0` hotspot karena jendela hanya mencakup tanggal UTC berjalan; setelah perbaikan `days=2` + saringan 24 jam (`PR #80`) pada scene `2026-12-16T07:10:00Z` tercatat **Kalteng** latensi `19,67` menit, fraksi Otsu `37,08%`, `150` mentah → `86` masuk (`28` dalam `±12j`, `0` lolos), dan **Riau** latensi `17,32` menit, fraksi Otsu `42,64%`, `4` mentah → `4` masuk (`0` dalam `±12j`, `0` lolos).
- **Tanpa klaim operasional:** Seluruh keluaran model, peringkat hulu, dan dasbor berstatus perkiraan riset untuk kajian akademik dan **wajib diverifikasi manusia**.

---

## Arsitektur Ringkas

Mengikuti pemisahan lapisan pada [`ARSITEKTUR.md`](ARSITEKTUR.md) dan [`docs/BAHAN_PAPER_ARSITEKTUR.md`](docs/BAHAN_PAPER_ARSITEKTUR.md):

1. **Lapisan Data & Citra (`pipeline/`):** Pengunduhan dan praolah data satelit **Himawari-8/9 AHI** (AWS Open Data, proyeksi CGMS/JMA di [`pipeline/navigasi_ahi.py`](pipeline/navigasi_ahi.py)), titik panas **NASA FIRMS** (`VIIRS_NOAA20_NRT` + `VIIRS_NOAA21_NRT`), vektor angin 10 m **Open-Meteo**, pemeringkatan hulu [`pipeline/smoke_to_source.py`](pipeline/smoke_to_source.py), serta skrip satu-kali [`pipeline/jalankan_terkini.py`](pipeline/jalankan_terkini.py).
2. **Lapisan Model & Evaluasi (`pilot/`, `eval/`):** Segmentasi asap memakai `smp.Unet` (`ResNet18`, BCE + Dice), baseline univariat **Otsu (B01/B03)**, skrip evaluasi mozaik `460x640` dua konvensi (`ragu=255` bukan asap vs diabaikan), serta uji konsistensi/kesepakatan/sensitivitas.
3. **Lapisan Antarmuka (`web/`):** Dasbor React + TypeScript + Vite + Leaflet (`OpenStreetMap`) dengan 4 tab mode (`Hulu Asap Terkini`, `Hasil Model`, `Hulu Asap`, `Rancangan Operasional` berpenanda `is_mock`).
4. **Pemantauan API (`tools/uji_api/`):** Pemeriksaan kesehatan, skema, dan kesegaran data API eksternal (`uji_api.py`, `pantau_api.py`, `ringkas_pantau.py`).

---

## Struktur Folder

| Jalur | Peran |
| :--- | :--- |
| [`pipeline/`](pipeline/) | Pengambilan data Himawari-8/9 & FIRMS, georektifikasi (`navigasi_ahi.py`), pembuat komposit/dataset, pemeringkatan hulu, dan alur terkini |
| [`pilot/`](pilot/) | Model U-Net (`model.py`), dataset & skrip latih pilot (`latih.py`), kurva belajar (`plot_kurva.py`), tabel arsitektur (`cetak_tabel_unet.py`) |
| [`eval/`](eval/) | Metrik segmentasi, evaluasi mozaik LOEO, skrip evaluasi *zero-shot* (`evaluasi_c2.py`), studi kasus & sensitivitas hulu, dan uji unit |
| [`web/`](web/) | Aplikasi dasbor web (`React` + `TypeScript` + `Vite` + `Leaflet`) |
| [`tools/`](tools/) | Utilitas uji dan pemantauan API (`tools/uji_api/`) |
| [`docs/`](docs/) | Dokumentasi teknis, ringkasan akhir, keterbatasan/etika, [`docs/Pelajari.md`](docs/Pelajari.md), diagram proses, aset visual, dan laporan |
| [`third_party/`](third_party/) | Salinan lisensi komponen pihak ketiga |
| [`mock/`](mock/) | Generator data contoh untuk pengembangan antarmuka |

---

## Menjalankan

### Backend Python & Alur Terkini (Satu-Kali)
```bash
# 0a. Pasang dependensi minimal jalur satu-kali terkini (tanpa torch)
pip install -r requirements-terkini.txt

# 0b. Atau pasang dependensi dasar + tes penuh (tambahkan torch sesuai platform bila menjalankan pilot/)
pip install -r requirements.txt

# 1. Jalankan seluruh uji unit & konsistensi offline (uji berbasis D:/upwind_data otomatis di-skip bila data lokal tidak ada)
python -m pytest eval/ pilot/ tools/ -q

# 2. Cetak ringkasan tensor & parameter U-Net pilot
python -m pilot.cetak_tabel_unet

# 3. Uji kesehatan API publik (tambahkan FIRMS_MAP_KEY di env untuk ikut menguji FIRMS)
python tools/uji_api/uji_api.py --semua --lewati dasbor

# 4. Jalankan rantai satu-kali terkini (tulis JSON di luar Git; baca FIRMS_MAP_KEY dari env)
python -m pipeline.jalankan_terkini --wilayah kalteng --out web/public/hulu/terkini_kalteng.json
```

### Dasbor Web (`web/`)
```bash
cd web
npm install
npm run dev       # Jalankan server pengembangan lokal (melayani /data dan /hasil-model)
npm run build     # Bangun berkas produksi TypeScript + Vite
```

Panduan penjadwalan server (contoh *crontab* non-aktif) tersedia di [`docs/PANDUAN_TERKINI.md`](docs/PANDUAN_TERKINI.md), sedangkan pelatihan penuh Colab/Kaggle dijelaskan di [`docs/KURVA_BELAJAR.md`](docs/KURVA_BELAJAR.md).

---

## Dokumentasi, Data, dan Lisensi

- **Ringkasan Akhir Proyek:** [`docs/RINGKASAN_AKHIR.md`](docs/RINGKASAN_AKHIR.md)
- **Keterbatasan, Etika & Kewajiban Verifikasi:** [`docs/KETERBATASAN_DAN_ETIKA.md`](docs/KETERBATASAN_DAN_ETIKA.md)
- **Panduan Eksekusi Terkini (Satu-Kali):** [`docs/PANDUAN_TERKINI.md`](docs/PANDUAN_TERKINI.md)
- **Panduan Teknis Lengkap:** [`docs/Pelajari.md`](docs/Pelajari.md)
- **Pemberitahuan Data & Ketentuan Eksternal:** [`DATA_NOTICE.md`](DATA_NOTICE.md)
- **Atribusi & Lisensi Pihak Ketiga:** [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md)
- **Panduan Kontribusi:** [`CONTRIBUTING.md`](CONTRIBUTING.md)
- **Lisensi Kode & Dokumentasi:** [`LICENSE`](LICENSE) (MIT License)

---

## Tim Peneliti

- Muhammad Rafi Nagata Afendi
- Ferdilan Ramadhani

---

## Sitasi

Apabila merujuk repositori perangkat lunak ini dalam karya ilmiah, gunakan metadata sitasi resmi pada [`CITATION.cff`](CITATION.cff).

Untuk dataset acuan pra-latih **SmokeViz** (lisensi **CC BY 4.0**, <https://creativecommons.org/licenses/by/4.0/>, [`docs/IZIN_SMOKEVIZ.md`](docs/IZIN_SMOKEVIZ.md); data dan bobot model tidak disertakan di repositori ini dan dapat diunduh langsung dari <https://noaa-gsl-experimental-pds.s3.amazonaws.com/index.html#SmokeViz/>), sertakan sitasi resmi penulisnya:

> Rey Koki, Michael McCabe, Dhruv Kedar, Josh Myers-Dean, Annabel Wade, Jebb Stewart, Christina Kumler-Bonfanti, Jed Brown (2025). *SmokeViz: A Large-Scale Satellite Dataset for Wildfire Smoke Detection and Segmentation*. *Advances in Neural Information Processing Systems 38 (NeurIPS 2025)*, hlm. 46368-46401. <https://neurips.cc/virtual/2025/poster/121682> (DOI: <https://doi.org/10.52202/085713-1383>).
