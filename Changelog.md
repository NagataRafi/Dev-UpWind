# Changelog

Catatan setiap perubahan, terbaru di atas. Setiap entri memuat tanggal dan jam. Aturan pengisian ada di Agents.md bagian 3.

Format entri:
`YYYY-MM-DD HH:mm WIB (HH:mm UTC) | peran | fase | ringkasan satu kalimat | berkas yang berubah | hal yang belum selesai`

Keputusan penting diberi awalan `KEPUTUSAN:`. Jam diambil dari jam sistem.

## Entri

2026-11-02 11:01 WIB (04:01 UTC) | Model / Evaluasi (laptop-1) | P3b konsensus | Pembangun label konsensus A dan B (eval/konsensus.py), uji sintetis analitik (eval/test_konsensus.py 5 uji lulus), laporan docs/laporan/2026-11-02_label-konsensus.md, penyimpanan 3 PNG uint8 di D:, dan pembaruan node diagram proses | eval/konsensus.py, eval/test_konsensus.py, docs/laporan/2026-11-02_label-konsensus.md, docs/DIAGRAM_PROSES.md, Changelog.md | Reviu independen kesepakatan dan izin gerbang G2

2026-11-02 10:02 WIB (03:02 UTC) | Dokumentasi / QA dan kejujuran (laptop-1) | P0-P6 / Diagram proses | Penyusunan diagram alur proses Mermaid di docs/DIAGRAM_PROSES.md dengan status node terverifikasi (8 selesai, 1 jalan, 10 belum), penambahan aturan pembaruan status diagram pada docs/KONTEKS_DAN_LANGKAH.md, dan modul uji otomatis stdlib eval/test_diagram_proses.py (5 uji lulus) | docs/DIAGRAM_PROSES.md, docs/KONTEKS_DAN_LANGKAH.md, eval/test_diagram_proses.py, Changelog.md | Reviu independen kesepakatan anotasi (G2) dan penutupan uji alas L4

2026-11-02 09:57 WIB (02:57 UTC) | Model / Evaluasi (laptop-1) | P3b kesepakatan | Penambahan fungsi geseran integer [-12, 12], uji analitik toleransi dua arah, panel visual 3x3 di D:, revisi laporan kesepakatan (hapus batas atas realistis, dokumentasi tumpang tindih 14 Sep vs 23 Okt dan uji isi tidak meyakinkan) | eval/kesepakatan.py, eval/test_kesepakatan.py, docs/laporan/2026-11-01_kesepakatan-A-vs-B.md, Changelog.md | Reviu independen kesepakatan A vs B (G1/G2)

2026-11-01 15:30 WIB (08:30 UTC) | Model / Evaluasi (laptop-1) | P3b kesepakatan | Perhitungan kesepakatan antar-penganotasi A vs B pada 3 adegan pilot Kalteng (IoU 0,3354 / 0,4685 / 0,6557; rata-rata 0,4865; toleransi 2px 0,5668), salin 3 GeoJSON B ke repo, tanpa ambang kelulusan/kegagalan, angka menjadi batas atas realistis model [Asumsi] | docs/anotasi/kalteng/asap_2019-09-05/penganotasi_B/hasil_anotasi_kalteng_B.geojson, docs/anotasi/kalteng/asap_2019-09-14/penganotasi_B/hasil_anotasi_kalteng_B.geojson, docs/anotasi/kalteng/terkini_2026-10-23/penganotasi_B/hasil_anotasi_kalteng_B.geojson, eval/kesepakatan.py, eval/test_kesepakatan.py, docs/laporan/2026-11-01_kesepakatan-A-vs-B.md, Changelog.md | Konfirmasi semantik properti id penganotasi B; verifikasi independen kesamaan alas render PNG (pertanyaan terbuka)

2026-11-01 09:10 WIB (02:10 UTC) | Data dan citra / QA dan kejujuran (laptop-1) | P3b / Anotasi A | Kolom ragu = 0 pada tiga berkas hasil_anotasi_kalteng.geojson penganotasi A atas pernyataan penganotasi A tidak ada poligon yang diragukan; adegan 14 Sep direvisi menjadi 14 poligon (sebelumnya 11); adegan 23 Okt tidak digambar ulang (geometri identik dengan anotasi 31 Okt); tanpa klaim kualitas anotasi | docs/anotasi/kalteng/asap_2019-09-05/hasil_anotasi_kalteng.geojson, docs/anotasi/kalteng/asap_2019-09-14/hasil_anotasi_kalteng.geojson, docs/anotasi/kalteng/terkini_2026-10-23/hasil_anotasi_kalteng.geojson, Changelog.md | Reviu independen kesepakatan penganotasi (G2)
