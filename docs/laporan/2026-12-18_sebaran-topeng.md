# Analisis Sebaran Topeng Asap: Jarak Sentroid–Tepi Hulu vs `d_maks` (Studi Kasus G2 v3)

Tanggal laporan: `2026-12-18`  
Sumber data yang dianalisis: [`web/public/hulu/studi_kasus_g2.json`](../../web/public/hulu/studi_kasus_g2.json)  
Implementasi acuan yang diperiksa (tanpa diubah): [`pipeline/smoke_to_source.py`](../../pipeline/smoke_to_source.py)

---

## 1. Titik Acuan Perhitungan Jarak di `pipeline/smoke_to_source.py`

Berdasarkan pembacaan langsung [`pipeline/smoke_to_source.py`](../../pipeline/smoke_to_source.py):

- **Ekstraksi titik tepi dan sentroid (`ekstrak_titik_asap_dari_topeng`, baris `172–201`; `ekstrak_titik_asap_dari_geojson`, baris `225–283`):** Dari topeng biner grid `0,01°` atau poligon GeoJSON, fungsi mengekstrak satu koordinat `sentroid_asap` (rerata posisi piksel asap atau sentroid cincin poligon) dan daftar seluruh titik tepi `titik_tepi`.
- **Pemilihan satu titik ekstrem hulu (`cari_tepi_hulu`, baris `286–312`):** Dari `titik_tepi`, dipilih **satu** titik `tepi_hulu` dengan proyeksi maksimum searah ASAL angin relatif terhadap `sentroid_asap`.
- **Perhitungan jarak & sudut kandidat (`peringkat_hotspot_hulu`, baris `364`, `407`, `425–427`):** Untuk setiap titik panas kandidat, `jarak_dan_bearing_wgs84(tepi_hulu[0], tepi_hulu[1], lat, lon)` menghitung jarak geodesik WGS84 (*Vincenty inverse*) **terhadap satu titik tunggal `tepi_hulu`**, bukan terhadap `sentroid_asap` dan bukan jarak terdekat ke gugus piksel topeng.

Konsekuensi geometrisnya: apabila topeng asap memuat banyak gumpalan terpisah atau positif palsu awan yang tersebar jauh dari pusat gumpalan, `tepi_hulu` ditarik ke piksel ekstrem terjauh di sisi asal angin, menjauh dari `sentroid_asap`.

---

## 2. Pengukuran Jarak Sentroid–Tepi Hulu vs `d_maks` pada `studi_kasus_g2.json` `[Terukur]`

Dihitung menggunakan `pipeline/smoke_to_source.py::jarak_dan_bearing_wgs84` langsung atas `sentroid_asap` dan `tepi_hulu` yang tersimpan pada [`web/public/hulu/studi_kasus_g2.json`](../../web/public/hulu/studi_kasus_g2.json):

| Adegan (`scene_id`) | Waktu Citra (UTC) | `sentroid_asap` (lat, lon) | `tepi_hulu` (lat, lon) | Luas Topeng (`smoke_pixels` / km²) | Angin 10 m (`arah_asal` / laju) | Jarak Sentroid–Tepi Hulu (km) | `d_maks_km` (km) | Status (`jarak > d_maks`) | Kandidat Lolos |
| :--- | :--- | :--- | :--- | :--- | :--- | ---: | ---: | :--- | ---: |
| `kalteng_2019-09-24` | `2019-09-24T03:00:00Z` | `-2,06107`, `114,13627` | `-2,415`, `115,375` | `8.428` px (`10.366,44` km²) | `75°` / `10,0` km/h | **`143,2402`** (`143`) | `120,0` (`120`) | **Melebihi** (`+23,24` km; `1,19×`) | `22` / `3.402` |
| `kalteng_2023-10-02` | `2023-10-02T03:00:00Z` | `-1,95936`, `114,66165` | `-2,605`, `115,555` | `18.373` px (`22.598,79` km²) | `148°` / `4,7` km/h | **`122,3558`** (`122`) | `56,4` (`56`) | **Melebihi** (`+65,96` km; `2,17×`) | `6` / `1.676` |

---

## 3. Kesimpulan Jujur

1. **Kedua adegan studi kasus G2 v3 melampaui `d_maks`:** Jarak geodesik antara `sentroid_asap` dan `tepi_hulu` adalah `143 km` vs `d_maks = 120 km` pada `kalteng_2019-09-24`, serta `122 km` vs `d_maks = 56 km` pada `kalteng_2023-10-02`.
2. **Makna batas ini:** Ketika jarak sentroid–tepi hulu melebihi jangkauan transpor `d_maks` yang dipakai modul peringkat itu sendiri (`v × 12 jam`), satu titik acuan `tepi_hulu` tidak lagi mewakili satu gumpalan asap tunggal melainkan tepi terluar dari topeng yang tersebar (beberapa gumpalan terpisah atau bercampur awan). Pada kondisi tersebut, **peringkat kandidat di sekitar satu titik ekstrem tidak dapat diartikan sebagai sumber bermakna** dan wajib memicu peringatan kuning di antarmuka web.
3. **Bukan atribusi kausal maupun evaluasi akurasi sumber:** Temuan ini semata-mata pemeriksaan konsistensi geometris antara ukuran sebaran topeng dan `d_maks` pada JSON yang ada; tidak ada klaim penyebab kebakaran maupun kebenaran dasar *burn scars*.
