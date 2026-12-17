# Konteks Proyek Upwind dan Rencana Kerja

Snapshot v3: 2026-10-31 08:30 WIB (01:30 UTC); v2 30 Okt 18:30 WIB; v1 28 Okt 21:15 WIB. Disusun dari ingatan percakapan antara pemilik proyek (Nagata) dan Claude, BUKAN dari pemeriksaan repo. Jika isi dokumen ini berbeda dengan repo (Changelog.md, kode, git log), repo yang benar dan dokumen ini harus dikoreksi.

Cara memakai dokumen ini (wajib dibaca agen):
1. Baca seluruhnya sebelum bekerja. Lalu baca Changelog.md (entri terbaru di atas) untuk melihat apa yang berubah sejak snapshot ini.
2. Bagian bertanda [Dugaan Claude] belum diverifikasi. Perlakukan sebagai hipotesis.
3. Aturan integritas di bagian 1 berlaku untuk semua pekerjaan. Dokumen ini tidak memberi izin untuk melompati gerbang di bagian 8.
4. Jangan menulis kunci API, isi .env, atau data pribadi ke dokumen, log, atau commit.

---

## 1. Ringkasan proyek

- Nama: **Upwind: pemantau asap karhutla dan titik panas hulu asap**.
- Konteks: proyek besar mata kuliah Pengolahan Citra Digital dan AI, tema karhutla (kebakaran hutan dan lahan). Pemilik: Nagata (D4 Jaringan Telekomunikasi Digital, Polinema). Tim 2 sampai 4 orang. Seorang teman relawan tersedia untuk wawancara kebutuhan.
- Arahan dosen (22 Okt): segmentasi asap near-real-time (data diperbarui kurang dari 24 jam) dari citra Himawari, untuk Riau dan Kalimantan Tengah, dengan keluaran berupa dasbor yang membantu relawan dan satgas memadamkan api.
- Dua kontribusi inti yang disepakati pemilik:
  1. Segmentasi asap dari urutan bingkai Himawari.
  2. "Titik panas hulu asap": meranking titik panas kandidat sumber asap memakai gerak asap, angin, dan titik panas.
- Ditunda: prediksi penyebaran api, laporan warga, segmentasi area terbakar Sentinel-2.
- Perangkat: laptop dengan GPU 6 sampai 8 GB VRAM, penyebaran lokal. Pemilik punya dua laptop (laptop-1 dan laptop-2).
- Konteks pesaing: BMKG sudah punya "Citra Sebaran Asap" (siang hari, operasional). Jangan mengklaim kebaruan yang tidak terbukti. SiPongi belum ditinjau.

Aturan integritas (dari pemilik, berlaku selalu):
- Jangan mengarang dataset, hasil, angka, tautan, atau sitasi.
- Beri label setiap klaim: [Literatur] bila ada sumber yang bisa ditautkan, [Asumsi] bila belum diverifikasi, [Usulan desain] bila rancangan.
- Hasil negatif dilaporkan apa adanya.
- Data dimodifikasi tidak boleh disebut data asli. Atribusi Himawari/JMA/NOAA wajib.
- Pilot saat ini hanya menguji pipeline dan protokol. Tidak mendukung klaim akhir.
- Setiap commit yang mengubah status pekerjaan wajib memperbarui docs/DIAGRAM_PROSES.md (status node, tanggal, hash) dan menyebutnya di entri Changelog.md.

---

## 2. Keputusan yang sudah dibuat

| Keputusan | Sumber | Catatan |
|---|---|---|
| Fokus segmentasi asap + hulu asap, dasbor untuk relawan | Pemilik, 22 Okt | Inti 1+2 |
| Wilayah: Riau dan Kalimantan Tengah | Pemilik | |
| Nama Upwind | Pemilik | Konflik nama belum dicek |
| Web dulu dengan data tiruan (is_mock), lalu data nyata | Pemilik | |
| Stack web: React 18, Vite, TypeScript, Tailwind, Leaflet | Agen, disetujui | Folder web/ |
| Deployment laptop lokal, VRAM 6 sampai 8 GB | Pemilik | |
| Offset konteks tetap t-40, t-30, t-10 (juga saat inferensi) | Rancangan, disetujui | Bingkai hilang: tandai "bingkai konteks tidak lengkap" dan lewati |
| Grid bersama 1 km, potongan 256x256 | [Usulan desain] | Band 2 km: bilinear. Band 0,5 km: rata-rata blok |
| Pembagian data per KEJADIAN (hari berurutan satu kejadian), bukan per potongan atau adegan | Koreksi Claude | Sebelumnya per hari, diperketat |
| Label asap dianotasi sendiri di QGIS | [Usulan desain] | Tidak ada label publik untuk Indonesia |
| Hotspot operasional tidak boleh memakai lintasan satelit yang belum terjadi pada t0 | Temuan | Lihat bagian 3 |
| Pemilik menyetujui isi docs/adegan sebagai render yang layak | Pemilik, 24 Okt | Bukan verifikasi label |

---

## 3. Fakta teknis (dengan tingkat kepastian)

Data Himawari:
- Himawari-8/9 AHI di AWS (noaa-himawari8 sejak Juli 2015, noaa-himawari9). Format HSD .DAT.bz2 per band dan segmen. Citra penuh tiap 10 menit. Jeda housekeeping JMA harian sekitar 02:40 UTC (404).
- Resolusi: B01, B02, B04 sekitar 1 km (R10), B03 0,5 km (R05), pita termal 2 km (R20). Agen melaporkan H8 punya B03 di R05/R10/R20 sedangkan H9 hanya R05. [Perlu verifikasi ulang di arsip.]
- Segmen S05 dan S06 mencakup Sumatra dan Kalimantan (dilaporkan agen untuk H9; verifikasi untuk H8).
- Asap terlihat jelas di pita tampak pada siang hari (komposit B03/B02/B01). Buruk di inframerah. Asap tebal bisa dikira awan.
- Topeng awan dingin TB13 < 265 K hanya membuang awan tinggi. Pengacau utama asap adalah awan rendah yang hangat (kumulus). Awan sirus tipis di atas 265 K lolos dari topeng. Aturan "TB7 minus TB13 > 0 berarti api" menyesatkan di siang hari karena pantulan matahari di 3,9 mikron.

Titik panas dan angin:
- FIRMS VIIRS dipakai. Lintasan siang S-NPP di Kalteng sekitar 06:29 UTC, SETELAH bingkai 03:00 UTC. Operasional hanya boleh memakai lintasan sebelumnya (malam sekitar 17:32 UTC) atau titik panas Himawari (JAXA AHI-L2WLF, tersedia di AWS untuk H9 sejak 2022, tidak untuk 2019). Hindcast boleh memakai lintasan sesudahnya, tetapi wajib diberi flag is_hindcast.
- Validasi BRIN: akurasi titik panas Himawari-8 sekitar 51% di Kalteng (radius 2 km). [Literatur, sumber perlu dicek ulang sebelum dikutip.]
- Angin: ERA5-Land untuk hindcast. Open-Meteo (CC BY 4.0, tanpa kunci, prakiraan model) calon sumber operasional dan dilabeli "prakiraan model". [Asumsi: syarat penggunaan belum dibaca.]

Desain model (semua [Usulan desain], model multi-bingkai belum dilatih; pilot Colab melatih model RGB satu-bingkai):
- B1: aturan ambang. B2: Random Forest per piksel. U-Net satu bingkai (6 kanal t0). U-Net multi-bingkai (15 kanal: t0 enam kanal; t-10, t-30, t-40 masing-masing B03, B04, B13). SegFormer sebagai pembanding opsional. Tiga seed. Metrik: IoU, F1, presisi, recall, galat luas, laju awan-dianggap-asap.
- SmokeViz (GOES ABI, Amerika Utara, label analis asap NOAA yang kasar) mungkin untuk pra-latih, tetapi hanya RGB satu bingkai dan dinormalisasi per potongan (lihat bagian 4), jadi tidak mencakup rancangan multi-bingkai 15 kanal. Lisensi belum diverifikasi.
- Smoke-to-source: gerak asap + angin memberi sektor hulu, kandidat titik panas dalam sektor diberi skor heuristik yang bisa dijelaskan. Pembanding: titik panas terdekat dan acak. Validasi retrospektif (misalnya area terbakar Sentinel-2) memvalidasi sumber api, bukan kepulan tertentu.

---

## 4. Status pekerjaan (menurut Changelog dan laporan agen)

| Fase | Isi | Status | Commit dilaporkan |
|---|---|---|---|
| P0 | Kontrak data, stack, arsitektur | Selesai 22 Okt | |
| P1 | Dasbor web data tiruan, diaudit | Selesai 23 Okt | |
| P2 | Pipeline Himawari, uji FM-1 (skor pemilik 8/10), unduh 8 adegan pilot (135 berkas, 4,19 GB, ukuran terverifikasi), 16 komposit ke docs/adegan/ | Selesai 24 Okt | f18e34c |
| P3a | Pembuat dataset tanpa label: 112 potongan, 15 kanal, 6 tanggal unik | Selesai, PERLU DIPERBAIKI (lihat bagian 7, tahap 1) | 264c250 |
| Pelajari.md | Panduan belajar | Selesai | 0eeb98c |
| P3a klarifikasi + P3b | Mode LODO, SZA, daftar 22 hari kandidat (angka titik panas belum diverifikasi ulang) | Selesai, sebagian | 96970af |
| Push semua oleh pemilik | .gitignore dikomentari, .env ikut ter-commit (berisi kunci FIRMS) | Masalah keamanan | 14e559f |
| laptop-2: pengaman .env | Lepas .env dari pelacakan, .env.example, rename ARSITEKTUR.md. Cabang laptop2/amankan-env | Belum digabung | 8141eb5 |
| laptop-2: metrik | eval/metrik.py dan eval/test_metrik.py. Cabang laptop2/metrik. 6 uji lulus pada jalur Python murni (Python LibreOffice 3.10.19) | Jalur numpy LULUS uji di laptop-1 pada 30 Okt (Python 3.14.7, numpy 2.5.2, 6 uji ok, hasil numpy sama dengan list pada skenario sintetis). Belum digabung ke main | 084c533, e4fee37 |

Pembaruan 30 Okt (menurut laporan agen, cabang laptop1/audit-smokeviz, belum digabung): audit sampel SmokeViz di D:\smokeviz_sampel (hanya tahun 2023). Temuan: berkas TIFF 256x256x3 float64 (data, RGB komposit visual satu bingkai, tanpa georeferensi, tanpa band termal) dan truth int32 tiga kanal biner kumulatif (Heavy, Medium+, Light+ atau total asap). Nama berkas menyandikan satelit (G16, G17, G18), waktu scan, dan tile_id. Tidak ada README, lisensi, atau daftar pembagian. Data dinormalisasi PER POTONGAN dengan membagi nilai maksimum per kanal (260 dari 500 berkas bukan kelipatan k/255). Label kasar: satu sampel Medium punya sekitar 90% piksel asap. Pembersihan: 5.832 berkas tanpa pasangan dihapus (manifest di D:\smokeviz_manifest), sisa 7.839 pasang (Heavy 1.318, Medium 2.197, Light 4.324), 17,23 GiB. Sumber resmi SmokeViz: bucket S3 NOAA noaa-gsl-experimental-pds, folder SmokeViz/ (halaman makalah NeurIPS 2025 melaporkan lebih dari 160.000 anotasi analis asap NOAA yang kasar, diperhalus dengan PLDR; lisensi, satelit, dan tahun belum tertera di halaman itu). Salinan di Drive pemilik berasal dari akun lain, bukan sumber resmi. Pemilik membahas pelatihan di Google Colab; belum ada keputusan G3.

Adegan pilot (8): asap 2019-09-14 03:00, 04:00, 06:00 UTC; asap 2019-09-12; asap 2019-09-05; "bersih" 2019-10-15; "awan" 2019-01-15; "terkini" 2026-10-23 (H9). Hanya empat hari dengan asap yang diharapkan (5, 12, 14 Sep 2019, dan 23 Okt 2026 yang belum terverifikasi). Adegan 1, 3, 7 adalah hari yang sama (14 Sep).

Bacaan visual render oleh Claude [Dugaan Claude, bukan label]: adegan 5 Sep Kalteng paling bersih dan mudah (lidah asap tipis, latar bersih). 14 Sep Kalteng bagus tingkat sedang (lidah jelas, gumpalan terang ambigu, kumulus bergaris). 23 Okt 2026 tampak selubung difus kemerahan-krem, sejalan dengan banyak titik panas tetapi batasnya kabur. Riau 14 Sep hampir seluruhnya berawan. "Bersih" 15 Okt 2019 sebenarnya berawan, bukan bersih. Air laut keruh dekat pantai bukan asap.

Laptop dan repo:
- Laptop-1: repositori lokal utama (`upwind_proj`), data di `D:\upwind_data`. Remote origin: github.com/NagataRafi/Dev-UpWind (terkonfirmasi 30 Okt, sama dengan laptop-2). Lingkungan: Python 3.14.7, numpy 2.5.2, torch 2.13.0+cpu (build CPU, tidak memakai GPU), rasterio dan tifffile tidak terpasang. Sisa ruang D: sekitar belasan GB setelah sampel SmokeViz (cek ulang sebelum menulis data besar).
- Laptop-2: repositori lokal Laptop-2 (`Dev-UpWind-1`), remote github.com/NagataRafi/Dev-UpWind. Hanya partisi C: (sekitar 108 GB kosong), DATA_ROOT lokal C:\upwind_data. Riwayat Dev-UpWind memuat commit lama (264c250, 0eeb98c), jadi superset.
- Folder Google Drive (g:\My Drive\github\projects\Upwind) adalah salinan lama yang menyimpang. JANGAN dipakai.
- Dokumen rencana (Claude Docs) https://claude.ai/artifact/4BkoR2cuCLjYWirFVtCuVe sudah diperbarui ke arah 22 Okt. Deck slide https://claude.ai/artifact/M4PmM6XpzjehkMVjNK7qf9 MASIH arah lama dan belum direvisi.

---

## 5. Insiden dan pelajaran (jangan diulang)

1. Render pertama FM-1 menyesatkan (warna cyan/merah, overlay "pintu api"). Perbaikan: peregangan bersama, penyelarasan grid.
2. Ponytail dicatat terpasang padahal tidak. Pelajaran: verifikasi pemasangan dengan perintah.
3. Skrip unduh memeriksa ukuran > 1000 byte, sehingga 4 berkas parsial lolos. Perbaikan: Content-Length, resume.
4. Agen menyarankan offset konteks real-time berbeda dari pelatihan. Salah. Harus sama dengan pelatihan.
5. Agen menyebut lintasan 06:29 UTC "relevan" untuk bingkai 03:00 UTC. Salah. Lihat bagian 3.
6. Kunci FIRMS tertempel di chat, lalu .env ikut ter-commit. Anggap bocor. Rotasi kunci, jangan menulis ulang riwayat.
7. Normalisasi per potongan (persentil 2 sampai 98 per potongan) menghancurkan informasi mutlak dan membuat nilai piksel yang sama berbeda antar potongan tumpang tindih. Seharusnya satuan fisik tetap.
8. Klaim "identik 100% H8 vs H9" hanya membuktikan bentuk larik sama. Kesetaraan radiometrik belum diuji.
9. Resolusi sumber tidak seragam: konteks H8 R20 di-bilinear, t0 H8 "R10 atau R20" (tidak tegas), H9 R05 dirata-ratakan. Risiko: model belajar "tajam vs buram".
10. Hari berurutan satu kejadian: pembagian per hari membocorkan 12 Sep ke 14 Sep.
11. Modul metrik dinyatakan "siap dieksekusi" padahal belum dijalankan dan ternyata ada SyntaxError di uji. Pelajaran: klaim lulus hanya dengan keluaran uji nyata.
12. Polling log berulang puluhan kali memboroskan token. Pakai satu perintah tunggu dengan timeout panjang.
13. Beberapa angka titik panas (14 Okt 2015: 11.558; 13 Sep 2019: 7.143; 2 Okt 2023: 2.561; 23 Okt 2026 Kalteng: 3.396) belum diverifikasi ulang terhadap FIRMS web.

---

## 6. Peran dua laptop dan sinkronisasi

MODE SEMENTARA (sejak 31 Okt, keputusan pemilik): semua pekerjaan dilakukan di laptop-1. Laptop-2 hanya cadangan. Semua cabang laptop-2 sudah di remote Dev-UpWind dan cukup di-fetch oleh laptop-1; tidak ada berkas lain yang perlu dipindah kecuali pemilik menyebutnya. Tugas yang semula untuk laptop-2 dikerjakan di laptop-1 pada cabang laptop1/<topik>. Aturan tetap: satu cabang per topik, jangan push ke main, penggabungan ke main hanya oleh pemilik (boleh lewat satu PR dari cabang integrasi yang disiapkan agen). Sampai pemilik mengaktifkan lagi laptop-2, abaikan pembagian kepemilikan area di bawah.

- Satu repo kanonik. Sampai pemilik menyebut lain, perlakukan Dev-UpWind sebagai tempat kerja kedua laptop dan Upwind sebagai arsip. Pemilik yang memutuskan.
- Hanya pemilik yang menggabungkan ke main. Agen bekerja di cabang laptop1/<topik> atau laptop2/<topik>.
- Kepemilikan area (supaya tidak bentrok):
  - Laptop-1: pipeline/, dataset_p3a, data mentah.
  - Laptop-2: eval/ (berkas baru), web/ dan api/ bila ditugaskan, docs/ terkait reviu.
  - docs/ dan Changelog.md dipakai bersama: tambahkan entri baru di atas, jangan menimpa entri lain.
- Sebelum bekerja: git fetch, git pull --rebase pada cabang sendiri, baca entri terbaru Changelog.
- Jangan git checkout ke cabang lain di folder kerja utama bila ada berkas lokal tak ter-commit (.env). Untuk menguji cabang rekan, pakai git worktree di folder terpisah di luar repo.
- Data dan .env tidak masuk git. Data mentah dan dataset dibuat ulang atau disalin, lalu dicocokkan jumlah berkas dan ukurannya dengan catatan Changelog.
- Python: pakai instalasi proyek resmi, versi sama di kedua laptop, dengan requirements.txt yang dibuat dari laptop-1. Jangan memakai Python bawaan LibreOffice.

---

## 7. Langkah berikutnya (berurutan, dengan pemilik)

### Tahap 0: keamanan dan sinkronisasi
| Langkah | Pemilik | Selesai bila |
|---|---|---|
| 0.1 Rotasi kunci FIRMS, simpan hanya di .env kedua laptop. Cek repo privat atau publik | Pemilik | Kunci lama dicabut |
| 0.2 Cadangkan .env kedua laptop, gabungkan laptop2/amankan-env ke main (PR), pull di kedua laptop, pulihkan .env | Pemilik | git status bersih, .env terabaikan |
| 0.3 [SELESAI 30 Okt] Satu repo kanonik: kedua laptop origin Dev-UpWind | Pemilik | Tercatat di Changelog |
| 0.4 Pasang Python resmi di laptop-2; buat requirements.txt dari laptop-1 | Pemilik + Laptop-1 | python --version sama |
| 0.5 [Uji numpy LULUS 30 Okt di laptop-1] Gabungkan laptop2/metrik setelah amankan-env; menyisakan satu jalur numpy bersifat opsional | Laptop-2 + reviu Laptop-1 | Keluaran uji nyata terlampir |
| 0.6 [SELESAI 8 Nov 2026] Pastikan .gitignore menutup .venv, node_modules, npz, data mentah. Lepas duplikat besar (_ne_coast.geojson, _gibs.xml, PNG debug, Pelajarin.md duplikat) | Laptop-2 | Dilaporkan (tiga berkas besar diarsip dan dilepas 8 Nov 2026) |

### Tahap 1: perbaikan P3a (laptop-1)
1.1 Simpan dataset dalam satuan fisik: reflektansi B01 sampai B04 dari koefisien kalibrasi header HSD (via pipeline/hsd_header.py), B07 dan B13 dalam K. Tidak ada peregangan data-dependen. Normalisasi dilakukan di pemuat data saat latih (konstanta tetap, atau rata-rata dan simpangan baku dari kejadian latih saja). Catat apakah dikoreksi cos(SZA). Regenerasi ke folder baru, jangan menimpa yang lama sebelum lulus uji.
1.2 Simpan resolusi sumber (R05/R10/R20) per kanal per bingkai di meta. Jawab tegas t0 H8 memakai R10 atau R20. Tambah opsi b03_efektif = "native" atau "r20_ekuivalen" tanpa mengubah default.
1.3 Ganti leave-one-day-out menjadi leave-one-event-out (hari berurutan atau jarak <= 3 hari satu kejadian), dijaga uji otomatis. Hari tanpa asap: IoU tidak terdefinisi, pakai laju luas positif palsu.
1.4 Simpan offset baris dan kolom tiap potongan. Cek apakah 2 kolom Riau tidak tercakup (stride 214, potongan 256, lebar 900).
1.5 Jelaskan selisih unduhan 524 MB (H8) vs 70 MB (H9). Cek apakah H8 bisa diambil hanya S05/S06. Perbarui estimasi 22 hari kandidat.
1.6 Verifikasi ulang 2 sampai 3 angka titik panas di docs/kandidat_hari_asap.md; sebutkan wilayah, kotak, dan satelit.
1.7 Konfirmasi hash commit dan push, entri Changelog dengan jam WIB dan UTC.
Selesai bila: dataset baru lulus uji dan reviu antar-laptop LULUS (gerbang G1).

### Tahap 2: label
2.1 Pemilik memverifikasi di NASA Worldview (lapisan Terra MODIS True Color, sekitar 10:30 lokal, paling dekat dengan 03:00 UTC) tanggal 5, 12, 14 Sep 2019, 15 Okt 2019, 15 Jan 2019, 23 Okt 2026. Catat: asap jelas, tipis, atau tertutup awan. Isi kolom verifikasi di docs/kandidat_hari_asap.md.
2.2 Ganti label "bersih" 15 Okt 2019 menjadi "berawan, tanpa asap jelas" bila terbukti demikian.
2.3 Pasang QGIS. Anotasi percobaan dua orang pada tiga adegan: 5 Sep Kalteng (mudah), 14 Sep Kalteng (sedang), 23 Okt 2026 Kalteng (sulit). Ukur IoU antar-penganotasi. ~~Target dari protokol IoU > 0,70 [belum divalidasi]~~ DICABUT sebagai syarat (keputusan pemilik 7 Nov 2026).
2.3a Pastikan docs/PROTOKOL_ANOTASI.md punya kelas "ragu" (diabaikan dalam loss dan metrik) dan daftar pengacau: kumulus rendah, air laut keruh, sirus tipis, parut bakar, gumpalan terang ambigu.
2.4 Pilih hari tambahan dari kandidat (target [Usulan] 15 sampai 20 hari asap dari beberapa kejadian). Unduh hanya setelah ukuran terverifikasi dan ruang disk cukup. Sisa D: laptop-1 sekitar 36,9 GB.
Selesai bila: jumlah hari berlabel dan kesepakatan antar-penganotasi dicatat (gerbang G2, ambang ditentukan pemilik).

Konvensi grid anotasi: .pgw mendefinisikan pusat piksel kiri atas; pipeline memakai sudut kiri atas terverifikasi empiris (uji Pillow v2, 8 Nov 2026, Pillow 13.0.0); aturan isi Pillow bersifat inklusif tepi sehingga terjadi penggelembungan luas poligon (+5,06% pada bujur sangkar 40x40, hingga +35,56% pada poligon sempit lebar 3 px); penggelembungan tepi berlaku sama untuk penganotasi A dan B sehingga efeknya pada IoU A vs B kecil, tetapi belum diukur pada statistik per kelas; terdapat offset nyata sebesar 0,5 piksel terhadap georeferensi .pgw yang menyebabkan pergeseran IoU antara -0,0025 dan +0,0010 (reviu G1, PR #16); keputusan memperbaikinya milik pemilik, saat ini tidak diubah.

### Penguncian label pilot (keputusan pemilik, 7 Nov 2026)
Pemilik proyek resmi mengunci label pilot untuk tiga adegan Kalteng (asap_2019-09-05, asap_2019-09-14, terkini_2026-10-23). Cakupan penguncian ini hanya untuk tiga adegan Kalteng (wilayah Riau belum berlabel). Label acuan resmi yang dikunci adalah dataset_p3a_label_v1 (18 patch .npz, 4 kelas: pasti, hanya-A, hanya-B, 0, ditambah luar bingkai) dengan evaluasi dua skenario wajib (ragu = bukan asap; ragu diabaikan). Gerbang G2 ditetapkan deskriptif tanpa ambang numerik (keputusan 7 Nov 2026). Catatan terbuka yang tidak diselesaikan pada versi ini: konvensi grid (offset 0,5 piksel terhadap .pgw), 8.035 piksel dingin hanya-B 14 Sep tetap 255 (penilaian B condong asap sekitar 70%, subjektif), kesepakatan A vs B IoU 0,3354 / 0,4685 / 0,6557, dan kelas 0 bukan "pasti bukan asap".

### Tahap 3: model (gerbang G3 harus dibuka pemilik)
B1 (aturan ambang), B2 (Random Forest), U-Net satu bingkai, U-Net multi-bingkai, SegFormer opsional. Tiga seed, leave-one-event-out, metrik dari eval/metrik.py. Ablasi: satu bingkai vs multi-bingkai (menguji hipotesis bahwa konteks waktu membantu), resolusi B03 efektif native vs r20_ekuivalen. Pra-latih SmokeViz opsional dan hanya setelah pilot G3-pra disetujui pemilik (usulan: U-Net 3 kanal pada subset 2023 yang sudah dibersihkan, dibagi per tanggal scan bukan per tile, hanya untuk memverifikasi alur dan mendapat baseline di SmokeViz, tanpa klaim untuk Indonesia; uji pada komposit RGB Himawari hanya secara visual). Lisensi harus diverifikasi lebih dulu, dan perbedaan normalisasi per potongan harus dicatat. Laporkan per kejadian, jangan memilih angka terbaik. Hasil negatif dicatat.

#### Perkembangan Pilot Colab (Status per 2026-11-12):
- **Fase 0: Persiapan & Protokol [SELESAI 8 Nov 2026, PR #21 / v0.72]**: Protokol resmi dibekukan di `docs/PROTOKOL_PILOT_COLAB.md`. Modul model U-Net ResNet18 (`pilot/model.py`), dataset loader Himawari & SmokeViz (`pilot/dataset.py`), pipeline latih & evaluasi LOEO (`pilot/latih.py`), metrik evaluasi mozaik dua skenario (`pilot/metrik.py`), generator notebook (`pilot/make_notebook.py`), dan generator paket Drive (`pilot/siapkan_paket_drive.py`).
- **Fase 0b: Revisi Protokol & Audit Domain [SELESAI 9 Nov 2026, PR #22 / v0.73-v0.74]**: Penetapan eksplisit `encoder_weights=None` (tanpa ImageNet) untuk seluruh skenario, normalisasi adil, pemisahan perhitungan fraksi label ragu sejati (255) dari pasti (1), audit piksel nol SmokeViz (160 tile memiliki piksel nol >50%), catatan lisensi dependensi (Satpy Apache-2.0 di main commit 17bf08d vs PyPI lama GPLv3+; pyresample LGPL-3.0 via PyPI; SmokeViz makalah menyatakan GOES ABI dan HMS NOAA tanpa batasan).
- **Fase 0c: Amandemen Pra-Pelatihan Tile Nol SmokeViz [SELESAI 9 Nov 2026, PR #23 / v0.75]**: Keputusan pemilik 9 Nov 2026 mengecualikan 160 tile (2,04%) dari 7.839 tile yang memiliki fraksi piksel nol penuh (R=G=B=0) >50%. Sisa 7.679 tile dibagi temporal 80/20 (6.143 train, 1.536 val). Daftar tersimpan deterministik di `pilot/tile_terkecualikan_nol.json`.
- **Fase 1: Pelatihan Colab Mandiri oleh Pemilik [SELESAI 10 Nov 2026, PR #25]**: Pelatihan penuh pilot Colab berhasil dijalankan mandiri oleh pemilik proyek di Google Colab GPU (Tesla T4 15 GB VRAM) untuk 24 run pelatihan dan evaluasi LOEO serta 1 run uji asap. Total durasi GPU terukur nyata: 5.932,5 detik (~98,87 menit = 1,65 jam). Rata-rata waktu pralatih SmokeViz 20 epoch per seed: 28,57 menit (total 3 seed = 85,71 menit); rata-rata pelatihan Himawari 20 epoch: 46,46 detik/run (Skenario A) dan 40,03 detik/run (Skenario B fine-tune); rata-rata evaluasi zero-shot: 1,26 detik/run (Skenario C). Seluruh 21 manifest run, 21 checkpoint model `.pt`, log eksekusi CSV, dan berkas ringkasan `evaluasi_mosaik.json` tersimpan lengkap tanpa loss NaN.
- **Fase 1b: Eksplorasi Anggaran Latih & BatchNorm [SELESAI 19 Nov 2026, PR #30 / v0.83; Addendum E4 Praregistrasi 21 Nov 2026]**: Hasil eksperimen diagnostik/eksploratori selesai dianalisis dan diterbitkan di `docs/laporan/2026-11-19_fase1b-hasil.md`. Modul analisis terprogram di `eval/analisis_fase1b.py` dan pengujian unit di `eval/test_analisis_fase1b.py` (7 tes lolos). Temuan utama: (1) Menaikkan anggaran langkah gradien Himawari ke 100/300 langkah pada Skenario B disertai penurunan tajam metrik uji pada 14 Sep (IoU turun dari 0,5885 ke ~0,096); Skenario A tetap berada di bawah baseline Otsu B01. (2) E2a menunjukkan bahwa rekalibrasi statistik BatchNorm pada data latih tanpa label (tanpa ubah bobot konvolusi) menaikkan IoU zero-shot Skenario C pada 14 Sep dari 0,2131 ke 0,5040 (IoU(ii) 0,7720), konsisten dengan [Asumsi] peran BatchNorm pada adaptasi domain sensor; dan E3 menunjukkan swap buffer BN GOES menurunkan model B pilot ke 0,2160. (3) E0 mendokumentasikan model pralatih SmokeViz asli pada domain asalnya memiliki IoU val rata-rata 0,2733 ± 0,1065 (seed 1 hanya 0,1505). Status eksploratori tetap: tidak menggantikan hasil pilot dan tidak mengubah status hipotesis. Pada 21 Nov 2026, addendum praregistrasi E4 (uji reproduksi 20 langkah, 18 run) dibekukan di `docs/PROTOKOL_FASE_1B.md` sebelum eksekusi Colab untuk memverifikasi apakah penurunan metrik merupakan efek jumlah langkah atau jalur kode/lingkungan.
- **Fase 2: Analisis & Pelaporan Hasil [SELESAI 14 Nov 2026, PR #26 / v0.79]**: Analisis hasil evaluasi leave-one-event-out komprehensif diterbitkan di `docs/laporan/2026-11-10_pilot-hasil.md`. Evaluator mozaik dua skenario diperbaiki (`ragu_mask = (lbl_mosaic == 255)`), diverifikasi identik pada skenario (i), dan menghasilkan metrik skenario (ii) yang memenuhi invarian $IoU_{(ii)} \ge IoU_{(i)}$. Temuan: Pralatih SmokeViz (Skenario B) lebih tinggi dibanding Scratch dan baseline Otsu B01 pada kebakaran masif 14 Sep (IoU(i) 0,5885 / IoU(ii) 0,8054 vs Otsu B01 0,4802 / 0,6438). Pada dua adegan lain, seluruh model U-Net berada di bawah baseline Otsu B01 (5 Sep: B meraih 0,0510 vs Otsu B01 0,0770; 23 Okt: B meraih 0,2406 vs Otsu B01 0,4082 dan B03 0,4718); degenerasi seed dan saturasi false positive terdokumentasi terbuka. Seluruh 77 unit test (67 eval termasuk diagram proses + 10 pilot) lulus 100%.

#### Butir Roadmap Tertunda (Pending Roadmap Items):
1. **Analisis sensitivitas rasterisasi Pillow**: Evaluasi dampak penggelembungan tepi poligon (+5% s.d. +35% pada poligon sempit) terhadap statistik per kelas dan IoU.
2. **Keputusan label pilot v2**: Penanganan 8.035 piksel dingin $T_{B13} < 265\text{ K}$ pada adegan p00 14 Sep (apakah tetap 255 atau diklasifikasikan ulang).
3. **Verifikasi lisensi resmi berkas**: Status lisensi terverifikasi pada audit v0.89/v0.90 (lihat `THIRD_PARTY_NOTICES.md`): pyresample berlisensi LGPL-3.0 (terverifikasi dari repositori resmi/LICENSE.txt), sedangkan dataset SmokeViz tidak ditemukan berkas lisensi resmi sehingga diperlakukan sebagai All Rights Reserved (penggunaan internal akademik, data/bobot tidak didistribusikan publik tanpa izin tertulis). *[Pembaruan 2026-12-16: status historis ini telah digantikan oleh lisensi resmi CC BY 4.0 sesuai `docs/IZIN_SMOKEVIZ.md` dan `THIRD_PARTY_NOTICES.md`.]*
4. **Delineasi label wilayah Riau**: Wilayah Riau saat ini belum berlabel (label pilot saat ini baru mencakup 3 adegan Kalteng).

### Tahap 4: smoke-to-source
Interface mengikuti docs/KONTRAK_DATA.md (SmokeFrame, Hotspot, WindSample, RankedSource). Pemilik memutuskan sumber titik panas operasional (Himawari vs VIIRS tertunda) dan syarat Open-Meteo harus dibaca. Prototipe dengan data sintetis (berlabel sintetis) boleh dikerjakan paralel oleh laptop-2 sebagai pipeline/smoke_to_source.py [Usulan, perlu persetujuan pemilik]. Pembanding: titik panas terdekat dan acak.

### Tahap 5: dasbor
Hubungkan keluaran nyata ke web/ lewat api/. Pertahankan banner is_mock, status stale dan malam, flag "bingkai konteks tidak lengkap", flag is_hindcast. Bidang yang bergantung model tetap null sampai ada model.

### Tahap 6: dokumen dan presentasi
Wawancara teman relawan (pertanyaan di PRD bagian 10), revisi PRD. Revisi deck slide ke arah Upwind. Cek konflik nama Upwind. Laporan akhir hanya memuat klaim yang didukung hasil terukur.

---

## 8. Gerbang persetujuan

Agen BERHENTI dan bertanya sebelum: menghapus berkas, force-push, push ke main, menginstal paket besar, memakai kuota API, mengunduh data baru, membuat label, memulai pelatihan atau baseline, mengubah PRD atau kontrak data, memilih sumber data operasional.

| Gerbang | Syarat dibuka |
|---|---|
| G0 | Kunci dirotasi, satu repo kanonik, .env aman |
| G1 | Dataset satuan fisik lulus uji dan reviu antar-laptop. Keputusan pemilik (7 Nov 2026): G1 dideklarasikan tertutup. Dasar: dataset fisik v3 (PR #10) dan reviu antar-laptop atas PR itu; isi reviu PR #10 tidak diverifikasi ulang pada tanggal ini. |
| G2 | Label cukup dan kesepakatan antar-penganotasi terukur (ambang oleh pemilik). Keputusan pemilik (7 Nov 2026): G2 deskriptif tanpa ambang numerik. Angka kesepakatan A vs B dilaporkan apa adanya (IoU 0,3354 / 0,4685 / 0,6557); label dipakai dengan evaluasi dua skenario (ragu = bukan asap; ragu diabaikan). Alasan: tiga adegan tidak cukup untuk menetapkan ambang. |
| G3 | Pemilik menyetujui memulai P3 |
| G4 | Hasil model dilaporkan per kejadian dengan seed, sebelum klaim di laporan |
| G5 | Reviu independen sebelum presentasi atau laporan akhir |

Yang boleh diputuskan agen sendiri: nama berkas dan fungsi kecil dalam lingkup tugas, perbaikan bug dalam berkas sendiri, urutan internal langkah, format laporan.

---

## 9. Protokol reviu antar-laptop (menggantikan perantara manusia)

Alur:
1. Agen penulis menyelesaikan langkah, menulis laporan di docs/laporan/YYYY-MM-DD_<kode>.md memakai template bagian 11, commit di cabangnya, push, dan menambah entri Changelog.
2. (Mode satu laptop: reviu dilakukan oleh SESI AGEN BARU di laptop-1, memakai alat atau model berbeda dari penulis, tanpa membaca percakapan penulis. Karena data ada di laptop-1, pereviu boleh menjalankan ulang uji dan pemeriksaan pada data nyata.) Pemilik cukup berkata kepada agen pereviu: "reviu cabang <nama>". Agen pereviu melakukan git fetch, membuat git worktree di luar repo, MENJALANKAN ULANG uji dan perintah penting sendiri (tidak mempercayai laporan), lalu menulis docs/reviu/YYYY-MM-DD_<kode>_oleh-<laptop>.md.
3. Putusan: LULUS, LULUS DENGAN CATATAN, atau DITOLAK, beserta daftar perbaikan wajib. Penulis memperbaiki di cabang yang sama.
4. Pemilik menggabungkan ke main hanya pada LULUS, dan hanya bila gerbang terkait terpenuhi.

Daftar periksa reviu (jawab satu per satu, dengan bukti):
1. Setiap klaim berhasil disertai keluaran perintah yang dijalankan pereviu sendiri?
2. Angka, path, hash: cek acak 2 sampai 3 ke sumbernya.
3. Label [Literatur]/[Asumsi]/[Usulan desain] dipakai? Ada bahasa berlebihan ("identik", "terbukti", "100%")?
4. Kebocoran data: pembagian per kejadian, tidak ada statistik data-dependen per potongan, statistik normalisasi hanya dari kejadian latih.
5. Kausalitas operasional: tidak memakai data yang belum tersedia pada t0 (lintasan titik panas, prakiraan angin). Hindcast diberi flag.
6. Kesetaraan antar-satelit dan resolusi (H8 vs H9, R05/R10/R20) dicatat?
7. Metrik: hari tanpa asap ditangani (IoU tidak terdefinisi), laporan per kejadian dan seed, tanpa memilih angka terbaik, potongan tumpang tindih dirakit ke mosaik.
8. Rahasia: .env, kunci, token tidak ada di git (git ls-files, git log -p pencarian pola).
9. Lingkup: tidak ada label, pelatihan, unduhan, atau perubahan berkas di luar tugas.
10. Reproduksibilitas: versi Python dan paket tercatat, perintah menjalankan tercatat.
11. Changelog punya entri dengan jam WIB dan UTC, label laptop, hash commit, dan daftar "belum diverifikasi".
12. Efisiensi: tidak ada polling berulang yang boros.
13. Pilot hanya 4 hari asap: tidak ada klaim akhir dari data ini.

Keterbatasan: reviu agen terhadap agen dengan model serupa bisa memiliki bias yang sama. Untuk gerbang G1, G3, G4, G5 pemilik sebaiknya meminta tinjauan independen (misalnya dosen atau Claude di claude.ai dengan dokumen laporan yang ditempel).

---

## 10. Pertanyaan terbuka dan hal belum diverifikasi

- (Terjawab 30 Okt) Repo kanonik: Dev-UpWind di kedua laptop.
- Status rotasi kunci FIRMS dan visibilitas repo.
- Apakah prompt perbaikan P3a (tahap 1) sudah dikirim ke laptop-1? Belum terlihat di riwayat per 28 Okt.
- Hasil verifikasi Worldview semua tanggal.
- Kesetaraan radiometrik H8 vs H9 dan efek perbedaan resolusi B03.
- Ketersediaan segmen S05/S06 untuk H8 dan ukuran unduhan sebenarnya.
- Angka titik panas di docs/kandidat_hari_asap.md.
- Syarat Open-Meteo, lisensi SmokeViz, sumber validasi BRIN.
- Sumber titik panas operasional.
- Pilot Colab SmokeViz (G3-pra) [TERJAWAB / FASE 0 SELESAI 8-9 Nov 2026]: Protokol resmi disetujui (Skenario A/B/C, LOEO 3 fold, 3 seed), paket data lewat Drive (1.404,44 MB zip), torch di Colab memakai bawaan runtime T4 (Python 3.10+ / PyTorch CUDA), notebook diperbaiki dengan fungsi eksekusi nyata (Sel 0 s.d. 12), menunggu verifikasi pemilik di Colab via Sel 6 (uji asap) sebelum eksekusi penuh.
- Apakah 4 hari asap cukup untuk apa pun selain uji pipeline (tidak).
- Konflik nama "Upwind".
- Toleransi ambang awan dingin 265 K terhadap sirus tipis tropis.

---

## 11. Template laporan agen

Bagian wajib: A. Tugas dan cabang (hash). B. Perintah yang dijalankan dan keluaran penting (apa adanya). C. Hasil terverifikasi. D. BELUM DIVERIFIKASI. E. Penyimpangan dari tugas. F. Dampak ke gerbang. G. Usulan langkah berikutnya (satu kalimat, tanpa mengerjakannya). Laporan akhir tiap tugas memuat baris "Diagram diperbarui: ya/tidak, node yang berubah". Jangan menulis kunci atau isi .env.

---

## 12. Prompt master untuk agen (tempel sekali per sesi baru)

Kamu agen di proyek Upwind. Baca docs/KONTEKS_DAN_LANGKAH.md seluruhnya, lalu Changelog.md bagian atas, lalu docs/RINGKAS_AGEN.md. Patuhi aturan integritas, protokol sinkronisasi (bagian 6), gerbang (bagian 8), dan protokol reviu (bagian 9). Laporkan label laptopmu dan hash origin. Jangan mengerjakan apa pun sebelum pemilik menyebut tugas tertulis. Jika pemilik berkata "reviu cabang X", jalankan protokol bagian 9 secara hanya-baca di worktree terpisah dan tulis berkas reviu. Jika pemilik berkata "kerjakan langkah N.M", kerjakan hanya langkah itu di cabang sendiri, tulis laporan sesuai template, lalu berhenti.
