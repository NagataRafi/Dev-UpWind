# Audit Segmentasi Asap Himawari — Fase S0 (2026-12-26)

Analisis dan laporan saja (tanpa pelatihan model besar, tanpa perubahan kode produksi, tanpa penggabungan ke `main`). Cabang: `laptop1/segmentasi-audit` (basis `origin/main` `a56ed4d`). Skrip reproduksi: `scripts/segmentasi_audit/`. Laporan lengkap, 29 peta galat, 4 grafik fitur, CSV, JSON, dan arsip HTML resmi tersimpan di luar git pada `D:\upwind_data\laporan_lokal\segmentasi\`.

> **Batas kesimpulan:** Audit ini **tidak menyatakan metode terbaik atau "andal"**. Dengan hanya `2` adegan positif aktif pada `dataset_g2_v3`, seluruh angka evaluasi model saat ini bersifat deskriptif dengan IoU rendah (`≤ 0,12`) dan positif palsu awan tinggi (`20–30%`). Label klaim: `[Terukur]`, `[Literatur]`, `[Asumsi]`, `[Usulan desain]`, `[Belum Diverifikasi]`.

---

## 1. Inventaris Dataset, Band, dan Model `[Terukur]`

### 1.1 Dataset Segmentasi Asap

| Dataset | Berkas `.npz` | Adegan (Wilayah, Jam UTC) | Status Label / Pemisahan |
| :--- | :---: | :--- | :--- |
| `dataset_p3a_old_selip` / `dataset_p3a` / `p3a_fisik` / `p3a_fisik_v2` | 112/set | 8 G1 × (6 Kalteng + 8 Riau) | Warisan pra-perbaikan (`v2 vs v3` H8 `0,0`, H9 `0,8762` di B01–B04) |
| `dataset_p3a_fisik_v3` | 112 | 8 G1 (`03:00 UTC`; plus `04:00/06:00` 2019-09-14; H9 `terkini_2026-10-23`) | Georef lama (pra-`navigasi_ahi`). `awan_2019-01-15` (`37,0%` `<265K`) & `bersih_2019-10-15` (`20,7%` `<265K`, **bukan bebas awan**) belum beranotasi |
| `dataset_p3a_label_v1` | 18 | 3 pos Kalteng (`09-05`: 8.191/16.158; `09-14`: 61.101/68.527; `2026-10-23`: 69.998/36.412 pasti/ragu) | Anotator A & B (`anotasi_pilot`, 38 GeoJSON); `luar_bingkai=7.680`/adegan; LOEO 3-lipat |
| `dataset_p3b_fisik_v1` | 56 | 4 G2 (`kalteng_2019-09-24`, `2019-10-18`, `2023-10-02` `03:00`; `riau_2019-08-12` `04:00`) | Pra-`navigasi_ahi` (`p3b vs p3c` maks `0,8764`, mean `0,0857` di B01–B04) |
| `dataset_p3c_fisik_v1` | 56 | 4 G2 sama seperti `p3b` | Georef terkoreksi `navigasi_ahi.py`; `riau_2019-08-12` (8 patch): `B01 med=0,164`, `TB13 med=290,7 K`, `cold=5,4%` |
| **`dataset_g2_v3`** | **36** (18+18) | **3 Kalteng aktif:** `2019-09-24` (pos: 8.428/1.883), `2019-10-18` (neg: 0/46), `2023-10-02` (pos: 18.373/16.453) | A & B (B konfirmasi `2026-12-12`), `ragu=255`, `riau_2019-08-12` dikecualikan (`eval/daftar_pengecualian_g2.json`). **0 validasi Riau.** |
| `dataset_upwind_kaggle` | 186 | Salinan `v3` (112) + `label_v1` (18) + `p3c` (56) | Bundel uji eksternal |

Paket GeoJSON: `anotasi_pilot` (`38`), `anotasi_gelombang2` (`8`), `anotasi_gelombang2_v2` (`16`), `anotasi_gelombang2_v3` (`16`). Berkas lokal `D:\upwind_data\SmokeViz_UNet_2020.pth` (`237.447.851 B`) tidak dirujuk jalur evaluasi repo.

### 1.2 Band Himawari-8/9 (AHI) — Terpakai vs Belum Dipakai

Diverifikasi terhadap tabel resmi JMA (`https://www.data.jma.go.jp/mscweb/en/himawari89/space_segment/spsg_ahi.html`, diakses `2026-12-26`):
- **Diambil & diproses dataset (`pipeline/pembuat_dataset.py`):** **6 band pada `t0`** (`B01` 0,47 µm, `B02` 0,51 µm, `B03` 0,64 µm, `B04` 0,86 µm, `B07` 3,8853 H8 / 3,8289 H9 µm, `B13` 10,41 µm) + **`t-10, t-30, t-40`** untuk `B03, B04, B13` (15 kanal).
- **Pipeline lain:** `pipeline_h9.py` hanya membaca `B13`; `jalankan_terkini.py` hanya mengunduh **`B01, B02, B03`** (tanpa `B04/B07/B13`).
- **Belum dipakai (10/16 band):** `B05, B06, B08–B12, B14–B16` → fitur *split-window* `B13–B15`/`B13–B14` tidak tersedia secara lokal.

### 1.3 Model / Metode yang Pernah Dievaluasi

| Metode | Kode / Konfigurasi | Bobot Lokal | Komit |
| :--- | :--- | :--- | :--- |
| Otsu B01 & B03 | `eval/histogram_kelas.py` | Deterministik | `8fb64eb`, `479c236` |
| C2 (`smp.Unet` `efficientnet-b4`, 4 kelas, `epoch=5`) | `eval/evaluasi_c2.py` (`R=B03,G=B02,B=B01` `[Asumsi]`) | `D:\best_unet_smokeviz\best_unet_smokeviz` | `9c93745`, `479c236` |
| U-Net ResNet18 Pilot 20-step (A/B/C) & Fase 1b E0–E4 | `pilot/model.py`, `pilot/latih.py` | 42 `.pt` di `pilot_hasil/checkpoints/` (`21 *_final.pt`) | `2de65e1`, `d7a468f` |
| Skenario A Eksternal G2 (300 langkah, 3 seed) | `pilot/eval_eksternal_g2_kaggle.ipynb` | **Tidak ada di lokal** (Kaggle) | `8f53aa5`, `d327dfa` |

---

## 2. Reproduksi & Selang Kepercayaan `[Terukur]`

### 2.1 IAA & Reproduksi `dataset_g2_v3`

- **IAA `G2 v3` (`ragu=255`):** `2019-09-24` **`0,8174`** (κ `0,8962`), `2023-10-02` **`0,5276`** (κ `0,6601`), rata-rata 2 pos **`0,6725`** (Dice `0,7951`, κ **`0,7782`**), `2019-10-18` (neg) A=`0`/B=`46` px — **cocok persis**. Erratum `v2` (`ragu=asap`) terkonfirmasi: `0,0488 / 0,5276 / 0,0089` (mean `0,1951`, κ `0,2250`).
- **IAA `G1` (`anotasi_pilot`):** mentah/teregistrasi `0,3354/0,3364`, `0,4685/0,4714`, `0,6557/0,6578`. Awan dingin `<265K` di dalam GT = **`0`** pada semua adegan (`8.035 px` dingin di `asap_2019-09-14` seluruhnya di `mask_b`/`ragu=255`).

| Metode (`dataset_g2_v3`) | IoU (i) Lap / Repro (Δ) | IoU (ii) Lap / Repro (Δ) | FP Neg `2019-10-18` Lap / Repro (Δ) |
| :--- | :---: | :---: | :---: |
| Otsu B01 (mean 2 pos) | `0,1061 / 0,1061 (0,0)` | `0,1177 / 0,1178 (+0,0001)` | `27,7113% / 27,7113% (0,0)` |
| Otsu B03 (mean 2 pos) | `0,0928 / 0,0928 (0,0)` | `0,0994 / 0,0993 (-0,0001)` | `29,8057% / 29,8057% (0,0)` |
| C2 `argmax` (mean 2 pos) | `0,0576 / 0,0576 (0,0)` | `0,0607 / 0,0607 (0,0)` | `26,2313% / 26,2313% (0,0)` |
| Skenario A 300-step (Kaggle) | `0,0701` / cek arit. `0,07015` | `0,0711` / cek arit. `0,07105` | `20,01%` / cek `20,0089%` (SD seed `±16,97%`) |

Kontrol G1 belum beranotasi (`[Asumsi: 0 asap]`): `awan_2019-01-15` FP `38,21% / 39,18% / 38,82%`; `bersih_2019-10-15` FP `36,07% / 36,18% / 22,41%` (Otsu B01 / B03 / C2). Seluruh angka G1 pilot (`09-05`, `09-14`, `2026-10-23`) cocok 4 desimal.

### 2.2 Bootstrap 95% CI: Piksel vs Adegan (`dataset_g2_v3`, Skenario `i`)

| Metode | Bootstrap Piksel (588.800 px) | Bootstrap Adegan Eksak (`n=2`) | Lebar (Adegan vs Piksel) |
| :--- | :---: | :---: | :---: |
| Otsu B01 | `0,0922 [0,0911; 0,0935]` (`w=0,0024`) | `0,1061 [0,0384; 0,1738]` (`w=0,1354`) | **57× lebih lebar** |
| Otsu B03 | `0,0799 [0,0787; 0,0810]` (`w=0,0023`) | `0,0928 [0,0312; 0,1544]` (`w=0,1232`) | **53× lebih lebar** |
| C2 `argmax` | `0,0585 [0,0578; 0,0592]` (`w=0,0013`) | `0,0576 [0,0383; 0,0770]` (`w=0,0387`) | **29× lebih lebar** |
| Skenario A (mean laporan) | — | `0,0702 [0,0322; 0,1081]` (`w=0,0759`) | — |

**Dua adegan positif TIDAK cukup** untuk menarik kesimpulan peringkat atau signifikansi apa pun. Bahkan sebagai ilustrasi `G1+G2 (n=5)`, lebar CI tetap `0,1876–0,3120`.

---

## 3. Analisis Kegagalan & Proporsi `[Terukur]`

- **Strata darat/laut Kalteng** (`coast_ne10m.geojson`): `198.543 px` darat (`67,4%`), `95.857 px` laut (`32,6%`). Pada `kalteng_2019-09-24`, Otsu B01 salah menandai `91,4%` awan dingin dan `90,1%` hangat cerah (`B01≥0,35`), namun melewatkan `100,0%` asap redup (`B01<0,35`).
- **Artefak C2 `argmax`:** pada `kalteng_2023-10-02`, *patch* `p03` (barat daya laut) hampir seluruhnya `Background`, sedangkan 5 *patch* lainnya jenuh menjadi `smoke` (batas lurus di baris 204 / kolom 256).
- ***Sun glint*:** `0 px < 35°` pada seluruh adegan `03:00 UTC` (sudut laut `43,2°–63,2°`). Namun slot sore `asap_2019-09-14_0600` jatuh ke **`10,4°–19,9°`** (risiko tinggi jika dipakai nanti).

| Dekomposisi (`r=5 px`, `B01≥0,30`) | G2 `09-24` (OtsuB01 / C2) | G2 `10-18` Neg (OtsuB01 / C2) | G2 `2023-10-02` (OtsuB01 / C2) | G1 `09-14` (OtsuB01 / B20) |
| :--- | :---: | :---: | :---: | :---: |
| **(a) Awan/latar cerah FP** | `95,89% / 98,03%` | `100,00% / 99,97%` | `82,32% / 91,26%` | `35,07% / 15,97%` |
| **(b) Batas kabur (`≤5 px`, FP+FN)** | `1,97% / 0,95%` | `0,00% / 0,00%` | `3,32% / 1,12%` | `8,48% / 10,38%` |
| **(c) Tipis / interior FN (`>5 px`)** | `1,58% / 0,16%` | `0,00% / 0,00%` | `0,45% / 0,00%` | `7,56% / 4,69%` |
| **(e) Konflik label (`ragu` pred=1)** | `0,56% / 0,86%` | `0,00% / 0,03%` | **`13,91% / 7,62%`** | **`48,89% / 68,96%`** |
| **(d) Maks ΔIoU geser `±15 px`** | `+0,0082 / +0,0040` | N/A | `+0,0009 / +0,0047` | `+0,0029 / +0,0148` |

Sensitivitas `2023-10-02` Otsu B01 (`r=3/5/10`): batas `(b)` `2,40% → 3,32% → 4,31%`, total `(a)` tetap `81,77%–82,57%`.

---

## 4. Uji Sinyal Murah (*Leave-One-Scene-Out*, Tanpa Penyetelan) `[Terukur]`

33 fitur fisik dihitung hanya dari band lokal tersedia (`B01–B04, B07, B13` + `t-10/30/40` `B03,B04,B13`). Model NumPy/SciPy ringan (LogReg L2 & GBM kedalaman 2) **hanya untuk mengecek adanya sinyal**, bukan detektor jadi.

| Set Fitur (LOSO) | AUC Asap vs Awan (LR / GBM) | Mean IoU `thr=0,5` (LR / GBM) | FP Adegan Negatif (LR / GBM) |
| :--- | :---: | :---: | :---: |
| `G2 spec_only` (semua band lokal) | `0,9882 / 0,9935` | `0,3108 / 0,3910` | **`0,075% / 0,164%`** |
| `G2 spec_warm_cloud` (vs `TB13≥265K`, non-sirkular) | **`0,9846 / 0,9891`** | `0,3108 / 0,3910` | `0,075% / 0,164%` (awan hangat `0,367% / 0,034%`) |
| `G2 no_b13` (tanpa `B13`, bawa `B07`) | `0,9036 / 0,9356` | `0,2199 / 0,2889` | `0,463% / 0,871%` |
| `G2 vis_only` (`B01–B04` saja) | `0,8993 / 0,8722` | `0,1845 / 0,2575` | **`6,115% / 13,340%`** |
| `G1+ctrl spec_only` (`n=5`) | `0,8669 / 0,8565` | `0,3793 / 0,3762` | `4,234% / 3,121%` |
| `G1+ctrl no_b13` (`n=5`) | `0,6845 / 0,7634` | `0,2608 / 0,3332` | **`15,043% / 17,576%`** |
| **Lintas-dataset `G1 → G2` (`spec_only`)** | `0,9320–0,9919` / `0,9842–0,9909` | `0,1154–0,5713` / `0,1523–0,4591` | **`1,475% / 0,844%`** |

**Fitur pemisah teratas (G2 vs awan hangat `TB13≥265K, B01≥0,30`):** `B13_TB` (`0,9974`, sirkular parsial), **`B07_minus_B13` (`0,9848`, *d*=`-2,85`)**, **`B03_temporal_std` (`0,9662`)**, `B01_std5` (`0,9572`), `B03_std3` (`0,9520`), `B01_std3` (`0,9492`), `ratio_B02_B03` (`0,9483`), `ratio_B01_B03` (`0,9397`). **Catatan penting:** AUC piksel tinggi tidak otomatis menghasilkan IoU terkalibrasi baik (`kalteng_2019-09-24`: IoU@0,5 hanya `0,108–0,227`).

---

## 5. Kebutuhan Adegan & Sumber Label Lemah

### 5.1 Daya Statistik untuk `ΔIoU = 0,05` (`α=0,05`, 2-sisi, paired antar-adegan) `[Terukur]` `[Asumsi]`

Asumsi: normalitas selisih berpasangan per adegan; atenuasi memakai IAA `G2 v3` (`r=0,6725`). SD selisih empiris (`G1+G2 n=5`): `0,0569` (`OtsuB01 vs B03` → `13` adegan), `0,0810` (`OtsuB01 vs C2` → `23`), `0,0887` (`OtsuB03 vs C2` → `27`).

| `σ_d` | Paired 80% / 90% | Terkoreksi IAA `r=0,6725` (80%) | 2-sampel / lengan (80%) | `n` Negatif | Wilson 95% Atas (0 / 1 alarm) |
| :---: | :---: | :---: | :---: | :---: | :---: |
| `0,05` | 10 / 13 | 14 | 17 | 10 | `27,8% / 40,4%` |
| `0,08` | 23 / 29 | 32 | 42 | 15 | `20,4% / 29,8%` |
| `0,10` | 34 / 45 | 49 | 64 | 20 | `16,1% / 23,6%` |
| `0,12` | 48 / 63 | 70 | 92 | 30 | `11,4% / 16,7%` |
| `0,15` | 73 / 97 | 108 | 143 | 50 | `7,1% / 10,5%` |

### 5.2 Sumber Label Lemah / Tambahan (Diperiksa `2026-12-26`)

| Sumber | Status | Resolusi / Latensi | Lisensi & Kutipan Verbatim | URL Resmi |
| :--- | :---: | :--- | :--- | :--- |
| **JAXA Himawari L2ARP / L2WLF** | **`[Belum Diverifikasi]`** | — | Dialihkan ke pemeliharaan darurat (akses tak sah) | `https://www.eorc.jaxa.jp/ptree/` (→ `earth.jaxa.jp/service-status/en.html`) |
| **CAMS Forecasts** | Terverifikasi | Global `0.4°`, 1j/3j, harian `00/12 UTC` | `"This Licence is free of charge, worldwide, non-exclusive, royalty free and perpetual."` + wajib atribusi Copernicus (rev. 12) | `https://ads.atmosphere.copernicus.eu/datasets/cams-global-atmospheric-composition-forecasts` |
| **CAMS EAC4 Reanalysis** | Terverifikasi | Global `0.75°`, 3j, `2003–2025` (jeda 4–6 bln) | Sama (Copernicus Products rev. 12) | `https://ads.atmosphere.copernicus.eu/datasets/cams-global-reanalysis-eac4` |
| **NASA FIRMS** | Terverifikasi | Global MODIS `1km`, VIIRS `375m`, `"<3 hours (Global)"` | `"NASA promotes full and open sharing of data"` + wajib sitasi NASA LANCE FIRMS | `https://www.earthdata.nasa.gov/data/tools/firms/faq` |
| **Sentinel-5P `AER_AI`** | Sebagian (GEE) | `1113.2 m` (L3), nadir `3.5x7 km2`, 2 hari | `"The use of Sentinel data is governed by the Copernicus Sentinel Data Terms and Conditions."` (ESA 404 / CDSE 502) | `https://developers.google.com/earth-engine/datasets/catalog/COPERNICUS_S5P_NRTI_L3_AER_AI` |
| **MODIS `MCD19A2.061`** | Terverifikasi (GEE) | `1000 m` harian (`2000–2026`); latensi NRT `[Belum Diverifikasi]` | `"MODIS data and products from LP DAAC have no restrictions on subsequent use, sale, or redistribution."` (LP DAAC 503) | `https://developers.google.com/earth-engine/datasets/catalog/MODIS_061_MCD19A2_GRANULES` |
| **NOAA HMS Smoke** | Terverifikasi | **`North America` saja** (bukan Indonesia) | Tidak relevan untuk Indonesia | `https://www.ospo.noaa.gov/products/land/hms.html` |
| **BMKG Satelit** | Terverifikasi (dilarang) | Indonesia | `"Dilarang menggunakan program, skrip, agen pengumpul data, atau “robot” untuk tujuan pengambilan data otomatis, pemindaian, atau Scraping"` — **tidak dipakai tanpa izin** | `https://www.bmkg.go.id/ketentuan-penggunaan` |
| **SmokeViz** | Terverifikasi (repo) | Amerika Utara (GOES) | **CC BY 4.0** (DOI `10.52202/085713-1383`) | `THIRD_PARTY_NOTICES.md` |

---

## 6. Draf Protokol Evaluasi Terkunci S2 (`[Usulan desain]`)

- **Pemisahan data:** Berbasis tanggal/episode dan wilayah tanpa kebocoran, seluruh raster memakai `pipeline/navigasi_ahi.py`. Set `Uji Terkunci` tidak disentuh sebelum evaluasi tunggal dan wajib mencakup Riau serta adegan negatif berawan.
- **Satuan independen:** Adegan/episode (bukan piksel).
- **Metrik utama:** Mean/median IoU adegan positif (`i`), FP piksel pada adegan negatif berawan, dan alarm palsu tingkat adegan. **Sekunder:** IoU `(ii)`, Dice, Presisi, Recall tipis/tebal, AUC diagnostik, latensi, serta rincian per wilayah/sensor.
- **Uji statistik:** Bootstrap berstrata tingkat adegan (`≥10.000`), uji berpasangan Wilcoxon/permutasi vs baseline (`Otsu B01` & tabular multi-band), dan batas atas Wilson 95%.
- **Opsi ambang lulus/gagal (keputusan final di tangan pengguna):**

| Kriteria | Opsi A (Ketat) | Opsi B (Moderat) | Opsi C (Eksploratif) |
| :--- | :---: | :---: | :---: |
| Mean IoU positif (`i`) | `≥ 0,45` (CI bawah `≥ 0,35`) | `≥ 0,35` (CI bawah `≥ 0,25`) | `≥ 0,25` (`Δ ≥ 0,10` vs Otsu) |
| FP piksel negatif berawan | `≤ 2%` | `≤ 5%` | `≤ 10%` |
| Alarm palsu adegan (Wilson 95% atas) | `≤ 10%` | `≤ 20%` | `≤ 30%` (deskriptif) |
| Minimum uji terkunci (pos / neg) | `30 / 30` (termasuk Riau) | `20 / 20` (termasuk Riau) | `10 / 10` (Kalteng+Riau) |

- **Klaim diizinkan:** hasil deskriptif sesuai wilayah/sensor/jam yang diuji lengkap dengan CI tingkat adegan. **Dilarang:** klaim "andal", operasional, generalisasi ke Riau/jam sore (*glint* `<20°`) tanpa data uji, atau signifikansi dari `<10` adegan.

---

## 7. Penyimpangan & Pertanyaan Terbuka

**Penyimpangan:** (1) Bobot Kaggle Skenario A (300 langkah, 3 seed) absen lokal — hanya cek aritmetika mean; (2) Selisih pembulatan `±0,0001` pada mean IoU `(ii)` Otsu B01/B03 di laporan `2026-12-12`; (3) Bug awal skrip audit (bocor masker darat/laut & pemotongan `0,5→0` pada cache `c2_argmax`) telah diperbaiki dan dihitung ulang sebelum laporan ini; (4) `p3a v2 vs v3` H9 terukur `0,8762` (H8 `0,0`) dan `p3b vs p3c` maks `0,8764` / mean `0,0857` (B01–B04); (5) JAXA P-Tree dialihkan ke pemeliharaan darurat (`[Belum Diverifikasi]`), LP DAAC HTTP 503, ESA 404, CDSE 502; (6) `sklearn`/`lightgbm`/`xgboost`/`shapely` tidak terpasang sehingga model probe ditulis dalam NumPy/SciPy; (7) `B13_TB` bersifat sirkular parsial terhadap awan `<265K` sehingga ditambah uji awan hangat dan ablasi `no_b13`/`vis_only`; (8) `bersih_2019-10-15` tidak bebas awan.

**Pertanyaan terbuka untuk pengguna:** (1) Pilih opsi ambang S2 (A/B/C atau angka khusus); (2) Perluaskan akuisisi band ke `B05/B06/B14/B15` dan tambahkan `B04/B07/B13` ke `jalankan_terkini.py`?; (3) Proses ulang G1 memakai `pipeline/navigasi_ahi.py`?; (4) Konfirmasi praproses/jahitan *patch* `C2 argmax` (`p03` vs 5 *patch* lain) ke rekan pelatih; (5) Target jumlah anotasi (20–30 pos & 15–30 neg termasuk Riau); (6) Eksplorasi CAMS/FIRMS sebagai penyaring kandidat adegan; (7) Status arsip `D:\upwind_data\SmokeViz_UNet_2020.pth`.
