# Laporan Persiapan Pemindahan Data ke Server & Konfigurasi `UPWIND_DATA_DIR` (`2026-12-26`)

> **Status tahap:** SALIN + VERIFIKASI — **tidak ada berkas yang dihapus** dari laptop1. Pemindahan jaringan ke server **belum dijalankan** karena menunggu laporan kesiapan dari agent server dan konfirmasi host/IP Tailscale serta direktori tujuan oleh pengguna.

---

## 1. Inventaris Data Lengkap (Pra-Pemindahan)

Kondisi disk laptop1 saat pemeriksaan (`2026-12-26 15:08 WIB`): **`C:` kosong `0,25 GB`** (terpakai `149,74 GB`), **`D:` kosong `9,79 GB`** (terpakai `76,22 GB`).

Keterangan kategori:
- **(a)** Mentah, dapat diunduh ulang dari sumber publik/API resmi.
- **(b)** Turunan, dapat dibangun ulang dari skrip dan data mentah.
- **(c)** **TIDAK TERGANTIKAN** — salin sebagai cadangan ke `anotasi_cadangan` di server, **jangan** dipindah/dihapus dari laptop1.
- **(anomali)** Duplikat/repositori tak terduga; perlu keputusan pengguna sebelum tindakan apa pun.

### 1.1 `D:\upwind_data\` (total `21.105,46 MB` / `21,105 GB` / `19,656 GiB`, `5.174` berkas sebelum `pemindahan/inventaris_sebelum.json`)

| Lokasi | Ukuran (MB) | Jumlah Berkas | Ubah Terakhir | Kategori | Catatan |
| --- | ---: | ---: | --- | :---: | --- |
| `.git/` | 5.424,32 | 791 | 2026-11-09 09:29 | anomali | Repositori Git bersarang (`objects/` 5.424,12 MB); tidak dibaca isinya (potensi URL/config sensitif). |
| `noaa-himawari8/` | 5.376,52 | 155 | 2026-12-01 10:25 | (a) | 10 folder adegan mentah HSD `.DAT.bz2` (2019). |
| `noaa-himawari9/` | 1.012,60 | 60 | 2026-12-01 10:21 | (a) | `kalteng_2023-10-02` (513,46 MB) + `terkini_2026-10-23` (499,14 MB). |
| `terkini_raw/` | 376,92 | 23 | 2026-12-17 09:37 | (a) | Cache mentah `noaa-himawari9` sementara. |
| `kerawanan_cache/cds_era5/` | 530,41 | 16 | 2026-12-24 12:01 | (a) | NetCDF ERA5 2018-12 s.d. 2025. |
| `kerawanan_cache/om_hf_2023_2025/` | 35,33 | 2 | 2026-12-24 12:10 | (a) | Cache cuaca Open-Meteo. |
| `kerawanan_cache/om_hf_2022/` | 11,60 | 2 | 2026-12-23 19:58 | (a) | Cache cuaca Open-Meteo. |
| `kerawanan_cache/firms/` | 22,48 | 1.062 | 2026-12-24 12:03 | (a) | Cache NASA FIRMS. |
| `kerawanan_cache/klimatologi_b2_2019_2022.json` | 0,22 | 1 | 2026-12-24 08:56 | (b) | Turunan klimatologi sementara. |
| `firms_cache/` | 8,37 | 13 | 2026-10-26 10:13 | (a) | Cache FIRMS awal. |
| `SmokeViz_UNet_2020.pth` | 237,45 | 1 | 2026-11-24 10:34 | (a) | Bobot pralatih SmokeViz (CC BY 4.0 per `docs/IZIN_SMOKEVIZ.md`). |
| `pilot_hasil/checkpoints/` (`*_final.pt`) | 1.206,01 | 21 | 2026-11-10 12:58 | (c) | Bobot hasil latih final pilot (3 skenario/fold/seed). |
| `pilot_hasil/checkpoints/` (`*_latest.pt`) | 3.614,94 | 21 | 2026-11-10 12:57 | (b)/(c) | Checkpoint lengkap + status optimizer; konfirmasi sebelum hapus. |
| `pilot_hasil/checkpoints/` (`smoke_test_ckpt.pth`) | 172,13 | 1 | 2026-11-10 11:16 | (b) | Berkas uji asap sementara. |
| `pilot_hasil/` (`domain`, `logs`, `manifests`) | 3,73 | 29 | 2026-11-10 13:00 | (c) | Log dan manifest eksperimen pilot. |
| `dataset_upwind_kaggle/` | 547,11 | 191 | 2026-12-05 00:52 | (b) | Gabungan `fisik_p3c_terkoreksi` (184,76 MB), `fisik_v3_lama` (362,24 MB), `label_v1` (0,07 MB). |
| `dataset_p3a/` | 362,00 | 113 | 2026-10-26 14:30 | (b) | Turunan lama. |
| `dataset_p3a_old_selip/` | 361,28 | 113 | 2026-10-26 10:15 | (b) | Turunan lama. |
| `dataset_p3a_fisik/` | 362,00 | 113 | 2026-10-30 18:46 | (b) | Turunan lama. |
| `dataset_p3a_fisik_v2/` | 359,71 | 113 | 2026-10-31 13:59 | (b) | Turunan lama. |
| `dataset_p3a_fisik_v3/` | 362,24 | 113 | 2026-10-31 20:10 | (b) | Turunan fisik G1 aktif (diperlukan tes lokal). |
| `dataset_p3b_fisik_v1/` | 180,15 | 57 | 2026-12-01 10:33 | (b) | Turunan G2 v1. |
| `dataset_p3c_fisik_v1/` | 184,76 | 57 | 2026-12-02 11:11 | (b) | Turunan G2 terkoreksi. |
| `dataset_g2_v3/` | 59,39 | 37 | 2026-12-12 19:40 | (b)/(c) | Fisik dapat dibangun ulang; **subfolder `label/` wajib cadangan (c)**. |
| `dataset_p3a_label_v1/` | 0,07 | 19 | 2026-11-07 10:46 | (c) | Label konsensus G1 terregistrasi. |
| `anotasi_pilot/` | 24,30 | 412 | 2026-11-07 10:46 | (c) | Anotasi dan konsensus pilot G1. |
| `anotasi_gelombang2/` | 8,43 | 108 | 2026-12-01 10:38 | (c) | Paket anotasi G2 v1. |
| `anotasi_gelombang2_v2/` | 10,33 | 123 | 2026-12-12 12:20 | (c) | Paket anotasi G2 v2. |
| `anotasi_gelombang2_v3/` | 10,37 | 125 | 2026-12-12 19:08 | (c) | Paket anotasi G2 v3. |
| `anotasi_uji_gel1/` | 65,12 | 428 | 2026-12-26 12:44 | (c) | **Paket anotasi aktif (25 adegan uji S1b)** — tetap di laptop1. |
| `anotasi_uji_gel1_anotator2/` | 7,67 | 54 | 2026-12-26 12:44 | (c) | **Paket aktif anotator kedua (3 adegan)** — tetap di laptop1. |
| `laporan_lokal/` | 101,06 | 216 | 2026-12-26 14:35 | (c) | Laporan penuh audit, S1, S1b, hulu, kerawanan, gambar artikel. |
| `arsip/` | 25,92 | 4 | 2026-11-08 18:44 | (b) | Berkas besar lama (`_gibs.xml`, `_ne_coast.geojson`, `debug_b13_le.png`). |
| `histogram_kelas/` | 26,04 | 78 | 2026-11-09 10:06 | (b) | Keluaran analisis histogram. |
| `dasbor_hasil/` | 5,58 | 158 | 2026-11-24 11:32 | (b) | Overlay & galeri dasbor hasil inferensi. |
| `quicklook_riau/` | 2,86 | 73 | 2026-11-22 09:49 | (b) | Quicklook lama. |
| `cadangan_codebase_memory/` | 2,84 | 2 | 2026-11-22 15:14 | (b) | Cadangan indeks graf lama. |
| `kode_upwind_kaggle/`, `_v2/`, `.zip` | 1,93 | 133 | 2026-12-15 17:24 | (b) | Bundel kode Kaggle lama. |
| `fase1b_hasil/` | 0,71 | 115 | 2026-11-21 09:30 | (c) | Hasil/log/manifest Fase 1b. |
| `referensi/`, `reviu_g1/`, `pilot_paket/`, `pantau_api/`, berkas root kecil | 0,58 | 21 | 2026-12-07 00:28 | (c) | Termasuk `unduh.log`, `pilot_head_cache.json`, `RUMUS_ABSTRAK.md`, `datasheet_awan_citra_smokeviz.py`. |
| `tmp_raw_s1/` | 0,00 | 0 | - | (a) | Kosong. |

Snapshot inventaris cepat (tanpa `.git`, `--tanpa-sha256`): `D:\upwind_data\laporan_lokal\pemindahan\inventaris_sebelum.json` — **`4.384` berkas, `15.681.145.293 B`** (`15.681,15 MB`, termasuk `audit_jalur_raw.txt`; pemeriksaan pasca-tugas: **`4.385` berkas, `15.681.977.513 B`** karena tambahan `inventaris_sebelum.json` itu sendiri — `0` berkas dihapus).

### 1.2 Lokasi Data Lain di Luar `D:\upwind_data\`

| Lokasi | Ukuran (MB) | Jumlah Berkas | Ubah Terakhir | Kategori | Catatan |
| --- | ---: | ---: | --- | :---: | --- |
| `D:\smokeviz_sampel\` | 6.205,25 | 7.864 | 2026-10-31 09:48 | (a)/(b) | `data/` + `truth/` sampel SmokeViz. |
| `D:\smokeviz_pack\` | 1.110,47 | 17 | 2026-10-31 08:55 | (b) | 16 shard `.npz` + `index.json` (CC BY 4.0). |
| `D:\smokeviz_sampel_referensi\` | 68,44 | 58 | 2026-10-30 17:36 | (b)/(c) | 20 pasang referensi float64. |
| `D:\smokeviz_manifest\` | 0,96 | 22 | 2026-11-25 19:04 | (c) | Manifest penghapusan float64 lama & `.git`. |
| `D:\best_unet_smokeviz\` | 237,03 | 2.107 | 2026-12-09 19:35 | (c) | Bobot model U-Net rekan (ekstraksi zip PyTorch; jangan di-commit/disebarkan tanpa izin). |
| `D:\upwind_proj\` | 5.317,09 | 18.035 | 2026-11-30 14:25 | anomali | Klon repositori lama (terpisah dari `C:\Users\ADMIN\upwind_proj`; jangan baca `.env` di dalamnya). |
| `D:\upwind_raw\` | 0,00 | 0 | - | (a) | Kosong. |
| `C:\Users\ADMIN\upwind_proj\data\` | 10,60 | 68 | 2026-11-10 10:37 | repo | Aset garis pantai & data kecil terlacak/lokal repo. |

Total `D:\upwind_data` + SmokeViz + `best_unet_smokeviz` = **`28.727,61 MB` (`28,73 GB`)**; jika termasuk klon lama `D:\upwind_proj` menjadi **`34.044,70 MB` (`34,04 GB`)**.

---

## 2. Audit Jalur Tertanam & Perbaikan `UPWIND_DATA_DIR`

Pencarian `git grep -n -i -E "D:\\\\|D:/|upwind_data"` pada seluruh berkas kode/skrip/konfigurasi menemukan **103 kemunculan** (daftar lengkap lokal: `D:\upwind_data\laporan_lokal\pemindahan\audit_jalur_raw.txt`).

### 2.1 Titik Konfigurasi Tunggal
Diperkenalkan fungsi `get_data_dir() -> pathlib.Path` di `pipeline/config.py`:
1. `UPWIND_DATA_DIR` (kanonis baru, dibaca dinamis dari `os.environ` lalu `_env`)
2. `UPWIND_DATA_ROOT` (kompatibilitas mundur skrip evaluasi/audit lama)
3. `DATA_ROOT` (kompatibilitas mundur konfigurasi lama / `.env`)
4. Bawaan: `Path(r"D:\upwind_data")`

`DATA_ROOT = str(get_data_dir())` dipertahankan sehingga seluruh pemanggil lama (`jalankan_terkini.py`, `kerawanan.py`, `jalankan_kerawanan.py`, `backtest_kerawanan.py`, `pembuat_dataset.py`, `gelombang2.py`, `pipeline_h9.py`, `render_adegan.py`, `siapkan_anotasi.py`, `unduh_himawari_fm1.py`, `olah_himawari_fm1.py`, `unduh_pilot_8_adegan.py`, `analisis_kandidat_hari.py`, `penjaga_kotak.py`, `eval/uji_dataset_p3a.py`, `eval/uji_nilai_fisik.py`) otomatis mengikuti `UPWIND_DATA_DIR` tanpa mengubah perilaku produksi.

### 2.2 Berkas yang Diperbarui

| Berkas | Jenis | Perubahan |
| --- | --- | --- |
| `pipeline/config.py` | **Produksi** (konfigurasi) | Tambah `DEFAULT_DATA_DIR`, `get_data_dir() -> Path`; `DATA_ROOT = str(get_data_dir())`. `get_firms_map_key()` tidak diubah. |
| `pipeline/galeri_hasil_dasbor.py` | **Produksi** (utilitas dasbor) | Ganti `D:/upwind_data/...` dengan `get_data_dir() / ...` (override `UPWIND_HASIL_DIR` tetap ada). |
| `pipeline/inferensi_hasil_dasbor.py` | **Produksi** (utilitas dasbor) | Ganti `UPWIND_DATA_ROOT` dengan `get_data_dir()`. |
| `scripts/segmentasi_audit/common.py` | Skrip audit | `DATA_ROOT = get_data_dir()`. |
| `scripts/segmentasi_s1/kerangka_dan_split.py` | Skrip S1 | `DATA_ROOT = get_data_dir()`. |
| `scripts/segmentasi_s1/iaa_s1.py` | Skrip S1 | Bawaan `--out` memakai `get_data_dir()`. |
| `scripts/segmentasi_s1/qc_anotasi_s1.py` | Skrip S1 | Bawaan `--out` memakai `get_data_dir()`. |
| `scripts/segmentasi_s1/unduh_dan_bangun_s1.py` | Skrip S1 | Bawaan `--out`/`--raw-tmp` memakai `get_data_dir()`; tambah helper lintas OS `_ruang_disk_gb()`. |
| `tools/uji_api/pantau_api.py` | Alat | `DEFAULT_PANTAU_OUT = get_data_dir() / "pantau_api"`. |
| `tools/uji_api/ringkas_pantau.py` | Alat | `DEFAULT_PANTAU_IN = get_data_dir() / "pantau_api"`. |
| `eval/analisis_e4.py`, `eval/analisis_fase1b.py`, `eval/evaluasi_c2.py`, `eval/histogram_kelas.py`, `eval/konsensus.py`, `eval/registrasi_label.py`, `eval/ringkasan_fase1_1b.py`, `eval/studi_kasus_hulu.py`, `eval/tabel_statistik_p3a.py`, `eval/uji_registrasi_png_patch.py` | Evaluasi | Ganti jalur `D:\upwind_data` tertanam dengan `get_data_dir()`. |
| `eval/test_analisis_e4.py`, `eval/test_analisis_fase1b.py`, `eval/test_analisis_rasterisasi.py`, `eval/test_galeri_hasil_dasbor.py`, `eval/test_inferensi_hasil_dasbor.py`, `eval/test_navigasi_ahi.py` | Tes | Ganti pembacaan `UPWIND_DATA_ROOT` dengan `get_data_dir()`. |

Catatan: `pipeline/jalankan_terkini.py`, `pipeline/kerawanan.py`, `pipeline/jalankan_kerawanan.py`, dan `pipeline/pembuat_dataset.py` **tidak disentuh** langsung.

### 2.3 Sisa Kemunculan yang Sengaja Dibiarkan (53 baris di 5 direktori target + `pilot/`/`reviu/`)
- **Docstring / komentar / teks bantuan CLI saja** (tidak memengaruhi jalur runtime): mis. `analisis_e4.py:5-10`, `histogram_kelas.py:30`, `ringkasan_fase1_1b.py:5-6`, `studi_kasus_hulu.py:6`, `buat_quicklook.py:267`, `kerangka_dan_split.py:6,21,585`, `qc_anotasi_s1.py:5`, `unduh_dan_bangun_s1.py:7`, `pantau_api.py:6`, dll.
- **Skrip historis Windows/SmokeViz:** `pipeline/bungkus_smokeviz.py:401,477,479` (`GetDiskFreeSpaceExW("D:\\")`), `eval/siapkan_purge.py:107,116` (teks print).
- **Fallback string tampilan/log:** `pipeline/inferensi_hasil_dasbor.py:502,567` (tidak diubah agar tidak mengubah snapshot teks yang mungkin diharapkan skrip lama).
- **Jalur di luar `D:\upwind_data`:** `eval/evaluasi_c2.py:26` (`D:\best_unet_smokeviz\best_unet_smokeviz`, bukan di bawah `UPWIND_DATA_DIR`).
- **Di luar 5 folder cakupan Langkah 3:** `pilot/` (`eval_eksternal_g2_kaggle.ipynb`, `s1_latih_kaggle_kerangka.ipynb`, `latih.py`, `plot_kurva.py`, `siapkan_paket_drive.py`, `statistik_domain.py`) dan `reviu/g1/` (`verifikasi_*.py`).

---

## 3. Status Pemindahan & Verifikasi (Langkah 4)

- **Status:** **BELUM dijalankan** (0 berkas dipindah, 0 berkas dihapus).
- **Alasan:** Aturan tugas mewajibkan pemindahan dijalankan **hanya setelah agent server melaporkan siap** beserta konfirmasi host/IP Tailscale. Laporan server lama di repo (`docs/laporan/laporan_server_2026-12-18.md`) mencatat `tarica@100.81.25.73` dengan `/dev/sdd` `934G` kosong pada `2026-12-18`, namun belum ada konfirmasi kesiapan untuk pemindahan data kali ini.
- **Alat di laptop1:** `ssh` (`C:\Windows\System32\OpenSSH\ssh.exe`), `scp` (`scp.exe`), `tar` (`tar.exe`), dan `tailscale` tersedia. **`rsync` TIDAK terpasang** (baik di PATH maupun Git Bash).
- **Alur siap-eksekusi setelah server siap** (gunakan `scripts/data_server/manifest_dan_verifikasi.py`):
  1. Urutan **(a) & (b) terbesar dahulu:** `D:\smokeviz_sampel` (6,21 GB) → `noaa-himawari8` (5,38 GB) → `D:\smokeviz_pack` (1,11 GB) → `noaa-himawari9` (1,01 GB) → `dataset_upwind_kaggle` / `dataset_p3a*` → `kerawanan_cache` (0,60 GB) → `terkini_raw` (0,38 GB) → `SmokeViz_UNet_2020.pth` (0,24 GB).
  2. Salin dengan `scp -r -p -l <kbit_s>` (batas bandwidth opsional, jadwal malam bila sedang anotasi aktif). Karena `rsync` absen, pemulihan koneksi terputus (*resume*) dapat dilakukan per subfolder atau dengan `tar` + verifikasi ulang manifest SHA-256.
  3. Bangun manifest di kedua sisi:
     ```powershell
     python scripts/data_server/manifest_dan_verifikasi.py buat --root D:\smokeviz_pack --out D:\upwind_data\laporan_lokal\pemindahan\src_smokeviz_pack.json
     ```
     (di server jalankan perintah yang sama dengan `python3` dan `--root /path/tujuan/smokeviz_pack`, lalu ambil manifest ke laptop1 dan jalankan `bandingkan --src ... --dst ...`).
  4. Kategori **(c)** (`anotasi_pilot`, `anotasi_gelombang2*`, `dataset_p3a_label_v1`, `dataset_g2_v3/label`, `laporan_lokal`, `pilot_hasil/checkpoints/*_final.pt`, `fase1b_hasil`, `D:\best_unet_smokeviz`) disalin sebagai **cadangan** ke `<server>/anotasi_cadangan` — **tidak dipindah**. Paket aktif `anotasi_uji_gel1` dan `anotasi_uji_gel1_anotator2` tetap di laptop1.
- **Daftar "aman dihapus dari D: setelah persetujuan pengguna":** **KOSONG (`0` berkas)** — belum ada salinan server yang terverifikasi checksum SHA-256.

---

## 4. Sinkronisasi Satu Arah Hasil Anotasi (Langkah 5)

Skrip: `scripts/data_server/sinkron_anotasi.py` (memakai `ssh`/`scp` sistem tanpa membaca/mencetak kunci; hanya ekstensi `.geojson` & `.csv`; satu arah ke `anotasi_cadangan`; **tidak pernah menghapus di tujuan**; verifikasi `sha256sum` per berkas pasca-salin).

- **Uji kering (`--dry-run`) terverifikasi lokal pada `D:\upwind_data\anotasi_uji_gel1`:** `26` berkas (`.geojson` + `.csv`, `7.467 B`), `hapus_di_tujuan: false`.
- **Contoh pemakaian setelah server siap:**
  ```powershell
  # 1) Pratinjau tanpa koneksi SSH
  python scripts/data_server/sinkron_anotasi.py --src D:\upwind_data\anotasi_uji_gel1 --dry-run

  # 2) Eksekusi satu arah (ganti <HOST_TAILSCALE> & <REMOTE_DIR> sesuai konfirmasi server)
  python scripts/data_server/sinkron_anotasi.py --src D:\upwind_data\anotasi_uji_gel1 --user tarica --host <HOST_TAILSCALE> --remote-dir /home/tarica/upwind_data/anotasi_cadangan/anotasi_uji_gel1
  ```

---

## 5. Catatan Unggah Dataset dari Server ke Kaggle (Langkah 6)

> Jangan menaruh token Kaggle di chat, repo, Changelog, maupun berkas skrip. Token **hanya** berada di server.

1. Pasang `kaggle` CLI di `.venv` server (laptop1 belum memiliki `kaggle` CLI): `pip install kaggle`.
2. Simpan kredensial API **hanya** di server pada `~/.kaggle/kaggle.json` dengan izin `chmod 600 ~/.kaggle/kaggle.json` (atau variabel lingkungan sementara di sesi shell server; jangan di-log).
3. Siapkan direktori staging berisi data + `dataset-metadata.json` (contoh `id`: `<username>/upwind-s1-dataset`, `licenses`: sesuaikan; untuk SmokeViz cantumkan atribusi CC BY 4.0). Pastikan tidak ada berkas `.env`, kunci, atau data pribadi.
4. Unggah sebagai dataset privat terlebih dahulu:
   ```bash
   kaggle datasets create -p /path/staging_dataset --dir-mode zip --private
   ```
5. Untuk pembaruan versi berikutnya:
   ```bash
   kaggle datasets version -p /path/staging_dataset -m "Deskripsi perubahan dan versi manifest" --dir-mode zip
   ```
6. Mengingat kuota resmi Kaggle yang telah diverifikasi pada S1/S1b (batas ukuran dataset 200 GB; `/kaggle/working` 20 GB), pecah dataset besar bila mendekati batas dan selalu sertakan `manifest.json` + checksum SHA-256. **Unggahan belum dijalankan.**

---

## 6. Hasil Pemeriksaan & Hash Terkunci

- `py_compile` pada seluruh 29 berkas baru/diubah: **lulus (`exit 0`)**.
- Impor mandiri `eval/ringkasan_fase1_1b.py`: **lulus**.
- `pytest` (total **`214`** tes, baseline `209`, `+5` tes baru di `eval/test_data_server.py`):
  - **Tanpa `UPWIND_DATA_DIR` (`eval/ pilot/ tools/`):** **`211 passed, 3 failed`** (`126,36 s`). Satu kegagalan nyata (`eval/test_pelajari_konsistensi.py` karena `pipeline/config.py::get_data_dir` belum tercantum di `docs/Pelajari.md`) telah **diperbaiki**. Dua kegagalan lain (`pilot/test_eval_eksternal_g2.py` & `pilot/test_fase1b.py`) adalah galat memori CPU PyTorch (`DefaultCPUAllocator: not enough memory`, imbas ruang kosong `C:` tinggal `0,25 GB`).
  - **Dengan `UPWIND_DATA_DIR=D:\upwind_data` (7 berkas tes terkait konfigurasi/data):** **`49 passed, 0 failed`** (`18,76 s`).
  - **Verifikasi ulang terpisah (`test_pelajari_konsistensi.py`, `test_eval_eksternal_g2.py`, `test_fase1b.py`):** `20 passed, 5 failed` (`20,84 s`); **`test_pelajari_konsistensi.py` lulus**, sementara 5 kegagalan pada `test_eval_eksternal_g2.py` dan `test_fase1b.py` seluruhnya galat alokasi memori (`DefaultCPUAllocator` / NumPy) pada laptop1 dengan `C:` kosong `0,25 GB`. Tidak ada regresi kode yang terdeteksi; `test_eval_eksternal_g2.py` & `test_fase1b.py` belum dapat dikonfirmasi lulus penuh di mesin ini hingga memori/ruang `C:` lega.
- **Hash SHA-256 berkas terkunci (identik sebelum & sesudah):**
  - `config/split_s1/uji_v1.json`: `aef42a02c357642ac4ac993edaeb851be9642e86308dce374e0cd564ee5258c7`
  - `config/split_s1/latih_val_v1.json`: `35592fa9129e07870c64c9fb15459a848529ed97b441fbaa4cebb6f8fa81f051`
  - `config/segmentasi_protokol.json`: `be7f0781728a2a57fc3a13f8cf9c22c68bf3ddcd8ce8692bff2545182efed7fc`
- **Jumlah berkas `D:\upwind_data` tidak berkurang:** `4.384` berkas sebelum `inventaris_sebelum.json` → `4.385` berkas sesudah (di luar `.git`; selisih `+1` adalah berkas `inventaris_sebelum.json` itu sendiri).

---

## 7. Penyimpangan & Pertanyaan Terbuka

### Penyimpangan
1. Pemindahan data ke server (Langkah 4) **belum dijalankan** karena belum ada konfirmasi kesiapan terbaru dari agent server maupun host/IP dan folder tujuan dari pengguna.
2. `rsync` tidak tersedia di laptop1 (Windows/Git Bash); skrip menggunakan `ssh` + `scp` (dengan opsi batas bandwidth `-l`) dan verifikasi manifest SHA-256 penuh di kedua sisi.
3. Ruang kosong **`C:` kritis (`0,25 GB`)** pada `2026-12-26`; eksekusi `pytest` diarahkan dengan `--basetemp=D:\TEMP\...` agar tidak memenuhi `C:`.
4. `D:\upwind_data\.git\` (`5,42 GB`) dan `D:\upwind_proj\` (`5,32 GB`) tidak dibaca isinya demi keamanan dan dicatat sebagai anomali untuk keputusan pengguna.
5. `pilot/` dan `reviu/g1/` di luar daftar direktori Langkah 3 belum diubah; beberapa teks docstring/print lama dan `DEFAULT_CKPT_PATH` (`D:\best_unet_smokeviz\best_unet_smokeviz`) tetap dibiarkan.

### Pertanyaan Terbuka untuk Pengguna
1. Konfirmasi kesiapan agent server, host/IP Tailscale terkini (apakah masih `100.81.25.73` sesuai `laporan_server_2026-12-18.md`), port SSH, dan direktori akar tujuan di server (mis. `/home/tarica/upwind_data` atau partisi `/dev/sdd`).
2. Apakah `D:\upwind_data\.git` (`5,42 GB`) dan klon lama `D:\upwind_proj` (`5,32 GB`) boleh diaudit/dibersihkan secara terpisah untuk melegakan `D:`?
3. Apakah `pilot_hasil/checkpoints/*_latest.pt` (`3,61 GB`, berisi state optimizer) perlu dicadangkan permanen atau cukup `*_final.pt` (`1,21 GB`) setelah diverifikasi di server?
4. Apakah `C:` (`0,25 GB` kosong) perlu dibersihkan segera sebelum menjalankan pekerjaan lokal lain?
