# Diagnosis Ketidaksepakatan Anotasi Gelombang 2 (`penganotasi_A` vs `penganotasi_B`, 2026-12-12)

Laporan ini mendiagnosis penyebab ketidaksepakatan antara `penganotasi_A` dan `penganotasi_B` pada paket anotasi gelombang 2 v2 secara *read-only* (tanpa mengubah label, tanpa pelatihan, dan tanpa aturan konsensus baru). Seluruh angka di bawah berstatus **[Terukur]** dari skrip pemindaian pergeseran (`eval.kesepakatan.geser_mask`), audit metadata berkas, dan statistik kanal komposit 8-bit `rgb.png` (R=B03, G=B02, B=B01). Hash SHA-256 `rgb.png` antara `penganotasi_A` dan `penganotasi_B` terbukti **identik 100%** pada keempat adegan.

---

## 1. Pemindaian Pergeseran (`dx, dy` pada `-25..+25` piksel, grid $0{,}01^\circ$)

Rujukan pergeseran sistematis raster lama vs terkoreksi di dokumentasi proyek (`docs/Pelajari.md`, `docs/laporan/2026-12-02_rencana-transfer-label-geolokasi.md`):
- **Kalteng:** $\Delta y \approx -9\text{ s.d. }-10$ px ($\approx 10\text{ km}$ ke utara).
- **Riau:** $\Delta x \approx -18$ px ($\approx 20\text{ km}$).

| Adegan | Pasangan | IoU `(0, 0)` | Puncak `(dx*, dy*)` | IoU Puncak | 3 Puncak Teratas `(dx, dy: IoU)` | Indikasi vs Pergeseran Raster Lama |
| :--- | :--- | :---: | :---: | :---: | :--- | :--- |
| `kalteng_2019-09-24` | A vs B | `0,0488` | `(1, 1)` | `0,0493` | `(1,1: 0,0493)`, `(2,1: 0,0493)`, `(3,1: 0,0492)` | **Dekat `(0,0)`** (bukan $\Delta y \approx -9\text{ s.d. }-10$); indikasi beda definisi/cakupan, bukan pergeseran raster lama |
| `kalteng_2019-09-24` | A vs A (kontrol) | `1,0000` | `(0, 0)` | `1,0000` | `(0,0: 1,0000)`, `(-1,0: 0,9657)`, `(1,0: 0,9657)` | Kontrol derau lulus |
| `kalteng_2023-10-02` | A vs B | `0,5276` | `(1, 0)` | `0,5285` | `(1,0: 0,5285)`, `(1,1: 0,5280)`, `(0,0: 0,5276)` | **Dekat `(0,0)`** (bukan $\Delta y \approx -9\text{ s.d. }-10$); selaras secara spasial |
| `kalteng_2023-10-02` | A vs A (kontrol) | `1,0000` | `(0, 0)` | `1,0000` | `(0,0: 1,0000)`, `(0,-1: 0,9565)`, `(0,1: 0,9565)` | Kontrol derau lulus |
| `riau_2019-08-12` | A vs B | `0,0089` | `(25, 25)` | `0,0489` | `(25,25: 0,0489)`, `(24,25: 0,0486)`, `(23,25: 0,0484)` | **Di tepi jendela pencarian `(25,25)`**, jauh dari $\Delta x \approx -18$; IoU tetap sangat rendah (`0,0489`), indikasi area yang ditandai berbeda, bukan pergeseran raster lama |
| `riau_2019-08-12` | A vs A (kontrol) | `1,0000` | `(0, 0)` | `1,0000` | `(0,0: 1,0000)`, `(-1,0: 0,9792)`, `(1,0: 0,9792)` | Kontrol derau lulus |

*(Catatan: pemindaian hanya bersifat observasi diagnostik; tidak ada pergeseran yang diterapkan ke label.)*

---

## 2. Audit Asal Berkas `penganotasi_B` yang Menyimpang (vs `penganotasi_A`)

| Adegan | Penganotasi | Berkas (relatif) | Waktu Modifikasi (WIB / UTC) | Fitur | BBox `[lon_min, lat_min, lon_max, lat_max]` | Konsistensi Grid |
| :--- | :--- | :--- | :--- | :---: | :--- | :--- |
| `kalteng_2023-10-02` | `penganotasi_A` | `.../kalteng_2023-10-02/kalteng_2023-10-02_anotasi_asap.geojson` | `2026-12-07 09:56:28 WIB` (`02:56:28 UTC`) | 8 | `[111.4279, -3.3520, 115.7677, -0.6656]` | Di dalam grid Kalteng (`109.8..116.2`, `-4.8..-0.2`) |
| `kalteng_2023-10-02` | `penganotasi_B` | `.../kalteng_2023-10-02/2019-10-02_anotasi_asap.geojson` | `2026-12-12 12:11:45 WIB` (`05:11:45 UTC`) | 12 | `[111.2606, -3.3505, 115.8850, -0.2080]` | Konsisten dengan `kalteng_2023-10-02` (sangat cocok dengan A, `IoU = 0,5276`; indikasi salah ketik tahun `2019` pada nama berkas) |
| `riau_2019-08-12` | `penganotasi_A` | `.../riau_2019-08-12/2019-08-12_anotasi_riau.geojson` | `2026-12-12 11:30:29 WIB` (`04:30:29 UTC`) | 4 | `[100.5536, -2.6330, 104.8585, 0.7616]` | Di grid Riau (`97.5..106.5`, `-2.6..2.4`), sedikit melewati selatan (`-2.6330`) |
| `riau_2019-08-12` | `penganotasi_B` | `.../riau/2019-08-12_anotasi_asap.geojson` | `2026-12-12 12:20:30 WIB` (`05:20:30 UTC`) | 2 | `[103.1084, -2.3315, 104.8324, -0.7147]` | Di dalam grid Riau; hanya diletakkan satu tingkat folder lebih atas |

Sebagai konteks waktu modifikasi berkas `penganotasi_B` lainnya: `kalteng_2019-09-24` (`2026-12-12 11:42:46 WIB`) dan `kalteng_2019-10-18` (`2026-12-12 11:49:25 WIB`). Seluruh 4 berkas `penganotasi_B` dimodifikasi berurutan pada pagi–siang `2026-12-12` (`11:42–12:20 WIB`), sedangkan `penganotasi_A` untuk 3 adegan Kalteng dimodifikasi pada `2026-12-07` (`08:43–09:56 WIB`) dan Riau pada `2026-12-12 11:30:29 WIB`.

---

## 3. Statistik Kecerahan Komposit RGB (`0–255`, Raster Terkoreksi `rgb.png`)

Hanya statistik deskriptif (tanpa kesimpulan otomatis). Pemetaan kanal: `R=B03`, `G=B02`, `B=B01`.

### 3.1 `kalteng_2019-09-24`

| Area | Piksel | `B03_R` mean ± std (`p10 / p50 / p90`) | `B02_G` mean ± std (`p10 / p50 / p90`) | `B01_B` mean ± std (`p10 / p50 / p90`) |
| :--- | :---: | :---: | :---: | :---: |
| `A saja` | `854` | `88,37 ± 29,49` (`60 / 78,5 / 132`) | `104,17 ± 27,54` (`77 / 96 / 144,7`) | `113,39 ± 25,72` (`87 / 106 / 151`) |
| `B saja` | `163.560` | `143,87 ± 48,59` (`82 / 140 / 212`) | `153,57 ± 42,72` (`101 / 150 / 213`) | `161,06 ± 39,84` (`111 / 158 / 217`) |
| `Irisan` | `8.428` | `117,72 ± 27,82` (`81 / 118 / 152`) | `132,76 ± 25,40` (`98 / 135 / 163`) | `140,48 ± 23,44` (`108 / 143 / 168`) |
| `Latar` | `121.558` | `75,77 ± 50,33` (`33 / 58 / 147`) | `87,75 ± 45,65` (`52 / 70 / 152`) | `96,06 ± 43,62` (`62 / 79 / 157`) |

### 3.2 `riau_2019-08-12`

| Area | Piksel | `B03_R` mean ± std (`p10 / p50 / p90`) | `B02_G` mean ± std (`p10 / p50 / p90`) | `B01_B` mean ± std (`p10 / p50 / p90`) |
| :--- | :---: | :---: | :---: | :---: |
| `A saja` | `52.730` | `71,50 ± 28,97` (`41 / 66 / 109`) | `80,95 ± 27,52` (`52 / 75 / 117`) | `89,02 ± 25,92` (`62 / 84 / 122`) |
| `B saja` | `9.395` | `48,08 ± 5,53` (`42 / 48 / 55`) | `59,41 ± 4,95` (`54 / 59 / 66`) | `67,63 ± 4,51` (`62 / 67 / 73`) |
| `Irisan` | `556` | `54,56 ± 8,79` (`45,5 / 53 / 65,5`) | `63,93 ± 8,68` (`56 / 62 / 76`) | `72,12 ± 7,71` (`65 / 70 / 83`) |
| `Latar` | `387.319` | `64,60 ± 49,96` (`26 / 44 / 143`) | `78,36 ± 45,14` (`45 / 60 / 148`) | `87,56 ± 43,31` (`56 / 70 / 154`) |

---

## 4. Panel Visual Lokal (Di Luar Git)

Empat panel komposit `rgb.png` dengan kontur `penganotasi_A` (sian), `penganotasi_B` (magenta), dan tumpang tindih batas (kuning) serta berkas ringkasan JSON mentah disimpan di luar repositori pada folder lokal `laporan_lokal/anotasi_g2/diagnosis/`:
- `kalteng_2019-09-24_kontur_A_vs_B.png`
- `kalteng_2019-10-18_kontur_A_vs_B.png`
- `kalteng_2023-10-02_kontur_A_vs_B.png`
- `riau_2019-08-12_kontur_A_vs_B.png`
- `diagnosis_g2.json`

---

## 5. Rekomendasi untuk Pemilik (Tidak Dikerjakan di PR Ini)

**Ya**, kedua adegan **`kalteng_2019-09-24`** dan **`riau_2019-08-12`** sangat disarankan menjalani **sesi adjudikasi bersama** antara `penganotasi_A` dan `penganotasi_B` (tanpa mengubah aturan konsensus secara retroaktif sebelum sesi dilakukan) dengan kriteria:
1. **Batas pemisah asap vs awan cerah / kabut merata (`kalteng_2019-09-24`):** karena area `B saja` sangat luas (`163.560` px) dan jauh lebih terang (`B03_R p90 = 212`, `B01_B p90 = 217`), periksa bersama pada lapisan `awan_dingin.png` dan `tb13.png` apakah area yang ditandai B mencakup awan atau kabut latar yang tidak termasuk kriteria asap aktif.
2. **Batas minimum asap tipis & lokasi gumpalan (`riau_2019-08-12`):** area `B saja` (`9.395` px) memiliki kecerahan rendah dan sangat sempit (`B03_R std = 5,53`, `p50 = 48`), sementara `A saja` (`52.730` px) jauh lebih luas dan lebih terang (`B03_R p50 = 66`); perlu verifikasi visual berdampingan pada panel kontur untuk menyamakan definisi kabut tipis vs permukaan gelap/vegetasi/bayangan.
3. **Konfirmasi adegan negatif (`kalteng_2019-10-18`):** tinjau 1 poligon kecil (`46` px) milik B terhadap keputusan negatif A.
4. **Koreksi administratif paket B (oleh pemilik/penganotasi):** pastikan nama berkas `2019-10-02_anotasi_asap.geojson` di folder `kalteng_2023-10-02` dan lokasi berkas Riau di luar subfolder dirapikan sebelum dipakai sebagai paket resmi.

---

## Koreksi (Erratum Konvensi `ragu=1`, 2026-12-12)

Bagian ini ditambahkan sebagai erratum (tanpa mengubah teks riwayat di atas):

- Angka kesepakatan `v2` yang dirujuk di dokumen ini dihitung dengan fitur `ragu=1` diperlakukan sebagai **asap** (`abaikan_ragu=False`), tidak sesuai dengan konvensi proyek di `eval/konsensus.py` (`ragu=255`).
- **Angka `v2` menurut konvensi proyek:**
  - `kalteng_2019-09-24`: fitur `penganotasi_B` indeks `2` (`162.532 px`) bertanda `ragu=1` → IoU asap pasti = **`0,8174`** (bukan `0,0488`).
  - `riau_2019-08-12`: seluruh `4` fitur `penganotasi_A` (`53.286 px`) bertanda `ragu=1` → `penganotasi_A` tidak memiliki asap pasti (`0 px`), **IoU tak terdefinisi** (bukan `0,0089`).
  - `kalteng_2023-10-02`: tidak ada fitur `ragu=1`; tidak berubah (`IoU = 0,5276`).
- Dengan demikian, tafsir **"beda definisi asap"** pada diagnosis di atas sebagian besar merupakan **artefak konvensi `ragu=1`** (yang ikut memasukkan poligon ragu ke topeng asap). Meski demikian, **pengecualian adegan `riau_2019-08-12` tetap berlaku** berdasarkan pemeriksaan citra oleh pemilik (asap tipis dan tidak terlihat pada komposit).
