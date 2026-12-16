# Panduan Eksekusi Satu-Kali Data Terkini (`pipeline/jalankan_terkini.py`)

> [!WARNING]
> **Status Eksperimental:** Keluaran skrip ini memakai **topeng asap baseline Otsu B01 yang belum tervalidasi** dan peringkat titik panas hulu **eksperimental tanpa kebenaran dasar (*ground truth*)**. Pada adegan berawan tanpa asap (`kalteng_2019-10-18`), Otsu B01 terukur menandai **27,71%** piksel sebagai positif palsu (`26–30%` kisaran bersama model awal). Skrip ini **bukan sistem peringatan operasional** dan **bukan atribusi kausal** kebakaran.

---

## 1. Tujuan dan Ruang Lingkup

`pipeline/jalankan_terkini.py` menjalankan alur ujung-ke-ujung **satu kali per perintah** (*one-shot*, tanpa *daemon* maupun *cron* bawaan di dalam kode) untuk kondisi terbaru:

1. Mencari slot waktu Himawari-9 Full Disk (`AHI-L1b-FLDK`) terbaru yang memiliki kelengkapan band `B01`, `B02`, `B03` dan segmen wilayah (`S05`, `S06`) di bucket publik AWS S3 `noaa-himawari9`.
2. Mengunduh segmen HSD memakai `pipeline/pipeline_h9.py`, mengkalibrasi albedo fisik, menyusun statistik komposit RGB, dan merectifikasi ke grid proyek `0,01°` lewat `pipeline/navigasi_ahi.py`.
3. Menghitung topeng asap sementara menggunakan `eval/histogram_kelas.py::hitung_ambang_otsu` pada kanal `B01` beserta sentroid dan titik tepi hulu asap.
4. Mengunduh titik panas 24 jam terakhir dari NASA FIRMS (`VIIRS_NOAA20_NRT` dan `VIIRS_NOAA21_NRT`) apabila `FIRMS_MAP_KEY` tersedia di variabel lingkungan, serta angin 10 m terkini dari Open-Meteo Forecast API (`/v1/forecast`).
5. Menghitung peringkat kandidat hulu lewat `pipeline/smoke_to_source.py` (parameter terkunci) dan menyimpan berkas statis ke `web/public/hulu/terkini.json` (di-`.gitignore`, tidak pernah di-*commit* ke Git) untuk ditampilkan oleh dasbor pada `?mode=hulu&sumber=terkini`.

---

## 2. Pengaturan `FIRMS_MAP_KEY` (Tanpa Commit Rahasia)

Kunci API NASA FIRMS hanya dibaca saat runtime lewat variabel lingkungan `FIRMS_MAP_KEY` (atau berkas `.env` lokal yang di-`.gitignore`). **Jangan pernah menuliskan nilai kunci ke repositori, log, atau JSON keluaran.**

- **PowerShell (Windows, sesi lokal):**
  ```powershell
  $env:FIRMS_MAP_KEY = "ISI_KUNCI_FIRMS_ANDA"
  python -m pipeline.jalankan_terkini --wilayah kalteng
  ```
- **Bash (Linux / server rumah):**
  ```bash
  export FIRMS_MAP_KEY="ISI_KUNCI_FIRMS_ANDA"
  python -m pipeline.jalankan_terkini --wilayah kalteng
  ```

Jika `FIRMS_MAP_KEY` tidak diatur, skrip **tidak berhenti secara paksa**: Himawari-9, Otsu B01, dan Open-Meteo tetap dijalankan, sedangkan komponen `firms` ditandai `tanpa_kunci`, daftar `hotspots` dan `ranked_sources` dikosongkan, dan status JSON keluaran disetel ke `"data tidak lengkap"`.

---

## 3. Cara Menjalankan Secara Manual

Jalankan dari akar repositori:

```bash
python -m pipeline.jalankan_terkini --wilayah kalteng --out web/public/hulu/terkini.json
```

Argumen opsional:
- `--wilayah`: `kalteng` (bawaan) atau `riau`.
- `--out`: jalur keluaran JSON (bawaan `web/public/hulu/terkini.json`).
- `--raw-dir`: direktori penyimpanan sementara segmen HSD `.DAT.bz2` (bawaan di bawah `DATA_ROOT/terkini_raw`, luar Git).

Setelah selesai, jalankan dasbor web (`cd web && npm run dev`) lalu buka tautan `?mode=hulu&sumber=terkini` atau klik tombol **Terkini (Eksperimental)** pada bilah kontrol Mode Hulu. Jika `terkini.json` belum ada, dasbor menampilkan pesan **Data terkini belum dihasilkan**.

---

## 4. Contoh Jadwal di Server Rumah (Dokumentasi Saja, Tidak Aktif Bawaan)

Apabila pemilik atau peneliti ingin memperbarui JSON secara berkala pada server Linux lokal (misalnya setiap 30 menit pada jam siang Kalimantan/Sumatra), tambahkan entri *cron* berikut di mesin server Anda sendiri (`crontab -e`):

```cron
# Contoh crontab untuk memperbarui web/public/hulu/terkini.json setiap 30 menit (tidak aktif di repo)
*/30 * * * * cd /path/ke/Dev-UpWind && /usr/bin/env bash -c 'set -a && source /path/ke/.env && set +a && /path/ke/venv/bin/python -m pipeline.jalankan_terkini --wilayah kalteng >> /var/log/upwind_terkini.log 2>&1'
```

> [!NOTE]
> Repositori ini tidak mengaktifkan jadwal atau layanan latar belakang otomatis apa pun. Aturan penyamaran kunci pada `pipeline/jalankan_terkini.py` mencegah `FIRMS_MAP_KEY` tercetak di log atau JSON, namun tetap jaga izin berkas `.env` (`chmod 600`) di server Anda.

---

## 5. Rujukan Lintas Dokumen

- Daftar API resmi, batas laju, dan lisensi: [`docs/DAFTAR_API.md`](DAFTAR_API.md)
- Desain dan parameter terkunci hulu asap: [`docs/DESAIN_TITIK_PANAS_HULU.md`](DESAIN_TITIK_PANAS_HULU.md)
- Keterbatasan metode Otsu dan validasi: [`docs/laporan/2026-12-12_dataset-g2-v3.md`](laporan/2026-12-12_dataset-g2-v3.md), [`docs/laporan/2026-12-15_hasil-eksternal-g2.md`](laporan/2026-12-15_hasil-eksternal-g2.md)
