# Rencana Transfer Label Konsensus ke Grid Terrektifikasi (Desain)

> [!NOTE]
> Dokumen ini adalah **rancangan desain saja (`[Usulan desain]`)** dan **belum dijalankan**. Tujuannya adalah memindahkan label konsensus 3 adegan pilot lama (`asap_2019-09-05`, `asap_2019-09-14`, `terkini_2026-10-23`) di `dataset_p3a_label_v1` ke grid `0,01°` yang telah direktifikasi oleh `pipeline/navigasi_ahi.py`.

---

## 1. Latar Belakang Masalah

Label di `dataset_p3a_label_v1` awalnya didigitasi di atas PNG `rgb.png` lama (yang dibuat dengan `potong_lalo` + peregangan `Image.resize` tanpa rektifikasi CGMS) lalu diregistrasikan secara affine ke grid `460×640` lama (`eval/registrasi_label.py`). Akibat penjangkaran `potong_lalo` pada `coff`/`loff` dan kelengkungan proyeksi geostasioner, seluruh raster Kalteng lama mengalami pergeseran sistematis $\Delta y \approx -9\text{ s.d. }-10$ piksel ($\approx 10\text{ km}$ ke utara) terhadap koordinat geografis sebenarnya.

Jika label lama langsung dipasangkan ke raster baru (`navigasi_ahi.resampel_ke_grid`), label dan citra asap akan meleset ~10 km.

---

## 2. Alur Pemetaan Eksak: Raster Lama $\to$ `(col, line)` $\to$ Grid Baru

Untuk menghindari lubang piksel (*holes*) saat pemetaan maju, transfer dilakukan dengan **pemetaan balik (*inverse mapping*)** dari setiap pusat piksel grid baru ke raster lama:

1. **Titik target di grid baru (`(r_baru, c_baru)`):**

$$
\text{lat}_{\text{baru}} = \text{lat}_N - (r_{\text{baru}} + 0{,}5)\,\Delta\text{lat}, \qquad \text{lon}_{\text{baru}} = \text{lon}_W + (c_{\text{baru}} + 0{,}5)\,\Delta\text{lon}
$$

2. **Proyeksi ke koordinat native satelit (`(c_src, l_src)`):**
   Menggunakan `pipeline/navigasi_ahi.py::latlon_ke_col_line(info_t0_b03, lat_baru, lon_baru)` (pada kanal acuan B03/B04 $t_0$ yang dipakai membuat `rgb.png` lama).
3. **Pemetaan balik ke koordinat raster lama (`(r_lama, c_lama)`):**
   Karena `rgb.png` lama dibentuk dari potongan `box = (l0, l1, c0, c1) = potong_lalo(...)` yang diregangkan secara linear ke $(H, W) = (460, 640)$:

$$
r_{\text{lama}} = \frac{(l_{\text{src}} - l_0 + 0{,}5)\cdot H}{l_1 - l_0} - 0{,}5, \qquad c_{\text{lama}} = \frac{(c_{\text{src}} - c_0 + 0{,}5)\cdot W}{c_1 - c_0} - 0{,}5
$$

4. **Sampling kategori (*Nearest-Neighbor*):**

$$
r_i = \mathrm{round}(r_{\text{lama}}), \qquad c_i = \mathrm{round}(c_{\text{lama}})
$$

   Nilai `label`, `mask_a`, `mask_b`, dan `luar_bingkai` pada `(r_baru, c_baru)` disalin langsung dari `(r_i, c_i)` agar nilai kelas diskrit `{0, 1, 255}` tidak tercampur.

---

## 3. Penanganan Piksel Ragu (`255`) dan `luar_bingkai`

1. **Piksel di luar batas raster lama:** Jika $r_i < 0$ atau $r_i \ge H$ atau $c_i < 0$ atau $c_i \ge W$ (terutama di sekitar 9–10 baris tepi utara/selatan akibat koreksi pergeseran ~10 km), piksel pada grid baru otomatis ditandai `luar_bingkai = 1` dan `label = 255`.
2. **Piksel `luar_bingkai` bawaan registrasi affine:** Jika piksel sumber `(r_i, c_i)` sudah memiliki `luar_bingkai == 1` di `dataset_p3a_label_v1` (yaitu 12 baris dari `eval/registrasi_label.py`), status `luar_bingkai = 1` dan `label = 255` dipertahankan.
3. **Piksel ragu (`255`) di dalam bingkai:** Piksel dengan `label == 255` dan `luar_bingkai == 0` (beda simetris $A \triangle B$) dipindahkan utuh sebagai `255` dengan `luar_bingkai = 0`, sehingga skenario evaluasi `(i)` dan `(ii)` tetap konsisten.

---

## 4. Perkiraan Perubahan IoU Baseline Otsu **[Asumsi]**

- Pada pengukuran `eval/histogram_kelas.py`, baseline Otsu B01/B03 dihitung dari `dataset_p3a_fisik_v3` (raster lama) dan dievaluasi terhadap `dataset_p3a_label_v1` (label lama) — keduanya sama-sama bergeser ~10 km, sehingga **secara internal konsisten**.
- Jika **keduanya** (raster fisik + label konsensus) dipindahkan serentak ke grid rektifikasi `navigasi_ahi`, distribusi piksel darat–laut dan asap di dalam kotak `460×640` hanya berubah pada pita tepi ~9–10 baris utara/selatan (~2% luas bingkai) dan pembulatan *nearest-neighbor* 1 piksel. Oleh karena itu, perubahan IoU baseline Otsu diperkirakan kecil (orde beberapa perseribu hingga $\pm 0{,}01\text{–}0{,}02$). **[Asumsi]**
- Sebaliknya, mengevaluasi label lama **tanpa transfer** di atas raster baru yang sudah direktifikasi akan menjatuhkan IoU secara artifisial akibat ketidakcocokan spasial ~10 km.
