# DRAF Protokol Anotasi Label Asap Karhutla v2.1 — Semi-Otomatis (Usulan Agen + Validasi Manusia)

> [!WARNING]
> **STATUS: DRAF (BELUM TERKUNCI, TIDAK MENGUBAH BERKAS TERKUNCI).**
> Dokumen ini **tidak mengubah** [`config/segmentasi_protokol.json`](../config/segmentasi_protokol.json), [`config/split_s1/uji_v1.json`](../config/split_s1/uji_v1.json), [`config/split_s1/latih_val_v1.json`](../config/split_s1/latih_val_v1.json), maupun [`docs/PROTOKOL_ANOTASI_v2.md`](PROTOKOL_ANOTASI_v2.md). Untuk mengaktifkan skema ini pada set uji terkunci `uji_v1`, diperlukan **amandemen protokol tertulis** bernomor versi baru dan persetujuan eksplisit pengguna.

---

## 1. Perbandingan terhadap Protokol Terkunci `v1` / `v2` (Penyimpangan Eksplisit)

| Aspek | Protokol Terkunci (`v1`/`v2`) | Usulan Draf `v2.1` | Status |
| :--- | :--- | :--- | :---: |
| Pembuat poligon awal | 100% manusia *blind*, *"tanpa label otomatis"* & *"tanpa keluaran model di layar anotator"* | Agen AI membuat **usulan awal** dari citra/lapisan (tanpa memakai kolom strata metadata `firms_24h`/`musim`/`b13_f_cold`) | **MENYIMPANG** |
| Independensi penilai | Dua anotator manusia *terpisah dan independen* (subset ~10 adegan uji) | Dua peninjau manusia memeriksa usulan agen; rentan **bias penjangkaran (*anchoring bias*)** | **MENYIMPANG** |
| Cakupan peninjau ganda | ~10 adegan uji | **Seluruh adegan** divalidasi oleh **2 peninjau** (`R1`, `R2`); keputusan uji dengan **suara terbanyak** (termasuk opsi peninjau ke-3 saat seri `1–1`) | *Lebih ketat dari sisi cakupan, namun tidak buta penuh* |
| Perlindungan set uji | `uji_v1.json` tertutup sebelum evaluasi tunggal | Usulan agen untuk `uji_v1` disimpan tersegel di `anotasi_agen\uji_TERSEGEL\` dan **tidak dimasukkan** ke paket peninjau sampai keputusan amandemen pengguna | *Terjaga secara teknis* |

---

## 2. Peran Agen & Manusia

### 2.1 Peran Agen (Pembuat Usulan Awal)
1. Keputusan **wajib** didasarkan pada citra dan lapisan yang ditinjau (`RGB`, `B13`, `B07−B13`, masker awan dingin, serta `ΔB01 − p20` median `3×3`, `ΔB01 halus non-awan`, `B13−B15` pada `v2b`). **Dilarang** menentukan keberadaan/ketiadaan asap dari metadata strata (`firms_24h`, `firms_bin`, `season`, `b13_f_cold`) maupun data eksternal.
2. Kelas poligon: **`jelas`** atau **`tidak_yakin`**. Adegan tanpa asap wajib ditulis eksplisit **`tidak_ada_asap`** di `catatan_agen.json` dengan GeoJSON kosong (`features: []`), `keyakinan_1_5`, dan alasan visual singkat.
3. Setiap usulan dibekukan dengan **manifest SHA-256 *append-only*** (`manifest_sha256_append_only.jsonl`). Usulan asli **tidak boleh ditimpa**; seluruh koreksi manusia disimpan di berkas terpisah.
4. Usulan untuk `uji_v1.json` disimpan terpisah di **`D:\upwind_data\anotasi_agen\uji_TERSEGEL\`** dan **dilarang** masuk ke paket peninjau atau pelatihan.

### 2.2 Peran Peninjau Manusia (2 Peninjau per Adegan)
1. Setiap adegan ditinjau oleh **minimal 2 peninjau manusia** secara terpisah (`peninjau_R1`, `peninjau_R2`) di QGIS menggunakan paket dari `scripts/segmentasi_s1/siapkan_validasi_agen.py`.
2. Untuk setiap poligon usulan agen, peninjau mengisi **`status_poligon`**:
   - **`diterima`**: bentuk dan kelas sudah tepat.
   - **`diubah`**: batas atau kelas diperbaiki peninjau (`alasan_ubah` diisi).
   - **`dihapus`**: bukan asap (tetap dipertahankan di berkas GeoJSON dengan status `dihapus` agar rasio koreksi tercatat jujur).
3. Asap yang terlewat agen ditambahkan sebagai poligon baru dengan `asal='manusia'`, `status_poligon='ditambah'`, dan `kelas='jelas' | 'tidak_yakin'`.
4. **Aturan keputusan pada set uji (suara terbanyak):**
   - Piksel diberi label **`jelas`** bila ≥ 2 dari 3 suara (atau keduanya sepakat saat 2 peninjau). Pada 2 peninjau bila `R1 ≠ R2` (seri `1–1`), piksel ditandai **`tidak_yakin`** (konservatif `ragu=255`) atau diselesaikan lewat peninjau ke-3 (`R3`, independen) dengan suara terbanyak `2–1`.
   - Untuk pelaporan **kejujuran ilmiah**, hitung pula laju koreksi (`diterima/diubah/dihapus/ditambah`), IoU/kappa **agen–manusia**, IoU/kappa **manusia–manusia**, dan ***Fleiss' kappa*** (`scripts/segmentasi_s1/banding_validasi_agen.py`), dengan catatan bahwa kesepakatan manusia–manusia di atas usulan bersama **tidak setara** dengan IAA independen *blind*.

---

## 3. Pernyataan Keterbukaan Wajib (Untuk Laporan & Publikasi)

> **Teks wajib dicantumkan bila draf ini dipakai:**
> *"Label segmentasi asap pada korpus ini dibuat secara **semi-otomatis dengan validasi manusia** (`agen AI menghasilkan usulan poligon awal berdasar inspeksi citra dan lapisan fisik tanpa memakai kolom strata metadata maupun sumber eksternal, kemudian ditinjau oleh dua peninjau manusia per adegan dengan aturan suara terbanyak pada set uji`). Karena peninjau melihat usulan awal agen, proses ini mengandung risiko **bias penjangkaran (anchoring bias)** dan **menyimpang** dari syarat `100% anotasi manusia blind` pada `protokol_segmentasi_v1.md`. Hasil kesepakatan antar-peninjau maupun kinerja model harus ditafsirkan dengan keterbatasan ini; bila diperlukan klaim evaluasi bebas-penjangkaran, subset uji baru perlu dianotasi secara *blind* tanpa usulan agen."*

---

## 4. Rekomendasi Penguatan (Opsional Sebelum Mengunci v2.1)
1. Sisihkan **subset audit *blind* murni** (mis. `10–15` adegan uji yang dikerjakan tanpa melihat usulan agen sama sekali) untuk mengukur besarnya bias penjangkaran secara langsung.
2. Jika ingin mempertahankan kepatuhan penuh terhadap `protokol_segmentasi_v1.json`, gunakan skema **`v2.1` hanya untuk `latih_val_v1` (75 adegan)**, sedangkan `uji_v1` (50 adegan) tetap dianotasi *blind* oleh manusia.
