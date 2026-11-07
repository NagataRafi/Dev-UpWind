# Laporan Analisis Histogram Per Kelas Label dan TB13 di Atas Label Konsensus Terregistrasi

Laporan teknis evaluasi distribusi radiometrik dan termal per kelas label konsensus terregistrasi pada tiga adegan pilot Kalteng, penghitungan jarak Wasserstein-1 dan Bhattacharyya, evaluasi baseline ambang Otsu dua skenario, serta investigasi spasial anomali termal piksel dingin ($TB_{13} < 265$ K) pada poligon anotasi.

---

## A. Tugas dan Cabang

- **Peran**: Agen penulis laptop-1 (Windows/PowerShell).
- **Worktree**: `C:\Users\ADMIN\histogram_kelas` (di luar repositori utama `C:\Users\ADMIN\upwind_proj`).
- **Cabang Git**: `laptop1/histogram-kelas` (dibuat dari `origin/main` commit `a15e548`, hasil merge PR #14).
- **PR Terbuka**: PR #15 (`https://github.com/NagataRafi/Dev-UpWind/pull/15`).
- **Status Data Masukan**: `D:\upwind_data\dataset_p3a_label_v1` dan `D:\upwind_data\dataset_p3a_fisik_v3` hanya dibaca (tanpa modifikasi).
- **Direktori Luaran**: `D:\upwind_data\histogram_kelas\` (luar repo).

---

## B. Perintah yang Dijalankan dan Angka Penting

### 1. Pemetaan Indeks Kanal Satelit Himawari t0

Berdasarkan definisi resmi [`pipeline/pembuat_dataset.py`](file:///c:/Users/ADMIN/histogram_kelas/pipeline/pembuat_dataset.py) (`KANAL_DESKRIPSI`), indeks kanal t0 dipetakan sebagai berikut:

| Simbol Kanal | Indeks Larik | Nama Kanal Internal | Satuan Fisik | Jenis Fitur |
| :--- | :---: | :--- | :--- | :--- |
| **B01** | `0` | `t0_B01_albedo` | Albedo (reflektansi TOA, rentang $[0, 1]$) | Optik (Biru) |
| **B03** | `2` | `t0_B03_albedo` | Albedo (reflektansi TOA, rentang $[0, 1]$) | Optik (Merah) |
| **B04** | `3` | `t0_B04_albedo` | Albedo (reflektansi TOA, rentang $[0, 1]$) | Optik (Vegetasi / NIR) |
| **B13** | `5` | `t0_B13_TB_kelvin` | Kelvin (K) | Inframerah Bersih (*Clean Window*) |

*Catatan*: Seluruh analisis menggunakan fitur bingkai saat ini ($t_0$) murni tanpa tumpukan delta waktu.

---

### 2. Rekonstruksi Mozaik 460x640 dan Penghindaran Penghitungan Ganda

Setiap adegan direkonstruksi dari 6 potongan patch Kalteng ($256 \times 256$) berdasarkan koordinat irisan `KOTAK_GRID["kalteng"]["slices"]`.
- Untuk mencegah bias akibat tumpang tindih patch (kolom overlap 64 px, baris overlap 52 px), seluruh analisis dijalankan di atas kanvas mozaik penuh $460 \times 640$ ($294.400$ piksel).
- **Asersi Tumpang Tindih**: Diimplementasikan asersi identitas numerik pada setiap area tumpang tindih (`assert_array_equal` pada label, mask A, mask B, luar bingkai, dan cloud mask; `assert_allclose` toleransi $10^{-5}$ pada fitur fisik). Asersi lulus $100\%$ tanpa ada disparitas nilai piksel antar-patch.

---

### 3. Definisi Kelas, Penyaringan, dan Jumlah Piksel

#### Definisi Kelas Mutually Exclusive
Di dalam area sah (`luar_bingkai == 0`):
1. **Kelas 1 ("pasti")**: `label == 1` (disepakati oleh penganotasi A dan B tanpa keraguan).
2. **"hanya-A"**: `mask_a == 1` dan `mask_b == 0`.
3. **"hanya-B"**: `mask_b == 1` dan `mask_a == 0`.
4. **Kelas 0 ("bukan")**: `label == 0` (disepakati di luar poligon asap).

#### Penyaringan Piksel
- **Piksel Luar Bingkai**: Tepat $7.680$ piksel ($2{,}61\%$) per adegan dibuang dari seluruh kelas karena berada di luar jangkauan citra anotasi asli $P$.
- **Penyaringan Daylight**: Ketiga adegan pilot diambil pada siang hari tropis dengan sudut zenit surya $SZA \approx 22^{\circ}$ s.d. $25^{\circ}$ (`daylight == True` untuk $100\%$ piksel). Tidak ada piksel yang dibuang karena non-daylight.
- **Total Piksel Sah**: Tepat $286.720$ piksel ($97{,}39\%$) per adegan dianalisis secara lengkap.

#### Tabel Jumlah Piksel Per Kelas Per Adegan

| Adegan | Satelit | Kelas 1 Pasti | Hanya-A | Hanya-B | Kelas 0 Bukan | Total Piksel Sah | Luar Bingkai (Dibuang) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`asap_2019-09-05`** | Himawari-8 | $8.191$ ($2{,}86\%$) | $4.224$ ($1{,}47\%$) | $11.934$ ($4{,}16\%$) | $262.371$ ($91{,}51\%$) | $286.720$ | $7.680$ |
| **`asap_2019-09-14`** | Himawari-8 | $61.101$ ($21{,}31\%$) | $6.227$ ($2{,}17\%$) | $62.300$ ($21{,}73\%$) | $157.092$ ($54{,}79\%$) | $286.720$ | $7.680$ |
| **`terkini_2026-10-23`** | Himawari-9 | $69.998$ ($24{,}41\%$) | $8.010$ ($2{,}79\%$) | $28.402$ ($9{,}91\%$) | $180.310$ ($62{,}89\%$) | $286.720$ | $7.680$ |

---

### 4. Definisi Metodologi Matematis

#### (a) Definisi Ambang Otsu, Resolusi 256 Bin, dan Aturan Tie-Break Plato
Ambang batas univariat Otsu (Otsu, 1979) dihitung dari seluruh piksel sah pada adegan untuk memisahkan latar belakang dan target dengan memaksimalkan variansi antar-kelas (*inter-class variance*):
$$\sigma_B^2(t) = \frac{(\mu_T \omega_1(t) - \mu(t))^2}{\omega_1(t) (1 - \omega_1(t))}$$
di mana:
$$\omega_1(t) = \sum_{i \le t} p_i, \quad \mu(t) = \sum_{i \le t} p_i x_i, \quad \mu_T = \mu(t_{max})$$

- **Jumlah Bin Otsu (256 bin)**: Otsu dikomputasi menggunakan 256 bin linier antara nilai minimum dan maksimum data pada adegan tersebut. Alasan berbeda dari bin tetap: pencarian ambang pemisah univariat pada ruang kontinu membutuhkan resolusi interval yang lebih halus agar tidak terdistorsi oleh batas kuantisasi kasar ($50$ bin albedo atau $65$ bin TB13). Akibatnya, nilai ambang Otsu bersifat kontinu dan bukan merupakan kelipatan diskret dari bin tetap tampilan.
- **Aturan Tie-Break Plato dan Toleransi Relatif Murni**: Pada data bimodal yang memiliki celah kosong di antara dua modus (misal tidak ada piksel di antara awan dan darat), kurva variansi antar-kelas $\sigma_B^2(t)$ mencapai nilai maksimum yang konstan (plato) pada beberapa bin. Jika hanya menggunakan `argmax` bawaan, algoritma akan selalu memilih bin paling kiri (nilai terkecil) dari plato tersebut. Oleh karena itu, diterapkan aturan tie-break titik tengah:
  $$T_{otsu} = \frac{1}{|K_{max}|} \sum_{k \in K_{max}} x_k, \quad K_{max} = \{k \mid |\sigma_B^2(k) - \max(\sigma_B^2)| \le \text{rtol} \times \max(\sigma_B^2)\}$$
  dengan toleransi numerik bawaan kode `eval/histogram_kelas.py`: **`rtol = 1e-9` dan `atol = 0.0`** (`np.isclose`). Penggunaan toleransi relatif murni tanpa nilai absolut `atol` memastikan deteksi plato murni di atas derau pembulatan komputasi dan tidak bergantung pada rentang besaran fisis kanal (albedo vs TB13).
  - **Status Aturan Tie-Break pada Data Pilot**: Pada ke-12 kasus evaluasi (3 adegan $\times$ 4 kanal: B01, B03, B04, B13), himpunan indeks $K_{max}$ dengan toleransi relatif murni bawaan (`rtol=1e-9, atol=0.0`) hanya memuat **satu bin tunggal** ($|K_{max}| = 1$). Oleh karena itu, aturan titik tengah plato **tidak aktif dan sama sekali tidak memengaruhi hasil ambang Otsu** pada dataset pilot ini; ambang yang diperoleh murni merupakan bin puncak variansi antar-kelas unik. Aturan titik tengah plato ini murni berfungsi sebagai pengaman teoretis (*safety guard*) apabila kelak ditemukan histogram bimodal dengan celah kosong di antara dua modus. (Penyebutan "kontigu" pada $|K_{max}|=1$ bersifat trivial matematis dan bukan indikasi bahwa aturan perataan plato berperan dalam menentukan nilai ambang).

#### (b) Definisi Persis Jarak Bhattacharyya
Koefisien Bhattacharyya ($BC$) dan Jarak Bhattacharyya ($D_B$) dihitung dari histogram probabilitas diskret $p$ dan $q$ pada bin tetap yang sama ($\sum p_i = 1, \sum q_i = 1$):
$$BC(p, q) = \sum_{i} \sqrt{p_i \cdot q_i}$$
$$D_B(p, q) = -\ln(BC(p, q))$$
dengan penjaga batas numerik $-\ln(\max(BC, 10^{-15}))$. Jarak ini bernilai $0{,}0$ bila kedua distribusi identik ($p == q$) dan bernilai $\infty$ bila tidak ada tumpang tindih frekuensi.
- **Catatan Kritis**: Nilai numerik jarak Bhattacharyya bergantung langsung pada lebar bin ($0{,}02$ untuk albedo dan $2{,}0$ K untuk TB13) serta sebaran data. Jarak ini tidak dapat diperbandingkan lintas kanal (misal B01 vs B13), melainkan hanya digunakan untuk menilai keterpisahan antar-kelas pada kanal yang sama.

#### (c) Sifat Optimistis IoU Skenario "Ragu Diabaikan"
Dua skenario evaluasi baseline ambang Otsu dihitung secara wajib:
1. **Skenario (i) "Ragu = Bukan Asap"**: Ground truth positif hanya kelas 1 pasti ($GT = (\text{label} == 1)$). Seluruh piksel ragu (hanya-A dan hanya-B, label 255) dianggap negatif (bukan asap).
2. **Skenario (ii) "Ragu Diabaikan"**: Seluruh piksel bernilai 255 (hanya-A dan hanya-B) dieksklusikan dari denominator maupun numerator evaluasi ($eval\_mask = (\text{label} == 1) \lor (\text{label} == 0)$).
- **Peringatan Interpretasi**: Untuk prediksi yang sama, secara matematis $IoU(ii) \ge IoU(i)$ karena pembilang sama ($TP$) sementara penyebut skenario (ii) ($TP + FP + FN$) lebih kecil akibat piksel bernilai 255 (hanya-A dan hanya-B) dieksklusikan dari denominator maupun numerator evaluasi. Peningkatan nilai IoU (misalnya dari $0{,}4802$ ke **$0{,}6438$** pada B01 adegan 14 Sep) ini bukan batas atas kinerja model segmentasi, melainkan konsekuensi aritmatika dari penyusutan ruang evaluasi saat piksel perbatasan yang ambigu disingkirkan.

#### (d) Pencampuran Jenis Permukaan dalam Histogram Per Kelas
- **[Asumsi]** Kisi mozaik Kalteng mencakup tipe tutupan lahan yang heterogen: permukaan laut Jawa di selatan, hutan gambut lebat di dataran rendah, serta lahan terbuka dan permukiman di sepanjang bantaran sungai.
- Seluruh tipe tutupan permukaan ini tergabung tanpa stratifikasi ke dalam kelas 0 ("bukan asap"). Pada kanal termal TB13, variasi suhu alami antara air laut (**[Asumsi]** $\approx 297$ K) dan daratan tropis siang hari (**[Asumsi]** $> 305$ K) menciptakan sebaran bimodal internal pada kelas 0. Oleh karena itu, selisih jarak Wasserstein pada TB13 belum dapat dikaitkan secara murni ke emisi termal asap karhutla tanpa segmentasi tipe tutupan lahan [Asumsi].

#### (e) Hasil Negatif Adegan 5 September 2019
Pada adegan `asap_2019-09-05` (asap tipis / lokal):
- Jarak Wasserstein 1 vs 0 sangat rendah ($0{,}0442$ pada B01, $0{,}0406$ pada B03, dan $2{,}32$ K pada B13).
- Ambang Otsu global gagal memisahkan kepulan asap: nilai IoU skenario (i) hanya berkisar **$0{,}04$ s.d. $0{,}08$** ($0{,}0770$ pada B01, $0{,}0498$ pada B03, $0{,}0400$ pada B04, dan $0{,}0607$ pada B13).
- Hal ini membuktikan secara empiris bahwa pendekatan ambang univariat global tidak mampu mendeteksi asap tipis yang kalah kontras terhadap variabilitas alami latar belakang darat dan laut.

#### (f) Analisis Sensitivitas Toleransi Plato Otsu (12 Kasus: 3 Adegan x 4 Kanal)
Tabel perbandingan sensitivitas antara toleransi lama (`rtol=1e-4, atol=1e-4`) yang memiliki ketergantungan skala kanal fisik versus toleransi relatif murni baru (`rtol=1e-9, atol=0.0`):

| Adegan | Kanal | Ambang Lama (`atol=1e-4`) | Ambang Baru (`rtol=1e-9`) | Selisih Fisik | Selisih Bin (256) | IoU (i) Lama | IoU (i) Baru | IoU (ii) Lama | IoU (ii) Baru | $K_{max}$ Baru Kontigu? |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `asap_2019-09-05` | **B01** | $0{,}2209$ | $0{,}2129$ | $-0{,}0080$ | $-3{,}50$ | $0{,}0807$ | $0{,}0770$ | $0{,}0859$ | $0{,}0821$ | Ya ($|K|=1$) |
| `asap_2019-09-05` | **B03** | $0{,}1824$ | $0{,}1787$ | $-0{,}0037$ | $-1{,}50$ | $0{,}0472$ | $0{,}0498$ | $0{,}0477$ | $0{,}0504$ | Ya ($|K|=1$) |
| `asap_2019-09-05` | **B04** | $0{,}1956$ | $0{,}1982$ | $+0{,}0025$ | $+1{,}00$ | $0{,}0399$ | $0{,}0400$ | $0{,}0436$ | $0{,}0436$ | Ya ($|K|=1$) |
| `asap_2019-09-05` | **B13** | $298{,}1234$ K | $298{,}1234$ K | $0{,}0000$ K | $0{,}00$ | $0{,}0607$ | $0{,}0607$ | $0{,}0687$ | $0{,}0687$ | Ya ($|K|=1$) |
| `asap_2019-09-14` | **B01** | $0{,}2381$ | $0{,}2392$ | $+0{,}0010$ | $+0{,}50$ | $0{,}4800$ | $0{,}4802$ | $0{,}6449$ | $0{,}6438$ | Ya ($|K|=1$) |
| `asap_2019-09-14` | **B03** | $0{,}1873$ | $0{,}1861$ | $-0{,}0012$ | $-0{,}50$ | $0{,}3806$ | $0{,}3842$ | $0{,}4917$ | $0{,}4972$ | Ya ($|K|=1$) |
| `asap_2019-09-14` | **B04** | $0{,}2024$ | $0{,}2066$ | $+0{,}0042$ | $+1{,}50$ | $0{,}3149$ | $0{,}3152$ | $0{,}4859$ | $0{,}4864$ | Ya ($|K|=1$) |
| `asap_2019-09-14` | **B13** | $269{,}1644$ K | $268{,}9545$ K | $-0{,}2098$ K | $-0{,}50$ | $0{,}2274$ | $0{,}2273$ | $0{,}2925$ | $0{,}2924$ | Ya ($|K|=1$) |
| `terkini_2026-10-23` | **B01** | $0{,}2965$ | $0{,}2980$ | $+0{,}0015$ | $+0{,}50$ | $0{,}4058$ | $0{,}4082$ | $0{,}4976$ | $0{,}5000$ | Ya ($|K|=1$) |
| `terkini_2026-10-23` | **B03** | $0{,}2478$ | $0{,}2478$ | $0{,}0000$ | $0{,}00$ | $0{,}4718$ | $0{,}4718$ | $0{,}5447$ | $0{,}5447$ | Ya ($|K|=1$) |
| `terkini_2026-10-23` | **B04** | $0{,}2277$ | $0{,}2329$ | $+0{,}0052$ | $+1{,}50$ | $0{,}3651$ | $0{,}3664$ | $0{,}4495$ | $0{,}4514$ | Ya ($|K|=1$) |
| `terkini_2026-10-23` | **B13** | $290{,}9134$ K | $290{,}9134$ K | $0{,}0000$ K | $0{,}00$ | $0{,}2872$ | $0{,}2872$ | $0{,}3368$ | $0{,}3368$ | Ya ($|K|=1$) |

*Kesimpulan Sensitivitas*:
Pada toleransi lama, `atol=1e-4` memperlakukan variansi albedo ($\sim 10^{-3}$) dengan ambang toleransi sebesar $\approx 5\%$ dari puncak variansi, sehingga rentang $K_{max}$ melebar menjadi 14–39 bin. Sebaliknya, toleransi relatif murni `rtol=1e-9, atol=0.0` menyingkirkan pengaruh skala fisik kanal, menghasilkan himpunan plato sejati di atas derau pembulatan floating point ($|K_{max}|=1$ pada seluruh 12 kasus). Karena himpunan $K_{max}$ hanya memuat satu bin, aturan titik tengah plato tidak aktif dan tidak berperan dalam menggeser hasil. Pergeseran nilai ambang berada dalam rentang kecil $-3{,}50$ s.d. $+1{,}50$ bin (maksimal $0{,}0080$ pada albedo dan $0{,}21$ K pada TB13) dengan perubahan nilai IoU $\le 0{,}0056$. Seluruh hasil keluaran lama tetap diarsipkan di `D:\upwind_data\histogram_kelas\versi_atol_1e-4\`.

---

### 5. Investigasi Termal Piksel Dingin (TB13 < 265 K) pada Anotasi 14 September 2019

#### Rincian Piksel Dingin (`cloud_mask == 1`, $TB_{13} < 265$ K)
Pada adegan `asap_2019-09-14`, ditemukan anomali termal signifikan pada poligon penganotasi B:
- Total piksel `hanya_B` pada mozaik utuh (bebas tumpang tindih): $62.300$ piksel.
- Total piksel `hanya_B` yang beririsan dengan piksel dingin ($TB_{13} < 265$ K): **$8.035$ piksel ($12{,}90\%$)**.
- Sebaliknya, kelas 1 pasti dan kelas hanya-A memiliki **$0{,}00\%$** piksel dingin.

#### Rincian Per Patch Kalteng (p00–p05)

| Patch ID | Irisan Baris (`row_slice`) | Irisan Kolom (`col_slice`) | Lokasi Geografis | Piksel Hanya-B | Hanya-B Piksel Dingin | Persentase Piksel Dingin |
| :--- | :---: | :---: | :--- | :---: | :---: | :---: |
| **`p00`** | $[0, 256]$ | $[0, 256]$ | Barat Laut Kalteng | $24.041$ | **$8.035$** | **$33{,}42\%$** |
| **`p01`** | $[0, 256]$ | $[192, 448]$ | Tengah Utara Kalteng | $16.939$ | $471$ | $2{,}78\%$ |
| **`p02`** | $[0, 256]$ | $[384, 640]$ | Timur Laut Kalteng | $19.987$ | **$0$** | **$0{,}00\%$** |
| **`p03`** | $[204, 460]$ | $[0, 256]$ | Barat Daya Kalteng | $4.727$ | $519$ | $10{,}98\%$ |
| **`p04`** | $[204, 460]$ | $[192, 448]$ | Tengah Selatan Kalteng | $7.521$ | **$0$** | **$0{,}00\%$** |
| **`p05`** | $[204, 460]$ | $[384, 640]$ | Tenggara Kalteng | $18.978$ | **$0$** | **$0{,}00\%$** |

*Catatan Distribusi Spasial dan Tumpang Tindih*:
Seluruh 8.035 piksel dingin hanya-B mozaik berada di patch `p00` ($8.035$ piksel atau $33{,}42\%$ dari hanya-B di patch tersebut) dan bernilai **0 (tidak ada sama sekali, $0{,}00\%$)** pada patch `p02`, `p04`, dan `p05`. Kemunculan piksel dingin pada patch `p01` ($471$ px) dan `p03` ($519$ px) murni berada di batas irisan tumpang tindih spasial (kolom $192-256$ dan baris $204-256$) dengan patch `p00`.

- **Interpretasi Fisis [Asumsi]**:
  Suhu kecerahan $TB_{13} < 265$ K (di bawah $-8^{\circ}$C) merupakan indikasi termal kuat untuk piksel dingin, bukan bukti jenis awan. Kepulan asap permukaan umumnya berada pada suhu lapisan batas atmosfer permukaan (**[Asumsi]** $TB_{13} \approx 295$–$300$ K), sehingga anomali dingin ini menjelaskan penurunan tajam persentil P10 TB13 pada kelas Hanya-B menjadi $253{,}58$ K. Meskipun demikian, ditekankan bahwa ini murni indikasi termal dan bukan bukti definitif jenis awan: kepulan asap tebal atau pirokumulus (*pyrocumulus* / *pyrocumulonimbus*) yang membubung tinggi menembus batas troposfer juga dapat memiliki puncak yang bersuhu dingin.

- **Visualisasi Overlay**:
  Telah dibuat berkas gambar PNG di luar repositori:
  `D:\upwind_data\histogram_kelas\overlay_hanya_b_awan_dingin_asap_2019-09-14.png` ($1.576.205$ bytes).
  Gambar menampilkan citra komposit visual RGB dengan overlay warna:
  - Hijau: Kelas 1 Pasti ($61.101$ piksel)
  - Merah: Hanya-B Biasa ($54.265$ piksel)
  - **Sian Terang**: Hanya-B Irisan Awan Dingin ($8.035$ piksel) dengan kontur pembatas.

#### Keterangan penganotasi B (pesan lisan, 7 Nov 2026)

Berikut adalah pernyataan dan tanggapan lisan yang disampaikan oleh penganotasi B pada 7 November 2026 setelah mencermati berkas visualisasi overlay di atas:
- Setelah melihat visualisasi `overlay_hanya_b_awan_dingin_asap_2019-09-14.png` (terutama gumpalan warna sian terang pada patch `p00` di barat laut Kalteng), B menilai gumpalan tersebut condong ke arah asap tebal dengan tingkat keyakinan subjektif sekitar 70% (kepercayaan subjektif B, tidak diverifikasi) **[Asumsi]**.
- **Keputusan**: Label ground truth konsensus **tidak diubah**. Sebanyak $8.035$ piksel tersebut tetap dipertahankan pada kelas `hanya_B` (nilai label 255, ragu sejati). Konsekuensinya:
  1. Pada evaluasi skenario (ii) ("ragu diabaikan"), seluruh piksel ini otomatis dieksklusikan dari denominator maupun numerator evaluasi.
  2. Pada evaluasi skenario (i) ("ragu = bukan asap"), seluruh piksel ini diperlakukan sebagai bukan asap (negatif).
  3. Kelas 1 (asap pasti) memiliki $0{,}00\%$ piksel dingin sehingga keutuhan konsensus pasti sama sekali tidak terpengaruh oleh anomali ini.
- **Catatan Metodologis**: Indikasi termal fisik ($TB_{13} < 265$ K) dan penilaian subjektif penganotasi B tidak saling meniadakan, dan tidak ada satupun yang cukup sebagai dasar untuk mengubah label secara sepihak tanpa bukti pengukuran profil atmosferik vertikal (*sounding*) independen.

---

### 6. Ringkasan Statistik Piksel Mentah dan Jarak Distribusi Lengkap

#### a. Adegan `asap_2019-09-05` (Himawari-8, Asap Tipis / Lokal)

| Kanal | Median Kelas 1 | Median Hanya-A | Median Hanya-B | Median Kelas 0 | Jarak Wasserstein-1 (1 vs 0) | Jarak Wasserstein-1 (A vs B) | Jarak Bhattacharyya (1 vs 0) | Ambang Otsu | IoU Otsu (ragu=0) | IoU Otsu (ragu abaikan) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **B01** (albedo) | $0{,}215$ | $0{,}223$ | $0{,}169$ | $0{,}157$ | $0{,}0442$ | $0{,}0323$ | $0{,}1264$ | $0{,}213$ | $0{,}0770$ | $0{,}0821$ |
| **B03** (albedo) | $0{,}142$ | $0{,}143$ | $0{,}104$ | $0{,}092$ | $0{,}0406$ | $0{,}0253$ | $0{,}1540$ | $0{,}179$ | $0{,}0498$ | $0{,}0504$ |
| **B04** (albedo) | $0{,}318$ | $0{,}297$ | $0{,}322$ | $0{,}316$ | $0{,}0807$ | $0{,}0426$ | $0{,}1451$ | $0{,}198$ | $0{,}0400$ | $0{,}0436$ |
| **B13** (K) | $299{,}65$ | $298{,}19$ | $299{,}40$ | $296{,}70$ | $2{,}3221$ K | $1{,}1481$ K | $0{,}2561$ | $298{,}12$ K | $0{,}0607$ | $0{,}0687$ |

---

#### b. Adegan `asap_2019-09-14` (Himawari-8, Asap Tebal Masif)

| Kanal | Median Kelas 1 | Median Hanya-A | Median Hanya-B | Median Kelas 0 | Jarak Wasserstein-1 (1 vs 0) | Jarak Wasserstein-1 (A vs B) | Jarak Bhattacharyya (1 vs 0) | Ambang Otsu | IoU Otsu (ragu=0) | IoU Otsu (ragu abaikan) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **B01** (albedo) | $0{,}290$ | $0{,}272$ | $0{,}212$ | $0{,}148$ | $0{,}1251$ | $0{,}0548$ | $0{,}5618$ | $0{,}239$ | $0{,}4802$ | **$0{,}6438$** |
| **B03** (albedo) | $0{,}210$ | $0{,}202$ | $0{,}145$ | $0{,}084$ | $0{,}1198$ | $0{,}0453$ | $0{,}5232$ | $0{,}186$ | $0{,}3842$ | **$0{,}4972$** |
| **B04** (albedo) | $0{,}343$ | $0{,}382$ | $0{,}345$ | $0{,}085$ | $0{,}1810$ | $0{,}0297$ | $0{,}5110$ | $0{,}207$ | $0{,}3152$ | **$0{,}4864$** |
| **B13** (K) | $297{,}00$ | $296{,}75$ | $297{,}90$ | $296{,}13$ | $4{,}2123$ K | $10{,}5777$ K | $0{,}0757$ | $268{,}95$ K | $0{,}2273$ | $0{,}2924$ |

---

#### c. Adegan `terkini_2026-10-23` (Himawari-9, Asap Masif Sensor Baru)

| Kanal | Median Kelas 1 | Median Hanya-A | Median Hanya-B | Median Kelas 0 | Jarak Wasserstein-1 (1 vs 0) | Jarak Wasserstein-1 (A vs B) | Jarak Bhattacharyya (1 vs 0) | Ambang Otsu | IoU Otsu (ragu=0) | IoU Otsu (ragu abaikan) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **B01** (albedo) | $0{,}419$ | $0{,}392$ | $0{,}337$ | $0{,}243$ | $0{,}1452$ | $0{,}0503$ | $0{,}5571$ | $0{,}298$ | $0{,}4082$ | **$0{,}5000$** |
| **B03** (albedo) | $0{,}414$ | $0{,}310$ | $0{,}241$ | $0{,}157$ | $0{,}2039$ | $0{,}0600$ | $0{,}6236$ | $0{,}248$ | $0{,}4718$ | **$0{,}5447$** |
| **B04** (albedo) | $0{,}454$ | $0{,}364$ | $0{,}316$ | $0{,}184$ | $0{,}2287$ | $0{,}0511$ | $0{,}5763$ | $0{,}233$ | $0{,}3664$ | **$0{,}4514$** |
| **B13** (K) | $294{,}94$ | $296{,}06$ | $295{,}49$ | $292{,}90$ | $2{,}9176$ K | $0{,}9112$ K | $0{,}1464$ | $290{,}91$ K | $0{,}2872$ | $0{,}3368$ |

*Catatan Karakteristik Sensor*:
**[Asumsi]** Citra 23 Okt 2026 berasal dari instrumen AHI pada Himawari-9, sedangkan citra 2019 berasal dari Himawari-8. Reflektansi latar belakang dan kecerahan termal menunjukkan offset sistemik (median B01 kelas 0 naik ke $0{,}243$ vs $0{,}148$ pada 2019). Sesuai aturan, data dilaporkan apa adanya tanpa koreksi ad-hoc.

---

### 7. Berkas Luaran di `D:\upwind_data\histogram_kelas\`

- **12 Berkas CSV Hitungan Mentah**: Mencatat hitungan piksel eksak per bin untuk setiap kelas (`histogram_hitungan_mentah_<scene_id>_<kanal>.csv`).
- **3 Berkas JSON Metrik Adegan**: Menyimpan seluruh metrik statistik per adegan (`metrik_histogram_<scene_id>.json`).
- **1 Berkas JSON Ringkasan Global**: `ringkasan_semua_adegan.json`.
- **12 Berkas PNG Panel Histogram**: Menampilkan kurva densitas, posisi ambang Otsu, dan ringkasan metrik deskriptif (`panel_histogram_<scene_id>_<kanal>.png`).
- **1 Berkas PNG Overlay Awan Dingin**: `overlay_hanya_b_awan_dingin_asap_2019-09-14.png`.

---

## C. Status Pengujian Unit

Seluruh 6 pengujian unit pada [`eval/test_histogram_kelas.py`](file:///c:/Users/ADMIN/histogram_kelas/eval/test_histogram_kelas.py) lulus $100\%$:
1. `test_jumlah_histogram_sama_dengan_jumlah_piksel_kelas`: Hitungan histogram bin tetap menjumlahkan secara eksak seluruh piksel termasuk overflow/underflow.
2. `test_asersi_tumpang_tindih_mozaik_sintetis`: Memverifikasi mekanisme pendeteksian inkonsistensi area irisan.
3. `test_wasserstein_distribusi_geseran_delta`: Memverifikasi jarak Wasserstein-1 pada pergeseran $\delta = 0{,}150$ menghasilkan $0{,}150$.
4. `test_bhattacharyya_distribusi_identik`: Memverifikasi jarak Bhattacharyya pada dua distribusi identik adalah $0{,}0$.
5. `test_ambang_otsu_bimodal_sintetis`: Memverifikasi fungsi Otsu numpy mampu menemukan ambang di titik tengah plato variansi maksimum ($t \approx 0{,}50$).
6. `test_rincian_hanya_b_awan_dingin_14sep`: Memverifikasi perhitungan rincian per patch piksel hanya-B yang beririsan dengan awan dingin.

---

## D. BELUM DIVERIFIKASI / TIDAK DIKERJAKAN

- **TIDAK DIKERJAKAN**: Penggabungan (*merge*) cabang `laptop1/histogram-kelas` ke `origin/main` (dilarang; merge hanya dilakukan oleh pemilik proyek).
- **TIDAK DIKERJAKAN**: Koreksi atau rekalibrasi offset radiometrik sensor Himawari-9 terhadap Himawari-8 (dilaporkan apa adanya).
- **TIDAK DIKERJAKAN**: Modifikasi pada label ground truth (label tetap asli).
- **BELUM DIVERIFIKASI**: Performa model inferensi segmentasi mendalam (U-Net) pada distribusi fitur ini.

---

## E. Penyimpangan dari Tugas

1. **Modifikasi Aturan Tie-Break Plato dan Diskretisasi Otsu 256 Bin**:
   Pada rancangan awal, ambang Otsu dihitung langsung dari larik univariat. Pada implementasi praktis di `eval/histogram_kelas.py`, perhitungan Otsu menggunakan diskretisasi 256 bin dengan aturan **titik tengah plato variansi maksimum** (*center of maximum variance plateau*).
   - *Alasan*: Pada data bimodal yang memiliki celah kosong di antara dua modus, kurva variansi inter-class bersifat datar (plato); fungsi `argmax` bawaan akan memilih batas kiri (nilai terkecil) dari plato tersebut secara artifisial, sementara aturan titik tengah menghasilkan nilai ambang yang berada tepat di tengah lembah pemisah bimodal.
   - *Toleransi Numerik Bebas Skala Kanal*: Berdasarkan analisis sensitivitas, deteksi plato variansi maksimum telah distandarkan menggunakan toleransi relatif murni **`rtol = 1e-9` dan `atol = 0.0`** (`np.isclose`) sehingga bebas dari pengaruh skala absolut variansi kanal ($10^{-3}$ pada albedo vs $10^2$ pada TB13). Telah diverifikasi bahwa himpunan indeks $K_{max}$ selalu kontigu tanpa celah pada seluruh 12 kasus (3 adegan $\times$ 4 kanal, $|K_{max}| = 1$), sehingga nilai titik tengah plato identik tepat dengan bin variansi puncak sejati di atas derau pembulatan floating point.
   - *Implikasi*: Ambang Otsu yang dihasilkan bersifat kontinu pada ruang fisik fitur dan bukan merupakan kelipatan dari bin tetap tampilan ($50$ bin albedo / $65$ bin TB13). Hasil lama dengan `atol=1e-4` disimpan di subfolder `D:\upwind_data\histogram_kelas\versi_atol_1e-4\`.

---

## F. Dampak ke Gerbang

- **Node LP (Label konsensus di patch)**: Telah selesai (`selesai`) dan digabungkan ke `origin/main` melalui PR #14.
- **Node HK (Histogram per kelas)**: Selesai (`selesai`). Distribusi radiometrik dan termal kebenaran darat pilot Kalteng telah terdokumentasi lengkap dan terverifikasi secara analitik.
- **Gerbang G1 / L5 (Reviu Independen)**: Bukti pemisahan fitur kelas 1 vs kelas 0 dan identifikasi kontaminasi awan dingin pada poligon anotasi B siap diajukan kepada dosen pembimbing dan pereviu independen.

---

## G. Usulan Langkah Berikutnya

1. Menyampaikan temuan kontaminasi awan dingin pada penganotasi B tanggal 14 Sep (terutama di patch p00) kepada dosen pembimbing dan pereviu independen untuk menentukan apakah poligon tersebut perlu disesuaikan sebelum penguncian label pilot (gerbang L6).
2. Memulai persiapan kerangka pelatihan segmentasi dengan skema loss yang mengabaikan piksel ragu (skenario ii) atau memperlakukannya dengan pembobotan *soft-label*.

Diagram diperbarui: tidak.
