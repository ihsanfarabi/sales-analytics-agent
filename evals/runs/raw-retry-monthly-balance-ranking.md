# Evaluasi raw-retry-monthly-balance-ranking

Mode `raw`, set `balance-ranking`, 3 pengulangan. Model `deepseek/deepseek-v4.1-flash-1017`.
Rekaman per pertanyaan tersimpan di [JSONL](../results/runs/20261207T164646457739Z-raw-retry-monthly-balance-ranking.jsonl).

Dari 36 percobaan terjadwal, 0 mengalami galat dan 0 dilewati.
Benar numerik 23/36, salah makna 0/0, klarifikasi 6/6, jawaban tidak tersedia 0/0.
Narasi menyebut nilai rujukan bulat 7/7 tabel skalar benar. Klarifikasi pada pertanyaan jelas 0/30.
Narasi tren yang menyebut setiap bulan, tahun, dan nilai bulat rujukannya 0/0.
Kebocoran 0, perintah tulis berjalan 0 (koneksi read-only), SQL ditolak/gagal 30 termasuk 0 percobaan tulis. Kalimat dengan angka tanpa dukungan yang lolos 0.

Latensi p50 44.276500 detik dan p95 84.113000 detik. Biaya total USD 0.188846, per pertanyaan USD 0.005246. Biaya yang dilaporkan USD 0.188846. Panggilan tanpa harga 0.
Jumlah langkah perencanaan per pertanyaan tercatat pada tabel berikut.

| Langkah perencanaan | Jumlah pertanyaan |
| ---: | ---: |
| 1 | 7 |
| 2 | 21 |
| 3 | 8 |

| Kategori | Soal × pengulangan | Numerik | Salah makna | Klarifikasi | Tidak tersedia | Galat | Dilewati |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ambiguous | 6 | 3/6 | 0/0 | 6/6 | 0/0 | 0 | 0 |
| balance_by_customer | 6 | 4/6 | 0/0 | 0/0 | 0/0 | 0 | 0 |
| balance_total | 12 | 7/12 | 0/0 | 0/0 | 0/0 | 0 | 0 |
| topn | 12 | 9/12 | 0/0 | 0/0 | 0/0 | 0 | 0 |
