# Kartu Dataset: SmokeViz uint8 Lossless Pack (2023)

> [!IMPORTANT]
> **Status Lisensi:** **BELUM DIVERIFIKASI**. Paket ini disusun secara lokal untuk keperluan evaluasi pembanding spasial pada proyek Upwind. Paket biner tidak dimasukkan ke dalam repositori git.

---

## 1. Asal Usul dan Sumber Data
- **Sumber Asli:** Bucket AWS S3 NOAA Open Data `noaa-gsl-experimental-pds`, direktori `SmokeViz/`.
- **Sumber Perolehan Lokal:** Salinan Google Drive dari akun pihak ketiga (**bukan sumber resmi langsung**, belum diverifikasi tanda tangan kriptografisnya dari NOAA). **[Asumsi]**
- **Sitasi Ilmiah:**
  > *SmokeViz: A Benchmark for Smoke Plume Segmentation from Geostationary Satellite Imagery*, NeurIPS 2025 Dataset and Benchmark Track. **[Literatur]**

---

## 2. Struktur Larik dan Format Paket
Paket disimpan di partisi penyimpanan lokal pada direktori `D:\smokeviz_pack\` dalam bentuk **16 berkas shard terkompresi** (`shard_0000.npz` s.d. `shard_0015.npz`) dan satu berkas indeks katalog [`index.json`](file:///D:/smokeviz_pack/index.json).

### Komposisi per Shard (`.npz`):
Setiap shard menampung sekitar 512 sampel tile citra satelit (shard terakhir 159 sampel; total 7.839 sampel) yang disusun terurut secara deterministik berdasarkan urutan `(satellite, start_time_utc, tile_id)`:

| Nama Larik | Tipe Data (dtype) | Dimensi (Shape) | Deskripsi Isi |
| :--- | :---: | :---: | :--- |
| `x` | `uint8` | `(M, 256, 256, 3)` | Kode piksel diskrit 8-bit hasil kuantisasi rasional ($k = \text{round}(x \times d)$). |
| `y` | `uint8` | `(M, 256, 256)` | Bitmask kebenaran 3-kanal (bit 0 = Heavy, bit 1 = Medium+, bit 2 = Light+). |
| `d` | `uint16` | `(M, 3)` | Penyebut rasional per kanal per tile ($1 \le d \le 255$). |
| `flag` | `uint8` | `(M, 3)` | `0` = rasional lossless murni; `1` = kanal semua-nol, konstan, atau kasus ambigu ($\gcd > 1$). |
| `meta` | `object` (JSON str) | `(1,)` | Metadata terstruktur per tile (nama berkas, satelit, waktu UTC, tile ID, scan ID). |

---

## 3. Aturan Rekonstruksi Nilai
Untuk mengembalikan citra ke nilai aproksimasi $x \in [0.0, 1.0]$:
- **Kanal Tidak Berflag (`flag == 0`):**
  $$x' = \frac{k}{d}$$
  Rekonstruksi ini bersifat **100% lossless** terhadap float64 asli dengan deviasi maksimum $\le 10^{-9}$ (terverifikasi empiris $0.0000$).
- **Kanal Berflag (`flag == 1`):**
  $$x' = \frac{k}{255.0}$$
  Kanal ini mencakup:
  1. **33 kanal semua-nol murni**: Seluruh piksel bernilai $0.0$ (galat rekonstruksi $0.000000$, bersifat lossless eksak).
  2. **4 kanal dengan faktor persekutuan $\gcd > 1$**: Dua kanal di antaranya memiliki galat $0.0$, sedangkan dua kanal lainnya memiliki galat riil maksimum $1.809955 \times 10^{-3}$ (rata-rata $1.217920 \times 10^{-8}$).
  3. Total kanal yang benar-benar lossy (galat $> 10^{-9}$) pada seluruh paket adalah **hanya 2 kanal dari 23.517 kanal (0,0085%)**, jauh di bawah ambang batas toleransi 0,1%.

### Status Potongan Kosong (Empty Tiles):
- **Jumlah potongan yang seluruh 3 kanalnya bernilai nol:** **0 potongan (0 / 7.839, 0,00%)**.
- Tidak ditemukan potongan kosong total karena 33 kanal semua-nol hanya terjadi pada kanal Ch2 (Blue) di malam hari atau tepi batas cakupan orbit satelit, sementara kanal Ch0 (Red) dan Ch1 (Green) tetap memuat sinyal data aktif.

### Rekonstruksi Mask Kebenaran (Truth):
Dari bitmask `y` (`uint8`), 3 tingkatan kepadatan asap diekstrak sebagai biner `{0, 1}`:
- **Kanal 0 (Asap Tebal / Heavy):** `ch0 = (y & 1) > 0`
- **Kanal 1 (Asap Sedang / Medium+):** `ch1 = ((y >> 1) & 1) > 0`
- **Kanal 2 (Seluruh Asap / Light+):** `ch2 = ((y >> 2) & 1) > 0`

Terverifikasi pada seluruh 7.839 sampel bahwa sifat kumulatif terpenuhi sempurna tanpa kecuali:
$$\text{ch0} \subseteq \text{ch1} \subseteq \text{ch2}$$

---

## 4. Batasan Kritis Dataset
1. **Spektrum Sempit (RGB Tunggal):** Hanya memuat kanal tampak spektrum merah, hijau, dan biru (True Color komposit). Tidak memuat kanal termal (B07 3,9 µm atau B13 10,4 µm) sehingga tidak dapat membedakan asap dari awan secara termal. **[Literatur]**
2. **Tanpa Dimensi Temporal:** Merupakan *snapshot* statis tunggal tanpa bingkai konteks temporal deret waktu ($t_0, t_{-10}, t_{-30}, t_{-40}$).
3. **Ketiadaan Georeferensi Spasial:** Berkas TIFF tidak memuat metadata koordinat geografis CRS, bounding box garis lintang/bujur, maupun proyeksi geosentrik bumi.
4. **Label Analis Kasar:** Label anotasi kebenaran berupa poligon kasar berskala makro di Amerika Utara, berbeda sifat dengan kabut asap kebakaran lahan gambut tropis di Indonesia. **[Asumsi]**
5. **Cakupan Waktu Terbatas:** Hanya mencakup sampel kejadian kebakaran tahun 2023 pada satelit GOES-16, GOES-17, dan GOES-18.
6. **Normalisasi Lokal per Potongan:** Nilai aslinya telah mengalami peregangan lokal per petak ($d \le 255$). Melalui rekonstruksi rasional, normalisasi per petak ini telah dibatalkan secara matematis untuk kanal tidak-flag.

---

## 5. Cara Memuat Paket di Python

```python
import os
import json
import numpy as np

pack_dir = r"D:\smokeviz_pack"

# 1. Buka indeks katalog
with open(os.path.join(pack_dir, "index.json"), "r", encoding="utf-8") as f:
    katalog = json.load(f)

print(f"Total sampel: {katalog['total_samples']} pada {katalog['total_shards']} shards")

# 2. Buka shard pertama
shard_path = os.path.join(pack_dir, katalog["shards"][0]["shard_file"])
with np.load(shard_path) as npz:
    x_uint8 = npz["x"]       # shape: (512, 256, 256, 3)
    y_bitmask = npz["y"]     # shape: (512, 256, 256)
    d_denom = npz["d"]       # shape: (512, 3)
    flag = npz["flag"]       # shape: (512, 3)
    meta = json.loads(str(npz["meta"]))

# 3. Rekonstruksi float sampel pertama
tile_idx = 0
x_float = x_uint8[tile_idx].astype(np.float64) / d_denom[tile_idx].astype(np.float64)
ch0_heavy = (y_bitmask[tile_idx] & 1).astype(np.int32)
ch1_medium = ((y_bitmask[tile_idx] >> 1) & 1).astype(np.int32)
ch2_light = ((y_bitmask[tile_idx] >> 2) & 1).astype(np.int32)

print(f"Sample 0: {meta[0]['rel_path']} | Satelit: {meta[0]['satellite']} | Scan ID: {meta[0]['scan_id']}")
```
