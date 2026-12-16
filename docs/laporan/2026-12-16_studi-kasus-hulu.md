# Studi Kasus Kualitatif Peringkat Titik Panas Hulu Asap G2 (`2026-12-16`)

Dokumen ini mencatat implementasi modul inti murni [`pipeline/smoke_to_source.py`](../../pipeline/smoke_to_source.py), hasil pengujian sintetis *offline* (`eval/test_smoke_to_source.py`), serta **studi kasus kualitatif** pada dua adegan Gelombang 2 terkurasi berkategori positif asap pasti (`kalteng_2019-09-24` dan `kalteng_2023-10-02` dari `dataset_g2_v3`). Keluaran mentah JSON, respons API Open-Meteo mentah, dan gambar visual overlay disimpan di **folder `laporan_lokal/hulu` (luar git)**; ringkasan JSON statis tanpa raster untuk tampilan dasbor disimpan pada [`web/public/hulu/studi_kasus_g2.json`](../../web/public/hulu/studi_kasus_g2.json).

---

## 1. Ringkasan Desain, Celah yang Diisi `[Asumsi]`, dan Parameter Terkunci

Dokumen acuan awal [`docs/DESAIN_TITIK_PANAS_HULU.md`](../DESAIN_TITIK_PANAS_HULU.md) belum merinci: (1) definisi koordinat geografis "tepi hulu" dari topeng grid, (2) jarak maksimum dinamis berbasis laju angin dikali durasi transpor, (3) pemakaian jarak elipsoid geodesik WGS84 penuh alih-alih aproksimasi Euclidian bidang, (4) jendela waktu dua arah (`±12 jam`), dan (5) bentuk normalisasi skor multiplikatif serta keterbatasan lapisan gambut.

Untuk mengisi celah tersebut tanpa penyetelan di data studi kasus, modul inti mengunci definisi berikut (`[Asumsi]`):

- **Arah gerak asap:** $\theta_{\text{gerak}} = (\theta_{\text{asal\_angin}} + 180^\circ) \bmod 360^\circ$.
- **Titik acuan asap (`sentroid` dan `tepi_hulu`):** Dari topeng biner konsensus (`label == 1`, grid $0{,}01^\circ$, `460x640`, `pgw = [0.01, 0, 0, -0.01, 109.805, -0.205]`), diekstrak piksel tepi 4-tetangga dan dipilih **`tepi_hulu`** yang memiliki proyeksi maksimum ke vektor arah ASAL angin (koreksi $\cos(\text{lat})$). Titik `tepi_hulu` dipakai sebagai titik acuan *bearing* dan jarak ke kandidat hotspot.
- **Filter kandidat:** Hotspot lolos bila seluruhnya terpenuhi:
  1. Selisih waktu terhadap waktu citra UTC berada di dalam `±jendela_waktu_jam`.
  2. Selisih sudut terpendek (`[0, 180]` dengan *wrap-around* $0^\circ/360^\circ$) antara *azimuth* geodesik (`tepi_hulu` → hotspot) dan arah ASAL angin $\le \Delta\theta$.
  3. Jarak geodesik WGS84 (*Vincenty inverse*) $\le d_{\max} = \max(0,\ v_{\text{angin}}) \times T$.
- **Formula skor eksperimental:** $\text{skor} = (\text{FRP} / \text{FRP}_{\max}) \times \cos(\Delta\theta_i) \times \exp(-d_i / d_{\text{skala}})$, terurut menurun.
- **Lapisan gambut (`is_peat`):** Diisi `False` pada studi kasus karena format spasial peta gambut proyek belum diverifikasi `[Asumsi]`.

| Parameter Terkunci (`PARAMETER_HULU_DEFAULT`) | Nilai | Keterangan |
| :--- | :---: | :--- |
| `delta_theta_deg` ($\Delta\theta$) | `45.0°` | Setengah bukaan kerucut dari arah ASAL angin |
| `durasi_transport_jam` ($T$) | `12.0 jam` | Pengali kecepatan angin untuk $d_{\max} = v \times T$ |
| `skala_jarak_km` ($d_{\text{skala}}$) | `20.0 km` | Skala peluruhan jarak eksponensial `[Asumsi]` |
| `jendela_waktu_jam` | `±12.0 jam` | Rentang waktu hotspot UTC terhadap waktu citra |
| `method_version` | `smoke_to_source_v0.1_eksperimental` | Pengenal versi metode pada `RankedSource` |

---

## 2. Sumber Data & Verifikasi Dokumentasi (`2026-12-16`)

- **Area Asap (Himawari-8/9 -> Konsensus G2 v3):** Topeng `label == 1` dirakit ulang menjadi mozaik `460x640` dari `dataset_g2_v3` (georeferensi terkoreksi `pipeline/navigasi_ahi.py`). Atribusi JMA/NOAA via AWS Open Data sesuai [`THIRD_PARTY_NOTICES.md`](../../THIRD_PARTY_NOTICES.md).
- **Titik Panas (NASA FIRMS Cache Lokal):** Karena kedua adegan berasal dari tahun `2019` dan `2023` (pra-2025), skrip mematuhi aturan sumber historis **`VIIRS_SNPP_SP`** menggunakan cache lokal `kalteng_VIIRS_SNPP_SP_2019-09-22_5d.csv` (`12.516` baris) dan `kalteng_VIIRS_SNPP_SP_2023-09-28_5d.csv` (`8.527` baris). Atribusi NASA LANCE FIRMS sesuai `THIRD_PARTY_NOTICES.md`.
- **Angin (Open-Meteo Historical Weather / Archive API):**
  - Dokumentasi resmi <https://open-meteo.com/en/docs/historical-weather-api> dibuka langsung pada `2026-12-16` (`HTTP 200`), mengonfirmasi *endpoint* `https://archive-api.open-meteo.com/v1/archive`, variabel per jam `wind_speed_10m` (`wind_speed_unit=kmh`), `wind_direction_10m` (`°`, arah ASAL angin per `Meteorology.swift`), serta `timezone=UTC`. **[Literatur]**
  - Atribusi wajib Open-Meteo (**CC BY 4.0**): `<a href="https://open-meteo.com/">Weather data by Open-Meteo.com</a>`.

---

## 3. Hasil Terukur Studi Kasus (`[Terukur]`)

### 3.1 Ringkasan Kondisi Angin, Area Asap, dan Penyaringan per Adegan

| Metrik | `kalteng_2019-09-24` (`03:00 UTC`) | `kalteng_2023-10-02` (`03:00 UTC`) |
| :--- | :---: | :---: |
| Piksel asap pasti (`label == 1`) | `8.428` px (`~10.366,44 km2`) | `18.373` px (`~22.598,79 km2`) |
| Sentroid asap (`lat`, `lon`) | `(-2.06107, 114.13627)` | `(-1.95936, 114.66165)` |
| Tepi hulu terpilih (`lat`, `lon`) | `(-2.41500, 115.37500)` | `(-2.60500, 115.55500)` |
| Angin 10 m Open-Meteo Archive (`03:00 UTC`) | **`10,0 km/h`** dari **`75°`** (gerak asap `255°`) | **`4,7 km/h`** dari **`148°`** (gerak asap `328°`) |
| Elevasi / grid Open-Meteo terdekat | `39,0 m` (`-2.0738, 114.1673`) | `27,0 m` (`-1.9332, 114.6301`) |
| Batas jarak hulu ($d_{\max} = v \times 12\text{ jam}$) | `120,0 km` | `56,4 km` |
| Total hotspot CSV cache | `12.516` | `8.527` |
| Lolos jendela waktu (`±12 jam UTC`) | `3.402` (`9.114` ditolak luar jendela) | `1.676` (`6.851` ditolak luar jendela) |
| Ditolak luar sektor sudut (`±45°`) / luar $d_{\max}$ | `3.380` sudut / `0` jarak | `1.666` sudut / `4` jarak |
| **Kandidat hulu lolos** | **`22` kandidat** | **`6` kandidat** |

### 3.2 Kandidat Peringkat Teratas — `kalteng_2019-09-24` (6 teratas dari 22 kandidat)

| Peringkat | ID Hotspot (`VIIRS_SNPP_SP`) | Jarak ke Tepi Hulu (km) | Bearing (°) | Selisih Sudut (°) | FRP (MW) | $\Delta t$ (jam UTC) | Skor Eksperimental |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| 1 | `hp_kalteng_2019-09-24_04580` | `2,11` | `35,2` | `39,8` | `7,26` | `-9,58` | `0,690915` |
| 2 | `hp_kalteng_2019-09-24_04586` | `2,51` | `30,9` | `44,1` | `7,26` | `-9,58` | `0,633043` |
| 3 | `hp_kalteng_2019-09-24_04585` | `2,75` | `41,2` | `33,8` | `1,63` | `-9,58` | `0,162666` |
| 4 | `hp_kalteng_2019-09-24_04588` | `3,41` | `45,0` | `30,0` | `1,57` | `-9,58` | `0,157910` |
| 5 | `hp_kalteng_2019-09-24_04590` | `4,07` | `47,5` | `27,5` | `1,26` | `-9,58` | `0,125593` |
| 6 | `hp_kalteng_2019-09-24_04676` | `36,48` | `39,4` | `35,6` | `2,38` | `-9,58` | `0,042996` |

### 3.3 Seluruh Kandidat — `kalteng_2023-10-02` (6 kandidat)

| Peringkat | ID Hotspot (`VIIRS_SNPP_SP`) | Jarak ke Tepi Hulu (km) | Bearing (°) | Selisih Sudut (°) | FRP (MW) | $\Delta t$ (jam UTC) | Skor Eksperimental |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| 1 | `hp_kalteng_2023-10-02_06635` | `30,26` | `123,8` | `24,2` | `34,10` | `+2,35` | `0,200935` |
| 2 | `hp_kalteng_2023-10-02_06704` | `32,42` | `106,8` | `41,2` | `10,28` | `+2,35` | `0,044866` |
| 3 | `hp_kalteng_2023-10-02_06706` | `32,36` | `106,6` | `41,4` | `9,49` | `+2,35` | `0,041418` |
| 4 | `hp_kalteng_2023-10-02_06469` | `44,46` | `139,5` | `8,5` | `8,51` | `+2,35` | `0,026732` |
| 5 | `hp_kalteng_2023-10-02_06516` | `48,11` | `129,9` | `18,1` | `10,26` | `+2,35` | `0,025800` |
| 6 | `hp_kalteng_2023-10-02_06702` | `34,21` | `106,1` | `41,9` | `4,66` | `+2,35` | `0,018379` |

*(Catatan inspeksi: pada `kalteng_2019-09-24`, seluruh 5 kandidat teratas berada ~`2,1–4,1 km` di timur-laut `tepi_hulu` dan terdeteksi pada lintasan VIIRS `9,58 jam` sebelum citra; sedangkan pada `kalteng_2023-10-02`, kandidat teratas berjarak `30,26 km` di tenggara `tepi_hulu` dari lintasan `2,35 jam` setelah citra. Ribuan hotspot lain pada hari yang sama terletak di luar sektor hulu `±45°` relatif terhadap titik `tepi_hulu` tersebut.)*

---

## 4. Keterbatasan Wajib dan Kehati-hatian Interpretasi

1. **Tidak ada kebenaran dasar (*ground truth*) sumber penyulut:** Studi kasus ini menghasilkan peringkat **KANDIDAT**, **bukan atribusi kausal** dan **bukan ukuran akurasi**.
2. **Angin permukaan `10 m` belum tentu mewakili ketinggian gumpalan asap:** Gumpalan asap kebakaran gambut tebal dapat terangkat ke lapisan atmosfer lebih tinggi (*plume height* / 850 hPa) yang memiliki arah dan kecepatan angin berbeda dari angin permukaan `10 m` Open-Meteo.
3. **Keterbatasan lintasan satelit polar VIIRS:** Satelit VIIRS hanya melintas `~2` kali per hari, sehingga waktu deteksi titik panas (`-9,58 jam` atau `+2,35 jam`) tidak bersamaan dengan waktu pemindaian citra Himawari (`03:00 UTC`), serta api kecil dapat tertutup asap tebal atau awan pada saat lintasan.
4. **Ukuran sampel hanya `2` adegan Kalimantan Tengah:** Hasil ini tidak dapat digeneralisasi ke wilayah Riau, musim berbeda, atau kondisi angin lemah/berubah-ubah tanpa evaluasi kuantitatif tambahan (*burn scars* dan perbandingan *baseline*).
5. **Penggunaan satu titik `tepi_hulu` untuk asap multi-kluster:** Pemilihan satu piksel ekstrem dari keseluruhan topeng asap berarti titik panas yang berada di hulu gumpalan terpisah di sebelah barat tidak masuk kerucut tunggal dari `tepi_hulu` timur, yang memengaruhi jumlah kandidat tereliminasi sudut (`3.380` / `1.666`).
