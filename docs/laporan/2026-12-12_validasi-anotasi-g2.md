# Validasi Paket Anotasi Gelombang 2 & Kesepakatan `penganotasi_A` vs `penganotasi_B` (2026-12-12)

Laporan ini merangkum hasil audit *read-only*, validasi geometri, rasterisasi pada grid $0{,}01^\circ$, dan perhitungan kesepakatan antara `penganotasi_A` dan `penganotasi_B` pada paket anotasi gelombang 2 v2 menggunakan modul [`eval/kesepakatan_anotasi.py`](../../eval/kesepakatan_anotasi.py) (yang memakai ulang [`eval/validasi_anotasi.py`](../../eval/validasi_anotasi.py) dan [`eval/kesepakatan.py`](../../eval/kesepakatan.py)). Seluruh angka di bawah berstatus **[Terukur]**.

---

## 1. Inventaris Paket & Status Raster Dasar

- **Keberadaan `README` / `manifest` di dalam paket:** **Tidak ada** (`ada_readme_atau_manifest = false`). Di dalam folder paket hanya terdapat subfolder `laporan/` (`cek_georef_*.png`), `penganotasi_A/`, dan `penganotasi_B/`.
- **Status Raster Dasar:** Meskipun `README`/`manifest` tidak disertakan di dalam paket, pemeriksaan terhadap generator paket ([`pipeline/gelombang2.py`](../../pipeline/gelombang2.py) yang memanggil `navigasi_ahi.resampel_ke_grid`), berkas `rgb.pgw` (`0.01, 0.0, 0.0, -0.01, 109.805, -0.205` untuk Kalteng; `0.01, 0.0, 0.0, -0.01, 97.505, 2.395` untuk Riau), `rgb.prj` (`WGS 84 / EPSG:4326`), dan citra diagnostik `cek_georef_*.png` menunjukkan bahwa paket gelombang 2 v2 memakai **raster terkoreksi (`navigasi_ahi.py`, setara `dataset_p3c_fisik_v1`)**, bukan raster lama.
- **Kelengkapan Adegan:** Keempat adegan target `GELOMBANG2_SCENES` (`kalteng_2019-09-24`, `kalteng_2019-10-18`, `kalteng_2023-10-02`, `riau_2019-08-12`) telah tersedia untuk **`penganotasi_A`** dan **`penganotasi_B`** (0 adegan hilang dari daftar 4 adegan gelombang 2).

| Penganotasi | Adegan | Berkas Anotasi | Format | Fitur | CRS (`geojson`) | Ukuran (byte) | Catatan Lokasi / Penamaan |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| `penganotasi_A` | `kalteng_2019-09-24` | `anotasi_asap.geojson` | GeoJSON | 3 | `None` (default CRS84) | 3.495 | Di folder adegan |
| `penganotasi_A` | `kalteng_2019-10-18` | `kalteng_2019-10-18_tanpa_asap.geojson` | GeoJSON | 0 | `None` (default CRS84) | 45 | Di folder adegan (**adegan negatif sah**) |
| `penganotasi_A` | `kalteng_2023-10-02` | `kalteng_2023-10-02_anotasi_asap.geojson` | GeoJSON | 8 | `None` (default CRS84) | 5.027 | Di folder adegan |
| `penganotasi_A` | `riau_2019-08-12` | `2019-08-12_anotasi_riau.geojson` | GeoJSON | 4 | `None` (default CRS84) | 4.567 | Di folder adegan |
| `penganotasi_B` | `kalteng_2019-09-24` | `2019-09-24_anotasi_asap.geojson` | GeoJSON | 3 | `None` (default CRS84) | 4.640 | Di folder adegan |
| `penganotasi_B` | `kalteng_2019-10-18` | `2019-10-18_anotasi_asap.geojson` | GeoJSON | 1 | `None` (default CRS84) | 377 | Di folder adegan |
| `penganotasi_B` | `kalteng_2023-10-02` | `2019-10-02_anotasi_asap.geojson` | GeoJSON | 12 | `None` (default CRS84) | 13.747 | Di folder `kalteng_2023-10-02`, namun nama berkas tertulis `2019-10-02` |
| `penganotasi_B` | `riau_2019-08-12` | `2019-08-12_anotasi_asap.geojson` | GeoJSON | 2 | `None` (default CRS84) | 4.064 | Berkas berada di folder induk wilayah (`riau/`), bukan subfolder adegan |

---

## 2. Validasi Geometri, Batas Grid, Ukuran Poligon, & CRS

Grid referensi yang diperiksa: `kalteng` (`640x460`, $0{,}01^\circ$/piksel) dan `riau` (`900x500`, $0{,}01^\circ$/piksel).

- **Geometri valid (`geometri_valid`):** Seluruh 8 berkas memiliki geometri valid (`0` poligon tak tertutup, `0` koordinat NaN/inf).
- **Poligon sangat kecil (`< 4` piksel):** Tidak ditemukan (`0` poligon di bawah 4 piksel pada seluruh berkas).
- **CRS:** Seluruh berkas GeoJSON tidak menyertakan field `crs` (`None`, yang menurut RFC 7946 berarti WGS 84 / CRS84), konsisten dengan `rgb.prj` (`WGS 84 / EPSG:4326`).
- **Poligon di luar kotak grid (`geometri_dalam_batas`):**
  - `penganotasi_B` pada `kalteng_2019-09-24`: **fitur indeks 2** memiliki 2 titik sedikit melewati batas selatan kotak Kalteng (sekitar $0{,}03^\circ$ di selatan batas selatan grid).
  - `penganotasi_A` pada `riau_2019-08-12`: **fitur indeks 3** memiliki 2 titik sedikit melewati batas selatan kotak Riau (sekitar $0{,}03^\circ$ di selatan batas selatan grid).
  - *(Pada tahap rasterisasi, `ImageDraw` memotong piksel ke kanvas grid adegan; geometri asli di paket sumber tidak diubah.)*
- **Adegan negatif yang sah (`features == []`):**
  - `penganotasi_A`: `kalteng_2019-10-18` (`kalteng_2019-10-18_tanpa_asap.geojson`, `0` fitur, disertai catatan teks bahwa hanya tampak awan dingin tipis tanpa asap).
  - `penganotasi_B`: tidak ada adegan negatif (`0` berkas kosong).

---

## 3. Hasil Rasterisasi & Kesepakatan `penganotasi_A` vs `penganotasi_B`

Aturan konsensus tetap yang diterapkan: **asap (`1`)** hanya jika `A & B`; **bukan asap (`0`)** jika `~A & ~B`; **tidak sepakat / ragu (`255`)** jika `A ^ B` (konvensi **(i)** ragu = bukan asap; konvensi **(ii)** ragu diabaikan).

| Adegan | Ukuran Grid | Luas A (px / %) | Luas B (px / %) | Tidak Sepakat (px) | Konsensus Asap `1` (px) | IoU | Dice | Cohen's $\kappa$ | Catatan |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| `kalteng_2019-09-24` | `640x460` | `9.282` (`3,153%`) | `171.988` (`58,420%`) | `164.414` | `8.428` | `0,0488` | `0,0930` | `0,0353` | Divergensi ekstrem (B menandai `58,42%` adegan) |
| `kalteng_2019-10-18` | `640x460` | `0` (`0,000%`) | `46` (`0,016%`) | `46` | `0` | *N/A* | *N/A* | *N/A* | **Adegan negatif (A)**: `46` piksel positif palsu B terhadap A; IoU tak terdefinisi |
| `kalteng_2023-10-02` | `640x460` | `24.996` (`8,490%`) | `28.203` (`9,580%`) | `16.453` | `18.373` | `0,5276` | `0,6907` | `0,6601` | Kesepakatan moderat–baik |
| `riau_2019-08-12` | `900x500` | `53.286` (`11,841%`) | `9.951` (`2,211%`) | `62.125` | `556` | `0,0089` | `0,0176` | `-0,0204` | Hampir tidak tumpang tindih (`556` px irisan) |
| **Rata-rata (3 adegan positif)** | — | — | — | — | — | **`0,1951`** | **`0,2671`** | **`0,2250`** | Rata-rata atas 3 adegan dengan IoU terdefinisi |

---

## 4. Kaveat Metodologis

1. **Jumlah adegan sangat sedikit:** Paket gelombang 2 baru mencakup 4 adegan (hanya 3 adegan positif yang terdefinisi untuk IoU), sehingga **tidak ada klaim signifikansi statistik**.
2. **Kesepakatan antar-penganotasi sebagai batas atas realistis:** Tingkat kesepakatan `penganotasi_A` dan `penganotasi_B` (`IoU` rata-rata `0,1951`, $\kappa$ rata-rata `0,2250`) menjadi batas atas realistis bagi performa model pada data ini. Perbedaan tajam pada `kalteng_2019-09-24` dan `riau_2019-08-12` menunjukkan perlunya penyelarasan interpretasi protokol sebelum label gelombang 2 digabung ke dataset pelatihan.

---

## 5. Daftar Tindak Lanjut (Dirujuk ke Pemilik — Tidak Dikerjakan di PR Ini)

1. **Pengukuran ulang / peninjauan `kalteng_2019-10-18` (belum selesai):** `penganotasi_A` menandai adegan ini negatif (`0` piksel), sedangkan `penganotasi_B` menandai 1 poligon (`46` piksel); perlu keputusan/peninjauan ulang sebelum penetapan label konsensus.
2. **Pemindahan label lama ke raster terkoreksi:** Label gelombang 1 (`dataset_p3a_label_v1`) masih berada pada georeferensi raster lama dan perlu dipindahkan ke raster terkoreksi (`dataset_p3c_fisik_v1`).
3. **Adegan yang belum dianotasi & perapian paket:** Keempat adegan `GELOMBANG2_SCENES` sudah terisi oleh A dan B, namun kandidat adegan tambahan di luar 4 adegan tersebut belum dianotasi; selain itu, `penganotasi_B` perlu perapian nama berkas `2019-10-02_anotasi_asap.geojson` di `kalteng_2023-10-02` dan pemindahan berkas Riau ke subfolder `riau_2019-08-12/`, serta peninjauan 2 fitur yang sedikit melampaui batas selatan kotak grid.

---

## Koreksi (Erratum Konvensi `ragu=1`, 2026-12-12)

Bagian ini ditambahkan sebagai erratum (tanpa mengubah teks riwayat di atas):

- Angka kesepakatan `v2` di Bagian 3 dihitung ketika `eval/kesepakatan_anotasi.py` memanggil `muat_mask_geojson` dengan bawaan `abaikan_ragu=False` (`eval/kesepakatan.py` baris 19, 44–47), sehingga fitur bertanda `ragu=1` diperlakukan sebagai **asap**. Hal tersebut **tidak sesuai** dengan konvensi proyek di `eval/konsensus.py` (baris 6–8, 66–75, 103–122) yang menetapkan fitur `ragu=1` sebagai kode **`255` (ragu)**.
- **Angka `v2` yang benar menurut konvensi proyek (`ragu=1` dipisahkan dari asap pasti):**
  - `kalteng_2019-09-24`: `penganotasi_B` indeks `2` (`162.532 px`) bertanda `ragu=1`; tanpa fitur ragu, luas asap pasti `A = 9.282 px`, `B = 9.457 px`, **IoU = `0,8174`** (bukan `0,0488`).
  - `riau_2019-08-12`: seluruh `4` fitur `penganotasi_A` (`53.286 px`) bertanda `ragu=1`, sehingga **`penganotasi_A` tidak memiliki asap pasti (`0 px`)** dan **IoU tak terdefinisi** (bukan `0,0089`). Pengecualian Riau tetap berlaku berdasarkan pemeriksaan citra oleh pemilik.
  - `kalteng_2023-10-02`: tidak ada fitur `ragu=1`; angka tidak berubah (`IoU = 0,5276`).
  - `kalteng_2019-10-18`: tidak ada fitur `ragu=1`; tetap adegan negatif (`A = 0 px`, `B = 46 px`).
