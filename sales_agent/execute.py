from dataclasses import dataclass

import psycopg

from sales_agent.db import Mode, tenant_conn

MAX_ROWS = 1000


@dataclass
class QueryResult:
    columns: list[str]
    rows: list[tuple]
    truncated: bool


class QueryFailed(Exception):
    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


def run_query(slug: str, mode: Mode, sql: str, max_rows: int = MAX_ROWS) -> QueryResult:
    """Jalankan SQL yang sudah diperiksa melalui koneksi read-only milik tenant."""
    if not 1 <= max_rows <= MAX_ROWS:
        raise ValueError(f"max_rows harus antara 1 dan {MAX_ROWS}.")

    try:
        with tenant_conn(slug, mode) as conn, conn.cursor(name="sales_query", scrollable=False) as cursor:
            cursor.execute(sql)
            rows = cursor.fetchmany(max_rows + 1)
            columns = [column.name for column in cursor.description]
    except psycopg.Error as exc:
        raise QueryFailed(exc.diag.message_primary or str(exc)) from None

    return QueryResult(columns, rows[:max_rows], truncated=len(rows) > max_rows)


def is_empty(result: QueryResult) -> bool:
    """Kenali hasil tanpa baris dan agregat tunggal yang seluruh nilainya NULL."""
    if not result.rows:
        return True
    return not result.truncated and len(result.rows) == 1 and all(value is None for value in result.rows[0])
