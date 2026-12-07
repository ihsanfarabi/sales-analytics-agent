from datetime import date

import psycopg
import pytest

from sales_agent.ask import CANNOT, NO_DATA, ask
from sales_agent.model import Answer, FakeModel, Plan

TODAY = date(2026, 12, 3)
QUESTION = "Berapa penjualan neto bulan lalu?"
SQL = "SELECT neto FROM analytics.penjualan_neto_bulanan WHERE bulan = '2026-11-01'"
GOOD = Plan(period=None, action="query", sql=SQL, question="", reason="")
BAD = Plan(period=None, action="query", sql="SELECT * FROM invoices", question="", reason="")
BACK = Plan(period=None, action="ask", sql="", question="Periode mana?", reason="")
TEXT = "Penjualan neto Rp21.152.050."


def test_query_path_and_step_log(load_demo, db):
    model = FakeModel([GOOD], [Answer(sentences=[TEXT, "Totalnya Rp12.345.678."])])
    with psycopg.connect(db) as conn:
        before = conn.execute("SELECT count(*) FROM app.steps").fetchone()[0]
    result = ask(model, "kafe", QUESTION, today=TODAY)
    assert (result.action, result.attempts, result.sql, result.sentences) == ("query", 1, SQL, [TEXT])
    assert result.dropped == ["Totalnya Rp12.345.678."]
    assert result.result.rows == [(21152050,)]
    with psycopg.connect(db) as conn:
        logs = conn.execute(
            "SELECT request_id, kind, payload FROM app.steps ORDER BY id OFFSET %s", (before,)
        ).fetchall()
    assert [kind for _, kind, _ in logs] == ["plan", "guard", "execute", "answer"]
    assert len({rid for rid, _, _ in logs}) == 1
    assert all(QUESTION not in str(payload) and TEXT not in str(payload) for _, _, payload in logs)


@pytest.mark.parametrize(
    "bad", [BAD, Plan(period=None, action="query", sql="SELECT hilang FROM analytics.piutang", question="", reason="")]
)
def test_retries_with_error_feedback(load_demo, bad):
    model = FakeModel([bad, GOOD], [Answer(sentences=[TEXT])])
    result = ask(model, "kafe", QUESTION, today=TODAY)
    assert result.attempts == 2 and result.sentences == [TEXT]
    assert "errors" in model.calls[1][1][-1]["content"]


def test_gives_up_after_two_retries(db):
    result = ask(FakeModel([BAD] * 3, []), "kafe", QUESTION, today=TODAY)
    assert result.action == "cannot_answer" and result.attempts == 3 and result.sentences == [CANNOT]


def test_clarification(db):
    model = FakeModel([BACK, GOOD], [Answer(sentences=[TEXT])])
    first = ask(model, "kafe", "Berapa penjualan?", today=TODAY)
    assert first.action == "ask" and first.question_back == BACK.question
    ask(model, "kafe", "Berapa penjualan?", today=TODAY, clarification="November 2026")
    assert "November 2026" in model.calls[1][1][-1]["content"]


@pytest.mark.parametrize(
    "sql",
    [SQL.replace("2026", "2024"), "SELECT sum(neto) FROM analytics.penjualan_neto_bulanan WHERE bulan='2024-01-01'"],
)
def test_empty_result_skips_answer(load_demo, sql):
    model = FakeModel([Plan(period=None, action="query", sql=sql, question="", reason="")], [])
    result = ask(model, "kafe", QUESTION, today=TODAY)
    assert result.sentences == [NO_DATA] and result.action == "query"
    assert [method for method, _ in model.calls] == ["plan"]


def test_spans_contain_usage_and_stage_names_without_data(load_demo, monkeypatch):
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor
    from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

    from sales_agent import telemetry

    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    monkeypatch.setattr(telemetry, "tracer", provider.get_tracer("test"))
    model = FakeModel([GOOD], [Answer(sentences=[TEXT])])
    ask(model, "kafe", QUESTION, today=TODAY, log=lambda *_: None)
    spans = {s.name: s for s in exporter.get_finished_spans()}
    assert set(spans) == {"ask", "plan", "guard", "execute", "answer"}
    for name in ["plan", "guard", "execute", "answer"]:
        assert spans[name].parent.span_id == spans["ask"].context.span_id
    assert "input_tokens" in spans["plan"].attributes and "cost" in spans["answer"].attributes
    assert all(QUESTION not in str(s.attributes) and TEXT not in str(s.attributes) for s in spans.values())
    provider.shutdown()


@pytest.mark.parametrize("period", ["", "bulan lalu"])
def test_missing_or_invented_period_asks_before_sql(load_demo, period):
    model = FakeModel([GOOD.model_copy(update={"period": period})], [])
    steps = []
    reply = ask(model, "kafe", "Berapa jumlah faktur posted?", today=TODAY, log=lambda kind, _: steps.append(kind))
    assert reply.action == "ask" and "periode" in reply.question_back.lower()
    assert reply.result is None and steps == ["plan"]


def test_clarified_month_is_valid_narrative_context(load_demo):
    phrase = "Penjualan neto untuk November 2026 adalah Rp21.152.050."
    model = FakeModel([GOOD.model_copy(update={"period": "November 2026"})], [Answer(sentences=[phrase])])
    reply = ask(model, "kafe", "Berapa penjualan neto?", clarification="November 2026", today=TODAY)
    assert reply.sentences == [phrase] and reply.dropped == []


def test_discarded_scalar_answer_falls_back_to_returned_value(load_demo):
    model = FakeModel([GOOD], [Answer(sentences=["Totalnya Rp12.345.678."])])
    reply = ask(model, "kafe", QUESTION, today=TODAY)
    assert reply.sentences == ["Hasilnya sebesar 21.152.050."] and reply.dropped == ["Totalnya Rp12.345.678."]


@pytest.mark.parametrize(
    ("original", "period", "clarification"),
    [
        ("Hitung faktur posted sepanjang riwayat.", "sepanjang riwayat", None),
        ("Hitung faktur posted.", "tahun lalu", "Untuk tahun lalu."),
        ("Berapa saldo piutang saat ini?", None, None),
    ],
)
def test_explicit_period_and_snapshot_can_proceed(load_demo, original, period, clarification):
    plan = Plan(period=period, action="query", sql="SELECT 100 AS nilai", question="", reason="")
    model = FakeModel([plan], [Answer(sentences=["Hasilnya 100."])])
    reply = ask(model, "kafe", original, today=TODAY, clarification=clarification)
    assert reply.action == "query" and reply.sentences == ["Hasilnya 100."]
