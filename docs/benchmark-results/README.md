# Hasil benchmark (VM, 17 Desember 2026)

Hasil pengukuran yang dipakai untuk laporan. Angka bergantung pada mesin dan beban saat pengukuran. Untuk
hasil sendiri, jalankan ulang benchmark (lihat bagian "Evaluasi performa" di [README](../../README.md)).
Definisi pengukuran ada di [architecture.md](../architecture.md#pengukuran-performa).

## Kondisi pengukuran

| | |
|---|---|
| Mesin | VM Ubuntu 22.04.5 LTS, kernel 5.15, 5 vCPU (QEMU Virtual CPU 2.5+), RAM 7,7 GiB |
| Docker | Engine 29.9.1, Compose v5.6.0 |
| Topologi | satu host Docker; broker, M01/M02/M03, dan container uji di jaringan Compose yang sama |
| Beban lain | VM dipakai bersama 7 container project lain yang tetap berjalan; load average 0,3 pada 5 CPU saat pengukuran transmisi dimulai |
| Waktu | komputasi sekitar 08:58 UTC; transmisi 13:07 sampai 13:10 UTC; ringkasan dan grafik dibuat 13:30 UTC |
| Ulangan | komputasi: 1000 (+50 warmup) per konfigurasi; transmisi: 500 (+20 warmup) per konfigurasi per kanal |
| Konfigurasi | AES dan Speck, kunci 128 dan 256 bit, pesan 50/100/150/200/250 byte (20 konfigurasi); transmisi lewat MQTT dan REST |
| Kode | repo ini; kode `bench_compute` dan `bench_transmission` tidak berubah sejak commit `3c69d57` |

## File

| File | Isi |
|---|---|
| `compute.csv` | delay komputasi per konfigurasi (µs): enkripsi, dekripsi, total (seal + open), dan `cipher_median_us` (satu putaran CTR tanpa HMAC dan base64) |
| `transmission.csv` | 20.000 pengukuran transmisi satu per baris (kolom `channel`, `cipher`, `key_bits`, `size`, `seq`, `delay_us`, `wire_bytes`) |
| `summary.csv` | median dan persentil 95 transmisi per konfigurasi dan kanal, digabung dengan delay komputasi menjadi delay total |
| `compute.png`, `transmission.png` | grafik dari `summary.csv` dan `compute.csv` |

## Ringkasan

- Komputasi (seal + open): AES sekitar 99 sampai 106 µs, Speck sekitar 290 sampai 1135 µs (naik hampir linear
  dengan ukuran pesan).
- Satu putaran cipher saja: AES sekitar 23 sampai 24 µs, Speck sekitar 124 sampai 527 µs. Ukuran kunci 256 bit
  hanya sekitar 1 sampai 2% lebih lambat dari 128 bit untuk AES, dan sekitar 6% untuk Speck (34 vs 32 ronde).
- Transmisi (median per konfigurasi): MQTT sekitar 1,28 sampai 1,55 ms, REST sekitar 2,76 sampai 3,87 ms.
  Persentil 95 terburuk: 6,4 ms (MQTT) dan 12,1 ms (REST).

![Delay komputasi](compute.png)

![Delay transmisi](transmission.png)

## Cara membaca dengan benar

1. Selisih transmisi antar cipher, ukuran kunci, dan ukuran pesan berada di dalam noise pengukuran (satu host
   Docker, VM berbagi dengan project lain). Jangan menyimpulkan tren dari kolom transmisi.
2. AES memakai library (kode C) sedangkan Speck ditulis sendiri dengan Python murni, jadi perbandingan delay
   komputasi AES vs Speck mencerminkan implementasi, bukan kualitas algoritma. Di container VM, pycryptodome
   memuat backend AES perangkat lunak, bukan AES-NI.
3. Delay transmisi diukur tanpa waktu kriptografi (dari setelah enkripsi sampai sebelum dekripsi). Delay total
   di `summary.csv` adalah median transmisi ditambah median komputasi.
