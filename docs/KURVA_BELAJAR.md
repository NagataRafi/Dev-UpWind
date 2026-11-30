# Pencatatan dan Visualisasi Kurva Belajar Pilot

Dokumen ini menjelaskan fitur pencatatan kurva belajar pada `pilot/latih.py` dan visualisasi grid 3 fold pada `pilot/plot_kurva.py` untuk mendiagnosis gejala *overfitting* atau *underfitting*.

## Catatan Metodologi Wajib

> [!WARNING]
> **Kurva uji hanya DIAGNOSTIK.** Kurva `iou_uji_i` dan `iou_uji_ii` **tidak boleh** dipakai untuk memilih langkah terbaik (*checkpoint selection*) atau menghentikan pelatihan lebih awal (*early stopping*), karena tindakan tersebut merupakan bentuk **mengintip data uji (*test set leakage*)**. Seluruh evaluasi resmi tetap menggunakan bobot langkah akhir yang ditentukan sebelumnya oleh protokol eksperimen.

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

Skrip `pilot/plot_kurva.py` membaca seluruh `kurva_*.json`, menghitung rata-rata dan simpangan baku (SD) lintas seed per `(fold, skenario)`, lalu menggambar grid 3 fold (`Skenario A` dan `Skenario B`) dengan garis latih putus-putus (`--`), garis uji penuh (`-`), dan pita `±1 SD` ke berkas PNG.
