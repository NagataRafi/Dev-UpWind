# Diagram Alur Proses Proyek Upwind

Dokumen ini memuat diagram alur proses (*process flowchart*) resmi proyek Upwind mulai dari tahap akuisisi data satelit, penyiapan dataset dan anotasi kebenaran darat (*ground truth*), pemodelan segmentasi, perankingan titik panas hulu asap (*smoke-to-source*), hingga integrasi dasbor relawan.

---

## 1. Flowchart Alur Proyek

```mermaid
flowchart TD
  D1["Unduh Himawari AWS"]:::selesai --> D2["Olah HSD ke albedo dan K"]:::selesai --> D3["Dataset p3a fisik v3, 112 patch"]:::selesai
  S1["SmokeViz GOES, 7.839 pasang"]:::selesai --> S2["Paket uint8 untuk Colab"]:::selesai
  D3 --> L1["Anotasi A, 3 adegan"]:::selesai
  D3 --> L2["Anotasi B, 3 adegan"]:::selesai
  L1 --> L3["Kesepakatan A vs B dihitung"]:::selesai
  L2 --> L3
  L3 --> L4["Uji alas dan salinan poligon"]:::selesai
  L3 --> LC["Label konsensus A dan B"]:::selesai
  LC --> LR["Registrasi PNG ke patch"]:::selesai
  LR --> LP["Label konsensus di patch"]:::selesai
  LP --> HK["Histogram per kelas"]:::selesai
  L4 --> L5["Reviu independen, G2"]:::selesai
  HK --> L5
  N1["Tambah adegan, 22 kandidat"]:::jalan --> L6
  N1 --> G2K["Kurasi G2 v3 dan dataset_g2_v3"]:::selesai
  L5 --> L6["Label pilot terkunci"]:::selesai
  L6 --> M1["Pilot Colab: dari nol, pralatih, zero-shot"]:::selesai
  S2 --> M1
  D3 --> M1
  M1 --> M1b["Fase 1b: eksplorasi anggaran dan BN"]:::selesai --> M2["Model: Otsu dan U-Net; RF tidak dikerjakan"]:::jalan
  M1 --> WMod["Tampilan hasil model terlatih di dasbor web (mode=model)"]:::selesai
  M2 --> M3["Evaluasi leave-one-event-out"]:::selesai
  S2 --> C2E["Evaluasi zero-shot C2 model rekan"]:::selesai
  L6 --> C2E
  G2K --> C2E
  M1b --> EG2["Evaluasi eksternal Skenario A di G2"]:::selesai
  G2K --> EG2
  C2E --> EG2
  H1["Hotspot FIRMS"]:::jalan --> H3
  H2["Angin ERA5 atau Open-Meteo"]:::jalan --> H3
  H1 --> API24["Pantau API 24 jam dan migrasi FIRMS"]:::selesai
  H2 --> API24
  M3 --> H3["Peringkat titik panas hulu asap"]:::jalan
  H3 --> W["Dashboard relawan"]:::jalan
  H1 --> K1["Indeks kerawanan api: aturan dan CLI"]:::selesai
  H2 --> K1
  K1 --> K2["Backtest kerawanan ERA5 vs FIRMS"]:::selesai
  K1 --> W
  classDef selesai fill:#2e7d32,color:#fff
  classDef jalan fill:#f9a825,color:#000
  classDef belum fill:#9e9e9e,color:#000
  classDef blokir fill:#c62828,color:#fff
```

---

## 2. Legenda Status Node

| Status | Warna | Definisi Operasional |
| :--- | :--- | :--- |
| `selesai` | Hijau (`#2e7d32`) | Pekerjaan telah selesai dikerjakan, kode/data terverifikasi, dan tercatat di riwayat git atau repositori kanonik. |
| `jalan` | Kuning (`#f9a825`) | Pekerjaan sedang dalam proses pelaksanaan, pengujian, atau investigasi aktif. |
| `belum` | Abu-abu (`#9e9e9e`) | Pekerjaan belum dimulai, menunggu prasyarat alur hulu atau keputusan pemilik proyek. |
| `blokir` | Merah (`#c62828`) | Pekerjaan terhenti akibat kendala teknis kritis, dependensi yang tidak tersedia, atau menunggu keputusan gerbang. |

Terakhir diperbarui: 2026-12-24 16:29 WIB | commit f3e9ea9

---

## 3. Bukti Status Node yang Berjalan atau Selesai

Berikut adalah bukti empiris (berkas, direktori, skrip, atau commit git) untuk setiap node yang berstatus `selesai` atau `jalan`:

### D1: Unduh Himawari AWS (`selesai`)
Skrip pengunduhan otomatis [`pipeline/unduh_pilot_8_adegan.py`](../pipeline/unduh_pilot_8_adegan.py) dan `pipeline/unduh_hsd.py` berhasil mengunduh 135 berkas data mentah Himawari HSD (4,19 GB) dari AWS S3 (`noaa-himawari8` dan `noaa-himawari9`) ke penyimpanan lokal `D:\upwind_raw` (diverifikasi pada commit `1aa6ca6` dan `f18e34c`, serta tercatat di `Changelog.md` tanggal 2026-10-24 18:05 WIB).

### D2: Olah HSD ke albedo dan K (`selesai`)
Modul kalibrasi radiometrik dan proyeksi [`pipeline/olah_himawari_fm1.py`](../pipeline/olah_himawari_fm1.py) mengonversi hitungan digital mentah HSD menjadi albedo reflektansi terkoreksi sudut zenit surya (kanal tampak B01–B04) dan temperatur kecerahan (*brightness temperature*) dalam Kelvin (kanal inframerah B07, B13), dilengkapi dengan penjaga batas geolokasi CGMS/WGS84 pada [`pipeline/penjaga_kotak.py`](../pipeline/penjaga_kotak.py) (commit `0b631d4` dan `f18e34c`).

### D3: Dataset p3a fisik v3, 112 patch (`selesai`)
Dataset potongan $256 \times 256$ 15-kanal multi-bingkai ($t_0, t_{-10}, t_{-30}, t_{-40}$) dalam satuan fisik terkalibrasi berhasil dibangun menggunakan [`pipeline/pembuat_dataset.py`](../pipeline/pembuat_dataset.py) ke direktori `D:\upwind_data\dataset_p3a_fisik_v3` (112 berkas `.npz`), lulus uji integritas pembagian kejadian [`eval/test_split_integrity.py`](../eval/test_split_integrity.py) dan uji nilai fisik [`eval/uji_nilai_fisik.py`](../eval/uji_nilai_fisik.py), serta telah di-merge ke `origin/main` via PR #10 (commit `26e0809` menggabungkan `3dc01e9`).

### S1: SmokeViz GOES, 7.839 pasang (`selesai`)
Dataset citra asap eksternal SmokeViz (sensor GOES ABI) diaudit dalam [`docs/laporan/2026-10-30_audit-smokeviz.md`](laporan/2026-10-30_audit-smokeviz.md), di mana 5.832 berkas tanpa pasangan telah dibersihkan sehingga menyisakan tepat 7.839 pasang citra-masker (15.678 berkas, 17,23 GiB) di `D:\smokeviz_sampel` (commit `6bd4c0a` dan `0666673`).

### S2: Paket uint8 untuk Colab (`selesai`)
Skrip `pipeline/smokeviz_pack.py` telah mengemas 7.839 pasang data SmokeViz menjadi 16 shard terkompresi `tar.gz` berformat `uint8` siap pakai untuk komputasi Colab, didokumentasikan dalam [`docs/smokeviz_pack.md`](smokeviz_pack.md) dan [`docs/laporan/2026-10-31_smokeviz-pack.md`](laporan/2026-10-31_smokeviz-pack.md), dengan 7.815 berkas `float64` referensi yang redundan telah dihapus secara aman (commit `2e75034`).

### L1: Anotasi A, 3 adegan (`selesai`)
Penganotasi A telah menyelesaikan delineasi poligon asap pada 3 adegan pilot Kalteng (`asap_2019-09-05`, `asap_2019-09-14`, `terkini_2026-10-23`) yang tersimpan kanonik di [`docs/anotasi/kalteng/<adegan>/hasil_anotasi_kalteng.geojson`](anotasi/kalteng/) dengan kolom `ragu = 0` (commit `e07e81e` dan `3dc01e9` pada cabang `laptop1/anotasi-hasil-A2` yang telah ter-merge ke `origin/main`).

### L2: Anotasi B, 3 adegan (`selesai`)
Penganotasi B telah menyelesaikan delineasi poligon asap untuk 3 adegan pilot yang sama di QGIS. Berkas GeoJSON dari sumber `D:\upwind_data\anotasi_pilot\B_dari_teman` telah disalin dan diverifikasi identik SHA256 ke cabang `laptop1/kesepakatan` di jalur `docs/anotasi/kalteng/<adegan>/penganotasi_B/hasil_anotasi_kalteng_B.geojson` (commit `2a40086`).

### L3: Kesepakatan A vs B dihitung (`selesai`)
Perhitungan kuantitatif metrik kesepakatan antara penganotasi A dan B telah diimplementasikan dalam skrip `eval/kesepakatan.py` dan dilaporkan secara komprehensif dalam `docs/laporan/2026-11-01_kesepakatan-A-vs-B.md` (cabang `laptop1/kesepakatan`, commit `2a40086` dan `09d36cf`), menghasilkan metrik IoU dasar (0,3354; 0,4685; 0,6557) dan sensitivitas pergeseran $[-12, 12]$.

### L4: Uji alas dan salinan poligon (`selesai`)
Reviu kesepakatan penganotasi A vs B (`docs/laporan/2026-11-01_kesepakatan-A-vs-B.md`), registrasi spasial affine P ke N (`eval/registrasi_label.py`, `docs/laporan/2026-11-07_registrasi-label.md`), dan reviu independen gerbang G2 (`docs/laporan/2026-11-07_reviu-g1-label-pilot.md`) telah selesai serta digabungkan ke `origin/main` sebelum penguncian label pilot (`L6`). Catatan terbuka mengenai kemiripan spasial 14 Sep vs 23 Okt terdokumentasi eksplisit dalam laporan kesepakatan dan G1 sehingga tahap investigasi ini selesai ditutup pada fase G1.

### LC: Label konsensus A dan B (`selesai`)
Penyusunan label konsensus biner-teranotasi dengan partisi 3-kelas (1: asap pasti, 255: ragu, 0: bukan asap) diimplementasikan pada skrip [`eval/konsensus.py`](../eval/konsensus.py) dan diuji secara analitik di [`eval/test_konsensus.py`](../eval/test_konsensus.py). Hasil label 3 adegan pilot disimpan di `D:\upwind_data\anotasi_pilot\konsensus\` beserta laporan metodologi dan batasannya di [`docs/laporan/2026-11-02_label-konsensus.md`](laporan/2026-11-02_label-konsensus.md), serta telah digabungkan ke cabang utama `origin/main` via PR #12 (commit `1347e9a`).

### LR: Registrasi PNG ke patch (`selesai`)
Uji pemetaan dan estimasi transformasi affine antara citra `rgb.png` (kanonik `docs/anotasi/kalteng/<scene_id>/`, commit `5064f3c`) dengan render baru dan potongan fisik `dataset_p3a_fisik_v3` telah selesai diimplementasikan pada [`eval/registrasi_label.py`](../eval/registrasi_label.py). Keselarasan N vs D mencapai korelasi > 0,999 dan korelasi global sesudah koreksi affine mencapai 0,992 s.d. 0,998 (laporan [`docs/laporan/2026-11-07_registrasi-label.md`](laporan/2026-11-07_registrasi-label.md)).

### LP: Label konsensus di patch (`selesai`)
Pemindahan label konsensus dari bingkai anotasi lama (P) ke bingkai kisi terregistrasi (N/D) diselesaikan dengan warping affine nearest neighbor (nilai di luar bingkai = 255). Label terregistrasi disimpan di `D:\upwind_data\anotasi_pilot\konsensus_terregistrasi\` dan diiris menjadi 18 berkas patch `.npz` (`label`, `mask_a`, `mask_b`, `luar_bingkai`) pada `D:\upwind_data\dataset_p3a_label_v1\` dengan `manifest.json`. Telah digabungkan ke cabang utama melalui PR #14 (commit `a15e548`).

### HK: Histogram per kelas (`selesai`)
Analisis distribusi fitur per kelas label (kelas 1 pasti, hanya-A, hanya-B, kelas 0) pada mozaik 460x640 bebas tumpang tindih untuk kanal optik (B01, B03, B04) dan inframerah bersih (B13) telah diimplementasikan pada [`eval/histogram_kelas.py`](../eval/histogram_kelas.py) dan diuji pada [`eval/test_histogram_kelas.py`](../eval/test_histogram_kelas.py). Menghasilkan 12 CSV hitungan mentah pada bin tetap, 12 panel histogram visual, perhitungan jarak Wasserstein-1 dan Bhattacharyya, serta baseline ambang Otsu dua skenario di `D:\upwind_data\histogram_kelas\` (laporan [`docs/laporan/2026-11-07_histogram-kelas.md`](laporan/2026-11-07_histogram-kelas.md)).

### L5: Reviu independen, G2 (`selesai`)
Reviu independen atas kesepakatan anotasi pilot, registrasi spasial affine P ke N, konsensus 4 kelas di grid P, serta integritas 18 patch dataset label v1 telah diselesaikan secara mandiri melalui laporan [`docs/laporan/2026-11-07_reviu-g1-label-pilot.md`](laporan/2026-11-07_reviu-g1-label-pilot.md) dan digabungkan ke cabang utama via PR #16 (commit `862a0d4`). Keputusan pemilik mengenai gerbang G2 (deskriptif tanpa ambang numerik, evaluasi dua skenario) telah resmi dicatat pada 7 Nov 2026.

### L6: Label pilot terkunci (`selesai`)
Label pilot untuk 3 adegan Kalteng (`asap_2019-09-05`, `asap_2019-09-14`, `terkini_2026-10-23`) resmi dikunci oleh keputusan pemilik proyek pada 7 Nov 2026. Label acuan tersimpan kanonik dalam `dataset_p3a_label_v1` (18 patch `.npz`) dengan evaluasi model wajib menerapkan dua skenario (ragu = bukan asap dan ragu diabaikan).

### M1: Pilot Colab: dari nol, pralatih, zero-shot (`selesai`)
Eksperimen pilot pelatihan segmentasi U-Net ResNet18 pada Google Colab GPU (Tesla T4) untuk tiga skenario: dari nol (Skenario A), transfer learning pralatih SmokeViz GOES ABI (Skenario B), dan evaluasi zero-shot (Skenario C) pada 3 adegan pilot Kalteng. Total 24 run pelatihan dan evaluasi LOEO selesai dengan durasi GPU terukur 5.932,5 detik (1,65 jam). Evaluasi ulang offline dengan evaluator mozaik yang diperbaiki (ragu = 255) mengonfirmasi invarian IoU(ii) >= IoU(i) dan verifikasi identik skenario (i). Hasil menunjukkan Skenario B lebih tinggi dibanding baseline univariat Otsu B01 pada kebakaran masif 14 Sep 2019 (IoU(i) 0,5885 / IoU(ii) 0,8054 vs Otsu B01 0,4802 / 0,6438), pelaporan jujur performa di bawah pembanding pada asap gambut tipis 5 Sep (IoU(i) 0,0510 vs Otsu B01 0,0770) dan citra Himawari-9 23 Okt 2026 (IoU(i) 0,2406 vs Otsu B01 0,4082; Otsu B03 0,4718), serta dokumentasi degenerasi seed (laporan [`docs/laporan/2026-11-10_pilot-hasil.md`](laporan/2026-11-10_pilot-hasil.md)).


### M1b: Fase 1b: eksplorasi anggaran dan BN (`selesai`)
Fase eksploratori penyelidikan dampak pembesaran anggaran langkah gradien (100 dan 300 langkah) serta investigasi pengaruh statistik lapisan BatchNorm (rekalibrasi tanpa pembaruan bobot dan pertukaran buffer). Selesai dieksekusi di Colab T4 dan dianalisis secara terprogram di [`eval/analisis_fase1b.py`](../eval/analisis_fase1b.py) dengan laporan di [`docs/laporan/2026-11-19_fase1b-hasil.md`](laporan/2026-11-19_fase1b-hasil.md). Status: selesai (19 Nov 2026).

### WMod: Tampilan hasil model terlatih di dasbor web (?mode=model) (`selesai`)
Pengembangan mode inspeksi hasil model terlatih pada antarmuka web Upwind (`?mode=model` atau tab utama "Hasil Model (data nyata, adegan historis)"). Menampilkan hasil inferensi 18 run model pilot U-Net ResNet18 (skenario A dan B, 3 adegan LOEO Kalteng, 3 seed) pada kisi mosaik kanonikal $460 \times 640$ dengan verifikasi gerbang reproduksi IoU ($|\Delta \text{IoU}| \le 1\times 10^{-3}$), 4 lapisan overlay interaktif, kartu metrik komparatif baseline univariat, spanduk permanen kewaspadaan, serta penambahan bagian baru Galeri Anotasi dan Prediksi (panel 6 citra per adegan berskala sama dan grid 18 patch lengkap p00-p05). Status diubah menjadi `selesai` (hijau) pasca-merge PR #40 dan PR #41.

### M2: Model: Otsu dan U-Net; RF tidak dikerjakan (`jalan`)
Model ambang univariat **Otsu (B01/B03)** (`eval/histogram_kelas.py`) dan model **U-Net ResNet18 3-kanal** (`pilot/model.py`, `pilot/latih.py`, `pilot/fase1b.py`) telah dibangun dan dievaluasi. Sebaliknya, model pembanding **Random Forest (`model/baseline_rf.py`)** serta variasi 15-kanal (`model/unet_multi.py`, `model/segformer.py`) **tidak dikerjakan** (`0` berkas di `pipeline/`, `eval/`, `pilot/`, `web/`; berstatus `BELUM ADA` di `docs/Pelajari.md`). Status diubah menjadi `jalan` karena komponen ambang dan U-Net 3-kanal sudah berjalan namun lingkup RF dan model multi-temporal belum lengkap.

### M3: Evaluasi leave-one-event-out (`selesai`)
Evaluasi *Leave-One-Event-Out* (LOEO) 3 adegan Kalimantan Tengah telah selesai dijalankan pada pilot (`docs/laporan/2026-11-10_pilot-hasil.md`), Fase 1b E1–E4 (`eval/analisis_fase1b.py`, `eval/analisis_e4.py`, `eval/ringkasan_fase1_1b.py`, `docs/laporan/2026-11-22_ringkasan-fase1-1b.md`), serta kurva belajar multi-seed (`pilot/plot_kurva.py`). Tes integritas pemisahan kejadian `eval/test_split_integrity.py` juga lulus.

### H1: Hotspot FIRMS (`jalan`)
Pengambilan titik panas NASA FIRMS telah dimigrasikan dari `VIIRS_SNPP_NRT` ke `VIIRS_NOAA20_NRT` dan `VIIRS_NOAA21_NRT` pada `pipeline/unduh_hotspot_firms.py` (mendukung pemilihan sumber berbasis tanggal, `cek_ketersediaan_firms`, `gabung_hotspot_multisat` tanpa deduplikasi, serta 3 tes offline di `eval/test_unduh_hotspot_firms.py`), serta dipantau selama 24 jam lewat `tools/uji_api/` (`96/96` panggilan lulus). Data cache `VIIRS_SNPP_SP` dipakai oleh studi kasus kualitatif `eval/studi_kasus_hulu.py`, dan skrip satu-kali eksperimental `pipeline/jalankan_terkini.py` (PR #80: `days=2` kemarin + hari ini UTC diikuti saringan 24 jam UTC `saring_hotspot_24_jam`) telah diuji pada `2026-12-16T07:10:00Z` (`kalteng`: `150` baris mentah → `86` masukan 24 jam; `riau`: `4` baris mentah → `4` masukan 24 jam; `status=ok`), namun pemantauan berkelanjutan otomatis dan validasi Riau belum aktif.

### H2: Angin ERA5 atau Open-Meteo (`jalan`)
Konvensi vektor angin `wind_direction_10m` Open-Meteo telah diverifikasi dari kode sumber resmi `Meteorology.swift` (`docs/DAFTAR_API.md`, `docs/DESAIN_TITIK_PANAS_HULU.md`) dan dipantau berkala via `tools/uji_api/pantau_api.py` (`94/96` panggilan sukses dalam 24 jam). Endpoint Open-Meteo Archive (`/v1/archive`) dipakai oleh studi kasus `eval/studi_kasus_hulu.py`, sedangkan endpoint Open-Meteo Forecast (`/v1/forecast`) sudah tersambung di skrip satu-kali eksperimental `pipeline/jalankan_terkini.py` (terukur pada uji nyata `kalteng`: `3,4 km/h` dari `93°`). Angin ketinggian gumpalan asap (`850 hPa` / arsip ERA5) tetap belum disambungkan.

### H3: Peringkat titik panas hulu asap (`jalan`)
Modul inti murni [`pipeline/smoke_to_source.py`](../pipeline/smoke_to_source.py) telah diimplementasikan (geodesik WGS84, ekstraksi `tepi_hulu` & sentroid, filter waktu/sudut/jarak, skor terkunci eksperimental, dan pembangun JSON skema `RankedSource`), teruji lewat 7 tes sintetis *offline* (`eval/test_smoke_to_source.py`), dijalankan pada dua adegan positif `dataset_g2_v3` ([`docs/laporan/2026-12-16_studi-kasus-hulu.md`](laporan/2026-12-16_studi-kasus-hulu.md)), diuji sensitivitasnya via [`eval/sensitivitas_hulu.py`](../eval/sensitivitas_hulu.py) ([`docs/laporan/2026-12-16_sensitivitas-hulu.md`](laporan/2026-12-16_sensitivitas-hulu.md): tidak stabil terhadap batas keras), serta dihubungkan ke alur satu-kali [`pipeline/jalankan_terkini.py`](../pipeline/jalankan_terkini.py). Status tetap `jalan` karena evaluasi kuantitatif terhadap *ground truth* *burn scars* (`eval/eval_hulu_asap.py`) belum dikerjakan.

### W: Dashboard relawan (`jalan`)
Antarmuka web React (`web/src/App.tsx` beserta komponen di `web/src/components/`) memiliki empat tab (`Hulu Asap Terkini (eksperimental)`, `Hasil Model (data nyata, adegan historis)`, `Hulu Asap (eksperimental)`, dan `Rancangan Operasional (data contoh)`). Seluruh mode memakai komponen bersama `Collapsible` (`Rincian` & `Atribusi lengkap`) tertutup secara bawaan dengan penyimpanan preferensi aman di `localStorage`, tombol info koordinat `"i"` tertutup bawaan di pojok peta, strip ringkasan + *chip* peringatan klikabel (`Topeng belum tervalidasi`, `Topeng tersebar`, `Data usang`), penanganan galat ramah untuk respons HTML/non-200 (`fetchJsonFriendly`), pemeriksaan startup `probeModeAvailability` yang menonaktifkan tab tanpa indeks, rute awal berurut (`Terkini` termasuk `terkini_<wilayah>.json` → `Hulu G2` → `Model` → `Mock`), perbaikan rotasi label panah agar selalu tegak, format ribuan & `Kepercayaan`, serta lapisan **`Indeks Kerawanan (eksperimental)`** (`KerawananLayerControl`, default mati, horizon `Hari ini`/`+1`/`+2`/`+3`, pola arsir diagonal `Tidak ada data`, chip `Data usang` berbasis `ambang_data_usang_jam`, popup 5 komponen mentah & ternormalisasi beserta penanda terjepit kalibrasi 2022 serta peringatan musim basah Nov–Mei, kalibrasi Riau, dan rujukan BMKG/SiPongi+). Uji render `web/tests/test_hulu_render.tsx` (`30` kelompok asersi) + `npm run build` lulus, dan tangkapan layar desktop (`1440×900`) serta ponsel (`390×844`) tersimpan di `docs/assets/`. Status tetap `jalan` karena topeng terkini masih Otsu B01 tak tervalidasi, lapisan kerawanan masih eksperimental dengan `pemetaan_kuantil_2022_sementara`, dan penjadwal harian server belum dipasang.

### N1: Tambah adegan, 22 kandidat (`jalan`)
Dari 22 kandidat pada `docs/kandidat_hari_asap.md`, 6 adegan terseleksi di `docs/laporan/seleksi_adegan_baru.md` dan 4 adegan Gelombang 2 telah diunduh serta direktifikasi via `pipeline/navigasi_ahi.py` (`dataset_p3c_fisik_v1`, 56 *patch*), kemudian dianotasi A & B (`anotasi_gelombang2_v2` dan `v3`). Sebanyak 18 kandidat sisanya belum diolah, dan `riau_2019-08-12` dikecualikan pada `v3` berdasarkan pemeriksaan citra.

### API24: Pantau API 24 jam dan migrasi FIRMS (`selesai`)
Audit daftar API (`docs/DAFTAR_API.md`), alat uji & pantau berkala (`tools/uji_api/uji_api.py`, `pantau_api.py`, `ringkas_pantau.py`), ringkasan pemantauan 24 jam (`docs/laporan/2026-12-08_ringkasan-pantau-api.md`), serta migrasi `pipeline/unduh_hotspot_firms.py` ke NOAA-20/NOAA-21 telah selesai dan tergabung ke `main`.

### G2K: Kurasi G2 v3 dan dataset_g2_v3 (`selesai`)
Validasi kesepakatan G2 `v2`, diagnosis ketidaksepakatan, kurasi paket `v3` (pembersihan fitur `ragu=1` raksasa idx 2 pada `kalteng_2019-09-24` dan pengecualian `riau_2019-08-12` di `eval/daftar_pengecualian_g2.json`), penyelarasan `eval/kesepakatan_anotasi.py`, serta pembangunan 18 *patch* `dataset_g2_v3` dari raster terkoreksi `dataset_p3c_fisik_v1` telah selesai (`docs/laporan/2026-12-12_kurasi-anotasi-g2.md`, `docs/laporan/2026-12-12_dataset-g2-v3.md`).

### C2E: Evaluasi zero-shot C2 model rekan (`selesai`)
Evaluasi *zero-shot* model `smp.Unet` (`efficientnet-b4`, 4 kelas, pralatih SmokeViz) dijalankan tanpa pelatihan ulang lewat `eval/evaluasi_c2.py` pada 18 *patch* Gelombang 1 (`docs/laporan/2026-12-11_c2-model-rekan.md`) dan kemudian pada `dataset_g2_v3` (`docs/laporan/2026-12-12_dataset-g2-v3.md`), berdampingan dengan *baseline* Otsu B01/B03.

### EG2: Evaluasi eksternal Skenario A di G2 (`selesai`)
Mode latih seluruh 18 *patch* Gelombang 1 (300 langkah, 3 *seed*) dan evaluasi eksternal pada `dataset_g2_v3` ditambahkan pada `pilot/latih.py` dan `pilot/eval_eksternal_g2_kaggle.ipynb`, lalu hasil eksekusi Kaggle pengguna didokumentasikan secara jujur pada `docs/laporan/2026-12-15_hasil-eksternal-g2.md` (rata-rata 2 positif IoU ≤ 0,12 untuk A, Otsu B01, dan C2; positif palsu 20–30% pada `kalteng_2019-10-18`).

### K1: Indeks kerawanan api: aturan dan CLI (`selesai`)
Konfigurasi tunggal terkunci `config/kerawanan.json` (SHA-256 `ef9d624002a58c7f529846102cab8e472710ea7ea47ac74e204207d826878d44`; grid `0,25°`, `583` sel darat setelah filter laut `ambang_sm_air_m3m3=0,005`, `cdd_maks_hari=14`, `ecmwf_ifs`, `pemetaan_kuantil_2022_sementara` berpenanda `di_luar_rentang_kalibrasi`, `VIIRS_NOAA20_SP/NRT`), [`pipeline/kerawanan.py`](../pipeline/kerawanan.py), [`pipeline/jalankan_kerawanan.py`](../pipeline/jalankan_kerawanan.py), `10` tes *offline* [`eval/test_kerawanan.py`](../eval/test_kerawanan.py), serta *dry-run* operasional pertama (`riau` `373,4 KB`, `kalteng` `554,0 KB`, `10/583` sel darat null `soil_moisture`) telah selesai dan terverifikasi.

### K2: Backtest kerawanan ERA5 vs FIRMS (`selesai`)
Protokol pra-registrasi [`docs/protokol_backtest_kerawanan.md`](protokol_backtest_kerawanan.md) di-commit terpisah pada `c68a679`, lalu [`eval/backtest_kerawanan.py`](../eval/backtest_kerawanan.py) dijalankan **tepat sekali** pada `2023–2025` (laporan ringkas di [`docs/laporan/2026-12-24_backtest-kerawanan.md`](laporan/2026-12-24_backtest-kerawanan.md)): lulus kriteria sukses terkunci (f) secara gabungan (`h0..h3` ΔROC `B3−B1` CI 95% `> 0`, ΔPR `> 0`), disertai laporan jujur temuan negatif subkelompok (musim basah & 2024 kalah dari klimatologi `B2`, 2025 melewati nol, dan pemetaan kuantil gabungan `2022` memperburuk diagnostik cuaca *out-of-sample* `2023–2025` pada kotak Riau).
