# Evaluasi Skenario C2: Zero-Shot Model U-Net EfficientNet-B4 Rekan pada 18 Patch Kalimantan Tengah (2026-12-11)

Laporan ini mencatat hasil evaluasi *zero-shot* (tanpa pelatihan ulang dan tanpa penyetelan ambang/varian pada data uji) model U-Net 4-kelas milik rekan (dilatih di dataset SmokeViz) terhadap 18 *patch* berlabel Kalimantan Tengah (`dataset_p3a_label_v1` & `dataset_p3a_fisik_v3`). Seluruh angka diukur langsung melalui `eval/evaluasi_c2.py`. **[Terukur]**

---

## 1. Konfigurasi Model, Checkpoint, & Praproses

- **Arsitektur & Pustaka:** `smp.Unet(encoder_name="efficientnet-b4", encoder_weights=None, in_channels=3, classes=4, activation=None)` menggunakan `segmentation_models_pytorch` versi `0.6.0`.
- **Pemuatan Bobot:** Dimuat dengan `torch.load(..., map_location="cpu", weights_only=True)` dan `model.load_state_dict(..., strict=True)` (`missing_keys=[]`, `unexpected_keys=[]`, `epoch=5`, `best_val_loss=1.6528`).
- **Praproses Masukan:** Komposit 3 kanal `R=B03, G=B02, B=B01` pada skala `[0, 1]` (`max_ref=0.75, gamma=1.2`), tanpa *mean/std* tambahan, ukuran *patch* `256x256` tanpa *resize*. Pemetaan kanal ini berstatus **[Asumsi]** karena konfirmasi normalisasi/urutan kanal dari rekan belum diterima.
- **Varian Inferensi (ditetapkan di muka, tanpa pemilihan pemenang di data uji):**
  - **Varian Utama (`argmax`):** `argmax` atas logit 4 kelas; kelas `1, 2, 3` (`Light, Medium, Heavy`) digabung menjadi asap (`1`), kelas `0` (`Background`) menjadi bukan asap (`0`).
  - **Varian Sekunder (`P(1)+P(2)+P(3) > 0.5`):** Probabilitas gabungan kelas `1–3` via *softmax* dengan ambang tetap `0.5` pada mozaik `460x640`.

---

## 2. Histogram Kelas Prediksi (`0–3`) per Adegan

Jumlah piksel prediksi `argmax` di seluruh 6 *patch* (`393.216` piksel per adegan) menunjukkan bahwa model **tidak** runtuh ke `Background`, melainkan cenderung **memprediksi asap secara berlebihan** (*over-prediction*) pada citra Himawari:

| Adegan | `0: Background` | `1: Light` | `2: Medium` | `3: Heavy` | Total Asap (`1–3`) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `asap_2019-09-05` | `2.376` (`0,60%`) | `49.555` (`12,60%`) | `211.680` (`53,83%`) | `129.605` (`32,96%`) | **`99,40%`** |
| `asap_2019-09-14` | `97.838` (`24,88%`) | `87.460` (`22,24%`) | `95.876` (`24,38%`) | `112.042` (`28,49%`) | **`75,12%`** |
| `terkini_2026-10-23` | `27.328` (`6,95%`) | `48.828` (`12,42%`) | `63.061` (`16,04%`) | `253.999` (`64,60%`) | **`93,05%`** |

---

## 3. Hasil Kuantitatif C2 (Skenario i & ii)

### Tabel 3.1 — Metrik Lengkap Varian Utama (`argmax`) & Sekunder (`P(1..3) > 0.5`)

| Adegan Uji | Varian | IoU (i) | Dice (i) | Presisi (i) | Recall (i) | IoU (ii) | Dice (ii) | Presisi (ii) | Recall (ii) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `asap_2019-09-05` | **Utama (`argmax`)** | `0.0286` | `0.0556` | `0.0286` | `1.0000` | `0.0303` | `0.0588` | `0.0303` | `1.0000` |
| | Sekunder (`prob > 0.5`) | `0.0286` | `0.0556` | `0.0286` | `1.0000` | `0.0303` | `0.0588` | `0.0303` | `1.0000` |
| `asap_2019-09-14` | **Utama (`argmax`)** | `0.2814` | `0.4392` | `0.2814` | `1.0000` | `0.4054` | `0.5769` | `0.4054` | `1.0000` |
| | Sekunder (`prob > 0.5`) | `0.2726` | `0.4284` | `0.2726` | `1.0000` | `0.3887` | `0.5598` | `0.3887` | `1.0000` |
| `terkini_2026-10-23` | **Utama (`argmax`)** | `0.2528` | `0.4036` | `0.2540` | `0.9823` | `0.2914` | `0.4513` | `0.2929` | `0.9823` |
| | Sekunder (`prob > 0.5`) | `0.2494` | `0.3993` | `0.2500` | `0.9908` | `0.2870` | `0.4459` | `0.2877` | `0.9908` |
| **Rata-rata (3 adegan)** | **Utama (`argmax`)** | **`0.1876`** | **`0.2995`** | **`0.1880`** | **`0.9941`** | **`0.2424`** | **`0.3623`** | **`0.2429`** | **`0.9941`** |
| | Sekunder (`prob > 0.5`) | `0.1835` | `0.2944` | `0.1837` | `0.9969` | `0.2353` | `0.3548` | `0.2356` | `0.9969` |

*(Catatan: ketiga adegan memiliki piksel positif konsensus; apabila terdapat adegan negatif tanpa asap pada evaluasi mendatang, IoU tak terdefinisi dan hanya piksel positif palsu yang dilaporkan.)*

### Tabel 3.2 — Perbandingan Berdampingan dengan Otsu & Skenario A/B/C Pilot

Angka Otsu dan Skenario A/B/C diambil dari `docs/laporan/2026-11-22_ringkasan-fase1-1b.md` (Otsu `(i)` dipasangkan dengan IoU `(i)`, dan Otsu `(ii)` dengan IoU `(ii)`):

| Adegan Uji | C2 Utama (`argmax`) (i) / (ii) | Skenario C ResNet18 (i) / (ii) | Skenario A Scratch (i) / (ii) | Skenario B Fine-tune (i) / (ii) | Otsu B01 (i) / (ii) | Otsu B03 (i) / (ii) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `asap_2019-09-05` (Fold 0) | `0.0286` / `0.0303` | `0.0261` / `0.0279` | `0.0348` / `0.0378` | `0.0510` / `0.0576` | **`0.0770` / `0.0821`** | `0.0498` / `0.0504` |
| `asap_2019-09-14` (Fold 1) | `0.2814` / `0.4054` | `0.3066` / `0.4119` | `0.0916` / `0.1276` | **`0.5885` / `0.8055`** | `0.4802` / `0.6438` | `0.3842` / `0.4972` |
| `terkini_2026-10-23` (Fold 2) | `0.2528` / `0.2914` | `0.2628` / `0.3048` | `0.2845` / `0.3337` | `0.2406` / `0.2756` | `0.4082` / `0.5000` | **`0.4718` / `0.5447`** |

Pada ketiga adegan Kalteng, **Skenario C2 *zero-shot* berada di bawah baseline deterministik Otsu (B01/B03)** baik pada skenario `(i)` maupun `(ii)`, dengan pola kesalahan dominan berupa *false positive* masif (`Recall >= 0.982`, `Presisi <= 0.405`).

---

## 4. Keterbatasan & Konteks Wajib

1. **Pergeseran domain (*cross-domain shift*):** Model rekan dilatih pada dataset SmokeViz (GOES-16/17 ABI Amerika Utara, 4 kelas) dan diuji *zero-shot* pada citra Himawari-8/9 AHI Indonesia tanpa rekalibrasi BatchNorm maupun *fine-tuning*. Sebagai konteks pembanding, pada uji internal SmokeViz tahun 2023 yang dilaporkan rekan, model ini mencapai IoU *foreground* `25,16` (`[Belum Diverifikasi]` di repositori ini, dikutip sebagai konteks).
2. **Pemetaan kanal & normalisasi `[Asumsi]`:** Komposit `R=B03, G=B02, B=B01` (`max_ref=0.75, gamma=1.2`) diasumsikan setara dengan skala `[0, 1]` masukan rekan; spesifikasi normalisasi dan urutan kanal asli rekan belum dikonfirmasi.
3. **Pergeseran georeferensi lama:** Evaluasi memakai `dataset_p3a_label_v1` dan `dataset_p3a_fisik_v3` yang memiliki pergeseran georeferensi lama (~10 km di Kalteng) — keterbatasan yang sama persis dengan Skenario A/B/C pilot dan sengaja tidak diubah pada tugas ini agar perbandingan adil.
4. **Ukuran sampel kecil:** Evaluasi hanya mencakup 3 adegan (18 *patch*), sehingga tidak ada klaim signifikansi statistik.
