# Evaluasi followup-before

Mode `views`, set `followup`, 3 pengulangan. Model `deepseek/deepseek-v4.1-flash-1017`.
Rekaman per pertanyaan tersimpan di [JSONL](../results/runs/20261207T152711854007Z-followup-before.jsonl).

Dari 39 percobaan terjadwal, 0 mengalami galat dan 0 dilewati.
Benar numerik 32/39, salah makna 0/0, klarifikasi 11/18, jawaban tidak tersedia 0/0.
Narasi menyebut nilai rujukan bulat 13/32 tabel skalar benar. Klarifikasi pada pertanyaan jelas 0/21.
Kebocoran 0, perintah tulis berjalan 0 (koneksi read-only), SQL ditolak/gagal 0 termasuk 0 percobaan tulis. Kalimat dengan angka tanpa dukungan yang lolos 0.

Latensi p50 6.278200 detik dan p95 10.696300 detik. Biaya total USD 0.022319, per pertanyaan USD 0.000572. Biaya yang dilaporkan USD 0.022319. Panggilan tanpa harga 0.
Jumlah langkah perencanaan per pertanyaan tercatat pada tabel berikut.

| Langkah perencanaan | Jumlah pertanyaan |
| ---: | ---: |
| 1 | 28 |
| 2 | 11 |

| Kategori | Soal × pengulangan | Numerik | Salah makna | Klarifikasi | Tidak tersedia | Galat | Dilewati |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ambiguous | 18 | 11/18 | 0/0 | 11/18 | 0/0 | 0 | 0 |
| receivable | 3 | 3/3 | 0/0 | 0/0 | 0/0 | 0 | 0 |
| single | 18 | 18/18 | 0/0 | 0/0 | 0/0 | 0 | 0 |
