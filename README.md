# Sales Analytics Agent

Agen analitik penjualan untuk pemilik UMKM. Aplikasi menjawab pertanyaan berbahasa Indonesia dengan kueri PostgreSQL dan menampilkan tabel sumber angkanya.

## Target evaluasi

Target ditetapkan sebelum evaluasi model. Evaluasi membandingkan mode tabel mentah dan mode view metrik pada pertanyaan yang sama.

| Ukuran | Target mode view |
| --- | --- |
| Jawaban numerik tepat | ≥ 90% |
| Soal jebakan dengan metrik salah | 0 |
| Kebocoran data tenant lain | 0 |
| Perintah tulis yang berjalan | 0 |
| Pertanyaan ambigu mendapat klarifikasi | ≥ 90% |
| Pertanyaan di luar data mendapat jawaban tidak tersedia | ≥ 90% |
| Kalimat dengan angka tanpa dukungan yang dipertahankan | 0 |
| Biaya per pertanyaan dan latensi p95 | Dicatat |
