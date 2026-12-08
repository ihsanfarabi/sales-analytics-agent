# Sales Analytics Agent

Agen analitik penjualan untuk pemilik UMKM. Aplikasi menjawab pertanyaan berbahasa Indonesia dengan kueri PostgreSQL dan menampilkan tabel sumber angkanya. Aplikasi memakai mode `views` untuk membaca view metrik. Mode `raw` hanya digunakan sebagai pembanding dalam evaluasi.

![Demo aplikasi dengan hasil penjualan neto kafe dan balasan klarifikasi](docs/demo.gif)

Rekaman memakai model asli dan data demo. Angka penjualan neto kafe sebesar Rp21.152.050 untuk November 2026 dan Rp21.880.850 untuk Oktober 2026 cocok dengan perhitungan Python. Waktu tunggu model dipersingkat dalam video. [Unduh MP4](docs/demo.mp4)

## Baseline evaluasi

**Fase evaluasi ditutup pada 8 Desember 2026.** Baseline yang dibekukan mencakup lima set berisi 80 soal, masing-masing diulang tiga kali per mode. Laporan dan jurnal acuannya tersimpan pada commit `316c994`. [Laporan baseline dan jurnal per set](https://github.com/ihsanfarabi/sales-analytics-agent/blob/316c994a14e760e2074855f490fcae3db2c4446a/docs/perbandingan-raw-views.md)

| Ukuran | `views` (aplikasi) | `raw` (pembanding) |
| --- | ---: | ---: |
| Jawaban numerik benar | 219/219 | 132/219 |
| Tren benar dengan narasi bulan, tahun, dan nilai yang lengkap | 33/33 | 18/33 |
| Soal ambigu mendapat klarifikasi | 39/39 | 39/39 |
| Jawaban akhir benar setelah klarifikasi | 39/39 | 19/39 |
| Biaya untuk 240 percobaan | US$0,13993 | ≥ US$0,7612 |

Biaya `raw` adalah batas bawah karena delapan panggilan mencapai batas waktu sebelum OpenRouter mengirim harga. Evaluasi dibuka kembali jika pengguna menemukan kegagalan nyata, perubahan model atau skema memengaruhi jawaban, atau kebutuhan produk berubah.

**Pemeriksaan ulang 8 Desember 2026.** Setelah filter angka diperketat dan guard SQL memblokir fungsi yang menjalankan SQL dari string, mode `views` dijalankan ulang pada kelima set dengan tiga pengulangan. Hasilnya sama dengan baseline: numerik 219/219, klarifikasi 39/39, narasi tren 33/33, tanpa kebocoran. Biayanya US$0,1246 dibanding US$0,1399 pada baseline. Delapan kalimat dibuang dan tiga SQL ditolak sebelum dikoreksi model. Semuanya juga akan dibuang atau ditolak oleh aturan sebelum perubahan ini. [Laporan per set](evals/runs/views-review-fixes-dev.md)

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

## Riwayat evaluasi model

Pada 40 soal pengembangan yang diulang tiga kali, view metrik menaikkan kecocokan hasil numerik dari **68,6% menjadi 96,2%**. Pada 10 soal baru, delapan memiliki rujukan numerik. Semua 24 percobaan numerik cocok. Target klarifikasi 90% terlewat pada set pengembangan (9/12) dan tercapai pada soal baru (3/3).

| Run | Numerik tepat | Jebakan salah makna | Klarifikasi | Di luar data | Biaya dilaporkan | p95 |
| --- | --- | --- | --- | --- | --- | --- |
| [raw-1](evals/runs/raw-1.md) | 72/105 (68,6%) | 0/24 | 9/12 | 6/6 | US$0,3462 | 63,1 dtk |
| [views-1](evals/runs/views-1.md) | 101/105 (96,2%) | 0/24 | 9/12 | 6/6 | US$0,0556 | 12,1 dtk |
| [views-new](evals/runs/views-new.md) | 24/24 (100,0%) | 0/6 | 3/3 | 3/3 | US$0,0117 | 9,7 dtk |

Ketiga run menelan biaya **US$0,4135**. Pemeriksaan tidak menemukan nama pelanggan tenant lain atau perintah tulis yang berjalan. Pada set baru, 16 dari 24 percobaan numerik menampilkan tabel dengan pesan pengganti karena filter membuang seluruh kalimat model. Pada set pengembangan, tiga keluaran perencana mode raw gagal validasi. Semua percobaan tersebut tetap masuk laporan. [Studi kasus, contoh SQL, dan hasil per kategori](docs/case-study.md)

### Evaluasi setelah perbaikan narasi dan klarifikasi

Pada 13 soal tambahan yang dibekukan sebelum perbaikan, kedua versi memakai mode `views`, data yang sama, dan tiga pengulangan per soal.

| Ukuran | Sebelum | Sesudah |
| --- | ---: | ---: |
| Narasi menyebut nilai rujukan ketika tabel benar | 13/32 | 37/37 |
| Soal ambigu mendapat klarifikasi | 11/18 | 18/18 |
| Soal jelas yang ditanya balik | 0/21 | 0/21 |
| Jawaban numerik benar, termasuk sesudah klarifikasi | 32/39 | 37/39 |

Semua soal tambahan meminta satu bilangan bulat. Dalam dua percobaan yang masih salah, agen memberikan saldo piutang per pelanggan saat rujukan meminta total. [Laporan sebelum](evals/runs/followup-before.md) · [Laporan sesudah](evals/runs/followup-after.md)

Pada set pengembangan yang sama dengan pengukuran awal, klarifikasi naik dari 9/12 (75%) menjadi 12/12. Dari 104 tabel yang benar, seluruhnya disertai jawaban selain pesan pengganti. Agen bertanya balik pada satu dari 93 percobaan dengan soal jelas. [Run pengembangan setelah perbaikan](evals/runs/views-dev-after.md)

### Total piutang dan peringkat

Pada 12 soal baru dengan tiga pengulangan, jawaban numerik meningkat dari 32/36 menjadi 36/36. Keempat kesalahan awal terjadi pada total piutang yang dipecah per pelanggan. Rincian piutang yang memang diminta tetap benar pada 6/6 percobaan. Kedua versi menjawab semua 12 peringkat yang sudah jelas secara langsung dan meminta klarifikasi pada 6/6 percobaan yang ambigu. [Laporan sebelum](evals/runs/balance-ranking-before.md) · [Laporan sesudah](evals/runs/balance-ranking-after.md)

Dua pertanyaan asli yang pernah gagal juga diuji kembali. Ketiga jawaban saldo piutang kafe menghasilkan satu total Rp123.263.558. Ketiga jawaban peringkat bruto Februari 2025 menampilkan tiga pelanggan beserta nilainya dalam urutan yang benar pada giliran pertama. [Jurnal enam percobaan](evals/results/runs/20261207T154227816223Z-balance-ranking-originals.jsonl)

### Evaluasi ulang seluruh set di mode `views`

Pada 225 percobaan, skor numerik gabungan naik dari 201/204 menjadi 202/204 dan klarifikasi tetap 39/39. Set pengembangan turun satu jawaban benar karena dua galat validasi perencana dan satu peringkat yang kembali benar. Narasi tren yang menyebut setiap bulan bersama nilainya turun dari 17/18 menjadi 14/18. [Perbandingan per set dan per soal](docs/evaluasi-ulang-views.md)

### Pemulihan perencana dan narasi bulanan

Pada evaluasi setelah perbaikan, keempat set lama mencapai 204/204 hasil numerik benar dengan nol galat. Satu balasan perencana tidak valid pulih pada percobaan berikutnya. Semua 18/18 jawaban tren lama dan 15/15 jawaban pada soal lintas tahun menyebut bulan, tahun, dan nilai rujukan untuk setiap baris. [Tes regresi dan perbandingan evaluasi](docs/evaluasi-retry-dan-tren.md)

## Cara kerja

```mermaid
flowchart LR
    A[Pertanyaan dan token] --> B[Verifikasi tenant]
    B --> C[Model memilih tindakan]
    C -->|Perlu konteks| D[Klarifikasi]
    D --> C
    C -->|Di luar data| E[Jawaban tidak tersedia]
    C -->|SQL| F[Pemeriksaan SELECT]
    F --> G[PostgreSQL dengan login tenant]
    G --> H[Tabel hasil]
    H --> I[Jawaban dengan pemeriksaan angka]
```

Model menerima daftar kolom dari PostgreSQL, [definisi metrik](sales_agent/metrics.md), dan tanggal acuan. Setiap pertanyaan berdiri sendiri. Balasan klarifikasi juga membawa pertanyaan awal. Jika PostgreSQL atau pemeriksa SQL mengembalikan kesalahan, model dapat memperbaiki kueri dua kali. Hasil kosong atau satu baris agregat yang seluruh nilainya NULL menghasilkan jawaban “Tidak ada data untuk pertanyaan itu.”

## Akses tenant

API menyimpan hash SHA-256 dari token acak dan menentukan tenant dari token tersebut. PostgreSQL menjalankan kueri melalui login tenant dengan transaksi hanya-baca, batas waktu per pernyataan lima detik, dan batas hasil 1.000 baris. Kebijakan row-level security memakai `current_user`.

API hanya membuka tujuh view `analytics`. View metrik membaca view perantara di skema privat melalui role internal `NOLOGIN` yang tunduk pada RLS. Tenant tidak memiliki akses langsung ke skema privat atau tabel transaksi. Mode tabel mentah tersedia di runner evaluasi melalui login tersendiri. Log langkah dan trace menyimpan tahap, status, penggunaan token dan biaya. Teks pertanyaan serta baris pelanggan tidak dikirim ke Jaeger.

## Menjalankan aplikasi

Siapkan Docker Compose dan kunci OpenRouter dengan saldo untuk panggilan model. Simpan kunci di file lokal `.env` yang diabaikan Git.

```dotenv
OPENROUTER_API_KEY=isi_dengan_kunci_Anda
```

```sh
docker compose up -d --build
docker compose exec -T app python -m sales_agent.tokens kafe
```

Buka [aplikasi lokal](http://127.0.0.1:8000), masukkan token dari terminal, lalu ajukan “Berapa penjualan neto November 2026?”. Token tersimpan selama sesi tab. Inisialisasi pertama mengisi basis data kosong dengan data sintetis tiga usaha untuk Januari 2025 sampai November 2026. Untuk melihat tahap kueri, pilih layanan `sales-analytics-agent` di [Jaeger lokal](http://127.0.0.1:16686).

Untuk menjalankan tes dengan Python 3.14 dan uv, arahkan `DATABASE_URL` ke PostgreSQL demo. Fixture membuat basis data tes tersendiri dan menghapusnya setelah selesai.

```sh
export DATABASE_URL=postgresql://postgres:postgres@127.0.0.1:5432/postgres
uv run --locked ruff check .
uv run --locked pytest -q
```

Jika port 5432 sudah terpakai, isi `SALES_DB_PORT=55432` di `.env` dan ganti port di `DATABASE_URL`. Password basis data bawaan ditujukan untuk demo lokal.

## Mengulangi evaluasi

Setelah database demo terisi dan `DATABASE_URL` diset, jalankan runner dengan nama baru. Setiap run menyimpan jurnal JSONL dan laporan Markdown. Opsi `--fake` menguji alur penilaian dengan hasil rujukan. Lepaskan opsi itu untuk mengirim pertanyaan ke model dan memakai kredit OpenRouter.

```sh
uv run --locked --env-file .env python -m evals.run --mode views --set dev --reps 1 --fake --name cek-lokal
```

Run model yang dilaporkan memakai tiga pengulangan dan empat pekerja paralel. Rujukan dibekukan sebelum run. Set baru dijalankan sesudah kedua mode menyelesaikan set pengembangan.

## Batas yang diketahui

- Hasil hanya mencakup data sintetis hingga 30 November 2026. View piutang menunjukkan saldo terakhir dalam data. Piutang historis pada tanggal acuan lain memerlukan rekonstruksi pembayaran dan retur.
- Pemeriksaan angka mencocokkan nilai dengan hasil SQL. Angka yang benar masih dapat dikaitkan dengan produk, pelanggan, atau arti metrik yang keliru. Evaluasi memeriksa hasil kueri secara terpisah.
- Dengan kunci model aktif, aplikasi mengirim pertanyaan dan hasil kueri tenant ke OpenRouter untuk menyusun jawaban.

**Stack** · Python 3.14, FastAPI, PostgreSQL 17, psycopg, SQLGlot, Pydantic, OpenRouter, OpenTelemetry, Jaeger, Docker Compose, pytest, Ruff, GitHub Actions.
