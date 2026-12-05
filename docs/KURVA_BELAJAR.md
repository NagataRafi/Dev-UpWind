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
