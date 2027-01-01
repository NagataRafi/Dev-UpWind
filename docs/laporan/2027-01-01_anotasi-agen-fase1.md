# Laporan Anotasi Agen (Fase 1: Pilot Gratis, Batch a/c, & Alat Validasi) — `2027-01-01`

> **Status:** **28 adegan telah dianotasi & dibekukan dengan manifest SHA-256 *append-only*** (`3` Pilot Gratis, `6/6` Batch **a**, `16/16` Batch **c**, `3/9` Batch **b**). **`6/9` adegan Batch (b)** yang belum ter-cache sedang diunduh streaming di latar belakang (`task-1119`). Batch **(d)** (`5,74 GB`) dan **(e)** (`19,01 GB`) belum diunduh/dianotasi; estimasi total **`29,48 GB < 60 GB`**.
> **Aturan yang dipatuhi:** tidak membaca `.env`, PSReadLine, `.gemini`, maupun label manusia `anotasi_uji_gel1`; 3 berkas terkunci **tidak diubah**; usulan uji disegel di `D:\upwind_data\anotasi_agen\uji_TERSEGEL\`; tidak men-commit data/gambar; PR **tidak digabung**.

---

## 1. Audit Protokol Terkunci (Baca-Saja) — Apakah Skema "Agen Dulu, Manusia Memvalidasi" Menyimpang?

### Kutipan Verbatim
1. **`config/segmentasi_protokol.json`:**
   - `"anotator_utama": "Nagata (target ~25 adegan/minggu)"`
   - `"anotator_kedua": "[ISI-pengguna]"`
   - `"target_subset_anotasi_ganda": 10` | `"uji_anotasi_ganda": 10`
2. **`docs/protokol_segmentasi_v1.md`:**
   - *"Kebenaran dasar ditentukan **100% oleh anotasi manusia *blind***."* (bagian 2)
3. **`docs/PROTOKOL_ANOTASI_v2.md`:**
   - *"Seluruh prinsip kejujuran tetap berlaku: **tanpa label otomatis**, **tanpa keluaran model di layar anotator**, dan **dilarang memakai produk BMKG sebagai label**."*
   - *"Anotator **hanya** membuka *quicklook* / lapisan QGIS yang bebas label dan bebas keluaran model (tidak menampilkan prediksi Otsu/U-Net/C2, tidak menampilkan hitungan FIRMS atau nilai CAMS pada gambar kerja)."* (bagian 3.1)
   - *"Subset anotasi ganda (~10 adegan uji): Dikerjakan **terpisah dan independen** oleh Anotator A (Nagata) dan Anotator B (`[ISI-pengguna]`). Kesepakatan dihitung memakai `scripts/segmentasi_s1/iaa_s1.py` (IoU antar-anotator dan Cohen's kappa). **[Usulan desain]** Target kesepakatan awal untuk konsistensi operasional: `IoU ≥ 0,70`"* (bagian 3.4)

### Verdict Kepatuhan
**YA — skema "agen dulu, manusia memvalidasi" MENYIMPANG secara langsung dari teks terkunci `v1` / `v2`**, karena: (1) melanggar *"tanpa label otomatis"* dan *"100% anotasi manusia blind"*; (2) memutus syarat *"terpisah dan independen"* dan memicu **bias penjangkaran (*anchoring bias*)** bila peninjau melihat usulan awal yang sama. Oleh sebab itu usulan uji disegel di `uji_TERSEGEL\` dan **tidak** dimasukkan ke paket peninjau tanpa amandemen protokol tertulis (`docs/PROTOKOL_ANOTASI_v2.1.md`, draf).

---

## 2. Estimasi Unduhan & Jam untuk Semua Batch (`a`–`e`)

Laju acuan terukur aktual laptop1 = **`0,312 MB/dtk`** (pembanding `0,65 MB/dtk`). Adegan `kering & firms_24h tinggi` memakai `v2b` (`t0` 7 kanal + latar `B01 ±14h`); adegan lain memakai panel ringan (`RGB kuat, B13, B07−B13, awan dingin`, tanpa anomali latar).

| Batch | Adegan | `v2b` (perlu unduh) | Ringan (perlu unduh) | Sudah Ter-cache (`ct0` / `gel1`) | Estimasi Unduh | @ `0,312 MB/dtk` | @ `0,65 MB/dtk` | Status |
| --- | :-: | :-: | :-: | :-: | ---: | ---: | ---: | --- |
| **(a)** Pilot `v2b` | 6 | 4 (0) | 2 (0) | 6 / 0 | **`0,00 GB`** | `0,0 jam` | `0,0 jam` | **SELESAI (`6/6`)** |
| **(b)** Gel1 kandidat (`#2,3,8,9,16,17,18,23,25`) | 9 | 8 (6) | 1 (0) | 3 / 9 | **`5,00 GB`** | `4,4 jam` | `2,1 jam` | **`3/9` selesai; `6` mengunduh (`task-1119`)** |
| **(c)** Gel1 sisa | 16 | 0 (0) | 16 (0) | 2 / 16 | **`0,00 GB`** | `0,0 jam` | `0,0 jam` | **SELESAI (`16/16`)** |
| **(d)** Uji `26–50` | 25 | 9 (9) | 16 (16) | 0 / 0 | **`5,74 GB`** | `5,1 jam` | `2,5 jam` | Belum dijalankan |
| **(e)** Latih/val sisa | 69 | 20 (20) | 49 (49) | 0 / 0 | **`19,01 GB`** | `16,9 jam` | `8,1 jam` | Belum dijalankan |
| **Total (dengan cache bersama lintas batch)** | **125** | **35 perlu unduh** | **65 perlu unduh** | — | **`29,48 GB`** (`< 60 GB`) | **`26,2 jam`** | **`12,6 jam`** | `D:` kosong **`10,25 GiB`** |

---

## 3. Hasil Anotasi Agen per Batch & Hash Manifest Append-Only

- **Metode:** inspeksi visual langsung atas citra *blind* (`RGB`, `B13`, `B07−B13`, awan dingin, serta `ΔB01 med3`, `std 5×5`, `ΔB01 halus non-awan` pada `v2b`), **tanpa memakai kolom strata metadata (`firms_24h`, `firms_bin`, `season`, `b13_f_cold`) maupun data eksternal**. Untuk adegan dengan kepulan tampak, poligon diekstrak dari ROI visual yang digambar agen (kontur non-awan dingin/BTD) lalu **diperiksa ulang lewat gambar *overlay* sebelum dibekukan**.
- **Manifest SHA-256 *append-only* (`D:\upwind_data\anotasi_agen\`):**
  - `pilot_gratis\manifest_sha256_append_only.jsonl` (`n=3`): `ae9185d1b212fb16103fff87a06c3dd440e18f3beffdd544f284b2283b1592f0`
  - `latih_val\manifest_sha256_append_only.jsonl` (`n=6`, Batch **a**): `9bfaf52d6b302f7a11ad5ca404e1f7ef8f17ca8b4117d76b6aa3fdef1bdd0602`
  - `uji_TERSEGEL\manifest_sha256_append_only.jsonl` (`n=19`, Batch **c** `16` + Batch **b** `3`): `8999d1ca1584dc27d90556290cbd033e2ff3614bae8527c9d2c66db4d5d1823d`

| Kelompok | `ada_asap` | `ambigu` | `tidak_ada_asap` | Catatan |
| --- | :-: | :-: | :-: | --- |
| **Pilot Gratis** (`dataset_g2_v3`, di luar 125) | 2 | 0 | 1 | `2019-09-24` (`keyakinan=4`), `2023-10-02` (`5`), `2019-10-18` (`4`) |
| **Batch (a)** `latih_val` (`6/6`) | 1 | 0 | 5 | `kalteng_2023-09-25_0700` (`ada_asap`, `keyakinan=3`); 5 lainnya `tidak_ada_asap` |
| **Batch (c)** `uji_TERSEGEL` (`16/16`) | 0 | 0 | 16 | Didominasi awan dingin/konvektif/kumulus & glint; `keyakinan=3–5` |
| **Batch (b)** `uji_TERSEGEL` (`3/9` selesai) | 0 | 1 | 2 | `#3 kalteng_2019-10-25_0500` (`ambigu/tidak_yakin`, glint `13,8°`); `#8`, `#23` `tidak_ada_asap` |

---

## 4. Pilot Gratis — Perbandingan Usulan Agen vs Label Manusia (`dataset_g2_v3`)

- **Temuan cakupan:** **`0` dari `125` adegan** di `latih_val_v1.json` + `uji_v1.json` memiliki label manusia lama (memang disengaja oleh penyangga `min_jarak_ke_g1g2_hari = 7`). Oleh sebab itu Pilot Gratis memakai **`3` adegan Kalteng `dataset_g2_v3`** (`kalteng_2019-09-24`, `kalteng_2019-10-18`, `kalteng_2023-10-02`).
- **Urutan:** ketiga usulan agen **dibekukan dan di-hash SHA-256 terlebih dahulu** sebelum satu pun berkas `dataset_g2_v3\label\*.npz` dibuka.

| Adegan | Manusia Pasti (px) | Manusia Ragu (px) | Agen `jelas` (px) | Agen `tidak_yakin` (px) | FP (`px` / `% grid`) | FN (px) | `IoU(i)` `jelas` vs `pasti` | `IoU(ii)` (abaikan ragu/ty) | `IoU union` (`+ragu/ty`) | `kappa` (tanpa ragu/ty) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `kalteng_2019-09-24` | 8.428 | 1.883 | 11.596 | 4.534 | 7.909 (`2,686%`) | 4.938 | **`0,1656`** | `0,1814` | `0,2000` | **`0,2848`** |
| `kalteng_2019-10-18` | 0 | 46 | 0 | 0 | **0 (`0,000%`)** | 0 | *N/A* | *N/A* | `0,0000` | *N/A* |
| `kalteng_2023-10-02` | 18.373 | 16.453 | 47.946 | 8.375 | 20.772 (`7,056%`) | 871 | **`0,3370`** | `0,4373` | `0,4842` | **`0,5707`** |

**Interpretasi jujur:** agen mengenali adegan negatif (`FP=0 px`) dan menangkap sebagian besar inti asap besar (`FN=871 px` pada `2023-10-02`), tetapi **melebarkan batas secara berlebihan pada kabut tipis** (`FP 2,7%–7,1%` grid) sehingga `IoU(i)` (`0,17–0,34`) **jauh di bawah kesepakatan manusia–manusia `G2 v3`** (`0,53–0,82`). Ini membuktikan usulan agen **tidak boleh** menggantikan anotasi *blind* manusia tanpa peninjauan ketat.

---

## 5. Alat Validasi, Draf `v2.1`, & Pengujian

- **Skrip baru:**
  - `scripts/segmentasi_s1/agen_anotasi_util.py` (manifest SHA-256 *append-only*, tolak timpa, penyegelan `uji_TERSEGEL\`, konversi masker→poligon, *overlay* verifikasi, *panel ringan*, streaming `v2b`).
  - `scripts/segmentasi_s1/siapkan_validasi_agen.py` (paket QGIS per peninjau dengan atribut `status_poligon`: `diterima | diubah | dihapus | ditambah`, `kelas`: `jelas | tidak_yakin`, `asal`: `agen | manusia`; menolak keras jalur `uji_TERSEGEL`). Paket contoh untuk Batch **(a)** sudah dibuat di `D:\upwind_data\validasi_agen_paket_batch_a\` (`R1`, `R2`, `6` adegan `latih_val`).
  - `scripts/segmentasi_s1/banding_validasi_agen.py` (statistik status per adegan & peninjau, IoU/kappa manusia–manusia, agen–manusia, ***Fleiss' kappa*** 3 kelas).
- **Draf protokol baru:** `docs/PROTOKOL_ANOTASI_v2.1.md` (tidak mengubah berkas terkunci).
- **Tes unit:** `pytest eval/test_validasi_agen.py -v --basetemp=D:\TEMP\pytest_val_agen` → **`3 passed, 1 warning in 2.81s`**.
- **Hash SHA-256 terkunci (identik `2027-01-01 15:41 WIB`):** `uji_v1.json` (`aef42a02...58c7`), `latih_val_v1.json` (`35592fa9...f051`), `segmentasi_protokol.json` (`be7f0781...ed7fc`).

---

## 6. Penyimpangan Jujur & Batas Metode

1. **Pengungkapan pra-beku `dataset_g2_v3/manifest.json`:** saat memeriksa skema `dataset_g2_v3/fisik/`, isi `manifest.json` sempat tercetak dan memuat angka agregat `statistik_label_mosaik` (`asap_pasti_px` / `ragu_px` / `is_positif`). Berkas label `.npz` maupun GeoJSON manusia **tidak dibuka** sampai seluruh 3 usulan agen Pilot Gratis dibekukan dan di-hash.
2. **Bentuk poligon semi-manual (ROI visual + kontur non-awan):** agen tidak menggambar simpul dengan tetikus di QGIS, melainkan menentukan kotak ROI secara visual lalu mengekstrak kontur bebas awan dingin/BTD (dan *overlay* dicek ulang). Pada `kalteng_2023-10-02` dan `kalteng_2019-09-24`, tepi kotak ROI masih memotong sebagian kabut tepi yang samar.
3. **Keterbatasan komposit pada Batch (c) (`quicklook_blind_s1`):** adegan `gel1` sisa dinilai memakai *panel ringan* tanpa anomali latar `B01` sehingga kepulan sangat tipis di bawah kumulus pecah mungkin terlewat.
4. **Progres Batch (b)/(d)/(e):** total unduhan `29,48 GB < 60 GB`; Batch **(b)** sudah tuntas (`6` adegan baru = `3,76 GB`, `2,15 jam`, **`0,485 MB/dtk`**; `tmp_raw_agen` kosong, `D:` kosong **`10,03 GiB`**). Batch **(d)** (`5,74 GB`, `~3,3 jam @ 0,485 MB/dtk` / `~5,1 jam @ 0,312 MB/dtk`) dan **(e)** (`19,01 GB`, `~10,9 jam @ 0,485 MB/dtk` / `~16,9 jam @ 0,312 MB/dtk`) menunggu kelanjutan eksekusi.
5. **Penyimpangan terhadap `v1`/`v2`:** dijelaskan tegas pada Bagian 1 dan `docs/PROTOKOL_ANOTASI_v2.1.md`.

---

## 7. Pembaruan Batch (b) Selesai (`2027-01-01 17:43 WIB`)

- **Unduhan streaming `Batch (b)` tuntas (`exit 0`):** `6` adegan (`#2, 9, 16, 17, 18, 25`) = **`3.760.708.900 B` (`3,761 GB`)** dalam **`7.747,8 dtk` (`2,15 jam`, rerata `0,485 MB/dtk`)**, `tmp_raw_agen` kosong, `D:` kosong **`10,031 GiB`**. Rincian per adegan:
  - `riau_2019-08-24_0800`: `bg=28/28`, `1.778,8 MB` / `3.076,1 s` → **`ambigu`** (`keyakinan=2/5`, semburat kabut tipis bercampur kumulus pecah di Riau tengah-timur; GeoJSON kosong untuk ditinjau manusia).
  - `kalteng_2020-10-30_0600`: `bg=27/28`, `314,9 MB` / `595,9 s` → **`tidak_ada_asap`** (`3/5`; massa terang selatan seluruhnya bermasker awan dingin/`BTD>20K`).
  - `kalteng_2021-09-07_0600`: `bg=28/28`, `336,1 MB` / `603,9 s` → **`tidak_ada_asap`** (`4/5`).
  - `kalteng_2021-09-28_0800`: `bg=28/28`, `249,5 MB` / `578,8 s` → **`tidak_ada_asap`** (`4/5`).
  - `riau_2021-10-15_0400`: `bg=27/28`, `727,9 MB` / `2.018,7 s` → **`tidak_ada_asap`** (`4/5`).
  - `kalteng_2022-08-11_0400`: `bg=26/28` (`miss=2`), `353,5 MB` / `874,4 s` → **`tidak_ada_asap`** (`4/5`).
- **Total beku sekarang = `34` adegan** (`Pilot Gratis 3/3` + `Batch a 6/6` + `Batch b 9/9` + `Batch c 16/16` = **seluruh `25/25` adegan `gel1` selesai disegel**).
- **Manifest `uji_TERSEGEL\manifest_sha256_append_only.jsonl` terbaru (`n=25`):** `1d4c549e6ee38d2e4f1368243fec494cfec31c6fc9952e04829c3d69363ca9be`.
- **Hash 3 berkas terkunci (identik `2027-01-01 17:43 WIB`):** `uji_v1.json` (`aef42a02...58c7`), `latih_val_v1.json` (`35592fa9...f051`), `segmentasi_protokol.json` (`be7f0781...ed7fc`).
- **Catatan batas metode:** hasil inspeksi visual agen pada `25` adegan `gel1` menghasilkan `0` `ada_asap`, `2` `ambigu`, `23` `tidak_ada_asap`. Mengingat `IoU(i)` agen pada Pilot Gratis hanya `0,17–0,34` dan banyaknya tutupan kumulus pecah/awan dingin pada `gel1`, angka ini **bukan** bukti ketiadaan asap — peninjauan manusia tetap wajib.
