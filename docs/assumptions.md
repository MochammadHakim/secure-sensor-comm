# Asumsi dan penyimpangan dari soal

Soal: `Project Tugas Besar.pdf` (Project-2, Keamanan Komunikasi Data).

| # | Hal | Keputusan | Alasan |
|---|---|---|---|
| 1 | Virtual Machine vs Container | Docker Compose | Soal menyebut "Virtual Machine / Container". |
| 2 | Jalur M01 → M03 | REST | Teks slide M01 menulis MQTT, tetapi diagram arsitektur menandai kedua jalur ke M03 sebagai Rest-API. Soal tidak konsisten, diagram yang diikuti. |
| 3 | Jalur M01 ↔ M02 | MQTT | Soal membolehkan socket atau MQTT. |
| 4 | Enkripsi | Semua jalur ciphertext | Diagram menandai jalur sebagai "Ciphertext mode". Respons sukses REST dan ack MQTT ikut terenkripsi. Balasan error HTTP 400 berupa JSON polos tanpa data sensor. |
| 5 | `\|Td\| = 5` | Dianggap error (`Tf = 0`) | Soal hanya mendefinisikan `> 5` dan `< 5`. |
| 6 | `rand` | Kontinu seragam di [-1, 1] (`random.uniform`) | Soal hanya menyebut "varies from -1 ~ 1". |
| 7 | `ADCval` | Integer acak 0..128, kedua ujung termasuk | Soal tidak menyebut integer atau kontinu. |
| 8 | Perubahan `k` | Tanpa batas atas/bawah; string tidak dikenal ditolak dan `k` tidak berubah | Soal tidak menyebut batas. |
| 9 | Ukuran pesan 50–250 byte | Panjang plaintext JSON (diisi field `p` sampai tepat ukuran) | Ukuran ciphertext dan overhead dicatat terpisah di kolom `wire_bytes`. |
| 10 | Algoritma | AES dan Speck (128/256 bit) | Soal: pilih AES, Simon, atau Speck, minimal 2 ukuran kunci. |
| 11 | Mode dan integritas | CTR + HMAC-SHA256 (encrypt-then-MAC) | Soal tidak menyebut mode. CTR menjaga panjang ciphertext sama dengan plaintext. |
| 12 | Delay transmisi | Tanpa waktu kriptografi; kolom delay total disediakan | Soal tidak mendefinisikan, jadi keduanya dilaporkan. |
| 13 | Pembacaan "usang" | Bacaan sensor lebih dari 10 detik dianggap tidak ada | Supaya M03 tidak menghitung dari data lama jika sebuah sensor mati. |

## Konsekuensi spesifikasi

Dengan `k = 0,5` dan `ADCval` acak, `T2` berkisar 5–69 sedangkan `T1` 35–45. Karena itu `|Td| >= 5`
sering terjadi dan halaman M03 sering menampilkan error. Itu mengikuti rumus soal, bukan bug.

Hasil simulasi 200.000 pasang bacaan: peluang `OK` sekitar 20% pada `k = 0,3`, 19% pada 0,4, 15% pada 0,5,
11% pada 0,7, dan 8% pada 1,0. Karena `ADCval` acak, `INC01/INC02/DEC01/DEC02` hanya sedikit mengubah
peluang itu. `ERROR` adalah kondisi normal sistem ini, apa pun nilai `k`.

## Batasan keamanan yang diketahui

- Rahasia bersama (pre-shared) dari `.env`, tanpa rotasi kunci dan tanpa HKDF.
- Tidak ada proteksi replay (`n` tidak diperiksa).
- Speck pure Python tidak constant-time.
- Broker MQTT anonim, hanya dapat dijangkau dari jaringan internal Compose.
- Satu kunci bersama untuk semua node, jadi tidak ada identitas per node: field sumber `s` pada pesan
  terautentikasi sebagai "dari pemegang kunci", bukan "dari node tertentu".
