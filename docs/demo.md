# Skrip demo dan checklist pengumpulan

## Persiapan (sebelum demo)

```bash
cp .env.example .env     # isi SHARED_SECRET, CIPHER, KEY_BITS
docker compose build     # build pertama butuh internet: lakukan sebelum demo agar image ter-cache
docker compose up -d
docker compose ps        # mosquitto, m03 healthy; m01, m02 Up
docker compose run --rm tests
bash scripts/smoke.sh
```

Siapkan juga hasil benchmark (`results/summary.csv`, `compute.png`, `transmission.png`) dari mesin yang
sama dengan yang dipakai demo. Jika user belum boleh memakai Docker tanpa `sudo` (seperti di VM), tambahkan
`sudo` di depan setiap perintah `docker` dan `bash scripts/smoke.sh`.

## Alur demo (±5 menit)

1. **Arsitektur.** Tunjukkan diagram di README: 3 node, MQTT M01↔M02, REST ke M03, semua ciphertext.
2. **Halaman M03** (`http://127.0.0.1:5000/`): `T1`, `T2`, `Td`, `Tf`, auto-refresh tiap 2 detik.
   Jelaskan: `|Td| >= 5` menampilkan error dan `Tf = 0`.
3. **Log node:** `docker compose logs -f m01 m02` menunjukkan pengiriman suhu terenkripsi.
4. **Perintah M01 → M02:** `docker compose attach m01`, ketik `INC02` lalu Enter. M02 menjawab di log
   (`k` naik 0,2) dan M01 mencetak ack. Ketik `HELLO` untuk menunjukkan perintah tidak dikenal ditolak.
5. **Bukti ciphertext di jalur MQTT:**
   ```bash
   docker compose exec -T mosquitto mosquitto_sub -v -t 'kkd/#' -C 2 -W 10
   ```
   (kirim satu perintah dari M01 saat perintah ini berjalan). Payload berupa base64 acak, teks perintah tidak terbaca.
6. **Bukti penolakan pesan palsu:**
   ```bash
   curl -s -w '\nHTTP %{http_code}\n' -X POST -H 'Content-Type: application/json' -d '{"s":"M01","n":1,"t":40}' http://127.0.0.1:5000/api/v1/sensor
   ```
   Jawaban: HTTP 400. Pesan plaintext atau yang diubah satu byte ditolak.
7. **Ganti cipher:** ubah `CIPHER=speck` (dan/atau `KEY_BITS=256`) di `.env`, jalankan `docker compose up -d`,
   tunjukkan log `M01 up: cipher=speck key=...`.
8. **Hasil performa:** tampilkan tabel/grafik dari `results/`, sebutkan keterbatasan di
   [architecture.md](architecture.md#pengukuran-performa).

## Checklist file presentasi (PDF)

- [ ] Nama dan NIM
- [ ] Diagram arsitektur dan penjelasan tiap node
- [ ] Hasil evaluasi: delay transmisi dan delay komputasi (50/100/150/200/250 byte, ≥ 2 ukuran kunci)
- [ ] Keterbatasan pengukuran (satu host Docker, AES library vs Speck pure Python)
- [ ] Asumsi dan penyimpangan ([assumptions.md](assumptions.md))
- [ ] Jelaskan bahwa M01 → M03 memakai REST (mengikuti diagram), walau teks slide M01 menyebut MQTT
- [ ] **Link video YouTube** demo (diunggah sebagai *unlisted*)

## Kemungkinan pertanyaan QnA

- Kenapa CTR dan bukan CBC? Panjang ciphertext sama, tanpa padding, hanya butuh fungsi enkripsi blok.
- Kenapa perlu HMAC jika sudah ada enkripsi? CTR tidak menjamin integritas: bit ciphertext yang diubah
  mengubah plaintext tepat di bit yang sama.
- Apa yang terjadi jika nonce berulang? Dua ciphertext di-XOR membocorkan XOR kedua plaintext.
- Kenapa Speck lambat di sini? Pure Python vs library C. Pada perangkat ringan, Speck dirancang efisien.
- Kenapa delay MQTT sempat ±50 ms? Nagle + delayed ACK; diperbaiki dengan `TCP_NODELAY`.
