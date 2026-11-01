# Tabel statistik laut per satelit (H8 vs H9) — dataset P3a fisik

> [!CAUTION]
> **TIDAK VALID untuk baris H9.** Baris H9 ("terkini_2026-10-23") dihitung dari
> patch dataset v2 yang geolokasinya salah (jangkar kolom `_cari_col_lon`
> melenceng ±12,25° pada citra multi-segmen Himawari-9; reviu putaran 2,
> 31 Okt 2026). Angka "laut" pada baris H9 sampel area laut/pulau yang beda —
> **jangan dipakai** sebagai perbandingan H8 vs H9. Statistik ulang harus
> menunggu dataset v3 (jangkar sudah diperbaiki, penjaga geolokasi wajib
> tiap build). Baris H8 masih sah untuk diskripsi internal H8.

Sumber: piksel laut (garis pantai NE10m, tilereng 2 piksel) dalam kotak lat -4,0..-4,6, lon 113,8..115,9 (patch kalteng p05). B01 = median t0_B01_albedo; TB13 = median t0_B13_TB_kelvin hanya piksel TB13 > 280 K (cerah).

**Peringatan**: statistik deskriptif saja. Sebab perbedaan (kalibrasi, geometri matahari, sunglint) **belum diuji**. Ini bukan klaim kesetaraan/identitas lintas satelit.

| adegan | satelit | B01 laut (median) | TB13 laut cerah (median K) | n piksel laut | n cerah |
| --- | --- | --- | --- | --- | --- |
| asap_2019-09-05 | H8 | 0.1395 | 294.52 | 11183 | 11183 |
| asap_2019-09-12 | H8 | 0.1243 | 294.75 | 11183 | 11154 |
| asap_2019-09-14 | H8 | 0.1423 | 295.74 | 11183 | 11183 |
| asap_2019-09-14_0400 | H8 | 0.1425 | 295.71 | 11183 | 11183 |
| asap_2019-09-14_0600 | H8 | 0.1395 | 296.05 | 11183 | 11183 |
| awan_2019-01-15 | H8 | 0.4113 | 283.96 | 11183 | 826 |
| bersih_2019-10-15 | H8 | 0.1508 | 293.54 | 11183 | 11014 |
| terkini_2026-10-23 | H9 | 0.169 | 296.44 | 11183 | 11183 |

[Asumsi] pilih kotak laut selatan Kalimantan Tengah memakai garis pantai NE10m; tidak ada verifikasi lapangan.
