# Panduan Eksekusi Satu-Kali Data Terkini (`pipeline/jalankan_terkini.py`)

> [!WARNING]
> **Status Eksperimental:** Keluaran skrip ini memakai **topeng asap baseline Otsu B01 yang belum tervalidasi** dan peringkat titik panas hulu **eksperimental tanpa kebenaran dasar (*ground truth*)**. Pada adegan berawan tanpa asap (`kalteng_2019-10-18`), Otsu B01 terukur menandai **27,71%** piksel sebagai positif palsu (`26–30%` kisaran bersama model awal). Skrip ini **bukan sistem peringatan operasional** dan **bukan atribusi kausal** kebakaran.

---

## 1. Tujuan dan Ruang Lingkup

`pipeline/jalankan_terkini.py` menjalankan alur ujung-ke-ujung **satu kali per perintah** (*one-shot*, tanpa *daemon* maupun *cron* bawaan di dalam kode) untuk kondisi terbaru:

1. Mencari slot waktu Himawari-9 Full Disk (`AHI-L1b-FLDK`) terbaru yang memiliki kelengkapan band `B01`, `B02`, `B03` dan segmen wilayah (`S05`, `S06`) di bucket publik AWS S3 `noaa-himawari9`.
2. Mengunduh segmen HSD memakai `pipeline/pipeline_h9.py`, mengkalibrasi albedo fisik, menyusun statistik komposit RGB, dan merectifikasi ke grid proyek `0,01°` lewat `pipeline/navigasi_ahi.py`.
3. Menghitung topeng asap sementara menggunakan `eval/histogram_kelas.py::hitung_ambang_otsu` pada kanal `B01` beserta sentroid dan titik tepi hulu asap.
4. Mengunduh titik panas **NASA FIRMS** (`VIIRS_NOAA20_NRT` dan `VIIRS_NOAA21_NRT`) dengan `days=2` mulai tanggal UTC kemarin agar mencakup hari ini dan kemarin (UTC), lalu menyaringnya ke **24 jam terakhir** dari waktu proses berdasarkan `acq_date` + `acq_time` (UTC) melalui `saring_hotspot_24_jam` apabila `FIRMS_MAP_KEY` tersedia di variabel lingkungan, serta angin 10 m terkini dari Open-Meteo Forecast API (`/v1/forecast`). **Catatan batas spasial kotak FIRMS vs domain topeng Himawari:** kotak kueri FIRMS (`pipeline/unduh_hotspot_firms.py::BBOX_AREAS`: Riau `100,0–104,0 BT`, `-1,1–2,5 LU`; Kalteng `111,0–116,0 BT`, `-3,5–0,8 LU`) lebih kecil daripada domain topeng Himawari (`pipeline/pembuat_dataset.py::KOTAK_GRID`: Riau `97,5–106,5 BT`, `-2,6–2,4 LU`; Kalteng `109,8–116,2 BT`, `-4,8` s.d. `-0,2 LU`), sehingga bagian barat/timur/selatan topeng yang berada di luar kotak FIRMS tidak memiliki titik panas masukan pada kueri kotak wilayah.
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

## 2a. Kebutuhan Paket Python (`requirements-terkini.txt`)

Untuk menjalankan [`pipeline/jalankan_terkini.py`](../pipeline/jalankan_terkini.py) pada server produksi tanpa memasang paket pelatihan model, pasang [`requirements-terkini.txt`](../requirements-terkini.txt) (`pip install -r requirements-terkini.txt`), yang disusun dari penelusuran impor aktual jalur terkini pada Python `3.14`:
- `numpy`, `pillow`, `python-dotenv`, `requests`, serta `scipy` dan `matplotlib` (keduanya diimpor pada tingkat atas `eval/histogram_kelas.py` saat `jalankan_terkini.py` mengimpor `hitung_ambang_otsu`).
- **`torch` tidak dibutuhkan** untuk menjalankan `pipeline/jalankan_terkini.py` (`torch` hanya diperlukan untuk modul model `pilot/`, `pipeline/inferensi_hasil_dasbor.py`, dan eksekusi penuh rangkaian `pytest` pada `pilot/` serta `eval/`).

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

Setelah selesai, jalankan dasbor web (`cd web && npm run dev`) lalu buka tab **Hulu Asap Terkini (eksperimental)** (atau tautan `?mode=hulu&sumber=terkini`). Tanpa parameter `?mode=`, dasbor memilih rute awal menurut ketersediaan indeks: **Hulu Asap Terkini** (memeriksa `terkini.json`, `terkini_kalteng.json`, `terkini_riau.json`) → **Hulu Asap Studi Kasus G2** → **Hasil Model** → **Rancangan Operasional**. Catatan: pada instalasi statis atau produksi yang hanya menyajikan berkas hasil *build* (`web/dist/`) tanpa me-*mount* `/hasil-model/` maupun `/data/`, tab **Hasil Model** dan **Rancangan Operasional (data contoh)** otomatis dinonaktifkan (abu-abu dengan *tooltip* `"Data tidak tersedia pada instalasi ini"`); perilaku ini wajar dan disengaja.

---

## 4. Contoh Jadwal di Server (Dokumentasi Saja, Tidak Aktif Bawaan)

Apabila pemilik atau peneliti ingin memperbarui JSON secara berkala pada server Linux/WSL lokal (misalnya setiap `30` atau `60` menit tanpa mengaktifkannya di repositori ini), jalankan melalui skrip pembungkus/cron yang menulis keluaran atomik lalu menyalinnya ke `web/public/hulu/terkini.json`, membaca `FIRMS_MAP_KEY` hanya dari variabel lingkungan (atau berkas rahasia lokal berizin ketat), dan menjaga log tetap bersih dari kunci API:

```cron
# Contoh crontab setiap 30 menit untuk wilayah riau (TIDAK AKTIF di repositori)
*/30 * * * * /usr/bin/env bash -c 'set -a && source /path/ke/.env && set +a && cd /path/ke/Dev-UpWind && /path/ke/venv/bin/python -m pipeline.jalankan_terkini --wilayah riau --out /tmp/upwind_terkini.json >> /var/log/upwind_terkini.log 2>&1 && cp /tmp/upwind_terkini.json /path/ke/Dev-UpWind/web/public/hulu/terkini.json'

# Contoh crontab setiap 60 menit untuk wilayah kalteng (TIDAK AKTIF di repositori)
0 * * * * /usr/bin/env bash -c 'set -a && source /path/ke/.env && set +a && cd /path/ke/Dev-UpWind && /path/ke/venv/bin/python -m pipeline.jalankan_terkini --wilayah kalteng --out /tmp/upwind_terkini.json >> /var/log/upwind_terkini.log 2>&1 && cp /tmp/upwind_terkini.json /path/ke/Dev-UpWind/web/public/hulu/terkini.json'
```

> [!NOTE]
> Repositori ini **tidak** mengaktifkan jadwal atau layanan latar belakang otomatis apa pun. Aturan penyamaran kunci pada `pipeline/jalankan_terkini.py` dan `pipeline/unduh_hotspot_firms.py` mencegah `FIRMS_MAP_KEY` tercetak ke log ataupun JSON, namun tetap lindungi berkas `.env` dengan izin `chmod 600` di server Anda dan pastikan `web/public/hulu/terkini.json` tetap di-`.gitignore`.

---

## 5. Rujukan Lintas Dokumen

- Daftar API resmi, batas laju, dan lisensi: [`docs/DAFTAR_API.md`](DAFTAR_API.md)
- Desain dan parameter terkunci hulu asap: [`docs/DESAIN_TITIK_PANAS_HULU.md`](DESAIN_TITIK_PANAS_HULU.md)
- Keterbatasan metode Otsu dan validasi: [`docs/laporan/2026-12-12_dataset-g2-v3.md`](laporan/2026-12-12_dataset-g2-v3.md), [`docs/laporan/2026-12-15_hasil-eksternal-g2.md`](laporan/2026-12-15_hasil-eksternal-g2.md)
