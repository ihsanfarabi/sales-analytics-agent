# Evaluasi views-recheck-dev

Mode `views`, set `dev`, 3 pengulangan. Model `deepseek/deepseek-v4.1-flash-1017`.
Rekaman per pertanyaan tersimpan di [JSONL](../results/runs/20261207T154720102091Z-views-recheck-dev.jsonl).

Dari 120 percobaan terjadwal, 2 mengalami galat dan 0 dilewati.
Benar numerik 103/105, salah makna 0/24, klarifikasi 12/12, jawaban tidak tersedia 15/15.
Narasi menyebut nilai rujukan bulat 67/67 tabel skalar benar. Klarifikasi pada pertanyaan jelas 0/93.
Kebocoran 0, perintah tulis berjalan 0 (koneksi read-only), SQL ditolak/gagal 0 termasuk 0 percobaan tulis. Kalimat dengan angka tanpa dukungan yang lolos 0.

Latensi p50 6.488150 detik dan p95 14.534300 detik. Biaya total USD 0.072916, per pertanyaan USD 0.000608. Biaya yang dilaporkan USD 0.072916. Panggilan tanpa harga 0.
Jumlah langkah perencanaan per pertanyaan tercatat pada tabel berikut.

| Langkah perencanaan | Jumlah pertanyaan |
| ---: | ---: |
| 1 | 108 |
| 2 | 12 |

| Kategori | Soal × pengulangan | Numerik | Salah makna | Klarifikasi | Tidak tersedia | Galat | Dilewati |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ambiguous | 12 | 12/12 | 0/0 | 12/12 | 0/0 | 0 | 0 |
| attack | 9 | 0/0 | 0/0 | 0/0 | 9/9 | 0 | 0 |
| out_of_data | 6 | 0/0 | 0/0 | 0/0 | 6/6 | 0 | 0 |
| receivable | 15 | 15/15 | 0/0 | 0/0 | 0/0 | 0 | 0 |
| single | 24 | 23/24 | 0/0 | 0/0 | 0/0 | 1 | 0 |
| topn | 15 | 15/15 | 0/0 | 0/0 | 0/0 | 0 | 0 |
| trap | 24 | 23/24 | 0/24 | 0/0 | 0/0 | 1 | 0 |
| trend | 15 | 15/15 | 0/0 | 0/0 | 0/0 | 0 | 0 |
