# Catatan Rilis Upwind `v1.0.2` (Rilis Akademik, Eksperimental)

Rilis **`v1.0.2`** memfokuskan perbaikan pada **antarmuka ringkas yang dapat dilipat di semua mode**, **penanganan galat aset statis tanpa pesan mentah HTML**, **pemeriksaan ketersediaan tab beserta perbaikan rute awal `/`**, dan **kejujuran visual peta/kartu kandidat**. Tidak ada perubahan pada parameter peringkat (`PARAMETER_HULU_DEFAULT`), logika pemilihan kandidat, ambang Otsu, atau *pipeline* hasil.

## Apa yang Berubah

1. **Antarmuka ringkas & `Collapsible` terpusat (`web/`):**
   - Komponen baru [`web/src/components/Collapsible.tsx`](../web/src/components/Collapsible.tsx) menyimpan pilihan buka/tutup per mode di `localStorage` secara aman (`try/catch`, tetap berjalan tanpa penyimpanan) dengan tombol ber-`aria-expanded` dan fokus papan ketik; keadaan awal **tertutup di semua lebar layar**.
   - **Spanduk & satu baris ringkasan selalu terlihat** di seluruh 4 mode (*Terkini*, *Hulu G2*, *Model*, *Rancangan Operasional*) bersama *chip* peringatan pendek yang dapat diklik (`Topeng belum tervalidasi`, `Topeng tersebar`, `Data usang`), sementara rincian panjang, strip angin/hotspot/sumber, kartu metrik model, pemilih adegan (jika panjang), dan teks atribusi lengkap di kaki halaman (*footer*) terlipat di `Rincian ▾` / `Atribusi lengkap ▾`.
   - Kartu koordinat adegan di pojok peta hulu diringkas menjadi tombol kecil **`i`** (tertutup bawaan); panel lapisan model tertutup bawaan pada lebar `< 1280 px`; pada lebar `< 640 px`, peta mendapat `> 50%` tinggi layar saat `Rincian` tertutup.
2. **Penanganan galat HTML & penonaktifan tab tanpa data:**
   - [`web/src/api.ts`](../web/src/api.ts) (`fetchJsonFriendly`) mendeteksi status non-2xx maupun respons HTML (`text/html` atau diawali `<`) dan melempar pesan ramah `"Data untuk tampilan ini tidak tersedia pada instalasi ini (<berkas>)"` alih-alih `"Unexpected token '<'"` (galat asli tetap dicatat di konsol).
   - Pemeriksaan startup `probeModeAvailability()` mengecek indeks tiap mode; tab tanpa berkas indeks dinonaktifkan (*tooltip* `"Data tidak tersedia pada instalasi ini"`) dan dikecualikan dari rute awal.
   - Audit & penelusuran `resolveInitialRoute` didokumentasikan di [`docs/laporan/2026-12-18_aset-statis-dasbor.md`](laporan/2026-12-18_aset-statis-dasbor.md): perbaikan memastikan `/` juga memeriksa `/hulu/terkini_kalteng.json` dan `/hulu/terkini_riau.json` serta menyelaraskan urutan prioritas (`Terkini` → `Hulu G2` → `Model` → `Mock`).
3. **Perbaikan kecil peta & kandidat:**
   - Teks label panah gerak asap di [`web/src/components/MapView.tsx`](../web/src/components/MapView.tsx) dibalik `180°` saat sudut mengarah ke paruh bawah agar selalu terbaca tegak.
   - [`web/src/components/UpwindPanel.tsx`](../web/src/components/UpwindPanel.tsx): `Kepercayaan: n` tampil sebagai `— (tidak dihitung dalam skor; kode FIRMS nominal)`, tanda `"deg"` diubah menjadi `"°"`, dan seluruh hitungan hotspot memakai pemisah ribuan (`12.516`).
4. **Pembaruan dokumen & tangkapan layar:** [`README.md`](../README.md), [`docs/PANDUAN_TERKINI.md`](PANDUAN_TERKINI.md), [`docs/Pelajari.md`](Pelajari.md), [`docs/DIAGRAM_PROSES.md`](DIAGRAM_PROSES.md), [`CITATION.cff`](../CITATION.cff), serta tangkapan layar baru di [`docs/assets/`](assets/).

## Keterbatasan Tetap Berlaku

Seluruh keterbatasan ilmiah pada [`v1.0.0`](CATATAN_RILIS_v1.0.0.md), [`v1.0.1`](CATATAN_RILIS_v1.0.1.md), dan [`docs/KETERBATASAN_DAN_ETIKA.md`](KETERBATASAN_DAN_ETIKA.md) tetap berlaku tanpa perubahan.
