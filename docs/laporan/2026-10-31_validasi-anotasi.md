# Validasi statistik anotasi pilot Kalteng

Tanggal: 2026-10-31. Kode 2. Statistik dan pelanggaran format saja; tidak menilai benar/salah isi anotasi.

Nama kelas dibaca dari `docs/PROTOKOL_ANOTASI.md`: `0` = Awan Dingin / Tinggi, `1` = Asap Pekat, `2` = Asap Tipis / Kabur, `3` = Asap di Bawah Awan

Terkonfirmasi (penganotasi A, 31 Okt 2026): properti `id` pada hasil = kode kelas protokol; **id 1 = Asap Pekat** dan **id 2 = Asap Tipis/Kabur**. Kolom `ragu` = boolean; `null` / absen = belum ditandai.

## Metode

- Batas adegan dibaca dari `rgb.pgw` adengan; ukuran grid dari `rgb.png` (640x460). Bukan dari ingatan.
- Rasterisasi memakai Pillow `ImageDraw.polygon`; lubang digambar berurutan (induk lalu cincin berikutnya dengan fill=0). Semantik tepi Pillow inklusif koordinat batas; konstanta luas diuji dengan persegi berlubang berluas diketahui (81 -> 56 piksel).
- **Uji sintetis: `python -m eval.test_validasi_anotasi` lulus (12 uji; iterasi semua berkas hasil*, jalur eksplisit, kolom `ragu`, dua skenario).**
- Statistik union asap: jumlah luas per kelas memakai jumlah piksel setelah poligon tumpang tindih digabung (union); luas per kelas di atas menjumlahkan piksel per poligon sebelum digabung, jadi bisa lebih besar bila poligon saling menumpuk.

## docs/anotasi/kalteng\asap_2019-09-05

- GeoJSON: `hasil_anotasi_kalteng.geojson` (dipakai semua: 1 berkas), grid: [640, 460], batas (lon/lat): [109.8, -4.8, 116.2, -0.2]
- Fitur per kelas: {'Asap Pekat': 8, 'Asap Tipis / Kabur': 8}; poligon per kelas: {'Asap Pekat': 8, 'Asap Tipis / Kabur': 8}
- Luas per kelas: {"Asap Pekat": {"piksel": 4285, "persen_adegan": 1.46}, "Asap Tipis / Kabur": {"piksel": 8182, "persen_adegan": 2.78}}
- Asap (kelas 1+2): 12434 piksel (4.22% adegan)
- Berimpit awan_dingin.png: 0.0%; berimpit garis_pantai.png: 0.64% (informasi saja)
- Kolom `ragu`: belum terisi di semua fitur (belum ditandai: 16); metrik skenario 2 tidak dihitung
- Poligon < 5 piksel: tidak ada
- Pelanggaran format: tidak ada
- Koordinat di luar batas adegan: tidak ada

## docs/anotasi/kalteng\asap_2019-09-14

- GeoJSON: `hasil_anotasi_kalteng.geojson` (dipakai semua: 1 berkas), grid: [640, 460], batas (lon/lat): [109.8, -4.8, 116.2, -0.2]
- Fitur per kelas: {'Asap Pekat': 8, 'Asap Tipis / Kabur': 3}; poligon per kelas: {'Asap Pekat': 8, 'Asap Tipis / Kabur': 3}
- Luas per kelas: {"Asap Pekat": {"piksel": 10012, "persen_adegan": 3.4}, "Asap Tipis / Kabur": {"piksel": 11427, "persen_adegan": 3.88}}
- Asap (kelas 1+2): 21277 piksel (7.23% adegan)
- Berimpit awan_dingin.png: 0.0%; berimpit garis_pantai.png: 0.04% (informasi saja)
- Kolom `ragu`: belum terisi di semua fitur (belum ditandai: 11); metrik skenario 2 tidak dihitung
- Poligon < 5 piksel: tidak ada
- Pelanggaran format: tidak ada
- Koordinat di luar batas adegan: tidak ada

## docs/anotasi/kalteng\terkini_2026-10-23

- GeoJSON: `hasil_anotasi_kalteng.geojson` (dipakai semua: 1 berkas), grid: [640, 460], batas (lon/lat): [109.8, -4.8, 116.2, -0.2]
- Fitur per kelas: {'Asap Pekat': 5}; poligon per kelas: {'Asap Pekat': 5}
- Luas per kelas: {"Asap Pekat": {"piksel": 79336, "persen_adegan": 26.95}}
- Asap (kelas 1+2): 78253 piksel (26.58% adegan)
- Berimpit awan_dingin.png: 0.0%; berimpit garis_pantai.png: 0.56% (informasi saja)
- Kolom `ragu`: belum terisi di semua fitur (belum ditandai: 5); metrik skenario 2 tidak dihitung
- Poligon < 5 piksel: tidak ada
- Pelanggaran format: tidak ada
- Koordinat di luar batas adegan: tidak ada

