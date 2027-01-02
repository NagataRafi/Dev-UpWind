# DRAF Protokol Anotasi Label Asap Karhutla v2.1 — Skema Hibrida (Revisi Fase 2, `2027-01-01`)

> [!IMPORTANT]
> **STATUS: DRAF (BELUM TERKUNCI, TIDAK MENGUBAH BERKAS TERKUNCI).**
> Dokumen ini **tidak mengubah** [`config/segmentasi_protokol.json`](../config/segmentasi_protokol.json), [`config/split_s1/uji_v1.json`](../config/split_s1/uji_v1.json), [`config/split_s1/latih_val_v1.json`](../config/split_s1/latih_val_v1.json), maupun [`docs/PROTOKOL_ANOTASI_v2.md`](PROTOKOL_ANOTASI_v2.md).

---

## 1. Keputusan Skema Fase 2 (`2027-01-01`)

| Himpunan Data | Jumlah Adegan | Skema Pelabelan | Penggunaan Usulan Agen | Kepatuhan terhadap `v1`/`v2` |
| :--- | :---: | :--- | :--- | :---: |
| **`latih_val_v1`** | **`75`** | **Semi-otomatis: agen mengusulkan, manusia mengoreksi** (`status_poligon`: `diterima \| diubah \| dihapus \| ditambah`) | Dipakai sebagai draf awal yang wajib ditinjau & dikoreksi manusia | Menyimpang secara sadar **hanya pada set latih/val** (wajib diungkap di laporan/artikel) |
| **`uji_v1`** | **`50`** | **100% manusia *blind* dari nol** (`penanda_A` / Nagata = seluruh `50`; `penanda_R1..R5` = 5 rekan, masing-masing `10` adegan berbeda → **`50` adegan uji terlindungi dua anotator independen**) | **TIDAK dipakai sebagai label uji.** `25` usulan `gel1` tetap tersegel di `uji_TERSEGEL\` (hanya dibuka pasca-anotasi untuk mengukur kesepakatan agen–manusia); **`26–50` tidak dibuatkan usulan agen** | **PATUH PENUH** pada *"100% oleh anotasi manusia blind"*, *"tanpa label otomatis"*, dan *"terpisah dan independen"* — cakupan ganda ditingkatkan dari `10` → **`50`** adegan |

---

## 2. Peran Agen & Manusia

### 2.1 Pada `latih_val_v1` (75 Adegan)
1. Agen membuat usulan awal berdasar inspeksi visual citra/lapisan **tanpa memakai kolom strata metadata** (`firms_24h`, `firms_bin`, `season`, `b13_f_cold`) maupun data eksternal.
2. Kelas poligon: **`jelas`** atau **`tidak_yakin`**; adegan tanpa asap dicatat eksplisit **`tidak_ada_asap`** (GeoJSON kosong).
3. Seluruh usulan asli dibekukan dalam **manifest SHA-256 *append-only*** (`D:\upwind_data\anotasi_agen\latih_val\manifest_sha256_append_only.jsonl`); koreksi manusia disimpan di berkas terpisah (`scripts/segmentasi_s1/siapkan_validasi_agen.py`).
4. Peninjau manusia wajib memeriksa citra secara kritis dan mengisi `status_poligon` (`diterima | diubah | dihapus | ditambah`) serta `alasan_ubah`.

### 2.2 Pada `uji_v1` (50 Adegan — *Blind* Penuh, Dua Anotator Independen)
1. **Isolasi penuh:** dibuat dengan `scripts/segmentasi_s1/siapkan_uji_blind_50.py` ke `D:\upwind_data\anotasi_uji_blind_50\`:
   - `penanda_A\` (Nagata): semua **`50`** adegan.
   - `penanda_R1\` .. `penanda_R5\` (5 rekan): masing-masing **`10` adegan berbeda** (penugasan acak berstrata `seed=20270101`, seluruh `50` adegan tercakup **tepat sekali**). Tabel penugasan disimpan **di luar** folder paket penanda.
2. **Bebas petunjuk bocor:** tidak memuat usulan agen, **tidak memuat kata `"asap"`** pada nama lapisan maupun nama berkas yang dilihat penanda, **tidak memuat titik FIRMS**, dan **tidak memuat kolom metadata strata** (`firms_24h`, `musim`, `b13_f_cold`, `harapan_awal`).
3. **Aturan suara/konsensus pada set uji:**
   - **Skenario utama (`ragu = bukan asap`):** piksel bernilai `1` hanya bila **kedua** anotator (`A` dan `R_k`) sepakat **`jelas`**; area ketidaksepakatan (`A ≠ R_k`) atau **`tidak_yakin`** menjadi `255` (`ragu`).
   - **Skenario adjudikasi opsional:** bila `A` dan `R_k` berbeda besar pada suatu adegan (mis. `IoU < 0,50`), dapat melibatkan peninjau ke-3 secara *blind* untuk keputusan suara terbanyak `2–1` (berkas mentah `A` dan `R_k` tidak pernah ditimpa).
4. **Evaluasi pasca-anotasi** (`scripts/segmentasi_s1/banding_validasi_agen.py --mode uji_blind_50`): menghitung **manusia `A` vs `R`** (per adegan: `IoU(i)`, `IoU(ii)`, `kappa` tanpa `tidak_yakin`), **agen tersegel vs manusia** (khusus `25` adegan `gel1`), serta **luas positif-palsu (`FP px` & `%` grid) pada adegan negatif**.

---

## 3. Pernyataan Keterbukaan Wajib (Untuk Laporan & Publikasi)

> *"Label pada **set latih/validasi (`latih_val_v1`, `n=75`)** dibuat secara **semi-otomatis dengan koreksi manusia** (agen AI mengajukan usulan awal berdasar citra dan lapisan fisik tanpa metadata strata, kemudian ditinjau serta dikoreksi oleh peninjau manusia dengan catatan status `diterima/diubah/dihapus/ditambah`). Sebaliknya, **set uji terkunci (`uji_v1`, `n=50`)** dianotasi **100% secara manual *blind* dari nol oleh dua anotator independen** per adegan (anotator utama `A` pada seluruh 50 adegan dan lima rekan `R1–R5` masing-masing 10 adegan berbeda); **usulan agen pada set uji (`25` adegan `gel1`) disegel dan TIDAK dipakai sebagai label uji**, melainkan hanya dibandingkan pasca-anotasi untuk mengukur kesepakatan dan laju positif-palsu agen terhadap manusia."*

---

## 4. Keuntungan Metodologis Keputusan Fase 2
1. **Menghilangkan bias penjangkaran (*anchoring bias*) dari evaluasi akhir:** metrik kelulusan **Opsi B** di `uji_v1` tetap 100% bersih dan sah secara protokol.
2. **Menaikkan proteksi anotasi ganda set uji `5×`** (dari target awal `10` adegan menjadi seluruh **`50` adegan uji terlindungi dua anotator independen**), sehingga reliabilitas IAA dapat diukur lintas wilayah Riau & Kalteng serta lintas musim.
3. **Tetap menghemat waktu manusia pada `latih_val_v1`** dengan pengungkapan semi-otomatis yang transparan.
