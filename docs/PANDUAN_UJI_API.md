# Panduan Uji dan Pemantauan API Upwind (`PANDUAN_UJI_API.md`)

Panduan ini menjelaskan cara menjalankan uji kesehatan satu kali (`uji_api.py`), pemantauan berkala 24–48 jam (`pantau_api.py`), dan pembuatan ringkasan evaluasi tempo pembaruan (`ringkas_pantau.py`).

---

## 1. Mengatur Variabel Lingkungan Tanpa Menyimpannya ke Git

Kunci API (seperti `FIRMS_MAP_KEY` untuk NASA FIRMS) **tidak boleh** dimasukkan ke `api.json`, kode sumber, log, atau repositori git. Atur hanya di sesi PowerShell sebelum menjalankan skrip:

```powershell
# Hanya berlaku pada sesi PowerShell saat ini (tidak tersimpan ke git)
$env:FIRMS_MAP_KEY = "MASUKKAN_KUNCI_FIRMS_ANDA"
```

Jika `FIRMS_MAP_KEY` tidak disetel, `uji_api.py` dan `pantau_api.py` akan menandai API FIRMS sebagai `DILEWATI (dilewati: tanpa kunci)` tanpa menggagalkan API publik lain.

---

## 2. Uji Kesehatan Satu Kali (`tools/uji_api/uji_api.py`)

```powershell
# Uji seluruh API yang terdaftar di tools/uji_api/api.json
python -m tools.uji_api.uji_api --semua

# Uji seluruh API kecuali dasbor lokal (berguna bila dev server Vite tidak dijalankan atau port 3000 diblokir proxy)
python -m tools.uji_api.uji_api --semua --lewati dasbor

# Uji API tertentu saja
python -m tools.uji_api.uji_api --api firms_noaa20 --api open_meteo --api himawari_s3

# Keluaran format JSON
python -m tools.uji_api.uji_api --semua --json
```

Kode keluar (*exit code*): `0` bila seluruh API yang diuji berstatus `PASS` atau `DILEWATI` (termasuk `dasbor_lokal` saat `ConnectionError` -> `DILEWATI: dasbor tidak aktif`), dan `1` bila ada API yang berstatus `FAIL` (mis. `HTTP 403` dari proxy/pembatasan host pada port `3000`).

---

## 3. Pemantauan Berkala 24–48 Jam (`tools/uji_api/pantau_api.py`)

Setiap panggilan menulis satu baris JSON ke `D:\upwind_data\pantau_api\<api>_<tanggal>.jsonl` (di luar git). Tekan `Ctrl+C` kapan saja untuk berhenti dengan aman dan mencetak ringkasan sesi.

```powershell
# Pemantauan 24 jam (seluruh API eksternal, tanpa dasbor lokal)
python -m tools.uji_api.pantau_api --jam 24 --api firms_noaa20,open_meteo,himawari_s3

# Pemantauan 48 jam dengan folder keluaran khusus
python -m tools.uji_api.pantau_api --jam 48 --out D:\upwind_data\pantau_api

# Satu putaran cepat (untuk verifikasi awal)
python -m tools.uji_api.pantau_api --sekali --api open_meteo,himawari_s3
```

---

## 4. Meringkas Hasil & Membaca Tabel (`tools/uji_api/ringkas_pantau.py`)

```powershell
python -m tools.uji_api.ringkas_pantau
```

Skrip ini membaca seluruh `*.jsonl` di `D:\upwind_data\pantau_api` dan menulis laporan ke `docs/laporan/<YYYY-MM-DD>_ringkasan-pantau-api.md`.

Cara membaca kolom tabel ringkasan:
- **Sukses (%):** Persentase panggilan berstatus `PASS` (HTTP 200 + skema valid).
- **Latensi Median / p95 (ms):** Waktu respons HTTP dari klien ke server API.
- **Tempo Terukur Min / Med / Maks (menit):** Selisih waktu antar stempel data terbaru yang **berbeda** secara berurutan (stempel yang sama berulang kali tidak dihitung sebagai pembaruan baru), lalu dibandingkan langsung dengan kolom **Klaim Tempo Resmi**.
- **Kelambatan Med / p95 (menit):** Selisih `(waktu panggilan UTC - stempel data terbaru)` yang menggambarkan umur data (*data lag*) saat diterima klien.

---

## 5. Peringatan Batas Laju (*Rate Limit*)

- **NASA FIRMS:** Batas resmi **5.000 transaksi per 10 menit** per `MAP_KEY`. Interval bawaan `15 menit` (`~96` panggilan/hari) sangat aman.
- **Open-Meteo (*Free Tier*):** Batas resmi **10.000 panggilan/hari**, **5.000/jam**, **600/menit** (non-komersial, wajib atribusi CC BY 4.0). Interval bawaan `15 menit` (`~96` panggilan/hari).
- **AWS S3 Himawari:** Listing XML `max-keys=1000` dengan interval bawaan `5 menit` (`~288` panggilan/hari). Jangan menurunkan interval secara agresif agar tetap sopan terhadap layanan publik.
