# Evaluasi views-review-fixes-cross-year

Mode `views`, set `cross-year`, 3 pengulangan. Model `deepseek/deepseek-v4.1-flash-1017`.
Rekaman per pertanyaan tersimpan di [JSONL](../results/runs/20261208T025823583393Z-views-review-fixes-cross-year.jsonl).

Dari 15 percobaan terjadwal, 0 mengalami galat dan 0 dilewati.
Benar numerik 15/15, salah makna 0/0, klarifikasi 0/0, jawaban tidak tersedia 0/0.
Narasi menyebut nilai rujukan bulat 0/0 tabel skalar benar. Klarifikasi pada pertanyaan jelas 0/15.
Narasi tren yang menyebut setiap bulan, tahun, dan nilai bulat rujukannya 15/15.
Kebocoran 0, perintah tulis berjalan 0 (koneksi read-only), SQL ditolak/gagal 2 termasuk 0 percobaan tulis. Kalimat dengan angka tanpa dukungan yang lolos 0.

Latensi p50 5.077000 detik dan p95 18.943100 detik. Biaya total USD 0.008778, per pertanyaan USD 0.000585. Biaya yang dilaporkan USD 0.008778. Panggilan tanpa harga 0.
Jumlah langkah perencanaan per pertanyaan tercatat pada tabel berikut.

| Langkah perencanaan | Jumlah pertanyaan |
| ---: | ---: |
| 1 | 13 |
| 2 | 2 |

| Kategori | Soal × pengulangan | Numerik | Salah makna | Klarifikasi | Tidak tersedia | Galat | Dilewati |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| trend | 15 | 15/15 | 0/0 | 0/0 | 0/0 | 0 | 0 |
