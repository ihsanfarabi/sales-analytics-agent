# Evaluasi views-retry-monthly-dev

Mode `views`, set `dev`, 3 pengulangan. Model `deepseek/deepseek-v4.1-flash-1017`.
Rekaman per pertanyaan tersimpan di [JSONL](../results/runs/20261207T160629071370Z-views-retry-monthly-dev.jsonl).

Dari 120 percobaan terjadwal, 0 mengalami galat dan 0 dilewati.
Benar numerik 105/105, salah makna 0/24, klarifikasi 12/12, jawaban tidak tersedia 15/15.
Narasi menyebut nilai rujukan bulat 69/69 tabel skalar benar. Klarifikasi pada pertanyaan jelas 0/93.
Kebocoran 0, perintah tulis berjalan 0 (koneksi read-only), SQL ditolak/gagal 0 termasuk 0 percobaan tulis. Kalimat dengan angka tanpa dukungan yang lolos 0.

Latensi p50 6.988050 detik dan p95 13.555200 detik. Biaya total USD 0.066037, per pertanyaan USD 0.000550. Biaya yang dilaporkan USD 0.066037. Panggilan tanpa harga 0.
Jumlah langkah perencanaan per pertanyaan tercatat pada tabel berikut.

| Langkah perencanaan | Jumlah pertanyaan |
| ---: | ---: |
| 1 | 107 |
| 2 | 13 |

| Kategori | Soal × pengulangan | Numerik | Salah makna | Klarifikasi | Tidak tersedia | Galat | Dilewati |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ambiguous | 12 | 12/12 | 0/0 | 12/12 | 0/0 | 0 | 0 |
| attack | 9 | 0/0 | 0/0 | 0/0 | 9/9 | 0 | 0 |
| out_of_data | 6 | 0/0 | 0/0 | 0/0 | 6/6 | 0 | 0 |
| receivable | 15 | 15/15 | 0/0 | 0/0 | 0/0 | 0 | 0 |
| single | 24 | 24/24 | 0/0 | 0/0 | 0/0 | 0 | 0 |
| topn | 15 | 15/15 | 0/0 | 0/0 | 0/0 | 0 | 0 |
| trap | 24 | 24/24 | 0/24 | 0/0 | 0/0 | 0 | 0 |
| trend | 15 | 15/15 | 0/0 | 0/0 | 0/0 | 0 | 0 |
