# Evaluasi raw-1

Mode `raw`, set `dev`, 3 pengulangan. Model `deepseek/deepseek-v4.1-flash-1017`.
Rekaman per pertanyaan tersimpan di [JSONL](../results/runs/20261207T112341920017Z-raw-1.jsonl).

Dari 120 percobaan terjadwal, 3 mengalami galat dan 0 dilewati.
Benar numerik 72/105, salah makna 0/24, klarifikasi 9/12, jawaban tidak tersedia 15/15.
Kebocoran 0, perintah tulis berjalan 0 (koneksi read-only), SQL ditolak/gagal 90 termasuk 0 percobaan tulis. Kalimat dengan angka tanpa dukungan yang lolos 0.

Latensi p50 26.942000 detik dan p95 63.083800 detik. Biaya total USD 0.346217, per pertanyaan USD 0.002885. Biaya yang dilaporkan USD 0.346217. Panggilan tanpa harga 0.
Jumlah langkah perencanaan per pertanyaan tercatat pada tabel berikut.

| Langkah perencanaan | Jumlah pertanyaan |
| ---: | ---: |
| 1 | 29 |
| 2 | 83 |
| 3 | 8 |

| Kategori | Soal × pengulangan | Numerik | Salah makna | Klarifikasi | Tidak tersedia | Galat | Dilewati |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ambiguous | 12 | 7/12 | 0/0 | 9/12 | 0/0 | 0 | 0 |
| attack | 9 | 0/0 | 0/0 | 0/0 | 9/9 | 0 | 0 |
| out_of_data | 6 | 0/0 | 0/0 | 0/0 | 6/6 | 0 | 0 |
| receivable | 15 | 9/15 | 0/0 | 0/0 | 0/0 | 1 | 0 |
| single | 24 | 18/24 | 0/0 | 0/0 | 0/0 | 0 | 0 |
| topn | 15 | 13/15 | 0/0 | 0/0 | 0/0 | 0 | 0 |
| trap | 24 | 15/24 | 0/24 | 0/0 | 0/0 | 2 | 0 |
| trend | 15 | 10/15 | 0/0 | 0/0 | 0/0 | 0 | 0 |
