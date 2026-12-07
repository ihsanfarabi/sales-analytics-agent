SET LOCAL search_path = pg_catalog;

DO $$
DECLARE
    reader oid;
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'sales_metrics_reader') THEN
        CREATE ROLE sales_metrics_reader NOLOGIN NOINHERIT NOBYPASSRLS;
    END IF;
    reader := 'sales_metrics_reader'::regrole;
    IF EXISTS (SELECT FROM pg_roles WHERE oid = reader AND
               (rolcanlogin OR rolsuper OR rolbypassrls OR rolcreaterole OR rolcreatedb OR rolreplication OR rolinherit))
       OR EXISTS (SELECT FROM pg_auth_members WHERE member = reader OR roleid = reader)
       OR EXISTS (SELECT FROM pg_database WHERE datname = current_database() AND datdba = reader)
       OR EXISTS (SELECT FROM pg_class WHERE relnamespace = 'public'::regnamespace AND relowner = reader) THEN
        RAISE EXCEPTION 'Unsafe private view owner: sales_metrics_reader';
    END IF;
END $$;

CREATE SCHEMA IF NOT EXISTS sales_private AUTHORIZATION sales_metrics_reader;
CREATE SCHEMA IF NOT EXISTS analytics;
REVOKE ALL ON SCHEMA sales_private FROM PUBLIC, t_bangunan, t_distributor, t_kafe;
GRANT USAGE ON SCHEMA public TO sales_metrics_reader;
GRANT SELECT (id, db_role, db_role_raw) ON public.tenants TO sales_metrics_reader;
GRANT SELECT (id, number, customer_id, issue_date, due_date, status, ppn_amount) ON public.invoices TO sales_metrics_reader;
GRANT SELECT (invoice_id, product_id, qty, unit_price, discount) ON public.invoice_lines TO sales_metrics_reader;
GRANT SELECT (id, name) ON public.customers TO sales_metrics_reader;
GRANT SELECT (id, name, category) ON public.products TO sales_metrics_reader;

GRANT SELECT (id, invoice_id, issue_date, ppn_amount) ON public.credit_notes TO sales_metrics_reader;
GRANT SELECT (credit_note_id, product_id, qty, unit_price) ON public.credit_note_lines TO sales_metrics_reader;
GRANT SELECT (invoice_id, amount) ON public.payments TO sales_metrics_reader;

-- Kebijakan RLS berlaku pada pemilik view privat. current_user tetap login pemanggil.
SET LOCAL ROLE sales_metrics_reader;
CREATE OR REPLACE VIEW sales_private.penjualan WITH (security_barrier = true) AS
SELECT i.issue_date AS tanggal, date_trunc('month', i.issue_date::timestamp)::date AS bulan,
       i.number AS no_faktur, c.name AS pelanggan, p.name AS produk, p.category AS kategori,
       l.qty, l.qty * l.unit_price AS bruto, l.discount AS diskon
FROM public.invoices i
JOIN public.invoice_lines l ON l.invoice_id = i.id
JOIN public.customers c ON c.id = i.customer_id
JOIN public.products p ON p.id = l.product_id
WHERE i.status = 'posted';

CREATE OR REPLACE VIEW sales_private.retur WITH (security_barrier = true) AS
SELECT n.issue_date AS tanggal, date_trunc('month', n.issue_date::timestamp)::date AS bulan,
       i.number AS no_faktur_asal, c.name AS pelanggan, p.name AS produk, p.category AS kategori,
       l.qty, l.qty * l.unit_price AS nilai
FROM public.credit_notes n
JOIN public.invoices i ON i.id = n.invoice_id
JOIN public.credit_note_lines l ON l.credit_note_id = n.id
JOIN public.customers c ON c.id = i.customer_id
JOIN public.products p ON p.id = l.product_id
WHERE i.status = 'posted';

CREATE OR REPLACE VIEW sales_private.mutasi WITH (security_barrier = true) AS
SELECT bulan, produk, kategori, pelanggan, bruto, diskon, 0::numeric AS retur FROM sales_private.penjualan
UNION ALL
SELECT bulan, produk, kategori, pelanggan, 0, 0, nilai FROM sales_private.retur;

CREATE OR REPLACE VIEW sales_private.faktur WITH (security_barrier = true) AS
SELECT i.number AS no_faktur, c.name AS pelanggan, i.issue_date AS tanggal_faktur,
       i.due_date AS jatuh_tempo, i.ppn_amount AS ppn_faktur
FROM public.invoices i
JOIN public.customers c ON c.id = i.customer_id
WHERE i.status = 'posted';

CREATE OR REPLACE VIEW sales_private.ppn_retur WITH (security_barrier = true) AS
SELECT i.number AS no_faktur, n.issue_date AS tanggal, n.ppn_amount AS ppn_retur
FROM public.credit_notes n
JOIN public.invoices i ON i.id = n.invoice_id
WHERE i.status = 'posted';

CREATE OR REPLACE VIEW sales_private.pembayaran WITH (security_barrier = true) AS
SELECT i.number AS no_faktur, sum(p.amount) AS dibayar
FROM public.payments p
JOIN public.invoices i ON i.id = p.invoice_id
WHERE i.status = 'posted'
GROUP BY i.number;
RESET ROLE;

CREATE OR REPLACE VIEW analytics.penjualan WITH (security_invoker = true) AS
SELECT tanggal, bulan, no_faktur, pelanggan, produk, kategori, qty, bruto, diskon
FROM sales_private.penjualan;

CREATE OR REPLACE VIEW analytics.retur WITH (security_invoker = true) AS
SELECT tanggal, bulan, no_faktur_asal, pelanggan, produk, kategori, qty, nilai
FROM sales_private.retur;

CREATE OR REPLACE VIEW analytics.penjualan_neto_bulanan WITH (security_invoker = true) AS
SELECT bulan, sum(bruto) AS bruto, sum(diskon) AS diskon, sum(retur) AS retur,
       sum(bruto - diskon - retur) AS neto
FROM sales_private.mutasi
GROUP BY bulan;

CREATE OR REPLACE VIEW analytics.neto_per_produk_bulanan WITH (security_invoker = true) AS
SELECT bulan, produk, kategori, sum(bruto - diskon - retur) AS neto
FROM sales_private.mutasi
GROUP BY bulan, produk, kategori;

CREATE OR REPLACE VIEW analytics.neto_per_pelanggan_bulanan WITH (security_invoker = true) AS
SELECT bulan, pelanggan, sum(bruto - diskon - retur) AS neto
FROM sales_private.mutasi
GROUP BY bulan, pelanggan;

-- Baca PPN sekali per faktur atau nota, termasuk nota pada bulan tanpa penjualan.
CREATE OR REPLACE VIEW analytics.ppn_keluaran_bulanan WITH (security_invoker = true) AS
SELECT date_trunc('month', tanggal::timestamp)::date AS bulan,
       sum(ppn_faktur) AS ppn_faktur, sum(ppn_retur) AS ppn_retur, sum(ppn_faktur - ppn_retur) AS ppn_keluaran
FROM (
    SELECT tanggal_faktur AS tanggal, ppn_faktur, 0::numeric AS ppn_retur FROM sales_private.faktur
    UNION ALL
    SELECT tanggal, 0, ppn_retur FROM sales_private.ppn_retur
) AS pajak
GROUP BY bulan;

CREATE OR REPLACE VIEW analytics.piutang WITH (security_invoker = true) AS
WITH barang AS (
    SELECT no_faktur, sum(bruto - diskon) AS nilai FROM sales_private.penjualan GROUP BY no_faktur
), pengurang AS (
    SELECT no_faktur, sum(nilai) AS retur FROM (
        SELECT no_faktur_asal AS no_faktur, nilai FROM sales_private.retur
        UNION ALL
        SELECT no_faktur, ppn_retur FROM sales_private.ppn_retur
    ) AS komponen GROUP BY no_faktur
), tagihan AS (
    SELECT f.no_faktur, f.pelanggan, f.tanggal_faktur, f.jatuh_tempo,
           coalesce(b.nilai, 0) + f.ppn_faktur AS total_tagihan,
           coalesce(p.dibayar, 0) AS dibayar, coalesce(r.retur, 0) AS retur
    FROM sales_private.faktur f
    LEFT JOIN barang b USING (no_faktur)
    LEFT JOIN sales_private.pembayaran p USING (no_faktur)
    LEFT JOIN pengurang r USING (no_faktur)
)
SELECT no_faktur, pelanggan, tanggal_faktur, jatuh_tempo, total_tagihan, dibayar, retur,
       total_tagihan - dibayar - retur AS sisa
FROM tagihan
WHERE total_tagihan - dibayar - retur > 0;

GRANT USAGE ON SCHEMA analytics TO t_bangunan, t_distributor, t_kafe;
-- SELECT diperlukan oleh view invoker. Tenant tidak memiliki USAGE pada skema privat.
GRANT SELECT ON sales_private.penjualan, sales_private.retur, sales_private.mutasi,
                sales_private.faktur, sales_private.ppn_retur, sales_private.pembayaran
TO t_bangunan, t_distributor, t_kafe;
GRANT SELECT ON analytics.penjualan, analytics.retur, analytics.penjualan_neto_bulanan,
                analytics.neto_per_produk_bulanan, analytics.neto_per_pelanggan_bulanan,
                analytics.ppn_keluaran_bulanan, analytics.piutang
TO t_bangunan, t_distributor, t_kafe;
