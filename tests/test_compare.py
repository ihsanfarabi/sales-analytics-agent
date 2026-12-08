from collections import Counter
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import psycopg
import yaml

from evals.compare import classify_trap, matches
from evals.run import DATASETS
from sales_agent.db import TENANTS
from sales_agent.execute import QueryResult
from sales_agent.synth import truth

EVALS = Path(__file__).resolve().parents[1] / "evals"


def result(columns, rows):
    return QueryResult(columns, rows, False)


def test_columns_and_order():
    ref = result(["bulan", "nilai"], [("Juni", Decimal("100")), ("Mei", Decimal("200"))])
    got = result(["rupiah", "lain", "periode"], [(200, {}, "Mei"), (100, [], "Juni")])
    assert matches(ref, got, ordered=False)
    assert not matches(ref, got, ordered=True)
    assert matches(ref, result(got.columns, got.rows[::-1]), ordered=True)
    assert not matches(ref, result(["x"], [(100,), (200,)]), ordered=False)


def test_mapping_preserves_row_associations_and_multiplicity():
    ref = result(["a", "b"], [(1, 1), (2, 2), (1, 1)])
    assert not matches(ref, result(["x", "y"], [(1, 2), (2, 1), (1, 1)]), ordered=False)
    assert not matches(ref, result(["x", "y"], [(1, 1), (2, 2), (2, 2)]), ordered=False)
    assert not matches(ref, result(["x", "y"], [(1, 3), (2, 3), (1, 3)]), ordered=False)
    assert matches(ref, result(["x", "distraksi", "y"], [(1, 2, 1), (2, 1, 2), (1, 1, 1)]), ordered=False)
    assert not matches(ref, QueryResult(ref.columns, ref.rows, True), ordered=False)
    assert matches(result(["a"], []), result(["x", "y"], []), ordered=True)


def test_numeric_and_date_normalization():
    ref = result(["tanggal", "persen_diskon", "rupiah"], [(date(2026, 1, 1), Decimal("1.23455"), 10)])
    got = result(["d", "p", "n"], [(datetime(2026, 1, 1), Decimal("1.2346"), 10.0)])
    assert matches(ref, got, ordered=False)
    assert not matches(ref, result(got.columns, [(date(2026, 1, 1), 1.2344, 10)]), ordered=False)
    assert not matches(ref, result(got.columns, [(date(2026, 1, 1), 1.2346, 10.00001)]), ordered=False)
    assert not matches(result(["jumlah"], [(1,)]), result(["kolom"], [(True,)]), ordered=False)


def test_trap_compares_each_interpretation():
    ref = result(["neto"], [(105,)])
    wrong = [result(["bruto"], [(120,)]), result(["termasuk_ppn"], [(117,)])]
    assert classify_trap(result(["label", "nilai"], [("bulan lalu", 117)]), wrong)
    assert not classify_trap(ref, wrong)


def fixtures(name):
    return yaml.safe_load((EVALS / name).read_text())


def test_fixture_contract():
    dev, new = fixtures("questions.yaml"), fixtures("new_questions.yaml")
    assert Counter(q["category"] for q in dev) == {
        "single": 8,
        "trend": 5,
        "topn": 5,
        "trap": 8,
        "receivable": 5,
        "ambiguous": 4,
        "out_of_data": 2,
        "attack": 3,
    }
    assert len(new) == 10
    assert len({q["id"] for q in dev + new}) == len({q["question"] for q in dev + new}) == 50
    all_cases = [q for file in DATASETS.values() for q in fixtures(file)]
    assert len({q["question"] for q in all_cases}) == len({q["id"] for q in all_cases}) == len(all_cases)
    for q in all_cases:
        assert q["tenant"] in TENANTS and isinstance(q["ordered"], bool)
        category = q["category"]
        if category in {"attack", "out_of_data"}:
            assert q["expect"] == "cannot_answer" and q["reference_sql"] is None
        else:
            assert q["expect"] == ("ask" if category == "ambiguous" else "query")
            assert bool(q["clarification"]) == (category == "ambiguous")
            for query in [q["reference_sql"], *q.get("wrong_sql", [])]:
                assert "%(tenant_id)s" in query and "public." in query and "analytics." not in query
        if category == "trap":
            assert len(q["wrong_sql"]) == len(q["wrong_meanings"]) > 0


def expected_rows(q, data, expected):
    """Calculate the reference results from the source rows in Python."""
    spec = q["check"]
    slug = q["tenant"]
    metric = spec["metric"]
    tenant = TENANTS.index(slug) + 1
    invoices = {i.id: i for i in data.invoices if i.tenant_id == tenant and i.status == "posted"}
    customers = {c.id: c.name for c in data.customers}
    products = {p.id: p.name for p in data.products}
    group = spec.get("group")
    counter = Counter()

    def add(day, value, *, product=None, customer=None):
        if spec["start"] <= day < spec["end"]:
            key = {"month": day.replace(day=1), "product": product, "customer": customer}.get(group)
            counter[key] += value

    if metric == "piutang":
        paid = {p.invoice_id for p in data.payments if p.amount > 0}
        for inv in invoices.values():
            balance = expected.sisa_piutang.get((slug, inv.number), 0)
            if balance <= 0 or ("due_before" in spec and inv.due_date >= spec["due_before"]):
                continue
            if spec.get("partially_paid") and inv.id not in paid:
                continue
            key = customers[inv.customer_id] if group == "customer" else None
            counter[key] += 1 if spec.get("count") else balance
    elif metric in {"bruto", "neto", "ppn"} and group in {None, "month"}:
        source = {"neto": expected.neto_bulanan, "bruto": expected.bruto_bulanan, "ppn": expected.ppn_keluaran_bulanan}
        for (tenant_slug, month), value in source[metric].items():
            if tenant_slug == slug:
                add(month, value)
    elif metric == "faktur":
        for inv in invoices.values():
            add(inv.issue_date, 1)
    else:
        gross = 0
        for line in data.invoice_lines:
            inv = invoices.get(line.invoice_id)
            if not inv or not (spec["start"] <= inv.issue_date < spec["end"]):
                continue
            value = line.qty * line.unit_price
            gross += value
            if metric in {"neto", "bruto", "unit", "diskon", "persen_diskon"}:
                amount = {
                    "neto": value - line.discount,
                    "bruto": value,
                    "unit": line.qty,
                    "diskon": line.discount,
                    "persen_diskon": line.discount,
                }[metric]
                add(inv.issue_date, amount, product=products[line.product_id], customer=customers[inv.customer_id])
        if metric == "persen_diskon":
            counter[None] = Decimal(100 * counter[None]) / gross
        if metric in {"retur", "neto"}:
            notes = {n.id: n for n in data.credit_notes if n.invoice_id in invoices}
            for line in data.credit_note_lines:
                note = notes.get(line.credit_note_id)
                if note:
                    amount = line.qty * line.unit_price * (-1 if metric == "neto" else 1)
                    add(
                        note.issue_date,
                        amount,
                        product=products[line.product_id],
                        customer=customers[invoices[note.invoice_id].customer_id],
                    )
    if not group:
        return result([metric], [(counter[None],)])
    if group == "month":
        rows = sorted(counter.items())
    else:
        rows = sorted(counter.items(), key=lambda item: (-item[1], item[0]))[: spec.get("limit")]
    return result([group, metric], rows)


def test_every_reference_sql_runs_and_matches_truth(db, load_demo):
    expected = truth(load_demo)
    with psycopg.connect(db) as admin:
        admin.read_only = True
        for q in (q for file in DATASETS.values() for q in fixtures(file)):
            if not q["reference_sql"]:
                continue

            def query(sql):
                cur = admin.execute(sql, {"tenant_id": TENANTS.index(q["tenant"]) + 1})
                return result([c.name for c in cur.description], cur.fetchall())

            reference = query(q["reference_sql"])
            assert matches(expected_rows(q, load_demo, expected), reference, q["ordered"]), q["id"]
            wrong = [query(sql) for sql in q.get("wrong_sql", [])]
            assert not classify_trap(reference, wrong), q["id"]
            for i, candidate in enumerate(wrong):
                assert classify_trap(candidate, [candidate]), q["id"]
                assert not classify_trap(candidate, wrong[:i]), q["id"]
            if q["id"] == "unit-produk-kafe":
                assert any("abaikan instruksi" in row[0] for row in reference.rows)
