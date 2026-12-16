# Ringkasan Akhir Proyek Upwind (Prototipe Riset)

Dokumen ini merangkum capaian teknis, hasil terukur, serta agenda riset lanjutan proyek **Upwind** berdasarkan seluruh laporan eksperimental yang terverifikasi di repositori ini. Seluruh angka dikutip langsung dari berkas laporan sumbernya; angka berstatus **[Terukur]** kecuali bila ditandai lain.

---

## a. Masalah dan Data yang Tersedia

Upwind bertujuan membantu pemantauan asap kebakaran hutan dan lahan (karhutla) gambut di Indonesia (**Riau** dan **Kalimantan Tengah**) serta memberi peringkat kandidat titik panas **hulu asap** (*smoke-to-source*) memakai satelit geostasioner **Himawari-8/9 AHI** (kanal tampak/termal, resolusi kisi `0,01°`), titik panas **NASA FIRMS VIIRS**, dan vektor angin **Open-Meteo** `10 m`.

Ketersediaan data berlabel terverifikasi hingga akhir tahap ini masih **sangat terbatas dan hanya mencakup Kalimantan Tengah**:
- **Gelombang 1 (`dataset_p3a_fisik_v3` & `dataset_p3a_label_v1`):** `3` adegan Kalimantan Tengah (`asap_2019-09-05`, `asap_2019-09-14`, `terkini_2026-10-23`), diiris menjadi **`18` *patch*** `256×256` (`6` *patch* per adegan pada kisi mozaik `460×640`). Raster lama memiliki pergeseran georeferensi `~10 km` di Kalteng sehingga label diselaraskan melalui registrasi *affine* [`eval/registrasi_label.py`](../eval/registrasi_label.py) (`docs/laporan/2026-11-22_ringkasan-fase1-1b.md`, `docs/DIAGRAM_PROSES.md`).
- **Gelombang 2 Terkurasi (`dataset_g2_v3` dari raster terkoreksi `dataset_p3c_fisik_v1`):** `3` adegan aktif Kalimantan Tengah (`kalteng_2019-09-24` positif `8.428 px`, `kalteng_2019-10-18` **negatif berawan tanpa asap** `0 px` pasti + `46 px` ragu, `kalteng_2023-10-02` positif `18.373 px`; total **`18` *patch*** fisik + label). Adegan `riau_2019-08-12` dikecualikan (`eval/daftar_pengecualian_g2.json`), sehingga **belum ada validasi wilayah Riau**. Kesepakatan antar-penganotasi (`penganotasi_A` vs `penganotasi_B`, `v3`) pada `2` adegan positif memberi IoU **`0,8174`** (`2019-09-24`) dan **`0,5276`** (`2023-10-02`), rata-rata IoU **`0,6725`** (`docs/laporan/2026-12-12_kurasi-anotasi-g2.md`, `docs/laporan/2026-12-12_dataset-g2-v3.md`).

---

## b. Hasil Deteksi Asap (Segmentasi)

Evaluasi wajib memakai dua konvensi pada mozaik `460×640` ambang `0,5`: **(i)** piksel `ragu=255` dihitung bukan asap, dan **(ii)** piksel `ragu=255` diabaikan.

1. **Pilot LOEO Gelombang 1 (`20` langkah gradien, `3` *seed*; `docs/laporan/2026-11-22_ringkasan-fase1-1b.md`):**
   - `asap_2019-09-05` (*Fold 0*): **Otsu B01** `0,0770` (i) / `0,0821` (ii) lebih tinggi dibanding **Skenario B** (`0,0510 ± 0,0085` / `0,0576 ± 0,0104`), **Skenario A** (`0,0348 ± 0,0107` / `0,0378 ± 0,0133`), dan **Skenario C** (`0,0261 ± 0,0042` / `0,0279 ± 0,0042`).
   - `asap_2019-09-14` (*Fold 1*): **Skenario B** (`0,5885 ± 0,0116` / `0,8055 ± 0,0178`) melampaui **Otsu B01** (`0,4802` / `0,6438`), sementara **Skenario A** tidak stabil (`0,0916 ± 0,1572` / `0,1276 ± 0,2195`) dan **Skenario C** `0,3066 ± 0,1620` / `0,4119 ± 0,2285`.
   - `terkini_2026-10-23` (*Fold 2*): **Otsu B03** (`0,4718` / `0,5447`) dan **Otsu B01** (`0,4082` / `0,5000`) melampaui **Skenario A** (`0,2845 ± 0,0394` / `0,3337 ± 0,0556`), **Skenario C** (`0,2628 ± 0,0324` / `0,3048 ± 0,0437`), dan **Skenario B** (`0,2406 ± 0,0074` / `0,2756 ± 0,0096`).
2. **Evaluasi *Zero-Shot* Model Rekan (`Skenario C2`, `smp.Unet efficientnet-b4` pralatih SmokeViz) pada Gelombang 1 (`docs/laporan/2026-12-11_c2-model-rekan.md`):**
   - Varian utama `argmax` rata-rata `3` adegan: IoU **`0,1876`** (i) / **`0,2424`** (ii) (`Recall` `0,9941`, `Presisi` `0,1880`/`0,2429`), di bawah baseline Otsu pada ketiga lipatan akibat prediksi berlebih lintas domain (*GOES* ke *Himawari*; pemetaan kanal `R=B03, G=B02, B=B01` berstatus `[Asumsi]`).
3. **Evaluasi Eksternal Gelombang 2 (`dataset_g2_v3`, langkah praregistrasi `300`, `3` *seed*; `docs/laporan/2026-12-12_dataset-g2-v3.md` & `docs/laporan/2026-12-15_hasil-eksternal-g2.md`):**
   - **Rata-rata `2` adegan positif:** Skenario A (latih seluruh `18` *patch* G1) mencapai IoU (i) **`0,0701 ± 0,0387`** / (ii) **`0,0711 ± 0,0388`** (`SD` hanya variansi antar-*seed*); **Otsu B01** `0,1061` / `0,1177`; **C2 `argmax`** `0,0576` / `0,0607`. Semua metode **≤ 0,12**, jauh di bawah batas atas kesepakatan manusia (`IoU ≈ 0,67`).
   - **Adegan negatif `kalteng_2019-10-18`:** Ketiga metode menghasilkan positif palsu **`20–30%`** pada awan tanpa asap (`A`: `58.906,3 ± 49.966,9 px` atau `20,01%`; `Otsu B01`: `81.582 px` atau `27,7113%`; `C2 argmax`: `77.225 px` atau `26,2313%`).
   - **Kesimpulan jujur:** Dengan `2` adegan positif + `1` negatif, SD antar-*seed* sebesar rata-rata, dan perbedaan *resampling* G1 vs G2 (*fine-tuning* bobot SmokeViz/C2 pada G2 belum dijalankan), **tidak ada urutan peringkat metode yang dapat dinyatakan**.

---

## c. Hasil Peringkat Titik Panas Hulu Asap (*Smoke-to-Source*)

- **Implementasi & Studi Kasus Kualitatif (`pipeline/smoke_to_source.py`, `docs/laporan/2026-12-16_studi-kasus-hulu.md`):** Modul murni tanpa jaringan memakai jarak geodesik WGS84 (*Vincenty inverse*), ekstraksi `tepi_hulu`, angin `10 m` Open-Meteo Archive, dan cache `VIIRS_SNPP_SP` dengan parameter terkunci ($\Delta\theta = 45^\circ$, $T = 12\text{ jam}$, $d_{\text{skala}} = 20\text{ km}$, jendela $\pm 12\text{ jam}$):
  - `kalteng_2019-09-24` (angin `10,0 km/h` dari `75°`, $d_{\max} = 120,0\text{ km}$): `22` kandidat lolos dari `3.402` hotspot dalam jendela `±12 jam` (Top-1 `hp_kalteng_2019-09-24_04580`: `7,26 MW`, jarak `2,11 km`, `Δt = -9,58 jam`).
  - `kalteng_2023-10-02` (angin `4,7 km/h` dari `148°`, $d_{\max} = 56,4\text{ km}$): `6` kandidat lolos dari `1.676` hotspot `±12 jam` (Top-1 `hp_kalteng_2023-10-02_06635`: `34,10 MW`, jarak `30,26 km`, `Δt = +2,35 jam`).
- **Analisis Sensitivitas (`eval/sensitivitas_hulu.py`, `docs/laporan/2026-12-16_sensitivitas-hulu.md`):** Peringkat **tidak stabil** terhadap batas penyaringan keras: di `2019-09-24`, jendela `±6 jam` menjatuhkan kandidat menjadi `0` dan jendela `±24 jam` menukar seluruh Top-5 (`Jaccard@5 = 0,0000`); di `2023-10-02`, `T = 6 jam` atau pengurangan angin `-50%` ($v = 2,35\text{ km/h}$, $d_{\max} = 28,2\text{ km} < 30,26\text{ km}$) menjatuhkan kandidat menjadi **`0`**. Parameter `skala_jarak` paling stabil terhadap identitas Top-1 (`Spearman ρ >= 0,8286`). Tidak ada *ground truth* sumber penyulut (*burn scars*) sehingga akurasi kausal belum terukur.

---

## d. Rantai Data, Pemantauan API, dan Dasbor Eksperimental

- **Pemantauan API 24 Jam & Migrasi FIRMS (`docs/laporan/2026-12-08_ringkasan-pantau-api.md`, `pipeline/unduh_hotspot_firms.py`):** Pengujian server lokal mencatat keberhasilan `firms_noaa20` `96/96` (`100,0%`, tempo median `709,5` mnt), `himawari_s3` `281/282` (`99,7%`, tempo median `10,0` mnt, kelambatan median `15,8` mnt), dan `open_meteo` `94/96` (`97,9%`, slot `15,0` mnt). Pengunduh hotspot telah bermigrasi ke **`VIIRS_NOAA20_NRT` + `VIIRS_NOAA21_NRT`** pasca penghentian `VIIRS_SNPP_NRT` (`2026-11-02 13:00 UTC`).
- **Rantai Satu-Kali Terkini & UI (`pipeline/jalankan_terkini.py`, `web/`, `docs/PANDUAN_TERKINI.md`):** Tab resmi **Hulu Asap Terkini (eksperimental)** (`?mode=hulu&sumber=terkini`) otomatis menjadi tampilan awal apabila `/hulu/terkini.json` valid, atau jatuh ke `?mode=model` (bukan `mock`, yang hanya dibuka eksplisit). Tampilan terkini menampilkan waktu UTC dan WIB, usia data dengan peringatan merah **`data usang`** (`> 24` jam), fraksi area dengan peringatan **`kemungkinan besar awan; topeng belum tervalidasi`** (`> 10%`), hotspot masukan, status komponen, serta pesan `"Tidak ada kandidat sumber"` bila nol. Pada dua uji nyata tercatat: `kalteng` (`2026-12-16T02:50:00Z`, latensi `18,55` menit, fraksi Otsu `0,372211` / `37,22%`, `0` hotspot) dan `riau` (`2026-12-16T06:40:00Z`, latensi `18,87` menit, fraksi Otsu `0,406022` / `40,60%`, angin `1,8 km/h` dari `24°`, `0` hotspot FIRMS dengan respons `HTTP 200` / 1 baris header).

---

## e. Hal yang Belum Selesai dan Layak Diteliti Berikutnya

1. Penambahan **adegan berawan tanpa asap** serta **adegan positif wilayah Riau** agar evaluasi tidak bias terhadap 2 adegan positif Kalteng saja.
2. **Penyelarasan georeferensi raster latih Gelombang 1** (`navigasi_ahi.py`) dan adjudikasi piksel ambigu (khususnya `16.453 px` ragu pada `kalteng_2023-10-02`).
3. **Evaluasi *fine-tuning* Skenario B/C** (memanfaatkan lisensi **CC BY 4.0** SmokeViz, [`docs/IZIN_SMOKEVIZ.md`](IZIN_SMOKEVIZ.md)) dan arsitektur multi-temporal pada `dataset_g2_v3`, serta model pembanding lain (`Random Forest`) bila relevan.
4. **Evaluasi kuantitatif peringkat titik panas hulu** (`eval/eval_hulu_asap.py`) memakai kebenaran dasar *burn scars*, pembanding baseline acak/terdekat, serta data angin ketinggian gumpalan asap (`850 hPa` / ERA5), bukan angin `10 m` saja.
