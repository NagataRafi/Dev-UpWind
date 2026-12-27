# Indeks Protokol Kerawanan Api v2 (Dipisah: PRIMER Terkunci & SEKUNDER Draf)

> **STATUS: PRIMER `TERKUNCI` (`2.0.0`, dikunci `2026-12-27`, `IZINKAN_EVAL_UJI_SATU_KALI = false`) · SEKUNDER `DRAF_BELUM_TERKUNCI` (`2.0.0-draft.5`, boleh diamendemen berhash sampai `2027-01-01`).**

Protokol Kerawanan Api v2 (Sumatra, Kalimantan, Papua; kisi analisis `0,10°`) dipisah menjadi **dua berkas independen dengan hash SHA-256 masing-masing**:

1. **Bagian PRIMER (`TERKUNCI` — TIDAK BOLEH DIUBAH):**
   - Versi & tanggal kunci: **`2.0.0`** (`2026-12-27`, persetujuan eksplisit pengguna `"protokol disetujui, kunci"`)
   - Gerbang uji tunggal: **`IZINKAN_EVAL_UJI_SATU_KALI = false`**
   - Konfigurasi: `config/kerawanan_protokol_v2_primer.json`
   - **SHA-256 FINAL TERKUNCI (`.json`):** `13855eb3cc0799c159200fd3d10c7904d3abde7614241c87df09fb591f60a66f`
   - Dokumen: `docs/protokol_kerawanan_v2_primer.md`
   - **SHA-256 FINAL TERKUNCI (`.md`):** `607e9cb2ea6789a5a3b0f66ee3059abbeeca478af661789a8e649f046c46fcfa`
   - Cakupan: periode `2019–2025` & uji tunggal `2026-01-01..2026-11-30`, aturan waktu uji `VIIRS_NOAA20_SP` (batas waktu `2027-03-31`, larangan NRT dini), penahapan unduhan K2 (`2018-12-01..2025-12-31` saja; seluruh `2026` menunggu SP lengkap s.d. `2026-11-30` tanpa folder `uji_2026_tersegel`), kisi analisis `0,10°` (`11.484` sel darat), sumber curah hujan CDS `reanalysis-era5-single-levels` `0,25°` (`(d)T01:00Z..(d+1)T00:00Z × 1000`, pemetaan deterministik tanpa interpolasi, resolusi efektif hujan `0,25°`) + suhu & kelembapan tanah CDS `reanalysis-era5-land` `0,10°`, catatan kegagalan gerbang saniti K1e (`r = 0,7265 < 0,80`), skala fisik komponen (`°`/`km`), varian `V0..V4`, aturan pemilihan 1 varian/pulau, baseline `B1`/`B2`/`B3_pers7`, kriteria numerik per pulau, dan bootstrap.
2. **Bagian SEKUNDER (`DRAF_BELUM_TERKUNCI` — boleh diamendemen berhash sampai `2027-01-01`):**
   - Versi draf: **`2.0.0-draft.5`** (Amendemen `A-SEC-002`)
   - Konfigurasi: `config/kerawanan_protokol_v2_sekunder.json`
   - SHA-256 draf (`.json`): `1f5653f82ed1846aacaae6b3f568ae786d17d5c1cdb9ae3c6c5bdbe7c70ebeec`
   - Dokumen: `docs/protokol_kerawanan_v2_sekunder.md`
   - SHA-256 draf (`.md`): `2c11ee884f3e946fc825acd47cd6ca6c4be1eba46a6ab33f841a1211e520a2c5`
   - Cakupan: verifikasi sumber IFS historis (`ECMWF Open Data 0,1°` sejak `2026-10-20` + `vsw L1` di `-sfc`, `Open-Meteo Historical Forecast` sejak `2017-01-01`), rancangan koreksi kuantil IFS terhadap ERA5 `0,25°` (hujan) dan ERA5-Land `0,10°` (suhu & kelembapan tanah) pada `60` sel induk `0,25°` unik/pulau, rencana rantai operasional harian, dan rencana uji prospektif `2027`.

Manifes indeks JSON: `config/kerawanan_protokol_v2.json`.
