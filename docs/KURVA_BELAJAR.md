# Pencatatan dan Visualisasi Kurva Belajar Pilot

Dokumen ini menjelaskan fitur pencatatan kurva belajar pada `pilot/latih.py` dan visualisasi grid 3 fold pada `pilot/plot_kurva.py` untuk mendiagnosis gejala *overfitting* atau *underfitting*.

## Catatan Metodologi Wajib

> [!WARNING]
> **Kurva uji hanya DIAGNOSTIK.** Kurva `iou_uji_i` dan `iou_uji_ii` **tidak boleh** dipakai untuk memilih langkah terbaik (*checkpoint selection*) atau menghentikan pelatihan lebih awal (*early stopping*), karena tindakan tersebut merupakan bentuk **mengintip data uji (*test set leakage*)**. Seluruh evaluasi resmi tetap menggunakan bobot langkah akhir yang ditentukan sebelumnya oleh protokol eksperimen.
>
> **Distorsi BatchNorm pada `iou_latih`:** Nilai `iou_latih` dihitung dalam mode `model.eval()` (menggunakan *running mean/var* BatchNorm), sedangkan pembaruan gradien berjalan dalam mode `model.train()`. Karena perbedaan statistik batch kecil vs *running stats*, **lonjakan turun sesaat pada `iou_latih` bukan bukti model kehilangan kemampuan**, melainkan dapat disebabkan oleh pergeseran statistik BatchNorm saat evaluasi.

## Opsi Pencatatan di `pilot/latih.py`

Secara bawaan fitur ini **mati** (`catat_kurva=False`) sehingga hasil pelatihan lama (seed, bobot akhir, dan manifest) tetap identik 100%.

Konfigurasi pada `config`:
- `catat_kurva` (`bool`, bawaan `False`): mengaktifkan pencatatan tiap `k` langkah gradien.
- `kurva_interval` (`int`, bawaan `10`): interval langkah pencatatan `k`.
- `kurva_dir` (`str | Path`, bawaan `D:\upwind_data\pilot_hasil\kurva`): direktori keluaran JSON.

Setiap run menghasilkan `kurva_<run_id>.json` dengan kunci wajib:
- `langkah`: nomor langkah gradien (`k, 2k, ...`).
- `loss_latih`: rata-rata *batch loss* sejak pencatatan sebelumnya.
- `iou_latih`: IoU pada seluruh patch latih (`model.eval()`, piksel `ragu=255` / `2` / `3` dan `luar_bingkai` diabaikan = skenario ii).
- `iou_uji_i`: IoU mozaik 460×640 pada fold uji yang ditahan (skenario i: ragu = bukan asap).
- `iou_uji_ii`: IoU mozaik 460×640 pada fold uji yang ditahan (skenario ii: ragu diabaikan).

## Visualisasi (`pilot/plot_kurva.py`)

Skrip `pilot/plot_kurva.py` membaca seluruh `kurva_*.json`, menghitung rata-rata dan simpangan baku (SD) lintas seed per `(fold, skenario)` pada irisan langkah yang sama, lalu menggambar grid 3 fold (`Skenario A` dan `Skenario B`) dengan garis latih putus-putus (`--`), garis uji penuh (`-`), pita `±1 SD` (digambar hanya bila `n >= 2` seed), serta garis referensi horizontal putus-titik Otsu yang menyesuaikan `metrik_uji` dari `docs/laporan/2026-11-22_ringkasan-fase1-1b.md` (baris 45, 53, 62): untuk `iou_uji_i` berlabel `Otsu (i) (B01/B03)` (Fold 0 B01 `0,0770`, Fold 1 B01 `0,4802`, Fold 2 B03 `0,4718`), dan untuk `iou_uji_ii` (bawaan) berlabel `Otsu (ii) (B01/B03)` (Fold 0 B01 `0,0821`, Fold 1 B01 `0,6438`, Fold 2 B03 `0,5447`). Bila `metrik_uji` tidak dikenal, garis referensi tidak digambar dan peringatan diberikan.

## Menjalankan Multi-Seed (`seeds = [0, 1, 2]`)

Pastikan `manifest_label_hash` **TIDAK diubah** (`d5fa1260d3ea6d335485802592591718b23d143d33d5f5253f478d8b797cdc37`). Setiap seed menulis berkas terpisah `kurva_<skenario>_fold<k>_seed<s>.json` sehingga seed `0, 1, 2` tidak saling menimpa.

### Di Google Colab
Atur konfigurasi pada sel pelatihan:
```python
config = {
    "data_dir": "/content/drive/MyDrive/upwind_pilot",
    "output_dir": "/content/drive/MyDrive/upwind_pilot/hasil",
    "kurva_dir": "/content/drive/MyDrive/upwind_pilot/hasil/kurva",
    "seeds": [0, 1, 2],
    "catat_kurva": True,
    "kurva_interval": 10,
    "manifest_label_hash": "d5fa1260d3ea6d335485802592591718b23d143d33d5f5253f478d8b797cdc37",
}
```

### Di Kaggle Notebook
Gunakan dataset privat yang telah diunggah di `/kaggle/input/...` dan arahkan seluruh keluaran ke `/kaggle/working/...`:
```python
config = {
    "data_dir": "/kaggle/input/dataset-upwind-kaggle",
    "output_dir": "/kaggle/working/upwind_hasil",
    "kurva_dir": "/kaggle/working/upwind_hasil/kurva",
    "seeds": [0, 1, 2],
    "catat_kurva": True,
    "kurva_interval": 10,
    "manifest_label_hash": "d5fa1260d3ea6d335485802592591718b23d143d33d5f5253f478d8b797cdc37",
}
```
Setelah selesai, jalankan:
```bash
python -m pilot.plot_kurva --kurva-dir /kaggle/working/upwind_hasil/kurva --out-png /kaggle/working/kurva_belajar_grid3fold.png
```

### Perkiraan Durasi
Berdasarkan catatan eksekusi GPU Tesla T4 pada pilot sebelumnya (20 langkah per fold untuk 3 fold × 3 seed), pelatihan 3 seed membutuhkan waktu sekitar **~15–30 menit** di GPU T4 (tergantung apakah pralatih SmokeViz dijalankan ulang atau memakai *checkpoint* yang sudah ada, serta beban evaluasi `iou_latih` dan `iou_uji` per `kurva_interval`). **[Asumsi]**

---

## Evaluasi Eksternal pada `dataset_g2_v3` (Latih Semua Gelombang 1)

Mode ini ditambahkan melalui `jalankan_skenario_a_eksternal_g2` (`pilot/latih.py`) dan `plot_perbandingan_eksternal_g2` (`pilot/plot_kurva.py`), serta notebook siap pakai di [`pilot/eval_eksternal_g2_kaggle.ipynb`](../pilot/eval_eksternal_g2_kaggle.ipynb).

### Desain Pra-Registrasi
- **Data latih (tetap & tanpa kebocoran):** model Skenario A (`smp.Unet` encoder `resnet18`, `encoder_weights=None`, `Adam` LR `1e-3`, `BCEDiceLoss`, `batch_size=16`, augmentasi flip/rotasi 90°) dilatih pada **seluruh 18 patch berlabel Gelombang 1** (3 adegan Kalteng `SCENES_PILOT`), dengan verifikasi SHA-256 `manifest_label_hash` tidak berubah dan jaminan tidak ada adegan Gelombang 2 yang masuk ke data latih.
- **Angka utama (pra-registrasi):** evaluasi eksternal dilakukan **pada langkah terakhir (`target_steps=300`)** per `seed` (`[0, 1, 2]`), kemudian dirangkum sebagai rata-rata dan simpangan baku (`ddof=1`) antar-seed. **SD hanya mencerminkan variansi antar-seed, bukan variansi antar-adegan.**
- **Diagnostik saja:** metrik pada langkah `50, 100, 200, 300` disimpan di JSON per seed berlabel `DIAGNOSTIK SAJA` dan **dilarang keras** dipakai untuk memilih langkah terbaik berdasarkan data `g2`.
- **Protokol evaluasi `dataset_g2_v3`:** memakai `eval.metrik.hitung_metrik_biner` dengan ambang `0.5` pada 3 adegan aktif (`kalteng_2019-09-24`, `kalteng_2019-10-18`, `kalteng_2023-10-02`; `riau_2019-08-12` dikecualikan). Adegan negatif (`kalteng_2019-10-18`) **tidak menghasilkan IoU** dan hanya melaporkan jumlah serta persentase piksel positif palsu. Pembanding Otsu B01/B03 dan C2 dibaca langsung dari [`docs/laporan/2026-12-12_dataset-g2-v3.md`](laporan/2026-12-12_dataset-g2-v3.md) dengan pasangan Otsu(i) vs IoU(i) dan Otsu(ii) vs IoU(ii).

### Cara Mengunggah `dataset_g2_v3` & Menjalankan di Kaggle
1. Buat dataset privat baru di Kaggle dan unggah seluruh isi `dataset_g2_v3` (`fisik/*.npz`, `label/*.npz`, dan `manifest.json` di tingkat atas dataset).
2. Lampirkan ke notebook Kaggle: (a) dataset kode (`pilot/`, `eval/`, `docs/laporan/2026-12-12_dataset-g2-v3.md`), (b) dataset Gelombang 1 (`fisik_v3_lama` dan `label_v1`), dan (c) dataset privat `dataset_g2_v3`.
3. Buka dan jalankan sel 1–5 di [`pilot/eval_eksternal_g2_kaggle.ipynb`](../pilot/eval_eksternal_g2_kaggle.ipynb); Sel 2 mencari dataset secara otomatis berdasarkan isi folder di `/kaggle/input` (tidak bergantung pada nama *slug* tetap). Keluaran (JSON per seed, `eksternal_g2_ringkasan.json`, `eksternal_g2_tabel.md`, dan `plot_perbandingan_eksternal_g2.png`) tersimpan di `/kaggle/working/eksternal_g2`.

### Keterbatasan & Caveat Wajib
1. **Ukuran sampel uji kecil:** hanya tersedia **2 adegan positif dan 1 adegan negatif** (`riau_2019-08-12` dikecualikan), sehingga **tidak ada klaim signifikansi statistik** maupun validasi wilayah Riau.
2. **Perbedaan raster dan *resampling* antara pelatihan dan evaluasi (terbaca dari kode):** data fisik latih Gelombang 1 (`dataset_p3a_fisik_v3`) memakai pemotongan persegi `potong_lalo` dan `Image.resize(..., Image.BILINEAR)` / `BOX` (`pipeline/olah_himawari_fm1.py` baris 216, 283–345) tanpa rektifikasi proyeksi per piksel sehingga bergeser ~10 km di Kalteng. Sebaliknya, `dataset_g2_v3` (dari `dataset_p3c_fisik_v1`) direktifikasi per piksel melalui `pipeline/navigasi_ahi.py::resampel_ke_grid` (`metode="area"` sub-sampling 2×2 untuk kanal R05 `B03` atau penurunan 2 km + `Image.Resampling.BILINEAR` pada mode `r20_ekuivalen`, dan `metode="bilinear"` untuk R10/R20; `pipeline/pembuat_dataset.py` baris 268–278). Perbedaan geometri proyeksi dan kernel *resampling* ini dapat memengaruhi ketajaman tepi asap dan tampilan citra antara data latih dan evaluasi.
3. **Skenario B dan C belum dijalankan pada mode ini:** eksekusi Skenario B (*fine-tune*) dan C (*zero-shot*) memerlukan berkas bobot pralatih SmokeViz (`.pt`) terpisah yang belum disertakan pada mode evaluasi Skenario A ini.
