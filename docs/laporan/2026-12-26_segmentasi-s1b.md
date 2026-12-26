# Laporan Fase S1b — Paket Anotasi Uji Gelombang 1 & Opsi Kaggle CPU (2026-12-26)

Cabang: `laptop1/segmentasi-s1b` (basis `origin/main` `5b5c42c`, PR #93 sudah digabung). **Tidak ada** unduhan `latih_val_v1`, **tidak ada** pelatihan model, **tidak ada** perubahan pada `uji_v1.json`/`segmentasi_protokol.json`, dan **PR tidak digabung ke `main`**.

---

## 1. Mode Unduh Minimal (`--anotasi-minimal`) & Pengukuran Aktual `[Terukur]`

Ditambahkan ke [`scripts/segmentasi_s1/unduh_dan_bangun_s1.py`](../../scripts/segmentasi_s1/unduh_dan_bangun_s1.py) tanpa mengubah mode `v2_28` lama:
- **Kanal diunduh:** hanya `t0` **`B01, B02, B03, B07, B13`** (tanpa beda-waktu `t-10/30/40`, tanpa `B04/B05/B06/B14/B15`).
- **Optimasi segmen terverifikasi:** untuk Kalteng multi-segmen (`lat -0,2..-4,8`), **`S0610` saja** mencakup penuh batas utara (terukur `min line_plane=10,24` pada `-0,2°`, `2,19` pada `-0,05°`), memangkas ukuran unduhan Kalteng ~50%. Riau tetap `S0510+S0610`, dan `2019` single-segmen memakai `S0101` (`B03 R10`).

| Metrik | Estimasi `50` Uji (`1,02 MB/s`) | Estimasi `25` Pertama (`1,02 MB/s`) | **Aktual `25` Pertama (`task-431`)** |
| :--- | :---: | :---: | :---: |
| Komposisi adegan | `32` KT `S06` + `15` RI `S05+S06` + `3` `2019` (`10` ganda) | `15` KT `S06` + `7` RI `S05+S06` + `3` `2019` (`3` ganda) | **`15` KT `S06` + `7` RI `S05+S06` + `3` `2019` (`3` ganda)** |
| Raw / adegan (MB) | KT `69,6` / RI `140,5` / `2019` `304,0` | sama | KT `48,8–73,2` / RI `114,0–146,3` / `2019` `211,8–285,3` |
| Total unduhan raw | `5,25 GB` | `2,94 GB` | **`2,643 GB` (`2.642,94 MB`)** |
| Puncak disk `D:` (streaming) | `0,38 GB` | `0,34 GB` | **`285,27 MB`** raw tmp (`0` sisa `.DAT.bz2`) |
| Waktu total | `85,7 menit` | `48,0 menit` | **`79,5 menit` (`4.770,0 s`)** |
| Throughput efektif | `1,02 MB/s` *(asumsi dari B13)* | `1,02 MB/s` | **`0,65 MB/s`** *(dl + dekompresi CPU)* |
| Ukuran paket jadi | `~80 MB` | `~40 MB` | **Utama `65,12 MB` \| Anotator-2 `7,67 MB`** |

- **Sisa ruang disk sesudah run:** `D:` **`9,80 GB`** kosong (awal `9,87 GB`), `C:` **`1,15 GB`** kosong (awal `1,19 GB`).
- **25 adegan gelombang 1:** urutan persis `uji_v1.json[0:25]` (`kalteng_2019-03-04_0600` s.d. `kalteng_2022-08-11_0400`). **25 adegan sisanya dijadwalkan minggu berikut.**
- **3 adegan ganda pada gelombang 1:** `riau_2019-08-24_0800`, `riau_2019-12-13_0500`, `kalteng_2020-12-11_0800`.

---

## 2. Lokasi Paket Anotasi & Cara Membuka

- **Paket utama (Nagata, 25 adegan):** `D:\upwind_data\anotasi_uji_gel1\` (`manifest_paket.json`, `lembar_keputusan_adegan.csv`, `README.md`, 25 folder `<wilayah>/<scene_id>/` × 17 berkas).
- **Paket terpisah anotator kedua (3 adegan ganda):** `D:\upwind_data\anotasi_uji_gel1_anotator2\` (`manifest_paket_anotator2.json`, `lembar_keputusan_adegan_anotator2.csv`, `README.md`, 3 folder).
- **Log pengukuran mentah:** `D:\upwind_data\laporan_lokal\segmentasi_s1b\log_unduh_minimal_gel1.json`.
- **Isi per adegan (rektifikasi `navigasi_ahi.py`, `EPSG:4326`):** `quicklook_<scene_id>_<wilayah>.png` (2×2 *blind*), `rgb.png`, `tb13.png`, `b07_minus_b13.png`, `awan_dingin.png`, `garis_pantai.png` (lengkap `.pgw` + `.prj`), dan `template_anotasi_<wilayah>.geojson`.
- **Cara membuka di QGIS:** buka proyek `EPSG:4326` → seret semua `.png` + `template_anotasi_<wilayah>.geojson` → **Simpan Sebagai** `hasil_<scene_id>.geojson` → buat kolom Integer 32-bit `id` (`1` pekat / `2` tipis) dan `ragu` (`0` yakin / `1` ragu) → isi `lembar_keputusan_adegan.csv` (`positif` / `negatif` / `ambigu`).
- **Audit kebersihan buta:** **`0` pelanggaran** (tidak ada nama model/metode, `harapan_awal`, `firms`, `cams`, ataupun keluaran prediksi di seluruh berkas teks/JSON/CSV/GeoJSON kedua paket).

---

## 3. Prosedur Daftar Cadangan Uji (`v1.1`, Usulan Draft)

`protokol_segmentasi_v1.md` (`v1.0`) belum memiliki daftar cadangan bila positif terkonfirmasi `< 25/50`. Prosedur resmi **tanpa mengubah berkas terkunci `v1.0`** ditulis di [`docs/usulan_amendemen_protokol_v1_1_cadangan.md`](../usulan_amendemen_protokol_v1_1_cadangan.md) (menggunakan `30` kandidat cadangan terverifikasi AWS+B13 yang tersimpan lokal di `D:\upwind_data\laporan_lokal\segmentasi_s1b\cadangan_kandidat_uji_30.json`: `19` Kalteng, `11` Riau, `12` dengan `FIRMS ≥ 10`).

---

## 4. Evaluasi Opsi Kaggle CPU untuk Dataset Penuh `v2_28` (Tanpa Menjalankan)

Kutipan verbatim dari dokumentasi resmi Kaggle (diakses via browser `2026-12-26`):
- **Akses internet (`https://www.kaggle.com/docs/notebooks`):** `"In the Notebook Editor, make sure \"Internet\" is enabled in the Settings pane (it will be by default if it's a new notebook)."` *(Syarat verifikasi akun/telepon untuk tombol Internet tidak tercantum di halaman `docs/notebooks` → **`[Belum Diverifikasi]`**.)*
- **Ruang `/kaggle/working` & scratchpad (`docs/notebooks`):** `"Up to 20 GBs of output from a Notebook may be saved to disk in /kaggle/working."` | `"Additional scratchpad disk space (outside /kaggle/working) that will not be saved outside of the current session"`
- **Spesifikasi CPU & batas sesi (`docs/notebooks`):** `"4 CPU cores"`, `"30 Gigabytes of RAM"`, `"12 hours execution time for CPU and GPU notebook sessions and 9 hours for TPU notebook sessions"`, `"While editing a Notebook, you are provided with 20 minutes of idle time for your interactive session."`
- **Checkpoint antar-sesi (`docs/notebooks`):** `"Save & Run All creates a new session with a completely clean state and runs your notebook from top to bottom."` | `"you can then reuse that data in any future Notebook: just navigate to the “Input” pane in a Notebook editor, click on “Add Input”, and search for any Notebook with output files"`
- **Dataset dari keluaran Notebook (`https://www.kaggle.com/docs/datasets`):** `"Creating a dataset from a Notebook’s output files will let you create reproducible data pipelines."` | `"a dataset can be created and versioned from exclusively one data source."` | `"200GB per dataset limit"`, `"200GB max private datasets"`, `"A max of 50 top-level files"`.

**Rancangan kerangka notebook (mode CPU, `0` jam GPU, tanpa token):** [`pilot/s1b_bangun_dataset_kaggle_cpu_kerangka.ipynb`](../../pilot/s1b_bangun_dataset_kaggle_cpu_kerangka.ipynb).
- **Skema *batch*:** **`5` sesi × `25` adegan** (`125` adegan total). Raw diunduh ke `/tmp/raw_himawari` (*scratchpad*) lalu dihapus per adegan; keluaran `.npz` `v2_28` **`~1,03 GB`/batch** (total **`~5,15 GB`**, muat ~4× di `/kaggle/working` `20 GB`) + `checkpoint_batch_XX.json`.
- **Perkiraan waktu per sesi (berdasarkan throughput laptop `0,65–1,02 MB/s`):** `~15 GB` raw/batch → **`~4,1–6,4 jam`/batch** (aman di bawah batas `12 jam`/sesi CPU; total **`~20–32 jam` waktu dinding CPU, `0` jam kuota GPU**). Pada jaringan pusat data Kaggle kemungkinan lebih cepat **`[Asumsi — belum diukur]`**.
- **Alternatif bila akses Internet Kaggle gagal/terkunci:** jalankan `unduh_dan_bangun_s1.py --hapus-mentah` secara lokal pada `D:` (puncak `5,98 GB` vs `9,80 GB` kosong) atau disk eksternal/mesin kampus.

---

## 5. Verifikasi Hash Terkunci, Penyimpangan & Pertanyaan Terbuka

| Berkas Terkunci | SHA-256 Sebelum | SHA-256 Sesudah | Status |
| :--- | :--- | :--- | :---: |
| `config/split_s1/uji_v1.json` | `aef42a02c357642ac4ac993edaeb851be9642e86308dce374e0cd564ee5258c7` | `aef42a02c357642ac4ac993edaeb851be9642e86308dce374e0cd564ee5258c7` | **IDENTIK** |
| `config/split_s1/latih_val_v1.json` | `35592fa9129e07870c64c9fb15459a848529ed97b441fbaa4cebb6f8fa81f051` | `35592fa9129e07870c64c9fb15459a848529ed97b441fbaa4cebb6f8fa81f051` | **IDENTIK** |
| `config/segmentasi_protokol.json` | `be7f0781728a2a57fc3a13f8cf9c22c68bf3ddcd8ce8692bff2545182efed7fc` | `be7f0781728a2a57fc3a13f8cf9c22c68bf3ddcd8ce8692bff2545182efed7fc` | **IDENTIK** |

**Penyimpangan:** (1) Throughput efektif `25` adegan nyata (`0,65 MB/s`, total `79,5 menit`) lebih lambat dibanding estimasi sampel `B13` (`1,02 MB/s`, `48,0 menit`); (2) Total unduhan aktual (`2,643 GB`) ~10% lebih kecil dari estimasi awal (`2,94 GB`) akibat kompresi bzip2; (3) Ukuran paket jadi (`65,12 MB` / `2,60 MB` per adegan) lebih besar dari estimasi awal (`~40 MB`) karena PNG *quicklook* `2×2` resolusi tinggi; (4) Syarat verifikasi akun/telepon untuk akses Internet di Kaggle tidak tertulis di `docs/notebooks` → `[Belum Diverifikasi]`; (5) `C:` menyusut tipis ke `1,15 GB` kosong (bukan akibat data S1b — seluruh berkas ditulis ke `D:`), sempat memicu OOM sementara (`DefaultCPUAllocator`) pada 2 tes PyTorch saat `pytest` penuh (`207 passed, 2 failed`); saat dijalankan terpisah keduanya lulus (`21 passed` pada `pilot/test_eval_eksternal_g2.py pilot/test_fase1b.py`, setara **`209/209`**).

**Pertanyaan terbuka:** (1) Nama **anotator kedua** untuk pengiriman `anotasi_uji_gel1_anotator2` (`3` adegan minggu ini, `7` minggu berikut)? (2) Apakah tombol *Internet* aktif pada akun Kaggle Anda untuk uji 1 sesi CPU? (3) Jadwal persetujuan/aktivasi draft `v1.1` jika positif `< 25/50`?
