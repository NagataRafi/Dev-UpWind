# Lingkungan Laptop-1 (Data & Preprocessing)

> [!IMPORTANT]
> **Status Verifikasi:**
> Lingkungan di bawah dicatat langsung dari sistem lokal Laptop-1 pada 30 Oktober 2026.
> Seluruh paket dilabeli: **"belum diuji di Colab atau laptop-2"**.
> Tidak ada paket tambahan yang dipasang selama audit atau pengerjaan tugas.

---

## 1. Spesifikasi Bahasa Pemrograman dan Sistem

- **Sistem Operasi:** Windows (x86_64)
- **Versi Python:** `Python 3.14.7`
  - Path Eksekusi: `C:\Users\ADMIN\AppData\Local\Programs\Python\Python314\python.exe`
- **Manajer Paket:** `pip 26.2.1`

---

## 2. Catatan Kritis PyTorch (Build CPU-Only)

PyTorch yang terpasang pada lingkungan Laptop-1 adalah build **CPU-only**:
- **Versi Terpasang:** `torch 2.13.0+cpu`
- **Ketersediaan CUDA / GPU:** `False` (tidak memiliki dukungan akselerasi GPU NVIDIA / CUDA).

### Cara Memverifikasi Status Akselerasi GPU:
Jalankan perintah satu-baris berikut di terminal:
```powershell
python -c "import torch; print('Versi:', torch.__version__); print('CUDA Tersedia:', torch.cuda.is_available()); print('Jumlah Perangkat:', torch.cuda.device_count() if torch.cuda.is_available() else 0)"
```
Keluaran di Laptop-1:
```text
Versi: 2.13.0+cpu
CUDA Tersedia: False
Jumlah Perangkat: 0
```

### Implikasi Terhadap Fase Pelatihan Model (P3c):
Karena PyTorch di Laptop-1 hanya berjalan di CPU tanpa CUDA, melatih arsitektur jaringan konvolusional (seperti U-Net 15-kanal) di Laptop-1 akan sangat lambat dan tidak realistis secara komputasi. Oleh karena itu:
- Laptop-1 difokuskan khusus untuk ekstraksi data mentah, kalibrasi fisik, penyiapan dataset, dan verifikasi geospasial.
- Pelatihan model sesungguhnya (Fase P3c, pasca-Gerbang G3) wajib dialihkan ke Laptop-2 (bila memiliki build PyTorch CUDA GPU) atau Google Colab GPU (T4/A100).

---

## 3. Paket Python Pihak Ketiga yang Terpasang di Lingkungan Sistem

Daftar paket utama terkait pengolahan data dan citra di Laptop-1:

| Nama Paket | Versi Terpasang | Peran dalam Proyek | Status Impor Skrip Repo |
| :--- | :---: | :--- | :---: |
| **numpy** | `2.5.2` | Operasi larik numerik, kalibrasi HSD, perakitan mosaik | **Diimpor aktif** |
| **pillow** | `13.0.0` | Resampling spasial (Bilinear/Box), komposit PNG | **Diimpor aktif** (`PIL`) |
| **python-dotenv** | `1.2.3` | Pembacaan variabel lingkungan dari berkas `.env` | **Diimpor aktif** (`dotenv`) |
| **torch** | `2.13.0+cpu` | Kerangka kerja deep learning (build CPU) | Belum diimpor skrip aktif |
| **matplotlib** | `3.11.1` | Visualisasi laporan audit dan perenderan cuplikan | Skrip laporan / ad-hoc |
| **scipy** | `1.18.1` | Perhitungan ilmiah lanjutan | Belum diimpor skrip aktif |
| **rasterio** | *Tidak terpasang* | Pengolahan GeoTIFF/raster geospasial | - |
| **tifffile** | *Tidak terpasang* | Pembacaan TIFF multi-dimensi | - |

---

## 4. Hasil Pemindaian Impor Skrip Repositori

Pemindaian pohon sintaksis abstrak (AST) terhadap seluruh berkas `.py` di repositori (folder `pipeline/` dan `eval/`) menemukan hanya 3 pustaka pihak ketiga yang benar-benar diimpor:
1. `numpy` (diimpor di `pipeline/pembuat_dataset.py`, `eval/metrik.py`, dll.)
2. `pillow` (diimpor sebagai `PIL.Image` di `pipeline/pembuat_dataset.py`, `render_adegan.py`, dll.)
3. `python-dotenv` (diimpor sebagai `dotenv.dotenv_values` di `pipeline/config.py`)

Seluruh paket ini telah dikunci pada berkas `requirements.txt` di akar repositori.
