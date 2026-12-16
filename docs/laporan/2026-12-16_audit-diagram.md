# Audit Status Proyek Terhadap Diagram Alur (`2026-12-16`)

Dokumen ini mencatat hasil audit menyeluruh antara kondisi nyata repositori (`origin/main` commit `b7df36d`) dengan diagram alur [`docs/DIAGRAM_PROSES.md`](../DIAGRAM_PROSES.md) yang sebelumnya terakhir diperbarui pada `2026-11-30` (`commit 5574bb9`).

---

## 1. Tabel Perubahan Status Node Diagram

| Node | Label Lama → Baru | Status Lama | Status Baru | Bukti Utama di Repositori | Alasan Perubahan |
| :--- | :--- | :---: | :---: | :--- | :--- |
| `L4` | *Uji alas dan salinan poligon* | `jalan` | **`selesai`** | `docs/laporan/2026-11-01_kesepakatan-A-vs-B.md`, `eval/registrasi_label.py`, `docs/laporan/2026-11-07_reviu-g1-label-pilot.md` | Gerbang `L5` dan penguncian label `L6` sudah selesai; temuan kemiripan 14 Sep vs 23 Okt sudah dicatat resmi sebagai keterbatasan terbuka fase G1. |
| `M2` | *Model: ambang, RF, U-Net* → *Model: Otsu dan U-Net; RF tidak dikerjakan* | `belum` | **`jalan`** | `eval/histogram_kelas.py`, `pilot/model.py`, `pilot/latih.py`, `docs/Pelajari.md` baris 76 & 994 | Ambang Otsu B01/B03 dan U-Net ResNet18 3-kanal telah dibangun/dievaluasi, sedangkan `model/baseline_rf.py` (`RandomForest`), `unet_multi.py`, dan `segformer.py` tidak ada (`0` kecocokan). |
| `M3` | *Evaluasi leave-one-event-out* | `belum` | **`selesai`** | `docs/laporan/2026-11-10_pilot-hasil.md`, `eval/ringkasan_fase1_1b.py`, `docs/laporan/2026-11-22_ringkasan-fase1-1b.md`, `pilot/plot_kurva.py` | Evaluasi LOEO 3 adegan Kalteng (Skenario A/B/C, Fase 1b E1–E4, kurva multi-seed 3 seed) sudah selesai dilaksanakan dan didokumentasikan. |
| `H1` | *Hotspot FIRMS* | `belum` | **`jalan`** | `pipeline/unduh_hotspot_firms.py`, `eval/test_unduh_hotspot_firms.py`, `docs/laporan/2026-12-08_ringkasan-pantau-api.md` | Skrip unduhan sudah dimigrasikan ke `VIIRS_NOAA20_NRT` & `VIIRS_NOAA21_NRT` (S-NPP NRT berhenti 2 Nov 2026 13:00 UTC) dan dipantau 24 jam (`96/96` sukses), tetapi belum tersambung ke pemeringkatan operasional. |
| `H2` | *Angin ERA5 atau Open-Meteo* | `belum` | **`jalan`** | `docs/DAFTAR_API.md`, `docs/DESAIN_TITIK_PANAS_HULU.md`, `docs/laporan/2026-12-08_ringkasan-pantau-api.md` | Konvensi `wind_direction_10m` Open-Meteo sudah diverifikasi dari `Meteorology.swift` dan dipantau 24 jam (`94/96` sukses), tetapi ERA5/kode konsumsi langsung untuk `smoke-to-source` belum terhubung. |
| `H3` | *Peringkat titik panas hulu asap* | `jalan` | **`jalan`** *(tetap)* | `docs/DESAIN_TITIK_PANAS_HULU.md`, `web/src/types.ts`, `web/src/components/UpwindPanel.tsx`, `web/src/App.tsx:305` | Baru berupa dokumen desain & komponen UI mode `mock` (`bundle.ranked_sources`); `pipeline/smoke_to_source.py` dan `eval/eval_hulu_asap.py` masih `BELUM ADA`. |
| `W` | *Dashboard relawan* | `belum` | **`jalan`** | `web/src/App.tsx`, `web/src/components/` (14 komponen), `web/src/components/StatusBanner.tsx` | Antarmuka React web sudah berjalan dengan mode bawaan `?mode=model` (`WMod` `selesai`) dan mode `?mode=mock` (`is_mock: true`); koneksi data operasional waktu nyata belum ada. |
| `N1` | *Tambah adegan, 22 kandidat* | `jalan` | **`jalan`** *(tetap, bukti diperbarui)* | `docs/kandidat_hari_asap.md`, `docs/laporan/seleksi_adegan_baru.md`, `docs/laporan/2026-12-12_dataset-g2-v3.md` | 4 dari 22 kandidat sudah diunduh, direktifikasi (`dataset_p3c_fisik_v1`), dan dianotasi A/B (`anotasi_gelombang2_v2`/`v3`); 18 kandidat lain serta validasi Riau masih menunggu. |
| `API24` *(baru)* | *Pantau API 24 jam dan migrasi FIRMS* | *(tidak ada)* | **`selesai`** | `tools/uji_api/` (`uji_api.py`, `pantau_api.py`, `ringkas_pantau.py`), `docs/DAFTAR_API.md`, `docs/laporan/2026-12-08_ringkasan-pantau-api.md`, `pipeline/unduh_hotspot_firms.py` | Pemantauan API 24 jam selesai dilaksanakan dan migrasi NOAA-20/21 FIRMS selesai digabung ke `main`. |
| `G2K` *(baru)* | *Kurasi G2 v3 dan dataset_g2_v3* | *(tidak ada)* | **`selesai`** | `eval/kesepakatan_anotasi.py`, `eval/daftar_pengecualian_g2.json`, `docs/laporan/2026-12-12_kurasi-anotasi-g2.md`, `docs/laporan/2026-12-12_dataset-g2-v3.md` | Paket terkurasi `v3` (pembersihan fitur idx 2 pada `kalteng_2019-09-24`, pengecualian Riau) dan `dataset_g2_v3` (18 *patch* terkoreksi) selesai dibangun. |
| `C2E` *(baru)* | *Evaluasi zero-shot C2 model rekan* | *(tidak ada)* | **`selesai`** | `eval/evaluasi_c2.py`, `docs/laporan/2026-12-11_c2-model-rekan.md`, `docs/laporan/2026-12-12_dataset-g2-v3.md` | Evaluasi *zero-shot* model `smp.Unet` (`efficientnet-b4`) pada G1 dan `dataset_g2_v3` selesai diukur dan dilaporkan berdampingan dengan Otsu. |
| `EG2` *(baru)* | *Evaluasi eksternal Skenario A di G2* | *(tidak ada)* | **`selesai`** | `pilot/latih.py` (`jalankan_skenario_a_eksternal_g2`), `pilot/eval_eksternal_g2_kaggle.ipynb`, `docs/laporan/2026-12-15_hasil-eksternal-g2.md` | Pelatihan seluruh 18 *patch* G1 (300 langkah, 3 *seed*) dan evaluasi eksternal pada `dataset_g2_v3` di Kaggle selesai dilaksanakan dan didokumentasikan. |

Node yang tetap `selesai` sejak audit sebelumnya: `D1`, `D2`, `D3`, `S1`, `S2`, `L1`, `L2`, `L3`, `LC`, `LR`, `LP`, `HK`, `L5`, `L6`, `M1`, `M1b`, `WMod`.

---

## 2. Rincian Bukti Audit Per Bagian Penting

1. **Random Forest (`M2`) tidak dikerjakan:** Pencarian `git grep` terhadap `RandomForest`, `baseline_rf`, dan `sklearn` pada `pipeline/`, `eval/`, `pilot/`, dan `web/` menghasilkan **0 kecocokan**; `docs/Pelajari.md` baris 76 dan 1008 menyatakan `model/baseline_rf.py` masih **BELUM ADA**. Karena ambang Otsu dan U-Net 3-kanal sudah berjalan namun RF serta varian 15-kanal belum dikerjakan, label `M2` diperjelas menjadi `"Model: Otsu dan U-Net; RF tidak dikerjakan"` (`jalan`).
2. **Pemeringkatan hulu asap (`H3`) dan pipeline operasional:** Kode `pipeline/smoke_to_source.py` maupun `eval/eval_hulu_asap.py` masih **belum ada** (`docs/Pelajari.md` baris 71, 95, 784). Simbol `rankedSources`, `RankedSource`, dan `distance_to_upwind_edge_km` di kode saat ini **hanya** muncul di lapisan antarmuka web (`web/src/App.tsx:305`, `web/src/components/UpwindPanel.tsx`, `web/src/types.ts`) untuk menampilkan data tiruan (`?mode=mock`, `is_mock: true`).
3. **Status dasbor (`W` vs `WMod`):** Mode inspeksi model historis `?mode=model` telah selesai (`WMod`, `web/src/App.tsx:323-340`). Mode operasional `?mode=mock` (`web/src/App.tsx:243-321`) masih memakai spanduk peringatan data tiruan (`StatusBanner.tsx:14,27-30`).
4. **Cakupan kandidat adegan (`N1` dan `G2K`):** Dari 22 kandidat di `docs/kandidat_hari_asap.md`, 6 adegan terseleksi di `docs/laporan/seleksi_adegan_baru.md` dan 4 adegan telah diunduh/direktifikasi (`dataset_p3c_fisik_v1`). Pada kurasi `v3`, `riau_2019-08-12` dikecualikan karena asap tipis tidak terlihat pada komposit dan penganotasi tidak sepakat, menyisakan 3 adegan aktif Kalimantan Tengah (2 positif + 1 negatif) pada `dataset_g2_v3`.
5. **Tautan `README.md` ke `docs/BAHAN_PAPER_ARSITEKTUR.md`:** `README.md` baris 20 sudah menautkan `docs/BAHAN_PAPER_ARSITEKTUR.md`, yang berada di PR cabang `laptop1/bahan-paper` (ditangani berurutan pada PR #70). Sebagai catatan audit, isi `docs/BAHAN_PAPER_ARSITEKTUR.md` (disusun `2026-12-06`) masih memuat pernyataan pra-CC BY 4.0 dan pra-Gelombang 2 v3 yang perlu diselaraskan pada PR lanjutan setelah merge.

---

## 3. Daftar Pekerjaan "Belum Dikerjakan" yang Berdampak pada Target Proyek

Berikut butir yang **belum selesai** dan langsung memengaruhi kesiapan klaim ilmiah maupun operasional sistem:

1. **Penyelarasan georeferensi data latih Gelombang 1 vs data uji Gelombang 2:** Data latih G1 (`dataset_p3a_fisik_v3`, label `dataset_p3a_label_v1`) belum ditransfer ke grid rektifikasi `pipeline/navigasi_ahi.py` (`dataset_p3c`), sedangkan G2 menggunakan grid terkoreksi (`docs/laporan/2026-12-15_hasil-eksternal-g2.md`).
2. **Validasi wilayah Riau masih kosong:** `riau_2019-08-12` dikecualikan pada `G2 v3` sehingga seluruh evaluasi kuantitatif model hingga kini hanya mencakup Kalimantan Tengah (`3` adegan G1 + `3` adegan G2).
3. **Penambahan adegan negatif awan tanpa asap & adjudikasi anotasi ambigu:** Seluruh metode (Skenario A, Otsu B01, C2) mengalami laju positif palsu `20–30%` pada satu-satunya adegan negatif awan (`kalteng_2019-10-18`), dan `kalteng_2023-10-02` memiliki `16.453` piksel ragu dengan kesepakatan A-B hanya `IoU 0,5276`.
4. **Pengujian Skenario B/C (pralatih SmokeViz / *fine-tuning* bobot rekan) pada `dataset_g2_v3` terkoreksi:** Belum dijalankan, sehingga belum ada pembanding terkontrol atas manfaat pralatih SmokeViz terhadap data terkoreksi.
5. **Implementasi algoritma `Smoke-to-Source` (`H3` -> `pipeline/smoke_to_source.py` + `eval/eval_hulu_asap.py`):** Penentu utama nilai guna bagi relawan dan satgas (peringkat titik panas hulu asap berbasis data nyata FIRMS + angin + mask asap) beserta evaluasi pembanding titik terdekat/acak masih belum diimplementasikan.
6. **Penghubung operasional *real-time* dasbor (`W`):** Dasbor operasional (`?mode=mock`) masih mengandalkan data simulasi (`is_mock: true`); belum ada *pipeline* inferensi otomatis maupun penyajian peringkat titik panas hulu nyata di UI.
