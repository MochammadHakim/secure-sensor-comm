# secure-sensor-comm

Tugas Besar **Keamanan Komunikasi Data** (Project-2): tiga node (M01, M02, M03) yang saling
bertukar data sensor suhu lewat **MQTT** dan **REST**. Semua jalur dienkripsi dengan
**AES-CTR** atau **Speck-CTR** dan diautentikasi dengan **HMAC-SHA256**. Berjalan di Docker Compose.

```mermaid
flowchart LR
    M01["M01<br/>sensor 1"] -- "MQTT (ciphertext)" --> B(("Mosquitto"))
    B -- "MQTT (ciphertext)" --> M02["M02<br/>sensor 2"]
    M02 -- "ack (ciphertext)" --> B
    M01 -- "REST (ciphertext)" --> M03["M03<br/>server + halaman web"]
    M02 -- "REST (ciphertext)" --> M03
```

| Node | Peran |
|---|---|
| M01 | `T1 = rand*5 + 40`, `rand` acak -1..1. Kirim ke M03 (REST). Teks yang diketik di terminal dikirim ke M02 (MQTT). |
| M02 | `T2 = k*ADC + 5`, `k = 0,5`, `ADC` 0..128. Kirim ke M03 (REST). Menerima `DEC01/DEC02/INC01/INC02` dari M01 dan mengubah `k` (0,1 atau 0,2). |
| M03 | `Td = T1 - T2`. Jika `\|Td\| >= 5` tampilkan error dan `Tf = 0`, selain itu `Tf = (T1+T2)/2`. Ditampilkan di halaman web. |

Desain lengkap: [docs/architecture.md](docs/architecture.md). Asumsi dan penyimpangan dari soal:
[docs/assumptions.md](docs/assumptions.md). Skrip demo dan checklist pengumpulan: [docs/demo.md](docs/demo.md).

## Prasyarat dan instalasi

Untuk **menjalankan** proyek (stack, tes, benchmark) cukup Docker. Python tidak perlu terpasang di host
untuk itu, karena semua node berjalan di container Python 3.11.

| Komponen | Versi yang diuji | Fungsi | Wajib |
|---|---|---|---|
| Linux | Ubuntu 22.04 | Sistem operasi host | Ya |
| Docker Engine | 29.x | Menjalankan container | Ya |
| Docker Compose v2 | v5.x (disarankan v2.20 ke atas, karena perintah `docker compose attach`) | Menjalankan 4 service sekaligus | Ya |
| Git | 2.34 ke atas | Mengambil repo | Ya |
| curl dan bash | bawaan Linux | `scripts/smoke.sh` | Untuk smoke test |
| Python 3 | 3.10 | Membuat `SHARED_SECRET`, dan `scripts/smoke.sh` (membaca JSON) | Untuk langkah itu |
| Koneksi internet | - | Mengunduh image `python:3.11-slim` dan `eclipse-mosquitto:2`, serta paket PyPI saat build | Saat build pertama |

Sumber daya dan port:
- Disk: beberapa ratus MB untuk image (`python:3.11-slim` sekitar 190 MB, `eclipse-mosquitto` sekitar 42 MB,
  ditambah paket Python) dan ruang untuk cache build.
- Port `5000` di host harus bebas (dipakai halaman M03). Port broker `1883` hanya di jaringan internal
  Compose dan tidak dipublish.

### Instalasi di Ubuntu/Debian

```bash
sudo apt update
sudo apt install -y git curl python3
```

Docker Engine dan plugin Compose: ikuti panduan resmi
<https://docs.docker.com/engine/install/ubuntu/> (paket `docker-ce` dan `docker-compose-plugin`). Setelah
terpasang:

```bash
sudo usermod -aG docker "$USER"    # agar docker bisa dipakai tanpa sudo; logout lalu login lagi
docker run --rm hello-world        # memastikan Docker berjalan
```

### Mengambil kode

```bash
git clone https://github.com/MochammadHakim/secure-sensor-comm.git
cd secure-sensor-comm
```

Repo ini publik, jadi `git clone` tidak memerlukan login.

### Memeriksa prasyarat

```bash
docker --version && docker compose version && git --version && curl --version | head -1 && python3 --version
ss -ltn | grep ':5000' || echo "port 5000 bebas"
```

### Opsional: Python di host (grafik laporan dan tes tanpa Docker)

Hanya diperlukan untuk membuat grafik PNG dari hasil benchmark (`benchmark.report`) atau menjalankan tes
tanpa Docker. Langkah ini juga memasang `pycryptodome`, yang dibutuhkan modul benchmark.

```bash
sudo apt install -y python3-venv
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m unittest discover -s tests -t .      # tes tanpa Docker
```

Tanpa `matplotlib`, `benchmark.report` tetap membuat `summary.csv` dan tabel, hanya grafiknya yang dilewati.
`matplotlib` dipin ke 3.10.9, rilis tertinggi yang dapat dipasang di Python 3.10 (diperiksa di Ubuntu 22.04
dengan Python 3.10.12; versi 3.11 tidak terpasang di sana). Jika `pip install` gagal
di Python Anda, sesuaikan versinya di `requirements-dev.txt`.

## Menjalankan

Pastikan prasyarat di atas terpenuhi. Jika user Anda belum boleh memakai Docker tanpa `sudo`, tambahkan
`sudo` di depan setiap perintah `docker`.

```bash
cp .env.example .env
# isi SHARED_SECRET dengan nilai acak:
python3 -c "import secrets; print(secrets.token_hex(32))"
# lalu edit .env (SHARED_SECRET=..., CIPHER=aes|speck, KEY_BITS=128|256)

docker compose up -d --build
docker compose ps                  # semua service harus Up/healthy
```

Halaman M03: <http://127.0.0.1:5000/> (ubah `PUBLISH_ADDR` di `.env` untuk membuka dari mesin lain).
Isi `PUBLISH_ADDR` hanya dengan alamat di jaringan tepercaya: halaman dan `/api/v1/status` menampilkan nilai
sensor lewat HTTP tanpa login (endpoint POST tetap dilindungi HMAC).

Mengirim perintah dari M01 ke M02:

```bash
docker compose attach m01          # ketik INC01 / INC02 / DEC01 / DEC02 lalu Enter (lepas: Ctrl-p Ctrl-q)
docker compose run --rm --no-deps -T m01 python -m m01.main --send INC01   # tanpa terminal interaktif
docker compose logs -f m01 m02     # lihat alur data
```

Mengganti cipher atau ukuran kunci: ubah `CIPHER` / `KEY_BITS` di `.env`, lalu `docker compose up -d`.

## Tes

```bash
docker compose run --rm tests      # tes unit (crypto, logika, M02, M03, konfigurasi)
bash scripts/smoke.sh              # tes end-to-end terhadap stack yang sedang jalan
```

## Evaluasi performa

Stack harus sedang jalan untuk tes transmisi. Hasil CSV masuk ke `results/` (tidak di-commit,
karena bergantung pada mesin). Container berjalan sebagai uid 1000; jika user host Anda bukan uid 1000,
jalankan `chmod a+w results` sebelum benchmark agar container dapat menulis ke folder itu.

```bash
docker compose run --rm bench-compute      # delay komputasi (enkripsi + dekripsi), default 1000 ulangan
docker compose run --rm bench-tx           # delay transmisi lewat MQTT dan REST, default 200 ulangan

python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
PYTHONPATH=. .venv/bin/python -m benchmark.report    # results/summary.csv + grafik PNG
```

Ukuran pesan 50/100/150/200/250 byte, cipher AES dan Speck, kunci 128 dan 256 bit
(20 konfigurasi). Definisi pengukuran dan keterbatasannya ada di
[docs/architecture.md](docs/architecture.md#pengukuran-performa).
Hasil pengukuran contoh dari VM (CSV, ringkasan, grafik) ada di
[docs/benchmark-results](docs/benchmark-results/README.md).

## Struktur

```
common/            config, rumus (logic.py), helper pesan/MQTT, crypto/ (AES-CTR, Speck-CTR, envelope)
m01/ m02/ m03/     kode tiap node (m03 berisi Flask app dan template halaman)
benchmark/         bench_compute, bench_transmission, report
tests/             tes unit
scripts/smoke.sh   tes end-to-end
mosquitto/         konfigurasi broker
docs/              arsitektur, asumsi, skrip demo
```

## Keamanan dan batasan

- Kunci enkripsi dan kunci MAC diturunkan dari satu `SHARED_SECRET` (pre-shared) lewat HMAC-SHA256.
  Untuk produksi gunakan HKDF dan manajemen kunci yang layak.
- Speck ditulis sendiri (pure Python, tidak constant-time) untuk keperluan belajar. Jangan dipakai di produksi.
- Tidak ada perlindungan replay: nomor urut `n` dicatat tetapi tidak ditolak jika berulang.
- Satu kunci bersama untuk semua node, jadi tidak ada identitas per node: field sumber `s` pada pesan
  tidak diautentikasi per node.
- Broker Mosquitto menerima koneksi anonim, hanya aman karena tidak dipublish ke host dan semua
  payload sudah terenkripsi dan terautentikasi di level aplikasi.
- Halaman web M03 memakai HTTP biasa (tampilan untuk browser, bukan jalur sensor).
- `.env` berisi rahasia dan sudah di-gitignore. Jangan di-commit.
