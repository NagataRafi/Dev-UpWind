# Protokol Evaluasi Terkunci Segmentasi Asap Himawari v1 (`S1`)

- **Status:** **TERKUNCI SEBELUM ANOTASI** (`2026-12-26`)
- **Konfigurasi terstruktur:** [`config/segmentasi_protokol.json`](../config/segmentasi_protokol.json)
- **Daftar uji terkunci:** [`config/split_s1/uji_v1.json`](../config/split_s1/uji_v1.json)
  - SHA-256: **`aef42a02c357642ac4ac993edaeb851be9642e86308dce374e0cd564ee5258c7`**
- **Daftar latih+validasi:** [`config/split_s1/latih_val_v1.json`](../config/split_s1/latih_val_v1.json)
  - SHA-256: **`35592fa9129e07870c64c9fb15459a848529ed97b441fbaa4cebb6f8fa81f051`**
- **Komit dasar:** `dbdcb35` (`main`, pasca-PR #92 audit S0)
- **Anotator utama:** Nagata (`~25` adegan/minggu) | **Anotator kedua (`~10` adegan uji):** **`[ISI-pengguna]`**

> [!CAUTION]
> **Aturan perubahan protokol:** Daftar adegan `uji_v1.json`, ambang Opsi B, dan seluruh definisi di dokumen ini **tidak boleh diubah** setelah komit kunci dibuat, kecuali melalui **amandemen protokol tertulis** dengan alasan ilmiah eksplisit dan nomor versi baru (`v1.1` / `v2.0`) di `Changelog.md`.

---

## 1. Tujuan & Satuan Independen

Protokol ini menguji secara tidak bias apakah pipeline segmentasi asap Himawari multi-band (`v2_28`, georeferensi `pipeline/navigasi_ahi.py`) memenuhi ambang kelayakan **Opsi B (Moderat)** untuk prototipe riset pada wilayah **Riau** dan **Kalimantan Tengah** lintas musim (`kering` Jul–Okt dan `basah` Nov–Jun), lintas jam (`pagi`, `siang`, `sore`), serta lintas sensor (**Himawari-8** dan **Himawari-9**).

- **Satuan independen statistik = ADEGAN** (satu slot waktu unik per episode tanggal, berjarak minimum `≥ 8` hari dari episode lain di sisi lawan). Piksel dan *patch* **tidak pernah** diperlakukan sebagai sampel independen.

---

## 2. Pemisahan Episode & Penanganan Adegan Ambigu

- **Jumlah adegan:** **`50` UJI** (`30` `positif_diharapkan`, `20` `negatif_berawan_diharapkan`; `34` Kalteng, `16` Riau; `10` bertanda `anotasi_ganda: true`) dan **`75` LATIH+VAL** (`48` Kalteng, `27` Riau).
- **Penyangga waktu (`buffer`):** minimal **`≥ 7 hari`** antara **setiap** tanggal `latih_val_v1` dan `uji_v1` (terukur aktual **`8 hari`**, pasangan terdekat `2020-10-30` vs `2020-10-22`), serta `≥ 7 hari` dari seluruh **10 tanggal G1/G2 lama** (`2019-01-15`, `2019-08-12`, `2019-09-05`, `2019-09-12`, `2019-09-14`, `2019-09-24`, `2019-10-15`, `2019-10-18`, `2023-10-02`, `2026-10-23`). Alasan: asap karhutla tropis gambut sering bertahan beberapa hari dalam satu episode sinoptik; penyangga `≥ 7 hari` lintas **kedua wilayah** mencegah kebocoran episode yang sama ke dua sisi.
- **Pemisahan label calon vs label akhir:** Bidang `harapan_awal` hanya dipakai untuk stratifikasi awal dari cache NASA FIRMS + `B13` **sebelum anotasi**. Kebenaran dasar ditentukan **100% oleh anotasi manusia *blind***.
- **Penanganan adegan ambigu / berbalik polaritas tanpa mengubah pemisahan:**
  1. Jika adegan `negatif_berawan_diharapkan` ternyata mengandung asap nyata saat dianotasi *blind*, adegan **tetap di `uji_v1.json`** dan dievaluasi di kelompok `positif_aktual`.
  2. Jika adegan `positif_diharapkan` ternyata tidak menampakkan asap (`features: []`), adegan **tetap di `uji_v1.json`** dan dievaluasi di kelompok `negatif_aktual`.
  3. Jika satu adegan seluruhnya terlalu kabur/ambigu (seluruh poligon bertanda `ragu=1` sehingga `asap_pasti = 0` tetapi `ragu > 0`), adegan **tidak dihapus diam-diam**; dicatat sebagai `ambigu_tingkat_adegan`, dilaporkan terpisah sebagai sensitivitas, dan jumlah efektif `n_pos_aktual` / `n_neg_aktual` terhadap target `30/20` dilaporkan jujur.
  4. Penggantian adegan hanya sah bila berkas satelit AWS benar-benar korup/hilang secara permanen saat pengunduhan, dicatat lewat amandemen protokol tertulis.

---

## 3. Perlakuan Kelas `ragu` & Metrik

Konvensi masker konsensus (`eval/konsensus.py`): `0 = bukan asap`, `1 = asap pasti`, `255 = ragu`.

1. **Skenario utama — `(i)` `ragu = bukan asap`:** piksel `255` diperlakukan sebagai kelas `0` (lebih konservatif terhadap positif palsu di tepi kabur).
2. **Skenario sensitivitas — `(ii)` `ragu` diabaikan:** piksel `255` dikecualikan dari pembilang dan penyebut.

**Metrik utama (tingkat adegan):**
- `IoU(i)` per adegan positif (mean, median, IQR, CI95 bootstrap berstrata).
- Laju positif palsu piksel (`FP_px / valid_px × 100%`) per adegan negatif berawan.
- Laju alarm palsu tingkat adegan (`alarm = 1` bila luas prediksi asap **`≥ 1,0%`** piksel valid adegan; ~`29 km²` Kalteng / `45 km²` Riau).

**Metrik sekunder (diagnostik wajib):**
- `IoU(ii)` (sensitivitas), **Presisi**, **Recall** (keseluruhan, `id=1` pekat, dan `id=2` tipis), **F1/Dice**.
- **Kalibrasi kelas:** *Expected Calibration Error* (ECE) / kurva reliabilitas & *Brier score* pada probabilitas keluar model (dilaporkan pada tingkat piksel per strata & agregat per adegan; wajib karena audit S0 menunjukkan AUC tinggi tidak otomatis menghasilkan IoU terkalibrasi baik).
- **Stratifikasi wajib:** Riau vs Kalteng, Himawari-8 vs Himawari-9, `kering` vs `basah`, `pagi`/`siang`/`sore`, serta **`glint < 35°`** vs non-glint (`≥ 35°`).
- **Diagnostik tambahan:** PR-AUC & ROC-AUC (bukan pengganti IoU), latensi inferensi per adegan, dan IAA (`IoU` & Cohen's kappa) pada `10` adegan anotasi ganda.

---

## 4. Kriteria Lulus / Gagal — Opsi B (Moderat, Definisi Defensif)

Seluruh syarat berikut **WAJIB lulus bersamaan** pada evaluasi satu kali set uji terkunci:

| Komponen | Ambang Opsi B (Terkunci) | Definisi Matematis Tepat |
| :--- | :---: | :--- |
| **Adegan positif (`n_pos_aktual`)** | **`IoU(i) ≥ 0,35`** | **Mean `IoU(i)` ≥ `0,35` DAN batas bawah CI95 bootstrap berstrata tingkat adegan (`10.000` resample, `seed=20261226`) ≥ `0,35`** |
| **Adegan negatif berawan — piksel** | **`FP ≤ 5,0%`** | `FP_px / valid_px ≤ 5,0%` pada **SETIAP adegan negatif berawan** (`20 dari 20` adegan negatif terkonfirmasi) |
| **Adegan negatif berawan — alarm** | **`Alarm ≤ 20,0%`** | Proporsi adegan negatif dengan luas prediksi `≥ 1,0%` bernilai `≤ 20,0%` *(batas atas Wilson 95% dilaporkan jujur: `0/20 → 16,1%`, `1/20 → 23,6%`)* |
| **Cakupan uji** | `≥ 20` negatif, `≥ 8` Riau | Jika `n_neg_aktual < 20` karena pergeseran label manusia, status `20/20` ditandai **belum terpenuhi secara jumlah** (tidak dianggap lulus otomatis) |

**Alasan pilihan definisi defensif:** Audit S0 menunjukkan simpangan baku antar-adegan sangat besar (`SD = 0,03–0,22`). Mensyaratkan batas bawah **CI95 ≥ 0,35** mencegah klaim kelulusan yang semata-mata berasal dari keberuntungan rata-rata sampel, dan syarat **`≤ 5%` FP piksel pada 20/20 adegan negatif** mencegah satu adegan awan ekstrem (mis. FP `35%`) disembunyikan oleh rata-rata.

---

## 5. Uji Statistik & Pembanding Wajib

- **Bootstrap berstrata tingkat adegan:** `10.000` sampel ulang (`seed = 20261226`), berstrata atas `(region, status_aktual)`, metode persentil `2,5%–97,5%` untuk CI95 mean `IoU(i)`.
- **Perbandingan berpasangan antar-metode:** uji ***Wilcoxon signed-rank*** dua sisi (`α = 0,05`) **dan** uji **permutasi berpasangan** (`10.000` permutasi, `seed = 20261226`) atas selisih `IoU(i)` per adegan positif serta selisih `FP%` per adegan negatif.
- **Batas atas Wilson 95%:** `z = 1,959964` untuk laju alarm palsu adegan negatif.
- **Pembanding wajib (dievaluasi pada set uji terkunci yang sama, tanpa penyetelan di set uji):**
  1. **`Otsu B01`** (`eval/histogram_kelas.py::hitung_ambang_otsu` pada kanal `t0_B01_albedo`).
  2. **`Otsu B03`** (`t0_B03_albedo`).
  3. **`C2 argmax` dengan perbaikan jahitan tumpang-tindih *patch*:** inferensi `efficientnet-b4` rekan (hanya bila persetujuan penggunaan bobot tetap sah) dengan **rata-rata probabilitas *softmax* di area tumpang-tindih sebelum `argmax`**, bukan penimpaan urutan atau pemotongan `uint8` (mencegah artefak `p03` yang teramati pada audit S0).
  4. **Baseline fisik tabular:** regresi logistik L2 & GBM kedalaman-2 yang dilatih **hanya pada `latih_val_v1`** memakai fitur spektral/termal/split-window/tekstur/temporal (`B01–B07, B13–B15`, `B07-B13`, `B13-B15`, `B03_temporal_std`, dst.).

---

## 6. Aturan Penghentian, Set Uji Satu Kali Pakai, & Klaim

- **Aturan satu kali pakai set uji:** `uji_v1.json` **TIDAK BOLEH** dipakai untuk pelatihan, pemilihan fitur, pencarian hiperparameter, *early stopping*, atau kalibrasi ambang. Seluruh keputusan desain dikunci pada `latih_val_v1.json` sebelum eksekusi evaluasi tunggal (`IZINKAN_EVAL_UJI_SATU_KALI = True`). Bila model dievaluasi ulang setelah modifikasi akibat melihat hasil `uji_v1`, hasil tersebut **kehilangan status uji terkunci** dan wajib diuji pada set uji baru (`uji_v2.json`).
- **Aturan penghentian jika GAGAL Opsi B:**
  1. Hentikan klaim kenaikan fase menuju operasional/evaluasi hulu otomatis.
  2. Lakukan analisis kegagalan terstruktur pada **subset diagnostik `latih_val_v1`** (bukan menambal khusus terhadap kegagalan `uji_v1`).
  3. Keputusan pemilik: (a) perbaiki fitur/model/kalibrasi atau tambah data latih (`B05/B06/B14/B15`, anotasi ganda, atau *post-processing* awan hangat), **lalu siapkan set uji baru `uji_v2.json`**, atau (b) turunkan ruang lingkup eksperimen (mis. batasi ke jam `01:00–04:00 UTC` bebas glint atau wilayah tertentu dengan batasan tertulis).
- **Klaim yang diizinkan vs dilarang:**
  - **Diizinkan (bila lulus Opsi B):** "Pada set uji terkunci `uji_v1` (`n=50`, Riau & Kalteng, 2019–2026), metode X memenuhi ambang Opsi B (`mean IoU(i) = ..., CI95 = [...]`, `FP piksel negatif ≤ 5%` pada `20/20` adegan, alarm `...%`), beserta rincian per wilayah/musim/jam/glint."
  - **Dilarang (sebelum lulus maupun walau lulus tanpa batas):** kata **"andal"**, **"terbaik secara umum"**, **"siap operasional"**, **"peringatan dini resmi"**, atau generalisasi ke luar wilayah (mis. Papua/Sumatra bagian selatan), malam hari, maupun kejadian di luar sebaran uji.

---

## 7. Versi Perangkat Lunak & Integritas Kunci

| Komponen | Nilai Terkunci |
| :--- | :--- |
| Python | `3.14.7` |
| NumPy / SciPy | `2.5.2` / `1.18.1` |
| Pillow / Matplotlib | `13.0.0` / `3.11.1` |
| PyTorch / `segmentation_models_pytorch` | `2.15.0+cpu` / `0.6.0` |
| Skema kanal offline | `v2_28` (`28` kanal, `pipeline/pembuat_dataset.py`, `pipeline/navigasi_ahi.py`) |
| SHA-256 `config/split_s1/uji_v1.json` | `aef42a02c357642ac4ac993edaeb851be9642e86308dce374e0cd564ee5258c7` |
| SHA-256 `config/split_s1/latih_val_v1.json` | `35592fa9129e07870c64c9fb15459a848529ed97b441fbaa4cebb6f8fa81f051` |

*Catatan:* Hash SHA-256 `config/segmentasi_protokol.json` = **`be7f0781728a2a57fc3a13f8cf9c22c68bf3ddcd8ce8692bff2545182efed7fc`** (dicatat di luar berkas JSON untuk menghindari referensi hash sirkular).
