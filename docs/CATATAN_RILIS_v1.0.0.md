# Catatan Rilis Upwind `v1.0.0` (Rilis Akademik, Eksperimental)

Rilis **`v1.0.0`** adalah rilis kode sumber dan dokumentasi **prototipe riset akademik eksperimental** proyek Upwind. Sistem ini **bukan sistem peringatan dini operasional** dan **bukan alat pembuktian kausal** terhadap peristiwa kebakaran hutan dan lahan (karhutla).

## Ringkasan Isi

Ringkasan lengkap capaian dan bukti terukur dirangkum dalam [`docs/RINGKASAN_AKHIR.md`](RINGKASAN_AKHIR.md):
- **Pipeline data & georeferensi:** Praolah HSD Himawari-8/9, rektifikasi kisi `0,01°` CGMS/JMA ([`pipeline/navigasi_ahi.py`](../pipeline/navigasi_ahi.py); [`docs/laporan/2026-11-07_registrasi-label.md`](laporan/2026-11-07_registrasi-label.md)), migrasi NASA FIRMS NRT (`VIIRS_NOAA20_NRT` & `VIIRS_NOAA21_NRT`; [`docs/DAFTAR_API.md`](DAFTAR_API.md)), dan pemantauan API 24 jam (`himawari_s3` `281/282` kelambatan median `15,8` mnt / `p95` `20,2` mnt; [`docs/laporan/2026-12-08_ringkasan-pantau-api.md`](laporan/2026-12-08_ringkasan-pantau-api.md)).
- **Evaluasi segmentasi & kurasi label:** Protokol LOEO `3` *seed* dua skenario `ragu=255` ([`docs/laporan/2026-11-22_ringkasan-fase1-1b.md`](laporan/2026-11-22_ringkasan-fase1-1b.md)), kurasi anotasi Gelombang 2 `dataset_g2_v3` (kesepakatan IoU `0,6725` pada `2` adegan positif; [`docs/laporan/2026-12-12_kurasi-anotasi-g2.md`](laporan/2026-12-12_kurasi-anotasi-g2.md)), dan evaluasi eksternal ([`docs/laporan/2026-12-15_hasil-eksternal-g2.md`](laporan/2026-12-15_hasil-eksternal-g2.md)).
- **Peringkat hulu & alur terkini:** Modul murni [`pipeline/smoke_to_source.py`](../pipeline/smoke_to_source.py), studi kasus `2` adegan ([`docs/laporan/2026-12-16_studi-kasus-hulu.md`](laporan/2026-12-16_studi-kasus-hulu.md)), analisis sensitivitas ([`docs/laporan/2026-12-16_sensitivitas-hulu.md`](laporan/2026-12-16_sensitivitas-hulu.md)), skrip satu-kali [`pipeline/jalankan_terkini.py`](../pipeline/jalankan_terkini.py) (`days=2` + saringan 24 jam UTC), dan dasbor web `4` tab ([`web/`](../web/)).

## Apa yang Tidak Disertakan & Aset Referensi yang Dimuat

- **Tidak disertakan:** Dataset eksternal **SmokeViz**, bobot model rekan / pralatih (`.pt`, `.pth`), data citra satelit mentah Himawari-8/9 (`.DAT.bz2`), dataset potongan fisik/label `.npz`, raster mentah `.tif`, serta kunci API atau berkas konfigurasi rahasia (`.env`, `FIRMS_MAP_KEY`).
- **Dimuat dalam repositori rilis:** Garis pantai vektor **Natural Earth `1:10m`** ([`data/coast_ne10m.geojson`](../data/coast_ne10m.geojson); sumber dan lisensi *public domain* di [`THIRD_PARTY_NOTICES.md`](../THIRD_PARTY_NOTICES.md)) yang dipakai aktif oleh kode, serta dua arsip kecil anotasi pilot (*shapefile* [`docs/anotasi/kalteng/asap_2019-09-05/anotasi_asap.shp`](../docs/anotasi/kalteng/asap_2019-09-05/anotasi_asap.shp) dan [`docs/anotasi/kalteng/asap_2019-09-14/anotasi_asap.shp`](../docs/anotasi/kalteng/asap_2019-09-14/anotasi_asap.shp) beserta berkas pendampingnya).

## Cara Memasang dan Menjalankan

```bash
pip install -r requirements.txt
python -m pytest eval/ pilot/ tools/ -q
python -m pipeline.jalankan_terkini --wilayah kalteng --out web/public/hulu/terkini_kalteng.json
cd web && npm install && npm run dev
```

*(Lihat [`docs/PANDUAN_TERKINI.md`](PANDUAN_TERKINI.md) dan [`docs/Pelajari.md`](Pelajari.md) untuk prasyarat PyTorch/SMP pada modul latih pilot serta contoh cron non-aktif.)*

## Keterbatasan Utama

- **Kinerja segmentasi terbatas & topeng terkini tidak tervalidasi:** Pada evaluasi eksternal `dataset_g2_v3`, **Otsu B01** (`0,1061`/`0,1177`), **Skenario A** (`0,0701`/`0,0711`), dan **C2** *zero-shot* (`0,0576`/`0,0607`) seluruhnya ber-IoU `≤ 0,12` dengan positif palsu **`20–30%`** pada adegan awan tanpa asap (`kalteng_2019-10-18`; [`docs/laporan/2026-12-15_hasil-eksternal-g2.md`](laporan/2026-12-15_hasil-eksternal-g2.md)). Pada uji terkini, Otsu B01 menandai `37,08%`–`42,64%` area (*kemungkinan besar awan*).
- **Sampel kecil & tanpa validasi Riau:** Evaluasi baru mencakup `2` adegan positif + `1` negatif Kalteng (`riau_2019-08-12` dikecualikan).
- **Peringkat hulu bukan atribusi kausal:** Tidak stabil terhadap batas keras, memakai satu cuplikan angin `10 m`, dan belum memiliki kebenaran dasar *burn scars* ([`docs/KETERBATASAN_DAN_ETIKA.md`](KETERBATASAN_DAN_ETIKA.md)).

## Lisensi & Atribusi

Kode sumber dan dokumentasi buatan proyek ini berlisensi **MIT** ([`LICENSE`](../LICENSE)). Data eksternal tunduk pada ketentuan sumber masing-masing di [`DATA_NOTICE.md`](../DATA_NOTICE.md) dan [`THIRD_PARTY_NOTICES.md`](../THIRD_PARTY_NOTICES.md) (Himawari-8/9 JMA/NOAA AWS Open Data, NASA LANCE FIRMS, Open-Meteo **CC BY 4.0**, dan SmokeViz **CC BY 4.0** oleh Koki dkk., *Advances in Neural Information Processing Systems 38 (NeurIPS 2025)*, hlm. 46368-46401, DOI <https://doi.org/10.52202/085713-1383>).

## Pekerjaan Lanjutan

Selaras [`docs/RINGKASAN_AKHIR.md`](RINGKASAN_AKHIR.md): uji komposit bergaya SatPy untuk hipotesis kegagalan transfer C2, penambahan adegan awan tanpa asap, adjudikasi piksel ragu `kalteng_2023-10-02`, validasi Riau, evaluasi kuantitatif *burn scars*, uji Skenario B/C pada `dataset_g2_v3`, overlay topeng di peta dasbor, penjadwalan server, dan verifikasi DOI SmokeViz.
