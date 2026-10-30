# Laporan Reviu Antar-Laptop: Audit Sampel SmokeViz

- **Cabang Target:** `laptop1/audit-smokeviz` (Commit: `0666673`, `6bd4c0a`, merge `4468873`)
- **Pereviu:** Laptop-2 (agen berpasangan)
- **Waktu Reviu:** 2026-10-30 19:35 WIB (12:35 UTC)
- **Dasar Protokol:** Bagian 9 `docs/KONTEKS_DAN_LANGKAH.md`
- **Metode Kerja:** Git worktree mandiri di luar repo (`D:\worktree_audit_smokeviz`), hanya-baca, tanpa modifikasi pada cabang target.

---

## Ringkasan Eksekutif & Putusan

### Putusan: **LULUS DENGAN CATATAN**

**Penilaian Ringkas:**
Pekerjaan audit sampel SmokeViz dan pembersihan 5.832 berkas tanpa pasangan yang dikerjakan oleh laptop-1 menunjukkan integritas teknis dan disiplin repositori yang sangat baik. Angka-angka inventaris dan penghapusan konsisten secara matematis 100% di semua dokumen, tidak ada kebocoran rahasia (.env, API keys) maupun data biner mentah (.tif) ke dalam pelacakan git, dan penandaan label klaim ([Literatur], [Asumsi], [Usulan desain]) telah diperbaiki pada commit `6bd4c0a`.

Namun, putusan ini diberikan dengan predikat **DENGAN CATATAN** karena:
1. **Keterbatasan Batas Perangkat (Hardware/Data Boundary):** Data `D:\smokeviz_sampel` dan manifest `D:\smokeviz_manifest\tanpa_pasangan_2026-10-30.txt` berada secara lokal di laptop-1 dan tidak tersedia di laptop-2, sehingga pengujian langsung terhadap berkas biner TIFF asli dan manifest tidak dapat dijalankan ulang di laptop-2.
2. **Ketiadaan Skrip Audit di Repositori:** Prosedur audit sampel, penghapusan berkas tanpa pasangan, dan uji 500 sampel kelipatan uint8 tidak disertai skrip Python yang di-commit ke `pipeline/` atau `eval/`, sehingga menghambat reproduksibilitas mandiri oleh agen lain.
3. **Penyimpangan Format Template:** Format laporan `docs/laporan/2026-10-30_audit-smokeviz.md` belum mengikuti struktur formal Template Laporan Agen (Bagian 11 `docs/KONTEKS_DAN_LANGKAH.md`, huruf A s.d. G).
4. **Generalisasi Berlebihan:** Terdapat generalisasi "Sensor ABI dan AHI identik secara desain pabrikan (L3Harris)" yang mengabaikan perbedaan spektral band hijau sejati pada AHI versus komposit GeoColor pada ABI.

---

## Batasan Verifikasi di Laptop-2

Sesuai instruksi penugasan, data SmokeViz tidak berada di laptop-2. Berikut batasan tegas apa yang dapat diverifikasi dan apa yang tidak dapat dijalankan ulang:

### A. Dapat Diverifikasi Sendiri oleh Laptop-2:
1. **Riwayat Git & Integritas Commit:** Memeriksa commit `0666673` dan `6bd4c0a` pada remote `origin/laptop1/audit-smokeviz`.
2. **Keamanan & Rahasia:** Pemindaian seluruh perubahan teks (`git log -p`) terhadap pola kunci API, token, `.env`, password, dan kredensial FIRMS.
3. **Kebersihan Pelacakan Git:** Memastikan tidak ada berkas TIFF mentah berukuran gigabyte yang di-commit (hanya 3 berkas visualisasi PNG pendukung, total ~516 KB).
4. **Konsistensi Aritmatika:** Verifikasi silang seluruh hitungan angka berkas, pasangan data-truth, pengurangan berkas tanpa pasangan, dan kalkulasi byte/GiB.
5. **Kepatuhan Label Epistemik:** Pengecekan ketepatan penggunaan label `[Literatur]`, `[Asumsi]`, dan `[Usulan desain]`.
6. **Entri Changelog:** Memeriksa kelengkapan waktu WIB, UTC, peran, fase, dan ringkasan perubahan di `Changelog.md`.

### B. TIDAK DAPAT Dijalankan Ulang di Laptop-2:
1. **Inspeksi Langsung Berkas TIFF:** Pembacaan header TIFF (dtype `float64`, `int32`, `PhotometricInterpretation = 2`, `ResolutionUnit`, dimensi `256x256x3`) pada 21.510 berkas asli atau 15.678 berkas sisa.
2. **Uji 500 Sampel Acak Kuantisasi uint8:** Re-running uji toleransi kelipatan $k/255$ pada data float64 karena berkas data dan skrip penguji tidak ada di laptop-2.
3. **Pemeriksaan Fisik Berkas Manifest:** Berkas `D:\smokeviz_manifest\tanpa_pasangan_2026-10-30.txt` berada di disk D: laptop-1 dan sengaja tidak dilacak git.
4. **Validasi Hitungan Piksel Mask Sampel:** Penghitungan jumlah piksel asap kanal 0, 1, 2 pada 3 sampel spesifik (Heavy, Medium, Light).

---

## Evaluasi Khusus Empat Aspek Utama

### (a) Angka Pembersihan Konsisten (5.832 Entri)
- **Status: LULUS (Konsisten 100%)**
- **Bukti dan Audit Matematis:**
  - Total berkas sebelum pembersihan: 21.510 berkas (9.778 data, 11.732 truth).
  - Berkas tanpa pasangan yang dihapus:
    * Data: $325\text{ (Heavy)} + 548\text{ (Medium)} + 1.066\text{ (Light)} = 1.939\text{ berkas data}$.
    * Truth: $650\text{ (Heavy)} + 1.099\text{ (Medium)} + 2.144\text{ (Light)} = 3.893\text{ berkas truth}$.
    * Total dihapus: $1.939 + 3.893 = 5.832\text{ berkas}$.
  - Sisa berkas setelah pembersihan:
    * Data: $9.778 - 1.939 = 7.839\text{ berkas}$.
    * Truth: $11.732 - 3.893 = 7.839\text{ berkas}$.
    * Total berkas tersisa: $7.839 \times 2 = 15.678\text{ berkas}$ (tepat 7.839 pasang cocok identik).
    * Kategori Heavy tersisa: $1.643 - 325 = 1.318\text{ data}$; $1.968 - 650 = 1.318\text{ truth}$ (1.318 pasang).
    * Kategori Medium tersisa: $2.745 - 548 = 2.197\text{ data}$; $3.296 - 1.099 = 2.197\text{ truth}$ (2.197 pasang).
    * Kategori Light tersisa: $5.390 - 1.066 = 4.324\text{ data}$; $6.468 - 2.144 = 4.324\text{ truth}$ (4.324 pasang).
    * Jumlah pasang: $1.318 + 2.197 + 4.324 = 7.839\text{ pasang}$.
  - Audit Ruang Disk:
    * Ukuran data per berkas: 1.573.152 byte.
    * Ukuran truth per berkas: 786.720 byte.
    * Ukuran dihapus: $(1.939 \times 1.573.152) + (3.893 \times 786.720) = 3.050.341.728 + 3.062.700.960 = 6.113.042.688\text{ byte}$.
    * Dalam GiB: $6.113.042.688 / 1024^3 \approx 5,6932\text{ GiB}$ (tercatat ~5,69 GiB).
    * Ukuran total awal: $(9.778 \times 1.573.152) + (11.732 \times 786.720) = 24.612.079.296\text{ byte} \approx 22,9217\text{ GiB}$ (tercatat ~22,92 GiB).
    * Ukuran sisa: $24.612.079.296 - 6.113.042.688 = 18.499.036.608\text{ byte} \approx 17,2286\text{ GiB}$ (tercatat ~17,23 GiB).
  - Seluruh angka pada teks laporan Bagian 8.B, ringkasan Bagian 1.A, dan entri `Changelog.md` sinkron dan akurat secara matematis.

### (b) Klaim Normalisasi per Potongan SmokeViz Didukung Bukti
- **Status: LULUS DENGAN CATATAN (Diberi label [Asumsi])**
- **Temuan:**
  - Laptop-1 melaporkan uji pada 500 berkas data acak (seed 42): 240 berkas nilainya merupakan kelipatan tepat $k/255$ dalam toleransi $10^{-9}$, namun 260 berkas meleset dengan deviasi hingga 0,5.
  - Laptop-1 menyimpulkan bahwa citra dinormalisasi dengan pembagi dinamis berupa nilai maksimum lokal kanal/patch (misalnya penyebut 211, 215, 194) sehingga kuantisasi balik langsung ke `uint8` ($x \times 255$) tidak bersifat lossless.
  - **Catatan Pereviu:** Penjelasan mengenai "pembagi dinamis nilai maksimum lokal" telah diberi label `[Asumsi]` secara jujur pada commit `6bd4c0a`. Klaim ini adalah hipotesis deduktif yang rasional, namun belum dibuktikan dari kode sumber atau dokumentasi resmi NOAA/CIRA penghasil SmokeViz.

### (c) Penandaan Label [Literatur] / [Asumsi] / [Usulan desain]
- **Status: LULUS**
- **Temuan:**
  - Pada commit awal `0666673`, klaim kesesuaian domain transfer (domain shift) sempat keliru dilabeli `[Literatur]`.
  - Pada commit `6bd4c0a`, laptop-1 secara proaktif mengoreksi label tersebut menjadi `[Asumsi]`.
  - Klaim sensor ABI dan AHI dari manufaktur L3Harris diberi label `[Literatur]`.
  - Perkiraan kompresi arsip dan pengemasan masker 1-kanal dilabeli `[Usulan desain]`.
  - Tidak ada klaim spekulatif yang disamarkan sebagai fakta literatur.

### (d) Ketiadaan Rahasia dan Data Mentah di Git
- **Status: LULUS**
- **Temuan:**
  - Pemeriksaan `git log -p 14e559f..6bd4c0a` dengan pola pencarian `KEY`, `TOKEN`, `SECRET`, `PASSWORD`, `MAP_KEY`, dan `api_key` tidak menemukan rahasia apa pun (hanya pencocokan nama tag TIFF `GeoKeyDirectoryTag`).
  - Berkas `.env` tidak tersentuh dan tetap berada di luar pelacakan git.
  - Tidak ada berkas citra TIFF mentah maupun berkas manifest teks berukuran besar yang masuk ke git.
  - Tiga berkas gambar visualisasi yang di-commit (`smokeviz_sampel_heavy.png`, `smokeviz_sampel_medium.png`, `smokeviz_sampel_light.png`) bertipe PNG dengan ukuran wajar (189 KB, 159 KB, 168 KB; total 516 KB) yang ditujukan sebagai dokumentasi visual laporan.

---

## Hasil 13 Butir Daftar Periksa (Sesuai Bagian 9 docs/KONTEKS_DAN_LANGKAH.md)

| No | Butir Daftar Periksa | Status | Bukti & Catatan Pereviu |
| :--- | :--- | :---: | :--- |
| **1** | Setiap klaim berhasil disertai keluaran perintah yang dijalankan pereviu sendiri? | **Sebagian (Keterbatasan Data)** | Riwayat git, diff, keamanan rahasia, dan konsistensi matematika berhasil diverifikasi mandiri di laptop-2. Namun keluaran perintah inspeksi berkas TIFF mentah dan manifest tidak dapat dijalankan ulang di laptop-2 karena data berada lokal di laptop-1. |
| **2** | Angka, path, hash: cek acak 2 sampai 3 ke sumbernya? | **LULUS** | (1) Aritmatika pembersihan 5.832 berkas, 7.839 pasang, dan 5,69 GiB terverifikasi konsisten 100%. (2) Hash commit `0666673` dan `6bd4c0a` valid di git log. (3) Path manifest `D:\smokeviz_manifest\tanpa_pasangan_2026-10-30.txt` tercatat di disk lokal laptop-1. |
| **3** | Label [Literatur]/[Asumsi]/[Usulan desain] dipakai? Ada bahasa berlebihan ("identik", "terbukti", "100%")? | **LULUS DENGAN CATATAN** | Label digunakan konsisten. Koreksi `[Asumsi]` dilakukan pada commit `6bd4c0a`. Terdapat catatan perbaikan untuk klaim "Sensor ABI dan AHI identik secara desain pabrikan" yang perlu diperhalus terkait perbedaan spektral band hijau. Kata "100%" dipakai secara sah untuk relasi himpunan subset matematis dan ketiadaan sisa berkas tanpa pasangan. |
| **4** | Kebocoran data: pembagian per kejadian, tidak ada statistik data-dependen per potongan, statistik normalisasi hanya dari kejadian latih? | **LULUS** | Belum ada pelatihan model atau pemisahan partisi pada SmokeViz. Laporan justru secara kritis memperingatkan bahwa normalisasi SmokeViz bersifat data-dependen per potongan (pembagi lokal) dan ketiadaan pembagian train/val/test bawaan. |
| **5** | Kausalitas operasional: tidak memakai data yang belum tersedia pada t0 (lintasan titik panas, prakiraan angin). Hindcast diberi flag? | **LULUS** | Relevan sebagai temuan audit: SmokeViz hanya memuat snapshot statis tunggal tanpa dimensi multi-bingkai temporal ($t_0, t_{-10}, t_{-30}, t_{-40}$), sehingga tidak memenuhi kausalitas temporal Upwind tanpa rancangan ulang input. |
| **6** | Kesetaraan antar-satelit dan resolusi (H8 vs H9, R05/R10/R20) dicatat? | **LULUS** | Laporan mencatat perbedaan antara satelit Himawari-8/9 AHI (Riau/Kalteng) dan GOES-16/17/18 ABI (Amerika Utara). Disertai catatan bahwa SmokeViz tidak memuat metadata resolusi spasial dan proyeksi CRS (CRS kosong). |
| **7** | Metrik: hari tanpa asap ditangani (IoU tidak terdefinisi), laporan per kejadian dan seed, tanpa memilih angka terbaik, potongan tumpang tindih dirakit ke mosaik? | **N/A (Fase Audit Data)** | Tidak ada evaluasi metrik model dalam cabang ini. Laporan mengidentifikasi format masker 3-kanal hierarkis (Heavy $\subseteq$ Medium $\subseteq$ Light) dan potensi konversi ke biner. |
| **8** | Rahasia: .env, kunci, token tidak ada di git (git ls-files, git log -p pencarian pola)? | **LULUS** | Pemindaian `git log -p 14e559f..6bd4c0a` menghasilkan 0 temuan rahasia atau token. Berkas `.env` tidak terlacak. |
| **9** | Lingkup: tidak ada label, pelatihan, unduhan, atau perubahan berkas di luar tugas? | **LULUS** | Lingkup ditaati secara disiplin: tidak ada pengunduhan citra baru, tidak ada pelatihan model, tidak ada pembuatan label Himawari. Perubahan hanya berupa dokumen laporan, 3 PNG preview, dan entri Changelog. Pembersihan disk lokal dieksekusi atas persetujuan pengguna. |
| **10** | Reproduksibilitas: versi Python dan paket tercatat, perintah menjalankan tercatat? | **LULUS DENGAN CATATAN** | Versi lingkungan (Python 3.14.7, PyTorch 2.13.0+cpu, Pillow 13.0.0, NumPy 2.5.2) tercatat lengkap di Bagian 7. Namun skrip kode Python yang digunakan untuk audit dan pembersihan tidak di-commit ke repositori. |
| **11** | Changelog punya entri dengan jam WIB dan UTC, label laptop, hash commit, dan daftar "belum diverifikasi"? | **LULUS DENGAN CATATAN** | Changelog memiliki dua entri berurutan dengan waktu WIB dan UTC, peran, label `(laptop-1)`, dan daftar hal belum selesai. Namun hash commit pendek tidak dicantumkan dalam ringkasan teks Changelog. |
| **12** | Efisiensi: tidak ada polling berulang yang boros? | **LULUS** | Audit dieksekusi secara batch dan langsung tanpa polling berulang. |
| **13** | Pilot hanya 4 hari asap: tidak ada klaim akhir dari data ini? | **LULUS** | Terpenuhi. Laporan secara eksplisit memposisikan SmokeViz sebagai bahan telaah transfer domain / baseline sekunder, bukan pengganti dataset primer Himawari Upwind. |

---

## Daftar Perbaikan Wajib (Action Items)

Berikut daftar perbaikan yang wajib diperhatikan oleh laptop-1 atau pemilik sebelum melangkah ke tahap berikutnya:

1. **Simpan Skrip Audit di Repositori:**
   - Commit skrip inspeksi dan verifikasi kelipatan uint8 ke dalam repositori (misalnya `pipeline/audit_smokeviz.py` atau `eval/uji_smokeviz.py`) agar pengujian terhadap sampel acak dan struktur larik dapat direproduksi secara mandiri oleh laptop-2 atau pengembang lain.
2. **Koreksi Pernyataan Kesetaraan Sensor:**
   - Ubah frasa *"Sensor ABI dan AHI identik secara desain pabrikan (L3Harris)"* pada Tabel Bagian 6 menjadi *"Sensor ABI dan AHI memiliki arsitektur dasar dan platform sensor serupa dari manufaktur yang sama (L3Harris), namun memiliki perbedaan signifikan pada pita spektral tampak (AHI memiliki kanal hijau sejati B02 0,51 µm, sedangkan ABI memerlukan sintetis GeoColor dari kanal merah, biru, dan vegetasi NIR)"*.
3. **Patuhi Template Laporan Agen:**
   - Untuk laporan-laporan fase berikutnya di `docs/laporan/`, gunakan struktur baku Bagian 11 `docs/KONTEKS_DAN_LANGKAH.md` (Huruf A: Tugas & Hash Cabang, B: Perintah & Keluaran Asli, C: Hasil Terverifikasi, D: Hal Belum Diverifikasi, E: Penyimpangan, F: Dampak ke Gerbang, G: Usulan Langkah Berikutnya).
4. **Sertakan Hash Commit di Changelog:**
   - Biasakan mencantumkan hash commit pendek (misal `6bd4c0a`) pada entri Changelog untuk mempercepat penelusuran audit antar-laptop.
5. **Klarifikasi Status Hipotesis Normalisasi:**
   - Pertahankan penegasan bahwa penjelasan normalisasi berbasis nilai maksimum lokal kanal/patch berstatus `[Asumsi]`, dan jangan dijadikan acuan pasti arsitektur pra-pemrosesan sebelum kode sumber SmokeViz resmi (NOAA/CIRA) diverifikasi.

---

## Dampak terhadap Gerbang Keputusan

- **Gerbang Terkait:** Gerbang **G3** (Memulai eksperimen model P3) dan evaluasi bahan pra-latih (*pre-training*).
- **Implikasi:** Hasil audit membuktikan bahwa SmokeViz **TIDAK DAPAT** digunakan secara *drop-in* untuk melatih model 15-kanal Upwind karena:
  1. Hanya memiliki 3 kanal komposit RGB (tanpa kanal termal B07/B13).
  2. Tidak memiliki informasi temporal multi-bingkai ($t_{-10}, t_{-30}, t_{-40}$).
  3. Tidak memiliki metadata georeferensi (CRS kosong).
  4. Format normalisasi data tidak lossless uint8.
- **Rekomendasi untuk Fase P3:** SmokeViz hanya relevan sebagai baseline pembanding spasial 2D RGB (arsitektur 3-kanal standar) atau studi transfer domain terpisah, bukan sebagai tulang punggung model utama Upwind.

---
*Laporan reviu disusun secara independen dan objektif oleh Laptop-2 sesuai protokol Bagian 9 `docs/KONTEKS_DAN_LANGKAH.md`.*
