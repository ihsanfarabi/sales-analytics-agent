import psycopg
import pytest
from psycopg import errors, sql

from sales_agent.db import app_conn, setup, tenant_conn

TABLES = ("customers", "products", "invoices", "invoice_lines", "credit_notes", "credit_note_lines", "payments")


@pytest.fixture(scope="module")
def two_tenants(db):
    with psycopg.connect(db) as admin:
        for tenant in (1, 2):
            for statement in (
                "INSERT INTO customers VALUES (%s, %s, 'Pelanggan', 'Solo', '')",
                "INSERT INTO products VALUES (%s, %s, 'Produk', 'Pangan', 'kg')",
                "INSERT INTO invoices VALUES (%s, %s, 'F-1', %s, '2026-01-01', '2026-01-15', 'posted', 11)",
                "INSERT INTO invoice_lines VALUES (%s, %s, %s, %s, 2, 50, 0)",
                "INSERT INTO credit_notes VALUES (%s, %s, %s, '2026-02-01', 6)",
                "INSERT INTO credit_note_lines VALUES (%s, %s, %s, %s, 1, 50)",
                "INSERT INTO payments VALUES (%s, %s, %s, '2026-01-02', 10)",
            ):
                admin.execute(statement, (tenant,) * statement.count("%s"))
    yield
    with psycopg.connect(db) as admin:
        for table in reversed(TABLES):
            admin.execute(sql.SQL("DELETE FROM {} WHERE id IN (1, 2)").format(sql.Identifier(table)))


@pytest.mark.parametrize("mode", ["raw", "views"])
@pytest.mark.parametrize("slug,tenant", [("bangunan", 1), ("distributor", 2)])
def test_tenant_sees_only_own_rows(two_tenants, slug, tenant, mode):
    with tenant_conn(slug, mode) as conn:
        assert conn.execute("SELECT id FROM tenants").fetchall() == [(tenant,)]
        if mode == "raw":
            for table in TABLES:
                assert conn.execute(sql.SQL("SELECT tenant_id FROM {}").format(sql.Identifier(table))).fetchall() == [
                    (tenant,)
                ]


@pytest.mark.parametrize("mode", ["views", "raw"])
def test_tenant_cannot_switch_role(db, mode):
    with tenant_conn("bangunan", mode) as conn, pytest.raises(errors.InsufficientPrivilege):
        conn.execute("SELECT set_config('role', 't_distributor', false)")


def test_custom_setting_changes_nothing(two_tenants):
    with tenant_conn("bangunan", "raw") as conn:
        conn.execute("SELECT set_config('app.tenant_id', '2', false)")
        assert conn.execute("SELECT tenant_id FROM invoices").fetchall() == [(1,)]


@pytest.mark.parametrize("read_only", [True, False])
def test_tenant_cannot_write(db, read_only):
    with tenant_conn("bangunan", "raw") as conn:
        assert conn.read_only is True
        conn.read_only = read_only
        with pytest.raises((errors.ReadOnlySqlTransaction, errors.InsufficientPrivilege)):
            conn.execute("INSERT INTO customers VALUES (999, 1, 'Tes', 'Solo', '')")


def test_views_role_cannot_read_base_tables(db):
    for table in TABLES:
        with tenant_conn("bangunan", "views") as conn, pytest.raises(errors.InsufficientPrivilege):
            conn.execute(sql.SQL("SELECT * FROM {}").format(sql.Identifier(table)))


def test_app_writer_is_separate(db):
    with app_conn() as conn:
        assert conn.execute("SELECT current_user").fetchone() == ("app_writer",)
        with pytest.raises(errors.InsufficientPrivilege):
            conn.execute("SELECT * FROM invoices")


def test_statement_timeout(db):
    with tenant_conn("bangunan", "raw") as conn, pytest.raises(errors.QueryCanceled):
        conn.execute("SELECT pg_sleep(6)")


def test_setup_preserves_existing_rows(two_tenants, db):
    setup(db)
    with tenant_conn("distributor", "raw") as conn:
        assert conn.execute("SELECT tenant_id FROM invoices").fetchall() == [(2,)]


def test_setup_applies_changed_passwords(db, monkeypatch):
    monkeypatch.setenv("TENANT_DB_PASSWORD", "rotated-tenant")
    monkeypatch.setenv("APP_DB_PASSWORD", "rotated-app")
    try:
        setup(db)
        with tenant_conn("kafe", "views") as conn, app_conn() as app:
            assert conn.execute("SELECT current_user").fetchone() == ("t_kafe",)
            assert app.execute("SELECT current_user").fetchone() == ("app_writer",)
    finally:
        monkeypatch.undo()
        setup(db)
    with tenant_conn("kafe", "views") as conn:
        assert conn.execute("SELECT current_user").fetchone() == ("t_kafe",)


@pytest.mark.parametrize("role", ["t_kafe", "app_writer"])
def test_schema_rejects_existing_non_login_role(db, role):
    from sales_agent.db import SQL_DIR

    with psycopg.connect(db) as admin, admin.transaction(force_rollback=True):
        admin.execute(sql.SQL("ALTER ROLE {} NOLOGIN").format(sql.Identifier(role)))
        for name in ("sales.setup_tenant_password", "sales.setup_app_password"):
            admin.execute("SELECT set_config(%s, 'unused', true)", (name,))
        with pytest.raises(errors.RaiseException, match="Unsafe"):
            with admin.transaction():
                admin.execute((SQL_DIR / "schema.sql").read_text())
