# Evaluasi retry perencana dan narasi tren bulanan

Pengujian memakai mode `views`, model `deepseek/deepseek-v4.1-flash-1017`, empat pekerja per set, dan tanggal acuan 3 Desember 2026. Lima soal baru lintas tahun dan SQL rujukannya dibekukan pada commit `dfcb74b` sebelum perubahan agen. Perhitungan Python atas data sintetis memeriksa rujukan SQL. Versi yang dievaluasi adalah `86f8015`.

Pada versi akhir, 240 percobaan selesai tanpa galat. Di empat set lama, kecocokan numerik naik dari 202/204 menjadi 204/204. Semua 39 soal ambigu mendapat klarifikasi dan tidak ada pertanyaan balik pada 165 percobaan yang sudah jelas. Kedua soal yang dahulu gagal pada validasi perencana, PPN Juni dan bulan pencatatan retur, kini benar 3/3 masing-masing.

## Hasil sebelum dan sesudah

Keempat set lama memakai run `views-recheck` sebagai pembanding. Set baru memakai versi agen sebelum perbaikan dengan soal, model, data, dan tiga pengulangan yang sama. Setiap sel menampilkan hasil sebelumnya → hasil sesudah perbaikan.

| Set | Tabel numerik benar | Narasi lengkap dengan bulan dan nilai | Narasi lengkap dengan bulan, tahun, dan nilai | Klarifikasi pada soal ambigu | Soal jelas ditanya balik |
| --- | ---: | ---: | ---: | ---: | ---: |
| dev | 103/105 → 105/105 | 12/15 → 15/15 | 5/15 → 15/15 | 12/12 → 12/12 | 0/93 → 0/93 |
| new | 24/24 → 24/24 | 2/3 → 3/3 | 2/3 → 3/3 | 3/3 → 3/3 | 0/21 → 0/21 |
| followup | 39/39 → 39/39 | — | — | 18/18 → 18/18 | 0/21 → 0/21 |
| balance-ranking | 36/36 → 36/36 | — | — | 6/6 → 6/6 | 0/30 → 0/30 |
| Empat set lama | 202/204 → 204/204 | 14/18 → 18/18 | 7/18 → 18/18 | 39/39 → 39/39 | 0/165 → 0/165 |
| cross-year | 15/15 → 15/15 | 10/15 → 15/15 | 8/15 → 15/15 | — | 0/15 → 0/15 |

Kelengkapan narasi diperiksa pada tabel tren yang cocok dengan rujukan. Untuk setiap baris SQL rujukan, kalimat harus memuat bulan serta nilai bulat baris itu. Ukuran yang lebih ketat juga menuntut tahun yang benar. Dalam ukuran itu, label periode dikeluarkan sebelum pencocokan nominal agar angka tahun tidak bisa mendapat kredit sebagai nilai transaksi.

## Pemulihan perencana

Balasan dengan isi yang melanggar skema, JSON terpotong, atau kolom isi yang kosong dikembalikan ke perencana dengan petunjuk perbaikan. Ketiganya memakai anggaran yang sama dengan koreksi SQL, yaitu satu percobaan awal dan paling banyak dua percobaan ulang. Hanya rencana yang lolos validasi dapat mencapai pemeriksa SQL. Penolakan eksplisit dari penyedia dan penghentian oleh filter penyedia mengakhiri panggilan. Penggunaan token dan biaya dari balasan tidak valid yang dicoba ulang ikut dicatat.

Satu percobaan model aktif pada versi akhir benar-benar membutuhkan pemulihan ini. Untuk soal saldo piutang distributor, percobaan pertama menghasilkan `InvalidPlan`. Percobaan kedua menghasilkan kueri yang lolos pemeriksaan dan memberikan saldo yang benar. Biaya kedua panggilan tercatat di jurnal. [Run pengembangan](../evals/runs/views-retry-monthly-dev.md)

Tes regresi di jalur OpenRouter memeriksa urutan tahap dan total biaya untuk balasan gagal lalu berhasil, serta tiga kegagalan berurutan. Tes evaluasi juga memastikan kehabisan percobaan tidak mendapat kredit sebagai penolakan yang benar. [Tes agen](../tests/test_ask.py) · [Tes evaluasi](../tests/test_eval_run.py)

## Narasi berdasarkan baris SQL

Untuk hasil bulanan dengan satu baris per bulan dan kolom metrik numerik, aplikasi menyusun satu kalimat per baris dalam urutan SQL. Nama bulan, tahun, dan nilai dibaca dari baris itu. Nilai kosong ditandai “tidak tersedia”. Untuk hasil terpotong, aplikasi menyebutkan bahwa tabel hanya memuat sebagian hasil.

Soal lintas tahun mencakup bruto, neto, nilai retur, jumlah faktur, dan PPN keluaran. Sebelum perbaikan, 8/15 jawaban menyebut bulan, tahun, dan nilai untuk setiap baris. Pada evaluasi akhir, seluruh 15 jawaban memuat 90/90 pasangan periode dan nilai rujukan. Dalam seri 13 bulan, misalnya, Oktober 2025 memiliki penjualan neto Rp44.438.450, sedangkan Oktober 2026 memiliki Rp37.947.950. [Soal dan rujukan](../evals/cross_year_questions.yaml)

Pada empat set lama, semua 69 pasangan periode dan nilai muncul di kalimatnya masing-masing. Narasi hasil satu bilangan bulat mencantumkan nilai rujukan pada 138/138 tabel benar. Seluruh 42/42 narasi peringkat mencantumkan pasangan nama dan nilai rujukan. Pemeriksaan angka aplikasi mencatat nol angka tanpa dukungan yang lolos.

## Bukti per set

| Set | Sebelum | Sesudah |
| --- | --- | --- |
| dev | [views-recheck-dev](../evals/runs/views-recheck-dev.md) | [views-retry-monthly-dev](../evals/runs/views-retry-monthly-dev.md) |
| new | [views-recheck-new](../evals/runs/views-recheck-new.md) | [views-retry-monthly-new](../evals/runs/views-retry-monthly-new.md) |
| followup | [views-recheck-followup](../evals/runs/views-recheck-followup.md) | [views-retry-monthly-followup](../evals/runs/views-retry-monthly-followup.md) |
| balance-ranking | [views-recheck-balance-ranking](../evals/runs/views-recheck-balance-ranking.md) | [views-retry-monthly-balance-ranking](../evals/runs/views-retry-monthly-balance-ranking.md) |
| cross-year | [cross-year-before](../evals/runs/cross-year-before.md) | [views-retry-monthly-cross-year](../evals/runs/views-retry-monthly-cross-year.md) |

## Run peralihan dan biaya

Pada versi peralihan, `dev` mencatat satu balasan penyedia yang belum lengkap. Pesan galat lama tidak membedakan balasan terpotong dari penolakan. Setelah menambahkan pengujian untuk kedua kondisi ini, kami menghentikan run peralihan `new` setelah 11 rekaman, lalu menjalankan ulang kelima set secara penuh pada versi akhir. Rekaman peralihan disimpan terpisah. [Lintas tahun peralihan](../evals/runs/views-plan-trend-cross-year.md) · [Dev peralihan](../evals/runs/views-plan-trend-dev.md) · [Jurnal parsial](../evals/results/runs/20261207T160530084861Z-views-plan-trend-new.jsonl)

Biaya OpenRouter yang dilaporkan untuk 240 percobaan versi akhir adalah US$0,1399. Termasuk pengukuran awal pada soal baru dan run peralihan, biaya seluruh pekerjaan ini adalah US$0,2425. Setiap soal diulang tiga kali; perbandingan berlaku pada percobaan tersebut.
