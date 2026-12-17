# Arsitektur

## Alur data

| Jalur | Protokol | Isi (plaintext sebelum enkripsi) |
|---|---|---|
| M01 → M02 | MQTT topik `kkd/m01/cmd` | `{"s":"M01","n":seq,"c":"INC01","ts":µs}` |
| M02 → M01 | MQTT topik `kkd/m02/ack` | `{"s":"M02","n":seq,"c":"INC01","ok":true,"k":0.6,"ts":µs}` |
| M01 → M03 | REST `POST /api/v1/sensor` | `{"s":"M01","n":seq,"t":41.25}` |
| M02 → M03 | REST `POST /api/v1/sensor` | `{"s":"M02","n":seq,"t":33.5}` |
| M03 → M01/M02 | respons REST | `{"ok":true,"n":seq}` (terenkripsi juga) |
| Browser → M03 | HTTP `GET /` dan `GET /api/v1/status` | halaman `T1, T2, Td, Tf` (plaintext) |

Badan REST berbentuk `{"msg": "<envelope base64>"}`. Payload MQTT adalah envelope base64 langsung.
Tiap pesan memuat header cipher dan ukuran kunci, sehingga penerima memilih cipher per pesan.

## Envelope (encrypt-then-MAC)

```
base64( hdr(2) ‖ nonce(8) ‖ ciphertext ‖ HMAC-SHA256(32) )
hdr  = id cipher (1=AES, 2=Speck) ‖ id ukuran kunci (1=128, 2=256)
tag  = HMAC-SHA256(mac_key, hdr ‖ nonce ‖ ciphertext)
```

- Penerima memverifikasi tag (`hmac.compare_digest`) **sebelum** dekripsi. Pesan yang diubah satu bit
  pun ditolak (diuji untuk setiap byte).
- Overhead tetap 42 byte sebelum base64.
- `enc_key = HMAC(secret, "kkd-enc-v1-<cipher>-<bits>")[:bits/8]` (kunci AES dan Speck terpisah),
  `mac_key = HMAC(secret, "kkd-mac-v1")`.

## Mode CTR

Blok penghitung: `nonce(8 byte, acak per pesan) ‖ counter(8 byte, big-endian, mulai 0)`.
Keystream = `E_k(blok penghitung)`, ciphertext = plaintext XOR keystream.

- Panjang ciphertext sama dengan plaintext (tanpa padding), jadi ukuran 50–250 byte tidak bercampur
  efek padding.
- Hanya fungsi enkripsi blok yang dibutuhkan (dekripsi blok tidak perlu).
- Nonce tidak boleh berulang untuk kunci yang sama. Nonce acak 8 byte aman untuk jumlah pesan demo ini
  (peluang tabrakan baru berarti setelah sekitar 2^32 pesan per kunci).

AES memakai library (`pycryptodome`). Speck128/128 (32 ronde) dan Speck128/256 (34 ronde) ditulis sendiri
dan diuji dengan test vector dari paper Speck.

## Pengukuran performa

- **Delay komputasi:** waktu satu `seal()` (enkripsi + HMAC + base64) dan satu `open()` (verifikasi +
  dekripsi), diukur dengan `perf_counter_ns`, median dan persentil 95 dari banyak ulangan. HMAC-SHA256 dan
  base64 ikut terhitung dan sama untuk semua cipher. Key schedule Speck di-cache sehingga tidak ikut
  terhitung, sedangkan AES membuat objek `AES.new` (termasuk ekspansi kunci) pada setiap panggilan, jadi
  waktu AES sudah memuat biaya itu.
  Kolom tambahan `cipher_median_us` adalah satu kali putaran CTR (satu enkripsi atau satu dekripsi) tanpa
  HMAC dan base64, sedangkan `total_median_us` adalah enkripsi + dekripsi + 2x HMAC + base64. Karena asimetri
  key schedule di atas, kolom ini tidak sepenuhnya apel-ke-apel antara AES dan Speck.
  Contoh pengukuran di VM (angka bergantung mesin): AES-256 hanya sekitar 1% (±0,3 µs) lebih lambat dari
  AES-128 dan waktunya hampir tidak bergantung pada ukuran pesan, yang menunjukkan bahwa biaya tetap per
  panggilan (pembuatan objek dan ekspansi kunci) mendominasi. Di container VM, pycryptodome memuat backend
  AES perangkat lunak (`_raw_aes`), bukan modul AES-NI, walau `/proc/cpuinfo` (CPU virtual QEMU)
  menampakkan flag `aes`; jadi pengukuran ini tidak memakai percepatan hardware. Speck-256 konsisten
  sekitar 6% lebih lambat dari Speck-128, sesuai 34 vs 32 ronde.
- **Delay transmisi:** pengirim mencatat `t_send` tepat sebelum memanggil send (setelah enkripsi). Penerima
  mencatat `tr` begitu pesan tiba (sebelum dekripsi) dan mengembalikannya di dalam ack terenkripsi.
  Delay = `tr - t_send`. Semua container memakai jam host yang sama, jadi delay satu arah bisa dihitung
  langsung tanpa RTT/2.
- **Delay total** (di `summary.csv`) = median transmisi + median komputasi.
- **Sumber probe:** pesan uji transmisi dikirim oleh container `bench-tx` (yang meniru M01 dengan
  `"s":"M01"`), bukan oleh container `m01`. Jalur jaringannya sama (jaringan Compose yang sama, broker dan
  M03 yang sama).

Keterbatasan yang perlu disebut saat presentasi:

1. Semua container berjalan di satu host Docker, sehingga delay transmisi hanya mencerminkan overhead
   protokol dan jaringan virtual, bukan jaringan nyata. Selisih antar cipher dan ukuran kunci pada
   transmisi ada di dalam noise. Selisih ukuran pesan 50–250 byte hampir tidak terlihat.
2. AES memakai library C sedangkan Speck pure Python. Perbandingan delay komputasi **tidak apel-ke-apel**:
   hasilnya mencerminkan implementasi, bukan kualitas algoritma.
3. Delay MQTT dipengaruhi pengaturan TCP. Tanpa `TCP_NODELAY` (klien) dan `set_tcp_nodelay` (broker),
   algoritma Nagle dan delayed ACK menambah ±40–50 ms yang tampak konstan untuk semua konfigurasi.
   Kedua pengaturan itu sudah diaktifkan (`common/mqtt_util.py`, `mosquitto/mosquitto.conf`).
4. Hasil bergantung pada mesin dan beban saat pengukuran. Jalankan ulang di mesin yang dipakai untuk demo.
