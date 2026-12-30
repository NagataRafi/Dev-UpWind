# Quicklook v2 — Hasil Eksekusi Streaming 11 Adegan & Batas Metode (`2026-12-31`)

> **Status:** **Seluruh 11/11 citra PNG dan 3/3 GIF animasi selesai dibuat** di `D:\upwind_data\quicklook_v2\` (`2026-12-30 16:52 WIB` s.d. `2026-12-31 01:18 WIB`). Tidak ada klaim kinerja metode atau kelayakan anotasi akhir.
> **Aturan yang dipatuhi:** tidak membaca `.env`, PSReadLine, `.gemini`, maupun berkas anotasi uji (`.geojson`/`.csv`); tidak mengubah `buat_quicklook.py`, `pipeline/`, maupun 3 berkas terkunci (`uji_v1.json`, `latih_val_v1.json`, `segmentasi_protokol.json`); tidak men-commit gambar atau data.

---

## 1. Konfigurasi yang Disetujui & Ringkasan Unduhan

- **Latar bebas awan (Panel b):** `±14 hari` (`28` hari pada jam UTC sama), **`B01` saja (1 km)**, mode **streaming** (resampel ke grid wilayah lalu hapus `.DAT.bz2` segera).
- **Kanal `t0`:** `B01, B02, B03, B07, B13, B14, B15` untuk 11 adegan.
- **GIF animasi 5 frame (`±1 jam`, kadens 30 menit):** hanya `kalteng_2023-09-25_0700`, `kalteng_2023-08-20_0600`, dan `riau_2025-08-02_0700`.
- **Pengganti negatif basah:** `riau_2023-01-24_0700` → `riau_2024-03-09_0200` dan `kalteng_2022-12-23_0200` → `kalteng_2025-04-18_0400` (menghindari transisi H8→H9 pada `2022-12-13`).
- **Pengaman ruang disk `D:`:** berhenti jika ruang kosong `< 3,0 GiB`. Aktual: minimum **`8,59 GiB`** (setelah adegan #3), akhir **`11,84 GiB`** (`D:\upwind_data\tmp_raw_qlv2\` kosong, `0` berkas mentah tersisa). *(Catatan: ruang kosong `D:` naik dari `8,59 GiB` menjadi `12,18 GiB` di sela adegan #4 akibat pembersihan/ruang eksternal di luar skrip.)*
- **Total unduhan tercatat (`ringkasan_pilot_v2.json`):** **`8.739.771.642 B` (`8,740 GB` / `8,140 GiB`)**, waktu aktif penjumlahan 11 adegan **`28.049,3 dtk` (`7,79 jam`)**, kecepatan rata-rata **`0,312 MB/dtk`**. Total *wall-clock* log (`16:52:49` → `01:18:48 WIB`) adalah **`8 jam 26 mnt`** karena percobaan awal adegan #10 (`20:03:09` → `20:41:42 WIB`, `~38,6 mnt`) gagal `HTTP Error 502: Bad Gateway` pada `_daftar_objek_s3` sebelum patch *retry* 3× ditambahkan.
- **Total keluaran visual:** 11 PNG = **`22.389.205 B` (`22,39 MB`)**, 3 GIF = **`5.221.449 B` (`5,22 MB`)**.
- **Metadata & log lengkap (lokal, tidak di-commit):**
  - `D:\upwind_data\laporan_lokal\quicklook_v2\ringkasan_pilot_v2.json`
  - `D:\upwind_data\laporan_lokal\quicklook_v2\meta_<scene_id>.json`
  - `D:\upwind_data\laporan_lokal\quicklook_v2\progres_quicklook_v2.log`

---

## 2. Tabel Hasil per Adegan (11 Adegan, Urutan Eksekusi)

Sumber angka: `D:\upwind_data\laporan_lokal\quicklook_v2\ringkasan_pilot_v2.json`, `cache_t0\*_t0.npz`, dan `config/split_s1/latih_val_v1.json`.

| # | `scene_id` | Kelompok | Sat (`t0`/latar) | Latar `ok/28` | `firms_24h` / `±3j` | `glint_min` (°) | `cold` / `btd` / `gab`* (%) | `anom p50` / `p95` | Unduh (MB) | Waktu (dtk) | Laju (MB/dtk) | PNG (B) | GIF (B) |
| :-: | --- | --- | :---: | :---: | :---: | ---: | :---: | :---: | ---: | ---: | ---: | ---: | ---: |
| 1 | `kalteng_2023-09-25_0700` | `kering_pilot` | H9 / H9 | 27/28 | 1.460 / **646** | **0,88** | 1,78 / 2,74 / 3,01 | 0,0138 / 0,2336 | 454,5 | 2.048,1 | 0,222 | 2.730.827 | 1.503.347 |
| 2 | `kalteng_2023-08-20_0600` | `kering_pilot` | H9 / H9 | 27/28 | 450 / **353** | 13,61 | **0,00 / 0,11 / 0,11** | 0,0129 / 0,2139 | 534,3 | 1.204,9 | 0,443 | 3.064.789 | 1.654.519 |
| 3 | `riau_2025-08-02_0700` | `kering_pilot` | H9 / H9 | 28/28 | 284 / **0** | 17,01 | 23,75 / 30,37 / 32,26 | 0,0588 / 0,4117 | 968,9 | 1.339,5 | 0,723 | 1.947.416 | 2.063.583 |
| 4 | `riau_2023-10-14_0100` | `kering_pilot` | H9 / H9 | 27/28 | 121 / **0** | 94,21 | 22,07 / 27,10 / 27,55 | 0,0181 / 0,2249 | 734,2 | 956,9 | 0,767 | 1.904.861 | — |
| 5 | `riau_2024-03-09_0200` | `negatif_basah_pengganti` | H9 / H9 | 28/28 | 0 / 0 | 85,83 | 70,65 / 82,53 / 84,11 | **0,2264** / 0,4189 | 793,4 | 1.166,7 | 0,680 | 1.347.691 | — |
| 6 | `kalteng_2025-04-18_0400` | `negatif_basah_pengganti` | H9 / H9 | 27/28 | 0 / 0 | 33,94 | 73,16 / 71,41 / 88,57 | **0,2799** / 0,5733 | 379,4 | 478,6 | 0,793 | 1.483.883 | — |
| 7 | `riau_2020-08-21_0600` | `pembanding` | H8 / H8 | 28/28 | — / 12 | 25,25 | 13,58 / 12,67 / 16,42 | 0,0278 / 0,5816 | 641,1 | 802,4 | 0,799 | 2.091.713 | — |
| 8 | `riau_2022-04-18_0600` | `pembanding` | H8 / H8 | 28/28 | — / 0 | 23,91 | 59,95 / 54,85 / 65,42 | **0,2130** / 0,7114 | 653,2 | 878,2 | 0,744 | 1.448.764 | — |
| 9 | `riau_2022-07-04_0300` | `pembanding` | H8 / H8 | **23/28** | — / 0 | 69,42 | 4,75 / 6,48 / 9,54 | 0,0037 / 0,2155 | 669,0 | 2.546,4 | 0,263 | 1.862.191 | — |
| 10 | `kalteng_2019-10-25_0500` | `pembanding` | H8 (`S0101`) / H8 | 28/28 | — / 129 | 13,85 | 9,90 / 16,12 / 16,68 | 0,0662 / 0,4437 | **2.508,4** | **14.457,4** | **0,174** | 2.559.475 | — |
| 11 | `kalteng_2020-02-17_0400` | `pembanding` | H8 / H8 | 28/28 | — / 0 | 35,87 | 39,23 / 54,36 / 64,20 | **0,2213** / 0,6541 | 403,2 | 2.170,2 | 0,186 | 1.947.595 | — |

*\*`cold` = `TB13 < 265 K`, `btd` = `(B07 − B13) > 20 K`, `gab` = gabungan `cold | btd` dihitung ulang langsung dari `cache_t0/*_t0.npz`. Frame GIF 5 waktu (`±1 jam`, langkah `30 mnt`): `06:00–08:00 UTC` (#1), `05:00–07:00 UTC` (#2), `06:00–08:00 UTC` (#3). Sumber titik FIRMS aktif (`±3 jam`): `VIIRS_NOAA20_SP`. `firms_24h` hanya tersedia di `latih_val_v1.json` (#1–#6).*

**Lokasi berkas keluaran:**
- PNG: `D:\upwind_data\quicklook_v2\quicklook_v2_<scene_id>.png` (11 berkas)
- GIF: `D:\upwind_data\quicklook_v2\anim_kalteng_2023-09-25_0700.gif`, `anim_kalteng_2023-08-20_0600.gif`, `anim_riau_2025-08-02_0700.gif`

---

## 3. Batas Metode yang Teramati dari Inspeksi Visual Seluruh 11 PNG

1. **Awan menaikkan anomali reflektansi `B01 − p20` (Panel b) secara kuat.** Pada keempat adegan berawan tebal (`riau_2024-03-09_0200` `p50=0,2264`, `kalteng_2025-04-18_0400` `0,2799`, `riau_2022-04-18_0600` `0,2130`, `kalteng_2020-02-17_0400` `0,2213`), hamparan awan menjenuhkan skala merah tua (`>= +0,15`).
2. **Awan kumulus rendah pecah lolos dari masker gabungan Panel (d).** Paling jelas pada `kalteng_2023-08-20_0600` (`cold=0,00%`, `btd=0,11%`, `gab=0,11%`), meskipun Panel (a)/(b) memuat bintik awan kumulus pecah dengan anomali `>= +0,15`. Pola serupa tampak pada `kalteng_2019-10-25_0500` (`gab=16,68%`) dan `riau_2020-08-21_0600` (`gab=16,42%`). Pada adegan berawan tebal, `BTD > 20 K` membantu memperluas masker secara berarti di atas `TB13 < 265 K` (mis. `+24,97 pp` pada `kalteng_2020-02-17_0400`, `gab=64,20%` vs `39,23%`).
3. ***Sun glint* dan latar `p20` yang tercemar (asap/bayangan/glint berkepanjangan).**
   - `kalteng_2023-09-25_0700` memiliki `glint_min=0,88°` — tampak kenaikan anomali tipis kemerahan di atas Laut Jawa (`~3,5°–4,8°S`).
   - Anomali **negatif (biru)** muncul di area laut/pesisir cerah maupun lubang bayangan awan saat `p20` latar sendiri sudah lebih tinggi (akibat *glint*, kabut asap berulang, atau tutupan awan sepanjang jendela 28 hari): terlihat pada `riau_2025-08-02_0700`, `riau_2023-10-14_0100`, `riau_2020-08-21_0600`, `riau_2022-04-18_0600`, dan `kalteng_2020-02-17_0400`.
4. **Skala warna `B13 − B15` (`[-1, 5] K`) jenuh di permukaan lembap tropis.** Hampir semua adegan menampilkan darat/laut cerah jenuh merah marun gelap (`>= 5 K`), sedangkan awan tebal kontras jelas menjadi biru pucat/putih (`0–2 K`). Bila diperlukan untuk kontras kabut kering, Panel (c) dapat dirender ulang dari `cache_t0/*.npz` (mis. `sw_vmax` `8–10 K`) tanpa mengunduh ulang.
5. **Ketidaksinkronan lintas-satelit FIRMS `±3 jam`.** `riau_2025-08-02_0700` (`firms_24h=284`) dan `riau_2023-10-14_0100` (`firms_24h=121`) keduanya memiliki **`n_firms_pm3h = 0`** pada jendela `±3 jam`, sedangkan adegan Kalteng kering memiliki banyak deteksi (`646`, `353`, `129`).
6. **Kemurnian H8 vs H9 & beban segmen tunggal 2019.** Penggantian dua negatif berhasil mencegah campuran H8/H9: seluruh `sat_latar` murni satu satelit (`H9` untuk #1–#6, `H8` untuk #7–#11). Adegan 2019 `S0101` (`kalteng_2019-10-25_0500`) menyerap **`2,508 GB` (`28,7%` total byte)** dan **`14.457,4 dtk` (`51,5%` total waktu aktif)**.

---

## 4. Penyimpangan Jujur

1. **Celah latar `bg_ok < 28` (5 adegan dari S3/HTTP 502):**
   - `kalteng_2023-09-25_0700` (`27/28`): `2023-09-15 0700` absen di S3 (`S0610`).
   - `kalteng_2023-08-20_0600` (`27/28`): `2023-08-19 0600` gagal `HTTP Error 502: Bad Gateway` (pra-patch *retry*).
   - `riau_2023-10-14_0100` (`27/28`): `2023-10-13 0100` absen di S3 (`S0510`, `S0610`).
   - `kalteng_2025-04-18_0400` (`27/28`): `2025-04-21 0400` absen di S3 (`S0610`).
   - `riau_2022-07-04_0300` (**`23/28`**): `5` hari berurutan (`2022-07-14` s.d. `2022-07-18`) dilewati karena `HTTP Error 502: Bad Gateway` pra-patch *retry*. Tidak diunduh ulang karena ambang validitas (`>= 3` hari) jauh terpenuhi.
2. **Gagal percobaan pertama adegan #10 (`kalteng_2019-10-25_0500`):** `HTTP Error 502` pada `_daftar_objek_s3` memutus proses `~38,6 mnt` setelah mulai (`20:03:09` → `20:41:42 WIB`). Ditambahkan *retry* 3× dengan jeda `3*(attempt+1)s` pada `_daftar_objek_s3`; percobaan ulang langsung melewati adegan #1–#9 dan menyelesaikan #10–#11 hingga `exit 0`.
3. **Beda kecil `b13_f_cold` vs `cache_t0`:** mis. `riau_2023-10-14_0100` `0,2171` (`latih_val_v1.json`) vs `0,2207` (`cache_t0`), akibat perbedaan grid/resampel antara tahap kerangka sampel dan resampel regional v2.
4. **Konflik nomor `Changelog.md` `v0.175`:** PR #103 (`9474097` di `origin/main`) sudah memakai `v0.175` sebelum cabang ini diperbarui. Diselesaikan lewat **`git merge origin/main` lokal** (bukan editor web): `v0.175` PR #103 dipertahankan utuh, entri rancangan/estimasi quicklook v2 (`2026-12-29`) dinomori ulang menjadi **`v0.176`**, dan entri hasil eksekusi ini dicatat sebagai **`v0.177`** (`0` baris terhapus, CRLF murni).
5. **Kecepatan lebih lambat dari acuan `0,65 MB/dtk`:** rerata aktual **`0,312 MB/dtk`** (rentang `0,174–0,799 MB/dtk`), khususnya melambat malam hari pada adegan #9–#11 (`0,174–0,263 MB/dtk`).

---

## 5. Pengujian & Hash SHA-256 Terkunci

- `python -m py_compile scripts/segmentasi_s1/buat_quicklook_v2.py eval/test_quicklook_v2.py`: **lulus**.
- `python -m pytest eval/test_quicklook_v2.py -v --basetemp=D:\TEMP\pytest_qlv2`: **`6 passed, 1 warning in 4.53s`**.
- **Hash SHA-256 berkas terkunci (diverifikasi identik `2026-12-31 01:24 WIB`):**
  - `config/split_s1/uji_v1.json`: `aef42a02c357642ac4ac993edaeb851be9642e86308dce374e0cd564ee5258c7`
  - `config/split_s1/latih_val_v1.json`: `35592fa9129e07870c64c9fb15459a848529ed97b441fbaa4cebb6f8fa81f051`
  - `config/segmentasi_protokol.json`: `be7f0781728a2a57fc3a13f8cf9c22c68bf3ddcd8ce8692bff2545182efed7fc`
- **PR #104** (`laptop1/quicklook-v2`) diperbarui dan **tidak digabung**.
