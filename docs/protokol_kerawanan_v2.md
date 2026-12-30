# Indeks Protokol Kerawanan Api v2 (Dipisah: PRIMER Terkunci & SEKUNDER Terkunci)

> **STATUS: PRIMER `TERKUNCI` (`2.0.0`, dikunci `2026-12-27`, `IZINKAN_EVAL_UJI_SATU_KALI = false`) · SEKUNDER `TERKUNCI` (`2.0.0`, dibekukan `2026-12-29` via `"sekunder dibekukan"`).**

Protokol Kerawanan Api v2 (Sumatra, Kalimantan, Papua; kisi analisis `0,10°`) dipisah menjadi **dua berkas independen dengan hash SHA-256 masing-masing**:

1. **Bagian PRIMER (`TERKUNCI` — TIDAK BOLEH DIUBAH):**
   - Versi & tanggal kunci: **`2.0.0`** (`2026-12-27`, persetujuan eksplisit pengguna `"protokol disetujui, kunci"`)
   - Gerbang uji tunggal: **`IZINKAN_EVAL_UJI_SATU_KALI = false`**
   - Konfigurasi: `config/kerawanan_protokol_v2_primer.json`
   - **SHA-256 FINAL TERKUNCI (`.json`):** `13855eb3cc0799c159200fd3d10c7904d3abde7614241c87df09fb591f60a66f`
   - Dokumen: `docs/protokol_kerawanan_v2_primer.md`
   - **SHA-256 FINAL TERKUNCI (`.md`):** `607e9cb2ea6789a5a3b0f66ee3059abbeeca478af661789a8e649f046c46fcfa`
   - Cakupan: periode `2019–2025` & uji tunggal `2026-01-01..2026-11-30`, aturan waktu uji `VIIRS_NOAA20_SP` (batas waktu `2027-03-31`, larangan NRT dini), penahapan unduhan K2 (`2018-12-01..2025-12-31` saja; seluruh `2026` menunggu SP lengkap s.d. `2026-11-30` tanpa folder `uji_2026_tersegel`), kisi analisis `0,10°` (`11.484` sel darat), sumber curah hujan CDS `reanalysis-era5-single-levels` `0,25°` (`(d)T01:00Z..(d+1)T00:00Z × 1000`, pemetaan deterministik tanpa interpolasi, resolusi efektif hujan `0,25°`) + suhu & kelembapan tanah CDS `reanalysis-era5-land` `0,10°`, catatan kegagalan gerbang saniti K1e (`r = 0,7265 < 0,80`), skala fisik komponen (`°`/`km`), varian `V0..V4`, aturan pemilihan 1 varian/pulau, baseline `B1`/`B2`/`B3_pers7`, kriteria numerik per pulau, dan bootstrap.
2. **Bagian SEKUNDER (`TERKUNCI` / DIBEKUKAN — TIDAK BOLEH DIUBAH):**
   - Versi & tanggal beku: **`2.0.0`** (`2026-12-29`, persetujuan eksplisit pengguna `"sekunder dibekukan"`, dari draf terakhir `2.0.0-draft.10` / Amendemen `A-SEC-007`)
   - Konfigurasi: `config/kerawanan_protokol_v2_sekunder.json`
   - **SHA-256 FINAL TERKUNCI (`.json`):** `2cdbd7038e46d4c57eff2dc419ae9b2f6c304ffea8ade9f97c68a9d07e0701ec`
   - Dokumen: `docs/protokol_kerawanan_v2_sekunder.md`
   - **SHA-256 FINAL TERKUNCI (`.md`):** `1adac31bd9b6d3544ec9f9fa5e2a5bd241ee94247371a2f3cd19233e90d84c4c`
   - Cakupan: verifikasi retensi & sumber IFS (`data.ecmwf.int` rolling ~12 run; `s3://ecmwf-forecasts` + CloudFront resmi masih menyimpan `0p1 -sfc` sejak `2026-10-20 06z` / `00z` pertama `2026-10-21`; `Open-Meteo Historical Forecast` sejak `2017-01-01`), rancangan koreksi kuantil IFS + kelayakan Uji Kesetaraan Tahap 2 (`2026-10-21..2026-12-26`), arsip prospektif potongan MENTAH 3 kotak pulau (`A-SEC-003`), aturan pengambilan terlambat *catch-up* maks 10 hari & deploy terpin `/home/tarica/upwind_kerawanan` (`A-SEC-004`), hasil K3b `A-SEC-005` (pembekuan parameter operasional `2019–2025`, kalibrasi kuantil 41 simpul LOYO `10/15` lulus & `5/15` tidak dikalibrasi, hasil Uji Kesetaraan Tahap 2 `23/23` hari wajib `mx2t3`), implementasi skoring harian K3c `A-SEC-006` & `A-SEC-007` (pencegahan celah palsu `22:10 WIB`, `flock`, verifikasi manifes sebelum baca; hash/versi skrip & perbaikan bug teknis dicatat terpisah di log *append-only* `docs/CATATAN_KODE_KERAWANAN_PROSPEKTIF.md`), serta aturan formal evaluasi prospektif `2027` (**telah dibekukan untuk seluruh `2027-01-01..2027-12-31`**).

Manifes indeks JSON: `config/kerawanan_protokol_v2.json`.
