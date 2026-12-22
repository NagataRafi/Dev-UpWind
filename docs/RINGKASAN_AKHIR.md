# Ringkasan Akhir Proyek Upwind (Prototipe Riset)

Dokumen ini disusun sebagai ringkasan ringkas dan jujur untuk dosen pembimbing. Seluruh angka dikutip langsung dari berkas laporan di repositori atau berkas keluaran uji langsung yang tercatat, tanpa mengklaim akurasi atau keunggulan metode di luar data yang diukur.

---

## a. Tujuan dan Permintaan Dosen Pembimbing

Mengacu pada [`Tujuan.md`](../Tujuan.md) (arahan `22 Oktober 2026`), proyek **Upwind** bertujuan membangun prototipe segmentasi kabut asap berbasis citra satelit geostasioner Himawari-8/9 dengan pembaruan **kurang dari 24 jam** (target rancangan internal `< 60` menit pada siang hari), disertai pemeringkatan kandidat titik panas **hulu asap** (*smoke-to-source*) dan **dasbor web untuk relawan serta tim satgas** di wilayah studi Riau dan Kalimantan Tengah.

---

## b. Hal yang Berhasil Beserta Bukti Terukur

1. **Pipeline data & georeferensi terkoreksi:** Pengolahan berkas biner HSD menjadi albedo terkalibrasi dan suhu kecerahan (`dataset_p3a_fisik_v3`, `112` *patch*; `docs/DIAGRAM_PROSES.md`), rektifikasi kisi `0,01°` CGMS/JMA [`pipeline/navigasi_ahi.py`](../pipeline/navigasi_ahi.py) yang menghilangkan pergeseran raster lama (`~10 km` di Kalteng pada `dataset_p3c_fisik_v1`, `56` *patch*; [`docs/laporan/2026-11-07_registrasi-label.md`](laporan/2026-11-07_registrasi-label.md)), serta migrasi pengambilan NASA FIRMS NRT ke `VIIRS_NOAA20_NRT` dan `VIIRS_NOAA21_NRT` pasca penghentian `VIIRS_SNPP_NRT` pada `2026-11-02 13:00 UTC` ([`docs/DAFTAR_API.md`](DAFTAR_API.md)).
2. **Pemantauan API 24 jam (`docs/laporan/2026-12-08_ringkasan-pantau-api.md`):** Pengukuran lokal mencatat keberhasilan `himawari_s3` **`281/282` (`99,7%`)** dengan kelambatan terhadap stempel observasi **median `15,8` menit (`p95` `20,2` menit)**, `firms_noaa20` **`96/96` (`100,0%`)**, dan `open_meteo` **`94/96` (`97,9%`)**.
3. **Protokol evaluasi & kurasi anotasi:** Protokol *Leave-One-Event-Out* (LOEO) `3` *seed* memakai dua konvensi piksel `ragu=255` (`(i)` dianggap bukan asap, `(ii)` diabaikan; [`docs/laporan/2026-11-22_ringkasan-fase1-1b.md`](laporan/2026-11-22_ringkasan-fase1-1b.md)). Paket Gelombang 2 terkurasi (`dataset_g2_v3`, `18` *patch* dari `3` adegan aktif Kalteng; `riau_2019-08-12` dikecualikan) menghasilkan kesepakatan antar-penganotasi rata-rata **IoU `0,6725` (`~0,67`)** pada `2` adegan positif (`0,8174` dan `0,5276`; [`docs/laporan/2026-12-12_kurasi-anotasi-g2.md`](laporan/2026-12-12_kurasi-anotasi-g2.md), [`docs/laporan/2026-12-12_dataset-g2-v3.md`](laporan/2026-12-12_dataset-g2-v3.md)).
4. **Peringkat hulu asap & analisis sensitivitas:** Modul murni [`pipeline/smoke_to_source.py`](../pipeline/smoke_to_source.py) memeringkat `22` kandidat dari `3.402` hotspot `±12j` pada `kalteng_2019-09-24` dan `6` kandidat dari `1.676` hotspot `±12j` pada `kalteng_2023-10-02` ([`docs/laporan/2026-12-16_studi-kasus-hulu.md`](laporan/2026-12-16_studi-kasus-hulu.md)). Uji sensitivitas ([`docs/laporan/2026-12-16_sensitivitas-hulu.md`](laporan/2026-12-16_sensitivitas-hulu.md)) menunjukkan himpunan kandidat **tidak stabil** terhadap batas penyaringan keras (`jendela_waktu ±6j` → `0` kandidat di `2019-09-24`; `T=6j` atau angin `-50%` → `0` di `2023-10-02`), sedangkan `skala_jarak` paling stabil terhadap identitas Top-1 (`Spearman ρ ≥ 0,8286`).
5. **Dasbor 4 tab, skrip terkini & perbaikan jendela FIRMS:** Dasbor (`web/src/App.tsx`, `Header.tsx`, `api.ts`) memiliki `4` tab (`Hulu Asap Terkini (eksperimental)`, `Hasil Model (data nyata, adegan historis)`, `Hulu Asap (eksperimental)`, dan `Rancangan Operasional (data contoh)`); tanpa parameter `?mode=`, rute awal membuka data terkini bila valid atau jatuh ke mode `Hasil Model` (bukan `mock`, yang datanya terisolasi). Skrip satu-kali [`pipeline/jalankan_terkini.py`](../pipeline/jalankan_terkini.py) menghasilkan latensi **`17–20` menit** (`19,67` menit Kalteng; `17,32` menit Riau; lihat [`docs/PANDUAN_TERKINI.md`](PANDUAN_TERKINI.md)). Pengambilan FIRMS diperbaiki dari `days=1` (yang sempat menghasilkan `0` hotspot karena hanya mencakup tanggal UTC berjalan) menjadi `days=2` (kemarin + hari ini UTC) lalu disaring `24 jam` berdasarkan `acq_date` + `acq_time` UTC (`Changelog.md` `v0.141`):
   - **Kalteng** (berkas `terkini_kalteng_days2.json` di folder `laporan_lokal` luar git, scene `2026-12-16T07:10:00Z`): `150` baris mentah `days=2` → `86` hotspot masuk setelah saringan `24 jam` (`28` di jendela `±12 jam`, `0` lolos; rincian penolakan sudut/jarak tidak tercatat).
   - **Riau** (`web/public/hulu/terkini.json` di luar git, scene `2026-12-16T07:10:00Z`): `4` baris mentah `days=2` → `4` hotspot masuk setelah saringan `24 jam` (`0` di jendela `±12 jam`, `0` lolos; rincian penolakan sudut/jarak tidak tercatat).

---

## c. Hasil Segmentasi Apa Adanya

- **Pilot LOEO Gelombang 1 (`20` langkah, `3` *seed*; [`docs/laporan/2026-11-22_ringkasan-fase1-1b.md`](laporan/2026-11-22_ringkasan-fase1-1b.md)):** Skenario B (pralatih SmokeViz + *fine-tuning*) hanya melampaui Otsu B01 di Fold 1 (`0,5885 ± 0,0116` (i) / `0,8055 ± 0,0178` (ii) vs `0,4802` / `0,6438`), namun di bawah Otsu pada Fold 0 (`0,0510 ± 0,0085` vs `0,0770`) dan Fold 2 (`0,2406 ± 0,0074` vs Otsu B03 `0,4718`). Skenario A (dari nol) berada di bawah Otsu di ketiga fold (`0,0348`, `0,0916`, `0,2845` pada (i)), demikian pula *zero-shot* model rekan C2 pada 3 adegan G1 (`0,1876` (i) / `0,2424` (ii); [`docs/laporan/2026-12-11_c2-model-rekan.md`](laporan/2026-12-11_c2-model-rekan.md)).
- **Evaluasi eksternal Gelombang 2 (`dataset_g2_v3`, langkah `300`, `3` *seed*; [`docs/laporan/2026-12-12_dataset-g2-v3.md`](laporan/2026-12-12_dataset-g2-v3.md), [`docs/laporan/2026-12-15_hasil-eksternal-g2.md`](laporan/2026-12-15_hasil-eksternal-g2.md)):** Pada `2` adegan positif, **Otsu B01** (`0,1061` (i) / `0,1177` (ii)), **Skenario A** (`0,0701 ± 0,0387` / `0,0711 ± 0,0388`), dan **C2 `argmax`** (`0,0576` / `0,0607`) semuanya memiliki **IoU `≤ 0,12`** (jauh di bawah kesepakatan manusia `~0,67`), serta positif palsu **`20–30%`** pada adegan awan tanpa asap `kalteng_2019-10-18` (A `20,01%`, C2 `26,2313%`, Otsu B01 `27,7113%`). **Tidak ada klaim peringkat metode terbaik.**
- **Uji langsung terkini:** Topeng sementara Otsu B01 menandai **`37–43%`** area (`37,08%` Kalteng `07:10Z`; `42,64%` Riau `07:10Z`; `37,22%` Kalteng `02:50Z`; `40,60%` Riau `06:40Z`), yang diberi peringatan *kemungkinan besar awan; topeng belum tervalidasi*.

---

## d. Keterbatasan Utama

1. Topeng asap Otsu B01 pada mode terkini **tidak tervalidasi**.
2. Dataset uji eksternal baru berisi **`2` adegan positif + `1` negatif** di Kalteng; **wilayah Riau belum memiliki validasi** (`riau_2019-08-12` dikecualikan).
3. Peringkat hulu asap belum diuji terhadap kebenaran dasar (*burn scars*) dan **bukan atribusi kausal** maupun bukti hukum ([`docs/KETERBATASAN_DAN_ETIKA.md`](KETERBATASAN_DAN_ETIKA.md)).
4. Mode terkini hanya mengambil **satu cuplikan angin** pada **ketinggian `10 m`** (belum mencerminkan medan angin multi-jam atau ketinggian gumpalan asap/`850 hPa`).
5. Terdapat **perbedaan *resampling*** antara raster latih Gelombang 1 (`dataset_p3a_fisik_v3`) dan uji Gelombang 2 (`dataset_p3c_fisik_v1` via `navigasi_ahi.py`).
6. **Belum ada penjadwalan otomatis di server** (skrip terkini berjalan satu kali per perintah).
7. Data pihak ketiga tunduk pada lisensi dan kewajiban atribusi masing-masing (Himawari JMA/NOAA, NASA LANCE FIRMS, Open-Meteo CC BY 4.0, SmokeViz CC BY 4.0; [`THIRD_PARTY_NOTICES.md`](../THIRD_PARTY_NOTICES.md), [`DATA_NOTICE.md`](../DATA_NOTICE.md)).

---

## e. Pekerjaan Lanjutan yang Disarankan

1. Uji **komposit bergaya SatPy** (`cimss_true_color_sunz_rayleigh`, [`docs/laporan/2026-12-16_kajian-notebook-smokeviz.md`](laporan/2026-12-16_kajian-notebook-smokeviz.md)) untuk menguji hipotesis penyebab gagalnya transfer bobot pralatih SmokeViz (C2).
2. Penambahan **adegan awan terang tanpa asap**, **adjudikasi piksel `ragu`** pada `kalteng_2023-10-02` (`16.453 px`), serta pengumpulan dan **validasi wilayah Riau**.
3. Pengujian **Skenario B dan C** (memakai bobot pralatih berlisensi CC BY 4.0) pada `dataset_g2_v3` terkoreksi.
4. **Evaluasi kuantitatif peringkat hulu** memakai kebenaran dasar parut bakar (*burn scars*) dan pembanding baseline sederhana (`eval/eval_hulu_asap.py`).
5. Penambahan **overlay topeng asap di peta** dasbor (`MapView`), penyiapan **penjadwalan berkala di server** sesuai contoh [`docs/PANDUAN_TERKINI.md`](PANDUAN_TERKINI.md), serta pelengkapan **DOI resmi makalah SmokeViz** (<https://doi.org/10.52202/085713-1383>).

---

## f. Cara Menjalankan dan Memeriksa

Jalankan `python -m pipeline.jalankan_terkini --wilayah kalteng` (atau `--wilayah riau`, dengan variabel lingkungan `FIRMS_MAP_KEY`; lihat [`docs/PANDUAN_TERKINI.md`](PANDUAN_TERKINI.md)), lalu jalankan dasbor lokal melalui `cd web && npm run dev` sehingga tab `Hulu Asap Terkini (eksperimental)` otomatis terbuka apabila `web/public/hulu/terkini.json` valid atau jatuh ke mode `Hasil Model`. Seluruh rangkaian uji otomatis dapat diperiksa lewat `python -m pytest eval/ pilot/ tools/ -q`, dan seluruh berkas laporan terukur terindeks lengkap di [`docs/Pelajari.md`](Pelajari.md).
