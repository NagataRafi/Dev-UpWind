# Protokol Anotasi Label Asap Karhutla v2 (Fase S1 — Revisi Tanpa Menimpa v1)

> [!IMPORTANT]
> Dokumen ini adalah versi bernomor **`v2`** (`2026-12-26`) yang memperjelas aturan dari [PROTOKOL_ANOTASI.md](PROTOKOL_ANOTASI.md) (v1 tetap dipertahankan utuh, tidak ditimpa). Seluruh prinsip kejujuran tetap berlaku: **tanpa label otomatis**, **tanpa keluaran model di layar anotator**, dan **dilarang memakai produk BMKG sebagai label**. Label klaim: **[Literatur]**, **[Asumsi]**, **[Usulan desain]**.

---

## 1. Definisi Kelas & Skema GeoJSON

Untuk konsistensi pelatihan dan evaluasi protokol terkunci [`docs/protokol_segmentasi_v1.md`](protokol_segmentasi_v1.md), anotasi menghasilkan poligon biner terhadap kelas berikut:

| Kelas | Nilai Mask Konsensus | Nilai Atribut GeoJSON (`id`, `ragu`) | Definisi Operasional |
| :--- | :---: | :---: | :--- |
| **Asap Pasti** | `1` | `id=1` atau `id=2`, `ragu=0` | Kepulan asap karhutla yang tampak jelas di komposit RGB tampak **dan** konsisten dengan panel IR (`TB13 ≥ 265 K`, selisih `B07-B13` lebih rendah daripada awan rendah). |
| **Ragu** | `255` | `ragu=1` *(atau area ketidaksepakatan A ≠ B pada anotasi ganda)* | Area ambigu: tepi difus tipis, kabut/haze latar belakang yang tak pasti, asap yang mungkin bercampur sirus tipis, atau area di batas *sun glint*. |
| **Bukan Asap** | `0` | Di luar semua poligon *(atau adegan negatif: GeoJSON kosong `features: []`)* | Permukaan darat/laut bersih, awan dingin (`TB13 < 265 K`), awan rendah/kumulus, bayangan awan, sedimen muara, *sun glint* murni. |

> **Perhatian:** `id=1` (asap pekat) dan `id=2` (asap tipis) tetap dicatat terpisah pada atribut GeoJSON untuk diagnostik recall asap tipis vs pekat, tetapi keduanya dipetakan ke kelas positif saat merakit topeng biner evaluasi (`ragu=0` → `1`; `ragu=1` → `255`).

---

## 2. Aturan Batas Asap, Awan Tipis, dan *Sun Glint* (Pembaruan S1)

### 2.1 Aturan Batas Asap (*Diffuse Boundary*)
1. Gambar poligon **Asap Pasti (`ragu=0`)** hanya sampai batas tempat kepulan jelas dapat dibedakan dari latar belakang/daratan pada peregangan visual tetap (`max_ref=0,75, gamma=1,2`).
2. Bila ada transisi difus lebar (`> 2–3 px`) antara kepulan utama dan udara bersih, gambar pita luar tersebut sebagai poligon terpisah dengan **`ragu=1`** — **jangan** memaksakan batas keras di tengah gradasi kabur. **[Usulan desain]**
3. Gunakan garis pantai dan lintang-bujur pada *quicklook* sebagai acuan posisi, bukan sebagai batas asap (asap boleh melintasi pantai ke laut).

### 2.2 Aturan Awan Dingin, Awan Rendah Hangat, dan Awan Tipis (Sirus)
1. **Awan dingin (`TB13 < 265 K`):** Dilarang keras dilabeli `ragu=0` sebagai asap. Lapisan `awan_dingin.png` menandai zona `TB13 < 265 K`. Skrip QC otomatis memberi **peringatan keras** bila poligon `ragu=0` mencakup **`> 1,0%`** piksel awan dingin (atau `> 20 px` mutlak pada adegan kecil). **[Usulan desain]**
2. **Awan kumulus rendah/hangat (`TB13 ≥ 265 K`):** Periksa panel komposit IR (`B07-B13`). Awan air rendah siang hari umumnya memiliki `B07-B13` **jauh lebih tinggi** (kuning/terang pada palet `B07-B13`) dan tepi lebih tajam/berbutir dibandingkan asap (`B07-B13` mendekati latar/rendah, tekstur halus). *[Terukur pada audit S0 `G2 v3`: median `B07-B13` asap `7,43 K` vs awan hangat `18,83 K`]*
3. **Sirus tipis:** Bila tampak serat/filamen tinggi yang melintas di atas asap atau daratan dan suhu `TB13` menurun di tepinya, tandai area yang tidak pasti sebagai **`ragu=1`**, bukan `ragu=0`. Jangan mencampurkan asap di bawah awan tebal ke kelas `1`.

### 2.3 Aturan *Sun Glint* (Khusus Slot Siang/Sore `05:00–07:00 UTC`)
1. Pada audit S0, slot `03:00 UTC` memiliki sudut *sun glint* laut `43,2°–63,2°` (`0 px < 35°`), sedangkan slot sore **`06:00 UTC`** jatuh ke **`10,4°–19,9°`** di atas Laut Jawa / Selat Malaka.
2. Pada *quicklook* S1, perhatikan penanda peringatan sudut *glint* laut (`glint < 35°`) di judul/metadata gambar. Bercak terang mengilap di **atas laut saja** yang mengikuti posisi pantulan spekular matahari dan tampak terang merata di luar arah angin plume adalah ***sun glint*, bukan asap**.
3. Bila kepulan asap dari daratan benar-benar meluas melintasi zona *glint* laut dan keduanya tidak dapat dipisahkan secara visual, tandai irisan di zona laut `glint < 35°` dengan **`ragu=1`**.

---

## 3. Aturan Anotasi *Blind* & Subset Anotasi Ganda

1. **Tanpa bias konfirmasi:** Anotator **hanya** membuka *quicklook* / lapisan QGIS yang bebas label dan bebas keluaran model (tidak menampilkan prediksi Otsu/U-Net/C2, tidak menampilkan hitungan FIRMS atau nilai CAMS pada gambar kerja).
2. **Jangan menebak dari nama strata:** Berkas kerja di folder paket anotasi tidak menampilkan status "positif-diharapkan" atau "negatif-diharapkan".
3. **Adegan negatif sah:** Jika tidak ada asap yang terlihat, **tetap simpan** berkas GeoJSON kosong (`"features": []`) agar adegan tercatat telah diperiksa (bukan terlewat).
4. **Subset anotasi ganda (~10 adegan uji):** Dikerjakan **terpisah dan independen** oleh Anotator A (Nagata) dan Anotator B (`[ISI-pengguna]`). Kesepakatan dihitung memakai `scripts/segmentasi_s1/iaa_s1.py` (IoU antar-anotator dan Cohen's kappa). **[Usulan desain]** Target kesepakatan awal untuk konsistensi operasional: `IoU ≥ 0,70` (bila lebih rendah, lakukan catatan rekonsiliasi tertulis tanpa menimpa berkas mentah masing-masing).

---

## 4. Pemeriksaan Mutu Otomatis (QC)

Setelah setiap gelombang mingguan (~25 adegan/minggu), jalankan:
```bash
python scripts/segmentasi_s1/qc_anotasi_s1.py --paket <folder_anotasi> --fisik <folder_npz_atau_quicklook_dir> --out D:\upwind_data\laporan_lokal\segmentasi_s1\qc_mingguX.json
```
Kriteria bendera peringatan QC:
- Geometri tidak valid / cincin tidak tertutup / keluar bbox raster.
- Berkas kosong (dicatat eksplisit sebagai `negatif_terkonfirmasi`, bedakan dari berkas hilang!).
- Tumpang tindih asap pasti (`ragu=0`) dengan awan dingin (`TB13 < 265 K`) `> 1,0%` atau `> 20 px`.
- Properti `ragu` bernilai `null` / tidak terisi.
