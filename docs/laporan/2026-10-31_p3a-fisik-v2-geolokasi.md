# Penyelidikan geseran antara kotak meta dan isi npz (p3a-fisik v2)

Tanggal: 2026-10-31. Cabang: `laptop1/p3a-fisik-v2` (dari `laptop1/integrasi-2`).
Semua angka dari keluaran perintah di laptop-1.

## 1. Masalah yang diselidiki

Laporan reviu `docs/reviu/2026-10-31_p3a-fisik-dan-anotasi_oleh-opencode.md`
menyebut geseran 1-2 px antara kotak meta dan isi npz apa pun dugaan
`int(inv_px)` vs `round` + offset setengah piksel pada `potong_lalo`.

## 2. Yang dikerjakan dan dites

1. Reproduksi persis-pipeline pada patch `patch_asap_2019-09-14_kalteng_p05`
   (kanal t0_B13, R20): recompute dari .DAT.bz2 dengan semantik
   `potong_lalo` lama (int(inv) dua sudut diagonal, tepi inklusif,
   resize grid penuh 640x460 lalu potong slice) → **mean|d| = 0.000000**
   terhadap npz lama, tanpa geser. Pipeline konsisten secara internal.
2. Variasi jangkar pada B13 R20 p05 (box hasil):
   - `int`  : (2760, 3009, 1156, 1455) — krop 250x300 (semantik lama)
   - `round`: (2760, 3010, 1156, 1455)
   - `cover`: (2761, 3009, 1157, 1455)
   - `edge` : (2760, 3009, 1156, 1455)
   Perbedaan antar-varian ≤ 1-2 px: pembulatan menaik/menurun hanya
   menggeser isi ±1 px; **bukan** penyebab geseran yang dilaporkan reviu.
3. Rekomputasi jangkar biseksi peta maju (metode reviu, skrip
   `recompute_patch.py` dijalankan ulang, krop (2762, 3018, 1157, 1451)):
   npz lama vs rekomputasi biseksi geseran terbaik
   - t0_B13: (dy, dx, mean|d|) diukur saya = (-6, +6, 0.900 K);
     keluaran skrip reviu (pencarian ±16): dy=10..12, dx=-8..-10,
     mean|d| = 0,47-1,0 K, korelasi 0,82-0,84.
   Kesimpulannya sama: isi npz lama **melengkung/lenceng bertingkat**
   terhadap jangkar biseksi, maksimum di tepi kanan-bawah patch. Ini
   bukan geseran utuh 1-2 px; sisa 0,5-0,9 K setelah geseran terbaik
   menunjukkan distorsi skala (ramp), bukan translasi murni.

**[Literatur/keputusan]** Penyebabnya: krop lama melebar 9 baris di bawah
dan 4 kolom di kanan tepi kotak lat/lon (300 kolom vs 294 pada jangkar
biseksi), lalu one-shot resize menyeluruh memetakan krop itu ke grid
0,01 derajat, sehingga skala mendekati 2% salah dan isi lenceng
bertingkat 0 px (pojok kiri-atas) hingga ~10-12 px (tepi kanan-bawah).

## 3. Perbaikan (kecil, satu fungsi)

`potong_lalo` (pipeline/olah_himawari_fm1.py) diganti:
- jangkar per tepi dari **biseksi peta maju** (`_cari_line_lat`,
  `_cari_col_lon`, cek orisinalitas utara-ke-selatan);
- potongan **setengah-terbuka** [l0:l1, c0:c1] (baris/kolom pertama yang
  pusatnya berada di dalam kotak, tepi kanan/bawah tidak ikut).
Semantik separuh-terbuka juga menghilangkan tepi inklusif lama.

## 4. Verifikasi

1. Regen dataset ke `D:\upwind_data\dataset_p3a_fisik_v2` (TIDAK menimpa
   yang lama; 112 potongan, 446,0 detik, mode `native`).
2. npz v2 vs rekomputasi mandiri biseksi (B01 dan B13 p05):
   mean|d| = 0.000000, best shift (0, 0, 0.0) — jangkar v2 = jangkar
   biseksi persis.
3. `python eval\uji_dataset_p3a.py D:\upwind_data\dataset_p3a_fisik_v2`:
   SUKSES TERVERIFIKASI (112 potongan, shape H8 = H9).
4. `python eval\uji_nilai_fisik.py D:\upwind_data\dataset_p3a_fisik_v2`:
   rentang wajar (t0_B13 197,79-317,05 K; tm40_B13 sampel 282,31 K).

## 5. Saring sentinel dan metadata (C-1, C-3)

- `saring_sentinel(info, counts)` baru: piksel >= batas sentinel header
  (65534/65535, min dari count_out/count_err) menjadi NaN pada krop;
  NaN diteruskan ke konversi nilai fisik dan resampling Pillow (BILINEAR
  merambat ±1 px; kebijakan terdokumentasi di kode).
- Flag: `sentinel_crop` per patch di `dataset_index.json` (jumlah piksel
  per kanal). **Hasil regen: 0 piksel sentinel dalam seluruh krop 112
  patch** — nilai sentinel ada di luar bidang sapu, tidak masuk krop.
- Uji: `python -m eval.test_sentinel_p3a` → 5 uji OK.
- SZA dan daylight per patch kini juga tersimpan di berkas npz
  (`solar_zenith_angle`, `daylight`) selain di meta; contoh p05:
  SZA = 20,4181, daylight True. Albedo tidak diubah oleh perubahan ini.

## 6. Tabel statistik laut per satelit (C-4)

`python -m eval.tabel_statistik_p3a <dir> <out>` (baca semua patch
kalteng p05, laut ditentukan garis pantai NE10m):
H8 B01 laut median 0,124-0,153 (7 adegan tertentu; awan 0,411 dgn n
cerah 826), TB13 laut cerah 293,54-296,05 K; H9 terkini_2026-10-23
B01 0,169, TB13 296,44 K. Rincian di
`docs/laporan/2026-10-31_tabel-statistik-laut-p3a.md`.

**Teks ini eksplisit: statistik deskriptif saja; sebab perbedaan B01/TB13
lintas satelit (kalibrasi, geometri matahari, sunglint) BELUM diuji.
Bukan klaim "identik" atau "setara" lintas satelit.**

## 7. Effek samping yang perlu diketahui

- Semua pengguna `potong_lalo` kini memakai jangkar baru: dataset, render
  kotak/adegan, topeng TB13 pipeline_h9, dan paket anotasi. Isi bergeser
  ≤ ~1 baris/kolom + skala lebih akurat; verifikasi overlay garis pantai
  (cek_georef_*.png) diregenerasi.
- Pembulatan krop baru beda ≤1 px dari manual biseksi reviu (krop
  terverifikasi (2761, 3017, 1157, 1451) vs reviu (2762, 3018, 1157, 1451)).

## 8. Yang belum dites

- Kotak lain selain p05 tidak direkomputasi mandiri satu per satu (hanya
  uji bentuk dan rentang yang dinamis untuk 112 potongan).
- SZA per patch tersimpan (kunci `solar_zenith_angle`, `daylight` di npz
  dan meta) tapi belum dikroscek dengan pustaka astronomi independent.
