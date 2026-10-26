# -*- coding: utf-8 -*-
"""
Uji Integritas Aturan Pembagian Dataset (Train/Test Split Integrity Test).
Sesuai aturan PRD P3a dan pedoman verifikasi Upwind:
- Pembagian data HARUS per HARI (kalender) atau per KEJADIAN (event), bukan per adegan atau per potongan.
- Semua adegan pada tanggal yang sama atau dalam kejadian yang sama (selang <= 3 hari)
  wajib berada di sisi yang sama (mencegah data leakage dan autokorelasi serial).
- Uji ini harus GAGAL bila ada tanggal yang muncul di kedua sisi.
- Menyediakan mode pembagian Leave-One-Event-Out (LOEO) lintas klaster kejadian.
- CATATAN: Pembagian set latih/uji pilot BELUM DIKUNCI karena hari 'bersih' 15 Okt 2019
  dan 'awan' 15 Jan 2019 masih asumsi sampai diverifikasi di Worldview, serta status
  asap 23 Okt 2026 belum diketahui secara pasti di lapangan.
"""

import sys
import re
from datetime import datetime
from collections import defaultdict

def ekstrak_tanggal_dari_adegan(scene_id_or_date):
    """Mengekstrak string tanggal 'YYYY-MM-DD' dari scene_id atau objek patch."""
    m = re.search(r"(\d{4}[-/]\d{2}[-/]\d{2})", str(scene_id_or_date))
    if not m:
        raise ValueError(f"Tidak dapat mengekstrak tanggal dari: {scene_id_or_date}")
    return m.group(1).replace("/", "-")

def verifikasi_integritas_split(train_items, test_items):
    """
    Memeriksa bahwa tidak ada tanggal yang tumpang tindih antara set latih dan set uji.
    Menerima daftar scene_id, nama berkas patch, atau string tanggal.
    Mengembalikan (train_dates, test_dates) jika valid.
    Melempar AssertionError jika terjadi kebocoran tanggal (data leakage).
    """
    train_dates = set(ekstrak_tanggal_dari_adegan(item) for item in train_items)
    test_dates = set(ekstrak_tanggal_dari_adegan(item) for item in test_items)
    
    kebocoran = train_dates.intersection(test_dates)
    if kebocoran:
        raise AssertionError(
            f"[DATA_LEAKAGE_GAGAL] Pelanggaran aturan pembagian per HARI! "
            f"Tanggal berikut muncul di set latih DAN set uji: {sorted(kebocoran)}"
        )
        
    return train_dates, test_dates

def kelompokkan_kejadian(items, max_gap_days=3):
    """
    Mengelompokkan tanggal ke dalam klaster 'Kejadian' (Event).
    Dua tanggal berturut-turut yang berjarak <= max_gap_days digabungkan ke dalam
    kejadian yang sama (mencegah evaluasi pada kepulan asap kontinu yang sama).
    Mengembalikan dict: event_id -> dict(dates=..., items=...).
    """
    per_hari = defaultdict(list)
    for it in items:
        tgl = ekstrak_tanggal_dari_adegan(it)
        per_hari[tgl].append(it)
        
    sorted_dates = sorted(per_hari.keys())
    if not sorted_dates:
        return {}
        
    events = []
    current_event_dates = [sorted_dates[0]]
    
    for d_str in sorted_dates[1:]:
        d_prev = datetime.strptime(current_event_dates[-1], "%Y-%m-%d").date()
        d_curr = datetime.strptime(d_str, "%Y-%m-%d").date()
        gap = (d_curr - d_prev).days
        if gap <= max_gap_days:
            current_event_dates.append(d_str)
        else:
            events.append(current_event_dates)
            current_event_dates = [d_str]
    events.append(current_event_dates)
    
    event_dict = {}
    for e_idx, e_dates in enumerate(events, start=1):
        e_name = f"Event_{e_idx}_{e_dates[0]}" if len(e_dates) == 1 else f"Event_{e_idx}_{e_dates[0]}_sd_{e_dates[-1]}"
        e_items = [it for d in e_dates for it in per_hari[d]]
        event_dict[e_name] = {
            "dates": e_dates,
            "items": e_items
        }
    return event_dict

def buat_split_leave_one_event_out(items, max_gap_days=3):
    """
    Menghasilkan pembagian Leave-One-Event-Out (LOEO).
    Setiap fold menguji satu kejadian utuh (semua tanggal dalam rentang <= max_gap_days),
    dan melatih pada seluruh kejadian lainnya.
    Setiap fold diverifikasi ketat dengan verifikasi_integritas_split.
    Mengembalikan list of tuple: (fold_idx, event_name, event_dates, train_items, test_items).
    """
    event_dict = kelompokkan_kejadian(items, max_gap_days=max_gap_days)
    folds = []
    for fold_idx, (e_name, e_info) in enumerate(event_dict.items(), start=1):
        test_items = e_info["items"]
        train_items = [
            it for other_name, other_info in event_dict.items()
            if other_name != e_name
            for it in other_info["items"]
        ]
        # Verifikasi integritas split (mencegah kebocoran tanggal)
        verifikasi_integritas_split(train_items, test_items)
        folds.append((fold_idx, e_name, e_info["dates"], train_items, test_items))
    return folds

def test_split_rule():
    print("Menjalankan uji integritas aturan pembagian dataset...")
    
    # 1. Kasus Valid (Split per Hari Murni) - USULAN AWAL (Bukan Kunci Permanen)
    train_valid = [
        "asap_2019-09-12",
        "asap_2019-09-14",
        "asap_2019-09-14_0400",
        "asap_2019-09-14_0600",
        "awan_2019-01-15"
    ]
    test_valid = [
        "asap_2019-09-05",
        "bersih_2019-10-15",
        "terkini_2026-10-23"
    ]
    tr_d, te_d = verifikasi_integritas_split(train_valid, test_valid)
    print(f"  [OK] Kasus usulan valid lolos: Train={sorted(tr_d)}, Test={sorted(te_d)}")
    
    # 2. Kasus Bocor (Leakage: tanggal 2019-09-14 terbelah di kedua sisi)
    train_leaky = [
        "asap_2019-09-14",       # 14 September 2019
        "asap_2019-09-12"
    ]
    test_leaky = [
        "asap_2019-09-14_0600",  # 14 September 2019 (bocor ke test!)
        "bersih_2019-10-15"
    ]
    try:
        verifikasi_integritas_split(train_leaky, test_leaky)
        print("  [GAGAL] Uji kebocoran seharusnya melempar AssertionError tetapi lolos!")
        sys.exit(1)
    except AssertionError as e:
        print(f"  [OK] Uji deteksi kebocoran berhasil mendeteksi pelanggaran: {e}")
        
    # 3. Uji Mode Leave-One-Event-Out (LOEO, gap <= 3 hari)
    semua_adegan = [
        "asap_2019-09-05",
        "asap_2019-09-12",
        "asap_2019-09-14",
        "asap_2019-09-14_0400",
        "asap_2019-09-14_0600",
        "bersih_2019-10-15",
        "awan_2019-01-15",
        "terkini_2026-10-23"
    ]
    folds = buat_split_leave_one_event_out(semua_adegan, max_gap_days=3)
    print(f"\n  [OK] Mode Leave-One-Event-Out (gap <= 3 hari) menghasilkan {len(folds)} fold kejadian:")
    for f_idx, e_name, e_dates, tr, te in folds:
        print(f"       Fold {f_idx}: {e_name} (Tanggal: {e_dates}) -> Uji={len(te)} adegan, Latih={len(tr)} adegan")
        
    # Verifikasi penggabungan: 12 Sep dan 14 Sep wajib masuk ke event yang sama karena selisih 2 hari <= 3 hari
    event_sep = [f for f in folds if "2019-09-12" in f[2]][0]
    assert "2019-09-14" in event_sep[2], "12 Sep dan 14 Sep harus berada dalam satu kejadian yang sama!"
    print("  [OK] Validasi penggabungan kejadian: 12 Sep & 14 Sep berhasil digabung dalam satu fold kejadian.")
    
    print("\nSEMUA UJI ATURAN PEMBAGIAN DAN MODE LOEO LOLOS DENGAN BENAR.")

if __name__ == "__main__":
    test_split_rule()
