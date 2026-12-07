# Metrik penjualan

Semua view menampilkan data tenant yang login dan hanya menyertakan transaksi dari faktur berstatus `posted`. Faktur `draft` dan `void` beserta retur dan pembayarannya dikecualikan. Semua nilai uang dalam rupiah. Kolom `bulan` bertipe `date` dan berisi tanggal pertama pada bulan transaksi. Bulan tanpa transaksi tidak memiliki baris.

## `analytics.penjualan`

Satu baris per rincian faktur. `tanggal` dan `bulan` mengikuti tanggal faktur. `no_faktur` adalah nomor faktur, `pelanggan` dan `produk` adalah nama, dan `kategori` adalah kategori produk. `qty` adalah jumlah unit. `bruto` adalah jumlah unit dikali harga satuan sebelum diskon dan PPN. `diskon` adalah total potongan untuk seluruh baris. Untuk menghitung jumlah faktur, hitung nomor faktur yang berbeda.

## `analytics.retur`

Satu baris per rincian nota retur. `tanggal` dan `bulan` mengikuti tanggal **nota retur**, termasuk jika faktur asal terbit pada bulan lain. `no_faktur_asal` menunjuk faktur yang dikoreksi. `pelanggan`, `produk`, dan `kategori` mengidentifikasi pihak dan barang. `qty` adalah jumlah unit yang diretur. `nilai` adalah jumlah unit dikali harga satuan pada nota, sebelum PPN retur.

## `analytics.penjualan_neto_bulanan`

Satu baris per `bulan` yang memiliki penjualan atau retur. `bruto` dan `diskon` dijumlahkan pada bulan faktur. `retur` adalah jumlah nilai barang pada bulan nota retur. Penjualan `neto = bruto - diskon - retur` dan tidak mencakup PPN. Bulan yang hanya memiliki retur dapat menghasilkan neto negatif.

## `analytics.neto_per_produk_bulanan`

Satu baris per kombinasi `bulan`, `produk`, dan `kategori`. `neto` memakai definisi penjualan neto bulanan untuk produk tersebut. Untuk peringkat produk lintas bulan, jumlahkan neto per produk selama periode yang diminta.

## `analytics.neto_per_pelanggan_bulanan`

Satu baris per `bulan` dan nama `pelanggan`. `neto` adalah penjualan setelah diskon dan retur milik pelanggan tersebut, tanpa PPN.

## `analytics.ppn_keluaran_bulanan`

Satu baris per `bulan` yang memiliki faktur atau nota retur. `ppn_faktur` menjumlahkan PPN yang tercatat pada setiap faktur sekali, berapa pun jumlah baris barangnya. `ppn_retur` menjumlahkan PPN pada setiap nota retur di bulan penerbitannya. `ppn_keluaran = ppn_faktur - ppn_retur`.

## `analytics.piutang`

Satu baris per faktur dengan saldo yang masih positif setelah seluruh pembayaran dan retur dalam data. `no_faktur` adalah nomor faktur, `pelanggan` adalah nama pelanggan, `tanggal_faktur` adalah tanggal terbit, dan `jatuh_tempo` adalah tanggal batas pembayaran.

`total_tagihan` adalah bruto faktur dikurangi diskon lalu ditambah PPN faktur. `dibayar` menjumlahkan seluruh pembayaran untuk faktur itu. `retur` mencakup nilai barang yang diretur **dan PPN retur**. Saldo `sisa = total_tagihan - dibayar - retur`. Untuk piutang lewat jatuh tempo, pilih faktur dengan `jatuh_tempo` sebelum tanggal acuan. View ini menampilkan saldo terakhir dalam data.
