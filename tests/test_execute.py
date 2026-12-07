from datetime import date
from decimal import Decimal

import pytest

from sales_agent.execute import QueryFailed, QueryResult, is_empty, run_query


@pytest.mark.parametrize("mode, role", [("views", "t_kafe"), ("raw", "t_kafe_raw")])
def test_returns_columns_and_rows(db, mode, role):
    result = run_query(
        "kafe",
        mode,
        """
        SELECT current_user AS login, current_setting('transaction_read_only') AS baca_saja,
               date '2026-11-01' AS bulan, 12.50::numeric AS nilai
    """,
    )
    assert result == QueryResult(
        columns=["login", "baca_saja", "bulan", "nilai"],
        rows=[(role, "on", date(2026, 11, 1), Decimal("12.50"))],
        truncated=False,
    )


def test_truncates_at_max_rows(load_demo):
    sql = "SELECT no_faktur FROM analytics.penjualan ORDER BY no_faktur"
    result = run_query("bangunan", "views", sql, max_rows=5)
    assert len(result.rows) == 5
    assert result.truncated
    assert run_query("bangunan", "views", sql + " LIMIT 5", max_rows=5) == QueryResult(
        ["no_faktur"], result.rows, False
    )


def test_default_row_limit(db):
    result = run_query("kafe", "views", "SELECT generate_series(1, 1001) AS n")
    assert result == QueryResult(["n"], [(n,) for n in range(1, 1001)], True)


@pytest.mark.parametrize("limit", [0, -1, 1001])
def test_invalid_row_limit(limit):
    with pytest.raises(ValueError, match="max_rows"):
        run_query("kafe", "views", "SELECT 1", max_rows=limit)


def test_db_error_becomes_query_failed(db):
    with pytest.raises(QueryFailed) as error:
        run_query("kafe", "views", "SELECT kolom_tidak_ada FROM analytics.piutang")
    assert "kolom_tidak_ada" in error.value.message
    assert str(error.value) == error.value.message


def test_timeout_becomes_query_failed(db):
    with pytest.raises(QueryFailed, match="statement timeout"):
        run_query("kafe", "raw", "SELECT pg_sleep(6)")


def test_is_empty_for_null_aggregate(load_demo):
    result = run_query(
        "kafe",
        "views",
        """
        SELECT sum(neto) AS total FROM analytics.penjualan_neto_bulanan WHERE bulan = '2024-01-01'
    """,
    )
    assert result == QueryResult(["total"], [(None,)], False)
    assert is_empty(result)


def test_empty_query_preserves_columns(db):
    result = run_query("kafe", "views", "SELECT 1 AS jumlah WHERE false")
    assert result == QueryResult(["jumlah"], [], False)
    assert is_empty(result)


@pytest.mark.parametrize(
    "rows, truncated, empty",
    [
        ([], False, True),
        ([(None, None)], False, True),
        ([(None, 0)], False, False),
        ([(0, 0)], False, False),
        ([(None, None), (None, None)], False, False),
        ([(None, None)], True, False),
    ],
)
def test_is_empty(rows, truncated, empty):
    assert is_empty(QueryResult(["a", "b"], rows, truncated)) is empty
