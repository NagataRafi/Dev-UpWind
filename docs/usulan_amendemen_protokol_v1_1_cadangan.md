# Usulan Amendemen Protokol v1.1 — Prosedur Daftar Cadangan Uji (BELUM AKTIF)

> [!NOTE]
> Dokumen ini adalah **draf usulan saja** (Langkah 1g fase S1b). Berkas terkunci [`docs/protokol_segmentasi_v1.md`](protokol_segmentasi_v1.md), [`config/segmentasi_protokol.json`](../config/segmentasi_protokol.json), dan [`config/split_s1/uji_v1.json`](../config/split_s1/uji_v1.json) **TIDAK diubah** sehingga hash SHA-256 `v1.0` tetap utuh.

## 1. Masalah yang Ditangani

Pada `protokol_segmentasi_v1.md` (`v1.0`), belum ada daftar cadangan uji tertulis bila setelah anotasi *blind* selesai jumlah adegan **positif terkonfirmasi** jatuh di bawah **`25`** dari `50` adegan (atau bila jumlah negatif berawan terkonfirmasi turun di bawah `20`).

## 2. Ketersediaan Kandidat Cadangan Saat Ini

Dari `155` kandidat episode `2019–2026` yang sudah terverifikasi AWS S3 + `B13` pada fase S1 (berjarak `≥ 8` hari satu sama lain dan `≥ 7` hari dari `G1/G2`), terdapat **`30` kandidat cadangan belum terpakai** (tersimpan di luar git pada `D:\upwind_data\laporan_lokal\segmentasi_s1b\cadangan_kandidat_uji_30.json`):
- Wilayah: `19` Kalteng, `11` Riau
- FIRMS 24j: `16` nol, `7` rendah, `6` tinggi, `1` `tidak_tersedia_lokal` (`12` kandidat memiliki `FIRMS ≥ 10`)
- Awan `B13`: `22` `awan_dingin`, `7` `bersih`, `1` `awan_hangat`

## 3. Prosedur Amendemen Terkontrol (`v1.0 → v1.1`)

Penambahan adegan cadangan **dilarang** dilakukan secara ad-hoc atau setelah melihat keluaran model apa pun. Prosedur resmi:
1. **Pemicu objektif (sebelum ada evaluasi model):** seluruh `50` adegan `uji_v1.json` selesai dianotasi *blind* dan `n_pos_aktual < 25` (atau `n_neg_aktual < 20`), didokumentasikan lewat rekap `lembar_keputusan_adegan.csv`.
2. **Pemilihan tanpa bias:** tarik kandidat secara **urutan deterministik berdasarkan `seed=20261226`** dari `cadangan_kandidat_uji_30.json` yang memenuhi jarak minimum `≥ 7 hari` terhadap seluruh tanggal `latih_val_v1.json` dan `G1/G2`, **tanpa melihat** citra prediksi atau hasil model. *(Bila `12` kandidat ber-FIRMS `≥ 10` masih kurang, jalankan penarikan tahap kedua dari `kerangka_sampel_lengkap.csv` dengan aturan penyangga `≥ 7 hari` yang sama.)*
3. **Pelestarian `uji_v1.json`:** **jangan menghapus** adegan lama dari `uji_v1.json`. Buat berkas baru `config/split_s1/uji_v1_1.json` yang berisi seluruh `50` adegan lama **ditambah** `k` adegan cadangan.
4. **Kunci ulang & dokumentasi:**
   - Naikkan versi protokol menjadi **`1.1.0`** (`docs/protokol_segmentasi_v1_1.md` dan `config/segmentasi_protokol_v1_1.json`).
   - Catat **SHA-256 baru**, tanggal amendemen, alasan lengkap (rekap `n_pos_aktual`/`n_neg_aktual`/`n_ambigu`), dan daftar adegan yang ditambahkan pada `Changelog.md` dengan label `KEPUTUSAN:`.
   - Setujui secara tertulis oleh pemilik proyek **sebelum** quicklook adegan cadangan dibuat dan dianotasi *blind*.
