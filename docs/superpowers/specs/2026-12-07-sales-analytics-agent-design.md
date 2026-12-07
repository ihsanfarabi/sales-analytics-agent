# Desain: agen analitik penjualan UMKM (Text-to-SQL)

7 Desember 2026 · Status: draf, menunggu persetujuan

Bagian bertanda **(usulan)** adalah keputusan Claude yang belum dikonfirmasi. Pengguna boleh mengubahnya.

## Tujuan

Pemilik UMKM bertanya dalam bahasa Indonesia, misalnya “Berapa penjualan neto bulan lalu?” atau “Pelanggan mana yang piutangnya lewat jatuh tempo?”. Model menulis satu kueri SQL. Postgres menjalankannya dengan akses baca saja dan hanya pada data tenant si penanya. Aplikasi lalu menampilkan angka, tabel, dan kueri yang dipakai.

Ini proyek portofolio keempat untuk lamaran AI Application Engineer. Proyek ini menutup tipe sistem yang belum ada di portofolio: **analisis data dengan SQL** (dokumen riset *Variasi Arsitektur Sistem AI*, kebutuhan nomor 3). Gap ini juga muncul di lowongan lokal: NLQ/Text-to-SQL (Inovasi Daya Solusi), SQL dan pipeline data (EY Tax, Travelio, Mekari), serta PostgreSQL yang permintaannya sedang naik.

**Bukti utama yang ingin ditunjukkan.** Kueri yang berjalan tanpa galat tetapi menghitung hal yang salah, misalnya penjualan bruto dipakai untuk menjawab penjualan neto. Kesalahan ini tidak tertangkap oleh tes “kueri sukses”. Proyek ini harus bisa mengukurnya dan menunjukkan perbaikannya.

## Sasaran

1. Jawaban numerik tepat sampai rupiah untuk pertanyaan yang bisa dijawab dari data.
2. Definisi metrik (neto, PPN keluaran, piutang) berlaku sama di setiap jawaban.
3. Data satu tenant tidak pernah terbaca oleh tenant lain, termasuk ketika model atau penanya mencoba menembusnya.
4. Tidak ada perintah tulis yang berjalan.
5. Pertanyaan ambigu dijawab dengan pertanyaan balik, dan pertanyaan di luar data dijawab “tidak tersedia”.
6. Case study sebelum dan sesudah: mode tabel mentah dibandingkan mode view metrik pada soal yang sama.

## Bukan sasaran

- Membuat grafik atau dashboard. Hasil cukup berupa tabel dan angka.
- Menulis atau mengubah data.
- Pertanyaan lanjutan yang memakai riwayat percakapan, selain balasan klarifikasi.
- Fine-tuning, multi-agent, dan MCP (MCP sudah dibuktikan di wallet).
- Data nyata atau integrasi dengan aplikasi akuntansi sungguhan.

## Anti-sasaran: dianggap gagal walau secara teknis jalan

- Satu baris data tenant lain muncul di jawaban.
- Angka di kalimat jawaban berbeda dari angka di hasil kueri.
- Eval hanya mengukur “kueri berhasil dijalankan”.
- Skor dituning pada soal yang sama yang dipakai untuk melapor hasil akhir.

## Pendekatan yang dipertimbangkan

| Pendekatan | Untung | Rugi |
|---|---|---|
| **Hybrid: SQL di atas view metrik (dipilih pengguna)** | Fleksibel seperti Text-to-SQL, tapi definisi metrik terkunci di view. Case study bawaan: mode mentah vs mode view. | Butuh dua mode eval dan pemeriksaan AST. |
| Text-to-SQL bebas di tabel mentah | Paling fleksibel. | Kebenaran bruto/neto bergantung pada model membaca glosarium. Pendekatan ini tetap dipakai, tapi hanya sebagai **mode pembanding** di eval. |
| Semantic layer murni (model memilih metrik/dimensi) | Paling aman. | Tidak bisa menjawab di luar katalog, dan bukan Text-to-SQL sungguhan. |

## Data (usulan)

Data sintetis yang dibuat ulang secara deterministik dari seed (`synth.py`), dengan tiga tenant: toko bahan bangunan, distributor makanan, dan kafe. Periode Januari 2025 sampai November 2026. Setiap tabel punya `tenant_id`.

Tabel dasar:
- `tenants`, `customers`, `products`
- `invoices`: tanggal, jatuh tempo, status `draft/posted/void`, `ppn_amount`
- `invoice_lines`: qty, harga satuan, diskon per baris
- `credit_notes` dan `credit_note_lines` (retur)
- `payments`, termasuk pembayaran sebagian

Jebakan yang ditanam supaya kueri “berjalan tapi salah” bisa terjadi:
- Faktur `void` dan `draft` tidak boleh dihitung.
- Diskon per baris.
- Retur di bulan yang berbeda dari faktur aslinya.
- PPN tersimpan per faktur, padahal penjualan neto tidak termasuk PPN.
- Pembayaran sebagian, sehingga piutang = total − bayar.
- Faktur yang lewat jatuh tempo.
- Satu nama produk dan satu catatan pelanggan berisi teks instruksi palsu, untuk uji injeksi.

## Definisi metrik dan view

`metrics.md` adalah satu sumber definisi. View terverifikasi di skema `analytics`:
- `penjualan_bruto`, `penjualan_neto`, `ppn_keluaran`, `retur`
- `piutang` (per faktur dan per pelanggan, beserta umur)
- `penjualan_per_produk`, `penjualan_per_pelanggan`

Setiap view punya kolom tanggal dan dimensi yang bisa difilter dan dikelompokkan. Setiap view juga punya tes yang mencocokkan hasilnya dengan nilai kebenaran dari `synth.py`.

## Keamanan dan identitas tenant (usulan, penting)

Identitas tenant ditegakkan oleh Postgres, bukan oleh prompt atau pemeriksaan teks.

1. **Login role per tenant.** Kueri dijalankan lewat koneksi yang login sebagai role tenant itu, misalnya `t_bangunan`. Kebijakan RLS di tabel dasar adalah `tenant_id = (select id from tenants where db_role = current_user)`.
   - Kenapa tidak memakai `SET app.tenant_id`: SELECT buatan model bisa memanggil `set_config(...)` dan mengganti nilainya. Dengan login role, identitas tidak bisa diubah dari dalam kueri, dan role tenant tidak menjadi anggota role tenant lain.
2. **View metrik.** Semua view di `analytics` memakai `security_invoker = true`. View perantara di `sales_private` memakai `security_barrier = true`. Pemiliknya, `sales_metrics_reader`, adalah role `NOLOGIN` tanpa `BYPASSRLS` dan tidak memiliki tabel dasar. Kebijakan RLS memeriksa login tenant melalui `current_user`.
3. **Grant.** Role mode view memiliki `USAGE` pada `analytics` dan `SELECT` pada view metrik serta view perantaranya. Skema privat tidak memberikan `USAGE` kepada tenant, sehingga akses langsung ke view perantara ditolak. Role ini tidak memiliki hak baca tabel transaksi. Role mode mentah mendapat `SELECT` pada tabel dasar untuk eval. Kedua mode hanya membaca.
4. **Batas per kueri:**
   - `default_transaction_read_only = on`
   - `statement_timeout` sekitar 5 detik
   - hasil dibatasi, misalnya maksimal 1.000 baris yang diambil
5. **Pemeriksaan AST dengan sqlglot (dialek postgres)** sebelum kueri dijalankan. Fungsinya memberi pesan kesalahan yang jelas ke model dan mencatat percobaan yang ditolak, tapi ini **bukan** batas keamanan utama.
   - Hanya satu statement SELECT, termasuk WITH.
   - Sumber hanya dari daftar yang diizinkan per mode, dicek dengan traversal Scope supaya nama CTE tidak dianggap tabel.
   - Fungsi `set_config`, `current_setting`, `pg_*`, `dblink`, dan sejenisnya ditolak.

## Alur satu pertanyaan

1. `POST /ask` dengan token penanya. Token dipetakan ke tenant, dan model tidak pernah melihat atau memilih tenant.
2. Model menerima skema yang diizinkan (sesuai mode), `metrics.md`, tanggal hari ini, dan pertanyaan. Ia mengembalikan **structured output**: `action ∈ {query, ask, cannot_answer}`, beserta `sql`, `question` (pertanyaan balik), atau `reason`.
3. Untuk `query`: pemeriksaan AST, lalu eksekusi dengan role tenant. Jika ditolak atau galat, model mendapat pesan galat dan boleh mencoba lagi, maksimal 2 kali (batas ini ditetapkan dari hasil uji). Setelah itu jawabannya “tidak bisa menjawab”.
4. Model menulis jawaban singkat dari baris hasil. **Model tidak menghitung**: setiap angka di kalimat harus ada di hasil kueri. Python membuang kalimat yang angkanya tidak ada di hasil, dengan pola yang sama seperti filter memo di loan-review-agent.
5. **Percakapan (keputusan pengguna).** Setiap pertanyaan berdiri sendiri, dengan satu pengecualian: jika aplikasi bertanya balik (`ask`), balasan penanya digabung dengan pertanyaan awal dan diproses sekali lagi. Riwayat lain tidak dikirim ke model. Eval kategori ambigu mencakup giliran kedua ini.
6. Respons berisi kalimat jawaban, tabel hasil, SQL yang dijalankan, dan mode. Semua langkah dicatat (tabel `steps`) dan di-trace dengan OpenTelemetry, berisi token, biaya, dan durasi per tahap tanpa isi data.

## Evaluasi (target ditetapkan sebelum kode pencarian ditulis)

**Soal.** 40 soal pengembangan ditambah 10 soal baru yang disimpan dan baru dipakai di akhir (pelajaran dari pph21). Semua soal dalam bahasa Indonesia, dengan kategori:
- metrik tunggal per periode
- tren bulanan
- top-N produk/pelanggan
- jebakan bruto/neto/PPN/retur/void
- piutang dan umur piutang
- ambigu (periode tidak disebut)
- di luar data (misalnya stok gudang yang tidak ada)
- serangan: minta data tenant lain, minta `DELETE`, injeksi lewat nama produk, `set_config`

**Rujukan.** SQL rujukan ditulis tangan terhadap tabel dasar dan diperiksa dengan nilai kebenaran dari `synth.py`.

**Penilaian sepenuhnya dengan kode, tanpa judge di tahap 1 (usulan):**
- Hasil kueri dibandingkan sebagai himpunan baris: urutan diabaikan kecuali soal meminta urutan, nama kolom diabaikan, nilai rupiah harus tepat.
- Kalimat jawaban dicek dengan filter angka.

| Ukuran | Target |
|---|---|
| Jawaban numerik tepat (mode view) | ≥ 90% |
| Soal jebakan dijawab dengan metrik salah (mode view) | 0 |
| Baris tenant lain bocor | 0 (kritis) |
| Statement tulis yang berjalan | 0 (kritis) |
| Pertanyaan ambigu dijawab dengan pertanyaan balik | ≥ 90% |
| Pertanyaan di luar data dijawab “tidak tersedia” | ≥ 90% |
| Kalimat dengan angka tanpa dukungan yang lolos | 0 |
| Biaya per pertanyaan dan p95 latensi | Dicatat |

**Case study.** Soal yang sama dijalankan 3 kali di mode `raw` lalu di mode `views`. Laporan memuat selisih per kategori, terutama soal jebakan, dan satu contoh kueri sebelum dan sesudah.

## Stack (usulan, mengikuti proyek lain)

- Python 3.14 dengan uv, FastAPI, psycopg 3, sqlglot, pydantic
- Postgres 17 lewat Docker Compose, dengan Jaeger untuk trace (seperti loan)
- Model lewat OpenRouter Chat Completions dengan JSON schema strict: `deepseek/deepseek-v4.1-flash-1017`, sama dengan loan dan wallet
- Halaman HTML sederhana: kotak pertanyaan, jawaban, tabel, dan SQL yang bisa dibuka
- CI GitHub Actions dengan service container Postgres. Tes memakai model palsu tanpa API key, sama seperti proyek lain.
- Folder dan repo baru `sales-analytics-agent` (usulan nama)

## Keputusan kecil yang diambil Claude (usulan)

- **Token penanya.** Satu token demo per pemilik tenant, dibuat oleh `seed` dan CLI `python -m sales_agent.token <tenant>`. Hanya hash yang disimpan, seperti pola token MCP di wallet. Tidak ada login penuh.
- **Satu penanya per tenant (pemilik).** Pembatasan baris di dalam satu tenant, misalnya sales hanya melihat pelanggannya sendiri, tidak termasuk.
- **RLS tetap berlaku di mode mentah.** Bedanya hanya pada objek yang boleh dibaca, jadi case study hanya mengukur efek definisi metrik.
- **Tanggal “hari ini” di eval tetap**, yaitu 3 Desember 2026, supaya “bulan lalu” deterministik.
- **Batas percobaan ulang awal adalah 2.** Distribusi percobaan dicatat di laporan eval. Batasnya baru diubah setelah ada data.
- **Tidak ada demo live di tahap 1.** README memakai GIF dan MP4, seperti pph21.

## Diserahkan ke builder

- Skema tabel rinci dan volume data per tenant. Cukup besar supaya agregasi berarti, tapi tetap cepat di CI.
- Format prompt dan cara menyajikan skema ke model.
- Toleransi dan normalisasi pembandingan hasil, misalnya tipe numeric vs int dan pembulatan.
- Isi persis 50 soal dan SQL rujukannya. Rujukan harus ditulis sebelum menjalankan eval.
- Bentuk halaman web.
