# Evaluasi raw-retry-monthly-cross-year

Mode `raw`, set `cross-year`, 3 pengulangan. Model `deepseek/deepseek-v4.1-flash-1017`.
Rekaman per pertanyaan tersimpan di [JSONL](../results/runs/20261207T164249937094Z-raw-retry-monthly-cross-year.jsonl).

Dari 15 percobaan terjadwal, 0 mengalami galat dan 0 dilewati.
Benar numerik 11/15, salah makna 0/0, klarifikasi 0/0, jawaban tidak tersedia 0/0.
Narasi menyebut nilai rujukan bulat 0/0 tabel skalar benar. Klarifikasi pada pertanyaan jelas 0/15.
Narasi tren yang menyebut setiap bulan, tahun, dan nilai bulat rujukannya 11/15.
Kebocoran 0, perintah tulis berjalan 0 (koneksi read-only), SQL ditolak/gagal 13 termasuk 0 percobaan tulis. Kalimat dengan angka tanpa dukungan yang lolos 0.

Latensi p50 48.200400 detik dan p95 68.005900 detik. Biaya total USD 0.050407, per pertanyaan USD 0.003360. Biaya yang dilaporkan USD 0.050407. Panggilan tanpa harga 0.
Jumlah langkah perencanaan per pertanyaan tercatat pada tabel berikut.

| Langkah perencanaan | Jumlah pertanyaan |
| ---: | ---: |
| 1 | 2 |
| 2 | 13 |

| Kategori | Soal × pengulangan | Numerik | Salah makna | Klarifikasi | Tidak tersedia | Galat | Dilewati |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| trend | 15 | 11/15 | 0/0 | 0/0 | 0/0 | 0 | 0 |
