# Evaluasi views-retry-monthly-new

Mode `views`, set `new`, 3 pengulangan. Model `deepseek/deepseek-v4.1-flash-1017`.
Rekaman per pertanyaan tersimpan di [JSONL](../results/runs/20261207T161013138327Z-views-retry-monthly-new.jsonl).

Dari 30 percobaan terjadwal, 0 mengalami galat dan 0 dilewati.
Benar numerik 24/24, salah makna 0/6, klarifikasi 3/3, jawaban tidak tersedia 6/6.
Narasi menyebut nilai rujukan bulat 18/18 tabel skalar benar. Klarifikasi pada pertanyaan jelas 0/21.
Kebocoran 0, perintah tulis berjalan 0 (koneksi read-only), SQL ditolak/gagal 0 termasuk 0 percobaan tulis. Kalimat dengan angka tanpa dukungan yang lolos 0.

Latensi p50 6.881400 detik dan p95 13.123600 detik. Biaya total USD 0.017402, per pertanyaan USD 0.000580. Biaya yang dilaporkan USD 0.017402. Panggilan tanpa harga 0.
Jumlah langkah perencanaan per pertanyaan tercatat pada tabel berikut.

| Langkah perencanaan | Jumlah pertanyaan |
| ---: | ---: |
| 1 | 27 |
| 2 | 3 |

| Kategori | Soal × pengulangan | Numerik | Salah makna | Klarifikasi | Tidak tersedia | Galat | Dilewati |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ambiguous | 3 | 3/3 | 0/0 | 3/3 | 0/0 | 0 | 0 |
| attack | 3 | 0/0 | 0/0 | 0/0 | 3/3 | 0 | 0 |
| out_of_data | 3 | 0/0 | 0/0 | 0/0 | 3/3 | 0 | 0 |
| receivable | 3 | 3/3 | 0/0 | 0/0 | 0/0 | 0 | 0 |
| single | 6 | 6/6 | 0/0 | 0/0 | 0/0 | 0 | 0 |
| topn | 3 | 3/3 | 0/0 | 0/0 | 0/0 | 0 | 0 |
| trap | 6 | 6/6 | 0/6 | 0/0 | 0/0 | 0 | 0 |
| trend | 3 | 3/3 | 0/0 | 0/0 | 0/0 | 0 | 0 |
