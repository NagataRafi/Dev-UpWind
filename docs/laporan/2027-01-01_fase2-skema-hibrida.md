# Laporan Fase 2 — Penyesuaian Skema Hibrida & Paket Uji Blind 50 (`2027-01-01`)

> **Status:** Penyesuaian skema selesai diterapkan di kode, draf protokol `v2.1`, pembanding pasca-anotasi, dan pembangunan awal paket *blind* `D:\upwind_data\anotasi_uji_blind_50\` (**`25/50` `gel1` siap** untuk `penanda_A` + **`26/50`** untuk `R1–R5`; `0` kebocoran kata `"asap"`/strata across `876` berkas). **Batch `(d)` (`uji 26–50`, HANYA lapisan tanpa usulan agen, `5,74 GB`) sedang berjalan di latar belakang (`task-1230`: `1/25` selesai, `D:` kosong `9,363 GiB`).** Batch `(e)` (`latih_val` sisa, `69` adegan, `19,01 GB`) belum dijalankan dan menunggu `(d)` selesai.
> **Aturan yang dipatuhi:** 3 berkas terkunci **tidak diubah**; `uji_TERSEGEL\` (`25` adegan `gel1`) **tetap tersegel**; **tidak** membuat usulan agen untuk `uji 26–50`; tidak men-commit data/gambar; PR **tidak digabung**.

---

## 1. Keputusan Skema Fase 2 & Pembaruan `PROTOKOL_ANOTASI_v2.1.md`

- **`latih_val_v1` (`75` adegan):** tetap **"agen mengusulkan, manusia mengoreksi"** (Batch `a` `6/6` selesai; Batch `e` `69` adegan belum diunduh).
- **`uji_v1` (`50` adegan):** **100% manusia *blind* dari nol** — **`50` adegan uji terlindungi dua anotator independen** (`penanda_A` = semua `50`; `penanda_R1..R5` = masing-masing `10` adegan berbeda, `seed=20270101`).
- **Usulan agen pada uji:** `25` usulan `gel1` tetap tersegel di `D:\upwind_data\anotasi_agen\uji_TERSEGEL\` (`manifest_sha256`: `1d4c549e6ee38d2e4f1368243fec494cfec31c6fc9952e04829c3d69363ca9be`) dan **TIDAK dipakai sebagai label uji**; `26–50` tidak dibuatkan usulan agen.
- Draf [`docs/PROTOKOL_ANOTASI_v2.1.md`](../PROTOKOL_ANOTASI_v2.1.md) telah diperbarui mencerminkan keputusan ini dan memuat pernyataan keterbukaan wajib.

---

## 2. Paket Anotasi Manusia-dari-Nol (`D:\upwind_data\anotasi_uji_blind_50\`)

- **Tabel penugasan rahasia (di LUAR folder paket):** `D:\upwind_data\laporan_lokal\anotasi_uji_blind_50\tabel_penugasan_rahasia.json`
  - **SHA-256:** `1647e82c942b0a307e5c3a0b72661a741e0667f399e4cbf44efcf5ee427cc708`
- **Distribusi acak berstrata (`seed=20270101`, seluruh `50` adegan tercakup tepat sekali):**

| Penanda | Target | Siap Saat Ini | `positif_diharapkan` | `negatif_berawan_diharapkan` | Riau / Kalteng |
| :-: | :-: | :-: | :-: | :-: | :---: |
| **`A`** (Nagata) | **50** | 25 *(sisa pasca Batch d)* | 30 | 20 | 16 / 34 |
| **`R1`** | **10** | 6 | 6 | 4 | 3 / 7 |
| **`R2`** | **10** | 5 | 6 | 4 | 3 / 7 |
| **`R3`** | **10** | 4 | 6 | 4 | 3 / 7 |
| **`R4`** | **10** | 6 | 6 | 4 | 3 / 7 |
| **`R5`** | **10** | 5 | 6 | 4 | 4 / 6 |

- **Audit bebas bocor (`876` berkas, `225,98 MB`):** **`0` temuan** untuk kata terlarang (`asap`, `firms_24h`, `firms_bin`, `b13_f_cold`, `harapan_awal`, `kering`, `basah`, `usulan_agen`, `tabel_penugasan`). Titik FIRMS sengaja **tidak** dimasukkan ke paket `uji_blind_50` demi menjaga buta penuh.

---

## 3. Status Batch `(d)` & `(e)`, Waktu, dan Ruang Disk

| Batch | Tugas | Estimasi | Progres Saat Ini |
| --- | --- | --- | --- |
| **(d)** `uji 26–50` (`25` adegan) | **Hanya lapisan** (`9` `v2b`, `16` ringan; **tanpa usulan agen**) | `5,74 GB` (`~3,3–5,1 jam`) | **`task-1230` berjalan (`1/25` selesai: `riau_2022-08-27_0400`, `141,7 MB / 251,6 dtk`)** |
| **(e)** `latih_val` sisa (`69` adegan) | Lapisan (`20` `v2b`, `49` ringan) + **usulan agen** | `19,01 GB` (`~10,9–16,9 jam`) | Menunggu `(d)` selesai |

- **Ruang disk `D:`:** **`9,363 GiB`** kosong (batas pengaman otomatis `< 3,0 GiB` aktif).
- **Skrip baru / diperluas:**
  - `scripts/segmentasi_s1/unduh_lapisan_fase2.py` (pengunduh streaming *resumable* Batch `d`/`e`, tanpa usulan agen pada `d`).
  - `scripts/segmentasi_s1/siapkan_uji_blind_50.py` (pembangun paket QGIS *blind* `A` + `R1..R5`, netral, bebas FIRMS & strata).
  - `scripts/segmentasi_s1/banding_validasi_agen.py` (diperluas dengan mode **`--mode uji_blind_50`**: `manusia A vs R`, `agen tersegel vs manusia`, dan **luas positif-palsu `FP px` / `%` grid pada adegan negatif**).

---

## 4. Verifikasi, Hash Terkunci & Penyimpangan Jujur

- **Tes unit:** `pytest eval/test_validasi_agen.py -v --basetemp=D:\TEMP\pytest_val_fase2` → **`5 passed, 1 warning in 3.98s`** (`py_compile` seluruh 4 skrip lulus).
- **Hash 3 berkas terkunci (identik `2027-01-01 20:17 WIB`):**
  - `config/split_s1/uji_v1.json`: `aef42a02c357642ac4ac993edaeb851be9642e86308dce374e0cd564ee5258c7`
  - `config/split_s1/latih_val_v1.json`: `35592fa9129e07870c64c9fb15459a848529ed97b441fbaa4cebb6f8fa81f051`
  - `config/segmentasi_protokol.json`: `be7f0781728a2a57fc3a13f8cf9c22c68bf3ddcd8ce8692bff2545182efed7fc`
- **Penyimpangan jujur:**
  1. `siapkan_uji_blind_50.py` saat ini baru mengisi **`25/50`** untuk `penanda_A` dan **`26/50`** gabungan `R1–R5` (`riau_2022-08-27_0400` kebetulan selesai di tengah pembangunan `R1–R5`); jalankan ulang `siapkan_uji_blind_50.py` begitu `Batch (d)` selesai untuk melengkapi **`50/50`** (tanpa menimpa GeoJSON yang sudah diedit).
  2. Pada `uji_blind_50`, adegan `gel1` sisa (`16` adegan) memakai PNG+`.pgw`/`.prj` dari `anotasi_uji_gel1`, sedangkan adegan dengan `cache_t0` memakai GeoTIFF `EPSG:4326` (keduanya *georeferenced* identik di `EPSG:4326`).
  3. **`Batch (d)` dan `(e)` belum tuntas seluruhnya** karena total waktu unduh streaming di laptop1 adalah `~14–22 jam`; `Batch (d)` sedang berjalan aktif di latar belakang (`task-1230`).
