# Reviu independen: `laptop1/p3a-fisik` dan `laptop1/anotasi-paket`

Pereviu: agen OpenCode (model GLM, sesi baru, tidak membaca percakapan penulis). Laptop-1.
Dokumen ini mengikuti template bagian 11 `docs/KONTEKS_DAN_LANGKAH.md`. Nada ketat; tanpa pujian.

---

## A. Tugas dan cabang

- Tugas: "reviu cabang laptop1/p3a-fisik" dan "reviu cabang laptop1/anotasi-paket" (protokol bagian 9: hanya-baca, worktree terpisah, jalankan ulang uji, laporan `docs/reviu/`).
- Cabang yang direviu:
  - `laptop1/p3a-fisik`, ujung `ba22514` (basis `ed1f271` pada `laptop1/roadmap`).
  - `laptop1/anotasi-paket`, ujung `5064f3c` (dibangun di atas `c7d2b02`, yang memuat `ba22514`).
  Worktree: `review_main` (origin/main, `14871cb`) untuk dokumen, `review_p3a`, `review_anotasi`. Semua di `C:\Users\ADMIN\<nama>`, di luar repo kerja.
- Lingkungan pereviu: Windows/PowerShell; Python 3.14.7; numpy 2.5.2; Pillow 13.0.0. Data hanya dibaca dari `D:\upwind_data` (read-only); `D:\upwind_data\dataset_p3a_fisik` (112 `.npz` + `dataset_index.json`) dan `D:\upwind_data\noaa-himawari8\asap_2019-09-14` (HSD `.DAT.bz2`).
- Keterbatasan alat: **QGIS tidak terpasang di laptop pereviu**, sehingga pengujian visual QGIS tidak dapat dijalankan (lihat bagian D).

## B. Perintah yang dijalankan dan keluaran penting

Semua perintah di bawah dijalankan sendiri oleh pereviu, bukan dikutip dari laporan penulis.

### B.1 Uji ulang resmi (cabang p3a-fisik)

```
python eval\test_split_integrity.py
python eval\uji_dataset_p3a.py D:\upwind_data\dataset_p3a_fisik
python eval\uji_nilai_fisik.py D:\upwind_data\dataset_p3a_fisik
```

- `test_split_integrity.py`: lulus. Kasus valid lolos; uji penolakan kebocoran berhasil mendeteksi pelanggaran
  `[DATA_LEAKAGE_GAGAL] ... ['2019-09-14']`; mode Leave-One-Event-Out (gap <= 3 hari) menghasilkan **5 fold kejadian**:
  Event_1 2019-01-15, Event_2 2019-09-05, Event_3 2019-09-12 sd 2019-09-14 (4 adegan), Event_4 2019-10-15, Event_5 2026-10-23.
- `uji_dataset_p3a.py`: **112 potongan** (Kalteng 48, Riau 64), 14 per adegan, rata-rata fraksi awan dingin 17,72%; bentuk tumpukan H8 vs H9: fitur `(15, 256, 256)` float32, mask `(256, 256)`, dinyatakan identik oleh uji; pereviu memastikan sendiri bentuknya satu per satu (sama).
- `uji_nilai_fisik.py`: rentang global 15 kanal, antara lain `t0_B01_albedo` 0,0669–1,1618; `t0_B13_TB_kelvin` 193,52–317,87 K; `t0_B07_TB_kelvin` 242,63–399,57 K. Tidak ada nilai tidak wajar (mis. TB ~40 K milik piksel sentinel) maupun albedo puluhan.

### B.2 Rumus kalibrasi (A1) — diperiksa dengan rekomputasi mandiri

Pereviu menulis parser HSD, proyeksi, Planck, dan resampling sendiri di
`C:\Users\ADMIN\AppData\Local\Temp\opencode\reviu\recompute_patch.py` (tidak memanggil fungsi pipeline;
parser disandingkan dengan parser p3a hanya untuk debug alignment, hasilnya identik byte; offset data mentah =
`total_header_length` = 2083, dibaca sendiri di u32 offset 70).

- Albedo: `max(0, (count·gain+off)·c' )` dengan konstanta blok 5 B01: `gain=0.3773583529411764`, `off=-7.547167058823528`, `c'=0.00155882409792408`. Sumber [Literatur] hubungan count→radiance dan radiance→albedo: JMA AHI HSD blok 5 (kepala blok kalibrasi); struktur parser meniru satpy `ahi_hsd.py` (Apache-2.0).
- TB: kebalikan Planck pada cwl (B13 `10.4073 um`), bentuk `T = a1/ln(1 + b1/(R·1e6))` — setara dengan pipeline `tb_ir`.
- Hasil rekomputasi sel laut kecil (lat −2,95..−3,05, lon 115,95..116,05, t0 B13 R20):
  `min=296.20 mean=299.50 max=301.98 K`. Satuan radiance header diperlakukan W/(m²·sr·um) — konsisten, karena kebalikan Planck SI menghasilkan rentang TB laut yang wajar hanya pada satuan itu [Asumsi].
- **Polinomial header AHI (IRCAL c0/c1/c2 B13: −0,11613, 1,00099, −1,7696e−06) menghasilkan TB ≈ 6 K bila diterapkan langsung
  pada radiance skala hasil gain/offset; selisih vs kebalikan Planck maksimum 304 K (mean 284 K) dalam krop.** Pipeline
  TIDAK memakai polinomial ini, jadi bukan cacat pipeline, tapi satuan blok IRCAL tidak cocok dengan satuan gain/offset
  yang dipakai pipeline — perlu penjelasan sebelum P4 (lihat D dan G).

### B.3 Piksel invalid (A2)

- `count_value_error_pixels = 65535`, `count_value_outside_scan_pixels = 65534` terbaca di header; `pembuat_dataset.py`
  **tidak memfilter** kedua nilai (grep `count_err|count_out|c_out|65534|65535` di `pipeline/` dan `eval/` = tanpa hasil).
- Krop p05 (t0 B01 R10 dan B13 R20 kalteng): piksel `>= 65500` = **0**; TB minimum krop 289,6 K; albedo maksimum krop 0,55–0,61.
- Statistik global dataset: `B13 min 193,5 K, B01 max 1,1618` — konsisten tanpa contaminasi sentinel (sentinel akan menghasilkan TB ≈ 40 K atau albedo ≈ 38).
- Status: risiko tercatat; tidak ada kontaminasi di krop yang diuji; krop lain tidak diuji satu per satu (lihat D).

### B.4 Normalisasi data-dependen per potongan (A3)

```
Select-String pipeline\*.py -Pattern "percentile|np.clip|\.min\(\)|\.max\(\)"
Select-String eval\*.py     -Pattern "percentile|np.clip|\.min\(\)|\.max\(\)"
```

Pemanggilan percentile/clip hanya berada di modul **render**: `kotak_fm1.py:113,114,135-136`, `olah_himawari_fm1.py:138-220`,
`render_adegan.py:195-229` (semuanya pembuat PNG tampilan). `pembuat_dataset.py` dan skrip eval tidak memulai peregangan
per potongan; satu-satunya `np.maximum(0, rad*c')` adalah pencegat satuan, bukan skala data-dependen. B01 dataset max 1,1618 (>1)
juga bukti tidak ada clipping ke [0,1]. **Lulus.**

### B.5 Uji kecil kebocoran LOEO (A4)

```
python -c "from test_split_integrity import verifikasi_integritas_split; verifikasi_integritas_split(
['patch_asap_2019-09-14_kalteng_p00','patch_asap_2019-09-12_riau_p01'],
['patch_asap_2019-09-14_kalteng_p00','patch_asap_2019-09-14_0600_riau_p03'])"
```

→ **ditolak** dengan: `[DATA_LEAKAGE_GAGAL] Pelanggaran aturan pembagian per HARI! ... ['2019-09-14']`. Dua potongan satu
kejadian di sisi berbeda **ditolak**, sesuai syarat reviu. Kebocoran potensial lain (potongan tumpang tindih spasial antar
potongan → selalu satu tanggal → selalu satu sisi) tidak ditemukan; pengelompokan per tanggal membuat potongan overlap
spasial ujung-ujungnya di fold yang sama.

### B.6 Kewajaran fisik (A5)

Diukur langsung dari 112 `.npz` (`cek_dataset.py` di temp pereviu):

- TB13 laut Kalteng (lat −4,05..−4,75, lon 114,1..116,1, 16 potongan): mean 292,46 K, min 254,46, max 301,17.
  Angka harapan laut tropis 295–303 K [Asumsi] — **terpenuhi sebagian**: mean tertekan oleh bercak awan dingin di area uji.
- Awan dingin (TB13 < 265 K, 76 potongan): mean albedo B01 **0,436** (max 0,692). Untuk awan tebal tropis, rentang umum 0,5–0,9 [Asumsi]; angka terukur di sisi rendah, konsisten dengan ketiadaan koreksi cos(SZA) (lihat A7).
- Kumulus hangat (TB13 > 272 K & B01 > 0,45, 102 potongan): median TB13 = 285,23 K — dekat suhu laut tropis, masuk akal.
- TB13 minimum per adegan: asap_2019-09-14 208,8 K; awan_2019-01-15 199,5 K; bersih_2019-10-15 199,8 K; terkini_2026-10-23 193,5 K — tepi atas awan kumulonimbus, wajar [Asumsi].

### B.7 Hitung ulang satu patch dari .DAT.bz2 mentah (A6)

Patch: `patch_asap_2019-09-14_kalteng_p05` (bbox 113,64..116,2, −4,8..−2,24; row_slice 204:460, col_slice 384:640).

Tahap 1 — crop dibuat dengan pencarian biner mandiri dengan forward-map pereviu (bisection forward map):
mean|selisih| albedo 0,034–0,048, TB 1,5–2,8 K; pergeseran integer terbaik dy≈10..12, dx≈−10..9 → residual 0,014–0,028 albedo / 0,47–1,0 K, korelasi B01 ~0,51 vs B04/TB13 ~0,83. Pergeseran besar ini terbukti berasal dari perbedaan BATAS CROP (semantik `potong_lalo` pakai `int(inv_px)` di sudut), bukan beda konten.

Tahap 2 — crop persis semantik `potong_lalo`: `int(inv_px(latN,lonW))..int(inv_px(latS,lonE))` inklusif (`recompute_intinv.py`):

| kanal | mean selisih | korelasi | best-shift (dy,dx) | mean setelah geser |
|---|---|---|---|---|
| t0 B01–B03 (R10) | 0,0125–0,0142 albedo | 0,906–0,919 | (1,0) | **0,00126–0,00144** |
| B04 (R20) [semua waktu] | 0,016 albedo | 0,982 | (2,0) | **0,00162–0,00171** |
| B03 (konteks, R20) | 0,0115–0,0120 | 0,946–0,948 | (2,0) | **0,00118–0,00125** |
| B13 TB (semua waktu) | 0,46–0,52 K | 0,978–0,979 | (2,0) | **0,046–0,052 K** |
| t0 B07 TB | 0,95 K | 0,958 | (2,0) | 0,094 K (max 44,6 K di satu piksel api panas) |

Interpretasi: nilai fisik dan urutan piksel rekomputasi mandiri **sama dengan npz setelah geseran 1–2 baris kolom**
(≈0,01–0,02 derajat ≈ 1–2 km) dan perbedaan pembulatan batas potongan. Residual setelah geser ~0,001 albedo / <0,1 K
— setara kabut pembulatan float32 + interpolasi. Bukan cacat rumus; temuan kecil adalah **geolokasi menyimpang sub-piksel
terhadap kotak yang tertulis di meta** (lihat G). Ukuran krop mandiri vs krop gaya `int(inv_px)` berbeda sampai ~8 baris pada
satu sudut (R20: 2762..3018 vs 2761..3010); proyeksi forward pereviu dan inverse pipeline cocok dalam ±1 piksel pada sudut krop.

### B.8 Risiko albedo tanpa cos(SZA) dan t0 tajam vs konteks buram (A7)

- Batas pencarian SZA dataset: 6,7°–43,7°; `1/cos(SZA)` = 1,007–1,382. Tanpa koreksi, albedo dua adegan dengan SZA berbeda 40° bisa beda sampai **37% relatif** untuk permukaan yang sama [Literatur definisi albedo TOA; rentang terukur di dataset].
- Albedo B01 laut Kalteng per tanggal (terukur): 2019-01-15 0,3071; 2019-09-05 0,2217; 2019-09-12 0,2752; 2019-09-14 0,2764; 2019-10-15 0,3207; **2026-10-23 (H9) 0,4101**. Selisih antarsatelit (H9 vs H8 2019) pada laut sampai ~+90% — indikasi kesetaraan radiometrik lintas satelit belum ditangani [Literatur belum dibuka; angka dari pereviu sendiri]. Catatan: angka per tanggal menggabungkan efek SZA, sehingga tidak bisa dipisah murni per penyebab di titik ini.
- Rasio gradien B03 t0 (R10, H8) terhadap konteks t−40m (R20): median 1,87x (H8); adegan H9 2026-10-23, t0 B03 R05
  → rasio 1,09x (konteks juga R05). Artinya konteks H8 2019 sistematis lebih buram daripada t0 — tekstur salah bisa bocor
  ke model sebagai penanda satelit/waktu, bukan asap (lihat G.1).

### B.9 Paket anotasi (cabang anotasi)

- **B1 .pgw** `rgb.pgw` (3 adegan sama): `0.01 / 0.0 / 0.0 / -0.01 / 109.805 / -0.205`.
  Matematika: ukuran piksel 0,01°; Y negatif (utara ke atas); E/F = pusat piksel paling atas kiri → tepi kiri 109,8,
  tepi atas −0,2; pojok kanan bawah pusat = 109,805 + 639·0,01 = 116,195 (tepi 116,2), −0,205 − 459·0,01 = −4,795 (tepi −4,8).
  Tengah grid = 113,0 / −2,5. **Benar** [Literatur spesifikasi world file ESRI (piksel pusat, bukan pojok)].
- **B2 grid identik**: 12 PNG (4 lapisan × 3 adegan kalteng) semua 640×460 (terukur PIL). **Lulus.**
- **B3 template GeoJSON** (`template_anotasi_kalteng_asap_2019-09-05.geojson` dan sisanya 3 adegan; dan
  `riau/asap_2019-09-14/anotasi_riau_asap_2019-09-14.geojson`): `features: []`, `crs CRS84` (lon,lat). **Lulus** [Asumsi CRS84 = lon/lat].
- **B4 data mentah/kunci tidak ikut**: `git ls-files` di worktree anotasi dicocokkan `\.env|\.DAT|\.aux|dataset_p3a|\.npz|\.bz2` → **0 hasil**. Bersih.
- **B5 uji .prj per PNG** di salinan sementara `C:\Users\ADMIN\AppData\Local\Temp\opencode\reviu\salinan_uji_prj`
  (di luar repo; hasil tidak di-commit ke cabang anotasi): 4 PNG semua sudah memasangkan `.pgw` + `.prj`, WKT memuat
  `AUTHORITY["EPSG","4326"]`; masalah awal: "tidak ada". Pengujian visual QGIS (tampilan di CRS yang ditetapkan otomatis) TIDAK
  bisa dijalankan (QGIS tidak terpasang). PNG `.pgw`+`.prj` sudah ditulis oleh `pipeline/siapkan_anotasi.py` di cabang itu
  — jadi usulan perbaikan sudah ada di cabang; yang menyisa hanya konfirmasi tampilan QGIS oleh pemilik.
- **Catatan** paket: folder `docs/anotasi/riau/` hanya berisi satu GeoJSON kosong tanpa PNG/pgw/prj — paket anotasi Riau
  belum lengkap (klaim penulis hanya melihat Kalteng, jadi tidak jadi penyimpangan, tapi catatan status).
- **Catatan sub-piksel**: keselarasan konten RGB dengan garis pantai dianjurkan diuji ulang secara visual setelah catatan A6/B6
  di bawah; pergeseran sub-piksel ~1–2 px pada `krop` `int(inv_px)` masih mungkin (≈1–2 km pada 0,01°).

## C. Hasil terverifikasi

1. Uji resmi LOEO, dataset dan nilai fisik: **dijalankan ulang dan lulus** (B.1).
2. Tidak ada normalisasi data-dependen per potongan di jalur dataset: **dipastikan dengan grep + angka** (B.4).
3. Rumus albedo & TB, satuan radiance, proyeksi forward/inverse: **terverifikasi dengan rekomputasi mandiri dari .DAT.bz2**
   (B.2, B.7): residual setelah geser 1–2 px = 0,0012–0,0017 albedo / 0,046–0,094 K.
4. Tidak ada kebocoran dalam skenario "dua potongan satu kejadian di dua sisi": **ditolak secara benar** (B.5).
5. Angka fisik masuk akal; angka aneh (sentinel) tidak muncul (B.3, B.6).
6. Meta bbox paket anotasi = grid 0,01°, `.pgw` matematikanya benar (B.9).
7. Data tiruan/mentah tidak bocor ke git (B4 anotasi).

## D. BELUM DIVERIFIKASI

1. **Tampilan QGIS** dengan paket anotasi (B5 visual). QGIS tidak terpasang di laptop pereviu; hanya uji keberadaan berkas
   (.pgw + .prj per PNG, validitas WKT).
2. Satuan blok IRCAL/c0..c2 header AHI (polinomial memberi TB ~6 K dengan radiance skala gain/off) - penyebab belum
   diketahui [Asumsi satuan header]; tidak dipakai pipeline, tapi perlu kejelasan [Literatur: dokumen JMA belum dibuka].
3. Kesetaraan radiometrik H8 vs H9 B01 di laut (selisih ~90%) - tidak ditangani di dataset; tidak bisa dipisah dari efek
   SZA tanpa pasangan kejadian dengan SZA yang mirip.
4. Sentinel 65534/65535 di krop selain p05: krop lain (seluruh 15 band x 8 adegan) belum diuji satu per satu;
   yang diuji beberapa krop saja, semuanya bersih.
5. Efek nyata ketiadaan koreksi cos(SZA) pada angka selain rentang 1/cos (mis. membandingkan permukaan yang sama
   antar-adegan) belum diukur; angka B01 laut per tanggal mencakup gabungan SZA dan radiometrik satelit.
6. Menyambung B.7: identitas piksel setelah koreksi geser ditemukan pada p05 saja; krop lainnya belum direkomputasi.

## E. Penyimpangan dari tugas

- Tidak ada penyimpangan prosedur: hanya-baca, tanpa fitur baru, cabang yang direviu tidak diubah, kunci/`.env` tidak disentuh.
- Yang belum diulang pereviu: klaim "verifikasi 900 kolom Riau tertutup" (laporan dan Changelog penulis). Pereviu hanya
  memeriksa konsistensi grid meta Kalteng (0,01°). Klaim kolom Riau **belum diverifikasi**.

## F. Dampak ke gerbang

- **G1** (dataset fisik P3a → gerbang G1): tidak memblokir, tapi tidak boleh dianggap "bersih penuh". Keadaan:
  formula dan uji lulus dijalankan ulang; catatan yang harus jadi tindak lanjut sebelum pelatihan: (a) koreksi cos(SZA)
  belum diterapkan, (b) kesetaraan radiometrik H8/H9 belum ditangani, (c) penyimpangan geolokasi sub-piksel 1–2 px di batas
  krop, (d) sentinels 65534/65535 tidak disaring. Tidak satu pun merusak hasil P3a saat ini; semuanya kewajiban tindak lanjut.
- **Anotasi P3b**: paket cukup untuk mulai anotasi manusia; catatan sub-piksel + QGIS belum konfirmasi tampilan.
- **Putusan**:
  - `laptop1/p3a-fisik` → **LULUS DENGAN CATATAN**.
  - `laptop1/anotasi-paket` → **LULUS DENGAN CATATAN**.
  Jangan lanjut ke pelatihan baseline sebelum catatan G.1..G.3 ditindak (catatan kecil, bukan blokir gerbang).

## G. Usulan (satu kalimat masing-masing, tanpa mengerjakannya)

1. P3a (wajib sebelum baseline): tambahkan penyaring piksel sentinel (count >= count_err/count_out → NaN → kebijakan eksplisit)
   di `pembuat_dataset.py` dan jalankan pemeriksaan untuk seluruh krop berkas npz.
2. P3a: putusan koreksi cos(SZA) (di data atau di model) diserahkan ke Arsitek; dataset sudah membawa SZA di meta.
3. P3a: pembulatan batas potongan (sub-piksel 1–2 px dari `int(inv_px)`) diuji satu kali dengan overlay garis pantai
   pada satu adegan kalteng di dataset (bukan paket anotasi) sebelum pelatihan dimulai.
4. P4: cek satuan blok IRCAL AHI dari dokumen JMA [Literatur] sebelum memakai polinomial siapa pun.
5. Anotasi: pemilik memuat paket Kalteng di QGIS dan mengonfirmasi lapisan terbaca dengan CRS otomatis (EPSG:4326) tanpa
   pengaturan manual; kalau belum, pertimbangkan `.aux.xml` PAM atau cara lain yang cocok dengan GDAL/QGIS lokal.
6. Anotasi: lengkapi paket Riau atau tandai eksplisit "khusus Kalteng" agar harapan anotator jelas.
7. P4 pelatihan: pertimbangkan kesetaraan radiometrik H9 vs H8 (B01 laut 0,4101 vs 0,2217–0,3207) sebelum model
   dilatih lewat lintas-adegan.

## Sumber reviu (perintah dan angka)

- Worktree: `C:\Users\ADMIN\review_p3a` (p3a-fisik), `C:\Users\ADMIN\review_anotasi` (anotasi-paket),
  `C:\Users\ADMIN\review_main` (origin/main), `C:\Users\ADMIN\review_out` (cabang reviu).
- Skrip pereviu (temp): `C:\Users\ADMIN\AppData\Local\Temp\opencode\reviu\`: `recompute_patch.py`, `recompute_intinv.py`,
  `cek_dataset.py`, `probe_header.py`, `probe2_align.py`, `probe3_blocks.py`, `probe4_offset.py`, `probe5_fields.py`, `uji_prj.py`.
- Data: `D:\upwind_data\dataset_p3a_fisik` (112 npz), `D:\upwind_data\noaa-himawari8\asap_2019-09-14` (H8 HSD mentah).
- Waktu pereviu: 2026-10-31 ~11:15–11:40 WIB (04:15–04:40 UTC).

--- 

Putusan di bagian F. Pereviu tidak mengubah cabang yang direviu; laporan di-commit dan di-push di cabang `reviu/p3a-anotasi`.
