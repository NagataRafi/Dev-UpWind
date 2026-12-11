# Ringkasan Pemantauan API Upwind (2026-12-08)

| API | Panggilan (Pass/Total) | Sukses (%) | Latensi Median / p95 (ms) | Tempo Terukur Min / Med / Maks (menit) | Kelambatan Med / p95 (menit) | Klaim Tempo Resmi |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| `firms_noaa20` | 96/96 | 100.0% | 1273.0 / 2142.4 | 660.0 / 709.5 / 759.0 | 382.6 / 749.9 | NRT lintas satelit polar (beberapa kali/hari) |
| `himawari_s3` | 281/282 | 99.7% | 2268.9 / 5027.6 | 10.0 / 10.0 / 20.0 | 15.8 / 20.2 | Full Disk 10 menit (jeda 02:40 UTC) |
| `open_meteo` | 94/96 | 97.9% | 1022.2 / 2064.8 | 15.0 / 15.0 / 30.0 | 12.0 / 13.0 | Model global 6 jam (360 menit); regional 1-3 jam |
