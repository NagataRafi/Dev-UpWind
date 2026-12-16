# Upwind — Pemantau Asap Karhutla & Titik Panas Hulu Asap

> **English Summary:** **Upwind** is an early-stage **research prototype** for monitoring peatland wildfire smoke in **Riau** and **Central Kalimantan (Kalteng)**, Indonesia, using geostationary **Himawari-8/9 AHI** imagery, **NASA FIRMS** active-fire hotspots, and **Open-Meteo** 10 m wind vectors to rank potential upwind smoke sources (*Smoke-to-Source*). **Status:** Evaluated only on 3 Wave-1 LOEO scenes and 3 Wave-2 external scenes (`dataset_g2_v3`, 2 positive + 1 cloud-only negative in Central Kalimantan; Riau excluded). Across Wave-1 LOEO and Wave-2 external evaluation, all tested methods (deterministic Otsu, zero-shot SmokeViz-pretrained C2, and scratch U-Net A) remain limited (Wave-2 mean IoU ≤ 0.12 with 20–30% false positives on the smoke-free cloud scene; no method ranking can be claimed). **Not for operational use.**

---

## Status dan Hasil (Jujur & Terukur)

Upwind saat ini berstatus **prototipe riset** (bukan sistem operasional):

- **Data berlabel terbatas (hanya Kalimantan Tengah):** Eksperimen baru mencakup **3 adegan Gelombang 1** (`18` *patch* `256x256`, LOEO 3 lipatan × 3 *seed*) dan **3 adegan evaluasi eksternal Gelombang 2** (`dataset_g2_v3`: `2` adegan positif + `1` adegan awan negatif, `18` *patch* `256x256`); adegan Riau dikecualikan sehingga **belum ada validasi wilayah Riau**.
- **Evaluasi LOEO Gelombang 1 ([`docs/laporan/2026-11-22_ringkasan-fase1-1b.md`](docs/laporan/2026-11-22_ringkasan-fase1-1b.md)):** Pada pilot 20 langkah gradien, pelatihan dari nol (*Skenario A*) maupun pralatih SmokeViz + *fine-tuning* (*Skenario B*) masih di bawah *baseline* Otsu pada Lipatan 0 dan Lipatan 2 (*Skenario B* hanya melampaui Otsu pada Lipatan 1), sedangkan *zero-shot* (*Skenario C* dan *Skenario C2*, [`docs/laporan/2026-12-11_c2-model-rekan.md`](docs/laporan/2026-12-11_c2-model-rekan.md)) berada di bawah Otsu di ketiga lipatan.
- **Evaluasi Eksternal Gelombang 2 ([`docs/laporan/2026-12-15_hasil-eksternal-g2.md`](docs/laporan/2026-12-15_hasil-eksternal-g2.md)):** Ketika Skenario A dilatih pada seluruh 18 *patch* Gelombang 1 (`300` langkah, `3` *seed*) dan diuji pada `dataset_g2_v3`, ketiga metode (**Otsu B01**, **C2** tanpa penyesuaian, dan **Skenario A**) seluruhnya menghasilkan rata-rata IoU **`≤ 0,12`** (A: `(i) 0,0701 ± 0,0387`, `(ii) 0,0711 ± 0,0388`; Otsu B01: `0,1061` / `0,1177`; C2: `0,0576` / `0,0607`, jauh di bawah batas atas kesepakatan antar-penganotasi `IoU ≈ 0,67`) serta positif palsu **`20–30%`** pada adegan awan tanpa asap (`kalteng_2019-10-18`). Dengan hanya 2 adegan positif + 1 negatif dan SD antar-*seed* sebesar rata-rata (plus perbedaan *resampling* G1 vs G2; *fine-tuning* bobot model kolaborator belum diuji), **tidak ada urutan keunggulan metode yang dapat diklaim**.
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

Terima kasih kepada para penulis dataset **SmokeViz** yang telah merilis dataset tersebut di bawah lisensi **CC BY 4.0** (<https://creativecommons.org/licenses/by/4.0/>, [`docs/IZIN_SMOKEVIZ.md`](docs/IZIN_SMOKEVIZ.md)). Demi menjaga ukuran repositori tetap ringan, repositori ini **tidak** menyertakan berkas data SmokeViz maupun bobot model; pengguna dapat mengunduh dataset resmi langsung dari sumbernya (<https://noaa-gsl-experimental-pds.s3.amazonaws.com/index.html#SmokeViz/>) dengan memenuhi syarat atribusi CC BY 4.0 dan sitasi di bawah.

Sitasi resmi SmokeViz:
> Rey Koki, Michael McCabe, Dhruv Kedar, Josh Myers-Dean, Annabel Wade, Jebb Stewart, Christina Kumler-Bonfanti, Jed Brown (2025). *SmokeViz: A Large-Scale Satellite Dataset for Wildfire Smoke Detection and Segmentation*. NeurIPS 2025. <https://neurips.cc/virtual/2025/poster/121682> (DOI: `[Belum Diverifikasi]`).
