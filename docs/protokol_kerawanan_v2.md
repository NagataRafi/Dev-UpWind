# Indeks Protokol Kerawanan Api v2 (Dipisah: PRIMER & SEKUNDER)

> **STATUS: HANYA DRAF (`DRAF_BELUM_TERKUNCI`, PRIMER `2.0.0-draft.4` / SEKUNDER `2.0.0-draft.5`) — BELUM TERKUNCI.**

Mulai tahap **K1c**, protokol Kerawanan Api v2 (Sumatra, Kalimantan, Papua; kisi analisis `0,10°`) dipisah menjadi **dua berkas independen dengan hash SHA-256 masing-masing** agar bagian ilmiah inti (PRIMER) dapat dibekukan ketat sementara rincian operasional/kalibrasi prospektif (SEKUNDER) tetap boleh diamendemen berhash sampai `2027-01-01`:

1. **Bagian PRIMER (tidak boleh diubah setelah `TERKUNCI`):**
   - Versi draf: **`2.0.0-draft.4`** (Opsi Cadangan K1e diterapkan — belum dikunci)
   - Dokumen: `docs/protokol_kerawanan_v2_primer.md`
   - Konfigurasi: `config/kerawanan_protokol_v2_primer.json`
   - SHA-256 draf konfigurasi (belum final): `6d58eb67af6716d61018e456d5388564d05f912107b26a63d0dafe3549a30ec6`
   - Cakupan: periode `2019–2025` & uji tunggal `2026-01-01..2026-11-30`, aturan waktu uji `VIIRS_NOAA20_SP` (batas waktu `2027-03-31`, larangan NRT dini), kisi analisis `0,10°` (`11.484` sel darat), sumber curah hujan CDS `reanalysis-era5-single-levels` `0,25°` (`(d)T01:00Z..(d+1)T00:00Z × 1000`, pemetaan deterministik tanpa interpolasi, resolusi efektif hujan `0,25°`) + suhu & kelembapan tanah CDS `reanalysis-era5-land` `0,10°`, catatan kegagalan gerbang saniti K1e (`r = 0,7265 < 0,80`), rencana unduhan/disk/throttle FIRMS, skala fisik komponen (`°`/`km`), varian `V0..V4`, aturan pemilihan 1 varian/pulau, baseline `B1`/`B2`/`B3_pers7`, kriteria numerik per pulau, dan bootstrap.
2. **Bagian SEKUNDER (boleh diamendemen berhash sampai `2027-01-01`):**
   - Versi draf: **`2.0.0-draft.5`** (Amendemen `A-SEC-002`)
   - Dokumen: `docs/protokol_kerawanan_v2_sekunder.md`
   - Konfigurasi: `config/kerawanan_protokol_v2_sekunder.json`
   - SHA-256 draf konfigurasi (belum final): `1f5653f82ed1846aacaae6b3f568ae786d17d5c1cdb9ae3c6c5bdbe7c70ebeec`
   - Cakupan: verifikasi sumber IFS historis (`ECMWF Open Data 0,1°` sejak `2026-10-20` + `vsw L1` di `-sfc`, `Open-Meteo Historical Forecast` sejak `2017-01-01`), rancangan koreksi kuantil IFS terhadap ERA5 `0,25°` (hujan) dan ERA5-Land `0,10°` (suhu & kelembapan tanah) pada `60` sel induk `0,25°` unik/pulau, rencana rantai operasional harian, dan rencana uji prospektif `2027`.

Manifes indeks JSON: `config/kerawanan_protokol_v2.json`.
