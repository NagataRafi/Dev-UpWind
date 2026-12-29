# Quicklook v2 — Estimasi Biaya Unduh & Rancangan Generator Buta (`2026-12-29`)

> **Status:** **Tahap 1 & 2 selesai (TANPA mengunduh apa pun dari AWS S3 maupun API FIRMS).** Sesuai instruksi, unduhan dan pembuatan 11 citra quicklook v2 ke `D:\upwind_data\quicklook_v2\` menunggu persetujuan pengguna atas estimasi biaya di bawah.
> **Aturan yang dipatuhi:** tidak membaca `.env`, PSReadLine, `.gemini`, maupun anotasi uji (`.geojson`/`.csv`); tidak mengubah `buat_quicklook.py`, `pipeline/`, maupun 3 berkas terkunci (`uji_v1.json`, `latih_val_v1.json`, `segmentasi_protokol.json`); tidak menyetel parameter terhadap anotasi; tidak men-commit gambar/data.

---

## 1. Estimasi Biaya Unduh Latar Bebas Awan (Sebelum Mengunduh)

Basis ukuran: pengukuran empiris AWS S3 `ListObjectsV2` pada `2026-12-26` (`scripts/segmentasi_s1/unduh_dan_bangun_s1.py`, MB desimal), kecepatan acuan **`0,65 MB/dtk`**, jendela `±14 hari` = **`28` hari latar** (`-14..-1` dan `+1..+14`, tidak termasuk hari target `t0`) pada jam UTC yang sama.

Ruang disk saat ini (`2026-12-29`): **`D:` kosong `9,35 GB`**, **`C:` kosong `6,20 GB`**.

### 1.1 Biaya **per Adegan** (`B01` + `B03`, `±14 hari`, tanpa `t0`)

| Tipe Adegan & Segmen | Berkas / Hari (`B01+B03`) | Ukuran / Hari (MB) | `28` Hari: Berkas | `28` Hari: GB | Waktu @ `0,65 MB/dtk` |
| --- | :---: | ---: | ---: | ---: | ---: |
| **Riau multi-segmen** (2020–2026, `S0510+S0610`) | 4 (`B01 R10` 22,0 + `B03 R05` 84,6) | 106,6 | **112** | **2,985 GB** | **76,5 mnt (`1,28 jam`)** |
| **Kalteng multi-segmen** (2020–2026, `S0610` saja) | 2 (`B01 R10` 10,9 + `B03 R05` 41,9) | 52,8 | **56** | **1,478 GB** | **37,9 mnt (`0,63 jam`)** |
| **2019 H8 satu-segmen** (`S0101`, `B03 R10` bukan `R05` 339 MB) | 2 (`B01 R10` 84,0 + `B03 R10` 86,2) | 170,2 | **56** | **4,766 GB** | **122,2 mnt (`2,04 jam`)** |

*Catatan `t0` (7 kanal: `B01, B02, B03, B07, B13, B14, B15`):* Riau multi = `14` berkas / `152,4 MB` (`3,9 mnt`); Kalteng multi = `7` berkas / `75,55 MB` (`1,9 mnt`); 2019 satu-segmen = `7` berkas / `351,2 MB` (`9,0 mnt`).

### 1.2 Perbandingan Alternatif untuk **11 Adegan** (6 Pilot `latih_val_v1` + 5 Pembanding)

| Opsi | Berkas Latar | GB Mentah Latar | Waktu Latar @ `0,65 MB/dtk` | Catatan |
| --- | ---: | ---: | ---: | --- |
| **`±14 hari`, `B01+B03` (tanpa cache)** | 952 | **28,59 GB** | **733,0 mnt (`12,22 jam`)** | **Tidak muat** mentah di `D:` (`9,35 GB` kosong); wajib streaming resampel langsung |
| **`±14 hari`, `B01+B03` (cache bersama)** | 952 | **28,59 GB** | **733,0 mnt (`12,22 jam`)** | **0 penghematan** karena tak ada pasang adegan berjarak `<= 28` hari pada jam UTC sama |
| **`±14 hari`, `stride=2` (`14` sampel), `B01+B03`** | 476 | **14,29 GB** | **366,5 mnt (`6,11 jam`)** | Hemat 50%, tetap rentang musiman 4 minggu |
| **`±7 hari` (`14` hari), `B01+B03`** | 476 | **14,29 GB** | **366,5 mnt (`6,11 jam`)** | Hemat 50%, lebih dekat secara fenologi |
| **`±14 hari`, `B01` saja (1 km)** | 476 | **7,27 GB** | **186,4 mnt (`3,11 jam`)** | Hemat ~75% ukuran & waktu (tanpa resolusi 0,5 km `B03`) |
| **`±7 hari`, `B01` saja (1 km)** | 238 | **3,63 GB** | **93,2 mnt (`1,55 jam`)** | Opsi tercepat di laptop1 |
| *Tambahan `t0` (`B01,02,03,07,13,14,15`) 11 adegan* | *119* | *1,57 GB* | *40,2 mnt (`0,67 jam`)* | *Wajib untuk panel (a), (c), (d)* |

*(Sebagai konteks skala penuh bila diterapkan ke seluruh `75` adegan `latih_val_v1.json` via CLI `--estimasi`: `±14 hari` `B01+B03` = **`5.530` berkas, `163,151 GB`, `4.183,4 mnt` (`69,7 jam`)** + `t0` `707` berkas / `9,043 GB` = **`172,194 GB` / `73,6 jam`**.)*

### 1.3 Opsi Tambahan: Animasi GIF 3–5 Frame (`±1–2 jam`, kadens 10 menit, RGB `B01+B02+B03` saja)

| Tipe Adegan | Tambahan per Frame (MB) | `4` Frame Tambahan (Total `5` Frame) | Waktu `4` Frame @ `0,65 MB/dtk` |
| --- | ---: | ---: | ---: |
| Riau multi-segmen (`S0510+S0610`) | 128,7 MB | 514,8 MB | 13,2 mnt |
| Kalteng multi-segmen (`S0610`) | 63,7 MB | 254,8 MB | 6,5 mnt |
| 2019 H8 satu-segmen (`S0101`) | 257,2 MB | 1.028,8 MB | 26,4 mnt |

**Rekomendasi hemat untuk pilot 11 adegan:** gunakan **streaming** (resampel langsung ke grid wilayah `~1–2 MB/hari`, langsung hapus `.DAT.bz2` agar puncak `D: < 0,5 GB`), mulai dengan **`±7 hari` atau `±14 hari stride=2` memakai `B01` saja** (`3,6–7,3 GB`, `1,6–3,1 jam`) atau **`B01+B03` `stride=2`** (`14,3 GB`, `6,1 jam`); bila ingin `±14 hari` penuh `B01+B03`, lebih baik jalankan di **server `Nagata`** (`928G` kosong) atau **Kaggle CPU**.

---

## 2. Rancangan Generator Quicklook v2 (Modul Baru)

Modul baru: **`scripts/segmentasi_s1/buat_quicklook_v2.py`** (`buat_quicklook.py` lama dan `pipeline/` **tidak diubah**).
- **Mode bawaan aman:** `--estimasi` / tanpa `--unduh` hanya membaca JSON dan mencetak estimasi biaya (0 byte jaringan).
- **Tata letak 2×3 buta** (tanpa label, tanpa keluaran model, tanpa sebutan `positif`/`negatif`/`FIRMS` pada judul utama):
  - **(a)** RGB tampak (`R=B03, G=B02, B=B01`), peregangan lebih kuat yang dapat diatur (`--max-ref`, bawaan `0,35`; `--gamma`, bawaan `0,8`).
  - **(b)** Anomali reflektansi `B03` (atau `B01`) terhadap **persentil ke-20 (`p20`) latar** (jam UTC sama, opsi geseran geometri integer `offset_geometri`), skala *diverging* `RdBu_r`. Piksel dengan observasi valid `< 3` diset `NaN`.
  - **(c)** Split-window IR `TB13 − TB15` (fallback otomatis ke `TB13 − TB14` bila `B15` absen, tertulis eksplisit pada judul panel).
  - **(d)** Masker awan gabungan: awan dingin (`TB13 < 265 K`) dan BTD siang tinggi (`B07 − B13 > 20 K`), dibedakan warna (biru-sian, oranye, magenta untuk keduanya) di atas RGB redup.
  - **(e)** Titik hotspot FIRMS `±3 jam` (**titik kecil**, bukan poligon) dari cache CSV lokal (`D:\upwind_data\kerawanan_cache\firms`) — `FIRMS_MAP_KEY` tidak ada di `os.environ` saat ini dan berkas `.env` tidak dibaca.
  - **Slot ke-6:** kotak catatan batas metode (tanpa prediksi/label).
- **Fungsi animasi siap pakai:** `buat_animasi_rgb_gif()` untuk 3–5 frame berurutan.
- **Keluaran bila dijalankan setelah persetujuan:** `D:\upwind_data\quicklook_v2\`.

---

## 3. Seleksi 6 Adegan Pilot (`latih_val_v1.json`) & 5 Pembanding Visual

Kriteria pemilihan independen dari label (berdasar metadata `firms_24h` dan `season` di `config/split_s1/latih_val_v1.json`):
- **4 adegan musim kering (`kering`):** 2 hotspot `firms_24h` terbanyak di **Riau** + 2 hotspot `firms_24h` terbanyak di **Kalteng**.
- **2 adegan musim hujan (`basah`) sebagai negatif:** 0 hotspot (`firms_24h = 0`), tutupan awan dingin `b13_f_cold` tertinggi deterministik (1 Riau, 1 Kalteng). *(Catatan: bila pengguna lebih menyukai negatif berawan **sebagian** daripada hampir tertutup penuh ~98%, tersedia alternatif `riau_2024-03-09_0200` [`cold=0,7029`] dan `kalteng_2025-04-18_0400` [`cold=0,7347`].)*

| # | `scene_id` | Wilayah | Musim | Jam UTC | `firms_24h` | Segmen | Satelit | `b13_f_cold` | Catatan Transisi |
| :-: | --- | :---: | :---: | :---: | ---: | :---: | :---: | ---: | --- |
| 1 | `riau_2025-08-02_0700` | Riau | `kering` | `0700` | 284 | multi (`S0510+S0610`) | H9 | 0,2407 | — |
| 2 | `riau_2023-10-14_0100` | Riau | `kering` | `0100` | 121 | multi (`S0510+S0610`) | H9 | 0,2171 | — |
| 3 | `kalteng_2023-09-25_0700` | Kalteng | `kering` | `0700` | 1.460 | multi (`S0610`) | H9 | 0,0171 | — |
| 4 | `kalteng_2023-08-20_0600` | Kalteng | `kering` | `0600` | 450 | multi (`S0610`) | H9 | 0,0000 | — |
| 5 | `riau_2023-01-24_0700` | Riau | `basah` | `0700` | 0 | multi (`S0510+S0610`) | H9 | 0,9754 | Awan dingin tinggi (~98%) |
| 6 | `kalteng_2022-12-23_0200` | Kalteng | `basah` | `0200` | 0 | multi (`S0610`) | H9 | 0,9781 | Lintas handover H8→H9 (`2022-12-13`) |

**5 adegan pembanding visual** (semua foldernya ada di `D:\upwind_data\anotasi_uji_gel1\`; **berkas anotasi `.geojson`/`.csv` tidak dibaca**):
`riau_2020-08-21_0600`, `riau_2022-04-18_0600`, `riau_2022-07-04_0300`, `kalteng_2019-10-25_0500` *(2019 satu-segmen `S0101`)*, `kalteng_2020-02-17_0400`.

---

## 4. Batas Metode

1. **Awan dan *sun glint* juga menaikkan anomali reflektansi (b):** `p20` bersifat *tahan awan*, bukan jaminan bebas awan (apalagi di musim hujan ketika piksel bisa tertutup awan >80% hari).
2. **Asap tipis di atas permukaan terang** (lahan terbuka, perkotaan, atau tepi awan rendah) menghasilkan kontras anomali kecil dan tetap mudah tertukar.
3. **Pergeseran geolokasi & transisi H8→H9:** adegan `kalteng_2022-12-23_0200` berada `10` hari setelah serah terima Himawari-8→9 (`2022-12-13`); jendela `±14 hari` mencampur dua satelit (wajib memakai `navigasi_ahi.py` dan koreksi geometri bila ada selisih piksel).
4. **Titik FIRMS `±3 jam`** hanya petunjuk kontekstual kejadian panas dekat waktu observasi, bukan batas poligon asap.
5. **Quicklook v2 bukan jaminan kebenaran** dan tidak boleh dipakai dengan label/prediksi yang membocorkan strata.

---

## 5. Pengujian, Hash Terkunci & Penyimpangan

- `py_compile scripts/segmentasi_s1/buat_quicklook_v2.py eval/test_quicklook_v2.py`: **lulus**.
- `pytest eval/test_quicklook_v2.py -v`: **`5 passed`** (`6,61 s`, sintetis tanpa jaringan).
- `python scripts/segmentasi_s1/buat_quicklook_v2.py --estimasi --daftar-json config/split_s1/latih_val_v1.json`: **lulus** (`0` byte diunduh).
- **Hash SHA-256 berkas terkunci (identik):**
  - `uji_v1.json`: `aef42a02c357642ac4ac993edaeb851be9642e86308dce374e0cd564ee5258c7`
  - `latih_val_v1.json`: `35592fa9129e07870c64c9fb15459a848529ed97b441fbaa4cebb6f8fa81f051`
  - `segmentasi_protokol.json`: `be7f0781728a2a57fc3a13f8cf9c22c68bf3ddcd8ce8692bff2545182efed7fc`

### Penyimpangan
1. **11 citra quicklook v2 belum dihasilkan** karena Langkah 1 secara eksplisit melarang pengunduhan sebelum pengguna menyetujui estimasi biaya (`±14 hari B01+B03` = `28,59 GB` / `12,22 jam` @ `0,65 MB/dtk`, melebihi `D:` kosong `9,35 GB` bila tidak streaming).
2. Bendera `--unduh` di `buat_quicklook_v2.py` sengaja masih menahan eksekusi jaringan hingga opsi biaya (`±7 hari` / `stride=2` / `B01` saja / `±14 hari` streaming / server) disetujui pengguna.
3. `FIRMS_MAP_KEY` tidak diset di `os.environ`, namun cache lokal `D:\upwind_data\kerawanan_cache\firms\{VIIRS_NOAA20_SP,VIIRS_NOAA20_NRT}` sudah tersedia dan dipakai tanpa membaca `.env`.
4. Untuk dua adegan negatif musim hujan, aturan deterministik `firms_24h=0` + `b13_f_cold` tertinggi memilih adegan hampir tertutup awan penuh (`0,9754` dan `0,9781`).
5. **Belum dicek ulang:** pembanding lokal terhadap `2026-12-26` (PR #96 sudah `MERGED`, `origin/main` sudah maju ke `v0.174`), sehingga Changelog di cabang `laptop1/quicklook-v2` memakai nomor berikutnya **`v0.175`**.

### Pertanyaan Terbuka
1. Opsi latar mana yang Anda setujui untuk mengunduh 11 adegan pilot: **(a)** `±14 hari B01+B03` streaming (`28,59 GB`, `~12,2 jam`), **(b)** `±14 hari stride=2 B01+B03` (`14,29 GB`, `~6,1 jam`), **(c)** `±7 hari B01+B03` (`14,29 GB`, `~6,1 jam`), **(d)** `±14 hari B01` saja (`7,27 GB`, `~3,1 jam`), atau **(e)** `±7 hari B01` saja (`3,63 GB`, `~1,55 jam`)?
2. Apakah ingin menyertakan **GIF animasi 5 frame** (`±1–2 jam`, tambahan `~0,25–1,03 GB` per adegan) pada sebagian adegan kering saja?
3. Apakah 2 negatif musim hujan tetap memakai `riau_2023-01-24_0700` & `kalteng_2022-12-23_0200` (`cold ~0,98`), atau diganti ke adegan berawan sebagian (`riau_2024-03-09_0200` / `kalteng_2025-04-18_0400`)?
