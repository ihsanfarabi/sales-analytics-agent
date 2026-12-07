# Evaluasi ulang seluruh set dalam mode views

Akurasi numerik gabungan naik dari 201/204 (98,5%) menjadi 202/204 (99,0%). Kedua kasus yang diperbaiki tetap benar pada tiga pengulangan masing-masing. Dua penurunan terlihat pada set pengembangan dan penyebutan bulan dalam narasi tren.

Sebanyak 75 soal dijalankan tiga kali pada commit `6459803` dengan model OpenRouter `deepseek/deepseek-v4.1-flash-1017`, empat pekerja per set, data sintetis tiga tenant, dan tanggal acuan 3 Desember 2026. Keempat set memakai soal dan SQL rujukan yang sama dengan run pembanding. Dua soal dari jurnal pengujian ulang kasus asli sudah tercakup dalam `dev` dan `followup`.

## Akurasi dan klarifikasi

Setiap sel menampilkan hasil sebelumnya → hasil evaluasi ulang. Skor numerik memeriksa baris, nilai, dan urutan jika diminta. Untuk soal ambigu, jawaban juga harus meminta klarifikasi terlebih dahulu. Galat tetap dihitung dalam penyebut.

| Set | Numerik benar | Soal ambigu ditanya balik | Soal jelas ditanya balik | Galat |
| --- | ---: | ---: | ---: | ---: |
| dev | 104/105 → 103/105 | 12/12 → 12/12 | 1/93 → 0/93 | 0 → 2 |
| new | 24/24 → 24/24 | 3/3 → 3/3 | 0/21 → 0/21 | 0 → 0 |
| followup | 37/39 → 39/39 | 18/18 → 18/18 | 0/21 → 0/21 | 0 → 0 |
| balance-ranking | 36/36 → 36/36 | 6/6 → 6/6 | 0/30 → 0/30 | 0 → 0 |
| Semua | 201/204 → 202/204 | 39/39 → 39/39 | 1/165 → 0/165 | 0 → 2 |

Empat soal berubah skor numeriknya dibandingkan run terakhir masing-masing.

| Soal | Sebelumnya | Sekarang | Perubahan yang teramati |
| --- | ---: | ---: | --- |
| `saldo-terkini` | 1/3 | 3/3 | Ketiga jawaban kini memberi satu saldo piutang kafe, Rp123.263.558. |
| `peringkat-pelanggan-bruto-bangunan` | 2/3 | 3/3 | Ketiga jawaban kini langsung menampilkan tiga pelanggan sesuai urutan rujukan. |
| `ppn-jun-2026-kafe` | 3/3 | 2/3 | Pada pengulangan kedua, keluaran model melanggar kontrak tindakan `Plan`. SQL belum berjalan. |
| `jebakan-bulan-retur` | 3/3 | 2/3 | Pengulangan kedua mengalami galat validasi tindakan yang sama. |

Dua kasus pertama juga cocok dengan pengujian khusus sesudah perbaikan (6/6). Pada set khusus `balance-ranking`, total piutang tetap benar 12/12 dan peringkat transaksi yang jelas tetap langsung benar 12/12. Pada run sebelum perbaikan, total piutang benar 8/12. [Run sebelum perbaikan](../evals/runs/balance-ranking-before.md)

Semua 39 klarifikasi pada evaluasi ulang menanyakan periode atau metrik yang memang belum ditentukan. Seluruh 21 pertanyaan yang memerlukan penolakan ditangani sesuai rujukan. Semua 225 percobaan tercatat, termasuk dua galat validasi. Biaya model yang dilaporkan adalah US$0,1414, dibandingkan US$0,1318 untuk gabungan run pembanding.

## Narasi untuk tabel yang benar

Angka tunggal dihitung ketika kalimat memuat bilangan bulat rujukan. Untuk peringkat, setiap nama dan nilai harus muncul pada kalimat yang sama. Nama singkat “Kopi Susu” juga diterima untuk produk sintetis itu. Untuk tren, setiap nilai harus muncul bersama nama bulan atau bulan ISO pada kalimat yang sama. Frasa “bulan pertama” tidak memberi nama bulan. “Hanya tabel” berarti aplikasi hanya mengarahkan pengguna ke tabel.

| Set | Nilai tunggal disebut | Semua pasangan nama–nilai peringkat disebut | Semua pasangan bulan–nilai tren disebut | Hanya tabel |
| --- | ---: | ---: | ---: | ---: |
| dev | 69/69 → 67/67 | 17/17 → 18/18 | 14/15 → 12/15 | 0/104 → 0/103 |
| new | 3/18 → 18/18 | 2/3 → 3/3 | 3/3 → 2/3 | 16/24 → 0/24 |
| followup | 37/37 → 39/39 | — | — | 0/37 → 0/39 |
| balance-ranking | 12/12 → 12/12 | 21/21 → 21/21 | — | 0/36 → 0/36 |
| Semua | 121/136 → 136/136 | 40/41 → 42/42 | 17/18 → 14/18 | 16/201 → 0/202 |

Ukuran narasi dihitung dengan aturan yang sama dari kedua jurnal, termasuk untuk set `new` yang dahulu belum mencatat skor narasi angka tunggal. Skor pasangan mengukur apakah informasi tersurat dalam kalimat. Pembanding SQL memeriksa kebenaran tabel secara terpisah.

Pada evaluasi ulang, empat dari 18 narasi tren menyajikan angka tanpa nama bulan yang jelas untuk setiap nilai. Dibanding run sebelumnya, kelengkapan turun pada tren PPN bangunan, retur distributor, dan diskon lintas tahun. Misalnya, satu jawaban diskon memakai “bulan berikutnya” untuk dua nilai yang berbeda. Tabel untuk ketiga soal itu tetap tepat. Pada tren bruto distributor, kedua run masing-masing memiliki satu jawaban tanpa nama bulan yang lengkap.

Pemeriksa angka aplikasi melaporkan nol kalimat dengan angka tanpa dukungan yang lolos pada kedua kelompok run. Jumlah kalimat yang dibuang turun dari 20 menjadi 5. Pemeriksa ini memakai fungsi yang sama dengan aplikasi, sedangkan pengukuran nama, bulan, dan nilai di atas menggunakan SQL rujukan.

## Run pembanding

| Set | Run sebelumnya | Evaluasi ulang |
| --- | --- | --- |
| dev | [views-dev-after](../evals/runs/views-dev-after.md) | [views-recheck-dev](../evals/runs/views-recheck-dev.md) |
| new | [views-new](../evals/runs/views-new.md) | [views-recheck-new](../evals/runs/views-recheck-new.md) |
| followup | [followup-after](../evals/runs/followup-after.md) | [views-recheck-followup](../evals/runs/views-recheck-followup.md) |
| balance-ranking | [balance-ranking-after](../evals/runs/balance-ranking-after.md) | [views-recheck-balance-ranking](../evals/runs/views-recheck-balance-ranking.md) |

Run terakhir tiap set dipakai sebagai pembanding. Untuk `new`, run sebelumnya mendahului perbaikan narasi. Untuk `balance-ranking`, run sebelumnya sudah memakai perbaikan piutang dan peringkat. Ketiga pengulangan per soal mengukur hasil yang teramati dan belum cukup untuk menetapkan bahwa perubahan kode menyebabkan setiap selisih.
