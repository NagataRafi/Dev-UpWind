# Tafsir Terkunci Pra-Uji atas Protokol PRIMER Kerawanan Api v2 (K2c)

- **Versi Tafsir:** `2.0.0-tafsir.1`
- **Status:** `TERKUNCI_PRA_UJI` (ditetapkan `2026-12-28`, SEBELUM pengujian tunggal terkunci `2026`)
- **Berkas Konfigurasi Kanonik:** `config/kerawanan_protokol_v2_tafsir_k2b.json`
- **SHA-256 `config/kerawanan_protokol_v2_tafsir_k2b.json`:** `17ffe1166f432e2b07fa4b67018a7744878fa44a9bf22040daa15b2f3fbea3d8`
- **Rujukan Protokol PRIMER (TIDAK DIUBAH):**
  - `config/kerawanan_protokol_v2_primer.json` — SHA-256 `13855eb3cc0799c159200fd3d10c7904d3abde7614241c87df09fb591f60a66f`
  - `docs/protokol_kerawanan_v2_primer.md` — SHA-256 `607e9cb2ea6789a5a3b0f66ee3059abbeeca478af661789a8e649f046c46fcfa`
  - Gerbang uji tunggal: `IZINKAN_EVAL_UJI_SATU_KALI = false`

Dokumen ini mengunci tafsir konservatif atas rincian implementasi yang belum dirinci eksplisit di Protokol PRIMER v2.0.0 TERKUNCI serta mencatat hasil resmi pemilihan 1 varian per pulau dari tahap pengembangan K2b (`2019–2025`, rolling-origin `2023–2025`), **SEBELUM** data dan metrik uji terkunci `2026-01-01..2026-11-30` diakses atau dihitung. Hash SHA-256 berkas JSON dan dokumen ini dikunci pada tes unit `eval/test_kerawanan_k2b.py::test_hash_tafsir_k2b_tidak_berubah` dan dicetak di `Changelog.md` (`v0.168`).

---

## 1. Rincian Tafsir Implementasi yang Dikunci

1. **Regularisasi L2 & Horizon Pelatihan (`V2`, `V3`, `V4`):**
   - Nilai `lambda` L2 dikunci pada **`0,01`** (pra-komitmen tunggal tanpa penyetelan pasca-hasil), dioptimasi dengan regresi logistik biner L-BFGS-B berkendala non-negatif (`w_i >= 0`) lalu diproyeksikan ke simplex (`sum w_i = 1`).
   - Pelatihan bobot dilakukan pada horizon **`h=0`** dari jendela latih tiap lipatan, lalu diterapkan seragam pada **`h=0, 1, 2, 3`**.
   - *(Alternatif yang tidak dipakai: CV temporal internal untuk `lambda` atau pelatihan gabungan `h=0..3`.)*

2. **Normalisasi Anomali Bulanan `V4`:**
   - Empat fitur cuaca (`defisit_hujan`, `cdd`, `kekeringan_tanah`, `suhu_maks`) dinormalisasi `p01–p99` per **`(pulau, bulan)`** dari jendela latih.
   - Fitur **`riwayat_hotspot`** tetap dinormalisasi `p01–p99` per **`pulau`** (menghindari pembagi nol `p01 == p99 == 0` pada bulan basah).
   - *(Alternatif yang tidak dipakai: normalisasi kelima fitur per `(pulau, bulan)`.)*

3. **Ambang Kelas `p50/p80` untuk `V3` dan `V4`:**
   - Ambang kelas `sedang_min = p50` dan `tinggi_min = p80` dihitung **per pulau** dari skor jendela latih tiap lipatan, konsisten dengan `V1` dan `V2`.
   - *(Alternatif yang tidak dipakai: ambang terpisah per musim untuk `V3` atau per bulan untuk `V4`.)*

4. **Kelayakan Monotonisitas Kelas:**
   - Monotonisitas ketat frekuensi kejadian (`freq_tinggi > freq_sedang > freq_rendah`) disyaratkan terpenuhi pada **tiap horizon `h=0, 1, 2, 3` secara terpisah**.
   - Pada evaluasi pengembangan K2b, seluruh varian `V0..V4` lolos syarat ini pada semua horizon di ketiga pulau.
   - *(Alternatif yang tidak dipakai: monotonisitas hanya pada gabungan `h=0..3`.)*

---

## 2. Varian Terpilih per Pulau & Hasil Seleksi K2b (`2023–2025`)

Sumber artefak pengembangan: `/home/tarica/upwind_data/kerawanan/k2b_evaluasi/hasil_evaluasi_k2b_pengembangan.json` (SHA-256 `939fdfecd89cb694efd6de6c3cedc1b514aff77ec3c2a9cdbb261307027353e9`).

- **Pasangan varian terkunci untuk uji tunggal 2026 (bersama pembanding wajib `V0`):**
  - **Sumatra:** **`V4`**
  - **Kalimantan:** **`V2`**
  - **Papua:** **`V0`**

### Ringkasan Angka Seleksi (`mean_h0_h3` PR-AUC & ROC-AUC Agregat Wilayah-Bulan Berbobot-Positif)

| Pulau | Terpilih | `V0` PR / ROC | `V1` PR / ROC | `V2` PR / ROC | `V3` PR / ROC | `V4` PR / ROC | `B1` PR / ROC | `B2` PR / ROC | `B3_pers7` PR / ROC | Keputusan Parsimoni (`ΔPR > 0,002` & `CI95_lo > 0`) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| **Sumatra** | **`V4`** | 0,076505 / 0,794022 | 0,073987 / 0,792081 | 0,077235 / 0,798597 | 0,076392 / 0,798186 | **0,078704 / 0,797352** | 0,066871 / 0,745392 | 0,088704 / 0,773981 | 0,085151 / 0,742581 | `V4 vs V0`: `Δ=+0,002199`, `CI95=[+0,000320; +0,003083]` → **PILIH `V4`** (`V1/V2/V3` seri/kalah terhadap `V0`). |
| **Kalimantan** | **`V2`** | 0,104471 / 0,798732 | 0,102271 / 0,794743 | **0,115355 / 0,812066** | 0,113814 / 0,812116 | 0,117832 / 0,813853 | 0,098180 / 0,775641 | 0,129982 / 0,791431 | 0,135061 / 0,774446 | `V2 vs V0`: `Δ=+0,010884`, `CI95=[+0,008246; +0,013973]` → **PILIH `V2`** (`V3` kalah; `V4 vs V2` `Δ=+0,002477` namun `CI95_lo=-0,000910 <= 0` → seri, pertahankan `V2`). |
| **Papua** | **`V0`** | **0,148258 / 0,879414** | 0,146990 / 0,891952 | 0,152541 / 0,922002 | 0,152491 / 0,921329 | 0,143240 / 0,921888 | 0,082274 / 0,903342 | 0,139644 / 0,893761 | 0,104894 / 0,828712 | `V1/V4` kalah; `V2 vs V0` `Δ=+0,004283` (`CI95=[-0,002645; +0,016969]`) dan `V3 vs V0` `Δ=+0,004233` (`CI95=[-0,002513; +0,016731]`) seri → **PERTAHANKAN `V0`**. |

---

## 3. Catatan Jujur Risiko Kegagalan Kriteria (1) PRIMER pada Papua

- Pada evaluasi pengembangan `2023–2025`, varian terpilih Papua (**`V0`**) menghasilkan `ROC-AUC` rata-rata `h0..h3` sebesar **`0,879414`**, lebih rendah daripada baseline **`B1`** sebesar **`0,903342`** (`ΔROC-AUC = -0,023928`; pada `h0` sebesar `-0,0266 [-0,0473; -0,0156]`), meskipun `PR-AUC` `V0` (`0,148258`) jauh melampaui `B1` (`0,082274`, `ΔPR = +0,065984 [+0,0328; +0,0795]`).
- Karena **kriteria keberhasilan (1) PRIMER** mensyaratkan mengalahkan `B1` pada **PR-AUC dan ROC-AUC** (`CI 95%` bawah `> 0`), Papua dengan `V0` **berpotensi gagal memenuhi kriteria (1) pada uji tunggal terkunci 2026**.
- **Komitmen integritas protokol:** Aturan seleksi dan kriteria keberhasilan PRIMER v2.0.0 TERKUNCI **TIDAK DIUBAH** setelah melihat hasil pengembangan. Evaluasi uji utama 2026 untuk Papua tetap memakai **`V0`**; angka `V2`/`V3` Papua (yang pada pengembangan mencapai `ROC-AUC ~0,9220 > B1`) hanya boleh dicatat sebagai **pembanding eksploratif** terpisah dan tidak boleh menggantikan hasil uji utama.
