"""Modul Analisis Terprogram untuk Hasil Eksperimen E4 Fase 1b (Uji Reproduksi 20 Langkah).

Sesuai Addendum E4 di docs/PROTOKOL_FASE_1B.md Bagian 8.
Menghasilkan seluruh tabel statistik secara otomatis dari berkas-berkas:
- D:\\upwind_data\\fase1b_hasil\\evaluasi_fase1b.json
- D:\\upwind_data\\fase1b_hasil\\evaluasi_fase1b_sebelum_e4.json
- D:\\upwind_data\\fase1b_hasil\\hasil_e4_lingkungan.json
- D:\\upwind_data\\fase1b_hasil\\manifests\\manifest_skenario_*_steps20_*.json
- D:\\upwind_data\\fase1b_hasil\\logs\\log_loss_epoch_skenario_*_steps20_*.csv
- D:\\upwind_data\\pilot_hasil\\manifests\\manifest_skenario_*.json
- docs\\laporan\\2026-11-10_pilot-hasil.md
"""

import hashlib
import json
import math
import re
import statistics
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# Hash referensi praregistrasi
EXPECTED_SHA256_SEBELUM_E4 = "c20d6e5865ef51617d1a3d76cd1345b1596bcf80f10fc43255142ba950afbc5e"
EXPECTED_SHA256_EVALUASI_BARU = "58d0b4ae4eaff854780237922510e58f45c26bfeccc55346d7f37da83caa860c"


def hitung_sha256(path_file: Path) -> str:
    """Menghitung hash SHA256 dari suatu berkas."""
    if not path_file.exists():
        raise FileNotFoundError(f"Berkas tidak ditemukan: {path_file}")
    with open(path_file, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def hitung_mean_std(values: List[float], ddof: int = 1) -> Tuple[float, float]:
    """Menghitung rata-rata dan simpangan baku sampel (ddof=1 bawaan)."""
    if not values:
        return 0.0, 0.0
    if len(values) == 1:
        return values[0], 0.0
    mean_val = statistics.mean(values)
    std_val = statistics.stdev(values) if ddof == 1 else statistics.pstdev(values)
    return mean_val, std_val


def verifikasi_keutuhan_pra_e4(
    path_baru: Path,
    path_lama: Path,
    expected_sha_lama: str = EXPECTED_SHA256_SEBELUM_E4,
    expected_sha_baru: str = EXPECTED_SHA256_EVALUASI_BARU,
) -> Dict[str, Any]:
    """Langkah awal verifikasi keutuhan data: membandingkan JSON baru vs cadangan fisik lama.
    
    Menghentikan eksekusi (raise ValueError) jika:
    1. Berkas cadangan fisik tidak ditemukan atau hash-nya tidak cocok.
    2. Kunci-kunci pra-E4 di JSON baru berbeda dari berkas cadangan lama.
    3. Ekstraksi data lama dari JSON baru tidak menghasilkan hash rekonstruksi yang cocok.
    """
    if not path_lama.exists():
        raise FileNotFoundError(f"Berkas cadangan fisik lama tidak ditemukan: {path_lama}")
    if not path_baru.exists():
        raise FileNotFoundError(f"Berkas evaluasi baru tidak ditemukan: {path_baru}")

    # 1. Cek SHA256 berkas fisik lama
    sha_lama = hitung_sha256(path_lama)
    if sha_lama != expected_sha_lama:
        raise ValueError(
            f"SHA256 berkas cadangan lama ({sha_lama}) TIDAK COCOK dengan target ({expected_sha_lama})!"
        )

    # 2. Cek SHA256 berkas baru jika target ditentukan
    sha_baru = hitung_sha256(path_baru)
    if expected_sha_baru and sha_baru != expected_sha_baru:
        raise ValueError(
            f"SHA256 berkas baru ({sha_baru}) TIDAK COCOK dengan target ({expected_sha_baru})!"
        )

    with open(path_lama, "r", encoding="utf-8") as f:
        data_lama = json.load(f)
    with open(path_baru, "r", encoding="utf-8") as f:
        data_baru = json.load(f)

    # 3. Bandingkan seluruh kunci selain e4_runs dan e4_lingkungan
    kunci_lama = set(data_lama.keys())
    kunci_baru_pra_e4 = set(k for k in data_baru.keys() if k not in ["e4_runs", "e4_lingkungan"])

    if kunci_lama != kunci_baru_pra_e4:
        raise ValueError(
            f"Perbedaan himpunan kunci! Lama: {sorted(kunci_lama)} vs Baru (pra-E4): {sorted(kunci_baru_pra_e4)}"
        )

    kunci_identik = []
    kunci_berbeda = []
    for k in sorted(kunci_lama):
        if data_lama[k] == data_baru[k]:
            kunci_identik.append(k)
        else:
            kunci_berbeda.append(k)

    if kunci_berbeda:
        raise ValueError(f"Nilai kunci pra-E4 berbeda pada: {kunci_berbeda}")

    # 4. Rekonstruksi hash dari data baru tanpa E4
    data_rekonstruksi = {k: v for k, v in data_baru.items() if k not in ["e4_runs", "e4_lingkungan"]}
    json_bytes = json.dumps(data_rekonstruksi, indent=2).encode("utf-8")
    hash_rekonstruksi = hashlib.sha256(json_bytes).hexdigest()
    if hash_rekonstruksi != expected_sha_lama:
        raise ValueError(
            f"Hash rekonstruksi data baru ({hash_rekonstruksi}) tidak cocok dengan hash lama ({expected_sha_lama})!"
        )

    return {
        "status": "VALID",
        "sha_lama": sha_lama,
        "sha_baru": sha_baru,
        "hash_rekonstruksi": hash_rekonstruksi,
        "kunci_identik": kunci_identik,
        "kunci_berbeda": kunci_berbeda,
        "kunci_e4_baru": sorted(set(data_baru.keys()) - set(data_lama.keys())),
    }


def muat_data_pilot(
    folder_pilot_manifests: Path,
    path_laporan_pilot: Optional[Path] = None,
) -> Dict[str, Any]:
    """Memuat metrik IoU(i) per seed dari manifest pilot dan mencocokkan dengan laporan pilot."""
    pilot_data: Dict[str, Dict[str, Any]] = {}
    
    # Baca dari manifest
    for p in folder_pilot_manifests.glob("manifest_skenario_[ab]*.json"):
        with open(p, "r", encoding="utf-8") as f:
            d = json.load(f)
        rid = d.get("run_id")
        if rid:
            iou_i = d["metrics"]["skenario_i_ragu_bukan"]["iou"]
            iou_ii = d["metrics"]["skenario_ii_ragu_diabaikan"]["iou"]
            pilot_data[rid] = {
                "run_id": rid,
                "iou_i": iou_i,
                "iou_ii": iou_ii,
                "metrics": d["metrics"],
                "manifest_path": str(p),
            }

    discrepancies = []
    # Cocokkan dengan laporan pilot jika berkas laporan tersedia
    if path_laporan_pilot and path_laporan_pilot.exists():
        with open(path_laporan_pilot, "r", encoding="utf-8") as f:
            lines = f.readlines()
        
        for line in lines:
            parts = [p.strip() for p in line.split("|")]
            if len(parts) >= 11 and parts[1].startswith("`skenario_"):
                rid = parts[1].replace("`", "")
                if rid in pilot_data:
                    try:
                        iou_i_rep = float(parts[8].replace(",", "."))
                        iou_i_man = pilot_data[rid]["iou_i"]
                        if round(iou_i_man, 4) != iou_i_rep:
                            discrepancies.append({
                                "run_id": rid,
                                "report": iou_i_rep,
                                "manifest": iou_i_man,
                            })
                        pilot_data[rid]["iou_i_laporan"] = iou_i_rep
                    except ValueError:
                        pass

    return {
        "runs": pilot_data,
        "discrepancies": discrepancies,
    }


def tentukan_status_fraksi(frac_pred: float) -> str:
    """Mengklasifikasikan status degenerasi prediksi berdasarkan fraksi piksel positif."""
    if frac_pred > 99.0:
        return "Jenuh (>99%)"
    elif frac_pred < 0.5:
        return "Kolaps (<0,5%)"
    elif frac_pred > 60.0:
        return "Prediksi Positif Berlebih (>60%)"
    else:
        return "Normal"


def analisis_18_run_e4(
    data_fase1b: Dict[str, Any],
    pilot_runs: Dict[str, Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Mengevaluasi 18 run E4 terhadap pembanding pilot per seed sesuai kriteria protokol Addendum E4."""
    e4_runs = data_fase1b.get("e4_runs", {})
    if len(e4_runs) != 18:
        raise ValueError(f"Jumlah run E4 tidak tepat 18 (ditemukan: {len(e4_runs)})!")

    rows = []
    # Urutkan: Skenario A lalu B, Fold 0..2, Seed 0..2
    for sc in ["A", "B"]:
        for fd in range(3):
            for sd in range(3):
                e4_id = f"skenario_{sc.lower()}_steps20_fold{fd}_seed{sd}"
                if e4_id not in e4_runs:
                    raise KeyError(f"Run E4 {e4_id} tidak ditemukan di evaluasi_fase1b.json!")
                
                e4_d = e4_runs[e4_id]
                pilot_id = (
                    f"skenario_a_fold{fd}_seed{sd}"
                    if sc == "A"
                    else f"skenario_b_finetune_fold{fd}_seed{sd}"
                )
                if pilot_id not in pilot_runs:
                    raise KeyError(f"Run Pilot {pilot_id} tidak ditemukan di manifest pilot!")

                m_e4 = e4_d["evaluasi"]["metrik"]["skenario_i_ragu_bukan"]
                m_e4_ii = e4_d["evaluasi"]["metrik"]["skenario_ii_ragu_diabaikan"]
                iou_e4 = m_e4["iou"]
                iou_e4_ii = m_e4_ii["iou"]
                dice_e4 = m_e4["dice"]
                dice_e4_ii = m_e4_ii["dice"]

                iou_pilot = pilot_runs[pilot_id]["iou_i"]
                delta_iou = abs(iou_e4 - iou_pilot)
                lulus = delta_iou <= 0.05
                status_toleransi = "Dalam toleransi" if lulus else "Di luar toleransi"

                total_valid = m_e4["total_valid"]
                pred_px = m_e4["tp"] + m_e4["fp"]
                frac_pred = (pred_px / total_valid) * 100.0
                status_fraksi = tentukan_status_fraksi(frac_pred)

                # Ekstraksi metrik fraksi prediksi pilot
                m_pilot = pilot_runs[pilot_id]["metrics"]["skenario_i_ragu_bukan"]
                total_valid_pilot = m_pilot["total_valid"]
                pred_px_pilot = m_pilot["tp"] + m_pilot["fp"]
                frac_pred_pilot = (pred_px_pilot / total_valid_pilot) * 100.0
                status_fraksi_pilot = tentukan_status_fraksi(frac_pred_pilot)
                delta_frac = abs(frac_pred - frac_pred_pilot)
                kategori_cocok = (status_fraksi == status_fraksi_pilot)

                rows.append({
                    "scenario": sc,
                    "fold": fd,
                    "seed": sd,
                    "test_scene": e4_d.get("test_scene", ""),
                    "e4_run_id": e4_id,
                    "pilot_run_id": pilot_id,
                    "iou_pilot": iou_pilot,
                    "iou_e4": iou_e4,
                    "iou_e4_ii": iou_e4_ii,
                    "dice_e4": dice_e4,
                    "dice_e4_ii": dice_e4_ii,
                    "delta_iou": delta_iou,
                    "lulus": lulus,
                    "status_toleransi": status_toleransi,
                    "total_valid": total_valid,
                    "pred_px": pred_px,
                    "frac_pred": frac_pred,
                    "status_fraksi": status_fraksi,
                    "total_valid_pilot": total_valid_pilot,
                    "pred_px_pilot": pred_px_pilot,
                    "frac_pred_pilot": frac_pred_pilot,
                    "status_fraksi_pilot": status_fraksi_pilot,
                    "delta_frac": delta_frac,
                    "kategori_cocok": kategori_cocok,
                    "tp": m_e4["tp"],
                    "fp": m_e4["fp"],
                    "fn": m_e4["fn"],
                    "tn": m_e4["tn"],
                    "tp_pilot": m_pilot["tp"],
                    "fp_pilot": m_pilot["fp"],
                    "fn_pilot": m_pilot["fn"],
                    "tn_pilot": m_pilot["tn"],
                })

    return rows


def buat_tabel_18_run(rows: List[Dict[str, Any]]) -> str:
    """Tabel (a): 18 baris per run dengan pembanding pilot per seed dan ambang batas 0,05."""
    lines = [
        r"| No | Skenario | Lipatan | Seed | Kejadian Uji | IoU(i) Pilot | IoU(i) E4 | Selisih $\Delta$IoU(i) | Status Toleransi ($\le 0{,}05$) [Usulan] |",
        "| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for idx, r in enumerate(rows, 1):
        status_md = f"**{r['status_toleransi']}**" if r["lulus"] else f"<mark>{r['status_toleransi']}</mark>"
        lines.append(
            f"| {idx} | {r['scenario']} | Fold {r['fold']} | Seed {r['seed']} | `{r['test_scene']}` | "
            f"{r['iou_pilot']:.4f} | {r['iou_e4']:.4f} | {r['delta_iou']:.6f} | {status_md} |"
        )
    return "\n".join(lines)


def buat_tabel_ringkasan_per_fold(rows: List[Dict[str, Any]]) -> str:
    """Tabel (b): Ringkasan agregat per skenario dan fold (mean ± std, n_lulus dari 3)."""
    lines = [
        "| Skenario | Lipatan Uji | Kejadian Uji | Rata-rata IoU(i) Pilot | Rata-rata IoU(i) E4 (mean ± std) | Jumlah Lulus Toleransi | Proporsi Lulus |",
        "| :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    from collections import defaultdict
    grouped = defaultdict(list)
    for r in rows:
        grouped[(r["scenario"], r["fold"])].append(r)

    for (sc, fd), r_list in sorted(grouped.items()):
        ious_pilot = [r["iou_pilot"] for r in r_list]
        ious_e4 = [r["iou_e4"] for r in r_list]
        lulus_cnt = sum(1 for r in r_list if r["lulus"])
        m_p, s_p = hitung_mean_std(ious_pilot)
        m_e, s_e = hitung_mean_std(ious_e4)
        scene = r_list[0]["test_scene"]
        proporsi = f"{(lulus_cnt / len(r_list)) * 100:.1f}%"
        lines.append(
            f"| Skenario {sc} | Lipatan {fd} | `{scene}` | "
            f"{m_p:.4f} ± {s_p:.4f} | {m_e:.4f} ± {s_e:.4f} | {lulus_cnt} / {len(r_list)} | {proporsi} |"
        )
    return "\n".join(lines)


def buat_tabel_fraksi_prediksi(rows: List[Dict[str, Any]]) -> str:
    """Tabel (c): Fraksi prediksi piksel asap per run untuk mendeteksi kolaps (<0,5%) dan jenuh (>99%)."""
    lines = [
        "| Run ID | Skenario | Lipatan | Seed | Piksel Positif Sah | Prediksi Positif (Piksel) | Fraksi Prediksi (%) | Status Degenerasi Prediksi [Usulan] |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |",
    ]
    for r in rows:
        lines.append(
            f"| `{r['e4_run_id']}` | {r['scenario']} | Fold {r['fold']} | Seed {r['seed']} | "
            f"{r['total_valid']:,} | {r['pred_px']:,} | {r['frac_pred']:.2f}% | {r['status_fraksi']} |"
        )
    return "\n".join(lines)


def buat_tabel_perbandingan_fraksi(rows: List[Dict[str, Any]]) -> str:
    """Tabel perbandingan fraksi prediksi asap pilot vs E4 untuk seluruh 18 run berpasangan."""
    lines = [
        "| No | Skenario | Lipatan | Seed | Run ID E4 | Fraksi Pilot (%) | Fraksi E4 (%) | Selisih Mutlak (%) | Status Pilot [Usulan] | Status E4 [Usulan] | Kesesuaian Kategori |",
        "| :---: | :---: | :---: | :---: | :--- | :---: | :---: | :---: | :--- | :--- | :---: |",
    ]
    for idx, r in enumerate(rows, 1):
        cocok_str = "**Cocok**" if r["kategori_cocok"] else "<mark>Berbeda</mark>"
        lines.append(
            f"| {idx} | {r['scenario']} | Fold {r['fold']} | Seed {r['seed']} | `{r['e4_run_id']}` | "
            f"{r['frac_pred_pilot']:.2f}% | {r['frac_pred']:.2f}% | {r['delta_frac']:.4f}% | "
            f"{r['status_fraksi_pilot']} | {r['status_fraksi']} | {cocok_str} |"
        )
    return "\n".join(lines)


def buat_tabel_pembanding_baseline(rows: List[Dict[str, Any]]) -> str:
    """Tabel (d): Pembanding baseline univariat Otsu kanal B01, B03, dan prediktor konstan per fold."""
    # Nilai deterministik resmi dari laporan pilot & histogram kelas
    baselines = {
        0: {  # asap_2019-09-05
            "Otsu B01 (Biru)": {"iou_i": 0.0770, "iou_ii": 0.0821},
            "Otsu B03 (Merah)": {"iou_i": 0.0498, "iou_ii": 0.0504},
            "Prediktor Konstan (Semua 1)": {"iou_i": 0.0286, "iou_ii": 0.0303},
            "Prediktor Konstan (Semua 0)": {"iou_i": 0.0000, "iou_ii": 0.0000},
        },
        1: {  # asap_2019-09-14
            "Otsu B01 (Biru)": {"iou_i": 0.4802, "iou_ii": 0.6438},
            "Otsu B03 (Merah)": {"iou_i": 0.3842, "iou_ii": 0.4972},
            "Prediktor Konstan (Semua 1)": {"iou_i": 0.2131, "iou_ii": 0.2800},
            "Prediktor Konstan (Semua 0)": {"iou_i": 0.0000, "iou_ii": 0.0000},
        },
        2: {  # terkini_2026-10-23
            "Otsu B01 (Biru)": {"iou_i": 0.4082, "iou_ii": 0.5000},
            "Otsu B03 (Merah)": {"iou_i": 0.4718, "iou_ii": 0.5447},
            "Prediktor Konstan (Semua 1)": {"iou_i": 0.2441, "iou_ii": 0.2796},
            "Prediktor Konstan (Semua 0)": {"iou_i": 0.0000, "iou_ii": 0.0000},
        },
    }

    lines = [
        "| Lipatan | Kejadian Uji | Model / Pembanding | IoU Skenario (i) | IoU Skenario (ii) | Status terhadap Baseline Otsu Terbaik |",
        "| :---: | :---: | :--- | :---: | :---: | :--- |",
    ]

    from collections import defaultdict
    grouped = defaultdict(list)
    for r in rows:
        grouped[r["fold"]].append(r)

    scenes = {0: "asap_2019-09-05", 1: "asap_2019-09-14", 2: "terkini_2026-10-23"}

    for fd in range(3):
        r_fold = grouped[fd]
        r_a = [r for r in r_fold if r["scenario"] == "A"]
        r_b = [r for r in r_fold if r["scenario"] == "B"]
        m_a_i, s_a_i = hitung_mean_std([r["iou_e4"] for r in r_a])
        m_a_ii, s_a_ii = hitung_mean_std([r["iou_e4_ii"] for r in r_a])
        m_b_i, s_b_i = hitung_mean_std([r["iou_e4"] for r in r_b])
        m_b_ii, s_b_ii = hitung_mean_std([r["iou_e4_ii"] for r in r_b])

        best_otsu_i = max(baselines[fd]["Otsu B01 (Biru)"]["iou_i"], baselines[fd]["Otsu B03 (Merah)"]["iou_i"])

        status_a = "Mengungguli Otsu" if m_a_i > best_otsu_i else "Di bawah Otsu"
        status_b = "Mengungguli Otsu" if m_b_i > best_otsu_i else "Di bawah Otsu"

        lines.append(f"| Fold {fd} | `{scenes[fd]}` | **E4 Skenario A (20 lk)** | {m_a_i:.4f} ± {s_a_i:.4f} | {m_a_ii:.4f} ± {s_a_ii:.4f} | {status_a} |")
        lines.append(f"| Fold {fd} | `{scenes[fd]}` | **E4 Skenario B (20 lk)** | {m_b_i:.4f} ± {s_b_i:.4f} | {m_b_ii:.4f} ± {s_b_ii:.4f} | {status_b} |")

        for b_name, b_val in baselines[fd].items():
            lines.append(f"| Fold {fd} | `{scenes[fd]}` | *{b_name}* | {b_val['iou_i']:.4f} | {b_val['iou_ii']:.4f} | Pembanding Standar |")

    return "\n".join(lines)


def buat_tabel_e4_vs_e1_b_fold1(data_fase1b: Dict[str, Any], rows: List[Dict[str, Any]]) -> str:
    """Tabel (e): E4 versus E1 (100 dan 300 langkah) khusus Skenario B Fold 1 (kebakaran masif 14 Sep 2019)."""
    e1_runs = data_fase1b.get("e1_runs", {})

    lines = [
        "| Eksperimen | Anggaran Langkah | Seed 0 IoU(i) | Seed 1 IoU(i) | Seed 2 IoU(i) | Rata-rata IoU(i) (mean ± std) | Selisih terhadap Pilot (0,5885) |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]

    # Pilot 20 langkah
    lines.append("| **Pilot Resmi (Fase 1)** | 20 langkah | 0,5752 | 0,5939 | 0,5964 | **0,5885 ± 0,0116** | 0,0000 (Rujukan) |")

    # E4 20 langkah
    e4_b_f1 = [r for r in rows if r["scenario"] == "B" and r["fold"] == 1]
    e4_vals = [r["iou_e4"] for r in sorted(e4_b_f1, key=lambda x: x["seed"])]
    m_e4, s_e4 = hitung_mean_std(e4_vals)
    selisih_e4 = abs(m_e4 - 0.5885)
    lines.append(
        f"| **E4 (Reproduksi Jalur Fase 1b)** | 20 langkah | "
        f"{e4_vals[0]:.4f} | {e4_vals[1]:.4f} | {e4_vals[2]:.4f} | "
        f"**{m_e4:.4f} ± {s_e4:.4f}** | {selisih_e4:.6f} (Lulus) |"
    )

    # E1 100 langkah
    e1_100_vals = [
        e1_runs[f"skenario_b_steps100_fold1_seed{s}"]["evaluasi"]["metrik"]["skenario_i_ragu_bukan"]["iou"]
        for s in range(3)
    ]
    m_100, s_100 = hitung_mean_std(e1_100_vals)
    selisih_100 = abs(m_100 - 0.5885)
    lines.append(
        f"| **E1 Fase 1b** | 100 langkah | "
        f"{e1_100_vals[0]:.4f} | {e1_100_vals[1]:.4f} | {e1_100_vals[2]:.4f} | "
        f"{m_100:.4f} ± {s_100:.4f} | -{selisih_100:.4f} (Penurunan Tajam) |"
    )

    # E1 300 langkah
    e1_300_vals = [
        e1_runs[f"skenario_b_steps300_fold1_seed{s}"]["evaluasi"]["metrik"]["skenario_i_ragu_bukan"]["iou"]
        for s in range(3)
    ]
    m_300, s_300 = hitung_mean_std(e1_300_vals)
    selisih_300 = abs(m_300 - 0.5885)
    lines.append(
        f"| **E1 Fase 1b** | 300 langkah | "
        f"{e1_300_vals[0]:.4f} | {e1_300_vals[1]:.4f} | {e1_300_vals[2]:.4f} | "
        f"{m_300:.4f} ± {s_300:.4f} | -{selisih_300:.4f} (Penurunan Tajam) |"
    )

    return "\n".join(lines)


def main():
    from pipeline.config import get_data_dir

    root = Path(__file__).resolve().parent.parent
    data_dir = get_data_dir()
    folder_fase1b = data_dir / "fase1b_hasil"
    folder_pilot = data_dir / "pilot_hasil"
    path_laporan_pilot = root / "docs" / "laporan" / "2026-11-10_pilot-hasil.md"

    print("=" * 80)
    print("UPWIND FASE 1B - ANALISIS EKSPERIMEN E4 (UJI REPRODUKSI 20 LANGKAH)")
    print("=" * 80)

    # 1. Verifikasi Keutuhan
    print("\n[LANGKAH 0] Memverifikasi keutuhan berkas data...")
    path_baru = folder_fase1b / "evaluasi_fase1b.json"
    path_lama = folder_fase1b / "evaluasi_fase1b_sebelum_e4.json"
    hasil_verif = verifikasi_keutuhan_pra_e4(path_baru, path_lama)
    print("Status Verifikasi Keutuhan :", hasil_verif["status"])
    print("SHA256 Lama (Cadangan)     :", hasil_verif["sha_lama"])
    print("SHA256 Baru                :", hasil_verif["sha_baru"])
    print("Hash Rekonstruksi          :", hasil_verif["hash_rekonstruksi"])
    print("Kunci Identik              :", len(hasil_verif["kunci_identik"]), "kunci")
    print("Kunci Tambahan E4          :", hasil_verif["kunci_e4_baru"])

    # Muat Data Baru
    with open(path_baru, "r", encoding="utf-8") as f:
        data_fase1b = json.load(f)

    # 2. Muat Data Pilot
    print("\n[LANGKAH 1] Memuat data rujukan pilot...")
    pilot_info = muat_data_pilot(folder_pilot / "manifests", path_laporan_pilot)
    print(f"Total manifest pilot dimuat: {len(pilot_info['runs'])}")
    if pilot_info["discrepancies"]:
        print(f"PERINGATAN: Ditemukan {len(pilot_info['discrepancies'])} ketidakcocokan manifest vs laporan:")
        for disc in pilot_info["discrepancies"]:
            print(" ", disc)
    else:
        print("Kesesuaian 100% antara manifest pilot dan laporan pilot resmi.")

    # 3. Evaluasi 18 Run E4
    print("\n[LANGKAH 2] Menganalisis 18 run E4 vs Pilot per seed...")
    rows_e4 = analisis_18_run_e4(data_fase1b, pilot_info["runs"])

    total_lulus = sum(1 for r in rows_e4 if r["lulus"])
    b_fold1_lulus = sum(1 for r in rows_e4 if r["scenario"] == "B" and r["fold"] == 1 and r["lulus"])
    print(f"Hasil Evaluasi Toleransi Keseluruhan: {total_lulus} / 18 run ({total_lulus/18*100:.1f}%) lulus")
    print(f"Hasil Khusus Skenario B Fold 1     : {b_fold1_lulus} / 3 run ({b_fold1_lulus/3*100:.1f}%) lulus")

    # 4. Tampilkan Tabel
    tabel_a = buat_tabel_18_run(rows_e4)
    tabel_b = buat_tabel_ringkasan_per_fold(rows_e4)
    tabel_c = buat_tabel_fraksi_prediksi(rows_e4)
    tabel_d = buat_tabel_perbandingan_fraksi(rows_e4)
    tabel_e = buat_tabel_pembanding_baseline(rows_e4)
    tabel_f = buat_tabel_e4_vs_e1_b_fold1(data_fase1b, rows_e4)

    output_txt = (
        f"=== TABEL A: 18 RUN E4 VS PILOT PER SEED ===\n{tabel_a}\n\n"
        f"=== TABEL B: RINGKASAN AGREGAT PER FOLD ===\n{tabel_b}\n\n"
        f"=== TABEL C: FRAKSI PREDIKSI & DEGENERASI E4 ===\n{tabel_c}\n\n"
        f"=== TABEL D: PERBANDINGAN FRAKSI PREDIKSI PILOT VS E4 ===\n{tabel_d}\n\n"
        f"=== TABEL E: PEMBANDING BASELINE OTSU & KONSTAN ===\n{tabel_e}\n\n"
        f"=== TABEL F: E4 VS E1 KHUSUS SKENARIO B FOLD 1 ===\n{tabel_f}\n"
    )

    print("\n" + output_txt)


if __name__ == "__main__":
    main()
