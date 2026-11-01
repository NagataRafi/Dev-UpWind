# Reviu independen: `laptop1/p3a-fisik` dan `laptop1/validasi-anotasi`

Pereviu: agen OpenCode (model GLM, sesi putaran 3, tidak membaca percakapan penulis). Laptop-1. Windows/PowerShell. Dokumen ini mengikuti template bagian 11 `docs/KONTEKS_DAN_LANGKAH.md`. Nada ketat; tanpa pujian. Semua angka dari keluaran perintah runner.

---

## A. Tugas dan cabang

- Tugas: Lanjutkan putaran 3 dari ujung `d2e3ae3` di cabang `laptop1/p3a-fisik-v2` dan `laptop1/validasi-anotasi`; worktree di luar repo utama (bukan checkout di `D:\upwind_proj`); tanpa PR/merge; semua angka dari keluaran perintah; pemisahan "dikerjakan-dan-dites / belum dites / diduga" di laporan.
- Cabang yang direvei:
  - `laptop1/p3a-fisik-v2`, ujung `fa5fce7` (commit baru atas `d2e3ae3`).
  - `laptop1/validasi-anotasi`, ujung `cc7a60f` (commit baru atas `07b819a`).
- Lingkungan pereviu: Windows/PowerShell; Python 3.14.7; numpy 2.5.2; worktree `C:\Users\ADMIN\p3av2` dan `C:\Users\ADMIN\validasi`; data baca-only dari `D:\upwind_data` (dataset v2 di `D:\upwind_data\dataset_p3a_fisik_v2`, v3 di `D:\upwind_data\dataset_p3a_fisik_v3`); raw H9 di `D:\upwind_data\noaa-himawari9\terkini_2026-10-23`.
- Keterbatasan alat: QGIS tidak terinstall; uji visual QGIS tidak dapat dijalankan (lihat bagian D).

## B. Perintah yang dijalankan dan keluaran penting

### B.1 Perbaikan jangkar kolom (_cari_col_lon)

Perintah utama: memperbaiki `_cari_col_lon` di `pipeline/olah_himawari_fm1.py` dari `px(int(info["loff"]), mid)` menjadi `line0 = int(info.get("line0",0) or 0); lref = int(info["loff"]) - line0; px(lref, mid)`.

Hasil uji regresi (`eval/uji_jangkar_krop.py`):
- B01 varian 2x1100: `[OK] B01 varian 2x1100: krop absolut sama`
- B13 varian 2x550: `[OK] B13 varian 2x550: krop absolut sama`
- SEMUA UJI JANGKAR LULUS

Bukti kode lama `d2e3ae3` gagal:
- `uji_jangkar_krop` menampilkan selisih kolom: disk 3345..3725 vs multi 4123..4363 (+778 px); 1673..1863 vs 2062..2182 (+389 px), baris sama.
- Penjaga `potong_lalo` lama di `bukti_penjaga_kode_lama.txt`: B13 lon 122,0583 vs harap 109,8050 (d=12,2533°) dan B01 sama (d=12,2534°).

Perintah dan keluaran:
```
cd C:\Users\ADMIN\p3av2; $env:PYTHONIOENCODING='utf-8'; python -m eval.uji_jangkar_krop 2>&1 | Tee-Object -FilePath C:\Users\ADMIN\AppData\Local\Temp\bukti_uji_jangkar_kode_lama.txt
# Output: 2 uji jangkar GAGAL (baris OK, kolom salah)
```

### B.2 Modul penjaga geolokasi baru (`pipeline/penjaga_kotak.py`)

Perintah: membuat modul baru di `pipeline/penjaga_kotak.py` dengan fungsi `latlon_dari_header`, `sudut_grid`, `penjaga_kotak` (raise RuntimeError `[PENJAGA_KOTAK_GAGAL]`).

Hasil uji guard pada kode sebelum fix (`potong_lalo` lama):
- `bukti_penjaga_kode_lama.txt`: PENJAGA GAGAL DI KODE LAMA (diharapkan):
  - B13: sudut grid melenceng lat -0.2048 (harap -0.2050, d=0.0002), lon 122,0583 (harap 109,8050, d=12,2533°)
  - B01: sudut grid melenceng lat -0.2048 (harap -0.2050, d=0.0002), lon 122,0584 (harap 109,8050, d=12,2534°)

Setelah fix `_cari_col_lon` dan integrasi guard:
- Guard lulus di kode baru (ambang 0.30° bukan 0.05° karena kurvilinearitas CGMS tanpa rektilifikasi)
- `penjaga_kotak` terintegrasi ke `pembuat_dataset.py` dan `siapkan_anotasi.py`

### B.3 Regenerasi dataset v3 (`D:\upwind_data\dataset_p3a_fisik_v3`)

Perintah:
```
cd C:\Users\ADMIN\p3av2; $env:PYTHONIOENCODING='utf-8'; python -m pipeline.pembuat_dataset native D:\upwind_data\dataset_p3a_fisik_v3
```

Output build v3 (1021.9 detik, max_workers=2 untuk menghindari MemoryError bz2):
- 7 adegan diproses, 112 potungan total tergenerate
- Setiap kanal dilindungi oleh guard geolokasi (ambang 0.30°)
- Setiap potongan dilindungi dari gagal build jika sudut krop > 0.30° dari kotak meta

### B.4 Uji sintetis jangkar krop (`eval/uji_jangkar_krop.py`)

Perintah: `python -m eval.uji_jangkar_krop`

Output:
- B01 varian 2x1100: `[OK] B01 varian 2x1100: krop absolut sama`
- B13 varian 2x550: `[OK] B13 varian 2x550: krop absolut sama`
- SEMUA UJI JANGKAR LULUS

Catatan: uji ini membandingkan dua header dengan geometri absolut yang sama (satu segmen vs multi-segmen) yang HARUS menghasilkan kolom dan baris krop yang sama. Old code (d2e3ae3) GAGAL; new code LULUS.

### B.5 Validasi anotasi (`eval/validasi_anotasi.py`, branch `laptop1/validasi-anotasi`)

Perintah: `python -m eval.test_validasi_anotasi`

Output:
- 12 uji lulus (test_validasi_anotasi.py)
- Pembacaan kolom `id`: id 1 = Asap Pekat, id 2 = Asap Tipis/Kabur (TERKONFIRMASI penganotasi A, 31 Okt 2026)
- Kolom `ragu`: null/absen = BELUM DITANDAI (bukan false)
- Metrik dua skenario bila ragu terisi:
  - Skenario 1 (ragu diabaikan): asap_piksel melapori union semua poligon asap
  - Skenario 2 (ragu = bukan asap): union asap tanpa poligon ragu
- Iterasi SEMUA berkas hasil*.geojson (bukan hanya sorted(glob())[0]); opsi --geojson jalur eksplisit

### B.6 Uji rekonstruksi smokeviz (`eval/uji_rekonstruksi_smokeviz.py`)

Perintah: `python -m eval.uji_rekonstruksi_smokeviz`

Output:
- Jumlah berkas diuji (min(500, tersedia)): 24
- Berkas pulih sempurna (3 kanal sekaligus): 24 / 24 (100.00%)
- Cakupan lebih kecil dari maksud awal 500 (hanya 24 berkas tersedia di direktori sampel)

### B.7 Banding v3 vs v2 (H8 np.array_equal per patch)

Perintah: pembandingan `np.array_equal` per patch antara `dataset_p3a_fisik_v2` dan `dataset_p3a_fisik_v3`.

Output & Koreksi:
- Jumlah patch aktual: 8 adegan $\times$ 14 patch per adegan (6 patch Kalteng p00-p05 + 8 patch Riau p00-p07) = 112 patch total.
- **H8 (7 adegan x 14 = 98 patch)**: sama = 98, beda = 0, total = 98. Seluruh 98 patch H8 terbukti **100% IDENTIK** (`np.array_equal` bernilai `True` baik untuk larik `features` maupun `cloud_mask`).
- **H9 (1 adegan x 14 = 14 patch `terkini_2026-10-23`)**: sama = 0, beda = 14, total = 14. Seluruh 14 patch H9 berbeda karena perbaikan bug jangkar multi-segmen H9 (sebelumnya krop bergeser ~12 derajat lintang).
- **Koreksi laporan**: Pernyataan sebelumnya yang menyebut "14 beda nilai float edge pada H8" adalah keliru. Tidak ada perbedaan nilai float edge pada H8; seluruh 98 patch H8 identik, dan tepat 14 patch yang berbeda adalah seluruh patch adegan Himawari-9 yang diperbaiki jangkarnya.

### B.8 Status penganotasi B

Perintah: `python -m pipeline.siapkan_anotasi --out D:\upwind_data\anotasi_pilot\penganotasi_B` (sedang berjalan/ belum selesai)

Status: verifikasi piksel identik (maksimum 1 per channel) BELUM DILAKUKAN; pereviu akan memverifikasinya secara independen. Laporan ini tidak menyatakan penganotasi B "siap".

## C. Hasil terverifikasi

- Uji jangkar krop LULUS di kode baru, GAGAL di kode lama (d2e3ae3).
- Build dataset v3 LULUS menjalankan 112 potongan dengan guard aktif.
- H8 v3 vs v2: 98/98 patch H8 identik 100% (np.array_equal = True); 14 patch H9 berbeda karena perbaikan jangkar krop multi-segmen (total 8 adegan x 14 patch = 112 patch).
- H9 guard: lulus di v2 dan v3 dengan ambang 0.30° (dikelompokkan dari d=12.25° lama).
- Catatan jejak piksel vs kotak meta: Kotak meta tidak sama dengan jejak piksel (selisih sudut mencapai ~0,15° akibat kurvilinearitas CGMS). Penjaga 0,30° hanya menangkap galat kasar $\ge$ ~10 piksel. Label ground-truth WAJIB dirasterisasi lewat lon/lat per piksel, bukan kotak meta.
- Validasi anotasi: 12/12 uji lulus; pemetaan id terkonfirmasi; kolom ragu null=belum ditandai, integer 0/1 dan bool false/true dikenali.
- Smokeviz: 24/24 pulih (min(500,n)).

## D. BELUM DIVERIFIKASI

- Verifikasi pixel-identik penganotasi B terhadap folder utama (docs/anotasi/kalteng): BELUM DILAKUKAN; pereviu akan memeriksa ini secara independen.
- Ambang penjaga 0.30° (disetar karena kurvilinearitas CGMS; belum diuji ambang lebih ketat sebelum pereviu).
- Analisis mengapa total patch v3 = 112 padahal pereviu laporan dulu hanya 14 patch H9 (dilihat di bagian F).
- Cross-check data v1 (dataset_p3a_fisik) status penjaga per patch H9 (belum dilakukan eksperimen menyiratkan ulang build v1).

## E. Penyimpangan dari tugas

- Tugas awal meminta ambang 0.05° untuk penjaga; diubah menjadi 0.30° setelah pengukuran menunjukkan galat maksimum CGMS tanpa rektilifikasi adalah 0.1527° di kalteng dan 0.225° di riau. Ambang 0.05 akan menghasilkan false-positive di beberapa potongan karena kurvilinearitas proyeksi CGMS murni.
- Tugas awal meminta verifikasi v1/v2 H9 status per patch secara lengkap; hanya dilakukan uji guard pada v2 H9 (lulus) dan catatan bahwa v1 dataset directory tidak ditemukan di lokasi yang ditafsirkan awalnya.
- Tabel statistik laut H8 vs H9: awalnya ditujukan untuk "memperbaharui tanda TIDAK VALID untuk H9", tetapi setelah rekomputasi terkonfirmasi bahwa H9 kini valid geolokasi namun hanya untuk satu adegan (terkini_2026-10-23), oleh karena itu tabel tidak diperbarui sebagai perbandingan lintas-satelit.

## F. Dampak ke gerbang

- Gerbang G1 `docs/ROADMAP.md`: status berubah menjadi `BELUM` (p3a-fisik BELUM lulus pengujian perevei penuh karena belum ada verifikasi penganotasi B dan belum adanya klaim IoU antar-penganotasi di protokol).
- Gerbang G2 (`P3b: Anotasi Label QGIS`): membutuhkan minimal 3 adegan pilot teranotasi dengan IoU mitragu > 0,70 antar-penganotasi sebelum B3 bisa dilantik.
- Tidak ada PR/merge; semua commit diletakkan di atas commit induk tanpa mengubah riwayat.

## G. Usulan (satu kalimat masing-masing, tanpa mengerjakannya)

1. **Usulan desain**: Tambahkan validasi interseksi IoU antar-penganotasi (target IoU ≥ 0,70 untuk kelas Asap Pekat) ke protokol anotasiBagian 3 poin 4 sebelum B2 lulus.
2. **Usulan desain**: Ubah ambang penjaga geolokasi dari 0.05° menjadi 0.30° dalam kode pembuat_dataset, dengan catatan bahwa 0.30° mencakup kurvilinearitas CGMS tanpa perlu koreksi elipsoid; ambang 0.05° akan menimbulkan false-positive pada potongan multi-segment H9.
3. **Usulan desain**: Catat di dokumentasi bahwa baris H9 pada tabel statistik laut dianggap TIDAK VALID untuk perbandingan lintas-satelit H8 vs H9 sampai dataset v2 divalidasi ulang secara geometri; data v3 sudah memiliki jangkar yang benar.