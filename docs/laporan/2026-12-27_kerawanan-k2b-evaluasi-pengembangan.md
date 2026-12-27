# Laporan Evaluasi Pengembangan Kerawanan Api v2 (Tahap K2b)

- **Tanggal:** 2026-12-27
- **Cabang:** `server/kerawanan-k2b` (dari `server/kerawanan-k2a`)
- **Protokol Acuan:** PRIMER v2.0.0 TERKUNCI (`config/kerawanan_protokol_v2_primer.json`, SHA-256 `13855eb3cc0799c159200fd3d10c7904d3abde7614241c87df09fb591f60a66f`; `docs/protokol_kerawanan_v2_primer.md`, SHA-256 `607e9cb2ea6789a5a3b0f66ee3059abbeeca478af661789a8e649f046c46fcfa`)
- **Pengaman Anti-Kebocoran:** Data **HANYA** `2018-12-01..2025-12-31` (`2018-12` warm-up; `TANGGAL_MAKS_PENGEMBANGAN = 2025-12-31`); **NOL** data `>= 2026-01-01`; gerbang `IZINKAN_EVAL_UJI_SATU_KALI = false`.
- **Peringatan Status Klaim:** Seluruh angka di bawah adalah **evaluasi pengembangan (`2019–2025`)** untuk memilih 1 varian pra-registrasi per pulau. **TIDAK ADA klaim "lolos uji"**, karena pengujian resmi hanya dilakukan SATU KALI pada periode uji terkunci `2026-01-01..2026-11-30`.

---

## 1. Artefak Keluaran Lengkap (Di Luar Git) & Waktu Komputasi

Tabel penuh (CSV & JSON) disimpan di luar git pada `/home/tarica/upwind_data/kerawanan/k2b_evaluasi/` dengan manifes SHA-256 (`manifest_sha256_k2b.json`):

| Berkas | Ukuran | SHA-256 |
|---|---|---|
| `hasil_evaluasi_k2b_pengembangan.json` | 472.707 byte | `939fdfecd89cb694efd6de6c3cedc1b514aff77ec3c2a9cdbb261307027353e9` |
| `tabel_metrik_k2b_penuh.csv` | 31.896 byte | `a2769949911a5017157f8bffa8fe1b1c128cd73e85cb7e2bd1aafdc9397249e5` |

**Waktu komputasi nyata** (`upwind-heavy -w 4`, `nice -n 10`, `ionice -c3`, mode streaming per pulau-horizon):
- Fitur mentah (`hujan_14h`, `cdd`, `riwayat_hotspot 7×7 30h < t`, `B3_pers7 3×3 7h < t`): **10,90 detik**
- Validasi utama rolling-origin `2023–2025` (3 lipatan × 3 pulau × 4 horizon + bootstrap blok spasial-mingguan `n=2.000`, `seed=42`): **1.247,44 detik** (`Sumatra 363,5s`, `Kalimantan 471,9s`, `Papua 259,7s`, latih 3 lipatan `152,3s`)
- Diagnostik sekunder tertulis di PRIMER (`2019–2021→2022` & `LOYO 7-lipatan h0`): **600,09 detik**
- Diagnostik deskriptif `4a/4b`: **20,46 detik**
- **Total:** **1.881,09 detik** (~31 menit 21 detik; puncak RAM ~41,7% / ~3,2 GiB, tanpa lonjakan swap).

---

## 2. Pemilihan 1 Varian per Pulau (Aturan PRIMER Terkunci)

Aturan PRIMER:
1. Kelayakan awal: monotonisitas ketat frekuensi kelas (`tinggi > sedang > rendah`) pada seluruh horizon `h=0..3` validasi rolling-origin `2023–2025` (ambang `p50/p80` dari jendela latih tiap lipatan).
2. Metrik seleksi tunggal: rata-rata `h=0..3` dari `PR-AUC` agregat wilayah-bulan berbobot-positif (`36/36` bulan valid pada ketiga pulau).
3. Aturan seri & parsimoni (`V0 < V1 < V2 < V3 < V4`): kandidat lebih kompleks menggantikan incumbent HANYA JIKA `delta_titik > 0,002` **DAN** batas bawah `CI 95%` bootstrap berpasangan `> 0,0`.

### Ringkasan Keputusan Pemilihan

| Pulau | Varian Terpilih | PR-AUC Mean `h0..h3` | Alasan Menurut Aturan PRIMER |
|---|---|---|---|
| **Sumatra** | **`V4`** | **`0,078704`** | Semua V0..V4 monoton. `V1` (`-0,002518`), `V2` (`+0,000730`, `CI95_lo=-0,000027`), dan `V3` (`-0,000113`) seri/kalah terhadap `V0` (`0,076505`). `V4` mengalahkan incumbent `V0` dengan `delta = +0,002199 > 0,002` dan `CI95 = [+0,000320; +0,003083]` (`> 0`). |
| **Kalimantan** | **`V2`** | **`0,115355`** | Semua V0..V4 monoton. `V1` kalah terhadap `V0` (`-0,002200`). `V2` mengalahkan `V0` (`0,104471`) dengan `delta = +0,010884 > 0,002` dan `CI95 = [+0,008246; +0,013973]` (`> 0`). `V3` kalah (`-0,001541`). `V4` lebih tinggi di titik (`0,117832`, `+0,002477`), tetapi `CI95_lo = -0,000910 <= 0` → seri, parsimoni memilih **`V2`**. |
| **Papua** | **`V0`** | **`0,148258`** | Semua V0..V4 monoton. `V1` (`-0,001268`) dan `V4` (`-0,005018`) kalah terhadap `V0`. `V2` (`0,152541`, `+0,004283`) dan `V3` (`0,152491`, `+0,004233`) lebih tinggi di titik, tetapi `CI95_lo = -0,002645` dan `-0,002513` (`<= 0`) → seri, parsimoni mempertahankan **`V0`**. |

> **Catatan transparan Papua:** Meskipun `V0` terpilih menurut metrik tunggal `PR-AUC` + parsimoni PRIMER, `ROC-AUC` `V0` (`0,8794`) lebih rendah daripada `B1` (`0,9033`) dan `V2` (`0,9220`). Sesuai aturan terkunci, tidak dilakukan penyetelan ulang setelah melihat hasil; uji terkunci 2026 untuk Papua tetap mengevaluasi `V0` (karena terpilih = `V0`, tidak ada varian kedua terpisah untuk Papua kecuali pengguna mengajukan amendemen sebelum uji — namun PRIMER tidak boleh diubah setelah terkunci).

---

## 3. Tabel Hasil Validasi Rolling-Origin `2023–2025` (Semua Varian & Baseline)

### 3.1 Ringkasan Rata-rata `h=0..3` per Pulau (PR-AUC & ROC-AUC Berbobot-Positif, CI 95% Selisih PR-AUC)

#### Sumatra (`n_sel_hari = 4.112.820`, `n_pos = 41.812`, `base_rate = 1,017%`, `36/36` bulan valid)

| Model | Mean `h0..h3` PR-AUC | Mean `h0..h3` ROC-AUC | Monoton `h0..h3` | `ΔPR vs B1 [CI95]` | `ΔPR vs B2 [CI95]` | `ΔPR vs B3_pers7 [CI95]` | Rasio `T/R` (`h0`) |
|---|---:|---:|:---:|---|---|---|---:|
| `V0` | 0,07651 | 0,79402 | Ya | `+0,0096 [-0,0016; +0,0170]` | `-0,0122 [-0,0233; -0,0050]` | `-0,0086 [-0,0184; +0,0010]` | 29,89× |
| `V1` | 0,07399 | 0,79208 | Ya | `+0,0071 [-0,0041; +0,0151]` | `-0,0147 [-0,0253; -0,0072]` | `-0,0112 [-0,0210; -0,0007]` | 22,77× |
| `V2` | 0,07723 | 0,79860 | Ya | `+0,0104 [-0,0005; +0,0182]` | `-0,0115 [-0,0219; -0,0039]` | `-0,0079 [-0,0174; +0,0023]` | 24,64× |
| `V3` | 0,07639 | 0,79819 | Ya | `+0,0095 [-0,0017; +0,0174]` | `-0,0123 [-0,0230; -0,0049]` | `-0,0088 [-0,0186; +0,0017]` | 24,94× |
| **`V4` (Terpilih)** | **0,07870** | **0,79735** | **Ya** | **`+0,0118 [+0,0005; +0,0179]`** | **`-0,0100 [-0,0216; -0,0037]`** | **`-0,0064 [-0,0165; +0,0021]`** | **23,70×** |
| `B1` (clip p01–p99) | 0,06687 | 0,74539 | — | — | — | — | — |
| `B1_raw` (sensitivitas) | 0,07479 | 0,74595 | — | — | — | — | — |
| `B2` (klimatologi) | 0,08870 | 0,77398 | — | — | — | — | — |
| `B3_pers7` (pers. 7h) | 0,08515 | 0,74258 | — | — | — | — | — |

#### Kalimantan (`n_sel_hari = 4.710.690`, `n_pos = 57.188`, `base_rate = 1,214%`, `36/36` bulan valid)

| Model | Mean `h0..h3` PR-AUC | Mean `h0..h3` ROC-AUC | Monoton `h0..h3` | `ΔPR vs B1 [CI95]` | `ΔPR vs B2 [CI95]` | `ΔPR vs B3_pers7 [CI95]` | Rasio `T/R` (`h0`) |
|---|---:|---:|:---:|---|---|---|---:|
| `V0` | 0,10447 | 0,79873 | Ya | `+0,0063 [-0,0156; +0,0139]` | `-0,0255 [-0,0436; -0,0132]` | `-0,0306 [-0,0500; -0,0179]` | 88,51× |
| `V1` | 0,10227 | 0,79474 | Ya | `+0,0041 [-0,0188; +0,0118]` | `-0,0277 [-0,0461; -0,0158]` | `-0,0328 [-0,0528; -0,0209]` | 67,05× |
| **`V2` (Terpilih)** | **0,11535** | **0,81207** | **Ya** | **`+0,0172 [-0,0026; +0,0236]`** | **`-0,0146 [-0,0323; -0,0020]`** | **`-0,0197 [-0,0377; -0,0082]`** | **83,99×** |
| `V3` | 0,11381 | 0,81212 | Ya | `+0,0156 [-0,0049; +0,0227]` | `-0,0162 [-0,0343; -0,0031]` | `-0,0212 [-0,0399; -0,0089]` | 79,82× |
| `V4` | 0,11783 | 0,81385 | Ya | `+0,0197 [+0,0036; +0,0245]` | `-0,0122 [-0,0273; +0,0005]` | `-0,0172 [-0,0316; -0,0062]` | 73,82× |
| `B1` (clip p01–p99) | 0,09818 | 0,77564 | — | — | — | — | — |
| `B1_raw` (sensitivitas) | 0,10081 | 0,77591 | — | — | — | — | — |
| `B2` (klimatologi) | 0,12998 | 0,79143 | — | — | — | — | — |
| `B3_pers7` (pers. 7h) | 0,13506 | 0,77445 | — | — | — | — | — |

#### Papua (`n_sel_hari = 3.555.465`, `n_pos = 10.397`, `base_rate = 0,292%`, `36/36` bulan valid)

| Model | Mean `h0..h3` PR-AUC | Mean `h0..h3` ROC-AUC | Monoton `h0..h3` | `ΔPR vs B1 [CI95]` | `ΔPR vs B2 [CI95]` | `ΔPR vs B3_pers7 [CI95]` | Rasio `T/R` (`h0`) |
|---|---:|---:|:---:|---|---|---|---:|
| **`V0` (Terpilih)** | **0,14826** | **0,87941** | **Ya** | **`+0,0660 [+0,0328; +0,0795]`** | **`+0,0086 [-0,0203; +0,0266]`** | **`+0,0434 [+0,0078; +0,0622]`** | **60,20×** |
| `V1` | 0,14699 | 0,89195 | Ya | `+0,0647 [+0,0326; +0,0813]` | `+0,0073 [-0,0209; +0,0308]` | `+0,0421 [+0,0059; +0,0686]` | 41,62× |
| `V2` | 0,15254 | 0,92200 | Ya | `+0,0703 [+0,0396; +0,0875]` | `+0,0129 [-0,0146; +0,0376]` | `+0,0477 [+0,0119; +0,0753]` | 115,42× |
| `V3` | 0,15249 | 0,92133 | Ya | `+0,0702 [+0,0396; +0,0874]` | `+0,0129 [-0,0147; +0,0374]` | `+0,0476 [+0,0120; +0,0752]` | 111,31× |
| `V4` | 0,14324 | 0,92189 | Ya | `+0,0610 [+0,0353; +0,0748]` | `+0,0036 [-0,0163; +0,0210]` | `+0,0384 [+0,0101; +0,0568]` | 117,24× |
| `B1` (clip p01–p99) | 0,08227 | 0,90334 | — | — | — | — | — |
| `B1_raw` (sensitivitas) | 0,09370 | 0,90696 | — | — | — | — | — |
| `B2` (klimatologi) | 0,13964 | 0,89376 | — | — | — | — | — |
| `B3_pers7` (pers. 7h) | 0,10489 | 0,82871 | — | — | — | — | — |

### 3.2 Rincian per Horizon (`h0..h3`), per Musim (`h0`), dan per Tahun Lipatan (`h0`) — PR-AUC Berbobot

| Pulau | Strata | `V0` | `V1` | `V2` | `V3` | `V4` | `B1` | `B2` | `B3_pers7` |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **Sumatra** | `h0` | 0,0768 | 0,0743 | 0,0778 | 0,0770 | **0,0794** | 0,0690 | 0,0887 | 0,0952 |
| | `h1` | 0,0764 | 0,0739 | 0,0771 | 0,0763 | **0,0786** | 0,0669 | 0,0887 | 0,0846 |
| | `h2` | 0,0764 | 0,0739 | 0,0770 | 0,0762 | **0,0784** | 0,0660 | 0,0887 | 0,0806 |
| | `h3` | 0,0764 | 0,0739 | 0,0770 | 0,0761 | **0,0784** | 0,0656 | 0,0887 | 0,0802 |
| | Kemarau Jun–Okt (`h0`) | 0,0922 | 0,0888 | 0,0929 | 0,0915 | **0,0953** | 0,0854 | 0,1020 | 0,1140 |
| | Basah Nov–Mei (`h0`) | 0,0310 | 0,0310 | 0,0328 | 0,0337 | **0,0319** | 0,0202 | 0,0491 | 0,0393 |
| | Tahun `2023` (`h0`) | 0,1112 | 0,1072 | 0,1115 | 0,1100 | **0,1149** | 0,1118 | 0,1336 | 0,1484 |
| | Tahun `2024` (`h0`) | 0,0530 | 0,0521 | 0,0546 | 0,0537 | **0,0548** | 0,0395 | 0,0619 | 0,0570 |
| | Tahun `2025` (`h0`) | 0,0484 | 0,0464 | 0,0497 | 0,0501 | **0,0498** | 0,0333 | 0,0470 | 0,0525 |
| **Kalimantan** | `h0` | 0,1053 | 0,1030 | **0,1169** | 0,1152 | 0,1203 | 0,1047 | 0,1300 | 0,1586 |
| | `h1` | 0,1045 | 0,1023 | **0,1154** | 0,1139 | 0,1181 | 0,0995 | 0,1300 | 0,1374 |
| | `h2` | 0,1042 | 0,1020 | **0,1147** | 0,1132 | 0,1168 | 0,0956 | 0,1300 | 0,1254 |
| | `h3` | 0,1039 | 0,1018 | **0,1144** | 0,1129 | 0,1161 | 0,0929 | 0,1300 | 0,1189 |
| | Kemarau Jun–Okt (`h0`) | 0,1203 | 0,1178 | **0,1335** | 0,1313 | 0,1376 | 0,1200 | 0,1385 | 0,1775 |
| | Basah Nov–Mei (`h0`) | 0,0290 | 0,0279 | **0,0323** | 0,0334 | 0,0325 | 0,0270 | 0,0865 | 0,0623 |
| | Tahun `2023` (`h0`) | 0,1378 | 0,1368 | **0,1518** | 0,1491 | 0,1541 | 0,1350 | 0,1568 | 0,2012 |
| | Tahun `2024` (`h0`) | 0,0696 | 0,0670 | **0,0771** | 0,0761 | 0,0822 | 0,0673 | 0,1051 | 0,1170 |
| | Tahun `2025` (`h0`) | 0,0781 | 0,0734 | **0,0895** | 0,0894 | 0,0932 | 0,0846 | 0,1021 | 0,1168 |
| **Papua** | `h0` | **0,1490** | 0,1467 | 0,1525 | 0,1525 | 0,1429 | 0,0841 | 0,1396 | 0,1288 |
| | `h1` | **0,1477** | 0,1468 | 0,1522 | 0,1521 | 0,1430 | 0,0822 | 0,1396 | 0,1056 |
| | `h2` | **0,1476** | 0,1471 | 0,1527 | 0,1525 | 0,1435 | 0,0816 | 0,1396 | 0,0952 |
| | `h3` | **0,1487** | 0,1474 | 0,1528 | 0,1528 | 0,1436 | 0,0812 | 0,1396 | 0,0899 |
| | Kemarau Jun–Okt (`h0`) | **0,1591** | 0,1572 | 0,1618 | 0,1608 | 0,1496 | 0,0892 | 0,1407 | 0,1226 |
| | Basah Nov–Mei (`h0`) | **0,1228** | 0,1196 | 0,1285 | 0,1312 | 0,1257 | 0,0710 | 0,1370 | 0,1448 |
| | Tahun `2023` (`h0`) | **0,1932** | 0,1893 | 0,1916 | 0,1916 | 0,1776 | 0,1034 | 0,1546 | 0,1633 |
| | Tahun `2024` (`h0`) | **0,0843** | 0,0837 | 0,0926 | 0,0916 | 0,0929 | 0,0596 | 0,1225 | 0,0739 |
| | Tahun `2025` (`h0`) | **0,0189** | 0,0223 | 0,0422 | 0,0436 | 0,0392 | 0,0214 | 0,0880 | 0,0338 |

### 3.3 Diagnostik Sekunder Tertulis di PRIMER (`2019–2021→2022` & `LOYO 7-Lipatan h0`)

| Pulau | Skema Sekunder | `V0` | `V1` | `V2` | `V3` | `V4` | `B1` | `B2` | `B3_pers7` |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **Sumatra** | RO Awal `2022` (mean `h0..h3` PR) | 0,0377 | 0,0373 | 0,0396 | 0,0406 | 0,0399 | 0,0210 | 0,0366 | 0,0358 |
| | LOYO 7-th `h0` (PR / ROC) | 0,0867 / 0,7894 | 0,0839 / 0,7880 | 0,0864 / 0,7944 | 0,0860 / 0,7936 | 0,0874 / 0,7938 | 0,0643 / 0,7459 | 0,0992 / 0,7679 | 0,1119 / 0,7681 |
| **Kalimantan** | RO Awal `2022` (mean `h0..h3` PR) | 0,0463 | 0,0420 | 0,0582 | 0,0579 | 0,0589 | 0,0340 | 0,0647 | 0,0432 |
| | LOYO 7-th `h0` (PR / ROC) | 0,1165 / 0,8004 | 0,1159 / 0,7968 | 0,1303 / 0,8161 | 0,1288 / 0,8158 | 0,1337 / 0,8188 | 0,1058 / 0,7844 | 0,1371 / 0,7881 | 0,1711 / 0,8033 |
| **Papua** | RO Awal `2022` (mean `h0..h3` PR) | 0,0155 | 0,0170 | 0,0285 | 0,0289 | 0,0281 | 0,0174 | 0,0703 | 0,0291 |
| | LOYO 7-th `h0` (PR / ROC) | 0,1169 / 0,8668 | 0,1160 / 0,8836 | 0,1218 / 0,9168 | 0,1222 / 0,9164 | 0,1172 / 0,9167 | 0,0642 / 0,8993 | 0,1325 / 0,8956 | 0,1093 / 0,8445 |

### 3.4 Bobot Simplex Terkalibrasi (Lipatan Terakhir `2019–2024→2025`)

Urutan komponen: `[defisit_hujan, cdd, kekeringan_tanah, suhu_maks, riwayat_hotspot]`:
- **Sumatra (`V4`):** `[0,1674; 0,2126; 0,1589; 0,1387; 0,3223]` (stabil lintas lipatan `2023–2025` dalam ±0,015).
- **Kalimantan (`V2`):** `[0,1472; 0,1917; 0,1597; 0,1611; 0,3403]` (stabil dalam ±0,005).
- **Papua (`V2` sebagai referensi):** `[0,1041; 0,2272; 0,2056; 0,0701; 0,3930]` (`suhu_maks` hanya ~7%, `riwayat_hotspot` ~39%; namun `V0` berbobot sama `0,20` yang terpilih karena parsimoni).

### 3.5 Kejujuran Ilmiah & Kelemahan yang Terlihat pada Pengembangan

1. **Melawan `B2` (klimatologi sel-bulan):** Pada `PR-AUC` wilayah-bulan `0,10°`, seluruh varian **kalah terhadap `B2`** di Sumatra (`V4: -0,0100 [-0,0216; -0,0037]`) dan Kalimantan (`V2: -0,0146 [-0,0323; -0,0020]`), terutama pada musim basah Nov–Mei (`Kalimantan h0: V2 0,0323 vs B2 0,0865`). Di Papua, `V0` unggul tipis secara titik (`+0,0086`) tetapi `CI 95%` mencakup nol (`[-0,0203; +0,0266]`), dan kalah tajam dari `B2` pada tahun rendah-api (`2025: 0,0189 vs 0,0880`; `2022: 0,0155 vs 0,0703`). Sebaliknya, pada **`ROC-AUC`**, `V4` Sumatra (`0,7974 vs 0,7740`) dan `V2` Kalimantan (`0,8121 vs 0,7914`) mengalahkan `B2`.
2. **Melawan `B3_pers7` (persistensi 7 hari `3×3`):** Pada `h0`, `B3_pers7` unggul di Sumatra (`0,0952 vs V4 0,0794`) dan Kalimantan (`0,1586 vs V2 0,1169`), lalu turun drastis seiring horizon (`Kalimantan h3: 0,1189 vs V2 0,1144`; `Sumatra h3: 0,0802 vs V4 0,0784`). Di Papua, `V0` mengalahkan `B3_pers7` pada `h1..h3` (`CI95_lo > 0`).
3. **Kliping `B1` vs `B1_raw`:** Kliping `p99` pada `B1` sedikit menurunkan PR-AUC `B1` (`Sumatra 0,0669 vs 0,0748`; `Kalimantan 0,0982 vs 0,1008`; `Papua 0,0823 vs 0,0937`); bahkan terhadap `B1_raw`, varian terpilih tetap unggul di semua pulau (`Sumatra V4 +0,0039`, `Kalimantan V2 +0,0145`, `Papua V0 +0,0546`).

---

## 4. Diagnostik Deskriptif (Butir 4 — Tidak Mengubah PRIMER)

### 4a. Sebaran 250 Sel-Hari `tmax_c > 40 °C`

- **Sebaran spasial & temporal (tersebar, bukan 1 sel/1 hari tunggal):** 250 sel-hari (`0,000854%` dari total sel-hari valid) tersebar pada **215 sel unik** (hanya 26 sel berulang `>1×`, maks `6×` di Papua `-1,4°; 134,2°`) dan **195 tanggal unik** (maks `5` sel pada satu hari `2020-02-26`). Per pulau: **Kalimantan 116, Papua 102, Sumatra 32**. Per tahun: `2018(Des)=1, 2019=24, 2020=41, 2021=25, 2022=38, 2023=34, 2024=46, 2025=41`. Menariknya, frekuensi justru tertinggi pada **bulan basah Feb–Apr** (`Feb=35, Mar=34, Apr=40`) dan terendah pada puncak kemarau (`Jun=8, Jul=4`).
- **Pola jam UTC (15 kejadian puncak `45,47–49,42 °C`, diperiksa per jam melalui Open-Meteo Archive `models=era5_land`):**
  - **15 dari 15 kejadian** adalah **lonjakan tepat 1 jam tunggal (`jumlah_jam_di_atas_40c = 1`)** pada jam siang lokal: **`04:00Z` (7 kasus), `05:00Z` (6 kasus), `03:00Z` (1), `07:00Z` (1)**.
  - Median 24 jam pada hari yang sama sepenuhnya normal tropis (`24,45–27,15 °C`), kelembapan tanah basah (`0,356–0,549 m³/m³`), dan hujan harian turun pada hari yang sama (`2,45–40,32 mm`).
  - Nilai puncak Open-Meteo `era5_land` cocok dengan ekstrak CDS kita (`45,7–48,7 °C` vs CDS `45,47–49,42 °C`), mengonfirmasi ini **bukan bug konversi/kode Upwind**, melainkan lonjakan 1-jam asli di produk `reanalysis-era5-land`.
- **Dugaan sumber dari dokumentasi resmi CDS:**
  - Katalog resmi CDS ERA5-Land (diakses `2026-12-27`, URL: `https://cds.climate.copernicus.eu/api/catalogue/v1/collections/reanalysis-era5-land`) menyatakan verbatim:
    > *"In addition, the input air temperature, air humidity and pressure used to run ERA5-Land are corrected to account for the altitude difference between the grid of the forcing and the higher resolution grid of ERA5-Land. This correction is called 'lapse rate correction'. The ERA5-Land dataset, as any other simulation, provides estimates which have some degree of uncertainty. Numerical models can only provide a more or less accurate representation of the real physical processes governing different components of the Earth System."*
  - Namun penyebab spesifik lonjakan 1-jam `t2m > 45 °C` pada pukul `04:00Z–05:00Z` di wilayah tropis basah tidak tercantum sebagai *known issue* resmi tersendiri di katalog CDS tersebut: **`[Belum Diverifikasi]`**. Dampak ke skor indeks praktis nol karena hanya `8,54×10⁻⁶` dari sampel dan dijepit pada `p99`.

### 4b. Deteksi Api VIIRS pada 179 Sel `tidak_ada_data` (2019–2025)

Total **6.193 dari 683.935 deteksi (`0,9055%`)** jatuh pada 179 sel pantai/pulau kecil tanpa data ERA5-Land:

| Pulau | Sel `tidak_ada_data` | Total Deteksi `2019–2025` | Deteksi di Sel NaN | Fraksi `2019–2025` | Rentang Fraksi Tahunan (`2019..2025`) |
|---|---:|---:|---:|---:|---|
| Sumatra | 86 | 258.533 | 2.812 | **1,0877%** | `0,6229%` (2023) – `3,6799%` (2020) |
| Kalimantan | 31 | 366.981 | 2.651 | **0,7224%** | `0,2316%` (2022) – `0,8821%` (2023) |
| Papua | 62 | 58.421 | 730 | **1,2496%** | `0,5694%` (2025) – `1,9221%` (2019) |
| **Total 3 Pulau** | **179** | **683.935** | **6.193** | **0,9055%** | — |

### 4c. Perbandingan Deskriptif Sub-Wilayah Riau & Kalteng (`2023–2025`, `h0`) terhadap v1 (`0,25°`)

| Sub-Wilayah | Sistem / Metrik | `V0` | `V2` | `V4` | `B1` | `B2` | `B3_pers7` |
|---|---|---:|---:|---:|---:|---:|---:|
| **Riau** | v1 `0,25°` pooled (`B3` / `B1` / `B2`, PR / ROC) | `0,1215 / 0,7841` | — | — | `0,0744 / 0,7437` | `0,0978 / 0,7442` | — |
| (`1.025` sel `0,10°`) | v2 `0,10°` **pooled** (PR / ROC) | `0,0332 / 0,8061` | `0,0345 / 0,8113` | `0,0307 / 0,8065` | `0,0204 / 0,7583` | `0,0430 / 0,7635` | `0,0424 / 0,7668` |
| | v2 `0,10°` **wilayah-bulan berbobot** (PR / ROC) | `0,0347 / 0,7497` | `0,0360 / 0,7594` | `0,0363 / 0,7600` | `0,0278 / 0,7067` | `0,0586 / 0,7469` | `0,0467 / 0,7364` |
| **Kalteng** | v1 `0,25°` pooled (`B3` / `B1` / `B2`, PR / ROC) | `0,3091 / 0,8813` | — | — | `0,2530 / 0,8670` | `0,2493 / 0,8540` | — |
| (`2.220` sel `0,10°`) | v2 `0,10°` **pooled** (PR / ROC) | `0,1189 / 0,8917` | `0,1309 / 0,9018` | `0,1175 / 0,8945` | `0,0972 / 0,8819` | `0,1150 / 0,8719` | `0,1621 / 0,8714` |
| | v2 `0,10°` **wilayah-bulan berbobot** (PR / ROC) | `0,1180 / 0,7812` | `0,1302 / 0,7993` | `0,1298 / 0,8039` | `0,1118 / 0,7692` | `0,1461 / 0,7635` | `0,1706 / 0,7976` |

- Pada `ROC-AUC` pooled, kisi halus `0,10°` v2 (`Riau 0,806–0,811`, `Kalteng 0,892–0,902`) **lebih tinggi daripada v1 `0,25°`** (`Riau 0,784`, `Kalteng 0,881`).
- Sebaliknya, `PR-AUC` absolut turun sekitar `2,5–3,5×` akibat penurunan laju dasar sel-hari saat resolusi diperhalus `0,25° → 0,10°`, dan pola kelemahan terhadap `B2` pada Riau kembali terlihat jelas.

---

## 5. Penyimpangan & Pertanyaan Terbuka (Ambiguitas PRIMER)

### Penyimpangan
1. Eksekusi pertama `evaluasi_k2b.py` terhenti `exit 137` (OOM pada tahap LOYO karena menumpuk skor seluruh lipatan di RAM). Skrip diubah ke mode streaming per `(pulau, horizon)` dan per bulan LOYO (`BOOTSTRAP_N_BINS = 1.000` berbasis kuantil, `float32` untuk produk matriks L-BFGS-B dengan akumulasi gradien `float64`, `ftol = 1e-7`) tanpa mengubah definisi fitur, varian, maupun aturan seleksi PRIMER; layanan produksi tidak terpengaruh (`nginx`, `upwind-terkini.timer`, `cron` tetap `active`).
2. `2025-12-31` memiliki `hujan_mm = NaN` akibat batas keras `<= 2025-12-31` (warisan K2a) sehingga otomatis tersaring sebagai `tidak_ada_data` (hilang 1 hari dari 1.096 hari validasi `2023–2025`).

### Pertanyaan Terbuka (Ambiguitas PRIMER — Tafsiran Konservatif yang Dipakai & Alternatif)
1. **Kekuatan regularisasi L2 (`lambda`) & horizon pelatihan `V2/V3/V4`:** PRIMER tidak menyebut nilai numerik `lambda` maupun apakah fit dilakukan pada `h=0` saja atau gabungan `h=0..3`. **Tafsiran konservatif dipakai:** `l2_lambda = 0,01` (pra-komitmen tunggal tanpa penyetelan) dilatih pada `h=0` jendela latih. **Alternatif:** CV temporal internal untuk `lambda` atau fit gabungan `h=0..3`.
2. **Cakupan anomali bulanan `V4` pada `riwayat_hotspot`:** PRIMER menyebut `V4` memakai normalisasi anomali bulanan cuaca (`per_pulau_bulan`). **Tafsiran konservatif dipakai:** 4 komponen cuaca dinormalisasi per `(pulau, bulan)` sementara `riwayat_hotspot` tetap per pulau (menghindari pembagi nol pada bulan basah). **Alternatif:** kelima komponen dinormalisasi per `(pulau, bulan)`.
3. **Ambang kelas `p50/p80` untuk `V3/V4`:** Dihitung per pulau pada jendela latih (konsisten dengan `V1/V2`). **Alternatif:** ambang per musim (`V3`) atau per bulan (`V4`).
4. **Aturan kelayakan monotonisitas lintas horizon:** Dipakai syarat konservatif monoton ketat pada **semua** `h=0..3` (alternatif: gabungan `h=0..3`; pada hasil aktual seluruh V0..V4 lolos keduanya).
5. **Kliping `B1` vs `B1_raw`:** Dilaporkan keduanya; `B1` (terklip `p01–p99` sesuai PRIMER) sebagai acuan utama dan `B1_raw` sebagai sensitivitas.
6. **Implikasi hasil pengembangan terhadap uji terkunci 2026:** Mengingat pada pengembangan `2023–2025` varian terpilih belum mengalahkan `B2` di Sumatra dan Kalimantan (dan di Papua `V0` terpilih dengan `ROC-AUC < B1`), apakah pengguna ingin langsung melanjutkan persiapan uji tunggal 2026 (setelah `VIIRS_NOAA20_SP` mencakup `2026-11-30`) dengan varian terpilih `{Sumatra: V4, Kalimantan: V2, Papua: V0}` sesuai PRIMER terkunci, atau mendiskusikan cakupan klaim operasional terlebih dahulu?
