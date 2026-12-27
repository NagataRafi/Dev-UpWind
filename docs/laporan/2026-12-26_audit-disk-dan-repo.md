# Audit Ruang Disk `C:`, Repositori Anomali `D:`, dan Sel Uji Kecepatan Kaggle (`2026-12-26`)

> **Status:** Audit baca-saja selesai; **tidak ada berkas yang dihapus** dari `C:` maupun `D:`. **Pemindahan ke server (Langkah 3) BELUM dijalankan** karena menunggu frasa eksplisit **`IP terkonfirmasi`** dari pengguna.
> Cabang: `laptop1/data-server` (lanjutan PR #95, **tidak digabung**).

---

## KEAMANAN (PRIORITAS TERTINGGI)

- **Repositori publik `https://github.com/NagataRafi/Dev-UpWind.git` (`isPrivate: false`, `visibility: PUBLIC`) masih menyimpan berkas `.env` dalam riwayat Git!**
  - Berkas `.env` **tidak** ada di `HEAD` saat ini (`git ls-files .env` kosong).
  - Namun commit **`14e559f422a013523c6666b31b650c9881ef4400`** (`2026-10-27 10:25:09 +0700`, `"chore: update project without raw satellite dataset"`) memuat `.env`, dan commit **`8141eb58aeed639b4fa23fba5e5150071edff96b`** (`2026-10-27 11:01:31 +0700`, `"fix(sec): cabut pelacakan .env, sediakan .env.example, dan ganti nama ARSITEKTUR.md"`) hanya mencabut pelacakan tanpa menghapus blob dari riwayat. Seluruh cabang remote termasuk `origin/main` masih memuat riwayat tersebut (terverifikasi lewat `gh api` HTTP 200).
- **Klon lama `D:\upwind_proj` (`32` commit, HEAD `4a25a39`)** melacak **`.env` (`74 B`) di `HEAD` dan commit `c4012c029c8b8fbb1a8463499fe35573f6307c69`** (`2026-10-26 22:33:48 +0700`, `"chore: perbarui pelacakan berkas setelah menonaktifkan gitignore"`). Commit `4a25a39` **tidak** ditemukan lagi di GitHub (`HTTP 422`), sehingga riwayat klon lama tersebut tidak ada di cabang `Dev-UpWind` saat ini.
- **Isi `.env` tidak pernah dibuka atau dibaca** pada audit ini (hanya nama dan ukuran berkas).
- **Status rotasi:** kunci sudah diputar: menunggu konfirmasi pengguna.
- **Tindakan segera yang disarankan kepada pengguna:**
  1. **Putar/cabut (*rotate/revoke*) seluruh kunci/token** yang pernah berada di `.env` pada `2026-10-26`–`2026-10-27` (termasuk `FIRMS_MAP_KEY` atau kredensial lain yang pernah tersimpan).
  2. Setelah rotasi, pertimbangkan pembersihan riwayat `.env` di `NagataRafi/Dev-UpWind` (mis. `git filter-repo --path .env --invert-paths` + koordinasi *force-push* seluruh cabang/klon).

---

## 1. Audit Ruang Disk `C:` (Baca-Saja)

Kapasitas saat audit (`2026-12-26`):
- **`C:\`:** total `149,99 GiB`, terpakai `149,75 GiB`, **kosong `0,24 GiB` (`0,25 GB`)**
- **`D:\`:** total `86,01 GiB`, terpakai `76,50 GiB`, **kosong `9,51 GiB` (`10,22 GB`)**
- **Berkas `.vhdx` Docker/WSL di `C:\Users\ADMIN\AppData\Local`:** **tidak ditemukan** (`none`).

### 1.1 Ringkasan Ukuran Folder Utama di `C:\`

| Jalur | Ukuran | Jumlah Berkas | Catatan |
| --- | ---: | ---: | --- |
| `C:\Users` | `51.693,5 MiB` (`54,20 GB`) | 568.677 | Didominasi `AppData` (`41.689,9 MiB`). |
| `C:\Windows` | `47.524,1 MiB` (`49,83 GB`) | 167.790 | Sistem operasi (`SoftwareDistribution` hanya `237,8 MiB` + `Windows\Temp` `<10 MiB`). |
| `C:\Program Files (x86)` | `13.916,1 MiB` (`14,59 GB`) | 36.554 | Aplikasi terpasang. |
| `C:\pagefile.sys` | `12.422,7 MiB` (`13,03 GB`) | 1 | File swap Windows (membesar otomatis). |
| `C:\Program Files` | `12.357,3 MiB` (`12,96 GB`) | 63.706 | Aplikasi terpasang. |
| `C:\hiberfil.sys` | `2.982,2 MiB` (`3,13 GB`) | 1 | Berkas Hibernate Windows. |
| `C:\ProgramData` | `2.661,5 MiB` (`2,79 GB`) | 4.463 | `Microsoft` `1.826,0 MiB`, `ASUS` `426,2 MiB`, `MetaQuotes` `225,1 MiB`. |
| `C:\$WinREAgent` | `2.047,1 MiB` (`2,15 GB`) | 9 | Sisa staging pembaruan Windows. |
| `C:\eSupport` | `1.658,1 MiB` (`1,74 GB`) | 8.200 | Paket driver bawaan pabrik ASUS. |
| `C:\src` | `1.593,8 MiB` (`1,67 GB`) | 18.286 | Sumber/toolchain dev lain. |
| `C:\swapfile.sys` | `0,02 GiB` (`0,02 GB`) | 1 | Swap UWP. |

### 1.2 Rincian Folder Besar di `C:\Users\ADMIN` & `AppData`

| Jalur | Ukuran | Berkas | Keterangan |
| --- | ---: | ---: | --- |
| `AppData\Local\Android` | `7.868,1 MiB` (`8,25 GB`) | 78.175 | Android SDK / emulator. |
| `AppData\Local\Arduino15` | `6.755,3 MiB` (`7,08 GB`) | 64.349 | Core/board Arduino & ESP32. |
| `AppData\Local\Google` | `5.748,4 MiB` (`6,03 GB`) | 35.129 | `Chrome` `2.867,1 MiB`, `DriveFS` `1.067,5 MiB`, `AndroidStudio2026.2.1` `985,1 MiB`, `AndroidStudio2026.1.3` `828,7 MiB`. |
| `AppData\Local\Programs` | `3.281,0 MiB` (`3,44 GB`) | 65.041 | `Python` `2.095,4 MiB`, `antigravity` `602,2 MiB`, `codebase-memory-mcp` `318,3 MiB`, `RustGIS` `259,9 MiB`. |
| `AppData\Roaming\npm` | `2.026,7 MiB` (`2,13 GB`) | 16.528 | Paket global npm. |
| `AppData\Local\eim` | `1.834,1 MiB` (`1,92 GB`) | 3 | 3 berkas besar (Espressif Installation Manager). |
| `.npm-cache` | `1.700,4 MiB` (`1,78 GB`) | 30.092 | Cache npm. |
| `AppData\Roaming\MetaQuotes` | `1.476,3 MiB` (`1,55 GB`) | 2.124 | Data aplikasi trading MetaQuotes. |
| `AppData\Local\ms-playwright` | `1.418,7 MiB` (`1,49 GB`) | 1.215 | Binary browser Playwright. |
| `AppData\Local\Microsoft` | `1.345,8 MiB` (`1,41 GB`) | 14.826 | `Edge` `563,0 MiB`, `OneDrive` `355,1 MiB`, `Office` `158,1 MiB`, `Windows` `124,4 MiB`. |
| `.gemini` | `1.224,5 MiB` (`1,28 GB`) | 21.229 | **Hanya ukuran total dihitung; isi `brain`/transkrip tidak dibuka.** |
| `.cache` | `1.074,5 MiB` (`1,13 GB`) | 81 | Cache umum tool/model. |
| `.vscode` | `1.071,8 MiB` (`1,12 GB`) | 21.409 | Ekstensi VS Code. |
| `.gradle` | `1.001,1 MiB` (`1,05 GB`) | 23.335 | Cache Gradle. |
| `AppData\Roaming\Code` | `994,4 MiB` (`1,04 GB`) | 3.588 | Data/cache VS Code. |
| `AppData\Local\Temp` | `881,8 MiB` (`0,92 GB`) | 3.591 | Termasuk `pytest-of-ADMIN` `664,7 MiB`, `Diagnostics` `187,0 MiB`. |
| `AppData\Local\puccinialin` | `801,0 MiB` (`0,84 GB`) | 3.509 | Data/cache tool lokal. |
| `AppData\Local\Packages` | `797,1 MiB` (`0,84 GB`) | 5.386 | `Client.CBS` `231,4 MiB`, `Clipchamp` `138,5 MiB`, `WhatsAppDesktop` `102,2 MiB`, dll. |
| `AppData\Local\CapCut` | `770,0 MiB` (`0,81 GB`) | 21.220 | Cache/data CapCut. |
| `.pnpm-store` | `758,4 MiB` (`0,80 GB`) | 34.915 | Cache paket pnpm. |
| `AppData\Roaming\Zoom` | `606,5 MiB` (`0,64 GB`) | 1.051 | Aplikasi Zoom. |
| `.rustup` + `.cargo` | `1.009,0 MiB` (`1,06 GB`) | 11.011 | Toolchain & cache Rust. |
| `AppData\Roaming\Antigravity` | `416,3 MiB` (`0,44 GB`) | 7.366 | Data aplikasi Antigravity. |
| `AppData\Local\antigravity-updater` | `353,2 MiB` (`0,37 GB`) | 3 | Installer updater lama. |
| `AppData\Local\Pub` + `.dartServer` | `443,6 MiB` (`0,46 GB`) | 26.993 | Cache Dart/Flutter. |
| `AppData\Local\npm-cache` | `191,7 MiB` (`0,20 GB`) | 893 | Cache npm (`_cacache` `147,4 MiB`). |
| `Windows\SoftwareDistribution\Download` | `187,5 MiB` (`0,20 GB`) | 679 | Cache unduhan Windows Update. |
| `AppData\Local\pip\cache` | `147,2 MiB` (`0,15 GB`) | 563 | Cache pip. |
| `AppData\Roaming\uv` | `120,1 MiB` (`0,13 GB`) | 5.523 | Cache/alat uv. |
| `C:\Users\ADMIN\upwind_proj` | `302,8 MiB` (`0,32 GB`) | 9.921 | Repositori kerja aktif (jangan dihapus!). |

### 1.3 Kandidat Pembersihan & Urutan Rekomendasi (Target `>= 15 GB` Kosong)

*(Pengguna yang mengeksekusi; tidak ada satu pun yang dihapus oleh agen.)*

| Urutan | Kandidat | Perkiraan Ruang | Risiko | Catatan / Cara Aman |
| :---: | --- | ---: | :---: | --- |
| 1 | `.npm-cache` + `AppData\Local\npm-cache` | `~1,85 GiB` | Aman | `npm cache clean --force` + hapus `.npm-cache` jika tak terpakai. |
| 2 | `AppData\Local\ms-playwright` | `~1,39 GiB` | Aman | Dapat diunduh ulang dengan `npx playwright install` bila perlu. |
| 3 | `.cache` | `~1,05 GiB` | Aman | Cache umum yang dibuat ulang otomatis saat dipakai. |
| 4 | `AppData\Local\Temp` (terutama `pytest-of-ADMIN` `664,7 MiB`) | `~0,86 GiB` | Aman | Tutup aplikasi dulu; lewat Disk Cleanup / hapus berkas tidak terkunci. |
| 5 | `.pnpm-store` | `~0,74 GiB` | Aman | `pnpm store prune` (atau hapus bila pnpm jarang dipakai). |
| 6 | `AppData\Local\antigravity-updater` | `~0,34 GiB` | Aman | Sisa installer updater. |
| 7 | `AppData\Local\pip\cache` + `Windows\SoftwareDistribution\Download` | `~0,33 GiB` | Aman | `pip cache purge` & Windows Disk Cleanup (`cleanmgr`). |
| 8 | Cache Chrome & Edge (bukan profil/sandi!) | `~1,0–2,0 GiB` | Aman | Bersihkan *Cached images and files* dari pengaturan peramban. |
| 9 | `.gradle` | `~0,98 GiB` | Aman | Cache build Android; diunduh ulang saat build berikutnya. |
| 10 | `AppData\Local\Google\AndroidStudio2026.1.3` | `~0,81 GiB` | Aman–Sedang | Versi lama (sudah ada `AndroidStudio2026.2.1`). |
| 11 | `AppData\Local\eim` (3 berkas) | `~1,79 GiB` | Hati-hati | Cek apakah unduhan installer Espressif selesai/masih dibutuhkan. |
| 12 | `AppData\Local\Google\DriveFS` | `~1,04 GiB` | Hati-hati | Pastikan tidak ada berkas tertunda unggah sebelum bersihkan cache. |
| 13 | `C:\hiberfil.sys` (`powercfg /h off` bila Hibernate tidak dipakai) | `~2,91 GiB` | Hati-hati | Mematikan fitur Hibernate & Fast Startup Windows. |
| 14 | `C:\$WinREAgent` (via Disk Cleanup Windows Update) | `~2,00 GiB` | Hati-hati | Sisa upgrade Windows; bersihkan hanya lewat tool resmi Windows. |
| 15 | Sebagian `Arduino15` (`6,60 GiB`) / `Android` (`7,68 GiB`) / `CapCut` (`0,75 GiB`) / `MetaQuotes` (`1,44 GiB`) | `2–14 GiB` | Hati-hati | Hapus core/platform lama yang tak terpakai, atau pindahkan setelah `D:` lega. |

**Estimasi kumulatif:**
- Langkah 1–10 (risiko rendah/aman): **`~9,3–10,3 GiB`** dibebaskan.
- Langkah 1–13 (+ `eim`, `DriveFS`, Hibernate): **`~15,1–16,1 GiB`** dibebaskan → memenuhi target **`>= 15 GB` kosong** tanpa menyentuh `Android`, `Arduino15`, `Upwind`, atau data pribadi.

---

## 2. Audit `D:\upwind_data\.git` dan `D:\upwind_proj` (Baca-Saja)

| Metrik | `D:\upwind_data` | `D:\upwind_proj` |
| --- | --- | --- |
| Total `.git` | `5.424,32 MB` (`791` berkas) | `5.091,92 MB` (`9.255` berkas) |
| `.git/objects` | `5.424,12 MB` (`756` objek *loose*) | `5.091,86 MB` (`9.224` objek) |
| `.git/objects/pack` | `0,00 MB` (`0` berkas) | `70,40 MB` (`4` berkas) |
| Working tree (di luar `.git`) | `15.681,98 MB` (`4.386` berkas) | `225,17 MB` (`8.780` berkas) |
| Remote (kredensial disensor) | `https://github.com/NagataRafi/Dev-Upwind_Data.git` (**PRIVATE**, push terakhir `2026-11-02`) | `https://github.com/NagataRafi/Dev-Upwind.git` (mengarah ke repo **`PUBLIC`** `NagataRafi/Dev-UpWind`, case-insensitive) |
| Cabang aktif | `main` (`origin/main`) | `main` (`origin/main`) |
| Total commit | `2` (`c1747e9`, `48e8f15`) | `32` |
| Commit terakhir | `48e8f15` (`2026-11-08 19:08:48 +0700`) — `"initial commit: menambahkan seluruh dataset dan folder proyek upwind_data"` | `4a25a39` (`2026-10-26 23:32:33 +0700`) — `"chore: perbaikan tracking berkas kode"` |
| Hubungan dgn `C:\...\upwind_proj` (`origin/main` `c5ac955`, `307` commit) | Repositori data terpisah (`Dev-Upwind_Data`) | **Riwayat terpisah/lama** (`merge-base` gagal `exit 128`; `4a25a39` mengembalikan HTTP 422 di GitHub) |
| Blob terbesar di riwayat | HSD Himawari `86,78–89,75 MB` (`noaa-himawari8/...`) | HSD Himawari `86,78–89,75 MB` (`data/raw/noaa-himawari8/...`) |
| Nama mirip rahasia (`HEAD`) | `[]` | **`['.env']`** (`74 B`) |
| Nama mirip rahasia (seluruh riwayat) | `[]` | **`['.env']`** + 12 berkas library JS `web/node_modules/...` (`token*`, `credential-management.js`) |
| `.env*` di akar working tree (nama + ukuran saja) | `[]` | `.env (74 B)` |

### Rekomendasi & Alasan
1. **`D:\upwind_data\.git` (`5,42 GB`):** **HAPUS `.git` saja (setelah persetujuan pengguna & salinan data utama terverifikasi di server)** — **jangan** hapus folder data `D:\upwind_data\` di luar `.git`. Isinya hanya 756 objek *loose* duplikat dari commit gagal/belum ter-push (`2026-11-08`; remote privat terakhir di-push `2026-11-02` sebelum `48e8f15`, sehingga `48e8f15` bersifat lokal). Tidak ada `.env` di dalamnya.
2. **`D:\upwind_proj` (`5,32 GB`):** **HAPUS seluruh folder (setelah pengguna memutar kunci dari `.env` dan memastikan tidak ada berkas unik yang dibutuhkan)** — merupakan klon lama (`2026-10-26`, 32 commit terpisah yang tak lagi ada di GitHub) dengan ~5 GB biner Himawari duplikat di `.git/objects` dan melacak `.env` secara aktif.

*(Gabungan keduanya akan membebaskan **`~10,74 GB`** di `D:` setelah disetujui pengguna.)*

---

## 3. Pemindahan Data ke Server (Langkah 3)

- **Status:** **BELUM dijalankan** — menunggu pengguna menulis **`IP terkonfirmasi`** untuk `tarica@100.81.25.73:/home/tarica/upwind_data/`.
- **Uji kecepatan 100 MB & status relay/direct Tailscale:** belum dijalankan.
- **Jumlah berkas dipindah / checksum per folder:** `0` berkas (belum dimulai).
- **Daftar "aman dihapus dari D:":** **KOSONG (`0` berkas, `0,00 GB`)** — belum ada salinan terverifikasi.
- **Rencana metode saat dikonfirmasi:** `tar | ssh` stream (tanpa berkas sementara di `C:`) untuk folder banyak berkas kecil (`smokeviz_sampel` 7.864 berkas, `kerawanan_cache/firms` 1.062 berkas, dll.) dan `scp` untuk berkas besar tunggal, urutan `(i)` cadangan `(c)` ke `anotasi_cadangan` → `(ii)` `smokeviz_*` & `best_unet_smokeviz` → `(iii)` `noaa-himawari8/9`, `terkini_raw`, cache, `SmokeViz_UNet_2020.pth` → `(iv)` dataset turunan → `(v)` `*_latest.pt`, di luar siklus `xx:00` server.

---

## 4. Sel Uji Kecepatan AWS Himawari di Kaggle (Langkah 4)

Berkas dibuat: `pilot/s1b_uji_kecepatan_kaggle_sel.py` (kecil, tanpa token/kunci, `py_compile` lulus, simbol didokumentasikan di `docs/Pelajari.md`).
- **Pola kunci:** identik dengan `scripts/segmentasi_s1/unduh_dan_bangun_s1.py` (`AHI-L1b-FLDK/{YYYY/MM/DD}/{HHMM}/`, regex `_B13_FLDK_R\d\d_S0610\.DAT\.bz2$`, resolusi `R20` ~6 MB).
- **Adegan uji:** slot historis publik `noaa-himawari9`, `2023-10-02 03:00 UTC` (**bukan** dari `uji_v1.json`). Berkas sementara langsung dihapus setelah hitung `MB/s` dan `SHA-256`.
- **Cara memakai di Kaggle:** buka notebook Kaggle → Settings: **Internet: ON**, **Accelerator: None** (CPU, `0` jam GPU) → tempel isi `pilot/s1b_uji_kecepatan_kaggle_sel.py` ke satu sel lalu jalankan. Salin keluaran `speed_mb_per_s` dan `estimasi_74_73_GB_raw_jam` kembali ke chat.

---

## 5. Pemeriksaan Integritas & Penyimpangan

- **Jumlah berkas `D:\upwind_data` (di luar `.git`):** **`4.386` berkas (`15.681.980.976 B`)** — tidak ada pengurangan (`0` berkas dihapus).
- **Hash SHA-256 terkunci (identik sebelum & sesudah):**
  - `config/split_s1/uji_v1.json`: `aef42a02c357642ac4ac993edaeb851be9642e86308dce374e0cd564ee5258c7`
  - `config/split_s1/latih_val_v1.json`: `35592fa9129e07870c64c9fb15459a848529ed97b441fbaa4cebb6f8fa81f051`
  - `config/segmentasi_protokol.json`: `be7f0781728a2a57fc3a13f8cf9c22c68bf3ddcd8ce8692bff2545182efed7fc`
- **Tes:** `eval/test_pelajari_konsistensi.py` (`4 passed`), `py_compile pilot/s1b_uji_kecepatan_kaggle_sel.py` (`exit 0`). Pengulangan tes PyTorch yang sempat OOM (`pilot/test_eval_eksternal_g2.py`, `pilot/test_fase1b.py`) ditahan hingga ruang `C:` lega.

### Penyimpangan
1. Pemindahan ke server (Langkah 3) tidak dijalankan karena pengguna belum menulis **`IP terkonfirmasi`**.
2. Ditemukan temuan keamanan tambahan di luar `D:\upwind_proj`: riwayat **repositori publik `NagataRafi/Dev-UpWind`** (`origin/main`) masih memuat blob `.env` pada commit `14e559f` (`2026-10-27`), walau sudah dicabut dari `HEAD` pada `8141eb5`.
3. `D:\upwind_proj` memiliki `merge-base` terpisah dari `origin/main` aktif (HTTP 422 pada GitHub untuk `4a25a39`), sehingga jumlah "commit tertinggal" secara grafis tidak terdefinisi (`32` commit lama vs `307` commit pada `origin/main`).
4. `C:\Users\ADMIN\.gemini` (`1.224,5 MiB`) hanya dihitung ukuran total tanpa membuka atau mendaftar isi `brain`/transkrip.
5. `D:` free tercatat `9,51 GiB` (`10,22 GB`) pada pembacaan `GetDiskFreeSpaceExW` (sebelumnya `9,79 GB` di `Get-PSDrive`, perbedaan kecil karena basis GiB vs GB serta berkas laporan/pytest temp di `D:\TEMP`).

### Pertanyaan Terbuka
1. Apakah Anda menulis **`IP terkonfirmasi`** untuk memulai uji kecepatan 100 MB & pemindahan ke `tarica@100.81.25.73:/home/tarica/upwind_data/`?
2. Setelah rotasi kunci `.env` selesai, apakah Anda ingin mengoordinasikan pembersihan riwayat `.env` di repo publik `NagataRafi/Dev-UpWind`?
3. Apakah `D:\upwind_data\.git` (`5,42 GB`) dan `D:\upwind_proj` (`5,32 GB`) akan Anda hapus sendiri setelah pemindahan & verifikasi server selesai?
4. Beri tahu setelah `C:` lega (`>= 15 GB` disarankan) agar tes `pilot/test_eval_eksternal_g2.py` dan `pilot/test_fase1b.py` dapat diulang.
