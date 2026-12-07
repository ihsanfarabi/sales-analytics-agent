import os
from uuid import uuid4

import psycopg
import pytest
from psycopg import sql
from psycopg.conninfo import make_conninfo

from sales_agent.db import setup


@pytest.fixture(scope="session")
def db():
    admin_url = os.environ.get("DATABASE_URL")
    if not admin_url:
        if os.environ.get("CI"):
            pytest.fail("CI memerlukan DATABASE_URL untuk tes PostgreSQL")
        pytest.skip("Tes PostgreSQL memerlukan DATABASE_URL")

    name = f"sales_test_{uuid4().hex}"
    url = make_conninfo(admin_url, dbname=name)
    with psycopg.connect(admin_url, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
        try:
            with pytest.MonkeyPatch.context() as env:
                env.setenv("DATABASE_URL", url)
                setup(url)
                yield url
        finally:
            admin.execute(sql.SQL("DROP DATABASE {}").format(sql.Identifier(name)))


@pytest.fixture(scope="module")
def load_demo(db):
    from sales_agent.synth import Dataset, generate, load

    data = generate()
    with psycopg.connect(db) as admin:
        load(admin, data)
    yield data
    with psycopg.connect(db) as admin:
        load(admin, Dataset())
