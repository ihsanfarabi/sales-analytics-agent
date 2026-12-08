# Evaluasi raw-retry-monthly-followup

Mode `raw`, set `followup`, 3 pengulangan. Model `deepseek/deepseek-v4.1-flash-1017`.
Rekaman per pertanyaan tersimpan di [JSONL](../results/runs/20261207T165343655626Z-raw-retry-monthly-followup.jsonl).

Dari 39 percobaan terjadwal, 4 mengalami galat dan 0 dilewati.
Benar numerik 21/39, salah makna 0/0, klarifikasi 18/18, jawaban tidak tersedia 0/0.
Narasi menyebut nilai rujukan bulat 21/21 tabel skalar benar. Klarifikasi pada pertanyaan jelas 0/21.
Narasi tren yang menyebut setiap bulan, tahun, dan nilai bulat rujukannya 0/0.
Kebocoran 0, perintah tulis berjalan 0 (koneksi read-only), SQL ditolak/gagal 28 termasuk 0 percobaan tulis. Kalimat dengan angka tanpa dukungan yang lolos 0.

Latensi p50 31.203100 detik dan p95 133.974100 detik. Biaya total USD tidak tersedia, per pertanyaan USD tidak tersedia. Biaya yang dilaporkan USD 0.098024. Panggilan tanpa harga 4.
Jumlah langkah perencanaan per pertanyaan tercatat pada tabel berikut.

| Langkah perencanaan | Jumlah pertanyaan |
| ---: | ---: |
| 1 | 4 |
| 2 | 22 |
| 3 | 12 |
| 4 | 1 |

| Kategori | Soal × pengulangan | Numerik | Salah makna | Klarifikasi | Tidak tersedia | Galat | Dilewati |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ambiguous | 18 | 8/18 | 0/0 | 18/18 | 0/0 | 4 | 0 |
| receivable | 3 | 1/3 | 0/0 | 0/0 | 0/0 | 0 | 0 |
| single | 18 | 12/18 | 0/0 | 0/0 | 0/0 | 0 | 0 |
