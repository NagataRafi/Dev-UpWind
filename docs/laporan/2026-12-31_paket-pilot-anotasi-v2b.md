# Paket Pilot Anotasi Buta v2b (`2026-12-31`)

> **Status:** **Seluruh 5 paket penanda terpisah (`A, B, C, D, E`) siap dibuka di QGIS** di `D:\upwind_data\anotasi_pilot_v2b\` (`498` berkas, `200,07 MB`, `0` tautan rusak, **`0` byte unduhan**). Seluruh 6 adegan berasal dari `latih_val_v1.json` (`0` adegan di `uji_v1.json`). `D:\upwind_data\anotasi_uji_gel1` **tidak disentuh**.
> **Aturan yang dipatuhi:** tidak membaca `.env`, PSReadLine, `.gemini`, maupun anotasi uji; tidak menimpa alat lama (`tools/`, `scripts/segmentasi_s1/iaa_s1.py`, `buat_quicklook.py`); tidak mengubah 3 berkas terkunci; tidak menyebut kata `"asap"` pada judul/nama lapisan `v2b`; tidak men-commit data/GeoTIFF/GeoJSON/proyek QGIS.

---

## 1. Struktur Paket & Matriks Kondisi Buta

Akar paket: `D:\upwind_data\anotasi_pilot_v2b\` (`manifest_pilot_v2b.json` + 5 subfolder terisolasi tanpa saling melihat):

| Penanda | Folder | Proyek QGIS (jalur relatif) | Adegan 1–3 (`kalteng_2023-09-25`, `kalteng_2023-08-20`, `riau_2025-08-02`) | Adegan 4–6 (`riau_2023-10-14`, `riau_2024-03-09`, `kalteng_2025-04-18`) | Berkas / Ukuran |
| :-: | --- | --- | :---: | :---: | ---: |
| **A** | `penanda_A\` | `proyek_penanda_A.qgs` | `lama` | `v2b` | 96 / 39,31 MB |
| **B** | `penanda_B\` | `proyek_penanda_B.qgs` | `lama` | `v2b` | 96 / 39,31 MB |
| **C** | `penanda_C\` | `proyek_penanda_C.qgs` | `v2b` | `lama` | 99 / 38,89 MB |
| **D** | `penanda_D\` | `proyek_penanda_D.qgs` | `v2b` | `lama` | 99 / 38,89 MB |
| **E** | `penanda_E\` | `proyek_penanda_E.qgs` | `v2b` | `v2b` | 108 / 43,68 MB |

**Verifikasi pemisahan:** seluruh 6 adegan ada di `config/split_s1/latih_val_v1.json` dan **`0` ada di `config/split_s1/uji_v1.json`** (dijaga otomatis oleh `verifikasi_tidak_di_uji()`).

### Lapisan per Adegan (`EPSG:4326`, GeoTIFF *uncompressed* + sidecar `.tfw`/`.prj`, jalur relatif)
- **`lama`** (gaya *quicklook* v1):
  1. `rgb_lama.tif` (RGB biasa `B03/B02/B01`, `max_ref=0,75`, `gamma=1,2`)
  2. `b13_tb.tif` (`TB13` K, abu-abu terbalik `200–310 K`)
  3. `b07_minus_b13.tif` (`B07 − B13` K, `0–35 K`)
  4. `awan_dingin.tif` (RGBA `TB13 < 265 K`)
  5. `garis_pantai.geojson` + **`anotasi_<scene_id>.geojson`** (keluaran poligon kosong)
- **`v2b`** (tanpa kata `"asap"` di nama/judul lapisan):
  1. `rgb_kuat.tif` (RGB kuat `max_ref=0,35`, `gamma=0,80`)
  2. `anomali_b01_med3.tif` (`ΔB01 − p20 ±14h`, median `3×3`, `RdBu_r` `[-0,15, +0,15]`)
  3. `anomali_b01_halus_nonawan.tif` (`ΔB01` hanya pada `std 5×5 ≤ 0,020` & bukan awan dingin/BTD; bertanda `bukan label`)
  4. `b13_minus_b15_0_10k.tif` (`B13 − B15` K, `RdBu_r` **skala tetap `0–10 K`**)
  5. `awan_dingin_btd.tif` (RGBA: `TB13 < 265 K` / `B07 − B13 > 20 K` / keduanya)
  6. `firms_pm3h.geojson` (hanya bila `n > 0`: adegan #1 `n=646`, #2 `n=353`, #3 **`n=155`**)
  7. `garis_pantai.geojson` + **`anotasi_<scene_id>.geojson`** (keluaran poligon kosong)

---

## 2. Instruksi Singkat untuk Penanda

1. Kirim **hanya satu folder** `penanda_<X>\` ke penanda `<X>`. Jangan berdiskusi atau membuka folder penanda lain.
2. Buka **`proyek_penanda_<X>.qgs`** di QGIS. Kerjakan adegan `1` → `6` berurutan.
3. Aktifkan lapisan **`ANOTASI_<scene_id>`** → *Toggle Editing* → *Add Polygon Feature*, isi atribut **`kelas`** persis:
   - **`jelas`**: batas tegas.
   - **`tidak_yakin`**: samar, tepi kabur, atau ragu terhadap awan/permukaan.
   - Area di luar poligon dianggap **tidak ada**. Lapisan bantu `v2b` **bukan label**.
4. Klik *Save Layer Edits* tiap selesai adegan (biarkan kosong bila tidak terlihat apa pun).
5. Isi **`catatan_waktu_dan_keyakinan_<X>.csv`** (`jam_mulai_wib`, `jam_selesai_wib`, `keyakinan_1_5`, `ada_plume`, `catatan`), lalu kembalikan seluruh `anotasi_<scene_id>.geojson` dan CSV tersebut.

---

## 3. Penyebab `FIRMS n=0` pada `riau_2025-08-02_0700` (Temuan Bug & Perbaikan)

- **Bukan nol sungguhan — bug penyaringan nama berkas 5-harian di `muat_firms_jendela_lokal()`!**
- Di `D:\upwind_data\kerawanan_cache\firms\VIIRS_NOAA20_SP\riau\`, data `2025-08-02` disimpan di dalam berkas potongan 5 hari **`riau_VIIRS_NOAA20_SP_2025-07-29_5d.csv`** (`40.037 B`, mencakup `2025-07-29` s.d. `2025-08-02`).
- Logika lama memeriksa `any(m in nm for m in months) or any(d in nm for d in dates)` (`"2025-08"` atau `"2025-08-02"`), sehingga berkas bernama awal bulan Juli (`2025-07-29`) **terlewat**.
- Di dalam berkas itu terdapat **`155` deteksi pada `2025-08-02 06:24–06:25 UTC`** (masuk jendela `±3 jam` dari `07:00 UTC`!) dan `129` deteksi pada `19:xx UTC` (`155 + 129 = 284`, cocok persis dengan `firms_24h=284` di `latih_val_v1.json`).
- **Adegan lain (`riau_2023-10-14_0100`):** memang **`0` di `±3 jam`** (`22:00–04:00 UTC`), karena deteksi `2023-10-14` berada pada jam `05, 07, 18 UTC`. `riau_2024-03-09_0200` dan `kalteng_2025-04-18_0400` memang `0`.
- **Perbaikan:** `muat_firms_jendela_lokal()` kini mem-parsing tanggal awal & rentang `*_Nd.csv` agar irisan rentang tanggal selalu termuat (+ tes regresi di `eval/test_quicklook_v2.py`). Berkas `firms_pm3h.geojson` di paket `C, D, E` sudah memuat **`155` titik** untuk `riau_2025-08-02_0700`.

---

## 4. Skrip Pembanding Baru & Rujukan Gelombang-2

- **Skrip baru (tidak menimpa alat lama):** `scripts/segmentasi_s1/banding_pilot_anotasi_v2b.py`
  - Menghitung per adegan & per pasangan (`A_vs_B`, `C_vs_D`, serta lintas `E`):
    - **`(i)` IoU `jelas` saja**
    - **`(ii)` IoU `jelas + tidak_yakin`**
    - **`(iii)` Cohen's kappa piksel** dengan piksel `tidak_yakin` (pada salah satu penanda) **dikeluarkan**
  - Meringkas rata-rata per kondisi (`lama` vs `v2b`) pada pasangan utama `(A,B)` dan `(C,D)`.
  - **Rujukan Gelombang-2 (indikatif saja — adegan, wilayah, dan jumlah penanda berbeda; `n` adegan kecil):**
    - `PR #61` / `Changelog v0.122` (`v2` mentah, 3 positif): IoU `0,1951`, Dice `0,2671`, kappa `0,2250`.
    - `Changelog v0.125` (`v3` kurasi, 2 positif Kalteng): `kalteng_2019-09-24` IoU `0,8174`, `kalteng_2023-10-02` IoU `0,5276`, rata-rata IoU `0,6725`, kappa `0,7782`.

---

## 5. Penyimpangan Jujur & Pengujian

1. **QGIS `4.2.3\bin` tidak memuat `gdalinfo`/`python-qgis` lengkap** (hanya `setup.bat`), sehingga GeoTIFF ditulis murni Python (*uncompressed* TIFF 6.0 EPSG:4326 dengan tag `33550`, `33922`, `34735`, `34737`, `42113` + sidecar `.tfw`/`.prj`), lalu diverifikasi `struct` (urutan tag menaik), `Pillow`, dan validasi XML `.qgs` (`0` tautan rusak di 5 proyek). **Pengguna disarankan membuka satu proyek `.qgs` secara visual di QGIS sebelum dibagikan ke penanda.**
2. **Gambar PNG `quicklook_v2` / `v2b` lama untuk `riau_2025-08-02_0700` masih menampilkan `FIRMS n=0`** karena dibuat sebelum perbaikan bug `*_5d.csv`; paket QGIS `anotasi_pilot_v2b\` (penanda `C, D, E`) sudah benar memuat **`155` titik**.
3. **Skrip `siapkan_pilot_anotasi_v2b.py` belum memakai GeoPackage (`.gpkg`)** melainkan **GeoJSON (`.geojson` EPSG:4326)** agar selaras dengan seluruh alat validasi/IAA repo yang ada tanpa ketergantungan GDAL/OGR.
4. **Tes:** `py_compile` lulus; `pytest eval/test_quicklook_v2.py eval/test_pilot_anotasi_v2b.py -v --basetemp=D:\TEMP\pytest_pilot_v2b` → **`11 passed, 1 warning in 14.19s`**.
5. **Hash SHA-256 terkunci (identik):** `uji_v1.json` (`aef42a02...58c7`), `latih_val_v1.json` (`35592fa9...f051`), `segmentasi_protokol.json` (`be7f0781...ed7fc`).
6. **Ruang disk `D:` tersisa:** `11,61 GiB`. PR dibuka dari cabang baru `laptop1/pilot-anotasi-v2b` (dari `origin/main` `150e923` yang sudah memuat PR #104 & #105 / `v0.178`), **tidak digabung**.
