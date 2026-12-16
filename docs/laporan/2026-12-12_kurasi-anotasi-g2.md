# Kurasi Paket Anotasi Gelombang 2 (`v2` → `v3`, 2026-12-12)

Laporan ini merangkum pembuatan paket anotasi gelombang 2 terkurasi (**`v3`**) dari paket sumber **`v2`** (*read-only*, tidak diubah). Seluruh keputusan kurasi ditetapkan berdasarkan **pemeriksaan citra oleh pemilik**, bukan skor model. Status persetujuan `penganotasi_B`: **`belum dikonfirmasi`**. Seluruh angka di bawah berstatus **[Terukur]**.

---

## 1. Pemetaan Nama & Lokasi Berkas (Langkah 1)

Isi berkas tidak diubah pada langkah ini; salinan lengkap `sha256` sumber `v2` dan hasil `v3` tercatat di [`manifest_anotasi_g2_v3.json`](manifest_anotasi_g2_v3.json) (tanpa data geometri dan tanpa path pribadi).

| Berkas Lama (`v2`) | Berkas Baru (`v3`) | Alasan |
| :--- | :--- | :--- |
| `penganotasi_B/kalteng/kalteng_2023-10-02/2019-10-02_anotasi_asap.geojson` | `penganotasi_B/kalteng/kalteng_2023-10-02/2023-10-02_anotasi_asap.geojson` | Penyelarasan nama berkas ke tahun adegan (`2023`, bukan `2019`). |
| `penganotasi_B/riau/2019-08-12_anotasi_asap.geojson` | `penganotasi_B/riau/riau_2019-08-12/2019-08-12_anotasi_asap.geojson` | Pemindahan ke subfolder adegan `riau_2019-08-12/`. |

---

## 2. Tabel Fitur `penganotasi_B` pada `kalteng_2019-09-24` & Penghapusan (Langkah 2)

| Indeks | Properti (`name`, `ragu`) | Luas (px grid) | Irisan dengan `penganotasi_A` (px / % fitur / % A) | Titik Luar Batas | Tindakan di `v3` |
| :---: | :--- | :---: | :---: | :---: | :--- |
| `0` | `name='1'`, `ragu=0` | `9.150` | `8.154` (`89,115%` fitur / `87,847%` A) | `0` | Dipertahankan |
| `1` | `name='1'`, `ragu=0` | `307` | `274` (`89,251%` fitur / `2,952%` A) | `0` | Dipertahankan |
| **`2`** | **`name='2'`, `ragu=1`** | **`162.532`** | **`0` (`0,000%` fitur / `0,000%` A)** | **`2`** | **Dihapus (1 fitur saja)** |

Hanya satu fitur (**indeks `2`**) yang memenuhi kriteria terbesar dengan irisan `0%` terhadap `penganotasi_A`. Salinan fitur utuh disimpan di luar git (`kurasi/kalteng_2019-09-24_B_fitur2_dihapus.geojson`) agar dapat dipulihkan.

---

## 3. Pengecualian `riau_2019-08-12` (Langkah 3)

- Berkas `penganotasi_A` dan `penganotasi_B` untuk `riau_2019-08-12` **tetap disimpan utuh (tidak dihapus)** di paket `v3`.
- Adegan ditandai **`dikecualikan`** di `manifest.json` dan di berkas reusable [`eval/daftar_pengecualian_g2.json`](../../eval/daftar_pengecualian_g2.json) dengan alasan: *"asap tipis dan tidak terlihat pada komposit; penganotasi tidak sepakat; dikecualikan berdasarkan pemeriksaan citra oleh pemilik"*.
- Perubahan kode minimal pada [`eval/kesepakatan_anotasi.py`](../../eval/kesepakatan_anotasi.py): penambahan helper `muat_daftar_pengecualian(path_json)` dan parameter opsional `kecualikan: set[str] | None = None` pada `evaluasi_paket_gelombang2` (bawaan `None`, perilaku lama tidak berubah).

---

## 4. Status `kalteng_2019-10-18` (Langkah 4)

- Adegan ini **tidak diubah**.
- `penganotasi_A`: negatif (`0` fitur, `0 px`).
- `penganotasi_B`: memiliki **1 fitur kecil (`46 px`, `Polygon`)** dengan properti `notes: "tidak ada asap, semua kumpulan awan dingin"` (kemungkinan coretan; IoU tak terdefinisi, positif palsu B terhadap A = `46 px`).

---

## 5. Perbandingan Kesepakatan `penganotasi_A` vs `penganotasi_B` (`v2` vs `v3`)

Aturan konsensus tetap (tidak diubah): **asap (`1`)** = `A & B`; **bukan asap (`0`)** = `~A & ~B`; **ragu (`255`)** = `A xor B`.

| Adegan | Versi | Luas A (px) | Luas B (px) | Tidak Sepakat (px) | Konsensus Asap (px) | IoU | Dice | Cohen's $\kappa$ |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `kalteng_2019-09-24` | `v2` | `9.282` | `171.988` | `164.414` | `8.428` | `0,0488` | `0,0930` | `0,0353` |
| `kalteng_2019-09-24` | **`v3`** | `9.282` | **`9.457`** | **`1.883`** | `8.428` | **`0,8174`** | **`0,8995`** | **`0,8962`** |
| `kalteng_2019-10-18` | `v2` / `v3` | `0` | `46` | `46` | `0` | *N/A* | *N/A* | *N/A* |
| `kalteng_2023-10-02` | `v2` / `v3` | `24.996` | `28.203` | `16.453` | `18.373` | `0,5276` | `0,6907` | `0,6601` |
| `riau_2019-08-12` | `v2` | `53.286` | `9.951` | `62.125` | `556` | `0,0089` | `0,0176` | `-0,0204` |
| `riau_2019-08-12` | `v3` | — | — | — | — | *dikecualikan* | *dikecualikan* | *dikecualikan* |
| **Rata-rata positif** | `v2` (3 adegan) | — | — | — | — | `0,1951` | `0,2671` | `0,2250` |
| **Rata-rata positif** | **`v3` (2 adegan)** | — | — | — | — | **`0,6725`** | **`0,7951`** | **`0,7782`** |

---

## 6. Caveat Wajib

1. **Jumlah adegan sangat terbatas:** Setelah kurasi tersisa **3 adegan** (hanya **2 adegan positif** yang terdefinisi untuk IoU dan 1 adegan negatif).
2. **Tidak ada validasi Riau:** Adegan `riau_2019-08-12` dikecualikan sehingga paket `v3` **tidak memiliki validasi untuk wilayah Riau**.
3. **Transparansi kurasi manual:** Kenaikan kesepakatan dari `v2` ke `v3` (`IoU` rata-rata `0,1951` → `0,6725`) bergantung langsung pada keputusan penghapusan manual satu poligon (`idx=2`) dan pengecualian adegan Riau; hal ini **wajib dilaporkan secara terbuka** dalam publikasi/paper beserta status persetujuan `penganotasi_B` (`belum dikonfirmasi`).
