# Analisis Sensitivitas Parameter Peringkat Titik Panas Hulu Asap (`2026-12-16`)

Dokumen ini mencatat uji sensitivitas satu parameter pada satu waktu (*one-at-a-time* / OFAT), *grid* gabungan kecil ($\Delta\theta \times T$), serta skenario angin lemah ($-50\%$) untuk [`pipeline/smoke_to_source.py`](../../pipeline/smoke_to_source.py) menggunakan modul [`eval/sensitivitas_hulu.py`](../../eval/sensitivitas_hulu.py) dan [`eval/studi_kasus_hulu.py`](../../eval/studi_kasus_hulu.py) **tanpa mengubah parameter default**. Keluaran JSON mentah disimpan di **folder `laporan_lokal/hulu` (luar git)**.

- **Konfigurasi dasar (acuan pembanding):** $\Delta\theta = 45^\circ$, $T = 12\text{ jam}$, $d_{\text{skala}} = 20\text{ km}$, jendela waktu $= \pm 12\text{ jam UTC}$.
- **Metode perbandingan:** jumlah kandidat ($n$), irisan *Jaccard* himpunan Top-5 (`Jaccard@5`), korelasi peringkat *Spearman* ($\rho$) pada kandidat bersama (bernilai `—` bila $< 2$ kandidat bersama), dan apakah kandidat peringkat 1 identik (`Top-1 sama`).

---

## 1. Hasil Terukur (`[Terukur]`)

### 1.1 Adegan `kalteng_2019-09-24` (`03:00 UTC`, angin dasar `10,0 km/h` dari `75°`)

Acuan dasar: $n = 22$, Top-1 = `hp_kalteng_2019-09-24_04580` (`Δt = -9,58 jam`, jarak `2,11 km`, deviasi sudut `39,8°`, FRP `7,26 MW`).

| Kelompok | Variasi | $n$ | `Jaccard@5` | Spearman $\rho$ | Top-1 Sama? |
| :--- | :--- | :---: | :---: | :---: | :---: |
| OFAT $\Delta\theta$ | `30°` | `4` | `0,1250` | `1,0000` | Tidak |
| OFAT $\Delta\theta$ | `45°` *(dasar)* | `22` | `1,0000` | `1,0000` | Ya |
| OFAT $\Delta\theta$ | `60°` | `26` | `0,2500` | `1,0000` | Ya |
| OFAT $T$ | `6 jam` | `7` | `1,0000` | `1,0000` | Ya |
| OFAT $T$ | `12 jam` *(dasar)* | `22` | `1,0000` | `1,0000` | Ya |
| OFAT $T$ | `24 jam` | `22` | `1,0000` | `1,0000` | Ya |
| OFAT `skala_jarak` | `10 km` | `22` | `1,0000` | `0,9876` | Ya |
| OFAT `skala_jarak` | `20 km` *(dasar)* | `22` | `1,0000` | `1,0000` | Ya |
| OFAT `skala_jarak` | `40 km` | `22` | `1,0000` | `0,9808` | Ya |
| OFAT `jendela_waktu` | `±6 jam` | `0` | `0,0000` | `—` | Tidak |
| OFAT `jendela_waktu` | `±12 jam` *(dasar)* | `22` | `1,0000` | `1,0000` | Ya |
| OFAT `jendela_waktu` | `±24 jam` | `51` | `0,0000` | `1,0000` | Tidak |
| Grid $\Delta\theta \times T$ | `30° × 6j` / `12j` / `24j` | `1` / `4` / `4` | `0,2000` / `0,1250` / `0,1250` | `—` / `1,0000` / `1,0000` | Tidak |
| Grid $\Delta\theta \times T$ | `45° × 6j` / `12j` / `24j` | `7` / `22` / `22` | `1,0000` | `1,0000` | Ya |
| Grid $\Delta\theta \times T$ | `60° × 6j` / `12j` / `24j` | `11` / `26` / `67` | `0,2500` | `1,0000` | Ya |
| Angin Lemah (`-50%`) | `5,0 km/h` ($d_{\max} = 60\text{ km}$) | `7` | `1,0000` | `1,0000` | Ya |

### 1.2 Adegan `kalteng_2023-10-02` (`03:00 UTC`, angin dasar `4,7 km/h` dari `148°`)

Acuan dasar: $n = 6$, Top-1 = `hp_kalteng_2023-10-02_06635` (`Δt = +2,35 jam`, jarak `30,26 km`, deviasi sudut `24,2°`, FRP `34,10 MW`).

| Kelompok | Variasi | $n$ | `Jaccard@5` | Spearman $\rho$ | Top-1 Sama? |
| :--- | :--- | :---: | :---: | :---: | :---: |
| OFAT $\Delta\theta$ | `30°` | `3` | `0,6000` | `1,0000` | Ya |
| OFAT $\Delta\theta$ | `45°` *(dasar)* | `6` | `1,0000` | `1,0000` | Ya |
| OFAT $\Delta\theta$ | `60°` | `6` | `1,0000` | `1,0000` | Ya |
| OFAT $T$ | `6 jam` | `0` | `0,0000` | `—` | Tidak |
| OFAT $T$ | `12 jam` *(dasar)* | `6` | `1,0000` | `1,0000` | Ya |
| OFAT $T$ | `24 jam` | `10` | `1,0000` | `1,0000` | Ya |
| OFAT `skala_jarak` | `10 km` | `6` | `0,6667` | `0,8286` | Ya |
| OFAT `skala_jarak` | `20 km` *(dasar)* | `6` | `1,0000` | `1,0000` | Ya |
| OFAT `skala_jarak` | `40 km` | `6` | `1,0000` | `0,9429` | Ya |
| OFAT `jendela_waktu` | `±6 jam` | `6` | `1,0000` | `1,0000` | Ya |
| OFAT `jendela_waktu` | `±12 jam` *(dasar)* | `6` | `1,0000` | `1,0000` | Ya |
| OFAT `jendela_waktu` | `±24 jam` | `11` | `0,4286` | `1,0000` | Tidak |
| Grid $\Delta\theta \times T$ | `30° × 6j` / `12j` / `24j` | `0` / `3` / `7` | `0,0000` / `0,6000` / `0,4286` | `—` / `1,0000` / `1,0000` | Tidak / Ya / Ya |
| Grid $\Delta\theta \times T$ | `45° × 6j` / `12j` / `24j` | `0` / `6` / `10` | `0,0000` / `1,0000` / `1,0000` | `—` / `1,0000` / `1,0000` | Tidak / Ya / Ya |
| Grid $\Delta\theta \times T$ | `60° × 6j` / `12j` / `24j` | `0` / `6` / `14` | `0,0000` / `1,0000` / `1,0000` | `—` / `1,0000` / `1,0000` | Tidak / Ya / Ya |
| Angin Lemah (`-50%`) | `2,35 km/h` ($d_{\max} = 28,2\text{ km}$) | `0` | `0,0000` | `—` | Tidak |

---

## 2. Kesimpulan Jujur & Keterbatasan

1. **Stabilitas keseluruhan: TIDAK STABIL terhadap batas penyaringan keras (*hard cutoffs*).** Mempersempit jendela waktu atau sudut atau menurunkan jarak maksimum dapat membuat himpunan kandidat runtuh menjadi `0` atau mengubah kandidat Top-1 (`Jaccard@5` turun ke `0,0000`–`0,2500`). Sebaliknya, bagi kandidat yang sama-sama lolos (`n_bersama`), urutan relatifnya tetap konsisten (`Spearman ρ = 1,0000` ketika himpunan meluas atau menyempit tanpa perubahan `skala_jarak`, dan `ρ >= 0,8286` saat `skala_jarak` diubah `10–40 km`).
2. **Parameter paling menentukan:**
   - **Jendela waktu (`jendela_waktu_jam`):** paling menentukan pada adegan yang berdekatan dengan jeda lintasan satelit polar. Pada `2019-09-24` (lintasan berjarak `-9,58 jam`), mengecilkan jendela ke `±6 jam` menghapus seluruh kandidat (`0`), sedangkan memperlebar ke `±24 jam` memasukkan kluster hotspot lintasan lain ber-FRP lebih besar (`n = 51`, mengganti seluruh Top-5 dan Top-1). Di `2023-10-02`, memperlebar ke `±24 jam` juga mengganti Top-1 (`Jaccard@5 = 0,4286`).
   - **Bukaan sudut (`Δθ`):** pada `2019-09-24`, kandidat teratas berada di sudut `39,8°` dan `44,1°` sehingga `30°` menyingkirkan Top-1/Top-2 (`Jaccard@5 = 0,1250`), dan `60°` memasukkan kandidat ber-FRP tinggi baru (`Jaccard@5 = 0,2500`).
   - **Durasi transpor (`T`) dan kecepatan angin (`v`):** sangat kritis saat angin lemah dan sumber berjarak puluhan kilometer (`2023-10-02`, `v = 4,7 km/h`, kandidat terdekat `30,26 km`). Menurunkan `T` ke `6 jam` atau kecepatan angin sebesar `50%` membuat $d_{\max} = 28,2\text{ km} < 30,26\text{ km}$ sehingga kandidat menjadi **`0`**.
   - **Skala jarak (`skala_jarak_km`):** paling stabil terhadap identitas Top-1 (`Top-1 sama = Ya` di kedua adegan; `ρ >= 0,8286`).
3. **Tidak memilih konfigurasi "terbaik":** Sesuai praregistrasi metode, parameter default `PARAMETER_HULU_DEFAULT` **tidak diubah**.
4. **Keterbatasan wajib:**
   - **Tanpa kebenaran dasar sumber (*ground truth*):** Analisis ini hanya mengukur stabilitas geometris-heuristik antar-parameter, **bukan** sensitivitas akurasi.
   - **Ukuran sampel hanya `2` adegan Kalimantan Tengah:** Pola kepekaan sangat bergantung pada jeda lintasan VIIRS dan sebaran titik panas lokal di dua tanggal tersebut.
