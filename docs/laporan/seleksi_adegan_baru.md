# Seleksi Adegan Satelit Baru untuk Anotasi Label Asap (Kalimantan Tengah & Riau)

> [!IMPORTANT]
> **Status Dokumen & Batasan Operasional:**
> Dokumen ini memuat usulan seleksi **6 adegan baru** (3 Kalimantan Tengah, 3 Riau) untuk anotasi label asap Himawari dari 22 kandidat pada `docs/kandidat_hari_asap.md`. Sesuai batasan tugas, **TIDAK ADA pengunduhan berkas citra Himawari dan TIDAK ADA pembuatan dataset atau anotasi yang dijalankan** pada tahap ini. **[Usulan desain]**
> Ketersediaan data Himawari B01–B04, B07, dan B13 pada bucket AWS S3 `noaa-himawari8` dan `noaa-himawari9` diverifikasi murni melalui XML S3 `list-type=2` dan HTTP `HEAD` tanpa mengunduh isi berkas. **[Literatur]**

---

## 1. Latar Belakang dan Adegan yang Sudah Dianotasi

Hingga fase saat ini, label kanonik Upwind (`docs/anotasi/kalteng/`) baru mencakup **3 adegan Kalimantan Tengah**:
1. `asap_2019-09-05` (Kalteng, 03:00 UTC, Himawari-8) — Awal eskalasi asap September 2019. **[Literatur]**
2. `asap_2019-09-14` (Kalteng, 03:00 UTC, Himawari-8) — Puncak kebakaran masif Kalteng. **[Literatur]**
3. `terkini_2026-10-23` (Kalteng, 03:00 UTC, Himawari-9) — Kebakaran aktif terkini sensor H9. **[Literatur]**

Wilayah **Riau belum memiliki label kanonik**: berkas `docs/anotasi/riau/asap_2019-09-14/anotasi_riau_asap_2019-09-14.geojson` hanya berisi template kosong (`"features": []`) dan `docs/KONTEKS_DAN_LANGKAH.md` mencatat bahwa Riau pada `2019-09-14` didominasi tutupan awan dingin serta adegan pilot `bersih_2019-10-15` tampak berawan secara visual. **[Literatur]**

Selain 3 adegan teranotasi tersebut, 8 adegan pilot pada `pipeline/unduh_pilot_8_adegan.py` juga memuat `asap_2019-09-12` (hanya berjarak 2 hari dari `asap_2019-09-14`), `bersih_2019-10-15`, dan `awan_2019-01-15`. Agar 6 adegan yang diusulkan benar-benar adegan baru (belum pernah dianotasi maupun diunduh ke `D:\upwind_data\noaa-himawari*`), seluruh pilihan diambil dari kandidat di luar 8 adegan pilot tersebut. **[Usulan desain]**

---

## 2. Kriteria Seleksi dan Penyaringan 22 Kandidat

Keenam adegan dipilih berdasarkan empat kriteria berikut:

1. **Ragam Kelas Spektral dan Pengecoh:** Mencakup **asap pekat**, **asap tipis/kabur**, **awan tebal sebagai pengecoh**, dan **hari bersih** sesuai definisi kelas `docs/PROTOKOL_ANOTASI.md`. Klasifikasi awal dari hitungan titik panas NASA FIRMS bersifat proksi tidak langsung dan berstatus **[Asumsi]** hingga dikonfirmasi visual melalui NASA Worldview. **[Literatur]**
2. **Pemisahan Temporal (*Leave-One-Event-Out / LOEO Guard*):** Tidak sama dan tidak berdekatan dengan `asap_2019-09-05`, `asap_2019-09-14`, dan `terkini_2026-10-23`. Mengacu pada `eval/test_split_integrity.py` yang menggabungkan kejadian berjarak $\le 3$ hari, seluruh adegan baru harus berjarak $> 3$ hari dari adegan lama:
   - Kandidat **ditolak** karena sudah ada atau berdekatan: `2019-09-05` (lama), `2019-09-12` (selisih 2 hari dari 14 Sep), `2019-09-13` (selisih 1 hari dari 14 Sep), `2019-09-14` (lama), dan `2026-10-23` (lama). **[Literatur]**
3. **Perekaman Siang Hari Wilayah Setempat:** Sudut zenit surya (*Solar Zenith Angle / SZA*) dihitung memakai fungsi `hitung_sudut_zenit_surya` pada `pipeline/pembuat_dataset.py` untuk koordinat grid resmi `KOTAK_GRID` (`kalteng`: `-0.2` s.d. `-4.8` LS, `109.8` s.d. `116.2` BT; `riau`: `2.4` LU s.d. `-2.6` LS, `97.5` s.d. `106.5` BT) dengan syarat `daylight = (SZA < 85 deg)`. **[Literatur]**
   - **Kalimantan Tengah:** Dipilih `03:00 UTC` (10:00 WIB / 11:00 WITA; konteks `02:20, 02:30, 02:50 UTC` menghindari jendela *housekeeping* JMA `02:40 UTC`). **[Usulan desain]**
   - **Riau:** Dipilih `04:00 UTC` (11:00 WIB; konteks `03:20, 03:30, 03:50 UTC`) karena tengah hari matahari di Riau (`102,0 deg BT`) jatuh sekitar `05:12 UTC`, sehingga `04:00 UTC` menurunkan SZA ke $24,56^\circ\text{--}28,79^\circ$ (dibanding $37,28^\circ\text{--}40,30^\circ$ pada `03:00 UTC`), lebih dekat ke lintasan *Terra MODIS* Sumatra, dan bebas jeda `02:40 UTC`. **[Usulan desain]**
4. **Ketersediaan Data AWS S3 (`B01–B04` dan `B13`, plus `B07` dan 3 Bingkai Konteks):** Diverifikasi langsung lewat `list-type=2` dan HTTP `HEAD` pada `noaa-himawari8` serta `noaa-himawari9`. **[Literatur]**

---

## 3. Ringkasan 6 Adegan Baru Terpilih (3 Kalteng + 3 Riau)

| No | ID Usulan | Wilayah | Tanggal | Satelit | Jam Kunci (UTC) | Konteks (UTC) | Hotspot VIIRS SNPP (`firms_cache`) | Kelas Diharapkan **[Asumsi]** | Jarak Min. ke Adegan Lama | SZA Pusat (Rentang 4 Sudut) | Status S3 (`HEAD`) |
| :-: | :--- | :-: | :-: | :-: | :-: | :-: | :-: | :--- | :-: | :-: | :-: |
| 1 | `kalteng_2023-10-02` | Kalteng | 2023-10-02 | H9 | `03:00` | `02:20, 02:30, 02:50` | 2.561 | Asap pekat (El Niño 2023) | 1.117 hari | $19,32^\circ$ ($16,18^\circ\text{--}22,71^\circ$) | 30/30 HTTP 200 |
| 2 | `kalteng_2019-10-04` | Kalteng | 2019-10-04 | H8 | `03:00` | `02:20, 02:30, 02:50` | 119 | Asap tipis / sedang | 20 hari | $19,19^\circ$ ($15,95^\circ\text{--}22,65^\circ$) | 15/15 HTTP 200 |
| 3 | `kalteng_2019-10-18` | Kalteng | 2019-10-18 | H8 | `03:00` | `02:20, 02:30, 02:50` | 32 | Hari bersih (pasca-hujan) | 34 hari | $19,35^\circ$ ($15,58^\circ\text{--}23,18^\circ$) | 15/15 HTTP 200 |
| 4 | `riau_2019-08-12` | Riau | 2019-08-12 | H8 | `04:00` | `03:20, 03:30, 03:50` | 596 | Asap pekat (puncak Ags 2019) | 24 hari | $24,56^\circ$ ($19,53^\circ\text{--}29,64^\circ$) | 15/15 HTTP 200 |
| 5 | `riau_2019-08-10` | Riau | 2019-08-10 | H8 | `04:00` | `03:20, 03:30, 03:50` | 148 | Asap tipis / transisi | 26 hari | $24,98^\circ$ ($19,96^\circ\text{--}30,03^\circ$) | 15/15 HTTP 200 |
| 6 | `riau_2019-01-17` | Riau | 2019-01-17 | H8 | `04:00` | `03:20, 03:30, 03:50` | 4 | Awan tebal (pengecoh monsun) | 231 hari | $28,79^\circ$ ($23,96^\circ\text{--}33,70^\circ$) | 15/15 HTTP 200 |

Catatan jumlah titik panas: angka 2.561, 119, 32, 596, 148, dan 4 dihitung langsung dari berkas `D:\upwind_data\firms_cache\*_VIIRS_SNPP_SP_*.csv` pada kotak FIRMS (`pipeline/unduh_hotspot_firms.py`). Data NOAA-20 di cache lokal belum tersedia untuk semua tanggal tersebut (pada `docs/kandidat_hari_asap.md` tercantum 481 untuk `2019-08-12` Riau) sehingga tidak dijadikan acuan utama di tabel ini. **[Literatur]**

---

## 4. Rincian Per Adegan: Alasan, Risiko, dan Perkiraan Ukuran Unduhan

Seluruh ukuran unduhan di bawah dihitung dari penjumlahan `Content-Length` HTTP `HEAD` aktual per berkas `.DAT.bz2`. Dua metrik disajikan:
- **Minimal ($t_0$ `B01–B04, B13`)**: syarat minimum band kriteria seleksi (tanpa `B07` dan tanpa bingkai konteks).
- **Standar Pipeline 15-Kanal (`pembuat_dataset.py`)**: 1 bingkai kunci $t_0$ (`B01–B04, B07, B13`) + 3 bingkai konteks ($t_{-40}, t_{-30}, t_{-10}$ untuk `B03, B04, B13`) mengikuti `pipeline/unduh_pilot_8_adegan.py`. **[Literatur]**

### 4.1 `kalteng_2023-10-02` (Kalimantan Tengah — Asap Pekat, H9)
- **Tanggal & Jam UTC:** `2023-10-02`, kunci `03:00 UTC` (10:00 WIB / 11:00 WITA), konteks `02:20, 02:30, 02:50 UTC`.
- **Alasan Dipilih:** Kandidat nomor 8 pada `docs/kandidat_hari_asap.md` dengan 2.561 titik panas VIIRS SNPP (El Niño 2023). Memberi sampel asap pekat kedua pada sensor Himawari-9 agar model tidak hanya mengenal H9 dari satu kejadian (`terkini_2026-10-23`), sekaligus berjarak $\ge 3$ tahun dari seluruh adegan lama. **[Usulan desain]**
- **Sudut Matahari:** SZA pusat $19,32^\circ$, rentang sudut $16,18^\circ\text{--}22,71^\circ$, `daylight = True`. **[Literatur]**
- **Risiko:**
  - *Awan:* Kemungkinan awan tinggi/sirus bercampur di atas gumpalan asap El Niño; tetap berstatus **[Asumsi]** sebelum verifikasi NASA Worldview.
  - *Sudut matahari:* Rendah (pencahayaan siang sangat baik, $< 23^\circ$).
  - *Data tidak lengkap / kompatibilitas resolusi:* Jendela `02:40 UTC` kosong di S3 (HTTP 404, dihindari). Pada H9, `B03` **hanya** tersedia pada resolusi `R05` (0,5 km), bukan `R10`/`R20` (HTTP 404), sehingga memerlukan *area-averaging* di `pembuat_dataset.py` dan berisiko bias ketajaman lintas sensor H8 vs H9. **[Literatur]**
- **Perkiraan Ukuran Unduhan (30 berkas segmen `S0510`+`S0610`):**
  - Minimal ($t_0$ `B01–B04, B13`, 10 berkas): `159.606.877` B = `159,61 MB` (`152,21 MiB`).
  - Lengkap 15-kanal ($t_0$ + `B07` + 3 konteks, 30 berkas): `513.462.982` B = `513,46 MB` (`489,68 MiB`).
  - *Koreksi atas estimasi lama:* `docs/kandidat_hari_asap.md` sebelumnya menulis `~70 MB` untuk H9; hasil `HEAD` nyata membuktikan ukuran penuh 15-kanal H9 (`B03` `R05`) adalah **513,46 MB** (konsisten pula dengan `pilot_head_cache.json` untuk `terkini_2026-10-23` sebesar `499.138.300` B = `499,14 MB`). **[Literatur]**

### 4.2 `kalteng_2019-10-04` (Kalimantan Tengah — Asap Tipis/Sedang, H8)
- **Tanggal & Jam UTC:** `2019-10-04`, kunci `03:00 UTC` (10:00 WIB / 11:00 WITA), konteks `02:20, 02:30, 02:50 UTC`.
- **Alasan Dipilih:** Kandidat nomor 15 dengan 119 titik panas VIIRS SNPP pada fase penurunan kebakaran awal Oktober 2019, sehingga berpeluang menampilkan asap tipis/kabur terpisah dari kebakaran masif September. Terpisah 20 hari dari `asap_2019-09-14` dan 29 hari dari `asap_2019-09-05`. **[Usulan desain]**
- **Sudut Matahari:** SZA pusat $19,19^\circ$, rentang sudut $15,95^\circ\text{--}22,65^\circ$, `daylight = True`. **[Literatur]**
- **Risiko:**
  - *Awan & kelas:* Awal Oktober merupakan masa transisi menuju hujan; dengan 119 titik panas, asap bisa tipis, tertiup angin keluar kotak, atau tertutup awan (**[Asumsi]** sebelum inspeksi Worldview).
  - *Sudut matahari:* Rendah (siang optimal).
  - *Data tidak lengkap:* Jendela `02:40 UTC` HTTP 404 (dihindari dengan konteks `02:20, 02:30, 02:50 UTC`). H8 wajib mengunduh berkas penuh `S0101` karena segmen `S0510`/`S0610` tidak tersedia di S3 (HTTP 404). **[Literatur]**
- **Perkiraan Ukuran Unduhan (15 berkas `S0101`):**
  - Minimal ($t_0$ `B01–B04, B13`, 5 berkas): `308.587.743` B = `308,59 MB` (`294,29 MiB`).
  - Lengkap 15-kanal ($t_0$ + `B07` + 3 konteks, 15 berkas): `542.556.577` B = `542,56 MB` (`517,42 MiB`).

### 4.3 `kalteng_2019-10-18` (Kalimantan Tengah — Hari Bersih, H8)
- **Tanggal & Jam UTC:** `2019-10-18`, kunci `03:00 UTC` (10:00 WIB / 11:00 WITA), konteks `02:20, 02:30, 02:50 UTC`.
- **Alasan Dipilih:** Kandidat nomor 18 (32 titik panas VIIRS SNPP, fase pasca hujan stabil sejak 12 Okt menurut rujukan PMC11531407 pada `unduh_himawari_fm1.py`). Mengisi kontrol hari bersih Kalteng yang baru dan menggantikan `bersih_2019-10-15` yang pada inspeksi pilot ternyata berawan. Terpisah 14 hari dari `2019-10-04` dan 34 hari dari `asap_2019-09-14`. **[Usulan desain]**
- **Sudut Matahari:** SZA pusat $19,35^\circ$, rentang sudut $15,58^\circ\text{--}23,18^\circ$, `daylight = True`. **[Literatur]**
- **Risiko:**
  - *Awan:* Masih ada kemungkinan tutupan awan pasca-hujan atau sisa kabut lokal meskipun titik panas rendah (**[Asumsi]**).
  - *Sudut matahari:* Rendah.
  - *Data tidak lengkap:* Sama seperti H8 lainnya (`02:40 UTC` HTTP 404, wajib full-disk `S0101`).
- **Perkiraan Ukuran Unduhan (15 berkas `S0101`):**
  - Minimal ($t_0$ `B01–B04, B13`, 5 berkas): `302.690.621` B = `302,69 MB` (`288,67 MiB`).
  - Lengkap 15-kanal ($t_0$ + `B07` + 3 konteks, 15 berkas): `532.534.734` B = `532,53 MB` (`507,86 MiB`).

### 4.4 `riau_2019-08-12` (Riau — Asap Pekat, H8)
- **Tanggal & Jam UTC:** `2019-08-12`, kunci `04:00 UTC` (11:00 WIB), konteks `03:20, 03:30, 03:50 UTC`.
- **Alasan Dipilih:** Kandidat nomor 10 (596 titik panas VIIRS SNPP; puncak kebakaran Riau Agustus 2019), menjadi contoh utama **asap pekat** untuk memulai pelabelan wilayah Riau. Terpisah 24 hari dari `asap_2019-09-05`. **[Usulan desain]**
- **Sudut Matahari:** SZA pusat $24,56^\circ$, rentang sudut $19,53^\circ\text{--}29,64^\circ$, `daylight = True`. **[Literatur]**
- **Risiko:**
  - *Awan & kelas:* Sebagian wilayah Riau/Selat Malaka dapat tertutup awan konvektif atau memiliki air laut keruh sebagai pengacau optik (**[Asumsi]**).
  - *Sudut matahari:* Sedikit lebih tinggi dibanding Kalteng karena lintang dan bujur Sumatra lebih ke barat ($24,56^\circ$ pada `04:00 UTC`), tetap sangat aman untuk kanal tampak.
  - *Data tidak lengkap:* Semua 15 berkas `S0101` lengkap (`03:40 UTC` juga ada, sehingga jeda `-40, -30, -10` menit tepat tanpa bolong `02:40 UTC`). **[Literatur]**
- **Perkiraan Ukuran Unduhan (15 berkas `S0101`):**
  - Minimal ($t_0$ `B01–B04, B13`, 5 berkas): `302.058.438` B = `302,06 MB` (`288,07 MiB`).
  - Lengkap 15-kanal ($t_0$ + `B07` + 3 konteks, 15 berkas): `532.431.656` B = `532,43 MB` (`507,77 MiB`).

### 4.5 `riau_2019-08-10` (Riau — Asap Tipis/Sedang, H8)
- **Tanggal & Jam UTC:** `2019-08-10`, kunci `04:00 UTC` (11:00 WIB), konteks `03:20, 03:30, 03:50 UTC`.
- **Alasan Dipilih:** Kandidat nomor 14 (148 titik panas VIIRS SNPP), satu-satunya kandidat kelas **Sedang / asap tipis** untuk wilayah Riau di tabel 22 kandidat `docs/kandidat_hari_asap.md`. Terpisah 26 hari dari `asap_2019-09-05`. **[Usulan desain]**
- **Sudut Matahari:** SZA pusat $24,98^\circ$, rentang sudut $19,96^\circ\text{--}30,03^\circ$, `daylight = True`. **[Literatur]**
- **Risiko:**
  - *Kebocoran antar-adegan (LOEO):* Selisih waktu terhadap `riau_2019-08-12` hanya **2 hari** ($\le 3$ hari ambang LOEO pada `eval/test_split_integrity.py`). Oleh karena itu, kedua adegan Riau Agustus 2019 ini **wajib dikelompokkan dalam fold kejadian yang sama** pada pembagian latih/uji untuk mencegah kebocoran data. (Alternatif terpisah $> 3$ hari adalah `2019-08-08` yang berjarak 4 hari dari 12 Ags, tetapi pada tabel kandidat tergolong `Padat` dengan 403 hotspot). **[Usulan desain]**
  - *Awan & kelas:* Dengan 148 titik panas, asap tipis bisa tersamarkan awan rendah atau sirus (**[Asumsi]**).
  - *Sudut matahari & data:* SZA $24,98^\circ$; kelengkapan berkas S3 15/15 HTTP 200.
- **Perkiraan Ukuran Unduhan (15 berkas `S0101`):**
  - Minimal ($t_0$ `B01–B04, B13`, 5 berkas): `302.777.881` B = `302,78 MB` (`288,75 MiB`).
  - Lengkap 15-kanal ($t_0$ + `B07` + 3 konteks, 15 berkas): `533.690.024` B = `533,69 MB` (`508,97 MiB`).

### 4.6 `riau_2019-01-17` (Riau — Awan Tebal Pengecoh, H8)
- **Tanggal & Jam UTC:** `2019-01-17`, kunci `04:00 UTC` (11:00 WIB), konteks `03:20, 03:30, 03:50 UTC`.
- **Alasan Dipilih:** Kandidat nomor 20 (hanya 4 titik panas VIIRS SNPP pada musim hujan monsun barat Januari 2019). Menyediakan sampel kontrol negatif **awan tebal sebagai pengecoh** khusus wilayah Riau, melengkapi variasi kelas di Sumatra dan terpisah $> 7$ bulan dari seluruh adegan lama. **[Usulan desain]**
- **Sudut Matahari:** SZA pusat $28,79^\circ$, rentang sudut $23,96^\circ\text{--}33,70^\circ$, `daylight = True`. **[Literatur]**
- **Risiko:**
  - *Awan:* Tutupan awan sangat tinggi dapat membuat seluruh kisi didominasi awan dingin ($TB_{13} < 265\text{ K}$), sehingga rasio daratan terlihat sangat kecil (**[Asumsi]**).
  - *Sudut matahari:* Deklinasi matahari selatan pada Januari membuat SZA sedikit lebih besar ($28,79^\circ$), namun tetap jauh di bawah ambang siang $85^\circ$.
  - *Data tidak lengkap:* Kelengkapan S3 15/15 HTTP 200; tidak menyentuh jendela `02:40 UTC`.
- **Perkiraan Ukuran Unduhan (15 berkas `S0101`):**
  - Minimal ($t_0$ `B01–B04, B13`, 5 berkas): `312.564.704` B = `312,56 MB` (`298,08 MiB`).
  - Lengkap 15-kanal ($t_0$ + `B07` + 3 konteks, 15 berkas): `548.535.411` B = `548,54 MB` (`523,12 MiB`).

---

## 5. Hasil Verifikasi Nyata AWS S3 (Listing & HEAD, Termasuk Kegagalan)

Pengujian dilakukan langsung pada 29 November 2026 terhadap bucket AWS S3 tanpa mengunduh isi berkas `.DAT.bz2`. **[Literatur]**

### 5.1 Hasil Sukses per Adegan (HTTP `HEAD`)

| Adegan | Total URL Diuji | HTTP 200 | Gagal | Ukuran $t_0$ (`B01–04,13`) | Ukuran $t_0$ (+`B07`) | Ukuran Total 15-Kanal |
| :--- | :-: | :-: | :-: | :-: | :-: | :-: |
| `kalteng_2023-10-02` (`03:00`) | 30 | 30 | 0 | `159,61 MB` (`159.606.877 B`) | `165,47 MB` (`165.473.379 B`) | `513,46 MB` (`513.462.982 B` / `489,68 MiB`) |
| `kalteng_2019-10-04` (`03:00`) | 15 | 15 | 0 | `308,59 MB` (`308.587.743 B`) | `331,83 MB` (`331.833.160 B`) | `542,56 MB` (`542.556.577 B` / `517,42 MiB`) |
| `kalteng_2019-10-18` (`03:00`) | 15 | 15 | 0 | `302,69 MB` (`302.690.621 B`) | `325,79 MB` (`325.786.037 B`) | `532,53 MB` (`532.534.734 B` / `507,86 MiB`) |
| `riau_2019-08-12` (`04:00`) | 15 | 15 | 0 | `302,06 MB` (`302.058.438 B`) | `324,18 MB` (`324.179.247 B`) | `532,43 MB` (`532.431.656 B` / `507,77 MiB`) |
| `riau_2019-08-10` (`04:00`) | 15 | 15 | 0 | `302,78 MB` (`302.777.881 B`) | `324,80 MB` (`324.795.011 B`) | `533,69 MB` (`533.690.024 B` / `508,97 MiB`) |
| `riau_2019-01-17` (`04:00`) | 15 | 15 | 0 | `312,56 MB` (`312.564.704 B`) | `335,20 MB` (`335.196.646 B`) | `548,54 MB` (`548.535.411 B` / `523,12 MiB`) |
| **Total 6 Adegan** | **105** | **105** | **0** | **`1.688,29 MB` (`1,5723 GiB`)** | **`1.807,26 MB` (`1,6831 GiB`)** | **`3.203,21 MB` (`2,9832 GiB`)** |

### 5.2 Hasil Uji Kasus Gagal dan Penyaringan Kandidat Lain (Nyata dari AWS S3)

1. **Kegagalan Konsisten Jendela `02:40 UTC` (*Housekeeping* JMA):**
   - Pada `list-type=2` terhadap seluruh 15 tanggal kandidat yang disaring (`2015-10-14`, `2015-09-24`, `2019-09-24`, `2023-10-02`, `2023-09-29`, `2019-08-12`, `2019-08-08`, `2019-08-13`, `2019-08-14`, `2019-08-10`, `2019-10-04`, `2019-10-17`, `2019-10-18`, `2019-01-17`, `2019-01-18`), awalan `.../0240/` **selalu mengembalikan 0 objek** (`MISS`).
   - Verifikasi HTTP `HEAD` langsung pada `.../2019/10/04/0240/HS_H08_20191004_0240_B03_FLDK_R10_S0101.DAT.bz2` dan `.../2023/10/02/0240/HS_H09_20231002_0240_B03_FLDK_R05_S0510.DAT.bz2` menghasilkan **HTTP 404**. **[Literatur]**
2. **Kegagalan Berkas Segmen pada Himawari-8:**
   - HTTP `HEAD` pada `https://noaa-himawari8.s3.amazonaws.com/AHI-L1b-FLDK/2019/08/12/0400/HS_H08_20190812_0400_B03_FLDK_R10_S0510.DAT.bz2` dan `.../2019/10/04/0300/HS_H08_20191004_0300_B04_FLDK_R10_S0510.DAT.bz2` keduanya mengembalikan **HTTP 404**, membuktikan H8 hanya memiliki `S0101`. **[Literatur]**
3. **Kegagalan `B03` Resolusi `R10`/`R20` pada Himawari-9:**
   - HTTP `HEAD` pada `HS_H09_20231002_0300_B03_FLDK_R10_S0510.DAT.bz2` dan `..._R20_S0510.DAT.bz2` keduanya mengembalikan **HTTP 404** (`B03` H9 hanya tersedia dalam `R05` ~85 MB/frame). **[Literatur]**
4. **Kegagalan Tanggal Pra-Arsip AWS H8:**
   - HTTP `HEAD` pada `.../2015/07/06/0300/HS_H08_20150706_0300_B03_FLDK_R10_S0101.DAT.bz2` mengembalikan **HTTP 404** (konsisten dengan batas awal arsip AWS 7 Juli 2015). **[Literatur]**
5. **Kandidat Lain yang Diperiksa Listing S3 dan Siap sebagai Cadangan (`21` objek H8 / `160` objek H9 per jam):**
   - `2015-10-14` (Kalteng, 11.558 hotspot, SZA $19,12^\circ$), `2015-09-24` (Kalteng, 2.641 hotspot), `2019-09-24` (Kalteng, 3.159 hotspot), `2023-09-29` (Kalteng, 1.386 hotspot, H9), `2019-08-08` (Riau, 403 hotspot), `2019-08-13` & `2019-08-14` (Kalteng, 728 & 259 hotspot), `2019-10-17` (Riau, 5 hotspot — cadangan hari bersih Riau), dan `2019-01-18` (Kalteng, 1 hotspot — cadangan awan tebal Kalteng) seluruhnya memiliki berkas lengkap pada jendela `03:00`/`04:00 UTC` (kecuali `02:40 UTC` yang selalu 0 objek). **[Literatur]**

---

## 6. Kelayakan Ruang Disk Lokal (Untuk Tahap Pengunduhan Mendatang)

- Ruang kosong terukur pada partisi `D:\` saat laporan ini disusun: `12.992.737.280` B (`12,10 GiB`). **[Literatur]**
- Jika 6 adegan terpilih disetujui untuk diunduh penuh (15 kanal) pada tugas berikutnya, kebutuhan totalnya `3.203.211.384` B (`2,98 GiB`), sehingga sisa ruang `D:\` masih sekitar `9,12 GiB` (belum termasuk `.npz` hasil `pembuat_dataset.py` sekitar ~45–60 MB per adegan). **[Literatur]**

---

## 7. Tindak Lanjut yang Menunggu Keputusan Pemilik

1. **Verifikasi Visual NASA Worldview:** Pengguna memeriksa citra MODIS/VIIRS True Color untuk 6 tanggal terpilih (`2023-10-02`, `2019-10-04`, `2019-10-18` Kalteng; `2019-08-12`, `2019-08-10`, `2019-01-17` Riau) sebelum menyetujui pengunduhan dan pelabelan, serta mengonfirmasi apakah `riau_2019-08-10` (selisih 2 hari dari `2019-08-12`) tetap dipilih atau diganti `riau_2019-08-08` (selisih 4 hari). **[Usulan desain]**
2. **Pembaruan Estimasi `docs/kandidat_hari_asap.md`:** Koreksi angka estimasi unduhan H9 (`~70 MB` -> `~500–513 MB` untuk stack 15-kanal dengan `B03 R05`) dapat dilakukan pada tugas pemeliharaan dokumen terpisah bila disetujui. **[Usulan desain]**
