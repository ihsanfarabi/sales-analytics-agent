import re

import sqlglot
from sqlglot import exp
from sqlglot.errors import SqlglotError
from sqlglot.optimizer.normalize_identifiers import normalize_identifiers
from sqlglot.optimizer.scope import traverse_scope

from sales_agent.db import Mode

ALLOWED: dict[Mode, frozenset[str]] = {
    "views": frozenset(
        {
            "analytics.penjualan",
            "analytics.retur",
            "analytics.penjualan_neto_bulanan",
            "analytics.neto_per_produk_bulanan",
            "analytics.neto_per_pelanggan_bulanan",
            "analytics.ppn_keluaran_bulanan",
            "analytics.piutang",
        }
    ),
    "raw": frozenset(
        {
            "customers",
            "products",
            "invoices",
            "invoice_lines",
            "credit_notes",
            "credit_note_lines",
            "payments",
        }
    ),
}
_BLOCKED_PREFIXES = ("pg_", "dblink", "lo_")
_BLOCKED_FUNCTIONS = {
    "current_setting",
    "set_config",
    "ts_stat",
    "ts_rewrite",
    "current_version",
    "inet_server_addr",
    "inet_server_port",
    "inet_client_addr",
    "inet_client_port",
}
_FENCE = re.compile(r"```(?:sql)?[ \t]*\r?\n(.*?)\r?\n[ \t]*```", re.IGNORECASE | re.DOTALL)


class Rejected(Exception):
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def _allowed_table(table: exp.Table, mode: Mode) -> bool:
    parts = table.parts
    if not all(isinstance(part, exp.Identifier) for part in parts):
        return False
    names = [part.name for part in parts]
    if mode == "views":
        return len(names) == 2 and names[0] == "analytics" and f"analytics.{names[1]}" in ALLOWED[mode]
    return names[:-1] in ([], ["public"]) and table.name in ALLOWED[mode]


def check_sql(sql: str, mode: Mode) -> str:
    """Periksa satu SELECT PostgreSQL dan kembalikan teks kueri untuk eksekusi."""
    if mode not in ALLOWED:
        raise Rejected("Mode kueri tidak dikenal.")

    query = sql.strip()
    if fence := _FENCE.fullmatch(query):
        query = fence[1].strip()

    try:
        statements = sqlglot.parse(query, dialect="postgres")
        if len(statements) != 1 or not isinstance(statements[0], (exp.Select, exp.Union)):
            raise Rejected("Gunakan satu pernyataan SELECT, termasuk WITH atau UNION.")

        tree = normalize_identifiers(statements[0], dialect="postgres")
        if tree.find(exp.DML, exp.DDL, exp.Command, exp.Into, exp.Lock):
            raise Rejected("SELECT hanya boleh membaca data, tanpa menulis atau mengunci baris.")

        for function in tree.find_all(exp.Func):
            name = (function.name if isinstance(function, exp.Anonymous) else function.sql_name()).lower()
            # Fungsi *_to_xml, ts_stat, dan ts_rewrite menjalankan SQL di dalam string dan melewati daftar sumber.
            if name.startswith(_BLOCKED_PREFIXES) or "_to_xml" in name or name in _BLOCKED_FUNCTIONS:
                raise Rejected(f"Fungsi {name} tidak diizinkan.")

        for scope in traverse_scope(tree):
            for _, source in scope.selected_sources.values():
                if isinstance(source, exp.Table) and not _allowed_table(source, mode):
                    raise Rejected(f"Sumber {source.sql(dialect='postgres')} tidak diizinkan pada mode {mode}.")
    except SqlglotError as exc:
        raise Rejected("SQL tidak dapat dipahami. Periksa sintaks dan alias sumber.") from exc

    return query.removesuffix(";").rstrip()
