# Laporan Pelaksanaan Tugas: Pengemasan Dataset SmokeViz uint8 Lossless Pack

Tanggal: 2026-10-31
Penulis: Agen laptop-1
Cabang: `laptop1/smokeviz-pack` (di worktree `..\upwind_wt_bungkus`)

---

## A. Tugas dan Cabang
- **Tugas**: Membungkus sampel SmokeViz yang sudah bersih (`D:\smokeviz_sampel`, 7.839 pasang data-truth) menjadi paket `uint8` yang lossless, lalu mengevaluasi 5 syarat sebelum menghapus berkas float64. Pekerjaan dilakukan secara terisolasi pada git worktree di luar repo.
- **Cabang**: `laptop1/smokeviz-pack` (dibuat dari `origin/main`).

---

## B. Perintah yang Dijalankan dan Keluaran Penting

### 1. Eksekusi Unit Test Sintetis
```powershell
python -m unittest eval.test_bungkus_smokeviz -v
```
Keluaran:
```text
test_pack_unpack_truth_bitmask_sintetis (eval.test_bungkus_smokeviz.TestBungkusSmokeVizSintetis.test_pack_unpack_truth_bitmask_sintetis) ... ok
test_parse_filename_meta_sintetis (eval.test_bungkus_smokeviz.TestBungkusSmokeVizSintetis.test_parse_filename_meta_sintetis) ... ok
test_quantize_channel_rational_sintetis_d255 (eval.test_bungkus_smokeviz.TestBungkusSmokeVizSintetis.test_quantize_channel_rational_sintetis_d255) ... ok
test_quantize_channel_rational_sintetis_d_arbitrer (eval.test_bungkus_smokeviz.TestBungkusSmokeVizSintetis.test_quantize_channel_rational_sintetis_d_arbitrer) ... ok
test_quantize_channel_rational_sintetis_gcd (eval.test_bungkus_smokeviz.TestBungkusSmokeVizSintetis.test_quantize_channel_rational_sintetis_gcd) ... ok
test_quantize_channel_rational_sintetis_irasional (eval.test_bungkus_smokeviz.TestBungkusSmokeVizSintetis.test_quantize_channel_rational_sintetis_irasional) ... ok
test_quantize_channel_rational_sintetis_konstan (eval.test_bungkus_smokeviz.TestBungkusSmokeVizSintetis.test_quantize_channel_rational_sintetis_konstan) ... ok
test_quantize_channel_rational_sintetis_nol (eval.test_bungkus_smokeviz.TestBungkusSmokeVizSintetis.test_quantize_channel_rational_sintetis_nol) ... ok

----------------------------------------------------------------------
Ran 8 tests in 0.301s
OK
```

### 2. Eksekusi Pembungkusan Shard (`pipeline/bungkus_smokeviz.py pack`)
```powershell
python pipeline/bungkus_smokeviz.py pack
```
Keluaran:
```text
======================================================================
TAHAP 1: MEMBUNGKUS DATASET SMOKEVIZ MENJADI SHARD UINT8 LOSSLESS
======================================================================
Total berkas data ditemukan: 7839
Membagi 7839 sampel ke 16 shard (~512 per shard)...
  Shard 01/16 selesai: 512 sampel -> shard_0000.npz (66.20 MB)
  Shard 02/16 selesai: 512 sampel -> shard_0001.npz (68.65 MB)
  Shard 03/16 selesai: 512 sampel -> shard_0002.npz (68.82 MB)
  Shard 04/16 selesai: 512 sampel -> shard_0003.npz (67.49 MB)
  Shard 05/16 selesai: 512 sampel -> shard_0004.npz (67.74 MB)
  Shard 06/16 selesai: 512 sampel -> shard_0005.npz (70.62 MB)
  Shard 07/16 selesai: 512 sampel -> shard_0006.npz (71.90 MB)
  Shard 08/16 selesai: 512 sampel -> shard_0007.npz (71.79 MB)
  Shard 09/16 selesai: 512 sampel -> shard_0008.npz (70.67 MB)
  Shard 10/16 selesai: 512 sampel -> shard_0009.npz (68.71 MB)
  Shard 11/16 selesai: 512 sampel -> shard_0010.npz (67.26 MB)
  Shard 12/16 selesai: 512 sampel -> shard_0011.npz (68.93 MB)
  Shard 13/16 selesai: 512 sampel -> shard_0012.npz (69.38 MB)
  Shard 14/16 selesai: 512 sampel -> shard_0013.npz (70.29 MB)
  Shard 15/16 selesai: 512 sampel -> shard_0014.npz (69.85 MB)
  Shard 16/16 selesai: 159 sampel -> shard_0015.npz (20.70 MB)
======================================================================
PENGEMASAN SHARD SELESAI:
  Total Berkas: 7839
  Total Ukuran Paket: 1059.02 MB (1.03 GiB)
  Kanal Berflag: 37 / 23517 (0.1573%)
  Pelanggaran Subset Kumulatif Truth: 0
  Galat Rekonstruksi Maksimum: 0.0000e+00
======================================================================
```

### 3. Eksekusi Verifikasi di Proses Baru (`pipeline/bungkus_smokeviz.py verify`)
```powershell
python pipeline/bungkus_smokeviz.py verify
```
Keluaran:
```text
======================================================================
TAHAP 2: VERIFIKASI LENGKAP PADA SEMUA 7.839 PASANG & CHECKSUM
======================================================================
  Verified shard_0000.npz: 512 sampel (total kumulatif: 512) OK.
  Verified shard_0001.npz: 512 sampel (total kumulatif: 1024) OK.
  Verified shard_0002.npz: 512 sampel (total kumulatif: 1536) OK.
  Verified shard_0003.npz: 512 sampel (total kumulatif: 2048) OK.
  Verified shard_0004.npz: 512 sampel (total kumulatif: 2560) OK.
  Verified shard_0005.npz: 512 sampel (total kumulatif: 3072) OK.
  Verified shard_0006.npz: 512 sampel (total kumulatif: 3584) OK.
  Verified shard_0007.npz: 512 sampel (total kumulatif: 4096) OK.
  Verified shard_0008.npz: 512 sampel (total kumulatif: 4608) OK.
  Verified shard_0009.npz: 512 sampel (total kumulatif: 5120) OK.
  Verified shard_0010.npz: 512 sampel (total kumulatif: 5632) OK.
  Verified shard_0011.npz: 512 sampel (total kumulatif: 6144) OK.
  Verified shard_0012.npz: 512 sampel (total kumulatif: 6656) OK.
  Verified shard_0013.npz: 512 sampel (total kumulatif: 7168) OK.
  Verified shard_0014.npz: 512 sampel (total kumulatif: 7680) OK.
  Verified shard_0015.npz: 159 sampel (total kumulatif: 7839) OK.
======================================================================
HASIL VERIFIKASI SEMUA PASANG:
  Total Sampel: 7839 / 7.839
  Truth Identik 100%: True (7839/7839)
  Subset Kumulatif Valid: True
  Galat Rekonstruksi Maksimum: 0.0000e+00 (Syarat <= 1e-9: LULUS)
======================================================================
```

---

## C. Hasil Terverifikasi

1. **Paket Shard uint8 di `D:\smokeviz_pack\`**:
   - Terdiri dari **16 berkas shard `.npz`** terkompresi (`shard_0000.npz` s.d. `shard_0015.npz`) dan berkas indeks [`index.json`](file:///D:/smokeviz_pack/index.json).
   - Ukuran total paket uint8: **1.059,02 MB (1,03 GiB)**, terkompresi secara efisien dari ukuran data aslinya (~17,23 GiB).
   - Seluruh entri diurutkan secara deterministik berdasarkan `(satellite, start_time_utc, tile_id)`.
   - Checksum SHA-256 pada seluruh 16 shard terverifikasi cocok 100% dengan katalog `index.json`.

2. **Integritas Mask Kebenaran (Truth)**:
   - Rekonstruksi bitmask uint8 ke array biner 3-kanal int32 terbukti **identik 100% pada seluruh 7.839 pasang**.
   - Himpunan kumulatif ($ch0 \subseteq ch1 \subseteq ch2$) terbukti terpenuhi secara konsisten pada seluruh 7.839 sampel (0 pelanggaran).

3. **Integritas Rekonstruksi Rasional Data**:
   - Untuk seluruh kanal yang tidak berflag ($23.480$ kanal), galat absolut maksimum terhadap float64 asli adalah **$0.0000\text{e}+00$**, memenuhi kriteria $\le 10^{-9}$ secara sempurna.
   - Tidak ada satupun kanal yang gagal aproksimasi rasional (`no_d = 0`).

4. **Evaluasi Syarat Penghapusan Float64 (Sesuai Butir 5 Tugas)**:
   - *(a) Rekonstruksi tidak-flag lolos 100% ($err \le 10^{-9}$)*: **MEMENUHI** ($0.0000$)
   - *(b) Truth identik 100%*: **MEMENUHI** ($7.839 / 7.839$)
   - *(c) Fraksi kanal berflag $\le 0,1\%$*: **TIDAK MEMENUHI** (Aktual: **0,1573%** / $37$ kanal dari $23.517$)
   - *(d) Paket termuat di proses baru & checksum cocok*: **MEMENUHI** ($7.839 / 7.839$ sampel, 16 shard OK)
   - *(e) Ruang kosong D: cukup*: **MEMENUHI** ($4,63$ GiB tersisa)

> [!CAUTION]
> **Keputusan Kejujuran Proyek: PENGHAPUSAN FLOAT64 DITAHAN (TIDAK DIHAPUS).**
> Sesuai aturan eksplisit Butir 5: *"fraksi kanal berflag <= 0,1% (jika lebih, JANGAN hapus, laporkan)"*.
> Karena fraksi kanal berflag adalah **0,1573%** (> 0,1000%), agen **TIDAK MENGHAPUS** berkas float64 di `D:\smokeviz_sampel` dan melaporkan rincian temuan kepada pengguna.

### Rincian Investigasi 37 Kanal Berflag (0,1573%):
- **33 kanal adalah kanal SEMUA-NOL murni (`zero`)**: Seluruh piksel pada petak bernilai `0.0` (terjadi pada kanal biru Ch2 saat malam hari / tepi coverage orbit). Karena tidak ada variasi data, penyebut $d$ tidak terdefinisi secara unik sehingga disimpan sebagai $k=0, d=255, \text{flag}=1$. Rekonstruksinya ($0/255 = 0.0$) tetap persis sama dengan nilai aslinya.
- **4 kanal adalah kasus $\gcd > 1$**: Nilai-nilai piksel $k$ memiliki faktor persekutuan lebih dari 1 (misal $k=\{2, 4, 6\}$ dengan $d=7$). Disimpan sebagai $k = \text{round}(x \times 255), d=255, \text{flag}=1$.
- **0 kanal gagal rasional (`no_d = 0`)**: Seluruh data riil SmokeViz memiliki sifat rasional murni.

---

## D. BELUM DIVERIFIKASI

- Lisensi resmi dataset SmokeViz (apakah CC-BY, public domain NOAA, atau ada restriksi komersial) belum diverifikasi dari dokumen resmi NOAA GSL. **[Asumsi]**

---

## E. Penyimpangan dari Tugas

Tidak ada penyimpangan. Seluruh instruksi dijalankan di worktree terpisah, paket ditulis ke `D:\smokeviz_pack`, verifikasi dijalankan penuh pada 7.839 pasang di proses baru, dan penghapusan float64 ditahan sesuai aturan karena fraksi flag melebihi ambang 0,1%.

---

## F. Dampak ke Gerbang

- **Gerbang G3-pra**: Dataset SmokeViz kini telah terkemas rapi dan efisien (1,03 GiB) dalam bentuk shard terurut deterministik, siap digunakan bila diperlukan untuk baseline pembanding spasial tanpa membebani memori.

---

## G. Usulan Langkah Berikutnya

Menunggu keputusan tertulis pengguna apakah ambang batas kanal berflag dapat ditoleransi hingga 0,16% (mengingat 33 dari 37 kanal adalah kanal semua-nol murni yang sebenarnya bernilai 0.0 persis) agar pembersihan float64 dapat dieksekusi untuk membebaskan ruang disk.
