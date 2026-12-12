# Upwind — Pemantau Asap Karhutla & Titik Panas Hulu Asap

> **English Summary:** **Upwind** is an early-stage **research prototype** for monitoring peatland wildfire smoke in **Riau** and **Central Kalimantan (Kalteng)**, Indonesia, using geostationary **Himawari-8/9 AHI** imagery, **NASA FIRMS** active-fire hotspots, and **Open-Meteo** 10 m wind vectors to rank potential upwind smoke sources (*Smoke-to-Source*). **Status:** 3 labeled Central Kalimantan scenes (18 patches, `256x256`) only; current U-Net models have **not** outperformed the deterministic Otsu baseline across all folds, and zero-shot transfer from SmokeViz-pretrained models failed to generalize cleanly across sensors. **Not for operational use.**

---

## Status Proyek (Jujur & Terukur)

Upwind saat ini berstatus **prototipe riset** (bukan sistem operasional):

- **Data berlabel terbatas:** Evaluasi baru mencakup **3 adegan Kalimantan Tengah** (`asap_2019-09-05`, `asap_2019-09-14`, `terkini_2026-10-23`), total **18 *patch* `256x256`** dengan validasi silang *leave-one-event-out* (LOEO) 3 lipatan dan 3 *seed*.
- **Belum mengalahkan *baseline* Otsu di semua lipatan:** Pada eksperimen pilot 20 langkah gradien ([`docs/laporan/2026-11-22_ringkasan-fase1-1b.md`](docs/laporan/2026-11-22_ringkasan-fase1-1b.md)), baik pelatihan dari nol (*Skenario A*) maupun pralatih SmokeViz + *fine-tuning* (*Skenario B*) masih berada di bawah *baseline* Otsu pada Lipatan 0 dan Lipatan 2; *Skenario B* hanya melampaui Otsu pada Lipatan 1.
- **Transfer *zero-shot* lintas sensor gagal:** Evaluasi *zero-shot* model pralatih SmokeViz (GOES-16 ABI AS) ke citra Himawari pada *Skenario C* maupun *Skenario C2* (U-Net EfficientNet-B4 4-kelas, [`docs/laporan/2026-12-11_c2-model-rekan.md`](docs/laporan/2026-12-11_c2-model-rekan.md)) tidak mentransfer dengan baik (*C2* mengalami *over-prediction* berat dengan rata-rata IoU (i) `0,1876` / (ii) `0,2424`, di bawah Otsu pada ketiga adegan).
- **Tanpa klaim operasional:** Seluruh keluaran model dan dasbor berstatus perkiraan riset untuk kajian akademik.

---

## Arsitektur Ringkas

Mengikuti pemisahan lapisan pada [`ARSITEKTUR.md`](ARSITEKTUR.md) dan [`docs/BAHAN_PAPER_ARSITEKTUR.md`](docs/BAHAN_PAPER_ARSITEKTUR.md):

1. **Lapisan Data & Citra (`pipeline/`):** Pengunduhan dan praolah data satelit **Himawari-8/9 AHI** (AWS Open Data, proyeksi CGMS/JMA di `pipeline/navigasi_ahi.py`), titik panas **NASA FIRMS** (VIIRS NOAA-20/NOAA-21 NRT), serta rancangan modul hulu asap berbasis vektor angin 10 m **Open-Meteo**.
2. **Lapisan Model & Evaluasi (`pilot/`, `eval/`):** Segmentasi asap menggunakan `smp.Unet` (encoder ResNet18, fungsi rugi BCE + Dice) serta skrip evaluasi mozaik `460x640` untuk Skenario (i) (*ragu = bukan asap*) dan Skenario (ii) (*ragu diabaikan*).
3. **Lapisan Antarmuka (`web/`):** Dasbor relawan berbasis React, Vite, Tailwind CSS, dan Leaflet (`OpenStreetMap`), lengkap dengan penanda eksplisit data tiruan (`is_mock`) apabila menampilkan data simulasi.
4. **Pemantauan API (`tools/uji_api/`):** Utilitas pemeriksaan kesehatan, skema, dan kesegaran data API eksternal (`uji_api.py`, `pantau_api.py`, `ringkas_pantau.py`).

---

## Struktur Folder

| Jalur | Peran |
| :--- | :--- |
| `pipeline/` | Pengambilan data Himawari-8/9 & FIRMS, georektifikasi (`navigasi_ahi.py`), pembuat komposit & dataset |
| `pilot/` | Model U-Net (`model.py`), dataset & skrip latih pilot (`latih.py`), plot kurva belajar (`plot_kurva.py`), tabel arsitektur (`cetak_tabel_unet.py`) |
| `eval/` | Metrik segmentasi, evaluasi mozaik LOEO, skrip evaluasi *zero-shot* (`evaluasi_c2.py`), dan rangkaian uji unit |
| `web/` | Aplikasi dasbor web (React + TypeScript + Vite + Leaflet) |
| `tools/` | Utilitas uji dan pemantauan API (`tools/uji_api/`) |
| `docs/` | Dokumentasi teknis, buku pegangan [`docs/Pelajari.md`](docs/Pelajari.md), protokol, dan laporan hasil |
| `third_party/` | Salinan lisensi komponen pihak ketiga (mis. Apache-2.0 `satpy`) |
| `mock/` | Data tiruan untuk pengembangan antarmuka |

---

## Cara Menjalankan (Perintah Terverifikasi)

### 1. Menjalankan Rangkaian Pengujian Python
```bash
python -m pytest eval/ pilot/ tools/ -q
```

### 2. Mencetak Ringkasan Tensor & Parameter U-Net
```bash
python -m pilot.cetak_tabel_unet
```

### 3. Menguji Kesehatan API Publik (Himawari S3 & Open-Meteo)
Untuk ikut menguji NASA FIRMS, atur variabel lingkungan `FIRMS_MAP_KEY` terlebih dahulu di sesi terminal (jangan simpan di berkas git).
```bash
python tools/uji_api/uji_api.py --semua --lewati dasbor
```

### 4. Menjalankan Dasbor Web (`web/`)
Perintah skrip berikut tersedia di `web/package.json`:
```bash
cd web
npm install
npm run dev
```
Untuk membangun berkas produksi: `npm run build` *(kompilasi produksi belum dijalankan ulang pada tugas dokumentasi ini — hanya diverifikasi dari `web/package.json`)*.

### 5. Pelatihan Pilot (`pilot/latih.py`)
Alur pelatihan penuh memerlukan dataset `.npz` lokal atau Colab/Kaggle (tidak disertakan di repositori) — lihat panduan di [`docs/KURVA_BELAJAR.md`](docs/KURVA_BELAJAR.md) dan [`docs/PANDUAN_PILOT_COLAB.md`](docs/PANDUAN_PILOT_COLAB.md) *(eksekusi pelatihan penuh belum diverifikasi ulang pada tugas ini)*.

---

## Dokumentasi, Data, dan Lisensi

- **Panduan Teknis Lengkap:** [`docs/Pelajari.md`](docs/Pelajari.md)
- **Pemberitahuan Data & Ketentuan Eksternal:** [`DATA_NOTICE.md`](DATA_NOTICE.md)
- **Atribusi & Lisensi Pihak Ketiga:** [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md)
- **Panduan Kontribusi:** [`CONTRIBUTING.md`](CONTRIBUTING.md)
- **Lisensi Kode & Dokumentasi:** [`LICENSE`](LICENSE) (MIT License)

---

## Tim Peneliti

- Muhammad Rafi Nagata Afendi
- Ferdilan Ramadhani

---

## Ucapan Terima Kasih & Sitasi SmokeViz

Terima kasih kepada para penulis dataset **SmokeViz** yang telah memberikan izin tertulis penggunaan dataset untuk riset akademik nonkomersial pada proyek ini ([`docs/IZIN_SMOKEVIZ.md`](docs/IZIN_SMOKEVIZ.md)). Repositori ini **tidak** mendistribusikan dataset asli SmokeViz maupun bobot pihak ketiga; pengguna yang membutuhkan dataset asli wajib mengunduhnya langsung dari sumber resmi (<https://noaa-gsl-experimental-pds.s3.amazonaws.com/index.html#SmokeViz/>).

Sitasi resmi SmokeViz:
> Rey Koki, Michael McCabe, Dhruv Kedar, Josh Myers-Dean, Annabel Wade, Jebb Stewart, Christina Kumler-Bonfanti, Jed Brown (2025). *SmokeViz: A Large-Scale Satellite Dataset for Wildfire Smoke Detection and Segmentation*. NeurIPS 2025. <https://neurips.cc/virtual/2025/poster/121682> (DOI: `[Belum Diverifikasi]`).
