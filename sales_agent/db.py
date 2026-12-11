import os
from pathlib import Path
from typing import Literal

import psycopg

Mode = Literal["views", "raw"]
TENANTS = ("bangunan", "distributor", "kafe")
SQL_DIR = Path(__file__).with_name("sql")


def setup(admin_url: str) -> None:
    """Apply the schema, creating missing roles and setting their passwords from the environment."""
    with psycopg.connect(admin_url) as admin:
        admin.execute("SELECT pg_advisory_xact_lock(532119, 1)")
        admin.execute("SELECT set_config('sales.setup_tenant_password', %s, true)", (_tenant_password(),))
        admin.execute("SELECT set_config('sales.setup_app_password', %s, true)", (_app_password(),))
        admin.execute((SQL_DIR / "schema.sql").read_text(encoding="utf-8"))
        admin.execute((SQL_DIR / "views.sql").read_text(encoding="utf-8"))
        admin.execute((SQL_DIR / "tokens.sql").read_text(encoding="utf-8"))


def _tenant_password() -> str:
    return os.getenv("TENANT_DB_PASSWORD", "demo")


def _app_password() -> str:
    return os.getenv("APP_DB_PASSWORD", "demo-app")


def tenant_conn(slug: str, mode: Mode) -> psycopg.Connection:
    if slug not in TENANTS or mode not in ("views", "raw"):
        raise ValueError("Tenant atau mode tidak dikenal.")
    role = f"t_{slug}_raw" if mode == "raw" else f"t_{slug}"
    conn = psycopg.connect(
        os.environ["DATABASE_URL"], user=role, password=_tenant_password(), options="-c statement_timeout=5000"
    )
    conn.read_only = True
    return conn


def app_conn() -> psycopg.Connection:
    return psycopg.connect(os.environ["DATABASE_URL"], user="app_writer", password=_app_password())
