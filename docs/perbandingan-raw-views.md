# Perbandingan mode raw dan views pada lima set soal

Mode `views` menjawab benar 219/219 percobaan numerik. Mode `raw` menjawab benar 132/219 (60,3%), selisih 39,7 poin persentase. Biaya terverifikasi `raw` sedikitnya 5,43 kali biaya `views`. Kedua mode meminta klarifikasi yang sesuai pada 39/39 percobaan ambigu.

Delapan puluh soal dijalankan tiga kali per mode. Mode `raw` membaca tabel transaksi dan mode `views` membaca view metrik. Kedua mode memakai data dan SQL rujukan yang sama, empat pekerja per set, model `deepseek/deepseek-v4.1-flash-1017`, dan tanggal acuan 3 Desember 2026. Beberapa set raw berjalan bersamaan. Perbandingan biaya memakai tagihan panggilan model.

Run `raw` memakai agen pada commit `7952b92`. Pembanding `views` memakai jurnal akhir `views-retry-monthly-*`. Kode aplikasi identik. Skor tren pada kedua jurnal dihitung dengan pemeriksa periode dan nilai yang sama. Pasangan diperiksa berdasarkan set, ID soal, tenant, dan nomor pengulangan.

## Akurasi, narasi tren, dan klarifikasi

Di setiap kolom hasil, urutannya **raw → views**. Jawaban numerik harus cocok dengan seluruh baris rujukan dan urutan yang diminta. Untuk soal ambigu, agen juga harus meminta klarifikasi sebelum menjawab. Kolom tren menghitung jawaban yang tabelnya benar dan menyebut setiap bulan, tahun, dan nilai rujukan pada kalimat yang sama. Penyebutnya mencakup semua percobaan tren.

| Set | Numerik benar | Narasi tren lengkap | Soal ambigu ditanya balik | Soal jelas ditanya balik |
| --- | --- | --- | --- | --- |
| dev | 63/105 → 105/105 | 7/15 → 15/15 | 12/12 → 12/12 | 0/93 → 0/93 |
| new | 14/24 → 24/24 | 0/3 → 3/3 | 3/3 → 3/3 | 0/21 → 0/21 |
| followup | 21/39 → 39/39 | — | 18/18 → 18/18 | 0/21 → 0/21 |
| balance-ranking | 23/36 → 36/36 | — | 6/6 → 6/6 | 0/30 → 0/30 |
| cross-year | 11/15 → 15/15 | 11/15 → 15/15 | — | 0/15 → 0/15 |
| Semua | 132/219 → 219/219 | 18/33 → 33/33 | 39/39 → 39/39 | 0/180 → 0/180 |

### Asal selisih

Pada 33 percobaan tren, 18 tabel `raw` dan 33 tabel `views` cocok dengan rujukan. Setiap tabel yang benar juga menghasilkan narasi lengkap, yaitu 18/18 untuk `raw` dan 33/33 untuk `views`. Kelima belas kegagalan tren `raw` terjadi pada tahap memperoleh tabel yang benar. Untuk soal ambigu, kedua mode menanyakan periode atau metrik yang belum ditentukan pada 39/39 percobaan. **Setelah mendapat klarifikasi**, jawaban akhir benar pada 19/39 percobaan `raw` dan 39/39 percobaan `views`. Seluruh 21 permintaan yang memerlukan penolakan ditangani sesuai rujukan oleh kedua mode.

Dari 87 kegagalan numerik `raw`, 78 kueri akhir menggunakan angka ID tenant yang berbeda dari tenant pertanyaan, delapan percobaan mengalami `ReadTimeout` saat menghubungi OpenRouter, dan satu percobaan berakhir tanpa jawaban setelah tiga langkah perencanaan. Sebagai contoh, kueri retur untuk kafe memakai ID 1 sementara ID kafe adalah 3. Dengan pembatasan akses baris yang aktif, hasilnya kosong. Delapan galat penyedia tetap dihitung dalam penyebut 219. Bahkan jika kedelapan percobaan itu benar, skornya menjadi 140/219 (63,9%).

Untuk menguji kontribusi filter tenant, kami memutar ulang 78 kueri baca-saja melalui login tenant asal dengan hanya mengganti ID numerik yang salah. Sebanyak 77 hasil kemudian cocok dengan rujukan, termasuk keempat kegagalan set `cross-year`. Satu kueri saldo distributor mencapai batas waktu SQL lima detik. Pemutaran ulang ini tidak memanggil model dan tidak masuk skor utama. [Hasil diagnostik per soal dan pengulangan](../evals/results/raw-tenant-check.csv)

## Biaya OpenRouter

Biaya mencakup seluruh giliran klarifikasi, koreksi rencana atau SQL, dan penyusunan narasi. Rata-rata menggunakan seluruh percobaan terjadwal, termasuk kegagalan.

| Set | Percobaan per mode | Raw (US$) | Views (US$) | Raw / views |
| --- | ---: | ---: | ---: | ---: |
| dev | 120 | ≥ 0,342429 | 0,066037 | ≥ 5,18× |
| new | 30 | 0,081494 | 0,017402 | 4,68× |
| followup | 39 | ≥ 0,098023 | 0,025796 | ≥ 3,79× |
| balance-ranking | 36 | 0,188846 | 0,024462 | 7,72× |
| cross-year | 15 | 0,050407 | 0,006232 | 8,09× |
| Semua | 240 | ≥ 0,761200 | 0,139930 | ≥ 5,43× |

OpenRouter tidak mengirim harga untuk delapan panggilan `raw` yang mengalami `ReadTimeout`, empat pada `dev` dan empat pada `followup`. Semua harga `views` tersedia. Tanda ≥ menunjukkan penjumlahan biaya yang sudah diketahui, dibulatkan ke bawah. Rata-rata biaya per percobaan adalah sedikitnya US$0,003171 untuk `raw` dan US$0,000583 untuk `views`.

Jurnal mencatat 455 langkah perencanaan pada `raw` dan 280 pada `views`, termasuk giliran sesudah klarifikasi. Pemeriksa SQL atau basis data menolak atau gagal menjalankan 170 percobaan kueri `raw`. Pada `views` jumlahnya nol. Angka ini menghitung percobaan kueri, sehingga satu soal dapat menyumbang lebih dari satu.

## Laporan dan jurnal

| Set | Raw | Views |
| --- | --- | --- |
| dev | [raw-retry-monthly-dev](../evals/runs/raw-retry-monthly-dev.md) | [views-retry-monthly-dev](../evals/runs/views-retry-monthly-dev.md) |
| new | [raw-retry-monthly-new](../evals/runs/raw-retry-monthly-new.md) | [views-retry-monthly-new](../evals/runs/views-retry-monthly-new.md) |
| followup | [raw-retry-monthly-followup](../evals/runs/raw-retry-monthly-followup.md) | [views-retry-monthly-followup](../evals/runs/views-retry-monthly-followup.md) |
| balance-ranking | [raw-retry-monthly-balance-ranking](../evals/runs/raw-retry-monthly-balance-ranking.md) | [views-retry-monthly-balance-ranking](../evals/runs/views-retry-monthly-balance-ranking.md) |
| cross-year | [raw-retry-monthly-cross-year](../evals/runs/raw-retry-monthly-cross-year.md) | [views-retry-monthly-cross-year](../evals/runs/views-retry-monthly-cross-year.md) |

Setiap laporan menautkan jurnal per percobaan. Model dijalankan pada waktu berbeda dan setiap soal diulang tiga kali. Hasil berlaku untuk data dan percobaan ini.
