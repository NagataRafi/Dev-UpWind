# -*- coding: utf-8 -*-
"""
Konfigurasi Terpusat Upwind (Membaca .env dan Variabel Lingkungan).
JANGAN PERNAH menanam kunci atau jalur rahasia langsung di kode.
"""
import os
from pathlib import Path
from dotenv import dotenv_values

_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_env_path = os.path.join(_root, ".env")
_env = dotenv_values(_env_path) if os.path.exists(_env_path) else {}

DEFAULT_DATA_DIR = Path(r"D:\upwind_data")


def get_data_dir() -> Path:
    """Titik konfigurasi tunggal lokasi data Upwind lintas OS.

    Urutan prioritas:
    1. UPWIND_DATA_DIR (variabel lingkungan kanonis baru)
    2. UPWIND_DATA_ROOT (kompatibilitas mundur skrip evaluasi/audit lama)
    3. DATA_ROOT (kompatibilitas mundur konfigurasi lama / .env)
    4. Bawaan: D:\\upwind_data
    """
    raw = (
        os.environ.get("UPWIND_DATA_DIR")
        or os.environ.get("UPWIND_DATA_ROOT")
        or os.environ.get("DATA_ROOT")
        or _env.get("UPWIND_DATA_DIR")
        or _env.get("UPWIND_DATA_ROOT")
        or _env.get("DATA_ROOT")
    )
    return Path(raw) if raw else DEFAULT_DATA_DIR


# DATA_ROOT untuk kompatibilitas mundur pemanggil lama (teks jalur)
DATA_ROOT = str(get_data_dir())

# FIRMS MAP_KEY untuk akses titik panas NASA FIRMS
def get_firms_map_key():
    return os.getenv("FIRMS_MAP_KEY") or _env.get("FIRMS_MAP_KEY") or ""
