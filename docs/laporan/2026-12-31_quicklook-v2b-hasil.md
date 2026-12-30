# Quicklook v2b — Render Ulang dari Cache Lokal (`2026-12-31`)

> **Status:** **Seluruh 11/11 PNG v2b (`2×4`) dan 11/11 PNG pembanding *split-window* (`p2–p98` vs tetap `0–8 K`) selesai dirender ulang** di `D:\upwind_data\quicklook_v2\v2b\` **tanpa unduhan jaringan (`0` byte)** dan **tanpa menimpa berkas `v2`** (`11` PNG + `3` GIF asli tetap utuh). Tidak ada klaim kinerja metode atau label piksel.
> **Aturan yang dipatuhi:** tidak membaca `.env`, PSReadLine, `.gemini`, maupun anotasi uji; tidak mengubah `buat_quicklook.py`, `pipeline/`, maupun 3 berkas terkunci (`uji_v1.json`, `latih_val_v1.json`, `segmentasi_protokol.json`); tidak men-commit gambar/data; tidak menyebut kata `"asap"` pada judul panel maupun judul utama.

---

## 1. Parameter Render & Waktu Eksekusi

Sumber: `D:\upwind_data\laporan_lokal\quicklook_v2\ringkasan_v2b.json` (`mode=render_v2b_dari_cache`, `bytes_diunduh=0`).

- **Latar anomali (b)/(g):** `B01` terhadap `p20` jendela `±14 hari` (jam UTC sama), dari `cache_latar\B01\{riau,kalteng}\*.npy` + `cache_t0\*_t0.npz`.
- **RGB (a):** `max_ref=0,35`, `gamma=0,80`.
- **Anomali (b):** skala `RdBu_r` `[-0,15, +0,15]`, **filter median `3×3` opsional aktif** (`--median-anom 3`, dapat dimatikan dengan `0`/`1`).
- ***Split-window* (c):** `B13 − B15` (`RdBu_r`) skala **persentil adegan `p2–p98`** (dengan `p50` tertulis pada bilah warna); **pembanding skala tetap `0–8 K`** disimpan terpisah sebagai `sw_banding_<scene_id>.png`.
- **Kehalusan lokal (f):** simpangan baku `B01` *nan-safe* pada jendela **`5×5`** (`--std-window 5`), skala `viridis` `[0,00, 0,10]`, ambang piksel halus **`≤ 0,020`** (`--ambang-std-halus 0.020`; dipilih sebagai ambang fisik buta `2%`, tidak disetel terhadap anotasi).
- **Anomali piksel halus & non-awan (g):** nilai panel `(b)` yang disaring hanya pada `(std_5x5 ≤ 0,020) & ~(TB13 < 265 K | B07 − B13 > 20 K)`, dengan keterangan eksplisit **`bukan label`**.
- **Waktu total:** **`345,63 dtk` (`5 mnt 46 dtk`)** untuk 11 adegan (rentang `21,89–56,11 dtk`/adegan, rerata `31,4 dtk`/adegan).
- **Total ukuran berkas baru (`v2b\`):** 11 `quicklook_v2b_*.png` = **`31.647.179 B` (`31,65 MB`)**; 11 `sw_banding_*.png` = **`13.602.507 B` (`13,60 MB`)**.

---

## 2. Tabel Ringkas per Adegan (11 Adegan)

`>0,05` = persen piksel valid dengan `ΔB01 > +0,05`; `<-0,02` = persen piksel halus non-awan dengan `ΔB01 < -0,02` (indikator deskriptif buta, bukan skor evaluasi).

| # | `scene_id` | Waktu (dtk) | `SW p2–p98` (`p50`) K | `std≤0,02` (%) | Panel (g) (%) | `>0,05` raw / med3 / halus (%) | `halus <-0,02` (%) | `halus p50 / p95` | `v2b` PNG (B) | `sw_banding` (B) |
| :-: | --- | ---: | :---: | ---: | ---: | :---: | ---: | :---: | ---: | ---: |
| 1 | `kalteng_2023-09-25_0700` | 22,38 | 1,82–6,91 (4,96) | 50,9 | 50,8 | 28,24 / 26,58 / 8,09 | 7,89 | 0,0048 / 0,0680 | 3.619.487 | 1.179.901 |
| 2 | `kalteng_2023-08-20_0600` | 22,55 | 3,45–7,22 (5,04) | 30,8 | 30,8 | 28,22 / 25,48 / **0,24** | 5,02 | 0,0030 / 0,0252 | 3.990.463 | 1.307.400 |
| 3 | `riau_2025-08-02_0700` | 32,90 | 1,46–9,84 (6,72) | 44,0 | 33,3 | 52,14 / 51,62 / 6,71 | **36,32** | -0,0108 / 0,0606 | 2.843.654 | 1.259.007 |
| 4 | `riau_2023-10-14_0100` | 34,67 | 1,64–8,40 (5,33) | 77,6 | 59,4 | 34,83 / 34,42 / 6,81 | 10,63 | 0,0015 / 0,0618 | 2.759.506 | 1.235.507 |
| 5 | `riau_2024-03-09_0200` | 56,11 | 1,37–9,90 (4,25) | 74,0 | 13,7 | 82,00 / 82,00 / 6,53 | 3,53 | 0,0018 / 0,0574 | 2.004.526 | 1.198.965 |
| 6 | `kalteng_2025-04-18_0400` | 34,87 | 1,07–10,30 (3,73) | 36,7 | 8,6 | 85,95 / 86,15 / 6,46 | **48,24** | -0,0176 / 0,0573 | 2.224.707 | 1.179.001 |
| 7 | `riau_2020-08-21_0600` | 33,01 | 0,84–8,74 (5,79) | 38,7 | 35,2 | 42,97 / 42,04 / 1,85 | 20,21 | -0,0075 / 0,0338 | 2.956.926 | 1.280.174 |
| 8 | `riau_2022-04-18_0600` | 32,53 | 1,00–12,23 (5,71) | 51,8 | 23,7 | 69,74 / 69,53 / 6,06 | 17,47 | 0,0042 / 0,0536 | 2.221.592 | 1.183.801 |
| 9 | `riau_2022-07-04_0300` | 32,60 | 2,83–10,21 (6,77) | 73,0 | 67,6 | 24,94 / 24,73 / 3,82 | 17,07 | -0,0051 / 0,0431 | 2.764.075 | 1.088.183 |
| 10 | `kalteng_2019-10-25_0500` | 22,08 | 1,89–9,52 (5,92) | 28,5 | 25,8 | 57,70 / 57,98 / **22,29** | 6,54 | **0,0312** / 0,0751 | 3.522.398 | 1.331.953 |
| 11 | `kalteng_2020-02-17_0400` | 21,89 | 0,85–9,14 (4,34) | 13,3 | 3,5 | 83,24 / 83,63 / 19,45 | 23,07 | 0,0153 / 0,1084 | 2.739.845 | 1.358.615 |

*(Catatan: `bg_ok` seluruh adegan tetap persis sama seperti v2 — `23/28` pada `riau_2022-07-04_0300`, `27/28` pada 4 adegan, `28/28` pada 6 adegan — karena dibaca langsung dari cache lokal tanpa unduh ulang.)*

---

## 3. Batas Metode yang Teramati di v2b

1. **Perbaikan kontras *split-window* (c):** skala `p2–p98` menghilangkan kejenuhan marun `[-1, 5] K` dari v2 (`p50` adegan kering sendiri sudah `4,96–6,77 K`, `p98` hingga `12,23 K`), sementara `sw_banding_*.png` (`0–8 K`) tetap menjaga patokan lintas-adegan yang sebanding.
2. **Dampak `median 3×3` dan penyaring `std 5×5 ≤ 0,020`:**
   - `median 3×3` saja menurunkan lonjakan titik ekstrem ringan (`kalteng_2023-08-20_0600` `p95`: `0,2139` → `0,1650`, `>0,05`: `28,22%` → `25,48%`; pada adegan berawan tebal perubahannya `< 0,5 pp`).
   - Penggabungan `std 5×5 ≤ 0,020` & non-awan dingin/BTD pada panel `(g)` meredam drastis bintik kumulus pecah pada `kalteng_2023-08-20_0600` (`>0,05`: `25,48%` → **`0,24%`**) sambil mempertahankan area halus luas di `kalteng_2023-09-25_0700` dan `kalteng_2019-10-25_0500` (`>0,05 = 22,29%`, `p50 = +0,0312`).
3. **Latar `p20` tercemar asap/kabut/awan berkepanjangan:** memunculkan anomali **negatif** luas di piksel halus non-awan (`ΔB01 < -0,02`: **`36,32%`** pada `riau_2025-08-02_0700`, **`48,24%`** pada `kalteng_2025-04-18_0400`, `20,21%` pada `riau_2020-08-21_0600`, `17,47%` pada `riau_2022-04-18_0600`). Karena itu panel `(g)` bukan detektor dan tidak boleh dibaca sebagai ambang biner.
4. **Bayangan kumulus & celah awan:** tampak sebagai bercak biru negatif di antara awan pecah (mis. `kalteng_2020-02-17_0400`: `<-0,02 = 23,07%` di bukaan tengah; `kalteng_2023-09-25_0700`: bercak biru di sekitar kumulus darat).
5. ***Sun glint* laut:** `kalteng_2023-09-25_0700` (`glint_min=0,88°`) tetap menyisakan kenaikan kemerahan tipis dan halus di Laut Jawa karena permukaan *glint* seragam juga lolos `std ≤ 0,020`.
6. **Awan stratiform/tipis yang rata:** puncak atau tepi awan seragam yang lolos masker `TB13 < 265 K` / `BTD > 20 K` tetap memiliki `std ≤ 0,020`, sehingga terlihat sebagai sisa merah/merah muda pada `(g)` (mis. `kalteng_2020-02-17_0400` `halus >0,05 = 19,45%`).

---

## 4. Pengujian, Penyimpangan & Hash Terkunci

- **Perbaikan tata letak selama render:** pada iterasi pertama v2b (`416,88 dtk`), ujung kanan judul panel `(g)` sedikit menyentuh puncak segitiga *colorbar*. Judul `(f)` dan `(g)` dipersingkat lalu seluruh 11 adegan dirender ulang bersih (`345,63 dtk`) dan diverifikasi visual (`kalteng_2023-09-25_0700`, `riau_2022-07-04_0300`).
- **Tes unit:** `python -m py_compile` lulus; `python -m pytest eval/test_quicklook_v2.py -v --basetemp=D:\TEMP\pytest_qlv2b` → **`8 passed, 1 warning in 6.63s`** (termasuk tes baru `test_std_lokal_median_dan_rentang_persentil`, `test_render_v2b_dari_cache_tanpa_jaringan`, dan pemeriksaan statis tanpa kata `"asap"` pada judul v2b).
- **Verifikasi `v2` tidak tertimpa:** 11 PNG + 3 GIF di `D:\upwind_data\quicklook_v2\` tetap utuh (`mtime` terbaru `v2` lebih tua dari `mtime` tertua `v2b`).
- **Hash SHA-256 berkas terkunci (identik):**
  - `uji_v1.json`: `aef42a02c357642ac4ac993edaeb851be9642e86308dce374e0cd564ee5258c7`
  - `latih_val_v1.json`: `35592fa9129e07870c64c9fb15459a848529ed97b441fbaa4cebb6f8fa81f051`
  - `segmentasi_protokol.json`: `be7f0781728a2a57fc3a13f8cf9c22c68bf3ddcd8ce8692bff2545182efed7fc`
- **Status Changelog:** `origin/main` masih di `9474097` (PR #103 = `v0.175`); cabang ini sudah memuat `v0.176`–`v0.177`, sehingga entri ini dicatat sebagai **`v0.178`**. PR #104 **tidak digabung**.
