# Rencana Kerja dan Peta Jalan Proyek Upwind (ROADMAP)

> [!IMPORTANT]
> **Status dan Otoritas Dokumen:**
> Dokumen ini disusun berdasarkan sintesis otoritatif dari `docs/KONTEKS_DAN_LANGKAH.md` (v2, 30 Okt 2026), `PRD.md` (v0.1), `ARSITEKTUR.md`, dan riwayat nyata `Changelog.md`.
> Seluruh stempel komit telah diverifikasi langsung terhadap riwayat git repositori kanonik `Dev-UpWind`.
> Kolom "Tenggat" sengaja dibiarkan kosong untuk diisi langsung oleh pemilik proyek (jangan diisi perkiraan tanggal). Estimasi beban kerja diberi label **[Asumsi]** dengan dasar pertimbangan teknis.

---

## 1. Tujuan Akhir dan Batasan Klaim Ilmiah

Tujuan akhir proyek Upwind adalah membangun sistem pemantauan asap karhutla dan penentuan peringkat titik panas hulu asap (*smoke-to-source*) berbasis citra satelit geostasioner Himawari untuk wilayah Kalimantan Tengah dan Riau, yang disajikan secara jujur melalui aplikasi dasbor responsif bagi relawan dan satgas.

### Batasan Klaim yang Diizinkan pada Laporan Akhir

Setiap klaim yang dimasukkan ke dalam laporan akhir wajib didukung oleh bukti empiris yang terukur:

| No | Pernyataan Klaim | Status Bukti Saat Ini | Bukti Empiris Wajib Sebelum Diklaim | Label Klaim |
| :-: | :--- | :---: | :--- | :---: |
| 1 | Segmentasi asap multi-bingkai ($t_0, t_{-10}, t_{-30}, t_{-40}$) mengungguli model satu-bingkai ($t_0$) dan baseline aturan ambang. | **BELUM DIUJI**: pilot Colab (PR #21–#26) hanya melatih model RGB satu-bingkai pada 3 kejadian Kalteng, tidak membandingkan multi-bingkai | Evaluasi multi-seed (min. 3 seed) pada skema *leave-one-event-out* yang menunjukkan peningkatan metrik IoU dan F1 rata-rata yang signifikan secara statistik. | **[Usulan desain]** |
| 2 | Model mampu membedakan asap tipis dari awan rendah/kumulus hangat pada siang hari. | **TIDAK DIDUKUNG DATA** *(FM-1 baru lolos secara visual oleh pemilik, belum diuji kuantitatif)* | Laju positif palsu awan (*false positive area rate*) terukur pada hari kontrol berawan tanpa asap (misal 15 Jan 2019 dan 15 Okt 2019). | **[Usulan desain]** |
| 3 | Perankingan titik panas hulu asap menempatkan titik api sumber sebenarnya pada peringkat teratas lebih baik daripada titik terdekat atau acak. | **TIDAK DIDUKUNG DATA** *(Modul P4 belum dibuat)* | Evaluasi retrospektif terukur terhadap data parut luka bakar (*burn scars* Sentinel-2/Landsat) dengan metrik *hit rate* / MRR (*Mean Reciprocal Rank*). | **[Usulan desain]** |
| 4 | Dasbor Upwind dapat digunakan oleh relawan di lapangan (ponsel) dan komando satgas (desktop) dengan latensi dapat diterima. | **SEBAGIAN TERBUKTI** *(Dasbor mock lolos audit UI Playwright, tetapi belum diuji dengan backend data riil)* | Pengujian antarmuka dengan relawan nyata (wawancara kebutuhan PRD Bagian 10) dan pengukuran latensi inferensi end-to-end $< 24$ jam. | **[Asumsi]** |
| 5 | Dataset SmokeViz (GOES ABI Amerika Utara) dapat membantu bobot awal (*pre-trained weights*) model Upwind. | **TIDAK DIDUKUNG DATA** *(Audit membuktikan SmokeViz hanya RGB 3-kanal statis, bukan 15-kanal termal/multi-bingkai)* | Eksperimen transfer domain komparatif pada domain RGB Himawari yang membuktikan konvergensi lebih cepat atau IoU lebih tinggi. | **[Asumsi]** |

---

## 2. Tabel Fase Kerja Terpadu (P0–P6)

| Fase | Tujuan | Keluaran Utama & Path | Prasyarat | Pemilik | Gerbang | Kriteria Selesai Terukur | Risiko Utama | Estimasi Usaha [Asumsi] | Tenggat | Status & Verifikasi Commit |
| :--- | :--- | :--- | :--- | :---: | :---: | :--- | :--- | :---: | :---: | :---: |
| **P0. Fondasi** | Menetapkan kontrak data, arsitektur 3 lapis, dan pemilihan stack teknologi. | `ARSITEKTUR.md`, `Tujuan.md`, `Agents.md`, `PRD.md`, `Changelog.md` | Arahan dosen (22 Okt) | Arsitek / Pemilik | - | Berkas pendukung ada di akar; kontrak data SmokeFrame disetujui. | Perubahan kontrak di tengah jalan. | Selesai (1 hari) | | **SELESAI**<br>`2170172` (22 Okt) |
| **P1. Dasbor Data Tiruan** | Dasbor web penuh membaca generator data tiruan responsif mobile/desktop. | `web/src/`, `mock/`, tangkapan layar di `docs/tangkapan/` | P0 selesai | Web (Laptop-2) | - | 17 kebutuhan FR-W lulus uji penerimaan dengan spanduk `is_mock: true` aktif. | Ketergantungan UI berlebih sebelum data riil siap. | Selesai (2 hari) | | **SELESAI**<br>`84aa0b9`, `04bd5fc` (23 Okt) |
| **P2. Pipeline Data Asli & Uji Kelayakan** | Mengunduh 8 adegan pilot Himawari, komposit warna, topeng awan dingin B13, uji FM-1. | `pipeline/pipeline_h9.py`, `pipeline/unduh_pilot_8_adegan.py`, `docs/adegan/` (16 komposit) | P0 selesai | Data dan citra (Laptop-1) | - | 135 berkas (4,19 GB) terunduh utuh; penilaian visual FM-1 oleh pemilik $\ge 7/10$ (realisasi: 8/10). | Asap gambut tidak tampak pada citra satelit optik siang hari. | Selesai (2 hari) | | **SELESAI**<br>`f18e34c` (24 Okt) |
| **P2-Audit. Audit SmokeViz & Pembersihan** | Mengaudit dataset eksternal SmokeViz di `D:\smokeviz_sampel` dan membersihkan berkas tanpa pasangan. | `docs/laporan/2026-10-30_audit-smokeviz.md`, `D:\smokeviz_manifest\tanpa_pasangan_2026-10-30.txt` | Sampel di disk | QA & Data (Laptop-1) | - | 7.839 pasangan cocok tersisa (15.678 berkas, 17,23 GiB); 5.832 berkas tanpa pasangan dihapus aman. | SmokeViz hanya RGB statis 3-kanal tanpa georeferensi. | Selesai (1 hari) | | **SELESAI**<br>`0666673`, `6bd4c0a` (30 Okt) |
| **Tahap 0. Keamanan & Sinkronisasi** | Mengamankan .env, rotasi kunci FIRMS, memastikan 1 repo kanonik (Dev-UpWind), modul metrik. | `.env.example`, `.gitignore`, `eval/metrik.py`, `eval/test_metrik.py` | Insiden commit .env | Pemilik, Laptop-1, Laptop-2 | **G0** | `.env` tidak terlacak di git; kunci FIRMS baru aktif di lokal; modul metrik lulus uji numpy. | Kebocoran kunci publik; desinkronisasi dua laptop. | 1 hari kerja tim | | **BERJALAN**<br>`laptop2/amankan-env` (`8141eb5`), `laptop2/metrik` (`e4fee37`) |
| **P3a. Perbaikan Dataset Fisik** | Membuat ulang dataset potongan 256x256 dalam satuan fisik (reflektansi kalibrasi + suhu K), resolusi sumber, LOEO. | `D:\upwind_data\dataset_p3a_fisik\`, `pipeline/pembuat_dataset_fisik.py`, `eval/test_split_integrity.py` | G0 dibuka, P2 selesai | Laptop-1 | **G1** | Satuan fisik tanpa peregangan lokal; uji LOEO lulus; 2 kolom Riau terverifikasi; uji dataset lolos. | Ruang disk D: tidak mencukupi; galat kalibrasi HSD. | [Asumsi] 1–2 hari kerja intensif | | **BERJALAN** *(Tahap 1 B1-B2)* |
| **P3b. Penyediaan Label Kebenaran** | Verifikasi Worldview oleh pemilik, penyusunan paket QGIS, uji kesepakatan anotasi 2 orang. | `docs/anotasi/`, GeoJSON poligon asap, topeng `ragu`, `docs/kandidat_hari_asap.md` terisi | G1 lolos | Pemilik + Tim penganotasi | **G2** | Min. 3 adegan pilot teranotasi; kesepakatan antar-penganotasi IoU terukur (target protokol $> 0,70$). | Ambiguitas batas asap tipis vs awan; waktu anotasi manusia lama. | [Asumsi] 3–5 hari kerja tim | | **BELUM** |
| **P3c. Pemodelan & Evaluasi Segmentasi** | Baseline ambang (B1), Random Forest (B2), U-Net satu-bingkai, U-Net multi-bingkai 15-kanal, 3 seed. | `model/`, `eval/hasil_evaluasi.json`, bobot model `.pt` / `.safetensors` | G2 lolos, G3 dibuka pemilik | Laptop-2 (atau Colab jika disetujui) | **G3, G4** | Evaluasi multi-seed per-kejadian terlaporkan lengkap; metrik hari tanpa asap ditangani jujur (IoU=None). | GPU lokal VRAM 6–8 GB OOM; performa multi-bingkai kalah dari baseline. | [Asumsi] 4–7 hari komputasi & eksperimen | | **BELUM** |
| **P4. Smoke-to-Source** | Mengembangkan penentuan peringkat titik panas hulu asap memakai vektor gerak asap dan angin. | `pipeline/smoke_to_source.py`, `eval/eval_hulu_asap.py` | Kontrak data 3.2, output P3 | Laptop-2 | - | Tabel perbandingan skor terhadap pembanding acak dan titik terdekat; evaluasi retrospektif parut api. | Ketiadaan angin near-real-time terpercaya; lintasan VIIRS siang terlambat dari t0. | [Asumsi] 3–4 hari kerja | | **BELUM** |
| **P5. Integrasi Dasbor & Data Nyata** | Menghubungkan pipeline data asli Himawari dan inferensi model ke dasbor React melalui API (termasuk mode hasil model ?mode=model dan galeri anotasi/prediksi). | `api/`, `data_real/`, `D:\upwind_data\dasbor_hasil\`, pembaruan `web/src/` | P3c, P4, P1 | Web (Laptop-2) & Pipeline (Laptop-1) | - | Dasbor menampilkan data riil tanpa spanduk data tiruan saat `is_mock: false`; mode eksplorasi model historis berfungsi dengan verifikasi gerbang IoU, galeri 18 patch, dan spanduk disclaimer permanen. | Keterlambatan unduhan citra Himawari; latensi inferensi melebihi 24 jam. | [Asumsi] 3–4 hari kerja | | **SEBAGIAN SELESAI**<br>Mode model & galeri (24 Nov 2026) |
| **P6. Uji Lapangan & Laporan Akhir** | Pengujian bersama relawan lapangan, revisi PRD, penulisan laporan akhir komprehensif, demo lokal. | `docs/laporan/laporan_akhir.md`, transkrip wawancara relawan, slide presentasi | P5 selesai | Seluruh Tim & Pemilik | **G5** | Uji relawan terdokumentasi; laporan akhir mematuhi batasan klaim jujur; demo lokal berjalan lancar. | Relawan tidak memiliki waktu; penolakan klaim oleh penguji karena data terbatas. | [Asumsi] 4–5 hari kerja | | **BELUM** |

---

## 3. Diagram Ketergantungan Antar-Fase dan Gerbang

```mermaid
flowchart TD
    subgraph Selesai ["Fase Selesai"]
        P0["P0: Fondasi & Kontrak Data"] --> P1["P1: Dasbor Web Mock"]
        P0 --> P2["P2: Pipeline Data Pilot Himawari"]
        P2 --> P2Audit["P2-Audit: Audit & Bersih SmokeViz"]
    end

    subgraph TahapKeamanan ["Tahap 0: Keamanan & Sinkronisasi"]
        G0{"Gerbang G0\nRotasi FIRMS & Amankan .env"}
    end

    subgraph FaseP3 ["Fase P3: Dataset & Model"]
        P3a["P3a: Perbaikan Dataset Satuan Fisik\n(15-Kanal, LOEO, Grid 1 km)"]
        G1{"Gerbang G1\nDataset Lulus Uji & Reviu<br><b>status: BELUM</b>\n(p3a-fisik jangkar H9, reviu 2026-10-31)"}
        P3b["P3b: Anotasi Label QGIS\n(Verifikasi Worldview & IoU 2 Orang)"]
        G2{"Gerbang G2\nKesepakatan Label Terukur"}
        G3{"Gerbang G3\nIzin Latih Pemilik (Lokal/Colab)"}
        P3c["P3c: Pelatihan Model Segmentasi\n(Baseline, U-Net 1-Frame, Multi-Frame)"]
        G4{"Gerbang G4\nLaporan Metrik Multi-Seed Per-Kejadian"}
    end

    subgraph Hilir ["Fase Hilir: Hulu Asap & Integrasi"]
        P4["P4: Smoke-to-Source\n(Pemeringkat Titik Panas Hulu)"]
        P5["P5: Integrasi Dasbor Data Riil\n(API, Latensi < 24 Jam)"]
        G5{"Gerbang G5\nReviu Independen"}
        P6["P6: Uji Relawan & Laporan Akhir"]
    end

    P2Audit --> G0
    P2 --> G0
    G0 --> P3a
    P3a --> G1
    G1 --> P3b
    P3b --> G2
    G2 --> G3
    G3 --> P3c
    P3c --> G4
    G4 --> P4
    G4 --> P5
    P1 -.-> P5
    P4 --> P5
    P5 --> G5
    G5 --> P6
```

---

## 4. Tiga Jalur Kerja Paralel (Pembagian Peran Mandiri)

Untuk mempercepat penyelesaian proyek tanpa tumpang-tindih (*zero-collision*), alur kerja dibagi tegas menjadi 3 jalur paralel:

```mermaid
flowchart LR
    subgraph JalurPengguna ["Jalur Pemilik (Nagata)"]
        U1["0.1 Rotasi Kunci FIRMS"] --> U2["0.2 Gabungkan PR amankan-env"]
        U2 --> U3["2.1 Verifikasi Visual Worldview (kandidat_hari_asap.md)"]
        U3 --> U4["2.3 Anotasi 3 Adegan QGIS bersama Rekan"]
        U4 --> U5["G3: Keputusan Lingkungan Latih (Lokal vs Colab)"]
        U5 --> U6["Wawancara Teman Relawan (PRD Bag. 10)"]
    end

    subgraph JalurLaptop1 ["Jalur Laptop-1 (Data & Pipeline)"]
        L1_1["Audit & Bersih SmokeViz (Selesai)"] --> L1_2["B1: Regenerasi Dataset P3a Fisik (LOEO, Reflektansi, TB)"]
        L1_2 --> L1_3["B2: Analisis Segmen S05/S06 H8 vs H9"]
        L1_3 --> L1_4["B6: Audit Lingkungan & requirements.txt"]
        L1_4 --> L1_5["B4: Penyiapan Paket Anotasi QGIS (PNG + PGW + PRJ)"]
        L1_5 --> L1_6["B5 & B7: Revisi Dokumen & Rekonstruksi SmokeViz"]
        L1_6 --> L1_7["Pipeline Ingest Harian Operasional (P5)"]
    end

    subgraph JalurLaptop2 ["Jalur Laptop-2 (Model & Evaluasi)"]
        L2_1["0.5 Modul Metrik eval/metrik.py (Selesai Uji)"] --> L2_2["Reviu Worktree Cabang Laptop-1 (G1)"]
        L2_2 --> L2_3["B1: Baseline Ambang Aturan & B2: Random Forest"]
        L2_3 --> L2_4["P3c: U-Net Spatio-Temporal 15-Kanal (Pasca-G3)"]
        L2_4 --> L2_5["P4: Smoke-to-Source Algoritma Hulu Asap"]
        L2_5 --> L2_6["P5: Adaptasi Backend API ke Dasbor Web"]
    end
```

---

## 5. Matriks Risiko Utama dan Rencana Mitigasi

| No | Risiko Teridentifikasi | Tingkat Risiko | Dampak ke Proyek | Rencana Mitigasi Konkret |
| :-: | :--- | :---: | :--- | :--- |
| 1 | **Hanya 4 hari asap pada adegan pilot (5, 12, 14 Sep 2019, 23 Okt 2026).** | **TINGGI** | Jumlah sampel terlalu sedikit untuk melatih jaringan dalam (*deep learning*) tanpa *overfitting*. | **Mitigasi:** Dilarang membuat klaim performa akhir dari data pilot. Wajib menambah hari kandidat dari `docs/kandidat_hari_asap.md` (target 15–20 hari teranotasi) setelah Gerbang G1 lolos. **[Usulan desain]** |
| 2 | **Label SmokeViz kasar & domain geografis berbeda.** | **SEDANG** | SmokeViz berasal dari benua Amerika (GOES ABI), normalisasi per potongan, label analis kasar (sampel Medium memuat $\sim 90\%$ asap). | **Mitigasi:** Tidak memakai SmokeViz untuk evaluasi performa Indonesia. SmokeViz hanya dipertimbangkan sebagai pra-latih visual komposit RGB (maksimum 3 kanal) untuk menguji alur pipeline (*G3-pra*). **[Usulan desain]** |
| 3 | **Disparitas sensor Himawari-8 vs Himawari-9 & resolusi B03.** | **SEDANG** | H8 menyediakan B03 di R05, R10, R20; H9 hanya R05. Konteks historis memakai R20 di-upsample bilinear, t0 memakai R10/R05. Risiko model belajar "tajam vs buram". | **Mitigasi:** Simpan metadata resolusi sumber eksplisit per kanal per bingkai; sediakan opsi eksperimen ablasi `b03_efektif = "native" \| "r20_ekuivalen"`. |
| 4 | **Lingkungan Python 3.14.7 dan PyTorch CPU-only di Laptop-1.** | **TINGGI** | Pelatihan model konvolusi besar (U-Net) pada CPU laptop lokal akan memakan waktu hari/minggu dan tidak layak komputasi. | **Mitigasi:** Laptop-1 difokuskan khusus pada penyiapan data (*preprocessing/pipeline*). Pelatihan model dialihkan ke Laptop-2 (bila GPU CUDA tersedia) atau Google Colab GPU (Gerbang G3). |
| 5 | **Kausalitas data operasional vs keterlambatan overpass VIIRS.** | **SEDANG** | Lintasan siang S-NPP Kalteng (06:29 UTC) terjadi *setelah* bingkai 03:00 UTC. Penggunaan data masa depan merusak integritas operasional. | **Mitigasi:** Mode operasional waktu riil $t$ hanya memakai titik panas dengan $t_{\text{acq}} \le t$. Penggunaan lintasan sesudahnya hanya diizinkan untuk analisis retrospektif dan wajib diberi tanda `is_hindcast = true`. |

---

## 6. Daftar Fitur dan Pekerjaan yang Ditunda (*Deferred List*)

Sesuai kesepakatan ruang lingkup pada `Tujuan.md` (Bagian 5) dan `docs/KONTEKS_DAN_LANGKAH.md`:

1. **Prediksi Arah Penyebaran Api (Fire Spread Forecasting):** Membutuhkan model fisik bahan bakar gambut 3D yang berada di luar kapasitas waktu dan komputasi proyek.
2. **Laporan Partisipatif Warga (Crowdsourcing / Mobile Reporting):** Dieliminasi untuk mencegah komplikasi otentikasi, validasi laporan palsu, dan kepatuhan privasi data.
3. **Segmentasi Parut Bakar Sentinel-2 secara Real-Time:** Resolusi temporal Sentinel-2 (5 hari) tidak memenuhi syarat *near-real-time*; Sentinel-2 hanya digunakan sebagai pembanding retrospektif luar jaringan (*offline validation*).
4. **Sistem Autentikasi Pengguna & Notifikasi SMS/WhatsApp/Push:** Dasbor disederhanakan tanpa gerbang login untuk akses cepat relawan di posko lapangan.
5. **Dukungan Satelit Geostasioner Global Lain (Meteosat / GOES):** Fokus penuh terbatas pada sensor AHI Himawari-8 dan Himawari-9 untuk wilayah Indonesia.

---

## 7. Catatan Perbedaan Antar-Dokumen (*Discrepancy Ledger*)

Sesuai aturan anti-halusinasi dan pelaporan transparan, berikut perbedaan yang ditemukan antara `PRD.md`, `Changelog.md`, dan `docs/KONTEKS_DAN_LANGKAH.md`:

1. **Strategi Pembagian Data Validasi (LODO vs LOEO):**
   - *PRD.md Bagian 3:* Mengusulkan *Leave-One-Day-Out* (LODO).
   - *KONTEKS Bagian 2 & 7.1.3:* Memperketat menjadi *Leave-One-Event-Out* (LOEO) karena kejadian asap berurutan (misal 12, 13, 14 September 2019) memiliki autokorelasi spasial-temporal tinggi yang menyebabkan kebocoran data (*data leakage*) jika dipisah per hari.
   - *Tindakan Otoritatif:* Mengikuti aturan **LOEO** pada implementasi P3a baru.
2. **Penyimpanan Nilai Potongan Dataset P3a:**
   - *Changelog.md (24 Okt, commit `264c250`):* Menyimpan normalisasi persentil 2 s.d. 98 per potongan citra.
   - *KONTEKS Bagian 5 (Insiden 7):* Menandai normalisasi per potongan sebagai insiden teknis karena merusak nilai fisik absolut dan membuat piksel tumpang tindih bernilai beda.
   - *Tindakan Otoritatif:* Merombak pembuat dataset ke **satuan fisik murni** (reflektansi kalibrasi + suhu Kelvin).
3. **Penyandian Label SmokeViz (Biner vs Multikelas Kumulatif):**
   - *PRD.md & Pelajari.md:* Mengasumsikan label asap biner sederhana.
   - *Audit 30 Okt (Changelog & KONTEKS Bagian 4):* Membuktikan label kebenaran SmokeViz terdiri dari 3 kanal hierarkis/kumulatif (`Heavy`, `Medium+`, `Light+`).
   - *Tindakan Otoritatif:* Mendokumentasikan struktur 3-kanal pada laporan audit dan mengusulkan penggunaan Kanal 2 sebagai padanan masker total asap.
4. **Kebijakan Titik Panas FIRMS Real-Time:**
   - *PRD.md FR-D6:* Mengasumsikan titik panas FIRMS selalu tersedia untuk bingkai $t$.
   - *KONTEKS Bagian 3 & Changelog (24 Okt, `44a9090`):* Mengoreksi bahwa overpass S-NPP siang terjadi pada 06:29 UTC, sehingga bingkai pagi/siang 03:00 UTC operasional hanya boleh memakai overpass malam sebelumnya atau titik panas AHI.
   - *Tindakan Otoritatif:* Mewajibkan pemisahan flag `is_hindcast` pada kontrak data dan backend pipeline.
