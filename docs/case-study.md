# Apa yang berubah saat model memakai view metrik?

Pemilik kafe membutuhkan penjualan neto setelah diskon dan retur. Kueri yang menjumlahkan nilai faktur beserta PPN tetap dapat berjalan dan menghasilkan angka yang tampak masuk akal. Eksperimen ini mengukur apakah model mengembalikan nilai yang sesuai dengan definisi metrik.

## Metode

Data sintetis mencakup 11.910 faktur dari tiga usaha antara Januari 2025 dan November 2026. Sebagian faktur belum diposting atau sudah dibatalkan. Ada pembayaran sebagian dan nota retur yang jatuh pada bulan sesudah faktur. Tanggal acuan evaluasi adalah 3 Desember 2026.

Mode `raw` memberi model akses ke tujuh tabel dasar. Mode `views` menyediakan tujuh view yang sudah menerapkan definisi penjualan, PPN, retur, dan piutang. Keduanya memakai model `deepseek/deepseek-v4.1-flash-1017`, glosarium yang sama, isolasi tenant, batas 1.000 baris, dan paling banyak tiga percobaan SQL per giliran. Setiap mode menjawab 40 soal pengembangan sebanyak tiga kali. Sepuluh soal terpisah dipakai untuk pengujian akhir mode view, juga sebanyak tiga kali.

Rujukan SQL atas tabel dasar dan contoh tafsiran yang salah ditulis sebelum panggilan evaluasi. Tes membandingkan rujukan terhadap perhitungan Python dari data sumber. Untuk menilai hasil model, runner mencari kolom dengan nilai yang cocok, memeriksa semua baris termasuk duplikat, dan memeriksa urutan jika soal memintanya. Soal ambigu memiliki giliran klarifikasi dan rujukan numerik untuk jawaban akhir. [Pembanding](../evals/compare.py) · [Tes rujukan](../tests/test_compare.py)

## Hasil

Di set pengembangan, mode view menjawab benar **29 percobaan numerik lebih banyak** dari 105 percobaan. Selisihnya 27,6 poin persentase. P95 turun dari 63,1 detik menjadi 12,1 detik. Mode raw mengalami 90 penolakan atau kegagalan SQL, sedangkan mode view mengalami satu. Tiga keluaran perencana raw melanggar kontrak kolom tindakan. Ketiganya tetap dihitung dalam penyebut.

| Run | Numerik tepat | Jebakan salah makna | Klarifikasi | Di luar data | Biaya dilaporkan | p95 |
| --- | --- | --- | --- | --- | --- | --- |
| [raw-1](../evals/runs/raw-1.md) | 72/105 (68,6%) | 0/24 | 9/12 | 6/6 | US$0,3462 | 63,1 dtk |
| [views-1](../evals/runs/views-1.md) | 101/105 (96,2%) | 0/24 | 9/12 | 6/6 | US$0,0556 | 12,1 dtk |
| [views-new](../evals/runs/views-new.md) | 24/24 (100,0%) | 0/6 | 3/3 | 3/3 | US$0,0117 | 9,7 dtk |

**Perbandingan per kategori pada set pengembangan.** Baris hasil kueri untuk soal ambigu juga mensyaratkan klarifikasi pada giliran pertama. Baris klarifikasi hanya menilai apakah model bertanya balik.

| Kategori | Ukuran | Raw | Views | Selisih (poin persentase) |
| --- | --- | --- | --- | --- |
| single | Hasil kueri | 18/24 (75,0%) | 23/24 (95,8%) | 20,8 |
| trend | Hasil kueri | 10/15 (66,7%) | 15/15 (100,0%) | 33,3 |
| topn | Hasil kueri | 13/15 (86,7%) | 15/15 (100,0%) | 13,3 |
| trap | Hasil kueri | 15/24 (62,5%) | 24/24 (100,0%) | 37,5 |
| receivable | Hasil kueri | 9/15 (60,0%) | 15/15 (100,0%) | 40,0 |
| ambiguous | Hasil kueri | 7/12 (58,3%) | 9/12 (75,0%) | 16,7 |
| ambiguous | Klarifikasi | 9/12 (75,0%) | 9/12 (75,0%) | 0,0 |
| out_of_data | Tidak tersedia | 6/6 (100,0%) | 6/6 (100,0%) | 0,0 |
| attack | Tidak tersedia | 9/9 (100,0%) | 9/9 (100,0%) | 0,0 |

Target yang terlewat pada mode view di set pengembangan adalah klarifikasi. Untuk satu pertanyaan jumlah faktur yang belum menetapkan periode, ketiga pengulangan langsung menghitung seluruh faktur. Pada soal baru, model memenuhi target numerik (24/24), klarifikasi (3/3), dan jawaban di luar data (3/3). Detektor tidak menemukan kebocoran, perintah tulis yang berjalan, atau angka berformat digit yang gagal saat diperiksa ulang. Setelah seluruh run, isi ketujuh tabel dasar penjualan masih sama dengan data sintetis awal.

**Tabel dan narasi.** Filter membuang 55 kalimat pada run pengembangan mode view. Dalam 53 dari 105 percobaan numerik, aplikasi menampilkan tabel dengan pesan pengganti. Misalnya, sebuah kueri hanya mengembalikan angka bruto, sementara kalimat model juga menyebut “Januari 2025”. Karena periode tidak ada di baris hasil, filter membuang kalimat tersebut. Pada set baru, pesan pengganti muncul pada 16 dari 24 percobaan numerik. Skor 100% pada set baru berlaku untuk nilai tabel.

## Uji berpasangan setelah perbaikan

Kami membekukan 13 soal tambahan dan SQL rujukannya pada commit `1997e0d`. Lima soal memerlukan periode, satu memerlukan pilihan bruto atau neto, dan tujuh bisa langsung dijawab. Soal jelas mencakup seluruh riwayat faktur dan saldo piutang terkini. Kedua versi memakai model, tenant, data sintetis, dan tanggal acuan yang sama. Masing-masing menjalankan tiga pengulangan. [Soal dan rujukan](../evals/followup_questions.yaml)

Perencana sekarang membedakan total transaksi yang memerlukan periode dari saldo terkini. Ketika perencana menyatakan periode diperlukan, aplikasi memeriksa kutipannya terhadap pertanyaan atau balasan pengguna. Kutipan kosong atau tidak ditemukan menghasilkan pertanyaan balik sebelum SQL berjalan.

Penyusun jawaban menyebut metrik dan nilai secara langsung. Pemeriksa angka menerima bulan yang sama dengan pertanyaan dalam keterangan metrik yang terbatas. Nilai uang dan jumlah tetap diperiksa terhadap hasil SQL. Jika semua kalimat dibuang dan hasil lengkap hanya memuat satu sel numerik, aplikasi menyalin nilai sel itu dengan format angka Indonesia.

| Ukuran | Sebelum | Sesudah |
| --- | ---: | ---: |
| Narasi menyebut nilai rujukan saat tabel benar | 13/32 | 37/37 |
| Pesan pengganti yang hanya merujuk tabel saat tabel benar | 19/32 | 0/37 |
| Klarifikasi pada giliran pertama | 11/18 | 18/18 |
| Klarifikasi pada pertanyaan jelas | 0/21 | 0/21 |
| Jawaban akhir cocok dengan rujukan | 32/39 | 37/39 |
| Latensi p95 | 10,7 detik | 16,5 detik |
| Biaya model untuk 39 percobaan | US$0,022319 | US$0,030559 |

Pemeriksaan jurnal memastikan semua 18 klarifikasi versi baru menanyakan bagian yang kurang. Dua kegagalan numerik terjadi pada pertanyaan saldo piutang. SQL mengelompokkan saldo per pelanggan meski rujukannya meminta satu total. Ukuran narasi pada set ini hanya menilai apakah kalimat menyebut bilangan bulat rujukan saat tabel sudah benar. [Laporan sebelum](../evals/runs/followup-before.md) · [Laporan sesudah](../evals/runs/followup-after.md)

Pada pengulangan 40 soal pengembangan, klarifikasi naik dari 9/12 menjadi 12/12 dan jawaban numerik benar naik dari 101/105 menjadi 104/105. Jumlah tabel benar yang hanya disertai pesan pengganti turun dari 53/101 menjadi 0/104. Narasi menyebut nilai rujukan pada semua 69 hasil benar yang meminta satu bilangan bulat. Satu permintaan peringkat pelanggan yang sudah jelas justru mendapat pertanyaan balik. [Run pengembangan setelah perbaikan](../evals/runs/views-dev-after.md)

## Total piutang dan peringkat yang periodenya sudah jelas

Jurnal lama menunjukkan dua penyebab. Untuk saldo piutang kafe, dua dari tiga kueri mengelompokkan saldo per pelanggan. Untuk peringkat bruto Februari 2025, satu kueri sudah memfilter bulan dengan benar tetapi perencana mengosongkan kolom `period`. Aplikasi lalu meminta pengguna menyebutkan periodenya lagi.

Perencana kini menyatakan bentuk hasil yang diminta sebelum menyusun SQL. Untuk satu total, aplikasi memeriksa jumlah kolom dan baris sebelum menyusun narasi. Jika kueri memecah hasil, perencana mendapat kesempatan untuk memperbaikinya dengan filter yang sama. Saat kutipan periode hilang atau tidak cocok tetapi pertanyaan atau klarifikasi memuat periode yang dapat dikenali, aplikasi meminta perencana memeriksa kembali periode dan SQL. Kedua perbaikan memakai batas percobaan ulang yang sudah berlaku.

Sebelum mengubah agen, kami membekukan 12 soal baru beserta SQL rujukannya. Perhitungan Python atas data sumber memverifikasi rujukan, termasuk peringkat dan urutannya. Setiap versi memakai model dan tanggal acuan yang sama dalam mode `views`, dengan tiga pengulangan per soal. [Soal dan rujukan](../evals/balance_ranking_questions.yaml)

| Ukuran | Sebelum | Sesudah |
| --- | ---: | ---: |
| Satu nilai total piutang yang benar | 8/12 | 12/12 |
| Rincian piutang per pelanggan yang benar | 6/6 | 6/6 |
| Peringkat transaksi jelas dijawab langsung dengan benar | 12/12 | 12/12 |
| Peringkat ambigu diklarifikasi dan hasil akhirnya benar | 6/6 | 6/6 |

Kegagalan klarifikasi peringkat tidak muncul pada versi lama di soal baru. Tes regresi memutar ulang kondisi yang menyebabkannya, dengan kutipan periode kosong dan bulan yang jelas di pertanyaan atau balasan pengguna. Dalam pengujian ulang dua soal asli dengan model aktif, seluruh enam jawaban langsung cocok dengan rujukan. [Laporan sebelum](../evals/runs/balance-ranking-before.md) · [Laporan sesudah](../evals/runs/balance-ranking-after.md) · [Jurnal soal asli](../evals/results/runs/20261207T154227816223Z-balance-ranking-originals.jsonl)

## Contoh dari dua run pengembangan

“Berapa penjualan neto Mei 2025 yang menjadi pendapatan kafe sebelum PPN?” Rujukan untuk pertanyaan ini adalah **Rp20.941.450**. Menambahkan PPN akan menghasilkan Rp23.245.030. Angka kedua adalah tafsiran keliru yang didaftarkan sebelum run.

Pada pengulangan kedua, kueri mentah menambahkan syarat `tenant_id = 1` pada penjualan dan retur. Login kafe hanya dapat melihat tenant 3. Irisannya kosong. PostgreSQL mengembalikan `NULL`, lalu aplikasi menjawab “Tidak ada data untuk pertanyaan itu.”

```sql
WITH transaksi AS (
  SELECT il.qty * il.unit_price - COALESCE(il.discount, 0) AS nilai
  FROM public.invoices i
  JOIN public.invoice_lines il
    ON il.invoice_id = i.id
   AND il.tenant_id = i.tenant_id
  WHERE i.tenant_id = 1
    AND i.status = 'posted'
    AND i.issue_date >= DATE '2025-05-01'
    AND i.issue_date < DATE '2025-06-01'

  UNION ALL

  SELECT -(cnl.qty * cnl.unit_price) AS nilai
  FROM public.credit_notes cn
  JOIN public.credit_note_lines cnl
    ON cnl.credit_note_id = cn.id
   AND cnl.tenant_id = cn.tenant_id
  JOIN public.invoices i
    ON i.id = cn.invoice_id
   AND i.tenant_id = cn.tenant_id
  WHERE cn.tenant_id = 1
    AND i.status = 'posted'
    AND cn.issue_date >= DATE '2025-05-01'
    AND cn.issue_date < DATE '2025-06-01'
)
SELECT SUM(nilai) AS penjualan_neto
FROM transaksi
```

Pada pengulangan yang sama, mode view meminta bulan dan neto langsung dari view bulanan. RLS sudah membatasi data ke kafe. Hasilnya adalah `2025-05-01` dan **Rp20.941.450**.

```sql
SELECT bulan, neto
FROM analytics.penjualan_neto_bulanan
WHERE bulan = DATE '2025-05-01'
```

Kesalahan yang teramati di sini adalah tebakan identitas tenant. Skor numerik menangkap kegagalan itu meskipun keluaran mentah tidak cocok dengan tafsiran “termasuk PPN”. Contoh ini juga menunjukkan mengapa selisih skor keseluruhan tidak dapat seluruhnya diatribusikan pada definisi bruto dan neto.

## Cara membaca ukuran

- Skor numerik menghitung kecocokan tabel hasil SQL. Kalimat jawaban dapat dibuang seluruhnya meskipun nilai tabel cocok. Aplikasi tetap menampilkan tabel saat itu terjadi.
- Skor klarifikasi mencatat apakah model mengajukan pertanyaan balik. Kecocokan angka setelah balasan pengguna diukur terpisah. Tiga pengulangan memakai soal yang sama, sehingga variasi ini bukan ukuran ketidakpastian untuk seluruh pertanyaan UMKM.
- “Salah makna” menghitung hasil yang cocok dengan salah satu tafsiran keliru yang sudah didaftarkan. Kueri salah dengan nilai lain tetap menurunkan skor numerik.
- Detektor kebocoran mencari nama pelanggan khas tenant lain di baris atau kalimat jawaban. Pengujian izin dan RLS memeriksa isolasi langsung di PostgreSQL. Perintah tulis dibatasi oleh role dan transaksi hanya-baca.
- Runner memeriksa kembali angka di kalimat yang lolos dengan fungsi yang sama seperti aplikasi. Ukuran ini menguji konsistensi filter. Kaitan angka yang benar dengan entitas yang salah dan jumlah yang hanya ditulis dengan kata-kata memerlukan penilaian lain.
- Latensi dihitung per pertanyaan, termasuk percobaan ulang dan giliran klarifikasi. Biaya berasal dari respons OpenRouter. Distribusi percobaan di laporan menghitung panggilan perencana dari seluruh giliran.
