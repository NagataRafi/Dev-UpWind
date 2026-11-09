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

Buat struktur direktori berikut di direktori utama Google Drive (`/content/drive/MyDrive/`):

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
    │   ├── statistik_domain.py
    │   ├── siapkan_paket_drive.py
    │   ├── make_notebook.py
    │   └── test_pilot.py
    ├── pilot_colab.ipynb               <- Notebook interaktif eksekusi eksperimen
    ├── checkpoints/                    <- Tempat penyimpanan checkpoint model otomatis (.pth)
    └── output/                         <- Tempat penyimpanan artefak evaluasi, metrik, dan manifest run
```

---

## 3. Langkah Pengunggahan Data ke Google Drive

1. Jalankan skrip persiapan paket lokal di laptop:
   ```bash
   python pilot/siapkan_paket_drive.py
   ```
   Skrip ini memverifikasi integritas dan mencatat hash SHA256 setiap berkas di `D:\upwind_data\pilot_paket\manifest_paket.json`.
2. Unggah isi folder `D:\upwind_data\dataset_p3a_fisik_v3` ke `MyDrive/upwind_pilot/data/dataset_p3a_fisik_v3/`.
3. Unggah isi folder `D:\upwind_data\dataset_p3a_label_v1` ke `MyDrive/upwind_pilot/data/dataset_p3a_label_v1/`.
4. Unggah isi folder `D:\smokeviz_pack` ke `MyDrive/upwind_pilot/data/smokeviz_pack/`.
5. Unggah berkas manifes `D:\upwind_data\pilot_paket\manifest_paket.json` ke `MyDrive/upwind_pilot/data/pilot_paket/`.
6. Unggah folder modul `pilot/` dan berkas `pilot/pilot_colab.ipynb` ke root `MyDrive/upwind_pilot/`.

---

## 4. Konfigurasi Lingkungan Runtime Colab

1. Buka Google Colab: [https://colab.research.google.com/](https://colab.research.google.com/).
2. Buka notebook dari Google Drive: navigasikan ke `MyDrive/upwind_pilot/pilot_colab.ipynb`.
3. Pilih jenis runtime GPU:
   - Klik menu **Runtime > Ubah jenis runtime** (*Change runtime type*).
   - Akselerator perangkat keras (*Hardware accelerator*): Pilih **GPU**.
   - Jenis GPU:
     - **T4 GPU** (Tersedia pada akun gratis, memadai untuk batch size 16 dan U-Net ResNet-18).
     - **L4 / A100 GPU** (Tersedia pada Colab Pro/Pay-as-you-go, memberikan kecepatan lebih tinggi).
4. Klik **Simpan** (*Save*).

---

## 5. Prosedur Eksekusi dan Penanganan Putus Koneksi

### Menjalankan Eksperimen
1. Pastikan runtime telah terhubung (*Connected*).
2. Jalankan notebook secara menyeluruh dengan mengklik:
   **Runtime > Jalankan semua** (*Runtime > Run all* / `Ctrl+F9`).
3. Sel-sel awal akan otomatis:
   - Melakukan diagnostik GPU (`nvidia-smi`) dan versi pustaka PyTorch.
   - Melakukan pemasangan (*mount*) Google Drive ke `/content/drive`.
   - Memasang dependensi pustaka `segmentation_models_pytorch`.
   - Memeriksa integritas hash data terhadap manifes resmi.

### Penanganan Putus Sambungan (Resume Otomatis)
Pelatihan telah dirancang dengan toleransi putus koneksi (*fault tolerance*):
- Setiap kali satu epoch selesai, model menyimpan checkpoint ke:
  `MyDrive/upwind_pilot/checkpoints/checkpoint_latest.pth` dan `checkpoint_best.pth`.
- Jika sesi Google Colab terputus akibat batas waktu idle (*idle timeout*) atau pergantian alokasi mesin:
  1. Sambungkan kembali runtime baru.
  2. Buka notebook dan jalankan kembali **Runtime > Jalankan semua**.
  3. Modul `pilot.latih` akan secara otomatis mendeteksi berkas `checkpoint_latest.pth` yang ada di Google Drive dan melanjutkan (*resume*) pelatihan dari epoch terakhir tanpa mengulang dari epoch 0.

---

## 6. Protokol Pasca-Pelatihan

Setelah seluruh skenario (A, B, C) selesai dieksekusi:
1. Pastikan berkas luaran berikut tersimpan di `MyDrive/upwind_pilot/output/`:
   - `manifest_run_*.json`: Catatan lengkap parameter, seed, waktu, hash data, dan spesifikasi GPU.
   - `evaluasi_mosaik_*.json`: Metrik kuantitatif (IoU, Presisi, Recall, F1) untuk skenario biner pasti dan biner total pada mosaik penuh 460x640.
2. Salin berkas manifest dan JSON hasil evaluasi kembali ke laptop untuk dianalisis oleh agen QA dan dicatat di Changelog proyek.
3. Dilarang mengunggah bobot hasil fine-tune SmokeViz ke repositori publik.
