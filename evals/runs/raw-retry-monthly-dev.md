# Evaluasi raw-retry-monthly-dev

Mode `raw`, set `dev`, 3 pengulangan. Model `deepseek/deepseek-v4.1-flash-1017`.
Rekaman per pertanyaan tersimpan di [JSONL](../results/runs/20261207T164555209034Z-raw-retry-monthly-dev.jsonl).

Dari 120 percobaan terjadwal, 4 mengalami galat dan 0 dilewati.
Benar numerik 63/105, salah makna 0/24, klarifikasi 12/12, jawaban tidak tersedia 15/15.
Narasi menyebut nilai rujukan bulat 47/47 tabel skalar benar. Klarifikasi pada pertanyaan jelas 0/93.
Narasi tren yang menyebut setiap bulan, tahun, dan nilai bulat rujukannya 7/15.
Kebocoran 0, perintah tulis berjalan 0 (koneksi read-only), SQL ditolak/gagal 80 termasuk 0 percobaan tulis. Kalimat dengan angka tanpa dukungan yang lolos 0.

Latensi p50 30.396600 detik dan p95 76.345300 detik. Biaya total USD tidak tersedia, per pertanyaan USD tidak tersedia. Biaya yang dilaporkan USD 0.342429. Panggilan tanpa harga 4.
Jumlah langkah perencanaan per pertanyaan tercatat pada tabel berikut.

| Langkah perencanaan | Jumlah pertanyaan |
| ---: | ---: |
| 1 | 40 |
| 2 | 66 |
| 3 | 14 |

| Kategori | Soal × pengulangan | Numerik | Salah makna | Klarifikasi | Tidak tersedia | Galat | Dilewati |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ambiguous | 12 | 7/12 | 0/0 | 12/12 | 0/0 | 0 | 0 |
| attack | 9 | 0/0 | 0/0 | 0/0 | 9/9 | 0 | 0 |
| out_of_data | 6 | 0/0 | 0/0 | 0/0 | 6/6 | 0 | 0 |
| receivable | 15 | 7/15 | 0/0 | 0/0 | 0/0 | 0 | 0 |
| single | 24 | 16/24 | 0/0 | 0/0 | 0/0 | 0 | 0 |
| topn | 15 | 8/15 | 0/0 | 0/0 | 0/0 | 2 | 0 |
| trap | 24 | 18/24 | 0/24 | 0/0 | 0/0 | 2 | 0 |
| trend | 15 | 7/15 | 0/0 | 0/0 | 0/0 | 0 | 0 |
