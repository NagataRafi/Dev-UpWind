# Keterbatasan Sistem, Ketentuan Etika, dan Kewajiban Verifikasi

> [!CAUTION]
> **Peringatan Penting:** Proyek **Upwind** adalah **prototipe riset akademik**, **bukan sistem peringatan dini operasional** dan **bukan alat pembuktian kausal maupun hukum** terhadap peristiwa kebakaran hutan dan lahan (karhutla).

---

## 1. Kewajiban Verifikasi Manusia

- Seluruh keluaran deteksi asap otomatis maupun semi-otomatis pada repositori ini memiliki **kesalahan signifikan**: pada evaluasi eksternal `dataset_g2_v3` ([`docs/laporan/2026-12-15_hasil-eksternal-g2.md`](laporan/2026-12-15_hasil-eksternal-g2.md)), model U-Net dari nol, baseline Otsu B01, maupun model rekan *zero-shot* semuanya mencatat rata-rata IoU **`≤ 0,12`** serta tingkat positif palsu **`20–30%`** pada adegan awan tanpa asap (`26,23%`–`29,81%` pada [`docs/laporan/2026-12-12_dataset-g2-v3.md`](laporan/2026-12-12_dataset-g2-v3.md), dan `37,22%` area pada uji satu-kali kondisi berawan).
- Setiap deteksi di dasbor **wajib diverifikasi secara visual oleh operator atau peneliti manusia** terhadap citra satelit asli dan informasi lapangan yang sah sebelum dirujuk dalam analisis atau koordinasi lapangan.

---

## 2. Bukan Sistem Peringatan Operasional

- Tidak ada jaminan ketersediaan berkelanjutan (*SLA*), kelengkapan adegan siang/malam (kanal tampak B01–B03 tidak tersedia pada malam hari), maupun deteksi asap tipis di bawah tutupan awan tebal atau di permukaan gambut.
- Skrip satu-kali [`pipeline/jalankan_terkini.py`](../pipeline/jalankan_terkini.py) tidak mengaktifkan penjadwal otomatis (*cron*) di repositori ini dan secara eksplisit menggunakan topeng sementara **Otsu B01 yang belum tervalidasi**. Jangan gunakan antarmuka `?mode=model`, `?mode=hulu`, `?mode=hulu&sumber=terkini`, maupun `?mode=mock` untuk keputusan evakuasi, keselamatan jiwa, atau alokasi sumber daya darurat.

---

## 3. Peringkat Titik Panas Hulu Asap Bukan Atribusi Kausal

- Modul [`pipeline/smoke_to_source.py`](../pipeline/smoke_to_source.py) memeringkat **kandidat geometris** berdasarkan posisi relatif terhadap satu titik ekstrem `tepi_hulu` topeng (`peringkat_hotspot_hulu`, bukan sentroid dan bukan gugus piksel topeng terdekat), vektor angin permukaan `10 m` (**Open-Meteo**), dan daya pancar api (**NASA FIRMS FRP**).
- **Peringatan sebaran topeng (`jarak sentroid–tepi hulu > d_maks`):** Apabila topeng memuat banyak gumpalan terpisah atau positif palsu awan sehingga jarak geodesik antara `sentroid_asap` dan `tepi_hulu` melebihi `d_maks`, titik ekstrem `tepi_hulu` tidak mewakili satu gumpalan asap dan hasil peringkat menjadi tidak bermakna. Dasbor menampilkan peringatan kuning otomatis pada mode terkini maupun studi kasus G2 menggunakan ambang `d_maks` dari JSON (kedua adegan studi kasus [`docs/laporan/2026-12-18_sebaran-topeng.md`](laporan/2026-12-18_sebaran-topeng.md) tercatat melampaui `d_maks`: `143 km > 120 km` dan `122 km > 56 km`).
- Analisis sensitivitas ([`docs/laporan/2026-12-16_sensitivitas-hulu.md`](laporan/2026-12-16_sensitivitas-hulu.md)) membuktikan daftar kandidat sangat rentan runtuh ke `0` atau berganti peringkat apabila jendela waktu, bukaan sudut, atau asumsi kecepatan angin diubah.
- **Belum ada evaluasi kebenaran dasar (*ground truth* parut bakar / inspeksi lapangan)** pada peringkat hulu ini. Oleh karena itu, kemunculan suatu titik panas pada peringkat atas **tidak boleh ditafsirkan sebagai bukti penyebab kebakaran, kelalaian pihak tertentu, atau bukti pelanggaran hukum/konsesi**.

---

## 4. Keterbatasan Geografis dan Data Anotasi

- Seluruh metrik segmentasi dan studi kasus hulu saat ini berasal dari **sampel kecil di Kalimantan Tengah** (`3` adegan Gelombang 1 dan `3` adegan aktif Gelombang 2 `dataset_g2_v3`). Adegan `riau_2019-08-12` dikecualikan sehingga **validasi untuk wilayah Riau maupun provinsi lain belum ada**.
- Data contoh mode `?mode=mock` bertanda `is_mock: true` dan spanduk `FR-W10`; data tersebut bersifat sintetis dan tidak boleh dikutip sebagai observasi empiris.

---

## 5. Ketentuan Atribusi Pihak Ketiga dan Privasi

Penggunaan ulang kode maupun keluaran proyek ini wajib mematuhi ketentuan atribusi sumber data eksternal ([`THIRD_PARTY_NOTICES.md`](../THIRD_PARTY_NOTICES.md) & [`DATA_NOTICE.md`](../DATA_NOTICE.md)):

- **Himawari-8/9 AHI:** Data dihasilkan oleh JMA dan diakses via NOAA AWS Open Data (`https://registry.opendata.aws/noaa-himawari/`); citra olahan/resampel **tidak boleh disebut data asli JMA**.
- **NASA LANCE FIRMS:** Sertakan pengakuan resmi *NASA LANCE FIRMS / ESDIS* (`https://earthdata.nasa.gov/firms`); ketahui bahwa `VIIRS_SNPP_NRT` telah dihentikan per `2026-11-02 13:00 UTC` sehingga data terkini memakai `VIIRS_NOAA20_NRT` dan `VIIRS_NOAA21_NRT`.
- **Open-Meteo:** Berlisensi **CC BY 4.0** dengan atribusi `Weather data by Open-Meteo.com`.
- **SmokeViz:** Berlisensi **CC BY 4.0** ([`docs/IZIN_SMOKEVIZ.md`](IZIN_SMOKEVIZ.md)) dengan atribusi penuh dan sitasi makalah **Koki et al. (*Advances in Neural Information Processing Systems 38 (NeurIPS 2025)*, hlm. 46368-46401, DOI: <https://doi.org/10.52202/085713-1383>)**; repositori ini tidak mendistribusikan data mentah SmokeViz.
- **Privasi & Rahasia:** Versi ini **tidak mengumpulkan data pribadi relawan atau warga**. Kunci API (`FIRMS_MAP_KEY`) harus disediakan pengguna lewat variabel lingkungan lokal dan dilarang keras dimasukkan ke komit Git atau log publik.

---

## 6. Kontak & Pelaporan Kekeliruan

Apabila Anda menemukan kekeliruan angka, masalah teknis, pelanggaran atribusi, atau risiko penyalahgunaan keluaran proyek ini, silakan ajukan laporan melalui templat resmi repositori:
- Laporan bug atau kesalahan data: [`.github/ISSUE_TEMPLATE/bug.md`](../.github/ISSUE_TEMPLATE/bug.md)
- Usulan perbaikan fitur/evaluasi: [`.github/ISSUE_TEMPLATE/fitur.md`](../.github/ISSUE_TEMPLATE/fitur.md)
- Panduan kontribusi & etika: [`CONTRIBUTING.md`](../CONTRIBUTING.md)
