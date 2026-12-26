"""Modul Analisis Terprogram untuk Hasil Eksperimen Fase 1b (Eksploratori).

Menghasilkan seluruh tabel statistik secara otomatis dari berkas-berkas hasil Fase 1b:
- evaluasi_fase1b.json
- hasil_e0_smokeviz_val.json
- hasil_e2a_domain_adapted.json
- hasil_e2b_transductive.json
- hasil_e3_buffer_swap.json
"""

import json
import math
import statistics
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


def hitung_mean_std(values: List[float], ddof: int = 1) -> Tuple[float, float]:
    """Menghitung rata-rata dan simpangan baku sampel (ddof=1 bawaan)."""
    if not values:
        return 0.0, 0.0
    if len(values) == 1:
        return values[0], 0.0
    mean_val = statistics.mean(values)
    std_val = statistics.stdev(values) if ddof == 1 else statistics.pstdev(values)
    return mean_val, std_val


def muat_data_fase1b(folder_hasil: Path) -> Dict[str, Any]:
    """Memuat data JSON agregasi Fase 1b."""
    path_eval = folder_hasil / "evaluasi_fase1b.json"
    if not path_eval.exists():
        raise FileNotFoundError(f"Berkas evaluasi tidak ditemukan: {path_eval}")
    with open(path_eval, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data


def verifikasi_konsistensi_iou(runs_dict: Dict[str, Any]) -> List[str]:
    """Memastikan bahwa IoU(ii) >= IoU(i) pada seluruh run/evaluasi.
    
    Mengembalikan daftar ID entri yang melanggar ketentuan IoU(ii) >= IoU(i).
    """
    pelanggaran = []
    for run_id, r in runs_dict.items():
        if "evaluasi" in r and "metrik" in r["evaluasi"]:
            m = r["evaluasi"]["metrik"]
        elif "skenario_i_ragu_bukan" in r:
            m = r
        else:
            continue
        
        iou_i = m["skenario_i_ragu_bukan"]["iou"]
        iou_ii = m["skenario_ii_ragu_diabaikan"]["iou"]
        if iou_ii < (iou_i - 1e-7):  # toleransi floating point kecil
            pelanggaran.append(f"{run_id}: IoU(ii) {iou_ii:.6f} < IoU(i) {iou_i:.6f}")
    return pelanggaran


def buat_tabel_e0(e0_data: Dict[str, Any]) -> str:
    """Menghasilkan tabel E0 (evaluasi validasi SmokeViz)."""
    # Prediktor konstan pada SmokeViz validation (1.536 patch 256x256 = 100.663.296 piksel)
    # Ground truth: P = 23.563.916, N = 77.099.380
    lines = [
        "| Model / Konfigurasi | Seed | Loss Val | IoU Val | Dice Val | Presisi | Recall | Pred Asap (Piksel) | Fraksi Pred Asap (%) |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    
    ious = []
    dices = []
    losses = []
    fracs = []
    
    for s_key in ["seed_0", "seed_1", "seed_2"]:
        if s_key not in e0_data:
            continue
        row = e0_data[s_key]
        tp = row["tp"]
        fp = row["fp"]
        fn = row["fn"]
        tn = row["tn"]
        total = tp + fp + fn + tn
        pred_smoke = tp + fp
        frac = (pred_smoke / total) * 100.0
        
        ious.append(row["iou"])
        dices.append(row["dice"])
        losses.append(row["loss"])
        fracs.append(frac)
        
        lines.append(
            f"| Pralatih SmokeViz | `{s_key}` | {row['loss']:.4f} | {row['iou']:.4f} | {row['dice']:.4f} | "
            f"{row['presisi']:.4f} | {row['recall']:.4f} | {pred_smoke:,} | {frac:.2f}% |"
        )
    
    # Rata-rata E0
    m_iou, s_iou = hitung_mean_std(ious)
    m_dice, s_dice = hitung_mean_std(dices)
    m_loss, s_loss = hitung_mean_std(losses)
    m_frac, s_frac = hitung_mean_std(fracs)
    lines.append(
        f"| **Rata-rata Pralatih** | **3 seed** | **{m_loss:.4f} ± {s_loss:.4f}** | **{m_iou:.4f} ± {s_iou:.4f}** | "
        f"**{m_dice:.4f} ± {s_dice:.4f}** | - | - | - | **{m_frac:.2f}% ± {s_frac:.2f}%** |"
    )
    
    # Pembanding Konstan
    lines.append("| *Prediktor Konstan (Semua 1)* | - | - | 0,2341 | 0,3794 | 0,2341 | 1,0000 | 100.663.296 | 100,00% |")
    lines.append("| *Prediktor Konstan (Semua 0)* | - | - | 0,0000 | 0,0000 | 0,0000 | 0,0000 | 0 | 0,00% |")
    
    return "\n".join(lines)


def buat_tabel_e1_agregat(e1_runs: Dict[str, Any]) -> str:
    """Menghasilkan tabel E1 teragregasi per konfigurasi x fold."""
    groups = defaultdict(list)
    for run_id, r in e1_runs.items():
        sc = r["scenario"]
        st = r["target_steps"]
        f = r["fold_idx"]
        groups[(sc, st, f)].append(r)
        
    lines = [
        "| Konfigurasi | Lipatan Uji | Kejadian Uji | IoU (i) (mean ± std) | Dice (i) (mean ± std) | IoU (ii) (mean ± std) | Dice (ii) (mean ± std) | Fraksi Pred Asap (i) (%) | Runtuh Konstan (<0,5% / >99%) [Usulan] |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    
    nama_adegan = {
        0: "2019-09-05",
        1: "2019-09-14",
        2: "2026-10-23",
    }
    
    for (sc, st, f) in sorted(groups.keys()):
        runs = groups[(sc, st, f)]
        scene = nama_adegan.get(f, f"fold_{f}")
        
        ious_i = [r["evaluasi"]["metrik"]["skenario_i_ragu_bukan"]["iou"] for r in runs]
        dices_i = [r["evaluasi"]["metrik"]["skenario_i_ragu_bukan"]["dice"] for r in runs]
        ious_ii = [r["evaluasi"]["metrik"]["skenario_ii_ragu_diabaikan"]["iou"] for r in runs]
        dices_ii = [r["evaluasi"]["metrik"]["skenario_ii_ragu_diabaikan"]["dice"] for r in runs]
        
        fracs_i = [
            ((r["evaluasi"]["metrik"]["skenario_i_ragu_bukan"]["tp"] + r["evaluasi"]["metrik"]["skenario_i_ragu_bukan"]["fp"])
             / r["evaluasi"]["metrik"]["skenario_i_ragu_bukan"]["total_valid"]) * 100.0
            for r in runs
        ]
        
        # Cek runtuh: sesuai definisi deskriptif laporan (<0,5% kolaps mendekati nol atau >99,0% mendekati semua 1)
        runtuh_count = sum(1 for fr in fracs_i if fr < 0.5 or fr > 99.0)
        
        m_iou_i, s_iou_i = hitung_mean_std(ious_i)
        m_dice_i, s_dice_i = hitung_mean_std(dices_i)
        m_iou_ii, s_iou_ii = hitung_mean_std(ious_ii)
        m_dice_ii, s_dice_ii = hitung_mean_std(dices_ii)
        m_frac, s_frac = hitung_mean_std(fracs_i)
        
        cfg_name = f"Skenario {sc} ({st} langkah)"
        lines.append(
            f"| {cfg_name} | Lipatan {f} | `{scene}` | "
            f"{m_iou_i:.4f} ± {s_iou_i:.4f} | {m_dice_i:.4f} ± {s_dice_i:.4f} | "
            f"{m_iou_ii:.4f} ± {s_iou_ii:.4f} | {m_dice_ii:.4f} ± {s_dice_ii:.4f} | "
            f"{m_frac:.2f}% ± {s_frac:.2f}% | {runtuh_count} / {len(runs)} |"
        )
    return "\n".join(lines)


def buat_tabel_e1_detail(e1_runs: Dict[str, Any]) -> str:
    """Menghasilkan tabel rincian seluruh 36 run E1."""
    lines = [
        "| Run ID | Skenario | Langkah | Lipatan | Seed | IoU (i) | Dice (i) | IoU (ii) | Dice (ii) | Pred Asap (Piksel) | Fraksi Pred (%) | Status Degenerasi [Usulan] |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    
    for run_id in sorted(e1_runs.keys()):
        r = e1_runs[run_id]
        sc = r["scenario"]
        st = r["target_steps"]
        f = r["fold_idx"]
        s = r["seed"]
        
        m_i = r["evaluasi"]["metrik"]["skenario_i_ragu_bukan"]
        m_ii = r["evaluasi"]["metrik"]["skenario_ii_ragu_diabaikan"]
        
        pred_px = m_i["tp"] + m_i["fp"]
        total_valid = m_i["total_valid"]
        frac = (pred_px / total_valid) * 100.0
        
        status = "Normal"
        if frac > 99.0:
            status = "Mendekati Semua 1"
        elif frac < 0.5:
            status = "Kolaps Mendekati Nol"
        elif frac > 60.0:
            status = "Prediksi Positif Berlebih"
            
        lines.append(
            f"| `{run_id}` | {sc} | {st} | {f} | {s} | "
            f"{m_i['iou']:.4f} | {m_i['dice']:.4f} | {m_ii['iou']:.4f} | {m_ii['dice']:.4f} | "
            f"{pred_px:,} | {frac:.2f}% | {status} |"
        )
    return "\n".join(lines)


def buat_tabel_pembanding_pilot_fase1b(e1_runs: Dict[str, Any]) -> str:
    """Menghasilkan tabel perbandingan hasil pilot Fase 1 (20 langkah) vs Fase 1b (100 & 300 langkah), Otsu, dan konstan."""
    # Data pilot Fase 1 dari docs/laporan/2026-11-10_pilot-hasil.md
    # Dicatat sebagai acuan komparasi
    pilot_data = {
        # fold: {model: (mean_i, std_i, mean_ii, std_ii)}
        0: {
            "Skenario A (20 langkah)": (0.0348, 0.0107, 0.0378, 0.0130),
            "Skenario B (20 langkah)": (0.0510, 0.0085, 0.0576, 0.0104),
            "Skenario C (Zero-shot)": (0.0261, 0.0042, 0.0278, 0.0042),
            "Otsu B01 (Biru)": (0.0770, 0.0, 0.0821, 0.0),
            "Otsu B03 (Merah)": (0.0498, 0.0, 0.0504, 0.0),
            "Prediktor Konstan (Semua 1)": (0.0286, 0.0, 0.0303, 0.0),
            "Prediktor Konstan (Semua 0)": (0.0000, 0.0, 0.0000, 0.0),
        },
        1: {
            "Skenario A (20 langkah)": (0.0916, 0.1572, 0.1276, 0.2194),
            "Skenario B (20 langkah)": (0.5885, 0.0116, 0.8054, 0.0178),
            "Skenario C (Zero-shot)": (0.3066, 0.1620, 0.4120, 0.2285),
            "Otsu B01 (Biru)": (0.4802, 0.0, 0.6438, 0.0),
            "Otsu B03 (Merah)": (0.3842, 0.0, 0.4972, 0.0),
            "Prediktor Konstan (Semua 1)": (0.2131, 0.0, 0.2800, 0.0),
            "Prediktor Konstan (Semua 0)": (0.0000, 0.0, 0.0000, 0.0),
        },
        2: {
            "Skenario A (20 langkah)": (0.2845, 0.0394, 0.3337, 0.0547),
            "Skenario B (20 langkah)": (0.2406, 0.0074, 0.2756, 0.0095),
            "Skenario C (Zero-shot)": (0.2628, 0.0324, 0.3049, 0.0437),
            "Otsu B01 (Biru)": (0.4082, 0.0, 0.5000, 0.0),
            "Otsu B03 (Merah)": (0.4718, 0.0, 0.5447, 0.0),
            "Prediktor Konstan (Semua 1)": (0.2441, 0.0, 0.2796, 0.0),
            "Prediktor Konstan (Semua 0)": (0.0000, 0.0, 0.0000, 0.0),
        },
    }

    # Hitung nilai agregat Fase 1b
    groups = defaultdict(list)
    for run_id, r in e1_runs.items():
        sc = r["scenario"]
        st = r["target_steps"]
        f = r["fold_idx"]
        groups[(f, f"Skenario {sc} ({st} langkah)")].append(r)

    fase1b_agg = {}
    for (f, model_name), runs in groups.items():
        ious_i = [r["evaluasi"]["metrik"]["skenario_i_ragu_bukan"]["iou"] for r in runs]
        ious_ii = [r["evaluasi"]["metrik"]["skenario_ii_ragu_diabaikan"]["iou"] for r in runs]
        m_i, s_i = hitung_mean_std(ious_i)
        m_ii, s_ii = hitung_mean_std(ious_ii)
        fase1b_agg[(f, model_name)] = (m_i, s_i, m_ii, s_ii)

    lines = [
        "> [!NOTE]",
        "> **Catatan Lingkungan Komparasi**: Angka pilot Fase 1 bersumber dari `docs/laporan/2026-11-10_pilot-hasil.md` (20 langkah gradien, GPU Tesla T4 15 GB, PyTorch 2.14.1+cu130 dikutip dari baris 12 laporan pilot). Angka Fase 1b berasal dari eksekusi Colab T4 100 dan 300 langkah gradien (`evaluasi_fase1b.json`, GPU Tesla T4, CUDA 13.0 dari field `hardware_info`). Baseline Otsu B01/B03 dan Prediktor Konstan dihitung secara deterministik pada mozaik uji yang sama.",
        "",
        "| Kejadian Uji (Lipatan) | Model / Metode | Sumber Data | IoU Skenario (i) (mean ± std) | IoU Skenario (ii) (mean ± std) |",
        "|---|---|---|---|---|",
    ]

    nama_adegan = {0: "5 Sep 2019 (Lipatan 0)", 1: "14 Sep 2019 (Lipatan 1)", 2: "23 Okt 2026 (Lipatan 2)"}
    for f in [0, 1, 2]:
        lines.append(f"| **{nama_adegan[f]}** | | | | |")
        
        # Pilot baseline
        for m_name in ["Skenario A (20 langkah)", "Skenario B (20 langkah)", "Skenario C (Zero-shot)"]:
            m_i, s_i, m_ii, s_ii = pilot_data[f][m_name]
            lines.append(f"| | {m_name} | Pilot Fase 1 (20 lk) | {m_i:.4f} ± {s_i:.4f} | {m_ii:.4f} ± {s_ii:.4f} |")
            
        # Fase 1b
        for m_name in ["Skenario A (100 langkah)", "Skenario A (300 langkah)", "Skenario B (100 langkah)", "Skenario B (300 langkah)"]:
            m_i, s_i, m_ii, s_ii = fase1b_agg[(f, m_name)]
            lines.append(f"| | **{m_name}** | **Fase 1b Eksploratori** | **{m_i:.4f} ± {s_i:.4f}** | **{m_ii:.4f} ± {s_ii:.4f}** |")
            
        # Otsu & Konstan
        for m_name in ["Otsu B01 (Biru)", "Otsu B03 (Merah)", "Prediktor Konstan (Semua 1)", "Prediktor Konstan (Semua 0)"]:
            m_i, _, m_ii, _ = pilot_data[f][m_name]
            std_str = "-" if m_i == 0.0 or "Otsu" in m_name or "Konstan" in m_name else "0,0000"
            lines.append(f"| | *{m_name}* | Baseline mozaik | {m_i:.4f} | {m_ii:.4f} |")

    return "\n".join(lines)


def buat_tabel_e2(e2a_dict: Dict[str, Any], e2b_dict: Dict[str, Any]) -> str:
    """Menghasilkan tabel E2a (adegan latih tanpa label) dan E2b (adegan uji tanpa label, transduktif)."""
    # Skenario C zero-shot pilot per (fold, seed)
    pilot_c = {
        (0, 0): {"iou_i": 0.0286, "iou_ii": 0.0303},
        (0, 1): {"iou_i": 0.0213, "iou_ii": 0.0230},
        (0, 2): {"iou_i": 0.0286, "iou_ii": 0.0303},
        (1, 0): {"iou_i": 0.2131, "iou_ii": 0.2800},
        (1, 1): {"iou_i": 0.4937, "iou_ii": 0.6758},
        (1, 2): {"iou_i": 0.2131, "iou_ii": 0.2800},
        (2, 0): {"iou_i": 0.2441, "iou_ii": 0.2796},
        (2, 1): {"iou_i": 0.3003, "iou_ii": 0.3553},
        (2, 2): {"iou_i": 0.2441, "iou_ii": 0.2796},
    }

    lines = [
        "| Lipatan | Seed | Skenario C Pilot IoU (i) | E2a Domain-Adapted IoU (i) | Selisih E2a vs C | E2b Transduktif* IoU (i) | Selisih E2b* vs C | E2a Pred Frac (%) | E2b* Pred Frac (%) |",
        "|---|---|---|---|---|---|---|---|---|",
    ]

    for f in range(3):
        for s in range(3):
            k = f"fold{f}_seed{s}"
            e2a = e2a_dict[k]["skenario_i_ragu_bukan"]
            e2b = e2b_dict[k]["skenario_i_ragu_bukan"]
            base_c = pilot_c[(f, s)]["iou_i"]
            
            iou_e2a = e2a["iou"]
            delta_e2a = iou_e2a - base_c
            frac_e2a = ((e2a["tp"] + e2a["fp"]) / e2a["total_valid"]) * 100.0
            
            iou_e2b = e2b["iou"]
            delta_e2b = iou_e2b - base_c
            frac_e2b = ((e2b["tp"] + e2b["fp"]) / e2b["total_valid"]) * 100.0
            
            lines.append(
                f"| Lipatan {f} | Seed {s} | {base_c:.4f} | "
                f"{iou_e2a:.4f} | {delta_e2a:+.4f} | "
                f"{iou_e2b:.4f}* | {delta_e2b:+.4f}* | "
                f"{frac_e2a:.2f}% | {frac_e2b:.2f}% |"
            )

    lines.append("")
    lines.append("> [!WARNING]")
    lines.append("> * **Label Transduktif**: Kolom E2b menggunakan citra adegan uji tanpa label untuk merekalibrasi parameter non-latih BatchNorm. Sesuai protokol, E2b wajib dilabeli **transduktif** dan tidak mencerminkan evaluasi *out-of-distribution* murni.")
    return "\n".join(lines)


def buat_tabel_e3(e3_dict: Dict[str, Any]) -> str:
    """Menghasilkan tabel E3 (pertukaran buffer BatchNorm dari SmokeViz ke model B fine-tune pilot)."""
    # Skenario B fine-tune pilot per (fold, seed)
    pilot_b = {
        (0, 0): {"iou_i": 0.0504, "iou_ii": 0.0568, "frac": 39.02},
        (0, 1): {"iou_i": 0.0428, "iou_ii": 0.0477, "frac": 46.28},
        (0, 2): {"iou_i": 0.0598, "iou_ii": 0.0684, "frac": 16.25},
        (1, 0): {"iou_i": 0.5752, "iou_ii": 0.7959, "frac": 31.79},
        (1, 1): {"iou_i": 0.5939, "iou_ii": 0.7945, "frac": 29.82},
        (1, 2): {"iou_i": 0.5964, "iou_ii": 0.8260, "frac": 30.18},
        (2, 0): {"iou_i": 0.2443, "iou_ii": 0.2811, "frac": 96.30},
        (2, 1): {"iou_i": 0.2453, "iou_ii": 0.2812, "frac": 99.53},
        (2, 2): {"iou_i": 0.2321, "iou_ii": 0.2646, "frac": 91.88},
    }

    lines = [
        "| Lipatan | Seed | Model B Pilot Asli IoU (i) | E3 Buffer Swap IoU (i) | Selisih E3 vs B Pilot | Model B Pilot IoU (ii) | E3 Buffer Swap IoU (ii) | Pred Frac Asli (%) | Pred Frac E3 (%) | Status Dampak Swap |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]

    for f in range(3):
        for s in range(3):
            k = f"fold{f}_seed{s}"
            e3_i = e3_dict[k]["skenario_i_ragu_bukan"]
            e3_ii = e3_dict[k]["skenario_ii_ragu_diabaikan"]
            base_b = pilot_b[(f, s)]
            
            iou_i = e3_i["iou"]
            iou_ii = e3_ii["iou"]
            delta_i = iou_i - base_b["iou_i"]
            
            frac_e3 = ((e3_i["tp"] + e3_i["fp"]) / e3_i["total_valid"]) * 100.0
            
            if delta_i < -0.30:
                dampak = "**Runtuh Masif (Kolaps ke Semua 1)**"
            elif delta_i < -0.01:
                dampak = "Penurunan Moderat"
            elif abs(delta_i) <= 0.015:
                dampak = "Tidak Berubah (Sudah Jenuh)"
            else:
                dampak = "Fluktuasi Kecil"
                
            lines.append(
                f"| Lipatan {f} | Seed {s} | {base_b['iou_i']:.4f} | {iou_i:.4f} | {delta_i:+.4f} | "
                f"{base_b['iou_ii']:.4f} | {iou_ii:.4f} | {base_b['frac']:.2f}% | {frac_e3:.2f}% | {dampak} |"
            )

    return "\n".join(lines)


def buat_tabel_durasi(e1_runs: Dict[str, Any]) -> str:
    """Menghasilkan tabel ringkasan waktu komputasi GPU."""
    groups = defaultdict(list)
    for run_id, r in e1_runs.items():
        sc = r["scenario"]
        st = r["target_steps"]
        f = r["fold_idx"]
        groups[(sc, st, f)].append(r)

    lines = [
        "| Konfigurasi | Lipatan Uji | Kejadian | Durasi Total GPU (s) (mean ± std) | Durasi Loop Latih (s) (mean ± std) | Detik / Langkah Gradien (mean ± std) |",
        "|---|---|---|---|---|---|",
    ]

    nama_adegan = {0: "2019-09-05", 1: "2019-09-14", 2: "2026-10-23"}
    total_gpu_all = 0.0
    total_loop_all = 0.0

    for (sc, st, f) in sorted(groups.keys()):
        runs = groups[(sc, st, f)]
        scene = nama_adegan.get(f, f"fold_{f}")
        
        d_tot = [r["durasi_detik"] for r in runs]
        d_loop = [r["durasi_loop_pelatihan_detik"] for r in runs]
        d_step = [r["detik_per_langkah_pelatihan"] for r in runs]
        
        total_gpu_all += sum(d_tot)
        total_loop_all += sum(d_loop)
        
        m_tot, s_tot = hitung_mean_std(d_tot)
        m_loop, s_loop = hitung_mean_std(d_loop)
        m_step, s_step = hitung_mean_std(d_step)
        
        cfg_name = f"Skenario {sc} ({st} lk)"
        lines.append(
            f"| {cfg_name} | Lipatan {f} | `{scene}` | "
            f"{m_tot:.2f} ± {s_tot:.2f} s | {m_loop:.2f} ± {s_loop:.2f} s | "
            f"{m_step:.4f} ± {s_step:.4f} s/lk |"
        )

    lines.append("")
    lines.append(
        f"- **Total Durasi GPU E1 Terukur**: {total_gpu_all:,.2f} detik "
        f"({total_gpu_all/60:.2f} menit / {total_gpu_all/3600:.2f} jam)"
    )
    lines.append(
        f"- **Total Waktu Loop Pelatihan Murni E1**: {total_loop_all:,.2f} detik "
        f"({total_loop_all/60:.2f} menit / {total_loop_all/3600:.2f} jam)"
    )
    return "\n".join(lines)


def main():
    from pipeline.config import get_data_dir

    folder = get_data_dir() / "fase1b_hasil"
    if not folder.exists():
        print(f"Direktori tidak ditemukan: {folder}")
        return

    data = muat_data_fase1b(folder)
    
    # 1. Verifikasi integritas IoU
    pelanggaran = verifikasi_konsistensi_iou(data["e1_runs"])
    print(f"Verifikasi IoU(ii) >= IoU(i) pada E1: {len(pelanggaran)} pelanggaran")
    if pelanggaran:
        for p in pelanggaran:
            print(" ", p)

    # 2. Cetak tabel
    print("\n=== TABEL E0 ===")
    print(buat_tabel_e0(data["e0_smokeviz_val"]))

    print("\n=== TABEL E1 AGREGAT ===")
    print(buat_tabel_e1_agregat(data["e1_runs"]))

    print("\n=== TABEL E1 DETAIL ===")
    print(buat_tabel_e1_detail(data["e1_runs"]))

    print("\n=== TABEL PEMBANDING PILOT VS FASE 1B ===")
    print(buat_tabel_pembanding_pilot_fase1b(data["e1_runs"]))

    print("\n=== TABEL E2 ===")
    print(buat_tabel_e2(data["e2a_domain_adapted"], data["e2b_transductive"]))

    print("\n=== TABEL E3 ===")
    print(buat_tabel_e3(data["e3_buffer_swap"]))

    print("\n=== TABEL DURASI ===")
    print(buat_tabel_durasi(data["e1_runs"]))


if __name__ == "__main__":
    main()
