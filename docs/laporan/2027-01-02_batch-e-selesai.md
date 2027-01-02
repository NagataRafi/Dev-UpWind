# Laporan Fase 2: Batch (e) Selesai — 75/75 Usulan Agen `latih_val_v1` Dibekukan

Tanggal: 2027-01-02 16:33 WIB (09:33 UTC)  
Cabang: `laptop1/agen-anotasi-v2` (PR #109 — **TIDAK digabung otomatis**)  
Berkas terkunci: **tidak diubah** (SHA-256 diverifikasi identik di bawah).

## 1. Ringkasan Status

Seluruh **125/125 adegan S1** (`75 latih_val_v1` + `50 uji_v1`) kini memiliki lapisan lokal di `D:\upwind_data\quicklook_v2\`.

| Kelompok | Adegan | Unduh baru | Durasi aktif | Rerata | Status usulan agen | Status paket manusia |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| Batch `(a)` (`latih_val` pilot v2b) | 6 | 0 (cache) | — | — | 6/6 beku (`1 ada_asap`, `5 tidak_ada_asap`) | Contoh `R1`/`R2` di `validasi_agen_paket_batch_a\` |
| Batch `(b)` + `(c)` (`uji 1–25` / `gel1`) | 25 | 3,761 GB (6 baru) | 2,15 jam | 0,485 MB/dtk | 25/25 **TERSEGEL** di `uji_TERSEGEL\` (`0 ada_asap`, `2 ambigu`, `23 tidak_ada_asap`) | 100% *blind* di `anotasi_uji_blind_50\` |
| Batch `(d)` (`uji 26–50`) | 25 | 5,167 GB | 3,23 jam | 0,445 MB/dtk | **Tidak dibuat** (sesuai keputusan) | 100% *blind* di `anotasi_uji_blind_50\` |
| **Batch `(e)` (`latih_val` sisa)** | **69** | **17,266 GB** | **9,30 jam** | **0,516 MB/dtk** | **69/69 beku** (`2 ada_asap`, `67 tidak_ada_asap`) | Siap dibuatkan paket validasi |
| **Total unduhan baru `(b)+(d)+(e)`** | **100** | **26,194 GB** | **14,68 jam** | — | — | **50 adegan uji terlindungi dua anotator independen** |

*(Catatan: total `(b)+(d)+(e)` dihitung ulang langsung dari berkas log `unduh_batch_b.log`, `unduh_batch_d.log`, dan `unduh_batch_e.log`: `3.760.708.900 + 5.167.135.876 + 17.266.013.487 = 26.193.858.263 B` dalam `7.747,8 + 11.610,0 + 33.490,3 = 52.848,1 s`.)*

## 2. Rincian Unduhan Batch `(e)` (Dihitung Ulang dari Log)

Sumber: `D:\upwind_data\laporan_lokal\agen_anotasi\unduh_batch_e.log`.

- **Total unik:** `69/69` adegan selesai (`status=ok`), `17.266.013.487 B` (`17,266 GB`), `33.490,3 s` (`9,30 jam`), rerata `0,516 MB/dtk`.
- **Mode `v2b` (20 adegan):** `12.283.878.748 B` (`12,284 GB`), `22.808,1 s` (`6,34 jam`), rerata `0,539 MB/dtk`.
- **Mode `ringan` (49 adegan):** `4.982.134.739 B` (`4,982 GB`), `10.682,2 s` (`2,97 jam`), rerata `0,466 MB/dtk`.
- **Kekurangan latar (`bg_miss > 0`, 4 baris `WARN`):**
  - `kalteng_2020-10-08_0500`: `bg=27/28` (`miss=1`)
  - `kalteng_2022-09-17_0400`: `bg=26/28` (`miss=2`)
  - `kalteng_2024-10-09_0300`: `bg=27/28` (`miss=1`)
- **Kondisi disk & pembersihan sementara:** `tmp_raw_agen` kosong (`[]`), ruang kosong `D:` **`7,385 GiB`** (aman di atas ambang `3,0 GiB`), ruang kosong `C:` **`3,952 GiB`**.

## 3. Hasil Inspeksi Visual & Pembekuan Usulan Agen `latih_val_v1` (75/75)

Semua keputusan didasarkan murni pada inspeksi visual citra buta (`quicklook_v2b_*.png` untuk 20 adegan `v2b` dan `panel_*.png` untuk 49 adegan `ringan`), tanpa melihat kolom strata metadata (`firms_24h`, `season`, `b13_f_cold`) dan tanpa data eksternal. Verifikasi *zoom* tambahan (`RGB`, `B13`, `B07-B13`) dilakukan pada tiga adegan yang tampak meragukan (`kalteng_2023-09-06_0100`, `kalteng_2023-10-27_0500`, `riau_2026-08-17_0100`), serta overlay verifikasi kontur `v3` diperiksa ulang sebelum membekukan dua adegan positif.

- **Batch `(a)` (6 adegan):** `1 ada_asap` (`kalteng_2023-09-25_0700`), `5 tidak_ada_asap`.
- **Batch `(e)` — `v2b` (20 adegan):** `20 tidak_ada_asap` (catatan: `kalteng_2023-10-27_0500` diberi keyakinan `3/5` karena kabut/glint sangat difus di Laut Jawa tanpa plume koheren dari darat).
- **Batch `(e)` — `ringan` (49 adegan):** **`2 ada_asap`**, `47 tidak_ada_asap`:
  1. **`kalteng_2026-09-04_0100`** (`ada_asap`, keyakinan `4/5`, `31` fitur: `6 jelas` / `25 tidak_yakin`): kepulan tajam mengipas dari `~114,0°E -3,1°S` ke barat laut dan selubung asap kebiruan halus di Kalteng tengah-timur; `TB13<265K = 0,0%`, `BTD>20K = 2,7%`; `B07 max = 348,9 K` (`23` piksel `B07>325K & BTD>25K`, `7` piksel `>340K`). Masker kontur `v3`: `jelas = 38,59%`, `tidak_yakin = 14,67%`.
  2. **`kalteng_2026-09-15_0400`** (`ada_asap`, keyakinan `4/5`, `27` fitur: `5 jelas` / `22 tidak_yakin`): beberapa kepulan asap tegas mengarah tenggara dari `111,0–115,4°E` ke pesisir Kalteng; `TB13<265K = 0,0%`; `B07 max = 357,2 K` (`222` piksel `B07>325K & BTD>25K`, `33` piksel `>340K`). Masker kontur `v3`: `jelas = 19,88%`, `tidak_yakin = 10,13%` (sedimen/kumulus laut `lat < -3,22°S & lon < 113,65°E` dikeluarkan).
- **Rekap `latih_val` lengkap:** **`75/75` unik**, `missing_from_split = []`, `extra_not_in_split = []`, `3 ada_asap`, `0 ambigu`, `72 tidak_ada_asap`, **`latih_val_integrity_bad_sha = 0`** (seluruh SHA-256 GeoJSON dan `catatan_agen.json` di disk cocok dengan manifest).

## 4. Hash Manifest & Berkas Terkunci

| Berkas | Baris / Status | SHA-256 |
| --- | --- | --- |
| `D:\upwind_data\anotasi_agen\latih_val\manifest_sha256_append_only.jsonl` | `75` (`a=6`, `e=69`) | `1bec9023a1d924bde1908366bfbedb9e74fc042e5feaa134ec803b402fd3ec37` |
| `D:\upwind_data\anotasi_agen\uji_TERSEGEL\manifest_sha256_append_only.jsonl` | `25` (tidak disentuh) | `1d4c549e6ee38d2e4f1368243fec494cfec31c6fc9952e04829c3d69363ca9be` |
| `config/split_s1/uji_v1.json` | Terkunci, identik | `AEF42A02C357642AC4AC993EDAEB851BE9642E86308DCE374E0CD564EE5258C7` |
| `config/split_s1/latih_val_v1.json` | Terkunci, identik | `35592FA9129E07870C64C9FB15459A848529ED97B441FBAA4CEBB6F8FA81F051` |
| `config/segmentasi_protokol.json` | Terkunci, identik | `BE7F0781728A2A57FC3A13F8CF9C22C68BF3DDCD8CE8692BFF2545182EFED7FC` |

Paket uji *blind* `D:\upwind_data\anotasi_uji_blind_50\` tetap lengkap (`penanda_A`, `penanda_R1..R5`; 50 adegan uji terlindungi dua anotator independen).

## 5. Penyimpangan & Batas Metode (Jujur)

1. **Dua adegan asap besar berada di `panel_ringan`, bukan `v2b`:** baik `kalteng_2026-09-04_0100` maupun `kalteng_2026-09-15_0400` masuk rute `panel_ringan` (tanpa anomali latar `±14 hari`). Ini membuktikan bahwa perutean berbasis strata (`firms_24h`, dll.) tidak boleh dipakai untuk melewatkan inspeksi visual, dan juga menjelaskan bahwa asap tipis di 47 adegan `ringan` lainnya berisiko terlewat tanpa panel anomali latar.
2. **Batas `B07-B13 > 20 K` memotong inti asap pekat:** pada `kalteng_2026-09-15_0400`, area asap sangat tebal di utara (`111,5–113,8°E, -0,8°–-1,8°S`) memiliki `BTD median = 27,3 K` akibat pantulan surya `3,9 µm` dan/atau pencampuran awan rendah. Masker `v3` membatasi kelas `jelas` pada `BTD <= 15 K` dan menempatkan bagian tepi ber-`BTD` tinggi sebagai `tidak_yakin`, sehingga **peninjau manusia wajib memeriksa ulang inti utara tersebut**.
3. **Keterbatasan `kalteng_2026-09-04_0100`:** selubung asap kebiruan tipis memanjang hingga tepi barat domain (`109,9°E`) sehingga kontur berhenti pada batas bingkai; pencampuran asap tipis dan awan rendah di utara perlu dirapikan manusia.
4. **Rasio positif rendah pada usulan agen (`3/75` `latih_val`, `0/25` `gel1`):** mengingat hasil Pilot Gratis sebelumnya pada `dataset_g2_v3` (`IoU(i) = 0,1656–0,3370`, `FP = 2,686%–7,056%`, negatif `FP = 0`), hasil **`tidak_ada_asap` oleh agen BUKAN bukti ketiadaan asap tipis**. Peninjauan dan koreksi manusia tetap wajib sebelum data `latih_val` dipakai melatih model.
5. **Gangguan unduhan sementara:** selama Batch `(e)` sempat terjadi pemotongan berkas `.bz2` (diperbaiki di komit `5089358` dengan retry 3× per band), lonjakan HTTP 502 sementara, dan restart server yang menghentikan `task-1333` di `46/69`; seluruhnya dilanjutkan bersih dari cache setelah menghapus satu folder sementara `tmp_raw_agen\riau_2024-08-06_0800\`.
6. **Tidak mengubah kode produksi atau menjalankan ulang `pytest`:** tidak ada berkas kode/skrip produksi yang diubah pada komit ini; hasil tes sebelumnya tetap berlaku (`eval/test_validasi_agen.py`: `5 passed`, `eval/test_quicklook_v2.py`: `8 passed`).
7. **Uji visual QGIS:** berkas `.qgs` GeoTIFF murni Python pada `anotasi_uji_blind_50\` tetap perlu diuji buka secara visual di QGIS oleh pengguna sebelum distribusi ke `A` dan `R1..R5`.
8. **Skrip di luar lingkup:** `scripts/segmentasi_s1/buat_gambar_artikel.py` dibiarkan tidak dilacak (*untracked*) dan tidak ikut di-commit.

## 6. Tindak Lanjut yang Disarankan

1. Uji buka satu proyek `.qgs` di QGIS untuk `D:\upwind_data\anotasi_uji_blind_50\`, lalu distribusikan ke `penanda_A` dan `penanda_R1..R5`.
2. Bangun paket validasi manusia untuk `75` adegan `latih_val` dengan `siapkan_validasi_agen.py` (memprioritaskan verifikasi 3 adegan `ada_asap`, `kalteng_2023-10-27_0500`, dan adegan kering `panel_ringan` seperti `kalteng_2026-06-09_0800`/`kalteng_2026-07-18_0100`/`kalteng_2026-04-16_0600`).
3. Putuskan apakah `latih_val` tetap di laptop atau mulai diunggah ke Kaggle setelah validasi manusia selesai.
4. Tinjau PR #109 (`laptop1/agen-anotasi-v2`) sebelum digabung manual.
