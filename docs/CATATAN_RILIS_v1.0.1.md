# Catatan Rilis Upwind `v1.0.1` (Rilis Akademik, Eksperimental)

Rilis **`v1.0.1`** adalah rilis pemeliharaan kode sumber dan dokumentasi yang berfokus pada **kejujuran peringatan antarmuka**, **pemisahan dependensi alur terkini**, dan **ketahanan rangkaian tes di lingkungan tanpa data lokal `D:\upwind_data`**. **Tidak ada perubahan** pada parameter peringkat (`PARAMETER_HULU_DEFAULT`), logika pemilihan kandidat, ambang Otsu, ataupun hasil evaluasi model dibanding [`v1.0.0`](CATATAN_RILIS_v1.0.0.md).

## Apa yang Berubah

1. **Dependensi jalur terkini (`requirements-terkini.txt`):**
   - Menambahkan [`requirements-terkini.txt`](../requirements-terkini.txt) hasil penelusuran impor aktual [`pipeline/jalankan_terkini.py`](../pipeline/jalankan_terkini.py) (`numpy`, `pillow`, `python-dotenv`, `requests`, `scipy`, `matplotlib` untuk Python `3.14`).
   - Memastikan bahwa `torch` **tidak** dibutuhkan untuk menjalankan `jalankan_terkini.py` (hanya dipakai modul model `pilot/`, `pipeline/inferensi_hasil_dasbor.py`, dan eksekusi rangkaian `pytest` penuh).
2. **Ketahanan uji tanpa data lokal (`UPWIND_DATA_ROOT`):**
   - Uji pada `eval/` yang bergantung pada artefak lokal `D:\upwind_data` (sebelumnya `9` gagal + `12` galat di server Linux) kini otomatis `skip` dengan alasan jelas apabila berkas lokal tidak tersedia, tanpa mengurangi jumlah tes lulus di lingkungan pengembangan (`191` tes tetap berjalan dan lulus saat data lokal tersedia).
3. **Peringatan sebaran topeng & kejujuran label di dasbor (`web/`):**
   - Menghitung jarak geodesik WGS84 `sentroid_asap`–`tepi_hulu` di sisi klien dan membandingkannya dengan `d_maks` dari JSON; bila melebihi `d_maks`, menampilkan peringatan kuning: *"Topeng tersebar: jarak sentroid–tepi hulu X km melebihi jangkauan asap d_maks Y km; titik acuan hulu tidak mewakili satu gumpalan asap. Hasil peringkat tidak bermakna."*
   - Mengukur dan melaporkan metrik dua adegan studi kasus G2 v3 pada [`docs/laporan/2026-12-18_sebaran-topeng.md`](laporan/2026-12-18_sebaran-topeng.md) (`kalteng_2019-09-24`: `143 km > 120 km`; `kalteng_2023-10-02`: `122 km > 56 km`).
   - Memperjelas label `"Hotspot masuk (24 jam)"`, `"Lolos: X dari Y hotspot dalam jendela ±12 j dari scene"`, serta menghapus pengulangan pada peringatan topeng Otsu.
4. **Ringkasan tampilan seluler (`< 640 px`) & dokumentasi batas spasial:**
   - Pada layar `< 640 px`, strip rincian dilipat di dalam `<details>` tertutup secara bawaan bertajuk `Rincian` (dan kartu koordinat tidak menutupi peta) tanpa melipat peringatan `EKSPERIMENTAL` maupun peringatan topeng.
   - Mendokumentasikan di [`docs/DESAIN_TITIK_PANAS_HULU.md`](DESAIN_TITIK_PANAS_HULU.md) dan [`docs/PANDUAN_TERKINI.md`](PANDUAN_TERKINI.md) titik acuan tunggal `tepi_hulu` pada `pipeline/smoke_to_source.py` serta perbedaan batas kotak FIRMS (`BBOX_AREAS`) terhadap domain topeng Himawari (`KOTAK_GRID`).

## Keterbatasan Tetap Berlaku

Seluruh keterbatasan ilmiah pada [`v1.0.0`](CATATAN_RILIS_v1.0.0.md) dan [`docs/KETERBATASAN_DAN_ETIKA.md`](KETERBATASAN_DAN_ETIKA.md) tetap berlaku: evaluasi segmentasi `dataset_g2_v3` baru mencakup `3` adegan Kalteng dengan rata-rata IoU `≤ 0,12` dan positif palsu `20–30%` pada adegan awan tanpa asap, belum ada validasi wilayah Riau, dan peringkat hulu **bukan** atribusi kausal maupun sistem peringatan operasional.
