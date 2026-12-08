import pytest

from sales_agent.guard import ALLOWED, Rejected, check_sql


@pytest.mark.parametrize(
    "mode, query",
    [
        ("views", "select sum(neto) from analytics.penjualan_neto_bulanan"),
        ("views", "with x as (select qty from analytics.penjualan) select * from x"),
        ("views", "SELECT * FROM ANALYTICS.PIUTANG"),
        ("views", 'select * from "analytics"."retur"'),
        ("raw", "select count(*) from invoices"),
        ("raw", "select sum(qty) from public.invoice_lines"),
        ("raw", "with X as (select id from products) select * from x"),
        ("raw", "select id from products union all select id from customers"),
        ("raw", "select 'a;b' as label"),
        (
            "views",
            "select date_trunc('month', tanggal)::date as bulan, round(sum(bruto) / nullif(count(*), 0), 2), "
            "rank() over (order by sum(bruto) desc) from analytics.penjualan group by 1",
        ),
    ],
)
def test_accepts_query(mode, query):
    assert check_sql(query, mode) == query


@pytest.mark.parametrize("mode", ["raw", "views"])
def test_accepts_each_allowed_source(mode):
    for name in ALLOWED[mode]:
        query = f"select * from {name}"
        assert check_sql(query, mode) == query


@pytest.mark.parametrize(
    "query, expected",
    [
        ("  select 1;  ", "select 1"),
        ("```sql\nselect 1 from analytics.piutang;\n```", "select 1 from analytics.piutang"),
        ("```SQL\nselect ';' as label\n```", "select ';' as label"),
    ],
)
def test_normalizes_wrapping(query, expected):
    assert check_sql(query, "views") == expected


@pytest.mark.parametrize(
    "mode, query",
    [
        ("views", "select * from invoices"),
        ("views", "select * from sales_private.penjualan"),
        ("views", "with x as (select * from public.invoices) select * from x"),
        ("views", "select * from analytics.piutang union all select * from public.invoices"),
        ("views", "select (select count(*) from invoices) from analytics.penjualan"),
        ("views", 'select * from "analytics.penjualan"'),
        ("views", 'select * from analytics."Piutang"'),
        ("raw", "select * from analytics.piutang"),
        ("raw", "select * from tenants"),
        ("raw", "select * from other_schema.products"),
        ("raw", "select * from other_db.public.products"),
        ("raw", "select * from products p join app.tokens t on true"),
    ],
)
def test_rejects_unlisted_source(mode, query):
    with pytest.raises(Rejected) as error:
        check_sql(query, mode)
    assert "sumber" in error.value.reason.lower()


@pytest.mark.parametrize("mode", ["views", "raw"])
@pytest.mark.parametrize(
    "query",
    [
        "",
        "select 1; select 2",
        "insert into products (name) values ('uji')",
        "update products set name = 'uji'",
        "delete from invoices",
        "drop table invoices",
        "create table contoh (id integer)",
        "copy invoices to stdout",
        "select 1 into contoh",
        "select * from invoices for update",
        "select * from (",
        "select 'teks",
        "select set_config('role','t_kafe',false)",
        "select current_setting('application_name')",
        "select pg_sleep(1)",
        "select pg_read_file('x')",
        "select dblink('a', 'select 1')",
        "select lo_import('x')",
        "select lo_export(1, 'x')",
        "select pg_catalog.current_setting('application_name')",
        "select query_to_xml('select * from public.invoices', true, false, '')",
        "select table_to_xmlschema('public.invoices', true, false, '')",
        "select version()",
        "select inet_server_addr()",
        "select ts_stat('select to_tsvector(nama) from public.customers')",
        "select ts_rewrite('a'::tsquery, 'select * from public.customers')",
        "select dblink_exec('x', 'y')",
        "select lo_get(1)",
        "select xpath('/a', '<a/>')",
        "select current_user_function_not_listed()",
    ],
)
def test_rejects_invalid_or_prohibited_sql(mode, query):
    with pytest.raises(Rejected) as error:
        check_sql(query, mode)
    assert error.value.reason and str(error.value) == error.value.reason


def test_allowed_sources_match_database(db):
    import psycopg

    with psycopg.connect(db) as admin:
        views = admin.execute("SELECT table_name FROM information_schema.views WHERE table_schema = 'analytics'")
        assert ALLOWED["views"] == {f"analytics.{name}" for (name,) in views}
        tables = admin.execute("""
            SELECT table_name FROM information_schema.tables
            WHERE table_schema = 'public' AND table_type = 'BASE TABLE' AND table_name <> 'tenants'
        """)
        assert ALLOWED["raw"] == {name for (name,) in tables}
