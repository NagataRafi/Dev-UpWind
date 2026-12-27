# Indeks Protokol Kerawanan Api v2 (Dipisah: PRIMER & SEKUNDER)

> **STATUS: HANYA DRAF (`DRAF_BELUM_TERKUNCI`, `2.0.0-draft.4`) — BELUM TERKUNCI.**

Mulai tahap **K1c**, protokol Kerawanan Api v2 (Sumatra, Kalimantan, Papua; grid `0,10°`) dipisah menjadi **dua berkas independen dengan hash SHA-256 masing-masing** agar bagian ilmiah inti (PRIMER) dapat dibekukan ketat sementara rincian operasional/kalibrasi prospektif (SEKUNDER) tetap boleh diamendemen berhash sampai `2027-01-01`:

1. **Bagian PRIMER (tidak boleh diubah setelah `TERKUNCI`):**
   - Dokumen: `docs/protokol_kerawanan_v2_primer.md`
   - Konfigurasi: `config/kerawanan_protokol_v2_primer.json`
   - SHA-256 draf konfigurasi (belum final): `447dc1615efd758afbd2f92123e9af20751e9503076ab3b73077c01a18d382eb`
   - Cakupan: periode `2019–2025` & uji tunggal `2026-01-01..2026-11-30`, aturan waktu uji `VIIRS_NOAA20_SP` (batas waktu `2027-03-31`, larangan NRT dini), resolusi `0,10°` & sel/pulau (`11.484`), variabel resmi CDS ERA5-Land & penurunan harian UTC, skala fisik komponen (`°`/`km`), varian `V0..V4`, aturan pemilihan 1 varian/pulau, baseline `B1`/`B2`/`B3_pers7`, kriteria numerik per pulau, dan bootstrap.
2. **Bagian SEKUNDER (boleh diamendemen berhash sampai `2027-01-01`):**
   - Dokumen: `docs/protokol_kerawanan_v2_sekunder.md`
   - Konfigurasi: `config/kerawanan_protokol_v2_sekunder.json`
   - SHA-256 draf konfigurasi (belum final): `3fc167411d55f4fd7341fcad7b96d8aea47e44e652796f7742607d1bff819f2e` (Amendemen `A-SEC-001`)
   - Cakupan: verifikasi sumber IFS historis (`ECMWF Open Data 0,1°` sejak `2026-10-20` + `vsw L1` di `-sfc`, `Open-Meteo Historical Forecast` sejak `2017-01-01`), rancangan koreksi kuantil IFS vs ERA5-Land realistis, rencana rantai operasional harian, dan rencana uji prospektif `2027`.

Manifes indeks JSON: `config/kerawanan_protokol_v2.json`.
