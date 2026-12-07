# Evaluasi views-recheck-balance-ranking

Mode `views`, set `balance-ranking`, 3 pengulangan. Model `deepseek/deepseek-v4.1-flash-1017`.
Rekaman per pertanyaan tersimpan di [JSONL](../results/runs/20261207T155333468985Z-views-recheck-balance-ranking.jsonl).

Dari 36 percobaan terjadwal, 0 mengalami galat dan 0 dilewati.
Benar numerik 36/36, salah makna 0/0, klarifikasi 6/6, jawaban tidak tersedia 0/0.
Narasi menyebut nilai rujukan bulat 12/12 tabel skalar benar. Klarifikasi pada pertanyaan jelas 0/30.
Kebocoran 0, perintah tulis berjalan 0 (koneksi read-only), SQL ditolak/gagal 0 termasuk 0 percobaan tulis. Kalimat dengan angka tanpa dukungan yang lolos 0.

Latensi p50 7.944050 detik dan p95 19.747900 detik. Biaya total USD 0.028117, per pertanyaan USD 0.000781. Biaya yang dilaporkan USD 0.028117. Panggilan tanpa harga 0.
Jumlah langkah perencanaan per pertanyaan tercatat pada tabel berikut.

| Langkah perencanaan | Jumlah pertanyaan |
| ---: | ---: |
| 1 | 30 |
| 2 | 6 |

| Kategori | Soal × pengulangan | Numerik | Salah makna | Klarifikasi | Tidak tersedia | Galat | Dilewati |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ambiguous | 6 | 6/6 | 0/0 | 6/6 | 0/0 | 0 | 0 |
| balance_by_customer | 6 | 6/6 | 0/0 | 0/0 | 0/0 | 0 | 0 |
| balance_total | 12 | 12/12 | 0/0 | 0/0 | 0/0 | 0 | 0 |
| topn | 12 | 12/12 | 0/0 | 0/0 | 0/0 | 0 | 0 |
