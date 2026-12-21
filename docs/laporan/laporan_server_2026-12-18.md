# Laporan Deployment Server Upwind (`2026-12-18`)

> **Catatan:** Berkas ini disusun dari data terverifikasi di server (`Nagata`, WSL2 Ubuntu 26.04.1 LTS) tanpa menyertakan rahasia maupun isi `/etc/upwind/env` atau `.env`.

---

## 1. Penemuan Awal (Langkah 0)
- **OS & Versi:** Ubuntu 26.04.1 LTS (Resolute Raccoon), WSL2 (`6.18.58.1-microsoft-standard-WSL2`)
- **Pengguna:** `tarica` (`uid=1000`, `gid=1000`)
- **RAM:** 7,6 GiB total (5,5 GiB tersedia), Swap 2,0 GiB
- **Disk kosong:** `/dev/sdd` `1007G` total (`934G` tersedia pada pemeriksaan 2026-12-18)
- **Systemd:** `systemd 259` aktif di host (`running`)
- **Port:** `8080` dipakai kontainer Docker `marvelous_martin-main_app-1`; **port `8082` bebas** di host (`ss -tln`) dan dipilih sebagai port Upwind.
- **UFW:** tidak terpasang / tidak aktif.

---

## 2. Klon & Versi Perangkat Lunak
- **Lokasi klon:** `/home/tarica/upwind`
- **Deployment awal (2026-12-17):** tag `v1.0.0` — komit `776aec80d956a0abbb9af42f1174b38e16f650b4` (sama dengan `refs/tags/v1.0.0` di GitHub)
- **Status repo saat penulisan berkas (2026-12-21):** tag `v1.0.2` — komit `bc74ee69a971753c189b691df2ef85444b6970f4` (`git status --short`: ` M web/tsconfig.tsbuildinfo`)
- **Versi runtime:**
  - Python: `Python 3.14.4` (`/home/tarica/upwind/.venv`)
  - Node.js / npm: `v22.23.5` / `12.2.3`
  - nginx: `nginx/1.28.3 (Ubuntu)`
  - git: `2.53.0`

---

## 3. Hasil `pytest`
- **Perintah:** `python -m pytest eval/ pilot/ tools/ -q` (di `/home/tarica/upwind/.venv`)
- **Hasil:** `157 passed, 13 skipped, 9 failed, 12 errors` (`124.09s`, tanpa `MemoryError`)
- **Penyebab 9 failed / 12 errors:** ketiadaan dataset lokal `D:\upwind_data\...` dari laptop pengembang pada klon bersih.

---

## 4. Perintah `sudo` yang Dijalankan Pengguna
1. `sudo bash /home/tarica/upwind-deploy/pasang_root.sh` — memasang `nginx` dan `logrotate`, membuat `/etc/upwind`, `/var/lib/upwind/{hulu,terkini_raw}`, `/var/log/upwind`, menulis `/etc/logrotate.d/upwind`, `/etc/nginx/sites-available/upwind` + symlink `sites-enabled`, menghapus `sites-enabled/default`, menulis `/etc/systemd/system/upwind-terkini.{service,timer}`, menjalankan `systemctl daemon-reload`, serta memeriksa status `ufw`.
2. `sudo install -m 640 -o root -g tarica /dev/null /etc/upwind/env` dan pengisian `FIRMS_MAP_KEY` secara mandiri oleh pengguna (`-rw-r----- 1 root tarica`).
3. `sudo systemctl start upwind-terkini.service` — eksekusi manual perdana.
4. `sudo systemctl enable --now upwind-terkini.timer` — mengaktifkan jadwal per jam.

---

## 5. Ringkasan Eksekusi Service (`2026-12-17` – `2026-12-18`)
- **Gagal awal (sebelum `/etc/upwind/env` dibuat):** 2 kali (`Dec 17 21:08:39`, `Dec 17 21:09:22`, `Failed to load environment files`).
- **Run manual perdana (`Dec 17 21:13:59`):** sukses (`1min 52.618s` wall, `33.091s` CPU, `731.3M` peak).
- **Run terjadwal s.d. `Dec 18 10:25:55`:** **13 sukses, 0 gagal**; rata-rata durasi `13m 0.5s`, terlama `27m 54.630s` (`Dec 18 09:29:03`).
- **Metrik run terbaru pada `2026-12-18 10:50 WIB`:**
  - **Riau** (`terkini_riau.json`, umur `42.5` menit): scene `2026-12-18T02:30:00Z`, latensi `31.68` menit, fraksi area asap `0.268347`, hotspot mentah `0` / masuk 24j `0`, kandidat `0`, komponen `himawari=ok, otsu_b01=ok, firms=ok, open_meteo=ok`.
  - **Kalteng** (`terkini_kalteng.json`, umur `25.5` menit): scene `2026-12-18T02:50:00Z`, latensi `18.99` menit, fraksi area asap `0.314538`, hotspot mentah `55` / masuk 24j `55`, kandidat `0`, komponen `himawari=ok, otsu_b01=ok, firms=ok, open_meteo=ok`.
- **Bukti log bersih dari kunci:** `grep -Fc -- "$FIRMS_MAP_KEY"` pada `/var/log/upwind/*.log` dan `journalctl -u upwind-terkini` masing-masing menghasilkan **`0`**.
- **Pembersihan HSD mentah (`/var/lib/upwind/terkini_raw`):** ukuran `736M` (`36` berkas), **`0` berkas** berumur `> 180` menit.

---

## 6. Jaringan, Akses, & Pembaruan
- **Antarmuka:** `eth0` `172.18.129.20/20`, `tailscale0` `100.81.25.73/32`
- **URL lokal host Windows:** `http://172.18.129.20:8082/` (karena NAT WSL2, tidak dapat dijangkau langsung dari perangkat lain di LAN fisik tanpa *port forwarding* di Windows)
- **URL Tailscale:** `http://100.81.25.73:8082/`
- **Skrip deploy di `/home/tarica/upwind-deploy/`:**
  - `jalankan_terkini.sh` — pembungkus `flock -n /var/lock/upwind-terkini.lock`, `timeout 25m` per wilayah (`riau` lalu `kalteng`), pembaruan atomik `.tmp_*` -> `terkini_<w>.json` + `terkini.json`, pembersihan `terkini_raw > 180m`.
  - `perbarui.sh` — pembaruan antar-tag dengan pengecekan `git status --porcelain --untracked-files=no`, `git restore web/tsconfig.tsbuildinfo`, build `web/dist`, `nginx -t && systemctl reload nginx`, dan rollback otomatis bila `curl` gagal.
  - `pasang_root.sh` & `perbaiki_nginx.sh` — skrip konfigurasi root (`nginx` port `8082`, `server_tokens off`, `autoindex off`, `Cache-Control: no-store` pada `/hulu/terkini`, `systemd`, `logrotate`).

---

## 7. Penyimpangan
1. Port nginx memakai **`8082`** (bukan `8080`) karena `8080` dipakai kontainer Docker `marvelous_martin-main_app-1`.
2. `.venv` dilengkapi `requests`, `scipy`, `matplotlib`, dan `torch` (CPU) di luar `requirements.txt` agar `jalankan_terkini.py` dan `pytest` dapat berjalan.
3. `jalankan_terkini.sh` menambahkan `--raw-dir /var/lib/upwind/terkini_raw` agar tidak memakai bawaan `D:\upwind_data` di `pipeline/config.py`.
4. `chmod o+x /home/tarica` diterapkan agar `www-data` dapat mengakses `/home/tarica/upwind/web/dist`.
5. Pada nginx digunakan `alias /var/lib/upwind/hulu/terkini;` (tanpa garis miring akhir) agar `location ^~ /hulu/terkini` memetakan `/hulu/terkini_*.json` ke `/var/lib/upwind/hulu/terkini_*.json`.
6. Perintah `sudo` disatukan ke `pasang_root.sh` dan `perbaiki_nginx.sh` untuk dijalankan oleh pengguna karena `sudo` memerlukan kata sandi interaktif.
