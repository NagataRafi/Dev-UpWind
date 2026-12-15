# -*- coding: utf-8 -*-
"""
Visualisasi Kurva Belajar Pilot Upwind (`pilot/plot_kurva.py`).

Membaca seluruh berkas `kurva_*.json` dari direktori kurva dan membuat grid 3 fold
(Skenario A dan B), menampilkan rata-rata 3 seed dengan pita simpangan baku (SD),
garis putus-putus untuk IoU latih (`iou_latih`), dan garis penuh untuk IoU uji
(`iou_uji_ii` atau `iou_uji_i`), lalu menyimpan gambar PNG.

CATATAN METODOLOGI WAJIB:
Kurva uji hanya DIAGNOSTIK untuk mendiagnosis overfit/underfit.
Tidak boleh dipakai untuk memilih langkah terbaik atau menghentikan pelatihan lebih awal
(itu mengintip data uji).
"""

import argparse
import json
import warnings
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from pilot.dataset import SCENES_PILOT

DEFAULT_KURVA_DIR = Path(r"D:\upwind_data\pilot_hasil\kurva")
DEFAULT_OUT_PNG = DEFAULT_KURVA_DIR / "kurva_belajar_grid3fold.png"

# Nilai baseline Otsu terverifikasi dari docs/laporan/2026-11-22_ringkasan-fase1-1b.md (baris 45, 53, 62):
# Skenario (i):  Fold 0 Otsu B01 = 0.0770; Fold 1 Otsu B01 = 0.4802; Fold 2 Otsu B03 = 0.4718.
# Skenario (ii): Fold 0 Otsu B01 = 0.0821; Fold 1 Otsu B01 = 0.6438; Fold 2 Otsu B03 = 0.5447.
DEFAULT_GARIS_REFERENSI_OTSU: Dict[str, Dict[int, float]] = {
    "iou_uji_i": {
        0: 0.0770,
        1: 0.4802,
        2: 0.4718,
    },
    "iou_uji_ii": {
        0: 0.0821,
        1: 0.6438,
        2: 0.5447,
    },
}

_LABEL_REFERENSI_OTSU: Dict[str, str] = {
    "iou_uji_i": "Otsu (i) (B01/B03)",
    "iou_uji_ii": "Otsu (ii) (B01/B03)",
}

CATATAN_METODOLOGI_KURVA = (
    "Kurva uji hanya DIAGNOSTIK. Tidak boleh dipakai untuk memilih langkah terbaik "
    "atau menghentikan pelatihan lebih awal (itu mengintip data uji)."
)


def _normalisasi_skenario(scenario: str) -> str:
    s = str(scenario).strip()
    if s.startswith("B"):
        return "B"
    if s.startswith("A"):
        return "A"
    return s


def muat_semua_kurva(kurva_dir: Union[str, Path] = DEFAULT_KURVA_DIR) -> List[Dict[str, Any]]:
    """Membaca seluruh berkas `kurva_*.json` yang valid dari `kurva_dir`."""
    kdir = Path(kurva_dir)
    if not kdir.exists():
        raise FileNotFoundError(f"Direktori kurva tidak ditemukan: {kdir}")

    files = sorted(kdir.glob("kurva_*.json"))
    if not files:
        raise FileNotFoundError(f"Tidak ada berkas kurva_*.json di: {kdir}")

    records: List[Dict[str, Any]] = []
    kunci_wajib = {"langkah", "loss_latih", "iou_latih", "iou_uji_i", "iou_uji_ii"}
    for fp in files:
        with open(fp, "r", encoding="utf-8") as f:
            data = json.load(f)
        hilang = kunci_wajib - set(data.keys())
        if hilang:
            raise ValueError(f"Berkas {fp.name} kekurangan kunci wajib: {sorted(hilang)}")
        records.append(data)
    return records


def agregasi_kurva_per_fold_skenario(
    records: List[Dict[str, Any]],
) -> Dict[Tuple[int, str], Dict[str, Any]]:
    """
    Mengelompokkan catatan kurva berdasarkan `(fold, skenario)` ('A' atau 'B')
    dan menghitung rata-rata serta simpangan baku (SD) lintas seed pada langkah yang sama.
    """
    kelompok: Dict[Tuple[int, str], List[Dict[str, Any]]] = defaultdict(list)
    for rec in records:
        fold = int(rec["fold"])
        sken = _normalisasi_skenario(rec.get("scenario", ""))
        kelompok[(fold, sken)].append(rec)

    hasil: Dict[Tuple[int, str], Dict[str, Any]] = {}
    for key, items in sorted(kelompok.items()):
        # Ambil irisan langkah yang sama antar seed (atau urutkan langkah pertama jika 1 seed)
        step_sets = [set(int(s) for s in it["langkah"]) for it in items]
        common_steps = sorted(set.intersection(*step_sets)) if step_sets else []
        if not common_steps:
            continue

        arr_latih = []
        arr_uji_i = []
        arr_uji_ii = []
        arr_loss = []
        for it in items:
            idx_map = {int(st): idx for idx, st in enumerate(it["langkah"])}
            arr_latih.append([float(it["iou_latih"][idx_map[st]]) for st in common_steps])
            arr_uji_i.append([float(it["iou_uji_i"][idx_map[st]]) for st in common_steps])
            arr_uji_ii.append([float(it["iou_uji_ii"][idx_map[st]]) for st in common_steps])
            arr_loss.append([float(it["loss_latih"][idx_map[st]]) for st in common_steps])

        m_latih = np.asarray(arr_latih, dtype=np.float64)
        m_uji_i = np.asarray(arr_uji_i, dtype=np.float64)
        m_uji_ii = np.asarray(arr_uji_ii, dtype=np.float64)
        m_loss = np.asarray(arr_loss, dtype=np.float64)

        hasil[key] = {
            "n_seeds": len(items),
            "langkah": np.asarray(common_steps, dtype=np.int64),
            "iou_latih_mean": np.mean(m_latih, axis=0),
            "iou_latih_sd": np.std(m_latih, axis=0, ddof=0),
            "iou_uji_i_mean": np.mean(m_uji_i, axis=0),
            "iou_uji_i_sd": np.std(m_uji_i, axis=0, ddof=0),
            "iou_uji_ii_mean": np.mean(m_uji_ii, axis=0),
            "iou_uji_ii_sd": np.std(m_uji_ii, axis=0, ddof=0),
            "loss_latih_mean": np.mean(m_loss, axis=0),
            "loss_latih_sd": np.std(m_loss, axis=0, ddof=0),
        }
    return hasil


def plot_kurva_grid(
    kurva_dir: Union[str, Path] = DEFAULT_KURVA_DIR,
    out_png: Union[str, Path] = DEFAULT_OUT_PNG,
    metrik_uji: str = "iou_uji_ii",
    garis_referensi: Optional[Dict[int, float]] = None,
) -> Path:
    """
    Membuat grid 3 fold (Skenario A dan B), rata-rata lintas seed dengan pita SD
    (pita hanya digambar bila n_seeds >= 2), garis latih (putus-putus), garis uji (penuh),
    serta garis referensi horizontal Otsu (B01/B03), lalu menyimpan ke `out_png`.

    Parameter `garis_referensi` berupa dict `{fold_idx: nilai_iou}` (bila `None`,
    memilih set dari `DEFAULT_GARIS_REFERENSI_OTSU` sesuai `metrik_uji`; bila
    `metrik_uji` tidak dikenal, tidak menggambar garis referensi dan memberi
    peringatan; kirim `{}` untuk menonaktifkan).

    Catatan metodologi: kurva uji hanya DIAGNOSTIK dan dilarang dipakai untuk
    early stopping atau memilih langkah terbaik.
    """
    if garis_referensi is None:
        if metrik_uji in DEFAULT_GARIS_REFERENSI_OTSU:
            ref_map = DEFAULT_GARIS_REFERENSI_OTSU[metrik_uji]
            ref_label = _LABEL_REFERENSI_OTSU[metrik_uji]
        else:
            warnings.warn(
                f"metrik_uji '{metrik_uji}' tidak dikenal untuk garis referensi Otsu; garis referensi tidak digambar.",
                UserWarning,
                stacklevel=2,
            )
            ref_map = {}
            ref_label = "Otsu (B01/B03)"
    else:
        ref_map = garis_referensi
        ref_label = _LABEL_REFERENSI_OTSU.get(metrik_uji, "Otsu (B01/B03)")

    records = muat_semua_kurva(kurva_dir)
    agregat = agregasi_kurva_per_fold_skenario(records)

    fig, axes = plt.subplots(1, 3, figsize=(16, 5), sharey=True)
    warna = {"A": "#1f77b4", "B": "#ff7f0e"}
    label_sken = {"A": "Skenario A (Scratch)", "B": "Skenario B (SmokeViz)"}

    for fold_idx in range(3):
        ax = axes[fold_idx]
        scene_name = SCENES_PILOT[fold_idx] if fold_idx < len(SCENES_PILOT) else f"fold_{fold_idx}"
        for sken in ("A", "B"):
            stat = agregat.get((fold_idx, sken))
            if stat is None:
                continue

            x = stat["langkah"]
            c = warna[sken]
            n_seeds = stat["n_seeds"]

            # Garis latih: putus-putus
            tr_m = stat["iou_latih_mean"]
            tr_s = stat["iou_latih_sd"]
            ax.plot(x, tr_m, linestyle="--", color=c, linewidth=1.8, label=f"{label_sken[sken]} Latih (n={n_seeds})")
            if n_seeds >= 2:
                ax.fill_between(x, np.clip(tr_m - tr_s, 0.0, 1.0), np.clip(tr_m + tr_s, 0.0, 1.0), color=c, alpha=0.12)

            # Garis uji: penuh (hanya jika metrik_uji tersedia di stat)
            if f"{metrik_uji}_mean" in stat:
                te_m = stat[f"{metrik_uji}_mean"]
                te_s = stat[f"{metrik_uji}_sd"]
                ax.plot(x, te_m, linestyle="-", color=c, linewidth=2.0, label=f"{label_sken[sken]} Uji ({metrik_uji}, n={n_seeds})")
                if n_seeds >= 2:
                    ax.fill_between(x, np.clip(te_m - te_s, 0.0, 1.0), np.clip(te_m + te_s, 0.0, 1.0), color=c, alpha=0.22)

        if fold_idx in ref_map:
            ax.axhline(
                y=float(ref_map[fold_idx]),
                linestyle="-.",
                color="#333333",
                linewidth=1.4,
                label=ref_label,
            )

        ax.set_title(f"Fold {fold_idx}: {scene_name}")
        ax.set_xlabel("Langkah Gradien")
        ax.set_ylim(0.0, 1.0)
        ax.grid(True, linestyle=":", alpha=0.5)
        ax.legend(loc="best", fontsize=7.5)

    axes[0].set_ylabel("IoU")
    fig.suptitle(
        "Kurva Belajar Pilot 3-Fold (Latih putus-putus, Uji penuh; pita = ±1 SD)\n"
        "DIAGNOSTIK SAJA — Dilarang untuk memilih langkah terbaik atau early stopping",
        fontsize=11,
    )
    fig.tight_layout(rect=[0, 0, 1, 0.90])

    out_path = Path(out_png)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    return out_path


def plot_perbandingan_eksternal_g2(
    ringkasan_atau_path: Union[Dict[str, Any], str, Path],
    out_png: Union[str, Path],
    laporan_pembanding_path: Optional[Union[str, Path]] = None,
) -> Path:
    """
    Plot batang sederhana: Skenario A (latih semua G1, langkah akhir) vs Otsu B01 vs C2 argmax
    per adegan dataset_g2_v3 untuk IoU (ii), disertai tanda khusus untuk adegan negatif.
    """
    from pilot.latih import SCENES_G2_AKTIF, muat_pembanding_g2_dari_laporan

    if isinstance(ringkasan_atau_path, (str, Path)):
        ringkasan = json.loads(Path(ringkasan_atau_path).read_text(encoding="utf-8"))
    else:
        ringkasan = ringkasan_atau_path

    pembanding = ringkasan.get("pembanding_dari_laporan")
    if pembanding is None and laporan_pembanding_path is not None:
        pembanding = muat_pembanding_g2_dari_laporan(laporan_pembanding_path)
    if pembanding is None:
        pembanding = muat_pembanding_g2_dari_laporan()

    agregat = ringkasan["agregasi_per_adegan"]
    scenes = list(SCENES_G2_AKTIF)
    x = np.arange(len(scenes), dtype=np.float64)
    lebar = 0.25

    a_vals, a_errs, o_vals, c_vals = [], [], [], []
    neg_notes: List[Tuple[int, str]] = []
    for idx, sid in enumerate(scenes):
        ad = agregat[sid]
        ob1 = pembanding.get("Otsu B01", {}).get(sid, {})
        c2v = pembanding.get("C2 (argmax)", {}).get(sid, {})
        if ad.get("is_negatif"):
            a_vals.append(0.0)
            a_errs.append(0.0)
            o_vals.append(0.0)
            c_vals.append(0.0)
            fp_a = ad["persen_positif_palsu"]["mean"]
            fp_o = ob1.get("persen_positif_palsu", 0.0)
            fp_c = c2v.get("persen_positif_palsu", 0.0)
            neg_notes.append((idx, f"NEGATIF\n(IoU N/A)\nFP: A={fp_a:.1f}%\nOtsu={fp_o:.1f}%\nC2={fp_c:.1f}%"))
        else:
            a_vals.append(float(ad["skenario_ii"]["iou"]["mean"]))
            a_errs.append(float(ad["skenario_ii"]["iou"]["sd"]))
            o_vals.append(float(ob1["skenario_ii"]["iou"]) if "skenario_ii" in ob1 else 0.0)
            c_vals.append(float(c2v["skenario_ii"]["iou"]) if "skenario_ii" in c2v else 0.0)

    fig, ax = plt.subplots(figsize=(10, 5))
    ax.bar(x - lebar, a_vals, width=lebar, yerr=a_errs, capsize=4, color="#1f77b4", label="Skenario A (G1 300 langkah)")
    ax.bar(x, o_vals, width=lebar, color="#2ca02c", label="Otsu B01 (ii)")
    ax.bar(x + lebar, c_vals, width=lebar, color="#d62728", label="C2 argmax (ii)")

    for idx, note in neg_notes:
        ax.axvspan(idx - 0.42, idx + 0.42, facecolor="#eeeeee", hatch="//", edgecolor="#888888", zorder=0)
        ax.text(idx, 0.25, note, ha="center", va="center", fontsize=8, bbox=dict(boxstyle="round", facecolor="white", edgecolor="#666666"))

    ax.set_xticks(x)
    ax.set_xticklabels([f"{s}\n(negatif)" if agregat[s].get("is_negatif") else s for s in scenes], fontsize=9)
    ax.set_ylabel("IoU Skenario (ii) (ragu diabaikan)")
    ax.set_ylim(0.0, 1.0)
    ax.set_title("Evaluasi Eksternal dataset_g2_v3: Skenario A vs Otsu B01 vs C2 (IoU (ii))")
    ax.grid(True, axis="y", linestyle=":", alpha=0.5)
    ax.legend(loc="upper left", fontsize=8.5)
    fig.tight_layout()

    out_path = Path(out_png)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    return out_path


def main(argv: Optional[List[str]] = None) -> None:
    parser = argparse.ArgumentParser(description="Plot kurva belajar pilot 3-fold (diagnostik).")
    parser.add_argument("--kurva-dir", type=Path, default=DEFAULT_KURVA_DIR, help="Direktori berisi kurva_*.json")
    parser.add_argument("--out-png", type=Path, default=DEFAULT_OUT_PNG, help="Jalur berkas PNG keluaran")
    parser.add_argument(
        "--metrik-uji",
        choices=["iou_uji_i", "iou_uji_ii"],
        default="iou_uji_ii",
        help="Metrik IoU uji yang digambar sebagai garis penuh (bawaan: iou_uji_ii agar sepadan dengan iou_latih).",
    )
    args = parser.parse_args(argv)
    out = plot_kurva_grid(kurva_dir=args.kurva_dir, out_png=args.out_png, metrik_uji=args.metrik_uji)
    print(f"Plot kurva belajar disimpan ke: {out}")


if __name__ == "__main__":
    main()
