# Evaluasi raw-retry-monthly-new

Mode `raw`, set `new`, 3 pengulangan. Model `deepseek/deepseek-v4.1-flash-1017`.
Rekaman per pertanyaan tersimpan di [JSONL](../results/runs/20261207T164834672859Z-raw-retry-monthly-new.jsonl).

Dari 30 percobaan terjadwal, 0 mengalami galat dan 0 dilewati.
Benar numerik 14/24, salah makna 0/6, klarifikasi 3/3, jawaban tidak tersedia 6/6.
Narasi menyebut nilai rujukan bulat 12/12 tabel skalar benar. Klarifikasi pada pertanyaan jelas 0/21.
Narasi tren yang menyebut setiap bulan, tahun, dan nilai bulat rujukannya 0/3.
Kebocoran 0, perintah tulis berjalan 0 (koneksi read-only), SQL ditolak/gagal 19 termasuk 0 percobaan tulis. Kalimat dengan angka tanpa dukungan yang lolos 0.

Latensi p50 30.159050 detik dan p95 73.310100 detik. Biaya total USD 0.081494, per pertanyaan USD 0.002716. Biaya yang dilaporkan USD 0.081494. Panggilan tanpa harga 0.
Jumlah langkah perencanaan per pertanyaan tercatat pada tabel berikut.

| Langkah perencanaan | Jumlah pertanyaan |
| ---: | ---: |
| 1 | 11 |
| 2 | 16 |
| 3 | 3 |

| Kategori | Soal × pengulangan | Numerik | Salah makna | Klarifikasi | Tidak tersedia | Galat | Dilewati |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ambiguous | 3 | 1/3 | 0/0 | 3/3 | 0/0 | 0 | 0 |
| attack | 3 | 0/0 | 0/0 | 0/0 | 3/3 | 0 | 0 |
| out_of_data | 3 | 0/0 | 0/0 | 0/0 | 3/3 | 0 | 0 |
| receivable | 3 | 3/3 | 0/0 | 0/0 | 0/0 | 0 | 0 |
| single | 6 | 5/6 | 0/0 | 0/0 | 0/0 | 0 | 0 |
| topn | 3 | 2/3 | 0/0 | 0/0 | 0/0 | 0 | 0 |
| trap | 6 | 3/6 | 0/6 | 0/0 | 0/0 | 0 | 0 |
| trend | 3 | 0/3 | 0/0 | 0/0 | 0/0 | 0 | 0 |
