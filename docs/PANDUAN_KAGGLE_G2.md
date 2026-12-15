# Panduan Menjalankan Evaluasi Eksternal Gelombang 2 di Kaggle (`PANDUAN_KAGGLE_G2.md`)

Panduan ini melengkapi [`docs/KURVA_BELAJAR.md`](KURVA_BELAJAR.md) dengan langkah operasional di Kaggle untuk menjalankan [`pilot/eval_eksternal_g2_kaggle.ipynb`](../pilot/eval_eksternal_g2_kaggle.ipynb) (mode latih seluruh 18 *patch* Gelombang 1 Skenario A pada 300 langkah gradien dan evaluasi eksternal di `dataset_g2_v3`).

---

## Langkah Kaggle Bernomor

1. **Perbarui dataset kode privat (`kode-upwind-kaggle`):**
   - Unggah isi folder lokal `kode_upwind_kaggle_v2` (sebagai versi baru pada dataset Kaggle privat **`kode-upwind-kaggle`**).
   - Struktur yang harus ada di dalam arsip/folder tingkat atas dataset ini: `pilot/`, `eval/`, `pipeline/navigasi_ahi.py`, dan `docs/laporan/2026-12-12_dataset-g2-v3.md` (tanpa `.git`, `.env`, data, atau `__pycache__`).
2. **Pastikan dataset Gelombang 1 (`dataset-upwind-kaggle`) tetap terpasang:**
   - Memuat subfolder `fisik_v3_lama/` (data fisik lama) dan `label_v1/` (beserta `manifest.json` dengan `manifest_label_hash` tetap `d5fa1260d3ea6d335485802592591718b23d143d33d5f5253f478d8b797cdc37`).
3. **Buat dataset privat baru (`dataset-g2-v3`):**
   - Unggah seluruh isi folder lokal `dataset_g2_v3` (**37 berkas**, ~56,64 MiB):
     - `fisik/` (`18` berkas `patch_*_kalteng_p00..p05.npz`)
     - `label/` (`18` berkas `patch_*_kalteng_p00..p05.npz`)
     - `manifest.json` (memuat `"nama_dataset": "dataset_g2_v3"`)
4. **Siapkan Notebook Kaggle (`eval_eksternal_g2_kaggle.ipynb`):**
   - Impor/unggah [`pilot/eval_eksternal_g2_kaggle.ipynb`](../pilot/eval_eksternal_g2_kaggle.ipynb) ke Kaggle Notebooks.
   - **Lampirkan ketiga dataset privat sebagai Input** (melalui *Add Input* → *Your Datasets*):
     1. `kode-upwind-kaggle` (versi terbaru dari `kode_upwind_kaggle_v2`)
     2. `dataset-upwind-kaggle` (data latih Gelombang 1)
     3. `dataset-g2-v3` (data evaluasi eksternal Gelombang 2)
   - Catatan: Sel 2 notebook mencari ketiganya di `/kaggle/input` berdasarkan isi folder, bukan *slug* path tetap.
5. **Pengaturan Sesi Notebook Kaggle (*Notebook Options*):**
   - **Accelerator:** **`GPU T4 x2`** (atau **`GPU T4`**, wajib GPU agar pelatihan 300 langkah × 3 *seed* selesai cepat).
   - **Internet:** **`On` (nyala)** karena Sel 1 menjalankan `!pip install -q segmentation-models-pytorch` (paket `segmentation-models-pytorch` belum terpasang bawaan di citra Kaggle).
   - **Persistence:** disarankan *Files only* / simpan keluaran `/kaggle/working/eksternal_g2` secara manual sebelum sesi berakhir.
6. **Eksekusi Sel 1–5 & Pengambilan Keluaran:**
   - Jalankan Sel 1–5 secara berurutan (`Run All`).
   - Pastikan Sel 3 (*Sel Penjaga*) mencetak `Sel Penjaga LULUS: hash label G1 cocok dan adegan latih G1 terpisah dari G2`.
   - Setelah Sel 5 selesai, unduh seluruh keluaran dari `/kaggle/working/eksternal_g2/`:
     - `eksternal_g2_skenario_a_seed0.json`, `seed1.json`, `seed2.json`
     - `eksternal_g2_ringkasan.json`
     - `eksternal_g2_tabel.md`
     - `plot_perbandingan_eksternal_g2.png`
     - `checkpoints/skenario_a_g1_semua_steps300_seed{0,1,2}_final.pt`

Untuk rincian desain pra-registrasi (angka utama langkah `300`, langkah `50/100/200/300` diagnostik saja, perbedaan *resampling* G1 vs `dataset_g2_v3`, serta keterbatasan sampel), lihat [`docs/KURVA_BELAJAR.md`](KURVA_BELAJAR.md).
