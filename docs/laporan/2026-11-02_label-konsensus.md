# Laporan Pembuatan Label Konsensus Penganotasi A dan B [Usulan desain]

Laporan ini mendokumentasikan metodologi, formulasi matematis, dan hasil pembentukan label konsensus biner-teranotasi antara penganotasi A dan penganotasi B untuk 3 adegan pilot Kalimantan Tengah (`asap_2019-09-05`, `asap_2019-09-14`, dan `terkini_2026-10-23`), sesuai format Bagian 11 (A–G) pedoman proyek Upwind.

---

### A. Tugas dan Cabang (Hash)
- **Tugas**: Pembuatan skrip pembangun label konsensus `eval/konsensus.py`, modul uji unit `eval/test_konsensus.py`, pembangkitan citra label PNG uint8 3 kelas di direktori lokal eksternal, dan dokumentasi keterbatasan.
- **Cabang**: `laptop1/kesepakatan`
- **Worktree**: `C:\Users\ADMIN\kesepakatan`
- **Dasar Commit**: `2af00ec` (hasil penggabungan `origin/main` commit `f7c9ad0` ke `laptop1/kesepakatan`)

---

### B. Perintah yang Dijalankan dan Keluaran Penting (Apa Adanya)

1. **Penggabungan `origin/main` ke `laptop1/kesepakatan`**:
   - `git merge origin/main`: konflik konten hanya terjadi pada `Changelog.md`, diselesaikan bersih dengan mempertahankan seluruh entri berurutan kronologis terbaru di atas.
2. **Pembangunan Label Konsensus 3 Adegan**:
   - Perintah: `python eval/konsensus.py --adegan-dir docs/anotasi/kalteng --out-dir D:\upwind_data\anotasi_pilot\konsensus`
   - Berkas luaran tersimpan:
     - `D:\upwind_data\anotasi_pilot\konsensus\label_asap_2019-09-05.png` (4.250 byte)
     - `D:\upwind_data\anotasi_pilot\konsensus\label_asap_2019-09-14.png` (5.625 byte)
     - `D:\upwind_data\anotasi_pilot\konsensus\label_terkini_2026-10-23.png` (5.028 byte)
     - `D:\upwind_data\anotasi_pilot\konsensus\ringkasan_konsensus.json` (2.439 byte)
3. **Eksekusi Pengujian Unit**:
   - `python -m unittest eval/test_konsensus.py -v`: 5 uji sintetis lulus (0,086 detik).

---

### C. Hasil Terverifikasi

#### 1. Rumus dan Definisi Partisi Konsensus [Usulan desain]
Misalkan grid berukuran $H \times W$ ($460 \times 640$, total $294.400$ piksel). Untuk masing-masing penganotasi $k \in \{A, B\}$, himpunan piksel poligon asap dipisahkan berdasarkan atribut keraguan:
- $M_{k,\text{pasti}}$: poligon dengan `ragu != 1` (dan bukan `True`).
- $M_{k,\text{ragu}}$: poligon dengan `ragu == 1` (atau `True`).

Area keraguan fitur gabungan:
$$R_{\text{fitur}} = M_{A,\text{ragu}} \cup M_{B,\text{ragu}}$$

Larik label konsensus $L(x, y) \in \{0, 1, 255\}$ dipartisi secara eksak tanpa tumpang tindih:
1. **Kelas 1 — Asap Pasti**: Area yang disepakati oleh kedua penganotasi tanpa adanya atribut ragu:
   $$P = (M_{A,\text{pasti}} \cap M_{B,\text{pasti}}) \setminus R_{\text{fitur}}$$
2. **Kelas 255 — Ragu Total**: Area di mana terjadi perselisihan delineasi (hanya salah satu yang menandai asap) atau salah satu penganotasi menandai ragu:
   $$R = (M_{A,\text{pasti}} \setminus M_{B,\text{pasti}}) \cup (M_{B,\text{pasti}} \setminus M_{A,\text{pasti}}) \cup R_{\text{fitur}}$$
   dengan rincian:
   - $\text{Hanya } A = M_{A,\text{pasti}} \setminus (M_{B,\text{pasti}} \cup R_{\text{fitur}})$
   - $\text{Hanya } B = M_{B,\text{pasti}} \setminus (M_{A,\text{pasti}} \cup R_{\text{fitur}})$
3. **Kelas 0 — Bukan Asap**: Area di luar seluruh poligon yang digambar oleh kedua penganotasi:
   $$N = \Omega \setminus (M_{A,\text{pasti}} \cup M_{A,\text{ragu}} \cup M_{B,\text{pasti}} \cup M_{B,\text{ragu}})$$
   di mana $\Omega$ adalah seluruh semesta grid piksel $640 \times 460$. Terbukti bahwa $P \cup R \cup N = \Omega$ dan ketiganya saling lepas (*mutually exclusive*).

#### 2. Tabel Fraksi Piksel per Adegan

| Adegan | Kelas 1: Asap Pasti | Kelas 255: Ragu Total | Rincian: Hanya A | Rincian: Hanya B | Rincian: Ragu Fitur | Kelas 0: Bukan Asap | Total Piksel Grid |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`asap_2019-09-05`** | 8.184 px<br>**(2,780%)** | 16.216 px<br>**(5,508%)** | 4.250 px<br>(1,444%) | 11.966 px<br>(4,065%) | 0 px<br>(0,000%) | 270.000 px<br>**(91,712%)** | 294.400 px<br>(100%) |
| **`asap_2019-09-14`** | 61.220 px<br>**(20,795%)** | 69.459 px<br>**(23,593%)** | 6.241 px<br>(2,120%) | 63.218 px<br>(21,474%) | 0 px<br>(0,000%) | 163.721 px<br>**(55,612%)** | 294.400 px<br>(100%) |
| **`terkini_2026-10-23`** | 70.212 px<br>**(23,849%)** | 36.860 px<br>**(12,520%)** | 8.041 px<br>(2,731%) | 28.819 px<br>(9,789%) | 0 px<br>(0,000%) | 187.328 px<br>**(63,630%)** | 294.400 px<br>(100%) |

**Pengamatan Data Riil**:
- Pada ketiga adegan, komponen **"Hanya B"** mendominasi kelas ragu secara ekstrem (misalnya pada 14 Sep: $21{,}474\%$ berbanding $2{,}120\%$ untuk "Hanya A"). Ini membuktikan bahwa disparitas anotasi bersumber dari kecenderungan sistematis penganotasi B yang melingkupi area yang jauh lebih luas daripada penganotasi A.
- Nilai kolom `ragu` pada GeoJSON kedua penganotasi bernilai 0 atau belum terisi sehingga $R_{\text{fitur}} = 0$, dan seluruh kelas 255 murni berasal dari ketidaksepakatan spasial batas poligon.

---

### D. BELUM DIVERIFIKASI dan Catatan Keterbatasan

1. **Bukan Kebenaran Mutlak**: Label konsensus ini **TIDAK boleh dinyatakan sebagai kebenaran darat mutlak (*ground truth*)**. Ini hanyalah kesepakatan mekanis antara dua anotator manusia yang memiliki perbedaan persepsi visual yang signifikan.
2. **Keterbatasan Ukuran Sampel**: Hanya mencakup 3 adegan pilot di Kalimantan Tengah (belum mencakup variabilitas musiman maupun wilayah Riau).
3. **Dugaan Ketidakindependenan Anotasi B**: Terdapat kemiripan visual yang mencurigakan antara poligon penganotasi B tanggal 14 Sep dan 23 Okt (tumpang tindih IoU antar-adegan mencapai $0{,}6763$), yang memunculkan dugaan bahwa poligon mungkin disalin antarlapis di QGIS tanpa digambar ulang sepenuhnya dari citra hari itu. Hal ini belum dapat dikonfirmasi sebelum ada klarifikasi dari penganotasi B.
4. **Ambiguitas Asap Tipis di Batas**: Batas terluar asap tipis/difus pada citra satelit optik siang hari bersifat sangat subjektif, sehingga batas piksel kelas 255 mengandung ketidakpastian fisik yang tinggi.
5. **Dua Skenario Pelaporan Model**: Setiap pelatihan dan evaluasi model segmentasi berbasis label konsensus ini wajib dilaporkan dalam dua skenario terpisah:
   - **Skenario 1 (Konservatif)**: Seluruh piksel ragu (255) diperlakukan sebagai **bukan asap** (kelas 0).
   - **Skenario 2 (Abaikan / Masked)**: Seluruh piksel ragu (255) **diabaikan** dari fungsi kerugian (*loss*) dan penghitungan metrik evaluasi (`ignore_index = 255`).

---

### E. Penyimpangan dari Tugas
- Tidak ada penyimpangan.

---

### F. Dampak ke Gerbang
- Memenuhi prasyarat penyusunan data label konsensus untuk evaluasi awal di Gerbang G2. Namun Gerbang G2 belum ditutup sebelum adanya reviu independen dan keputusan pemilik atas keabsahan label 14 Sep penganotasi B.

---

### G. Usulan Langkah Berikutnya
- Melakukan pembaruan node diagram proses pada `docs/DIAGRAM_PROSES.md` dan mempersiapkan pengajuan Pull Request cabang `laptop1/kesepakatan` ke `main`.

**Diagram diperbarui**: tidak (pembaruan diagram dilakukan pada langkah berikutnya).

---

## Keterangan penganotasi B (pesan lisan, 2 Nov 2026)

Berikut adalah pernyataan lisan yang disampaikan oleh penganotasi B pada 2 November 2026:
- B menyatakan menggambar anotasi 14 September di atas citra 14 September dan jalur berkas yang tersimpan di dalam proyek `.qgz`-nya adalah jalur basi (*stale path*).
- B menyatakan menggambar anotasi 23 Oktober dari nol, sehingga dugaan bahwa poligon tersebut merupakan salinan dibantah langsung oleh pembuatnya.
- B mengonfirmasi semantik ID kelas: nilai ID 1 = asap pekat dan ID 2 = asap tipis; B hanya memakai ID 1 pada adegan 14 September.
- B menganggap gumpalan putih di sebelah kiri citra 14 September sebagai asap (bukan awan), sedangkan A tidak menggambarnya (sehingga area tersebut berstatus 255 pada label konsensus).

