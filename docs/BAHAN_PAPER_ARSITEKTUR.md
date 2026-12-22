# Bahan Penulisan Bagian Metode & Eksperimen Paper Ilmiah: Proyek Upwind (`BAHAN_PAPER_ARSITEKTUR.md`)

Dokumen ini merupakan bahan terstruktur untuk penyusunan bagian *Methodology*, *Experimental Setup*, dan *Preliminary Results* pada paper ilmiah internasional berbahasa Inggris. Seluruh klaim diberi label: **[Terukur]** (dihitung/diukur langsung dari kode atau laporan beku repositori), **[Literatur]** (terverifikasi dengan DOI/arXiv), **[Asumsi]**, atau **[Belum Diverifikasi]**.

---

## A. Ringkasan Masalah & Batas Klaim (*Problem Statement & Scope of Claims*)

Pemantauan asap kebakaran hutan dan lahan gambut (*peatland and forest fire smoke*) di wilayah tropis Indonesia (Kalimantan Tengah dan Riau) menghadapi tantangan citra satelit geostasioner resolusi sedang: kabut asap tipis sering menyerupai awan tipis atau permukaan terang, sementara tutupan data berlabel piksel sangat terbatas.

### Klaim yang Boleh Dibuat (*Supported Claims*)
- Formulasi *pipeline* ujung-ke-ujung dari data mentah Himawari-8/9 AHI (NOAA/AWS Open Data) hingga *patch* $256 \times 256$ tergeorektifikasi CGMS/JMA (`pipeline/navigasi_ahi.py`) dengan penurunan pergeseran korelasi silang gradien B04 terhadap garis pantai dari $\Delta y = -9\text{ s.d. }-11\text{ px}$ (Kalteng) dan $\Delta x = -18\text{ px}$ (Riau) menjadi $|\Delta y| \le 1\text{ px}$ dan $\Delta x = -1\text{ s.d. }-2\text{ px}$ (atau landmark $-1, 0$ pada adegan berawan `kalteng_2019-10-18`). **[Terukur]**
- Protokol evaluasi *Leave-One-Event-Out* (LOEO) bebas kebocoran (*event grouping* jeda $\le 3$ hari), evaluasi dua skenario perlakuan piksel ragu (`255`), dan perbandingan jujur terhadap baseline deterministik Otsu serta prediktor konstan. **[Terukur]**
- Hasil studi pilot 3 adegan Kalimantan Tengah (18 *patch*) yang menunjukkan bahwa *fine-tuning* dari pralatih SmokeViz (Skenario B, 20 langkah) melampaui baseline Otsu B01 pada Fold 1 (`14-Sep`: $\text{IoU}_{(i)} = 0{,}5885 \pm 0{,}0116$ vs Otsu B01 $0{,}4802$), sementara penambahan langkah ke 100/300 memicu *overfitting* parah (turun ke $\sim 0{,}096$), dan sensitivitas tinggi model terhadap statistik *Batch Normalization* antar-sensor (E2/E3). **[Terukur]**

### Klaim yang TIDAK Boleh Dibuat (*Prohibited Claims*)
- **Dilarang mengklaim** bahwa model neural pilot mengungguli baseline Otsu secara umum: pada Fold 0 (`05-Sep`) dan Fold 2 (`23-Okt`), seluruh model pilot (Skenario A, B, C) berada **di bawah** baseline Otsu B01/B03, dan pada evaluasi eksternal `dataset_g2_v3` tidak ada metode (Skenario A, Otsu B01, maupun C2 *zero-shot*) yang menghasilkan urutan peringkat konsisten (`IoU ≤ 0,12`). **[Terukur]**
- **Dilarang mengklaim** generalisasi Gelombang 2 untuk wilayah Riau maupun keunggulan model pralatih pada `dataset_g2_v3`: label Gelombang 2 telah dikurasi dan dikunci sebagai **`v3`** (`dataset_g2_v3`, `3` adegan aktif Kalimantan Tengah dengan kesepakatan rata-rata A vs B `IoU = 0,6725` pada `2` adegan positif), namun `riau_2019-08-12` **dikecualikan** sehingga belum ada validasi wilayah Riau, serta Skenario B/C (*fine-tuning*) belum dijalankan pada `dataset_g2_v3`. **[Terukur]**
- **Dilarang mengklaim hak milik cipta atas dataset SmokeViz atau melewatkan atribusi wajib:** Dataset SmokeViz kini berlisensi resmi **Creative Commons Attribution 4.0 International (CC BY 4.0)** (`docs/IZIN_SMOKEVIZ.md`, pembaruan `2026-12-16` melalui email penulis & `README.md` `reykoki/SmokeViz`); penggunaan, modifikasi, dan distribusi ulang diizinkan sepanjang memenuhi syarat atribusi CC BY 4.0 dan sitasi resmi makalah SmokeViz (repositori Upwind tetap tidak meng-commit data mentah demi efisiensi ukuran). **[Literatur]**
- **Dilarang mengklaim** validasi lapangan (*ground truth* survei darat), pemodelan penjalaran api, maupun **atribusi kausal titik panas hulu asap**: modul inti [`pipeline/smoke_to_source.py`](../pipeline/smoke_to_source.py), studi kasus kualitatif 2 adegan G2, dan tampilan eksperimental `?mode=hulu` hanya menghasilkan peringkat kandidat heuristik tanpa kebenaran dasar sumber (`eval/eval_hulu_asap.py` belum dikerjakan). **[Terukur]**

---

## B. Representasi Masukan (*Input Representation*)

- **Sensor & Sumber Data:** Satelit geostasioner **Himawari-8** (arsip 2019) dan **Himawari-9** (operasional 2023/2026) dengan instrumen *Advanced Himawari Imager* (AHI) dari NOAA/AWS Open Data (`noaa-himawari8`, `noaa-himawari9`). **[Literatur]**
- **Grid Spasial & Pengirisan *Patch*:** Grid reguler $0{,}01^\circ$ ($\approx 1{,}11\text{ km}$ di ekuator) tanpa *zero-padding* (`pipeline/pembuat_dataset.py`). Wilayah Kalimantan Tengah (`lat` $-4{,}8^\circ$ s.d. $-0{,}2^\circ$, `lon` $109{,}8^\circ$ s.d. $116{,}2^\circ$, kisi $460 \times 640$) diiris menjadi $2 \times 3 = 6$ *patch* berukuran $256 \times 256$ (*overlap* 52 px vertikal, 64 px horizontal); wilayah Riau (`lat` $-2{,}6^\circ$ s.d. $2{,}4^\circ$, `lon` $97{,}5^\circ$ s.d. $106{,}5^\circ$, kisi $500 \times 900$) diiris menjadi $2 \times 4 = 8$ *patch* (*overlap* 12 px vertikal, 40–42 px horizontal). **[Terukur]**
- **Masukan Pilot 3 Kanal (*3-Channel RGB Composite*):** Tiga kanal optik fisik B03 (Merah, $0{,}64\ \mu\text{m}$), B02 (Hijau, $0{,}51\ \mu\text{m}$), dan B01 (Biru, $0{,}47\ \mu\text{m}$) dipetakan ke rentang $[0, 1]$ menggunakan parameter tetap (`pilot/dataset.py::render_himawari_rgb`, `max_ref = 0.75`, `gamma = 1.2`): **[Usulan desain]**

$$
\mathrm{RGB}_c = \mathrm{clip}\left(\frac{x_c}{\mathrm{max\_ref}},\ 0,\ 1\right)^{1 / \gamma}
$$

- **Rancangan Masukan 15 Kanal (*15-Channel Multi-Temporal Design*):** Setiap berkas `.npz` menyimpan tensor `(15, 256, 256)` bertipe `float32` yang menggabungkan 6 kanal pada waktu utama $t_0$ (`B01, B02, B03, B04, B07, B13`) serta masing-masing 3 kanal (`B03, B04, B13`) pada konteks temporal $t_{-10}, t_{-30}, t_{-40}$ menit (menghindari jeda kalibrasi JMA `02:40 UTC`). Pelatihan model 15 kanal belum dijalankan pada fase pilot. **[Belum Diverifikasi]**
- **Georektifikasi CGMS/JMA (`pipeline/navigasi_ahi.py`):** Setiap pusat piksel grid $0{,}01^\circ$ $(\phi, \lambda)$ dipetakan langsung ke koordinat *native* satelit $(c_0, l_0)$ menggunakan persamaan *Normalized Geostationary Projection* CGMS/JMA dengan parameter header HSD (`sub_lon`, `COFF`, `LOFF`, `CFAC`, `LFAC`, $r_{\text{eq}}$, $r_{\text{pol}}$, $R_s$): **[Literatur]**

$$
\phi_g = \arctan\!\left(\frac{r_{\text{pol}}^2}{r_{\text{eq}}^2}\tan\phi\right), \quad r_e = \frac{r_{\text{pol}}}{\sqrt{1 - e^2\cos^2\phi_g}}, \quad \Delta\lambda = \lambda - \lambda_{\text{sub}}
$$

$$
r_1 = R_s - r_e\cos\phi_g\cos\Delta\lambda, \quad r_2 = -r_e\cos\phi_g\sin\Delta\lambda, \quad r_3 = r_e\sin\phi_g
$$

$$
x_{\text{deg}} = \mathrm{deg}\!\left(\arctan2(-r_2, r_1)\right), \quad y_{\text{deg}} = \mathrm{deg}\!\left(\arcsin\frac{-r_3}{\sqrt{r_1^2+r_2^2+r_3^2}}\right)
$$

$$
c_0 = (\mathrm{COFF} - 1) + \frac{x_{\text{deg}}\cdot\mathrm{CFAC}}{2^{16}}, \qquad l_0 = (\mathrm{LOFF} - 1) + \frac{y_{\text{deg}}\cdot\mathrm{LFAC}}{2^{16}} - \mathrm{line}_0
$$

---

## C. Arsitektur Model (*Network Architecture*)

Model segmentasi menggunakan `smp.Unet` (`segmentation_models_pytorch`, lisensi MIT) dengan *encoder* `resnet18`, `encoder_weights=None` (tanpa pralatih ImageNet agar perbandingan Skenario A vs B murni mengukur transfer dari SmokeViz), dan `classes=1` (`pilot/model.py::get_unet_model`). **[Terukur]**

- **Encoder (`ResNet18`):** Terdiri dari *stem* (`conv1` $7 \times 7$ *stride* 2, `BatchNorm2d`, `ReLU`), `maxpool` ($3 \times 3$ *stride* 2), dan empat tahap residual (`layer1`–`layer4`, masing-masing 2 `BasicBlock` dengan dua konvolusi $3 \times 3$ + `BatchNorm2d` + `ReLU`).
- **Decoder & *Skip Connection*:** Lima blok *decoder* (`Decoder Block 0`–`4`) yang melakukan *upsampling* $2\times$, penggabungan (*concatenation*) fitur *skip connection* dari *encoder* pada skala bersesuaian (`256`, `128`, `64`, `64` kanal; Blok 4 tanpa *skip*), dan dua konvolusi $3 \times 3$ berturut-turut dengan kanal keluaran bertahap $256 \to 128 \to 64 \to 32 \to 16$:
  - Block 0: `(768 -> 256, 3x3)` lalu `(256 -> 256, 3x3)`
  - Block 1: `(384 -> 128, 3x3)` lalu `(128 -> 128, 3x3)`
  - Block 2: `(192 -> 64, 3x3)` lalu `(64 -> 64, 3x3)`
  - Block 3: `(128 -> 32, 3x3)` lalu `(32 -> 32, 3x3)`
  - Block 4: `(32 -> 16, 3x3)` lalu `(16 -> 16, 3x3)`
- **Segmentation Head:** Satu konvolusi `Conv2d(16, 1, kernel_size=3, padding=1)` menghasilkan peta *logit* $(1, 1, 256, 256)$.

### Tabel Ukuran Tensor per Tahap (`in_channels=3`, masukan `(1, 3, 256, 256)`) **[Terukur]**

Diukur langsung melalui `python -m pilot.cetak_tabel_unet`:

| Tahap / Blok | Operasi Utama | Ukuran Tensor Keluaran |
| :--- | :--- | :--- |
| Masukan (*Input*) | Citra RGB ternormalisasi | `(1, 3, 256, 256)` |
| Encoder Stem | `conv1 (7x7, s=2) + bn1 + relu` | `(1, 64, 128, 128)` |
| Encoder Stage 1 | `maxpool (s=2) + layer1` (2 `BasicBlock`) | `(1, 64, 64, 64)` |
| Encoder Stage 2 | `layer2` (2 `BasicBlock`, s=2) | `(1, 128, 32, 32)` |
| Encoder Stage 3 | `layer3` (2 `BasicBlock`, s=2) | `(1, 256, 16, 16)` |
| Encoder Stage 4 (*Bottleneck*) | `layer4` (2 `BasicBlock`, s=2) | `(1, 512, 8, 8)` |
| Decoder Block 0 | *Upsample* $2\times$ + *skip* Stage 3 + `2x Conv3x3` | `(1, 256, 16, 16)` |
| Decoder Block 1 | *Upsample* $2\times$ + *skip* Stage 2 + `2x Conv3x3` | `(1, 128, 32, 32)` |
| Decoder Block 2 | *Upsample* $2\times$ + *skip* Stage 1 + `2x Conv3x3` | `(1, 64, 64, 64)` |
| Decoder Block 3 | *Upsample* $2\times$ + *skip* Stem + `2x Conv3x3` | `(1, 32, 128, 128)` |
| Decoder Block 4 | *Upsample* $2\times$ (tanpa *skip*) + `2x Conv3x3` | `(1, 16, 256, 256)` |
| Segmentation Head | `Conv2d(16 -> 1, 3x3)` | `(1, 1, 256, 256)` |

### Tabel Parameter & Komputasi per *Patch* $256 \times 256$ **[Terukur]**

Komputasi MACs (*Multiply-Accumulate Operations*) diukur menggunakan *PyTorch forward hook* pada seluruh modul `nn.Conv2d` (`H_out * W_out * C_out * (C_in / groups) * k_h * k_w`), dengan konvensi `FLOPs = 2 * MACs` (operasi elemen-demi-elemen `BatchNorm2d`, `ReLU`, `MaxPool2d`, dan *upsampling* tidak disertakan dalam hitungan `Conv2d` ini):

| Konfigurasi Masukan | Parameter Encoder | Parameter Decoder | Parameter Head | Total Parameter | `Conv2d` MACs | `Conv2d` FLOPs (`2 * MACs`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **3 Kanal (Pilot RGB)** | `11.176.512` | `3.151.552` | `145` | **`14.328.209`** | `5.398.069.248` (`5,40 GMACs`) | `10.796.138.496` (`10,80 GFLOPs`) |
| **15 Kanal (Rancangan)** | `11.214.144` | `3.151.552` | `145` | **`14.365.841`** | `6.014.631.936` (`6,01 GMACs`) | `12.029.263.872` (`12,03 GFLOPs`) |

Selisih parameter 15 kanal vs 3 kanal adalah tepat `+37.632` pada `encoder.conv1.weight` (`(64, 15, 7, 7)` = `47.040` vs `(64, 3, 7, 7)` = `9.408`).

---

## D. Fungsi Kerugian & Konfigurasi Pelatihan (*Loss Function & Training Setup*)

- **Fungsi Kerugian Gabungan (`pilot/latih.py::BCEDiceLoss`):** Menggunakan `ignore_index=255`, `bce_weight=0.5`, `dice_weight=0.5`, dan `smooth=1.0`. Piksel bernilai `255` (ragu dan luar bingkai) disaring sebelum perhitungan loss pada himpunan piksel valid $V$ ($N_v = |V|$): **[Terukur]**

$$
\mathcal{L}_{\text{total}} = w_{\text{bce}} \cdot \mathcal{L}_{\text{BCE}} + (1 - w_{\text{bce}}) \cdot \mathcal{L}_{\text{Dice}}
$$

$$
\mathcal{L}_{\text{BCE}} = -\frac{1}{N_v} \sum_{i \in V} \Big[ y_i \ln \sigma(z_i) + (1 - y_i) \ln(1 - \sigma(z_i)) \Big]
$$

$$
\mathcal{L}_{\text{Dice}} = 1 - \frac{2 \sum_{i \in V} p_i y_i + s}{\sum_{i \in V} p_i + \sum_{i \in V} y_i + s}, \qquad p_i = \sigma(z_i) = \frac{1}{1 + e^{-z_i}}
$$

- **Optimizer & Hiperparameter (`pilot/latih.py`):**
  - *Optimizer*: `torch.optim.Adam` dengan `weight_decay = 0` (bawaan PyTorch), tanpa *learning rate scheduler* (`scheduler=None`). **[Terukur]**
  - *Learning rate*: `1e-3` untuk Skenario A (*from scratch*) dan pralatih SmokeViz; `1e-4` untuk *fine-tuning* Skenario B. **[Terukur]**
  - *Batch size & durasi*: `batch_size = 16`; pada 12 *patch* latih Himawari per fold, 1 epoch = 1 langkah gradien, sehingga `num_epochs = 20` setara dengan **20 langkah gradien** pada pilot (`100` dan `300` langkah pada Eksperimen E1 di `pilot/fase1b.py`). **[Terukur]**
  - *Seed*: `seeds = [0, 1, 2]` (3 seed tetap untuk pelaporan rata-rata dan simpangan baku). **[Terukur]**
  - *Augmentasi data (`pilot/dataset.py`, `augment=True`)*: Pembalikan horizontal acak ($p = 0{,}5$), pembalikan vertikal acak ($p = 0{,}5$), dan rotasi $90^\circ \times k$ acak ($k \in \{0, 1, 2, 3\}$) secara sinkron pada citra dan label. **[Terukur]**

---

## E. Protokol Evaluasi (*Evaluation Protocol*)

- **Validasi Silang *Leave-One-Event-Out* (LOEO):** 3 adegan pilot Kalimantan Tengah (`asap_2019-09-05`, `asap_2019-09-14`, `terkini_2026-10-23`, masing-masing 6 *patch* = 18 *patch* total) dipisah berdasarkan klaster kejadian dengan jeda antar-adegan $\le 3$ hari (`eval/test_split_integrity.py`) agar tidak ada kebocoran spasial maupun temporal. **[Terukur]**
- **Rekonstruksi Mozaik & Ambang:** Prediksi probabilitas dari 6 *patch* uji $256 \times 256$ digabungkan (dirata-ratakan pada area *overlap*) ke mozaik utuh $460 \times 640$ (`pilot/metrik.py::evaluasi_mosaik_dua_skenario`), lalu dibinerisasi dengan ambang probabilitas tetap `0.5`. **[Terukur]**
- **Dua Skenario Perlakuan Kelas Ragu (`255`):**
  - **Skenario (i) — Ragu dianggap bukan asap:** Piksel `255` diperlakukan sebagai kelas negatif (`0`), kecuali piksel `luar_bingkai`.
  - **Skenario (ii) — Ragu diabaikan:** Piksel `255` (baik ragu konsensus maupun `luar_bingkai`) dikeluarkan dari perhitungan metrik.
- **Metrik Evaluasi (`eval/metrik.py` & `pilot/metrik.py`):**

$$
\mathrm{IoU} = \frac{\mathrm{TP}}{\mathrm{TP} + \mathrm{FP} + \mathrm{FN}}, \qquad \mathrm{Dice} = \frac{2\,\mathrm{TP}}{2\,\mathrm{TP} + \mathrm{FP} + \mathrm{FN}}
$$

$$
\mathrm{Presisi} = \frac{\mathrm{TP}}{\mathrm{TP} + \mathrm{FP}}, \qquad \mathrm{Recall} = \frac{\mathrm{TP}}{\mathrm{TP} + \mathrm{FN}}
$$

- **Skenario & Baseline Pembanding:**
  - **Skenario A:** U-Net dilatih dari bobot acak (*from scratch*) pada Himawari.
  - **Skenario B:** U-Net dipralatih pada SmokeViz (GOES-16) lalu di-*fine-tune* pada Himawari.
  - **Skenario C:** Evaluasi *zero-shot* model pralatih SmokeViz langsung pada Himawari tanpa *fine-tune*.
  - **Baseline Deterministik & Konstan:** Ambang Otsu pada kanal biru (`Otsu B01`) dan merah (`Otsu B03`), serta prediktor konstan semua-`1` dan semua-`0`.

---

## F. Hasil Awal yang Sudah Ada (*Preliminary Pilot Results*)

Seluruh angka berikut dikutip langsung dari [2026-11-22_ringkasan-fase1-1b.md](laporan/2026-11-22_ringkasan-fase1-1b.md) dan **disajikan sebagai hasil pilot (3 adegan Kalteng, bukan kinerja final)**: **[Terukur]**

| Lipatan / Adegan Uji | Metode / Skenario | $\mathrm{IoU}_{(i)}$ (mean $\pm$ SD) | $\mathrm{IoU}_{(ii)}$ (mean $\pm$ SD) | Catatan |
| :--- | :--- | :---: | :---: | :--- |
| **Fold 0** (`asap_2019-09-05`, asap tipis 2,78%) | Skenario A (20 langkah) | `0.0348 ± 0.0107` | `0.0378 ± 0.0133` | Di bawah Otsu B01 |
| | Skenario B (20 langkah) | `0.0510 ± 0.0085` | `0.0576 ± 0.0104` | Di bawah Otsu B01 |
| | Skenario C (Zero-shot) | `0.0261 ± 0.0042` | `0.0279 ± 0.0042` | Tanpa fine-tune |
| | *Otsu B01 (Biru)* | `0.0770` | `0.0821` | **Tertinggi di Fold 0** |
| | *Otsu B03 (Merah)* | `0.0498` | `0.0504` | Baseline deterministik |
| **Fold 1** (`asap_2019-09-14`, masif 20,79%) | Skenario A (20 langkah) | `0.0916 ± 0.1572` | `0.1276 ± 0.2195` | Instabilitas bimodal |
| | **Skenario B (20 langkah)** | **`0.5885 ± 0.0116`** | **`0.8055 ± 0.0178`** | **Melampaui Otsu B01** |
| | Skenario C (Zero-shot) | `0.3066 ± 0.1620` | `0.4119 ± 0.2285` | Tanpa fine-tune |
| | *Otsu B01 (Biru)* | `0.4802` | `0.6438` | Baseline deterministik |
| | *Otsu B03 (Merah)* | `0.3842` | `0.4972` | Baseline deterministik |
| **Fold 2** (`terkini_2026-10-23`, gumpalan 23,85%) | Skenario A (20 langkah) | `0.2845 ± 0.0394` | `0.3337 ± 0.0556` | Di bawah Otsu B01 & B03 |
| | Skenario B (20 langkah) | `0.2406 ± 0.0074` | `0.2756 ± 0.0096` | Di bawah Otsu B01 & B03 |
| | Skenario C (Zero-shot) | `0.2628 ± 0.0324` | `0.3048 ± 0.0437` | Tanpa fine-tune |
| | *Otsu B01 (Biru)* | `0.4082` | `0.5000` | Baseline deterministik |
| | *Otsu B03 (Merah)* | `0.4718` | `0.5447` | **Tertinggi di Fold 2** |

- **Temuan *Overfitting* Eksperimen E1 (100 & 300 langkah di Colab T4):** Menaikkan langkah gradien dari 20 menjadi 100 dan 300 langkah pada 12 *patch* latih membuat $\mathrm{IoU}_{(i)}$ Skenario B Fold 1 **runtuh** dari `0.5885` menjadi `0.0956 ± 0.0773` (100 langkah) dan `0.0961 ± 0.0287` (300 langkah), sementara Skenario A tetap di bawah Otsu B01 pada seluruh fold. **[Terukur]**
- **Evaluasi Eksternal Gelombang 2 Terkurasi (`dataset_g2_v3`, langkah `300`, `3` *seed*, [2026-12-15_hasil-eksternal-g2.md](laporan/2026-12-15_hasil-eksternal-g2.md)):** Pada `3` adegan Kalteng (`2` positif + `1` negatif awan; `riau_2019-08-12` dikecualikan), model **Skenario A** (dilatih pada semua `18` *patch* Gelombang 1) menghasilkan rata-rata `2` adegan positif $\mathrm{IoU}_{(i)} = 0{,}0701 \pm 0{,}0387$ dan $\mathrm{IoU}_{(ii)} = 0{,}0711 \pm 0{,}0388$ (vs **Otsu B01** `0.1061` / `0.1177` dan **C2** *zero-shot* `0.0576` / `0.0607`). Pada adegan negatif `kalteng_2019-10-18`, positif palsu tercatat `20.01%` (`58.906,3 ± 49.966,9` px) untuk Skenario A, `27.7113%` (`81.582` px) untuk Otsu B01, dan `26.2313%` (`77.225` px) untuk C2. Seluruh metode mencatat $\mathrm{IoU} \le 0{,}12$ dan positif palsu tinggi sehingga **tidak ada urutan peringkat metode yang dapat dinyatakan**. **[Terukur]**
- **Catatan Kajian Notebook Penulis SmokeViz ([2026-12-16_kajian-notebook-smokeviz.md](laporan/2026-12-16_kajian-notebook-smokeviz.md)) & Hipotesis Kegagalan C2:** Kajian *read-only* terhadap notebook referensi resmi penulis mengonfirmasi skala intensitas `[0, 1]` tanpa *mean/std* (`transforms.ToTensor()`), namun masukan resmi SmokeViz berasal dari komposit **GOES ABI `cimss_true_color_sunz_rayleigh`** (dengan koreksi Rayleigh dan saluran hijau sintetis dari *veggie NIR*), berbeda radiometri dan proyeksinya dari komposit **Himawari (`R=B03, G=B02, B=B01`, `max_ref=0.75`, `gamma=1.2`)**. Perbedaan komposit ini dicatat sebagai **hipotesis yang belum diuji (`[Asumsi]`)** untuk membantu menjelaskan kegagalan transfer *zero-shot* Skenario C2 (`Recall >= 0,982`, *over-prediction* berat).
- **Status Peringkat Titik Panas Hulu Asap ([2026-12-16_studi-kasus-hulu.md](laporan/2026-12-16_studi-kasus-hulu.md)):** Modul inti murni [`pipeline/smoke_to_source.py`](../pipeline/smoke_to_source.py) dan tampilan eksperimental `?mode=hulu` sudah diimplementasikan untuk menghasilkan daftar kandidat berbasis sektor angin `10 m` Open-Meteo Archive dan hotspot cache `VIIRS_SNPP_SP` (`kalteng_2019-09-24`: `22` kandidat; `kalteng_2023-10-02`: `6` kandidat), tanpa klaim akurasi atau atribusi kausal karena belum ada evaluasi *ground truth* (`eval/eval_hulu_asap.py`). **[Terukur]**
- **Kurva Belajar 3-Seed dari Kaggle:** Berkas mentah keluaran kurva belajar per-langkah dari eksekusi Kaggle belum disimpan di repositori git, sedangkan ringkasan hasil akhir eksternal G2 langkah `300` sudah tercatat di atas. **[Belum Diverifikasi]**

---

## G. Keterbatasan & Ancaman Validitas (*Limitations & Threats to Validity*)

1. **Ukuran sampel sangat kecil:** Pilot hanya menggunakan 3 adegan (18 *patch* total; 12 *patch* latih dan 1 adegan uji per fold LOEO), sehingga variansi antar-adegan dan antar-seed besar. **[Terukur]**
2. **Evaluasi `iou_latih` di mode `model.eval()`:** Pada pencatatan kurva belajar (`pilot/latih.py`), `iou_latih` dihitung dalam `model.eval()` (*running stats* BatchNorm) sedangkan pembaruan bobot berjalan di `model.train()` pada batch kecil, sehingga statistik BatchNorm dapat mendistorsi `iou_latih`. **[Terukur]**
3. **Pergeseran georeferensi lama:** `dataset_p3a_fisik_v3` dan `dataset_p3a_label_v1` memakai georeferensi lama yang bergeser $\sim 10\text{ km}$ (Kalteng) / $\sim 18\text{ px}$ (Riau); pemakaian label lama pada citra baru `dataset_p3c_fisik_v1` memerlukan transfer label (`docs/laporan/2026-12-02_rencana-transfer-label-geolokasi.md`). **[Terukur]**
4. **Ambiguitas awan dingin vs asap & fitur satu-bingkai:** Masukan 3 kanal optik tunggal kesulitan membedakan awan tipis/cerah dari asap tanpa kanal termal (`B13`) dan konteks temporal. **[Terukur]**
5. **Sensitivitas aturan rasterisasi:** Perbandingan rasterisasi inklusif tepi (R0) vs titik-tengah piksel (R1) menunjukkan pergeseran material ($> 0{,}02$ IoU Otsu pada `05-Sep` dan `14-Sep`). **[Terukur]**
6. **Tidak ada validasi lapangan:** Label hanya berasal dari anotasi visual dua penganotasi di QGIS, tanpa verifikasi lapangan (*ground truth* survei darat). **[Terukur]**

7. **Status dataset Gelombang 2 & perbedaan komposit SmokeViz vs Himawari:** Label Gelombang 2 telah dikurasi (`v3`, `dataset_g2_v3`; `riau_2019-08-12` dikecualikan sehingga kesepakatan antar-penganotasi rata-rata hanya berasal dari `2` adegan positif Kalteng dengan `IoU = 0,6725`, tanpa validasi wilayah Riau). Selain itu, perbedaan antara komposit GOES ABI `cimss_true_color_sunz_rayleigh` pada SmokeViz dan komposit Himawari `B03/B02/B01` (`gamma=1.2`) tetap menjadi hipotesis perbedaan domain yang belum diuji secara terkontrol (`[Asumsi]`). **[Terukur]**

---

## H. Daftar Pustaka (*Verified Bibliography*)

Seluruh referensi berikut telah dibuka dan diverifikasi judul, tahun, dan pengidentifikasinya: **[Literatur]**

1. **Ronneberger, O., Fischer, P., & Brox, T. (2015).** *U-Net: Convolutional Networks for Biomedical Image Segmentation.* MICCAI 2015. arXiv: `arXiv:1505.04597`, DOI: `10.48550/arXiv.1505.04597` (DOI prosiding Springer LNCS: `[Belum Diverifikasi]`).
2. **He, K., Zhang, X., Ren, S., & Sun, J. (2016).** *Deep Residual Learning for Image Recognition.* Proceedings of the IEEE Conference on Computer Vision and Pattern Recognition (CVPR 2016), pp. 770–778. DOI: `10.1109/CVPR.2016.90`, arXiv: `arXiv:1512.03385`.
3. **Kingma, D. P., & Ba, J. (2015).** *Adam: A Method for Stochastic Optimization.* 3rd International Conference on Learning Representations (ICLR 2015). arXiv: `arXiv:1412.6980` (DOI resmi ICLR 2015: `[Belum Diverifikasi]`).
4. **Ioffe, S., & Szegedy, C. (2015).** *Batch Normalization: Accelerating Deep Network Training by Reducing Internal Covariate Shift.* Proceedings of the 32nd International Conference on Machine Learning (ICML 2015). arXiv: `arXiv:1502.03167` `[Belum Diverifikasi nomor arXiv pada ringkasan pencarian, terverifikasi ICML 2015 / mlr.press]`.
5. **Milletari, F., Navab, N., & Ahmadi, S.-A. (2016).** *V-Net: Fully Convolutional Neural Networks for Volumetric Medical Image Segmentation.* 2016 Fourth International Conference on 3D Vision (3DV), 2016. DOI: `10.1109/3DV.2016.79`, arXiv: `arXiv:1606.04797`.
6. **Bessho, K., et al. (2016).** *An Introduction to Himawari-8/9—Japan's New-Generation Geostationary Meteorological Satellites.* Journal of the Meteorological Society of Japan (JMSJ), 2016. DOI: `10.2151/jmsj.2016-009` (daftar lengkap penulis pendamping: `[Belum Diverifikasi]`).
7. **Iakubovskii, P. (2019).** *Segmentation Models PyTorch (`segmentation_models.pytorch`).* GitHub repository (`qubvel-org/segmentation_models.pytorch`), lisensi MIT. Versi & DOI rilis Zenodo spesifik: `[Belum Diverifikasi]`.
8. **Koki, R., McCabe, M., Kedar, D., Myers-Dean, J., Wade, A., Stewart, J., Kumler-Bonfanti, C., & Brown, J. (2025).** *SmokeViz: A Large-Scale Satellite Dataset for Wildfire Smoke Detection and Segmentation.* *Advances in Neural Information Processing Systems 38 (NeurIPS 2025)*, hlm. 46368-46401 (diterbitkan `2025-09-19`). URL Makalah: `https://neurips.cc/virtual/2025/poster/121682`; URL Dataset: `https://noaa-gsl-experimental-pds.s3.amazonaws.com/index.html#SmokeViz/` (lisensi **CC BY 4.0** per `docs/IZIN_SMOKEVIZ.md`; DOI: <https://doi.org/10.52202/085713-1383>).

---

## I. Usulan Figur, Tabel, dan Daftar Periksa Sebelum Submit

### Usulan Figur & Tabel Paper
- **Figur 1:** Diagram arsitektur U-Net (ResNet18) lengkap dengan ukuran tensor terukur per tahap `(1, C, 256, 256)` → `(1, 512, 8, 8)` → `(1, 1, 256, 256)` dan *skip connections*.
- **Figur 2:** Kurva belajar multi-seed (`pilot/plot_kurva.py`) 3-fold dengan pita $\pm 1\ \text{SD}$ dan garis referensi `Otsu (i/ii) (B01/B03)` untuk mendiagnosis *overfitting* dan celah latih–uji.
- **Figur 3:** Perbandingan visual kualitatif antar-metode (Citra RGB, Label Konsensus A $\cap$ B, Prediksi Otsu, Prediksi Skenario A/B) pada mozaik $460 \times 640$.
- **Tabel 1:** Rincian parameter dan kompleksitas komputasi (`Conv2d` MACs/FLOPs) untuk konfigurasi 3 kanal vs 15 kanal.
- **Tabel 2:** Hasil kuantitatif LOEO per fold (`IoU`, `Dice`, `Presisi`, `Recall` skenario `(i)` dan `(ii)`) dibandingkan baseline deterministik (Otsu B01/B03) dan prediktor konstan.

### Daftar "Yang Harus Ada Sebelum Submit" (*Pre-Submission Checklist*)
1. **Validasi Riau & evaluasi penuh pada Gelombang 2 (`dataset_g2_v3`):** Paket terkurasi `v3` dan evaluasi Skenario A + Otsu + C2 di `dataset_g2_v3` sudah tersedia (`3` adegan Kalteng; `riau_2019-08-12` dikecualikan), namun masih diperlukan penambahan adegan negatif berawan tanpa asap, penyelarasan raster latih G1 ke georeferensi terkoreksi, adjudikasi piksel ragu (`2023-10-02`), pengujian Skenario B/C pada data terkoreksi, dan validasi wilayah Riau.
2. **Atribusi CC BY 4.0 SmokeViz & evaluasi hulu (`Smoke-to-Source`):** Lisensi dataset SmokeViz sudah berstatus **CC BY 4.0** (`docs/IZIN_SMOKEVIZ.md`) sehingga bobot pralatih dan turunan dapat dibagikan dengan atribusi dan sitasi resmi; sementara modul hulu masih memerlukan implementasi evaluasi kuantitatif `eval/eval_hulu_asap.py` (*burn scars* & *baseline* acak/terdekat).
3. **Perbandingan baseline & ablasi lengkap:** Menambahkan baseline aturan spektral (B1), *Random Forest* per piksel (B2), serta studi ablasi 3 kanal RGB vs 15 kanal multikanal-multitemporal dan dampak rekalibrasi BatchNorm.
4. **Ketersediaan kode & data (*Reproducibility*):** Rilis repositori kode publik bersih (MIT untuk kode/dokumen proyek, dengan `DATA_NOTICE.md` dan `THIRD_PARTY_NOTICES.md` yang mencantumkan atribusi JMA/NOAA Himawari, NASA FIRMS, Open-Meteo CC BY 4.0, dan SmokeViz CC BY 4.0), dokumentasi `manifest_label_hash`, serta tautan sumber dataset resmi.

---

## J. Opsi Target Publikasi (*Publication Venue Categories*)

Pemilihan *venue* berikut hanya berupa kategori realistis (tanpa klaim penerimaan dan tanpa mengutip *impact factor* yang belum diverifikasi): **[Usulan desain]**
- **Workshop / Konferensi Penginderaan Jauh & AI untuk Lingkungan:** Mis. *workshop* penginderaan jauh tropis, pemantauan kebakaran hutan/karhutla, atau *Earth Observation + Machine Learning* tingkat internasional (cocok untuk studi metode/dataset dan hasil awal).
- **Jurnal Akses Terbuka (*Open-Access Journals*) Bidang Penginderaan Jauh atau Geoinformatika:** Cocok setelah hasil gelombang 2, ablasi 15 kanal, dan kepatuhan lisensi penuh selesai.
