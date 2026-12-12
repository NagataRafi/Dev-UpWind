## Deskripsi Perubahan
Jelaskan perubahan yang dilakukan secara ringkas dan alasan di baliknya.

## Dampak terhadap Metrik / Evaluasi (jika ada)
- Tidak ada dampak ke metrik / Sebutkan perubahan angka evaluasi beserta seed dan skenario:

## Daftar Periksa Wajib
- [ ] `python -m pytest eval/ pilot/ tools/ -q` lulus seluruhnya tanpa penurunan dari `main`.
- [ ] Tidak ada data terlarang (SmokeViz, `.npz`, `.shp`, `.qgz`, `.pt`/`.pth`, data mentah) yang ikut ter-commit.
- [ ] Tidak ada kunci API, token, `.env`, atau path pribadi (`C:\Users\...`, `D:\...`).
- [ ] Perubahan tetap menjaga pemisahan lapisan (`pipeline/`, `pilot/`/`eval/`, `web/`).
