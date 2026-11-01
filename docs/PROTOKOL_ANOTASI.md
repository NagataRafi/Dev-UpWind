# Protokol Anotasi Label Asap Karhutla (Persiapan P3)

> [!IMPORTANT]
> Dokumen ini mengatur tata cara pembuatan label ground-truth untuk pelatihan dan evaluasi model segmentasi AI pada Fase P3. Dokumen ini mengikuti prinsip kejujuran: **tidak membuat label otomatis sendiri** dan **tidak menggunakan produk sebaran asap BMKG sebagai label** (menghormati lisensi dan aturan Tujuan.md Bagian 6). Label klaim: **[Literatur]**, **[Asumsi]**, **[Usulan desain]**.

---

## 1. Definisi Kelas & Karakteristik Visual

Pada citra geostasioner Himawari (resolusi 0,5 km – 2 km), pembedaan asap gambut dari awan dan daratan memerlukan kombinasi kanal optik (B01–B04) dan kanal inframerah termal (B13 10,4 µm).

| Kelas | Kode | Kriteria Spektral & Visual | Perlakuan Anotasi |
| :--- | :---: | :--- | :--- |
| **Asap Pekat** | `1` | Warna kelabu keputihan/kecokelatan seragam; mengaburkan kontur permukaan tanah; tepi difus/menyebar; suhu kecerahan $TB_{13} > 275\text{ K}$ (dekat permukaan tanah tropis). | Digambar poligon utuh mengikuti tepi gumpalan utama. |
| **Asap Tipis / Kabur** | `2` | Lapisan kabur tipis; kenampakan daratan di bawahnya masih terlihat samar; albedo sedikit lebih tinggi dari tanah bersih. | Diberi poligon terpisah dengan label atribut `asap_tipis`. Jangan dicampur ke dalam poligon asap pekat agar model tidak terdistorsi pada batas kabur. **[Usulan desain]** |
| **Awan Dingin / Tinggi** | `0` (Mask) | Reflektansi tampak sangat tinggi (putih cemerlang); puncak awan dingin dengan $TB_{13} < 265\text{ K}$. | Otomatis dieksklusi oleh topeng awan dingin B13; penganotasi **tidak boleh** melabeli sebagai asap. |
| **Awan Rendah / Kumulus** | `0` (Negatif) | Gumpalan putih berbutir dengan tepi tajam (*popcorn clouds*); bayangan awan terlihat jelas di sisi berlawanan matahari. | Dilabeli negatif (bukan asap). |
| **Asap di Bawah Awan** | `3` (Terhalang) | Area asap yang tertutup oleh awan es tinggi di atasnya ($TB_{13} < 265\text{ K}$). | Ditandai sebagai `terhalang_awan` (*obscured*), tidak dilabeli sebagai asap terbuka. |
| **Bayangan Awan** | `0` (Negatif) | Bercak gelap pada daratan yang sejajar dengan posisi awan kumulus di atasnya. | Dilarang dikira sebagai area terbakar atau asap gelap. |

---

## 2. Panduan Mengatasi Keraguan (Ambiguity Protocol)

1. **Membandingkan dengan Kontrol Bersih (Side-by-side)**:
   Setiap adegan asap (misal 14 September 2019 pukul 03:00 UTC) **wajib disandingkan** dengan citra kontrol bersih pada jam yang sama (15 Oktober 2019 pukul 03:00 UTC).
   - Bila suatu area tampak terang di kedua tanggal, area tersebut adalah pantulan tanah terbuka/tanah kering, **bukan asap**.
   - Bila area tersebut hanya tampak kelabu-putih difus pada tanggal kebakaran, area tersebut adalah **asap**.
2. **Area Sangat Ragu (*Uncertain Areas*)**:
   Bila penganotasi tidak dapat memastikan apakah suatu piksel adalah kabut tipis atau pantulan tanah/kabut uap air alami, tandai poligon tersebut dengan atribut `ragu: true`. Poligon ini akan dieksklusi dari perhitungan rugi-rugi (*loss function*) model saat pelatihan agar tidak merusak konvergensi.

### Skema Properti GeoJSON Hasil Anotasi (id, ragu)

> [!NOTE]
> Dikonfirmasi bersama penganotasi A pada 31 Okt 2026. Berlaku untuk berkas `hasil*.geojson`.

| Properti | Tipe | Arti |
| :--- | :--- | :--- |
| `id` | integer (32 bit) | Kode kelas kolom "Kode" pada Bagian 1. **`1` = Asap Pekat, `2` = Asap Tipis/Kabur** (pemetaan terkonfirmasi). |
| `ragu` | integer (32 bit) / boolean | Nilai integer `0` (atau `false`) = ditandai tidak ragu (yakin); `1` (atau `true`) = area ragu (Bagian 2 poin 2); **`null` / absen = belum ditandai** (belum dinilai), diperlakukan bukan `0`/`false`. |

- Statistik `eval/validasi_anotasi.py` membaca kedua properti: fraksi poligon asap bertanda `ragu: 1`/`true` per adegan, dan dua skenario bila `ragu` terisi — (1) `ragu` diabaikan, (2) `ragu = bukan asap`.
- Bila `ragu` belum terisi di seluruh poligon, laporan validasi menuliskannya secara eksplisit.

#### Langkah Membuat Kolom `id` dan `ragu` di QGIS (Integer 32 bit)

Karena berkas `template_anotasi_kalteng.geojson` kosong tidak membawa skema atribut bawaan, penganotasi wajib menambahkan atribut berikut sebelum menggambar poligon:
1. Buka layer `template_anotasi_kalteng.geojson` di QGIS.
2. Klik kanan layer $\to$ **Open Attribute Table** (atau tekan **F6**).
3. Aktifkan **Toggle Editing** (ikon pensil atau **Ctrl+E**).
4. Klik **New Field** (ikon kolom kuning atau **Ctrl+W**):
   - Tambahkan field: **Name**: `id`, **Type**: `Integer (32 bit)`.
   - Tambahkan field: **Name**: `ragu`, **Type**: `Integer (32 bit)`.
5. Simpan penyuntingan dengan **Save Edits**.
6. Saat menggambar poligon asap:
   - Isi `id`: `1` (Asap Pekat) atau `2` (Asap Tipis/Kabur).
   - Isi `ragu`: `0` (yakin/tidak ragu) atau `1` (ragu-ragu). Jangan dibiarkan `NULL`.

> [!IMPORTANT]
> **Rasterisasi Label ke Patch Model**: Kotak pembatas metadata (lon/lat min/max) tidak sama dengan jejak piksel aktual akibat kurvilinearitas proyeksi geosentris CGMS Himawari (selisih sudut mencapai ~0,15°). Penjaga 0,30° hanya menangkap galat kasar $\ge$ ~10 piksel. Oleh karena itu, label anotasi WAJIB dirasterisasi ke patch melalui koordinat bujur/lintang (lon/lat) per piksel, bukan lewat kotak pembatas meta.


---

## 3. Aturan Konsistensi Dua Penganotasi (*Inter-Annotator Agreement*)

Agar label yang dihasilkan konsisten bila dikerjakan oleh 2 sampai 4 anggota tim:

1. **Kalibrasi Awal**:
   Kedua penganotasi secara independen membuat poligon untuk **3 adegan uji yang sama** (tanpa saling melihat hasil).
2. **Pengukuran Kesepakatan**:
   Hitung nilai *Intersection over Union* (IoU) antar-mask:
   $$\text{IoU} = \frac{|A \cap B|}{|A \cup B|}$$
3. **Syarat Kelulusan**:
   - Target kesepakatan awal: $\text{IoU} \ge 0.70$ untuk kelas Asap Pekat. **[Usulan desain]**
   - Bila $\text{IoU} < 0.70$, kedua penganotasi wajib mengadakan sesi evaluasi bersama (*reconciliation meeting*) untuk menyamakan persepsi batas tepi sebelum melanjutkan ke adegan lainnya.

---

## 4. Alat Bantu Anotasi Sederhana

Proyek menyediakan skrip pembantu [`pipeline/siapkan_anotasi.py`](file:///C:/Users/ADMIN/upwind_proj/pipeline/siapkan_anotasi.py) untuk menyiapkan bahan anotasi:
1. Mengekstrak crop wilayah Riau / Kalimantan Tengah dari citra mentah HSD.
2. Menyusun GeoTIFF 4-band georeferensi WGS84 (B03-Merah, B02-Hijau, B01-Biru, B13-Termal).
3. Menghasilkan template GeoJSON dengan skema atribut resmi:
   ```json
   {
     "type": "Feature",
     "properties": {
       "kelas": "asap_pekat",
       "penganotasi": "nama_peneliti",
       "confidence": "tinggi",
       "ragu": false,
       "waktu_anotasi_utc": "2026-10-24T10:00:00Z"
     },
     "geometry": { ... }
   }
   ```
4. Penganotasi cukup membuka GeoTIFF dan GeoJSON tersebut di perangkat lunak gratis **QGIS** (atau CVAT/Labelme) untuk menggambar poligon batas asap.

---

## 5. Usulan Anggaran Adegan Awal & Estimasi Waktu

> [!NOTE]
> Angka berikut adalah **[Usulan desain]**, bukan fakta yang dipaksakan.

- **Jumlah Adegan Awal yang Diusulkan**: **5 hingga 8 adegan**
  - 3 adegan puncak asap (September 2019 Kalimantan & Sumatra).
  - 2 adegan kontrol bersih / musim hujan (Oktober 2019 & Januari 2019).
  - 1–3 adegan variasi Himawari-9 terkini.
- **Estimasi Waktu Pengerjaan per Adegan**:
  - Diperkirakan membutuhkan **20 hingga 45 menit per adegan** bagi seorang penganotasi (bergantung pada luas dan percabangan gumpalan asap serta fraksi awan).

---

## 6. USUL PERUBAHAN, menunggu persetujuan pengguna

> [!IMPORTANT]
> Bagian ini memuat usulan perubahan protokol anotasi untuk meningkatkan reliabilitas dataset ground-truth. Aturan yang berlaku saat ini di Bagian 1–5 **tidak diubah** sebelum usulan di bawah disetujui secara tertulis oleh pengguna / koordinator. **[Usulan desain]**

### A. Formalisasi Kelas "Ragu" (`ignore_index`)
- **Usulan Desain**: Menambahkan kelas `"ragu"` secara eksplisit dalam topeng biner ground-truth dengan kode nilai khusus (misalnya `255` / `ignore_index`).
- **Perlakuan Komputasi**:
  1. Pada *loss function* (misal Binary Cross-Entropy / Dice Loss), piksel bertanda `"ragu"` diberi bobot nol (diabaikan, tidak dipenalti apakah model memprediksi 0 atau 1).
  2. Pada metrik evaluasi (IoU, F1-score, Precision, Recall), piksel `"ragu"` dieksklusi sepenuhnya dari penyebut dan pembilang.
- **Rasional**: Penganotasi manusia sering menghadapi tepi difus gumpalan asap di mana batas antara asap tipis dan atmosfer latar belakang tidak tegas. Memaksa keputusan biner keras (0 atau 1) pada area difus ini menyuntikkan noise label yang merusak gradien model. Dengan kelas `"ragu"`, penganotasi dapat menandai area ambigu tanpa khawatir merusak pelatihan model. **[Asumsi]**

### B. Katalog Pengacau Visual (*Distractors / False Positives*)
Anotator diwajibkan mencermati lima tipe objek pengacau spektral dan spasial berikut agar tidak dilabeli sebagai asap:

1. **Awan Kumulus Rendah (*Fair-weather popcorn cumulus*)**:
   - *Karakter*: Gumpalan putih berbutir dengan tepi kontras tinggi yang tajam. Sering memiliki suhu $TB_{13} > 265\text{ K}$ sehingga lolos dari topeng awan dingin.
   - *Pembeda*: Menghasilkan bayangan awan gelap di permukaan tanah pada sisi yang berlawanan dengan azimuth matahari. Asap biasanya memiliki tepi menyebar (*diffuse boundary*) dan tidak menampakkan bayangan awan yang tajam.
2. **Air Laut Keruh & Sedimen Muara (*Coastal & Estuarine Turbidity*)**:
   - *Karakter*: Reflektansi spektral air keruh bermuatan sedimen di muara sungai pantai timur Sumatra atau pantai selatan Kalimantan tampak kelabu kecokelatan pada komposit RGB semu.
   - *Pembeda*: Berada persis di muara dan tidak bergeser mengikuti arah angin; gunakan peta garis pantai untuk memverifikasi apakah objek berada di perairan.
3. **Sirus Tipis (*Thin Cirrus Clouds*)**:
   - *Karakter*: Awan es transparan di lapisan troposfer atas. Karena tipis, radiasi termal dari permukaan bumi menembus sirus sehingga $TB_{13}$ terbaca lebih hangat dari $265\text{ K}$ (lolos dari topeng awan dingin sederhana).
   - *Pembeda*: Pola filamen serat memanjang, bergerak sangat cepat pada perbedaan bingkai konteks $t-40$ hingga $t_0$, dan memiliki nilai reflektansi tinggi di kanal B01 (biru) dibanding B03 (merah).
4. **Parut Bakar (*Burn Scars*)**:
   - *Karakter*: Lahan bekas terbakar tampak gelap kecokelatan atau kehitaman di daratan.
   - *Pembeda*: Berada statis di permukaan daratan; tidak menunjukkan penyebaran kepulan ke hilir angin (*plume dynamics*).
5. **Gumpalan Terang Ambigu (*Ambiguous Bright Patches*)**:
   - *Karakter*: Tanah terbuka berpasir, tambang terbuka, tutupan atap seng pemukiman, atau kabut radiasi pagi (*radiation fog*).
   - *Pembeda*: Lakukan *cross-check* side-by-side dengan citra kontrol bersih pada tanggal bebas asap di jam yang sama. Objek daratan permanen akan selalu muncul terang di kedua citra.

