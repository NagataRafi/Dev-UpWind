# Catatan Kode Kerawanan Prospektif (Log *Append-Only*)

Log ini mencatat **versi skrip, SHA-256, tanggal, komit referensi, dan alasan perubahan** untuk kode operasional prospektif (`arsip_ifs_prospektif.py`, `skor_prospektif_harian.py`, dan templat `systemd/`).  
**Aturan:** Log bersifat *append-only* (hanya tambah baris baru di bawah tabel, jangan menghapus/mengubah entri lama). Perbaikan bug teknis dicatat di sini **tanpa mengubah protokol SEKUNDER** (`docs/protokol_kerawanan_v2_sekunder.md`).

---

## Riwayat Perubahan & Hash Skrip

| Tanggal UTC | Tahap | Komit (cabang `server/kerawanan-k3c` / sebelumnya) | Berkas | Versi | SHA-256 | Alasan Perubahan |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `2026-12-28` | K3a-fix | `670a881` (`server/kerawanan-k3a`, deploy terpin awal) | `scripts/kerawanan_k3/arsip_ifs_prospektif.py` | `UA 1.1` | `e38c283df46cf61795619e3638f0834b1906f8dd11d69db3115b1e8c374478d8` *(lihat `git show 670a881` untuk verifikasi)* | Rilis awal deploy terpin: arsip mentah 0,1° `0..96h` + catch-up maks 10 hari tanpa `python-dotenv`. |
| `2026-12-28` | K3c | `af215fe` (`server/kerawanan-k3c`) | `scripts/kerawanan_k3/arsip_ifs_prospektif.py` | `UA 1.2` | `ae6018dcd76ed1c2852548374009fc3d2463636b0be9a29f40d2fdeb8ae313b9` | Menambahkan mode ringkas `riwayat_h0` (`h=0`, `0..24h`, 25 pesan GRIB2) terpisah di `arsip_ifs_riwayat_h0/`. |
| `2026-12-28` | K3c | `af215fe` (`server/kerawanan-k3c`) | `scripts/kerawanan_k3/skor_prospektif_harian.py` | `1.0.0` | `584c6f9e6ea7e8c28f657a65d7d3f2ae357698d7269533f4292e67cc639811e0` | Pembangunan awal skoring prospektif harian (stdlib + `numpy`, segel `>= 2026-12-31`, `mx2t3`, verifikasi hash masukan beku, append-only + `dihitung_ulang/`). |
| `2026-12-28` | K3c-patch | *induk `af215fe`* (komit K3c-patch; lihat `git log -1` PR #101) | `scripts/kerawanan_k3/arsip_ifs_prospektif.py` | `UA 1.2` | `bfc99860cd27b0ed6e979728416b3eceab552724291d70d8a69402445a1d2eaa` | Menambahkan `flush()` + `os.fsync()` dan `fsync` direktori pada penulisan atomik `.npz`, `.meta.json`, `manifest_sha256*.jsonl`, dan `celah_run.jsonl` (mencegah baca parsial/kehilangan data saat mati mendadak). |
| `2026-12-28` | K3c-patch | *induk `af215fe`* (komit K3c-patch; lihat `git log -1` PR #101) | `scripts/kerawanan_k3/skor_prospektif_harian.py` | `1.1.0` | `88e3d4d1d66718fee79902de6c79101c6e48b493474ac33260dbffcf9e9b87a3` | Mencegah celah palsu sebelum pemicu terakhir hari `t` (`22:10 WIB` → status `MENUNGGU_ARSIP`), mewajibkan berkas cuaca tercatat dan lolos SHA-256 di `manifest_sha256*.jsonl` sebelum dibaca, serta menambahkan `fsync` pada keluaran skor/manifes/celah. |
| `2026-12-28` | K3c-patch | *induk `af215fe`* (komit K3c-patch; lihat `git log -1` PR #101) | `scripts/kerawanan_k3/systemd/upwind-kerawanan-arsip.service` | `flock` | `6709417b20d340d1cde55740ca3717335031f7d87116a4eb1682f59c57379071` | Membungkus `ExecStart` dengan `/usr/bin/flock -w 1800 /home/tarica/upwind_data/kerawanan/.kerawanan_arsip_skor.lock` agar arsip dan skoring tidak berjalan serentak. |
| `2026-12-28` | K3c-patch | *induk `af215fe`* (komit K3c-patch; lihat `git log -1` PR #101) | `scripts/kerawanan_k3/systemd/upwind-kerawanan-skor.service` | `flock` | `ea8c6eed42d65d6ef00b7f314fc96f8a9ea62aa5454ff29873e6939281b28aaf` | Mempertahankan `After=upwind-kerawanan-arsip.service` dan membungkus `ExecStart` dengan kunci `flock` yang sama. |
| `2026-12-28` | K3c-patch | *induk `af215fe`* (komit K3c-patch; lihat `git log -1` PR #101) | `scripts/kerawanan_k3/systemd/upwind-kerawanan-skor.timer` | `v1` | `c4d8aae0b80cddfa4672cb1df386f7822a4da3389e6ff67bd679af09a3f4db74` | Tidak berubah dari K3c (`OnCalendar=18:10` & `22:10 WIB`, `Persistent=true`, belum diaktifkan). |

---

> Catatan: hash `670a881` pada baris pertama dicatat dari `git show 670a881` sebagai rujukan historis dan **tidak** dijadikan asersi aktif (baris aktif yang diverifikasi otomatis oleh `eval/test_kerawanan_k3c.py` adalah baris terbaru per berkas pada `HEAD`).
