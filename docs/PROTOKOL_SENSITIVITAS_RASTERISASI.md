# Protokol Analisis Sensitivitas Rasterisasi Anotasi

Protokol eksploratif pra-analisis untuk mengevaluasi dampak aturan rasterisasi poligon GeoJSON terhadap statistik label konsensus dan performa baseline deterministik pada tiga adegan pilot Kalimantan Tengah.

Label klaim: **[Literatur]**, **[Asumsi]**, **[Usulan desain]**.

---

## 1. Latar Belakang dan Tujuan [Usulan desain]

1. **Konteks Masalah**:
   Analisis sensitivitas rasterisasi merupakan butir peta jalan (*roadmap*) yang sebelumnya ditunda (`docs/KONTEKS_DAN_LANGKAH.md` baris 185 dan `docs/PROTOKOL_PILOT_COLAB.md` baris 255).
   Selama ini, rasterisasi poligon anotasi vektor GeoJSON ke kisi raster piksel menggunakan fungsi `raster_geometri` (`eval/validasi_anotasi.py` baris 119–141) yang bertumpu pada modul `ImageDraw` dari pustaka Pillow (versi 13.0.0).
   Pillow menerapkan aturan tepi inklusif (*inclusive edge rule*), di mana batas koordinat tepi poligon ikut diwarnai sebagai piksel bernilai positif.

2. **Dampak Penggelembungan Tepi**:
   Aturan tepi inklusif Pillow menyebabkan penggelembungan luas area poligon terisi secara sistematis dibandingkan luas kontinu analitiknya:
   - Pada bujur sangkar $40 \times 40$ piksel, koordinat kontinu $[10, 50] \times [10, 50]$ (luas analitik $1.600$ piksel) dirasterisasi menjadi $41 \times 41 = 1.681$ piksel, terjadi penggelembungan sebesar $+5{,}06\%$.
   - Pada poligon sempit lebar 3 piksel dan panjang 60 piksel, koordinat kontinu $[10, 70] \times [10, 13]$ (luas analitik 180 piksel) dirasterisasi menjadi $61 \times 4 = 244$ piksel, terjadi penggelembungan sebesar $+35{,}56\%$.

3. **Tujuan Protokol**:
   Mengukur secara kuantitatif apakah aturan tepi inklusif Pillow mengubah statistik distribusi kelas label anotasi, tingkat kesepakatan penganotasi A vs B, dan kesimpulan komparatif performa model baseline deterministik pada Fase 1 dan Fase 1b.
   Analisis ini bersifat **eksploratif murni** dan dilaporkan secara deskriptif tanpa uji signifikansi statistik (karena $N = 3$ adegan bukan sampel acak berdistribusi normal).

---

## 2. Varian Rasterisasi yang Diuji

### Varian R0 (Aturan Eksisting / Bawaan Pipeline)
- Menggunakan fungsi kanonik `raster_geometri(geom, pgw, lebar, tinggi)` apa adanya dari `eval/validasi_anotasi.py`.
- Mesin rasterisasi: Pillow `ImageDraw.polygon()` (Pillow versi 13.0.0).
- Penanganan lubang (*interior rings*): Gambar cincin luar dengan `fill=255`, lalu timpa cincin dalam dengan `fill=0` pada kanvas biner sementara.
- Karakteristik: Tepi koordinat bersifat inklusif.

### Varian R1 (Aturan Titik-Tengah-Piksel / Pixel-Center Rule)
- **Definisi Matematis**:
  Suatu piksel pada indeks diskret $(c, r)$ dengan $c \in [0, \text{lebar}-1]$ dan $r \in [0, \text{tinggi}-1]$ dinyatakan berada di dalam poligon jika dan hanya jika titik pusat kontinu piksel tersebut, yaitu $(c + 0{,}5, r + 0{,}5)$, terletak di dalam interior poligon.
- **Penanganan Lubang (*Holes*)**:
  Titik pusat piksel dinyatakan valid masuk geometri jika titik tersebut berada di dalam cincin luar (*exterior ring*) DAN tidak berada di dalam cincin lubang mana pun (*interior rings*). Untuk geometri MultiPolygon, hasil rasterisasi merupakan gabungan (*union*) logis dari seluruh komponen poligonnya.
- **Pustaka dan Versi yang Dideklarasikan**:
  Menggunakan `matplotlib.path.Path` dari pustaka `matplotlib` (versi 3.11.1) dengan metode evaluasi titik `Path.contains_points()`.
- **Alasan Pemilihan Pustaka**:
  1. Tersedia langsung pada lingkungan virtual Python resmi proyek tanpa menambah dependensi paket C eksternal baru (`shapely` dan `rasterio` tidak terpasang di sistem lingkungan).
  2. Implementasi algoritma *point-in-polygon* (ray-casting) pada `matplotlib.path.Path` bersifat deterministik, berbasis komputasi numerik C/NumPy yang cepat, dan secara konsisten mengevaluasi batas titik tengah piksel kontinu tanpa bias penggelembungan tepi integer.
- **Verifikasi Kasus Uji Sintetis**:
  1. **Kotak $40 \times 40$**:
     - Luas kontinu sejati: $1.600$ piksel.
     - Varian R0 (Pillow): $1.681$ piksel ($+5{,}06\%$).
     - Varian R1 (`matplotlib.path`): tepat $1.600$ piksel ($+0{,}00\%$).
  2. **Poligon Sempit Lebar 3 px (Panjang 60 px)**:
     - Luas kontinu sejati: $180$ piksel.
     - Varian R0 (Pillow): $244$ piksel ($+35{,}56\%$).
     - Varian R1 (`matplotlib.path`): tepat $180$ piksel ($+0{,}00\%$).

### Kajian Butir Terbuka Offset Grid 0,5 px vs Georeferensi .pgw
Berdasarkan `docs/KONTEKS_DAN_LANGKAH.md` baris 168 dan 171 serta temuan reviu independen G1 (`docs/laporan/2026-11-07_reviu-g1-label-pilot.md`), konvensi file world `.pgw` secara formal mendefinisikan pusat piksel kiri atas, sedangkan pipeline menghitung transformasi koordinat sudut kiri atas. Pergeseran setengah piksel ($0{,}005^\circ \approx 550$ m) menyebabkan perubahan IoU sebesar $-0{,}0025$ hingga $+0{,}0010$.

**Keputusan Protokol [Usulan desain]**:
Faktor offset grid 0,5 px **TIDAK DIMASUKKAN** ke dalam matriks desain varian (tidak dibuat desain faktorial $2 \times 2$), dengan pertimbangan:
1. Status offset grid merupakan catatan terbuka yang dibekukan secara sadar oleh pemilik proyek (`KONTEKS_DAN_LANGKAH.md` baris 171: *"keputusan memperbaikinya milik pemilik, saat ini tidak diubah"*). Arah pergeseran visual relatif terhadap kanvas QGIS belum memiliki definisi matematis formal kanonik.
2. Lingkup butir roadmap tertunda (`PROTOKOL_PILOT_COLAB.md` baris 255) secara spesifik adalah menguji sensitivitas aturan penggelembungan tepi inklusif Pillow (+5% s.d. +35%). Mencampurkan translasi spasial 0,5 px akan mengaburkan efek murni dari perubahan aturan rasterisasi tepi poligon.

---

## 3. Data Masukan dan Cakupan

1. **Adegan Pilot Kalimantan Tengah** (3 adegan):
   - `asap_2019-09-05` (Lipatan 0 / Fold 0)
   - `asap_2019-09-14` (Lipatan 1 / Fold 1)
   - `terkini_2026-10-23` (Lipatan 2 / Fold 2)
2. **Berkas Anotasi Vektor**:
   - Penganotasi A: `docs/anotasi/kalteng/<adegan>/hasil_anotasi_kalteng.geojson`
   - Penganotasi B: `docs/anotasi/kalteng/<adegan>/penganotasi_B/hasil_anotasi_kalteng_B.geojson`
   - Berkas affine transform: `docs/anotasi/kalteng/<adegan>/<adegan>.pgw` (atau `.pgw` terkait).
3. **Dimensi Grid dan Masker Luar Bingkai**:
   - Dimensi grid mozaik: $460 \times 640 = 294.400$ piksel.
   - Luar bingkai: 12 baris pertama (baris 0 s.d. 11 = $7.680$ piksel).
   - Area evaluasi sah: baris 12 s.d. 459 ($286.720$ piksel).
4. **Pembentukan Masker Konsensus**:
   - Kelas 1 (Pasti): $A_{\text{aktif}} \land B_{\text{aktif}} \land \neg \text{luar\_bingkai}$
   - Kelas 255 (Ragu): $((A_{\text{aktif}} \neq B_{\text{aktif}}) \land \neg \text{luar\_bingkai}) \lor \text{luar\_bingkai}$
   - Kelas 0 (Bukan Asap): $\neg A_{\text{aktif}} \land \neg B_{\text{aktif}} \land \neg \text{luar\_bingkai}$

---

## 4. Metrik Keluaran yang Dihasilkan

Seluruh keluaran wajib dihasilkan secara terprogram oleh skrip `eval/analisis_rasterisasi.py` tanpa penyalinan manual:

1. **Tabel Fraksi Piksel per Kelas**:
   - Dihitung per adegan, per penganotasi (A, B, dan konsensus), serta per varian (R0 dan R1):
     - Jumlah dan persentase piksel kelas Pasti (1), Ragu (255), Bukan Asap (0), dan Luar Bingkai.
     - Perubahan relatif fraksi terhadap R0:
       $$\Delta_{\text{rel}} = \frac{f_{R1} - f_{R0}}{f_{R0}} \times 100\%$$
2. **IoU Peta Label R0 vs R1**:
   - Keselarasan spasial antara masker biner R0 dan R1 untuk kelas Pasti (1) per adegan:
     $$\text{IoU}(R0, R1) = \frac{|R0 \cap R1|}{|R0 \cup R1|}$$
3. **IoU Kesepakatan Penganotasi A vs B**:
   - Nilai IoU biner kesepakatan A vs B pada varian R0 dan R1.
   - Nilai R0 diverifikasi terhadap angka kanonik dokumen (`eval/kesepakatan.py`):
     - `asap_2019-09-05`: $0{,}3354$
     - `asap_2019-09-14`: $0{,}4685$
     - `terkini_2026-10-23`: $0{,}6557$
     (Jika terdapat perbedaan nilai acuan R0, wajib dilaporkan).
4. **IoU Baseline Deterministik pada Tiga Lipatan LOEO**:
   - Model pembanding terstandar:
     - Otsu B01 (Kanal Biru)
     - Otsu B03 (Kanal Merah)
     - Prediktor Konstan Semua-Asap (Semua 1)
     - Prediktor Konstan Semua-Bukan (Semua 0)
   - Dievaluasi pada dua skenario evaluasi kanonik proyek:
     - **Skenario (i) [Ragu = Bukan Asap]**: Seluruh piksel ragu diperlakukan sebagai kelas 0 ($GT = (\text{label} == 1)$ pada area sah).
     - **Skenario (ii) [Ragu Diabaikan]**: Piksel ragu dikeluarkan dari perhitungan evaluasi ($GT = (\text{label} == 1)$ hanya pada piksel $\text{label} \in \{0, 1\}$).

---

## 5. Kriteria Deskriptif "Material" [Usulan desain]

Dampak perbedaan rasterisasi diklasifikasikan sebagai **material** jika memenuhi minimal salah satu dari kriteria berikut:

1. **Perubahan Fraksi Relatif Kelas**:
   Adanya perubahan fraksi relatif kelas lebih dari 5% ($|\Delta_{\text{rel}}| > 5{,}0\%$) pada salah satu kelas di salah satu adegan.
2. **Selisih IoU Baseline Deterministik**:
   Adanya pergeseran absolut IoU baseline lebih dari 0,02 ($|\Delta \text{IoU}_{\text{baseline}}| = |\text{IoU}_{R1} - \text{IoU}_{R0}| > 0{,}02$) pada salah satu lipatan LOEO (baik pada Skenario i maupun Skenario ii).
3. **Selisih Kesepakatan Penganotasi A vs B**:
   Adanya pergeseran absolut IoU kesepakatan A vs B lebih dari 0,02 ($|\Delta \text{IoU}_{A \text{ vs } B}| = |\text{IoU}_{A \text{ vs } B}(R1) - \text{IoU}_{A \text{ vs } B}(R0)| > 0{,}02$) pada salah satu adegan.

> **Catatan Penguncian Kriteria**: Ambang batas numerik di atas dibekukan sebelum analisis dijalankan dan dilarang diubah setelah melihat data hasil analisis.

---

## 6. Aturan Keputusan (Decision Rules)

1. **Kondisi Tidak Ada Temuan Material**:
   Apabila tidak ada satu pun kriteria material yang terpenuhi:
   - Dinyatakan secara deskriptif bahwa aturan rasterisasi inklusif tepi Pillow tidak mengubah kesimpulan komparatif baseline dan tidak mendistorsi interpretasi performa Fase 1 dan Fase 1b.
2. **Kondisi Terdapat Temuan Material**:
   Apabila satu atau lebih kriteria material terpenuhi:
   - Disebutkan secara transparan adegan, kelas, dan lipatan yang terdampak beserta arah perubahannya (membesar atau mengecil).
   - Ditegaskan bahwa evaluasi ulang performa model terbekukan (*frozen neural networks*, seperti U-Net Fase 1 dan Fase 1b) di bawah label alternatif R1 memerlukan penyimpanan prediksi mentah probabilitas keluaran model pada skala mozaik utuh.
   - Karena saat ini prediksi mozaik model tidak disimpan di piringan (hanya metrik ringkasan di berkas JSON), pengujian ulang model neural network di bawah label R1 **DITUNDA** dan berada di luar cakupan analisis ini.

---

## 7. Integritas dan Batasan Analisis

1. **Larangan Pemilihan Label Berdasarkan Skor Model**:
   Label tidak boleh diubah, dipilih, atau disaring untuk memenangkan performa model tertentu.
2. **Batasan Label Pilot v2**:
   Keputusan pengubahan label pilot v2 (termasuk audit penanganan 8.035 piksel dingin $T_{B13} < 265\text{ K}$ pada adegan p00 14 Sep, `docs/KONTEKS_DAN_LANGKAH.md` baris 186) merupakan wewenang pemilik proyek dan berada di luar cakupan analisis rasterisasi ini.
3. **Keterbatasan Spasial dan Generalisasi**:
   Analisis ini terbatas pada 3 adegan geografis Kalimantan Tengah dan 2 penganotasi. Tidak ada klaim ekstrapolasi atau generalisasi untuk kejadian karhutla di luar sampel pilot ini.
