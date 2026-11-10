# Panduan Operasional Pilot Google Colab Upwind (Fase P3b)

Dokumen ini memandu pengguna (pemilik proyek) dalam menyiapkan lingkungan Google Drive dan mengeksekusi eksperimen pelatihan model segmentasi asap pilot Upwind di Google Colab.

---

## 1. Aturan Keras dan Etika Eksekusi

1. **Satu Akun Resmi**: Seluruh eksperimen dijalankan hanya menggunakan 1 akun Google resmi milik pengguna. Dilarang keras menggunakan multi-akun untuk menghindari pembatasan kuota atau pelanggaran *Terms of Service* Google Colab.
2. **Tanpa Skrip Manipulasi / Keep-Alive**: Dilarang menggunakan skrip otomatisasi klik konsol browser (seperti simulasi klik *keep-alive*) yang melanggar ketentuan Google.
3. **Kepatuhan Lisensi SmokeViz**: Data mentah SmokeViz (GOES ABI) dan seluruh bobot model hasil latihannya dilarang didistribusikan ke publik atau pihak ketiga. Pemanfaatan dibatasi secara ketat untuk kebutuhan internal akademik proyek Upwind.
4. **Verifikasi Integritas Data**: Sebelum pelatihan, seluruh berkas yang diunggah ke Google Drive harus dicocokkan dengan manifes integritas `manifest_paket.json`.

---

## 2. Struktur Folder Google Drive

Buat atau pastikan struktur direktori berikut di Google Drive (`/content/drive/MyDrive/`):

```text
MyDrive/
└── upwind_pilot/
    ├── data/
    │   ├── dataset_p3a_fisik_v3/       <- 18 berkas .npz fisik Himawari (B01, B02, B03)
    │   ├── dataset_p3a_label_v1/       <- 18 berkas .npz label Himawari + manifest.json
    │   ├── smokeviz_pack/              <- 16 berkas shard_*.npz + index.json
    │   └── pilot_paket/
    │       └── manifest_paket.json     <- Manifes verifikasi SHA256 paket
    ├── pilot/                          <- Seluruh modul Python pilot:
    │   ├── __init__.py
    │   ├── dataset.py
    │   ├── model.py
    │   ├── latih.py
    │   ├── metrik.py
    │   ├── tile_terkecualikan_nol.json
    │   ├── statistik_domain.py
    │   ├── siapkan_paket_drive.py
    │   ├── make_notebook.py
    │   └── test_pilot.py
    ├── pilot_colab.ipynb               <- Notebook interaktif eksekusi eksperimen
    └── output/                         <- Direktori otomatis hasil eksekusi:
        ├── checkpoints/                <- Checkpoint model per epoch & final (.pt)
        ├── manifests/                  <- Manifest JSON per run
        ├── logs/                       <- Log eksekusi CSV (waktu mulai, selesai, durasi)
        └── evaluasi_mosaik.json        <- Rangkuman akhir metrik dua skenario
```

---

## 3. Langkah Pengunggahan Data ke Google Drive

1. Unggah isi folder `D:\upwind_data\dataset_p3a_fisik_v3` ke `MyDrive/upwind_pilot/data/dataset_p3a_fisik_v3/`.
2. Unggah isi folder `D:\upwind_data\dataset_p3a_label_v1` ke `MyDrive/upwind_pilot/data/dataset_p3a_label_v1/`.
3. Unggah isi folder `D:\smokeviz_pack` ke `MyDrive/upwind_pilot/data/smokeviz_pack/`.
4. Unggah berkas manifes `D:\upwind_data\pilot_paket\manifest_paket.json` ke `MyDrive/upwind_pilot/data/pilot_paket/`.
5. Unggah folder modul `pilot/` dan berkas `pilot/pilot_colab.ipynb` ke root `MyDrive/upwind_pilot/`.

---

## 4. Konfigurasi Lingkungan Runtime Colab

1. Buka Google Colab: [https://colab.research.google.com/](https://colab.research.google.com/).
2. Buka notebook dari Google Drive: navigasikan ke `MyDrive/upwind_pilot/pilot_colab.ipynb`.
3. Pilih jenis runtime GPU:
   - Klik menu **Runtime > Ubah jenis runtime** (*Change runtime type*).
   - Akselerator perangkat keras (*Hardware accelerator*): Pilih **GPU**.
   - Jenis GPU: **T4 GPU** (Tersedia pada akun gratis, FP32, VRAM ~15 GB).
4. Klik **Simpan** (*Save*).

---

## 5. Prosedur Eksekusi Berurutan dan Titik Berhenti

Notebook `pilot_colab.ipynb` terdiri dari 13 sel terstruktur (Sel 0 s.d. 12):

| No. Sel | Jenis | Deskripsi Tahapan | Titik Berhenti / Tindakan Pengguna |
| :---: | :---: | :--- | :--- |
| **Sel 0** | Markdown | Judul & aturan keras operasional | Baca aturan sebelum mulai |
| **Sel 1** | Kode | Diagnostik perangkat keras (`!nvidia-smi`), versi PyTorch | Pastikan GPU terdeteksi |
| **Sel 2** | Kode | Mount Google Drive ke `/content/drive` & buat folder proyek | Berikan izin akses Drive |
| **Sel 3** | Kode | Pasang pustaka `segmentation-models-pytorch` | Tunggu instalasi selesai |
| **Sel 4** | Kode | Muat konfigurasi patokan protokol (`CONFIG`) | Verifikasi parameter terkunci |
| **Sel 5** | Kode | Impor seluruh modul fungsional pilot Upwind | Pastikan tidak ada `ImportError` |
| **Sel 6** | Kode | **Uji Asap Colab (Smoke Test)**: 1 fold, 1 seed, 1 epoch | **TITIK BERHENTI 1**: Periksa durasi nyata 1 epoch tercetak |
| **Sel 7** | Kode | **Pralatih SmokeViz (Skenario B Pretrain)**: 3 seed (0, 1, 2) | **TITIK BERHENTI 2**: Menghasilkan 3 bobot final SmokeViz |
| **Sel 8** | Kode | **Skenario A (Baseline Scratch Himawari)**: 3 fold x 3 seed = 9 run | **TITIK BERHENTI 3**: Menghasilkan 9 manifest & checkpoint A |
| **Sel 9** | Kode | **Skenario B Fine-tune (Himawari)**: 3 fold x 3 seed = 9 run | **TITIK BERHENTI 4**: Menggunakan bobot pralatih Sel 7 |
| **Sel 10** | Kode | **Skenario C Zero-shot**: Evaluasi bobot SmokeViz pada 3 adegan | Tanpa pelatihan, evaluasi langsung |
| **Sel 11** | Kode | **Agregasi Mosaik**: Simpan `evaluasi_mosaik.json` | Membaca semua manifest & rangkum metrik |
| **Sel 12** | Kode | **Pemeriksaan Kelengkapan Hasil**: Assert 21 run + 3 zero-shot | Memverifikasi seluruh berkas lengkap 100% |

---

## 6. Estimasi Waktu Komputasi

> [!WARNING]
> Seluruh estimasi durasi berikut berlabel **[Asumsi: belum diukur]**. Angka durasi nyata per epoch yang sesungguhnya baru diketahui setelah pemilik mengeksekusi **Sel 6 (Uji Asap)** di runtime Colab.

- **Uji Asap (Sel 6)**: $\sim 1\text{ menit}$ (1 epoch data kecil) $\rightarrow$ **Memberikan patokan waktu nyata**.
- **Pralatih SmokeViz (Sel 7)**: 3 seed $\times$ 20 epoch $\approx \mathbf{45\text{ s.d. } 60\text{ menit}}$ **[Asumsi: belum diukur]**.
- **Skenario A (Sel 8)**: 9 run $\times$ 20 epoch $\approx \mathbf{5\text{ s.d. } 8\text{ menit}}$ **[Asumsi: belum diukur]**.
- **Skenario B Fine-tune (Sel 9)**: 9 run $\times$ 20 epoch $\approx \mathbf{5\text{ s.d. } 8\text{ menit}}$ **[Asumsi: belum diukur]**.
- **Skenario C Zero-shot (Sel 10)**: 3 evaluasi mosaik $\approx \mathbf{2\text{ s.d. } 3\text{ menit}}$ **[Asumsi: belum diukur]**.
- **Total Estimasi**: $\approx \mathbf{1\text{ s.d. } 1{,}5\text{ jam}}$ **[Asumsi: belum diukur]**, berada di bawah batas waktu sesi maksimal 12 jam Colab gratis.

---

## 7. Mekanisme Resume dan Penanganan Sesi Terputus

Pelatihan telah dirancang dengan toleransi putus koneksi (*fault tolerance*):
1. **Checkpoint Per Epoch**: Tersimpan otomatis ke `output/checkpoints/{run_id}_latest.pt`.
2. **Pencegahan Redundansi (Skip)**: Bila sebuah run telah selesai dan berkas final (`_final.pt` atau manifest) sudah terbentuk, eksekusi ulang sel tersebut akan **otomatis melewati (*skip*)** run tersebut tanpa melatih ulang.
3. **Prosedur Pemulihan**:
   - Jika koneksi terputus: sambungkan kembali runtime Colab.
   - Jalankan Sel 1 sampai Sel 5 secara berurutan.
   - Jalankan sel tahap yang sebelumnya terputus: skrip akan memuat checkpoint terakhir dari epoch berjalan dan melanjutkannya hingga tuntas.

---

## 8. Pengembalian Berkas Hasil ke Komputer Lokal

Setelah Sel 12 menyatakan kelengkapan 100%:
1. Salin seluruh isi folder `MyDrive/upwind_pilot/output/` dari Google Drive ke komputer lokal di:
   `D:\upwind_data\pilot_hasil\`
2. Berkas wajib mencakup:
   - `evaluasi_mosaik.json`
   - `logs/log_eksekusi.csv`
   - `manifests/manifest_*.json` (21 berkas)
   - `checkpoints/*_final.pt`
