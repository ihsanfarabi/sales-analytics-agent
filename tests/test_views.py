from collections import Counter
from pathlib import Path

import psycopg
import pytest
from psycopg import errors, sql

from sales_agent.db import TENANTS, tenant_conn
from sales_agent.synth import truth


@pytest.mark.parametrize("slug", ["bangunan", "distributor"])
def test_penjualan_and_direct_access(load_demo, slug):
    tenant = TENANTS.index(slug) + 1
    posted = {i.id: i.number for i in load_demo.invoices if i.tenant_id == tenant and i.status == "posted"}
    expected = Counter(posted[line.invoice_id] for line in load_demo.invoice_lines if line.invoice_id in posted)
    assert expected

    with tenant_conn(slug, "views") as conn:
        assert dict(conn.execute("SELECT no_faktur, count(*) FROM analytics.penjualan GROUP BY no_faktur")) == expected
        assert conn.execute("SELECT has_schema_privilege(current_user, 'sales_private', 'USAGE')").fetchone() == (
            False,
        )
        for schema, table in [
            ("sales_private", "penjualan"),
            ("public", "invoices"),
            ("public", "invoice_lines"),
        ]:
            with pytest.raises(errors.InsufficientPrivilege), conn.transaction():
                conn.execute(sql.SQL("SELECT * FROM {}").format(sql.Identifier(schema, table)))


COLUMNS = {
    "penjualan": "tanggal bulan no_faktur pelanggan produk kategori qty bruto diskon",
    "retur": "tanggal bulan no_faktur_asal pelanggan produk kategori qty nilai",
    "penjualan_neto_bulanan": "bulan bruto diskon retur neto",
    "neto_per_produk_bulanan": "bulan produk kategori neto",
    "neto_per_pelanggan_bulanan": "bulan pelanggan neto",
    "ppn_keluaran_bulanan": "bulan ppn_faktur ppn_retur ppn_keluaran",
    "piutang": "no_faktur pelanggan tanggal_faktur jatuh_tempo total_tagihan dibayar retur sisa",
}


@pytest.fixture(scope="module")
def expected(load_demo):
    return truth(load_demo)


@pytest.mark.parametrize("slug", TENANTS)
def test_monetary_views_match_truth(expected, slug):
    with tenant_conn(slug, "views") as conn:
        for view, key, metric, reference in [
            ("penjualan_neto_bulanan", "bulan", "neto", expected.neto_bulanan),
            ("penjualan_neto_bulanan", "bulan", "bruto", expected.bruto_bulanan),
            ("ppn_keluaran_bulanan", "bulan", "ppn_keluaran", expected.ppn_keluaran_bulanan),
            ("piutang", "no_faktur", "sisa", expected.sisa_piutang),
        ]:
            query = sql.SQL("SELECT {}, {} FROM {}").format(
                sql.Identifier(key), sql.Identifier(metric), sql.Identifier("analytics", view)
            )
            rows = conn.execute(query).fetchall()
            own = {k: value for (tenant, k), value in reference.items() if tenant == slug}
            assert len(rows) == len(own)
            assert dict(rows) == own


@pytest.mark.parametrize("slug", TENANTS)
def test_detail_and_dimension_views(load_demo, slug):
    tenant = TENANTS.index(slug) + 1
    invoices = {i.id: i for i in load_demo.invoices if i.tenant_id == tenant and i.status == "posted"}
    customers = {c.id: c.name for c in load_demo.customers}
    products = {p.id: p for p in load_demo.products}
    notes = {n.id: n for n in load_demo.credit_notes if n.invoice_id in invoices}
    sales, returns = [], []
    by_product, by_customer = Counter(), Counter()
    for line in load_demo.invoice_lines:
        if line.invoice_id not in invoices:
            continue
        inv, product = invoices[line.invoice_id], products[line.product_id]
        month, customer = inv.issue_date.replace(day=1), customers[inv.customer_id]
        gross = line.qty * line.unit_price
        sales.append(
            (
                inv.issue_date,
                month,
                inv.number,
                customer,
                product.name,
                product.category,
                line.qty,
                gross,
                line.discount,
            )
        )
        by_product[month, product.name, product.category] += gross - line.discount
        by_customer[month, customer] += gross - line.discount

    for line in load_demo.credit_note_lines:
        if line.credit_note_id not in notes:
            continue
        note, product = notes[line.credit_note_id], products[line.product_id]
        inv = invoices[note.invoice_id]
        month, customer = note.issue_date.replace(day=1), customers[inv.customer_id]
        amount = line.qty * line.unit_price
        returns.append((note.issue_date, month, inv.number, customer, product.name, product.category, line.qty, amount))
        by_product[month, product.name, product.category] -= amount
        by_customer[month, customer] -= amount

    with tenant_conn(slug, "views") as conn:
        for view, rows in [
            ("penjualan", sales),
            ("retur", returns),
            ("neto_per_produk_bulanan", [(*k, v) for k, v in by_product.items()]),
            ("neto_per_pelanggan_bulanan", [(*k, v) for k, v in by_customer.items()]),
        ]:
            query = sql.SQL("SELECT * FROM {}").format(sql.Identifier("analytics", view))
            assert Counter(conn.execute(query)) == Counter(rows)


def test_view_contract_and_permissions(db):
    with psycopg.connect(db) as admin:
        views = admin.execute("""
            SELECT relname, reloptions FROM pg_class WHERE relnamespace = 'analytics'::regnamespace
        """).fetchall()
        assert {name for name, _ in views} == set(COLUMNS)
        assert all("security_invoker=true" in options for _, options in views)
        for name, columns in COLUMNS.items():
            metadata = admin.execute(
                """
                SELECT column_name, data_type FROM information_schema.columns
                WHERE table_schema = 'analytics' AND table_name = %s ORDER BY ordinal_position
            """,
                (name,),
            ).fetchall()
            assert [col for col, _ in metadata] == columns.split()
            assert all(kind == "date" for col, kind in metadata if col == "bulan")
        private_views = admin.execute("""
            SELECT relname, relowner::regrole::text, reloptions FROM pg_class
            WHERE relnamespace = 'sales_private'::regnamespace
        """).fetchall()
        assert private_views
        assert all(
            owner == "sales_metrics_reader" and "security_barrier=true" in options
            for _, owner, options in private_views
        )

    for slug in TENANTS:
        with tenant_conn(slug, "views") as conn:
            assert (
                conn.execute("""
                SELECT relname FROM pg_class WHERE relnamespace = 'public'::regnamespace AND relkind = 'r'
                AND relname <> 'tenants' AND has_any_column_privilege(current_user, oid, 'SELECT')
            """).fetchall()
                == []
            )
            for name, _, _ in private_views:
                with pytest.raises(errors.InsufficientPrivilege), conn.transaction():
                    conn.execute(sql.SQL("SELECT * FROM {}").format(sql.Identifier("sales_private", name)))
        with tenant_conn(slug, "raw") as conn:
            for name in COLUMNS:
                with pytest.raises(errors.InsufficientPrivilege), conn.transaction():
                    conn.execute(sql.SQL("SELECT * FROM {}").format(sql.Identifier("analytics", name)))


def test_metrics_md_names_every_view():
    doc = (Path(__file__).parents[1] / "sales_agent" / "metrics.md").read_text()
    for name in COLUMNS:
        assert f"analytics.{name}" in doc


def test_return_only_month_and_multiple_payments(db):
    # Use a separate transaction to keep the test data from changing the demo data.
    with psycopg.connect(db) as conn, conn.transaction(force_rollback=True):
        conn.execute("""
            INSERT INTO public.customers VALUES (-1, 1, 'Pembeli uji', 'Solo', '');
            INSERT INTO public.products VALUES (-1, 1, 'Produk uji', 'Barang', 'unit');
            INSERT INTO public.invoices VALUES
                (-1, 1, 'UJI-1', -1, '2020-01-31', '2020-02-14', 'posted', 30),
                (-2, 1, 'BATAL', -1, '2020-01-31', '2020-02-14', 'void', 100);
            INSERT INTO public.invoice_lines VALUES (-1, 1, -1, -1, 2, 100, 20), (-2, 1, -1, -1, 1, 100, 10);
            INSERT INTO public.payments VALUES (-1, 1, -1, '2020-02-02', 50), (-2, 1, -1, '2020-02-03', 60);
            INSERT INTO public.credit_notes VALUES
                (-1, 1, -1, '2020-02-02', 7), (-2, 1, -1, '2020-02-03', 1), (-3, 1, -2, '2020-02-05', 100);
            INSERT INTO public.credit_note_lines VALUES
                (-1, 1, -1, -1, 2, 20), (-2, 1, -1, -1, 1, 20), (-3, 1, -2, -1, 1, 10), (-4, 1, -3, -1, 1, 900);
            SET LOCAL ROLE t_bangunan;
        """)
        assert conn.execute("""
            SELECT bruto, diskon, retur, neto FROM analytics.penjualan_neto_bulanan
            WHERE bulan IN ('2020-01-01', '2020-02-01') ORDER BY bulan
        """).fetchall() == [(300, 30, 0, 270), (0, 0, 70, -70)]
        assert conn.execute("""
            SELECT ppn_faktur, ppn_retur, ppn_keluaran FROM analytics.ppn_keluaran_bulanan
            WHERE bulan IN ('2020-01-01', '2020-02-01') ORDER BY bulan
        """).fetchall() == [(30, 0, 30), (0, 8, -8)]
        assert conn.execute("""
            SELECT total_tagihan, dibayar, retur, sisa FROM analytics.piutang WHERE no_faktur = 'UJI-1'
        """).fetchall() == [(300, 110, 78, 112)]
