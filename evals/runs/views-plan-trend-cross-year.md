# Evaluasi views-plan-trend-cross-year

Mode `views`, set `cross-year`, 3 pengulangan. Model `deepseek/deepseek-v4.1-flash-1017`.
Rekaman per pertanyaan tersimpan di [JSONL](../results/runs/20261207T160102079286Z-views-plan-trend-cross-year.jsonl).

Dari 15 percobaan terjadwal, 0 mengalami galat dan 0 dilewati.
Benar numerik 15/15, salah makna 0/0, klarifikasi 0/0, jawaban tidak tersedia 0/0.
Narasi menyebut nilai rujukan bulat 0/0 tabel skalar benar. Klarifikasi pada pertanyaan jelas 0/15.
Kebocoran 0, perintah tulis berjalan 0 (koneksi read-only), SQL ditolak/gagal 1 termasuk 0 percobaan tulis. Kalimat dengan angka tanpa dukungan yang lolos 0.

Latensi p50 6.187300 detik dan p95 17.227800 detik. Biaya total USD 0.009454, per pertanyaan USD 0.000630. Biaya yang dilaporkan USD 0.009454. Panggilan tanpa harga 0.
Jumlah langkah perencanaan per pertanyaan tercatat pada tabel berikut.

| Langkah perencanaan | Jumlah pertanyaan |
| ---: | ---: |
| 1 | 14 |
| 2 | 1 |

| Kategori | Soal × pengulangan | Numerik | Salah makna | Klarifikasi | Tidak tersedia | Galat | Dilewati |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| trend | 15 | 15/15 | 0/0 | 0/0 | 0/0 | 0 | 0 |
