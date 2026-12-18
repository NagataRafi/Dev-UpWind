# Audit Aset Statis, Titik Ujung Dasbor, dan Penelusuran Rute Awal

Tanggal audit: `2026-12-18`  
Cabang: `laptop1/dasbor-ringkas`  
Berkas kode yang diaudit: [`web/src/api.ts`](../../web/src/api.ts), [`web/src/App.tsx`](../../web/src/App.tsx), [`web/src/components/ModelGallery.tsx`](../../web/src/components/ModelGallery.tsx), [`web/vite.config.ts`](../../web/vite.config.ts), dan [`web/public/`](../../web/public/).

---

## 1. Daftar Aset & Titik Ujung Statis per Mode

| Mode Dasbor | Endpoint / Berkas Diminta | Sumber / Generator | Ada di Git (`git ls-files`)? | Jumlah & Ukuran (Terukur) | Tersedia Otomatis di `web/dist/` (`npm run build`)? |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Hulu Terkini** (`?mode=hulu&sumber=terkini`) | `/hulu/terkini_riau.json`, `/hulu/terkini_kalteng.json`, `/hulu/terkini.json` | Hasil `python -m pipeline.jalankan_terkini` | **Tidak** (di-`.gitignore`) | Contoh lokal `terkini.json`: `1` berkas, `4.494` B (`web/public/hulu/terkini.json`) | Ya hanya jika berkas ada di `web/public/hulu/` saat `vite build`, atau ditulis langsung ke `web/dist/hulu/` |
| **Hulu Studi Kasus G2** (`?mode=hulu`) | `/hulu/studi_kasus_g2.json` | Hasil `eval/studi_kasus_hulu.py` (`dataset_g2_v3`) | **Ya** (`web/public/hulu/studi_kasus_g2.json`) | `1` berkas, `43.057` B | **Ya** (`web/dist/hulu/studi_kasus_g2.json`) |
| **Hasil Model** (`?mode=model`) | `/hasil-model/index.json`, `/hasil-model/bundles/*.json` (`18` berkas), `/hasil-model/overlays/*/*.png` (`72` PNG), `/hasil-model/galeri/index_galeri.json`, `/hasil-model/galeri/{adegan,patch}/*.png` (`66` PNG) | Hasil `pipeline/inferensi_hasil_dasbor.py` + `pipeline/galeri_hasil_dasbor.py` di `D:/upwind_data/dasbor_hasil` (luar Git) | **Tidak** (`0` berkas di Git) | `158` berkas, `5.577.311` B (`index.json` `22.104` B; `18` bundel `56.207` B; `72` overlay `2.119.247` B; `67` berkas galeri `3.379.753` B termasuk `index_galeri.json` `10.826` B) | **Tidak** (`web/vite.config.ts` hanya melayani `/hasil-model` saat `vite dev` dari `UPWIND_HASIL_DIR` / `D:/upwind_data/dasbor_hasil`; server produksi tanpa *mount* mengembalikan `index.html` atau `404`) |
| **Rancangan Operasional / Mock** (`?mode=mock`) | `/data/status.json`, `/data/{riau,kalteng}/index.json` (`2` berkas), `/data/{riau,kalteng}/*.json` (`16` bingkai), `/data/overlays/{riau,kalteng}/*/*.png` (`48` PNG) | Hasil `mock/generate_mock_data.py` | **Ya** (`data/`, `67` aset web; ditambah `data/coast_ne10m.geojson` `10.110.735` B khusus skrip Python) | `67` aset web (`19` JSON `105.668` B termasuk `status.json` `372` B; `48` PNG `381.482` B; total aset web `487.150` B) | **Tidak** (`web/vite.config.ts` hanya melayani `/data` dari `../data` saat `vite dev`; server statis yang hanya menyajikan `web/dist/` tanpa *mount* `/data` mengembalikan `index.html` atau `404`) |

---

## 2. Mengapa Alamat `/` Membuka Mode `model` di Server dengan `/hulu/terkini*.json` (`v1.0.1`)

Penelusuran pada [`web/src/App.tsx`](../../web/src/App.tsx) dan [`web/src/api.ts`](../../web/src/api.ts) versi `v1.0.1` (`7fbc42c`) menunjukkan jalur kondisi berikut:

1. **Nilai awal state di `App.tsx`:** `useState<DashboardMode>('model')`.
2. **Pemanggilan `resolveInitialRoute` pada `/` tanpa `?mode=` dan tanpa `?wilayah=`:**
   - `App.tsx` memanggil `resolveInitialRoute(window.location.search, () => probeTerkiniDataset(undefined))` karena `paramWilayah` adalah `null`.
   - `probeTerkiniDataset(undefined)` memanggil `fetchHuluTerkiniDatasetForRegion(undefined)`. Karena `regionId` adalah `undefined`, blok `if (regionId)` **dilewati seluruhnya**, sehingga **`/hulu/terkini_riau.json` dan `/hulu/terkini_kalteng.json` tidak pernah diperiksa**.
   - Hanya `/hulu/terkini.json` yang diperiksa via `_fetchHuluJsonIfValid('/hulu/terkini.json')`.
3. **Jalur gagal diam-diam di `_fetchHuluJsonIfValid`:**
   - Apabila `/hulu/terkini.json` tidak ada (hanya ada per-wilayah `terkini_riau.json` / `terkini_kalteng.json`), **atau** `Content-Type` server bukan persis substring `application/json` huruf kecil (`!ct.includes('application/json')`), **atau** struktur gagal `isValidTerkiniDataset`, `_fetchHuluJsonIfValid` menelan pengecualian dan mengembalikan `null`.
4. **Jatuh ke `mode: 'model'` tanpa memeriksa ketersediaan:**
   - Begitu `probeFn()` mengembalikan `null`, baris akhir `resolveInitialRoute` langsung mengembalikan `{ mode: 'model', huluSource: 'g2', preloadedTerkini: null }` tanpa memeriksa `/hulu/terkini_kalteng.json`, `/hulu/terkini_riau.json`, ataupun apakah `/hasil-model/index.json` tersedia di instalasi tersebut. Pada server statis yang hanya menyajikan `web/dist/`, `/hasil-model/index.json` justru mengembalikan HTML SPA `index.html` (`Unexpected token '<'`).

## 3. Perbaikan pada `v1.0.2`

- `probeTerkiniDataset` kini memeriksa `/hulu/terkini_<wilayah>.json` (bila `?wilayah=` diberikan) maupun `/hulu/terkini.json`, `/hulu/terkini_kalteng.json`, dan `/hulu/terkini_riau.json` saat tanpa `?wilayah=`, menolak HTML SPA (`content-type: text/html` atau badan diawali `<`) tanpa mensyaratkan persis header huruf kecil, serta memilih `region_id` dari berkas yang valid.
- Saat startup, `probeModeAvailability()` memeriksa sekali ketersediaan indeks keempat mode; tab yang datanya absen dinonaktifkan di header dengan tooltip `"Data tidak tersedia pada instalasi ini"` dan tidak pernah dipilih sebagai rute awal.
- Urutan rute awal tanpa `?mode=` dikunci menjadi: **Terkini valid (wilayah tersedia)** → **Hulu Studi Kasus G2** (`/hulu/studi_kasus_g2.json`) → **Model** (`/hasil-model/index.json`) → **Mock** (`/data/status.json`).
