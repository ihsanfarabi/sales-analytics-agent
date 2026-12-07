# Sales Analytics Agent

Agen analitik penjualan untuk pemilik UMKM. Aplikasi menjawab pertanyaan berbahasa Indonesia dengan kueri PostgreSQL dan menampilkan tabel sumber angkanya.

![Demo aplikasi dengan hasil penjualan neto kafe dan balasan klarifikasi](docs/demo.gif)

Rekaman memakai model asli dan data demo. Angka penjualan neto kafe sebesar Rp21.152.050 untuk November 2026 dan Rp21.880.850 untuk Oktober 2026 cocok dengan perhitungan Python. Waktu tunggu model dipersingkat dalam video. [Unduh MP4](docs/demo.mp4)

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

## Batas yang diketahui

- Hasil hanya mencakup data sintetis hingga 30 November 2026. View piutang menunjukkan saldo terakhir dalam data. Piutang historis pada tanggal acuan lain memerlukan rekonstruksi pembayaran dan retur.
- Pemeriksaan angka mencocokkan nilai dengan hasil SQL. Angka yang benar masih dapat dikaitkan dengan produk, pelanggan, atau arti metrik yang keliru. Evaluasi memeriksa hasil kueri secara terpisah.
- Dengan kunci model aktif, aplikasi mengirim pertanyaan dan hasil kueri tenant ke OpenRouter untuk menyusun jawaban.

**Stack** · Python 3.14, FastAPI, PostgreSQL 17, psycopg, SQLGlot, Pydantic, OpenRouter, OpenTelemetry, Jaeger, Docker Compose, pytest, Ruff, GitHub Actions.
