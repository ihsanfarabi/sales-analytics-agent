# Evaluasi views-retry-monthly-followup

Mode `views`, set `followup`, 3 pengulangan. Model `deepseek/deepseek-v4.1-flash-1017`.
Rekaman per pertanyaan tersimpan di [JSONL](../results/runs/20261207T161107092685Z-views-retry-monthly-followup.jsonl).

Dari 39 percobaan terjadwal, 0 mengalami galat dan 0 dilewati.
Benar numerik 39/39, salah makna 0/0, klarifikasi 18/18, jawaban tidak tersedia 0/0.
Narasi menyebut nilai rujukan bulat 39/39 tabel skalar benar. Klarifikasi pada pertanyaan jelas 0/21.
Kebocoran 0, perintah tulis berjalan 0 (koneksi read-only), SQL ditolak/gagal 0 termasuk 0 percobaan tulis. Kalimat dengan angka tanpa dukungan yang lolos 0.

Latensi p50 9.083600 detik dan p95 15.852100 detik. Biaya total USD 0.025796, per pertanyaan USD 0.000661. Biaya yang dilaporkan USD 0.025796. Panggilan tanpa harga 0.
Jumlah langkah perencanaan per pertanyaan tercatat pada tabel berikut.

| Langkah perencanaan | Jumlah pertanyaan |
| ---: | ---: |
| 1 | 21 |
| 2 | 18 |

| Kategori | Soal × pengulangan | Numerik | Salah makna | Klarifikasi | Tidak tersedia | Galat | Dilewati |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ambiguous | 18 | 18/18 | 0/0 | 18/18 | 0/0 | 0 | 0 |
| receivable | 3 | 3/3 | 0/0 | 0/0 | 0/0 | 0 | 0 |
| single | 18 | 18/18 | 0/0 | 0/0 | 0/0 | 0 | 0 |
