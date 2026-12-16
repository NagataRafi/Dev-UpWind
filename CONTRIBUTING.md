# Panduan Kontribusi (`CONTRIBUTING.md`)

Terima kasih atas minat Anda untuk berkontribusi pada proyek **Upwind**. Dokumen ini menjelaskan alur kontribusi, aturan keras repositori, dan konvensi yang berlaku.

---

## 1. Melaporkan Bug atau Mengusulkan Fitur

- Gunakan templat *issue* yang tersedia di `.github/ISSUE_TEMPLATE/`:
  - **Laporan Bug:** `.github/ISSUE_TEMPLATE/bug.md`
  - **Usulan Fitur:** `.github/ISSUE_TEMPLATE/fitur.md`
- Sertakan langkah reproduksi, pesan galat lengkap (tanpa kunci API atau path pribadi), serta lingkungan Python/Node bila relevan.

---

## 2. Alur Kerja *Fork* & *Pull Request*

1. *Fork* repositori ini ke akun GitHub Anda.
2. Buat cabang baru dari `main` dengan nama yang jelas (bebas, misalnya `fitur/nama-fitur` atau `perbaikan/nama-masalah`).
3. Terapkan perubahan pada cabang Anda dan jalankan seluruh rangkaian tes sebelum melakukan *push*.
4. Ajukan *Pull Request* (PR) ke cabang `main` menggunakan templat `.github/PULL_REQUEST_TEMPLATE.md`.

### Format Pesan *Commit*
Gunakan gaya ringkas bergaya *Conventional Commits* yang dipakai di repositori ini, misalnya:
- `feat(pipeline): ...`
- `fix(eval): ...`
- `docs: ...`
- `test(pilot): ...`

---

## 3. Pengujian Wajib

Sebelum mengajukan PR, pastikan seluruh tes Python lulus tanpa penurunan dari cabang `main`:

```bash
python -m pytest eval/ pilot/ tools/ -q
```

---

## 4. Aturan Keras (Wajib Dipatuhi)

1. **DILARANG meng-commit data atau bobot model:** Jangan menyertakan dataset SmokeViz, berkas `.npz`, `.npy`, `.shp`, `.dbf`, `.shx`, `.prj`, `.qgz`, `.pt`, `.pth`, `.ckpt`, citra satelit mentah, atau folder `data/`.
2. **DILARANG meng-commit rahasia atau path pribadi:** Jangan menyertakan kunci API (`FIRMS_MAP_KEY`, token, kata sandi), berkas `.env`, atau path mesin lokal (`C:\Users\...`, `D:\...`).
3. **DILARANG meng-commit data SmokeViz ke repositori:** Dataset SmokeViz dirilis di bawah lisensi CC BY 4.0 ([`docs/IZIN_SMOKEVIZ.md`](docs/IZIN_SMOKEVIZ.md)), namun kebijakan proyek tetap melarang penyimpanan dataset mentah maupun paket olahan di repositori Git agar ukuran repositori tetap ringan. Untuk redistribusi eksternal, patuhi syarat atribusi CC BY 4.0 dan sitasi wajib SmokeViz.

---

## 5. Konvensi Kode dan Dokumentasi (dari `Agents.md`)

- **Pemisahan lapisan:** `web/` tidak menghitung segmentasi; `pilot/`/`eval/` tidak mengambil data eksternal langsung; `pipeline/` tidak merender antarmuka.
- **Data tiruan (`is_mock`):** Setiap data simulasi untuk antarmuka wajib membawa penanda `is_mock` dan peringatan bahwa hasilnya bukan jaminan operasional.
- **Kejujuran klaim & hasil:** Jangan menyembunyikan hasil negatif atau mengarang angka/sumber. Gunakan label `[Literatur]`, `[Asumsi]`, atau `[Usulan desain]` pada dokumen teknis bila relevan, dan tulis `belum diverifikasi` untuk sumber yang belum dibuka langsung.
- **Bahasa:** Dokumentasi dan antarmuka utama berbahasa Indonesia (istilah teknis Inggris diperbolehkan bila tidak ada padanan yang jelas).
- **Changelog:** Pembaruan berkas `Changelog.md` dilakukan oleh **pemelihara saat merge** (kontributor eksternal tidak wajib mengedit `Changelog.md`).

---

## 6. Lisensi Kontribusi

Dengan mengirimkan *Pull Request* ke repositori ini, Anda setuju bahwa kontribusi kode dan dokumentasi Anda dilisensikan di bawah **[MIT License](LICENSE)** yang berlaku pada repositori ini.
