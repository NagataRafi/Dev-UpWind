# Laporan Uji Pemetaan Registrasi rgb.png terhadap Patch Dataset v3

Laporan teknis evaluasi keselarasan spasial (registrasi) antara citra visual anotasi kanonik (`rgb.png` pada `docs/anotasi/kalteng/<scene_id>/`) dengan potongan fisik pada dataset v3 (`D:\upwind_data\dataset_p3a_fisik_v3\`) untuk tiga adegan pilot Kalimantan Tengah.

---

## A. Tugas dan Cabang

- **Peran**: Agen penulis laptop-1 (Windows/PowerShell).
- **Worktree**: `C:\Users\ADMIN\labelpatch` (di luar repositori utama `C:\Users\ADMIN\upwind_proj`).
- **Cabang Git**: `laptop1/label-patch`.
- **Commit Basis**: `1347e9ad616673c0c03aacd5e46220cf01226b64` (`origin/main`, hasil merge PR #12).
- **Kondisi Data**: `D:\upwind_data\dataset_p3a_fisik_v3` hanya dibaca (tanpa modifikasi). Berkas draf lama `pipeline/label_ke_patch.py` dibiarkan *untracked* dan tidak dikomit.

---

## B. Perintah yang Dijalankan dan Angka Penting

### 1. Inventaris Kode dan Sumber Data

#### (i) Koordinat Lon/Lat per Piksel Patch
- Pemeriksaan berkas patch `D:\upwind_data\dataset_p3a_fisik_v3\patch_asap_2019-09-05_kalteng_p00.npz`:
  Kunci yang tersimpan:
  ```python
  ['features', 'cloud_mask', 'solar_zenith_angle', 'daylight']
  ```
  `features` berbentuk larik `(15, 256, 256)` float32, `cloud_mask` berbentuk `(256, 256)` uint8, `solar_zenith_angle` float32 skalar, dan `daylight` boolean skalar.
- **Temuan**: Berkas patch `.npz` **tidak menyimpan larik koordinat lon/lat per piksel**.
- Pada metadata `dataset_index.json`, setiap patch hanya menyimpan koordinat kotak pembatas (*bounding box*) dan titik pusat patch untuk penghitungan sudut zenit matahari:
  ```python
  dlat = (ltu - lsl) / H_target
  dlon = (loT - loB) / W_target
  patch_lat_n = round(ltu - r0 * dlat, 4)
  patch_lat_s = round(ltu - r1 * dlat, 4)
  patch_lon_w = round(loB + c0 * dlon, 4)
  patch_lon_e = round(loB + c1 * dlon, 4)
  patch_lat_c = (patch_lat_n + patch_lat_s) / 2.0
  patch_lon_c = (patch_lon_w + patch_lon_e) / 2.0
  ```
- **Fungsi Penurun Lon/Lat 2D per Piksel Patch**: **Tidak ada** fungsi pada basis kode resmi (`pipeline/pembuat_dataset.py`, `pipeline/penjaga_kotak.py`, maupun `eval/validasi_anotasi.py`) yang menghasilkan kisi koordinat geodetik lon/lat 2D untuk setiap piksel di dalam patch $256 \times 256$.

#### (ii) Pembuatan `rgb.png` pada `siapkan_anotasi.py` vs `pembuat_dataset.py`
- Pada `pipeline/siapkan_anotasi.py`:
  - Kanal sumber: B01 (Blue), B02 (Green), B03 (Red) pada waktu kunci $t_0$ (0300 UTC).
  - Satelit: `noaa-himawari8` (untuk adegan 2019) dan `noaa-himawari9` (untuk adegan 2026).
  - Pemotongan dan resampling:
    ```python
    info, plane, res = muat_band_adegan(folder, kt, b)
    box, sub = potong_lalo(info, plane, LTU, LSL, LOB, LOT)
    penjaga_kotak(info, box, (H, W), (LTU, LSL, LOB, LOT), ambang_deg=0.30, ...)
    pil_mode = Image.Resampling.BOX if res == "R05" else Image.Resampling.BILINEAR
    pil_img = Image.fromarray(val).resize((W, H), pil_mode)
    ```
  - Rumus komposit RGB (peregangan tetap albedo dengan rentang maksimum 0,75 dan gamma 1,2):
    ```python
    max_ref = 0.75
    r = np.clip(grid_bands[3] / max_ref, 0.0, 1.0) ** (1.0 / 1.2) * 255.0
    g = np.clip(grid_bands[2] / max_ref, 0.0, 1.0) ** (1.0 / 1.2) * 255.0
    b = np.clip(grid_bands[1] / max_ref, 0.0, 1.0) ** (1.0 / 1.2) * 255.0
    rgb_arr = np.stack([r, g, b], axis=-1).astype(np.uint8)
    ```
- Keselarasan dengan `pipeline/pembuat_dataset.py`:
  - Sumber berkas mentah HSD, tanggal, dan waktu kunci ($t_0 = \text{0300 UTC}$) adalah identik.
  - Pada `pembuat_dataset.py`, kanal 0, 1, 2 dari tumpukan fitur adalah:
    - Kanal 0: `t0_B01_albedo`
    - Kanal 1: `t0_B02_albedo`
    - Kanal 2: `t0_B03_albedo`
  - Keduanya memakai resolusi target grid Kalteng $460 \times 640$ piksel ($0{,}01^\circ$/piksel).

#### (iii) Penempatan Patch `KOTAK_GRID["kalteng"]["slices"]`
- Slices Kalteng pada `pipeline/pembuat_dataset.py`:
  ```python
  KOTAK_GRID["kalteng"]["slices"] = [
      (0, 256, 0, 256),
      (0, 256, 192, 448),
      (0, 256, 384, 640),
      (204, 460, 0, 256),
      (204, 460, 192, 448),
      (204, 460, 384, 640),
  ]
  ```
- Terdapat 6 potongan patch $256 \times 256$ per adegan (2 baris $\times$ 3 kolom).
- Tumpang tindih (*overlap*): baris bertumpuk 52 piksel (baris 204 sampai 256), kolom bertumpuk 64 piksel (kolom 192 sampai 256, dan kolom 384 sampai 448).
- Verifikasi empiris tumpang tindih: selisih absolut maksimum antara piksel yang bertumpuk pada patch p00 dan p01 bernilai `0.0` (identik sempurna). Penanganan tumpang tindih dilakukan dengan akumulator rata-rata ($\sum / N$).

---

### 2. Hasil Uji Pemetaan M1 (Indeks Grid)

Evaluasi korelasi Pearson luminans citra kanonik `rgb.png` terhadap rakitan fitur albedo patch dataset v3 pada pergeseran integer $(dx, dy) \in [-8, 8]$:

| Adegan | Korelasi Pearson $(dx=0, dy=0)$ | Korelasi Pearson Maksimum | Pergeseran Terbaik $(dx, dy)$ |
| :--- | :---: | :---: | :---: |
| `asap_2019-09-05` | 0,6247 | 0,7442 | $(+8, -3)$ |
| `asap_2019-09-14` | 0,8144 | 0,8758 | $(+4, -7)$ |
| `terkini_2026-10-23` | 0,9039 | 0,9352 | $(+5, -8)$ |

*Catatan konvensi pergeseran $(dx, dy)$:*
- $dx > 0$: rakitan patch bergeser ke kanan relatif terhadap `rgb.png`.
- $dy < 0$: rakitan patch bergeser ke atas relatif terhadap `rgb.png` (atau `rgb.png` relatif berada lebih ke bawah).

---

### 3. Hasil Uji Pemetaan M2 (Lon/Lat)

- **Status**: **TIDAK DAPAT DIUJI** pada ketiga adegan (`asap_2019-09-05`, `asap_2019-09-14`, `terkini_2026-10-23`).
- **Alasan**: Berkas patch `.npz` dalam dataset v3 tidak memuat larik koordinat geodetik lon/lat per piksel, dan tidak tersedia fungsi resmi pada repositori untuk menurunkan kisi koordinat 2D per piksel patch. Sesuai aturan penugasan Upwind ("Jika tidak ada fungsinya, tulis TIDAK DAPAT DIUJI; jangan membuat geolokasi baru"), pengujian M2 tidak dilakukan dengan membuat formula koordinat ad-hoc baru.

---

### 4. Hasil Uji Sintetis

Pengujian unit pada modul `eval/uji_registrasi_png_patch.py` dan `eval/test_uji_registrasi_png_patch.py`:
- **Uji Pemulihan Geseran Sintetis**: Citra sintetis $460 \times 640$ yang sengaja digeser 3 piksel ke kanan ($dx=3$) dan 2 piksel ke bawah ($dy=2$) pulih tepat pada pergeseran $(dx=3, dy=2)$ dengan korelasi Pearson puncak bernilai `1.0000`.
- **Uji M1 pada Data Identik**: Korelasi Pearson pada pergeseran $(0, 0)$ bernilai tepat `1.0000` dengan pergeseran terbaik $(0, 0)$.
- **Uji M2 pada Data Identik**: Cuplikan citra sintetis menggunakan fungsi `cuplik_m2_nearest` dengan koordinat lon/lat yang selaras dengan file `.pgw` menghasilkan korelasi Pearson tepat `1.0000`.
- Seluruh 4 tes unit pada `eval/test_uji_registrasi_png_patch.py` berstatus **OK** (lulus 100%).

---

## C. Yang Dikerjakan dan Dites (Hasil Terverifikasi)

1. Membangun modul evaluasi kanonik [`eval/uji_registrasi_png_patch.py`](file:///c:/Users/ADMIN/labelpatch/eval/uji_registrasi_png_patch.py) dan tes unit [`eval/test_uji_registrasi_png_patch.py`](file:///c:/Users/ADMIN/labelpatch/eval/test_uji_registrasi_png_patch.py).
2. Merakit tumpukan fisik grid $460 \times 640$ dari potongan patch Kalteng p00–p05, memverifikasi ketiadaan diskontinuitas pada area tumpang tindih.
3. Menghitung korelasi Pearson antara luminans `rgb.png` dan komposit albedo rakitan patch secara menyeluruh pada rentang pergeseran integer $[-8, 8]$.
4. **Pembatasan Ketat**: Sesuai instruksi penugasan, **TIDAK menerapkan koreksi apa pun**, serta **TIDAK memindahkan atau menyimpan berkas label konsensus**. Laporan dibatasi hanya pada penyajian angka empiris.

---

## D. BELUM DIVERIFIKASI / TIDAK DIKERJAKAN

- **TIDAK DIKERJAKAN**: Pemindahan label konsensus dari koordinat kanonik adegan ke potongan patch $256 \times 256$ (ditunda hingga adanya keputusan gerbang terkait disparitas pergeseran M1).
- **BELUM DIVERIFIKASI**: Formula pemetaan geodetik M2 independen (tidak diuji karena tidak tersedianya fungsi resmi di repositori).

---

## E. Penyimpangan dari Tugas

Nihil. Seluruh langkah pengujian dikerjakan persis sesuai aturan dan instruksi penugasan tanpa penyimpangan.

---

## F. Dampak ke Gerbang

- **Gerbang G2**: Hasil pengujian M1 menunjukkan bahwa korelasi luminans pada posisi tanpa pergeseran $(dx=0, dy=0)$ berada pada rentang 0,6247 s.d. 0,9039, dan meningkat menjadi 0,7442 s.d. 0,9352 bila diterapkan pergeseran integer tertentu (rata-rata $dy \in [-8, -3]$, $dx \in [+4, +8]$). Temuan angka ini mengindikasikan adanya perbedaan posisi efektif pemotongan krop antara modul penyiapan anotasi lama (`siapkan_anotasi.py` commit `5064f3c`) dan pembuat dataset v3 (`pembuat_dataset.py`). Langkah pemindahan label konsensus ke patch harus menunggu keputusan gerbang atas penanganan perbedaan ini.

---

## G. Usulan Langkah Berikutnya

1. Menyajikan angka korelasi dan pergeseran M1 kepada pemilik proyek untuk memutuskan apakah label konsensus dipotong langsung secara indeks murni, atau dilakukan penyelarasan ulang krop.
2. Memperbarui diagram proses alur proyek untuk merefleksikan penyelesaian tugas ini.

Diagram diperbarui: ya, node yang berubah: LC (jalan -> selesai), LR (node baru, status jalan).
